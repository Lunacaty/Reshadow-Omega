"""Latent episode interventions learned exclusively from matched game outcomes.

Extract low-rank directions of the *difference* between anonymous public
object-use profiles in winning and losing siblings. At runtime only the
model's own conditional distribution is available. Each sign pair uses
the same random direction and deal. No real card names, archetypes, named
patterns, board templates, future annotations or crafted rewards enter play.
"""
import argparse,gzip,json
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F
from frontier import collect,parser
from temporal_options import advance_history,load_continuation
from wave import save,sha


def library(labels,root,actor):
    book=json.loads((labels/"manifest.json").read_text())
    if book["version"]!="anonymous-lineage-v1":raise ValueError("lineage")
    out=[];seals=[]
    for v in book["receipts"]:
        path=root/v["group"]
        p=json.loads((path/"protocol.json").read_text())
        if p["split"]!="train" or p["actor"]!=actor:raise ValueError("incompatible actor")
        if (sha(path/"summary.json")!=v["source"] or sha(path/"actions.npy.gz")!=v["archive"]
              or sha(path/"returns.npz")!=json.loads((path/"summary.json").read_text())["returns"]):
            raise ValueError("source mismatch")
        targets=labels/(v["group"]+".npz")
        if sha(targets)!=v["labels"]:raise ValueError("slot receipt")
        with np.load(targets,allow_pickle=False) as f:
            use=f["use"].astype('i');later=f["delay"]>0
        with np.load(path/"returns.npz",allow_pickle=False) as f:
            good=f["retain"]&f["valid"];score=f["score"]
        with gzip.open(path/"actions.npy.gz","rb") as f:
            h=np.load(f,allow_pickle=False)
        k=np.where(use==1,0,use-1+3*later)
        tick=np.minimum(2,np.maximum(0,h[:,4]-1)//4)
        where=np.repeat(3*h[:,0]+tick,h[:,2])
        keep=use>0
        bins=np.bincount(7*where[keep]+k[keep],minlength=21*score.size).reshape(*score.shape,3,7)
        total=bins.sum(-1,keepdims=True)
        freq=bins/np.maximum(total,1)
        contrasts=[]
        for i in range(len(good)):
            win=(score[i]>0)&good[i];lose=(score[i]<0)&good[i]
            if not win.any() or not lose.any():continue
            # Compare phases actually seen in both arms only. Game length,
            # branch count and deck composition cannot define a direction.
            def profile(mask):
                observed=(total[i,mask]>0).sum(0)
                return freq[i,mask].sum(0)/np.maximum(observed,1),observed
            a,n=profile(win);b,m=profile(lose)
            contrast=(a-b)*((n>0)&(m>0))
            if np.linalg.norm(contrast)>.001:contrasts.append(contrast)
        if contrasts:out.extend(contrasts)
        seals.append(dict(cohort=v["group"],labels=v["labels"],contrast_count=len(contrasts)))
    if len(out)<100:raise ValueError("insufficient real contrasts")
    z=np.stack(out).reshape(-1,21)
    return z,seals


class Controller:
    extended=True
    shared_search=True
    def __init__(self,c):
        self.args=c
        self.net,self.meta=load_continuation(c.options,"cuda")
        if self.meta["architecture"]!="anonymous-flow-v1" or self.meta["reference"]!=sha(c.init):
            raise ValueError("wrong model")
        self.margin=torch.tensor(self.meta["calibration"]["threshold"],device="cuda")
        self.bank,self.receipts=library(c.labels,c.root,self.meta["reference"])

    def guide(self,d):
        c=self.args;n=c.roots*c.branches
        rng=np.random.default_rng(c.seed+3881)
        pos=np.arange(c.roots)
        d["seat"]=((rng.permutation(272)[pos%272]+pos//272)%2).tolist()
        self.focus=torch.tensor(d["seat"],device="cuda")
        self.hist=torch.zeros(n,192,device="cuda")
        mean=self.bank.mean(0)
        _,strength,basis=np.linalg.svd(self.bank-mean,full_matrices=False)
        record=np.zeros((c.roots,c.branches,21))
        record[:,2]=mean
        record[:,4]=basis[rng.choice(6,c.roots,p=strength[:6]/strength[:6].sum())]
        record[:,6]=self.bank[rng.integers(len(self.bank),size=c.roots)]
        record[:,3::2]=-record[:,2::2]
        self.codes=F.normalize(torch.as_tensor(record.reshape(n,3,7),device="cuda",dtype=torch.float),dim=-1)
        u=rng.uniform(.70,1.75,size=(c.roots,4)).repeat(2,1).reshape(-1)
        self.force=torch.as_tensor(u,device="cuda",dtype=torch.float)
        self.edits=torch.zeros(8,device="cuda",dtype=torch.long)
        self.signal=torch.zeros_like(self.edits)
        print("MODES",len(self.bank),strength[:6].round(3).tolist(),flush=True)
        return np.stack((np.repeat(d["seat"],c.branches),np.full(n,5),
                            np.full(n,c.budget),np.full(n,255)),1)

    def __call__(self,q,g,x,legal,ep,pad,logits,ctx,base,entities,effects):
        i=q[:,0].long();arm=i%8
        own=(q[:,1]==self.focus[i//8])&(q[:,3]>1)
        a=torch.cat((legal,effects),2).half().float()
        e=torch.cat((x,entities),2).half().float()
        h=self.hist[i]
        vg=g.half().float()
        z=(vg,e,a,ep,pad,base,h)
        rank,_,posterior=self.net.predict(*z)
        timing=self.net.expert(*z)[:,1]-self.margin[1]
        rows=torch.arange(len(g),device=q.device)
        anchor=rank-rank.gather(1,base[:,None])-self.margin[0]
        stage=((q[:,4].long()-1)//4).clamp(0,2)
        direction=self.codes[i,stage]
        hand=(e[:,:,0]>0)&(e[:,:,1]>0)&~ep
        affinity=(posterior.softmax(-1)*direction[:,None,None]).sum(3)
        target=(affinity*hand[:,None]).sum(2)
        strength=target-target.gather(1,base[:,None])
        # The temporary direction only controls exploration. All signs
        # compete under the same unmodified engine rule and outcome.
        active=(arm>=2)&own
        lift=(self.force[i,None]*self.margin[0].clamp(.8,5.0))*strength
        regular=torch.maximum(anchor,timing).scatter(1,base[:,None],0.).masked_fill(pad,-1e4)
        trial=torch.maximum(anchor+lift,timing).scatter(1,base[:,None],0.).masked_fill(pad,-1e4)
        original=regular.argmax(1)
        chosen=torch.where(active,trial.argmax(1),original)
        chosen=torch.where((arm==0)|~own,base,chosen)
        actual=torch.where(q[:,5]>=0,q[:,5].long(),chosen)
        self.hist[i]=torch.where(own[:,None],advance_history(h,vg,a[rows,actual],a[rows,base]),h)
        unassisted=own&(q[:,5]<0)
        self.edits.scatter_add_(0,arm,(unassisted&(chosen!=base)).long())
        self.signal.scatter_add_(0,arm,(active&unassisted&(chosen!=original)).long())
        return chosen


if __name__=="__main__":
    p=parser()
    for k in ("options","labels","root"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--budget",type=int,default=0)
    c=p.parse_args()
    if c.branches!=8 or c.roots%544 or not 0<=c.budget<=128:raise ValueError("grid")
    model=Controller(c);collect(c,model)
    save(c.out/"intents.json",dict(model=sha(c.options),library=model.receipts,seed=c.seed,
        edits=model.edits.tolist(),influenced=model.signal.tolist(),solver=c.budget,split="train",
        note="balanced sign pairs of sibling-derived slot-lifetime directions; actual outcomes only"))

