"""Causal suffix initialization on old, sealed training streams only.
Retain whole consecutive stretches. Gaps in either time or sampled actions
reset memory. Never reconstruct an unobserved previous action, nor inject
future success into the network input. Direct-policy context is dropped.
"""
from pathlib import Path
import argparse,numpy as np,torch
from fit_neural_program import Episodes,objective,sequential_equivalence,read
from neural_program import Program,REV
from wave import sha,save

class Fragments(Episodes):
    def __init__(self,paths):
        groups=[];info=[];part=[];offset=0;seeds=set()
        for p in paths:
            s=read(p/"summary.json");d=read(p/"protocol.json")
            if (d["split"]!="train" or s["unknown"] or s["unchanged_mismatch"] or s["mulligan_difference"]
                or s["complete"]!=4352 or s["tape"]["sha"]!=sha(p/"public_interventions.npz")
                or s["receipt"]!=sha(p/"arena/games.jsonl") or d["assignment"]!=sha(p/"assignment.json")
                or d["seed"] in seeds or s["tape"]["schema"] not in
                    ("anonymous-pre-action-1","counterpart-after-commit-v1")):
                raise ValueError("wrong public teaching source")
            seeds.add(d["seed"])
            with np.load(p/"public_interventions.npz",allow_pickle=False) as f:
                h,g,x,y,score,gain=[f[k] for k in ("h","g","x","y","score","gain")]
            h=h.astype('i8')
            if not np.array_equal(np.asarray(read(p/"assignment.json")["active"])[h[:,0]//2],h[:,0]):
                raise ValueError("wrong observer")
            # The previous training contract set aside the last quarter.
            keep=np.flatnonzero(h[:,0]//2<3264)
            z=h[keep]
            order=keep[np.lexsort((z[:,2],z[:,1],z[:,0]))]
            z=h[order]
            start=np.r_[True,(np.diff(z[:,0])!=0)|(np.diff(z[:,1])!=0)|(np.diff(z[:,2])!=1)]
            begins=np.flatnonzero(start);lengths=np.diff(np.r_[begins,len(z)])
            if np.any(z[:,3:5]<1):raise ValueError("empty menu")
            mask=np.zeros(len(h),bool);mask[keep]=True
            x=x[np.repeat(mask,h[:,3])];y=y[np.repeat(mask,h[:,4])]
            loc=np.zeros(len(h),int);loc[keep]=np.arange(len(keep))
            index=loc[order]
            groups.extend([index[t:t+n]+offset for t,n in zip(begins,lengths)])
            pos=h[keep].copy();pos[index,2]=np.arange(len(order))-np.repeat(begins,lengths)
            offset+=len(keep)
            present=pos[:,7]>0;turn_success=present&(score[pos[:,0]]==1)
            rescue=turn_success&(gain[pos[:,0]//2]>0)
            part.append((pos,g[keep],x,y,turn_success,rescue,np.where(present,1.,s["tape"]["rate"])))
            info.append(dict(hash=sha(p/"summary.json"),used=len(keep),teacher=int(turn_success.sum()),
                turns=int(len(begins)),rescued_steps=int(rescue.sum()),bank=d["bank"],actor=d["actor"],finish=d["finish"]))
        if len(set((o["bank"],o["actor"],o["finish"]) for o in info))!=1:
            raise ValueError("unrelated teachers")
        h,g,x,y,ok,rescue,importance=[np.concatenate(z) for z in zip(*part)]
        self.h=h;self.groups=groups;self.sizes=np.array(list(map(len,groups)))
        self.max_action=np.array([max(h[z,4]) for z in groups])
        self.mark=np.array([bool(ok[z].any()) for z in groups])
        self.meta=info;self.ec=h[:,3];self.ac=h[:,4];self.live=np.arange(len(groups))
        def gpu(a):return torch.as_tensor(a,device="cuda")
        ctx=np.zeros((len(h),210),dtype='f2');ctx[:,:16]=g
        self.st=gpu(ctx);self.e=gpu(x.astype('f2'));self.a=gpu(y.astype('f2'));self.lp=gpu(np.zeros(len(y),dtype='f2'))
        nxt=np.arange(len(h))
        for z in groups:nxt[z[:-1]]=z[1:]
        stage=np.where(ok,2,0);diff=h[:,5]!=h[:,6]
        links=np.where(nxt==np.arange(len(h)),0,1+stage[nxt])
        self.e0,self.a0,self.ne,self.na,self.base,self.play,self.stage_gpu,self.turn_label,self.next_row,self.switch_gpu=[
            gpu(z).long() for z in (self.ec.cumsum()-self.ec,self.ac.cumsum()-self.ac,self.ec,self.ac,h[:,5],h[:,6],
                stage,links,nxt,stage*diff)]
        self.gate=gpu(np.where(ok&diff,np.where(rescue,15.,5.),np.sqrt(importance)).astype('f'))
        self.act=gpu((ok*np.where(rescue,2.,1.)*np.where(diff,1.,.5)).astype('f'))

def run(c):
    c.out.mkdir();torch.set_num_threads(1);torch.manual_seed(c.seed)
    rng=np.random.default_rng(c.seed)
    ds=Fragments(c.source);net=Program(c.width).cuda()
    print("FRAGMENTS",ds.meta,flush=True)
    parity=sequential_equivalence(net,ds,int(np.argmax(ds.sizes)))
    order=ds.live[np.argsort(ds.max_action,kind="stable")]
    bins=np.array_split(order,len(order)//256)
    opt=torch.optim.AdamW(net.parameters(),lr=.0012,weight_decay=.015)
    history=[]
    def update(step,phase):
        save(c.job/"public.json",dict(phase=phase,roots=step,steps=step,generation=c.generation,requested=c.steps,workers=1))
    update(0,"train")
    for step in range(1,c.steps+1):
        available=bins[int(rng.integers(len(bins)))]
        weights=1+ds.mark[available]*2.5
        keys=rng.choice(available,size=min(96,len(available)),replace=False,p=weights/weights.sum())
        model=net.train()
        loss=objective(model,ds,keys)
        opt.zero_grad(set_to_none=True);loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(),1.5,error_if_nonfinite=True)
        opt.step()
        if step%50==0:
            update(step,"train")
            if step%200==0:history.append([step,float(loss)]);print("STEP",step,history[-1],flush=True)
    parity=max(parity,sequential_equivalence(net,ds,int(np.argmax(ds.sizes))))
    meta=dict(version=REV,stage="public-fragments",width=c.width,source=ds.meta,
              implementation=sha(Path(__file__).with_name("neural_program.py")))
    torch.save(dict(**meta,state=net.state_dict()),c.out/"warm.pt")
    torch.save(dict(**meta,state=net.state_dict(),optimizer=opt.state_dict(),step=c.steps,
                    cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state(),rng=rng.bit_generator.state),c.out/"restart.pt")
    save(c.out/"summary.json",dict(**meta,sha=sha(c.out/"warm.pt"),restart=sha(c.out/"restart.pt"),
        parity=parity,history=history,seed=c.seed,steps=c.steps,usable="initialization only"))
    update(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--source",type=Path,nargs="+",required=True)
    for k in ("seed","steps","width","generation"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
