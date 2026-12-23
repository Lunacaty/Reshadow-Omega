"""Paired *adjacent* interventions on one trajectory. No deck, outcome selection or evaluator.
Baseline i is the unassisted student starting at the i-th divergence. The next baseline
is the same rollout after exactly one policy edit: intervening steps agreed with the student.
"""
from __future__ import annotations

from collections import defaultdict
import random

import numpy as np

PROTOCOL = "v9.exit-ladder/1"
MAX_CUTS = 12


def validate(window, cuts, shared, mode, split, grid):
    if shared:
        if (mode!="exit_curve" or split!="train" or not 2 <= len(grid) <= MAX_CUTS+1 or
                grid[0]!=0 or grid[-1]>9999 or grid!=sorted(set(grid))):
            raise ValueError("invalid shared exit grid")
    if window or cuts:
        if (shared or mode!="handoff" or split!="train" or not 1 <= cuts <= min(MAX_CUTS,window)
                or window>64 or not grid or not 0<min(grid)<=max(grid)<9999):
            raise ValueError("invalid practice ladder")



def condition(sample):
    """Use both common-deal contrasts, never an imagined probability of winning."""
    raw=sample.za-sample.zb
    alt=sample.redraw_a-sample.redraw_b
    return .5*(raw+alt) if np.isfinite(raw) and np.isfinite(alt) else raw


def join_redraw(cost,finished):
    source=cost.get("redraw_source")
    n=cost["complete_prefix"]
    if not isinstance(source,list) or len(source)!=n:
        raise ValueError("missing redraw coverage")
    main=[]
    siblings=defaultdict(dict)
    for r in finished:
        pid,arm=r["parent_id"],r["arm_role"]
        if arm not in (14,15):
            main.append(r)
            continue
        if not 0<=pid<n or arm in siblings[pid] or source[pid]<2:
            raise ValueError("redraw arm without a unique eligible cut")
        val=r["score"]
        if val not in (0.,.5,1.) and not np.isnan(val):raise ValueError("bad redraw result")
        siblings[pid][arm]=val
    for pid,role in enumerate(source):
        cuts=len(cost["ladder_rows"][pid]["at"])
        if (role not in (-1,0) and not 2<=role<2+cuts or
                set(siblings.get(pid,()))!=({14,15} if role>=2 else set())):
            raise ValueError("unmatched redraw or wrong-cut witness")
    return main,source,siblings

def _outcomes(cost, finished):
    prefix = cost["complete_prefix"]
    data=cost.get("ladder_rows")
    if data is None or len(data)!=prefix:
        raise ValueError("missing ladder witnesses")
    score = [{} for _ in range(prefix)]
    for rec in finished:
        parent, role = rec["parent_id"], rec["arm_role"]
        value = rec["score"]
        if not 0 <= parent < prefix or role in score[parent] or (
                np.isfinite(value) and value not in (0.,.5,1.)):
            raise ValueError("bad ladder result")
        score[parent][role]=value
    for row, arms in zip(data,score):
        cuts=row["at"]
        if (len(cuts)>MAX_CUTS or cuts != sorted(set(cuts)) or
                len(cuts)!=len(row["turns"]) or cuts and cuts[0]<1):
            raise ValueError("invalid fork ordering")
        spine=set(arms).intersection((0,1))
        if len(spine)!=1 or set(arms)-spine != set(range(2,2+len(cuts))):
            raise ValueError("missing or extra autonomous child")
    return data, score


def project_exits(result, grid):
    """One terminal per parent per k; no alias based on outcome equality."""
    data, scores = _outcomes(result.cost,result.finished)
    exits={k:[] for k in grid}
    for pid,(row,arms) in enumerate(zip(data,scores)):
        expected = [next((2+i for i,t in enumerate(row["at"]) if t>k),0) for k in grid]
        if (0 not in arms or expected != row["shared"] or set(expected)!=set(arms)
                or row["at"] and row["at"][-1]>grid[-1]):
            raise ValueError("non-causal shared exit reference")
        for k, role in zip(grid,expected):
            exits[k].append(dict(parent_id=pid,arm_role=role,score=arms[role]))
    return exits


class FreeReservoir:
    """A bounded, score-blind sample of all free decisions, not always the first eight."""
    def __init__(self,seed,capacity):
        self.capacity=capacity
        self.seed=seed
        self.counts=defaultdict(int)
        self.streams={}
        self.samples=defaultdict(list)

    def reserve(self,pid):
        self.counts[pid]+=1
        seen=self.counts[pid]
        if seen<=self.capacity:
            return seen-1
        if pid not in self.streams:
            self.streams[pid]=random.Random((self.seed<<32)^pid^0x407E2B3)
        j=self.streams[pid].randrange(seen)
        return j if j<self.capacity else None

    def put(self,pid,slot,s):
        items=self.samples[pid]
        if slot==len(items):
            items.append(s)
        else:
            items[slot]=s


class PracticeBook:
    def __init__(self,seed,cap):
        self.free=FreeReservoir(seed,cap)
        self.roots=defaultdict(list)
        self.pending={}

    def add(self, sample, summary):
        pid=sample.parent_id
        chain=self.roots[pid]
        if sample.a==sample.b or not sample.is_handoff or len(chain)>=MAX_CUTS:
            raise ValueError("invalid ladder intervention")
        sample.baseline_role=2+len(chain)
        chain.append(sample)
        self.pending[pid,sample.baseline_role]=(sample,summary.copy())

    def next_observation(self,pid,role,summary):
        entry=self.pending.pop((pid,role),None)
        if entry is not None:
            s,prev=entry
            s.event_target=np.clip(summary-prev,-2.,2.).astype(np.float32)
            s.event_target[-1]=float(abs(float(summary[-1]-prev[-1]))>1e-4)

    def close(self,cost,finished,*,redraw=False):
        if redraw:
            finished,donors,siblings=join_redraw(cost,finished)
            stats=dict(accepted=len(siblings),prefix_mismatch=donors.count(-1),untouched=donors.count(0),
                       resolved=0,base_points=0.,alt_points=0.,opposite=0,both_nonzero=0,
                       base_only=0,alt_only=0,neither=0)
        witnesses, scores=_outcomes(cost,finished)
        samples=[]
        full_chains, spanning, changed, terminal_differences=0,0,0,0
        joint_score=0.
        counts=[0]*(MAX_CUTS+1)
        for pid,(row,arms) in enumerate(zip(witnesses,scores)):
            roots=self.roots.get(pid,[])
            if ([s.k for s in roots] != row["at"] or [s.turn for s in roots]!=row["turns"]
                    or row["shared"]):
                raise ValueError("server cut schedule differs from client")
            spine=0 if 0 in arms else 1
            counts[len(roots)]+=1
            spanning+=int(len(set(row["turns"]))>1)
            for i,s in enumerate(roots):
                s.proposal_role=s.baseline_role+1 if i+1<len(roots) else spine
                s.zb=arms[s.baseline_role]
                s.za=arms[s.proposal_role]
                if redraw and donors[pid]==s.baseline_role:
                    s.redraw_a=siblings[pid][14]
                    s.redraw_b=siblings[pid][15]
                    main=s.za-s.zb
                    alt=s.redraw_a-s.redraw_b
                    if np.isfinite(main) and np.isfinite(alt):
                        stats["resolved"]+=1
                        stats["base_points"]+=float(main)
                        stats["alt_points"]+=float(alt)
                        stats["opposite"]+=int(main*alt<0)
                        bucket=("both_nonzero" if main and alt else "base_only" if main else
                                "alt_only" if alt else "neither")
                        stats[bucket]+=1
                changed+=int(np.isfinite(s.za) and np.isfinite(s.zb) and s.za!=s.zb)
                samples.append(s)
            if roots and all(np.isfinite(list(arms.values()))):
                # Roles are 2,3,... in order of divergence, then spine. The
                # total is never copied onto, or divided among, the steps.
                gain=arms[spine]-arms[2]
                if sum(s.za-s.zb for s in roots)!=gain:
                    raise ValueError("broken telescoping difference")
                full_chains+=1
                terminal_differences+=int(gain!=0)
                joint_score+=gain
            for s in self.free.samples.get(pid,()):
                # An autonomous pre-fork prefix follows the FIRST baseline,
                # not a later intervention. A free child has its own outcome.
                own=(2 if roots else spine) if s.arm_role==0 else s.arm_role
                s.za=s.zb=arms[own]
                samples.append(s)
        cost["ladder_summary"]=dict(cuts_per_parent=counts,paired_steps=sum(i*n for i,n in enumerate(counts)),
            decisions_changing_result=changed,cross_turn_parents=spanning,
            fully_resolved_nonempty=full_chains,changed_chain_result=terminal_differences,
            net_points_on_resolved_chains=float(joint_score),
            agreements=sum(row["agree"] for row in witnesses),deferrals=sum(row["defer"] for row in witnesses))
        if redraw:cost["ladder_summary"]["conditional"]=stats
        return samples
