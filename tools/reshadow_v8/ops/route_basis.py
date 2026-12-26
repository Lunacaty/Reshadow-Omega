"""Find repeatable three-turn plans without labeling a single card.

For each own meaningful menu: which public features of the chosen action
differed from a generic reference on that menu? Average within a turn.
Fit nonexchangeable, ordered triplets of linear policies whose activations
covary *across* turns, with each within-turn covariance whitened away.
No wins, action names, card identities, deck IDs or observer events enter
the eigensystem. The actual value of a motif is learned by intervention.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha

def public(y):
    return np.concatenate((y[...,:12],y[...,15:33],y[...,34:85],
                          y[...,86:137],y[...,138:]),-1)

def scan(root,anchor,seed):
    read=lambda k:json.loads((root/k).read_text())
    cfg,stat=read("protocol.json"),read("summary.json")
    if (cfg["split"]!="train" or not cfg["learn_live"] or
         not read("arena/design.json")["training_critic"] or
         cfg["weights"]!=anchor or stat["complete"]!=stat["deals"] or stat["unknown"] or
         stat["incomplete"] or stat["teacher"]["file"]!=sha(root/"playbook.npz")):
        raise ValueError("sealed self-play training streams only")
    nf=stat["deals"]
    internal=np.random.default_rng(seed+cfg["seed"]).permutation(nf)%6==0
    with np.load(root/"playbook.npz",allow_pickle=False) as z:
        h=z["h"].astype(np.int32)
        count=h[:,3]
        start=np.r_[0,count.cumsum()[:-1]]
        chosen=z["actual"].astype(int)
        if (count<1).any() or (chosen<0).any() or (chosen>=count).any():
            raise ValueError("missing executed legal action")
        menu=public(z["y"]).astype(np.float32)
        if count.sum()!=len(menu) or not np.isfinite(menu).all():raise ValueError("bad actor menu")
        avg=np.add.reduceat(menu,start,axis=0)/count[:,None]
        diff=menu[start+chosen]-avg
        # Each phase gets its own ordered policy. Missing turns are not
        # filled in: no collapsing a missing middle turn into a three-turn plan.
        rows=np.flatnonzero((h[:,1]>0)&(count>1))
        keys,inv,num=np.unique(h[rows,:2],axis=0,return_inverse=True,return_counts=True)
        reduced=np.zeros((len(keys),diff.shape[1]),np.float64)
        np.add.at(reduced,inv.reshape(-1),diff[rows])
        reduced/=num[:,None]
        k=np.flatnonzero((keys[:-2,0]==keys[2:,0])&(keys[2:,1]==keys[:-2,1]+2))
        triplet=reduced[k[:,None]+np.arange(3)[None,:]]
        opening=keys[k,0]//2
        cut=internal[opening]
        # Marginal in-menu dispersion helps bound interventions on menus
        # where none of a phase's semantic directions can be expressed.
        valid=(~internal[h[:,0]//2])&(count>1)
        ix=np.repeat(valid,count)
        offsets=menu[ix]-np.repeat(avg[valid],count[valid],axis=0)
        cov=offsets.T@offsets
        info=dict(stream=root.name,openings=nf,seed=cfg["seed"],digest=stat["teacher"]["file"],
            windows=len(k),unique_origins=len(np.unique(opening)),internal=int(cut.sum()))
    return triplet,cut,cov,len(offsets),info

def fit(c):
    c.out.mkdir()
    anchor=sha(c.init)
    cfg=dict(version=1,base=anchor,streams=[s.name for s in c.streams],method="lagged-whitened-actions",
                  seed=c.seed,rank=c.rank,source=sha(__file__),scope="training teacher only")
    save(c.out/"protocol.json",cfg)
    collection=[];held=[];files=[];cov=0.;n=0
    for s in c.streams:
        block,cut,second,om,record=scan(s,anchor,c.seed)
        if any(f["seed"]==record["seed"] for f in files):raise ValueError("repeated schedule")
        collection.append(block[~cut]);held.append(block[cut])
        files.append(record);cov+=second;n+=om
        print("MOTIF",s.name,len(block),record["internal"],flush=True)
        save(c.job/"public.json",dict(phase="train",generation=6,roots=len(files),requested=len(c.streams)+1))
    sample=np.concatenate(collection)
    hold=np.concatenate(held)
    dim=sample.shape[-1]
    if len(sample)<3000 or len(hold)<100 or dim!=166:raise ValueError("source coverage")
    mean=sample.mean(0,keepdims=True)
    sample-=mean;hold-=mean
    flat=sample.reshape(len(sample),-1)
    cross=flat.T@flat/len(sample)
    blocks=[slice(j*dim,(j+1)*dim) for j in range(3)]
    white=np.zeros_like(cross)
    for bb in blocks:
        val,u=np.linalg.eigh(cross[bb,bb])
        floor=max(np.mean(val)*.085,1.e-5)
        white[bb,bb]=(u*(np.maximum(0.,val)+floor)**-.5)@u.T
        cross[bb,bb]=0.
    signal=white@cross@white
    val,u=np.linalg.eigh((signal+signal.T)/2)
    order=np.argsort(-val)[:c.rank]
    basis=(white@u[:,order]).reshape(3,dim,c.rank)
    variance=np.einsum('idk,de,iek->ik',basis,cov/n,basis)
    if min(val[order])<=0 or np.min(variance)<1e-5:raise ValueError("rank unsupported")
    basis=basis/np.sqrt(variance)[:,None,:]
    # Persist a canonical sign convention for bitwise reproducibility.
    for j in range(c.rank):
        v=basis[:,:,j].ravel()
        basis[:,:,j]*=np.sign(v[np.argmax(np.abs(v))])
    def evidence(a):
        codes=np.einsum('ntd,tdk->ntk',a,basis)
        std=np.maximum(1e-7,codes.std(0))
        norm=(codes-codes.mean(0))/std
        corr=lambda x,y:(x*y).mean(0).round(5).tolist()
        return dict(first_next=corr(norm[:,0],norm[:,1]),next_then=corr(norm[:,1],norm[:,2]),
             first_last=corr(norm[:,0],norm[:,2]),null=corr(norm[:,0],np.roll(norm[:,2],41,axis=0)))
    path=c.out/"motif.pt"
    torch.save(dict(kind="three-turn-motif-1",base=anchor,source=sha(__file__),
             basis=torch.tensor(basis,dtype=torch.float32),seed=c.seed,
             stream_digests=[x["digest"] for x in files]),path)
    save(c.out/"summary.json",dict(streams=files,windows=len(sample),internal_windows=len(hold),
       modes=val[order].tolist(),fit=evidence(sample),internal=evidence(hold),sha=sha(path)))
    save(c.job/"public.json",dict(phase="done",generation=6,roots=len(files)+1,requested=len(files)+1))
    print("ORDERED",len(sample),len(hold),val[order],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("init","job","out"):p.add_argument("--"+key,type=Path,required=True)
    for key in ("seed","rank"):p.add_argument("--"+key,type=int,required=True)
    p.add_argument("--streams",nargs="+",type=Path,required=True)
    fit(p.parse_args())
