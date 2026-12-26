"""Learn when to spend the public planner's one consultation in a turn.

The supervised event is a declined offer followed by another elective
play in that turn. Only prefix information is available at inference.
The paired trial spends at most one vote per game, at the first disagreement
between the immediate policy and the learned delay. No second chance if
the late offer fails to materialize.
"""
import argparse
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from commit_policy import CommitNet, features, data
from wave import sha, save, V8RuleBank
from program_student import CAPSULE


def outcomes(path):
    # data() authenticates the training stream and keeps original row order.
    with np.load(path/"playbook.npz", allow_pickle=False) as z:
        h=z["h"]
        chosen=h[:,3].cumsum()-h[:,3]+h[:,4]
        use=z["y"][chosen,0]>0
        declined=(h[:,7]>0)&(z["ballot"][:,0]==0)
        n=len(z["outcome"])
    if (path/"reference.npz").exists():
        with np.load(path/"reference.npz",allow_pickle=False) as ref:
            use &= ref["closed"]==0
    last=np.full(n,-1,int)
    later=np.zeros(len(h),bool)
    for i in range(len(h)-1,-1,-1):
        j,t=h[i,:2]
        later[i]=last[j]==t
        if use[i] and not h[i,11]:
            last[j]=t
    asked=h[:,7]>0
    return np.stack((declined[asked],later[asked]),1)


def train(c):
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    torch.manual_seed(c.seed)
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("high")
    x, aux, records=data(c.inputs,bank)
    flags=torch.from_numpy(np.concatenate([outcomes(path) for path in c.inputs])).cuda()
    target=flags.all(1)
    hold=aux[-1]
    fit=torch.where(~hold)[0]
    spec=dict(code=sha(__file__),base=CAPSULE,width=96,inputs=records,seed=c.seed,
              steps=240,threshold=.55,rules=bank.rules_hash,encoder=sha(Path(__file__).with_name("commit_policy.py")))
    save(c.out/"protocol.json",spec)
    states=[]
    outputs=[]
    for _ in range(2):
        net=CommitNet(spec["width"]).cuda()
        opt=torch.optim.AdamW(net.parameters(),lr=.0006,weight_decay=.02,fused=True)
        for _ in range(spec["steps"]):
            idx=fit[torch.randint(len(fit),(192,),device="cuda")]
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                logit=net(*(item[idx] for item in x))[0]
                loss=F.binary_cross_entropy_with_logits(logit,target[idx].float())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
            opt.step()
        states.append(net.state_dict())
        with torch.inference_mode():
            outputs.append(net.eval()(*(item[hold] for item in x))[0].sigmoid())
    row=flags[hold]
    selected=torch.stack(outputs).mean(0)>=spec["threshold"]
    report=dict(held=len(row),targets=int(row.all(1).sum()),wait=int(selected.sum()),
                correct=int(row[selected].all(1).sum()),missed_adoption=int((~row[selected,0]).sum()))
    torch.save(dict(spec=spec,states=states),c.out/"timing.pt")
    save(c.out/"summary.json",dict(spec=spec,calibration=report,model=sha(c.out/"timing.pt")))
    print("WINDOW",report,flush=True)


class TimingTrial:
    def __init__(self,path,bank,active,n):
        ck=torch.load(path,map_location="cuda",weights_only=True)
        s=ck["spec"]
        if (s["rules"]!=bank.rules_hash or s["base"]!=CAPSULE or s["code"]!=sha(__file__) or
                s["encoder"]!=sha(Path(__file__).with_name("commit_policy.py"))):
            raise ValueError("timing contract")
        self.nets=[]
        for w in ck["states"]:
            net=CommitNet(s["width"]).cuda()
            net.load_state_dict(w)
            self.nets.append(net.eval())
        self.cut=s["threshold"]
        self.active=active
        self.late=torch.zeros(n,dtype=torch.bool,device="cuda")
        self.late[torch.as_tensor(active,device="cuda")]=True
        self.turn=torch.full((n,),-1,dtype=torch.long,device="cuda")
        self.last=self.turn.clone()
        self.used=torch.zeros_like(self.late)
        self.offer=torch.full((n,2),-1,device="cuda",dtype=torch.long)

    def schedule(self,j,t,base,proposed,g,actor,x,y,extra,ep,pad,scores):
        ix=torch.where(proposed>=0)[0]
        if not len(ix):return proposed
        keys=j[ix]
        first=(self.turn[keys]<0)&(self.last[keys]!=t[ix])
        waiting=(self.turn[keys]==t[ix])&self.late[keys]&~self.used[keys]
        self.last[keys]=t[ix]
        take=waiting.clone()
        test=torch.where(first)[0]
        if len(test):
            k=ix[test]
            pair=torch.stack((base[k],proposed[k]),1)
            state=features(g[k],actor[k],x[k],y[k],extra[k],ep[k],pad[k],scores[k],pair)
            predict=torch.stack([net(*state)[0].sigmoid() for net in self.nets]).mean(0)
            use=predict>=self.cut
            chosen=keys[test[use]]
            self.turn[chosen]=t[k[use]]
            self.offer[chosen]=pair[use]
            take[test[use]]=~self.late[chosen]
        self.used[keys[take]]=True
        proposed[ix[~take]]=-1
        return proposed

    def seal(self,root,counts,tape):
        a=self.active
        b=a^1
        turns=self.turn.cpu().numpy()
        pairs=self.offer.cpu().numpy()
        if (not np.array_equal(turns[a],turns[b]) or not np.array_equal(pairs[a],pairs[b]) or
                not np.array_equal(counts,self.used.cpu().numpy()) or np.any(counts[a]>counts[b]) or
                not np.array_equal(counts[b],turns[b]>0)):
            raise ValueError("unmatched timing disagreement")
        # No actions should differ before the earlier ballot is reached.
        prefix=[[] for _ in turns]
        for k,t,ref,play,alt,*_ in tape:
            if turns[k]>0 and t<=turns[k]:
                prefix[k].append((int(t),int(ref),int(play),int(alt)))
        for i in b[counts[b]>0]:
            q=next(n for n,r in enumerate(prefix[i]) if r[-1]>=0)
            if prefix[i][:q]!=prefix[i^1][:q] or prefix[i][q][:3]!=prefix[i^1][q][:3]:
                raise ValueError("earlier trajectory changed")
        path=root/"timing.npz"
        np.savez_compressed(path,turn=turns,first=pairs,votes=counts)
        return dict(file=sha(path),early=int(counts[b].sum()),late=int(counts[a].sum()),
                    expired=int((counts[b]-counts[a]).sum()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("bank","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--inputs",type=Path,nargs="+",required=True)
    p.add_argument("--seed",type=int,required=True)
    train(p.parse_args())
