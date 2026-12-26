"""Natural first disagreement x complete, feedback-driven continuation.

A six-way factorial intervention on the same natural game. Its branches
are policy functions, not fixed command sequences. Never use card IDs,
manually scored payoff features, a synthetic future, or copied actions on
an alternate board. Only actual terminal results are compared.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import inputs,sha,save,direct,load_v8_checkpoint,V8RuleBank,game_stream,semantics
from packet_field import Actor,observe
from public_bundle import load
from finish_sequence import decode

SCHEMA="settle-competition-1"
ARMS=("anchor","alternative","ordinary-route","alternative-route","ordinary-revised","alternative-revised")

def source(c,bank):
    return dict(bank=bank.rules_hash,anchor=sha(c.direct),finish=sha(c.finish),
        driver=sha(__file__),features=sha(Path(__file__).with_name("packet_field.py")),
        engine=sha("bin/DeckSearch.dll"))

class Relay(Actor):
    def __init__(self,c,bank,seats,arms,opponents,threshold,selector=None):
        c.policy=None
        super().__init__(c,bank,seats,arms)
        reference=load(c.direct,"cpu")["provenance"]["init"]
        self.models=[]
        self.rival=torch.as_tensor(opponents,device="cuda")
        for p in c.rivals:
            model,meta=load_v8_checkpoint(p,"cuda")
            if meta["mentor_base"]!=reference or any(
                not torch.equal(v,model.state_encoder.state_dict()[k]) for k,v in self.p.anchor.state_encoder.state_dict().items()):
                raise ValueError("unmatched state language")
            self.models.append(model.eval())
        self.threshold=torch.as_tensor(threshold,device="cuda",dtype=torch.float32)
        self.calls=torch.zeros_like(self.uid)
        self.offset=torch.zeros_like(self.uid)
        self.selector=selector
        self.arm_used=torch.zeros_like(self.uid)
        self.issues=[]
        self.margin=torch.zeros(len(seats),device="cuda")
        self.high=torch.zeros_like(self.uid)
        self.due=torch.zeros_like(self.uid)
    def finish(self,ans):
        return torch.stack((ans,torch.full_like(ans,-1)),1).int().cpu().numpy()

    @torch.inference_mode()
    def __call__(self,step,header,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(header,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        lane=idx*2+seat;own=self.uid[idx]==seat;p=self.p
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("external advice")
        q,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=q.masked_fill(pad,-torch.inf).argmax(1)
        begin=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[begin]]=answer[begin]
        for j,model in enumerate(self.models,1):
            r=torch.where(~own&(turn>0)&(h[:,3]>1)&(self.rival[idx]==j))[0]
            if len(r):
                z,_=model.public_actions(ctx[r],y[r],legal_pad_mask=pad[r],with_pairs=False,
                               global_vec=g[r],entity_feats=x[r],entity_pad_mask=ep[r])
                answer[r]=z.masked_fill(pad[r],-torch.inf).argmax(1)
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if not len(k):return self.finish(answer)
        key=lane[k];uid=idx[k];t=turn[k];arm=self.arm[uid];mask=pad[k]
        rows=torch.arange(len(k),device=q.device)
        extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
        current,_=p.actor.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                      global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
        raw,cache=p.program.propose(key,t,g[k],x[k],y[k],extra,mask,ep[k],current.to(q.dtype))

        win,residual,pure,certainty,reach,depth=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        ordinary=raw.masked_fill(mask,-1e4).argmax(1)
        baseline=torch.where(locked,win,ordinary)
        self.seen[uid]+=1
        detail=y[k]
        real=detail[:,0,0]>=0
        # A calibrated probability of reaching a natural terminal in this
        # turn, not a score for some manually specified game mechanic.
        viable=(self.pref[uid]<0)&~locked&real&(reach>=self.threshold[uid])&(win!=baseline)
        ix=torch.where(viable)[0]
        if len(ix):
            u=uid[ix];self.pref[u]=t[ix];self.offset[u]=self.seen[u]
            self.margin[u]=reach[ix]
            self.due[u]=depth[ix]+1
            fact=torch.stack((u,t[ix],self.seen[u],baseline[ix],win[ix],(residual[ix]==pure[ix]).long(),
                              (~mask[ix]).sum(1),depth[ix]),1).int()
            self.issues.append(fact.cpu().numpy())
            if self.selector is None:
                self.arm_used[u]=self.arm[u]
            scene,moves,direction=observe(p,key,g[k],ctx[k],cache,raw,mask)
            row=torch.arange(len(ix),device="cuda")
            values=torch.stack((reach[ix],certainty[ix],raw[ix,baseline[ix]],raw[ix,win[ix]],
                   depth[ix].float()/10,((residual[ix]==pure[ix]).float()),t[ix].float()/12,
                   (~mask[ix]).sum(1).float()/20),1)
            features=torch.cat((scene[ix],moves[ix,baseline[ix]],moves[ix,win[ix]],values),1)
            if self.selector is None:
                keep=self.arm[u]==0
                if keep.any():self.frames.append((fact[keep].cpu().numpy(),features[keep].half().cpu().numpy()))
            else:self.arm_used[u]=torch.where(self.arm[u]==0,0,self.selector(features))
        arm=self.arm_used[uid]
        start=viable&((arm&1)>0)
        inside=(self.pref[uid]==t)&~viable
        # A route controller stays engaged until the actual turn ends.
        # A revising controller keeps checking that the estimated opportunity
        # is still present. Prompt choices are made on the current legal menu.
        strong=inside&(arm//2==1)
        revising=inside&(arm//2==2)&(reach>=self.margin[uid]*.6)
        play=torch.where(start|strong,win,torch.where(revising,residual,baseline))
        play=torch.where(locked,win,play)
        self.calls[uid]+=inside.long()
        revised=play!=baseline
        self.edits[uid]+=revised.long()
        self.terminal[uid]+=locked.long()
        self.high[uid]+=((self.pref[uid]==t)&(reach>=.5)).long()
        i=torch.where(revised)[0]
        if len(i):
            self.events.append(torch.stack((uid[i],t[i],baseline[i],play[i],arm[i],self.seen[uid[i]],
                 viable[i].long(),self.seen[uid[i]]-self.offset[uid[i]],depth[i]),1).int().cpu().numpy())
        p.program.apply(key,play,cache)
        answer[k]=play
        return self.finish(answer)


def run(c):
    if c.count<544 or c.count%544:raise ValueError("complete training grid required")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    table=root/"semantics.bin";semantics(table,bank)
    rng=np.random.default_rng(c.seed+148471)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    opponent=rng.permutation(c.count)%4
    earliest=np.array([.025,.08,.16,.32])[rng.permutation(c.count)%4]
    n=len(ARMS);lanes=seat.repeat(n)
    roles=np.arange(n*c.count)%n
    guide=root/"guide.bin"
    np.stack((lanes,np.full(len(lanes),5),np.zeros(len(lanes)),np.full(len(lanes),255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),opponent=opponent.tolist(),after=earliest.tolist()))
    save(root/"protocol.json",dict(schema=SCHEMA,split="train",roots=c.count,branches=n,
          seed=c.seed,solver=0,arms=list(ARMS),source=source(c,bank),rivals=[sha(p) for p in c.rivals],
          assignments=sha(root/"programs.json"),guide=sha(guide),bridge=sha("wave.py"),
          method="same action dispute, execution through the actual turn; pure or revisable; observed terminal"))
    actor=Relay(c,bank,lanes,roles,opponent.repeat(n),earliest.repeat(n))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=40,phase=phase,requested=total,roots=done,
                                      steps=rows,workers=c.workers))
        print("SETTLE",phase,done,total,rows,round(seconds,1),flush=True)
    result,clock=game_stream(root/"arena",bank,table,c.seed,c.count,c.lanes,c.workers,
            "frontier",actor,report,guide=guide,branches=n,details=True,reserve=True)
    w=result[:,1].reshape(-1,n)
    openings=actor.opening.cpu().numpy().reshape(-1,n)
    if (w==-1).any() or (openings<0).any() or np.ptp(openings,1).any():
        raise ValueError("missing complete origin")
    y=np.where(w==-2,.5,(w==seat[:,None]).astype(float))
    delta=y-y[:,:1]
    changes=np.concatenate(actor.events) if actor.events else np.empty((0,9),int)

    inquiry=np.concatenate(actor.issues) if actor.issues else np.empty((0,8),int)
    keys=np.full((len(lanes),7),-1,dtype=np.int32)
    if len(np.unique(inquiry[:,0]))!=len(inquiry):raise ValueError("more than one episode")
    keys[inquiry[:,0]]=inquiry[:,1:]
    keys=keys.reshape(c.count,n,-1)
    valid=(np.ptp(keys,1)==0).all(1)
    changed=np.zeros((c.count,n),int);late=np.zeros_like(changed)
    if (changes[:,0]%n==0).any():raise ValueError("control edited")
    np.add.at(changed.ravel(),changes[:,0],1)
    np.add.at(late.ravel(),changes[:,0],changes[:,7]>0)
    valid&=~(((changed==0)&(delta!=0)).any(1))
    if valid.mean()<.98:raise ValueError("divergent prefix")
    info,views=map(np.concatenate,zip(*actor.frames))
    order=info[:,0]//n
    if not np.array_equal(info[:,1:],keys[order,0]):raise ValueError("root drift")
    armed=(keys[:,0,0]>=0)&valid
    def row(q):
        return dict(n=int(q.sum()),points=y[q].sum(0).tolist(),net=delta[q].sum(0).tolist(),
              gain=(delta[q]>0).sum(0).tolist(),loss=(delta[q]<0).sum(0).tolist(),
              scale=np.sqrt((delta[q]**2).sum(0)).tolist(),continued=(late[q]>0).sum(0).tolist(),
              extra=[int(((y[q,j]>y[q,1])&(y[q,j]>y[q,j-1])&(y[q,j]>y[q,0])).sum()) for j in (3,5)],
              loss_joint=[int(((y[q,j]<y[q,1])&(y[q,j]<y[q,j-1])&(y[q,j]<y[q,0])).sum()) for j in (3,5)],
              affected=int((np.ptp(y[q],1)>0).sum()))
    p=root/"collaboration.npz"
    np.savez_compressed(p,fingerprint=keys,events=changes,opening=openings,info=info,features=views,
            outcomes=y,valid=valid,opponent=opponent,confidence=earliest)
    report_data=dict(deals=c.count,games=len(lanes),complete=c.count,unknown=0,aligned=int(valid.sum()),
            exposed=int(armed.sum()),all=row(valid),reached=row(armed),
            strata=[row(armed&(earliest==level)) for level in sorted(set(earliest))],
            consensus=row(armed&(keys[:,0,4]>0)),
            receipt=sha(root/"arena/games.jsonl"),data=sha(p),timing=clock)
    save(root/"summary.json",report_data)
    print("SEALED",report_data["all"],"distinct",int(armed.sum()),flush=True)
    report(result,clock["rows"],len(lanes),len(lanes),clock["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","direct","finish"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("count","lanes","workers","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
