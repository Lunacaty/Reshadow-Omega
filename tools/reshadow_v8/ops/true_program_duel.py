"""One frozen public treatment per independent physical deal.

The offer mechanism and the binding semantics are unchanged from
physical_programs. The selected arm depends on the scene alone.
"""
import json,argparse
from pathlib import Path
import torch
import numpy as np
from wave import save,sha,game_stream,inputs,direct,semantics,V8RuleBank
from program_player import ProgramPlayer
from contract_grid import arguments
from finish_sequence import decode
from plan_values import visible

from physical_programs import Counterfactual
from price_true import features,score,choose,VERSION,dependencies
from public_bundle import load
from open_league import ci

class Frozen(Counterfactual):
    def __init__(self,c,bank,seats,spec,active):
        super().__init__(c,bank,seats,spec)
        self.arm=torch.as_tensor(active,device=self.owner.device)
        self.pricing=torch.load(c.contract,map_location="cuda",weights_only=True)
        a=self.pricing
        if (not a["admit"] or a["version"]!=VERSION or a["source"]!=sha(Path(__file__).with_name("price_true.py"))
               or a["dependencies"]!=dependencies(c,bank)):raise ValueError("unsupported program price")

    @torch.inference_mode()
    def __call__(self,step,head,slab,e,a):
        n=16+52*e+172*a
        g,x,y,ep,pad,h=inputs(head,slab[:,:n],e,a,"cuda")
        idx=h[:,0].long();seat=h[:,1].long();turn=h[:,4].long()
        if (h[:,5]>=0).any() or (h[:,7]!=0).any():raise ValueError("no tactical solver")
        lane=2*idx+seat;own=self.owner[idx]==seat;p=self.actor
        base,m,ctx=direct(p.anchor,g,x,y,ep,pad,p.h[lane]);p.h[lane]=m
        answer=base.masked_fill(pad,-torch.inf).argmax(1)
        start=own&(turn==0)&(self.opening[idx]<0)
        self.opening[idx[start]]=answer[start]
        k=torch.where(own&(turn>0)&(h[:,3]>1))[0]
        if len(k):
            self.rowcount+=len(k)
            z=lane[k];j=idx[k];t=turn[k];keys=19*j
            extra=slab[:,n:n+24*(e+a)].view(len(h),e+a,24).to("cuda")[k]
            counts=slab[:,n+24*(e+a):n+24*(e+a)+2*a].view(len(h),a,2).to("cuda")[k]
            uses=counts[:,:,0].long()
            arm=self.arm[j]
            scene=g[k];actor=ctx[k];legal=y[k];bad=pad[k];entities=x[k];hide=ep[k]
            q,_=p.actor.public_actions(actor,legal,legal_pad_mask=bad,with_pairs=False,
                                     global_vec=scene,entity_feats=entities,entity_pad_mask=hide)
            scores,cache=p.program.propose(z,t,scene,entities,legal,extra,bad,hide,q.to(base.dtype))
            win,_,_,merit,_,_=decode(self.net,scene,entities,legal,actor,hide,bad,scores)
            locked=merit>=.35
            usual=torch.where(locked,win,scores.argmax(1))
            play=usual.clone()
            route=self.rule
            age=t-route.clock[keys]
            committed=(~route.stopped[keys])&(age>=0)&(age<=route.duration[keys])&(arm>0)
            table=torch.cat((entities,extra[:,:e]),2).half().float()
            moves=torch.cat((legal,extra[:,e:]),2).half().float()
            gl=scene.half().float()
            b=torch.where(committed)[0]
            if len(b):
                uid=j[b];key=keys[b]
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                changed=route.realise(key,t[b],state,menu,bad[b],table[b],hide[b],uses[b],
                      torch.zeros_like(uses[b]),usual[b],scores[b],locked[b])
                play[b]=changed
            spec=self.reservation[j]
            ready=(arm>0)&(self.offer[j]<0)&(t>=spec[:,0])&~locked
            self.waited[j]+=ready.long()
            admit=ready&((t>spec[:,0])|(self.waited[j]>spec[:,1]))
            b=torch.where(admit)[0]
            if len(b):
                gid=j[b]
                state,menu=route.view(gl[b],table[b],hide[b],moves[b])
                other=self.alternatives(b,menu,state,legal[b],scene[b],actor[b],bad[b],scores[b],
                            uses[b],usual[b],spec[b])
                if (other==usual[b]).any():raise ValueError("same offer")
                pair=torch.stack((usual[b],other),1)
                obs,options=visible(scene[b],actor[b],legal[b],scores[b],bad[b],pair)
                val,deviation=score(features(self.decider.nets,obs,options),self.pricing["coef"])
                choice=choose(val,deviation,self.pricing["factor"],self.pricing["floor"])
                actual=torch.where(choice%2==1,other,usual[b])
                self.offer[gid]=t[b]
                seq=torch.stack((gid,t[b],usual[b],other,choice,spec[b,2],self.waited[gid],
                                 h[k[b],3]),1)
                self.proposals.append(seq.int().cpu().numpy())
                play[b]=actual
                carry=torch.where(choice>=2)[0]
                if len(carry):
                    u=b[carry]
                    self.bind(j[u],t[u],state[carry],menu[carry],bad[u],table[u],hide[u],uses[u],
                              usual[u],other[carry],actual[carry],choice[carry])
            if (locked&(play!=usual)).any():raise ValueError("lost terminal policy")
            different=torch.where(play!=usual)[0]
            if len(different):
                i=different
                self.changes.append(torch.stack((j[i],t[i],usual[i],play[i],committed[i],
                      route.clock[keys[i]],route.duration[keys[i]]),1).int().cpu().numpy())
            p.program.apply(z,play,cache)
            answer[k]=play
        return torch.stack((answer,torch.full_like(answer,-1)),1).int().cpu().numpy()

def run(c):
    if c.count%784:raise ValueError("crossover incomplete")
    torch.set_num_threads(1);root=c.out;root.mkdir()
    bank=V8RuleBank.from_json(c.bank);tab=root/"semantics.bin";semantics(tab,bank)
    ids=np.arange(c.count);rng=np.random.default_rng(c.seed+79319)
    seat=(rng.permutation(392)[ids%392]+ids//392)%2
    play=2*ids+seat;ctrl=play^1;owner=np.repeat(seat,2)
    arm=np.zeros(len(owner),int);arm[play]=1
    guide=root/"guide.bin"
    np.stack((owner,np.full(len(owner),5),np.zeros(len(owner)),np.full(len(owner),255)),1).astype("u1").tofile(guide)
    save(root/"assignment.json",dict(active=play.tolist(),base=ctrl.tolist(),seat=seat.tolist()))
    tickets=np.stack((rng.integers(1,10,c.count),rng.integers(0,4,c.count),
                   rng.permutation(c.count)%4,rng.integers(0,1<<30,c.count)),1)
    actor=Frozen(c,bank,owner,tickets.repeat(2,axis=0),arm)
    save(root/"protocol.json",dict(seed=c.seed,split="evaluation only",solver=0,
          weights=load(c.direct,"cpu")["provenance"]["init"],actor=sha(c.direct),bank=bank.rules_hash,
          assignment=sha(root/"assignment.json"),candidate=sha(c.contract),basis=sha(c.values),choice="frozen",finish=sha(c.finish),driver=sha(__file__),
          implementation=sha(Path(__file__).with_name("program_player.py")),
          engine=sha("bin/DeckSearch.dll"),bridge=sha("wave.py"),count=c.count,
          scope="neural action and complete suffix vs E260; no solver, shared G81 opening and opponent"))
    def report(out,rows,done,n,t,phase="eval"):
        picked=out[play,1];known=(picked>=0)|(picked==-2)
        w=int((picked==seat).sum());d=int((picked==-2).sum());u=int((out[:,1]==-1).sum())
        save(c.job/"public.json",dict(generation=6,phase=phase,roots=done,requested=n,steps=rows,
                wins=w,draws=d,losses=int(known.sum())-w-d,unknown=u,workers=c.workers))
        print("PLAN-DUEL",phase,done,n,w,d,int(known.sum())-w-d,u,"seconds",round(t,2),flush=True)
    games,t=game_stream(root/"arena",bank,tab,c.seed,c.count,c.lanes,c.workers,"online",
            actor,report,guide=guide,details=True,reserve=True,compact=True,yoked=True,opening_chance=True,
            turn_critic=True,critic_train=False)
    log,file=actor.archive(root)
    raw={r["id"]:r for r in map(json.loads,(root/"arena/games.jsonl").open())}
    cells=set()
    for a,b,i in zip(play,ctrl,ids):
        x,y=raw[a],raw[b]
        if (x["ballot"]["reviews"] or y["ballot"]["reviews"] or x["lseat"]!=seat[i] or y["lseat"]!=seat[i]
            or any(x[k]!=y[k] for k in ("i","deck0","deck1","shuffle","first"))):raise ValueError("paired origin")
        cells.add((x["first"],x["deck0"],x["deck1"],seat[i]))
    if len(cells)!=784:raise ValueError("missing pairing")
    both=games[np.stack((play,ctrl),1),1]
    if ((both==-1).any() or (log["opening"][play]<0).any() or
           (log["opening"][play]!=log["opening"][ctrl]).any()):raise ValueError("unresolved origin")
    values=np.where(both==-2,.5,(both==seat[:,None]).astype("f"))
    delta=values[:,0]-values[:,1]
    edits=log["edits"]
    changed=edits[:,0].astype(int)
    first=np.isin(play,changed[edits[:,4]==0]);later=np.isin(play,changed[(edits[:,4]>0)&(edits[:,1]>edits[:,5])])
    touched=np.isin(play,changed)
    if not np.isin(changed,play).all() or np.any(~touched&(delta!=0)):
        raise ValueError("unknown divergence")
    events=log["contracts"];rev=log["review"]
    active=int((events[:,4]>0).sum());ever=events[events[:,4]>=2,0].astype(int)
    if not np.isin(events[:,0].astype(int),play).all():raise ValueError("control changed")
    def stats(use):
        return dict(pairs=int(use.sum()),active_wins=int((values[use,0]==1).sum()),
              control_wins=int((values[use,1]==1).sum()),active_draws=int((values[use,0]==.5).sum()),
              control_draws=int((values[use,1]==.5).sum()),gains=int((delta[use]>0).sum()),
              losses=int((delta[use]<0).sum()),net=float(delta[use].sum()))
    effect=stats(np.ones(c.count,bool))
    np.savez_compressed(root/"moves.npz",openings=log["opening"],deltas=edits[:,:4].astype(int),effects=edits)
    result=dict(deals=c.count,games=2*c.count,complete=c.count,unknown=0,mulligan_difference=0,
        unchanged_mismatch=0,all_effect=effect,aligned_effect=effect,active_effect=stats(touched),
        multi_turn=stats(first&later),admitted=active,offered=len(events),later=stats(later),
        bound=int(len(ever)),games_bound=int(len(np.unique(ever))),review=len(rev),revoked=int(rev[:,-1].sum()),arm='causal readout',
        score_gain=float(delta.mean()),gain_ci95=ci(delta.tolist()),edits=len(edits),
        touched=int(touched.sum()),generation=6,projections=0,solver=0,
        timing=t,receipt=sha(root/"arena/games.jsonl"),proposal=file,trace=sha(root/"moves.npz"))
    save(root/"summary.json",result)
    report(games,t["rows"],c.count*2,c.count*2,t["seconds"],"done")
    print("PLAN-DUEL",effect,result["multi_turn"],flush=True)

if __name__=="__main__":
    p=arguments(argparse.ArgumentParser())
    p.add_argument("--contract",type=Path,required=True)
    run(p.parse_args())
