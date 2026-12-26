#!/usr/bin/env python3
"""Asynchronous background benchmark evaluator for Reshadow V5.2 league runs.

Watches league_progress.jsonl for newly committed generations divisible by --eval-every
and runs CPU SIMD bare + sims=8 benchmark evaluations against genesis and peak1
at low CPU priority so the GPU self-play + training loop never stalls.
"""

import argparse
import fcntl
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def log(msg: str) -> None:
    print(f"[{utc_now()}] [bench-watcher] {msg}", flush=True)


def read_result(path: Path, field: str):
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return result if isinstance(result, dict) and result.get(field) is not None else None


def load_progress(path: Path):
    records = {}
    if not path.exists():
        return records
    for line in path.read_bytes().splitlines():
        try:
            entry = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(entry, dict) and isinstance(entry.get("gen"), int):
            records[entry["gen"]] = entry
    return records


def merge_eval_into_progress(progress_path: Path, gen: int, updates: dict) -> bool:
    lock_path = progress_path.with_suffix(".jsonl.lock")
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            if not progress_path.exists():
                return False
            lines = progress_path.read_bytes().splitlines()
            new_lines = []
            updated = False
            for raw in lines:
                if not raw.strip():
                    continue
                try:
                    entry = json.loads(raw)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    new_lines.append(raw)
                    continue
                if isinstance(entry, dict) and entry.get("gen") == gen:
                    entry.update(updates)
                    new_lines.append(json.dumps(entry, ensure_ascii=False).encode("utf-8"))
                    updated = True
                else:
                    new_lines.append(raw)
            if not updated:
                return False
            tmp_path = progress_path.with_suffix(".jsonl.tmp")
            with tmp_path.open("wb") as out:
                out.write(b"\n".join(new_lines) + b"\n")
                out.flush()
                os.fsync(out.fileno())
            os.replace(tmp_path, progress_path)
            return True
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def run_deck_bench(decksearch: Path, model: Path, opponent: Path, out_path: Path,
                   *, games: int, sims: int, workers: int, env: dict, label: str, nice_level: int,
                   opp_deck: str = ""):
    result = read_result(out_path, "avgWinRate")
    if result is None:
        temporary = out_path.with_suffix(".tmp.json")
        temporary.unlink(missing_ok=True)
        cmd = [
            "nice", "-n", str(nice_level),
            str(decksearch), "--omega-deck-bench", str(model), str(opponent), opp_deck,
            str(games), str(sims), str(workers), str(temporary),
        ]
        t0 = time.time()
        log(f"RUN {label} (workers={workers}, sims={sims}, games={games})")
        proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        dt = time.time() - t0
        if proc.returncode != 0:
            tail = "\n".join((proc.stdout or "").splitlines()[-10:])
            raise RuntimeError(f"{label} exited {proc.returncode} ({dt:.1f}s):\n{tail}")
        result = read_result(temporary, "avgWinRate")
        if result is None:
            raise RuntimeError(f"{label} produced no valid evaluation: {temporary}")
        os.replace(temporary, out_path)
        log(f"DONE {label} avg={result['avgWinRate']:.4f} ({dt:.1f}s)")
    else:
        log(f"REUSE {label} avg={result['avgWinRate']:.4f}")
    decks = result.get("decks") or {}
    return {
        "avg": result["avgWinRate"],
        "roach": decks.get("虫妖", {}).get("winRate"),
        "artifact": decks.get("造物鱼", {}).get("winRate"),
        "mix_rune": decks.get("混土增幅法", {}).get("winRate"),
    }


def run_dummy_bench(decksearch: Path, model: Path, out_path: Path,
                    *, games: int, sims: int, workers: int, env: dict, label: str, nice_level: int):
    result = read_result(out_path, "avgWinRate")
    if result is None:
        temporary = out_path.with_suffix(".tmp.json")
        temporary.unlink(missing_ok=True)
        cmd = [
            "nice", "-n", str(nice_level),
            str(decksearch), "--omega-dummy-bench", str(model),
            str(games), str(sims), str(workers), str(temporary),
        ]
        t0 = time.time()
        log(f"RUN {label} (workers={workers}, sims={sims}, games={games})")
        proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        dt = time.time() - t0
        if proc.returncode != 0:
            tail = "\n".join((proc.stdout or "").splitlines()[-10:])
            raise RuntimeError(f"{label} exited {proc.returncode} ({dt:.1f}s):\n{tail}")
        result = read_result(temporary, "avgWinRate")
        if result is None:
            raise RuntimeError(f"{label} produced no valid dummy evaluation: {temporary}")
        os.replace(temporary, out_path)
        log(f"DONE {label} avg={result['avgWinRate']:.4f} ({dt:.1f}s)")
    else:
        log(f"REUSE {label} avg={result['avgWinRate']:.4f}")
    by_dummy = {k: v.get("winRate") for k, v in (result.get("byDummy") or {}).items()}
    return {"avg": result["avgWinRate"], "by_dummy": by_dummy}


MIRROR_DECKS = {
    "bench_royal": "/workspace/reshadow_v5/game/decks/benchmarks/benchmark_royal.deck.json",
    "mid_royal": "/workspace/reshadow_v5/game/decks/ladder-sv2-01/9c5fa326.deck.json",
    "mix_rune": "/workspace/reshadow_v5/game/decks/ladder-sv2-01/667c5fa0.deck.json",
}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--decksearch-bin", type=Path, required=True)
    p.add_argument("--benchmark-rnet", type=Path, required=True)
    p.add_argument("--eval-every", type=int, default=5)
    p.add_argument("--genesis-sims8-every", type=int, default=10)
    p.add_argument("--disable-genesis", action="store_true", help="Skip both bare and sims=8 evaluations against genesis.rnet")
    p.add_argument("--mirror-every", type=int, default=10, help="Run 4-item self-play mirror benchmark every N gens (0=off)")
    p.add_argument("--mirror-games", type=int, default=8, help="Games per deck for mirror benchmark")
    p.add_argument("--dummy-bench-every", type=int, default=0, help="Run 6-archetype dummy benchmark every N gens (0=off)")
    p.add_argument("--dummy-games", type=int, default=4, help="Games per (deck, dummy) pair for dummy benchmark")
    p.add_argument("--eval-games-per-deck", type=int, default=16)
    p.add_argument("--workers", type=int, default=14)
    p.add_argument("--nice", type=int, default=10)
    p.add_argument("--poll-sec", type=int, default=15)
    args = p.parse_args()

    work = args.work_dir.resolve()
    progress_path = work / "league_progress.jsonl"
    genesis_rnet = work / "genesis.rnet"
    bench_rnet = args.benchmark_rnet.resolve()
    decksearch = args.decksearch_bin.resolve()

    env = os.environ.copy()
    env["OMEGA_PREFER_SIMD"] = "1"
    env["OMEGA_USE_CUDA"] = "0"
    env.setdefault("OMP_NUM_THREADS", "1")

    log(f"Started PID={os.getpid()} work={work} eval_every={args.eval_every} workers={args.workers} nice={args.nice}")

    while True:
        try:
            records = load_progress(progress_path)
            pending = []
            for gen, entry in sorted(records.items()):
                if gen <= 0 or (args.eval_every > 0 and gen % args.eval_every != 0):
                    continue
                model = work / f"gen{gen:03d}.rnet"
                if not model.exists():
                    continue
                need_gen_sims8 = (not args.disable_genesis) and (args.genesis_sims8_every > 0 and gen % args.genesis_sims8_every == 0)
                need_mirror = (args.mirror_every > 0 and gen % args.mirror_every == 0)
                need_dummy = (args.dummy_bench_every > 0 and gen % args.dummy_bench_every == 0)
                needed_keys = ["vs_bench_bare", "vs_bench_sims8"]
                if not args.disable_genesis:
                    needed_keys.append("eval_bare")
                if need_gen_sims8:
                    needed_keys.append("eval_sims8")
                if need_mirror:
                    needed_keys.extend(["mirror_bare", "mirror_sims8"])
                if need_dummy:
                    needed_keys.extend(["dummy_bare", "dummy_sims8"])
                if any(entry.get(k) is None or (isinstance(entry.get(k), dict) and not entry.get(k)) for k in needed_keys):
                    pending.append((gen, model, entry))

            if pending:
                # Prioritize the latest pending generation first so fresh milestones appear ASAP.
                gen, model, entry = pending[-1]
                log(f"Evaluating gen{gen:03d} (pending={len(pending)})")
                updates = {}
                tasks = [
                    ("vs_bench_bare", bench_rnet, work / f"eval_gen{gen:03d}_vs_bench_bare.json", 0, f"gen{gen:03d}-bench-bare"),
                    ("vs_bench_sims8", bench_rnet, work / f"eval_gen{gen:03d}_vs_bench_sims8.json", 8, f"gen{gen:03d}-bench-sims8"),
                ]
                if not args.disable_genesis:
                    tasks.insert(1, ("eval_bare", genesis_rnet, work / f"eval_gen{gen:03d}_bare.json", 0, f"gen{gen:03d}-eval-bare"))
                if (not args.disable_genesis) and args.genesis_sims8_every > 0 and gen % args.genesis_sims8_every == 0:
                    tasks.append(("eval_sims8", genesis_rnet, work / f"eval_gen{gen:03d}_sims8.json", 8, f"gen{gen:03d}-eval-sims8"))
                for key, opponent, out_path, sims, label in tasks:
                    if not opponent.exists():
                        continue
                    if entry.get(key, {}).get("avg") is not None:
                        continue
                    updates[key] = run_deck_bench(
                        decksearch, model, opponent, out_path,
                        games=args.eval_games_per_deck, sims=sims,
                        workers=args.workers, env=env, label=label, nice_level=args.nice,
                    )
                    # Commit incremental updates after bare & after each sims8 so monitor & acceptance see results promptly.
                    if updates:
                        merge_eval_into_progress(progress_path, gen, updates)

                # V5.3 4-item "照妖镜" self-play mirror benchmarks (sims=0 and sims=8 strictly separated)
                if args.mirror_every > 0 and gen % args.mirror_every == 0:
                    for key, sims, sfx in (("mirror_bare", 0, "bare"), ("mirror_sims8", 8, "sims8")):
                        if entry.get(key) is not None and entry.get(key).get("vs_bench_royal_avg") is not None:
                            continue
                        r_br = run_deck_bench(
                            decksearch, model, model, work / f"eval_gen{gen:03d}_mirror_benchroyal_{sfx}.json",
                            games=args.mirror_games, sims=sims, workers=args.workers, env=env,
                            label=f"gen{gen:03d}-mirror-benchroyal-{sfx}", nice_level=args.nice,
                            opp_deck=MIRROR_DECKS["bench_royal"],
                        )
                        r_mr = run_deck_bench(
                            decksearch, model, model, work / f"eval_gen{gen:03d}_mirror_midroyal_{sfx}.json",
                            games=args.mirror_games, sims=sims, workers=args.workers, env=env,
                            label=f"gen{gen:03d}-mirror-midroyal-{sfx}", nice_level=args.nice,
                            opp_deck=MIRROR_DECKS["mid_royal"],
                        )
                        r_xr = run_deck_bench(
                            decksearch, model, model, work / f"eval_gen{gen:03d}_mirror_mixrune_{sfx}.json",
                            games=args.mirror_games, sims=sims, workers=args.workers, env=env,
                            label=f"gen{gen:03d}-mirror-mixrune-{sfx}", nice_level=args.nice,
                            opp_deck=MIRROR_DECKS["mix_rune"],
                        )
                        updates[key] = {
                            "vs_bench_royal_avg": r_br["avg"],
                            "mix_rune_vs_mid_royal": r_mr["mix_rune"],
                            "artifact_vs_mid_royal": r_mr["artifact"],
                            "roach_vs_mix_rune": r_xr["roach"],
                        }
                        merge_eval_into_progress(progress_path, gen, updates)

                # Optional V5.3 6-archetype dummy benchmark (sims=0 and sims=8 strictly separated)
                if args.dummy_bench_every > 0 and gen % args.dummy_bench_every == 0:
                    for key, sims, sfx in (("dummy_bare", 0, "bare"), ("dummy_sims8", 8, "sims8")):
                        if entry.get(key) is not None and entry.get(key).get("avg") is not None:
                            continue
                        updates[key] = run_dummy_bench(
                            decksearch, model, work / f"eval_gen{gen:03d}_dummy_{sfx}.json",
                            games=args.dummy_games, sims=sims, workers=args.workers, env=env,
                            label=f"gen{gen:03d}-dummy-{sfx}", nice_level=args.nice,
                        )
                        merge_eval_into_progress(progress_path, gen, updates)

                log(f"Completed async benchmark suite for gen{gen:03d}: {json.dumps(updates, ensure_ascii=False)}")
                continue
        except Exception as exc:
            log(f"ERROR in loop: {exc}")
        time.sleep(args.poll_sec)


if __name__ == "__main__":
    main()
