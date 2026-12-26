"""Execute one neural intervention after estimating paired outcomes."""
from pathlib import Path
import argparse
import numpy as np
import torch
from certificate_value import Certificate,nominate
from intervention_value import VERSION,Potential,price
from neural_duel import Match,run,read,sha


class JointActor(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        bundle=torch.load(c.candidate,map_location="cpu",weights_only=True)
        base=bundle["proposal"]
        if (bundle["version"]!=VERSION or bundle["driver"]!=c.manifest["valuation"] or
            base["driver"]!=c.manifest["nomination"] or base["clock"]!=c.manifest["clock"] or
            any(m["bank"]!=bank.rules_hash or m["actor"]!=sha(c.direct) or m["finish"]!=sha(c.finish)
                or m["seed"]==c.seed for m in bundle["inputs"])):
            raise ValueError("student provenance")
        self.proposal=Certificate(base["width"])
        self.proposal.load_state_dict(base["state"])
        self.proposal.cuda().eval()
        self.models_of_effect=[]
        for state in bundle["states"]:
            m=Potential(bundle["width"])
            m.load_state_dict(state)
            self.models_of_effect.append(m.cuda().eval())
        self.cut=bundle["cut"]
        self.collect=c.mode=="collect"
        self.debates=[]
        if self.collect:self.training_data=self.save_decisions

    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,_=pack
        past=self.past[uid].clone()
        act=base.clone()
        confidence=torch.zeros(len(uid),device=uid.device)
        ready=(self.arm[uid]>0)&(past[:,0]==0)&(y[:,0,0]>=0)
        k=torch.where(ready)[0]
        if len(k):
            p,now=self.proposal(ctx[k,:15],x[k],y[k],ep[k],pad[k])
            alt,edge=nominate(p,now,pad[k],base[k])
            ok=torch.where(edge>=.015)[0]
            if len(ok):
                v=k[ok]
                params=(ctx[v,:15],x[v],y[v],ep[v],pad[v],base[v],alt[ok],p[ok],now[ok])
                votes=torch.stack([price(m(*params)[2])[0] for m in self.models_of_effect])
                value=votes.mean(0)-votes.std(0,unbiased=False)
                change=value>=self.cut
                if self.collect:
                    legs=v[change]
                    h=torch.stack((uid[legs],t[legs],self.seen[uid[legs]],base[legs],alt[ok[change]],
                                   locked[legs],(~ep[legs]).sum(1),(~pad[legs]).sum(1)),1)
                    self.debates.append((h.int().cpu().numpy(),ctx[legs,:16].half().cpu().numpy(),
                       x[legs][~ep[legs]].half().cpu().numpy(),y[legs][~pad[legs]].half().cpu().numpy(),
                       votes[:,change].T.cpu().numpy()))
                act[v[change]]=alt[ok[change]]
                past[v[change],0]=1.
                confidence[v]=value
        return base,act,past,torch.full_like(t,2),confidence

    def save_decisions(self,root,games,ctrl,play,seat):
        if not self.debates:return dict(rows=0)
        h,g,x,y,q=(np.concatenate(z) for z in zip(*self.debates))
        pair=h[:,0]//2
        if len(set(pair))!=len(pair) or not np.array_equal(h[:,0],play[pair]):
            raise ValueError("only one accepted intervention per pair")
        win=games[np.stack((ctrl[pair],play[pair]),1),1]
        score=np.where(win==-2,.5,(win==seat[pair,None]).astype("f"))
        f=root/"feedback.npz"
        np.savez_compressed(f,h=h,g=g,x=x,y=y,score=score,proposal=q)
        return dict(file=sha(f),rows=len(pair),expected_gain=float(q.mean(1).sum()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--qualifier",type=Path)
    c=p.parse_args()
    c.public_futures=True;c.expected=VERSION;c.variant="paired-outcomes-98"
    c.scope="One action from paired neural valuations. No simulations or solver observations."
    c.manifest=dict(executor=sha(__file__),valuation=sha(Path(__file__).with_name("intervention_value.py")),
        clock=sha(Path(__file__).with_name("time_policy.py")),nomination=sha(Path(__file__).with_name("certificate_value.py")))
    if c.mode=="direct":
        if not c.qualifier:raise ValueError("missing qualification")
        r=read(c.qualifier/"protocol.json")
        if r["version"]!=c.variant or any(r[k]!=v for k,v in c.manifest.items()):raise ValueError("policy drift")
    run(c,JointActor)
