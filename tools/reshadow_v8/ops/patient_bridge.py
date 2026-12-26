"""Check the projected interventions separately from real game effects."""
import json
import numpy as np
from wave import save,sha
from open_league import ci


def inspect_row(note,block):
    _,_,base,best,confirm,pick,n,width,plain,stage,second,isolate=map(int,note)
    if stage==1:
        if n or pick<0 or pick>=width or pick==base or isolate<1 or best!=-1:
            raise ValueError("late release")
        return 0
    if stage not in (0,2) or not 2<=n<=5 or tuple(block[:2,0])!=(base,second):
        raise ValueError("wrong decision")
    if len(set(map(tuple,block[:,:2])))!=n or block[:,0].min()<0 or block[:,0].max()>=width:
        raise ValueError("duplicate or unavailable action")
    if block[:,2:4].min() < -2 or block[:,2:].max()>3:
        raise ValueError("missing discovery world")
    timed=plain>=0
    if (block[:-1,1]!=0).any() or block[-1,1]!=2*timed:
        raise ValueError("unmatched delay")
    if timed and (not 0<plain<n-1 or block[-1,0]!=block[plain,0]):
        raise ValueError("delay changed initial action")
    def support(i,j,start):
        a,b=block[[j,i],start:start+2]
        if np.any((a< -1)|(b< -1)|(a==0)|((a>0)&(b<=0))):return -1
        return int(((a<0)&(b>0)).sum())
    votes=[0]+[support(i,0,2) for i in range(1,n)]
    if timed and support(n-1,plain,2)<1:votes[-1]=0
    proposal=int(np.argmax(votes)) or -1
    if best!=proposal:raise ValueError("proposal changed after validation")
    hold=best>0 and timed and best==n-1
    expected={0,best} if best>0 else set()
    if hold:expected.add(plain)
    for i in range(n):
        if i in expected:
            if block[i,4:].min()< -2:raise ValueError("unpaired confirmation")
        elif np.any(block[i,4:]!=-3):raise ValueError("second choice on reserved worlds")
    corroboration=support(best,0,4) if best>0 else -1
    additional=support(best,plain,4) if hold else -1
    if (corroboration!=confirm or additional!=isolate or
        pick!=(block[best,0] if confirm>0 and (not hold or isolate>0) else -1)):
        raise ValueError("unsupported prescription")
    if pick<0:return 0
    a,b=block[[0,best],2:]
    return int(b[(a<0)&(b>0)].max())


def finish(c,root,open_hands,log,t,seat,play,ctrl,rivals,valid,values,h,rows):
    design=json.loads((root/"arena/design.json").read_bytes())
    if not design.get("patient_bridge"):raise ValueError("wrong controller")
    note=np.array([row[:12] for row in rows],dtype="i4")
    if not np.array_equal(note[:,[1,2,5,7,10]],h[:,[2,5,7,4,6]]):
        raise ValueError("unmatched receipts")
    blocks=[np.asarray(z[12:],"i4").reshape(-1,6) for z in rows]
    depth=np.array([inspect_row(q,b) for q,b in zip(note,blocks,strict=True)],dtype="i2")
    panel=np.concatenate(blocks)
    edit=note[:,5]>=0
    gid=h[:,0]//2
    if not np.array_equal(log,h[edit][:,[0,2,5,7]]):raise ValueError("unexecuted intervention")
    if getattr(c,"coverage",None):
        from coverage_match import finish_duel
        return finish_duel(c,root,t,h,note,panel,depth,valid,values,rivals,open_hands,play,ctrl)
    age=np.zeros(c.count,"i2")
    np.maximum.at(age,gid,depth)
    count=np.bincount(gid[edit],minlength=c.count)
    delta=values[:,0]-values[:,1]
    same=count==0
    aligned=(open_hands[play]==open_hands[ctrl])&(open_hands[play]>=0)
    if not (valid.all() and aligned.all() and np.array_equal(same,age==0)) or (delta[same]!=0).any():
        raise ValueError("non-controller difference")
    np.savez_compressed(root/"evidence.npz",notes=note,panel=panel,score=values,span=depth)
    def stats(z):
        a,b=values[z].T
        return dict(pairs=len(a),active_wins=int((a==1).sum()),control_wins=int((b==1).sum()),
             active_draws=int((a==.5).sum()),control_draws=int((b==.5).sum()),
             gains=int((a>b).sum()),losses=int((a<b).sum()),net=float((a-b).sum()))
    repeated=note[:,9]==1
    review=note[:,9]==2
    proposed=(note[:,3]>0)&(note[:,8]>=0)&(note[:,3]==note[:,6]-1)
    active_delay=proposed&edit
    evidence=panel[:,2:]
    tape=dict(packets=sha(root/"packets.npz"),outcomes=sha(root/"evidence.npz"),
        roots=int((~repeated).sum()),openings=len(np.unique(gid)),branches=len(panel),
        prospects=int((note[:,3]>0).sum()),confirmed=int((edit&~repeated).sum()),
        delays_tested=int(((note[:,8]>=0)&~repeated).sum()),delays_proposed=int(proposed.sum()),
        delays_adopted=int(active_delay.sum()),reused=int(repeated.sum()),reviews=int(review.sum()),
        renewed=int((review&active_delay).sum()),worlds=int((evidence> -3).sum()),invalid=int((evidence==-2).sum()),
        terminals={str(w):int((evidence==w).sum()) for w in range(4)})
    result=dict(deals=c.count,games=c.count*2,complete=c.count,unknown=0,all_effect=stats(valid),
        aligned_effect=stats(valid),active_effect=stats(~same),unchanged_mismatch=0,mulligan_difference=0,
        score_gain=float(delta.mean()),gain_ci95=ci(delta.tolist()),edits=len(log),touched=int((~same).sum()),
        edit_unit="public correction or withdrawal, multiple per game possible",generation=c.generation,solver=c.budget,
        timing=t,receipt=sha(root/"arena/games.jsonl"),trace=sha(root/"moves.npz"),
        rivals=[stats(rivals==i) for i in range(4)],tape=tape,
        by_remaining={str(j):stats(age==j) for j in range(4)},multiple=stats(count>=2),
        delayed=stats(np.isin(np.arange(c.count),gid[active_delay])),trial=False,use="training only")
    save(root/"summary.json",result)
    print("PATIENT",result["all_effect"],tape,flush=True)
