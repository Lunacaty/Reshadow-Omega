"""Counterfactual ballot for stage 3 only. Never a human replay, a blind row,
or a privileged decision. One natural parent, one initial vote. A second
conditional continuation is a robustness veto, not another independent vote.
"""
from __future__ import annotations
import math
from collections import Counter
import numpy as np

KIND=("missed","symbolic","abstained","agreed","disputed")
VERSION="fallback-vote/1"


def tally(differences,draws,count,sequence):
    if (not 1<=sequence<=1_000_000 or len(differences)!=len(draws) or
        not 0<=len(draws)<=count or count<=0 or
        any(x is not None and x not in (-1.,-.5,0.,.5,1.) for x in [*differences,*draws])):
        raise ValueError("bad parent-level votes")
    main=[x for x in differences if x is not None]
    twins=[x for x in draws if x is not None]
    wins=sum(x>0 for x in main); losses=sum(x<0 for x in main)
    n=wins+losses
    # Unknown initial outcomes also count against a change in the sign gate.
    missing=len(draws)-len(main)
    worst=n+missing
    p=sum(math.comb(worst,k) for k in range(wins,worst+1))/(1<<worst) if worst else 1.
    alpha=.05/(sequence*(sequence+1))  # predeclared repeated looks, across a run
    main_net=sum(main); guard=sum(twins)
    checks=dict(enough_changes=n>=12,primary=main_net-missing>0,
                correct_direction=p<=alpha,redraw_support=guard>0,
                redraw_coverage=len(twins)>=.80*len(draws))
    return dict(disputes=len(draws),clear_votes=n,won=wins,lost=losses,unchanged=len(main)-n,
                missing=missing,net=main_net,average_pp=100*main_net/count,
                net_bounds=[main_net-missing,main_net+missing],
                redraw_net=guard,redraw_n=len(twins),one_sided_p=p,alpha=alpha,
                checks=checks,decision="student" if all(checks.values()) else "legacy")


def summarize(res,count,sequence):
    c=res.cost
    at,kind,turn,point=(c[k] for k in ("ballot_at","ballot_kind","stop_turn","stop_point"))
    if (c["complete_prefix"]!=count or c["split"]!="train" or c["mode"]!="handoff"
        or c["scheduled_parents"] or c["fork_fallbacks"] or c["stop_reason"]!="parent_count"
        or c["cross_turn_attempts"]<=0
        or not all(len(v)==count for v in (at,kind,turn,point,c["neural_values"],c["neural_kinds"]))
        or any(k not in range(5) or (k==0)!=(i==0) or (k==4 and i!=j)
               or (k!=4 and j!=0) for k,i,j in zip(kind,at,point))):
        raise ValueError("unsealed or misrouted ballot")
    dispute={i for i,k in enumerate(kind) if k==4}
    if set(c["foil_modes"])!=dispute or any(v!="real_fallback" for v in c["foil_modes"].values()):
        raise ValueError("invented tactic")
    if any(any(x) for i,x in enumerate(c["neural_kinds"]) if i not in dispute):
        raise ValueError("forecast outside dispute")
    seen=set();raw=[];second=[];neural=[];twin=[];net_vs_direct=0.
    predict=skipped=0
    for s in res.samples:
        pid=s.parent_id
        if (not s.is_handoff or s.arm_role!=0 or not s.training_eligible or pid in seen or pid not in dispute
            or s.a==s.b or s.b!=int(s.old_logits.argmax()) or s.k!=point[pid] or s.turn<turn[pid]
            or s.baseline_role!=2 or s.proposal_role!=1 or c["ladder_rows"][pid]["at"]!=[s.k]):
            raise ValueError("misbound action or extra sample")
        seen.add(pid)
        def diff(a,b):
            return float(b-a) if np.isfinite(a+b) else None
        d=diff(s.za,s.zb);u=diff(s.redraw_a,s.redraw_b)
        raw.append(d);second.append(u)
        # Optional diagnostic, not another chance to pass the primary test.
        x=c["neural_values"][pid];m=c["neural_kinds"][pid]
        if len(x)!=4 or len(m)!=4 or any(k not in (1,2,-1) or
                (k==-1)!=(v is None) or v is not None and not 0<=v<=1 for k,v in zip(m,x)):
            raise ValueError("broken hypothetical comparison")
        if -1 in m:skipped+=1
        use_b= -1 not in m and x[1]+x[3]>x[0]+x[2]+2.e-6
        predict+=int(use_b)
        neural.append(d if use_b else 0.)
        twin.append(u if use_b else 0.)
        if d is not None and not use_b:net_vs_direct-=d
    if dispute!=seen:raise ValueError("unmatched disputes")
    if any(v is not None for v in c["stop_prior"]):
        raise ValueError("an extra ad-hoc heuristic was evaluated")
    result=tally(raw,second,count,sequence)
    return dict(version=VERSION,round=sequence,games=count,
                kinds={KIND[i]:k for i,k in sorted(Counter(kind).items())},
                pure=result,decision=result["decision"],
                shadow=dict(changes=predict,unresolved=skipped,
                    net_vs_greedy=sum(v for v in neural if v is not None),
                    net_vs_student=net_vs_direct,redraw_gain=sum(v for v in twin if v is not None)),
                symbol_attempts=c["cross_turn_attempts"],network_queries=c["actual_policy_rows"],
                hypothetical=c["probe_forwards"],transitions=c["total_engine_transitions"],
                openings=c["openings_sha256"])
