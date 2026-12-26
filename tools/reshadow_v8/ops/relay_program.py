"""Estimate who should execute a cross-turn strategy, not a target move.

All rolls use the same direct controller until its public resource choice
diverges from the later independent student. A single decision then selects
first mover *and* a bounded run of that student. The duration comes from a
network trained to predict ordered future use on natural training episodes.
A common finish controller can pre-empt either player. No future, reference
result, hidden origin, or named action/card is consulted at run time.
"""
from pathlib import Path
import argparse,json
import torch
import numpy as np
from wave import inputs,sha,save,direct,load_v8_checkpoint,V8RuleBank,game_stream,semantics
from packet_field import Actor,observe
from public_bundle import load,mount
from finish_sequence import decode
from project_network import Project,VERSION as PROJECT
from ordered_controller import hand

SCHEMA="public-crew-allocation-1"
ARMS=("anchor","one-move","tail-only","early","full","interleaved")

def source(c,bank):
    return dict(bank=bank.rules_hash,anchor=sha(c.direct),finish=sha(c.finish),debater=sha(c.peer),
        order=sha(c.order),driver=sha(__file__),features=sha(Path(__file__).with_name("packet_field.py")),
        engine=sha("bin/DeckSearch.dll"),planner=sha(Path(__file__).with_name("ordered_controller.py")))

class Relay(Actor):
    def __init__(self,c,bank,seats,arms,opponents,threshold,selector=None):
        c.policy=None
        super().__init__(c,bank,seats,arms)
        reference=load(c.direct,"cpu")["provenance"]["init"]
        self.models=[]
        self.rival=torch.as_tensor(opponents,device="cuda")
        for p in [*c.rivals,c.peer]:
            model,meta=load_v8_checkpoint(p,"cuda")
            if meta["mentor_base"]!=reference or any(
                not torch.equal(v,model.state_encoder.state_dict()[k]) for k,v in self.p.anchor.state_encoder.state_dict().items()):
                raise ValueError("unmatched state language")
            self.models.append(model.eval())
        self.peer=self.models.pop()
        payload=load(c.order,"cuda")
        if (payload["version"]!=PROJECT or payload["source"]!=sha(Path(__file__).with_name("project_network.py"))
            or payload["bank"]!=bank.rules_hash or payload["anchor"]!=meta["mentor_base"]):
            raise ValueError("unknown event language")
        self.due=mount(Project(payload["width"]).cuda(),payload["state"])
        self.low=torch.tensor(payload["issue"],device="cuda")
        self.bit=2**torch.arange(10,device="cuda")
        self.first=torch.as_tensor(threshold,device="cuda")
        self.duration=torch.zeros_like(self.uid)
        self.selector=selector
        self.actual=self.arm.clone()
        self.issues=[]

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
        win,_,_,certainty,_,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        baseline=torch.where(locked,win,raw.argmax(1))
        self.terminal[uid]+=locked.long()
        other,_=self.peer.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                      global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
        peer=other.float().masked_fill(mask,-1.e4)
        rival=peer.argmax(1)
        self.seen[uid]+=1
        bit=slab[:,n+24*(e+a):n+24*(e+a)+2*a].reshape(len(h),a,2)[:,:,0].to("cuda")[k].long()
        spent=bit[rows,baseline]
        reserve=spent&~bit[rows,rival]
        issued=(self.pref[uid]<0)&~locked&(t>=self.first[uid])&(reserve!=0)
        ix=torch.where(issued)[0]
        if len(ix):
            u=uid[ix];focus=(reserve[ix,None]&self.bit)!=0
            assets,valid=hand(x[k[ix]],ep[k[ix]])
            allow=valid&((bit[ix,rival[ix],None]&self.bit)==0)
            possible=allow[:,:,None]&allow[:,None]&~torch.eye(10,device=q.device,dtype=torch.bool)[None]
            possible&=focus[:,:,None]|focus[:,None]
            signal=self.due.propose(g[k[ix]],ctx[k[ix]],assets).sigmoid()
            high,pair=signal.masked_fill(~possible[:,:,:,None],-1.).flatten(1,2).max(1)
            okay=(high>=0)
            lag=1+(high-self.low).argmax(1)
            confident=(high>=self.low).any(1)
            lag=torch.where(okay.any(1),lag,1)
            self.duration[u]=lag
            self.pref[u]=t[ix]
            # Only the public prefix representations are retained for learning.
            # Rollout ids, seat, elapsed episode and result are audit fields.
            mini=tuple(z[ix] for z in cache)
            env,moves,_=observe(p,key[ix],g[k[ix]],ctx[k[ix]],mini,raw[ix],mask[ix])
            proposal=torch.stack((baseline[ix],rival[ix]),1)
            pos=torch.arange(len(ix),device=q.device)
            feats=moves[pos[:,None],proposal]
            best_pair=pair[pos,lag-1]
            meaning=assets[pos[:,None],torch.stack((best_pair//10,best_pair%10),1)]
            meaning=meaning*okay.any(1)[:,None,None]
            peer_scores=peer[ix[:,None],proposal]
            meta=torch.cat((high,(lag[:,None].float()-1.),confident[:,None].float(),
                          (peer_scores-peer_scores[:,1:]).clamp(-8.,0.)),1)
            style=torch.cat((env,meaning.flatten(1),meta),1)
            sequence=torch.stack((u,t[ix],self.seen[u],baseline[ix],rival[ix],lag,spent[ix],
                reserve[ix],best_pair,confident.long()),1)
            self.issues.append(sequence.int().cpu().numpy())
            if self.selector is None:
                keep=torch.where(self.arm[u]==0)[0]
                if len(keep):
                    self.frames.append((sequence[keep].int().cpu().numpy(),
                       style[keep].half().cpu().numpy(),feats[keep].half().cpu().numpy()))
            else:
                chosen=self.selector(style,feats)
                self.actual[u]=torch.where(self.arm[u]>0,chosen.long(),0)
        phase=t-self.pref[uid]
        cutoff=self.duration[uid]
        active=self.pref[uid]>=0
        route=self.actual[uid]
        alt_start=issued&(route!=0)&(route!=2)
        after=~issued&active&~locked
        bare=after&((((route==2)|(route==4))&(phase<=cutoff))|((route==3)&(phase<cutoff)))
        mixed=after&(route==5)&(phase<=cutoff)
        combo=(peer+raw.float()).masked_fill(mask,-torch.inf).argmax(1)
        play=torch.where(alt_start|bare,rival,torch.where(mixed,combo,baseline))
        revised=play!=baseline
        self.edits[uid]+=revised.long()
        motions=torch.where(revised)[0]
        if len(motions):
            i=motions
            record=torch.stack((uid[i],t[i],baseline[i],play[i],route[i],self.seen[uid[i]],
                       issued[i],phase[i],cutoff[i]),1)
            self.events.append(record.int().cpu().numpy())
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
    earliest=1+rng.permutation(c.count)%6
    n=len(ARMS);lanes=seat.repeat(n)
    roles=np.arange(n*c.count)%n
    guide=root/"guide.bin"
    np.stack((lanes,np.full(len(lanes),5),np.zeros(len(lanes)),np.full(len(lanes),255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),opponent=opponent.tolist(),after=earliest.tolist()))
    save(root/"protocol.json",dict(schema=SCHEMA,split="train",roots=c.count,branches=n,
          seed=c.seed,solver=0,arms=list(ARMS),source=source(c,bank),rivals=[sha(p) for p in c.rivals],
          assignments=sha(root/"programs.json"),guide=sha(guide),bridge=sha("wave.py"),
          method="one public resource dispute; conditional handover through predicted use, observed terminal only"))
    actor=Relay(c,bank,lanes,roles,opponent.repeat(n),earliest.repeat(n))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=40,phase=phase,requested=total,roots=done,
                                      steps=rows,workers=c.workers))
        print("RELAY",phase,done,total,rows,round(seconds,1),flush=True)
    result,clock=game_stream(root/"arena",bank,table,c.seed,c.count,c.lanes,c.workers,
            "frontier",actor,report,guide=guide,branches=n,details=True,reserve=True)
    w=result[:,1].reshape(-1,n)
    openings=actor.opening.cpu().numpy().reshape(-1,n)
    if (w==-1).any() or (openings<0).any() or np.ptp(openings,1).any():
        raise ValueError("missing complete origin")
    y=np.where(w==-2,.5,(w==seat[:,None]).astype(float))
    delta=y-y[:,:1]
    changes=np.concatenate(actor.events) if actor.events else np.empty((0,9),int)
    inquiry=np.concatenate(actor.issues) if actor.issues else np.empty((0,10),int)
    keys=np.full((len(lanes),9),-1,dtype=np.int32)
    if len(np.unique(inquiry[:,0]))!=len(inquiry):raise ValueError("more than one assignment")
    keys[inquiry[:,0]]=inquiry[:,1:]
    keys=keys.reshape(c.count,n,-1)
    valid=(np.ptp(keys,1)==0).all(1)
    changed=np.zeros((c.count,n),int);late=np.zeros_like(changed);carry=np.zeros_like(changed)
    if (changes[:,0]%n==0).any():raise ValueError("control modified")
    np.add.at(changed.ravel(),changes[:,0],1)
    np.add.at(carry.ravel(),changes[:,0],changes[:,7]>0)
    np.add.at(late.ravel(),changes[:,0],changes[:,7]==changes[:,8])
    valid&=~(((changed==0)&(delta!=0)).any(1))
    if valid.mean()<.98:raise ValueError("divergent prefix")
    info,views,moves=map(np.concatenate,zip(*actor.frames))
    order=info[:,0]//n
    if not np.array_equal(info[:,1:],keys[order,0]):raise ValueError("incorrect prefix")
    armed=(keys[:,0,0]>=0)&valid
    high=(keys[:,0,-1]>0)&armed
    def stats(q):
        return dict(roots=int(q.sum()),points=y[q].sum(0).tolist(),net=delta[q].sum(0).tolist(),
                gain=(delta[q]>0).sum(0).tolist(),loss=(delta[q]<0).sum(0).tolist(),
                multistep=(carry[q]>0).sum(0).tolist(),maturity=(late[q]>0).sum(0).tolist(),
                changes=(changed[q]>0).sum(0).tolist(),
                only_joint=int(((y[q,4]>y[q,0])&(y[q,1]<=y[q,0])&(y[q,2]<=y[q,0])).sum()),
                only_harm=int(((y[q,4]<y[q,0])&(y[q,1]>=y[q,0])&(y[q,2]>=y[q,0])).sum()),
                affected=int((np.ptp(y[q],1)>0).sum()))
    p=root/"relay.npz"
    np.savez_compressed(p,fingerprint=keys,events=changes,opening=openings,info=info,features=views,
            actions=moves,outcomes=y,valid=valid,opponent=opponent)
    report_data=dict(deals=c.count,games=len(lanes),complete=c.count,unknown=0,
            aligned=int(valid.sum()),exposed=int(armed.sum()),all=stats(valid),
            high_priority=stats(high),one_turn=stats((keys[:,0,4]==1)&armed),
            two_turn=stats((keys[:,0,4]==2)&armed),
            receipt=sha(root/"arena/games.jsonl"),data=sha(p),timing=clock)
    save(root/"summary.json",report_data)
    print("SEALED",report_data["all"],"plans",int(armed.sum()),flush=True)
    report(result,clock["rows"],len(lanes),len(lanes),clock["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","direct","finish","peer","order"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("count","lanes","workers","seed"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
