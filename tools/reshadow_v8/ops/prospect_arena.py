"""Cross an identical natural decision with independent public projections.

Two physical arms are compared under a common natural opening. All other
lanes are probes, not additional observations of actual utility. A probe
never sees the physical opponent's neural memory or exports a training
label. The physical result is never passed back through the proposal pipe.
"""
from pathlib import Path
import argparse,json
from collections import Counter
import numpy as np
import torch
from wave import save,sha,game_stream,inputs,direct,load_v8_checkpoint,verify_rule_compatibility,V8RuleBank,semantics
from temporal_options import load_continuation,advance_history
from frontier import Replay


class Probe:
    def __init__(self,c,student,base,seats):
        self.opt=c;self.net=student;self.actor=base
        self.focus=torch.tensor(seats,device="cuda")
        n=c.roots*c.branches
        self.mem=torch.zeros(2*n,base.cfg.d_model,device="cuda")
        self.h=torch.zeros(n,192,device="cuda")
        r=np.random.default_rng(c.seed+3311)
        self.start=torch.tensor(r.integers(1,18,c.roots),device="cuda")
        self.replay=Replay()
        self.ledger=[]
        self.cast=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.decoder=None
        if c.lifetimes:
            if c.styles:raise ValueError("cannot inspect two interventions at once")
            self.start=torch.tensor(r.integers(3,13,c.roots),device="cuda")
            self.wait=torch.tensor(r.integers(4,12,c.roots),device="cuda")
            self.power=torch.tensor(r.uniform(.6,1.5,c.roots),dtype=torch.float,device="cuda")
        if c.styles:
            from strategy_vocabulary import Vocabulary
            v=torch.load(c.styles,map_location="cuda",weights_only=True)
            if v["parent"]!=sha(c.options):raise ValueError("incorrect style model")
            self.decoder=Vocabulary(v["width"],v["codes"]).cuda()
            self.decoder.load_state_dict(v["state"]);self.decoder.eval()
            self.code=torch.tensor(r.permutation(c.roots)%v["codes"],device="cuda")
            self.start.fill_(1)
            self.commit=torch.full((n,),-1,dtype=torch.long,device="cuda")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        i=q[:,0].long();arm=i%self.opt.branches;opening=i//self.opt.branches
        player=q[:,1].long();key=2*i+player
        logits,m,_=direct(self.actor,g,x,y,ep,pad,self.mem[key])
        self.mem[key]=m
        base=logits.masked_fill(pad,-torch.inf).argmax(1)
        own=self.focus[opening]==player
        original=base
        offer=(q[:,6]>=self.start[opening])&own&~self.cast[i]&(q[:,3]>1)
        d=slab[:,end:].view(len(q),e+a,24)
        de=d.to("cuda")
        obj=torch.cat((x,de[:,:e]),2).half().float()
        action=torch.cat((y,de[:,e:]),2).half().float()
        prior=self.h[i];global_state=g.half().float()
        follow=(arm%2==1)&self.cast[i]&own&(q[:,3]>1) if self.decoder is not None else torch.zeros_like(offer)
        ids=torch.nonzero(offer|follow,as_tuple=True)[0]
        other=torch.full_like(base,-1)
        if len(ids):
            args=(global_state[ids],obj[ids],action[ids],ep[ids],pad[ids],base[ids],prior[ids])
            if self.decoder is None:
                score,_,destination=self.net.predict(*args)
                if self.opt.lifetimes:
                    # Seek a genuine difference in the predicted future,
                    # irrespective of WHICH direction or role is preferable.
                    # A predicted object transfer is never itself a reward.
                    rows=torch.arange(len(ids),device=i.device)
                    old=base[ids]
                    prob=destination.softmax(-1)
                    hand=(obj[ids,:,0]>0)&(obj[ids,:,1]>0)&~ep[ids]
                    disagreement=(prob-prob[rows,old,None]).abs().sum(3)
                    distance=(disagreement*hand[:,None]).sum(2)
                    desc=action[ids,:,172:]
                    outcomes=(desc-desc[rows,old,None]).square().sum(2).sqrt()
                    same=(y[ids,:,12]==y[ids,old,12][:,None])&(y[ids,:,12]>0)
                    diversity=distance+.75*same.float()*outcomes
                    shift=(score-score.gather(1,old[:,None])).clamp(-4,4)
                    novelty=diversity.masked_fill(pad[ids],-1e4)
                    interesting=novelty.amax(1)>=self.power[opening[ids]]
                    deadline=q[ids,6]>=self.start[opening[ids]]+self.wait[opening[ids]]
                    offer[ids]&=(interesting|deadline)
                    score=(shift+3.0*novelty).masked_fill(pad[ids],-1e4)
            else:
                features=self.net.predict(*args,embedding=True)
                if self.opt.tournament:
                    possibilities=self.decoder.tournament(features,args[0],args[-2],args[4])
                    value,style=possibilities.amax(2).max(1)
                    chosen=torch.where(follow[ids],self.commit[i[ids]],style)
                    adopt=offer[ids]&(value>0)
                    self.commit[i[ids][adopt]]=style[adopt]
                    score=possibilities[torch.arange(len(ids),device=i.device),chosen]
                    score=score.scatter(1,args[-2][:,None],0.)
                else:
                    score=self.decoder(features,args[0],self.code[opening[ids]],args[-2],args[4])
            diff=score-score.gather(1,base[ids,None])
            gain,k=diff.scatter(1,base[ids,None],-1e4).max(1)
            if self.decoder is not None:
                # Both treatment and counterfactual continue their committed
                # policy; only the initial actual disagreement opens a pair.
                adopt=k[follow[ids]&(gain>0)]
                use=ids[follow[ids]&(gain>0)]
                # Keep the pristine prediction for behavioral attribution.
                base=base.clone()
                base[use]=adopt
                offer[ids]&=(gain>0)
            keep=offer[ids]
            other[ids[keep]]=k[keep]
            if ((arm[ids]==0).any()):
                self.ledger.append(torch.stack((opening[ids][keep],arm[ids][keep],gain[keep]),1).cpu().numpy())
        actual=torch.where(offer&(arm%2==1),other,base)
        self.cast[i]|=offer
        # Reset the other seat's latent memory at the public fork. It saw
        # private observations on the real prefix and is not admissible in
        # a simulated future. Only the owner may inherit its own history.
        imagined=offer&(arm>=2)
        self.mem[2*i[imagined]+1-player[imagined]]=0
        rows=torch.arange(len(g),device=i.device)
        self.h[i]=torch.where((own&(q[:,3]>1))[:,None],
             advance_history(prior,global_state,action[rows,actual],action[rows,original]),prior)
        b=self.opt.branches
        clean=head[:,:5].copy();clean[:,0]=2*(clean[:,0]//b)+clean[:,0]%b
        picks=torch.stack((actual,original,base,other),1).int().cpu().numpy()
        self.replay.append(clean,slab[:,:end],e,picks[:,0],picks[:,1],
             (own&(arm<2)).cpu().numpy(),d,picks[:,1])
        return picks[:,2:]


def run(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    actor,author=load_v8_checkpoint(c.init,"cuda")
    verify_rule_compatibility(bank,None,ckpt_meta=author)
    net,meta=load_continuation(c.options,"cuda")
    if sha(c.init)!=meta["reference"] or meta["architecture"]!="anonymous-flow-v1":
        raise ValueError("public actor")
    n,b=c.roots,c.branches
    i=np.arange(n)
    seats=(np.random.default_rng(c.seed+77).permutation(272)[i%272]+i//272)%2
    policy=Probe(c,net.eval(),actor.eval(),seats)
    programs=dict(seat=seats.tolist(),start=policy.start.cpu().tolist())
    if c.styles and not c.tournament:programs["code"]=policy.code.cpu().tolist()
    save(root/"programs.json",programs)
    cfg=root/"guide.bin"
    np.stack((np.repeat(seats,b),np.zeros(n*b),np.zeros(n*b),np.full(n*b,255)),1).astype('uint8').tofile(cfg)
    table=root/"semantics.bin";semantics(table,bank)
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=2,world_branches=b,
        bank=bank.rules_hash,actor=sha(c.init),options=sha(c.options),styles=sha(c.styles) if c.styles else None,guide=sha(cfg),programs=sha(root/"programs.json"),
        shared_search=True,extended=True,acquisition="flow-contrast" if c.lifetimes else "public-tournament" if c.tournament else "style" if c.styles else "single",code=sha(__file__),engine=sha("bin/DeckSearch.dll"),
        scope="two actual trajectories; independent hypothetical worlds never enter training labels"))
    def progress(o,steps,done,total,seconds,phase="collect"):
        physical=(o[:,0]>=0)&(o[:,0]%b<2)
        save(c.job/"public.json",dict(phase=phase,generation=6,roots=done,requested=total,
            games=int(physical.sum()),steps=steps,unknown=int(((o[:,1]==-1)&physical).sum()),workers=c.workers))
        print(phase,done,total,"physical",int(physical.sum()),"elapsed",round(seconds,2),flush=True)
    results,t=game_stream(root/"arena",bank,table,c.seed,n,c.lanes,c.workers,"prospective",policy,
              progress,branches=b,guide=cfg,details=True)
    records=sorted(map(json.loads,(root/"arena/games.jsonl").open()),key=lambda a:a["id"])
    scores=np.zeros((n,2),np.int8);valid=np.zeros((n,2),bool)
    stats=Counter();report=[]
    committed=policy.commit.cpu().numpy().reshape(n,b) if c.tournament else None
    if committed is not None:np.save(root/"committed.npy",committed,allow_pickle=False)
    for ix in range(n):
        group=records[ix*b:(ix+1)*b]
        if any(row["model_only"]!=(j>=2) for j,row in enumerate(group)):raise ValueError("probe identity")
        p=group[0].get("prospect")
        if committed is not None and (np.ptp(committed[ix])!=0 or ((committed[ix,0]<0)!=(p is None))):
            stats["code_drift"]+=1;continue
        if any(row.get("prospect")!=p for row in group):
            stats["unaligned"]+=1;continue
        real=group[:2]
        if not all(row["known"] for row in real):stats["physical_unknown"]+=1;continue
        def score(row):return 0 if row["winner"]==-2 else (1 if row["winner"]==seats[ix] else -1)
        A,B=map(score,real)
        if p is None and A!=B:stats["unplanned_drift"]+=1;continue
        scores[ix]=[A,B];valid[ix]=True
        stats["physical_complete"]+=2;stats["control_wins"]+=int(A>0);stats["alt_wins"]+=int(B>0)
        if p is None:stats["not_triggered"]+=1;continue
        stats["opportunities"]+=1
        if A!=B:stats["physical_gain" if B>A else "physical_harm"]+=1
        votes=[]
        for pair in range(2,b,2):
            x,y=group[pair:pair+2]
            if x["known"] and y["known"]:votes.append(score(y)-score(x))
        complete=len(votes)==(b-2)//2
        stats["forecast_complete"]+=int(complete)
        accept=bool(complete and sum(votes)>0 and min(votes)>=0)
        strict=bool(accept and sum(z>0 for z in votes)>=2)
        for flag,name in ((accept,"screen"),(strict,"strict")):
            if flag:
                stats[name]+=1
                stats[name+("_gain" if B>A else "_harm" if B<A else "_same")]+=1
        report.append(dict(opening=ix,choice_index=p["eligible"],turn=p["turn"],votes=votes,
                     physical=[A,B],accept=accept,strict=strict))
    save(root/"votes.json",report)
    if policy.ledger:np.save(root/"margins.npy",np.concatenate(policy.ledger),allow_pickle=False)
    np.savez(root/"returns.npz",valid=valid,retain=valid,score=scores)
    count=policy.replay.seal(root/"actions.npy.gz",valid.ravel())
    summary=dict(stats=stats,roots=n,games=2*n,simulated_lanes=n*(b-2),saved_rows=count,
        archive=sha(root/"actions.npy.gz"),returns=sha(root/"returns.npz"),receipt=sha(root/"arena/games.jsonl"),
        seconds=t["seconds"],scope="training only; projected votes do not count as physical results")
    save(root/"summary.json",summary)
    print("SEALED",stats,flush=True)
    progress(results,t["rows"],n*b,n*b,t["seconds"],"done")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for f in ("job","out","bank","init","options"):p.add_argument("--"+f,type=Path,required=True)
    for f,d in (("workers",8),("lanes",192),("roots",544),("branches",8),("seed",4076201)):
        p.add_argument("--"+f,type=int,default=d)
    p.add_argument("--lifetimes",action="store_true")
    p.add_argument("--tournament",action="store_true")
    p.add_argument("--styles",type=Path)
    c=p.parse_args()
    if c.tournament and not c.styles:raise ValueError("vocabulary required")
    if c.roots%544 or c.branches<4 or c.branches%2:raise ValueError("grid")
    run(c)

