"""Physical order interventions on two already available plays.

At the same public prefix one sibling tries AB, the other BA. Re-evaluate
legality after prompts, keep terminal overrides, and retain failed attempts
as intention-to-treat outcomes. The public rule vector addresses an operation
class. Physical identities are checked separately in a postgame observer.
"""
import argparse
import json
import tempfile
from pathlib import Path
import numpy as np
import torch
from wave import game_stream, save, sha, V8RuleBank, semantics
from program_student import CAPSULE
from projection_bundle import unpack
from development import Survey
from finish_sequence import anonymous

VERSION="paired-public-order-1"


class Order:
    def __init__(self, active, seed, joint=False):
        self.joint=joint
        n=2*len(active)
        self.active=active
        self.reverse=torch.zeros(n,device="cuda",dtype=torch.bool)
        self.reverse[torch.as_tensor(active,device="cuda")]=True
        rng=np.random.default_rng(seed+797)
        self.skip=torch.as_tensor(rng.integers(0,5,len(active)),device="cuda")
        self.cursor=torch.zeros(n,dtype=torch.long,device="cuda")
        self.at=torch.zeros_like(self.cursor)
        self.pending=torch.zeros_like(self.reverse)
        self.next=torch.zeros(n,32,device="cuda")
        self.done=torch.zeros_like(self.reverse)
        self.ordinal=torch.zeros_like(self.cursor)
        self.start=torch.zeros_like(self.cursor)
        self.finish=torch.zeros_like(self.cursor)
        self.inputs=torch.zeros(n,15+192+2*192,device="cuda",dtype=torch.float16)

    def play(self,j,t,main,protected,g,actor,y,extra,pad,score,pick):
        index=torch.where(main)[0]
        if not len(index):return pick
        key=j[index]
        self.ordinal[key]+=1
        # Resolve a pending second operation on the first main action after
        # the first play. A choice prompt does not consume the opportunity.
        f=index[self.pending[key]]
        if len(f):
            current=j[f]
            valid=(~pad[f])&(y[f,:,0]>0)&(y[f,:,36:68]==self.next[current,None]).all(2)
            keep=valid.any(1)&(self.at[current]==t[f])&~protected[f]
            follow=score[f].masked_fill(~valid,-torch.inf).argmax(1)
            pick[f[keep]]=follow[keep]
            self.done[current]=keep
            self.finish[current[keep]]=self.ordinal[current[keep]]
            self.pending[current]=False
        fresh=index[(self.at[key]==0)&~protected[index]&(y[index,pick[index],0]>0)]
        if not len(fresh):return pick
        selected=pick[fresh]
        rules=y[fresh,:,36:68]
        eligible=(~pad[fresh])&(y[fresh,:,0]>0)&(y[fresh,:,12]!=y[fresh,selected,12,None])
        eligible&=(rules!=y[fresh,selected,None,36:68]).any(2)
        if self.joint:
            # This sampling stratum uses only displayed PP and current costs.
            # Actual joint legality still depends on what the first play does.
            cost=(y[fresh,:,8]*10).round().long()
            budget=(g[fresh,3]*10).round().long()
            eligible&=cost+cost.gather(1,selected[:,None])<=budget[:,None]
        other=score[fresh].masked_fill(~eligible,-torch.inf).argmax(1)
        viable=eligible.any(1)
        key=j[fresh]
        at=viable&(self.cursor[key]==self.skip[key//2])
        self.cursor[key]+=viable.long()
        if not at.any():return pick
        ix=fresh[at]
        key=j[ix]
        pair=torch.stack((selected[at],other[at]),1)
        menus=anonymous(y[ix[:,None],pair])
        logits=score[ix]
        hints=torch.stack(((logits-logits.amax(1,keepdim=True)).clamp(-8,0)/4,logits.softmax(1)),2)
        offers=torch.cat((menus,extra[ix[:,None],pair],hints.gather(1,pair[...,None].expand(-1,-1,2))),2)
        self.inputs[key]=torch.cat((g[ix,:15],actor[ix],offers.flatten(1)),1).half()
        before,after=torch.where(self.reverse[key,None],pair.flip(1),pair).unbind(1)
        self.next[key]=y[ix,after,36:68]
        self.at[key]=t[ix]
        self.start[key]=self.ordinal[key]
        self.pending[key]=True
        pick[ix]=before
        return pick

    def seal(self,root,delta):
        values=[x.cpu().numpy() for x in (self.at,self.done,self.start,self.finish,self.inputs)]
        turn,done,start,finish,data=values
        a=self.active
        b=a^1
        path=root/"order.npz"
        np.savez_compressed(path,active=a,turn=turn,done=done,start=start,finish=finish,
                            inputs=data,delta=delta)
        if not np.array_equal(turn[a],turn[b]) or not np.array_equal(start[a],start[b]):
            raise ValueError("different intervention prefix")
        if not np.allclose(data[a],data[b],rtol=.003,atol=.003):
            raise ValueError("different offered actions")
        used=turn[a]>0
        if delta[~used].any():raise ValueError("unmodified drift")
        return dict(file=sha(path), attempts=int(used.sum()),both=int((done[a]&done[b]).sum()),
                    only_forward=int((done[b]&~done[a]).sum()),only_reverse=int((done[a]&~done[b]).sum()),
                    neither=int((used&~done[a]&~done[b]).sum()))


def run(c):
    if c.count%544 or sha(c.policy)!=CAPSULE:raise ValueError("training grid")
    torch.set_num_threads(1)
    bank=V8RuleBank.from_json(c.bank)
    root=c.out;root.mkdir()
    table=root/"semantics.bin"
    semantics(table,bank)
    ids=np.arange(c.count)
    seat=(np.random.default_rng(c.seed+43117).permutation(272)[ids%272]+ids//272)%2
    a=2*ids+seat
    b=a^1
    owner=np.repeat(seat,2)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=a.tolist(),base=b.tolist(),seat=seat.tolist()))
    with tempfile.TemporaryDirectory(dir=root) as path:
        spec=unpack(c.policy,Path(path),bank)
        spec.seed=c.seed;spec.count=c.count
        # Direct inference only. No teacher outputs or tactical advice.
        player=Survey(spec,bank,table,owner,np.zeros(len(owner),bool),np.ones(len(owner),int))
    player.sequence_trial=Order(a,c.seed,c.joint)
    save(root/"protocol.json",dict(seed=c.seed,version=VERSION,split="train",solver=0,policy=CAPSULE,
              count=c.count,bank=bank.rules_hash,driver=sha(__file__),engine=sha("bin/DeckSearch.dll"),joint=c.joint,
              gateway=sha(Path(__file__).with_name("development.py")),assignment=sha(root/"assignment.json"),
              scope="reverse vs forward with the same two public actions, actual game outcomes"))
    def report(out,rows,done,n,t):
        save(c.job/"public.json",dict(phase="order",roots=done,requested=n,steps=rows,seconds=t))
        print("ORDER",done,n,round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,table,c.seed,c.count,c.lanes,c.workers,"online",
              player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
              turn_critic=True,critic_train=True,turn_options=True,turn_settle=True,turn_develop=True,
              turn_program=True,turn_exchange=True,turn_renew=True,turn_portfolio=True)
    raw={v["id"]:v for v in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set()
    for i,h,k,s in zip(ids,a,b,seat):
        x,y=raw[h],raw[k]
        if (x["i"]!=i or x["lseat"]!=s or x["ballot"]["reviews"] or y["ballot"]["reviews"] or
            any(x[f]!=y[f] for f in ("i","lseat","deck0","deck1","first","shuffle"))):
            raise ValueError("invalid pair")
        cells.add((x["deck0"],x["deck1"],x["first"],s))
    opening=player.starts.cpu().numpy()
    rivals=player.opponent.cpu().numpy()
    if len(cells)!=544 or not np.array_equal(opening[a],opening[b]) or not np.array_equal(rivals[a],rivals[b]):
        raise ValueError("changed deal")
    both=games[np.stack((a,b),1),1]
    if (both==-1).any():raise ValueError("unfinished games")
    scores=np.where(both==-2,.5,(both==seat[:,None]).astype(float))
    diff=scores[:,0]-scores[:,1]
    summary=player.sequence_trial.seal(root,diff)
    result=dict(pairs=c.count,net=float(diff.sum()),gains=int((diff>0).sum()),losses=int((diff<0).sum()),
                active_draws=int((scores[:,0]==.5).sum()),control_draws=int((scores[:,1]==.5).sum()),
                active_wins=int((scores[:,0]==1).sum()),control_wins=int((scores[:,1]==1).sum()))
    save(root/"summary.json",dict(order=summary,complete=c.count,games=2*c.count,unknown=0,incomplete=0,
         all_effect=result,timing=t,receipt=sha(root/"arena/games.jsonl")))
    print("SEALED",summary,result,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--joint",action="store_true")
    for name in ("out","job","bank","policy"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("count","seed","workers","lanes"):
        p.add_argument("--"+name,type=int,required=True)
    run(p.parse_args())
