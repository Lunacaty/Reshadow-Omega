"""R90. Infer opportunity lifetime and an operation's observed redemption
position from synthetic, public, causal trajectories. Learn to rank actual
moves only after competing for scarce opportunities. No future feature
is queried in play. Operations are anonymous roles, not card instances.
"""
import argparse,copy,json
from pathlib import Path
import torch,numpy as np
from torch import nn
import torch.nn.functional as F
from wave import save,sha
from finish_sequence import anonymous,block
REV="operation-lifetime-90"
def read(p):return json.loads(p.read_bytes())

def lifetime(h,y):
    # A public role survives retargeting to a physically different but
    # behaviorally identical object. No references, card IDs or slots.
    kind=np.concatenate([y[:,:8],y[:,9:12],y[:,15:16],y[:,36:68],y[:,88:120],y[:,140:]],1).copy()
    kind[kind==0]=0 # canonicalize negative zero
    keys=[z.tobytes() for z in np.ascontiguousarray(kind,dtype=np.float16)]
    lane,turn,pos,_,count,_,chosen=h[:,:7].T
    at=count.cumsum()-count
    alive=np.zeros(len(keys),'u1')
    spent=np.zeros(len(keys),'u1')
    # Is the same action type still available *after* this decision?
    # Later choices and opportunities are supervision only. A missing
    # future turn is censoring: use 'not observed', not 'impossible'.
    ix=np.lexsort((pos,lane));last=-1
    for i in ix[::-1]:
        if lane[i]!=last:last=lane[i];used={};seen={}
        b=at[i];end=b+count[i];t=int(turn[i])
        for j in range(b,end):
            k=keys[j]
            if k in seen:alive[j]=1+min(2,seen[k]-t)
            if k in used:spent[j]=2+min(2,used[k]-t)
        for j in range(b,end):seen[keys[j]]=t
        used[keys[b+chosen[i]]]=t;spent[b+chosen[i]]=1
    return np.stack((alive,spent),1)

def source(root,seed,role):
    d=read(root/"protocol.json");s=read(root/"summary.json");cfg=read(root/"arena/design.json")
    if (d["split"]!="train" or d["version"]!=role or not s["trial"] or
        not cfg["training_critic"] or not cfg["neural_transfer"] or s["unknown"] or
        s["unchanged_mismatch"] or s["mulligan_difference"] or s["complete"]!=d["count"] or
        s["lesson"]["hash"]!=sha(root/"lesson.npz") or s["receipt"]!=sha(root/"arena/games.jsonl")
        or d["assignment"]!=sha(root/"assignment.json")):raise ValueError("unregistered lessons")
    with np.load(root/"lesson.npz",allow_pickle=False) as f:
        h,c,x,y,lp,v,gain=[f[k] for k in ("h","ctx","x","y","logp","score","net")]
    k=d["count"];active=np.array(read(root/"assignment.json")["active"])
    lane,t,pos,n,m,original,actual,stage=h[:,:8].T
    if (np.any(lane!=active[lane//2]) or np.any(actual>=m) or np.any(original>=m)
        or len(y)!=m.sum() or len(x)!=n.sum() or not np.array_equal(v[:,0]-v[:,1],gain)):
        raise ValueError("lesson provenance")
    # E415 was collected with a different student. For that cohort only
    # claim paired leverage while that student still agreed with E260.
    base=original if h.shape[1]==11 else h[:,11]
    clock=np.random.default_rng(seed).permutation(k)%8
    split=clock[lane//2]
    first=np.full(k,100000)
    edit=(actual!=base)|(original!=base)
    np.minimum.at(first,lane[edit]//2,pos[edit])
    same=pos<=first[lane//2]
    diff=actual!=base
    linked=same&(original==base)&diff
    result=gain[lane//2]
    success=v[lane//2,0]==1
    helpful=linked&(result>0)
    imitate=diff&success&(result>=0)&(stage>0)
    release=lifetime(h,y)
    # Every on-policy stop is a label, unlike counts of winner-only plans.
    # Give the first confirmed turn-around its own batch, not 1/400 mass.
    q=np.column_stack((lane//2,t,pos,n,m,base,actual,stage,split,same,linked,helpful,imitate,original==base))
    info=dict(teacher=d["driver"],bank=d["bank"],actor=d["actor"],finish=d["finish"],digest=sha(root/"summary.json"),
       lessons=s["lesson"]["hash"],games=k,first_wins=int(helpful.sum()),samples=len(h),
       availability=np.bincount(release[:,0]).tolist(),redemption=np.bincount(release[:,1]).tolist())
    return info,(q,c,x,y,lp,release,result)

class Priority(nn.Module):
    def __init__(self,w):
        super().__init__();self.w=w
        self.state=block(209,w)
        self.condition=nn.LayerNorm(192)
        self.action=block(166,w)
        self.element=block(51,w)
        self.scene=block(4*w,w)
        self.live=block(3*w+1,w)
        self.cross=nn.MultiheadAttention(w,4,batch_first=True)
        self.gather=block(4*w,9)
        self.select=nn.Sequential(nn.Linear(6*w+20,2*w),nn.SiLU(),nn.LayerNorm(2*w),
                  nn.Dropout(.12),nn.Linear(2*w,2))
    def forward(self,c,x,y,ep,pad,base,lp):
        def pool(z,p):
            return (z.masked_fill(p[...,None],0.).sum(1)/(~p).sum(1,keepdim=True).clamp_min(1),
                    z.masked_fill(p[...,None],-1.e3).amax(1))
        s=self.state(torch.cat((c[:,:15],self.condition(c[:,16:208]),c[:,208:210]),1))
        items=self.element(torch.cat((x[:,:,:17],x[:,:,18:]),2))
        a=self.action(anonymous(y))
        i=torch.arange(len(s),device=c.device)
        hub=self.scene(torch.cat((s,*pool(items,ep),a[i,base]),1))[:,None].expand_as(a)
        l=(lp.clamp(-10.,0.)/5.)[:,:,None]
        token=self.live(torch.cat((a,hub,a*hub,l),2))
        other,_=self.cross(token,token,token,key_padding_mask=pad,need_weights=False)
        # No teacher forcing. The decision branch gets only its own
        # forecast. Discrete role forecasts stay grounded in public labels.
        z=self.gather(torch.cat((token,other,token-other,token*other),2))
        availability=z[:,:,:4];use=z[:,:,4:]
        prob=torch.cat((availability.softmax(2),use.softmax(2)),2).detach()
        pivot=token[i,base][:,None].expand_as(token)
        alternative=prob[i,base][:,None].expand_as(prob)
        out=self.select(torch.cat((token,pivot,token-pivot,token*pivot,other,hub,prob,alternative,l,
                       l[i,base][:,None].expand_as(l)),2))
        return out.masked_fill(pad[:,:,None],-1e4),availability,use
    def propose(self,pack):
        logits,_,_=self(*pack);b=pack[5];i=torch.arange(len(b),device=b.device)
        # First output ranks observable precedence; the second predicts
        # if now is the actual profitable divergence point.
        vote=logits[:,:,0].log_softmax(1)
        score=vote+F.logsigmoid(logits[:,:,1])
        score[i,b]=-1e4
        return score

class Archive:
    def __init__(self,roots):
        parts=[];self.refs=[];offset=0
        for p,key,rev in zip(roots,(682590017,561774209),("paired-neural-transfer-75","paired-onpolicy-correction-77")):
            proof,z=source(p,key,rev)
            self.refs.append(proof);z[0][:,0]+=offset;offset+=proof["games"];parts.append(z)
        for k in ("bank","actor","finish"):
            if len({x[k] for x in self.refs})!=1:raise ValueError("mismatched base")
        a=[np.concatenate(d) for d in zip(*parts)]
        self.h=a[0];self.gain=a[-1]
        self.hd,self.c,self.x,self.y,self.lp,self.when,self.result=[torch.from_numpy(q).cuda() for q in a]
        self.ne,self.na=self.h[:,3:5].T
        self.px,self.py=[torch.as_tensor(v.cumsum()-v,device="cuda") for v in (self.ne,self.na)]
        f=self.h
        self.bags=[np.flatnonzero((f[:,8]<6)&m) for m in
          (f[:,9]>0,f[:,12]>0,(f[:,11]>0)&(f[:,7]!=3),(f[:,11]>0)&(f[:,7]==3))]
        if min(map(len,self.bags))<10:raise ValueError("empty counterfactual stratum")
        self.tune,self.test=[np.flatnonzero((f[:,8]==a)&(f[:,9]==1)&(f[:,13]==1)) for a in [6,7]]
        print("SOURCE",self.refs,"BAGS",list(map(len,self.bags)),flush=True)
    def batch(self,ids):
        j=torch.as_tensor(ids,device="cuda")
        h=self.hd[j].long()
        def indexes(length,at,field):
            col=torch.arange(int(length[ids].max()),device="cuda")[None]
            pad=col>=h[:,field,None]
            return (at[j,None]+col).masked_fill(pad,0),pad
        e,ep=indexes(self.ne,self.px,3);a,pad=indexes(self.na,self.py,4)
        pack=self.c[j].float(),self.x[e].float(),self.y[a].float(),ep,pad,h[:,5],self.lp[a].float()
        return pack,h,self.when[a].long(),self.result[j].float()
    def loss(self,model,rng):
        ids=np.concatenate([rng.choice(b,m) for b,m in zip(self.bags,(76,48,24,12))])
        (pack,h,target,r)=self.batch(ids)
        out,av,redeem=model(*pack);pad=pack[4]
        b=h[:,5];alt=h[:,6];good=h[:,12]>0
        chosen=torch.where(good,alt,b)
        i=torch.arange(len(h),device=h.device)
        positive=(h[:,11]>0)&good
        risk=F.softplus(out[:,:,1]).masked_fill(pad,0.).sum(1)/(~pad).sum(1)
        gate=F.binary_cross_entropy_with_logits(out[i,chosen,1],positive.float(),reduction="none")
        rank=F.cross_entropy(out[:,:,0],chosen,reduction="none")
        def weighted(p,y):
            z=F.cross_entropy(p.transpose(1,2),y,reduction="none")
            m=torch.where(y==0,.24,1.).masked_fill(pad,0.)
            return (z*m).sum()/m.sum()
        return (rank*torch.where(good,1.,.4)).mean()+.30*gate.mean()+.15*risk.mean()+.55*weighted(av,target[:,:,0])+.85*weighted(redeem,target[:,:,1])

@torch.inference_mode()
def predict(model,ds,ids):
    p=[];out=[]
    for z in np.array_split(ids,(len(ids)+255)//256):
        value=model.propose(ds.batch(z)[0])
        level,rank=value.max(1);p.append(level.cpu().numpy());out.append(rank.cpu().numpy())
    return np.concatenate(p),np.concatenate(out)

def summarize(ds,ids,level,rank,cut):
    hit=np.flatnonzero(level>=cut);h=ds.h[ids]
    order=np.lexsort((h[hit,2],h[hit,0]))
    _,first=np.unique(h[hit[order],0],return_index=True)
    q=hit[order[first]]
    ok=(rank[q]==h[q,6])&(h[q,10]>0)
    delta=ds.gain[ids[q]][ok];benefit=delta.sum()
    unknown=int((~ok).sum())
    # A proposed move that was not tried is unknown. This penalty is for
    # internal precision selection only, never a claimed score or game label.
    return dict(proposals=len(q),agreement=int(ok.sum()),changed_wins=int((delta>0).sum()),
        changed_losses=int((delta<0).sum()),unknown=unknown,matched_delta=float(benefit),
        initiating=int((ok&(h[q,7]==3)).sum()),cut=float(cut),metric=float(benefit-.12*unknown))
def run(c):
    c.out.mkdir()
    torch.set_num_threads(1);torch.manual_seed(c.seed);rnd=np.random.default_rng(c.seed)
    def update(i,phase="train"):
        save(c.job/"public.json",dict(phase=phase,generation=c.generation,roots=i,
            requested=c.steps,steps=i,workers=1))
    update(0,"collect")
    ds=Archive(c.source);net=Priority(c.width).cuda()
    opt=torch.optim.AdamW(net.parameters(),lr=.00065,weight_decay=.02)
    curve=[];best=None
    for step in range(1,c.steps+1):
        net.train()
        opt.zero_grad(set_to_none=True)
        loss=ds.loss(net,rnd)
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if step%40==0:update(step)
        if step%160==0 or step==c.steps:
            net.eval()
            value,act=predict(net,ds,ds.tune)
            scores=[summarize(ds,ds.tune,value,act,cut) for cut in (-.1,-.25,-.5,-.75,-1.,-1.25,-1.5,-2.,-2.5,-3.,-3.5)]
            eligible=[q for q in scores if q["proposals"]>=9]
            pick=max(eligible or scores,key=lambda z:(z["metric"],z["agreement"],z["cut"]))
            curve.append([step,pick]);print("LIFE",step,round(float(loss.detach()),5),pick,flush=True)
            if best is None or best["metric"]<pick["metric"]:
                best=pick
                checkpoint=copy.deepcopy(dict(step=step,state=net.state_dict(),optimizer=opt.state_dict(),
                      rng=rnd.bit_generator.state,cuda=torch.cuda.get_rng_state(),cpu=torch.get_rng_state()))
    net.load_state_dict(checkpoint["state"]);net.eval()
    values,acts=predict(net,ds,ds.test)
    held=summarize(ds,ds.test,values,acts,best["cut"])
    trial=bool(held["matched_delta"]>0 and best["metric"]>0 and held["metric"]>0 and held["agreement"]>=4)
    model=dict(version=REV,driver=sha(__file__),source=ds.refs,
        width=c.width,cut=best["cut"],state=checkpoint["state"],step=checkpoint["step"])
    torch.save(model,c.out/"lifetime.pt")
    torch.save(dict(**checkpoint,version=REV,source=ds.refs,seed=c.seed,width=c.width),c.out/"restart.pt")
    summary=dict(version=REV,source=ds.refs,trial=trial,sha=sha(c.out/"lifetime.pt"),
               restart=sha(c.out/"restart.pt"),chosen=best,held=held,curve=curve,updates=c.steps,
               parameters=sum(v.numel() for v in net.parameters()),split="6 training, 1 calibration, 1 diagnostic; retained earlier splits",
               note="matched controller continuations only; not bare game results")
    save(c.out/"summary.json",summary);print("LIFETIME",trial,best,held,flush=True)
    update(c.steps,"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--source",type=Path,nargs=2,required=True)
    for k in ("seed","generation","steps","width"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
