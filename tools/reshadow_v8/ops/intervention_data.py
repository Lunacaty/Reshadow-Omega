"""Join sealed training-only interventions to public menus.

A solver success is not a reward. For each forced move store the solver's
trace length separately from what the real unassisted policy accomplished.
No observation after a decision is ever a feature of that decision.
"""
import gzip
import json
import numpy as np
import torch
from wave import sha


def read(path):
    return json.loads(path.read_bytes())


def resolution(path, seat):
    # Only the last public action's turn and perspective survive this pass.
    # Ignore card identities, deck labels, projected statistics and damage.
    end=np.full(len(seat)*2,-1,dtype="i4")
    with gzip.open(path,"rb") as f:
        for line in f:
            if b'"stamp":' not in line:continue
            row=json.loads(line).get("stamp")
            if row is None:continue
            game=row["i"]*2+row["lseat"]
            end[game]=row["turn"] if row["seat"]==seat[game//2] else 0
    if np.min(end)<0:raise ValueError("missing actual terminal")
    return end


def source(path,student,sink,partition,rng):
    d,s=read(path/"protocol.json"),read(path/"summary.json")
    if (d["split"]!="train" or s["complete"]!=d["count"] or s["unknown"]
            or s["unchanged_mismatch"] or s["mulligan_difference"]
            or s["receipt"]!=sha(path/"arena/games.jsonl") or d["assignment"]!=sha(path/"assignment.json")):
        raise ValueError("only complete matched training pairs are permitted")
    data=read(path/"assignment.json")
    seat,active,ctrl=(np.asarray(data[k]) for k in ("seat","active","base"))
    if d["version"]=="student-feedback-94":
        p=path/"feedback.npz"
        if d["weights"]!=student or s["tape"]["file"]!=sha(p):raise ValueError("feedback drift")
        with np.load(p,allow_pickle=False) as z:
            G,X,Y=(z[k] for k in ("g","x","y"))
            h=z["h"][:,[0,1,6,7,3,4]]
            score=z["score"]
        truth=np.full(len(Y),-1,dtype="i4")
    elif d["version"] in ("action-certificate-92","nomination-audit-96"):
        p,q=path/"packets.npz",path/"evidence.npz"
        if sha(p)!=s["tape"]["packets"] or sha(q)!=s["tape"]["outcomes"]:raise ValueError("proof drift")
        if d["version"]=="nomination-audit-96" and d["student"]!=student:raise ValueError("wrong proposal")
        with np.load(p,allow_pickle=False) as z, np.load(q,allow_pickle=False) as ev:
            G,X,Y=(z[k] for k in ("g","x","y"))
            h=z["h"][:,[0,2,3,4,5,7]]
            truth=ev["proof"].astype("i4")
            score=ev["score"][h[:,0]//2,::-1].copy()
            if d["version"]=="action-certificate-92":
                # A teacher selected the alternative using the answer.
                # Its unassisted control and per-action proof labels are
                # useful, but never use this biased sample to price a switch.
                h[:,5]=-1
    else:raise ValueError("unknown source")
    mode=d["version"]
    h=h.astype("i8")
    pair=h[:,0]//2
    if (len(h)!=len(G) or len(X)!=h[:,2].sum() or len(Y)!=h[:,3].sum() or
        not np.array_equal(active[pair],h[:,0]) or np.any(h[:,4]>=h[:,3]) or
        np.any(h[:,5]>=h[:,3]) or np.any(h[:,4]==h[:,5]) or np.any(h[:,4]<0)):
        raise ValueError("bad student menu")
    end=resolution(path/"arena/private_steps.jsonl.gz",seat)
    same_turn=(end[np.stack((ctrl[pair],active[pair]),1)]==h[:,1,None]) & (score==1)
    # soft targets for draws: 0 loss, 1 eventual win, 2 win now
    target=np.stack((1-score,score-same_turn,same_turn),2).astype("f")
    target[h[:,5]<0,1,:]=0.
    identified=h[:,5]>=0
    split=rng.permutation(d["count"])%8
    if mode=="action-certificate-92":split.fill(0)
    fold=split[pair]
    tag=dict(bank=d["bank"],actor=d["actor"],finish=d["finish"],seed=d["seed"],
             source=sha(p),receipt=s["receipt"],protocol=sha(path/"protocol.json"),mode=mode)
    np.savez_compressed(sink/(path.name+"-labels.npz"),h=h,targets=target,fold=fold)
    print("SOURCE",path.name,len(h),int(identified.sum()),"resolved",
          same_turn[identified].sum(0).tolist(),"train",int((fold<6).sum()),flush=True)
    return (h,G[:,:16],X,Y,truth,target,fold,np.full(len(h),partition)),tag


class Trials:
    def __init__(self,c,rng):
        chunks=[];self.origins=[]
        for j,path in enumerate(c.inputs):
            chunk,tag=source(path,sha(c.student),c.out,j,rng)
            self.origins.append(tag);chunks.append(chunk)
        if len({t["seed"] for t in self.origins})!=len(chunks):raise ValueError("reused chance stream")
        for attr in ["actor","finish","bank"]:
            if len({t[attr] for t in self.origins})!=1:raise ValueError("changed context")
        h,g,x,y,proof,truth,fold,source_id=(np.concatenate(s) for s in zip(*chunks))
        self.h,self.fold,self.truth,self.source_id=h,fold,truth,source_id
        self.diff=h[:,5]>=0
        self.train=np.flatnonzero(fold<6)
        self.live=np.flatnonzero((fold<6)&self.diff)
        self.g=torch.as_tensor(g,device="cuda")
        self.x=torch.as_tensor(x,device="cuda")
        self.y=torch.as_tensor(y,device="cuda")
        self.proof=torch.as_tensor(proof,device="cuda",dtype=torch.long)
        self.actual=torch.as_tensor(truth,device="cuda")
        self.H=torch.as_tensor(h,device="cuda")
        self.start=torch.as_tensor(h[:,2:4].cumsum(0)-h[:,2:4],device="cuda")

    def get(self,index):
        e,a=self.h[index,2:4].max(0)
        j=torch.as_tensor(index,device="cuda")
        h=self.H[j]
        def expand(width,k):
            ar=torch.arange(width,device="cuda")[None,:]
            pad=ar>=h[:,2+k,None]
            return (self.start[j,k,None]+ar).masked_fill(pad,0),pad
        xe,ep=expand(e,0);ya,pad=expand(a,1)
        alt=torch.where(h[:,5]>=0,h[:,5],h[:,4])
        return ((self.g[j,:15].float(),self.x[xe].float(),self.y[ya].float(),ep,pad,h[:,4],alt),
                self.proof[ya].masked_fill(pad,-1),self.actual[j])
