"""Score-function update of a whole deterministic playing style.

Each old self-play deal supplies two paired interventions on a single
sampled direction and its opposite. Reconstruct the exact sampled vectors
without replaying games. Only the terminal outcome difference supplies the
sign. No teacher actions, card labels, hand-tuned rewards or future
observations enter this optimization. Opposite signs measured on a new
generation are held out together, never used to estimate the policy.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from torch.nn import functional as F
from wave import sha,save,V8RuleBank
from public_bundle import DirectPolicy
from packet_field import VERSION,source

SCHEMA="trajectory-gradient-1"

def read(p):return json.loads(p.read_text())

@torch.inference_mode()
def directions(p,c,bank,rep,generation):
    protocol=read(p/"protocol.json")
    s=read(p/"summary.json")
    if (protocol["split"]!="train" or protocol["generation"]!=generation or
        protocol["schema"]!=VERSION or protocol["branches"]!=6 or protocol["solver"] or
        protocol["source"]!=source(c,bank) or s["data"]!=sha(p/"field.npz") or
        s["receipt"]!=sha(p/"arena/games.jsonl") or s["unknown"]):
        raise ValueError("unsealed or incompatible direction cohort")
    with np.load(p/"field.npz",allow_pickle=False) as f:
        y=f["score"];use=f["fit"]
        table=f["pair"][:,:,:190];k=f["meta"].astype(np.int64);raw=f["base"]
    n=len(y);d=190+rep.width
    if n!=protocol["roots"] or not np.allclose(s["points"],y.sum(0)):raise ValueError("receipt mismatch")
    # Same shape, device, order, RNG and sample allocation as collection.
    rng=torch.Generator(device="cuda").manual_seed(protocol["seed"]+219402)
    v=torch.randn(n,3,d,device="cuda",generator=rng)
    a=np.asarray(protocol["arms"])
    if not (a[2]==a[3] and a[4]==a[5] and a[2]>0 and a[4]>0):raise ValueError("invalid amplitude")
    projection=None;control=None
    if generation<=8:
        # Estimate one common metric of public event differences. It is
        # trained without any outcome and fixed before the holdout.
        inp=torch.as_tensor(table,device="cuda").float()
        z=torch.cat((.6*F.normalize(inp,dim=2),.8*F.normalize(rep.event(inp),dim=2)),2)
        feature=(z[:,1]-z[:,0]).cpu().numpy()
        if generation==1:
            arm=k[:,0]%6
            changed=(k[:,5]!=k[:,3])&(arm>=2)
            # In cohort one, there was no learned score correction. Every
            # actual exploration edit must favour its selected alternative.
            pair=v.cpu().numpy()[k[:,0]//6,arm//2]
            gain=np.sum(feature*pair,1)*a[arm]*np.where(arm%2==0,1.,-1.)
            gap=gain+raw[:,1]-raw[:,0]
            exact=changed&(np.max(np.abs(table),axis=(1,2))<5)
            control=dict(edited=int(changed.sum()),whole=float((gap[changed]>=-.003).mean()),
                uncensored=int(exact.sum()),aligned=float((gap[exact]>=-.003).mean()) if exact.any() else 0.)
            if control["whole"]<.94 or control["aligned"]<.997:raise ValueError("non-reproducible directions: "+str(control))
        projection=feature.T@feature
    delta=np.stack((y[:,2]-y[:,3],y[:,4]-y[:,5]),1)
    return (v[:,1:].cpu().numpy()[use],delta[use].astype("f"),projection,control,
            [generation,s["data"],int(use.sum()),float(a[2]),float(a[4])])

def normalize(q):
    return q/max(1.e-12,np.linalg.norm(q))

def direction(z,d,geometry):
    # ES direction projected to the subspace of common legal alternatives.
    # Components with very low observational support are shrunk first.
    grad=(z*d[:,:,None]).sum((0,1))
    w,basis=np.linalg.eigh(geometry)
    w=w.clip(min=0)
    scale=w/(w+w.sum()/len(w))
    estimate=basis@(scale*(basis.T@grad))
    return normalize(estimate),normalize(grad)

def metric(z,d,g):
    inner=z@g
    stage=np.sign(inner)*d
    gain=stage.sum(1)
    variance=np.sqrt(gain@gain)
    moment=(inner*d).sum(1)
    net=stage.sum()
    return dict(paired=int(stage.size),touched=int(np.count_nonzero(stage)),
        up=int((stage>0).sum()),down=int((stage<0).sum()),net=float(net),by_amplitude=stage.sum(0).tolist(),
        clustered=float(variance),alignment=float(moment.sum()),scale=float(np.linalg.norm(moment)))

def fit(c):
    torch.set_num_threads(1);bank=V8RuleBank.from_json(c.bank);root=c.out;root.mkdir()
    rep=DirectPolicy(c.direct,bank,2).program.response
    g=[];ds=[];signatures=[];geom=[];safety=None
    save(root/"protocol.json",dict(version=SCHEMA,source=sha(__file__),feature=source(c,bank),
        train="1..8",held="9..12",deploy="projected before holding; one orientation throughout",
        floor="positive on both magnitudes and pooled paired score higher than 1.65 times root scale"))
    for i in range(1,13):
        path=(c.initial if i==1 else c.training/f"g{i:03}_collect_1")
        z,d,cov,control,receipt=directions(path,c,bank,rep,i)
        if i==1:safety=control
        if cov is not None:geom.append(cov)
        g.append(z);ds.append(d);signatures.append(receipt)
        save(c.job/"public.json",dict(phase="train",generation=1,requested=12,roots=i,steps=sum(len(x)*2 for x in g)))
    z=np.concatenate(g[:8]);d=np.concatenate(ds[:8])
    m=np.sum(geom,0).astype("d")
    theta,unfiltered=direction(z,d,m)
    eval_z=np.concatenate(g[8:]);eval_d=np.concatenate(ds[8:])
    stat=metric(eval_z,eval_d,theta)
    allow=bool(min(stat["by_amplitude"])>0 and stat["net"]>1.65*stat["clustered"])
    payload=dict(version=SCHEMA,actor=source(c,bank),theta=torch.tensor(theta,dtype=torch.float32),
           protocol=sha(root/"protocol.json"),run=allow,train=signatures[:8])
    torch.save(payload,root/"compass.pt")
    np.savez_compressed(root/"fit.npz",grad=unfiltered,covariance=m,held_sign=eval_z@theta,
         score_contrasts=eval_d,mean=theta)
    s=dict(check=safety,training=len(z),held=len(eval_z),fraction=float(np.count_nonzero(d)/d.size),
           fit=metric(z,d,theta),projection=stat,raw=metric(eval_z,eval_d,unfiltered),
           by_generation=[metric(a,b,theta)["net"] for a,b in zip(g[8:],ds[8:])],trial=allow,
           groups=signatures,sha=sha(root/"compass.pt"))
    save(root/"summary.json",s)
    print("COMPASS",safety,stat,s["by_generation"],allow,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","initial","training","direct","finish"):
        p.add_argument("--"+k,type=Path,required=True)
    fit(p.parse_args())
