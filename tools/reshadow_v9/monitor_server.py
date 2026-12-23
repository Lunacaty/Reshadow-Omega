"""Reshadow V9 — Mobile-First Live Training Dashboard & Read-Only Telemetry Server.

Zero external dependencies (stdlib http.server + inline SVG charts, zero CDN requests) so it
opens instantaneously on any phone browser over a Cloudflare quick tunnel.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def _read_gpu() -> Dict[str, Any]:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,utilization.memory,memory.used,memory.total,temperature.gpu,power.draw",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            timeout=3,
        ).strip()
        if out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 7:
                return {
                    "name": parts[0],
                    "gpu_util": float(parts[1]),
                    "mem_util": float(parts[2]),
                    "mem_used_mb": float(parts[3]),
                    "mem_total_mb": float(parts[4]),
                    "temp_c": float(parts[5]),
                    "power_w": float(parts[6]),
                }
    except Exception:
        pass
    return {"name": "unavailable", "gpu_util": 0, "mem_util": 0, "mem_used_mb": 0, "mem_total_mb": 0, "temp_c": 0, "power_w": 0}


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _read_sys_stats() -> Dict[str, Any]:
    disk_used_gb = disk_total_gb = disk_free_gb = 0.0
    try:
        du = shutil.disk_usage("/workspace")
        disk_total_gb = round(du.total / (1024**3), 2)
        disk_used_gb = round(du.used / (1024**3), 2)
        disk_free_gb = round(du.free / (1024**3), 2)
    except Exception:
        pass
    ram_avail_gb = ram_total_gb = 0.0
    try:
        meminfo = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 2:
                meminfo[parts[0].rstrip(":")] = int(parts[1])
        ram_total_gb = round(meminfo.get("MemTotal", 0) / (1024**2), 1)
        ram_avail_gb = round(meminfo.get("MemAvailable", 0) / (1024**2), 1)
    except Exception:
        pass
    return {
        "disk_used_gb": disk_used_gb,
        "disk_total_gb": disk_total_gb,
        "disk_free_gb": disk_free_gb,
        "ram_avail_gb": ram_avail_gb,
        "ram_total_gb": ram_total_gb,
    }


def _detect_live_processes(job_name: str) -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "train_pid": 0,
        "train_cpu": 0.0,
        "train_elapsed_sec": None,
        "worker_pid": 0,
        "worker_cpu": 0.0,
        "worker_stage": "",
    }
    try:
        out = subprocess.check_output(
            ["ps", "-eo", "pid,pcpu,etimes,args", "--no-headers"],
            text=True,
            timeout=3,
        )
        marker = f"/{job_name}"
        for line in out.splitlines():
            parts = line.strip().split(None, 3)
            if len(parts) < 4:
                continue
            pid_s, cpu_s, et_s, cmd = parts
            if marker not in cmd and f" {job_name}" not in cmd:
                continue
            try:
                pid_i = int(pid_s)
                cpu_f = float(cpu_s)
                et_f = float(et_s)
            except Exception:
                continue
            if "tools.reshadow_v9.train_v9" in cmd and info["train_pid"] == 0:
                info["train_pid"] = pid_i
                info["train_cpu"] = cpu_f
                info["train_elapsed_sec"] = et_f
            elif "DeckSearch.dll" in cmd:
                info["worker_pid"] = pid_i
                info["worker_cpu"] = round(info["worker_cpu"] + cpu_f, 1)
                m_out = re.search(r"--out\s+\S+/" + re.escape(job_name) + r"/(\S+)", cmd)
                if m_out:
                    info["worker_stage"] = m_out.group(1)
    except Exception:
        pass
    return info


def _live_exit_curve_fallback(out_dir: Path) -> Optional[Dict[str, Any]]:
    ec_dir = out_dir / "diag71" / "exit_curve"
    if not ec_dir.is_dir():
        return None
    j_means: Dict[str, float] = {}
    j_counts: Dict[str, int] = {}
    for k_dir in sorted(ec_dir.glob("k_*")):
        stats = _read_json(k_dir / "isolated_eval_stats.json")
        if not stats:
            continue
        tot = int(stats.get("TotalGames", 0)) - int(stats.get("UnknownGames", 0))
        if tot > 0:
            k_label = k_dir.name[2:]
            j_means[k_label] = float(stats.get("ScoreSum", 0.0)) / tot
            j_counts[k_label] = tot
    if not j_means:
        return None
    return {"exit_curve": {"j_means": j_means, "j_counts": j_counts, "partial_live": True}}


def _pick_active_job(jobs_root: Path, explicit_job: str, query_job: str = "") -> Path:
    if query_job and "/" not in query_job and "\\" not in query_job and ".." not in query_job:
        cand = jobs_root / query_job
        if cand.is_dir():
            return cand
    if explicit_job:
        return Path(explicit_job)
    if not jobs_root.exists():
        return jobs_root
    candidates = sorted(
        [p for p in jobs_root.iterdir() if p.is_dir() and p.name.startswith("v9_campaign_")],
        key=lambda p: p.name,
        reverse=True,
    )
    return candidates[0] if candidates else jobs_root


def collect_status(jobs_root: Path, explicit_job: str, query_job: str = "") -> Dict[str, Any]:
    job_dir = _pick_active_job(jobs_root, explicit_job, query_job)
    out_dir = (job_dir / "out") if (job_dir / "out").is_dir() else job_dir

    live_proc = _detect_live_processes(job_dir.name)
    pid = live_proc["train_pid"]
    pid_path = job_dir / "pid"
    if pid <= 0:
        for pid_name in ("pid", "pid.txt"):
            cand_pid = job_dir / pid_name
            if cand_pid.exists():
                pid_path = cand_pid
                try:
                    pid = int(cand_pid.read_text(encoding="utf-8").strip())
                    break
                except Exception:
                    pid = 0

    result_code: Optional[int] = None
    rc_path = job_dir / "result.code"
    if rc_path.exists():
        try:
            result_code = int(rc_path.read_text(encoding="utf-8").strip())
        except Exception:
            result_code = None

    public = _read_json(out_dir / "public.json") or {}
    s0 = _read_json(out_dir / "s0" / "summary.json")
    diag71 = _read_json(out_dir / "diag71" / "summary.json") or _live_exit_curve_fallback(out_dir)

    groups: Dict[str, List[Dict[str, Any]]] = {}
    latest_isolated: Optional[Dict[str, Any]] = None
    latest_isolated_label = ""
    latest_isolated_mtime = -1.0

    for grp in ("A", "B", "C"):
        gdir = out_dir / f"group_{grp}"
        if not gdir.exists():
            continue
        rows: List[Dict[str, Any]] = []
        for gen_dir in sorted(gdir.glob("gen_*")):
            s = _read_json(gen_dir / "summary.json")
            if s is not None:
                rows.append(s)
            for cand_iso in (
                gen_dir / "eval_vs_s0" / "isolated_eval_stats.json",
                gen_dir / "wave" / "isolated_eval_stats.json",
            ):
                if cand_iso.exists():
                    mt = cand_iso.stat().st_mtime
                    if mt > latest_isolated_mtime:
                        data = _read_json(cand_iso)
                        if data:
                            latest_isolated = data
                            latest_isolated_label = f"Group {grp} {gen_dir.name} ({cand_iso.parent.name})"
                            latest_isolated_mtime = mt
        if rows:
            groups[grp] = rows

    if latest_isolated is None:
        for cand_iso_path in sorted(out_dir.glob("diag71/exit_curve/k_*/isolated_eval_stats.json")):
            mt = cand_iso_path.stat().st_mtime
            if mt > latest_isolated_mtime:
                data = _read_json(cand_iso_path)
                if data:
                    latest_isolated = data
                    latest_isolated_label = f"Diag71 {cand_iso_path.parent.name}"
                    latest_isolated_mtime = mt
    if latest_isolated is None:
        s0_iso = _read_json(out_dir / "s0" / "wave" / "isolated_eval_stats.json")
        if s0_iso:
            latest_isolated = s0_iso
            latest_isolated_label = "S0 warmstart"

    log_tail: List[str] = []
    log_file_name = "train.log"
    for cand_log in (job_dir / "train.log", job_dir / "run.log"):
        if cand_log.exists():
            try:
                lines = cand_log.read_text(encoding="utf-8", errors="replace").splitlines()
                if lines:
                    log_tail = lines[-80:]
                    log_file_name = cand_log.name
                    break
            except Exception:
                pass

    # Add live heartbeat / sub-wave summary lines so the log box is never blank during long waves
    live_notes: List[str] = []
    if live_proc["train_pid"] > 0:
        st_str = live_proc["worker_stage"] or public.get("phase") or "running"
        live_notes.append(
            f"[LIVE] train_v9 PID={live_proc['train_pid']} (CPU {live_proc['train_cpu']}%) | "
            f"DeckSearch PID={live_proc['worker_pid'] or '-'} (CPU {live_proc['worker_cpu']}%) | stage={st_str}"
        )
    if diag71 and diag71.get("exit_curve", {}).get("partial_live"):
        jm = diag71["exit_curve"]["j_means"]
        jc = diag71["exit_curve"]["j_counts"]
        ordered = sorted(jm.keys(), key=lambda x: 99999 if x == "inf" else int(x))
        pts_s = "  ".join(f"k={k}:{jm[k]*100:.2f}%(n={jc.get(k,0)})" for k in ordered)
        live_notes.append(f"[LIVE Diag71 实时进度] {pts_s}")
    if live_notes:
        log_tail = (log_tail + [""] if log_tail else []) + live_notes

    all_jobs = []
    if jobs_root.exists():
        for p in sorted(jobs_root.iterdir(), key=lambda x: x.name, reverse=True):
            if p.is_dir() and p.name.startswith("v9_campaign_"):
                all_jobs.append(p.name)

    camp_sum = _read_json(out_dir / "campaign_summary.json") or {}
    group_c_sum = _read_json(out_dir / "group_C" / "summary.json") or {}
    live_elapsed = public.get("elapsed_sec")
    if live_proc["train_elapsed_sec"] is not None:
        live_elapsed = round(live_proc["train_elapsed_sec"], 1)
    elif pid_path.exists() and _pid_alive(pid):
        try:
            live_elapsed = round(max(float(live_elapsed or 0.0), time.time() - pid_path.stat().st_mtime), 1)
        except Exception:
            pass

    return {
        "server_time_utc": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()),
        "job_name": job_dir.name,
        "all_jobs": all_jobs,
        "pid": pid,
        "alive": _pid_alive(pid),
        "live_proc": live_proc,
        "sys": _read_sys_stats(),
        "result_code": result_code,
        "live_elapsed_sec": live_elapsed,
        "gpu": _read_gpu(),
        "public": public,
        "s0": s0,
        "diag71": diag71,
        "groups": groups,
        "post_four_cell": group_c_sum.get("post_four_cell"),
        "head_to_head": camp_sum.get("head_to_head") or public.get("head_to_head") or {},
        "isolated_label": latest_isolated_label,
        "isolated": latest_isolated,
        "log_file": log_file_name,
        "log_tail": log_tail,
    }


HTML_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>Reshadow V9 Live Monitor</title>
<style>
  :root {
    --bg: #0b1020;
    --card: #131b31;
    --card2: #192340;
    --border: #253358;
    --text: #e8eefc;
    --muted: #8fa2c9;
    --green: #34d399;
    --blue: #60a5fa;
    --amber: #fbbf24;
    --red: #f87171;
    --purple: #c084fc;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 12px;
    background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 14px; line-height: 1.45;
  }
  .wrap { max-width: 960px; margin: 0 auto; display: flex; flex-direction: column; gap: 12px; }
  .header {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px;
  }
  .title { font-size: 17px; font-weight: 700; letter-spacing: 0.2px; }
  .pill {
    display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 999px;
    font-size: 12px; font-weight: 600; background: var(--card2); border: 1px solid var(--border);
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); }
  .dot.dead { background: var(--red); }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 14px; padding: 12px 14px;
  }
  .card h2 {
    margin: 0 0 8px 0; font-size: 14px; font-weight: 700; color: var(--blue);
    display: flex; justify-content: space-between; align-items: center;
  }
  .kpi-label { font-size: 11px; color: var(--muted); text-transform: uppercase; }
  .kpi-val { font-size: 20px; font-weight: 700; margin-top: 2px; }
  .kpi-sub { font-size: 11px; color: var(--muted); margin-top: 2px; }
  .bar-bg { height: 7px; border-radius: 4px; background: #0d1426; overflow: hidden; margin-top: 6px; }
  .bar-fg { height: 100%; background: linear-gradient(90deg, var(--blue), var(--green)); border-radius: 4px; transition: width 0.3s; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { padding: 6px 6px; border-bottom: 1px solid var(--border); text-align: right; white-space: nowrap; }
  th:first-child, td:first-child { text-align: left; }
  th { color: var(--muted); font-weight: 600; }
  .scroll-x { overflow-x: auto; -webkit-overflow-scrolling: touch; }
  .good { color: var(--green); font-weight: 600; }
  .bad { color: var(--red); font-weight: 600; }
  .warn { color: var(--amber); font-weight: 600; }
  .logbox {
    background: #070b15; border: 1px solid var(--border); border-radius: 10px;
    padding: 10px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11px; line-height: 1.4; max-height: 300px; overflow: auto; white-space: pre-wrap; word-break: break-word;
    color: #cbd5f5;
  }
  .btn {
    background: var(--card2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 5px 10px; font-size: 12px; cursor: pointer;
  }
  svg { width: 100%; height: auto; display: block; }
  .legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--muted); margin-top: 4px; }
  .legend span { display: inline-flex; align-items: center; gap: 5px; }
  .sw { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="title">Reshadow V9 云端实时监控</div>
      <div class="kpi-sub" id="subtitle">加载中...</div>
    </div>
    <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
      <select class="btn" id="jobSelect" onchange="onJobChange()" aria-label="切换任务"></select>
      <span class="pill"><span class="dot" id="statusDot"></span><span id="statusText">连接中</span></span>
      <button class="btn" onclick="refreshNow()">刷新</button>
    </div>
  </div>

  <div class="grid">
    <div class="card">
      <div class="kpi-label">当前阶段</div>
      <div class="kpi-val" id="phaseVal" style="font-size:16px;">-</div>
      <div class="kpi-sub" id="phaseSub">-</div>
    </div>
    <div class="card">
      <div class="kpi-label">GPU 利用率 / 温度</div>
      <div class="kpi-val" id="gpuUtil">-</div>
      <div class="bar-bg"><div class="bar-fg" id="gpuBar" style="width:0%"></div></div>
      <div class="kpi-sub" id="gpuName">-</div>
    </div>
    <div class="card">
      <div class="kpi-label">显存占用 (VRAM)</div>
      <div class="kpi-val" id="vramVal">-</div>
      <div class="bar-bg"><div class="bar-fg" id="vramBar" style="width:0%"></div></div>
      <div class="kpi-sub" id="powerVal">-</div>
    </div>
    <div class="card">
      <div class="kpi-label">已运行时间</div>
      <div class="kpi-val" id="elapsedVal">-</div>
      <div class="kpi-sub" id="jobSub">-</div>
    </div>
    <div class="card">
      <div class="kpi-label">CPU / 内存 / 磁盘</div>
      <div class="kpi-val" id="sysVal" style="font-size:16px;">-</div>
      <div class="bar-bg"><div class="bar-fg" id="diskBar" style="width:0%"></div></div>
      <div class="kpi-sub" id="sysSub">-</div>
    </div>
  </div>

  <div class="card" id="diagCard">
    <h2><span>Section 7.1 退出曲线 J₀(k) 与四格诊断</span><span class="kpi-sub" id="diagBadge">等待完成</span></h2>
    <div id="exitSvg"></div>
    <div class="scroll-x" id="fourCellBox" style="margin-top:8px;"></div>
  </div>

  <div class="card" id="abcCard">
    <h2><span>Section 7.2 Group A / B / C 零搜索胜率对比 (vs 冻结 S₀)</span></h2>
    <div id="abcSvg"></div>
    <div class="legend">
      <span><i class="sw" style="background:#fbbf24"></i>Group A (搜索蒸馏)</span>
      <span><i class="sw" style="background:#60a5fa"></i>Group B (均匀交接)</span>
      <span><i class="sw" style="background:#34d399"></i>Group C (V9 倒推交接)</span>
    </div>
    <div class="scroll-x" id="abcTable" style="margin-top:8px;"></div>
  </div>

  <div class="card" id="isoCard">
    <h2><span>Section 7.3 机制隔离观测 (仅评估显示)</span><span class="kpi-sub" id="isoLabel">-</span></h2>
    <div class="scroll-x" id="isoBox"></div>
  </div>

  <div class="card">
    <h2><span id="logTitle">实时日志 & 活动流</span><span class="kpi-sub" id="syncTime">每 10 秒自动刷新</span></h2>
    <div class="logbox" id="logBox">加载中...</div>
  </div>
</div>

<script>
const pct = (x) => (x === null || x === undefined || Number.isNaN(x)) ? "-" : (x * 100).toFixed(1) + "%";
const pct2 = (x) => Number.isFinite(x) ? (x * 100).toFixed(2) + "%" : "—";
const evalScore = (ev) => ev && ev.games !== 0 && Number.isFinite(ev.mean_score) ? ev.mean_score : null;
const exitScore = (ec,k) => ec.j_counts?.[k] === 0 || !Number.isFinite(ec.j_means[k]) ? null : ec.j_means[k];
const resultRange = (v) => Array.isArray(v) && v.every(Number.isFinite) ? "[" + v.map(pct).join(", ") + "]" : "—";
const fmt = (x, d=4) => (x === null || x === undefined || Number.isNaN(x)) ? "-" : Number(x).toFixed(d);
const fmtDur = (sec) => {
  if (!sec || sec < 0) return "-";
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = Math.floor(sec % 60);
  return h > 0 ? `${h}h ${m}m ${s}s` : `${m}m ${s}s`;
};

function renderExitCurveSvg(ec) {
  if (!ec || !ec.j_means) return '<div class="kpi-sub">Section 7.1 退出曲线计算中...</div>';
  const keys = Object.keys(ec.j_means).sort((a, b) => (a === "inf" ? 99999 : Number(a)) - (b === "inf" ? 99999 : Number(b)));
  const vals = keys.map(k => exitScore(ec,k));
  const known = vals.filter(Number.isFinite);
  if (!known.length) return '<div class="kpi-sub">本轮各档均无已决样本。</div>';
  const W = 560, H = 180, padL = 42, padR = 16, padT = 18, padB = 28;
  const minY = Math.max(0, Math.min(0.4, Math.min(...known) - 0.05));
  const maxY = Math.min(1.0, Math.max(0.6, Math.max(...known) + 0.05));
  const xAt = (i) => padL + (keys.length <= 1 ? 0 : (i / (keys.length - 1)) * (W - padL - padR));
  const yAt = (v) => padT + ((maxY - v) / Math.max(0.05, maxY - minY)) * (H - padT - padB);

  let grid = "";
  for (let g = 0; g <= 4; g++) {
    const v = minY + (g / 4) * (maxY - minY);
    const y = yAt(v).toFixed(1);
    grid += `<line x1="${padL}" y1="${y}" x2="${W-padR}" y2="${y}" stroke="#253358" stroke-dasharray="3,3"/>`;
    grid += `<text x="${padL-6}" y="${Number(y)+4}" fill="#8fa2c9" font-size="10" text-anchor="end">${(v*100).toFixed(0)}%</text>`;
  }
  const y50 = yAt(0.5);
  if (0.5 >= minY && 0.5 <= maxY) {
    grid += `<line x1="${padL}" y1="${y50.toFixed(1)}" x2="${W-padR}" y2="${y50.toFixed(1)}" stroke="#475569" stroke-width="1"/>`;
  }
  let pts = "";
  let dots = "";
  keys.forEach((k, i) => {
    const x = xAt(i).toFixed(1);
    if (!Number.isFinite(vals[i])) {
      dots += `<text x="${x}" y="${H-8}" fill="#8fa2c9" font-size="10" text-anchor="middle">k=${k} ?</text>`;
      return;
    }
    const y = yAt(vals[i]).toFixed(1);
    pts += (i && Number.isFinite(vals[i-1]) ? " L" : " M") + x + "," + y;
    dots += `<circle cx="${x}" cy="${y}" r="4.5" fill="#34d399" stroke="#0b1020" stroke-width="1.5"/>`;
    dots += `<text x="${x}" y="${Number(y)-8}" fill="#e8eefc" font-size="10" text-anchor="middle">${(vals[i]*100).toFixed(1)}%</text>`;
    dots += `<text x="${x}" y="${H-8}" fill="#8fa2c9" font-size="10" text-anchor="middle">k=${k}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}">${grid}<path fill="none" stroke="#34d399" stroke-width="2.5" d="${pts}"/>${dots}</svg>`;
}

function renderAbcSvg(groups) {
  const colors = { A: "#fbbf24", B: "#60a5fa", C: "#34d399" };
  let maxG = 1;
  let allV = [0.45, 0.55];
  ["A", "B", "C"].forEach(g => {
    (groups[g] || []).forEach(r => {
      maxG = Math.max(maxG, r.generation || 1);
      if (evalScore(r.eval_vs_s0) !== null) allV.push(evalScore(r.eval_vs_s0));
    });
  });
  if (allV.length <= 2) return '<div class="kpi-sub">等待 Section 7.2 首批零搜索评估结果...</div>';

  const W = 560, H = 190, padL = 42, padR = 16, padT = 18, padB = 28;
  const minY = Math.max(0, Math.min(...allV) - 0.04);
  const maxY = Math.min(1.0, Math.max(...allV) + 0.04);
  const xAt = (g) => padL + (g / Math.max(1, maxG)) * (W - padL - padR);
  const yAt = (v) => padT + ((maxY - v) / Math.max(0.05, maxY - minY)) * (H - padT - padB);

  let svg = "";
  for (let i = 0; i <= 4; i++) {
    const v = minY + (i / 4) * (maxY - minY);
    const y = yAt(v).toFixed(1);
    svg += `<line x1="${padL}" y1="${y}" x2="${W-padR}" y2="${y}" stroke="#253358" stroke-dasharray="3,3"/>`;
    svg += `<text x="${padL-6}" y="${Number(y)+4}" fill="#8fa2c9" font-size="10" text-anchor="end">${(v*100).toFixed(0)}%</text>`;
  }
  for (let g = 0; g <= maxG; g++) {
    svg += `<text x="${xAt(g).toFixed(1)}" y="${H-8}" fill="#8fa2c9" font-size="10" text-anchor="middle">G${g}</text>`;
  }
  ["A", "B", "C"].forEach(grp => {
    const rows = groups[grp] || [];
    const pts = rows.map(r => [r.generation, evalScore(r.eval_vs_s0)]).filter(([g,v]) => v !== null);
    if (!pts.length) return;
    const pstr = pts.map(([g,v],i) => (i && pts[i-1][0] + 1 === g ? " L" : " M") + `${xAt(g).toFixed(1)},${yAt(v).toFixed(1)}`).join("");
    svg += `<path fill="none" stroke="${colors[grp]}" stroke-width="2.5" d="${pstr}"/>`;
    pts.forEach(([g, v]) => {
      if (g === 0) return;
      const x = xAt(g).toFixed(1), y = yAt(v).toFixed(1);
      svg += `<circle cx="${x}" cy="${y}" r="4" fill="${colors[grp]}"/>`;
      svg += `<text x="${x}" y="${Number(y)-7}" fill="${colors[grp]}" font-size="10" text-anchor="middle">${(v*100).toFixed(1)}%</text>`;
    });
  });
  return `<svg viewBox="0 0 ${W} ${H}">${svg}</svg>`;
}

let selectedJob = "";

function onJobChange() {
  const sel = document.getElementById("jobSelect");
  selectedJob = sel ? sel.value : "";
  refreshNow();
}

function renderAll(d) {
  const sel = document.getElementById("jobSelect");
  if (sel && Array.isArray(d.all_jobs) && d.all_jobs.length) {
    const curOpts = Array.from(sel.options).map(o => o.value).join(",");
    const newOpts = d.all_jobs.join(",");
    if (curOpts !== newOpts) {
      sel.innerHTML = d.all_jobs.map(j => `<option value="${j}">${j}</option>`).join("");
    }
    if (d.job_name) {
      sel.value = d.job_name;
      selectedJob = d.job_name;
    }
  }

  document.getElementById("subtitle").textContent = `任务: ${d.job_name} · PID=${d.pid || "-"} · ${d.server_time_utc}`;
  const dot = document.getElementById("statusDot");
  const st = document.getElementById("statusText");
  if (d.alive) {
    dot.className = "dot"; st.textContent = "运行中";
  } else if (d.result_code === 0) {
    dot.className = "dot"; st.textContent = "已完成 (RC=0)";
  } else {
    dot.className = "dot dead"; st.textContent = d.result_code !== null ? `已退出 (RC=${d.result_code})` : "未运行";
  }

  const pub = d.public || {};
  const lp = d.live_proc || {};
  document.getElementById("phaseVal").textContent = lp.worker_stage || pub.phase || "-";
  document.getElementById("phaseSub").textContent = `Gen=${pub.generation ?? "-"} · Group=${pub.group ?? "-"} · k=${pub.k_schedule || "-"}`;

  const gpu = d.gpu || {};
  document.getElementById("gpuUtil").textContent = `${gpu.gpu_util ?? 0}% / ${gpu.temp_c ?? 0}°C`;
  document.getElementById("gpuBar").style.width = `${Math.min(100, gpu.gpu_util || 0)}%`;
  document.getElementById("gpuName").textContent = gpu.name || "-";

  const vPct = gpu.mem_total_mb ? (gpu.mem_used_mb / gpu.mem_total_mb) * 100 : 0;
  document.getElementById("vramVal").textContent = `${Math.round(gpu.mem_used_mb || 0)} / ${Math.round(gpu.mem_total_mb || 0)} MB`;
  document.getElementById("vramBar").style.width = `${Math.min(100, vPct)}%`;
  document.getElementById("powerVal").textContent = `功耗 ${gpu.power_w ?? 0} W`;

  document.getElementById("elapsedVal").textContent = fmtDur(d.live_elapsed_sec ?? pub.elapsed_sec);
  document.getElementById("jobSub").textContent = `k权重: ${pub.k_weights || "默认"}`;

  const sys = d.sys || {};
  const cpuTxt = lp.worker_pid ? `求解器 ${lp.worker_cpu ?? 0}%` : (lp.train_pid ? `主进程 ${lp.train_cpu ?? 0}%` : "空闲");
  document.getElementById("sysVal").textContent = `${cpuTxt} · 剩 ${sys.disk_free_gb ?? "-"}G`;
  const dPct = sys.disk_total_gb ? (sys.disk_used_gb / sys.disk_total_gb) * 100 : 0;
  document.getElementById("diskBar").style.width = `${Math.min(100, dPct)}%`;
  document.getElementById("sysSub").textContent = `RAM 可用 ${sys.ram_avail_gb ?? "-"}/${sys.ram_total_gb ?? "-"}G · 盘 ${sys.disk_used_gb ?? "-"}/${sys.disk_total_gb ?? "-"}G`;

  // Diag71
  const diag = d.diag71;
  if (diag && diag.exit_curve) {
    const ec = diag.exit_curve, both = ec.paired_vs_k0?.inf;
    const j0 = exitScore(ec,"0"), jinf = exitScore(ec,"inf");
    if (ec.partial_live) {
      const doneCnt = Object.keys(ec.j_means || {}).length;
      document.getElementById("diagBadge").textContent = `实时采集中 (${doneCnt} 档已完成) · J₀(0)=${pct(j0)}`;
    } else {
      const paired = both?.n_paired > 0 ? `同局差 ${pct(both.mean_diff)}，n=${both.n_paired}` : "无可配对终局";
      document.getElementById("diagBadge").textContent = `J₀(0)=${pct(j0)} · J₀(∞)=${pct(jinf)} · ${paired}`;
    }
    document.getElementById("exitSvg").innerHTML = renderExitCurveSvg(diag.exit_curve);
    const fc = diag.four_cell;
    if (fc && fc.n_complete === 0) {
      document.getElementById("fourCellBox").textContent =
        "暂无完整四格分叉，不能判断后段承接。提前结束 " + fc.n_early_terminated + "，未决 " + fc.n_unresolved + "，共 " + fc.n_total + "。";
    } else if (fc) {
      document.getElementById("fourCellBox").innerHTML = `
        <table>
          <thead><tr><th>四格统计 (N=${fc.n_complete}/${fc.n_total})</th><th>A(生+生)</th><th>B(师+生)</th><th>C(生+师)</th><th>D(师+师)</th><th>B-A</th><th>D-C</th><th>交互</th></tr></thead>
          <tbody><tr>
            <td>${fc.downstream_gap_detected ? '<span class="warn">观察到后段差异</span>' : '本批未观察到该差异'}</td>
            <td>${pct(fc.A_mean)}</td><td>${pct(fc.B_mean)}</td><td>${pct(fc.C_mean)}</td><td>${pct(fc.D_mean)}</td>
            <td class="${fc.B_minus_A>=0?'good':'bad'}">${pct2(fc.B_minus_A)}</td>
            <td class="${fc.D_minus_C>=0?'good':'bad'}">${pct2(fc.D_minus_C)}</td>
            <td>${pct2(fc.interaction_DC_minus_BA)}</td>
          </tr></tbody>
        </table>`;
    } else if (ec.partial_live) {
      document.getElementById("fourCellBox").innerHTML = '<div class="kpi-sub">退出曲线实时采集中，四格诊断随后运行...</div>';
    } else {
      document.getElementById("fourCellBox").innerHTML = "";
    }
  } else {
    document.getElementById("diagBadge").textContent = "等待完成";
    document.getElementById("exitSvg").innerHTML = '<div class="kpi-sub">等待 Section 7.1 诊断完成...</div>';
    document.getElementById("fourCellBox").innerHTML = "";
  }

  // Group A/B/C
  document.getElementById("abcSvg").innerHTML = renderAbcSvg(d.groups || {});
  let rowsHtml = "";
  ["A", "B", "C"].forEach(grp => {
    (d.groups[grp] || []).forEach(r => {
      const tr = r.train || {};
      const ev = r.eval_vs_s0 || {};
      const sc = evalScore(ev);
      const cls = sc === null ? "" : sc > 0.52 ? "good" : (sc < 0.48 ? "bad" : "");
      rowsHtml += `<tr>
        <td><b>Group ${grp}</b> G${r.generation}</td>
        <td class="${cls}">${pct(sc)} （${ev.wins??'-'}W/${ev.losses??'-'}L · 未决 ${ev.unknown ?? '-'}）</td>
        <td>${fmt(tr.loss,3)}</td>
        <td>${fmt(tr.l_pair,3)}</td>
        <td>${fmt(tr.l_wdl,3)}</td>
        <td>${fmt(tr.l_event,4)}</td>
        <td>${tr.pair_samples ?? "-"}</td>
        <td>${tr.skipped_nonfinite ?? 0}</td>
        <td>${r.gen_wall_sec ?? "-"}s</td>
      </tr>`;
    });
  });
  const h2h = d.head_to_head || {};
  const h2hKeys = Object.keys(h2h);
  let h2hHtml = "";
  if (h2hKeys.length) {
    const hRows = h2hKeys.map(k => {
      const r = h2h[k];
      const sc = evalScore(r);
      return `<tr><td><b>${k}</b></td><td class="${sc === null ? "" : sc>0.52?"good":(sc<0.48?"bad":"")}">${pct(sc)}</td><td>${r.wins}W/${r.draws}D/${r.losses}L · 未决 ${r.unknown ?? "-"}</td><td>${sc === null ? "—" : resultRange(r.delta_vs_50_ci95)}</td></tr>`;
    }).join("");
    h2hHtml = `<h2 style="margin-top:12px;"><span>直接头对头互打 (零搜索)</span></h2><table><thead><tr><th>对阵</th><th>平均得分</th><th>战绩</th><th>vs 50% 95%CI</th></tr></thead><tbody>${hRows}</tbody></table>`;
  }
  document.getElementById("abcTable").innerHTML = (rowsHtml ? `
    <table>
      <thead><tr><th>组/代</th><th>零搜索 vs S₀</th><th>Loss</th><th>L_pair</th><th>L_wdl</th><th>L_ev</th><th>对子</th><th>Skip</th><th>耗时</th></tr></thead>
      <tbody>${rowsHtml}</tbody>
    </table>` : '<div class="kpi-sub">暂无已完成的对照世代</div>') + h2hHtml;

  // Isolated mechanism stats
  document.getElementById("isoLabel").textContent = d.isolated_label || "-";
  const iso = d.isolated;
  if (iso) {
    document.getElementById("isoBox").innerHTML = `
      <table>
        <thead><tr><th>总对局</th><th>胜/平/未定</th><th>08虫妖(胜/局·跨2轮/20斩)</th><th>13造物(胜/局·可打留/留/用)</th><th>12纯增幅(胜/局·10PP/换库/换爬)</th><th>04混土(胜/局)</th></tr></thead>
        <tbody><tr>
          <td>${iso.TotalGames}</td>
          <td>${iso.Wins}/${iso.Draws}/${iso.UnknownGames}</td>
          <td>${iso.RoachWins}/${iso.RoachGames} · ${iso.RoachDeferredTwoOwnTurns??0}/${iso.RoachBurstFrom20}</td>
          <td>${iso.ArtifactWins}/${iso.ArtifactGames} · ${iso.ArtifactPlayableButDeferred??0}/${iso.ArtifactRetainedProduct}/${iso.ArtifactLaterPlayedOrFused}</td>
          <td>${iso.PureSpellboostWins}/${iso.PureSpellboostGames} · ${iso.PureSpellboostReached10Pp}/${iso.PureSpellboostVerifiedDeckReplace??0}/${iso.PureSpellboostReplaceThenClimbSameTurn}</td>
          <td>${iso.HybridWins}/${iso.HybridGames}</td>
        </tr></tbody>
      </table>`;
  } else {
    document.getElementById("isoBox").innerHTML = '<div class="kpi-sub">暂无机制统计数据</div>';
  }

  document.getElementById("logTitle").textContent = `实时日志 (${d.log_file || "train.log"} + 实时活动流)`;
  const lb = document.getElementById("logBox");
  lb.textContent = (d.log_tail || []).join("\n") || "(暂无日志)";
  lb.scrollTop = lb.scrollHeight;
  document.getElementById("syncTime").textContent = "已更新 " + new Date().toLocaleTimeString();
}

async function refreshNow() {
  try {
    const q = selectedJob ? `&job=${encodeURIComponent(selectedJob)}` : "";
    const r = await fetch("/api/status?t=" + Date.now() + q);
    const d = await r.json();
    renderAll(d);
  } catch (e) {
    document.getElementById("statusText").textContent = "拉取失败";
    document.getElementById("statusDot").className = "dot dead";
  }
}

refreshNow();
setInterval(refreshNow, 10000);
</script>
</body>
</html>
"""


def make_handler(jobs_root: Path, explicit_job: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:
            return

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/api/status":
                query_job = parse_qs(parsed.query).get("job", [""])[0].strip()
                payload = json.dumps(collect_status(jobs_root, explicit_job, query_job=query_job), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif path in ("/", "/index.html"):
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.end_headers()

    return Handler


def main() -> None:
    p = argparse.ArgumentParser(description="Reshadow V9 Live Web Monitor")
    p.add_argument("--jobs-root", type=str, default="/workspace/reshadow_v9_20261214/jobs")
    p.add_argument("--job-dir", type=str, default="")
    p.add_argument("--host", type=str, default="127.0.0.1")
    p.add_argument("--port", type=int, default=8789)
    args = p.parse_args()

    srv = ThreadingHTTPServer((args.host, args.port), make_handler(Path(args.jobs_root), args.job_dir))
    print(f"[V9-Monitor] Listening on http://{args.host}:{args.port} watching {args.job_dir or args.jobs_root}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
