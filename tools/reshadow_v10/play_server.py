"""Persistent V10/V10.5 inference server for the Godot game client & V11 search.

Startup args:
  --checkpoint <path.pt> --graph <graph.json> --tree <tree.json> [--device auto|cpu|cuda]

Binary protocol on stdin/stdout:
  1) Server writes 8-byte magic b"RV10PLY1" to stdout when model & rule graph are loaded.
  2) Loop reading int32 cmd:
       -1 => clean exit
        1 => followed by 1 V10Live batch frame (count=1, exact V10Client._read_batch format)
             Server runs V10Model (argmax) and writes struct.pack("<if", best_opt_idx, value).
        2 => batched evaluation for V11TurnSearch:
             int32 batch_count B (1..128), followed by B consecutive count=1 frames.
             Server runs ONE batched forward pass and writes for each b in 0..B-1:
               struct.pack("<fi", value, n_opts) + n_opts * struct.pack("<ff", prob, logit).
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import torch

from tools.reshadow_v9.rule_tree import RuleProgram
from tools.reshadow_v9.schema import V9RuleGraphData
from tools.reshadow_v10.client import V10Client, collate_v10_frames
from tools.reshadow_v10.v105_wdl import load_v10_or_v105


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--graph", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--device", default="auto")
    args = p.parse_args()

    if args.device == "auto":
        dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        dev = torch.device(args.device)

    torch.set_num_threads(max(1, min(4, os.cpu_count() or 2)))

    graph = V9RuleGraphData.from_json(Path(args.graph))
    graph.program = RuleProgram.read(Path(args.tree), graph.rules_digest, len(graph.rule_to_node))
    graph = graph.to(dev)
    rule_count = int(graph.rule_to_node.numel())

    model, ck = load_v10_or_v105(args.checkpoint, dev)
    model.eval()
    with torch.inference_mode():
        remb = model._compile_rules(graph, use_cache=True)

    # Reuse V10Client's exact binary batch reader (count=1, cached_role=True, no offline telemetry)
    reader = object.__new__(V10Client)
    reader.count = 1
    reader.transport = "pipe"
    reader._reader = sys.stdin.buffer
    reader._scratch = bytearray(65536)
    reader._cached_role = True
    reader._has_telemetry = False
    reader._has_operating_telemetry = False
    reader.frames = []

    print(
        f"[play_server] READY dev={dev} rules={rule_count} ckpt={Path(args.checkpoint).name}",
        file=sys.stderr,
        flush=True,
    )

    stdout = sys.stdout.buffer
    stdout.write(b"RV10PLY1")
    stdout.flush()

    while True:
        raw_cmd = sys.stdin.buffer.read(4)
        if len(raw_cmd) < 4:
            break
        cmd = struct.unpack("<i", raw_cmd)[0]
        if cmd == -1:
            break
        if cmd == 1:
            frames = reader._read_batch()
            reader.frames = frames
            f0 = frames[0]
            n_opts = len(f0["options"])
            if n_opts <= 1:
                best_act, val = 0, 0.0
            else:
                batch = collate_v10_frames(
                    [f0], dev, rule_count=rule_count, max_recent_events=model.cfg.max_recent_events
                )
                with torch.inference_mode():
                    out = model(graph, batch, use_rule_cache=True)
                lg = out["logits"][0, :n_opts].float()
                best_act = int(lg.argmax().item())
                val = float(out["value"][0].float().item())
            stdout.write(struct.pack("<if", best_act, val))
            stdout.flush()
        elif cmd == 2:
            raw_b = sys.stdin.buffer.read(4)
            if len(raw_b) < 4:
                break
            b_cnt = struct.unpack("<i", raw_b)[0]
            if b_cnt <= 0 or b_cnt > 256:
                raise ValueError(f"Invalid V10 play_server batch_count: {b_cnt}")
            b_frames = []
            for _ in range(b_cnt):
                b_frames.append(reader._read_batch()[0])
            reader.frames = [b_frames[-1]]
            batch = collate_v10_frames(
                b_frames, dev, rule_count=rule_count, max_recent_events=model.cfg.max_recent_events
            )
            with torch.inference_mode():
                out = model(graph, batch, use_rule_cache=True)
            vals = out["value"].float().tolist()
            logits_all = out["logits"].float()
            buf = bytearray()
            for bi, fr in enumerate(b_frames):
                n_opts = len(fr["options"])
                val = float(vals[bi])
                buf += struct.pack("<fi", val, n_opts)
                if n_opts > 0:
                    lg = logits_all[bi, :n_opts]
                    probs = torch.softmax(lg, dim=-1).tolist()
                    lgs = lg.tolist()
                    for pr, lv in zip(probs, lgs):
                        buf += struct.pack("<ff", float(pr), float(lv))
            stdout.write(buf)
            stdout.flush()
        else:
            raise ValueError(f"Unknown V10 play_server cmd: {cmd}")


if __name__ == "__main__":
    main()
