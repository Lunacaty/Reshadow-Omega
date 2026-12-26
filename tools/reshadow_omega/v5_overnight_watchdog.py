#!/usr/bin/env python3
"""Unattended overnight cloud watchdog for Reshadow V5.2 league training."""
import argparse
import json
import math
import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

WORK_DIR = Path("/workspace/reshadow_v5/runs/league_v5p1_d192")
LEAGUE_SCRIPT = Path("/workspace/reshadow_v5/tools/reshadow_omega_v52/run_v5_league.py")
MONITOR_SCRIPT = Path("/workspace/reshadow_v5/tools/reshadow_omega/v5_monitor_server.py")
ACCEPTANCE_SCRIPT = Path("/workspace/reshadow_v5/runs/v5_takeover_verification/watch_v5_acceptance.py")
BENCH_WATCHER_SCRIPT = Path("/workspace/reshadow_v5/tools/reshadow_omega_v52/watch_v5_bench.py")
BENCH_WATCHER_LOG = WORK_DIR / "bench_watcher.log"
BIN_CUDA = Path("/workspace/reshadow_v5/tools/decksearch/bin_cuda_k4/DeckSearch")
BIN_CPU = Path("/workspace/reshadow_v5/tools/decksearch/bin_choice/DeckSearch")
BIN_TERMINAL = Path("/workspace/reshadow_v5/tools/decksearch/bin_terminal/DeckSearch")
AST_BANK = Path("/workspace/reshadow_v5/tools/decksearch/models/adapted_43d39ed55785_ast.json")
BENCH_RNET = Path("/workspace/reshadow_v5/benchmarks/peak1.rnet")
PYTHON_BIN = "/venv/main/bin/python"

PROGRESS_JSONL = WORK_DIR / "league_progress.jsonl"
LEAGUE_LOG = WORK_DIR / "league.log"
WATCHDOG_LOG = WORK_DIR / "watchdog.log"
STATUS_JSON = WORK_DIR / "watchdog_status.json"
ACCEPTANCE_LOG = WORK_DIR / "acceptance_watch.log"
MONITOR_LOG = WORK_DIR / "monitor_server.log"


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def log(msg: str) -> None:
    line = f"[{utc_now()}] [watchdog] {msg}\n"
    try:
        with open(WATCHDOG_LOG, "a", encoding="utf-8") as f:
            f.write(line)
    except Exception:
        pass
    print(line, end="", flush=True)


def read_latest_progress():
    if not PROGRESS_JSONL.is_file():
        return 0, None
    last_entry = None
    max_gen = 0
    try:
        with open(PROGRESS_JSONL, "r", encoding="utf-8") as f:
            for raw in f:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                    g = int(obj.get("gen", 0))
                    if g >= max_gen:
                        max_gen = g
                        last_entry = obj
                except Exception:
                    continue
    except Exception:
        pass
    return max_gen, last_entry


def has_nan_metrics(entry) -> str:
    if not isinstance(entry, dict):
        return ""
    tr = entry.get("train") or {}
    for k in ("valPol", "valWdl", "valBel"):
        v = tr.get(k)
        if v is None:
            continue
        try:
            fv = float(v)
            if not math.isfinite(fv):
                return f"{k}={v}"
        except Exception:
            return f"{k}={v}"
    return ""


def find_pids(pattern: str):
    try:
        out = subprocess.check_output(["pgrep", "-f", pattern], text=True, stderr=subprocess.DEVNULL)
        my_pid = os.getpid()
        return [int(x) for x in out.split() if x.isdigit() and int(x) != my_pid]
    except subprocess.CalledProcessError:
        return []
    except Exception:
        return []


def kill_pids(pids, label: str):
    if not pids:
        return
    log(f"Stopping {label} PIDs: {pids}")
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except Exception as e:
            log(f"SIGTERM {pid} error: {e}")
    time.sleep(3)
    for pid in pids:
        try:
            os.kill(pid, 0)
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except Exception:
            pass


def cleanup_league_tree():
    kill_pids(find_pids("run_v5_league.py"), "run_v5_league.py")
    kill_pids(find_pids("DeckSearch --omega-collect-gumbel"), "DeckSearch-collect")
    kill_pids(find_pids("omega_core.py --cuda-server"), "omega_cuda_server")
    kill_pids(find_pids("watch_v5_acceptance.py"), "watch_v5_acceptance.py")


def ensure_monitor_alive():
    if find_pids("v5_monitor_server.py"):
        return
    log("v5_monitor_server.py not running; relaunching on 127.0.0.1:8080")
    with open(MONITOR_LOG, "a", encoding="utf-8") as mf:
        subprocess.Popen(
            [PYTHON_BIN, "-u", str(MONITOR_SCRIPT), "--work-dir", str(WORK_DIR), "--host", "127.0.0.1", "--port", "8080"],
            stdout=mf, stderr=subprocess.STDOUT, start_new_session=True,
        )


def ensure_bench_watcher_alive():
    if find_pids("watch_v5_bench.py") or not BENCH_WATCHER_SCRIPT.is_file():
        return
    log("watch_v5_bench.py not running; launching async benchmark watcher (workers=14, nice=10)")
    with open(BENCH_WATCHER_LOG, "a", encoding="utf-8") as bf:
        p = subprocess.Popen(
            [
                PYTHON_BIN, "-u", str(BENCH_WATCHER_SCRIPT),
                "--work-dir", str(WORK_DIR),
                "--decksearch-bin", str(BIN_CUDA),
                "--benchmark-rnet", str(BENCH_RNET),
                "--eval-every", "5",
                "--eval-games-per-deck", "16",
                "--workers", "6",
                "--nice", "15",
            ],
            stdout=bf, stderr=subprocess.STDOUT, cwd="/workspace/reshadow_v5", start_new_session=True,
        )
    log(f"Launched watch_v5_bench.py PID={p.pid}")


def launch_acceptance(league_pid: int):
    kill_pids(find_pids("watch_v5_acceptance.py"), "old watch_v5_acceptance.py")
    if not ACCEPTANCE_SCRIPT.is_file():
        return
    with open(ACCEPTANCE_LOG, "a", encoding="utf-8") as af:
        p = subprocess.Popen(
            [
                PYTHON_BIN, "-u", str(ACCEPTANCE_SCRIPT),
                "--run-dir", str(WORK_DIR),
                "--engine", str(BIN_TERMINAL),
                "--ast-bank", str(AST_BANK),
                "--league-pid", str(league_pid),
            ],
            stdout=af, stderr=subprocess.STDOUT, cwd="/workspace/reshadow_v5", start_new_session=True,
        )
    log(f"Launched watch_v5_acceptance.py PID={p.pid} tracking league PID={league_pid}")


def launch_league(mode: str) -> int:
    use_cuda = (mode == "cuda")
    deck_bin = BIN_CUDA if use_cuda else BIN_CPU
    workers = 32 if use_cuda else 24

    env = os.environ.copy()
    env["OMEGA_PYTHON"] = PYTHON_BIN
    if use_cuda:
        env["OMEGA_USE_CUDA"] = "1"
        env["OMEGA_PREFER_SIMD"] = "0"
        env["OMEGA_CUDA_WAIT_US"] = "2000"
        env["OMEGA_CUDA_PIPELINES"] = "2"
    else:
        env["OMEGA_USE_CUDA"] = "0"
        env["OMEGA_PREFER_SIMD"] = "1"
        env.pop("OMEGA_CUDA_WAIT_US", None)
        env.pop("OMEGA_CUDA_PIPELINES", None)

    cmd = [
        PYTHON_BIN, "-u", str(LEAGUE_SCRIPT),
        "--mode", "league",
        "--work-dir", str(WORK_DIR),
        "--decksearch-bin", str(deck_bin),
        "--ast-bank", str(AST_BANK),
        "--benchmark-rnet", str(BENCH_RNET),
        "--d-model", "192",
        "--n-heads", "6",
        "--n-layers", "4",
        "--pol-heads", "4",
        "--workers", str(workers),
        "--gens", "200",
        "--games-per-gen", "256",
        "--sims", "4",
        "--sims-ramp-gen", "26",
        "--epochs", "1",
        "--window-gens", "8",
        "--batch-size", "512",
        "--lr", "0.0003",
        "--focus-decks", "虫妖,造物鱼",
        "--focus-weight-pct", "45",
        "--eval-every", "5",
        "--eval-games-per-deck", "16",
        "--async-eval",
        "--learn-choice-policy",
        "--value-surprise-mix", "0.35",
        "--pol-prior-scale", "0.25",
        "--bootstrap-mask-prob", "0.0",
        "--head-diversity-kl", "0.03",
        "--wdl-dropout", "0.25",
        "--wdl-weight-decay", "0.01",
        "--ema-decay", "0.98",
        "--terminal-resource-beam",
    ]
    with open(LEAGUE_LOG, "a", encoding="utf-8") as lf:
        lf.write(f"\n[{utc_now()}] [watchdog] Launching league in mode={mode} workers={workers} bin={deck_bin}\n")
        lf.flush()
        proc = subprocess.Popen(cmd, cwd="/workspace/reshadow_v5", env=env, stdout=lf, stderr=subprocess.STDOUT, start_new_session=True)
    log(f"Launched run_v5_league.py PID={proc.pid} mode={mode} workers={workers} bin={deck_bin}")
    launch_acceptance(proc.pid)
    return proc.pid


def newest_activity_age_sec() -> float:
    now = time.time()
    best_mtime = 0.0
    for p in (LEAGUE_LOG, PROGRESS_JSONL):
        try:
            if p.exists():
                best_mtime = max(best_mtime, p.stat().st_mtime)
        except Exception:
            pass
    try:
        for d in WORK_DIR.glob("gen*.otraj.episodes"):
            if d.is_dir():
                best_mtime = max(best_mtime, d.stat().st_mtime)
    except Exception:
        pass
    if best_mtime <= 0.0:
        return 0.0
    return max(0.0, now - best_mtime)


def write_status(state: dict):
    try:
        tmp = STATUS_JSON.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, STATUS_JSON)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cutover-after-gen", type=int, default=0,
                    help="Wait until this generation is committed, then cut over to CUDA mode.")
    ap.add_argument("--initial-mode", choices=["cuda", "cpu_fallback"], default="cuda")
    ap.add_argument("--poll-sec", type=int, default=60)
    ap.add_argument("--stall-sec", type=int, default=2700)
    args = ap.parse_args()

    mode = args.initial_mode
    cutover_done = (args.cutover_after_gen <= 0)
    restarts = 0
    consecutive_same_gen_fails = 0
    last_launch_gen = -1
    circuit_open_reason = ""
    last_event = "started"

    log(f"Watchdog started (PID={os.getpid()}, initial_mode={mode}, cutover_after_gen={args.cutover_after_gen})")

    while True:
        try:
            ensure_monitor_alive()
            ensure_bench_watcher_alive()
            latest_gen, latest_entry = read_latest_progress()

            nan_bad = has_nan_metrics(latest_entry)
            if nan_bad:
                if not circuit_open_reason:
                    circuit_open_reason = f"NaN/Inf metric detected at gen {latest_gen}: {nan_bad}"
                    log(f"CIRCUIT_BREAKER: {circuit_open_reason}; halting auto-restarts.")
                    last_event = circuit_open_reason
                write_status({
                    "updated_at": utc_now(), "watchdog_pid": os.getpid(),
                    "mode": mode, "cutover_done": cutover_done,
                    "latest_gen": latest_gen, "league_pids": find_pids("run_v5_league.py"),
                    "restarts": restarts, "circuit_open": circuit_open_reason, "last_event": last_event,
                })
                time.sleep(args.poll_sec)
                continue

            if not cutover_done:
                if latest_gen >= args.cutover_after_gen:
                    log(f"Gen {latest_gen} committed (>= {args.cutover_after_gen})! Executing All-Heads CUDA cutover now.")
                    cleanup_league_tree()
                    time.sleep(2)
                    launch_league(mode)
                    last_launch_gen = latest_gen
                    restarts += 1
                    cutover_done = True
                    last_event = f"cutover_to_{mode}_after_gen_{latest_gen}"
                else:
                    lpids = find_pids("run_v5_league.py")
                    if not lpids:
                        log(f"Existing league exited before gen {args.cutover_after_gen} (latest={latest_gen}); starting directly in {mode}")
                        cleanup_league_tree()
                        launch_league(mode)
                        last_launch_gen = latest_gen
                        restarts += 1
                        cutover_done = True
                        last_event = f"early_cutover_to_{mode}_at_gen_{latest_gen}"
                    write_status({
                        "updated_at": utc_now(), "watchdog_pid": os.getpid(),
                        "mode": f"waiting_cutover_after_gen_{args.cutover_after_gen}",
                        "cutover_done": cutover_done, "latest_gen": latest_gen,
                        "league_pids": find_pids("run_v5_league.py"),
                        "restarts": restarts, "circuit_open": "", "last_event": last_event,
                    })
                    time.sleep(10)
                    continue

            if latest_gen >= 200:
                log("Target gen 200 reached! Watchdog exiting cleanly.")
                write_status({
                    "updated_at": utc_now(), "watchdog_pid": os.getpid(),
                    "mode": mode, "cutover_done": True, "latest_gen": latest_gen,
                    "league_pids": find_pids("run_v5_league.py"), "restarts": restarts,
                    "circuit_open": "", "last_event": "completed_gen_200",
                })
                break

            lpids = find_pids("run_v5_league.py")
            if lpids:
                age = newest_activity_age_sec()
                if age > args.stall_sec:
                    log(f"STALL_DETECTED: no log/episode activity for {age:.0f}s (> {args.stall_sec}s); restarting.")
                    cleanup_league_tree()
                    lpids = []
                    last_event = f"stall_restart_at_gen_{latest_gen}"
                else:
                    if latest_gen > last_launch_gen and last_launch_gen >= 0:
                        consecutive_same_gen_fails = 0
                        last_launch_gen = latest_gen

            if not lpids and not circuit_open_reason:
                if latest_gen <= last_launch_gen:
                    consecutive_same_gen_fails += 1
                else:
                    consecutive_same_gen_fails = 0

                if mode == "cuda" and consecutive_same_gen_fails >= 2:
                    log(f"CUDA mode failed {consecutive_same_gen_fails} times at gen {latest_gen}; AUTO-FALLBACK to cpu_fallback!")
                    mode = "cpu_fallback"
                    consecutive_same_gen_fails = 0
                    last_event = f"auto_fallback_cpu_at_gen_{latest_gen}"
                elif mode == "cpu_fallback" and consecutive_same_gen_fails >= 4:
                    circuit_open_reason = f"cpu_fallback failed {consecutive_same_gen_fails} times at gen {latest_gen}"
                    log(f"CIRCUIT_BREAKER: {circuit_open_reason}")
                    last_event = circuit_open_reason

                if not circuit_open_reason:
                    cleanup_league_tree()
                    launch_league(mode)
                    last_launch_gen = latest_gen
                    restarts += 1
                    last_event = f"restarted_{mode}_at_gen_{latest_gen}"

            write_status({
                "updated_at": utc_now(), "watchdog_pid": os.getpid(),
                "mode": mode, "cutover_done": cutover_done,
                "latest_gen": latest_gen, "league_pids": find_pids("run_v5_league.py"),
                "restarts": restarts, "consecutive_same_gen_fails": consecutive_same_gen_fails,
                "activity_age_sec": round(newest_activity_age_sec(), 1),
                "circuit_open": circuit_open_reason, "last_event": last_event,
            })
        except Exception as e:
            log(f"Watchdog loop error: {e}")

        time.sleep(args.poll_sec)


if __name__ == "__main__":
    main()
