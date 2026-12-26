"""A single-file controller from the initial public hand to the last action.

Regenerate the original projection submodules in a private temporary
directory, then use their learned strategies on normal games with the same
rules, priors and public interfaces. The policy never loads an arena trace.
The opening decision can be activated independently of planning for a clean
test: the two sides see the exact same hand before either returns cards.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
import torch
import numpy as np
from wave import V8RuleBank,inputs,save,sha,semantics,game_stream
from projection_bundle import unpack
from development import Survey
from open_league import ci

class ClosedLoop(Survey):
    def __init__(self,c,bank,table,seat,plan,integrate):
        super().__init__(c,bank,table,seat,plan,np.ones(len(seat),dtype=int))
        self.redraw=torch.as_tensor(integrate,device="cuda")
        self.integrated=torch.zeros(len(seat),device="cuda",dtype=torch.bool)
        self.cover=[]
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        response=super().__call__(step,head,slab,e,a)
        # At T0 no physical or conditional plan can be in flight.
        # The inherited memory encoded the public input, not the output.
        if np.any(head[:,4]==0):
            end=16+52*e+172*a
            g,x,y,ep,pad,q=inputs(head,slab[:,:end],e,a,"cuda")
            j=q[:,0].long();t=q[:,4].long()
            own=(q[:,1].long()==self.seats[j])&(q[:,8]==0)
            ix=torch.where(own&(t==0)&self.redraw[j]&~self.integrated[j])[0]
            if len(ix)==0:return response
            z=j[ix]
            self.integrated[z]=True
            base=torch.as_tensor(response[:,0],device="cuda").long()
            picked=base.clone()
            if not (q[ix,3]==16).all() or (t[ix]!=0).any():raise ValueError("unexpected first choice")
            ex=slab[:,end:end+24*(e+a)].to("cuda").view(len(j),e+a,24)
            hand=torch.cat((x[ix],ex[ix,:e]),2);actions=torch.cat((y[ix,:16],ex[ix,e:e+16]),2)
            mean,agree,adjust,ok=self.initial.plans(hand,actions,slab[:,-96:].to("cuda")[ix],base[ix])
            robust=agree.clamp_max(.5).minimum(adjust)
            best,choice=robust.max(1)
            # Identical visible copies can yield equivalent menus. Use
            # the lowest menu index under score differences below 1e-6.
            tie=(robust>=best[:,None]-1e-6)&(robust>0)
            choice=tie.long().argmax(1)
            picked[ix]=torch.where(ok&(best>0),choice,base[ix])
            self.starts[z]=torch.stack((base[ix],picked[ix],ok.long()),1)
            # Same visible hand, public draw law, reference and offer list
            # imply the same decision. Cache by observable bytes only. Avoid
            # cross-batch rounding in the 16 x 72 quadrature. No pairing
            # identity, hidden card order or result can enter the cache key.
            initial=self.starts[z].cpu().numpy()
            visible=hand.cpu().numpy()
            options=actions.cpu().numpy()
            for offset,row in enumerate(ix.cpu().tolist()):
                n=int(head[row,2])
                key=(int(initial[offset,0]),slab[row,:16].numpy().tobytes(),
                     visible[offset,:n].tobytes(),options[offset].tobytes(),
                     slab[row,-96:].numpy().tobytes())
                index=int(initial[offset,1])
                same=self.openings.setdefault(key,index)
                if index!=same:
                    self.opening_roundoff+=1
                    picked[row]=same
                    self.starts[z[offset],1]=same
            response[ix.cpu().numpy(),0]=picked[ix].cpu().numpy()
            self.cover.append(torch.stack((z,base[ix],picked[ix],ok,best),1).float().cpu().numpy())
        return response

def run(c):
    if c.count<784 or c.count%784:raise ValueError("complete balanced 14x14 paired grid required")
    torch.set_num_threads(1)
    root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank)
    tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+43117)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    active=np.zeros(len(owner),bool);active[play]=True
    # Multiple routes share this evaluator but never share a policy memory.
    # For the opening-only ablation, both use the same planning budget.
    plan={"direct":active&False,"both":active|True,"challenger":active}[c.plan]
    opening={"direct":active&False,"both":active|True,"challenger":active}[c.opening]
    if np.array_equal(plan[play],plan[ctrl]) and np.array_equal(opening[play],opening[ctrl]):
        raise ValueError("identical nominal strategies")
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    with TemporaryDirectory(dir=c.out) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count
        player=ClosedLoop(model,bank,tab,owner,plan,opening)
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,bank=bank.rules_hash,
              assignment=sha(root/"assignment.json"),policy=sha(c.policy),opening=c.opening,plan=c.plan,
              driver=sha(__file__),planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              weights=sha(c.policy),engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),
              scope="Closed-loop paired release. Only authorized public opening law and caller-specified planning arms."))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=6,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("END-TO-END",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            player,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False,turn_options=True,turn_settle=True,turn_develop=True,
            turn_program=True,turn_demand=False,turn_exchange=True,turn_renew=True,
            turn_portfolio=True,turn_evidence=False,turn_credit=False,turn_common_prior=c.plan=="both")
    panel=player.starts.cpu().numpy()
    received=player.integrated.cpu().numpy()
    if not np.array_equal(received,opening) or (panel[:,:2]<0).any():raise ValueError("missing opening")
    if not np.array_equal(panel[play,0],panel[ctrl,0]):raise ValueError("opening anchor drift")
    if (panel[~opening,0]!=panel[~opening,1]).any():raise ValueError("control drift at opening")
    if c.opening!="challenger" and not np.array_equal(panel[play,1],panel[ctrl,1]):
        raise ValueError("unmatched opening")
    cover=np.concatenate(player.cover) if player.cover else np.empty((0,5))
    tape=np.concatenate(player.trace)
    # The learner is disabled in all modes. Store only what the engine
    # actually received at T0, not the transient anchor decision.
    start=tape[:,1]==0
    tape[start,3]=panel[tape[start,0].astype(int),1]
    follow=np.concatenate(player.route_trace) if player.route_trace else np.empty((0,8),int)
    np.savez_compressed(root/"moves.npz",openings=panel,cover=cover,tape=tape,continuation=follow)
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
    if len(cells)!=784:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    valid=(both!=-1).all(1)
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    moved=panel[play,1]!=panel[ctrl,1]
    altered=(accepted[play]>0)|(accepted[ctrl]>0)
    same=~moved&~altered
    rival=player.opponent.cpu().numpy()
    if not np.array_equal(rival[play],rival[ctrl]):raise ValueError("opponent mismatch")
    def stats(index):
        use=index&valid
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    s=dict(deals=c.count,games=2*c.count,complete=int(valid.sum()),unknown=int((both==-1).sum()),
        all_effect=stats(valid),active_effect=stats(~same),mulligan_effect=stats(moved),identical_redraw=stats(~moved),
        both_changed=stats(moved&altered),unchanged_mismatch=int((valid&same&(delta!=0)).sum()),
        rivals=[stats(rival[play]==k) for k in range(4)],
        score_gain=float(delta[valid].mean()),gain_ci95=ci(delta[valid].tolist()),edits=int(accepted.sum()),
        touched=int(altered.sum()),adopted=int(accepted[play].sum()),control_adopted=int(accepted[ctrl].sum()),
        offered=int(offered.sum()),incomplete=int(incomplete),opening_valid=int((panel[:,2]>0).sum()),
        changed_openings=int(moved.sum()),solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"))
    if len(follow):s["harvest"]=player.route.seal(root)
    s["terminal"]=player.terminal.seal()
    s["terminal"]["opening"]=c.opening
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"redraw",s["changed_openings"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    for k in ("plan","opening"):p.add_argument("--"+k,choices=["both","direct","challenger"],required=True)
    run(p.parse_args())
