"""Joint transaction planner: repeated opportunities with a single live ledger.
The offered transformation and its continuation are chosen together before
observing anything about subsequent eligibility, other moves, or fresh cards.
"""
from pathlib import Path
import argparse,json
import numpy as np
import torch
from wave import save,sha,load_v8_checkpoint,game_stream,inputs,direct,V8RuleBank,semantics,verify_rule_compatibility
from exchange_grid import describe
from program_value import infer
from open_league import ci

class Controller:
    def __init__(self,c,seat,candidate):
        self.c=c
        self.actor,self.meta=load_v8_checkpoint(c.init,"cuda")
        self.actor.eval()
        h=torch.load(c.kernel,map_location="cuda",weights_only=True)
        if (h["actor"]!=sha(c.init) or h["architecture"]!="public-program-v1" or h["split"]!="train" or
            h["code"]!=sha(Path(__file__).with_name("program_value.py"))):raise ValueError("wrong model")
        self.rules=h["rules"];self.head=h["models"][h["style"]];self.blind=h["models"]["product"]
        self.minimum=h["threshold"]
        n=2*c.count
        self.mem=torch.zeros(2*n,self.actor.cfg.d_model,device="cuda")
        self.seat=torch.as_tensor(seat,device="cuda");self.active=torch.as_tensor(candidate,device="cuda")
        self.until=torch.full((n,),-1,device="cuda",dtype=torch.long)
        self.mode=torch.zeros(n,device="cuda",dtype=torch.long)
        self.trace=[];self.pred=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        end=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
        j=q[:,0].long();actor=q[:,1].long();turn=q[:,4].long()
        key=2*j+actor
        score,m,context=direct(self.actor,g,x,y,ep,pad,self.mem[key]);self.mem[key]=m
        logits=score.masked_fill(pad,-torch.inf);base=logits.argmax(1)
        own=actor==self.seat[j//2];active=own & (j==self.active[j//2])
        row=torch.arange(len(j),device="cuda")
        ext=slab[:,end:].to("cuda")
        u=ext[:,:-2*a].view(len(j),e+a,24)
        info=ext[:,-2*a:].view(len(j),a,2).long()
        labels=info[:,:,0];flow=info[:,:,1]
        choice=base.clone()
        adopt=torch.zeros_like(j);strike=torch.zeros_like(j);shadow=torch.zeros_like(j)
        offered=own & (labels.amax(1)>=2)
        if offered.any():
            obj=torch.cat((x,u[:,:e]),2);act=torch.cat((y,u[:,e:]),2)
            n=int(labels.max())
            # Padded zeros are masked; a move is chosen among real members.
            candidates=torch.stack([logits.masked_fill(labels!=token,-torch.inf).argmax(1)
                              for token in range(1,n+1)],1)
            good=offered[:,None] & (labels.gather(1,candidates)==torch.arange(1,n+1,device="cuda")[None])
            ix,local=torch.where(good);move=candidates[ix,local]
            desc=describe(g[ix],obj[ix],act[ix],ep[ix],context[ix],move,base[ix])
            estimates=[]
            for headnet in (self.head,self.blind):
                value=infer(desc,headnet)
                matrix=torch.full((len(j),n,3),-torch.inf,device="cuda")
                matrix[ix,local]=value
                estimate,proposed=matrix.flatten(1).max(1)
                estimates.append((value,estimate,proposed))
            value,best,decision=estimates[0]
            other,blind,policy=estimates[1]
            # Never substitute a different action just because we cross
            # the kernel's confidence threshold on a timing-only program.
            take=active & offered & (best>self.minimum)
            choice=torch.where(take,candidates[row,decision//3],base)
            adopt=torch.where(take,decision+1,adopt)
            shadow=torch.where(offered & (blind>self.minimum),policy+1,shadow)
            self.pred.append(torch.cat((torch.stack((j[ix],turn[ix],local+1,move,base[ix]),1).float(),
                                        value,other),1).cpu().numpy())
            self.mode[j]=torch.where(offered,adopt,self.mode[j])
            self.until[j]=torch.where(offered,-1,self.until[j])
        valid=active & (self.mode[j]>0) & ~offered
        arm=(self.mode[j]-1)%3
        play=(flow==1)&~pad
        accelerate=valid & (arm==1) & play.any(1)
        fast=logits.masked_fill(~play,-torch.inf).argmax(1)
        other=(flow==0)&~pad
        defer=valid & (arm==2) & (flow[row,base]>0) & other.any(1) & ((self.until[j]<0)|(turn==self.until[j]))
        slow=logits.masked_fill(~other,-torch.inf).argmax(1)
        self.until[j]=torch.where(defer,turn,self.until[j])
        choice=torch.where(accelerate,fast,torch.where(defer,slow,choice))
        strike=torch.where(accelerate,1,torch.where(defer,2,0))
        tape=torch.stack((j,turn,q[:,3].long(),base,choice,offered.long(),labels[row,base],labels[row,choice],
                     adopt,shadow,self.mode[j],strike,flow[row,base],flow[row,choice]),1).int().cpu().numpy()
        self.trace.append(tape[own.cpu().numpy()])
        return tape[:,4].copy()

def run(c):
    torch.set_num_threads(1)
    if c.count%784 or c.count<784:raise ValueError("full conditioned grid")
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat
    ctrl=play^1
    owner=np.repeat(seat,2)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),
               np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    save(root/"protocol.json",dict(seed=c.seed,script=sha(__file__),bridge=sha("wave.py"),
        engine=sha("bin/DeckSearch.dll"),weights=sha(c.init),kernel=sha(c.kernel),
        solver=0,bank=bank.rules_hash,split="evaluation only",assignment=sha(root/"assignment.json"),
        guide=sha(guide),count=c.count,scope="same G81; repeated coupled transactions; no search; normal shuffles"))
    student=Controller(c,seat,play)
    if student.rules!=bank.rules_hash:raise ValueError("wrong rule revision")
    verify_rule_compatibility(bank,None,ckpt_meta=student.meta)
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1]
        known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=81,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("COUPLED",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"eval",
              student,report,guide=guide,details=True,transactions=True,same_source=True,compact=True,yoked=True,repeat_transactions=True)
    tape=np.concatenate(student.trace)
    np.savez_compressed(root/"moves.npz",tape=tape,pred=np.concatenate(student.pred) if student.pred else np.empty((0,11)))
    hits=np.bincount(tape[:,0],weights=tape[:,3]!=tape[:,4],minlength=2*c.count)
    if hits[ctrl].any():raise ValueError("baseline changed")
    raw=[json.loads(line) for line in (root/"arena/games.jsonl").open()]
    runs={r["id"]:r for r in raw}
    cells=set()
    for i in ids:
        x=runs[play[i]];y=runs[ctrl[i]]
        if x["lseat"]!=seat[i] or y["lseat"]!=seat[i] or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first")):
            raise ValueError("nonmatching opening")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing orientation")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    same=(hits[play]==0)
    price=(valid&same&(delta!=0))
    if price.any():print("UNCONTROLLED",int(price.sum()),flush=True)
    def stats(mask):
        use=mask&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
               control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
               control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
               losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    ci95=ci(delta[valid].tolist())
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(np.ones(len(seat),bool)),active_effect=stats(~same),
        unchanged_mismatch=int(price.sum()),score_gain=float(delta[valid].mean()),gain_ci95=ci95,
        edits=int(hits.sum()),touched=int((hits>0).sum()),offered=int((tape[:,5] & np.isin(tape[:,0],play)).sum()),adopted=int((tape[:,8]>0).sum()),
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"timing",t["seconds"],s["offered"],s["adopted"],s["edits"],s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","init","kernel","bank"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    run(p.parse_args())

