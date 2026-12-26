"""Reshadow V8 — Strict Sample Schema, Hidden-Metadata Isolation & Tensor Featurization.

Strictly isolated from legacy `tools/reshadow_omega`.
Enforces Section 6 & 7 invariants:
  - Model-visible samples (`samples.jsonl`) NEVER contain hidden-world or
    verification metadata keys (`hidden_opponent_hand_ids`, `hidden_deck_order_hash`,
    `world_seed`, `verification_notes`, `verification_trace`).
  - Strictly preserves `evidence_kind` (`natural_paired` | `full_trajectory` |
    `conditional_practice`) and `status` (`verified` | `failed` | `unknown`).
  - Zero card-name or deck-archetype features; CardId is never used as a
    memorized lookup table (all semantics come from compiled AST operator features).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import torch

FORBIDDEN_HIDDEN_KEYS = frozenset(
    {
        "hidden_opponent_hand_ids",
        "hidden_deck_order_hash",
        "world_seed",
        "verification_notes",
        "verification_trace",
        "opponent_hidden_hand",
        "deck_order",
    }
)

WIN_MODES = (
    "enemy_leader_zero",
    "combat_lethal",
    "direct_ability_lethal",
    "combo_burst_lethal",
    "deck_out_opponent",
    "victory_card_draw",
    "effect_win_match",
    "survival_defense",
    "resource_setup",
)
WIN_MODE_TO_IDX = {m: i for i, m in enumerate(WIN_MODES)}

ACTION_KINDS = (
    "playcard",
    "engageamulet",
    "fusecards",
    "evolve",
    "superevolve",
    "useextrapp",
    "attack",
    "endturn",
)
ACTION_KIND_TO_IDX = {k: i for i, k in enumerate(ACTION_KINDS)}

ZONES = ("hand", "board", "crest", "ex", "hand_revealed", "none")
ZONE_TO_IDX = {z: i for i, z in enumerate(ZONES)}

NODE_KINDS = ("root", "action_step", "observation_branch", "loop_unroll", "abort_fallback", "terminal_goal")
NODE_KIND_TO_IDX = {k: i for i, k in enumerate(NODE_KINDS)}

EFFECT_CHANNELS = (
    "enemy_leader_damage",
    "own_leader_heal",
    "board_damage_or_destroy",
    "board_presence_attack",
    "storm_or_rush_attack",
    "draw_cards",
    "force_opponent_draw",
    "spawn_token_or_copy",
    "return_to_hand",
    "cost_reduction",
    "stat_buff",
    "counter_gain",
    "counter_spend",
    "fuse_transform",
    "evolve_or_super_evolve",
    "extra_turn",
    "victory_card_mark",
    "direct_win_match",
    "deck_replace",
    "damage_shield_or_ward",
    "pp_ramp_or_recover",
)
CHANNEL_TO_IDX = {c: i for i, c in enumerate(EFFECT_CHANNELS)}

RULE_OP_FEAT_DIM = 32
ENTITY_FEAT_DIM = 20 + RULE_OP_FEAT_DIM
GLOBAL_STATE_DIM = 16
PLAN_NODE_FEAT_DIM = 40
PLAN_EDGE_FEAT_DIM = 16
LEGAL_ACTION_FEAT_DIM = 16 + 3 * ENTITY_FEAT_DIM

GUARD_OPS = [
    "always",
    "counter_ge",
    "counter_le",
    "zone_count_ge",
    "zone_count_le",
    "entity_in_zone",
    "entity_cost_le",
    "leader_life_le",
    "leader_life_ge",
    "turn_ge",
    "observed_event_count_ge",
    "not_blocked_by_ward",
]
GUARD_OP_TO_IDX = {k: i for i, k in enumerate(GUARD_OPS)}

ORDER_KINDS = [
    "must_precede",
    "same_turn",
    "cross_turn_preserve",
    "commutable",
]
ORDER_KIND_TO_IDX = {k: i for i, k in enumerate(ORDER_KINDS)}

BINDING_SLOTS = ["subject", "target", "material", "other"]
BINDING_SLOT_TO_IDX = {k: i for i, k in enumerate(BINDING_SLOTS)}


def assert_no_hidden_leakage(obj: Any, path: str = "root") -> None:
    """Recursively verifies that no forbidden hidden-world keys exist in a sample."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_HIDDEN_KEYS:
                raise ValueError(f"V8 information-set violation: forbidden key '{k}' found at {path}.{k}")
            assert_no_hidden_leakage(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            assert_no_hidden_leakage(item, f"{path}[{i}]")


def _norm(val: float, scale: float) -> float:
    return max(-2.0, min(2.0, float(val) / max(1e-6, scale)))


def _hash_bucket(text: str, num_buckets: int = 1024) -> int:
    if not text:
        return 0
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "little") % num_buckets


@dataclass
class V8RuleBank:
    """Compiled rule index loaded from `rule_index.json`."""

    rules_hash: str
    op_ids: List[str]
    op_id_to_idx: Dict[str, int]
    op_features: torch.Tensor  # [N_ops, RULE_OP_FEAT_DIM]
    edge_bias: torch.Tensor  # [N_ops, N_ops] relational read/write adjacency

    @classmethod
    def from_json(cls, path: str | Path) -> "V8RuleBank":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "V8RuleBank":
        ops = raw.get("operators", []) or []
        rules_hash = str(raw.get("rules_hash", "unknown"))
        op_ids: List[str] = []
        op_id_to_idx: Dict[str, int] = {}
        feats: List[List[float]] = []

        write_keys_per_op: List[set[str]] = []
        read_keys_per_op: List[set[str]] = []

        for op in ops:
            op_id = str(op.get("op_id", f"op_{len(op_ids)}"))
            op_id_to_idx[op_id] = len(op_ids)
            op_ids.append(op_id)

            vec = [0.0] * RULE_OP_FEAT_DIM
            vec[0] = 1.0 if op.get("is_core_action") else 0.0
            vec[1] = _norm(op.get("base_cost", 0), 10.0)
            vec[2] = _norm(op.get("base_attack", 0), 10.0)
            vec[3] = _norm(op.get("base_life", 0), 10.0)
            vec[4] = _norm(op.get("static_numeric_magnitude", 0), 10.0)
            vec[5] = 1.0 if op.get("is_loopable") else 0.0
            vec[6] = 1.0 if op.get("has_scaling_expr") else 0.0
            vec[7] = 1.0 if op.get("is_indirect_reachable") else 0.0
            vec[8] = _norm(op.get("max_triggers_per_turn", 0), 3.0)
            act_k = str(op.get("action_kind", "")).lower().replace("_", "")
            vec[9] = _norm(ACTION_KIND_TO_IDX.get(act_k, 0), len(ACTION_KINDS))
            vec[10] = _norm(len(op.get("reads", []) or []), 8.0)

            for ch in op.get("write_channels", []) or []:
                idx = CHANNEL_TO_IDX.get(str(ch).lower())
                if idx is not None and 11 + idx < RULE_OP_FEAT_DIM:
                    vec[11 + idx] = 1.0

            feats.append(vec)
            w_set = {f"{w.get('kind')}:{w.get('key')}" for w in (op.get("writes", []) or [])}
            r_set = {f"{r.get('kind')}:{r.get('key')}" for r in (op.get("reads", []) or [])}
            r_set |= {f"{c.get('kind')}:{c.get('key')}" for c in (op.get("consumes", []) or [])}
            write_keys_per_op.append(w_set)
            read_keys_per_op.append(r_set)

        n = len(op_ids)
        if n == 0:
            return cls(
                rules_hash=rules_hash,
                op_ids=["core:noop"],
                op_id_to_idx={"core:noop": 0},
                op_features=torch.zeros(1, RULE_OP_FEAT_DIM),
                edge_bias=torch.zeros(1, 1),
            )

        edge_bias = torch.zeros(n, n, dtype=torch.float32)
        for i in range(n):
            wi = write_keys_per_op[i]
            if not wi:
                continue
            for j in range(n):
                if wi & read_keys_per_op[j]:
                    edge_bias[i, j] = 1.0

        return cls(
            rules_hash=rules_hash,
            op_ids=op_ids,
            op_id_to_idx=op_id_to_idx,
            op_features=torch.tensor(feats, dtype=torch.float32),
            edge_bias=edge_bias,
        )


@dataclass
class V8Sample:
    """Validated model-visible sample record (Section 7 contract)."""

    sample_id: str
    root_id: str
    parent_game: str
    rules_hash: str
    evidence_kind: str  # "natural_paired" | "full_trajectory" | "conditional_practice"
    comparison_kind: str  # "whole_plan" | "first_divergence"
    status: str  # "verified" | "failed" | "unknown"
    actor_state: Dict[str, Any]
    plan_graph: Dict[str, Any]
    competing_plan_graph: Optional[Dict[str, Any]]
    cursor: Dict[str, Any]
    legal_set: List[Dict[str, Any]]
    equiv_action_indices: List[int]
    chosen: int
    observation_history: List[str] = field(default_factory=list)
    outcome: Optional[float] = None
    delta: Optional[float] = None
    build_targets: Dict[str, Any] = field(default_factory=dict)
    parent_rules_hash: str = ""
    rule_namespace: str = "kernel_v3"
    student_model_id: str = "v8_neutral_0"
    student_ckpt_sha256: str = ""
    opponent_version: str = "v8_neutral_0"
    opponent_ckpt_sha256: str = ""
    control_mode: str = "neutral"
    first_step_legal: bool = True
    plan_prefix_completed: bool = False
    full_plan_completed: bool = False
    used_fallback: bool = False
    fallback_reason: str = ""
    outcome_comparable: bool = True
    exec_label_valid: bool = True
    split: str = "train"
    prefix_states: List[Dict[str, Any]] = field(default_factory=list)
    exec_trace: List[Dict[str, Any]] = field(default_factory=list)
    deck_pair_hash: str = ""
    contract_version: str = ""
    trial_scope: str = ""


    @classmethod
    def from_dict(cls, raw: Dict[str, Any]) -> "V8Sample":
        assert_no_hidden_leakage(raw)
        used_fb = bool(raw.get("used_fallback", False))
        equiv = [int(x) for x in (raw.get("equiv_action_indices") or [])]
        default_exec_valid = (not used_fb) and (len(equiv) > 0)
        if raw.get("contract_version") == "v8.1-before-action":
            if not all(raw.get(k) for k in ("parent_game", "root_id", "deck_pair_hash", "split", "sample_id")):
                raise ValueError("Incomplete ancestry for V8.1 sample")
            if raw.get("trial_scope") != "kernel_public_clan_prior_v1":
                raise ValueError("Unapproved latent-world sampler")
            if raw.get("exec_label_valid"):
                if (used_fb or not raw.get("full_plan_completed") or not raw.get("first_step_legal")
                        or raw.get("status") != "verified" or raw.get("chosen") not in equiv
                        or any(i < 0 or i >= len(raw.get("legal_set", [])) for i in equiv)):
                    raise ValueError("Unverified V8.1 execution or illegal target")
                if (raw.get("cursor") or {}).get("completed_steps") != 0:
                    raise ValueError("Root cursor must be saved before the first action")
                if raw.get("evidence_kind") == "natural_paired" and not abs(float(raw.get("delta") or 0)) > 1e-6:
                    raise ValueError("Tie or unknown cannot label execution")
                if raw.get("comparison_kind") == "whole_plan":
                    trace = raw.get("exec_trace") or []
                    if not trace or trace[0].get("chosen_legal_index") != raw["chosen"]:
                        raise ValueError("Missing or misaligned winning trace")

        return cls(
            sample_id=str(raw.get("sample_id", "")),
            root_id=str(raw.get("root_id", "")),
            parent_game=str(raw.get("parent_game", "")),
            rules_hash=str(raw.get("rules_hash", "")),
            evidence_kind=str(raw.get("evidence_kind", "natural_paired")),
            comparison_kind=str(raw.get("comparison_kind", "whole_plan")),
            status=str(raw.get("status", "unknown")),
            actor_state=raw.get("actor_state") or {},
            plan_graph=raw.get("plan_graph") or {},
            competing_plan_graph=raw.get("competing_plan_graph"),
            cursor=raw.get("cursor") or {},
            legal_set=raw.get("legal_set") or [],
            equiv_action_indices=equiv,
            chosen=int(raw.get("chosen", 0)),
            observation_history=[str(x) for x in (raw.get("observation_history") or [])],
            outcome=None if raw.get("outcome") is None else float(raw["outcome"]),
            delta=None if raw.get("delta") is None else float(raw["delta"]),
            build_targets=raw.get("build_targets") or {},
            parent_rules_hash=str(raw.get("parent_rules_hash", "")),
            rule_namespace=str(raw.get("rule_namespace", "kernel_v3")),
            student_model_id=str(raw.get("student_model_id", "v8_neutral_0")),
            student_ckpt_sha256=str(raw.get("student_ckpt_sha256", "")),
            opponent_version=str(raw.get("opponent_version", "v8_neutral_0")),
            opponent_ckpt_sha256=str(raw.get("opponent_ckpt_sha256", "")),
            control_mode=str(raw.get("control_mode", "neutral")),
            first_step_legal=bool(raw.get("first_step_legal", True)),
            plan_prefix_completed=bool(raw.get("plan_prefix_completed", False)),
            full_plan_completed=bool(raw.get("full_plan_completed", False)),
            used_fallback=used_fb,
            fallback_reason=str(raw.get("fallback_reason", "")),
            outcome_comparable=bool(raw.get("outcome_comparable", True)),
            exec_label_valid=bool(raw.get("exec_label_valid", default_exec_valid)),
            split=str(raw.get("split", "train")),
            prefix_states=raw.get("prefix_states") or [],
            exec_trace=raw.get("exec_trace") or [],
            deck_pair_hash=str(raw.get("deck_pair_hash", "")),
            contract_version=str(raw.get("contract_version", "")),
            trial_scope=str(raw.get("trial_scope", "")),
        )


def verify_rule_compatibility(
    rule_bank: V8RuleBank,
    samples: Optional[Sequence[V8Sample]] = None,
    ckpt_meta: Optional[Dict[str, Any]] = None,
    expected_namespace: str = "kernel_v3",
) -> None:
    """Verifies rule-bank, sample, and checkpoint compatibility; raises ValueError on mismatch."""
    if not rule_bank.rules_hash:
        raise ValueError("Rule bank is missing a valid rules_hash.")

    if ckpt_meta is not None:
        ckpt_ns = str(ckpt_meta.get("rule_namespace", expected_namespace))
        if ckpt_ns != expected_namespace:
            raise ValueError(f"Incompatible rule_namespace: ckpt={ckpt_ns!r} vs expected={expected_namespace!r}")
        ckpt_parent = str(ckpt_meta.get("parent_rules_hash") or ckpt_meta.get("rules_hash") or "")
        if ckpt_parent and ckpt_parent != rule_bank.rules_hash:
            raise ValueError(
                f"Incompatible checkpoint rules_hash: ckpt={ckpt_parent!r} vs rule_bank={rule_bank.rules_hash!r}"
            )

    if samples:
        for s in samples:
            if s.rule_namespace and s.rule_namespace != expected_namespace:
                raise ValueError(
                    f"Sample {s.sample_id} has incompatible rule_namespace={s.rule_namespace!r} (expected {expected_namespace!r})"
                )
            if s.parent_rules_hash and s.parent_rules_hash != rule_bank.rules_hash:
                raise ValueError(
                    f"Sample {s.sample_id} parent_rules_hash={s.parent_rules_hash!r} != rule_bank={rule_bank.rules_hash!r}"
                )
            if not s.parent_rules_hash and s.rules_hash and s.rules_hash != rule_bank.rules_hash:
                # Deck-subset rules_hash is allowed only when all non-empty plan operator IDs exist in rule_bank.
                missing = []
                for g in (s.plan_graph, s.competing_plan_graph):
                    if not g:
                        continue
                    for n in g.get("nodes", []) or []:
                        op_id = str(n.get("operator_id", ""))
                        if op_id and not op_id.startswith("legal:") and op_id not in rule_bank.op_id_to_idx:
                            missing.append(op_id)
                if missing:
                    raise ValueError(
                        f"Sample {s.sample_id} references unknown operator(s) {missing[:4]} "
                        f"for rule_bank={rule_bank.rules_hash!r} (sample rules_hash={s.rules_hash!r})"
                    )


def split_and_verify_no_leakage(
    samples: Sequence[V8Sample],
) -> Tuple[List[V8Sample], List[V8Sample], List[V8Sample]]:
    """Partitions samples strictly into (train, val, blind_test) and asserts zero root/parent_game overlap."""
    valid_splits = {"train", "val", "blind_test"}
    train_s: List[V8Sample] = []
    val_s: List[V8Sample] = []
    blind_s: List[V8Sample] = []

    roots_by_split: Dict[str, set] = {"train": set(), "val": set(), "blind_test": set()}
    games_by_split: Dict[str, set] = {"train": set(), "val": set(), "blind_test": set()}
    deck_splits: Dict[str, str] = {}

    for s in samples:
        sp = str(s.split or "train").strip()
        if sp not in valid_splits:
            raise ValueError(f"Sample {s.sample_id} has invalid split={sp!r}; expected one of {sorted(valid_splits)}")
        if s.deck_pair_hash and deck_splits.setdefault(s.deck_pair_hash, sp) != sp:
            raise ValueError("Split leakage detected: unordered deck pair crosses holdouts")

        if sp == "train":
            train_s.append(s)
        elif sp == "val":
            val_s.append(s)
        else:
            blind_s.append(s)
        if s.root_id:
            roots_by_split[sp].add(s.root_id)
        if s.parent_game:
            games_by_split[sp].add(s.parent_game)

    for a, b in (("train", "val"), ("train", "blind_test"), ("val", "blind_test")):
        root_ov = roots_by_split[a].intersection(roots_by_split[b])
        if root_ov:
            raise ValueError(f"Split leakage detected: root_id overlap between {a} and {b}: {sorted(root_ov)[:4]}")
        game_ov = games_by_split[a].intersection(games_by_split[b])
        if game_ov:
            raise ValueError(f"Split leakage detected: parent_game overlap between {a} and {b}: {sorted(game_ov)[:4]}")

    return train_s, val_s, blind_s


def load_v8_samples(jsonl_path: str | Path) -> List[V8Sample]:
    samples: List[V8Sample] = []
    with Path(jsonl_path).open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            raw = json.loads(line)
            samples.append(V8Sample.from_dict(raw))
    return samples


def expand_verified_paths(samples: Sequence[V8Sample]) -> List[V8Sample]:
    """Only a verified action-conditional imitation label. Never copy Delta downstream."""
    rows = []
    for s in samples:
        rows.append(s)
        if (s.contract_version != "v8.1-before-action" or not s.exec_label_valid
                or s.comparison_kind != "whole_plan" or s.status != "verified" or s.used_fallback):
            continue
        if not s.full_plan_completed:
            raise ValueError("Incomplete plan cannot supervise execution")
        history = list(s.prefix_states)
        completed = 0
        for step in s.exec_trace:
            if step.get("is_prompt"):
                # Frozen choices are observations, not fabricated supervision.
                if step.get("engine_accepted") and step.get("state_before"):
                    history.append(step["state_before"])
                continue
            if step.get("used_fallback"):
                if step.get("fallback_reason") != "plan_completed":
                    raise ValueError("Fallback before plan completion")
                break
            before, after = step.get("cursor_before") or {}, step.get("cursor_after") or {}
            state, menu = step.get("state_before") or {}, step.get("legal_before") or []
            chosen, equiv = int(step.get("chosen_legal_index", -1)), step.get("equiv_action_indices") or []
            if (not step.get("engine_accepted") or not state or not menu or chosen not in equiv
                    or any(i < 0 or i >= len(menu) for i in equiv) or len(menu) != step["legal_count"]
                    or step.get("plan_id") != s.plan_graph.get("plan_id")
                    or before.get("completed_steps") != completed or after.get("completed_steps") != completed + 1
                    or state.get("actor") != s.actor_state.get("actor")):
                raise ValueError(f"Invalid action transition: {s.sample_id}#{completed}")
            if completed == 0:
                if before != s.cursor or state != s.actor_state or menu != s.legal_set or chosen != s.chosen:
                    raise ValueError("Root action differs from replay")
            else:
                rows.append(replace(s, sample_id=f"{s.sample_id}/exec/{completed}", cursor=before,
                    actor_state=state, legal_set=menu, chosen=chosen, equiv_action_indices=equiv,
                    prefix_states=list(history), exec_trace=[], outcome_comparable=False,
                    delta=None, outcome=None, competing_plan_graph=None, build_targets={},
                    evidence_kind="conditional_practice" if s.evidence_kind == "conditional_practice" else "full_trajectory"))
            history.append(state)
            completed += 1
        if completed < (2 if s.evidence_kind == "conditional_practice" else 1):
            raise ValueError("Insufficient target actions")
    return rows


def encode_cursor(cur: Optional[Dict[str, Any]]) -> torch.Tensor:
    cur = cur or {}
    return torch.tensor([float(cur.get("current_node_id", 0)) / 8.0, float(cur.get("completed_steps", 0)) / 8.0,
                         float(cur.get("replan_count", 0)) / 4.0, float(bool(cur.get("aborted")))], dtype=torch.float32)



def _semantics(bank: Optional[V8RuleBank], cid: int, verb: str = "play") -> List[float]:
    """Compiled semantics only. Never send a card or entity number to the network."""
    if bank is None or cid < 0:
        return [0.0] * RULE_OP_FEAT_DIM
    rows = getattr(bank, "_visible_rows", None)
    if rows is None:
        rows = dict(zip(bank.op_ids, bank.op_features.detach().cpu().tolist()))
        bank._visible_rows = rows
    return rows.get(f"card:{cid}:{verb}") or rows.get(f"card:{cid}:play") or [0.0] * RULE_OP_FEAT_DIM


def _entity(e: Dict[str, Any], i: int, rule_bank: Optional[V8RuleBank]) -> List[float]:
    row = [0.0] * 20
    row[0] = 1.0 if e.get("is_self") else -1.0
    row[1 + min(ZONE_TO_IDX.get(str(e.get("zone", "none")).lower(), 5), 4)] = 1.0
    for k, name in enumerate(("cost", "attack", "life", "max_life"), 6):
        row[k] = _norm(e.get(name, 0), 10.0)
    for k, name in enumerate(("is_evolved", "is_super_evolved", "can_attack", "has_ward",
                              "has_storm", "has_rush", "has_barrier"), 10):
        row[k] = float(bool(e.get(name)))
    # Relative visible slot, not engine allocation order, deck position, or a modulo-ID proxy.
    sem = _semantics(rule_bank, int(e.get("card_id", -1)))
    row[17], row[18], row[19] = _norm(i + 1, 32.0), sem[1]-row[6], 1.0
    return row + sem


def encode_actor_state(actor_state: Dict[str, Any], rule_bank: Optional[V8RuleBank] = None) -> Tuple[torch.Tensor, torch.Tensor]:
    """Encodes actor-visible global state [GLOBAL_STATE_DIM] and visible entities [N_ent, ENTITY_FEAT_DIM]."""
    g = [
        _norm(actor_state.get("turn_number", 1), 10.0),
        _norm(actor_state.get("own_leader_life", 20), 20.0),
        _norm(actor_state.get("enemy_leader_life", 20), 20.0),
        _norm(actor_state.get("own_pp", 0), 10.0),
        _norm(actor_state.get("own_max_pp", 0), 10.0),
        _norm(actor_state.get("own_bonus_pp", 0), 2.0),
        _norm(actor_state.get("own_ep", 0), 3.0),
        _norm(actor_state.get("own_sep", 0), 3.0),
        _norm(actor_state.get("own_combo", 0), 10.0),
        _norm(actor_state.get("own_shadow", 0), 20.0),
        _norm(actor_state.get("own_hand_count", 0), 9.0),
        _norm(actor_state.get("own_deck_count", 40), 40.0),
        _norm(actor_state.get("enemy_hand_count", 0), 9.0),
        _norm(actor_state.get("enemy_deck_count", 40), 40.0),
        _norm(actor_state.get("enemy_cemetery_count", 0), 20.0),
        1.0 if actor_state.get("actor", 0) == 0 else -1.0,
    ]
    global_vec = torch.tensor(g, dtype=torch.float32)

    ents = actor_state.get("visible_entities") or []
    ent_rows: List[List[float]] = []
    for i, e in enumerate(ents):
        ent_rows.append(_entity(e,i,rule_bank))

    if not ent_rows:
        ent_rows.append([0.0] * ENTITY_FEAT_DIM)
    return global_vec, torch.tensor(ent_rows, dtype=torch.float32)


def _guard_feature_tuple(g: Dict[str, Any]) -> Tuple[float, float, float, float, float]:
    op_str = str(g.get("op", "always")).lower()
    op_norm = _norm(GUARD_OP_TO_IDX.get(op_str, 0), len(GUARD_OPS))
    cnt_norm = _norm(_hash_bucket(str(g.get("counter_name", "")), 64), 64.0)
    thr_norm = _norm(g.get("threshold", 0), 20.0)
    scope_val = 1.0 if str(g.get("scope", "self")).lower() == "opponent" else 0.0
    zone_norm = _norm(ZONE_TO_IDX.get(str(g.get("zone", "none")).lower(), 5), len(ZONES))
    return op_norm, cnt_norm, thr_norm, scope_val, zone_norm


def encode_plan_graph(
    plan: Optional[Dict[str, Any]],
    rule_bank: V8RuleBank,
    actor_state: Optional[Dict[str, Any]] = None,
) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Encodes Conditional Policy Graph P into:
      - node_feats: [N_nodes, PLAN_NODE_FEAT_DIM] (includes guards, bindings, order & branch summaries)
      - op_indices: [N_nodes]
      - edge_feats: [N_nodes, N_nodes, PLAN_EDGE_FEAT_DIM] (order_edges + obs_branches + guard conditions)

    Canonicalizes node ordering independently of raw node_id so synonymous node
    renumbering yields bit-for-bit identical tensors.
    """
    if not plan or not (plan.get("nodes")):
        return (
            torch.zeros(1, PLAN_NODE_FEAT_DIM),
            torch.full((1,),-1,dtype=torch.long),
            torch.zeros(1, 1, PLAN_EDGE_FEAT_DIM),
        )

    raw_nodes = list(plan.get("nodes", []))
    order_edges = list(plan.get("order_edges", []) or [])
    obs_branches = list(plan.get("obs_branches", []) or [])

    # Build actor-observable entity lookup for pointer-based binding resolution.
    visible_by_id: Dict[int, Tuple[int, Dict[str, Any]]] = {}
    if actor_state:
        for v_idx, ent in enumerate(actor_state.get("visible_entities") or []):
            eid = int(ent.get("entity_id", -1))
            if eid >= 0:
                visible_by_id[eid] = (v_idx, ent)

    # Precompute node-id-independent structural degrees for canonical sorting.
    in_deg_raw: Dict[int, int] = {}
    out_deg_raw: Dict[int, int] = {}
    obs_out_raw: Dict[int, List[Dict[str, Any]]] = {}
    for e in order_edges:
        u = int(e.get("from_node_id", -1))
        v = int(e.get("to_node_id", -1))
        out_deg_raw[u] = out_deg_raw.get(u, 0) + 1
        in_deg_raw[v] = in_deg_raw.get(v, 0) + 1
    for b in obs_branches:
        u = int(b.get("from_node_id", -1))
        obs_out_raw.setdefault(u, []).append(b)

    def _canon_key(n: Dict[str, Any]) -> Tuple[Any, ...]:
        nid = int(n.get("node_id", 0))
        nk = NODE_KIND_TO_IDX.get(str(n.get("kind", "action_step")).lower(), 1)
        guards_sig = tuple(
            (str(g.get("op", "")), str(g.get("counter_name", "")), int(g.get("threshold", 0)))
            for g in (n.get("guards", []) or [])
        )
        binds_sig = tuple(
            (str(b.get("slot", "")), int(b.get("entity_id", -1)))
            for b in (n.get("bindings", []) or [])
        )
        obs_sig = tuple(
            (
                str(b.get("observation_kind", "")),
                str((b.get("condition") or {}).get("op", "")),
                int((b.get("condition") or {}).get("threshold", 0)),
            )
            for b in obs_out_raw.get(nid, [])
        )
        return (
            nk,
            int(n.get("turn_offset", 0)),
            in_deg_raw.get(nid, 0),
            out_deg_raw.get(nid, 0),
            str(n.get("operator_id", "")),
            str(n.get("operator_ast_signature", "")),
            str(n.get("action_kind", "")),
            guards_sig,
            binds_sig,
            obs_sig,
        )

    ordered_nodes = sorted(raw_nodes, key=_canon_key)
    id_to_canon: Dict[int, int] = {int(n.get("node_id", i)): i for i, n in enumerate(ordered_nodes)}
    n_nodes = len(ordered_nodes)

    win_mode = str(plan.get("win_mode", "enemy_leader_zero")).lower()
    win_idx = WIN_MODE_TO_IDX.get(win_mode, 0)
    depth = float(plan.get("dependency_depth", 1))
    req_turns = float(plan.get("required_turns", 1))
    req_pp = float(plan.get("required_pp_total", 0))

    rows: List[List[float]] = []
    op_indices: List[int] = []
    for n in ordered_nodes:
        nid = int(n.get("node_id", 0))
        row = [0.0] * PLAN_NODE_FEAT_DIM
        nk = str(n.get("kind", "action_step")).lower()
        nk_idx = NODE_KIND_TO_IDX.get(nk, 1)
        row[min(nk_idx, 5)] = 1.0
        row[6] = _norm(win_idx, len(WIN_MODES))
        row[7] = _norm(depth, 5.0)
        row[8] = _norm(req_turns, 4.0)
        row[9] = _norm(req_pp, 20.0)
        row[10] = _norm(n.get("loop_count", 1), 3.0)
        row[11] = _norm(n.get("estimated_pp_cost", 0), 10.0)
        row[12] = _norm(n.get("estimated_board_delta", 0), 5.0)
        row[13] = _norm(n.get("estimated_progress", 0), 20.0)
        row[14] = _norm(n.get("turn_offset", 0), 3.0)
        guards = n.get("guards", []) or []
        bindings = n.get("bindings", []) or []
        row[15] = _norm(len(guards), 4.0)
        row[16] = _norm(len(bindings), 4.0)
        act_k = str(n.get("action_kind") or "").lower().replace("_", "")
        row[17] = _norm(ACTION_KIND_TO_IDX.get(act_k, 0), len(ACTION_KINDS))
        row[18] = _norm(_hash_bucket(str(n.get("operator_ast_signature", "")), 256), 256.0)
        row[19] = 1.0

        # Guard semantics [20..27]: op, counter, mean/max/min threshold, scope, zone, active flag
        if guards:
            g_tuples = [_guard_feature_tuple(g) for g in guards]
            thrs = [t[2] for t in g_tuples]
            row[20] = g_tuples[0][0]
            row[21] = g_tuples[0][1]
            row[22] = sum(thrs) / len(thrs)
            row[23] = max(thrs)
            row[24] = min(thrs)
            row[25] = max(t[3] for t in g_tuples)
            row[26] = g_tuples[0][4]
            row[27] = 1.0

        # Binding semantics [28..35]: slot flags + actor-observable entity pointer & state
        if bindings:
            subj_b = None
            targ_b = None
            mat_cnt = 0
            for b in bindings:
                slot = str(b.get("slot", "other")).lower()
                if slot == "subject":
                    row[28] = 1.0
                    subj_b = b
                elif slot == "target":
                    row[29] = 1.0
                    targ_b = b
                elif slot == "material":
                    mat_cnt += 1
            row[30] = _norm(mat_cnt, 6.0)
            primary_b = subj_b or targ_b or bindings[0]
            eid = int(primary_b.get("entity_id", -1))
            if eid in visible_by_id:
                v_idx, vent = visible_by_id[eid]
                row[31] = _norm(v_idx + 1, 24.0)
                row[32] = _norm(vent.get("cost", 0), 10.0)
                row[33] = _norm(vent.get("attack", 0), 10.0)
                row[34] = _norm(vent.get("life", 0), 10.0)
                row[35] = 1.0 if vent.get("is_self") else -1.0
            else:
                # Standalone structural pointer signature (preserves distinct entity slots)
                row[31] = (_norm((eid % 64) + 1,65.0) if eid >= 0 and actor_state is None else 0.0)
                row[32] = _norm(primary_b.get("effective_cost", 0), 10.0)
                row[33] = _norm(ZONE_TO_IDX.get(str(primary_b.get("zone", "none")).lower(), 5), len(ZONES))
                if targ_b is not None:
                    teid = int(targ_b.get("entity_id", -1))
                    row[34] = _norm((teid % 64) + 1, 65.0) if teid >= 0 else 0.0
                row[35] = _norm(int(primary_b.get("entry_serial", 0)) % 16, 16.0)

        # Graph topology & outgoing observation branch summaries [36..39]
        row[36] = _norm(in_deg_raw.get(nid, 0), 6.0)
        row[37] = _norm(out_deg_raw.get(nid, 0), 6.0)
        node_obs = obs_out_raw.get(nid, [])
        row[38] = _norm(len(node_obs), 4.0)
        if node_obs:
            obs_thrs = [_guard_feature_tuple(b.get("condition") or {})[2] for b in node_obs]
            row[39] = sum(obs_thrs) / len(obs_thrs)

        rows.append(row)
        op_id = str(n.get("operator_id", ""))
        op_indices.append(rule_bank.op_id_to_idx.get(op_id, -1))

    # Pairwise edge feature tensor [N, N, PLAN_EDGE_FEAT_DIM]
    edge_feats = torch.zeros(n_nodes, n_nodes, PLAN_EDGE_FEAT_DIM, dtype=torch.float32)
    for e in order_edges:
        u = id_to_canon.get(int(e.get("from_node_id", -1)))
        v = id_to_canon.get(int(e.get("to_node_id", -1)))
        if u is None or v is None:
            continue
        ok = ORDER_KIND_TO_IDX.get(str(e.get("kind", "must_precede")).lower(), 0)
        edge_feats[u, v, 0] = 1.0  # order edge present
        edge_feats[u, v, 1 + min(ok, 3)] = 1.0

    for b in obs_branches:
        u = id_to_canon.get(int(b.get("from_node_id", -1)))
        v = id_to_canon.get(int(b.get("to_node_id", -1)))
        if u is None or v is None:
            continue
        cond = b.get("condition") or {}
        op_n, cnt_n, thr_n, sc_n, zn_n = _guard_feature_tuple(cond)
        edge_feats[u, v, 5] = 1.0  # obs branch present
        edge_feats[u, v, 6] = 1.0 if b.get("is_fallback_branch") else 0.0
        edge_feats[u, v, 7] = _norm(_hash_bucket(str(b.get("observation_kind", "any")), 32), 32.0)
        edge_feats[u, v, 8] = op_n
        edge_feats[u, v, 9] = cnt_n
        edge_feats[u, v, 10] = thr_n
        edge_feats[u, v, 11] = sc_n
        edge_feats[u, v, 12] = zn_n

    # Resource dependencies are distinct from temporal adjacency. Preserve reset
    # barriers, entity-bound discounts and the resource family without card IDs.
    for dep in plan.get("resource_deps", []) or []:
        u = id_to_canon.get(int(dep.get("producer_node_id", -1)))
        v = id_to_canon.get(int(dep.get("consumer_node_id", -1)))
        if u is None or v is None:
            continue
        edge_feats[u, v, 13] = 1.0 if dep.get("resets_at_turn_end") else -1.0
        edge_feats[u, v, 14] = 1.0 if dep.get("entity_bound_discount") else -1.0
        edge_feats[u, v, 15] = (_hash_bucket(str(dep.get("resource_key", "")), 127) + 1) / 128.0

    return (
        torch.tensor(rows, dtype=torch.float32),
        torch.tensor(op_indices, dtype=torch.long),
        edge_feats,
    )


def encode_legal_actions(legal_set: Sequence[Dict[str, Any]], actor_state: Optional[Dict[str, Any]] = None,
                         rule_bank: Optional[V8RuleBank] = None) -> torch.Tensor:
    """Encodes engine legal actions into [N_legal, LEGAL_ACTION_FEAT_DIM]."""
    if not legal_set:
        return torch.zeros(1, LEGAL_ACTION_FEAT_DIM)

    rows: List[List[float]] = []
    public_slots = {int(e["entity_id"]): i + 1 for i, e in enumerate((actor_state or {}).get("visible_entities", []))}
    blank = [0.0] * ENTITY_FEAT_DIM
    features = {int(e["entity_id"]): _entity(e, i, rule_bank)
                for i,e in enumerate((actor_state or {}).get("visible_entities", []))}
    for a in legal_set:
        row = [0.0] * 16
        kind = str(a.get("kind", "endturn")).lower().replace("_", "")
        if kind in ACTION_KIND_TO_IDX:
            row[ACTION_KIND_TO_IDX[kind]] = 1.0
        elif kind.startswith("choice"):
            row[0] = -1.0
            row[1] = _hash_bucket(kind, 127) / 127.0
        cid = int(a.get("subject_card_id", -1))
        row[8] = _norm(a.get("effective_cost", 0), 10.0)
        row[9] = _norm(a.get("material_count", 0), 8.0)
        row[10] = 1.0 if int(a.get("subject_entity_id", -1)) >= 0 else 0.0
        row[11] = 1.0 if int(a.get("target_entity_id", -1)) >= 0 else 0.0
        row[12] = _norm(public_slots.get(int(a.get("subject_entity_id", -1)), 0), 32.0)
        row[13] = _norm(public_slots.get(int(a.get("target_entity_id", -1)), 0), 32.0)
        materials = sorted(public_slots.get(int(i), 0) for i in (a.get("material_entity_ids") or []))
        if kind.startswith("choice") and not any(materials):
            row[14] = _norm(int(a.get("index", 0)), 32.0)
        elif materials:
            row[14] = _hash_bucket(",".join(map(str, materials)), 4096) / 4096.0
        # A scalar type and a slot alone cannot disambiguate leader vs follower,
        # effects of equal-cost subjects, or two fusions with different materials.
        # Ground all three roles in the same pre-decision visible menu.
        subject = int(a.get("subject_entity_id", -1))
        target = int(a.get("target_entity_id", -1))
        row[15] = float(target >= 0 and target not in public_slots)
        subj = list(features.get(subject, blank))
        if cid >= 0 and (subject in public_slots or kind.startswith("choicediscover")):
            verb = {"fusecards":"fuse", "engageamulet":"engage"}.get(kind,"play")
            subj[20:] = _semantics(rule_bank, cid, verb)
        tgt = features.get(target, blank)
        materials = [features[i] for i in a.get("material_entity_ids") or [] if i in features]
        material_summary = ([sum(col) / len(materials) for col in zip(*materials)] if materials else blank)
        rows.append(row + subj + tgt + material_summary)
    return torch.tensor(rows, dtype=torch.float32)


def _menu_key(a):
    return (str(a.get("kind", "")).lower().replace("_",""),
            a.get("subject_entity_id",-1),a.get("target_entity_id",-1),
            tuple(sorted(a.get("material_entity_ids") or [])))


def witnessed_pair(sample: V8Sample) -> Tuple[int,int]:
    """A *proposal* label, not a return. Use no revealed future as model input.
    Both exact actions, including targets and materials, must already exist in the
    root menu. Unknowns, tie preferences, guessed bindings and fallback are masked.
    """
    missing = (-1,-1)
    if (sample.status!="verified" or sample.comparison_kind!="whole_plan"
            or sample.used_fallback or not sample.exec_label_valid or not sample.full_plan_completed
            or (sample.evidence_kind=="natural_paired" and not abs(sample.delta or 0))):
        return missing
    seen=[]
    for trace in sample.exec_trace:
        if trace.get("is_prompt"):
            continue
        menu=trace.get("legal_before") or []
        pick=trace.get("chosen_legal_index",-1)
        if (trace.get("used_fallback") or not trace.get("engine_accepted") or not 0<=pick<len(menu)
                or trace.get("plan_id") != sample.plan_graph.get("plan_id")
                or trace.get("player_id") != sample.actor_state.get("actor")):
            return missing
        key=_menu_key(menu[pick])
        matches=[i for i,x in enumerate(sample.legal_set) if _menu_key(x)==key]
        if len(matches)!=1:return missing
        seen.append(matches[0])
        if len(seen)==2:
            if seen[0]!=sample.chosen or seen[0]==seen[1]:return missing
            return tuple(seen)
    return missing
