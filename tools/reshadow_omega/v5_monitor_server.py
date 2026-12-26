"""Real-time web dashboard for Reshadow V5 + Phase 1 GPU League training (zero external deps)."""
import argparse
import glob
import http.server
import json
import os
import re
import socketserver
import subprocess
import time
from pathlib import Path

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Reshadow V5 实时训练监控</title>
<style>
  :root {
    --bg: #0b1020; --panel: #121a30; --panel2: #182340; --border: #25345c;
    --text: #e6edf7; --muted: #8ea0c2; --accent: #5aa9ff; --green: #3ddc97;
    --amber: #f7b955; --red: #ff6b6b; --purple: #b388ff; --cyan: #4dd0e1;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 16px 20px; background: var(--bg); color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
    font-size: 13px;
  }
  header {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 12px; margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px solid var(--border);
  }
  .title { display: flex; align-items: center; gap: 10px; font-size: 18px; font-weight: 700; }
  .badge {
    padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 600;
    background: rgba(61,220,151,.15); color: var(--green); border: 1px solid rgba(61,220,151,.4);
  }
  .badge.warn { background: rgba(247,185,85,.15); color: var(--amber); border-color: rgba(247,185,85,.4); }
  .badge.err { background: rgba(255,107,107,.15); color: var(--red); border-color: rgba(255,107,107,.4); }
  .controls { display: flex; align-items: center; gap: 8px; }
  button {
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    padding: 6px 12px; border-radius: 6px; cursor: pointer; font-size: 12px;
  }
  button:hover { border-color: var(--accent); }
  .grid-kpi {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 10px; margin-bottom: 14px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  }
  .kpi .label { color: var(--muted); font-size: 11px; margin-bottom: 4px; }
  .kpi .val { font-size: 20px; font-weight: 700; letter-spacing: .2px; }
  .kpi .sub { color: var(--muted); font-size: 11px; margin-top: 4px; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 12px; margin-bottom: 14px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  }
  .card h3 {
    margin: 0 0 10px 0; font-size: 13px; font-weight: 600; color: var(--text);
    display: flex; justify-content: space-between; align-items: center;
  }
  .legend { display: flex; flex-wrap: wrap; gap: 10px; font-size: 11px; color: var(--muted); }
  .legend span { display: inline-flex; align-items: center; gap: 4px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  svg.chart { width: 100%; height: 200px; display: block; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { padding: 6px 8px; border-bottom: 1px solid var(--border); text-align: left; }
  th { color: var(--muted); font-weight: 600; background: rgba(255,255,255,.02); }
  tr.focus { background: rgba(90,169,255,.08); }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  .good { color: var(--green); font-weight: 600; }
  .bad { color: var(--red); }
  .log-box {
    background: #070b16; border: 1px solid var(--border); border-radius: 8px;
    padding: 10px 12px; height: 340px; overflow-y: auto;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px; line-height: 1.48; white-space: pre-wrap; word-break: break-all;
  }
  .log-line.hl-done { color: var(--green); }
  .log-line.hl-epoch { color: var(--cyan); }
  .log-line.hl-eval { color: var(--amber); }
  .log-line.hl-err { color: var(--red); }
  .bar-wrap { width: 70px; height: 7px; background: #1e2a4a; border-radius: 4px; display: inline-block; vertical-align: middle; margin-left: 6px; overflow: hidden; }
  .bar-fill { height: 100%; background: var(--accent); }
</style>
</head>
<body>
<header>
  <div class="title">
    <span>Reshadow V5 + Phase 1 实时训练监控</span>
    <span id="statusBadge" class="badge">连接中...</span>
  </div>
  <div class="controls">
    <span id="lastUpdate" style="color:var(--muted);font-size:12px;">-</span>
    <button id="toggleBtn" onclick="togglePoll()">暂停刷新</button>
    <button onclick="fetchData()">立即刷新</button>
  </div>
</header>

<div class="grid-kpi">
  <div class="kpi"><div class="label">当前代数 / 阶段</div><div class="val" id="kGen">-</div><div class="sub" id="kPhase">-</div></div>
  <div class="kpi"><div class="label">累计对局 / 样本行</div><div class="val" id="kGames">-</div><div class="sub" id="kThroughput">-</div></div>
  <div class="kpi"><div class="label">最新 WDL / 策略 Loss</div><div class="val" id="kLoss">-</div><div class="sub" id="kDyn">-</div></div>
  <div class="kpi"><div class="label">vs Genesis (裸网 / 8-sim)</div><div class="val" id="kVsGen">-</div><div class="sub" id="kVsGenFocus">-</div></div>
  <div class="kpi"><div class="label">vs Peak1 基准 (裸网 / 8-sim)</div><div class="val" id="kVsPeak">-</div><div class="sub" id="kVsPeakFocus">-</div></div>
  <div class="kpi"><div class="label">RTX 4060 / 系统资源</div><div class="val" id="kGpu">-</div><div class="sub" id="kSys">-</div></div>
</div>

<div class="grid-2">
  <div class="card">
    <h3>
      <span>胜率曲线（按评测代）</span>
      <div class="legend">
        <span><i class="dot" style="background:#5aa9ff"></i>vs Genesis 裸网</span>
        <span><i class="dot" style="background:#3ddc97"></i>vs Genesis 8-sim</span>
        <span><i class="dot" style="background:#f7b955"></i>vs Peak1 裸网</span>
        <span><i class="dot" style="background:#b388ff"></i>vs Peak1 8-sim</span>
      </div>
    </h3>
    <svg id="winChart" class="chart" viewBox="0 0 600 200"></svg>
  </div>
  <div class="card">
    <h3>
      <span>验证损失 &amp; DynamicsAuxHead</span>
      <div class="legend">
        <span><i class="dot" style="background:#5aa9ff"></i>valWdl</span>
        <span><i class="dot" style="background:#f7b955"></i>valPol/3</span>
        <span><i class="dot" style="background:#3ddc97"></i>dynH</span>
        <span><i class="dot" style="background:#b388ff"></i>headKl×10</span>
      </div>
    </h3>
    <svg id="lossChart" class="chart" viewBox="0 0 600 200"></svg>
  </div>
</div>

<div class="grid-2">
  <div class="card">
    <h3><span>最近代数明细</span><span id="genCount" style="color:var(--muted);font-weight:400;"></span></h3>
    <div style="max-height:260px;overflow-y:auto;">
      <table>
        <thead>
          <tr><th>Gen</th><th class="num">Sims</th><th class="num">局/时</th><th class="num">valWdl</th><th class="num">valPol</th><th class="num">dynS</th><th class="num">dynH</th><th class="num">headKl</th></tr>
        </thead>
        <tbody id="genTable"></tbody>
      </table>
    </div>
  </div>
  <div class="card">
    <h3><span>14 卡组最新评测胜率</span><span id="evalTitle" style="color:var(--muted);font-weight:400;">等待 Gen 5 首轮评测...</span></h3>
    <div style="max-height:260px;overflow-y:auto;">
      <table>
        <thead>
          <tr><th>卡组</th><th class="num">vs Genesis 裸网</th><th class="num">vs Genesis 8-sim</th><th class="num">vs Peak1 裸网</th><th class="num">vs Peak1 8-sim</th></tr>
        </thead>
        <tbody id="deckTable"></tbody>
      </table>
    </div>
  </div>
</div>

<div class="card">
  <h3>
    <span>实时训练日志 (league.log tail)</span>
    <label style="font-weight:400;color:var(--muted);font-size:12px;">
      <input type="checkbox" id="autoScroll" checked /> 自动滚到底部
    </label>
  </h3>
  <div id="logBox" class="log-box"></div>
</div>

<script>
let polling = true;
let timer = null;

function fmtPct(v) { return (v === null || v === undefined) ? '-' : (v * 100).toFixed(1) + '%'; }
function fmtNum(v, d=4) { return (v === null || v === undefined) ? '-' : Number(v).toFixed(d); }

function renderSvgChart(svgId, series, yMin, yMax, isPct) {
  const svg = document.getElementById(svgId);
  const W = 600, H = 200, padL = 42, padR = 14, padT = 12, padB = 24;
  const cw = W - padL - padR, ch = H - padT - padB;
  const xs = [];
  series.forEach(s => s.pts.forEach(p => xs.push(p.x)));
  if (!xs.length) {
    svg.innerHTML = `<text x="${W/2}" y="${H/2}" fill="#8ea0c2" text-anchor="middle" font-size="12">暂无数据点，等待完成...</text>`;
    return;
  }
  const minX = Math.min(...xs), maxX = Math.max(...xs, minX + 1);
  if (yMin === null || yMax === null) {
    const ys = [];
    series.forEach(s => s.pts.forEach(p => { if (p.y !== null && p.y !== undefined) ys.push(p.y); }));
    yMin = ys.length ? Math.min(0, Math.min(...ys)) : 0;
    yMax = ys.length ? Math.max(0.1, Math.max(...ys) * 1.1) : 1;
  }
  const sx = x => padL + ((x - minX) / Math.max(1e-6, maxX - minX)) * cw;
  const sy = y => padT + (1 - (Math.max(yMin, Math.min(yMax, y)) - yMin) / Math.max(1e-6, yMax - yMin)) * ch;

  let html = '';
  for (let i = 0; i <= 4; i++) {
    const v = yMin + (yMax - yMin) * (i / 4);
    const y = sy(v);
    html += `<line x1="${padL}" y1="${y}" x2="${W-padR}" y2="${y}" stroke="#223055" stroke-dasharray="3,3" />`;
    const lbl = isPct ? (v * 100).toFixed(0) + '%' : v.toFixed(2);
    html += `<text x="${padL-6}" y="${y+4}" fill="#8ea0c2" text-anchor="end" font-size="10">${lbl}</text>`;
  }
  if (isPct) {
    const y50 = sy(0.5);
    html += `<line x1="${padL}" y1="${y50}" x2="${W-padR}" y2="${y50}" stroke="#445a8c" stroke-width="1.2" />`;
  }
  series.forEach(s => {
    const valid = s.pts.filter(p => p.y !== null && p.y !== undefined);
    if (!valid.length) return;
    const d = valid.map((p, idx) => `${idx===0?'M':'L'}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(' ');
    html += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="2" />`;
    valid.forEach(p => {
      html += `<circle cx="${sx(p.x).toFixed(1)}" cy="${sy(p.y).toFixed(1)}" r="3" fill="${s.color}"><title>Gen ${p.x}: ${isPct?fmtPct(p.y):fmtNum(p.y)}</title></circle>`;
    });
  });
  html += `<text x="${padL}" y="${H-6}" fill="#8ea0c2" font-size="10">Gen ${minX}</text>`;
  html += `<text x="${W-padR}" y="${H-6}" fill="#8ea0c2" text-anchor="end" font-size="10">Gen ${maxX}</text>`;
  svg.innerHTML = html;
}

async function fetchData() {
  try {
    const res = await fetch('/api/status', { cache: 'no-store' });
    const d = await res.json();
    document.getElementById('lastUpdate').textContent = '更新于 ' + new Date().toLocaleTimeString();

    const badge = document.getElementById('statusBadge');
    if (d.process && d.process.alive) {
      badge.textContent = `运行中 PID ${d.process.pid}`;
      badge.className = 'badge';
    } else {
      badge.textContent = '进程未运行';
      badge.className = 'badge err';
    }

    const gens = d.progress || [];
    const last = gens.length ? gens[gens.length - 1] : null;
    document.getElementById('kGen').textContent = d.current_gen_label || (last ? `Gen ${last.gen}` : 'Gen 1');
    document.getElementById('kPhase').textContent = d.live_phase || '-';

    const totalGames = gens.reduce((a, g) => a + (g.games || 0), 0);
    const totalRows = gens.reduce((a, g) => a + (g.rows || 0), 0);
    document.getElementById('kGames').textContent = `${totalGames.toLocaleString()} 局`;
    const gph = last && last.games_per_hour ? `${Math.round(last.games_per_hour)} 局/时` : (d.est_gph ? `~${d.est_gph} 局/时` : '-');
    document.getElementById('kThroughput').textContent = `${totalRows.toLocaleString()} 步 · ${gph}`;

    if (last && last.train) {
      document.getElementById('kLoss').textContent = `${fmtNum(last.train.valWdl,3)} / ${fmtNum(last.train.valPol,3)}`;
      document.getElementById('kDyn').textContent = `dynS=${fmtNum(last.train.dynS,4)} dynH=${fmtNum(last.train.dynH,4)} KL=${fmtNum(last.train.headKl,4)}`;
    } else {
      document.getElementById('kLoss').textContent = '-';
      document.getElementById('kDyn').textContent = '-';
    }

    const lastEvalGen = [...gens].reverse().find(g => g.eval_bare || g.eval_sims8);
    if (lastEvalGen) {
      document.getElementById('kVsGen').textContent = `${fmtPct(lastEvalGen.eval_bare?.avg)} / ${fmtPct(lastEvalGen.eval_sims8?.avg)}`;
      document.getElementById('kVsGenFocus').textContent = `虫妖 ${fmtPct(lastEvalGen.eval_bare?.roach)}/${fmtPct(lastEvalGen.eval_sims8?.roach)} · 造物 ${fmtPct(lastEvalGen.eval_bare?.artifact)}/${fmtPct(lastEvalGen.eval_sims8?.artifact)}`;
      document.getElementById('kVsPeak').textContent = `${fmtPct(lastEvalGen.vs_bench_bare?.avg)} / ${fmtPct(lastEvalGen.vs_bench_sims8?.avg)}`;
      document.getElementById('kVsPeakFocus').textContent = `虫妖 ${fmtPct(lastEvalGen.vs_bench_bare?.roach)}/${fmtPct(lastEvalGen.vs_bench_sims8?.roach)} · 造物 ${fmtPct(lastEvalGen.vs_bench_bare?.artifact)}/${fmtPct(lastEvalGen.vs_bench_sims8?.artifact)}`;
    } else {
      document.getElementById('kVsGen').textContent = '待 Gen 5';
      document.getElementById('kVsGenFocus').textContent = '每 5 代自动评测';
      document.getElementById('kVsPeak').textContent = '待 Gen 5';
      document.getElementById('kVsPeakFocus').textContent = '封存基准 peak1.rnet';
    }

    if (d.gpu) {
      document.getElementById('kGpu').textContent = `${d.gpu.util}% · ${d.gpu.mem_used}/${d.gpu.mem_total} MiB`;
      document.getElementById('kSys').textContent = `温度 ${d.gpu.temp}°C · 负载 ${d.load_avg} · 磁盘剩 ${d.disk_free}`;
    }

    renderSvgChart('winChart', [
      { color: '#5aa9ff', pts: gens.filter(g => g.eval_bare).map(g => ({ x: g.gen, y: g.eval_bare.avg })) },
      { color: '#3ddc97', pts: gens.filter(g => g.eval_sims8).map(g => ({ x: g.gen, y: g.eval_sims8.avg })) },
      { color: '#f7b955', pts: gens.filter(g => g.vs_bench_bare).map(g => ({ x: g.gen, y: g.vs_bench_bare.avg })) },
      { color: '#b388ff', pts: gens.filter(g => g.vs_bench_sims8).map(g => ({ x: g.gen, y: g.vs_bench_sims8.avg })) },
    ], 0, 1, true);

    renderSvgChart('lossChart', [
      { color: '#5aa9ff', pts: gens.filter(g => g.train).map(g => ({ x: g.gen, y: g.train.valWdl })) },
      { color: '#f7b955', pts: gens.filter(g => g.train && g.train.valPol != null).map(g => ({ x: g.gen, y: g.train.valPol / 3.0 })) },
      { color: '#3ddc97', pts: gens.filter(g => g.train).map(g => ({ x: g.gen, y: g.train.dynH })) },
      { color: '#b388ff', pts: gens.filter(g => g.train && g.train.headKl != null).map(g => ({ x: g.gen, y: g.train.headKl * 10.0 })) },
    ], 0, null, false);

    document.getElementById('genCount').textContent = `共完成 ${gens.length} 代`;
    document.getElementById('genTable').innerHTML = [...gens].reverse().slice(0, 30).map(g => `
      <tr>
        <td><b>Gen ${g.gen}</b></td>
        <td class="num">${g.sims}</td>
        <td class="num">${g.games_per_hour ? Math.round(g.games_per_hour) : '-'}</td>
        <td class="num">${fmtNum(g.train?.valWdl, 4)}</td>
        <td class="num">${fmtNum(g.train?.valPol, 4)}</td>
        <td class="num">${fmtNum(g.train?.dynS, 4)}</td>
        <td class="num">${fmtNum(g.train?.dynH, 4)}</td>
        <td class="num">${fmtNum(g.train?.headKl, 4)}</td>
      </tr>
    `).join('');

    if (d.latest_decks && d.latest_decks.decks && d.latest_decks.decks.length) {
      document.getElementById('evalTitle').textContent = `Gen ${d.latest_decks.gen} 详细战绩`;
      document.getElementById('deckTable').innerHTML = d.latest_decks.decks.map(row => {
        const isFocus = row.name.includes('虫妖') || row.name.includes('造物');
        const cell = v => {
          if (v === null || v === undefined) return '<td class="num">-</td>';
          const cls = v >= 0.55 ? 'good' : (v < 0.45 ? 'bad' : '');
          return `<td class="num ${cls}">${(v*100).toFixed(1)}%<span class="bar-wrap"><span class="bar-fill" style="width:${Math.round(v*100)}%"></span></span></td>`;
        };
        return `<tr class="${isFocus?'focus':''}"><td>${isFocus?'★ ':''}${row.name}</td>${cell(row.gen_bare)}${cell(row.gen_sims8)}${cell(row.peak_bare)}${cell(row.peak_sims8)}</tr>`;
      }).join('');
    }

    const logBox = document.getElementById('logBox');
    const lines = d.log_tail || [];
    logBox.innerHTML = lines.map(line => {
      let cls = 'log-line';
      if (line.includes('DONE {')) cls += ' hl-done';
      else if (line.includes('TRAIN_EPOCH')) cls += ' hl-epoch';
      else if (line.includes('eval-') || line.includes('bench-')) cls += ' hl-eval';
      else if (line.includes('Traceback') || line.includes('Error') || line.includes('EXIT=1')) cls += ' hl-err';
      const esc = line.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
      return `<div class="${cls}">${esc}</div>`;
    }).join('');
    if (document.getElementById('autoScroll').checked) {
      logBox.scrollTop = logBox.scrollHeight;
    }
  } catch (e) {
    document.getElementById('statusBadge').textContent = '拉取失败: ' + e.message;
    document.getElementById('statusBadge').className = 'badge err';
  }
}

function togglePoll() {
  polling = !polling;
  document.getElementById('toggleBtn').textContent = polling ? '暂停刷新' : '恢复刷新';
}

fetchData();
timer = setInterval(() => { if (polling) fetchData(); }, 3000);
</script>
</body>
</html>
"""


def get_gpu_info():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader,nounits"],
            text=True, timeout=3,
        ).strip().splitlines()[0]
        util, used, total, temp = [x.strip() for x in out.split(",")]
        return {"util": util, "mem_used": used, "mem_total": total, "temp": temp}
    except Exception:
        return None


def get_process_info():
    try:
        out = subprocess.check_output(["pgrep", "-af", "run_v5_league.py"], text=True, timeout=2).strip()
        for line in out.splitlines():
            parts = line.split(None, 1)
            if parts and parts[0].isdigit():
                return {"alive": True, "pid": int(parts[0]), "cmd": parts[1] if len(parts) > 1 else ""}
    except Exception:
        pass
    return {"alive": False, "pid": None, "cmd": ""}


def get_disk_free(path: Path):
    try:
        st = os.statvfs(str(path))
        gb = (st.f_bavail * st.f_frsize) / (1024 ** 3)
        return f"{gb:.1f} GiB"
    except Exception:
        return "-"


def read_tail_lines(path: Path, max_lines: int = 160):
    if not path.exists():
        return []
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            if size > 128 * 1024:
                f.seek(size - 128 * 1024)
            data = f.read().decode("utf-8", errors="replace")
        return data.splitlines()[-max_lines:]
    except Exception:
        return []


def collect_latest_decks(work_dir: Path):
    bare_files = sorted(glob.glob(str(work_dir / "eval_gen*_bare.json")))
    if not bare_files:
        return None
    latest_bare = Path(bare_files[-1])
    m = re.search(r"eval_gen(\d+)_bare\.json", latest_bare.name)
    if not m:
        return None
    gen = int(m.group(1))
    def load_decks(p: Path):
        if not p.exists():
            return {}
        try:
            return (json.loads(p.read_text(encoding="utf-8")).get("decks") or {})
        except Exception:
            return {}
    d_gb = load_decks(work_dir / f"eval_gen{gen:03d}_bare.json")
    d_gs = load_decks(work_dir / f"eval_gen{gen:03d}_sims8.json")
    d_pb = load_decks(work_dir / f"eval_gen{gen:03d}_vs_bench_bare.json")
    d_ps = load_decks(work_dir / f"eval_gen{gen:03d}_vs_bench_sims8.json")
    names = sorted(set(d_gb) | set(d_gs) | set(d_pb) | set(d_ps),
                   key=lambda n: (0 if ("虫妖" in n or "造物" in n) else 1, n))
    rows = []
    for name in names:
        rows.append({
            "name": name,
            "gen_bare": (d_gb.get(name) or {}).get("winRate"),
            "gen_sims8": (d_gs.get(name) or {}).get("winRate"),
            "peak_bare": (d_pb.get(name) or {}).get("winRate"),
            "peak_sims8": (d_ps.get(name) or {}).get("winRate"),
        })
    return {"gen": gen, "decks": rows}


def build_status(work_dir: Path):
    progress = []
    prog_path = work_dir / "league_progress.jsonl"
    if prog_path.exists():
        for line in prog_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                progress.append(json.loads(line))
            except Exception:
                pass

    log_tail = read_tail_lines(work_dir / "league.log", 160)
    current_gen_label = f"Gen {progress[-1]['gen'] + 1}" if progress else "Gen 1"
    live_phase = "等待中"
    for line in reversed(log_tail):
        if "Stage 5 Gumbel 联赛自对弈进度" in line:
            live_phase = line.split("·", 1)[-1].strip()
            break
        if "TRAIN_EPOCH" in line:
            live_phase = "GPU 训练中: " + line.strip()[:90]
            break
        m = re.search(r"\[(gen\d+)-(collect|train|eval-\w+|bench-\w+)\]", line)
        if m:
            current_gen_label = m.group(1).upper()
            live_phase = f"阶段: {m.group(2)}"
            break

    try:
        load1, load5, _ = os.getloadavg()
        load_str = f"{load1:.1f} / {load5:.1f}"
    except Exception:
        load_str = "-"

    return {
        "timestamp": time.time(),
        "work_dir": str(work_dir),
        "process": get_process_info(),
        "gpu": get_gpu_info(),
        "load_avg": load_str,
        "disk_free": get_disk_free(work_dir),
        "progress": progress,
        "current_gen_label": current_gen_label,
        "live_phase": live_phase,
        "latest_decks": collect_latest_decks(work_dir),
        "log_tail": log_tail,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--work-dir", required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args()
    work_dir = Path(args.work_dir).resolve()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):
            pass

        def do_GET(self):
            if self.path.startswith("/api/status"):
                payload = json.dumps(build_status(work_dir), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

    class ReuseTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True

    with ReuseTCPServer((args.host, args.port), Handler) as httpd:
        print(f"[v5-monitor] Serving http://{args.host}:{args.port} for {work_dir}", flush=True)
        httpd.serve_forever()


if __name__ == "__main__":
    main()
