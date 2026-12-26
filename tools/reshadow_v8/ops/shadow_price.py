"""Learn a price for the precise public boundary at which a plan gives up control.

Keep the original vote and hidden-world sampler intact. In training only,
one world allocated by the engine BEFORE the vote continues to terminal in
all six branches. The original score is committed at the public quote,
before any labels exist. Joining outcomes happens after the whole match.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
import torch
import numpy as np
from wave import save,sha,game_stream,semantics,V8RuleBank
from open_league import ci
from development import Survey
from projection_bundle import unpack
from program_student import CAPSULE

VERSION="dueling-settlement-1"

def layout(head,slab,e,a,ix):
    # All frames here are from the seat about to pass. Remove ordinals.
    # Displayed gameplay descriptors are copied in exactly the form used
    # by the public actor, with no hypothetical deck realization.
    off=16+52*e+172*a
    x=slab[ix,16:16+52*e].reshape(-1,e,52)
    role=slab[ix,off:off+24*e].reshape(-1,e,24)
    return slab[ix,:15].half(),torch.cat((x[:,:,:17],x[:,:,18:],role),2).half()

class Priced(Survey):
    def __init__(self,c,bank,table,owner,active,start,train,modify,quote=None):
        super().__init__(c,bank,table,owner,active,start)
        self.owner=owner
        self.quotes=[]
        self.samples=train
        self.revised=modify
        self.quote=quote
        self.changes=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        out=super().__call__(step,head,slab,e,a)
        gid,who,number,_,turn=head[:,:5].T
        slot=head[:,8]
        # -2 or below is the pre-existing code for the exact afterstate
        # at which the actor is about to pass in a sampled world.
        virtual=out[:,1]<-1
        if np.any(virtual&((who!=self.owner[gid])|(slot<1)|(head[:,6]!=3))):
            raise ValueError("quote outside actor horizon")
        physical=(who==self.owner[gid])&(slot==0)&(turn>0)&(out[:,1]==-1)
        if self.samples:
            off=16+52*e
            end=slab.numpy()[np.arange(len(out)),off+172*out[:,0]+7]>0
            physical&=end
            ix=np.flatnonzero(physical|virtual)
        else:
            ix=np.flatnonzero(virtual&self.revised[gid])
        if not len(ix):return out
        count=number[ix]
        mask=np.arange(e)[None,:]<count[:,None]
        g,x=layout(head,slab,e,a,ix)
        old=out[ix,1].copy()
        keys=torch.as_tensor(gid[ix]*self.stride+slot[ix],device="cuda").long()
        hist=self.mem[2*keys+self.seats[gid[ix]]].half()
        if self.samples:
            origin=self.at[gid[ix]].cpu().numpy()
            meta=np.stack((gid[ix],slot[ix],origin,turn[ix],count,old),1).astype(np.int32)
            self.quotes.append((meta,g.numpy(),x[mask].numpy(),hist.cpu().numpy()))
        else:
            prior=(-2-old)/1.e6
            new=self.quote(g,x,hist,mask,prior)
            if not np.isfinite(new).all() or (new<0).any() or (new>1).any():
                raise ValueError("bad closing value")
            out[ix,1]=-2-np.rint(new*1.e6).astype(np.int32)
            self.changes.append(np.column_stack((gid[ix],slot[ix],turn[ix],old,out[ix,1])).astype(np.int32))
        return out

def join(root,raw,owner,record):
    h,g,x,m=map(np.concatenate,zip(*record))
    record.clear()
    if h[:,4].sum()!=len(x) or any(not np.isfinite(t).all() for t in (g,x,m)):
        raise ValueError("unaligned actor observations")
    # Keep recoverable public inputs if the receipt join is interrupted.
    p=root/"boundary.npz"
    np.savez_compressed(p,h=h,g=g,x=x,m=m)
    lookup={};final=[];quotes=[];groups=[]
    def outcome(a,i):
        if a is None:return -3
        if a==-1:return -2
        if a==-2:return 0
        return 1 if a==owner[i] else -1
    for i,game in raw.items():
        for b in game["ballot"]["reviews"]:
            q=(i,b["turn"])
            if q in lookup or len(b["terminals"])!=18:raise ValueError("query key collision")
            w=int(b["creditWorld"] if "creditWorld" in b else b["credit_world"])
            a=np.array([outcome(r,i) for r in b["terminals"]]).reshape(3,6)
            f=np.array([outcome(r,i) for r in b["finished"]]).reshape(3,6)
            if not 0<=w<3 or np.any((f!=a)&((np.arange(3)[:,None]!=w)|(a!=-3))) or (f[w]==-3).any():
                raise ValueError("wrong post-vote scope")
            lookup[q]=len(groups)
            groups.append((i,b["turn"],w,b["program"]));quotes.append(a);final.append(f[w])
    groups=np.asarray(groups);quotes=np.asarray(quotes);final=np.asarray(final)
    qix=np.full(len(h),-1,dtype=np.int32)
    observed=np.full(len(h),-3,dtype=np.int8)
    index=np.full(quotes.shape,-1,dtype=np.int32)
    for j,(i,slot,turn,t,n,y) in enumerate(h):
        if slot==0:
            if y!=-1:raise ValueError("untagged physical price")
            observed[j]=outcome(raw[i]["winner"],i)
            continue
        k=lookup[i,turn];qix[j]=k
        w,r=divmod(slot-1,6)
        if index[k,w,r]>=0 or quotes[k,w,r]!=-3 or t<turn+2:raise ValueError("shadow linkage")
        index[k,w,r]=j
        if groups[k,2]==w:observed[j]=final[k,r]
    if not np.array_equal(index>=0,quotes==-3):raise ValueError("lost quoted branch")
    selected=index[np.arange(len(index)),groups[:,2]]
    rates=(quotes.astype(float)+1)/2
    mask=index>=0
    rates[mask]=(-2-h[index[mask],5])/1.e6
    active=np.all(final>=-1,1)
    labelled=active[:,None]&(selected>=0)
    possible=labelled.sum(1)>1
    old=rates[np.arange(len(rates)),groups[:,2]]
    same=old[:,:,None]-old[:,None,:];goal=final[:,:,None]-final[:,None,:]
    diff=np.triu(labelled[:,:,None]&labelled[:,None,:]&(goal!=0),1)
    actual=diff&(same!=0)
    f=root/"after_play.npz"
    np.savez_compressed(f,cohort=groups,truth=final,at_vote=quotes,price=rates,
        lookup=index,observation=observed,group=qix,selected=selected)
    return dict(boundary=sha(p),labels=sha(f),input=list(h.shape),hidden=list(m.shape),public=list(x.shape),
          comparisons=len(groups),complete=int(active.sum()),incomplete=int((~active).sum()),
          physical=int((h[:,1]==0).sum()),quotes=int((h[:,1]>0).sum()),
          extended=int(labelled.sum()),before=int(((np.max(quotes[np.arange(len(groups)),groups[:,2]],1)==1)&
            (quotes[np.arange(len(groups)),groups[:,2]]==-1).any(1)).sum()),
          differing=int(((np.ptp(final,1)>0)&active).sum()),paired_opportunities=int(possible.sum()),
          changed_winner=int(diff.any((1,2)).sum()),comparisons_with_opposite_outcomes=int(diff.sum()),
          old_correct=int((actual&(same*goal>0)).sum()),old_wrong=int((actual&(same*goal<0)).sum()),
          old_equal=int((diff&~actual).sum()))
def run(c):
    train=c.mode=="collect"
    grid=272 if train else 392
    if c.count<2*grid or c.count%(2*grid):raise ValueError("incomplete ladder")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(grid)[ids%grid]+ids//grid)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    enabled=np.zeros(len(owner),bool);enabled[play]=True
    plan=enabled.copy() if train else np.full(len(owner),c.mode=="coupled",bool)
    probe=None
    if not train:
        from price_compiler import valuation
        if c.mode!="coupled" or not c.student:raise ValueError("paired coupled-price test required")
        probe=valuation(c.student,bank)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count;model.learn_live=train;model.test=not train
        player=Priced(model,bank,tab,owner,plan,np.ones(len(owner),int),train,enabled,probe)
    save(root/"protocol.json",dict(version=VERSION,seed=c.seed,split="train" if train else "evaluation only",
              generation=c.generation,solver=0,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening="direct",plan=c.mode,learn_live=train,
              adapter=None if train else sha(Path(__file__).with_name("price_compiler.py")),parent=CAPSULE,weights=None if train else sha(c.student),driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              scope="afterstate price; exact quote, labels joined after voting; public actions only"))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers,snapshots=0))
        print("PRICE",c.generation,c.mode,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=train,turn_credit=train,turn_common_prior=c.mode=="coupled")
    panel=player.starts.cpu().numpy()
    if ((panel[:,:2]<0).any() or not np.array_equal(panel[play,0],panel[ctrl,0])
            or (panel[:,0]!=panel[:,1]).any()):raise ValueError("opening lock")
    tape=np.concatenate(player.trace)
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    adjustments=np.concatenate(player.changes) if player.changes else np.empty((0,5),dtype=np.int32)
    if len(adjustments) and not enabled[adjustments[:,0]].all():raise ValueError("untreated price")
    moved=np.bincount(adjustments[:,0],minlength=len(owner))
    np.savez_compressed(root/"moves.npz",openings=panel,tape=tape,continuation=follow,changed=moved,adjustments=adjustments)
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set();accepted=np.zeros(len(owner),int);offered=np.zeros(len(owner),int)
    incomplete=0
    for i,a,b in zip(ids,play,ctrl):
        x,y=raw[a],raw[b]
        if (x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
        for child in (a,b):
            reviews=raw[child]["ballot"]["reviews"]
            if reviews and not plan[child]:raise ValueError("unassigned ballot")
            incomplete+=sum(r["coverage"]!=3 for r in reviews)
            accepted[child]=sum(r["accept"] for r in reviews)
            offered[child]=len(reviews)
    if len(cells)!=2*grid or incomplete:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    altered=((accepted[play]>0)|(accepted[ctrl]>0)) if train else (moved[play]>0)
    rival=player.opponent.cpu().numpy()
    if not np.array_equal(rival[play],rival[ctrl]):raise ValueError("opponent mismatch")
    def stats(ix):
        use=ix&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),active_effect=stats(altered),unchanged_mismatch=int((valid&~altered&(delta!=0)).sum()),
        rivals=[stats(rival[play]==k) for k in range(4)],score_gain=float(delta[valid].mean()),
        gain_ci95=ci(delta[valid].tolist()),edits=int(moved.sum()),touched=int(altered.sum()),
        accepted=int(accepted[play].sum()),control_adopted=int(accepted[ctrl].sum()),
        offered=int(offered.sum()),incomplete=int(incomplete),solver=0,mode=c.mode,generation=c.generation,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    if train:s["boundaries"]=join(root,raw,owner,player.quotes)
    if len(follow):s["harvest"]=player.route.seal(root)
    s["terminal"]=player.terminal.seal()
    if train:print("LABELLED",s["boundaries"],flush=True)
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--student",type=Path)
    for k in ("bank","out","job","policy"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","coupled"),required=True)
    run(p.parse_args())
