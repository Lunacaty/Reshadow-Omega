"""Physical stochastic factorial for (preparation × learned execution).

Four independent engine games for each natural deal and seat, not four
marginal statistics from different draws. A public option can be declined
until the first real divergence, after which its time budget expires.
"""
import argparse,json
from pathlib import Path
import torch,numpy as np
from wave import V8RuleBank,save,sha,game_stream,semantics,inputs,direct
from order_policy import Agenda
from public_bundle import DirectPolicy,load
from finish_sequence import Finish,decode,anonymous
from closing_match import MIX,ARMS

def cold(path,base,kind,code,cls):
    x=load(path,"cuda")
    if (x["kind"]!=kind or x["source"]!=sha(Path(__file__).with_name(code)) or x["base"]!=base):
        raise ValueError("incompatible component")
    model=cls(x["width"]).eval().cuda()
    model.load_state_dict(x["state"])
    return model

def feature(g,actor,menu,pad,base,new,roles,foresight,margin,axis):
    # Only *current* visible observations and frozen predictions.
    # Columns used by trace indexing below never appear in this tensor.
    row=torch.arange(len(g),device=g.device)
    public=anonymous(menu)
    a=public[row,base];b=public[row,new]
    shift=roles[row,new]-roles[row,base]
    hint=torch.stack((*foresight,margin,axis.float()),1)
    disagreement=(public*(~pad)[:,:,None]).sum(1)/(~pad).sum(1,keepdim=True).clamp_min(1)
    return torch.cat((g[:,:15],actor,a,b,b-a,disagreement,shift,hint),1)

class Joint:
    def __init__(self,c,bank,seat,start,span,arms,selector=None):
        self.base=DirectPolicy(c.direct,bank,len(seat)*2)
        origin=load(c.direct,"cpu")["provenance"]["init"]
        self.graph=cold(c.order,origin,"ordered-agenda-1","order_policy.py",Agenda)
        self.net=cold(c.finish,origin,"terminal-suffix-1","finish_sequence.py",Finish)
        self.seat=torch.as_tensor(seat,device="cuda")
        self.opening=torch.full_like(self.seat,-1)
        self.start=torch.as_tensor(start,device="cuda")
        self.span=torch.as_tensor(span,device="cuda")
        self.arm=torch.as_tensor(arms,device="cuda")
        self.candidate=torch.full_like(self.seat,-1)
        self.deadline=torch.full_like(self.seat,-1)
        self.contact=torch.full_like(self.seat,-10)
        self.selector=selector
        self.permitted=torch.full_like(self.seat,selector is None,dtype=torch.bool)
        self.suffix=c.variant
        self.trigger=MIX[c.variant]
        self.levels=torch.tensor([2.5,1.5,1.5,4.],device="cuda")
        self.weights=torch.tensor([.25,.65,.23,0.],device="cuda")
        self.records=[];self.forks=[];self.design=[];self.total=0
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:n],e,a,"cuda")
        gid=q[:,0].long();who=q[:,1].long();turn=q[:,4].long()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("tactical helper forbidden")
        own=self.seat[gid]==who;z=gid*2+who;p=self.base
        raw,h,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[z]);p.h[z]=h
        pick=raw.masked_fill(pad,-torch.inf).argmax(1)
        opening=own&(turn==0)&(self.opening[gid]<0);self.opening[gid[opening]]=pick[opening]
        ix=torch.where(own&(turn>0)&(q[:,3]>1))[0]
        if len(ix):
            self.total+=len(ix)
            extra=slab[:,n:n+24*(e+a)].view(len(gid),e+a,24).to("cuda")[ix]
            key=z[ix];i=gid[ix];t=turn[ix];ar=self.arm[i]
            student,_=p.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                            global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            mask=pad[ix]
            scores,cache=p.program.propose(key,t,g[ix],x[ix],y[ix],extra,mask,ep[ix],student.to(raw.dtype))
            scores=scores.masked_fill(mask,-1.e4)
            row=torch.arange(len(i),device=g.device)
            base=scores.argmax(1)
            forecasts=self.graph.resolve(g[ix],ctx[ix],x[ix],y[ix],ep[ix],mask)
            offsets=self.levels*torch.tanh(forecasts/self.levels)
            ordered=(scores+(self.weights*offsets).sum(2)).masked_fill(mask,-1.e4).argmax(1)
            act,res,ind,merit,reach,remain=decode(self.net,g[ix],x[ix],y[ix],ctx[ix],ep[ix],mask,scores)
            active=(merit>=self.trigger)|((self.suffix==5)&(self.contact[i]==t)&(merit>=.12))
            self.contact[i[active]]=t[active]
            chosen=res if self.suffix==4 else act
            # Use the same predeclared eligibility gate for every arm.
            # During an active neural conversion both preparation policies
            # stay out of the way. A fresh opportunity can still arrive.
            begin=(t>=self.start[i])&(self.candidate[i]<0)&(base!=ordered)&~active
            at=torch.where(begin)[0]
            if len(at):
                self.candidate[i[at]]=t[at]
                self.deadline[i[at]]=t[at]+self.span[i[at]]
                v=feature(g[ix][at],ctx[ix][at],y[ix][at],mask[at],base[at],ordered[at],offsets[at],
                     (merit[at],reach[at],remain[at].float()/10.),
                     scores[at,ordered[at]]-scores[at,base[at]],self.span[i[at]])
                if self.selector is not None:
                    self.permitted[i[at]]=self.selector(v)
                self.design.append(v.float().cpu().numpy())
                self.forks.append(torch.stack((i[at],t[at],base[at],ordered[at],q[ix][at,3]),1).int().cpu().numpy())
            before=(ar%2==1)&self.permitted[i]&(self.candidate[i]>=0)&(t<self.deadline[i])&~active
            later=(ar>=2)&active
            movement=torch.where(before,ordered,base)
            plan=torch.where(later,chosen,movement)
            p.program.apply(key,plan,cache);pick[ix]=plan
            hits=torch.where(plan!=base)[0]
            if len(hits):
                k=hits
                rec=torch.stack((i[k],t[k],self.candidate[i[k]],self.deadline[i[k]],base[k],plan[k],
                    before[k],later[k],merit[k],reach[k],remain[k]),1)
                self.records.append(rec.float().cpu().numpy())
        return pick.int().cpu().numpy()
    def seal(self,out):
        records=np.concatenate(self.records) if self.records else np.empty((0,11),'f')
        features=np.concatenate(self.design);links=np.concatenate(self.forks)
        if len(np.unique(links[:,0]))!=len(links):raise ValueError("multiple first disagreements")
        ids=records[:,0].astype(int)
        if (ids%4==0).any() or ((records[:,6]>0)&(ids%2==0)).any() or ((records[:,7]>0)&(ids%4<2)).any():
            raise ValueError("contaminated assignments")
        p=out/"actions.npz"
        np.savez_compressed(p,changes=records,context=features,forks=links)
        count=lambda i:np.bincount(i%4,minlength=4).tolist()
        prep=np.unique(ids[records[:,6]>0]);finish=np.unique(ids[records[:,7]>0])
        made=np.full(1+len(self.arm),100,dtype=int);paid=np.full_like(made,-1)
        take=records[:,6]>0;cash=records[:,7]>0
        np.minimum.at(made,ids[take],records[take,1].astype(int))
        np.maximum.at(paid,ids[cash],records[cash,1].astype(int))
        return dict(file=sha(p),decisions=self.total,edits=count(ids),started=count(prep),
           finished=count(finish),both=count(np.intersect1d(prep,finish)),
           paid_later=count(np.flatnonzero(paid>made)),offers=count(links[:,0]))

def run(c):
    if c.count%544 or c.count<544 or c.variant<=0 or c.variant>=len(MIX):raise ValueError("training grid or variant")
    c.out.mkdir();torch.set_num_threads(1)
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+497921);ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    start=1+rng.permutation(c.count)%7;span=2+rng.permutation(c.count)%2
    n=c.count*4;player=seat.repeat(4)
    guide=c.out/"guide.bin"
    np.stack((player,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist(),start=start.tolist(),span=span.tolist()))
    protocol=dict(seed=c.seed,split="train",branches=4,roots=c.count,actor=sha(c.direct),order=sha(c.order),
          finish=sha(c.finish),execution=ARMS[c.variant],variant=c.variant,schema="physical-plan-interaction-1",
          factors=["base","prepare","execute","prepare_execute"],lines=0,bank=bank.rules_hash,bridge=sha("wave.py"),
          runtime=sha(Path(__file__).with_name("public_bundle.py")),code=sha(__file__),
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"))
    save(c.out/"protocol.json",protocol)
    learner=Joint(c,bank,player,start.repeat(4),span.repeat(4),np.arange(n)%4)
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
            workers=c.workers,games=done))
        print("INTERACT",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",learner,
        report,guide=guide,branches=4,details=True)
    opening=learner.opening.cpu().numpy().reshape(c.count,4)
    winner=result[:,1].reshape(c.count,4)
    ok=(winner!=-1).all(1)&(opening>=0).all(1)&(np.ptp(opening,1)==0)
    score=np.where(winner==-2,.5,(winner==seat[:,None]).astype(float))[ok]
    activity=learner.seal(c.out)
    def contrast(arr):
        return dict(gain=int((arr>0).sum()),loss=int((arr<0).sum()),net=float(arr.sum()),
           mean=float(arr.mean()),se=float(arr.std()/max(1,len(arr))**.5))
    first=score[:,1]-score[:,0];later=score[:,3]-score[:,2]
    high=(score[:,3]>score[:,:3].max(1));low=(score[:,3]<score[:,:3].min(1))
    summary=dict(deals=c.count,complete=int(ok.sum()),unknown=int((winner==-1).sum()),
         mismatched=int((np.ptp(opening,1)!=0).sum()),receipt=sha(c.out/"arena/games.jsonl"),
         points=score.sum(0).tolist(),timing=t,policy=activity,plain=contrast(first),with_finish=contrast(later),
         execution=contrast(score[:,2]-score[:,0]),joint=contrast(score[:,3]-score[:,0]),
         interaction=contrast(later-first),unique_wins=int(high.sum()),unique_losses=int(low.sum()))
    if not ok.all():raise ValueError("physical mismatch")
    save(c.out/"summary.json",summary)
    print("SEALED",int(ok.sum()),summary["points"],summary["interaction"],flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","order","finish"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes","variant"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())