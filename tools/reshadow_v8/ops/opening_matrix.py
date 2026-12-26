"""A complete localized policy experiment before the first actual turn.

Play every legal opening subset, each on its actual paired route through
the engine using identical direct E260 play and a common league opponent.
Retain unordered public recipe features and the *actual* early inventory
as separate tensors; later draws are never arguments of an opening choice.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,save,sha,game_stream,semantics
from chance_arms import Integrator
from projection_bundle import unpack
from opening_fit import visible
from program_student import CAPSULE
from settlement_sweep import Relay

VERSION="complete-preplay-grid-1"

def cards(hand,act,pool,tab):
    n=len(hand)
    known,remove=visible(hand.repeat_interleave(16,0),act.flatten(0,1))
    known=known.reshape(n,16,4,-1)[:,0]
    remove=remove.view(n,16,4).bool()
    if not ((pool[:,0]==36)&(pool[:,2]>0)&(pool[:,2]<=3)).all():
        raise ValueError("exchange law out of support")
    other=tab[pool[:,4:76:2].long()]
    role=torch.cat((known[:,:,20:52],other),1)
    cost=torch.cat((known[:,:,6],pool[:,5:76:2]/10),1)
    return torch.cat((role,cost[:,:,None]),2),remove

class Exposure(Relay):
    def __init__(self,c,bank,tab,seat,opponent):
        # A reach probability can never meet 2; the late-turn trial is
        # disabled for all arms. No search, interventions or separate advice.
        # The relay chooses direct play by clearing its policy field.
        # Keep the sealed opening prior on a separate namespace.
        from copy import copy
        super().__init__(copy(c),bank,seat,np.zeros(len(seat),int),opponent,np.full(len(seat),2.))
        self.width=16
        with TemporaryDirectory(dir=c.out) as folder:
            cw=unpack(c.policy,Path(folder),bank)
            self.early=Integrator(cw,bank,tab)
        self.cards=torch.zeros(c.count,40,33,device="cuda")
        self.drop=torch.zeros(c.count,16,4,dtype=torch.bool,device="cuda")
        self.deal=torch.zeros(c.count,2,dtype=torch.int,device="cuda")
        self.original=torch.zeros(c.count,16,3,device="cuda")
        self.state=torch.zeros(len(seat),11,33,device="cuda")
        self.available=torch.zeros(len(seat),dtype=torch.long,device="cuda")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        offset=16+e*52
        dim=offset+a*172
        h=torch.as_tensor(head,device="cuda").long()
        i=h[:,0]
        actor=h[:,1]==self.uid[i]
        initial=actor&(h[:,4]==0)&(self.opening[i]<0)
        out=super().__call__(step,head,slab,e,a)
        if initial.any():
            ix=torch.where(initial)[0]
            if not (h[ix,3]==16).all():raise ValueError("unexpected opening")
            # The role is a permutation of the 16 engine-issued options.
            # Only the exchange action itself is varied between siblings.
            gid=i[ix]
            out[ix.cpu().numpy(),0]=(gid%16).cpu().numpy()
            pick=ix[(gid%16)==0]
            if len(pick):
                take=pick.cpu().numpy()
                packet=slab[take].to("cuda")
                x=packet[:,16:offset].view(-1,e,52)
                y=packet[:,offset:dim].view(-1,a,172)
                extra=packet[:,dim:dim+24*(e+a)].view(-1,e+a,24)
                hand=torch.cat((x,extra[:,:e]),2)
                moves=torch.cat((y[:,:16],extra[:,e:e+16]),2)
                pool=packet[:,-96:]
                full,dismiss=cards(hand,moves,pool,self.early.public)
                mean,agree,risk,ok=self.early.plans(hand,moves,pool,self.opening[i[pick]])
                if not ok.all():raise ValueError("unsupported deck")
                k=i[pick]//16
                self.cards[k]=full
                self.drop[k]=dismiss
                self.deal[k]=pool[:,1:3].int()
                self.original[k]=torch.stack((mean,agree,risk),2)
        # This is a read-only recording after the first real draw; it is
        # never queried to choose an action, even in another sibling.
        start=actor&(h[:,4]==1)&(self.available[i]==0)
        if start.any():
            q=torch.where(start)[0]
            x=slab[q.cpu().numpy(),16:offset].to("cuda").view(-1,e,52)
            valid=(x[:,:,0]>0)&(x[:,:,1]>0)
            r,c=torch.where(valid)
            slot=valid.long().cumsum(1)[r,c]-1
            if (slot>=11).any():raise ValueError("unmodelled hand size")
            self.state[i[q[r]],slot]=torch.cat((x[r,c,20:52],x[r,c,6:7]),1)
            self.available[i[q]]=valid.long().sum(1)
        return out

def run(c):
    torch.set_num_threads(1)
    if c.count%544 or c.count<1088 or sha(c.policy)!=CAPSULE:
        raise ValueError("fixed cohort and frozen opening prior required")
    root=c.out;root.mkdir();bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    rng=np.random.default_rng(c.seed+563431)
    ids=np.arange(c.count)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    league=rng.permutation(c.count)%4
    guide=root/"guide.bin";n=c.count*16
    np.stack((seat.repeat(16),np.full(n,5),np.zeros(n),np.full(n,255)),1).astype("u1").tofile(guide)
    save(root/"programs.json",dict(seat=seat.tolist(),opponent=league.tolist()))
    save(root/"protocol.json",dict(version=VERSION,split="train",bank=bank.rules_hash,solver=0,
         driver=sha(__file__),direct=sha(c.direct),sequence=sha(c.finish),prior=CAPSULE,
         guide=sha(guide),table=sha(tab),rivals=[sha(p) for p in c.rivals],branches=16,
         seed=c.seed,roots=c.count,engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),
         actor=sha(Path(__file__).with_name("settlement_sweep.py")),
         scope="all legal opening actions, normal shuffle and draws, no action change after opening"))
    actor=Exposure(c,bank,tab,seat.repeat(16),league.repeat(16))
    def report(out,rows,done,total,seconds,phase="collect"):
        save(c.job/"public.json",dict(generation=1,phase=phase,requested=total,roots=done,steps=rows,workers=c.workers))
        print("OPEN",done,total,rows,round(seconds,1),flush=True)
    games,timing=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"frontier",actor,report,
                     branches=16,guide=guide,details=True,reserve=True,opening_chance=True)
    w=games[:,1].reshape(-1,16)
    bases=actor.opening.cpu().numpy().reshape(-1,16)
    if int(actor.edits.sum())!=0 or (bases<0).any() or np.ptp(bases,1).any():raise ValueError("inconsistent cohort")
    outcome=np.where(w==-2,.5,(w==seat[:,None]).astype("f"))
    known=np.all(w!=-1,1)
    take=actor.available.cpu().numpy().reshape(-1,16)
    offer=actor.original.cpu().numpy()
    draw=actor.deal.cpu().numpy()
    if (draw[:,1]<=0).any():raise ValueError("no public replacement law")
    p=root/"natural_openings.npz"
    np.savez_compressed(p,full=actor.cards.half().cpu().numpy(),remove=actor.drop.cpu().numpy(),
          first=draw[:,0],draw=draw[:,1],opening=bases[:,0],panel=offer,score=outcome,
          complete=known,observed=actor.state.reshape(-1,16,11,33).half().cpu().numpy(),size=take,
          order=seat,peer=league)
    q=np.minimum(offer[:,:,1].clip(max=.5),offer[:,:,2])
    candidate=np.where(q.max(1)>0,q.argmax(1),bases[:,0])
    before=outcome[ids,bases[:,0]]
    after=outcome[ids,candidate]
    d=(after-before)[known]
    stats=dict(roots=c.count,games=n,complete=int(known.sum()),unknown=int((w==-1).sum()),time=timing,
            can_change=int((known&(np.ptp(outcome,1)>0)).sum()),
            may_rescue=int((known&(before<outcome.max(1))).sum()),
            original=float(before[known].sum()),reference=float(after[known].sum()),
            gain=int((d>0).sum()),loss=int((d<0).sum()),net=float(d.sum()),
            square=float(np.sqrt(d@d)),forms=np.unique(draw,axis=0).tolist(),
            exact_size=int((take==(4+draw[:,1,None])).sum()),seen=int((take>0).sum()),
            data=sha(p),receipt=sha(root/"arena/games.jsonl"))
    save(root/"summary.json",stats)
    print("SEALED",stats["complete"],stats["can_change"],stats["may_rescue"],stats["net"],flush=True)
    report(games,timing["rows"],n,n,timing["seconds"],"done")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("out","job","bank","policy","direct","finish"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for key in ("count","lanes","workers","seed"):p.add_argument("--"+key,type=int,required=True)
    run(p.parse_args())
