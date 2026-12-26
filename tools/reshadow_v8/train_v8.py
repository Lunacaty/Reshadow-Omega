"""Reshadow V8 — Isolated PyTorch Trainer (Section 6 & 7).

Trains `ReshadowV8Model` (d_model=192, n_heads=6, 8 GB VRAM friendly) on
model-visible V8 datasets (`samples.jsonl` + `rule_index.json`), enforcing:
  - Strict hidden-metadata isolation (via `schema.load_v8_samples`)
  - Independent-root loss normalization (`1 / count_in_root`)
  - Strict gradient isolation: `conditional_practice` samples NEVER update `selector_head`
  - Automatic CUDA mixed-precision (fp16) or CPU fallback.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import torch
from torch.utils.data import DataLoader, Dataset

from .losses import V8LossWeights, compute_v8_losses
from .model import ReshadowV8Model, V8ModelConfig
from .schema import (
    ENTITY_FEAT_DIM,
    LEGAL_ACTION_FEAT_DIM,
    PLAN_EDGE_FEAT_DIM,
    PLAN_NODE_FEAT_DIM,
    V8RuleBank,
    V8Sample,
    encode_actor_state,
    encode_cursor,
    expand_verified_paths,
    witnessed_pair,
    encode_legal_actions,
    encode_plan_graph,
    load_v8_samples,
    split_and_verify_no_leakage,
    verify_rule_compatibility,
)


class V8SampleDataset(Dataset):
    """Dataset of validated model-visible V8 samples with independent-root weights and split enforcement."""

    def __init__(
        self,
        samples: List[V8Sample],
        rule_bank: V8RuleBank,
        allowed_splits: Optional[Tuple[str, ...]] = None,
    ):
        if allowed_splits is not None:
            allowed_set = set(allowed_splits)
            for s in samples:
                sp = str(s.split or "train")
                if sp not in allowed_set:
                    raise ValueError(
                        f"Holdout isolation violation: sample {s.sample_id} has split={sp!r}, "
                        f"not in allowed_splits={sorted(allowed_set)}"
                    )
        self.samples = list(samples)
        self._encoded = {}
        self.rule_bank = rule_bank
        root_counts = Counter(s.root_id for s in self.samples)
        self.root_weights = [1.0 / max(1, root_counts[s.root_id]) for s in self.samples]

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Dict[str, Any]:
        if idx in self._encoded:
            return self._encoded[idx]
        s = self.samples[idx]
        global_vec, entity_feats = encode_actor_state(s.actor_state, self.rule_bank)
        plan_nodes, plan_ops, plan_edges = encode_plan_graph(s.plan_graph, self.rule_bank, actor_state=s.actor_state)
        comp_nodes, comp_ops, comp_edges = encode_plan_graph(
            s.competing_plan_graph or s.plan_graph, self.rule_bank, actor_state=s.actor_state
        )
        legal_feats = encode_legal_actions(s.legal_set, s.actor_state, self.rule_bank)
        cursor_vec = encode_cursor(s.cursor)
        prefix = [encode_actor_state(state,self.rule_bank) for state in s.prefix_states]

        # Strict equivalence-class mask over legal actions (NEVER substitute index 0 on missing/invalid labels!)
        n_act = legal_feats.shape[0]
        equiv_mask = torch.zeros(n_act, dtype=torch.bool)
        if (s.exec_label_valid and not s.used_fallback and s.chosen in s.equiv_action_indices
                and all(0 <= i < len(s.legal_set) for i in s.equiv_action_indices)):
            for a_idx in s.equiv_action_indices:
                if 0 <= a_idx < n_act:
                    equiv_mask[a_idx] = True

        # Build targets (feasible provider IDs & conflict flag)
        n_ops = len(self.rule_bank.op_ids)
        # -1 is unknown, NOT a negative. Only explicit provider trials receive BCE.
        prov_targets = torch.full((n_ops,), -1.0, dtype=torch.float32)
        bt = s.build_targets or {}
        for pid in bt.get("feasible_provider_ids", []) or []:
            pidx = self.rule_bank.op_id_to_idx.get(str(pid))
            if pidx is not None:
                prov_targets[pidx] = 1.0
        for pid in bt.get("rejected_provider_ids", []) or []:
            pidx = self.rule_bank.op_id_to_idx.get(str(pid))
            if pidx is not None and prov_targets[pidx] < 0:
                prov_targets[pidx] = 0.0
        conflict_target = 1.0 if (bt.get("conflict_reasons") or []) else 0.0

        verified = s.status == "verified"
        build_eligible = verified and s.first_step_legal and (bool((prov_targets >= 0).any()) or conflict_target > 0)
        route_valid = not s.contract_version or (s.full_plan_completed and s.trial_scope == "kernel_public_clan_prior_v1")
        tie = s.evidence_kind == "natural_paired" and (s.delta is None or abs(s.delta) <= 1e-6)
        exec_eligible = verified and route_valid and not tie and s.exec_label_valid and not s.used_fallback and bool(equiv_mask.any())
        select_eligible = (
            verified
            and s.outcome_comparable
            and s.evidence_kind == "natural_paired"
            and s.competing_plan_graph is not None
            and s.delta is not None and not tie and route_valid and not s.used_fallback
        )
        delta_val = float(s.delta) if select_eligible and s.delta is not None else 0.0

        item = {
            "direct_eligible": torch.tensor(bool(exec_eligible and select_eligible and
                                          s.comparison_kind=="first_divergence"),dtype=torch.bool),
            "pair_indices": torch.tensor(witnessed_pair(s), dtype=torch.long),
            "prefix": prefix,
            "global_vec": global_vec,
            "entity_feats": entity_feats,
            "plan_nodes": plan_nodes,
            "plan_ops": plan_ops,
            "plan_edges": plan_edges,
            "comp_nodes": comp_nodes,
            "comp_ops": comp_ops,
            "comp_edges": comp_edges,
            "cursor_vec": cursor_vec,
            "legal_feats": legal_feats,
            "equiv_mask": equiv_mask,
            "provider_targets": prov_targets,
            "conflict_target": torch.tensor(conflict_target, dtype=torch.float32),
            "verified": torch.tensor(verified, dtype=torch.bool),
            "build_eligible": torch.tensor(build_eligible, dtype=torch.bool),
            "exec_eligible": torch.tensor(exec_eligible, dtype=torch.bool),
            "select_eligible": torch.tensor(select_eligible, dtype=torch.bool),
            "delta_target": torch.tensor(delta_val, dtype=torch.float32),
            "root_weight": torch.tensor(self.root_weights[idx], dtype=torch.float32),
        }
        if len(self._encoded) < 12000:
            self._encoded[idx] = item
        return item


def collate_v8_batch(items: List[Dict[str, Any]]) -> Dict[str, torch.Tensor]:
    B = len(items)
    max_ent = max(x["entity_feats"].shape[0] for x in items)
    max_pn = max(x["plan_nodes"].shape[0] for x in items)
    max_cn = max(x["comp_nodes"].shape[0] for x in items)
    max_act = max(x["legal_feats"].shape[0] for x in items)

    entity_feats = torch.zeros(B, max_ent, ENTITY_FEAT_DIM)
    entity_pad = torch.ones(B, max_ent, dtype=torch.bool)
    plan_nodes = torch.zeros(B, max_pn, PLAN_NODE_FEAT_DIM)
    plan_ops = torch.zeros(B, max_pn, dtype=torch.long)
    plan_edges = torch.zeros(B, max_pn, max_pn, PLAN_EDGE_FEAT_DIM)
    plan_pad = torch.ones(B, max_pn, dtype=torch.bool)
    comp_nodes = torch.zeros(B, max_cn, PLAN_NODE_FEAT_DIM)
    comp_ops = torch.zeros(B, max_cn, dtype=torch.long)
    comp_edges = torch.zeros(B, max_cn, max_cn, PLAN_EDGE_FEAT_DIM)
    comp_pad = torch.ones(B, max_cn, dtype=torch.bool)
    legal_feats = torch.zeros(B, max_act, LEGAL_ACTION_FEAT_DIM)
    legal_pad = torch.ones(B, max_act, dtype=torch.bool)
    equiv_mask = torch.zeros(B, max_act, dtype=torch.bool)

    for i, x in enumerate(items):
        ne = x["entity_feats"].shape[0]
        entity_feats[i, :ne] = x["entity_feats"]
        entity_pad[i, :ne] = False

        np_ = x["plan_nodes"].shape[0]
        plan_nodes[i, :np_] = x["plan_nodes"]
        plan_ops[i, :np_] = x["plan_ops"]
        plan_edges[i, :np_, :np_] = x["plan_edges"]
        plan_pad[i, :np_] = False

        nc = x["comp_nodes"].shape[0]
        comp_nodes[i, :nc] = x["comp_nodes"]
        comp_ops[i, :nc] = x["comp_ops"]
        comp_edges[i, :nc, :nc] = x["comp_edges"]
        comp_pad[i, :nc] = False

        na = x["legal_feats"].shape[0]
        legal_feats[i, :na] = x["legal_feats"]
        legal_pad[i, :na] = False
        equiv_mask[i, :na] = x["equiv_mask"]

    # Only prior actor-visible observations, in temporal order. Empty histories
    # are represented by zero-length axes, never by a fabricated first observation.
    t = max(len(x["prefix"]) for x in items)
    n = max((v.shape[0] for x in items for _, v in x["prefix"]), default=1)
    prefix_global = torch.zeros(B, t, items[0]["global_vec"].shape[0])
    prefix_entities = torch.zeros(B, t, n, ENTITY_FEAT_DIM)
    prefix_pad = torch.ones(B, t, n, dtype=torch.bool)
    for i, x in enumerate(items):
        for j, (g, ent) in enumerate(x["prefix"]):
            prefix_global[i, j] = g
            prefix_entities[i, j, :len(ent)] = ent
            prefix_pad[i, j, :len(ent)] = False

    return {
        "direct_eligible_mask": torch.stack([x["direct_eligible"] for x in items]),
        "pair_indices": torch.stack([x["pair_indices"] for x in items]),
        "prefix_global": prefix_global,
        "prefix_entities": prefix_entities,
        "prefix_pad": prefix_pad,
        "global_vec": torch.stack([x["global_vec"] for x in items]),
        "entity_feats": entity_feats,
        "entity_pad_mask": entity_pad,
        "plan_node_feats": plan_nodes,
        "plan_op_indices": plan_ops,
        "plan_edge_feats": plan_edges,
        "plan_pad_mask": plan_pad,
        "competing_plan_node_feats": comp_nodes,
        "competing_plan_op_indices": comp_ops,
        "competing_plan_edge_feats": comp_edges,
        "competing_plan_pad_mask": comp_pad,
        "cursor_vec": torch.stack([x["cursor_vec"] for x in items]),
        "legal_action_feats": legal_feats,
        "legal_pad_mask": legal_pad,
        "equiv_mask": equiv_mask,
        "provider_targets": torch.stack([x["provider_targets"] for x in items]),
        "conflict_targets": torch.stack([x["conflict_target"] for x in items]),
        "verified_mask": torch.stack([x["verified"] for x in items]),
        "build_eligible_mask": torch.stack([x["build_eligible"] for x in items]),
        "exec_eligible_mask": torch.stack([x["exec_eligible"] for x in items]),
        "select_eligible_mask": torch.stack([x["select_eligible"] for x in items]),
        "delta_target": torch.stack([x["delta_target"] for x in items]),
        "root_weights": torch.stack([x["root_weight"] for x in items]),
    }


def replay_prefix(model: ReshadowV8Model, batch: Dict[str, torch.Tensor]) -> Optional[torch.Tensor]:
    """Recompute GRU context from this version, not stale stored hidden tensors."""
    prev = None
    globals_ = batch["prefix_global"]
    for j in range(globals_.shape[1]):
        pad = batch["prefix_pad"][:, j]
        _, h = model.state_encoder(globals_[:, j], batch["prefix_entities"][:, j],
                                   entity_pad_mask=pad, prev_memory=prev)
        if prev is None:
            prev = torch.zeros_like(h)
        prev = torch.where(pad.all(-1, keepdim=True), prev, h)
        # Truncated BPTT, preserving every observed state in the forward pass.
        if j + 3 < globals_.shape[1]:
            prev = prev.detach()
    return prev


def train_v8_epoch(
    model: ReshadowV8Model,
    rule_bank: V8RuleBank,
    loader: DataLoader,
    optimizer: torch.optim.Optimizer,
    device: torch.device,
    loss_weights: Optional[V8LossWeights] = None,
    use_amp: bool = False,
) -> Dict[str, float]:
    model.train()
    model.invalidate_rule_cache()
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp and device.type == "cuda")

    totals = {"loss": 0.0, "l_build": 0.0, "l_exec": 0.0, "l_select": 0.0,
              "l_opening":0.0, "l_route":0.0}
    steps = 0
    updates = skipped = 0
    direct = pairrows = 0
    for raw_batch in loader:
        batch = {k: v.to(device) for k, v in raw_batch.items()}
        if not any(batch[k].any().item() for k in ("build_eligible_mask", "exec_eligible_mask", "select_eligible_mask")):
            continue  # AdamW weight decay is an update even for a zero-valued gradient.
        optimizer.zero_grad(set_to_none=True)

        with torch.amp.autocast(device_type=device.type, enabled=use_amp and device.type == "cuda"):
            outputs = model(
                rule_bank=rule_bank,
                global_vec=batch["global_vec"],
                entity_feats=batch["entity_feats"],
                plan_node_feats=batch["plan_node_feats"],
                plan_op_indices=batch["plan_op_indices"],
                plan_edge_feats=batch["plan_edge_feats"],
                cursor_vec=batch["cursor_vec"],
                legal_action_feats=batch["legal_action_feats"],
                competing_plan_node_feats=batch["competing_plan_node_feats"],
                competing_plan_op_indices=batch["competing_plan_op_indices"],
                competing_plan_edge_feats=batch["competing_plan_edge_feats"],
                entity_pad_mask=batch["entity_pad_mask"],
                plan_pad_mask=batch["plan_pad_mask"],
                competing_plan_pad_mask=batch["competing_plan_pad_mask"],
                legal_pad_mask=batch["legal_pad_mask"],
                prev_memory=replay_prefix(model, batch),
                use_rule_cache=False,
            )
            losses = compute_v8_losses(outputs, batch, loss_weights)

        if losses["loss"].requires_grad:
            if not torch.isfinite(losses["loss"]):
                raise FloatingPointError("non-finite training loss")
            old_scale = scaler.get_scale()
            scaler.scale(losses["loss"]).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            if scaler.get_scale() < old_scale: skipped += 1
            else: updates += 1
            direct += int(raw_batch["direct_eligible_mask"].sum().item())
            if outputs["route_logits"] is not None:
                pairrows += int(((raw_batch["pair_indices"][:,0]>=0) & raw_batch["exec_eligible_mask"]).sum().item())

        for k in totals:
            totals[k] += float(losses[k].detach().item())
        steps += 1

    if not updates: raise RuntimeError("zero optimizer updates")
    return dict({k: (v/max(1,steps)) for k,v in totals.items()}, updates=updates, skipped=skipped,
                first_preferences=direct, pair_witnesses=pairrows)


@torch.no_grad()
def eval_v8_split(
    model: ReshadowV8Model,
    rule_bank: V8RuleBank,
    loader: DataLoader,
    device: torch.device,
) -> Dict[str, float]:
    model.eval()
    totals = {"loss": 0.0, "l_build": 0.0, "l_exec": 0.0, "l_select": 0.0}
    steps = 0
    for batch in loader:
        batch_dev = {k: (v.to(device) if isinstance(v, torch.Tensor) else v) for k, v in batch.items()}
        out = model(
            rule_bank=rule_bank,
            global_vec=batch_dev["global_vec"],
            entity_feats=batch_dev["entity_feats"],
            plan_node_feats=batch_dev["plan_node_feats"],
            plan_op_indices=batch_dev["plan_op_indices"],
            plan_edge_feats=batch_dev["plan_edge_feats"],
            cursor_vec=batch_dev["cursor_vec"],
            legal_action_feats=batch_dev["legal_action_feats"],
            competing_plan_node_feats=batch_dev["competing_plan_node_feats"],
            competing_plan_op_indices=batch_dev["competing_plan_op_indices"],
            competing_plan_edge_feats=batch_dev["competing_plan_edge_feats"],
            entity_pad_mask=batch_dev["entity_pad_mask"],
            plan_pad_mask=batch_dev["plan_pad_mask"],
            competing_plan_pad_mask=batch_dev["competing_plan_pad_mask"],
            legal_pad_mask=batch_dev["legal_pad_mask"],
            prev_memory=replay_prefix(model, batch_dev),
            use_rule_cache=True,
        )
        losses = compute_v8_losses(out, batch_dev)
        for k in totals:
            totals[k] += float(losses[k].item())
        steps += 1
    return {k: v / max(1, steps) for k, v in totals.items()}


def save_v8_checkpoint(
    path: str | Path,
    model: ReshadowV8Model,
    optimizer: Optional[torch.optim.Optimizer] = None,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload: Dict[str, Any] = {
        "v8_version": "8.4-public-interaction" if model.cfg.interaction_width else "8.3-observable-pointers",
        "config": asdict(model.cfg),
        "model_state": model.state_dict(),
        "meta": meta or {},
    }
    if optimizer is not None:
        payload["optimizer_state"] = optimizer.state_dict()
    tmp = p.with_name(p.name + ".writing")
    torch.save(payload,tmp)
    tmp.replace(p)


def load_v8_checkpoint(path: str | Path, device: torch.device | str = "cpu") -> Tuple[ReshadowV8Model, Dict[str, Any]]:
    payload = torch.load(path, map_location=device, weights_only=True)
    cfg = V8ModelConfig(**payload["config"])
    model = ReshadowV8Model(cfg).to(device)
    model.load_state_dict(payload["model_state"])
    return model, payload.get("meta", {})


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Reshadow V8 model on isolated V8 paired samples.")
    parser.add_argument("--data-dir", required=True, help="Directory containing samples.jsonl and rule_index.json")
    parser.add_argument("--out-ckpt", required=True, help="Output checkpoint .pt path")
    parser.add_argument("--init-ckpt", default=None, help="Optional initial V8 checkpoint")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--d-model", type=int, default=192)
    parser.add_argument("--n-heads", type=int, default=6)
    parser.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    parser.add_argument("--seed", type=int, default=20261212)
    args = parser.parse_args()
    torch.manual_seed(args.seed)

    device = torch.device(
        "cuda" if (args.device == "cuda" or (args.device == "auto" and torch.cuda.is_available())) else "cpu"
    )
    data_dir = Path(args.data_dir)
    rule_bank = V8RuleBank.from_json(data_dir / "rule_index.json")
    all_samples = load_v8_samples(data_dir / "samples.jsonl")
    if not all_samples:
        raise RuntimeError(f"No samples found in {data_dir / 'samples.jsonl'}")

    if any(s.contract_version != "v8.1-before-action" for s in all_samples):
        raise ValueError("V8.1 training requires a new collection. Legacy traces are audit-only.")
    train_samples, val_samples, blind_samples = split_and_verify_no_leakage(all_samples)
    train_samples = expand_verified_paths(train_samples)
    val_samples = expand_verified_paths(val_samples)
    if not train_samples:
        raise RuntimeError(
            f"Refusing to train: 0 samples in split='train' "
            f"(val={len(val_samples)}, blind_test={len(blind_samples)}). Holdout splits are never used for fitting."
        )

    train_ds = V8SampleDataset(train_samples, rule_bank, allowed_splits=("train",))
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collate_v8_batch)
    val_loader = (
        DataLoader(
            V8SampleDataset(val_samples, rule_bank, allowed_splits=("val",)),
            batch_size=args.batch_size,
            shuffle=False,
            collate_fn=collate_v8_batch,
        )
        if val_samples
        else None
    )

    if args.init_ckpt:
        model, init_meta = load_v8_checkpoint(args.init_ckpt, device=device)
        verify_rule_compatibility(rule_bank, all_samples, ckpt_meta=init_meta)
    else:
        verify_rule_compatibility(rule_bank, all_samples, ckpt_meta=None)
        model = ReshadowV8Model(V8ModelConfig(d_model=args.d_model, n_heads=args.n_heads)).to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)
    if args.init_ckpt:
        prior = torch.load(args.init_ckpt, map_location=device, weights_only=True)
        if "optimizer_state" in prior:
            optimizer.load_state_dict(prior["optimizer_state"])
            for group in optimizer.param_groups:
                group["lr"] = args.lr
    if not any(s.exec_label_valid and not s.used_fallback and s.evidence_kind == "natural_paired"
               and s.comparison_kind == "whole_plan" and abs(s.delta or 0.0) > 1e-6 for s in train_samples):
        raise RuntimeError("No non-tie complete natural training route; collect more independent roots.")
    history = []
    for ep in range(1, args.epochs + 1):
        metrics = train_v8_epoch(model, rule_bank, train_loader, optimizer, device, use_amp=(device.type == "cuda"))
        metrics["epoch"] = ep
        print("[V8-step] " + json.dumps(metrics,sort_keys=True),flush=True)
        if val_loader is not None:
            val_metrics = eval_v8_split(model, rule_bank, val_loader, device)
            metrics["val_loss"] = val_metrics["loss"]
            metrics["val_l_exec"] = val_metrics["l_exec"]
            metrics["val_l_select"] = val_metrics["l_select"]
        history.append(metrics)
        val_str = f" val_loss={metrics['val_loss']:.4f}" if "val_loss" in metrics else ""
        print(
            f"[V8-Train] epoch={ep}/{args.epochs} train_n={len(train_samples)} val_n={len(val_samples)} blind_n={len(blind_samples)} "
            f"loss={metrics['loss']:.4f} build={metrics['l_build']:.4f} exec={metrics['l_exec']:.4f} select={metrics['l_select']:.4f}{val_str}"
        )

    def _summarize_split(items: list[V8Sample]) -> dict:
        exec_rows = sum(
            1 for s in items
            if s.status == "verified" and s.exec_label_valid and not s.used_fallback and len(s.equiv_action_indices) > 0
        )
        select_rows = sum(
            1 for s in items
            if s.status == "verified" and s.outcome_comparable and s.evidence_kind == "natural_paired"
            and s.competing_plan_graph is not None and abs(s.delta or 0.0) > 1e-6
        )
        pos_delta = sum(1 for s in items if s.delta is not None and s.delta > 1e-6)
        tie_delta = sum(1 for s in items if s.delta is not None and abs(s.delta) <= 1e-6)
        neg_delta = sum(1 for s in items if s.delta is not None and s.delta < -1e-6)
        return {
            "rows": len(items),
            "unique_roots": len({s.root_id for s in items}),
            "trainable_exec_rows": exec_rows,
            "trainable_select_rows": select_rows,
            "positive_delta_rows": pos_delta,
            "tie_delta_rows": tie_delta,
            "negative_delta_rows": neg_delta,
            "conditional_rows": sum(1 for s in items if s.evidence_kind == "conditional_practice"),
        }

    split_counts = {"train": len(train_samples), "val": len(val_samples), "blind_test": len(blind_samples)}
    split_breakdown = {
        "train": _summarize_split(train_samples),
        "val": _summarize_split(val_samples),
        "blind_test": _summarize_split(blind_samples),
    }
    save_v8_checkpoint(
        args.out_ckpt,
        model,
        optimizer,
        meta={
            "input_contract": "observable-slots-v8.3",
            "rules_hash": rule_bank.rules_hash,
            "parent_rules_hash": rule_bank.rules_hash,
            "rule_namespace": "kernel_v3",
            "num_samples": len(train_samples),
            "split_counts": split_counts,
            "split_breakdown": split_breakdown,
            "history": history,
        },
    )
    ckpt_sha = hashlib.sha256(Path(args.out_ckpt).read_bytes()).hexdigest()[:16]
    print(
        json.dumps(
            {
                "checkpoint": str(args.out_ckpt),
                "ckpt_sha256": ckpt_sha,
                "rules_hash": rule_bank.rules_hash,
                "device": str(device),
                "split_counts": split_counts,
                "split_breakdown": split_breakdown,
                "final": history[-1],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
