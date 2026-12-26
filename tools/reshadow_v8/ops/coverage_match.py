"""Matched R97 live pilots. Change only the slate generator."""
from pathlib import Path
import numpy as np
import torch
from wave import inputs,save,sha
from open_league import ci
from intent_match import Match
from common_outcomes import VERSION,CommonWorld,read,benefits


class Coverage(Match):
    def __init__(self,c,bank,owner,active,rivals):
        super().__init__(c,bank,owner,np.ones_like(active),rivals)
        self.challenger=active
        self.common_outcomes=True
        data=torch.load(c.coverage,map_location="cpu",weights_only=True)
        run=read(c.coverage.parent/"summary.json")
        if (data["version"]!=VERSION or data["driver"]!=sha(Path(__file__).with_name("common_outcomes.py"))
                or run["sha"]!=sha(c.coverage) or not run["trial"]
                or any(t["seed"]==c.seed or t["bank"]!=bank.rules_hash or t["actor"]!=sha(c.direct)
                       or t["finish"]!=sha(c.finish) for t in data["origins"])):
            raise ValueError("unbound coverage model")
        self.response=CommonWorld(data["width"],data["modes"])
        self.response.load_state_dict(data["state"])
        self.response.cuda().eval()

    def prioritize(self,h,slab,e,a,k,uid,pad,base,alternative):
        rows=k.cpu().numpy()
        select=np.flatnonzero(self.challenger[h[rows,0]]&(h[rows,5]<0))
        if not len(select):return alternative,None
        live=rows[select]
        data=slab[live]
        stop=16+52*e+172*a
        g,x,y,ep,mask,_=inputs(h[live],data[:,:stop],e,a,"cuda")
        extra=data[:,stop:stop+24*(e+a)].reshape(-1,e+a,24).cuda()
        x=torch.cat((x,extra[:,:e]),2)
        y=torch.cat((y,extra[:,e:]),2)
        count=len(live);orig=base[select]
        ids=torch.arange(count,device="cuda")
        options=torch.arange(a,device="cuda")[None,:].expand(count,-1)
        actions=torch.cat((orig[:,None],options),1)
        mix,logit=self.response(g,x,y,ep,mask,torch.full_like(orig,2),actions,torch.zeros_like(actions))
        gain,harm=benefits(mix,logit)
        used=mask.clone();used[ids,orig]=True
        # Highest mean first. Allocate the two remaining slots to latent
        # cases the baseline and already nominated actions tend to miss.
        best=(gain-harm)[:,1:].masked_fill(used,-2.).argmax(1)
        alternative[select]=best
        used[ids,best]=True
        p=logit.sigmoid()
        remaining=mix.exp()*(1-p[:,0])*(1-p[ids,1+best])
        picks=[]
        for _ in range(2):
            score=(remaining[:,None,:]*p[:,1:]).sum(2).masked_fill(used,-1.)
            chosen=score.argmax(1)
            valid=(~used).any(1)
            picks.append(torch.where(valid,chosen,-1))
            remaining=remaining*(1-p[ids,1+chosen])
            used[ids,chosen]=True
        self.extra_options=np.full((len(h),2),-1,dtype="<i4")
        self.extra_options[live]=torch.stack(picks,1).int().cpu().numpy()
        return alternative,None


def finish_duel(c,root,t,h,notes,panel,span,valid,values,rivals,opening,play,ctrl):
    if not read(root/"arena/design.json").get("common_outcomes"):
        raise ValueError("coverage option missing")
    delta=values[:,0]-values[:,1]
    edits=notes[:,5]>=0
    by_game=[[] for _ in range(len(valid)*2)]
    for i,r in zip(h[edits,0],notes[edits]):
        by_game[i].append(tuple(map(int,r[[0,1,2,5]])))
    same=np.array([by_game[a]==by_game[b] for a,b in zip(play,ctrl)])
    alignment=(opening[play]==opening[ctrl])&(opening[play]>=0)
    if not valid.all() or not alignment.all() or np.any(delta[same]!=0):
        raise ValueError("differences before an intervention")
    np.savez_compressed(root/"evidence.npz",notes=notes,panel=panel,score=values,span=span)
    def stats(mask):
        a,b=values[mask].T
        return dict(pairs=len(a),active_wins=int((a==1).sum()),control_wins=int((b==1).sum()),
            active_draws=int((a==.5).sum()),control_draws=int((b==.5).sum()),gains=int((a>b).sum()),
            losses=int((a<b).sum()),net=float((a-b).sum()))
    def arm(ids):
        side=np.isin(h[:,0],ids)
        branches=panel[np.repeat(side,notes[:,6]),2:]
        fresh=side&(notes[:,6]>0)
        hold=fresh&(notes[:,8]>0)&(notes[:,3]==notes[:,6]-1)
        return dict(queries=int(fresh.sum()),branches=len(branches),worlds=int((branches> -3).sum()),
            invalid=int((branches==-2).sum()),proposals=int((fresh&(notes[:,3]>0)).sum()),
            confirmed=int((fresh&edits).sum()),adopted_delays=int((hold&edits).sum()),
            review=int((side&(notes[:,9]==2)).sum()),reused=int((side&(notes[:,9]==1)).sum()),
            reach={str(i):int((side&(span==i)).sum()) for i in range(1,4)})
    result=dict(deals=c.count,games=c.count*2,complete=c.count,unknown=0,all_effect=stats(valid),
        active_effect=stats(~same),aligned_effect=stats(valid),mulligan_difference=0,unchanged_mismatch=0,
        score_gain=float(delta.mean()),gain_ci95=ci(delta.tolist()),edits=int(edits.sum()),
        touched=int((~same).sum()),generation=c.generation,solver=c.budget,timing=t,
        receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"),
        tape=dict(packets=sha(root/"packets.npz"),outcomes=sha(root/"evidence.npz")),
        rivals=[stats(rivals==i) for i in range(4)],challenger=arm(play),reference=arm(ctrl),
        trial=False,use="training: identical maximum number of candidates and worlds, adaptive work measured separately")
    save(root/"summary.json",result)
    print("COVERAGE",result["all_effect"],result["reference"],result["challenger"],flush=True)
