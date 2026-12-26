"""R129. Cross learned start and learned completion without search.
Two physically independent matched streams: A/B and C/D, using the very
same shuffled pairs. Neither stream loads its sibling's choices or outcomes.
The first comparison runs with the terminal relay off, the second with it
on. Outcomes are joined after both streams end. No additional engine questions.
"""
import argparse,json,gzip
from copy import copy
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby
import numpy as np
import torch
from wave import V8RuleBank,game_stream,save,sha,semantics
from signed_episode import Signed
from suffix_free import Pilot
from future_square import profiles
from skill_witness import inspect
def read(p):return json.loads(p.read_bytes())

class Duet(Signed):
    def __init__(self,c,bank,owner,active,rivals,relay):
        super().__init__(c,bank,owner,active,rivals)
        self.relay=None
        if relay:
            p=copy(c);p.candidate=c.closing
            self.relay=Pilot(p,bank,owner,np.ones_like(active),rivals)
            self.relay.seen=self.seen
    def advance_pair(self,pack,uid,t,locked):
        if self.relay is None:return super().advance_pair(pack,uid,t,locked)
        original,finish,_,_,certainty=self.relay.advance_pair(pack,uid,t,locked)
        # An already-started suffix wins ties and cannot later trigger an
        # unobserved swap in the middle of its own completion.
        grant=self.relay.live[uid]>=0
        b,z,h,r,u=super().advance_pair(pack,uid,t,locked|grant)
        changed=finish!=b
        return b,torch.where(changed,finish,z),h,torch.where(changed,2,r),torch.where(changed,certainty,u)

def evaluate(c):
    if c.count%544 or c.count<544 or c.mode!="collect"or c.budget!=0:raise ValueError("complete unassisted pairs only")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    files=[c.candidate,c.closing,c.proof,c.teacher,c.clock]
    for key in (c.candidate,c.closing):
        if read(key.parent/"summary.json")["sha"]!=sha(key):raise ValueError("reactivating different weights")
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(272)[ids%272]+ids//272)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    mask=np.zeros(len(owner),bool);mask[play]=True
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    rivals=np.random.default_rng(c.seed+723023).permutation(c.count)%4
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist(),rivals=rivals.tolist(),arms=4))
    save(root/"protocol.json",dict(seed=c.seed,split="train",solver=0,neural_only=True,
        version="duet-129",policies=[sha(f) for f in files],actor=sha(c.direct),bank=bank.rules_hash,
        assignment=sha(root/"assignment.json"),finish=sha(c.finish),generation=c.generation,rivals=[sha(p)for p in c.rivals],
        driver=sha(__file__),bridge=sha("wave.py"),engine=sha("bin/DeckSearch.dll"),count=c.count,**c.manifest))
    total=[];sets=[];opened=[];timings=[];calls=[];ledgers=[];steps=0;paths=[]
    for k,name in enumerate(("base","relay")):
        run=root/name;run.mkdir()
        player=Duet(c,bank,owner,mask,rivals.repeat(2),k)
        def report(out,rows,done,n,t):
            save(c.job/"public.json",dict(generation=c.generation,phase="collect",roots=done+k*n,
                 requested=2*n,steps=rows+steps,workers=c.workers))
            print("DUET",k,done,n,rows,round(t,1),flush=True)
        games,t=game_stream(run/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
             player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
             turn_critic=True,critic_train=True)
        steps+=int(t["rows"]);timings.append(t)
        if not read(run/"arena/design.json")["training_critic"]:raise ValueError("training only")
        opened.append(player.opening.cpu().numpy().copy())
        edits,_=player.seal(run)
        if len(edits)and k==0 and not mask[edits[:,0]].all():raise ValueError("control modified")
        raw={r['id']:r for r in map(json.loads,(run/'arena/games.jsonl').open())}
        if len(raw)!=len(owner) or any(row.get("navigation") or row.get("intervention")or row.get("transit")
              or row.get("adaptation")or row["ballot"]["reviews"] for row in raw.values()):raise ValueError("search detected")
        sets.append(raw)
        if (games[:,1]==-1).any():raise ValueError("unresolved")
        total.append(np.where(games[:,1]==-2,.5,(games[:,1]==owner).astype("f")))
        ledgers.append(sha(run/"arena/games.jsonl"))
        if player.rows:
            oh,ox,oz=map(np.concatenate,zip(*player.rows))
        else:raise ValueError("start did not activate")
        if not mask[oh[:,0]].all() or len(np.unique(oh[:,:2],axis=0))!=len(oh):raise ValueError("bad hearing")
        if k:
            ah,ax,az=map(np.concatenate,zip(*player.relay.trace))
            chosen=ah[:,8]>0
            np.savez_compressed(run/"probe.npz",h=ah[chosen],x=ax[chosen],prob=az[chosen])
            receipt=ah[chosen,:6][:,[0,1,2,3,5]]
        else:receipt=np.empty((0,5),dtype="i4")
        if len(oh)+len(receipt)!=len(edits):raise ValueError("unmatched edits")
        stepset=np.concatenate((np.column_stack((oh[:,:5],np.ones(len(oh)))),np.column_stack((receipt,np.full(len(receipt),2))))).astype("i4")
        np.savez_compressed(run/"active.npz",h=oh,x=ox,pred=oz,steps=stepset)
        calls.append(stepset)
        paths.append(run)
        del player
    deck=np.array([sets[0][j]["deck"+str(owner[j])]for j in ctrl])
    cells=set()
    for i,a,b in zip(ids,play,ctrl):
        g=sets[0][b]
        keys=("i","deck0","deck1","shuffle","first","lseat")
        if g["lseat"]!=seat[i]or any(r[j][f]!=g[f]for f in keys for j in (a,b)for r in sets):
            raise ValueError("physical starts differ")
        cells.add((g["first"],g["deck0"],g["deck1"],seat[i]))
    hands=np.stack([a[j] for a in opened for j in (ctrl,play)],1)
    if (hands<0).any()or(hands!=hands[:,:1]).any()or len(cells)!=544:raise ValueError("mulligan or panel")
    v=np.stack([g[j]for g in total for j in (ctrl,play)],1)
    traces=[[[] for _ in owner]for _ in range(2)]
    for k in range(2):
        for j,t,p,b,a,z in calls[k]:traces[k][j].append((p,t,b,a,z))
    joint=np.zeros(c.count,dtype=bool);delayed=joint.copy();early=joint.copy();synergy=joint.copy()
    for i,a,b in zip(ids,play,ctrl):
        arms=[traces[k][j]for k in range(2)for j in (b,a)]
        for letter,row in enumerate(arms):
            if not row and v[i,letter]!=v[i,0]:raise ValueError("unmodified result changed")
            if len(row)!=len(set(z[0]for z in row)):raise ValueError("overlapping choices")
            row.sort()
        e=[z for z in arms[3]if z[-1]==1];f=[z for z in arms[3]if z[-1]==2]
        early[i]=bool(e and e[0][1]<=4)
        joint[i]=bool(e and f)
        delayed[i]=bool(e and f and e[0][1]<f[0][1])
        synergy[i]=bool(delayed[i]and v[i,3]==1 and not v[i,:3].any())
    np.savez_compressed(root/"factorial.npz",payoffs=v,joint=joint,delayed=delayed,early=early,interaction_win=synergy)
    stats=dict(version="duet-129",starts=c.count,unknown=0,misaligned=0,neural_only=True,solver=0,trial=False,
        receipt_streams=ledgers,tape=sha(root/"factorial.npz"),timing=timings,edits=[len(q)for q in calls],
        effects=profiles(v,deck>=0),joint=profiles(v,joint),late=profiles(v,delayed),early=profiles(v,early),
        decks={str(j):profiles(v,deck==j)for j in range(14)},rivals=[profiles(v,rivals==j)for j in range(4)])
    save(root/"summary.json",stats)
    print("DUET RESULT",stats["effects"],flush=True)
    save(c.job/"public.json",dict(generation=c.generation,phase="done",roots=4*c.count,requested=4*c.count,steps=steps,workers=c.workers))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","clock","teacher","proof","closing"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    c=p.parse_args();c.public_futures=True;src=Path(__file__).parent
    c.manifest=dict(training_driver=sha(src/"proof_market.py"),valuation=sha(src/"branch_exchange.py"),
            episode=sha(src/"adaptive_opportunity.py"),credit=sha(src/"episode_contract.py"),
            preparation=sha(src/"signed_episode.py"),completion=sha(src/"suffix_free.py"),
            sequence=sha(src/"suffix_event.py"),arbiter=sha(src/"neural_duel.py"))
    evaluate(c)
