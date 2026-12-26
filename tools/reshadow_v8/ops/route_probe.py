"""Randomized physical trial of an entire conditional policy.

Same opening, hidden realization, seat and frozen controllers in every arm.
1st phase only, later phases only, both, the sign-reversed motif, and a
time-permuted motif distinguish cooperation from a useful single change.
No search or tactical helper. Goals are inferred linear functionals of
anonymous action features. The continuation adapts to realized menus.
"""
import argparse,json
from pathlib import Path
import numpy as np
import torch
from public_bundle import load,DirectPolicy
from wave import inputs,game_stream,sha,save,direct,semantics,V8RuleBank
from finish_sequence import anonymous

ARMS=["base","start","continue","linked","opposite","disordered"]
def schedule(seed,count,rank):
    rng=np.random.default_rng(seed+872991)
    return np.stack((1+rng.permutation(count)%7,rng.permutation(count)%rank,
                     2*(rng.permutation(count)%2)-1,rng.permutation(count)%2),1)

def public_offer(g,ctx,menu,blocked,scores,baseline,direction,axis,width,amplitude):
    # Anonymous alternatives are simulated only in policy space on the
    # current visible/feasible menu. No engine calls and no future access.
    i=torch.arange(len(g),device=g.device)
    size=(~blocked).sum(1)
    identity=torch.nn.functional.one_hot(axis,num_classes=width).float()
    ref=menu[i,baseline]
    center=(menu*(~blocked)[:,:,None]).sum(1)/size[:,None]
    common=torch.cat((g[:,:15],ctx,identity,amplitude[:,None],size[:,None]/32.,ref-center),1)
    def preference(sign):
        signvec=sign*direction
        score=(scores+signvec).masked_fill(blocked,-1.e4)
        action=score.argmax(1)
        value=signvec[i,action]
        desc=torch.stack((value,signvec[i,baseline],scores[i,action]-scores[i,baseline],
                      (action!=baseline).float(),score.softmax(1)[i,action]),1)
        return torch.cat((menu[i,action]-ref,desc),1)
    return common,preference(1),preference(-1)

class Motif:
    def __init__(self,c,bank,seat,arms,params,select=None):
        declared=load(c.direct,"cpu")["provenance"]["init"]
        data=torch.load(c.motif,map_location="cuda",weights_only=True)
        if (data["kind"]!="three-turn-motif-1" or declared!=data["base"] or
               sha(Path(__file__).with_name("route_basis.py"))!=data["source"]):
            raise ValueError("unrelated motif")
        self.actor=DirectPolicy(c.direct,bank,len(seat)*2)
        self.code=data["basis"].transpose(1,2).contiguous()
        self.selector=select
        self.owner=torch.as_tensor(seat,device="cuda").long()
        self.opening=torch.full_like(self.owner,-1)
        self.arm=torch.as_tensor(arms,device="cuda").long()
        self.plan=torch.as_tensor(params,device="cuda").long()
        self.launch=torch.full_like(self.owner,-1)
        self.until=torch.full_like(self.owner,-1)
        self.handled=torch.full_like(self.owner,-1)
        self.direction=torch.zeros_like(self.owner)
        self.fulfilled=self.owner.new_zeros(len(seat),dtype=torch.float32)
        self.seen=self.fulfilled.clone()
        self.response=torch.ones_like(self.fulfilled)
        self.edits=[];self.offers=[];self.positions=0
        self.batches=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,q=inputs(head,slab[:,:n],e,a,"cuda")
        gid=q[:,0].long();who=q[:,1].long();turn=q[:,4].long()
        if (q[:,5]>=0).any() or (q[:,7]!=0).any():raise ValueError("oracle")
        own=self.owner[gid]==who;z=gid*2+who;p=self.actor
        raw,h,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[z]);p.h[z]=h
        pick=raw.masked_fill(pad,-torch.inf).argmax(1)
        opening=own&(turn==0)&(self.opening[gid]<0)
        self.opening[gid[opening]]=pick[opening]
        ix=torch.where(own&(turn>0)&(q[:,3]>1))[0]
        if len(ix):
            self.positions+=len(ix)
            extra=slab[:,n:n+24*(e+a)].view(len(gid),e+a,24).to("cuda")[ix]
            key=z[ix];i=gid[ix];t=turn[ix];m=self.arm[i]
            student,_=p.actor.public_actions(ctx[ix],y[ix],legal_pad_mask=pad[ix],with_pairs=False,
                              global_vec=g[ix],entity_feats=x[ix],entity_pad_mask=ep[ix])
            mask=pad[ix]
            scores,cache=p.program.propose(key,t,g[ix],x[ix],y[ix],extra,mask,ep[ix],student.to(raw.dtype))
            scores=scores.float().masked_fill(mask,-1.e4)
            base=scores.argmax(1);move=base.clone()
            first,axis,orientation,scale=self.plan[i].T
            start=(self.launch[i]<0)&(t>=first)
            self.launch[i[start]]=t[start];self.until[i[start]]=t[start]+3
            group=torch.where((self.launch[i]>=0)&(t<self.until[i]))[0]
            if len(group):
                k=group;j=i[k];arm=m[k]
                elapsed=t[k]-self.launch[j];r=torch.arange(len(k),device=g.device)
                entry=start[k]
                next_turn=self.handled[j]!=t[k]
                new=j[next_turn]
                # A plan's influence in later phases is revised using
                # evidence about the actions actually available and taken.
                ratio=self.fulfilled[new]/self.seen[new].clamp_min(1.)
                self.response[new]=torch.where(self.seen[new]>0,.85+.55*torch.tanh(ratio),1.)
                self.handled[new]=t[k][next_turn]
                self.fulfilled[new]=0.;self.seen[new]=0.
                phase=torch.where((arm==5)&(elapsed>0),3-elapsed,elapsed)
                menu=anonymous(y[ix[k]].float());blocked=mask[k];reference=base[k]
                project=self.code[phase,axis[k]]
                activation=(menu*project[:,None,:]).sum(2).masked_fill(blocked,0.)
                count=(~blocked).sum(1)
                activation=(activation-activation.sum(1,keepdim=True)/count[:,None]).masked_fill(blocked,0.)
                unit=activation/torch.sqrt(.25+(activation**2).sum(1)/count)[:,None]
                strength=.80+.70*scale[k].float()
                positive=2.*torch.tanh(.5*unit*(strength*self.response[j])[:,None])
                at=torch.where(entry)[0]
                if len(at):
                    physical=j[at];z0=ix[k[at]]
                    offered=public_offer(g[z0].float(),ctx[z0].float(),menu[at],blocked[at],
                      scores[k[at]],reference[at],positive[at],axis[k[at]],self.code.shape[1],strength[at])
                    if self.selector is None:
                        signed=torch.where(arm[at]==4,-orientation[k[at]],orientation[k[at]])
                        self.batches.append(tuple(u.cpu().numpy() for u in offered))
                    else:
                        signed=self.selector(*offered)
                    self.direction[physical]=signed
                    self.offers.append(torch.stack((physical,t[k[at]],reference[at],count[at],signed),
                                                       1).int().cpu().numpy())
                sign=self.direction[j]
                desired=unit*sign[:,None]
                bias=positive*sign[:,None]
                on=((arm==1)&(elapsed==0))|((arm==2)&(elapsed>0))|(arm>=3)
                adjusted=(scores[k]+bias).masked_fill(blocked,-1.e4).argmax(1)
                actual=torch.where(on,adjusted,reference)
                move[k]=actual
                self.fulfilled[j]+=desired[r,actual].clamp(-2.,2.)
                self.seen[j]+=1.
                hit=torch.where(actual!=reference)[0]
                if len(hit):
                    v=hit;game=j[v];play=actual[v];usual=reference[v]
                    self.edits.append(torch.stack((game,t[k[v]],usual,play,elapsed[v],phase[v],sign[v],
                        axis[k[v]],self.response[game],scores[k[v],play]-scores[k[v],usual]),1).float().cpu().numpy())
            p.program.apply(key,move,cache);pick[ix]=move
        return pick.int().cpu().numpy()

    def save_trace(self,root):
        edits=np.concatenate(self.edits) if self.edits else np.empty((0,10),"f")
        offers=np.concatenate(self.offers)
        gids=offers[:,0]
        if len(np.unique(gids))!=len(gids):raise ValueError("double enrollment")
        records=dict(edits=edits,offers=offers,opening=self.opening.cpu().numpy())
        if self.selector is None:
            for name,x in zip(("state","positive","negative"),zip(*self.batches)):
                records[name]=np.concatenate(x)
        file=root/"proposals.npz";np.savez_compressed(file,**records)
        return records,sha(file)

def run(c):
    if c.count%544:raise ValueError("unpaired training")
    c.out.mkdir();torch.set_num_threads(1)
    bank=V8RuleBank.from_json(c.bank);tab=c.out/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+259201)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    rank=torch.load(c.motif,map_location="cpu",weights_only=True)["basis"].size(2)
    schedule0=schedule(c.seed,c.count,rank)
    owner=seat.repeat(6);n=len(owner);assignment=np.arange(n)%6
    guide=c.out/"guide.bin"
    np.stack((owner,np.full(n,5),np.zeros(n,int),np.full(n,255)),1).astype("u1").tofile(guide)
    save(c.out/"programs.json",dict(seat=seat.tolist(),schedule=schedule0.tolist()))
    save(c.out/"protocol.json",dict(seed=c.seed,split="train",branches=6,roots=c.count,actor=sha(c.direct),
          motif=sha(c.motif),schema="lagged-interventions-1",lines=0,bank=bank.rules_hash,bridge=sha("wave.py"),
          runtime=sha(Path(__file__).with_name("public_bundle.py")),code=sha(__file__),
          engine=sha("bin/DeckSearch.dll"),guide=sha(guide),programs=sha(c.out/"programs.json"),arms=ARMS))
    actor=Motif(c,bank,owner,assignment,schedule0.repeat(6,axis=0))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=6,phase=phase,requested=total,roots=done,steps=rows,
                                   workers=c.workers,games=done))
        print("MOTIF",phase,done,total,int(rows),round(seconds,1),flush=True)
    result,t=game_stream(c.out/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",
                         actor,report,guide=guide,branches=6,details=True)
    won=result[:,1].reshape(-1,6)
    trace,signature=actor.save_trace(c.out)
    opening=trace["opening"].reshape(-1,6)
    score=np.where(won==-2,.5,(won==seat[:,None]).astype(float))
    edits=trace["edits"];games=edits[:,0].astype(int);arm=assignment[games]
    if (np.any((arm==0)|((arm==1)&(edits[:,4]>0))|((arm==2)&(edits[:,4]==0))) or
         np.any(won==-1) or np.any(opening<0) or np.any(np.ptp(opening,1)!=0)):
        raise ValueError("incomplete or corrupted design")
    untouched=~np.isin(np.arange(n),games).reshape(-1,6)
    if np.any(untouched&(score!=score[:,:1])):raise ValueError("unexplained drift")
    def contrast(d):
        return dict(gain=int((d>0).sum()),loss=int((d<0).sum()),net=float(d.sum()),
                  mean=float(d.mean()),se=float(d.std()/len(d)**.5))
    d=score.T
    comps=dict(initial=d[1]-d[0],later=d[2]-d[0],linked=d[3]-d[0],inverted=d[4]-d[0],
           linked_over_initial=d[3]-d[1],init_with_continuation=d[3]-d[2],
           ordered_over_swap=d[3]-d[5],joint_interaction=d[3]-d[2]-d[1]+d[0])
    both=np.intersect1d(games[edits[:,4]==0],games[edits[:,4]>0])
    stats=dict(deals=c.count,complete=c.count,unknown=0,mismatched=0,points=score.sum(0).tolist(),
       trace=signature,receipt=sha(c.out/"arena/games.jsonl"),timing=t,
       edits=np.bincount(arm,minlength=6).tolist(),changed=(~untouched).sum(0).tolist(),
       multiple=np.bincount(both%6,minlength=6).tolist(),opportunities=len(trace["offers"]),
       contrast={name:contrast(x) for name,x in comps.items()})
    np.save(c.out/"terminal.npy",score,allow_pickle=False)
    stats["terminal"]=sha(c.out/"terminal.npy")
    save(c.out/"summary.json",stats)
    print("INTERVENTIONS",stats["points"],stats["contrast"],flush=True)
    report(result,t["rows"],n,n,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("job","out","direct","bank","motif"):p.add_argument("--"+name,type=Path,required=True)
    for name in ("seed","count","workers","lanes"):p.add_argument("--"+name,type=int,required=True)
    run(p.parse_args())
