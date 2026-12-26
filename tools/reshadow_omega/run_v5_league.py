"""Reshadow V5 + Phase 1 Single-Line GPU League Driver (36-core C# SIMD + CUDA GPU)."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
import numpy as np
import torch
from filelock import FileLock

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from omega_core import ReshadowOmegaModel, load_compatible_state_dict  # noqa: E402
from train_omega import build_traj_dtype, load_trajectory_splits  # noqa: E402


def run_cmd(cmd, *, env=None, cwd=None, label="cmd"):
    t0 = time.time()
    print(f"[{label}] RUN: {' '.join(str(x) for x in cmd)}", flush=True)
    proc = subprocess.run(cmd, env=env, cwd=cwd)
    dt = time.time() - t0
    print(f"[{label}] EXIT={proc.returncode} ({dt:.1f}s)", flush=True)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {proc.returncode}")
    return dt


def ensure_genesis(ast_bank_path: Path, genesis_pt: Path, genesis_rnet: Path,
                   d_model: int, n_heads: int, n_layers: int, pol_heads: int, seed: int,
                   init_from_ckpt: str = "", pol_prior_scale: float = 0.0, wdl_prior_scale: float = 0.0):
    if genesis_pt.exists() and genesis_rnet.exists():
        print(f"[genesis] Reusing existing {genesis_pt} / {genesis_rnet}", flush=True)
        return
    torch.manual_seed(seed)
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        bank = json.load(f)
    model = ReshadowOmegaModel(
        bank, d_model=d_model, n_heads=n_heads, n_layers=n_layers,
        arch_version=5, pol_heads=pol_heads,
    )
    if init_from_ckpt and Path(init_from_ckpt).is_file():
        load_compatible_state_dict(model, str(init_from_ckpt), bank, torch.device("cpu"))
        print(f"[genesis] Warm-started from {init_from_ckpt}", flush=True)
    if pol_prior_scale > 0.0 and pol_heads > 1:
        inited = model.init_pol_prior(pol_prior_scale, seed=20261210)
        print(f"[genesis] pol_prior_scale={pol_prior_scale} (newly_inited={inited}, max={model.pol_prior_weight.abs().max().item():.4f})", flush=True)
    if wdl_prior_scale > 0.0 and pol_heads > 1:
        inited = model.init_wdl_prior(wdl_prior_scale, seed=20261211)
        assert model.wdl_prior_w2.abs().max().item() > 0.0, "genesis wdl_prior_w2 failed to init"
        print(f"[genesis] wdl_prior_scale={wdl_prior_scale} (newly_inited={inited}, max={model.wdl_prior_w2.abs().max().item():.4f})", flush=True)
    genesis_pt.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), genesis_pt)
    model.export_rnet(str(genesis_rnet))
    print(f"[genesis] Created V5+Phase1 model (d={d_model}, H={n_heads}, L={n_layers}, K={pol_heads}) -> {genesis_rnet}", flush=True)


def select_wide_history_pool(hist_rnets, current_rnet, wide: bool = False):
    candidates = [r for r in hist_rnets if r != current_rnet and r.exists()]
    if not candidates:
        return []
    if not wide or len(candidates) <= 6:
        return [str(r) for r in candidates[-6:]]
    # Wide-span PFSP pool: 4 most recent + up to 8 evenly spaced across full history (prevents cyclic forgetting)
    recent = candidates[-4:]
    older = candidates[:-4]
    if len(older) <= 8:
        chosen = older + recent
    else:
        idxs = np.linspace(0, len(older) - 1, 8).round().astype(int).tolist()
        seen = set()
        spaced = []
        for idx in idxs:
            if idx not in seen:
                seen.add(idx)
                spaced.append(older[idx])
        chosen = spaced + recent
    return [str(r) for r in chosen]


def mine_elite_episodes(gen_traj: Path, elite_path: Path, num_cards: int,
                        max_episodes: int = 300, max_add_per_gen: int = 32) -> int:
    """100% generic positive-surprise elite episode miner (deck-agnostic, pure OTRAJ010)."""
    if max_episodes <= 0 or not gen_traj.is_file():
        return 0
    dtype = build_traj_dtype(num_cards)
    itemsize = dtype.itemsize
    magic = b"OTRAJ010"

    def _read_raw_episodes(path: Path):
        eps = []
        if not path.is_file() or path.stat().st_size < 8:
            return eps
        with path.open("rb") as f:
            ver = f.read(8)
            if ver != magic:
                return eps
            while hdr := f.read(12):
                if len(hdr) != 12:
                    break
                ep_id, cnt = struct.unpack("<qi", hdr)
                raw = f.read(cnt * itemsize)
                if len(raw) != cnt * itemsize:
                    break
                digest = hashlib.blake2s(raw, digest_size=16).digest()
                eps.append((digest, ep_id, cnt, raw))
        return eps

    new_eps = _read_raw_episodes(gen_traj)
    if not new_eps:
        return 0

    # Group by anonymous own_bag signature to compute batch-empirical win rate (zero deck-name knowledge)
    sig_stats = {}
    parsed = []
    for digest, ep_id, cnt, raw in new_eps:
        rows = np.frombuffer(raw, dtype=dtype)
        valid = (rows["phase_flag"] & 8) == 0
        if not valid.any():
            continue
        vrows = rows[valid]
        win_frac = float((vrows["wdl"] == 2).mean())
        is_win = win_frac >= 0.5
        sig = hashlib.blake2s(vrows[0]["own_bag"].tobytes(), digest_size=8).digest()
        w_cnt, t_cnt = sig_stats.get(sig, (0, 0))
        sig_stats[sig] = (w_cnt + (1 if is_win else 0), t_cnt + 1)
        max_turn = float(vrows["feats"][:, 0, 1].max() * 10.0)
        has_lethal = bool((((vrows["phase_flag"] >> 4) & 7) == 6).any())
        parsed.append((digest, ep_id, cnt, raw, is_win, sig, max_turn, has_lethal))

    scored_wins = []
    for digest, ep_id, cnt, raw, is_win, sig, max_turn, has_lethal in parsed:
        if not is_win or cnt < 6:
            continue
        w_cnt, t_cnt = sig_stats[sig]
        emp_wr = w_cnt / max(1, t_cnt)
        # Higher score for beating the odds (low empirical win rate), reaching deeper strategic turns, or lethal finds
        surprise_score = (1.0 - emp_wr) + 0.025 * min(max_turn, 12.0) + (0.15 if has_lethal else 0.0)
        scored_wins.append((surprise_score, digest, ep_id, cnt, raw))

    if not scored_wins:
        return 0

    scored_wins.sort(key=lambda x: x[0], reverse=True)
    to_add = scored_wins[:max_add_per_gen]

    existing = _read_raw_episodes(elite_path)
    seen_digests = {d for d, _, _, _ in existing}
    seen_ids = {eid for _, eid, _, _ in existing}
    added = 0
    for _, digest, ep_id, cnt, raw in to_add:
        if digest in seen_digests:
            continue
        # Ensure globally unique episode ID inside elite_pool.otraj
        unique_id = ep_id
        while unique_id in seen_ids:
            unique_id += 1
        existing.append((digest, unique_id, cnt, raw))
        seen_digests.add(digest)
        seen_ids.add(unique_id)
        added += 1

    if len(existing) > max_episodes:
        existing = existing[-max_episodes:]

    tmp_path = elite_path.with_suffix(".otraj.tmp")
    with tmp_path.open("wb") as out:
        out.write(magic)
        for _, ep_id, cnt, raw in existing:
            out.write(struct.pack("<qi", ep_id, cnt))
            out.write(raw)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp_path, elite_path)
    print(f"[elite-miner] +{added} surprise-win episodes from {gen_traj.name} -> {elite_path.name} (total={len(existing)})", flush=True)
    return len(existing)


def audit_otraj010(traj_path: Path, num_cards: int):
    dtype = build_traj_dtype(num_cards)
    train_arr, val_arr, n_tr, n_va = load_trajectory_splits([str(traj_path)], dtype)
    all_rows = np.concatenate([train_arr, val_arr])
    total = len(all_rows)
    dyn_valid = int(all_rows["dyn_valid"].sum())
    heads, counts = np.unique(all_rows["head_idx"], return_counts=True)
    head_dist = {int(h): int(c) for h, c in zip(heads, counts)}
    phases, pcounts = np.unique(all_rows["phase_flag"] & 3, return_counts=True)
    phase_dist = {int(p): int(c) for p, c in zip(phases, pcounts)}
    print(f"[audit] {traj_path.name}: rows={total} (ep_tr={n_tr}, ep_va={n_va}) "
          f"dyn_valid={dyn_valid} ({dyn_valid / max(1, total):.1%}) "
          f"heads={head_dist} phases={phase_dist}", flush=True)
    return total, dyn_valid, head_dist


def read_result(path: Path, field: str):
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return result if isinstance(result, dict) and result.get(field) is not None else None


def committed_generations(path: Path):
    if not path.exists():
        return set()
    generations = set()
    for line in path.read_bytes().splitlines():
        try:
            entry = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        if isinstance(entry, dict) and isinstance(entry.get("gen"), int):
            generations.add(entry["gen"])
    return generations


def append_progress(path: Path, entry):
    lock_path = path.with_suffix(".jsonl.lock")
    with lock_path.open("a+b") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            with path.open("ab+") as log:
                if log.tell():
                    log.seek(-1, os.SEEK_END)
                    if log.read(1) != b"\n":
                        log.write(b"\n")
                log.write((json.dumps(entry, ensure_ascii=False) + "\n").encode("utf-8"))
                log.flush()
                os.fsync(log.fileno())
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def deck_bench(decksearch, model, opponent, path, *, games, sims, workers, env, label):
    result = read_result(path, "avgWinRate")
    if result is None:
        temporary = path.with_suffix(".tmp.json")
        temporary.unlink(missing_ok=True)
        run_cmd([
            str(decksearch), "--omega-deck-bench", str(model), str(opponent), "",
            str(games), str(sims), str(workers), str(temporary),
        ], env=env, label=label)
        result = read_result(temporary, "avgWinRate")
        if result is None:
            raise RuntimeError(f"{label} produced no valid evaluation: {temporary}")
        temporary.replace(path)
    decks = result.get("decks") or {}
    return {
        "avg": result["avgWinRate"],
        "roach": decks.get("虫妖", {}).get("winRate"),
        "artifact": decks.get("造物鱼", {}).get("winRate"),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["smoke", "league"], default="smoke")
    p.add_argument("--work-dir", required=True)
    p.add_argument("--decksearch-bin", required=True)
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--d-model", type=int, default=256)
    p.add_argument("--n-heads", type=int, default=8)
    p.add_argument("--n-layers", type=int, default=6)
    p.add_argument("--pol-heads", type=int, default=4)
    p.add_argument("--workers", type=int, default=32)
    p.add_argument("--gens", type=int, default=60)
    p.add_argument("--games-per-gen", type=int, default=512)
    p.add_argument("--sims", type=int, default=6)
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--window-gens", type=int, default=8, help="Sliding replay window size in generations")
    p.add_argument("--batch-size", type=int, default=512)
    p.add_argument("--lr", type=float, default=2.5e-4)
    p.add_argument("--focus-decks", default="虫妖,造物鱼")
    p.add_argument("--focus-weight-pct", type=int, default=45)
    p.add_argument("--learn-choice-policy", action="store_true", help="Learn from terminal outcomes at sampled mulligan and prompt decisions")
    p.add_argument("--value-surprise-mix", type=float, default=0.0)
    p.add_argument("--pol-prior-scale", type=float, default=0.0)
    p.add_argument("--wdl-prior-scale", type=float, default=0.0)
    p.add_argument("--pop-member-isolation", action="store_true")
    p.add_argument("--bilateral-adv-weight", type=float, default=0.0)
    p.add_argument("--bootstrap-mask-prob", type=float, default=0.5)
    p.add_argument("--head-diversity-kl", type=float, default=0.0)
    p.add_argument("--wdl-dropout", type=float, default=0.0)
    p.add_argument("--wdl-weight-decay", type=float, default=1e-4)
    p.add_argument("--ema-decay", type=float, default=0.0)
    p.add_argument("--terminal-resource-beam", action="store_true", help="Enable resource-aware beam & plan reuse in self-play terminal search")
    p.add_argument("--sims-ramp-gen", type=int, default=36, help="Generation at which self-play sims ramps from 10 to 16")
    p.add_argument("--eval-every", type=int, default=5)
    p.add_argument("--eval-games-per-deck", type=int, default=16)
    p.add_argument("--async-eval", action="store_true", help="Skip synchronous deck_bench; let watch_v5_bench.py run evals asynchronously")
    p.add_argument("--benchmark-rnet", default="", help="Optional sealed benchmark .rnet (e.g. peak1.rnet) for read-only eval")
    p.add_argument("--init-from-ckpt", default="", help="Optional existing .pt checkpoint to warm-start genesis.pt for a new branch")
    p.add_argument("--pcr-fast-sims", type=int, default=0, help="Playout Cap Randomization fast budget (0=disabled)")
    p.add_argument("--pcr-full-sims", type=int, default=0, help="Playout Cap Randomization full budget (0=disabled)")
    p.add_argument("--pcr-full-prob", type=float, default=0.0, help="Playout Cap Randomization full-search probability")
    p.add_argument("--max-search-turns", type=int, default=1, help="Multi-turn lookahead horizon (1..3)")
    p.add_argument("--dummy-ratio-pct", type=int, default=0, help="Percentage of games played vs 6-archetype system dummies (0..100)")
    p.add_argument("--sil-weight", type=float, default=0.0, help="Generic Self-Imitation Learning weight on positive-advantage chosen actions")
    p.add_argument("--v7-her-weight", type=float, default=0.0, help="V7-HER training-time Hindsight Goal-Conditioned Policy + Reachability + G2W weight")
    p.add_argument("--disable-belief-loss", action="store_true", help="Zero out opponent belief & privileged critic loss (for dummy bootcamp)")
    p.add_argument("--elite-pool-max-episodes", type=int, default=0, help="Enable positive-surprise elite episode mining with rolling cap (0=off)")
    p.add_argument("--elite-traj-file", default=None, help="External mined worldline/elite .otraj file to mix into training")
    p.add_argument("--elite-fraction", type=float, default=0.15, help="Per-batch sampling fraction from elite/worldline .otraj")
    p.add_argument("--elite-policy-only", action="store_true", help="Train policy/choice heads only on elite/worldline rows (mask value/WDL/dual-clock losses)")
    p.add_argument("--wide-history-pool", action="store_true", help="Use wide-span PFSP historical opponent pool instead of last 5 gens only")
    p.add_argument("--seed", type=int, default=20261210)
    args = p.parse_args()

    work = Path(args.work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)
    with FileLock(str(work / ".league.lock"), timeout=0):
        run(args, work)


def run(args, work):
    if not 0 <= args.value_surprise_mix <= 1:
        raise ValueError("Value surprise replay mix must be in [0,1]")
    decksearch = Path(args.decksearch_bin).resolve()
    ast_bank = Path(args.ast_bank).resolve()
    train_py = SCRIPT_DIR / "train_omega.py"
    extra_train_args = []
    if args.value_surprise_mix:
        extra_train_args.extend(["--value-surprise-mix", str(args.value_surprise_mix)])
    if getattr(args, "pol_prior_scale", 0.0):
        extra_train_args.extend(["--pol-prior-scale", str(args.pol_prior_scale)])
    if getattr(args, "wdl_prior_scale", 0.0):
        extra_train_args.extend(["--wdl-prior-scale", str(args.wdl_prior_scale)])
    if getattr(args, "pop_member_isolation", False):
        extra_train_args.append("--pop-member-isolation")
    if getattr(args, "bilateral_adv_weight", 0.0):
        extra_train_args.extend(["--bilateral-adv-weight", str(args.bilateral_adv_weight)])
    if getattr(args, "bootstrap_mask_prob", 0.5) != 0.5:
        extra_train_args.extend(["--bootstrap-mask-prob", str(args.bootstrap_mask_prob)])
    if getattr(args, "head_diversity_kl", 0.0):
        extra_train_args.extend(["--head-diversity-kl", str(args.head_diversity_kl)])
    if getattr(args, "wdl_dropout", 0.0):
        extra_train_args.extend(["--wdl-dropout", str(args.wdl_dropout)])
    if getattr(args, "wdl_weight_decay", 1e-4) != 1e-4:
        extra_train_args.extend(["--wdl-weight-decay", str(args.wdl_weight_decay)])
    if getattr(args, "ema_decay", 0.0):
        extra_train_args.extend(["--ema-decay", str(args.ema_decay)])
    if getattr(args, "sil_weight", 0.0):
        extra_train_args.extend(["--sil-weight", str(args.sil_weight)])
    if getattr(args, "v7_her_weight", 0.0):
        extra_train_args.extend(["--v7-her-weight", str(args.v7_her_weight)])
    if getattr(args, "disable_belief_loss", False):
        extra_train_args.append("--disable-belief-loss")
    with open(ast_bank, "r", encoding="utf-8") as f:
        num_cards = len(json.load(f)["cards"])

    genesis_pt = work / "genesis.pt"
    genesis_rnet = work / "genesis.rnet"
    ensure_genesis(ast_bank, genesis_pt, genesis_rnet,
                   args.d_model, args.n_heads, args.n_layers, args.pol_heads, args.seed,
                   init_from_ckpt=getattr(args, "init_from_ckpt", ""),
                   pol_prior_scale=float(getattr(args, "pol_prior_scale", 0.0) or 0.0),
                   wdl_prior_scale=float(getattr(args, "wdl_prior_scale", 0.0) or 0.0))

    # Probe genesis RNETv221 load in C#
    run_cmd([str(decksearch), "--rnet-load-probe", str(genesis_rnet)], label="probe-genesis")

    base_env = os.environ.copy()
    base_env.setdefault("OMEGA_PYTHON", sys.executable)
    base_env.setdefault("OMEGA_PREFER_SIMD", "1")  # 36-core NativeSIMD handles K=4 heads natively & leaves GPU 100% free
    base_env["OMEGA_ONLY_LADDER_DECKS"] = "1"
    base_env["OMEGA_LADDER_DECK_WEIGHT_PCT"] = "100"
    base_env["OMEGA_DECK_MUTATION_PCT"] = "0"
    base_env["OMEGA_STAGE5_LETHAL_NODES"] = "128"
    if args.learn_choice_policy:
        base_env["OMEGA_LEARN_CHOICE_POLICY"] = "1"
    if getattr(args, "terminal_resource_beam", False):
        base_env["OMEGA_TERMINAL_RESOURCE_BEAM"] = "1"
        base_env["OMEGA_REUSE_TERMINAL_PLAN"] = "1"
    if args.focus_decks:
        base_env["OMEGA_FOCUS_DECKS"] = args.focus_decks
        base_env["OMEGA_FOCUS_WEIGHT_PCT"] = str(args.focus_weight_pct)
    if getattr(args, "pcr_fast_sims", 0) > 0:
        base_env["OMEGA_PCR_FAST_SIMS"] = str(args.pcr_fast_sims)
    if getattr(args, "pcr_full_sims", 0) > 0:
        base_env["OMEGA_PCR_FULL_SIMS"] = str(args.pcr_full_sims)
    if getattr(args, "pcr_full_prob", 0.0) > 0.0:
        base_env["OMEGA_PCR_FULL_PROB"] = str(args.pcr_full_prob)
    if getattr(args, "max_search_turns", 1) > 1:
        base_env["OMEGA_MAX_SEARCH_TURNS"] = str(args.max_search_turns)
    if getattr(args, "dummy_ratio_pct", 0) > 0:
        base_env["OMEGA_DUMMY_RATIO_PCT"] = str(args.dummy_ratio_pct)

    if args.mode == "smoke":
        smoke_traj = work / "smoke.otraj"
        smoke_pt = work / "smoke_gen1.pt"
        smoke_rnet = work / "smoke_gen1.rnet"
        smoke_metrics = work / "smoke_gen1_metrics.json"
        env = base_env.copy()
        env["OMEGA_STAGE5_SIMS"] = str(args.sims)
        dt_collect = run_cmd([
            str(decksearch), "--omega-collect-gumbel",
            str(genesis_pt), str(genesis_rnet), "ladder", str(ast_bank),
            str(smoke_traj), "32", str(args.seed + 1), str(args.workers), "none", "none",
        ], env=env, label="smoke-collect")
        gph = 32.0 / max(1e-3, dt_collect) * 3600.0
        print(f"[smoke] Collection throughput: {gph:.0f} games/hour (32 games in {dt_collect:.1f}s, sims={args.sims}, workers={args.workers})", flush=True)
        total, dyn_valid, head_dist = audit_otraj010(smoke_traj, num_cards)
        assert total > 0 and dyn_valid > 0, f"Invalid smoke OTRAJ010: total={total}, dyn_valid={dyn_valid}"
        run_cmd([
            sys.executable, str(train_py),
            "--ast-bank", str(ast_bank),
            "--traj-files", str(smoke_traj),
            "--init-ckpt", str(genesis_pt),
            "--out-ckpt", str(smoke_pt),
            "--out-rnet", str(smoke_rnet),
            "--out-metrics", str(smoke_metrics),
            "--epochs", "2",
            "--batch-size", str(min(args.batch_size, 128)),
            "--lr", str(args.lr),
            "--pol-heads", str(args.pol_heads),
            "--dyn-loss-weight", "0.25",
            "--dyn-hand-weight", "0.15",
            "--seed", str(args.seed + 1),
            *extra_train_args,
        ], label="smoke-train")
        run_cmd([str(decksearch), "--rnet-load-probe", str(smoke_rnet)], label="smoke-reload")
        print(f"[smoke] ALL CHECKS PASSED! Throughput={gph:.0f} games/hour", flush=True)
        return

    # Continuous Single-Line GPU League Training
    current_pt = genesis_pt
    current_rnet = genesis_rnet
    hist_rnets = [genesis_rnet]
    log_path = work / "league_progress.jsonl"
    committed = committed_generations(log_path)
    win_n = max(1, int(args.window_gens))
    benchmark = Path(args.benchmark_rnet).resolve() if args.benchmark_rnet else None
    if benchmark is not None and not benchmark.is_file():
        raise FileNotFoundError(f"Sealed benchmark missing: {benchmark}")

    for gen in range(1, args.gens + 1):
        gen_traj = work / f"gen{gen:03d}.otraj"
        next_pt = work / f"gen{gen:03d}.pt"
        next_rnet = work / f"gen{gen:03d}.rnet"
        next_metrics = work / f"gen{gen:03d}_metrics.json"

        metrics = read_result(next_metrics, "finalMetrics")
        trained = next_pt.is_file() and next_rnet.is_file() and metrics is not None
        if gen in committed:
            if not trained:
                raise RuntimeError(f"Committed generation {gen} has missing or invalid training artifacts")
            print(f"[Gen {gen:03d}] Resuming completed checkpoint {next_rnet.name}", flush=True)
            current_pt, current_rnet = next_pt, next_rnet
            hist_rnets.append(next_rnet)
            continue

        window = [work / f"gen{i:03d}.otraj" for i in range(max(1, gen - win_n + 1), gen + 1)]
        if not trained:
            missing = [str(path) for path in window[:-1] if not path.is_file()]
            if missing:
                raise FileNotFoundError(f"Generation {gen} is missing replay data: {', '.join(missing)}")

        # Phase 1.5 search budget ramp: fast high-throughput early, gradually deeper search as value head calibrates
        ramp_gen = int(getattr(args, "sims_ramp_gen", 36) or 36)
        gen_sims = args.sims if gen <= 15 else (max(args.sims, 10) if gen < ramp_gen else max(args.sims, 16))
        env = base_env.copy()
        env["OMEGA_STAGE5_SIMS"] = str(gen_sims)
        env["OMEGA_FORCE_DAEMON_CKPT"] = str(current_pt)
        pool_slice = select_wide_history_pool(hist_rnets, current_rnet, wide=getattr(args, "wide_history_pool", False))
        pool_arg = ";".join(pool_slice) if pool_slice else "none"

        t_gen = time.time()
        if gen_traj.is_file():
            print(f"[gen{gen:03d}-collect] Reusing existing {gen_traj.name}", flush=True)
            dt_collect = 0.0
        elif trained:
            raise FileNotFoundError(f"Unpublished generation {gen} has no trajectory: {gen_traj}")
        else:
            dt_collect = run_cmd([
                str(decksearch), "--omega-collect-gumbel",
                str(current_pt), str(current_rnet), "ladder", str(ast_bank),
                str(gen_traj), str(args.games_per_gen), str(args.seed + gen * 10000),
                str(args.workers), "none", pool_arg,
            ], env=env, label=f"gen{gen:03d}-collect")
        gph = (args.games_per_gen / dt_collect * 3600.0) if dt_collect > 1e-3 else 0.0
        total_rows, dyn_valid, head_dist = audit_otraj010(gen_traj, num_cards)

        elite_args = []
        elite_cap = int(getattr(args, "elite_pool_max_episodes", 0) or 0)
        ext_elite = getattr(args, "elite_traj_file", None)
        if ext_elite and os.path.isfile(ext_elite) and os.path.getsize(ext_elite) > 0 and float(getattr(args, "elite_fraction", 0.0) or 0.0) > 0.0:
            elite_args = ["--elite-traj-file", str(ext_elite), "--elite-fraction", str(args.elite_fraction)]
            if getattr(args, "elite_policy_only", False):
                elite_args.append("--elite-policy-only")
        elif elite_cap > 0:
            elite_path = work / "elite_pool.otraj"
            elite_count = mine_elite_episodes(gen_traj, elite_path, num_cards, max_episodes=elite_cap)
            if elite_count >= 20 and float(getattr(args, "elite_fraction", 0.0) or 0.0) > 0.0:
                elite_args = ["--elite-traj-file", str(elite_path), "--elite-fraction", str(args.elite_fraction)]
                if getattr(args, "elite_policy_only", False):
                    elite_args.append("--elite-policy-only")

        training_state = Path(str(next_pt) + ".training-state.pt")
        if trained:
            print(f"[gen{gen:03d}-train] Reusing existing {next_rnet.name}", flush=True)
            dt_train = 0.0
        else:
            resume_args = ["--resume-training-state", str(training_state)] if training_state.is_file() else []
            dt_train = run_cmd([
                sys.executable, str(train_py),
                "--ast-bank", str(ast_bank),
                "--traj-files", *(str(path) for path in window),
                "--init-ckpt", str(current_pt),
                "--out-ckpt", str(next_pt),
                "--out-rnet", str(next_rnet),
                "--out-metrics", str(next_metrics),
                "--epochs", str(args.epochs),
                "--batch-size", str(args.batch_size),
                "--lr", str(args.lr),
                "--pol-heads", str(args.pol_heads),
                "--dyn-loss-weight", "0.25",
                "--dyn-hand-weight", "0.15",
                "--seed", str(args.seed + gen),
                "--save-resume-state", *resume_args, *extra_train_args, *elite_args,
            ], label=f"gen{gen:03d}-train")
            metrics = read_result(next_metrics, "finalMetrics")
            if not (next_pt.is_file() and next_rnet.is_file() and metrics is not None):
                raise RuntimeError(f"Generation {gen} did not produce complete training artifacts")

        current_pt, current_rnet = next_pt, next_rnet
        hist_rnets.append(next_rnet)

        entry = {
            "gen": gen,
            "sims": gen_sims,
            "games": args.games_per_gen,
            "rows": total_rows,
            "dyn_valid": dyn_valid,
            "heads": head_dist,
            "collect_sec": round(dt_collect, 1),
            "train_sec": round(dt_train, 1),
            "games_per_hour": round(gph, 1),
            "total_sec": round(time.time() - t_gen, 1),
        }
        if metrics is not None:
            fm = metrics["finalMetrics"]
            entry["train"] = {
                "valPol": fm.get("valPolicyLoss"),
                "valWdl": fm.get("valWdlLoss"),
                "valBel": fm.get("valBeliefLoss"),
                "dynS": fm.get("dynScalarLoss"),
                "dynH": fm.get("dynHandLoss"),
                "headKl": fm.get("kHeadMeanKl"),
                "choicePolicyRows": metrics.get("trainChoicePolicyRows", 0),
                "valueSurpriseMix": metrics.get("valueSurpriseMix", 0.0),
            }

        if args.eval_every > 0 and gen % args.eval_every == 0 and not args.async_eval:
            opponents = [("eval", "", genesis_rnet)]
            if benchmark is not None:
                opponents.append(("bench", "vs_bench_", benchmark))
            for group, prefix, opponent in opponents:
                for suffix, sims in (("bare", 0), ("sims8", 8)):
                    path = work / f"eval_gen{gen:03d}_{prefix}{suffix}.json"
                    entry[f"{prefix or 'eval_'}{suffix}"] = deck_bench(
                        decksearch, current_rnet, opponent, path, games=args.eval_games_per_deck,
                        sims=sims, workers=min(args.workers, 24), env={**base_env, "OMEGA_PREFER_SIMD": "1", "OMEGA_USE_CUDA": "0"}, label=f"gen{gen:03d}-{group}-{suffix}")

        append_progress(log_path, entry)
        print(f"[Gen {gen:03d}] DONE {json.dumps(entry, ensure_ascii=False)}", flush=True)

        # Keep disk lean on cloud instance: prune old .otraj beyond window (keep checkpoints)
        keep_n = max(5, int(args.window_gens) + 1)
        if gen > keep_n:
            old_gen = gen - keep_n
            old_t = work / f"gen{old_gen:03d}.otraj"
            for suffix in ("", ".episodes", ".inputs.json"):
                target = Path(str(old_t) + suffix)
                if target.is_dir():
                    shutil.rmtree(target, ignore_errors=True)
                elif target.exists():
                    target.unlink(missing_ok=True)
            (work / f"gen{old_gen:03d}.pt.training-state.pt").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
