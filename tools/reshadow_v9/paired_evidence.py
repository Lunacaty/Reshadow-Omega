"""V9 closed-prefix receipts. This module cannot import the game, teacher or evaluator."""
from __future__ import annotations
from collections import defaultdict
import gzip
import hashlib
import json
import struct
import torch

import numpy as np

from .scheduler import paired_bootstrap_ci95, linear_score_bounds
from .schema import V9FeatureSpec

VISIBLE_MAGIC = b"V9VIS007" + struct.pack("<5i", *V9FeatureSpec().layout())


def weights_sha256(model):
    h = hashlib.sha256()
    for name, t in sorted(model.state_dict().items()):
        h.update(repr((name, str(t.dtype), tuple(t.shape))).encode())
        h.update(t.detach().contiguous().cpu().reshape(-1).view(dtype=torch.uint8).numpy())
    return h.hexdigest()


# Segment 1: actor-visible bytes, no seed, opponent private observations, evaluation
# annotations, teacher IDs or recommendation fields. Each row stores its own action;
# a fork has multiple executed edges in the secondary table, never a fake single choice.
HEADER = struct.Struct("<6i")  # visible row number, E,T,A,M, index or -1 (fork)
FIELDS = ("global_vec","entity","entity_rule","event","event_subject_rule","event_target_rule",
          "legal","subject","target","action_rule","product_rule","material_ptr","material_idx")


def read_history(path, spec):
    with gzip.open(path, "rb") as f:
        if spec != V9FeatureSpec() or f.read(len(VISIBLE_MAGIC)) != VISIBLE_MAGIC:
            raise ValueError("not V9VIS007 or incompatible observation layout")
        while (hdr := f.read(HEADER.size)):
            offset, e, t, a, m, pick = HEADER.unpack(hdr)
            shapes = [(spec.global_dim,), (e,spec.entity_dim), (e,), (t,spec.event_dim), (t,), (t,),
                      (a,spec.legal_dim), (a,), (a,), (a,), (a,), (a+1,), (m,)]
            row = {}
            for i,(field,shape) in enumerate(zip(FIELDS,shapes)):
                count = int(np.prod(shape))
                b = f.read(4*count)
                if len(b) != 4*count:
                    raise EOFError("incomplete V9 visible frame")
                row[field] = np.frombuffer(b, dtype="<f4" if i in (0,1,3,6) else "<i4").reshape(shape)
            yield offset, pick, row


class WaveEvidence:
    def __init__(self, directory, mode, paired):
        self.directory, self.mode, self.paired = directory, mode, paired
        self.trace = self.index = None
        if mode in ("search_distill","handoff"):
            self.trace = gzip.open(directory / "visible.v9.gz", "wb", compresslevel=1)
            self.trace.write(VISIBLE_MAGIC)
            self.index = gzip.open(directory / "links.jsonl.gz", "wt", encoding="utf-8", compresslevel=1)
        self.rows = 0
        self.hist = {}
        self.transitions = defaultdict(int)
        self.evidence = defaultdict(dict)

    def observe(self, pid, role, lid, previous, step, k, fork, b, guide, a, data):
        if self.trace is None and (not self.paired or role not in (0,9)):
            return -1
        _, entity, _, events, _, _, legal, *_, materials = data
        size = len(legal)
        observation = tuple(memoryview(v).cast("B") if v.size else b"" for v in data)
        # C# only emits a recommendation before k, at k, and on guide-controlled suffixes.
        # At k the same visible row fans out to the actions indexed by arm in links.
        executed = (a if self.mode == "search_distill" else -1) if fork else (
            guide if 0 <= guide < size else b)
        if self.paired:
            key = pid, role
            if self.transitions[key] >= k:
                return -1
            h = self.hist.setdefault(key, hashlib.sha256())
            h.update(struct.pack("<4i", len(entity), len(events), size, len(materials)))
            for x in observation:
                h.update(x)
            if size > 1:
                self.transitions[key] += 1
                if self.transitions[key] == k:
                    label = "normal" if role == 9 else "anchor"
                    self.evidence[pid][label] = [h.hexdigest(), b]
                    del self.hist[key]
            h.update(struct.pack("<i", executed))
            return -1
        n = self.rows
        self.rows += 1
        self.trace.write(HEADER.pack(n,len(entity),len(events),size,len(materials),executed))
        for x in observation:
            self.trace.write(x)
        self.index.write(json.dumps([n,pid,role,lid,previous,step,k,int(fork),a,b]) + "\n")
        return n

    def close(self):
        if self.trace is not None:
            self.trace.close()
            self.index.close()
            self.trace = None

    def finish(self, samples, finished, prefix, fingerprints, version, *, ladder=False,redraw=False):
        self.close()
        by = defaultdict(dict)
        for f in finished:
            by[f["parent_id"]][f["arm_role"]] = f
        for pid, s in samples.items():
            if pid >= prefix:
                continue
            roles = by[pid]
            if self.mode == "four_cell" and s.a == s.b and 2 in roles and 3 in roles:
                for origin, alias in ((2,1),(3,4),(8,7)):
                    if origin in roles and alias not in roles:
                        x = dict(roles[origin], arm_role=alias, alias_of=origin)
                        roles[alias] = x
                        finished.append(x)
        manifest = dict(weights=fingerprints, accepted_parent_prefix=prefix, version=version,
                        visible_rows=self.rows, visible_format=VISIBLE_MAGIC[:8].decode() if self.rows else None,
                        link_columns="row,parent,arm,lane,ancestor_lane,own_turn,k,is_fork,a,b",
                        fork_edges="1:a,2:b; missing 1 and distinct proposals = unresolved, not a played arm",
                        discard="exclude parent >= accepted_parent_prefix, including incomplete tail")
        if ladder:
            manifest["fork_edges"]="ladder: roles 2+i are autonomous cuts; role 0/1 is spine; map via ladder_rows and per-step baseline_role/proposal_role, never infer from wins"
        if redraw:
            manifest["conditional"]="redraw_source=baseline role; 14=a,15=b; both student after locked move; no new training rows"
        (self.directory / "models.json").write_text(json.dumps(manifest, indent=2),encoding="utf-8")
        if not self.paired:
            return {}
        work = json.loads((self.directory / "wave_accounting.json").read_text(encoding="utf-8-sig"))
        proposed = set(work["cross_locked_nominated"])
        reached = set(work["cross_locked_reached"])
        if not reached <= proposed or any(p < 0 or p >= prefix for p in proposed):
            raise ValueError("invalid cross-turn nomination evidence")
        rows = []
        for pid in range(prefix):
            roles = by[pid]
            s = samples.get(pid)
            e = self.evidence[pid]
            x = {r: float(rec["score"]) if np.isfinite(rec["score"]) else None for r,rec in roles.items()}
            arrival = "anchor" in e and "normal" in e and e["anchor"][0] == e["normal"][0]
            r = dict(parent=pid, resolved=False, scores=x, reached_identical_prefix=arrival, cross_proposed=pid in proposed,
                     cross_reached=pid in reached, **e)
            if 0 in roles and x.get(0) is not None:
                r.update(early=True,resolved=True,new=0.,old=0.,change=0.)
            elif s is not None:
                r.update(early=False,k=s.k,a=s.a,b=s.b,distinct=s.a!=s.b,
                         chose_proposal=arrival and e["normal"][1]==s.a)
                if all(x.get(i) is not None for i in [1,2,7,8]):
                    new, old = x[1]-x[2], x[7]-x[8]
                    r.update(new=new,old=old,change=new-old,resolved=True)
            # A missing arm cannot erase what the other three arms actually scored.
            # A pre-fork timeout has no observed action or natural early result.
            common_choice = (s is not None and s.a == s.b)
            r["change_bounds"] = ((0., 0.) if x.get(0) is not None or common_choice
                                  else linear_score_bounds(x, {1:1, 2:-1, 7:-1, 8:1}))
            rows.append(r)
        with (self.directory / "locked_paired.jsonl").open("w",encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, allow_nan=False) + "\n")
        closed = [r for r in rows if r["resolved"]]
        differing = [r for r in rows if r.get("distinct")]
        delta = np.array([r["change"] for r in closed],dtype=np.float64)
        missing = prefix-len(closed)
        # Never select by success of the plan or by the outcome of arm D.
        tagged = [r for r in rows if r["cross_proposed"]]
        if any(not r.get("distinct") for r in tagged):
            raise ValueError("cross-turn cohort must be defined by distinct nominees at the fork")
        cd = np.array([r["change"] for r in tagged if r["resolved"]],dtype=np.float64)
        nc = len(tagged)-len(cd)
        cross = dict(nominated=len(tagged), rebound_in_D=len(reached), unresolved=nc,
                     paired_change=float(cd.mean()) if len(cd) else None,
                     ci95=paired_bootstrap_ci95(cd) if len(cd) else None,
                     missing_bounds=np.mean([r["change_bounds"] for r in tagged],axis=0).tolist() if tagged else None,
                     reached_identical=sum(r["reached_identical_prefix"] for r in tagged),
                     naturally_selected=sum(r.get("chose_proposal",False) for r in tagged))
        return dict(parents=prefix, complete=len(closed), cross_turn=cross, early=sum(r["early"] for r in closed),
                    unresolved=missing, distinct=len(differing),
                    old_B_minus_A=float(np.mean([r["old"] for r in closed])) if closed else None,
                    new_B_minus_A=float(np.mean([r["new"] for r in closed])) if closed else None,
                    paired_change=float(delta.mean()) if closed else None,
                    change_ci95=paired_bootstrap_ci95(delta) if closed else None,
                    missing_bounds=np.mean([r["change_bounds"] for r in rows],axis=0).tolist() if prefix else None,
                    reached_identical=sum(r["reached_identical_prefix"] for r in differing),
                    naturally_selected=sum(r["chose_proposal"] for r in differing),
                    selected_and_improved=sum(r["chose_proposal"] and r.get("change",0)>0
                                                and r.get("new",0)>0 for r in differing),
                    natural_unresolved=sum(r["scores"].get(9) is None for r in rows))
