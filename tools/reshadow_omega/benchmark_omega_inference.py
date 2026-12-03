"""Replay frozen trajectory observations through the actual daemon wire protocol."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import statistics
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np

from omega_core import MAX_ACTIONS, MAX_TOKENS, recv_exact
from train_omega import build_traj_dtype, load_trajectory_splits


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay(args, graphs, payloads, cards, mode=0, compact=False):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    environment = dict(os.environ, OMEGA_CUDA_GRAPHS="1" if graphs else "0",
                       OMEGA_COMPACT_HIDDEN_SLOTS="1" if compact else "0")
    command = [sys.executable, str(Path(__file__).with_name("omega_core.py")),
               "--mode", "daemon", "--ast-bank", args.ast_bank,
               "--ckpt", args.checkpoint, "--port", str(port), "--fp16"]
    result, outputs = [], []
    with tempfile.TemporaryFile(mode="w+") as log:
        process = subprocess.Popen(command, env=environment, stdin=subprocess.PIPE, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 120
            while True:
                log.seek(0)
                status = log.read()
                if "READY port=" in status:
                    break
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Daemon failed to become ready\n" + status[-4000:])
                time.sleep(0.1)
            with socket.create_connection(("127.0.0.1", port), timeout=60) as connection:
                for batch, payload in payloads:
                    request = struct.pack("<iii", 0x4F4D4732 + mode, batch, cards) + payload
                    count = batch * (3 if mode == 1 else MAX_ACTIONS if mode == 2 else 3 + MAX_ACTIONS + cards + 2 * MAX_TOKENS)

                    def infer():
                        started = time.perf_counter()
                        connection.sendall(request)
                        response = recv_exact(connection, 4 + count * 4)
                        elapsed = time.perf_counter() - started
                        if response is None or struct.unpack_from("<i", response)[0] != batch:
                            log.seek(0)
                            raise RuntimeError("Invalid daemon response\n" + log.read()[-6000:])
                        return elapsed, np.frombuffer(response, dtype="<f4", offset=4).copy()

                    cold, _ = infer()
                    for _ in range(3):
                        infer()
                    durations = []
                    for _ in range(args.repeats):
                        elapsed, output = infer()
                        durations.append(elapsed)
                    if not np.isfinite(output).all():
                        raise ValueError("Nonfinite predictions")
                    outputs.append(output)
                    result.append(dict(batch=batch, coldSeconds=cold,
                                       p50Ms=1000 * statistics.median(durations),
                                       p95Ms=1000 * float(np.quantile(durations, .95)),
                                       wallItemsPerSecond=batch * len(durations) / sum(durations)))
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            process.stdin.close()
    return result, outputs


def main(args):
    if args.repeats < 1 or not args.batches or min(args.batches) < 1:
        raise ValueError("Positive batches and repeat count required")
    cards = len(json.loads(Path(args.ast_bank).read_text(encoding="utf-8"))["cards"])
    dtype = build_traj_dtype(cards)
    fields = ["card_idx", "pad_mask", "feats", "own_bag", "opp_bag", "opp_clan", "act_cnt",
              "act_kind", "act_src", "act_dst", "act_feats", "legal_mask"]
    wire_dtype = np.dtype([(field, dtype.fields[field][0]) for field in fields])
    if args.capture_directory:
        directory = Path(args.capture_directory)
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        if (manifest["cards"] != cards or manifest["astSha256"] != digest(args.ast_bank)
                or manifest["checkpointSha256"] != digest(args.checkpoint)):
            raise ValueError("Captured observations belong to another rule bank or checkpoint")
        captures = []
        for path in sorted(directory.glob("*.bin")):
            content = path.read_bytes()
            magic, count, vocabulary = struct.unpack_from("<iii", content)
            if magic not in (0x4F4D4732, 0x4F4D4733, 0x4F4D4734) or vocabulary != cards or len(content) != 12 + count * wire_dtype.itemsize:
                raise ValueError(f"Corrupt capture {path}")
            captures.append(np.frombuffer(content, dtype=wire_dtype, offset=12).copy())
        if not captures:
            raise ValueError("No complete captured observations")
        rows = np.concatenate(captures)
    else:
        train, validation, _, _ = load_trajectory_splits([args.trajectory], dtype)
        rows = np.concatenate((train, validation))
    payloads = []
    for batch in args.batches:
        wire = np.empty(batch, dtype=wire_dtype)
        selected = rows[np.arange(batch) % len(rows)]
        for field in fields:
            wire[field] = selected[field]
        payloads.append((batch, wire.tobytes()))
    eager, eager_outputs = replay(args, False, payloads, cards)
    graphs, graph_outputs = replay(args, True, payloads, cards)
    comparisons = []
    for (batch, _), original, captured in zip(payloads, eager_outputs, graph_outputs):
        comparisons.append(dict(batch=batch, maxAbsoluteDifference=float(np.max(np.abs(original - captured))),
                                equivalent=bool(np.allclose(original, captured, atol=.002, rtol=.002))))
    report = dict(protocol="real-observation-daemon-replay-v1", cards=cards, observations=len(rows),
                  repeats=args.repeats, astSha256=digest(args.ast_bank), checkpointSha256=digest(args.checkpoint),
                  trajectorySha256=None if args.trajectory is None else digest(args.trajectory),
                  observationSha256=hashlib.sha256(b"".join(data for _, data in payloads)).hexdigest(),
                  sourceSha256=digest(Path(__file__).with_name("omega_core.py")),
                  eager=eager, graphs=graphs, comparisons=comparisons)
    if args.conditional:
        report["conditional"] = []
        for mode, compact in ((0, True), (1, False), (1, True), (2, True)):
            timings, outputs = replay(args, True, payloads, cards, mode, compact)
            checks = []
            for (batch, _), reference, actual in zip(payloads, graph_outputs, outputs):
                reference = reference.reshape(batch, -1)
                if mode == 1:
                    reference = reference[:, :3]
                elif mode == 2:
                    reference = reference[:, 3:3 + MAX_ACTIONS]
                actual = actual.reshape(reference.shape)
                checks.append(dict(batch=batch, maxAbsoluteDifference=float(np.max(np.abs(reference - actual))),
                                   equivalent=bool(np.allclose(reference, actual, atol=.002, rtol=.002))))
            report["conditional"].append(dict(mode=mode, compact=compact, timings=timings, comparisons=checks))
            if not all(row["equivalent"] for row in checks):
                raise RuntimeError(f"Conditional output mismatch, mode {mode}, compact {compact}: {checks}")
    Path(args.output).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report), flush=True)
    if not all(row["equivalent"] for row in comparisons):
        raise RuntimeError("CUDA graph predictions differ from eager predictions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ast-bank", required=True)
    parser.add_argument("--checkpoint", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--trajectory")
    source.add_argument("--capture-directory")
    parser.add_argument("--output", required=True)
    parser.add_argument("--batches", nargs="+", type=int, default=[1, 8, 32, 128])
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--conditional", action="store_true")
    main(parser.parse_args())
