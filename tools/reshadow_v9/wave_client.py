"""Reshadow V9 — High-Throughput Binary IPC Client (`V9WAVE03`) & 3-File Data Store.

Strict information-set & storage boundaries (Section 8):
  - Never feeds `guideSuggestion`, hidden state, or mechanism labels into ReshadowV9Model.
  - Maintains exact per-(laneId, seat) recurrent memory across ALL steps (including forced moves
    and mulligans), inheriting `memory[(parentLaneId, seat)]` cleanly when C# forks a parent lane.
  - Persists training batches in separated visible vs de-identified metadata files; never loads
    `isolated_eval_stats.json` into the learner.
"""

from __future__ import annotations

import hashlib
import json
import os
import struct
import subprocess
import time
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import torch

from .model import ReshadowV9Model
from .paired_evidence import WaveEvidence, weights_sha256
from . import ladder, resource_guard
from .rule_tree import RuleProgram
from .schema import OBSERVATION_SCHEMA, V9Batch, V9FeatureSpec, V9RuleGraphData


MAGIC = b"V9WAVE03"
SEED_SCHEDULE = "v9.seed-bands/1"


def read_public_plans(pipe,n):
    cues=np.frombuffer(_read_exact(pipe,n*4*16*4),dtype="<f4").reshape(n,4,16).copy()
    kind=cues[...,:5]
    if (not np.isfinite(cues).all() or (np.abs(cues)>1).any() or
        ((kind!=0)&(kind!=1)).any() or (kind.sum(-1)>1).any() or
        (cues[~kind.any(-1)]!=0).any()):
        raise ValueError("invalid actor-visible plan wire data")
    return cues


def _seed_domain(split: str, mode: str) -> int:
    if split == "train":
        return int(mode in ("four_cell", "exit_curve"))
    if split not in ("val", "blind_test", "eval"):
        raise ValueError("unrecognized wave split")
    return 2 if split == "val" else 3


def _pin_engine(path: Path, protocol: dict) -> None:
    """Freeze the content actually loaded, not just the .dll path or command line."""
    identity = {k:protocol[k] for k in ("schedule","observation","layout","binary","roster_sha256",
                                       "rules_digest","graph_sha256","rule_tree","rule_tree_sha256")}
    try:
        with path.open("x",encoding="utf-8") as f:
            json.dump(identity,f,indent=2)
    except FileExistsError:
        if json.loads(path.read_text(encoding="utf-8"))!=identity:
            raise ValueError("runtime rules, engine or roster differ from campaign")


def _read_exact(stream, n: int) -> bytes:
    if n == 0:
        return b""
    buf = bytearray(n)
    view = memoryview(buf)
    got = 0
    while got < n:
        chunk = stream.read(n - got)
        if not chunk:
            raise EOFError(f"V9WAVE03 stream closed after {got}/{n} bytes")
        view[got : got + len(chunk)] = chunk
        got += len(chunk)
    return bytes(buf)


class _VisibleHistory:
    """Append-only per (lane,seat). Never pass a hidden state from another policy.

    A new fork sends its own complete pre-action history. A later frame may only
    append at its exact offset. Samples retain immutable prefixes, not B x T copies.
    """
    def __init__(self):
        self.rows = {}

    def drop(self, lane):
        for seat in (0, 1):
            self.rows.pop((lane, seat), None)

    def expand(self, meta, events, sources, targets, *, live_spine=False):
        size = max(1, int(meta[:, 7].max()))
        if (np.any(meta[:, 15] < 0) or np.any(meta[:, 15] > meta[:, 7]) or
                np.any(meta[:, 7] - meta[:, 15] > events.shape[1])):
            raise ValueError("invalid visible event extent")
        parts = (events, sources, targets)
        full = [np.full((len(meta), size, *p.shape[2:]), 0 if i == 0 else -1, dtype=p.dtype)
                for i, p in enumerate(parts)]
        prefixes = []
        for i, row in enumerate(meta):
            lane, parent, seat, end, start = map(int, row[[0, 1, 4, 7, 15]])
            if parent and not live_spine:
                self.drop(parent)
            key = lane, seat
            length, arrays = self.rows.get(key, (0, None))
            if start != length or seat not in (0, 1):
                raise ValueError("visible event trace out of sync")
            if arrays is None or end > len(arrays[0]):
                space = max(16, end, length * 2)
                grown = [np.empty((space, *p.shape[2:]), dtype=p.dtype) for p in parts]
                if arrays is not None:
                    for a, old in zip(grown, arrays):
                        a[:length] = old[:length]
                arrays = grown
            for a, addition, padded in zip(arrays, parts, full):
                a[start:end] = addition[i, :end-start]
                padded[i, :end] = a[:end]
            self.rows[key] = end, arrays
            prefix = tuple(a[:end] for a in arrays)
            for x in prefix:
                x.setflags(write=False)
            prefixes.append(prefix)
        return size, *full, prefixes


@dataclass
class HandoffSample:
    """Single collected training sample (visible observation + de-identified fork metadata)."""

    parent_id: int
    version: int
    k: int
    arm_role: int
    seat: int
    turn: int
    # Visible observation arrays (numpy CPU float32/int32)
    global_vec: np.ndarray        # [96]
    entity: np.ndarray            # [E, 90]
    entity_rule: np.ndarray       # [E]
    event: np.ndarray             # [T, 32]
    legal: np.ndarray             # [A, 36]
    subject: np.ndarray           # [A]
    target: np.ndarray            # [A]
    action_rule: np.ndarray       # [A]
    product_rule: np.ndarray      # [A]
    material_ptr: np.ndarray      # [A+1]
    material_idx: np.ndarray      # [M]
    old_logits: np.ndarray        # [A]
    # De-identified action & outcome metadata
    a: int
    b: int
    is_handoff: bool
    is_natural_student: bool
    event_subject_rule: Optional[np.ndarray] = None  # [T]
    event_target_rule: Optional[np.ndarray] = None   # [T]
    prev_memory: Optional[np.ndarray] = None  # Always None in V9 stateless full-history reconstruction
    za: float = float("nan")
    zb: float = float("nan")
    event_target: Optional[np.ndarray] = None  # [16]
    # Optional Group A pre-execution Q_T
    group_a_compared: Optional[np.ndarray] = None  # [<=6]
    group_a_q: Optional[np.ndarray] = None         # [<=6]
    visible_row: int = -1
    nominated_ns: int = 0
    baseline_role: int = 2
    proposal_role: int = 1
    training_eligible: bool = True  # Never promote a diagnostic handoff into a training row.
    redraw_a: float = float("nan")
    redraw_b: float = float("nan")


@dataclass
class WaveRunResult:
    mode: str
    rules_digest: str
    rule_count: int
    samples: List[HandoffSample]
    finished: List[Dict[str, Any]]
    elapsed_sec: float
    total_waves: int
    total_decisions: int
    out_dir: Path
    locked: Dict[str, Any] = field(default_factory=dict)
    cost: Dict[str, Any] = field(default_factory=dict)
    parent_entropy: Dict[int, float] = field(default_factory=dict)


def collate_samples_to_batch(
    samples: List[HandoffSample],
    device: torch.device | str = "cpu",
    spec: V9FeatureSpec = V9FeatureSpec(),
) -> V9Batch:
    """Packs a variable-size list of HandoffSample into a padded V9Batch with CSR materials."""
    B = len(samples)
    if B == 0:
        raise ValueError("Cannot collate empty sample list")

    e_max = max(1, max(s.entity.shape[0] for s in samples))
    t_max = max(1, max(s.event.shape[0] for s in samples))
    a_max = max(1, max(s.legal.shape[0] for s in samples))

    g = np.zeros((B, spec.global_dim), dtype=np.float32)
    ent = np.zeros((B, e_max, spec.entity_dim), dtype=np.float32)
    ent_v = np.zeros((B, e_max), dtype=bool)
    ent_r = np.full((B, e_max), -1, dtype=np.int64)
    ev = np.zeros((B, t_max, spec.event_dim), dtype=np.float32)
    ev_v = np.zeros((B, t_max), dtype=bool)
    ev_sr = np.full((B, t_max), -1, dtype=np.int64)
    ev_tr = np.full((B, t_max), -1, dtype=np.int64)
    leg = np.zeros((B, a_max, spec.legal_dim), dtype=np.float32)
    leg_v = np.zeros((B, a_max), dtype=bool)
    subj = np.full((B, a_max), -1, dtype=np.int64)
    targ = np.full((B, a_max), -1, dtype=np.int64)
    arule = np.full((B, a_max), -1, dtype=np.int64)
    prule = np.full((B, a_max), -1, dtype=np.int64)
    old_l = np.full((B, a_max), -1e4, dtype=np.float32)

    mat_ptr = np.zeros(B * a_max + 1, dtype=np.int64)
    mat_idx_parts: List[np.ndarray] = []
    running = 0

    parent = np.zeros(B, dtype=np.int64)
    version = np.zeros(B, dtype=np.int64)
    kv = np.zeros(B, dtype=np.int64)
    av = np.zeros(B, dtype=np.int64)
    bv = np.zeros(B, dtype=np.int64)
    za = np.full(B, np.nan, dtype=np.float32)
    zb = np.full(B, np.nan, dtype=np.float32)
    pmask = np.zeros(B, dtype=bool)
    vmask = np.zeros(B, dtype=bool)
    etarg = np.zeros((B, spec.event_target_dim), dtype=np.float32)
    emask = np.zeros(B, dtype=bool)

    for i, s in enumerate(samples):
        g[i] = s.global_vec
        ei = s.entity.shape[0]
        if ei > 0:
            ent[i, :ei] = s.entity
            ent_v[i, :ei] = True
            ent_r[i, :ei] = s.entity_rule
        ti = s.event.shape[0]
        if ti > 0:
            ev[i, :ti] = s.event
            ev_v[i, :ti] = True
            for src, dst in ((s.event_subject_rule, ev_sr), (s.event_target_rule, ev_tr)):
                if src is not None:
                    if src.shape != (ti,):
                        raise ValueError("event-rule references must match the visible event trace")
                    dst[i, :ti] = src
        ai = s.legal.shape[0]
        if ai > 0:
            leg[i, :ai] = s.legal
            leg_v[i, :ai] = True
            subj[i, :ai] = s.subject
            targ[i, :ai] = s.target
            arule[i, :ai] = s.action_rule
            prule[i, :ai] = s.product_rule
            old_l[i, :ai] = s.old_logits

        for j in range(a_max):
            mat_ptr[i * a_max + j] = running
            if j < ai:
                running += int(s.material_ptr[j + 1] - s.material_ptr[j])
        if s.material_idx.size > 0:
            mat_idx_parts.append(s.material_idx.astype(np.int64, copy=False))

        parent[i] = s.parent_id
        version[i] = s.version
        kv[i] = s.k
        av[i] = s.a
        bv[i] = s.b
        za[i] = s.za
        zb[i] = s.zb
        pmask[i] = bool(s.is_handoff and np.isfinite(s.za) and np.isfinite(s.zb) and s.a != s.b and 0 <= s.a < ai and 0 <= s.b < ai)
        vmask[i] = bool((s.is_handoff or s.is_natural_student) and np.isfinite(s.zb) and 0.0 <= s.zb <= 1.0)
        if s.event_target is not None:
            etarg[i] = s.event_target
            emask[i] = True

    mat_ptr[B * a_max] = running
    mat_idx = np.concatenate(mat_idx_parts) if mat_idx_parts else np.zeros(0, dtype=np.int64)

    batch = V9Batch(
        global_vec=torch.from_numpy(g),
        entity=torch.from_numpy(ent),
        entity_valid=torch.from_numpy(ent_v),
        entity_rule=torch.from_numpy(ent_r),
        event=torch.from_numpy(ev),
        event_valid=torch.from_numpy(ev_v),
        event_subject_rule=torch.from_numpy(ev_sr),
        event_target_rule=torch.from_numpy(ev_tr),
        legal=torch.from_numpy(leg),
        legal_valid=torch.from_numpy(leg_v),
        subject=torch.from_numpy(subj),
        target=torch.from_numpy(targ),
        action_rule=torch.from_numpy(arule),
        product_rule=torch.from_numpy(prule),
        material_ptr=torch.from_numpy(mat_ptr),
        material_idx=torch.from_numpy(mat_idx),
        prev_memory=None,
        parent=torch.from_numpy(parent),
        version=torch.from_numpy(version),
        k=torch.from_numpy(kv),
        a=torch.from_numpy(av),
        b=torch.from_numpy(bv),
        za=torch.from_numpy(za),
        zb=torch.from_numpy(zb),
        old_logits=torch.from_numpy(old_l),
        value_mask=torch.from_numpy(vmask),
        pair_mask=torch.from_numpy(pmask),
        event_target=torch.from_numpy(etarg),
        event_target_mask=torch.from_numpy(emask),
    )
    return batch.to(device)


def _accumulate_cell_entropy(meta, logits, totals, counts):
    """One vectorized float64 pass over legal owner choices of a k=0 exit.
    Do not allocate B x max_menu scores in double when one lane has 2,296 moves.
    """
    rows = np.flatnonzero((meta[:, 4] == meta[:, 13]) & (meta[:, 8] > 1))
    if not len(rows):
        return
    lengths = meta[rows, 8].astype(np.int64)
    starts = np.cumsum(lengths) - lengths
    group = np.repeat(np.arange(len(rows)), lengths)
    values = logits[rows[group], np.arange(len(group)) - starts[group]].astype(np.float64)
    values -= np.maximum.reduceat(values, starts)[group]
    np.clip(values, -40., 0., out=values)
    np.exp(values, out=values)
    values /= np.add.reduceat(values, starts)[group]
    terms = values * np.log(np.clip(values, 1e-12, 1.))
    neff = np.exp(-np.add.reduceat(terms, starts))
    for pid, value in zip(meta[rows, 2].tolist(), neff.tolist()):
        totals[pid] = totals.get(pid, 0.) + value
        counts[pid] = counts.get(pid, 0) + 1


def _delay_nominate(meta,picks,logits,block=False):
    """Counterfactual pi conditioned on NOT using the proven new option.
    Run only after normal pi inference. The unmodified action is always sent
    to the paired control. No replacement on agreement or free continuations.
    """
    out=meta.copy()
    alt=np.full(len(meta),-1,dtype="<i4")
    for i in np.flatnonzero(meta[:,11]==-4):
        count=int(meta[i,8]);lock=int(meta[i,10]);pick=int(picks[i])
        bad=(meta[i,3] not in (5,8) or meta[i,9]) if block else (meta[i,3] or not meta[i,9])
        if (bad or meta[i,4]!=meta[i,13] or
            not 0<=lock<count or not 0<=pick<count or not 2<=count<=logits.shape[1]):
            raise ValueError("invalid option hold")
        if pick==lock:
            votes=logits[i,:count].copy()
            if not np.isfinite(votes).all():
                raise ValueError("nonfinite option logits")
            votes[lock]=-np.inf
            alt[i]=int(votes.argmax())
        out[i,10]=alt[i]
        out[i,11]=-1
    return out,alt


def run_v9_wave(
    decksearch_cmd: List[str],
    out_dir: str | Path,
    student_model: ReshadowV9Model,
    device: torch.device | str,
    mode: str = "handoff",
    split: str = "train",
    seed: int = 20261214,
    count: int = 64,
    lanes: int = 64,
    workers: int = 4,
    solver_budget: int = 160,
    max_turn_span: int = 1,
    step_limit: int = 280,
    k_schedule: str = "1,2,4,8",
    k_weights: str = "",
    roster_dir: str = "",
    version_tag: int = 0,
    opponent_model: Optional[ReshadowV9Model] = None,
    record_natural_steps: bool = True,
    max_natural_samples_per_game: int = 8,
    spec: V9FeatureSpec = V9FeatureSpec(),
    early_model: Optional[ReshadowV9Model] = None,
    engine_cap: int = 0,
    forward_cap: int = 0,
    coverage_grid: str = "",
    dependency_weights: Optional[Dict[str,str]] = None,
    common_mulligan: bool = False,
    budget_search: bool = False,
    max_action_budget: int = 16384,
    engine_lock: Optional[Path] = None,
    amp_bf16: bool = False,
    tactical_margin: float = 0.0,
    cell_weights: str = "",
    ladder_window: int = 0,
    ladder_cuts: int = 0,
    shared_exits: bool = False,
    paired_correction: bool = False,
    first_suffix: bool = False,
    bare_pair: bool = False,  # no auxiliary actor at inference; stop comparing after first split
    stock_probe=None,  # train-only study; separate physical arms for untouched, one step, persistent
    conditional_redraw: bool = False,
    stop_contrast: bool = False,
    neural_meter: bool = False,
    runtime_look: bool = False,
    runtime_probe: bool = False,
    runtime_parallel: bool = False,
    runtime_book=None,
    runtime_compare: bool = False,
    runtime_goal_candidate: bool = False,
    runtime_plan_candidate: bool = False,
    runtime_curriculum: int = 0,
    runtime_focus_anchors: Path|None = None,
    runtime_symmetric: bool = False,
    runtime_full_routes: int = 0,
    runtime_portfolio_routes: bool = False,
    runtime_context_compare: bool = False,
    backplay_observer_manifest: Path|None = None,
    vote_fallback: bool = False,
    elected_student: bool = False,
    order_probe: bool = False,
    delay_order: bool = False,
    resource_block: bool = False,
    asset_choice: bool = False,
    menu_choice: bool = False,
    quote_menu: bool = False,
    maturity: bool = False,
    exchange_sink=None,
    terminal_only: bool = False,
    preparation_cross: bool = False,
    plan_cross: bool = False,
    renew_timing: bool = False,
    reprice: bool = False,
    bundle_sink=None,
    debt_practice=False,
    settle_practice=False,
    measure_choices=None,
    resolve_choices=False,
    resolve_advance=False,
    trace_opportunity=False,
    cold_course=False,
    route_sink=None,
    axis_sink=None,
    playbook_sink=None,
    bare_comparator=None,  # optional second owner only, never used on the opponent
    supply_pair: bool = False,
) -> Tuple[WaveRunResult, V9RuleGraphData]:
    """Spawns C# `--v9-wave`, runs batched GPU inference, and returns resolved samples + rule graph."""
    if max_action_budget < 1 or max_natural_samples_per_game < 0:
        raise ValueError("invalid inference or collection budget")
    seed_domain = _seed_domain(split, mode)
    grid=[int(k) for k in k_schedule.split(",") if k.strip()]
    ladder.validate(ladder_window,ladder_cuts,shared_exits,mode,split,grid)
    book=ladder.PracticeBook(seed,max_natural_samples_per_game) if ladder_window else None
    departed=set()
    if split != "train" and (mode in ("handoff", "search_distill") or record_natural_steps):
        raise ValueError("evaluation split cannot supply training examples; set record_natural_steps=False")
    if terminal_only:
        if (mode!="handoff" or split!="train" or k_schedule!="1" or solver_budget<=0 or max_turn_span or
            ladder_window!=64 or ladder_cuts!=12 or record_natural_steps or dependency_weights or
            k_weights or cell_weights or coverage_grid or tactical_margin or budget_search or maturity or
            resource_block or asset_choice or order_probe or stop_contrast or delay_order or conditional_redraw or
            vote_fallback or neural_meter or shared_exits or elected_student or early_model is not None or opponent_model is None):
            raise ValueError("terminal suffix capture requires autonomous training roots")
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    args = list(decksearch_cmd) + [
        "--v9-wave",
        "--mode", mode,
        "--split", split,
        "--out", str(out_path),
        "--seed", str(seed),
        "--count", str(count),
        "--lanes", str(lanes),
        "--workers", str(workers),
        "--solver-budget", str(solver_budget),
        "--max-turn-span", str(max_turn_span),
        "--step-limit", str(step_limit),
        "--k-schedule", k_schedule,
    ]
    if ladder_window:
        args += ["--ladder-window", str(ladder_window), "--ladder-cuts", str(ladder_cuts)]
    if shared_exits:
        args.append("--shared-exits")
    if k_weights:
        args += ["--k-weights", k_weights]
    if tactical_margin > 0.0:
        args += ["--tactical-margin", f"{tactical_margin:.6g}"]
    if cell_weights:
        args += ["--cell-weights", cell_weights]
    if roster_dir:
        args += ["--roster-dir", roster_dir]

    if early_model is not None:
        if mode != "four_cell":
            raise ValueError("locked prefix requires a four_cell diagnostic")
        args += ["--paired-students"]
    meter=None
    asset=None
    if terminal_only:
        args.extend(["--natural-ratio","1","--teacher-ratio","0","--terminal-only"])
    if sum((bool(cold_course),route_sink is not None,axis_sink is not None,playbook_sink is not None))>1:raise ValueError("one course protocol only")
    if cold_course or route_sink is not None or axis_sink is not None or playbook_sink is not None:
        if (mode!="natural" or split!="train" or k_schedule!="1" or solver_budget<=0 or max_turn_span
                or maturity or paired_correction or first_suffix or budget_search or common_mulligan
                or record_natural_steps or opponent_model is None or engine_cap or forward_cap or ladder_window
                or bundle_sink is not None or dependency_weights or k_weights or coverage_grid or cell_weights
                or tactical_margin or measure_choices is not None or early_model is not None):
            raise ValueError("course requires isolated train schedule")
        if playbook_sink is not None:
            from .win_profile import export_profiles
            export_profiles(out_path/"profiles.json")
            args.append("--full-program")
            if getattr(playbook_sink,"guard",False):args.append("--guarded-sources")
            if getattr(playbook_sink,"portfolio",False):
                if not getattr(playbook_sink,"guard",False):raise ValueError("resource controls require matched programs")
                args.append("--resource-portfolio")
                if getattr(playbook_sink,"assembly",False):args.append("--resource-assembly")
            if getattr(playbook_sink,"syllabus",False):
                if getattr(playbook_sink,"guard",False):raise ValueError("mixed curriculum")
                args.append("--episode-course")
                if getattr(playbook_sink,"slate",False):args.append("--route-slate")
                if getattr(playbook_sink,"quote",False):args.append("--route-quote")
                if getattr(playbook_sink,"horizon",False):args.append("--quote-horizon")
                if getattr(playbook_sink,"isolate",False):args.append("--quote-isolate")
                if getattr(playbook_sink,"stagger",False):args.append("--shared-prefix-options")
                if getattr(playbook_sink,"probe_only",False):args.append("--episode-probe")
            elif getattr(playbook_sink,"probe_only",False):args.append("--source-probe")
        else:
            args.append("--axis-program" if axis_sink is not None else "--cold-course" if cold_course else "--route-handoff")
    if measure_choices is not None:
        if (mode!="natural" or split!="train" or k_schedule!="1" or solver_budget or max_turn_span
                or maturity or paired_correction or first_suffix or budget_search or common_mulligan
                or record_natural_steps or opponent_model is None or engine_cap or forward_cap or ladder_window
                or bundle_sink is not None or dependency_weights or k_weights or coverage_grid or cell_weights):
            raise ValueError("isolated passive train choices only")
        args.append("--measure-choices")
    if trace_opportunity:
        if not resolve_advance:raise ValueError("must cross a real response")
        args.append("--trace-opportunity")
    if resolve_advance:
        if not resolve_choices or split!="train" or mode!="natural" or max_turn_span:
            raise ValueError("not a forward contrast")
        args.append("--resolve-advance")
    if resolve_choices:
        if (measure_choices is not None or bundle_sink is None or solver_budget or supply_pair or debt_practice):
            raise ValueError("independent resolution trial")
        args.append("--resolve-choices")
    if settle_practice:
        if not debt_practice:raise ValueError("paired settlement without a root")
        args.append("--settle-practice")
    if debt_practice:
        if bundle_sink is None or split!="train" or solver_budget!=0 or supply_pair:raise ValueError("isolated debt training only")
        args.append("--debt-practice")
    if supply_pair:
        if bundle_sink is None or solver_budget<=0:raise ValueError("need paired route study")
        args.append("--supply-pair")
    if bundle_sink is not None:
        if (exchange_sink is not None or not maturity or (solver_budget and not supply_pair) or tactical_margin or
                engine_cap or forward_cap or terminal_only or preparation_cross or renew_timing):
            raise ValueError("isolated paired hand timing only")
        args.append("--bundle-practice")
    if reprice:
        if not renew_timing or solver_budget!=0 or engine_cap or forward_cap:
            raise ValueError("unlabelled paired utility only")
        args.append("--reprice")
    if renew_timing:
        if (exchange_sink is None or not maturity or (solver_budget<=0 and not reprice) or tactical_margin or
            preparation_cross or plan_cross or terminal_only):
            raise ValueError("isolated renewal timing only")
        args.append("--renew-timing")
    if plan_cross:
        if not preparation_cross:raise ValueError("needs crossed finish controls")
        args.append("--plan-cross")
    if preparation_cross:
        if (exchange_sink is None or not maturity or solver_budget<=0 or tactical_margin or
                early_model is not None or terminal_only):
            raise ValueError("paired resource decisions and a later clean proof are required")
        args.append("--preparation-cross")
    if exchange_sink is not None:
        if not maturity:raise ValueError("resource futures require maturity mode")
        args.append("--resource-futures")
    if maturity:
        if (mode!="natural" or split!="train" or k_schedule!="1" or (solver_budget and not preparation_cross and not renew_timing and not supply_pair) or max_turn_span
                or record_natural_steps or dependency_weights or k_weights or coverage_grid or cell_weights
                or resource_block or asset_choice or stop_contrast or neural_meter or order_probe or delay_order
                or elected_student or vote_fallback or shared_exits or early_model is not None or opponent_model is None
                or conditional_redraw or bare_pair or budget_search or common_mulligan or paired_correction or first_suffix):
            raise ValueError("only independent unlabelled timing studies may send ranks")
        args.append("--maturity-check")
    if quote_menu:
        if not menu_choice or reprice or engine_cap or forward_cap:
            raise ValueError("price matched menu only")
        args.append("--quote-menu")
    if menu_choice and not asset_choice:raise ValueError("need bounded menu ladder")
    if asset_choice:
        if (mode!="handoff" or split!="train" or k_schedule!="1" or solver_budget or max_turn_span
            or ladder_window!=64 or ladder_cuts!=1 or not conditional_redraw or record_natural_steps
            or dependency_weights or k_weights or coverage_grid or cell_weights or resource_block
            or stop_contrast or neural_meter or order_probe or delay_order or elected_student or vote_fallback
            or shared_exits or early_model is not None or opponent_model is None):
            raise ValueError("asset choice needs an autonomous owner, no teacher and a redraw control")
        if menu_choice:
            from .option_menu import MenuChoice
            asset=MenuChoice(seed)
            if quote_menu:
                from .menu_receipt import Consequences
                outcomes=Consequences()
            args.append("--menu-choice")
        else:
            from .asset_choice import AssetChoices
            asset=AssetChoices()
        args.extend(["--natural-ratio","1","--teacher-ratio","0","--asset-choice"])
    if resource_block:
        if (mode!="natural" or split!="train" or solver_budget<=0 or max_turn_span or k_schedule!="1"
            or record_natural_steps or order_probe or delay_order or bare_pair or paired_correction or first_suffix
            or budget_search or common_mulligan or dependency_weights or k_weights or coverage_grid or cell_weights
            or early_model is not None or opponent_model is None):
            raise ValueError("resource blocks are unlabelled only")
        args.append("--resource-block")
    if delay_order:
        if not order_probe:raise ValueError("a delay must be conditional on a proven order")
        args.append("--delay-order")
    if order_probe:
        if (split!="train" or mode!="handoff" or ladder_window!=64 or ladder_cuts!=(8 if delay_order else 3) or
            k_schedule!="1" or solver_budget or max_turn_span or stop_contrast or conditional_redraw
            or k_weights or cell_weights or coverage_grid or dependency_weights or record_natural_steps
            or opponent_model is None or elected_student or shared_exits or early_model is not None):
            raise ValueError("order mining is train-only and requires an unscheduled student prefix")
        args.extend(["--order-probe","--natural-ratio","1","--teacher-ratio","0"])
    if elected_student:
        if (vote_fallback or stop_contrast or not ladder_window or not solver_budget or
                max_turn_span<1 or split!="train" or mode!="handoff"):
            raise ValueError("fallback election is train-only")
        args.append("--defer-fallback")
    if vote_fallback:
        if (not neural_meter or not solver_budget or max_turn_span<1 or
                opponent_model is None or record_natural_steps):
            raise ValueError("a ballot requires both symbolic layers and an isolated comparator")
        args.append("--vote-fallback")
    if backplay_observer_manifest is not None:
        if (mode!="natural" or split!="train" or solver_budget or max_turn_span or
            record_natural_steps or runtime_look or runtime_book is not None or opponent_model is not student_model or
            not 1<=count<=24 or not 1<=lanes<=8 or k_schedule!="1"):
            raise ValueError("bare synthetic reset probe is not a natural rollout or evaluation")
        args.extend(("--backplay-observer-trial",str(backplay_observer_manifest)))
    if runtime_symmetric!=bool(getattr(runtime_book,"symmetric",False)) or runtime_symmetric and not (
         runtime_look and runtime_plan_candidate and runtime_goal_candidate and split=="train" and
         not (runtime_compare or runtime_curriculum or runtime_focus_anchors or bare_comparator)):
        raise ValueError("symmetric feedback needs two equal public observers and a training-only plan source")
    if (runtime_portfolio_routes!=bool(getattr(runtime_book,"portfolio",False)) or
        runtime_portfolio_routes and not 1<=runtime_full_routes<=32 or
        runtime_full_routes!=getattr(runtime_book,"full_routes",0) or
        not 0<=runtime_full_routes<=min(count,72) or runtime_full_routes and not (runtime_symmetric and runtime_parallel)):
        raise ValueError("full route tickets are symmetric training-only")
    if runtime_context_compare and not (split=="val" and runtime_compare and runtime_plan_candidate and
             runtime_parallel and not runtime_symmetric and not runtime_full_routes):
        raise ValueError("held plans require the same full public search on both arms")
    use_plan_wire=runtime_symmetric or runtime_context_compare
    if getattr(student_model.cfg,"plan_conditioned",False) and not use_plan_wire:
        raise ValueError("plan-conditioned checkpoints require a declared context feed")
    if (runtime_curriculum==6)!=(runtime_focus_anchors is not None) or runtime_curriculum==6 and runtime_probe:
        raise ValueError("focused route requires fixed TRAIN observation anchors")
    if runtime_curriculum not in (0,1,2,3,4,5,6) or runtime_curriculum and not (
        runtime_plan_candidate and runtime_book is not None and split=="train"):
        raise ValueError("practice requires the synthetic training corridor")
    if runtime_plan_candidate and (not runtime_goal_candidate or not (runtime_compare or runtime_book is not None)):
        raise ValueError("full plan requires paired controls or an isolated corridor")
    if runtime_goal_candidate and not (runtime_compare or runtime_plan_candidate):
        raise ValueError("typed option needs matched look controls")
    if (runtime_probe or runtime_parallel or runtime_compare or runtime_book is not None)and not runtime_look:
        raise ValueError("live options without live search")
    if runtime_look:
        if (mode!="natural"or split!=("train"if runtime_book is not None else "val")or not solver_budget or max_turn_span or k_schedule!="1"
            or record_natural_steps or (opponent_model is None if runtime_compare else opponent_model is not student_model)
            or early_model is not None or runtime_compare and runtime_book is not None or
            bare_pair or first_suffix or paired_correction or maturity or playbook_sink is not None or
            neural_meter or common_mulligan or budget_search or engine_cap or forward_cap or
            cell_weights or dependency_weights or k_weights or coverage_grid or runtime_probe and count>8):
            raise ValueError("live look challenger must share one frozen policy and independent starts")
        from .live_look import LiveScorer
        meter=LiveScorer(runtime_compare,runtime_plan_candidate);args.append("--runtime-look")
        if runtime_probe:args.append("--runtime-look-probe")
        if runtime_parallel:args.append("--runtime-look-parallel")
        if runtime_book is not None:args.append("--runtime-corpus")
        if runtime_symmetric:args.append("--runtime-symmetric")
        if runtime_context_compare:args.append("--runtime-context-compare")
        if runtime_full_routes:args.extend(("--runtime-full-routes",str(runtime_full_routes)))
        if runtime_portfolio_routes:args.append("--runtime-portfolio-routes")
        if runtime_compare:args.append("--runtime-compare")
        if runtime_goal_candidate:
            from .win_profile import export_profiles
            export_profiles(out_path/"profiles.json")
            args.append("--runtime-goal-candidate")
        if runtime_plan_candidate:args.append("--runtime-plan-candidate")
        if runtime_curriculum:args.extend(("--runtime-curriculum",str(runtime_curriculum)))
        if runtime_focus_anchors is not None:args.extend(("--runtime-focus-anchors",str(runtime_focus_anchors)))
    if neural_meter:
        if not stop_contrast:
            raise ValueError("measure a single train-only decision")
        from .local_look import Meter
        meter=Meter(seed)
        args.append("--neural-meter")
    if stop_contrast:
        if (not conditional_redraw or (not vote_fallback and (solver_budget or max_turn_span)) or k_schedule!="1" or
                ladder_cuts!=1 or ladder_window!=64 or coverage_grid or k_weights or
                dependency_weights or cell_weights or engine_cap or forward_cap):
            raise ValueError("stop contrast needs natural starts and no guide/steering")
        args.extend(["--natural-ratio","1","--teacher-ratio","0","--stop-contrast"])
    if conditional_redraw:
        if not ladder_window or split!="train" or mode!="handoff":
            raise ValueError("redraw is for training ladders only")
        args.append("--conditional-redraw")
    if common_mulligan: args.append("--common-mulligan")
    if paired_correction:
        if (mode!="natural" or split!="val" or solver_budget!=0 or record_natural_steps or
            budget_search or common_mulligan or early_model is not None or
            opponent_model is None or getattr(student_model,"anchor",None) is not opponent_model):
            raise ValueError("paired correction requires the frozen candidate's own anchor and val only")
        args.append("--paired-correction")
    if bare_comparator is not None and not bare_pair:raise ValueError("third model allowed only for matched validation")
    intent_probe=stock_probe is not None
    if intent_probe and (not bare_pair or split!="train" or max_turn_span or k_schedule!="1" or
            not (getattr(student_model.cfg,"stock_plan",False) or getattr(student_model.cfg,"bound_plan",False)) or
            bare_comparator is not None or
            coverage_grid or dependency_weights or cell_weights or k_weights):
        raise ValueError("expected an unweighted autonomous stock probe")
    two_policy=first_suffix or bare_pair
    if two_policy:
        if (first_suffix and bare_pair or paired_correction or mode!="natural" or split!=("train" if intent_probe else "val") or solver_budget!=0 or
                record_natural_steps or budget_search or common_mulligan or early_model is not None or
                opponent_model is None or engine_cap or forward_cap):
            raise ValueError("first/suffix decomposition needs complete teacher-free development pairs")
        args.append("--stock-probe" if intent_probe else "--paired-correction" if bare_pair else "--first-suffix")
    if budget_search: args.append("--budget-search")
    if (common_mulligan or budget_search) and (record_natural_steps or mode != "natural"):
        raise ValueError("evaluation controls cannot supply training examples")
    if dependency_weights:
        if mode!="handoff": raise ValueError("only the middle handoff source can be scheduled")
        args += ["--dependency-weights",json.dumps(dependency_weights,separators=(",",":"))]
    if coverage_grid:
        args += ["--coverage-grid", coverage_grid]
    args += ["--engine-cap",str(engine_cap),"--forward-cap",str(forward_cap)]
    models = dict(student=student_model, opponent=opponent_model or early_model or student_model,
                  anchor=early_model or student_model)
    if bare_comparator is not None:models["comparator"]=bare_comparator
    if spec != V9FeatureSpec() or any(net.spec != spec for net in models.values()):
        raise ValueError("wrong observation layout for V9WAVE03")
    if len({net.cfg.rule_format for net in models.values()})!=1:
        raise ValueError("refuse mixed observation schemas in one wave")
    use_tree = student_model.cfg.rule_format == "tree-v1"
    if use_tree:
        args += ["--tree-v1"]
    hashes = {}
    for net in set(models.values()):
        net.eval()
        net.invalidate_rule_cache()
        hashes[net] = weights_sha256(net)
    fingerprints = {k:hashes[v] for k,v in models.items()}
    mandate=None
    if any(getattr(m.cfg,"option_count",0)for m in models.values()):
        # For now one owner network and a legacy comparator. Inherit only
        # the live owner's own carry, never reset it at a divergence.
        if (not bare_pair or not getattr(student_model.cfg,"option_count",0) or
            any(getattr(models[k].cfg,"option_count",0)for k in ("opponent","comparator") if k in models)):
            raise ValueError("unsupported option protocol")
        from .options import OptionState
        if getattr(student_model.cfg,"bound_plan",False):
            from .bound_program import BoundState
            mandate=BoundState(device)
        elif getattr(student_model.cfg,"stock_plan",False):
            from .stock_plan import StockState
            mandate=StockState(device)
        else:mandate=OptionState(device)
    # Two exact frozen copies at the start of a campaign can share the same
    # inference route. Do not merge distinct teachers, configs or custom models.
    for role, net in models.items():
        if (type(net) is type(student_model) is ReshadowV9Model and
                fingerprints[role] == fingerprints["student"] and net.cfg == student_model.cfg):
            models[role] = student_model
    env = dict(os.environ, DOTNET_PROCESSOR_COUNT=str(workers))
    stderr_path = out_path / "wave.stderr.log"
    err_f = open(stderr_path, "wb")
    audit = WaveEvidence(out_path, mode, early_model is not None)

    proc = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err_f, env=env, bufsize=0)
    try:
        # 1. Read V9WAVE03 handshake
        magic = _read_exact(proc.stdout, 8)
        if magic != MAGIC:
            raise RuntimeError(f"Bad V9WAVE magic: {magic!r}")
        (digest_len,) = struct.unpack("<i", _read_exact(proc.stdout, 4))
        rules_digest = _read_exact(proc.stdout, digest_len).decode("utf-8")
        (rule_count,) = struct.unpack("<i", _read_exact(proc.stdout, 4))

        protocol=json.loads((out_path/"protocol.json").read_text(encoding="utf-8-sig"))
        if (protocol.get("protocol") != MAGIC.decode() or protocol.get("observation") != OBSERVATION_SCHEMA
                or protocol.get("layout") != list(spec.layout())):
            raise ValueError("C# and Python V9 observation schemas differ")
        expected = dict(mode=mode, split=split, seed=seed, count=count,
                        schedule=SEED_SCHEDULE, seed_domain=seed_domain, step_limit=step_limit,
                        rules_digest=rules_digest, rule_count=rule_count, max_turn_span=max_turn_span,
                        engine_cap=engine_cap, forward_cap=forward_cap, solver_budget=solver_budget,
                        paired_students=early_model is not None, common_mulligan=common_mulligan,
                        budget_search=budget_search, k_values=[int(k) for k in k_schedule.split(",") if k.strip()])
        if paired_correction or bare_pair:
            expected["paired_correction"]=not intent_probe
        if bool(protocol.get("stock_probe",False))!=intent_probe:raise ValueError("wrong stock route")
        if first_suffix:
            expected.update(first_suffix=True,paired_correction=False)
        if conditional_redraw:expected["conditional_redraw"]=True
        if bool(protocol.get("reprice",False))!=reprice:raise ValueError("wrong price protocol")
        if bool(protocol.get("supply_pair",False))!=supply_pair:raise ValueError("wrong route mode")
        if (bool(protocol.get("measure_choices",False))!=(measure_choices is not None) or
            (measure_choices is not None and protocol.get("measure_width")!=30)):
            raise ValueError("wrong measurement protocol")
        if bool(protocol.get("trace_opportunity",False))!=trace_opportunity:raise ValueError("wrong opportunity study")
        if bool(protocol.get("guarded_sources",False))!=bool(getattr(playbook_sink,"guard",False)):raise ValueError("wrong gate")
        if bool(protocol.get("resource_portfolio",False))!=bool(getattr(playbook_sink,"portfolio",False)):raise ValueError("wrong portfolio protocol")
        if bool(protocol.get("resource_assembly",False))!=bool(getattr(playbook_sink,"assembly",False)):raise ValueError("wrong assembly protocol")
        if bool(protocol.get("shared_prefix_options",False))!=bool(getattr(playbook_sink,"stagger",False)):raise ValueError("wrong option onset")
        if bool(protocol.get("quote_horizon",False))!=bool(getattr(playbook_sink,"horizon",False)):raise ValueError("wrong horizon")
        if bool(protocol.get("quote_isolate",False))!=bool(getattr(playbook_sink,"isolate",False)):raise ValueError("wrong first-move ablation")
        if bool(protocol.get("route_quote",False))!=bool(getattr(playbook_sink,"quote",False)):raise ValueError("wrong quote")
        if bool(protocol.get("route_slate",False))!=bool(getattr(playbook_sink,"slate",False)):raise ValueError("wrong slate")
        if bool(protocol.get("backplay_observer_trial",False))!=(backplay_observer_manifest is not None):
            raise ValueError("reset and natural protocol differ")
        if (bool(protocol.get("runtime_look",False))!=runtime_look or
            bool(protocol.get("runtime_look_parallel",False))!=runtime_parallel or
            bool(protocol.get("runtime_corpus",False))!=(runtime_book is not None)or
            bool(protocol.get("runtime_compare",False))!=runtime_compare or
            bool(protocol.get("runtime_goal_candidate",False))!=runtime_goal_candidate or
            bool(protocol.get("runtime_plan_candidate",False))!=runtime_plan_candidate or
            int(protocol.get("runtime_curriculum",0))!=runtime_curriculum or
            bool(protocol.get("runtime_symmetric",False))!=runtime_symmetric or
            int(protocol.get("runtime_full_routes",0))!=runtime_full_routes or
            bool(protocol.get("runtime_portfolio_routes",False))!=runtime_portfolio_routes or
            bool(protocol.get("runtime_context_compare",False))!=runtime_context_compare or
            (int(protocol.get("public_plan_slots",0)),int(protocol.get("public_plan_width",0)))!=
              ((4,16)if use_plan_wire else(0,0))):
            raise ValueError("wrong deployment evaluation")
        if bool(protocol.get("episode_course",False))!=bool(getattr(playbook_sink,"syllabus",False)):raise ValueError("wrong episode protocol")
        if bool(protocol.get("full_program",False))!=(playbook_sink is not None):raise ValueError("wrong teacher terms")
        if bool(protocol.get("axis_program",False))!=(axis_sink is not None):raise ValueError("incorrect program mode")
        if bool(protocol.get("route_handoff",False))!=(route_sink is not None):raise ValueError("incorrect release mode")
        if bool(protocol.get("cold_course",False))!=cold_course:raise ValueError("wrong course protocol")
        if (bool(protocol.get("resolve_choices",False))!=resolve_choices or
            bool(protocol.get("resolve_advance",False))!=resolve_advance):raise ValueError("wrong root protocol")
        if bool(protocol.get("settle_practice",False))!=settle_practice:raise ValueError("wrong release protocol")
        if bool(protocol.get("debt_practice",False))!=debt_practice:raise ValueError("wrong debt protocol")
        if bool(protocol.get("bundle_practice",False))!=(bundle_sink is not None):
            raise ValueError("incorrect pairing mode")
        virtual_n=0
        if bool(protocol.get("renew_timing",False))!=renew_timing:raise ValueError("wrong reservation study")
        if bool(protocol.get("plan_cross",False))!=plan_cross:raise ValueError("wrong preparation policy")
        if bool(protocol.get("preparation_cross",False))!=preparation_cross:raise ValueError("wrong comparison")
        if bool(protocol.get("terminal_only",False))!=terminal_only:raise ValueError("wrong suffix capture")
        if bool(protocol.get("resource_futures",False))!=(exchange_sink is not None):
            raise ValueError("unbound timing sink")
        if bool(protocol.get("maturity",False))!=maturity:
            raise ValueError("invalid timing flag")
        if bool(protocol.get("quote_menu",False))!=quote_menu:raise ValueError("wrong quote contract")
        if bool(protocol.get("menu_choice",False))!=menu_choice:raise ValueError("wrong menu contract")
        if bool(protocol.get("asset_choice",False))!=asset_choice:
            raise ValueError("asset study protocol mismatch")
        if bool(protocol.get("resource_block",False))!=resource_block:
            raise ValueError("resource block protocol mismatch")
        if bool(protocol.get("delay_order",False))!=delay_order or bool(protocol.get("order_probe",False))!=order_probe:
            raise ValueError("order wire mode mismatch")
        if bool(protocol.get("defer_fallback",False))!=elected_student:
            raise ValueError("unexpected training controller")
        if bool(protocol.get("vote_fallback",False))!=vote_fallback:
            raise ValueError("wrong fallback ballot")
        if bool(protocol.get("neural_meter",False))!=neural_meter:
            raise ValueError("disagreed on forecast wire format")
        if bool(protocol.get("stop_contrast",False))!=stop_contrast:
            raise ValueError("unexpected stop contrast mode")
        if ladder_window or shared_exits:
            expected.update(ladder=ladder.PROTOCOL,ladder_window=ladder_window,ladder_cuts=ladder_cuts,
                shared_exits=shared_exits,tactical_margin=float(f"{tactical_margin:.6g}"),
                cell_weights_sha256=hashlib.sha256(cell_weights.encode("ascii")).hexdigest().upper())
        changed = [k for k, v in expected.items() if protocol.get(k) != v]
        if changed:
            raise ValueError("wrong V9 experiment contract: "+", ".join(changed))
        for filename,field in [("rule_graph.json","graph_sha256")]+([("rule_tree.json","rule_tree_sha256")] if use_tree else []):
            if hashlib.sha256((out_path/filename).read_bytes()).hexdigest()!=protocol.get(field,"").lower():
                raise ValueError("C# rule program integrity check failed: "+filename)
        rule_graph = V9RuleGraphData.from_json(out_path / "rule_graph.json", spec=spec).to(device)
        if rule_graph.rules_digest != rules_digest:
            raise RuntimeError(f"RulesDigest mismatch: pipe={rules_digest} json={rule_graph.rules_digest}")
        if use_tree:
            rule_graph.program = RuleProgram.read(out_path / "rule_tree.json", rules_digest, rule_count, device)

        if engine_lock is not None:
            _pin_engine(engine_lock,protocol)
        send_group_a = mode == "search_distill"
        if send_group_a and protocol.get("group_a_order") != "student_then_q_before_execute_v1":
            raise ValueError("Group A needs a peer supporting pre-execution student-inclusive Q")

        # Per-(laneId, seat) last sample & summary for L_event deltas (strictly cleaned up on finish & fork!)
        last_sample_by_lane_seat: Dict[Tuple[int, int], HandoffSample] = {}
        last_summary_by_lane_seat: Dict[Tuple[int, int], np.ndarray] = {}
        parent_linked_event: set = set()
        history = _VisibleHistory()

        handoff_by_parent: Dict[int, HandoffSample] = {}
        parent_neff_sum: Dict[int, float] = {}
        parent_neff_cnt: Dict[int, int] = {}
        collect_entropy = (mode == "exit_curve" and expected["k_values"] == [0])
        # Exit/eval waves still receive full visible histories and score every move.
        # They have no stored action rows or next-state labels. A locked four-cell does.
        collect_labels = record_natural_steps or mode not in ("natural", "exit_curve")
        prefork_natural_by_parent: Dict[int, List[HandoffSample]] = {}
        # Prefix rows belong to both trajectories, even when B finishes before A.
        prefix_rows_used: Dict[int, int] = {}
        natural_samples_by_lane: Dict[int, List[HandoffSample]] = {}
        completed_natural_samples: List[HandoffSample] = []
        finished_records: List[Dict[str, Any]] = []
        total_waves = 0
        total_decisions = 0
        inferred_rows = 0
        common_queries=0
        separated=set()

        def _build_sub_batch(
            row_idx: np.ndarray,
            g_a: np.ndarray,
            ent_a: np.ndarray,
            ent_v: np.ndarray,
            ent_r_a: np.ndarray,
            ev_a: np.ndarray,
            ev_v: np.ndarray,
            ev_sr_a: np.ndarray,
            ev_tr_a: np.ndarray,
            leg_a: np.ndarray,
            leg_v: np.ndarray,
            subj_a: np.ndarray,
            targ_a: np.ndarray,
            arule_a: np.ndarray,
            prule_a: np.ndarray,
            mptr_a: np.ndarray,
            midx_a: np.ndarray,
            a_max_val: int,
        ) -> V9Batch:
            bs = int(row_idx.size)
            sub_mptr = np.zeros(bs * a_max_val + 1, dtype=np.int64)
            sub_midx_parts: List[np.ndarray] = []
            run = 0
            for si, bi_val in enumerate(row_idx):
                bi_i = int(bi_val)
                p0 = int(mptr_a[bi_i * a_max_val])
                p1 = int(mptr_a[(bi_i + 1) * a_max_val])
                sub_mptr[si * a_max_val : (si + 1) * a_max_val] = mptr_a[bi_i * a_max_val : (bi_i + 1) * a_max_val] - p0 + run
                if p1 > p0:
                    sub_midx_parts.append(midx_a[p0:p1])
                    run += p1 - p0
            sub_mptr[bs * a_max_val] = run
            sub_midx = np.concatenate(sub_midx_parts).astype(np.int64, copy=False) if sub_midx_parts else np.zeros(0, dtype=np.int64)
            return V9Batch(
                global_vec=torch.from_numpy(g_a[row_idx]),
                entity=torch.from_numpy(ent_a[row_idx]),
                entity_valid=torch.from_numpy(ent_v[row_idx]),
                entity_rule=torch.from_numpy(ent_r_a[row_idx].astype(np.int64)),
                event=torch.from_numpy(ev_a[row_idx]),
                event_valid=torch.from_numpy(ev_v[row_idx]),
                event_subject_rule=torch.from_numpy(ev_sr_a[row_idx].astype(np.int64)),
                event_target_rule=torch.from_numpy(ev_tr_a[row_idx].astype(np.int64)),
                legal=torch.from_numpy(leg_a[row_idx]),
                legal_valid=torch.from_numpy(leg_v[row_idx]),
                subject=torch.from_numpy(subj_a[row_idx].astype(np.int64)),
                target=torch.from_numpy(targ_a[row_idx].astype(np.int64)),
                action_rule=torch.from_numpy(arule_a[row_idx].astype(np.int64)),
                product_rule=torch.from_numpy(prule_a[row_idx].astype(np.int64)),
                material_ptr=torch.from_numpy(sub_mptr),
                material_idx=torch.from_numpy(sub_midx),
                prev_memory=None,
            ).to(device)

        use_amp_infer = bool(amp_bf16 and torch.device(device).type == "cuda")
        event_chunk_budget = 49152 if use_amp_infer else 24576
        next_runtime_heartbeat=0.
        if runtime_look:runtime_progress={}
        if runtime_compare:live_policy_by_lane={}
        with torch.inference_mode():
            while True:
                hdr = struct.unpack("<6i", _read_exact(proc.stdout, 24))
                B, NF, e_max, t_max, a_max, m_total = hdr
                if B == 0 and NF == 0:
                    break
                total_waves += 1

                if NF > 0:
                    fin_raw = np.frombuffer(_read_exact(proc.stdout, NF * 7 * 4), dtype="<i4").reshape(NF, 7)
                    for row in fin_raw:
                        lid, pid, role, oseat, ocode, steps, _ = [int(v) for v in row]
                        score = float("nan") if ocode < 0 else (0.0 if ocode == 0 else (0.5 if ocode == 1 else 1.0))
                        finished_records.append(
                            dict(lane_id=lid, parent_id=pid, arm_role=role, owner_seat=oseat, score=score, steps=steps)
                        )
                        if runtime_compare:live_policy_by_lane.pop(lid,None)
                        if runtime_look:
                            if role not in (5,6,7)or not 0<=pid<count:raise ValueError("virtual outcome in live heartbeat")
                            runtime_progress[pid]=runtime_progress.get(pid,0)|(1<<role)
                        # Bind realized scores back to handoff sample, pre-fork natural prefix, & lane samples
                        hs = handoff_by_parent.get(pid)
                        if hs is not None:
                            if role == 1:
                                hs.za = score
                            elif role == 2:
                                hs.zb = score
                                if hs.a == hs.b:
                                    hs.za = score
                        if role in (0, 2):
                            for ns in prefork_natural_by_parent.pop(pid, []):
                                ns.zb = score
                                ns.za = score
                                completed_natural_samples.append(ns)
                        for ns in natural_samples_by_lane.pop(lid, []):
                            ns.zb = score
                            ns.za = score
                            completed_natural_samples.append(ns)
                        # Cleanup finished lane trackers
                        if mandate is not None:mandate.drop(lid)
                        history.drop(lid)
                        last_sample_by_lane_seat.pop((lid, 0), None)
                        last_sample_by_lane_seat.pop((lid, 1), None)
                        last_summary_by_lane_seat.pop((lid, 0), None)
                        last_summary_by_lane_seat.pop((lid, 1), None)

                if runtime_look and time.monotonic()>=next_runtime_heartbeat:
                    next_runtime_heartbeat=time.monotonic()+15.
                    tmp=out_path/".runtime_progress.new"
                    targets=128 if runtime_book is not None else 160 if runtime_compare else 224
                    tmp.write_text(json.dumps(dict(seen_games=len(finished_records),
                        planned_games=count*(1 if runtime_book is not None else 2 if runtime_compare else 3),
                        complete_starts=sum(v==targets for v in runtime_progress.values()),planned=count,
                        real_decisions=total_decisions-(meter.virtual if meter else 0),updated_utc=time.time())),encoding="utf-8")
                    os.replace(tmp,out_path/"runtime_progress.json")
                if B == 0:
                    continue

                total_decisions += B
                # 16th field is the *seat-specific* length already transmitted on this lane.
                meta = np.frombuffer(_read_exact(proc.stdout, B * 16 * 4), dtype="<i4").reshape(B, 16).copy()
                g_arr = np.frombuffer(_read_exact(proc.stdout, B * spec.global_dim * 4), dtype="<f4").reshape(B, spec.global_dim).copy()
                ent_arr = np.frombuffer(_read_exact(proc.stdout, B * e_max * spec.entity_dim * 4), dtype="<f4").reshape(B, e_max, spec.entity_dim).copy()
                ent_r = np.frombuffer(_read_exact(proc.stdout, B * e_max * 4), dtype="<i4").reshape(B, e_max).copy()
                ev_arr = np.frombuffer(_read_exact(proc.stdout, B * t_max * spec.event_dim * 4), dtype="<f4").reshape(B, t_max, spec.event_dim).copy()
                ev_sr_arr = np.frombuffer(_read_exact(proc.stdout, B * t_max * 4), dtype="<i4").reshape(B, t_max).copy()
                ev_tr_arr = np.frombuffer(_read_exact(proc.stdout, B * t_max * 4), dtype="<i4").reshape(B, t_max).copy()
                t_max, ev_arr, ev_sr_arr, ev_tr_arr, prefixes = history.expand(
                    meta, ev_arr, ev_sr_arr, ev_tr_arr, live_spine=bool(book) or shared_exits or paired_correction or two_policy or resource_block or maturity or route_sink is not None)
                leg_arr = np.frombuffer(_read_exact(proc.stdout, B * a_max * spec.legal_dim * 4), dtype="<f4").reshape(B, a_max, spec.legal_dim).copy()
                subj_arr = np.frombuffer(_read_exact(proc.stdout, B * a_max * 4), dtype="<i4").reshape(B, a_max).copy()
                targ_arr = np.frombuffer(_read_exact(proc.stdout, B * a_max * 4), dtype="<i4").reshape(B, a_max).copy()
                arule_arr = np.frombuffer(_read_exact(proc.stdout, B * a_max * 4), dtype="<i4").reshape(B, a_max).copy()
                prule_arr = np.frombuffer(_read_exact(proc.stdout, B * a_max * 4), dtype="<i4").reshape(B, a_max).copy()
                mptr_arr = np.frombuffer(_read_exact(proc.stdout, (B * a_max + 1) * 4), dtype="<i4").copy()
                midx_arr = np.frombuffer(_read_exact(proc.stdout, m_total * 4), dtype="<i4").copy() if m_total > 0 else np.zeros(0, dtype=np.int32)
                summ_arr = np.frombuffer(_read_exact(proc.stdout, B * spec.event_target_dim * 4), dtype="<f4").reshape(B, spec.event_target_dim).copy()



                plans=read_public_plans(proc.stdout,B)if use_plan_wire else None
                tail=None
                if runtime_full_routes:
                    tail=np.frombuffer(_read_exact(proc.stdout,B*20),dtype="<i4").reshape(B,5).copy()
                    k=tail[:,0]>=0
                    choices=range(3 if runtime_portfolio_routes else 2)
                    if ((tail[k,0]>=runtime_full_routes).any() or (~np.isin(tail[k,1:3],list(choices))).any() or
                        (~np.isin(tail[k,3],[0,1])).any() or
                        (tail[k,4]<1).any() or (tail[~k]!=-1).any() or (meta[k,0]>=0).any() or
                        (meta[k,13]!=tail[k,3]).any() or (~np.isin(meta[k,14],[5,6])).any()):
                        raise ValueError("wrong hypothetical terminal trace cohort")
                if reprice or quote_menu:
                    probe=meta[:,0]<0
                    if (not np.array_equal(probe,meta[:,3]>=16) or np.any(meta[probe,3]>(21 if quote_menu else 19))
                            or np.any(meta[probe,14]!=5) or np.any(meta[probe,15]!=0)
                            or np.any(meta[probe,9]!=0) or np.any(meta[probe,11]!=-1)
                            or collect_labels!=quote_menu):
                        raise ValueError("mixed pricing and real branches")
                    virtual_n+=int(probe.sum())
                    for lid in meta[probe,0]:history.drop(int(lid))
                # No labels, timing samples or real arm joins for synthetic futures.
                sample_rows = (np.flatnonzero(~probe) if quote_menu else range(B)) if collect_labels else ()
                if meter:
                    sample_rows=meter.start(meta,history)
                for bi in sample_rows:
                    lid = int(meta[bi, 0])
                    plid = int(meta[bi, 1])
                    role = int(meta[bi, 3])
                    seat = int(meta[bi, 4])
                    key = (lid, seat)

                    if book and role>=2 and seat==int(meta[bi,13]):
                        book.next_observation(int(meta[bi,2]),role,summ_arr[bi])
                    prev_samp = last_sample_by_lane_seat.get(key)
                    prev_summ = last_summary_by_lane_seat.get(key)
                    if prev_samp is not None and prev_summ is not None and prev_samp.event_target is None:
                        delta = np.clip(summ_arr[bi] - prev_summ, -2.0, 2.0).astype(np.float32)
                        delta[-1] = 1.0 if abs(float(summ_arr[bi, -1] - prev_summ[-1])) > 1e-4 else 0.0
                        prev_samp.event_target = delta
                    elif not book and plid > 0 and role == 2 and seat == int(meta[bi, 13]) and (plid, seat) not in parent_linked_event:
                        # Strictly link student baseline Arm B (role==2, owner_seat only!) back to parent handoff sample!
                        parent_linked_event.add((plid, seat))
                        p_samp = last_sample_by_lane_seat.pop((plid, seat), None)
                        p_summ = last_summary_by_lane_seat.pop((plid, seat), None)
                        if p_samp is not None and p_summ is not None and p_samp.event_target is None:
                            delta = np.clip(summ_arr[bi] - p_summ, -2.0, 2.0).astype(np.float32)
                            delta[-1] = 1.0 if abs(float(summ_arr[bi, -1] - p_summ[-1])) > 1e-4 else 0.0
                            p_samp.event_target = delta
                        # Also clean up non-owner parent key to prevent any dict growth
                        last_sample_by_lane_seat.pop((plid, 1 - seat), None)
                        last_summary_by_lane_seat.pop((plid, 1 - seat), None)

                ent_cnts = meta[:, 6]
                ev_cnts = meta[:, 7]
                act_cnts = meta[:, 8]
                ent_valid = (np.arange(e_max)[None, :] < ent_cnts[:, None])
                ev_valid = (np.arange(t_max)[None, :] < ev_cnts[:, None])
                leg_valid = (np.arange(a_max)[None, :] < act_cnts[:, None])

                # Select models by routing metadata only; roles and proposals never enter V9Batch.
                # Arm 0 chooses both frozen candidates before the first continuation runs.
                logits_np = np.full((B, a_max), -1e4, dtype=np.float32)
                picks = np.zeros(B, dtype="<i4")
                if paired_correction or two_policy:
                    original_picks = np.zeros(B,dtype="<i4")
                if two_policy:
                    check=np.zeros(B,dtype=bool)
                resource_guard.poll()
                routes = {}
                if runtime_compare:
                    for lid,arm in meta[meta[:,0]>=0][:,[0,3]]:
                        existing=live_policy_by_lane.setdefault(int(lid),int(arm))
                        if existing!=arm or arm not in (5,7):raise ValueError("live owner policy changed")
                for i in range(B):
                    # Full event histories still advance. An actual singleton menu
                    # has exactly one legal answer and no policy or value label.
                    if ((book or shared_exits or paired_correction or two_policy or runtime_parallel) and meta[i,8]==1
                            and not (meter and meter.leaf[i])):
                        logits_np[i,0]=0.
                        continue
                    inferred_rows+=1
                    if two_policy:
                        role=int(meta[i,3])
                        if role not in ((5,6,7) if intent_probe else (5,6) if bare_pair else (5,6,7,8)):raise ValueError("wrong factorial role")
                        owner=meta[i,4]==meta[i,13]
                        # Every arm has the same fixed opponent. Only the owner changes.
                        # NN, OO, NO, ON respectively, with the first move set by the engine.
                        comparator=models.get("comparator",models["opponent"])
                        net=(student_model if role in (5,8) else comparator) if owner else models["opponent"]
                        if owner and role==5 and int(meta[i,2]) not in separated:
                            check[i]=True
                            common_queries+=1
                            routes.setdefault((comparator,True),[]).append(i)
                    elif runtime_compare:
                        key=int(meta[i,12]if meter.probe[i]else meta[i,0])
                        tag=live_policy_by_lane.get(key)
                        if tag not in (5,7):raise ValueError("forecast was not bound to its live policy")
                        net=student_model if tag==7 and meta[i,4]==meta[i,13]else models["opponent"]
                    else:
                        net = models["opponent"] if meta[i,4]!=meta[i,13] else (
                            models["anchor"] if meta[i,3] in (0,3,4,7,8) else student_model)
                    routes.setdefault((student_model if paired_correction else net,False), []).append(i)
                for (net,comparison), indexes in routes.items():
                    rows_per_chunk = max(1, min(max_action_budget // max(1, a_max), event_chunk_budget // t_max))
                    amp_ctx = torch.amp.autocast(device_type="cuda", dtype=torch.bfloat16) if use_amp_infer else nullcontext()
                    for pos in range(0, len(indexes), rows_per_chunk):
                        ids = np.asarray(indexes[pos:pos+rows_per_chunk], dtype=np.int64)
                        batch = _build_sub_batch(
                            ids, g_arr, ent_arr, ent_valid, ent_r, ev_arr, ev_valid, ev_sr_arr, ev_tr_arr,
                            leg_arr, leg_valid, subj_arr, targ_arr, arule_arr, prule_arr, mptr_arr, midx_arr, a_max,
                        )
                        with amp_ctx:
                            if mandate is not None and net is student_model:
                                if comparison:raise ValueError("option perspective")
                                past=mandate.take(meta[ids])
                                outputs=net.forward(rule_graph,batch,use_rule_cache=True,previous_option=past)
                                if intent_probe:
                                    # Pass the observation and a grouping identity only: no other arm,
                                    # private choices, deck, future, game seed or actor feedback.
                                    stock_probe.act(meta[ids,2].tolist(),batch,outputs)
                                mandate.update(meta[ids],outputs["option"])
                            elif use_plan_wire and getattr(net.cfg,"plan_conditioned",False):
                                from .plan_input import PublicPlan
                                cues=torch.from_numpy(plans[ids]).to(device)
                                public=PublicPlan(cues,cues[...,:5].any(-1),torch.full(cues.shape[:2],-1,dtype=torch.long,device=device))
                                outputs=net.forward(rule_graph,batch,use_rule_cache=True,public_plan=public)
                            else:outputs = net.forward(rule_graph, batch, use_rule_cache=True)
                            scores = outputs["logits"]
                            if paired_correction:
                                anchor_logits=outputs["anchor_logits"].float().cpu().numpy()
                                if not np.isfinite(anchor_logits[leg_valid[ids]]).all():
                                    raise ValueError("non-finite fixed-actor score")
                                original_picks[ids]=np.where(leg_valid[ids],anchor_logits,-np.inf).argmax(-1)
                        if meter:meter.collect(ids,outputs)
                        scores = scores.float().cpu().numpy()
                        if not np.isfinite(scores[leg_valid[ids]]).all():
                            raise ValueError("non-finite legal action score")
                        selected=np.where(leg_valid[ids], scores, -np.inf).argmax(axis=-1)
                        if comparison:
                            original_picks[ids]=selected
                        else:
                            logits_np[ids] = scores
                            picks[ids] = selected
                if menu_choice:
                    meta,second,runner=asset.nominate(meta,picks,logits_np,ent_arr,leg_arr,subj_arr,targ_arr,mptr_arr,midx_arr,g_arr,ent_r,prule_arr,rule_count)
                    if quote_menu:
                        outcomes.observe(meta,g_arr,ent_arr,ent_r,leg_arr,subj_arr,mptr_arr,midx_arr,picks,second,runner)
                elif asset_choice:
                    meta,second=asset.nominate(meta,picks,logits_np,ent_arr,leg_arr,subj_arr,targ_arr,mptr_arr,midx_arr)
                if delay_order or resource_block:
                    meta,second=_delay_nominate(meta,picks,logits_np,resource_block)
                if meter:meter.nominate(logits_np,leg_arr,picks)
                if runtime_book is not None:
                    for bi in np.flatnonzero((meta[:,0]>=0)&(meta[:,3]==7)&(meta[:,4]==meta[:,13])&(meta[:,8]>1)):
                        pid=int(meta[bi,2]);t,e,k,a=map(int,meta[bi,5:9])
                        raw=int(picks[bi]);proof=int(meta[bi,10])
                        if (not 0<=raw<a or proof>=a or proof< -1 or seed_domain!=0 or meta[bi,9]):
                            raise ValueError("noncausal real-action tape")
                        u,v=map(int,(mptr_arr[bi*a_max],mptr_arr[bi*a_max+a]))
                        ptr=(mptr_arr[bi*a_max:bi*a_max+a+1]-u).astype(np.int32)
                        arrays=(g_arr[bi],ent_arr[bi,:e],ent_r[bi,:e],ev_arr[bi,:k],ev_sr_arr[bi,:k],ev_tr_arr[bi,:k],
                            leg_arr[bi,:a],subj_arr[bi,:a],targ_arr[bi,:a],arule_arr[bi,:a],prule_arr[bi,:a],
                            ptr,midx_arr[u:v],logits_np[bi,:a])
                        role,proposal=(-7,proof)if proof>=0 else(7,raw)
                        if runtime_symmetric:
                            runtime_book.observe_seat(pid,int(meta[bi,4]),t,raw,role,proposal,arrays,plans[bi])
                        else:runtime_book.observe(pid,t,raw,role,proposal,arrays)
                if runtime_full_routes:
                    take=(tail[:,0]>=0)&(meta[:,4]==tail[:,3])&(meta[:,8]>1)&(meta[:,14]==5)
                    for bi in np.flatnonzero(take):
                        t,e,k,a=map(int,meta[bi,5:9])
                        u,v=map(int,(mptr_arr[bi*a_max],mptr_arr[bi*a_max+a]))
                        ptr=(mptr_arr[bi*a_max:bi*a_max+a+1]-u).astype(np.int32)
                        runtime_book.observe_route(tuple(map(int,tail[bi])),t,int(picks[bi]),(
                            g_arr[bi],ent_arr[bi,:e],ent_r[bi,:e],ev_arr[bi,:k],ev_sr_arr[bi,:k],ev_tr_arr[bi,:k],
                            leg_arr[bi,:a],subj_arr[bi,:a],targ_arr[bi,:a],arule_arr[bi,:a],prule_arr[bi,:a],
                            ptr,midx_arr[u:v],logits_np[bi,:a]),plans[bi])
                if two_policy:
                    original_picks[~check]=picks[~check]
                    for i in np.flatnonzero(original_picks!=picks):
                        pid=int(meta[i,2])
                        if pid in separated:raise ValueError("repeated first divergence")
                        separated.add(pid)
                if paired_correction:
                    outside=(meta[:,3]!=5)|(meta[:,4]!=meta[:,13])
                    picks[outside]=original_picks[outside]
                if collect_entropy:
                    _accumulate_cell_entropy(meta, logits_np, parent_neff_sum, parent_neff_cnt)
                if shared_exits:
                    # k=0 follows the common trajectory through the first change
                    # (including its own menu), then ONLY the first free child.
                    keep=[]
                    for i in np.flatnonzero((meta[:,4]==meta[:,13]) & (meta[:,8]>1)):
                        pid,role,guide=map(int,meta[i,[2,3,10]])
                        if role==2 or (role==0 and pid not in departed):
                            keep.append(i)
                            if role==0 and guide>=0 and guide!=picks[i]:
                                departed.add(pid)
                    if keep:
                        _accumulate_cell_entropy(meta[keep],logits_np[keep],parent_neff_sum,parent_neff_cnt)
                # Record training samples (strictly student decisions & handoffs!)
                for bi in sample_rows:
                    lid = int(meta[bi, 0])
                    pid = int(meta[bi, 2])
                    role = int(meta[bi, 3])
                    seat = int(meta[bi, 4])
                    turn = int(meta[bi, 5])
                    ei, ti, ai = int(meta[bi, 6]), int(meta[bi, 7]), int(meta[bi, 8])
                    is_hoff = int(meta[bi, 9]) == 1
                    guide_a = int(meta[bi, 10])
                    guide_backup = int(meta[bi, 11])
                    handoff_k = int(meta[bi, 12])
                    owner_seat = int(meta[bi, 13])
                    source_kind = int(meta[bi, 14])
                    b_pick = int(picks[bi])
                    if b_pick < 0 or b_pick >= ai:
                        b_pick = 0
                        picks[bi] = 0

                    key = (lid, seat)
                    if book:
                        # A proposal slot is not necessarily a fork. Both acceptance
                        # and abstention keep the existing trajectory alive.
                        is_hoff = is_hoff and guide_a>=0 and guide_a!=b_pick
                    last_summary_by_lane_seat[key] = summ_arr[bi].copy()

                    # Section 5.1 valid student value/event steps:
                    # - natural mode (role == 5)
                    # - handoff mode: pre-handoff natural slice (role == 0 and source_kind == 0),
                    #   Arm B student rollout (role == 2), and Arm A FREE student steps after forced `a` (role == 1, mode == "handoff")
                    is_free_student_rollout = (
                        role == 5
                        or (mode == "handoff" and (role in (1, 2) or (role == 0 and source_kind == 0)))
                    )
                    nat_bucket_len = (prefix_rows_used.get(pid, 0)
                                      + len(natural_samples_by_lane.get(lid, [])))
                    should_store_natural = (
                        record_natural_steps
                        and not is_hoff
                        and is_free_student_rollout
                        and seat == owner_seat
                        and ai > 1
                        and nat_bucket_len < max_natural_samples_per_game
                    )

                    if seat != owner_seat:
                        continue
                    if book:
                        # Never use the assisted spine as student value data.
                        # Both the early autonomous prefix and every free suffix
                        # share a bounded, outcome-independent reservoir.
                        # Twin arms label one existing choice; not extra free WDL examples.
                        free = (1<=role<=ladder.MAX_CUTS+1 or
                                (role==0 and source_kind==0 and not book.roots.get(pid)))
                        slot = (book.free.reserve(pid) if record_natural_steps and free and ai>1
                                and not is_hoff else None)
                        should_store_natural = slot is not None

                    # Standalone terminal studies retain only genuine choice
                    # divergences. Each includes its complete visible history.
                    if (terminal_only or menu_choice) and not is_hoff:continue
                    p0 = int(mptr_arr[bi * a_max])
                    p1 = int(mptr_arr[bi * a_max + ai])
                    local_ptr = (mptr_arr[bi * a_max : bi * a_max + ai + 1] - p0).astype(np.int32)
                    local_midx = midx_arr[p0:p1]
                    a_act = b_pick
                    if is_hoff:
                        a_act = guide_a if (0 <= guide_a < ai) else b_pick
                        if a_act == b_pick and 0 <= guide_backup < ai:
                            a_act = guide_backup
                    nomination = time.time_ns() if is_hoff else 0
                    visible_row = audit.observe(pid,role,lid,int(meta[bi,1]),turn,handoff_k,
                        is_hoff,b_pick,guide_a,a_act,(
                            g_arr[bi],ent_arr[bi,:ei],ent_r[bi,:ei],ev_arr[bi,:ti],ev_sr_arr[bi,:ti],ev_tr_arr[bi,:ti],
                            leg_arr[bi,:ai],subj_arr[bi,:ai],targ_arr[bi,:ai],arule_arr[bi,:ai],prule_arr[bi,:ai],
                            local_ptr,local_midx))
                    if is_hoff or should_store_natural:
                        samp = HandoffSample(
                            parent_id=pid,
                            visible_row=visible_row, nominated_ns=nomination, training_eligible=seed_domain==0,
                            version=version_tag,
                            k=handoff_k if is_hoff else turn,
                            arm_role=role,
                            seat=seat,
                            turn=turn,
                            global_vec=g_arr[bi].copy(),
                            entity=ent_arr[bi, :ei].copy(),
                            entity_rule=ent_r[bi, :ei].copy(),
                            event=prefixes[bi][0],
                            event_subject_rule=prefixes[bi][1],
                            event_target_rule=prefixes[bi][2],
                            legal=leg_arr[bi, :ai].copy(),
                            subject=subj_arr[bi, :ai].copy(),
                            target=targ_arr[bi, :ai].copy(),
                            action_rule=arule_arr[bi, :ai].copy(),
                            product_rule=prule_arr[bi, :ai].copy(),
                            material_ptr=local_ptr,
                            material_idx=local_midx.copy(),
                            old_logits=logits_np[bi, :ai].copy(),
                            a=a_act,
                            b=b_pick,
                            is_handoff=is_hoff,
                            is_natural_student=should_store_natural,

                        )
                        if book:
                            if is_hoff:
                                book.add(samp,summ_arr[bi])
                                # The actual spine may contain subsequent interventions.
                                # Only the matched child supplies this root's event target.
                                last_sample_by_lane_seat.pop(key,None)
                            else:
                                book.free.put(pid,slot,samp)
                                last_sample_by_lane_seat[key]=samp
                            continue
                        if is_hoff:
                            handoff_by_parent[pid] = samp
                        elif role == 0 and source_kind == 0:
                            prefork_natural_by_parent.setdefault(pid, []).append(samp)
                            prefix_rows_used[pid] = prefix_rows_used.get(pid, 0) + 1
                        else:
                            natural_samples_by_lane.setdefault(lid, []).append(samp)
                        last_sample_by_lane_seat[key] = samp

                proc.stdin.write(picks.tobytes())
                if maturity:
                    # The engine controls its timing probe, not the policy.
                    # Stable tie break must agree with the owner's ordinary argmax.
                    for j in np.flatnonzero(meta[:,11]==-6):
                        if (bundle_sink is None and meta[j,3]!=5 and not (meta[j,3]==4 and exchange_sink is not None)) or meta[j,4]!=meta[j,13] or meta[j,8]<1:
                            raise ValueError("invalid ranking request")
                        order=np.argsort(-logits_np[j,:int(meta[j,8])],kind="stable").astype("<i4")
                        if int(order[0])!=picks[j]:raise ValueError("rank mismatch")
                        proc.stdin.write(order.tobytes())
                        if renew_timing or bundle_sink is not None:
                            proc.stdin.write(logits_np[j,:len(order)].astype("<f4").tobytes())
                if delay_order or resource_block or asset_choice:proc.stdin.write(second.tobytes())
                if menu_choice:proc.stdin.write(runner.tobytes())
                if meter:meter.submit(proc.stdin)
                if paired_correction or two_policy:
                    proc.stdin.write(original_picks.tobytes())
                proc.stdin.flush()
                if measure_choices is not None:
                    for j in range(B):
                        sz=int.from_bytes(_read_exact(proc.stdout,4),"little",signed=True)
                        if sz==0:continue
                        e,t,n=map(int,meta[j,6:9])
                        if (n<2 or n>32 or sz!=60*n or meta[j,4]!=0 or meta[j,13]!=0 or meta[j,3]!=5 or meta[j,9]):
                            raise ValueError("unbound comparison")
                        table=np.frombuffer(_read_exact(proc.stdout,sz*4),dtype="<f4").reshape(n,2,30)
                        lo,hi=map(int,(mptr_arr[j*a_max],mptr_arr[j*a_max+n]))
                        measure_choices.add(int(meta[j,2]),int(meta[j,5]),int(picks[j]),table,
                            (g_arr[j],ent_arr[j,:e],ent_r[j,:e],ev_arr[j,:t],ev_sr_arr[j,:t],ev_tr_arr[j,:t],
                             leg_arr[j,:n],subj_arr[j,:n],targ_arr[j,:n],arule_arr[j,:n],prule_arr[j,:n],
                             mptr_arr[j*a_max:j*a_max+n+1]-lo,midx_arr[lo:hi],logits_np[j,:n]))
                if route_sink is not None or axis_sink is not None or playbook_sink is not None:
                    receiver=playbook_sink if playbook_sink is not None else axis_sink if axis_sink is not None else route_sink
                    packet=np.frombuffer(_read_exact(proc.stdout,8*B),dtype="<i4").reshape(B,2)
                    for j in np.flatnonzero(packet.any(axis=1)):
                        expected=5 if route_sink is not None else abs(int(packet[j,0]))
                        if (meta[j,4]!=0 or meta[j,13]!=0 or meta[j,3]!=expected or meta[j,9] or meta[j,8]<2):
                            raise ValueError("unowned route")
                        e,t,n=map(int,meta[j,6:9]);offset=j*a_max
                        lo,hi=map(int,(mptr_arr[offset],mptr_arr[offset+n]))
                        receiver.observe(int(meta[j,2]),int(meta[j,5]),int(picks[j]),int(packet[j,0]),int(packet[j,1])-1,
                            (g_arr[j],ent_arr[j,:e],ent_r[j,:e],ev_arr[j,:t],ev_sr_arr[j,:t],ev_tr_arr[j,:t],
                             leg_arr[j,:n],subj_arr[j,:n],targ_arr[j,:n],arule_arr[j,:n],prule_arr[j,:n],
                             mptr_arr[offset:offset+n+1]-lo,midx_arr[lo:hi],logits_np[j,:n]))
                if bundle_sink is not None:
                    packet=np.frombuffer(_read_exact(proc.stdout,16*B),dtype="<i4").reshape(B,4)
                    for j in np.flatnonzero(packet.any(axis=1)):
                        helper=supply_pair and packet[j,1]==-1
                        if (meta[j,4]!=meta[j,13] or
                            (helper and (meta[j,3] not in (4,6,2,3) or packet[j,0]!=meta[j,10]+1 or meta[j,11]!=-1)) or
                            (not helper and meta[j,11]!=-6)):
                            raise ValueError("foreign resource bundle")
                        e,t,n=map(int,meta[j,6:9]);offset=j*a_max
                        lo,hi=map(int,(mptr_arr[offset],mptr_arr[offset+n]))
                        bundle_sink.observe(tuple(map(int,meta[j,[2,3,4,5]])),list(map(int,packet[j]-1)),int(picks[j]),
                            (g_arr[j],ent_arr[j,:e],ent_r[j,:e],ev_arr[j,:t],ev_sr_arr[j,:t],ev_tr_arr[j,:t],
                             leg_arr[j,:n],subj_arr[j,:n],targ_arr[j,:n],arule_arr[j,:n],prule_arr[j,:n],
                             mptr_arr[offset:offset+n+1]-lo,midx_arr[lo:hi],logits_np[j,:n]))
                if exchange_sink is not None:
                    # The engine confirms changes AFTER the actors voted and before
                    # either terminal is known. Persist only the owner's linked rows.
                    bound=np.frombuffer(_read_exact(proc.stdout,8*B),dtype="<i4").reshape(B,2)
                    for j in np.flatnonzero(bound.any(axis=1)):
                        assist=preparation_cross and int(bound[j,1])==3
                        if (meta[j,4]!=meta[j,13] or
                            (assist and (meta[j,3] not in (2,3,4,5,6,7,8,9) or meta[j,10]+1!=bound[j,0])) or
                            (not assist and (meta[j,11]!=(-8 if plan_cross else -6) or meta[j,3] not in (4,5)
                              or plan_cross and meta[j,10]+1!=bound[j,0]))):
                            raise ValueError("foreign commitment")
                        e,t,n=map(int,meta[j,6:9]);offset=j*a_max
                        lo,hi=map(int,(mptr_arr[offset],mptr_arr[offset+n]))
                        exchange_sink.observe(tuple(map(int,meta[j,[2,3,4,5]])),int(bound[j,0])-1,
                            int(picks[j]),int(bound[j,1]),(g_arr[j],ent_arr[j,:e],ent_r[j,:e],ev_arr[j,:t],
                             ev_sr_arr[j,:t],ev_tr_arr[j,:t],leg_arr[j,:n],subj_arr[j,:n],targ_arr[j,:n],
                             arule_arr[j,:n],prule_arr[j,:n],mptr_arr[offset:offset+n+1]-lo,midx_arr[lo:hi],logits_np[j,:n]))
                if send_group_a:
                    ga_idx = np.frombuffer(_read_exact(proc.stdout, B*6*4), dtype="<i4").reshape(B,6)
                    ga_q = np.frombuffer(_read_exact(proc.stdout, B*6*4), dtype="<f4").reshape(B,6)
                    for bi in np.flatnonzero(meta[:, 9]):
                        parent=handoff_by_parent[int(meta[bi,2])]
                        parent.group_a_compared=ga_idx[bi].copy()
                        parent.group_a_q=ga_q[bi].copy()
                        compared=ga_idx[bi,ga_idx[bi]>=0]
                        if len(compared) and (parent.b not in compared or len(set(compared))!=len(compared)
                            or compared.max()>=len(parent.legal) or not np.isfinite(ga_q[bi]).all()):
                            raise ValueError("bad teacher comparison for the committed student")

        proc.stdin.close()
        ret = proc.wait(timeout=30)
        if ret != 0:
            tail = ""
            try:
                tail = stderr_path.read_text(encoding="utf-8", errors="replace")[-1500:]
            except Exception:
                pass
            raise RuntimeError(f"V9WAVE03 child exited with code {ret}; stderr tail:\n{tail}")

        cost = json.loads((out_path / "wave_accounting.json").read_text(encoding="utf-8-sig"))
        prefix = int(cost["complete_prefix"])
        if (not 0 <= prefix <= count or int(cost["network_rows"]) != total_decisions
                or cost["mode"]!=mode or cost["split"]!=split
                or len(bytes.fromhex(cost["openings_sha256"]))!=32):
            raise RuntimeError("inconsistent wave accounting")
        all_samples = [s for s in list(handoff_by_parent.values()) + completed_natural_samples
                       if s.parent_id < prefix]
        finished_records = [f for f in finished_records if f["parent_id"] < prefix]
        # Preserve the original conservative charged ceiling (including forced rows).
        if (reprice or quote_menu) and (cost["virtual_queries"]!=virtual_n or cost["market_count"]<0
                or prefix!=count or finished_records and any(v["arm_role"]>=16 for v in finished_records)):
            raise ValueError("improper virtual branch accounting")
        if quote_menu:outcomes.finish(out_path,cost,asset.events)
        if meter:meter.finish(cost)
        if asset_choice:
            if prefix!=count:raise ValueError("partial asset schedule")
            cost["asset_rows"]=asset.close(cost)
            (out_path/"asset_rows.json").write_text(json.dumps(cost["asset_rows"],separators=(",",":")),encoding="utf-8")
        cost["actual_policy_rows"]=inferred_rows
        cost["forced_rows_skipped"]=total_decisions-inferred_rows
        # Authenticate the parent/arm accounting before adding any deterministic aliases.
        emitted = [0] * prefix
        for f in finished_records:
            pid, role = f["parent_id"], f["arm_role"]
            if pid < 0 or not 0 <= role <= (15 if conditional_redraw else ladder.MAX_CUTS+1 if book or shared_exits else 9) or emitted[pid] & (1 << role):
                raise RuntimeError("invalid or duplicate terminal arm")
            emitted[pid] |= 1 << role
        if not all(emitted) or emitted != cost.get("emitted_roles", emitted):
            raise RuntimeError("incomplete terminal IPC frame")
        if runtime_look and (prefix!=count or any(m!=(128 if runtime_book is not None else 160 if runtime_compare else 224)for m in emitted)or all_samples):
            raise ValueError("incomplete or label-contaminated live study")
        if paired_correction or bare_pair:
            cc=cost["correction_counts"]
            if (len(cc)!=prefix or any(v<0 or mask!=(32|((192 if intent_probe else 64) if v else 0))
                                       for v,mask in zip(cc,emitted))):
                raise ValueError("missing or spurious control arm")
        if bare_pair:
            if any(v!=int(pid in separated) for pid,v in enumerate(cc)):
                raise ValueError("bad bare-policy fork")
            cost["comparison_rows"]=common_queries
            cost["total_net_rows"]=inferred_rows+common_queries
        if mandate is not None:
            cost["option_policy"]=mandate.summary()
            with (out_path/"option_policy.json").open("x")as stream:json.dump(cost["option_policy"],stream)
        if first_suffix:
            changed=cost["correction_counts"]
            expected_parents={pid for pid in separated if pid<prefix}
            if (len(changed)!=prefix or len(cost["first_old_kind"])!=prefix
                    or len(cost["first_new_kind"])!=prefix or
                    any(v!=int(pid in expected_parents) or mask!=(480 if v else 32)
                        for pid,(v,mask) in enumerate(zip(changed,emitted)))):
                raise ValueError("missing, repeated or spurious factorial arm")
            cost["comparison_rows"]=common_queries
            cost["total_net_rows"]=inferred_rows+common_queries
        if book:
            # 12/13 are reserved controls ONLY when C# enforces a one-cut menu study.
            # Audit the exact physical arms before projecting the original ladder pair.
            paired=asset.project(cost,finished_records) if menu_choice else finished_records
            all_samples=book.close(cost,paired,redraw=conditional_redraw)
            (out_path/"ladder_summary.json").write_text(json.dumps(cost["ladder_summary"],indent=2),encoding="utf-8")
        locked = audit.finish(handoff_by_parent, finished_records, prefix, fingerprints, version_tag,
                              ladder=bool(book) or shared_exits,redraw=conditional_redraw)
        if locked:
            (out_path / "locked_summary.json").write_text(json.dumps(locked, indent=2), encoding="utf-8")

        res = WaveRunResult(
            mode=mode,
            rules_digest=rules_digest,
            rule_count=rule_count,
            samples=all_samples,
            finished=finished_records,
            elapsed_sec=time.time() - t0,
            total_waves=total_waves,
            total_decisions=total_decisions,
            out_dir=out_path,
            locked=locked, cost=cost,
            parent_entropy={pid: parent_neff_sum[pid] / cnt for pid, cnt in parent_neff_cnt.items() if cnt > 0},
        )
        return res, rule_graph
    except Exception as exc:
        err_f.flush()
        tail = ""
        try:
            tail = stderr_path.read_text(encoding="utf-8", errors="replace")[-1500:]
        except Exception:
            pass
        raise RuntimeError(f"V9WAVE03 failed ({exc}); stderr tail:\n{tail}") from exc
    finally:
        for stream in (proc.stdin, proc.stdout):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
        if proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except Exception:
                pass
        audit.close()
        err_f.close()


def save_three_part_records(out_dir: Path, samples: List[HandoffSample], finished: List[Dict[str, Any]],
                            wave_dir: Optional[Path] = None, *, resumable_replay: bool = False) -> Dict[str, str]:
    """Section 8 strict 3-file separation: visible, de-identified meta, and isolated eval receipt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    wave = wave_dir if wave_dir is not None else out_dir.parent / "wave"
    # 1. Visible observation + action summary (NO hidden info, NO teacher plan IDs)
    vis_path = out_dir / "visible_summary.json"
    vis_payload = {
        "sample_count": len(samples),
        "handoff_count": sum(1 for s in samples if s.is_handoff),
        "natural_count": sum(1 for s in samples if s.is_natural_student),
        "with_event_delta": sum(1 for s in samples if s.event_target is not None),
    }
    vis_path.write_text(json.dumps(vis_payload, indent=2), encoding="utf-8")

    # 2. De-identified parent group keys, k, a, b, za, zb & masks
    meta_path = out_dir / "handoff_meta.npz"
    if samples:
        extra = {}
        if resumable_replay:
            # Only the missing policy/label fields. Observations already live in visible.v9.gz.
            if not all(s.training_eligible and s.visible_row >= 0 and s.prev_memory is None for s in samples):
                raise ValueError("only complete, stateless training samples can be replayed")
            extra = dict(
                seat=np.array([s.seat for s in samples], dtype=np.int8),
                turn=np.array([s.turn for s in samples], dtype=np.int32),
                natural=np.array([s.is_natural_student for s in samples], dtype=bool),
                q_present=np.array([s.group_a_q is not None for s in samples], dtype=bool),
                logit_ptr=np.cumsum([0] + [len(s.old_logits) for s in samples], dtype=np.int64),
                old_logits=np.concatenate([s.old_logits for s in samples]).astype(np.float32, copy=False),
                delta=np.stack([s.event_target if s.event_target is not None else
                                np.zeros(V9FeatureSpec().event_target_dim, dtype=np.float32) for s in samples]))
        if any(np.isfinite(s.redraw_a) or np.isfinite(s.redraw_b) for s in samples):
            extra.update(redraw_a=np.array([s.redraw_a for s in samples],dtype=np.float32),
                         redraw_b=np.array([s.redraw_b for s in samples],dtype=np.float32),
                         effective_difference=np.array([ladder.condition(s) for s in samples],dtype=np.float32))
        np.savez_compressed(
            meta_path, **extra,
            parent=np.array([s.parent_id for s in samples], dtype=np.int64),
            training_eligible=np.array([s.training_eligible for s in samples], dtype=bool),
            version=np.array([s.version for s in samples], dtype=np.int64),
            k=np.array([s.k for s in samples], dtype=np.int64),
            a=np.array([s.a for s in samples], dtype=np.int64),
            b=np.array([s.b for s in samples], dtype=np.int64),
            za=np.array([s.za for s in samples], dtype=np.float32),
            zb=np.array([s.zb for s in samples], dtype=np.float32),
            is_handoff=np.array([s.is_handoff for s in samples], dtype=bool),
            visible_row=np.array([s.visible_row for s in samples],dtype=np.int64),
            nominated_ns=np.array([s.nominated_ns for s in samples],dtype=np.int64),
            role=np.array([s.arm_role for s in samples],dtype=np.int32),
            baseline_role=np.array([s.baseline_role if s.is_handoff else -1 for s in samples],dtype=np.int8),
            proposal_role=np.array([s.proposal_role if s.is_handoff else -1 for s in samples],dtype=np.int8),
            pair_mask=np.array([s.is_handoff and s.a != s.b and np.isfinite(s.za)
                                and np.isfinite(s.zb) for s in samples],dtype=bool),
            group_a_compared=np.array([s.group_a_compared if s.group_a_compared is not None
                else np.full(6,-1,dtype=np.int32) for s in samples],dtype=np.int32),
            group_a_q=np.array([s.group_a_q if s.group_a_q is not None
                else np.zeros(6,dtype=np.float32) for s in samples],dtype=np.float32),
            event_mask=np.array([s.event_target is not None for s in samples],dtype=bool),
            student_value_mask=np.array([np.isfinite(s.zb) and s.group_a_q is None for s in samples],dtype=bool),
            teacher_value_mask=np.array([np.isfinite(s.za) and s.group_a_q is not None for s in samples],dtype=bool),
        )
    else:
        np.savez_compressed(meta_path, parent=np.zeros(0, dtype=np.int64))

    return {
        "visible": str(wave / "visible.v9.gz"),
        "summary": str(vis_path),
        "meta": str(meta_path),
        "links": str(wave / "links.jsonl.gz"),
        "models": str(wave / "models.json"),
        "isolated_eval": str(wave / "isolated_eval_stats.json"),
    }
