"""Joint preference over a *realized* public intervention and its payoff.

Use aligned deals only. Test suffixes are used only to measure the fixed
objective. At deployment each menu is scored from the current state and
the prefix of this physical player, not a proposal, test, or future plan.
"""
import argparse,json
from pathlib import Path
from itertools import combinations
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from episode_memory import encode_state,encode_act
from future_response import Response,cuda
from wave import save,sha

def restore(path):
    d=torch.load(path,weights_only=True,map_location="cuda")
    if d["kind"]!="action-response-1" or d["source"]!=sha(Path(__file__).with_name("future_response.py")):
        raise ValueError("forecast revision")
    m=Response(d["width"]).cuda().eval();m.load_state_dict(d["state"]);m.requires_grad_(False)
    return d,m

def describe(net,context,action):
    # Only public prediction features. No outcome labels or winning identity,
    # and no return head from the older predictor.
    move=net.event(action)
    h,_=net.proposal(context,move)
    future=net.portfolio(h).reshape(-1,2,190)
    changes=net.changes(h).reshape(-1,3,222)
    signals=torch.cat((net.length(h).sigmoid(),changes.abs().mean(2),future.abs().mean(2)),1)
    return torch.cat((context,move,h,move*context,action,signals),1)

class Preference(nn.Module):
    def __init__(self,dimension,width):
        super().__init__()
        self.register_buffer("scale",torch.ones(dimension))
        self.register_buffer("mean",torch.zeros(dimension))
        self.linear=nn.Linear(dimension,1,bias=False)
        self.match=nn.Sequential(nn.Linear(dimension,width),nn.LayerNorm(width),nn.SiLU(),nn.Dropout(.2),
                              nn.Linear(width,1,bias=False))
        nn.init.zeros_(self.linear.weight);nn.init.zeros_(self.match[-1].weight)
    def forward(self,x):
        f=((x-self.mean)/self.scale).clamp(-3.,3.)
        raw=(.18*self.linear(f)+self.match(f)).squeeze(-1)
        return 1.75*torch.tanh(raw/1.75)

def offsets(count):return np.r_[0,count.cumsum()]
def observation(z,h):
    sequences=[]
    x=np.concatenate((z["x"],z["xe"]),1)
    a=np.concatenate((z["y"],z["ye"]),1)
    g=z["g"]
    lo=offsets(h[:,2])
    for k in range(0,len(h),1536):
        ids=np.arange(k,min(k+1536,len(h)))
        col=np.arange(int(max(1,h[ids,2].max())))[None]
        mask=col<h[ids,2,None]
        begin=(lo[ids,None]+col)*mask
        state=encode_state(cuda(g[ids]),cuda(x[begin]),cuda(~mask,torch.bool))
        sequences.append(state.half().cpu().numpy())
    return np.concatenate(sequences),np.asarray(encode_act_numpy(a))
def encode_act_numpy(a):
    return np.concatenate([encode_act(torch.from_numpy(a[k:k+20000])).numpy()
                           for k in range(0,len(a),20000)])
def identity(h,state,menu,start,idx):
    return (h[idx,1],h[idx,2],state[idx].tobytes(),menu[start[idx]:start[idx+1]].tobytes())

class Sealed:
    def __init__(self,folder,d,old_rng):
        read=lambda k:json.loads((folder/k).read_text())
        p,s,r=map(read,("protocol.json","summary.json","arena/design.json"))
        rule=p.get("schema","harvest")
        online=rule=="harvest"
        if online:
            guide=read("assignment.json")
            n=p["count"];k=2
            if (not p.get("harvest") or not p.get("learn_live") or p["solver"] or s["incomplete"] or
                s["unchanged_mismatch"] or p["weights"]!=d["actor"] or
                p["assignment"]!=sha(folder/"assignment.json")):raise ValueError("invalid harvest")
            data="playbook.npz";receipt=s["teacher"]["file"]
        else:
            guide=read("programs.json")
            n=p["roots"];k=p["branches"]
            if (p["init"]!=d["actor"] or r["mode"]!="frontier" or r["siblings"]!=k or
                r["train_cells"]!=272 or s["mismatched"] or p["programs"]!=sha(folder/"programs.json")):
                raise ValueError("wrong frontier")
            data={"antithetic-bids-1":"book.npz","public-junction-1":"junction.npz",
                  "public-junction-2":"junction.npz","whole-basket-v1":"public.npz",
                  "inventory-coverage-1":"public.npz","rolling-plan-1":"public.npz"}[rule]
            receipt=s["trajectory"]["file"]
        if (p["split"]!="train" or p["seed"]!=r["seed"] or p["bank"]!=d["bank"] or
            s["unknown"] or s["complete"]!=n or receipt!=sha(folder/data) or
            s["receipt"]!=sha(folder/"arena/games.jsonl")):raise ValueError("unsealed")
        games=sorted(map(json.loads,(folder/"arena/games.jsonl").open()),key=lambda u:u["id"])
        if len(games)!=n*k or any(q["id"]!=i or q["i"]!=i//k or not q["known"] or
            any(q[key]!=games[i-i%k][key] for key in ("deck0","deck1","first","shuffle"))
            for i,q in enumerate(games)):raise ValueError("not same deal")
        outcomes=np.array([.5 if q["winner"]==-2 else float(q["winner"]==guide["seat"][i//k])
                           for i,q in enumerate(games)]).reshape(n,k)
        exclude=np.zeros(n,dtype=bool)
        if receipt in d["inputs"]:
            # Reconstruction in exact pretraining order. Preserve all previous
            # local validation folds, even though they are not external tests.
            if d["inputs"][old_rng[0]]!=receipt:raise ValueError("out-of-order forecast inputs")
            old_rng[0]+=1;exclude=old_rng[1].permutation(n)%8==0
        if rule=='public-junction-1':exclude|=np.random.default_rng(p['seed']+349).permutation(n)%4==0
        if rule=='whole-basket-v1':exclude|=np.random.default_rng(p['seed']+1193).permutation(n)%5==0
        if online:exclude=np.random.default_rng(302441+p["seed"]).permutation(n)%6==0
        with np.load(folder/data,allow_pickle=False) as z:
            raw=z["h"].astype(int)
            if data=="book.npz":
                state=z["state"];menu=z["act"]
                h=raw[:,[0,1,2,3,5]]
                tactical=np.zeros(len(h),bool)
            else:
                state,menu=observation(z,raw)
                h=raw[:,[0,1,3,4,5]]
                if online:h[:,4]=z["actual"]
                tactical=raw[:,6].astype(bool) if rule in ("whole-basket-v1","inventory-coverage-1") else np.zeros(len(h),bool)
        starts=offsets(h[:,2])
        if (len(menu)!=starts[-1] or (h[:,4]<0).any() or (h[:,4]>=h[:,2]).any() or
            (h[:,3]<0).any() or (h[:,3]>=h[:,2]).any()):raise ValueError("bad legal menu")
        self.seed=p["seed"];self.n=n;self.branch=k;self.outcomes=outcomes
        self.h=h;self.state=state;self.menu=menu;self.starts=starts
        self.tactical=tactical;self.exclude=exclude
        self.order=np.argsort(h[:,0],kind="stable")
        self.lane=offsets(np.bincount(h[:,0],minlength=n*k))
        self.history=None
        if data=="junction.npz":
            # The timeline supplies the real actions before the identified
            # pivot. It never supplies a state after the decision being scored.
            path=folder/"timeline.npz"
            if s["trajectory"]["trace"]!=sha(path):raise ValueError("timeline")
            with np.load(path,allow_pickle=False) as f:
                trace=f["step"];idx=np.argsort(trace[:,0],kind="stable")
                at=idx[trace[idx,5]>0]
                if not np.array_equal(trace[at,0],h[self.order,0]):raise ValueError("clock")
                self.history=(trace[idx,0],f["state"][idx],f["operation"][idx],np.flatnonzero(trace[idx,5]>0))
        self.note=dict(source=folder.name,kind=rule,seed=self.seed,sha=receipt,origins=n,excluded=int(exclude.sum()))
    def contrasts(self,offset):
        # At the first behavioral fork, the public prefix is exactly shared.
        # A later opponent response can differ. Count each physical deal once.
        h=self.h;rows=[];count=0
        for origin,score in enumerate(self.outcomes):
            if self.exclude[origin] or np.ptp(score)<1:continue
            people=np.arange(origin*self.branch,(origin+1)*self.branch)
            lanes=[self.order[self.lane[i]:self.lane[i+1]] for i in people]
            used=set()
            for left,right in combinations(range(self.branch),2):
                if abs(score[left]-score[right])!=1:continue
                if self.history is not None and left//4!=right//4:continue
                a,b=(left,right) if score[left]>score[right] else (right,left)
                ia=lanes[a];ib=lanes[b]
                cut=min(len(ia),len(ib))
                x=np.flatnonzero(h[ia[:cut],4]!=h[ib[:cut],4])
                if not len(x):continue
                pos=x[0];pa,pb=ia[pos],ib[pos]
                if self.tactical[pa] or self.tactical[pb] or identity(h,self.state,self.menu,self.starts,pa)!=identity(h,self.state,self.menu,self.starts,pb):continue
                def branch(seq):
                    next_rows=seq[pos+1:]
                    later=next_rows[(h[next_rows,1]<=h[pa,1]+2)&(h[next_rows,3]!=h[next_rows,4])&~self.tactical[next_rows]]
                    return np.r_[seq[pos],later[:12]]
                win,loss=branch(ia),branch(ib)
                # Repetition of identical alternatives cannot add leverage.
                key=tuple(tuple((int(h[i,1]),int(h[i,4])) for i in seq) for seq in (win,loss))
                if key in used:continue
                used.add(key)
                rows.append((origin+offset,win,loss))
                count+=1
        self.note.update(contrasts=count,distinct=len({a for a,_,_ in rows}),
            extended=sum(len(b)+len(c)>2 for _,b,c in rows))
        return rows
    @torch.no_grad()
    def vectors(self,d,net,indices):
        if self.history is not None:
            ids,scene,move,pivots=self.history
        else:
            ids=self.h[self.order,0]
            scene=self.state[self.order]
            move=self.menu[self.starts[self.order]+self.h[self.order,4]]
            pivots=np.arange(len(ids))
        # Histories are processed from the beginning of each game. Only the
        # score at a pre-action public decision is retained for the policy.
        offsets_game=offsets(np.bincount(ids,minlength=self.n*self.branch))
        length=np.diff(offsets_game)
        all_ctx=torch.zeros(len(ids),net.width,device="cuda")
        for l in range(0,len(length),256):
            games=np.arange(l,min(len(length),l+256))
            col=np.arange(length[games].max())[None]
            valid=col<length[games,None]
            pos=(offsets_game[games,None]+col)*valid
            ctx,_=net.encode(cuda(scene[pos])/d["scale"],cuda(move[pos])/d["weight"])
            all_ctx[cuda(pos[valid],torch.long)]=ctx[cuda(valid,torch.bool)]
        chronological=np.argsort(self.order)[indices]
        ctx=all_ctx[cuda(pivots[chronological],torch.long)]
        q=self.starts[indices]
        placements=q[:,None]+self.h[indices,3:5]
        act=cuda(self.menu[placements.reshape(-1)])/d["weight"]
        features=describe(net,ctx.repeat_interleave(2,0),act)
        if not torch.isfinite(features).all():raise ValueError("nonfinite response")
        return features.reshape(len(ctx),2,-1)

class Paths:
    def __init__(self,c):
        d,net=restore(c.response)
        old_rng=[0,np.random.default_rng(d["seed"]+164279)]
        self.notes=[];origin=0;address=1
        features=[];items=[];origin_id=[]
        seeds=set()
        for path in c.inputs:
            doc=Sealed(path,d,old_rng)
            if doc.seed in seeds:raise ValueError("duplicate origin pool")
            seeds.add(doc.seed)
            pairs=doc.contrasts(origin)
            if not pairs:raise ValueError("empty preference pool")
            used=np.unique(np.concatenate([seq for _,a,b in pairs for seq in (a,b)]))
            grid=np.zeros((len(pairs),2,13),dtype=int)
            for pos,(o,a,b) in enumerate(pairs):
                grid[pos,0,:len(a)]=address+np.searchsorted(used,a)
                grid[pos,1,:len(b)]=address+np.searchsorted(used,b)
                origin_id.append(o)
            x=doc.vectors(d,net,used)
            features.append(x);items.append(grid)
            origin+=doc.n;address+=len(used)
            self.notes.append(doc.note)
            print("ROUTES",doc.note,flush=True)
            save(c.job/"public.json",dict(generation=6,phase="collect",roots=len(features),requested=len(c.inputs)))
            del doc
        self.bank=d["bank"];self.init=d["actor"];self.width=d["width"]
        if old_rng[0]!=len(d["inputs"]):raise ValueError("reconstruct forecast exclusion first")
        self.grid=cuda(np.concatenate(items),torch.long)
        self.features=torch.cat([torch.zeros_like(features[0][:1]),*features])
        origins=np.array(origin_id)
        distinct,count=np.unique(origins,return_counts=True)
        hold=np.random.default_rng(c.seed+23).permutation(len(distinct))%5==0
        self.held=hold[np.searchsorted(distinct,origins)]
        self.train=~self.held
        self.weight=1./count[np.searchsorted(distinct,origins)]
        self.val_w=cuda(self.weight)
        self.proof=[int((~hold).sum()),int(hold.sum())]
    def forward(self,net,index,joint):
        ids=self.grid[index];batch=len(ids)
        # Score each recorded action only once. The two choices at the
        # shared root are compared directly. Later preference differences
        # are measured against each lane's own unchanged controller.
        items,inverse=torch.unique(ids.reshape(-1),return_inverse=True)
        pred=net(self.features[items])
        r=pred[inverse].reshape(batch,2,13,2)
        pivot=r[:,0,0,1]-r[:,1,0,1]
        diff=(r[...,1]-r[...,0])[:,:,1:]
        present=(ids[:,:,1:]!=0)
        sums=(diff*present).sum(2)/present.sum(2).clamp_min(1).float().sqrt()
        after=sums[:,0]-sums[:,1]
        score=pivot+joint*after
        return score,pivot,after,pred
    @torch.no_grad()
    def evaluate(self,net,index,joint):
        score,pivot,after,_=self.forward(net,index,joint)
        w=self.val_w[index];w=w/w.sum()
        report=lambda x:dict(nll=float((F.softplus(-x)*w).sum()),acc=float((((x>0).float()+.5*(x==0))*w).sum()))
        active=(self.grid[index,:,1]>0).any(1)
        return dict(rows=len(pivot),pair=report(pivot),complete=report(score),
              linked=int(active.sum()),later_nll=float(F.softplus(-after[active]).mean()) if active.any() else None)
def fit(data,c,joint,seed):
    torch.manual_seed(seed);rng=np.random.default_rng(seed)
    model=Preference(data.features.size(2),c.width).cuda()
    active=np.flatnonzero(data.train)
    subset=torch.unique(data.grid[active])
    subset=subset[subset>0]
    z=data.features[subset].flatten(0,1)
    model.scale.copy_(z.std(0).clamp_min(.15));model.mean.copy_(z.mean(0))
    optimizer=torch.optim.AdamW(model.parameters(),lr=.00065,weight_decay=.1)
    priors=data.weight[active];priors/=priors.sum()
    for step in range(1,c.updates+1):
        ids=rng.choice(active,160,replace=True,p=priors)
        score,first,after,pred=data.forward(model,ids,joint)
        obj=.65*F.softplus(-score).mean()+.35*F.softplus(-first).mean()+.15*pred.square().mean()
        optimizer.zero_grad(set_to_none=True)
        obj.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),.8,error_if_nonfinite=True)
        optimizer.step()
        if step%50==0 or step==c.updates:
            save(c.job/"public.json",dict(generation=6,phase="train",roots=step+int(joint>0)*c.updates,
                       requested=2*c.updates,loss=float(obj.detach()),steps=step))
    model.eval()
    validation=data.evaluate(model,np.flatnonzero(data.held),joint)
    # Store the ability to resume, not just an inference export.
    return dict(model=model.state_dict(),optimizer=optimizer.state_dict(),coefficient=joint,seed=seed),validation

def run(c):
    c.out.mkdir()
    torch.set_num_threads(1)
    data=Paths(c)
    saved={};metrics={}
    for variant,weight in (("single",0.),("plan",.70)):
        saved[variant],metrics[variant]=fit(data,c,weight,c.seed)
        print("RESULT",variant,metrics[variant],flush=True)
    dst=c.out/"preference.pt"
    torch.save(dict(kind="trajectory-preference-1",source=sha(__file__),response=sha(c.response),bank=data.bank,
        actor=data.init,features=data.features.size(2),width=c.width,body=saved,seeds=[f["seed"] for f in data.notes],
        proofs=[f["sha"] for f in data.notes],steps=c.updates),dst)
    save(c.out/"summary.json",dict(split="train",sha=sha(dst),groups=data.proof,metrics=metrics,inputs=data.notes,
                  response=sha(c.response),seed=c.seed,updates=c.updates,peak_mib=int(torch.cuda.max_memory_allocated()/2**20)))
    save(c.job/"public.json",dict(generation=6,phase="done",roots=2*c.updates,requested=2*c.updates,steps=2*c.updates))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","response"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inputs",nargs="+",type=Path,required=True)
    for k in ("seed","width","updates"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())
