"""A public policy for ordered future use of a self-selected pair.

Training labels specify anonymous material attributes at the natural issuing
position. At inference both the issue and the timing are model proposals.
No future hand, true target or identity is used. The execution head follows
through the rest of the release turn, including after the two objects leave.
"""
from pathlib import Path
import argparse,json
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
from wave import save,sha
from finish_sequence import anonymous,block
from ordered_events import VERSION as DATA

VERSION="ordered-projects-1"

def piece(x):
    return torch.cat((x[...,:17],x[...,18:52]),-1).half().float()

class Project(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.normalize=nn.LayerNorm(192)
        self.read=block(207,d)
        self.items=block(51,d)
        self.message=block(3*d,d)
        self.issue=nn.Sequential(block(d*5,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,2))
        self.pair=block(3*d,d)
        self.lag=nn.Embedding(3,d)
        self.age=nn.Embedding(3,d)
        self.plan=block(5*d,d)
        self.action=block(166,d)
        self.bind=block(4*d,d)
        self.policy=nn.Sequential(block(7*d,d),nn.LayerNorm(d),nn.SiLU(),nn.Dropout(.07),nn.Linear(d,3))

    def context(self,g,z):
        return self.read(torch.cat((g[:,:15].half().float(),self.normalize(z.half().float())),1))
    def propose(self,g,z,tokens):
        b,n=tokens.shape[:2]
        h=self.context(g,z)
        entities=self.items(tokens)
        width=h.size(-1)
        left=entities[:,:,None].expand(b,n,n,width)
        right=entities[:,None].expand(b,n,n,width)
        ctx=h[:,None,None].expand_as(left)
        return self.issue(torch.cat((left,right,ctx,left*right,ctx*(left-right)),-1))

    def actions(self,g,x,y,z,ep,bad,target,due,age):
        a=self.context(g,z)
        stuff=self.items(piece(x))
        b=self.message(torch.cat((a,
              stuff.masked_fill(ep[:,:,None],0.).sum(1)/(~ep).sum(1,keepdim=True).clamp_min(1),
              stuff.masked_fill(ep[:,:,None],-1.e3).amax(1)),1))
        goals=self.items(target)
        left,right=goals.unbind(1)
        event=self.pair(torch.cat((left,right,left*right),1))
        state=self.plan(torch.cat((b,event,b*event,self.lag(due),self.age(age)),1))
        obj=self.action(anonymous(y.half().float()))
        def entity(k):
            slot=(y[:,:,k]*32).round().long()
            return F.pad(stuff,(0,0,1,0)).gather(1,slot[:,:,None].expand_as(obj))
        item=self.bind(torch.cat((obj,entity(12),entity(13),obj*b[:,None]),2))
        q=self.policy(torch.cat((item,obj,state[:,None].expand_as(item),
              state[:,None]*item,item*left[:,None],item*right[:,None],obj*event[:,None]),2))
        return q.masked_fill(bad[:,:,None],-1.e4)

class Shard:
    def __init__(self,root,ledger,record,c):
        if sha(ledger)!=record["data"] or sha(root/"playbook.npz")!=record["teacher"]:
            raise ValueError("changed supporting data")
        with np.load(ledger,allow_pickle=False) as a:
            query=a["query"].astype(np.int64);chain=a["chain"].astype(np.int64)
            hold=a["validation"]
        with np.load(root/"playbook.npz",allow_pickle=False) as a:
            raw={k:a[k] for k in ("g","x","y","a","p","outcome","actual")}
            h=a["h"].astype(int)
        current=hold[h[:,0]//2]
        qhold=current[query[:,0]];ihold=current[chain[:,0]]
        self.qtest=np.flatnonzero(qhold)
        self.itest=np.flatnonzero(ihold)
        self.qt=np.flatnonzero(~qhold)
        win=raw["outcome"][h[query[:,0],0]]>0
        due=query[:,11:21]
        event=(((due==1).sum(1)>=2)|((due==2).sum(1)>=2))&win
        self.positive=np.flatnonzero((~qhold)&event)
        self.it=np.flatnonzero(~ihold)
        self.parts=[np.flatnonzero((~ihold)&x) for x in (
                  chain[:,0]==chain[:,6],chain[:,3]==0,chain[:,5]>0,
                  raw["actual"][chain[:,0]]!=h[chain[:,0],4])]
        self.sizes=h[:,2:4]
        self.data={**raw,"query":query,"chain":chain,"h":h}
        self.report=dict(name=root.name,query=len(self.qt),orders=len(self.positive),instructions=len(self.it),
              check=len(self.itest),source=record["teacher"])
        if not len(self.it) or not len(self.positive):raise ValueError("no triggered orders")
    def mount(self):
        self.arr={k:torch.from_numpy(v).cuda() for k,v in self.data.items()}
        self.first=[torch.as_tensor(np.r_[0,w.cumsum()[:-1]],device="cuda") for w in self.sizes.T]
    def release(self):
        self.arr=None;self.first=None
    def query(self,indices):
        a=self.arr
        q=a["query"][indices]
        ids=q[:,0];slot=q[:,1:11]
        ok=slot>=0
        feats=piece(a["x"][slot.clamp_min(0)])
        feats.masked_fill_(~ok[:,:,None],0.)
        consecutive=ok[:,:,None]&ok[:,None]&~torch.eye(10,device="cuda",dtype=torch.bool)[None]
        t=q[:,11:21];order=q[:,21:31]
        phase=torch.tensor([1,2],device="cuda")
        due=t[:,:,None]==phase
        target=due[:,:,None]&due[:,None]&((order[:,:,None]<=order[:,None])[:,:,:,None])
        victory=a["outcome"][a["h"][ids,0]]>0
        target=target&victory[:,None,None,None]&consecutive[:,:,:,None]
        legal=q[:,31:41]>0
        return (a["g"][ids].float(),a["a"][ids].float(),feats),target,consecutive,legal
    def act(self,indices):
        a=self.arr;r=a["chain"][indices];pos=r[:,0]
        def span(col,source):
            size=max(1,int(self.sizes[self.data["chain"][indices,0],col].max()))
            u=torch.arange(size,device="cuda")[None]
            pad=u>=a["h"][pos,col+2,None]
            ix=(self.first[col][pos,None]+u).masked_fill(pad,0)
            return a[source][ix].float().masked_fill(pad[:,:,None],0.),pad,ix
        x,ep,_=span(0,"x");y,bad,ix=span(1,"y")
        start=piece(a["x"][r[:,1:3]])
        due=r[:,3];origin=r[:,4]
        inputs=a["g"][pos].float(),x,y,a["a"][pos].float(),ep,bad,start,due,origin-due
        return inputs,a["p"][ix].float().masked_fill(bad,-1.e4),a["actual"][pos].long(),r[:,5],a["h"][pos,4]
    def draw(self,n,rng):
        sample=lambda a,num:rng.choice(a if len(a) else self.it,num)
        sel=np.r_[rng.choice(self.qt,3*n//4),rng.choice(self.positive,n//4)]
        actions=np.concatenate([sample(self.it,n//2)]+[sample(b,n//8) for b in self.parts])
        return self.query(sel),self.act(actions)
def loss(net,packed):
    q,actions=packed
    context,target,valid,legal=q
    score=net.propose(*context)
    # A legal conflict is weighted more strongly, but no action kind or
    # specific resource is a condition of receiving terminal utility.
    parts=F.binary_cross_entropy_with_logits(score,target.float(),
                      reduction="none",pos_weight=score.new_full((2,),15.))
    weight=valid.float()*(1.+.4*(legal[:,:,None]|legal[:,None]).float())
    event=(parts*weight[:,:,:,None]).sum()/(2.*weight.sum().clamp_min(1.))
    logits=score.flatten(1,2).masked_fill(~valid.flatten(1)[:,:,None],-1.e4).transpose(1,2)
    desired=target.flatten(1,2).transpose(1,2).float()
    mass=desired.sum(2)
    selection=-(logits.log_softmax(2)*desired).sum(2)/mass.clamp_min(1.)
    order=selection.sum()/(mass>0).sum().clamp_min(1.)
    inputs,raw,actual,paired,old=actions
    q=net.actions(*inputs);absolute=q[:,:,0];relative=raw+1.5*q[:,:,1]
    # Contrast the actual event-conditioned route against another
    # *feasible input representation*, never against a human move list.
    wrong=(*inputs[:6],inputs[6].roll(1,0),*inputs[7:])
    fake=net.actions(*wrong)
    def ce(v):return F.cross_entropy(v,actual,reduction="none")
    taken=ce(absolute);force=ce(relative)
    edited=actual!=old
    gain=paired.float()
    relevance=1.+.55*gain+.55*edited.float()
    order_margin=F.softplus(.15+taken-ce(fake[:,:,0]))
    insist=F.binary_cross_entropy_with_logits(q[:,:,2].gather(1,actual[:,None]).squeeze(1),
                     edited.float(),pos_weight=q.new_tensor(3.))
    return .48*event+.20*order+((taken+.7*force+.15*order_margin)*relevance).mean()+.1*insist

def issue(net,g,z,tokens,allowed,focus,delay):
    # Find the most promising ordered pair for a nominated moment among
    # resources still available after the chosen first action.
    scores=net.propose(g,z,tokens)
    eligible=allowed[:,:,None]&allowed[:,None,:]&~torch.eye(10,device=g.device,dtype=torch.bool)[None]
    relevant=eligible&(focus[:,:,None]|focus[:,None,:])
    rows=torch.arange(len(g),device=g.device)
    values=scores[rows,:,:,delay-1].masked_fill(~relevant,-1.e4)
    high,choice=values.flatten(1).max(1)
    pair=torch.stack((choice//10,choice%10),1)
    return tokens[rows[:,None],pair],high.sigmoid(),choice

def decode(net,inputs,prior):
    q=net.actions(*inputs)
    first=q[:,:,0]
    mixed=prior.float()+1.5*q[:,:,1]
    own=first.softmax(1);relative=mixed.softmax(1)
    best,action=(own*relative).max(1)
    confidence=q[:,:,2].gather(1,action[:,None]).squeeze(1).sigmoid()
    same=first.argmax(1)==mixed.argmax(1)
    return action,best.sqrt()*(.40+.60*confidence)*(.7+.3*same.float()),same

@torch.inference_mode()
def diagnose(net,banks):
    net.eval()
    acts=[];links=[]
    for b in banks:
        b.mount()
        for start in range(0,len(b.qtest),384):
            context,target,valid,legal=b.query(b.qtest[start:start+384])
            score=net.propose(*context).sigmoid()
            candidate=valid&(legal[:,None]|legal[:,:,None])
            active=candidate.flatten(1).any(1)
            if not active.any():continue
            m=score.masked_fill(~candidate[:,:,:,None],-1.).flatten(1,2)
            best,item=m.max(1)
            hit=target.flatten(1,2).gather(1,item[:,None]).squeeze(1)
            positive=(target&candidate[:,:,:,None]).flatten(1,2)
            rate=positive.sum(1)/candidate.sum((1,2))[:,None].clamp_min(1)
            links.append(torch.stack((best,hit,positive.any(1),rate),2)[active].cpu().numpy())
        order=b.itest[np.argsort(b.sizes[b.data["chain"][b.itest,0],1])]
        for start in range(0,len(order),288):
            inputs,prior,actual,paired,old=b.act(order[start:start+288])
            act,cred,_=decode(net,inputs,prior)
            scrambled=(*inputs[:6],inputs[6].roll(1,0),*inputs[7:])
            shuffled,_,_=decode(net,scrambled,prior)
            acts.append(torch.stack((act,cred,actual,old,paired,shuffled,inputs[7]),1).cpu().numpy())
        b.release()
    action,confidence,actual,base,better,decoy,lag=np.concatenate(acts).T
    proposal=np.concatenate(links)
    selection=[]
    for horizon in range(2):
        score,hit,possible,random=proposal[:,horizon,:].T
        cutoff=float(np.quantile(score,.72))
        eligible=score>=cutoff
        selection.append(dict(offers=len(hit),possible=int(possible.sum()),picked=int(hit.sum()),
              expected_uniform=float(random.sum()),cut=cutoff,issued=int(eligible.sum()),
              reached=int(hit[eligible].sum()),expected_on_issued=float(random[eligible].sum())))
    def scrutinize(sub):
        candidates=[]
        for cutoff in (.08,.14,.20,.26,.34,.41,.52,.64):
            change=sub&(confidence>=cutoff)&(action!=base)
            diff=np.sum(change&(action==actual))-np.sum(change&(base==actual))
            margin=np.sum(change&(action==actual))-np.sum(change&(decoy==actual))
            candidates.append(dict(cut=cutoff,issued=int(change.sum()),gain=int(diff),swap=int(margin)))
        return dict(rows=int(sub.sum()),series=candidates,top=max(candidates,key=lambda z:z["gain"]))
    return dict(proposal=selection,launch=scrutinize(lag>0),settle=scrutinize(lag==0))
def train(c):
    torch.set_num_threads(1);torch.manual_seed(c.seed)
    torch.backends.cuda.matmul.allow_tf32=True
    c.out.mkdir()
    rng=np.random.default_rng(c.seed)
    p=json.loads((c.atlas/"protocol.json").read_text())
    s=json.loads((c.atlas/"summary.json").read_text())
    if p["split"]!="train" or p["version"]!=DATA or p["teacher"]!=sha(c.init) or p["code"]!=sha(Path(__file__).with_name("ordered_events.py")):
        raise ValueError("invalid lineage")
    save(c.out/"protocol.json",dict(split="train",version=VERSION,schedule=sha(c.atlas/"summary.json"),
           seed=c.seed,steps=c.steps,width=c.width,rate=c.rate,batch=c.batch,window=c.window,source=sha(__file__)))
    banks=[]
    for record in s["streams"]:
        name=record["name"]
        folder=c.atlas.parent/("e214" if name.startswith("g") else "")/name
        if folder.name!=name:raise ValueError("bad source")
        bank=Shard(folder,c.atlas/(name+".npz"),record,c)
        banks.append(bank)
        print("PROJECT",bank.report["name"],bank.report["orders"],bank.report["instructions"],flush=True)
        save(c.job/"public.json",dict(generation=38,phase="collect",roots=len(banks),requested=len(s["streams"])))
    if len({r["bank"] for r in s["streams"]})!=1:raise ValueError("inconsistent bank")
    model=Project(c.width).cuda().train()
    opt=torch.optim.AdamW(model.parameters(),lr=c.rate,weight_decay=.035,fused=True)
    rate=torch.optim.lr_scheduler.OneCycleLR(opt,c.rate,total_steps=c.steps,pct_start=.11)
    done=0
    while done<c.steps:
        for i in rng.permutation(len(banks)):
            bank=banks[i];bank.mount()
            for k in range(min(c.window,c.steps-done)):
                opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):
                    e=loss(model,bank.draw(c.batch,rng))
                e.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
                opt.step();rate.step();done+=1
                if done==1 or done%125==0 or done==c.steps:
                    v=round(float(e),6)
                    print("PROJECT-UPDATE",done,c.steps,v,flush=True)
                    save(c.job/"public.json",dict(phase="train",generation=38,steps=done,batches=done,
                        roots=done,requested=c.steps,loss=v))
            bank.release()
            if done==c.steps:break
        temp=c.out/"recovery.partial"
        torch.save(dict(model=model.state_dict(),optimizer=opt.state_dict(),scheduler=rate.state_dict(),
          source=sha(c.out/"protocol.json"),step=done,torch_rng=torch.get_rng_state(),
          cuda_rng=torch.cuda.get_rng_state(),rng=rng.bit_generator.state),temp)
        temp.replace(c.out/"recovery.pt")
    diagnostics=diagnose(model,banks)
    path=c.out/"project.pt"
    gate=lambda k:max(.14,diagnostics[k]["top"]["cut"]) if diagnostics[k]["top"]["gain"]>0 else .52
    torch.save(dict(version=VERSION,width=c.width,state=model.state_dict(),source=sha(__file__),bank=s["streams"][0]["bank"],
          anchor=sha(c.init),issue=[p["cut"] for p in diagnostics["proposal"]],
          launch=gate("launch"),settle=gate("settle"),steps=c.steps),path)
    report=dict(sha=sha(path),training=sha(c.out/"recovery.pt"),steps=done,parameters=sum(x.numel() for x in model.parameters()),
           data=[v.report for v in banks],held=diagnostics,actions=sum(v.report["instructions"] for v in banks),
           peak=torch.cuda.max_memory_allocated())
    save(c.out/"summary.json",report)
    print("SEALED",report["actions"],diagnostics["proposal"],diagnostics["launch"]["top"],diagnostics["settle"]["top"],flush=True)
    save(c.job/"public.json",dict(phase="done",generation=38,steps=done,batches=done,roots=done,requested=c.steps,loss=v))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("init","atlas","out","job"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("width","steps","batch","window","seed"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--rate",type=float,default=.00078)
    train(p.parse_args())
