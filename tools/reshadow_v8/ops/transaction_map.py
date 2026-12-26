"""R68. Estimate a distribution over four complete counterfactual continuations.

No action index, physical ID, card label, opponent cards or postgame
features enter the net. The score is ALWAYS terminal game credit. The
entire tuple of potential outcomes from one starting state is one unit.
Only after validation can this propose *where* to spend simulation budget.
"""
from pathlib import Path
import argparse,json,copy,itertools
import numpy as np
import torch
from torch import nn
from wave import sha,save

REV="paired-interaction-map-68"
PATTERN=np.array(list(itertools.product((0,1),repeat=4)),dtype="f")
PAIR=np.asarray([(1,0),(2,0),(3,0),(2,1),(3,1),(3,2)])
def read(p):return json.loads(p.read_bytes())

def encode(g,x,ne,a,b):
    # Mean/max within the active hand, owner's board, opponent's
    # board and remaining visible objects. Remove all slot channels.
    def clean(z):
        return np.concatenate((z[:,:12],z[:,15:33],z[:,34:85],z[:,86:137],z[:,138:]),1).astype('f')
    def features():
        own=x[:,0]>0;hands=x[:,1]>0;board=x[:,2]>0
        offset=ne.cumsum()-ne
        X=np.concatenate((x[:,:17],x[:,18:]),1).astype('f')
        for m in (own&hands,own&board,~own&board,~(board|(own&hands))):
            n=np.add.reduceat(m.astype('f'),offset).clip(min=1)
            yield np.add.reduceat(X*m[:,None],offset,axis=0)/n[:,None]
            yield np.maximum.reduceat(X*m[:,None],offset,axis=0)
    assert g.shape[1]==16 and x.shape[1]==52 and a.shape[1]==b.shape[1]==172
    assert ne.min()>=1 and len(x)==ne.sum() and len(g)==len(ne)
    return np.concatenate((g[:,:15].astype('f'),*features(),clean(a),clean(b)),1)

def source(p):
    s=read(p/"summary.json");d=read(p/"protocol.json")
    if (d["version"]!="paired-menu-64" or d["split"]!="train" or s["unknown"] or
        s["mulligan_difference"] or s["unchanged_mismatch"] or s["complete"]!=d["count"] or
        s["tape"]["sha"]!=sha(p/"opportunities.npz") or s["receipt"]!=sha(p/"arena/games.jsonl")):
        raise ValueError("frozen public training menus only")
    with np.load(p/"opportunities.npz",allow_pickle=False) as f:
        h,g,x,y,menu,n=[f[k] for k in ("h","g","x","y","menu","size")]
    start=n.cumsum()-n
    row=np.repeat(np.arange(len(n)),n)
    origin=np.flatnonzero(menu[:,1]==1)
    t=row[origin];at=menu[origin,0]
    if len(np.unique(t))!=len(t) or not np.all((menu[origin+1,1]==2)&(row[origin+1]==t)&(menu[origin+1,0]==at)):
        raise ValueError("clock arms do not own the same action")
    y0=h[:,4].cumsum()-h[:,4];key=menu[:,0]+y0[row]
    siblings=np.full(len(y),-1,dtype=int)
    free=menu[:,1]==0;siblings[key[free]]=np.flatnonzero(free)
    ab=siblings[key[origin]]
    if np.any(ab<0) or np.any(at==h[t,5]) or np.any(menu[start[t],0]!=h[t,5]):
        raise ValueError("missing legal alternative")
    scores=menu[np.stack((start[t],ab,origin,origin+1),1),2:].transpose(0,2,1)
    ok=(scores>=0).all((1,2))
    t=t[ok];at=at[ok]
    ne=h[:,3];x0=ne.cumsum()-ne
    item=encode(g[t],np.concatenate([x[j:j+k] for j,k in zip(x0[t],ne[t])]),ne[t],y[y0[t]+h[t,5]],y[y0[t]+at])
    return item,scores[ok].astype("f")*.5,d

def actual(p,recipe,repair=None):
    s=read(p/"summary.json");d=read(p/"protocol.json")
    if (d["version"]!="natural-transaction-panel-66" or d["split"]!="train" or
        s["tape"]!=sha(p/"transactions.npz") or s["receipt"]!=sha(p/"arena/games.jsonl") or
        d["assignment"]!=sha(p/"assignment.json") or d["bank"]!=recipe["bank"] or
        d["seed"]==recipe["seed"] or d["actor"]!=recipe["actor"] or d["rivals"]!=recipe["rivals"]):
        raise ValueError("unmatched natural transfer")
    q=p
    if repair is not None:
        z=read(repair/"summary.json")
        if (z["version"]!="immutable-panel-inputs-70" or z["source"]!=sha(p/"summary.json") or
            z["tape"]!=sha(repair/"transactions.npz") or z["source_receipt"]!=s["receipt"] or
            z["matched"]!=z["hashes_verified"] or z["matched"]!=s["matched"]+s["misaligned"]):
            raise ValueError("incomplete reconstruction")
        q=repair;s=z
    with np.load(q/"transactions.npz",allow_pickle=False) as f:
        z=encode(f["g"],f["x"],f["count"],f["primary"],f["secondary"])
        v=f["scores"].astype("f")
        assert len(np.unique(f["index"]))==len(v)==s["matched"]
    assert np.isin(v,[0.,.5,1.]).all()
    return z,v[:,None],d

def outcomes(v):
    # A draw splits its own probability. Identical whole-panel draws
    # are treated as 50:50 all-lost/all-won, not four false differences.
    q=np.prod(np.where(PATTERN[None,None]>0,v[:,:,None,:],1-v[:,:,None,:]),-1)
    tied=(v==.5).all(-1)
    if tied.any():
        q[tied]=0.;q[...,0][tied]=.5;q[...,-1][tied]=.5
    return q.mean(1).astype("f")

class PanelNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.public=nn.Sequential(nn.Linear(423,64),nn.LayerNorm(64),nn.SiLU(),nn.Dropout(.12),nn.Linear(64,32))
        self.action=nn.Sequential(nn.Linear(166,48),nn.SiLU(),nn.Linear(48,32))
        self.joint=nn.Sequential(nn.Linear(160,80),nn.SiLU(),nn.Dropout(.12),nn.Linear(80,16))
    def forward(self,z):
        s=self.public(z[:,:423]);a=self.action(z[:,423:589]);b=self.action(z[:,589:])
        return self.joint(torch.cat((s,a,b,b-a,s*(b-a)),1))
def predict(q):
    mean=q@PATTERN
    inter=q[:,1:-1].sum(1)
    possible=q[:,1:8].sum(1)
    return mean,inter,possible
def analysis(q,v):
    d=v[:,0];n=len(d)
    true=(d.max(1)>d.min(1));rescue=(d.max(1)>d[:,0])
    mean,ask,plus=predict(q)
    ix=np.arange(n)
    def arm(a):
        gain=d[ix,a]-d[:,0]
        return dict(actions=np.bincount(a,minlength=4).tolist(),net=float(gain.sum()),
            sd_scale=float(np.linalg.norm(gain)),positive=int((gain>0).sum()),negative=int((gain<0).sum()))
    def quality(w):
        keep=np.argsort(-w,kind="stable")[:n//2]
        return dict(count=len(keep),different=int(true[keep].sum()),salvage=int(rescue[keep].sum()),
                    ratio=float(rescue[keep].mean()/max(rescue.mean(),1e-6)),
                    tilt=float(true[keep].mean()/max(true.mean(),1e-6)))
    t=outcomes(v)
    return dict(groups=n,nll=float(-(t*np.log(np.maximum(q,1e-8))).sum()/n),
        different=int(true.sum()),salvage=int(rescue.sum()),best=arm(mean.argmax(1)),query=quality(ask),
        positive=quality(plus),ask_brier=float(np.mean((ask-true)**2)),base_brier=float(np.var(true)))

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    def progress(step,stage):
        save(c.job/"public.json",dict(generation=c.generation,phase=stage,roots=step,requested=3*c.steps,steps=step,workers=1))
    progress(0,"learn")
    a,v,d=source(c.source)
    b,t,f=actual(c.observed,d,c.recovered)
    if len(a)<256 or len(b)<256 or v.shape[1:]!=(2,4) or t.shape[1:]!=(1,4):raise ValueError("insufficient paired data")
    rng=np.random.default_rng(c.seed);ix=rng.permutation(len(b))
    report,tune,training=np.split(ix,[len(ix)//5,len(ix)*2//5])
    def tensor(x):return torch.as_tensor(x,device="cuda")
    A,B=tensor(a),tensor(b);W,U=tensor(outcomes(v)),tensor(outcomes(t))
    meta=dict(source=sha(c.source/"summary.json"),observed=sha(c.observed/"summary.json"),
              version=REV,bank=d["bank"],actor=d["actor"],seed=c.seed,recovery=sha(c.recovered/"summary.json") if c.recovered else None)
    torch.manual_seed(c.seed)
    actors=[];replay=[];steps=[]
    for i in range(3):
        net=PanelNet().cuda()
        opt=torch.optim.AdamW(net.parameters(),lr=.0017,weight_decay=.03)
        pre=int(.65*c.steps)
        best=float("inf");snap=None
        for j in range(1,c.steps+1):
            if j==pre+1:
                for g in opt.param_groups:g["lr"]=.0006
            x=tensor(rng.integers(len(a),size=160))
            z=A[x];y=W[x]
            if j>pre:
                x=tensor(rng.choice(training,112,replace=True))
                z=torch.cat((z,B[x]));y=torch.cat((y,U[x]))
            net.train()
            loss=-(y*net(z).log_softmax(-1)).sum(-1).mean()
            opt.zero_grad(set_to_none=True);loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),1.5);opt.step()
            if j%32==0 or j in (pre,c.steps):
                with torch.no_grad():
                    net.eval();q=net(B[tune]).log_softmax(-1)
                    val=-(U[tune]*q).sum(-1).mean().item()
                if j>=pre and val<best:
                    best=val
                    snap=copy.deepcopy(dict(state=net.state_dict(),step=j,optimizer=opt.state_dict(),numpy=rng.bit_generator.state,
                                cpu=torch.get_rng_state(),cuda=torch.cuda.get_rng_state()))
                if j%128==0:progress(i*c.steps+j,"learn")
        net.load_state_dict(snap["state"]);net.eval()
        replay.append(snap);actors.append(net);steps.append(snap["step"])
        print("PANEL-NET",i,len(a),len(training),steps[-1],round(best,5),flush=True)
    @torch.inference_mode()
    def apply(ids):
        return torch.stack([net(B[ids]).softmax(-1) for net in actors]).mean(0).cpu().numpy()
    # Only the training split fixes an allocation threshold.
    value,priority,salvage=predict(apply(training))
    cut=float(np.median(priority))
    samples=dict(training=training.tolist(),tune=tune.tolist(),report=report.tolist())
    held=analysis(apply(report),t[report])
    val=analysis(apply(tune),t[tune])
    val_groups=held["query"]
    permitted=bool(held["groups"]>=96 and held["different"]>=16 and val_groups["tilt"]>=1.18 and
                   val_groups["ratio"]>=1 and val["query"]["tilt"]>1 and val["query"]["ratio"]>=.9)
    torch.save(dict(**meta,steps=steps,cut=cut,states=[net.state_dict() for net in actors]),c.out/"reactive.pt")
    torch.save(dict(**meta,steps=steps,cut=cut,samples=samples,members=replay),c.out/"restart.pt")
    save(c.out/"summary.json",dict(**meta,prior=len(a),matched=len(b),training=len(training),steps=steps,
              held=held,tune=val,cut=cut,sha=sha(c.out/"reactive.pt"),restart=sha(c.out/"restart.pt"),
              trial=permitted,purpose="ask only; never authorize a move",train_seed=f["seed"]))
    print("REACTIVE",permitted,held,flush=True)
    progress(3*c.steps,"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","source","observed"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","generation","steps"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--recovered",type=Path,default=None)
    run(p.parse_args())
