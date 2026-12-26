"""R86: a causal handoff from multiway public-future comparisons to the
unassisted actor. Both actors use the same frozen parent. At most one
voluntary program per game, no search and no paired information in play.
Both physical continuations are recorded only for the training split.
"""
from pathlib import Path
import argparse
import torch
import numpy as np
from effect_tournament import VERSION,Branch,codec,bids,bridge,encode_state,encode_act,sha,read
from neural_duel import Match,run

class Selector:
    def __init__(self,c,bank):
        self.encoder,known=codec(c.encoder)
        w=torch.load(c.candidate,map_location="cpu",weights_only=True)
        if (known!=bank.rules_hash or w["bank"]!=known or not w["direct"] or
            w["encoder"]!=sha(c.encoder) or w["version"]!=VERSION or
            w["driver"]!=sha(Path(__file__).with_name("effect_tournament.py"))
            or w["meta"][0]["actor"]!=sha(c.direct) or w["meta"][0]["finish"]!=sha(c.finish)):
            raise ValueError("incorrect transition head")
        self.nets=[]
        for q in w["states"]:
            v=Branch(w["width"]);v.load_state_dict(q);self.nets.append(v.eval().cuda())
        self.cut=w["cut"]
        # The non-forecast twin is an independent veto, never a permission
        # to overrule a rejected decision. Neither sees the pilot's logits.
        r=c.candidate.parent/"restart.pt"
        s=read(c.candidate.parent/"summary.json")
        if sha(r)!=s["restart"]:raise ValueError("no plain twin")
        ref=torch.load(r,weights_only=True,map_location="cpu")["restart"][0]
        if ref["forecast"]:raise ValueError("self-vote")
        m=Branch(w["width"],False);m.load_state_dict(ref["state"]);self.peer=m.cuda().eval()
        self.contact=s["raw"]["selected"]["cut"]
    def choose(self,scene,ops,pad,base):
        # Gather only genuine alternatives. Process in compact pairs to
        # avoid expanding a big fusion menu to every sentence in the batch.
        avail=(~pad).clone();avail.scatter_(1,base[:,None],False)
        idx,alt=torch.where(avail)
        market=torch.full_like(pad,-torch.inf,dtype=torch.float32)
        check=market.clone()
        for offset in range(0,len(idx),4096):
            i=idx[offset:offset+4096];j=alt[offset:offset+4096]
            pair=torch.stack((ops[i,base[i]],ops[i,j]),1)
            x,a=bridge(self.encoder,scene[i],pair)
            d=torch.zeros((len(i),2),device=x.device,dtype=torch.long)
            ensemble=torch.stack([bids(v,x,a,d)[:,1] for v in self.nets])
            market[i,j]=ensemble.mean(0)-.5*ensemble.std(0,unbiased=False)
            check[i,j]=bids(self.peer,x,a,d)[:,1]
        high,move=market.max(1);raw,other=check.max(1)
        return move,high,raw,(move==other)&(high>=self.cut)&(raw>=self.contact)

class Contest(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.public_extra=True;self.bid=Selector(c,bank)
        self.tape=[];self.record=c.mode=="collect"
    def advance_pair(self,pack,uid,t,locked):
        ctx,x,y,ep,pad,base,lp=pack
        e=x.shape[1];extra=self.semantics.half().float()
        scene=encode_state(ctx[:,:16],torch.cat((x,extra[:,:e]),2),ep)
        a=encode_act(torch.cat((y,extra[:,e:]),2))
        act=base.clone();confidence=torch.zeros(len(uid),device=t.device)
        prior=self.past[uid].clone();raw=confidence.clone()
        evalmask=(self.arm[uid]>0)&~locked&(prior[:,0]==0)&(y[:,0,0]>=0)
        k=torch.where(evalmask)[0]
        if len(k):
            other,price,before,yes=self.bid.choose(scene[k],a[k],pad[k],base[k])
            act[k[yes]]=other[yes]
            prior[k[yes],0]=1.;confidence[k]=price;raw[k]=before
        if self.record:
            r=torch.arange(len(uid),device=uid.device)
            self.tape.append((torch.stack((uid,t,self.seen[uid],base,act,locked,evalmask),1).int().cpu().numpy(),
               torch.cat((scene,a[r,base],a[r,act],confidence[:,None],raw[:,None]),1).half().cpu().numpy()))
        return base,act,prior,torch.ones_like(uid),confidence
    def training_data(self,root,games,ctrl,play,seat):
        h,v=[np.concatenate(f) for f in zip(*self.tape)]
        j=np.flatnonzero(h[:,3]!=h[:,4]);lane=h[j,0];pair=lane//2
        if (not np.array_equal(lane,play[pair]) or len(np.unique(lane))!=len(lane) or np.any(h[j,5]) or
            not np.all(h[j,6]) or not np.isfinite(v).all() or v.shape[1]!=604):
            raise ValueError("noncausal handoff")
        start=np.full(len(games),-1,np.int32);start[lane]=h[j,2];start[lane^1]=h[j,2]
        probes=np.flatnonzero((start[h[:,0]]>=0)&(h[:,2]==start[h[:,0]]))
        if len(probes)!=2*len(j):raise ValueError("asymmetric query")
        co=probes[np.argsort(h[probes,0])].reshape(-1,2)
        if not (np.array_equal(h[co[:,0],1:4],h[co[:,1],1:4]) and
                np.array_equal(v[co[:,0],:412],v[co[:,1],:412])):
            raise ValueError("counterfactual was not a common public prefix")
        rr=games[np.stack((ctrl[pair],lane),1),1]
        payoff=np.where(rr==-2,.5,rr==seat[pair,None]).astype("f")
        keep=np.flatnonzero((start[h[:,0]]>=0)&(h[:,2]>=start[h[:,0]]))
        p=root/"realized.npz"
        np.savez_compressed(p,h=h[keep],observed=v[keep],lane=lane,score=payoff)
        return dict(first=len(j),episodes=len(keep),altered=int((payoff[:,0]!=payoff[:,1]).sum()),
                    file=sha(p),start=self.bid.cut,plain=self.bid.contact)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    p.add_argument("--encoder",type=Path,required=True)
    c=p.parse_args()
    c.public_futures=True;c.expected=VERSION;c.variant="public-tournament-duel-86"
    c.scope="First joint direct agreement under a locked close; both arms E260 otherwise, no engine search."
    c.manifest=dict(market=sha(__file__),effects=sha(c.encoder),
        vote=sha(Path(__file__).with_name("effect_tournament.py")))
    if c.mode=="direct":
        if not c.qualifier:raise ValueError("missing qualifier")
        r=read(c.qualifier/"protocol.json")
        if r["version"]!=c.variant or any(r[k]!=v for k,v in c.manifest.items()):
            raise ValueError("programme drift")
    run(c,Contest)
