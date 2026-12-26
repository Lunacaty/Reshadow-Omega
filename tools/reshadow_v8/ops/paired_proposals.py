"""Matched blind and development cohorts under one changed decision channel.

Exchange: change only the first legal exchange; no online planning on either
side. Question: keep both full planners and change which alternative competes
in the paired, three-world ballot; no extra vote, no direct intervention.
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

VERSION="situated-choice-v1"
from program_student import Student,load as restore

class Nominations(Student):
    """Offer a second opinion from the C1 student, never grant it control.

    The student's memory advances on real history only. All hypothetical
    rollouts, commitment construction and accept/reject tests belong to E291.
    A new proposal displaces the old alternative only on actual disagreement
    with both the default and that alternative. No extra question or world.
    """
    def __init__(self,bank,path,enabled,generation):
        model,w=restore(path,bank,"cuda")
        if w["generation"]!=generation:raise ValueError("student mismatch")
        super().__init__(model,len(enabled),19,enabled,False)
        self.edits=torch.zeros_like(self.changed);self.data=[]
    def rank(self,lanes,t,g,x,y,actor,public,pad,ep,own,leaf,real,scores,claimed):
        notice,record=super().rank(lanes,t,g,x,y,actor,public,pad,ep,own&real,leaf,real,scores.clone(),claimed)
        self.suggestion=notice.masked_fill(pad,-torch.inf).argmax(1)
        self.real=real
        return scores,record
    def schedule(self,j,t,base,proposal,g,actor,x,y,f,ep,pad,logits):
        ix=torch.where((proposal>=0)&self.enabled[j])[0]
        if not len(ix):return proposal
        r=j[ix];before=proposal[ix].clone()
        choice=self.suggestion[ix]
        alt=torch.where(choice==base[ix],before,choice)
        if (pad[ix,alt]|(alt==base[ix])|~self.real[ix]).any():
            raise ValueError("ineligible offer")
        proposal[ix]=alt
        self.edits[r]+=(alt!=before).long()
        self.data.append(torch.stack((r,t[ix],base[ix],before,alt,choice),1).int().cpu().numpy())
        return proposal

class ExchangeSurvey(Survey):
    def prepare(self,bank,path,enabled):
        import exchange_moments as ex
        from opening_matrix import cards
        w=torch.load(path,map_location="cuda",weights_only=True)
        if (not w["trial"] or w["source"]!=sha(ex.__file__) or w["version"]!=ex.VER
             or w["rules"]!=bank.rules_hash or w["prior"]!=CAPSULE):
            raise ValueError("unsupported exchange policy")
        self.entrance=[]
        for st in w["states"]:
            m=ex.Moments(w["width"]).cuda().eval();m.load_state_dict(st);self.entrance.append(m)
        self.project=cards;self.allowed=enabled;self.owner=self.seats.cpu().numpy()
        self.chosen=np.zeros(len(enabled),bool)
    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        answer=super().__call__(step,head,slab,e,a)
        j,who,_,num,t,_,_,_,slot=head[:,:9].T
        ix=np.flatnonzero(self.allowed[j]&(who==self.owner[j])&(t==0)&(num==16)&(slot==0)&~self.chosen[j])
        if len(ix):
            z=j[ix];ids=torch.as_tensor(z,device="cuda").long()
            # A challenger exists only for its assigned player's mulligan.
            if not (torch.as_tensor(who[ix],device="cuda")==self.seats[ids]).all():
                raise ValueError("rival attempted a replacement")
            self.chosen[z]=True
            basic=16+e*52;end=basic+a*172
            packet=slab[ix].to("cuda")
            x=packet[:,16:basic].reshape(-1,e,52)
            y=packet[:,basic:end].reshape(-1,a,172)
            extra=packet[:,end:end+24*(e+a)].reshape(-1,e+a,24)
            hand=torch.cat((x,extra[:,:e]),2);options=torch.cat((y[:,:16],extra[:,e:e+16]),2)
            pool=packet[:,-96:]
            full,drop=self.project(hand,options,pool,self.initial.public)
            mean=torch.stack([net.rank(full.half().float(),pool[:,1].long(),pool[:,2].long(),drop)
                              for net in self.entrance]).mean(0)
            fresh=(mean>=mean.amax(1,keepdim=True)-1e-6).long().argmax(1)
            answer[ix,0]=fresh.cpu().numpy();self.starts[ids,1]=fresh
        return answer

class Questions:
    def __init__(self,bank,path,enabled):
        import proposal_market as pm
        w=torch.load(path,map_location="cuda",weights_only=True)
        if (not w["run"] or w["kind"]!=pm.DOMAIN or w["source"]!=sha(pm.__file__) or
            w["bank"]!=bank.rules_hash or w["anchor"]!=CAPSULE):
            raise ValueError("unsupported question policy")
        self.models=[]
        for st in w["models"]:
            m=pm.Proposal(w["width"]).cuda().eval();m.load_state_dict(st);self.models.append(m)
        self.enabled=torch.as_tensor(enabled,device="cuda")
        self.propose=pm.propose
        self.edits=torch.zeros_like(self.enabled,dtype=torch.long)
        self.data=[]
    def schedule(self,j,t,base,proposal,g,actor,x,y,f,ep,pad,logits):
        ix=torch.where((proposal>=0)&self.enabled[j])[0]
        if not len(ix):return proposal
        def p(x):return x[ix].half().float()
        e=x.size(1)
        args=(p(g),p(actor),p(x),p(f[:,:e]),p(y),p(f[:,e:]),ep[ix],pad[ix],base[ix])
        out=torch.stack([net(*args) for net in self.models])
        before=proposal[ix].clone()
        alt,diagnostic=self.propose(out,pad[ix],base[ix],before)
        r=torch.arange(len(ix),device=g.device)
        if (pad[ix][r,alt]|(base[ix]==alt)).any():raise ValueError("invalid offer")
        proposal[ix]=alt
        self.edits[j[ix]]+=(before!=alt).long()
        d=torch.stack((j[ix],t[ix],base[ix],before,alt),1)
        self.data.append(torch.cat((d.float(),diagnostic),1).cpu().numpy())
        return proposal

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
    exchange=c.experiment=="exchange"
    plan=np.full(len(owner),not exchange,bool)
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    if sha(c.policy)!=CAPSULE:raise ValueError("wrong planning weights")
    with TemporaryDirectory(dir=root) as folder:
        model=unpack(c.policy,Path(folder),bank)
        model.seed=c.seed;model.count=c.count;model.learn_live=False;model.test=True
        player=(ExchangeSurvey if exchange else Survey)(model,bank,tab,owner,plan,np.ones(len(owner),int))
    if exchange:
        player.prepare(bank,c.weights,enabled)
    elif c.experiment=="nominate":
        player.coach=Nominations(bank,c.weights,enabled,c.generation)
        player.timing_trial=player.coach
    else:
        player.timing_trial=Questions(bank,c.weights,enabled)

    save(root/"protocol.json",dict(version=VERSION,seed=c.seed,split="train" if train else "evaluation only",
              generation=c.generation,solver=0,bank=bank.rules_hash,assignment=sha(root/"assignment.json"),
              guide=sha(guide),policy=CAPSULE,opening=c.experiment,plan=c.mode,learn_live=False,
              adapter=sha(__file__),parent=CAPSULE,weights=sha(c.weights),driver=sha(__file__),
              planner=sha(Path(__file__).with_name("development.py")),
              capsule=sha(Path(__file__).with_name("projection_bundle.py")),
              engine=sha("bin/DeckSearch.dll"),count=c.count,bridge=sha("wave.py"),workers=c.workers,lanes=c.lanes,
              scope=("changing the opening only, direct vs direct" if exchange else "single alternate candidate vs original, coupled existing planner")))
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
    if exchange:
        if not np.array_equal(enabled,player.chosen):raise ValueError("unassigned opening")
        moved=(panel[:,0]!=panel[:,1]).astype(int)
    else:
        moved=player.timing_trial.edits.cpu().numpy()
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
    if not exchange:
        roll=np.concatenate(player.timing_trial.data)
        by_key={(i,b["turn"]):b for i in play for b in raw[i]["ballot"]["reviews"]}
        if len(roll)!=len(by_key):raise ValueError("missing treatment")
        adopted=0;flipped=0
        for i,turn,base,old,alt in roll[:,:5].astype(int):
            b=by_key[i,turn]
            if b["initial"]!=base or b["alternative"]!=alt:raise ValueError("offer mismatch")
            if old!=alt:
                adopted+=int(b["accept"]);flipped+=int(b["program"]%2)
        s["interventions"]=dict(offered=len(roll),switched=int(moved.sum()),adopted=adopted,first=flipped)
        np.savez_compressed(root/"questions.npz",rows=roll)
    s["terminal"]=player.terminal.seal()
    save(root/"summary.json",s)
    print("SEALED",s["all_effect"],"changed",s["edits"],"drift",s["unchanged_mismatch"],flush=True)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"collect" if train else "eval")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("bank","out","job","policy","weights"):p.add_argument("--"+k,type=Path,required=True)
    for k in ("generation","seed","count","workers","lanes"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect","coupled"),required=True)
    p.add_argument("--experiment",choices=("exchange","question","nominate"),required=True)
    run(p.parse_args())
