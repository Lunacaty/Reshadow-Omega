"""Natural paired randomized study starting at the actual mulligan.

Intervene once, on an engine-approved subset offered before turn one.
Randomized non-reference choices are drawn in advance, without replacement.
Every continuation (including the other agent's mulligan) uses the SAME
controller and tactical allowance. No game-specific objective or deck label.
"""
from pathlib import Path
import numpy as np
import torch,json,argparse
from wave import save,sha,direct,inputs,game_stream,semantics,V8RuleBank,verify_rule_compatibility,load_v8_checkpoint

class Opening:
    def __init__(self,c,seats,orders):
        self.model,self.meta=load_v8_checkpoint(c.init,"cuda");self.model.eval()
        n=len(seats)*c.branches;self.b=c.branches
        self.seats=torch.as_tensor(seats,device="cuda")
        self.orders=torch.as_tensor(orders,device="cuda")
        self.mem=torch.zeros(2*n,self.model.cfg.d_model,device="cuda")
        self.first=torch.ones(n,dtype=torch.bool,device="cuda")
        self.data={};self.trace=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();r=j//self.b;arm=j%self.b;actor=q[:,1].long();key=2*j+actor
        logits,h,_=direct(self.model,g,x,y,ep,pad,self.mem[key])
        self.mem[key]=h
        owner=self.seats[r]==actor
        raw=logits.masked_fill(pad,-torch.inf).argmax(1)
        advisor=owner&(q[:,7]==1)&(q[:,5]>=0)
        pick=torch.where(advisor,q[:,5].long(),raw)
        initial=owner & self.first[j]
        if initial.any():
            ids=torch.where(initial)[0];k=j[ids];root=r[ids];aa=arm[ids]
            count=q[ids,3].long()
            if (count>32).any() or (count<self.b).any() or (q[ids,4]!=0).any() or (y[ids,0,0]!=-1).any():
                raise ValueError("expected an observed complete mulligan menu")
            base=raw[ids]
            # Keep baseline at arm zero, random permutation of ALL remaining
            # legal sets. All seats and all alternative counts can occur.
            order=self.orders[root]
            ok=(order<count[:,None])&(order!=base[:,None])
            rank=ok.long().cumsum(1)
            index=(ok&(rank==aa[:,None])).long().argmax(1)
            taken=order.gather(1,index[:,None]).squeeze(1)
            actual=torch.where(aa==0,base,taken)
            if ((aa>0)&(actual==base)).any():raise ValueError("duplicate reference")
            extra=slab[:,end:].to("cuda").view(len(j),e+a,24)
            obj=torch.cat((x[ids],extra[ids,:e]),2)
            act=torch.cat((y[ids,actual],extra[ids,e+actual]),1)
            if not self.data:
                self.data=dict(state=torch.zeros(self.n,16,device="cuda"),
                  held=torch.zeros(self.n,12,76,device="cuda"),action=torch.zeros(self.n,196,device="cuda"),
                  menu=torch.zeros(self.n,5,device="cuda",dtype=torch.int32))
            self.data["state"][k]=g[ids]
            if (q[ids,2]>12).any():raise ValueError("unexpected opening entity count")
            self.data["held"][k,:min(e,12)]=obj[:,:12]
            self.data["action"][k]=act
            self.data["menu"][k]=torch.stack((k,actor[ids],count,base,actual),1).int()
            self.first[k]=False
            pick[ids]=actual
        return pick.int().cpu().numpy()
    @property
    def n(self):return len(self.first)
    def seal(self,out):
        if self.first.any():raise ValueError("unseen openings")
        v={k:x.cpu().numpy() for k,x in self.data.items()}
        m=v["menu"].reshape(-1,self.b,5)
        if (np.ptp(m[:,:,1:4],1)>0).any():raise ValueError("opening disagreement")
        for key in ("held","state"):
            if np.ptp(v[key].reshape(len(m),self.b,-1),1).any():raise ValueError("visible view drift")
        if (np.diff(np.sort(m[:,:,4],1),1)==0).any():raise ValueError("same set twice")
        np.savez_compressed(out,**v)
        return m

def run(c):
    torch.set_num_threads(1);n=c.roots;b=c.branches
    if n%544 or b<2 or b>16:raise ValueError("unbalanced grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+1371)
    ids=np.arange(n);seats=(rng.permutation(272)[ids%272]+ids//272)%2
    orders=np.array([rng.permutation(32) for _ in range(n)])
    guide=root/"guide.bin"
    np.stack((np.repeat(seats,b),np.full(n*b,5),np.full(n*b,c.budget),np.full(n*b,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seats.tolist(),order=orders.tolist()))
    agent=Opening(c,seats,orders)
    verify_rule_compatibility(bank,None,ckpt_meta=agent.meta)
    save(root/"protocol.json",dict(split="train",seed=c.seed,roots=n,branches=b,actor=sha(c.init),budget=c.budget,
          engine=sha("bin/DeckSearch.dll"),code=sha(__file__),bank=bank.rules_hash,bridge=sha("wave.py"),
          programs=sha(root/"programs.json"),guide=sha(guide),scope="randomized non-reference replacements; one pre-deal permutation"))
    def report(out,rows,done,requested,seconds,phase="collect"):
        save(c.job/"public.json",dict(phase=phase,generation=81,roots=done,requested=requested,
             steps=rows,workers=c.workers,games=done))
        print("OPENING",done,requested,rows,round(seconds,1),flush=True)
    result,stats=game_stream(root/"arena",bank,tab,c.seed,n,c.lanes,c.workers,"frontier",agent,report,
                                      branches=b,guide=guide,details=True)
    data=root/"opening.npz"
    menus=agent.seal(data)
    winner=result[:,1].reshape(n,b)
    valid=(winner!=-1).all(1)
    score=np.where(winner==-2,.5,(winner==seats[:,None]).astype("f"))
    savefile=root/"terminal.npz"
    np.savez_compressed(savefile,score=score,known=winner!=-1)
    s=dict(n=n*b,games=n*b,complete=int(valid.sum()),unknown=int((winner==-1).sum()),timing=stats,
         wins=(score[valid]==1).sum(0).tolist(),different=int((np.ptp(score[valid],1)>0).sum()),
         rescued=int(((score[valid,0]==0)&(score[valid,1:].max(1)==1)).sum()),
         all_lost=int((score[valid].max(1)==0).sum()),panel=sha(data),outcomes=sha(savefile),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",s)
    print("SEALED",s["wins"],s["different"],s["rescued"],flush=True)
    report(result,stats["rows"],n*b,n*b,stats["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for t in ("job","out","init","bank"):p.add_argument("--"+t,type=Path,required=True)
    for t in ("seed","roots","branches","budget","workers","lanes"):p.add_argument("--"+t,type=int,required=True)
    run(p.parse_args())

