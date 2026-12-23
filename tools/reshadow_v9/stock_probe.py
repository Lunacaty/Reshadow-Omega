"""Training-only common-prefix intervention on an actual available hand
resource. A learned conditional proposal competes with an unchanged actor
and an immediate return after the very same first move. Never a val result.
"""
import argparse,torch,time
from pathlib import Path
import numpy as np
from collections import Counter
from . import resource_guard
from .stock_plan import H,K,relations
from .episode_course import ACTOR,WEIGHTS,origin
from .bridge_fit import read,write,sha,ROSTER
from .train_v9 import load_checkpoint,_save_json
from .paired_evidence import weights_sha256
from .wave_client import run_v9_wave

HEAD="4447d6068c4f436bfc1c993b6bf2236d8c6b38184c15450e036aac5079264289"
def attach(anchor,ck,dev):
    if ck.resolve()!=ck or sha(ck)!=HEAD:raise ValueError("different option source")
    net,_=load_checkpoint(ck,dev)
    parent=anchor.state_dict();w=net.state_dict()
    if set(parent)!={k for k in w if not k.startswith("options.")}:raise ValueError("different base")
    net.load_state_dict({**w,**parent})
    if any(not torch.equal(net.state_dict()[k],v)for k,v in parent.items()):
        raise ValueError("backbone changed")
    return net.eval().requires_grad_(False)

class Probe:
    """All arms share the frozen backbone. No change until the network
    offers two ACTUALLY different legal alternatives involving the same
    resource. Each trial addresses at most one contract; repeated activation,
    cancellation and maturation depend on live posterior and availability.
    """
    def __init__(self):
        self.events={}
        self.closed=set()
        self.training={}
    def act(self,parents,b,y):
        q=y["anchor"].masked_fill(~b.legal_valid,-torch.inf)
        n=q.shape[0];idx=torch.arange(n,device=q.device)
        keys=y["option"][:,:,:4]
        take=relations(b,y["stock_mask"])
        # Distinguish the consumed subject/material from a target that may
        # be copied without consumption. Choice prompts never initiate holds.
        paid=(take[...,0]+take[...,2]>0)&(b.legal[:,:,9:10]<.5)
        base=q.argmax(1)
        at=paid[idx,base]
        per=q[...,None,None]+y["impact"]
        gain,best=per.max(1)
        odd=best[:,:,::2];even=best[:,:,1::2]
        lag_gain=gain[:,:,1::2]-per[idx,base,:,1::2]
        slot=torch.arange(H,device=q.device)[None,:,None]
        later_paid=paid[idx[:,None,None],even,slot]
        now_paid=paid[idx[:,None,None],odd,slot]
        p=y["roles"].float();now=p[:,:,1::2];lag=p[:,:,2::2]
        # An alternative must actually spare this object; not a switch
        # between two unrelated attacks or a change of fusion duplicates.
        candidates=(~later_paid)&at[...,None]&(lag>now)&(lag>p[:,:,:1])&(lag_gain>1.e-5)
        merit=(lag-now)*lag_gain.clamp(max=2.)
        ranking=merit.masked_fill(~candidates,-1)
        record=torch.cat((keys,p,odd.float(),even.float(),now_paid.float(),
                          later_paid.float(),lag_gain,ranking,at[...,None].float()),-1)
        t0=(b.global_vec[:,0]*12).round().int()
        header=torch.stack((base,t0,b.legal_valid.sum(1)),1)
        x=torch.cat((header.float(),record.flatten(1)),1).cpu().numpy()
        choice=[];first=[];slots=[];alt=[]
        for i,(row,pid) in enumerate(zip(x,parents,strict=True)):
            old,t,count=map(int,row[:3]);z=row[3:].reshape(H,-1);change=old
            if pid not in self.closed and t>0:
                rec=self.events.get(pid)
                if rec is None:
                    h,k=np.unravel_index(z[:,33:37].argmax(),(H,4))
                    h,k=int(h),int(k)
                    if z[h,33+k]>0:
                        uid=z[h,:4].tolist();change=int(z[h,17+k])
                        rec=dict(key=uid,kind=k,at=t,old=old,new=change,count=count,
                                 posterior=z[h,4:13].tolist(),gain=float(z[h,29+k]),
                                 actions=[[t,old,change]],last=t,seen=1,end="terminal")
                        self.events[pid]=rec
                        first.append(i);slots.append(h);alt.append(change)
                else:
                    match=(z[:,:4]==rec["key"]).all(1).nonzero()[0]
                    if len(match)>1:raise ValueError("ambiguous hand id")
                    if len(match)==0:
                        rec["end"]="expired";self.closed.add(pid)
                    else:
                        v=z[int(match[0])];k=rec["kind"]
                        rec["seen"]+=1;rec["last"]=t
                        # The worker can now enact the original use or adapt
                        # to a competing use. Do not force a fixed delay.
                        recent=v[5+2*k];future=v[6+2*k]
                        if recent>=future and recent>v[4] and v[21+k]:
                            change=int(v[13+k])
                            rec["end"]="release";self.closed.add(pid)
                        elif max(v[4:13])>2*future:
                            rec["end"]="revise";self.closed.add(pid)
                        elif v[37] and v[33+k]>0:
                            change=int(v[17+k])
                        elif v[37]:
                            rec["end"]="yield";self.closed.add(pid)
                        if change!=old:rec["actions"].append([t,old,change])
            if not 0<=change<count:raise ValueError("illegal proposal")
            choice.append(change)
        if first:
            i=torch.tensor(first,device=q.device);j=torch.tensor(alt,device=q.device);s=torch.tensor(slots,device=q.device)
            # Save only PRE-choice visible inputs for later calibration.
            feat=torch.cat([b.global_vec[i,:29],b.entity[i,s,:12],b.legal[i,base[i]],
                b.legal[i,j],p[i,s],(q[i,base[i]]-q[i,j])[:,None]],-1).float().cpu().numpy()
            if not np.isfinite(feat).all():raise ValueError("bad projection")
            for pos,v in zip(first,feat,strict=True):self.training[parents[pos]]=v.tolist()
        y["logits"]=q.scatter(1,torch.tensor(choice,device=q.device).reshape(-1,1),q.max(1,keepdim=True).values+1.)

def finish(out,probe,pl,h):
    q=out/"wave";cost=read(q/"wave_accounting.json")
    raw=read(q/"isolated_arms.json");pr=read(q/"protocol.json")
    a=read(q/"models.json")["weights"]
    if not(pr.get("stock_probe") and not pr["paired_correction"] and pr["split"]=="train"
           and pr["seed_domain"]==0 and pr["roster_sha256"]==ROSTER and
           pr["count"]==raw["accepted_parent_prefix"]==cost["complete_prefix"]==pl["starts"]
           and a["student"]==h and a["opponent"]==ACTOR and
           not cost["proposal_transitions"] and not cost["fork_fallbacks"]):
        raise ValueError("bad training contract")
    arms={}
    for x in raw["rows"]:
        key=x["parent"],x["role"]
        if key in arms or x["matchup"]!="train":raise ValueError("invalid parent")
        arms[key]=x
    counts=Counter();results=[]
    for i,v in enumerate(cost["correction_counts"]):
        rec=probe.events.get(i)
        if v!=int(bool(rec)):raise ValueError("unexplained intervention")
        roles=(5,6,7)if v else(5,)
        r=[arms.pop((i,k))for k in roles]
        if len({(x["opening_sha256"],x["deck"],x["other"],x["first"])for x in r})!=1:
            raise ValueError("not paired")
        score=[x["score"]for x in r]
        if not v:score*=3
        row=dict(parent=i,deck=r[0]["deck"],opponent=r[0]["other"],score=score,program=rec)
        if v:
            row["pre"]=probe.training[i];counts["active"]+=1
            counts["repeated"]+=len(rec["actions"])>=2
            counts["cross"]+=rec["actions"][-1][0]>rec["at"]
            counts["end_"+rec["end"]]+=1
        results.append(row)
        if None in score:counts["unresolved"]+=1;continue
        full,base,one=score
        if (not rec or len(rec["actions"])==1)and full!=one:
            raise ValueError("identical decisions diverged")
        for name,value in zip(("full","base","one"),score):counts[name]+=value
        for name,x,y in (("total",full,base),("first",one,base),("continuation",full,one)):
            counts[name+"_gained"]+=x>y;counts[name+"_lost"]+=x<y;counts[name+"_net"]+=x-y
    if arms or len(results)!=pl["starts"] or len(probe.training)!=len(probe.events):
        raise ValueError("bad arm roster")
    write(out/"candidates.json",results)
    return dict(starts=len(results),control=ACTOR,worker=HEAD,candidate=h,counters=dict(counts))

def main(out,dll):
    pl=read(out/"plan.json");tic=time.monotonic()
    if (out.resolve()!=out or sha(dll)!=pl["engine"]or pl["intervention"]!="probe/1"or
        pl["source"]!=WEIGHTS or pl["starts"]<=0 or (out/"wave").exists()or pl["budget"]!=0):
        raise ValueError("unexpected probe")
    dev=torch.device("cuda:0");resource_guard.configure(out,dev)
    jobs=out.parent;anchor_model=origin(jobs,dev).eval().requires_grad_(False)
    actor=attach(anchor_model,jobs/"v9_campaign_76_bind/model/v9.pt",dev)
    h=weights_sha256(actor)
    probe=Probe();write(out/"public.json",dict(phase="paired",starts=pl["starts"]))
    print("same-root, training only, one-step vs continued",pl,h,flush=True)
    res,_=run_v9_wave(["dotnet",str(dll)],out/"wave",actor,dev,opponent_model=anchor_model,
       mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],k_schedule="1",
       workers=pl["workers"],solver_budget=0,max_turn_span=0,bare_pair=True,stock_probe=probe,
       amp_bf16=False,max_action_budget=12288,engine_lock=out/"runtime_v9.json",record_natural_steps=False)
    if res.samples or res.cost["option_policy"]["parents"]!=pl["starts"]:raise ValueError("invalid sampling")
    stats=finish(out,probe,pl,h);stats["seconds"]=round(time.monotonic()-tic,2)
    stats["sha"]={s:sha(out/s)for s in ("plan.json","candidates.json","wave/models.json",
        "wave/isolated_arms.json","wave/wave_accounting.json","wave/protocol.json","wave/option_policy.json")}
    write(out/"outcome.json",stats);print(stats,flush=True)
    _save_json(out/"public.json",dict(phase="done",counts=stats["counters"]))
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True)
    a.add_argument("--dll",type=Path,required=True)
    args=a.parse_args();main(args.out,args.dll)
