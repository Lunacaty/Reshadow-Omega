"""R45: reconsider an actual disagreement on a mature commitment.

Ask at most once per live game, never while the promised resources are
still locked. Arm 0 is an exact copy of the incumbent contract *after*
its proposed action. Its remaining public continuation, not a generic
neural fallback, is what alternatives have to beat. Arm 1 releases it.
Arms 2..5 replace it with one- or two-turn conditional plans. Keep all
three independent public beliefs and their paired six controllers.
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
from program_student import CAPSULE

VERSION="renew-at-delivery-1"

class Amendment:
    fields=("clock","goal","duration","memory","used","stopped")
    def __init__(self,player,enabled):
        self.enabled=torch.as_tensor(enabled,device="cuda",dtype=torch.bool)
        self.offered=torch.zeros_like(self.enabled)
        self.pending=torch.zeros_like(self.enabled)
        self.count=torch.zeros(3,device="cuda",dtype=torch.long)
        self.details=[]
        self.choice=[]
        r=player.route
        self.saved={k:torch.zeros_like(getattr(r,k)[::19]) for k in self.fields}
        self.prototype=torch.zeros_like(r.prototype)
        if r.revision is not None or player.arms!=6 or player.stride!=19:
            raise ValueError("requires E291")
    def offer(self,p,window,j,u,t,direct,incumbent,alt,develop,endpoint):
        visible=window&self.enabled[j]&~self.offered[j]
        if not visible.any():return direct
        rr=p.route
        age=t-rr.clock[u]
        release=visible&(age>=rr.duration[u])&(rr.duration[u]>0)
        change=release&(direct!=incumbent)
        self.count+=torch.stack((visible.sum(),release.sum(),change.sum()))
        i=torch.where(change)[0]
        if not len(i):return direct
        ids=j[i];lane=u[i]
        if ((alt[i]>=0).any() or not torch.equal(ids*19,lane) or self.pending[ids].any()
                or torch.unique(ids).numel()!=len(ids)):
            raise ValueError("ambiguous live renewal")
        for key in self.fields:self.saved[key][ids]=getattr(rr,key)[lane]
        self.prototype[ids]=rr.prototype[ids]
        self.pending[ids]=True
        self.offered[ids]=True
        self.details.append(torch.stack((ids,t[i],rr.clock[lane],rr.duration[lane],
              incumbent[i],direct[i],rr.used[lane]),1).int().cpu().numpy())
        # This branch's original action is already integrated in the
        # incumbent memory by realise(). No child can write into it.
        alt[i]=direct[i]
        develop[i]=True
        endpoint[i]=6
        base=direct.clone();base[i]=incumbent[i]
        return base

    def inherit(self,p,ids,children,arm):
        m=self.pending[ids]
        if not m.any():return
        current=ids[m]
        dst=children[m][:,arm==0]
        r=p.route
        for name in self.fields:
            getattr(r,name)[dst]=self.saved[name][current,None]
        # At and beyond release, object tracking cannot constrain a
        # choice. It is safe for the new arms to use their new prototype.
        if not ((r.clock[dst]+r.duration[dst])<=p.at[current,None]).all():
            raise ValueError("would shorten the incumbent")

    def resolve(self,p,ids,decision):
        m=self.pending[ids]
        if not m.any():return
        root=ids[m];result=decision[m]
        self.choice.append(torch.stack((root,result),1).int().cpu().numpy())
        self.pending[root]=False
        r=p.route
        # Rejection means continue the exact same policy until its
        # original deadline, including remaining actions this turn.
        restore=root[result==2]
        if len(restore):
            k=19*restore
            for name in self.fields:getattr(r,name)[k]=self.saved[name][restore]
            r.prototype[restore]=self.prototype[restore]
            p.at[restore]=r.clock[k]

    def receipt(self,raw,root,owner):
        if not self.details:raise ValueError("empty intervention")
        proposals=np.concatenate(self.details)
        clear=np.concatenate(self.choice) if self.choice else np.empty((0,2),int)
        if len(set(proposals[:,0]))!=len(proposals):raise ValueError("multiple amendments")
        seen=dict(clear.tolist());rows=[]
        for i,t,start,duration,a,b,offset in proposals:
            rec=[q for q in raw[i]["ballot"]["reviews"] if q["turn"]==t]
            previous=[q for q in raw[i]["ballot"]["reviews"] if q["turn"]==start]
            if (not self.enabled[i] or len(rec)!=1 or len(previous)!=1 or t-start<duration or
                rec[0]["initial"]!=a or rec[0]["alternative"]!=b or
                previous[0]["program"]//2!=duration):raise ValueError("event linkage")
            program=rec[0]["program"]
            resolution=[2,1,3,4,5,6][program]
            if i in seen and seen[i]!=resolution:raise ValueError("unmatched decision")
            rows.append((i,t,start,duration,a,b,offset,program,int(i in seen)))
        where=root/"amendments.npz"
        samples=np.array(rows,dtype=np.int32)
        np.savez_compressed(where,records=samples,received=clear)
        return dict(file=sha(where),exposed=int(len(samples)),
             accepted=int((samples[:,7]>0).sum()),voting=np.bincount(samples[:,7],minlength=6).tolist(),
             initial_ages=np.bincount(samples[:,1]-samples[:,2],minlength=3).tolist(),
             applied_before_next_call=len(clear),pending_end=int(self.pending.sum()),
             windows=self.count.cpu().tolist()),samples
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
    plan=np.ones(len(owner),bool)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count;model.learn_live=False;model.test=True
        player=Survey(model,bank,tab,owner,plan,np.ones(len(owner),int))
    player.amendment=Amendment(player,enabled)
    save(root/"protocol.json",dict(version=VERSION,seed=c.seed,split="train" if train else "evaluation only",
              generation=c.generation,solver=0,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening="direct",plan=c.mode,learn_live=False,
              adapter=sha(__file__),parent=CAPSULE,weights=CAPSULE,driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              scope="Single revision at a matured plan disagreement vs unmodified E291, common worlds."))
    def report(out,rows,done,n,t,phase="collect" if train else "eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=c.generation,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers,snapshots=0))
        print("DELIVER",c.generation,c.mode,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=train,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=False,turn_credit=False,turn_common_prior=True)
    panel=player.starts.cpu().numpy()
    if ((panel[:,:2]<0).any() or not np.array_equal(panel[play,0],panel[ctrl,0])
            or (panel[:,0]!=panel[:,1]).any()):raise ValueError("opening lock")
    tape=np.concatenate(player.trace)
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    moved=player.amendment.offered.cpu().numpy().astype(int)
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
    amendment,rows=player.amendment.receipt(raw,root,owner)
    action=np.full(len(owner),-1,int)
    action[rows[:,0]]=rows[:,7]
    amend=action[play]
    s["delivery"]=dict(**amendment,by_arm=[stats(amend==i) for i in range(6)],
          changed_effect=stats(amend>0),unchanged_effect=stats(amend<=0),
          active_calls=int(offered[play].sum()),baseline_calls=int(offered[ctrl].sum()))
    print("RENEW",s["delivery"],flush=True)
    s["terminal"]=player.terminal.seal()
    if not np.array_equal(altered,amend>=0):raise ValueError("uncounted intervention")
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","coupled"),required=True)
    run(p.parse_args())
