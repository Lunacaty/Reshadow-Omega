"""Reshadow V9 — Public Observation Schema, Rule Expression Graph & Fog-of-War Guard.

Strictly enforces V9 Sections 3.1, 4.1, 4.2, 8 & Appendix:
  - Zero card-name, CardId embedding, rule-hash, deck-ID, or hidden-order features.
  - All card/action semantics come from the compiled typed rule expression graph
    (EffectNode + NumExpr nodes and ordered edges) aligned by RulesDigest.
  - Full CSR material encoding (`material_ptr`, `material_idx`) + deterministic
    `product_rule` reference eliminates V8's 237/256 fusion action collision.
  - Strict 3-file storage separation:
      1. Visible observations & actual action sequences
      2. De-identified parent group keys, k, a, b, za, zb & supervision masks
      3. Isolated hidden-state refs & mechanism stats (NEVER read by Learner)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch


FORBIDDEN_HIDDEN_KEYS = frozenset(
    {
        "hidden_opponent_hand_ids",
        "hidden_deck_order_hash",
        "hidden_deck_order",
        "opponent_hidden_hand",
        "deck_order",
        "world_seed",
        "raw_entity_id",
        "raw_card_id",
        "deck_archetype",
        "deck_name_label",
        "teacher_plan_id",
        "teacher_remaining_k",
        "teacher_branch_id",
        "mechanism_label",
    }
)


def assert_no_hidden_leakage(obj: Any, path: str = "root") -> None:
    """Recursively asserts no forbidden hidden or leak keys exist in model-visible payloads."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_HIDDEN_KEYS:
                raise ValueError(f"V9 information-set violation: forbidden key '{k}' at {path}.{k}")
            assert_no_hidden_leakage(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            assert_no_hidden_leakage(item, f"{path}[{i}]")


OBSERVATION_SCHEMA = "reshadow.v9.public/7"


@dataclass(frozen=True)
class V9FeatureSpec:
    """Fixed tensor dimensions shared between C# V9Observation and Python ReshadowV9Model."""

    # Global observable state [98]:
    # [0..79]: full public HUD (both sides life/max_life, pp/max_pp/bonus/extra, ep/sep, combo/rally/shadow/earth_sigil,
    #          hand/board/deck/cemetery/banished counts, evo/sevo unlock, victory, deck replaced, extra turn,
    #          both leader clans, both evolve/faith/leader-dmg-heal/spells-played counters)
    # [80..95]: is_own_turn, opp_ex_cnt, opp_combo, opp_earth_sigil_consumed, own_clues, opp_clues,
    #           own_played_turn, opp_played_turn, own_destroyed_turn, opp_destroyed_turn,
    #           own_destroyed_match, opp_destroyed_match, own_discarded_turn, opp_discarded_turn,
    #           last_opp_unspent_pp, opp_mulligan_toss_cnt
    # [96..97] mode-pick bonuses, both seats
    global_dim: int = 98

    # Per-entity visible features [128] (actor-local ref/version only, NO raw EntityId / CardId):
    # [0..71]: physical entity zones/stats/keywords/counters + decklist/play/destroy/mode context rows
    # [72..78]: granted_abilities_count, lost_abilities/lw_removed, temp_modifiers_cnt,
    #           dmg_taken_delta, dmg_taken_cap, dmg_dealt_delta, crest_stack_counter
    # [79..83]: is_opp_hand_slot, opp_hand_turns_held / meta_exp_rem, opp_hand_kept / meta_prob,
    #           opp_hand_origin / meta_entropy, is_opp_meta_row
    # [84..89]: granted Last Words damage / self-destruct at turn end, dealt cap,
    #           reserved zero (never a private slot), future attack threat / potential face threat.
    # Current attack permissions remain at 20,46 and never encode potential threat.
    # [90..95] visible entry rank, skybound, damage bonus, ignores ward.
    # [96..114] live traits and an explicit out-of-vocabulary marker.
    # [115..124] attached modifier, grant, owner fusion, uncertain hand cohort
    # (low/high counts, elapsed turns, public spells), multi-pick option, unknown, ordinal.
    # Context attachment tokens reuse local ref 15, never physical hand slots.
    entity_dim: int = 128

    # Per-public-event features [32] (+ int32 event_subject_rule[T], event_target_rule[T]):
    # [0..15]: 16 clean non-colliding event opcodes (0..7 PlayerActionKind, 8=Choice, 9=Mulligan,
    #          10=VisibleDelta, 11=AbilityActivated, 12=DamageOrHeal, 13=ZoneTransferPublic,
    #          14=CardFlowOrBurn, 15=PrivateBinding)
    # [16..31]: actor_sign, turn_norm, subj_ref_norm, targ_ref_norm, cost_norm, val_norm,
    #           dmg_norm, heal_norm, card_delta/burn, pp_delta/is_leader, is_reveal, is_turn_boundary, subkinds(4)
    event_dim: int = 32

    # Per-legal-action features [36] (exact action geometry, NO raw CardId):
    # [0..31]: action kind, cost, enhance, pp_after, subj/targ flags, materials, product stats, dup, end_turn, space
    # [32..35]: prompt_source_action, prompt_source_trigger, prompt_min_select, prompt_max_select
    legal_dim: int = 36

    # Compiled rule expression graph node & edge features:
    # Node: [node_kind_onehot(10), op_code_norm, const_val_norm, scope_onehot(5),
    #        reset_onehot(4), is_stochastic, is_choice, is_terminal, cost_norm,
    #        atk_norm, life_norm, aux_scalars(5)]
    rule_node_dim: int = 32
    # Edge: [edge_kind_onehot(8), arg_order_norm, is_write, is_read, is_consume]
    rule_edge_dim: int = 12

    # Next-step visible consequence auxiliary target (`L_event`):
    # [own_life_d, opp_life_d, pp_d, combo_d, own_hand_d, opp_hand_d,
    #  own_board_d, opp_board_d, own_deck_d, opp_deck_d,
    #  own_hand_cost_sum_d, own_board_atk_sum_d, opp_board_atk_sum_d,
    #  own_board_life_sum_d, opp_board_life_sum_d, turn_changed]
    event_target_dim: int = 16

    def layout(self):
        return self.global_dim, self.entity_dim, self.event_dim, self.legal_dim, self.event_target_dim


@dataclass
class V9RuleGraphData:
    """Compiled rule expression graph exported by C# V9RuleGraphCompiler."""

    rules_digest: str
    node_features: torch.Tensor  # [N_nodes, rule_node_dim] float32
    edge_index: torch.Tensor     # [2, N_edges] int64 (src -> dst)
    edge_features: torch.Tensor  # [N_edges, rule_edge_dim] float32
    rule_to_node: torch.Tensor   # [N_rules] int64 (maps compact rule index -> root node index)
    rule_id_map: Dict[str, int] = field(default_factory=dict)
    program: Optional[Any] = None

    def to(self, device: torch.device | str) -> "V9RuleGraphData":
        return V9RuleGraphData(
            rules_digest=self.rules_digest,
            node_features=self.node_features.to(device),
            edge_index=self.edge_index.to(device),
            edge_features=self.edge_features.to(device),
            rule_to_node=self.rule_to_node.to(device),
            rule_id_map=self.rule_id_map,
            program=self.program.to(device) if self.program is not None else None,
        )

    @classmethod
    def from_json(cls, path: str | Path, spec: V9FeatureSpec = V9FeatureSpec()) -> "V9RuleGraphData":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw, spec=spec)

    @classmethod
    def from_dict(cls, raw: Dict[str, Any], spec: V9FeatureSpec = V9FeatureSpec()) -> "V9RuleGraphData":
        assert_no_hidden_leakage(raw, "rule_graph")
        digest = str(raw.get("rules_digest", "empty"))
        nodes = raw.get("node_features", [])
        edges = raw.get("edge_index", [[], []])
        efeats = raw.get("edge_features", [])
        r2n = raw.get("rule_to_node", [])
        id_map = {str(k): int(v) for k, v in (raw.get("rule_id_map", {}) or {}).items()}

        if not nodes:
            node_t = torch.zeros(1, spec.rule_node_dim, dtype=torch.float32)
        else:
            node_t = torch.tensor(nodes, dtype=torch.float32)
            if node_t.shape[1] < spec.rule_node_dim:
                pad = torch.zeros(node_t.shape[0], spec.rule_node_dim - node_t.shape[1])
                node_t = torch.cat([node_t, pad], dim=1)
            elif node_t.shape[1] > spec.rule_node_dim:
                node_t = node_t[:, : spec.rule_node_dim]

        if not edges or len(edges) != 2 or len(edges[0]) == 0:
            edge_idx = torch.zeros(2, 0, dtype=torch.long)
            edge_ft = torch.zeros(0, spec.rule_edge_dim, dtype=torch.float32)
        else:
            edge_idx = torch.tensor(edges, dtype=torch.long)
            edge_ft = torch.tensor(efeats, dtype=torch.float32) if efeats else torch.zeros(edge_idx.shape[1], spec.rule_edge_dim)
            if edge_ft.shape[1] < spec.rule_edge_dim:
                pad = torch.zeros(edge_ft.shape[0], spec.rule_edge_dim - edge_ft.shape[1])
                edge_ft = torch.cat([edge_ft, pad], dim=1)
            elif edge_ft.shape[1] > spec.rule_edge_dim:
                edge_ft = edge_ft[:, : spec.rule_edge_dim]

        if not r2n:
            r2n_t = torch.zeros(1, dtype=torch.long)
        else:
            r2n_t = torch.tensor(r2n, dtype=torch.long).clamp(0, node_t.shape[0] - 1)

        return cls(
            rules_digest=digest,
            node_features=node_t,
            edge_index=edge_idx,
            edge_features=edge_ft,
            rule_to_node=r2n_t,
            rule_id_map=id_map,
        )

    @classmethod
    def make_minimal_toy(cls, num_rules: int = 8, spec: V9FeatureSpec = V9FeatureSpec()) -> "V9RuleGraphData":
        """Deterministic toy rule graph for unit tests (never used for real game training)."""
        g = torch.Generator().manual_seed(20261214)
        nodes = torch.randn(num_rules, spec.rule_node_dim, generator=g) * 0.25
        src = torch.arange(num_rules - 1, dtype=torch.long)
        dst = torch.arange(1, num_rules, dtype=torch.long)
        edge_index = torch.stack([src, dst], dim=0)
        edge_features = torch.zeros(num_rules - 1, spec.rule_edge_dim)
        edge_features[:, 0] = 1.0
        return cls(
            rules_digest="toy-v9-minimal",
            node_features=nodes,
            edge_index=edge_index,
            edge_features=edge_features,
            rule_to_node=torch.arange(num_rules, dtype=torch.long),
            rule_id_map={f"rule_{i}": i for i in range(num_rules)},
        )


@dataclass
class V9Batch:
    """Batched V9 tensors following Appendix contract (`RESHADOW_V9_ARCHITECTURE_20261214.md`)."""

    # Visible observation tensors
    global_vec: torch.Tensor       # [B, Dg] float32
    entity: torch.Tensor           # [B, E, De] float32
    entity_valid: torch.Tensor     # [B, E] bool (True = valid entity)
    entity_rule: torch.Tensor      # [B, E] int64 (-1 if unknown/absent)
    event: torch.Tensor            # [B, T, Dt] float32 (public events strictly BEFORE this decision)
    event_valid: torch.Tensor      # [B, T] bool (True = valid event)
    legal: torch.Tensor            # [B, A, Da] float32
    legal_valid: torch.Tensor      # [B, A] bool (True = valid legal action)
    subject: torch.Tensor          # [B, A] int64 (index into entity dim E, -1 if absent)
    target: torch.Tensor           # [B, A] int64 (index into entity dim E, -1 if absent)
    action_rule: torch.Tensor      # [B, A] int64 (rule index of action operator, -1 if absent)
    product_rule: torch.Tensor     # [B, A] int64 (deterministic product rule index, -1 if absent)
    material_ptr: torch.Tensor     # [B*A + 1] int64 CSR row pointer for flattened actions
    material_idx: torch.Tensor     # [M] int64 entity index (within each sample's [0..E-1]) per material

    # Optional per-event compiled rule indices & recurrent memory state
    event_subject_rule: Optional[torch.Tensor] = None  # [B, T] int64 (-1 if hidden/absent)
    event_target_rule: Optional[torch.Tensor] = None   # [B, T] int64 (-1 if hidden/absent)
    prev_memory: Optional[torch.Tensor] = None  # [B, D_state] float32

    # Training-only supervision & grouping tensors (NEVER fed into model forward!)
    parent: Optional[torch.Tensor] = None       # [B] int64 de-identified parent group key
    version: Optional[torch.Tensor] = None      # [B] int64 student snapshot version
    k: Optional[torch.Tensor] = None            # [B] int64 handoff decision index
    a: Optional[torch.Tensor] = None            # [B] int64 candidate/teacher action index
    b: Optional[torch.Tensor] = None            # [B] int64 student baseline action index
    za: Optional[torch.Tensor] = None           # [B] float32 realized score of arm a in {0, 0.5, 1}
    zb: Optional[torch.Tensor] = None           # [B] float32 realized score of arm b in {0, 0.5, 1}
    old_logits: Optional[torch.Tensor] = None   # [B, A] float32 frozen snapshot S_g logits
    value_mask: Optional[torch.Tensor] = None   # [B] bool (True ONLY when zb is valid student rollout)
    pair_mask: Optional[torch.Tensor] = None    # [B] bool (True ONLY when arrived, resolved, a/b valid, a!=b)
    event_target: Optional[torch.Tensor] = None # [B, event_target_dim] float32
    event_target_mask: Optional[torch.Tensor] = None  # [B] bool

    def to(self, device: torch.device | str) -> "V9Batch":
        def mv(x: Optional[torch.Tensor]) -> Optional[torch.Tensor]:
            return None if x is None else x.to(device, non_blocking=True)

        return V9Batch(
            global_vec=self.global_vec.to(device, non_blocking=True),
            entity=self.entity.to(device, non_blocking=True),
            entity_valid=self.entity_valid.to(device, non_blocking=True),
            entity_rule=self.entity_rule.to(device, non_blocking=True),
            event=self.event.to(device, non_blocking=True),
            event_valid=self.event_valid.to(device, non_blocking=True),
            event_subject_rule=mv(self.event_subject_rule),
            event_target_rule=mv(self.event_target_rule),
            legal=self.legal.to(device, non_blocking=True),
            legal_valid=self.legal_valid.to(device, non_blocking=True),
            subject=self.subject.to(device, non_blocking=True),
            target=self.target.to(device, non_blocking=True),
            action_rule=self.action_rule.to(device, non_blocking=True),
            product_rule=self.product_rule.to(device, non_blocking=True),
            material_ptr=self.material_ptr.to(device, non_blocking=True),
            material_idx=self.material_idx.to(device, non_blocking=True),
            prev_memory=mv(self.prev_memory),
            parent=mv(self.parent),
            version=mv(self.version),
            k=mv(self.k),
            a=mv(self.a),
            b=mv(self.b),
            za=mv(self.za),
            zb=mv(self.zb),
            old_logits=mv(self.old_logits),
            value_mask=mv(self.value_mask),
            pair_mask=mv(self.pair_mask),
            event_target=mv(self.event_target),
            event_target_mask=mv(self.event_target_mask),
        )


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
