"""R49. Conditional routing of an entire recurrent policy in the option ballot.

In each deal the incumbent owns the first proposal, the rival, the common
public prior, and the vote. In a single pair of continuations a trained
student is allowed to make all later choices. It is not allowed to pick
its own proposals or rewrite a ballot.  Six arms x three sampled worlds
for BOTH controllers. Eligible rows see only the current player's memory.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
import numpy as np
import torch
from wave import V8RuleBank,save,semantics,sha,game_stream
from open_league import ci
from projection_bundle import unpack
from development import Survey
from program_student import CAPSULE,Student,load as restore

VERSION="whole-pilot-v1"

class Pilot(Student):
    """Report a suggestion, but keep templates, first moves and anchors unchanged."""
    def __init__(self,bank,path,enabled,generation):
        model,w=restore(path,bank,"cuda")
        if w["generation"]!=generation:raise ValueError("student mismatch")
        super().__init__(model,len(enabled),19,enabled,False)
        self.latest=torch.full_like(self.last,-1)
    def rank(self,lanes,t,g,x,y,actor,public,pad,ep,own,leaf,real,scores,claimed):
        # Inherit/fork/resolve from Student and ForkedProgram. The actual
        # student history will advance on what this controller plays, not
        # what its preferred policy would have played. Scores are advisory.
        offer,stage=super().rank(lanes,t,g,x,y,actor,public,pad,ep,own,leaf,real,scores.clone(),claimed)
        self.latest[lanes]=-1
        if stage is not None:
            ix,key,_=stage
            self.latest[key]=offer[ix].masked_fill(pad[ix],-torch.inf).argmax(1)
        return scores,stage

class Council:
    """A free, state-dependent policy replaces one rigid carry duration.

    The other four members are unchanged. No sampled decision flows to
    another member. In particular, duration is set by the old live
    resolver from its real response rather than a simulated end point.
    """
    def __init__(self,original,student,duration):
        self.previous=original
        self.pilot=student
        self.chosen_duration=duration
        self.altered=torch.zeros_like(student.changed)
        self.executed=torch.zeros_like(self.altered)
        self.live_rows=[]
        self.virtual=torch.zeros(4,dtype=torch.int64,device="cuda")
    def __getattr__(self,name):
        return getattr(self.previous,name)
    def realise(self,j,t,state,menu,pad,ent,ep,uses,tracked,reference,anchor,locked):
        old=self.previous.realise(j,t,state,menu,pad,ent,ep,uses,tracked,reference,anchor,locked)
        game=j//19
        room=self.pilot.enabled[game]&(self.duration[j]==self.chosen_duration)
        owner=j%19==0
        opinion=self.pilot.latest[j]
        if (room&(opinion<0)).any():raise ValueError("unstaged student")
        permitted=room&~locked
        played=torch.where(permitted,opinion,old)
        row=torch.arange(len(j),device=j.device)
        if pad[row,played].any():raise ValueError("invalid student action")
        changed=old!=played
        # Multiple hypothetical arms can belong to one game and one wave.
        self.altered.scatter_add_(0,game,changed.long())
        self.executed.scatter_add_(0,game,(changed&owner).long())
        self.virtual+=torch.stack(((room&~owner).sum(),(changed&~owner).sum(),
                                   (room&owner).sum(),(changed&owner).sum()))
        h=torch.where(room&owner)[0]
        if len(h):
            self.live_rows.append(torch.stack((game[h],self.clock[j[h]],t[h],
                reference[h],old[h],played[h],locked[h],uses[h,played[h]],tracked[h,played[h]]),1).int().cpu().numpy())
        # The original latent belief in a replaced lane is diagnostic only.
        # That lane uses the free pilot until expiry; a future bind resets it.
        return played
    def seal_rows(self,root):
        rec=(np.concatenate(self.live_rows) if self.live_rows else np.empty((0,9),dtype=int))
        if np.any(rec[:,6].astype(bool)&(rec[:,4]!=rec[:,5])):raise ValueError("terminal override")
        z=self.virtual.cpu().numpy().tolist()
        np.savez_compressed(root/"council.npz",acted=rec,visited=self.altered.cpu().numpy(),
                            executed=self.executed.cpu().numpy(),totals=z)
        idx=rec[:,4]!=rec[:,5];late=rec[:,2]>rec[:,1]
        def groups(use):return set(map(tuple,rec[use,:2]))
        return dict(simulated=z[0],virtual_changed=z[1],live=z[2],physical_changed=z[3],
            live_plans=len(groups(np.ones(len(rec),bool))),changed_plans=len(groups(idx)),
            changed_later=len(groups(late&idx)),joint=len(groups(idx&~late)&groups(late&idx)),
            changed_games=int((self.executed>0).sum().item()),receipt=sha(root/"council.npz"))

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
    exchange=False
    plan=np.full(len(owner),not exchange,bool)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count;model.learn_live=False;model.test=True
        player=Survey(model,bank,tab,owner,plan,np.ones(len(owner),int))
    if not (player.stride==19 and player.arms==6 and player.harvest and not player.order):
        raise ValueError("expected frozen six member council")
    player.coach=Pilot(bank,c.weights,enabled,c.generation)
    player.route=Council(player.route,player.coach,c.duration)
    save(root/"protocol.json",dict(version=VERSION,seed=c.seed,split="train" if train else "evaluation only",
              generation=c.generation,solver=0,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening="same",duration=c.duration,plan=c.mode,learn_live=False,
              adapter=sha(__file__),parent=CAPSULE,weights=sha(c.weights),driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              scope="same openings, same three-world prior, one continuation pair replaced by a complete recurrent student"))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers,snapshots=0))
        print("COMPARE",c.generation,c.mode,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=False,turn_credit=False,turn_common_prior=True)
    panel=player.starts.cpu().numpy()
    if ((panel[:,:2]<0).any() or not np.array_equal(panel[play,0],panel[ctrl,0])
            or (panel[ctrl,0]!=panel[ctrl,1]).any() or (not exchange and (panel[:,0]!=panel[:,1]).any())):raise ValueError("opening lock")
    tape=np.concatenate(player.trace)
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    moved=player.route.altered.cpu().numpy()
    if moved[~enabled].any():raise ValueError("untreated action drift")
    np.savez_compressed(root/"moves.npz",openings=panel,tape=tape,continuation=follow,changed=moved)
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
    altered=moved[play]>0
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
    s["interventions"]=player.route.seal_rows(root)
    s["programs"]={name:np.bincount([b["program"] for i in group for b in raw[i]["ballot"]["reviews"]],
                                  minlength=6).tolist() for name,group in [("standard",ctrl),("pilot",play)]}
    s["trial"]=bool(train and valid.all() and not s["unchanged_mismatch"]
                    and delta.sum()>1.65*np.linalg.norm(delta))
    s["terminal"]=player.terminal.seal()
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy","weights"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","coupled"),required=True)
    p.add_argument("--duration",type=int,choices=(1,2),required=True)
    run(p.parse_args())
