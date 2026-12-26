"""Reshadow V8 — Persistent JSONL Student Inference Server (P0-01).

Bridges trained `ReshadowV8Model` checkpoints back into C# DeckSearch collection
and evaluation without any legacy Omega dependency.

Fails loudly (non-zero exit) if checkpoint or rule_index is missing or incompatible;
never silently falls back to random/neutral outputs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import torch
import torch.nn.functional as F

from .schema import (
    V8RuleBank,
    assert_no_hidden_leakage,
    encode_actor_state,
    encode_cursor,
    encode_legal_actions,
    encode_plan_graph,
    verify_rule_compatibility,
)
from .train_v8 import load_v8_checkpoint


def file_sha256_short(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> int:
    parser = argparse.ArgumentParser(description="Persistent JSONL inference bridge for Reshadow V8.")
    parser.add_argument("--ckpt", required=True, help="Path to V8 .pt checkpoint")
    parser.add_argument("--rule-bank", required=True, help="Path to V8 rule_index.json")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda", "auto"])
    args = parser.parse_args()

    ckpt_path = Path(args.ckpt)
    rb_path = Path(args.rule_bank)
    if not ckpt_path.is_file():
        sys.stderr.write(f"[V8-Serve] FATAL: checkpoint not found: {ckpt_path}\n")
        return 2
    if not rb_path.is_file():
        sys.stderr.write(f"[V8-Serve] FATAL: rule_index not found: {rb_path}\n")
        return 2

    device = torch.device(
        "cuda" if (args.device == "cuda" or (args.device == "auto" and torch.cuda.is_available())) else "cpu"
    )
    try:
        rule_bank = V8RuleBank.from_json(rb_path)
        model, meta = load_v8_checkpoint(ckpt_path, device=device)
        verify_rule_compatibility(rule_bank, samples=None, ckpt_meta=meta)
        model.eval()
        ckpt_sha = file_sha256_short(ckpt_path)
    except Exception as exc:
        sys.stderr.write(f"[V8-Serve] FATAL: failed to initialize model: {exc}\n")
        return 2

    # Ready handshake
    sys.stdout.write(
        json.dumps({"status": "ready", "ckpt_sha256": ckpt_sha, "rules_hash": rule_bank.rules_hash}) + "\n"
    )
    sys.stdout.flush()

    memories: Dict[str, torch.Tensor] = {}
    call_count = 0

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            cmd = str(req.get("cmd", "act"))
            if cmd == "quit":
                break
            if cmd == "clone_session":
                src = str(req.get("src_session_id", ""))
                dst = str(req.get("dst_session_id", ""))
                require_src = bool(req.get("require_src", False))
                if not dst:
                    raise ValueError("clone_session requires dst_session_id")
                src_mem = memories.get(src)
                if src_mem is not None:
                    memories[dst] = src_mem.clone().detach()
                    resp = {"ok": True, "cloned": True, "src": src, "dst": dst}
                elif require_src:
                    resp = {
                        "ok": False,
                        "cloned": False,
                        "src": src,
                        "dst": dst,
                        "error": f"missing_source_session:{src}",
                    }
                else:
                    memories.pop(dst, None)
                    resp = {"ok": True, "cloned": False, "src": src, "dst": dst}
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
                continue
            if cmd == "drop_session":
                sid = str(req.get("session_id", ""))
                existed = memories.pop(sid, None) is not None
                resp = {"ok": True, "dropped": existed, "session_id": sid}
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
                continue
            actor_state = req.get("actor_state") or {}
            assert_no_hidden_leakage(actor_state)
            global_vec, entity_feats = encode_actor_state(actor_state,rule_bank)
            global_vec = global_vec.to(device)
            entity_feats = entity_feats.to(device)

            cursor_vec = encode_cursor(req.get("cursor")).to(device)

            session_id = str(req.get("session_id", "default"))
            if req.get("reset_memory"):
                memories.pop(session_id, None)
            prev_mem: Optional[torch.Tensor] = memories.get(session_id)

            if cmd == "construct":
                legal_set = req["legal_set"]
                if not 2 <= len(legal_set) <= 256:
                    raise ValueError("construct expects a bounded main action menu")
                with torch.inference_mode():
                    state_seq, _ = model.state_encoder(global_vec[None],entity_feats[None],prev_memory=prev_mem)
                    lf = encode_legal_actions(legal_set,actor_state,rule_bank).to(device)
                    _, pair = model.public_actions(state_seq[:,0,:],lf[None],global_vec=global_vec[None],entity_feats=entity_feats[None])
                    n = len(legal_set)
                    # Neither construction nor ranking commits memory. Only act does.
                    order = pair[0].flatten().argsort(descending=True,stable=True)[:min(16,n*(n-1))]
                    proposals = [[v//n,v%n] for v in order.tolist() if v//n!=v%n]
                call_count += 1
                resp = {"ok":True, "pairs":proposals, "ckpt_sha256":ckpt_sha,"call_count":call_count}
            elif cmd == "act":
                plan = req.get("plan_graph")
                legal_set = req.get("legal_set") or []
                legal_feats = encode_legal_actions(legal_set, actor_state, rule_bank).to(device)
                with torch.inference_mode():
                    state_seq, next_mem = model.state_encoder(global_vec[None],entity_feats[None],prev_memory=prev_mem)
                    state_ctx = state_seq[:,0,:]
                    if plan:
                        nodes, ops, edges = encode_plan_graph(plan,rule_bank,actor_state=actor_state)
                        rules = model.encode_rules(rule_bank,use_cache=True)
                        _, ctx, _, _ = model.plan_decoder(nodes[None].to(device),ops[None].to(device),
                                                         rules,state_seq,edges[None].to(device))
                        logits = model.execute_policy_logits(state_ctx,ctx,cursor_vec[None],legal_feats[None])[0]
                        score = float(model.score_plan(state_ctx,ctx)[0])
                    else:
                        # No dummy graph and, critically, no accidental operator-zero
                        # attack signal. Only terminal-attributed first decisions train this head.
                        logits = model.public_actions(state_ctx,legal_feats[None],with_pairs=False,global_vec=global_vec[None],entity_feats=entity_feats[None])[0][0]
                        score = 0.0
                    probs = F.softmax(logits,dim=-1)
                    action_idx = int(torch.argmax(probs).item())
                    memories[session_id] = next_mem.detach()
                call_count += 1
                resp = {"ok":True,"action_idx":action_idx,
                        "logits":[round(float(x),6) for x in logits.tolist()],
                        "probs":[round(float(x),6) for x in probs.tolist()],
                        "score":round(score,6),"ckpt_sha256":ckpt_sha,"call_count":call_count}
            elif cmd == "rank":
                plans = req.get("plans") or []
                if not plans:raise ValueError("empty proposal batch")
                with torch.inference_mode():
                    enc = [encode_plan_graph(plan,rule_bank,actor_state=actor_state) for plan in plans]
                    m=max(len(x[0]) for x in enc)
                    b=len(plans)
                    nodes=torch.zeros(b,m,enc[0][0].shape[-1])
                    ops=torch.full((b,m),-1,dtype=torch.long)
                    edges=torch.zeros(b,m,m,enc[0][2].shape[-1])
                    pad=torch.ones(b,m,dtype=torch.bool)
                    for i,(ns,os_,es) in enumerate(enc):
                        n=len(ns)
                        nodes[i,:n]=ns
                        ops[i,:n]=os_
                        edges[i,:n,:n]=es
                        pad[i,:n]=False
                    seq,_=model.state_encoder(global_vec[None],entity_feats[None],prev_memory=prev_mem)
                    rules=model.encode_rules(rule_bank,use_cache=True)
                    _,ctx,_,_=model.plan_decoder(nodes.to(device),ops.to(device),rules,seq.expand(b,-1,-1),
                                                edges.to(device),plan_pad_mask=pad.to(device))
                    scores=[round(float(v),6) for v in model.score_plan(seq[:,0,:].expand(b,-1),ctx).tolist()]
                call_count+=1
                best_idx=max(range(len(scores)),key=scores.__getitem__)
                resp={"ok":True,"scores":scores,"best_idx":best_idx,"ckpt_sha256":ckpt_sha,"call_count":call_count}
            else:
                resp = {"ok": False, "error": f"Unknown cmd: {cmd}"}
        except Exception as exc:
            resp = {"ok": False, "error": str(exc)}

        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
