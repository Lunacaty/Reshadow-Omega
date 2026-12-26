"""Public history-conditioned search in policy space, not action space.

One 5x12 matrix expresses a preference over ordinary neural event deltas
as a function of the current player's causal observation.  The intervention
is held constant over a WHOLE game but its consequences are state dependent.
Real terminal results of opposite directions are the only optimization signal.
The live policy is deterministic and needs neither sibling nor search engine.
"""
from pathlib import Path
import argparse,json,time,shutil,os
import numpy as np
import torch
from torch.nn import functional as F
from wave import V8RuleBank,save,sha,semantics,game_stream,direct,inputs
from packet_field import Actor,observe,source
from finish_sequence import decode

VERSION="policy-gradient-matrix-v1"
HEIGHT=5
WIDTH=12
SCALES=(.36,.83)

def read(p):return json.loads(p.read_text())
def tensor(x):return torch.as_tensor(x,dtype=torch.float32)
def atomic_torch(state,p):
    if p.exists():raise ValueError("generations are immutable")
    tmp=p.with_suffix(".partial")
    torch.save(state,tmp)
    os.replace(tmp,p)

def geometry(c,bank):
    prior=torch.load(c.compass,weights_only=True,map_location="cpu")
    if prior["actor"]!=source(c,bank) or not prior["run"]:raise ValueError("incompatible prior")
    with np.load(c.metric,allow_pickle=False) as k:cov=k["covariance"]
    # The observed compass is one basis function, not the starting policy.
    v=prior["theta"].numpy().astype("d");v/=np.linalg.norm(v)
    omit=np.eye(len(v))-np.outer(v,v)
    _,basis=np.linalg.eigh(omit@cov@omit)
    m=np.column_stack((v,basis[:,1-WIDTH:]))
    if np.linalg.norm(m.T@m-np.eye(WIDTH))>1.e-4:raise ValueError("event span")
    normalization=np.sqrt(np.trace(cov)/np.trace(m.T@cov@m))
    scene=[]
    for generation,proof,n,*_ in prior["train"]:
        p=c.initial if generation==1 else c.training/f"g{generation:03}_collect_1"
        if read(p/"protocol.json")["split"]!="train" or proof!=sha(p/"field.npz"):
            raise ValueError("unapproved scene basis")
        with np.load(p/"field.npz",allow_pickle=False) as data:
            scene.append(data["scene"][::4].astype("f"))
    x=np.concatenate(scene)
    center=x.mean(0,dtype="d")
    scale=x.std(0,dtype="d").clip(.1,None)
    x=(x-center)/scale
    lam,b=np.linalg.eigh(x.T@x/len(x))
    q=b[:,1-HEIGHT:]/np.sqrt(lam[1-HEIGHT:])
    if not np.all(np.isfinite(q)):raise ValueError("state basis")
    return dict(event=tensor(normalization*m),center=tensor(center),scale=tensor(scale),gate=tensor(q))

class Lens:
    def __init__(self,geom,policy):
        self.geometry={k:x.cuda() for k,x in geom.items()}
        self.policy=policy.cuda().float()
    def __call__(self,uid,scene,event):
        z=self.geometry
        phase=((scene-z["center"])/z["scale"])@z["gate"]
        context=F.normalize(torch.cat((torch.ones_like(phase[:,:1]),phase.tanh()),1),dim=1)
        vector=(context[:,None,:]@self.policy[uid]).squeeze(1)
        return ((event@z["event"])*vector[:,None,:]).sum(-1)

class Pilot(Actor):
    def __init__(self,c,bank,owners,role,opponent,geometry,head):
        c.policy=None
        super().__init__(c,bank,owners,role,opponent,np.zeros(len(owners)))
        self.lens=Lens(geometry,head)
    @torch.inference_mode()
    def __call__(self,step,header,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(header,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        lane=idx*2+seat;own=self.uid[idx]==seat;p=self.p
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("external advice")
        q,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=q.masked_fill(pad,-torch.inf).argmax(1)
        begin=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[begin]]=answer[begin]
        for j,model in enumerate(self.models,1):
            r=torch.where(~own&(turn>0)&(h[:,3]>1)&(self.rival[idx]==j))[0]
            if len(r):
                z,_=model.public_actions(ctx[r],y[r],legal_pad_mask=pad[r],with_pairs=False,
                               global_vec=g[r],entity_feats=x[r],entity_pad_mask=ep[r])
                answer[r]=z.masked_fill(pad[r],-torch.inf).argmax(1)
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if not len(k):return answer.int().cpu().numpy()
        key=lane[k];uid=idx[k];t=turn[k];arm=self.arm[uid];mask=pad[k]
        extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
        current,_=p.actor.public_actions(ctx[k],y[k],legal_pad_mask=mask,with_pairs=False,
                      global_vec=g[k],entity_feats=x[k],entity_pad_mask=ep[k])
        raw,cache=p.program.propose(key,t,g[k],x[k],y[k],extra,mask,ep[k],current.to(q.dtype))
        win,_,_,certainty,_,_=decode(self.net,g[k],x[k],y[k],ctx[k],ep[k],mask,raw)
        locked=certainty>=.35
        baseline=torch.where(locked,win,raw.argmax(1))
        self.terminal[uid]+=locked.long()
        scene,_,direction=observe(p,key,g[k],ctx[k],cache,raw,mask)
        delta=self.lens(uid,scene,direction)
        logits=(raw+delta).masked_fill(mask,-torch.inf)
        play=torch.where(locked|(arm==0),baseline,logits.argmax(1))
        self.seen[uid]+=1
        changed=play!=baseline
        self.pref[uid]=torch.where((self.pref[uid]<0)&changed,t,self.pref[uid])
        self.edits[uid]+=changed.long()
        v=torch.where(changed)[0]
        if len(v):
            self.events.append(torch.stack((uid[v],t[v],baseline[v],play[v],arm[v],self.seen[uid[v]]),1).int().cpu().numpy())
        p.program.apply(key,play,cache)
        answer[k]=play
        return answer.int().cpu().numpy()

def metric(y):
    return dict(net=float(y.sum()),scale=float(np.linalg.norm(y)),good=int((y>0).sum()),bad=int((y<0).sum()))

def family(rng,n,center):
    # Two antithetic pairs per deal; the live control and current policy
    # are evaluated in the same game with the same opponent and chance tape.
    z=rng.standard_normal((n,2,HEIGHT,WIDTH),dtype="f")
    center=np.broadcast_to(center,(n,HEIGHT,WIDTH))
    heads=[np.zeros_like(center),center]
    for u,spread in enumerate(SCALES):heads.extend((center+z[:,u]*spread,center-z[:,u]*spread))
    return z,torch.from_numpy(np.stack(heads,1).reshape(n*6,HEIGHT,WIDTH))

def optimize(score,z,center,velocity,step):
    reward=np.stack((score[:,2]-score[:,3],score[:,4]-score[:,5]),1)
    # Score-function estimator for the mean of two smoothed objectives.
    # A deal contributes exactly zero unless the two games diverge in score.
    delta=reward/np.asarray(SCALES)[None]/2.
    terms=(delta[:,:,None,None]*z).mean(1)
    gradient=terms.mean(0)
    noise=float(terms.var(0,ddof=1).sum()/len(terms))
    velocity=.70*velocity+gradient
    norm=np.sqrt(np.mean(velocity**2))
    trust=.075/np.sqrt(1.+step/6.)
    updated=center+velocity*(trust/max(1.e-6,norm))
    rms=float(np.sqrt(np.mean(updated**2)))
    updated*=min(1.,.33/max(1.e-6,rms))
    return updated.astype("f"),velocity.astype("f"),dict(strength=float((gradient**2).sum()),noise=noise,
        seen=int(np.count_nonzero(reward)),norm=norm,amplitude=float(np.sqrt(np.mean(updated**2))),step=trust)

def cohort(c,bank,root,index,geom,center,velocity,tag):
    root.mkdir()
    c.seed=int(c.origin+index*100003)
    table=root/"semantics.bin";semantics(table,bank)
    count=c.count;ids=np.arange(count)
    rng=np.random.default_rng(c.seed+2712117)
    owner=(rng.permutation(272)[ids%272]+ids//272)%2
    rival=rng.permutation(count)%4
    z,head=family(rng,count,center)
    seats=owner.repeat(6)
    role=np.arange(6*count)%6
    guide=root/"guide.bin"
    np.stack((seats,np.full(len(seats),5),np.zeros(len(seats)),np.full(len(seats),255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=owner.tolist(),opponent=rival.tolist()))
    save(root/"protocol.json",dict(schema=VERSION,split="train",solver=0,source=tag,generation=index,seed=c.seed,
        models=["reference","center","positiveA","negativeA","positiveB","negativeB"],scales=SCALES,
        branches=6,roots=count,guide=sha(guide),programs=sha(root/"programs.json")))
    actor=Pilot(c,bank,seats,role,rival.repeat(6),geom,head)
    def report(out,rows,done,n,seconds,phase="collect"):
        winner=out[1::6,1]
        known=(winner>=0)|(winner==-2)
        wins=int((winner==owner).sum());draws=int((winner==-2).sum())
        save(c.job/"public.json",dict(generation=index,phase=phase,requested=n,roots=done,steps=rows,
              workers=c.workers,wins=wins,draws=draws,losses=int(known.sum())-wins-draws))
        print("MATRIX",index,done,n,rows,round(seconds,1),flush=True)
    result,timing=game_stream(root/"arena",bank,table,c.seed,count,c.lanes,c.workers,"frontier",actor,report,
            guide=guide,branches=6,details=True)
    edits,path=actor.seal(root)
    w=result[:,1].reshape(count,6)
    first=actor.opening.cpu().numpy().reshape(count,6)
    if (w==-1).any() or (first<0).any() or np.ptp(first,axis=1).any() or (edits[:,0]%6==0).any():
        raise ValueError("cohort mismatch")
    outcome=np.where(w==-2,.5,(w==owner[:,None]).astype("f"))
    changed=actor.edits.cpu().numpy().reshape(count,6)
    v=outcome-outcome[:,:1]
    good=~np.any((changed==0)&(v!=0),1)
    if good.mean()<.995 or (index==1 and changed[:,1].any()):raise ValueError("unexplained difference")
    new,vel,stat=optimize(outcome[good],z[good],center,velocity,index-1)
    ledger=root/"outcomes.npz"
    np.savez_compressed(ledger,score=outcome,perturbation=z,prior=center,valid=good,edit_count=changed,rival=rival)
    meta=dict(version=VERSION,source=tag,generation=index,geometry=geom,theta=tensor(new))
    atomic_torch(meta,root/"matrix.pt")
    atomic_torch(dict(velocity=tensor(vel),prior=tensor(center),next_index=index+1,origin=c.origin),
                 root/"restart.pt")
    for name in ("matrix","restart"):
        f=root/f"{name}.pt";to=c.job/f"{name}_{index:03}.pt"
        if to.exists():raise ValueError("existing checkpoint")
        shutil.copyfile(f,to)
        if sha(f)!=sha(to):raise ValueError("partial copy")
    view=dict(roots=count,valid=int(good.sum()),games=count*6,points=outcome[good].sum(0).tolist(),
        generation=index,center=metric(v[good,1]),rivals=[metric(v[good&(rival==i),1])["net"] for i in range(4)],
        edited=changed[good].sum(0).tolist(),touched=(changed[good]>0).sum(0).tolist(),
        terminal_gradient=stat,ledger=sha(ledger),trace=sha(path),sha=sha(root/"matrix.pt"),
        restart=sha(root/"restart.pt"),timing=timing,receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",view)
    save(c.job/f"g{index:03}.final.json",dict(generation=index,matrix=view["sha"],restart=view["restart"],
         points=view["points"],net=view["center"]["net"],changes=stat["seen"],cohort=sha(root/"summary.json")))
    print("SEALED",index,view["center"],view["rivals"],stat,flush=True)
    return new,vel,v[good,1]

def run(c):
    torch.set_num_threads(1)
    if c.count%544 or c.rounds!=6:raise ValueError("fixed rolling schedule")
    c.out.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tag=dict(actor=source(c,bank),geometry=sha(c.compass),cov=sha(c.metric),code=sha(__file__),
             rivals=[sha(f) for f in c.rivals],bridge=sha("wave.py"))
    save(c.out/"protocol.json",dict(version=VERSION,origin=c.origin,count=c.count,steps=c.rounds,
            train=True,criterion="fixed mean of entering 4..6; require same latest 3 real centers >1.65*scale",
            source=tag,optimizer="paired finite differences of real game outcomes, no imitation labels"))
    geom=geometry(c,bank)
    center=np.zeros((HEIGHT,WIDTH),"f");velocity=np.zeros_like(center)
    saved=[];ledger=[];status="closed"
    for i in range(1,c.rounds+1):
        if (c.job/"STOP").exists():status="paused";break
        if min(shutil.disk_usage(d).free for d in (c.job,c.out))<790*1048576:
            status="disk guard";break
        saved.append(center)
        p=c.out/f"g{i:03}"
        center,velocity,scores=cohort(c,bank,p,i,geom,center,velocity,tag)
        ledger.append(scores)
    if not ledger:raise ValueError("no cohort")
    roll=metric(np.concatenate(ledger[-3:]))
    eligible=bool(len(ledger)==c.rounds and roll["net"]>1.65*roll["scale"])
    coefficient=np.mean(saved[-3:],axis=0)
    atomic_torch(dict(version=VERSION,source=tag,geometry=geom,theta=tensor(coefficient),
             cohorts=len(ledger),run=eligible),c.out/"mean.pt")
    save(c.out/"summary.json",dict(rounds=len(ledger),status=status,matched=roll,
         all_centers=[metric(x)["net"] for x in ledger],trial=eligible,sha=sha(c.out/"mean.pt")))
    print("COMPLETE",status,roll,eligible,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","direct","finish","compass","metric","initial","training","out","job"):
        p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("count","lanes","workers","origin","rounds"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
