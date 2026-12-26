"""R88b. Predict decision timing from measured continuations. Anonymous
public operation families share observations. Only actual game outcomes
price the change. No card, deck or rule-specific score appears here.
The challenger may decline a proposal, never retry after a refusal.
"""
import argparse
from pathlib import Path
import numpy as np
import torch
from wave import sha,save
from neural_duel import Match,run
from tournament_match import Selector,Contest,VERSION,encode_act,encode_state,read

REV="measured-opportunity-insurance-88b"
def timing(h,x):
    # Estimate how each *anonymous* move family changes the time to the
    # next decision. Score only observations on the two actual paths.
    # A missing endpoint is a separate category, never 'next turn'.
    lane=h[:,0];step=h[:,2]
    perm=np.lexsort((step,lane))
    if len(perm)!=len(np.unique(np.stack((lane,step),1),axis=0)):
        raise ValueError("duplicate decision")
    p=perm[:-1];q=perm[1:]
    valid=lane[p]==lane[q];p=p[valid];q=q[valid]
    next_step=np.full(len(h),-1,np.int64);next_step[p]=q
    first=perm[np.r_[True,lane[perm][1:]!=lane[perm][:-1]]]
    if np.any(x[first,412:420].sum(1)!=1):raise ValueError("unknown primary family")
    family=x[first,412:420].argmax(1);s=next_step[first]
    after=np.where(s<0,2,(h[s,1]>h[first,1]).astype(int))
    totals=np.ones((8,3),np.int64)
    np.add.at(totals,(family,after),1)
    # A type can share the posterior of another only if it has the same
    # dominant actual clock. Type-specific payoff does not set the class.
    return totals.argmax(1),totals

def exposure(table,s,left,right):
    return table[left[:,:8].argmax(1)]*3+table[right[:,:8].argmax(1)]

def infer(groups,gain):
    # A symmetric prior of two decisive observations in each direction.
    # A tied real game pair supplies no directional observation.
    pos=np.bincount(groups,np.maximum(0.,gain),minlength=9)
    neg=np.bincount(groups,np.maximum(0.,-gain),minlength=9)
    n=np.bincount(groups,minlength=9)
    x=pos+2.;y=neg+2.
    p=x/(x+y)
    sd=np.sqrt(p*(1.-p)/(x+y+1.))
    return p+.75*sd>=.5,dict(size=n.tolist(),good=pos.tolist(),bad=neg.tolist(),
                                average=p.tolist(),spread=sd.tolist())

def price(c):
    p=c.source;d=read(p/"protocol.json");s=read(p/"summary.json")
    if (d["split"]!="train" or d["version"]!="public-tournament-duel-86" or d["solver"] or
        d["seed"]==c.seed or s["complete"]!=d["count"] or s["unknown"] or
        s["mulligan_difference"] or s["unchanged_mismatch"] or s["multiturn"]["pairs"]
        or s["receipt"]!=sha(p/"arena/games.jsonl") or s["tape"]["file"]!=sha(p/"realized.npz")
        or d["actor"]!=sha(c.direct) or d["finish"]!=sha(c.finish) or d["effects"]!=sha(c.encoder)
        or d["market"]!=sha(Path(__file__).with_name("tournament_match.py"))
        or d["weights"]!=sha(c.candidate)):raise ValueError("unmatched exposure cohort")
    with np.load(p/"realized.npz",allow_pickle=False) as f:
        h=f["h"];j=h[:,3]!=h[:,4];all_rows=f["observed"];x=all_rows[j];v=f["score"];lane=f["lane"]
    if (not np.array_equal(h[j,0],lane) or x.shape!=(s["edits"],604) or len(np.unique(lane))!=len(v)
        or np.any(h[j,5]) or s["edits"]!=s["touched"]):raise ValueError("not one intervention")
    u=torch.as_tensor(x,device="cuda",dtype=torch.float32)
    table,obs=timing(h,all_rows)
    g=exposure(torch.as_tensor(table,device="cuda"),u[:,:222],u[:,222:412],u[:,412:602]).cpu().numpy()
    gain=v[:,1]-v[:,0]
    if gain.sum()!=s["all_effect"]["net"]:raise ValueError("missing treatment")
    mask,audit=infer(g,gain)
    folds=(lane//2)%5;sieve=np.ones(len(g),bool)
    for i in range(5):
        use=folds!=i
        learned,_=infer(g[use],gain[use])
        sieve[~use]=learned[g[~use]]
    return dict(version=REV,source=sha(p/"summary.json"),training=d["seed"],encoder=sha(c.encoder),
        market=sha(c.candidate),algorithm=sha(__file__),admit=mask.tolist(),clock=table.tolist(),frequency=obs.tolist(),counts=audit,roots=len(g),
        diagnostic=dict(raw=float(gain.sum()),n=int(sieve.sum()),cross=float(gain[sieve].sum()),
            mass=float(np.linalg.norm(gain[sieve])),boundary="post hoc training diagnostics only"))

class Insured(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,active,rivals)
        self.public_extra=True;self.record=False;self.bid=Selector(c,bank)
        if c.mode=="collect":
            cost=price(c)
            print("MEASURED",cost["frequency"],cost["clock"],cost["counts"]["size"],cost["counts"]["good"],cost["counts"]["bad"],flush=True)
            if not any(cost["admit"]) or not any(not b for b in cost["admit"]):
                raise ValueError("clock proposed no distinct policy")
            print("CLOCK",cost["diagnostic"],flush=True)
            self.training_data=self.receipt
            self.record_cost=True
        else:
            cost=read(c.qualifier/"insurance.json");z=read(c.qualifier/"summary.json")
            if (cost["version"]!=REV or cost["encoder"]!=sha(c.encoder) or cost["market"]!=sha(c.candidate)
                or cost["algorithm"]!=sha(__file__) or sha(c.qualifier/"insurance.json")!=z["tape"]["cost"]
                or c.seed==cost["training"]):raise ValueError("wrong insurance")
            self.record_cost=False
        save(c.out/"insurance.json",cost)
        self.clock=torch.tensor(cost["clock"],device="cuda")
        self.mask=torch.tensor(cost["admit"],device="cuda",dtype=torch.bool)
        self.probes=[]
    def advance_pair(self,pack,uid,t,locked):
        b,proposed,past,role,price=Contest.advance_pair(self,pack,uid,t,locked)
        j=torch.where(proposed!=b)[0]
        if len(j):
            ctx,x,y,ep,pad,_,_=pack;e=x.shape[1];extra=self.semantics[j].half().float()
            s=encode_state(ctx[j,:16],torch.cat((x[j],extra[:,:e]),2),ep[j])
            ops=encode_act(torch.cat((y[j],extra[:,e:]),2))
            r=torch.arange(len(j),device=b.device)
            g=exposure(self.clock,s,ops[r,b[j]],ops[r,proposed[j]])
            ok=self.mask[g]
            if self.record_cost:
                self.probes.append(torch.stack((uid[j],t[j],b[j],proposed[j],g,ok),1).int().cpu().numpy())
            proposed[j[~ok]]=b[j[~ok]]
        return b,proposed,past,role,price
    def receipt(self,root,games,ctrl,play,seat):
        probes=np.concatenate(self.probes)
        ids=probes[:,0];slot=ids//2
        if not np.array_equal(ids,play[slot]) or len(ids)!=len(set(ids)):raise ValueError("repeated bid")
        outcomes=games[np.stack((ctrl[slot],ids),1),1]
        y=np.where(outcomes==-2,.5,(outcomes==seat[slot,None]).astype("f"))
        taken=probes[:,5]>0
        if np.any(y[~taken,0]!=y[~taken,1]) or int(self.edits.sum())!=int(taken.sum()):
            raise ValueError("vetoed game changed")
        p=root/"decisions.npz"
        np.savez_compressed(p,bids=probes,scores=y)
        return dict(cost=sha(root/"insurance.json"),record=sha(p),n=len(ids),
                    admitted=int(taken.sum()),veto=int((~taken).sum()))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","encoder"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--qualifier",type=Path);p.add_argument("--source",type=Path)
    p.add_argument("--mode",choices=("collect","direct"),required=True)
    c=p.parse_args()
    c.public_futures=True;c.expected=VERSION;c.variant=REV
    c.scope="E260 with a single agreement priced by lost opportunity; zero search in both seats"
    c.manifest=dict(insured=sha(__file__),market=sha(Path(__file__).with_name("tournament_match.py")),
                    effects=sha(c.encoder),tournament=sha(Path(__file__).with_name("effect_tournament.py")))
    if c.mode=="direct":
        if c.source or not c.qualifier:raise ValueError("held separation")
        r=read(c.qualifier/"protocol.json")
        if r["version"]!=REV or any(r[k]!=v for k,v in c.manifest.items()):raise ValueError("changed policy")
    run(c,Insured)
