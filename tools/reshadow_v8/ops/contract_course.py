"""A learned controller under competing endowment schedules (training only).

The same neutral actor, legal tactical residual and today's anonymous object
set are crossed with four actual continuations: no contract, together this
turn, next turn, or two turns out. NOT a hard hold mask. Only the learner's
conditional logits realize or break the intention; the trajectory never
receives an artificial reward for reaching the requested state.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from wave import V8RuleBank,sha,save,direct,game_stream,inputs,semantics
from order_policy import Agenda,visible,hand_tokens
from public_bundle import DirectPolicy,load
from public_interpreter import Interpreter

class Treaty:
    def __init__(self,c,bank,seats,start):
        self.base=DirectPolicy(c.direct,bank,len(seats)*2)
        self.seat=torch.as_tensor(seats,device="cuda")
        self.start=torch.as_tensor(start,device="cuda")
        self.clock=torch.full_like(self.seat,-1)
        self.opening=torch.full_like(self.seat,-1)
        self.bits=2**torch.arange(10,device="cuda")
        weights=load(c.order,"cuda");w=load(c.interpreter,"cuda")
        if (weights["kind"]!="ordered-agenda-1" or w["kind"]!="public-contract-interpreter-1" or
              w["base"]!=weights["base"] or w["base"]!=load(c.direct,"cpu")["provenance"]["init"] or
              sha(Path(__file__).with_name("order_policy.py"))!=weights["source"] or
              w["schema"]!=weights["source"] or w["support"]!=weights["data"] or
              sha(Path(__file__).with_name("public_interpreter.py"))!=w["source"]):
            raise ValueError("unmatched program components")
        self.graph=Agenda(weights["width"]).cuda().eval()
        self.graph.load_state_dict(weights["state"])
        self.net=Interpreter(w["width"]).cuda().eval()
        self.net.load_state_dict(w["state"])
        self.coefficient=c.strength
        self.rows=[];self.decisions=0

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        width=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:width],e,a,"cuda")
        gid=q[:,0].long();who=q[:,1].long();clock=q[:,4].long()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("search disabled")
        own=self.seat[gid]==who
        lane=2*gid+who
        p=self.base
        raw,h,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=h
        pick=raw.masked_fill(pad,-torch.inf).argmax(1)
        pin=torch.full_like(pick,-1)
        new=own&(clock==0)&(self.opening[gid]<0)
        self.opening[gid[new]]=pick[new]
        use=torch.where(own&(clock>0)&(q[:,3]>1))[0]
        if len(use):
            self.decisions+=len(use)
            side=slab[:,width:width+24*(e+a)].view(len(gid),e+a,24).to("cuda")[use]
            address=slab[:,width+24*(e+a):].view(len(gid),a,2).to("cuda")[use].long()
            uses=address[:,:,0];receipt=address[:,0,1]
            main=(receipt&(1<<20))!=0
            count=len(use)
            i=gid[use];key=lane[use];t=clock[use];ar=i%8
            row=torch.arange(len(i),device=gid.device)
            mask=pad[use];hand=ep[use];choices=y[use]
            student,_=p.actor.public_actions(ctx[use],choices,legal_pad_mask=mask,with_pairs=False,
                            global_vec=g[use],entity_feats=x[use],entity_pad_mask=hand)
            scores,cache=p.program.propose(key,t,g[use],x[use],choices,side,mask,hand,student.to(raw.dtype))
            slot=visible(g[use],x[use],hand)
            objects=hand_tokens(x[use],slot)
            pred,age,role,together,pair=self.graph(g[use],ctx[use],objects,slot,choices)
            short=scores+(ar%2)[:,None]*4.*torch.tanh(pred[:,:,3]/4.)
            base=short.masked_fill(mask,-1.e4).argmax(1)
            initial=uses[row,base]
            current=(initial[:,None]&self.bits)>0
            # Rank potential partners using predicted co-use in the same
            # turn, in either order, or in a shared transaction. No action
            # class, object type, price, deck, engine ID or HP threshold.
            link=pair.softmax(-1)
            affinity=link[:,:,:,3]+link[:,:,:,6]+link[:,:,:,7]
            likelihood=(affinity*current[:,:,None]).amax(1)
            allow=(slot>=0)&~current
            high=likelihood.masked_fill(~allow,-1.)
            near=high.argmax(1)
            partner=self.bits[near]*(allow.any(1)&(current.sum(1)==1)).long()
            offered=initial|partner
            # Natural delays are hypotheses, not lessons. Intervene at most
            # once from the first eligible public menu after a sampled start.
            begin=main&(t>=self.start[i])&(self.clock[i]<0)&(initial>0)
            self.clock[i[begin]]=t[begin]
            held=receipt&1023
            now=torch.where(begin,offered,held)
            pin[use[begin]]=offered[begin]
            horizon=(ar//2-1).clamp_min(0)
            dt=t-self.clock[i]
            practice=main&(now>0)&(self.clock[i]>=0)&(dt>=0)&(dt<=horizon)
            phase=(horizon-dt).clamp(0,2)
            group=(now[:,None]&self.bits)>0
            if (group&practice[:,None]&(slot<0)).any():raise ValueError("hidden marker")
            _,shift=self.net(g[use],ctx[use],objects,slot,choices,group,phase)
            live=practice&(ar>=2)
            planned=short+self.coefficient*live[:,None]*shift
            act=planned.masked_fill(mask,-1.e4).argmax(1)
            p.program.apply(key,act,cache);pick[use]=act
            r=torch.where(practice|begin)[0]
            if len(r):
                active=uses[r,act[r]]
                record=torch.stack((i[r],t[r],dt[r],phase[r],begin[r],group[r].sum(1),base[r],act[r],
                      ((initial[r]&now[r])!=0),((active&now[r])!=0),now[r],active),1)
                self.rows.append(record.int().cpu().numpy())
        return torch.stack((pick,pin),1).int().cpu().numpy()

    def seal(self,root):
        h=np.concatenate(self.rows)
        gid,t,dt,phase,begin,number,base,picked,overlap,spent,mask,consume=h.T
        branch=gid%8
        if ((branch<2)&(base!=picked)).any():raise ValueError("control was changed")
        if len(np.unique(gid[begin>0]))!=int(begin.sum()):raise ValueError("multiple issue")
        def ids(condition):return np.unique(gid[condition])
        def count(keys):return np.bincount(keys%8,minlength=8).tolist()
        change=picked!=base
        early=ids((phase>0)&change&((overlap>0)&(spent==0)))
        late=ids((phase==0)&(dt>0)&(spent>0))
        both=np.intersect1d(early,late)
        path=root/"treaties.npz";np.savez_compressed(path,h=h)
        return dict(file=sha(path),decisions=self.decisions,issued=count(ids(begin>0)),multi=count(ids((begin>0)&(number>1))),
               changed=count(ids(change)),revised=count(ids((phase>0)&(spent>0))),
               premature_prevented=count(early),exercise=count(late),two_stage=count(both))

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    if c.count%544 or c.count<544:raise ValueError("unpaired")
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+78167)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    n=c.count*8;seats=np.repeat(seat,8)
    start=rng.integers(1,7,c.count)
    guide=c.out/"guide.bin"
    np.stack((seats,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist(),start=start.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=8,roots=c.count,
          actor=sha(c.direct),init=load(c.direct,"cpu")["provenance"]["init"],schema="anonymous-contract-1",
          hands="G81",lines=0,bank=bank.rules_hash,order=sha(c.order),interpreter=sha(c.interpreter),
          bridge=sha("wave.py"),runtime=sha(Path(__file__).with_name("public_bundle.py")),code=sha(__file__),
          strength=c.strength,factors=["none","same","one","two"],second_factor="learned closing on/off",
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json")))
    learner=Treaty(c,bank,seats,np.repeat(start,8))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("TREATY",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,report,
                    guide=guide,branches=8,details=True,reserve=True,basket=True,origin=True)
    hands=learner.opening.cpu().numpy().reshape(c.count,8)
    winner=result[:,1].reshape(c.count,8)
    ok=(winner!=-1).all(1)&(hands>=0).all(1)&(np.ptp(hands,1)==0)
    rows=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))[ok]
    stats=learner.seal(c.out)
    def versus(i,j):
        delta=rows[:,i]-rows[:,j]
        return dict(positive=int((delta>0).sum()),negative=int((delta<0).sum()),net=float(delta.sum()))
    stats["effects"]={f"{i}-{j}":versus(i,j) for i,j in ((1,0),(2,0),(3,1),(4,0),(5,1),(6,0),(7,1),(4,2),(5,3),(6,2),(7,3))}
    save(c.out/"summary.json",dict(deals=c.count,complete=int(ok.sum()),pairs=int(ok.sum()),
        unknown=int((winner==-1).sum()),mismatched=int((np.ptp(hands,1)!=0).sum()),
        receipt=sha(c.out/"arena/games.jsonl"),winpoints=rows.sum(0).tolist(),timing=t,trajectory=stats))
    print("SEALED",int(ok.sum()),rows.sum(0).tolist(),stats,flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","order","interpreter"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--strength",type=float,default=1.)
    run(p.parse_args())
