const http = require('http');
const { execFile } = require('child_process');

const PORT = Number(process.env.MONITOR_PORT || 8788);
const SSH_HOST = process.env.AUTODL_HOST || 'root@connect.westc.seetacloud.com';
const SSH_PORT = process.env.AUTODL_PORT || '17471';
const RUN_DIR = process.env.AUTODL_RUN_DIR || '/root/autodl-tmp/train-v6-20k';

let cache = {
  ok: false,
  updatedAt: null,
  error: 'Initializing...',
  gpu: '',
  proc: '',
  disk: '',
  files: [],
  metrics: [],
  logTail: '',
  stageSummary: '连接云端中...',
};

const REMOTE_CMD = `
echo "===GPU==="
nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw --format=csv,noheader 2>/dev/null || true
echo "===PROC==="
ps -eo pid,pcpu,pmem,etime,cmd | grep -E "DeckSearch|train_omega" | grep -v grep | head -n 6 || true
echo "===DISK==="
df -h /root/autodl-tmp | tail -n 1 || true
echo "===FILES==="
ls -lh --time-style=+"%H:%M:%S" ${RUN_DIR}/*.pt ${RUN_DIR}/*.rnet ${RUN_DIR}/*.otraj 2>/dev/null | awk '{print $5, $6, $7}' || true
echo "===METRICS==="
for f in ${RUN_DIR}/bc-metrics.json ${RUN_DIR}/stage4_metrics.json ${RUN_DIR}/stage5_gen*_metrics.json; do
  [ -f "$f" ] && echo "FILE:$(basename "$f")" && cat "$f" && echo ""
done
echo "===GENEVAL==="
for f in ${RUN_DIR}/gen_eval_*.json; do
  [ -f "$f" ] && echo "FILE:$(basename "$f")" && cat "$f" && echo ""
done
echo "===GENBO10==="
for f in ${RUN_DIR}/gen_bo10_*.json; do
  [ -f "$f" ] && echo "FILE:$(basename "$f")" && cat "$f" && echo ""
done
echo "===LOG==="
tail -n 90 ${RUN_DIR}/train.log 2>/dev/null || true
`;

function poll() {
  const env = { ...process.env, SSH_ASKPASS_REQUIRE: 'force', DISPLAY: '1' };
  execFile('ssh', [
    '-o', 'StrictHostKeyChecking=no',
    '-o', 'ConnectTimeout=8',
    '-p', SSH_PORT,
    SSH_HOST,
    REMOTE_CMD,
  ], { env, timeout: 15000, maxBuffer: 2 * 1024 * 1024 }, (err, stdout, stderr) => {
    if (err) {
      cache = { ...cache, ok: false, updatedAt: new Date().toLocaleTimeString(), error: stderr || err.message };
      return;
    }
    const part = (name, next) => {
      const i = stdout.indexOf(`===${name}===`);
      if (i < 0) return '';
      const start = i + `===${name}===`.length;
      const end = next ? stdout.indexOf(`===${next}===`, start) : stdout.length;
      return stdout.slice(start, end < 0 ? stdout.length : end).trim();
    };
    const gpu = part('GPU', 'PROC');
    const proc = part('PROC', 'DISK');
    const disk = part('DISK', 'FILES');
    const filesRaw = part('FILES', 'METRICS');
    const metricsRaw = part('METRICS', 'GENEVAL');
    const genEvalRaw = part('GENEVAL', 'GENBO10');
    const genBo10Raw = part('GENBO10', 'LOG');
    const logTail = part('LOG', null);

    const bo10ByLabel = {};
    for (const block of genBo10Raw.split('FILE:').slice(1)) {
      const nl = block.indexOf('\n');
      if (nl < 0) continue;
      try {
        const o = JSON.parse(block.slice(nl + 1).trim());
        if (o && o.label) bo10ByLabel[o.label] = o;
      } catch {}
    }

    const genEvals = [];
    for (const block of genEvalRaw.split('FILE:').slice(1)) {
      const nl = block.indexOf('\n');
      if (nl < 0) continue;
      try {
        const g = JSON.parse(block.slice(nl + 1).trim());
        if (g && g.label && bo10ByLabel[g.label]) g.bo10 = bo10ByLabel[g.label];
        genEvals.push(g);
      } catch {}
    }
    const evalRank = s => {
      if (s === 'stage4_bc') return -2;
      if (s === 'stage4_bootstrap') return -1;
      const m = /^stage5_gen(\d+)$/.exec(s || '');
      return m ? Number(m[1]) : 999;
    };
    genEvals.sort((a, b) => evalRank(a.label) - evalRank(b.label));

    const metrics = [];
    for (const block of metricsRaw.split('FILE:').slice(1)) {
      const nl = block.indexOf('\n');
      if (nl < 0) continue;
      const name = block.slice(0, nl).trim();
      try {
        const obj = JSON.parse(block.slice(nl + 1).trim());
        metrics.push({ name, ...obj });
      } catch {}
    }

    let stageSummary = '运行中';
    const lines = logTail.split('\n').filter(Boolean);
    for (let i = lines.length - 1; i >= 0; i--) {
      if (/\[Stage |\[Eval\]|Epoch /.test(lines[i])) {
        stageSummary = lines[i].replace(/^\[[^\]]+\]\s*/, '');
        break;
      }
    }

    cache = {
      ok: true,
      updatedAt: new Date().toLocaleTimeString(),
      error: null,
      gpu,
      proc,
      disk,
      files: filesRaw ? filesRaw.split('\n').filter(Boolean) : [],
      metrics,
      genEvals,
      logTail,
      stageSummary,
    };
  });
}

poll();
setInterval(poll, 8000);

const HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>Reshadow-Omega 20K 云端训练实时看板</title>
<style>
  body { margin: 0; background: #0f1117; color: #e6edf3; font-family: "Segoe UI", system-ui, sans-serif; padding: 18px 24px; }
  h1 { margin: 0 0 6px; font-size: 20px; color: #58a6ff; }
  .sub { color: #8b949e; font-size: 13px; margin-bottom: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 12px; margin-bottom: 14px; }
  .card { background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 12px 14px; }
  .card h3 { margin: 0 0 8px; font-size: 13px; color: #8b949e; text-transform: uppercase; letter-spacing: .5px; }
  .val { font-size: 14px; font-family: Consolas, monospace; white-space: pre-wrap; word-break: break-all; }
  .ok { color: #3fb950; } .err { color: #f85149; }
  pre { background: #0d1117; border: 1px solid #30363d; border-radius: 10px; padding: 14px; font-size: 12.5px; line-height: 1.5; max-height: 58vh; overflow: auto; white-space: pre-wrap; margin: 0; font-family: Consolas, monospace; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { border-bottom: 1px solid #21262d; padding: 5px 8px; text-align: left; }
  th { color: #8b949e; }
</style>
</head>
<body>
  <h1>🚀 Reshadow-Omega 20,000 局云端训练监控 (RTX 4080 SUPER)</h1>
  <div class="sub" id="meta">加载中...</div>
  <div class="grid">
    <div class="card"><h3>当前阶段</h3><div class="val" id="stage">-</div></div>
    <div class="card"><h3>GPU 状态</h3><div class="val" id="gpu">-</div></div>
    <div class="card"><h3>进程 & 磁盘</h3><div class="val" id="proc">-</div></div>
  </div>
  <div class="card" style="margin-bottom:14px" id="genEvalWrap" hidden>
    <h3>🏆 每代实时对战评测（0搜索裸网络 · vs Legacy 128局 + 固定守门员 stage4_bc 专项 BO10）</h3>
    <table id="genEvalTbl"><thead><tr><th>模型代次</th><th>vs Legacy (128局)</th><th>虫妖 vs 中速皇 (BO10)</th><th>造物鱼 vs 中速皇 (BO10)</th><th>虫妖 vs 混土法 (BO10)</th><th>95% CI (Legacy)</th></tr></thead><tbody></tbody></table>
  </div>
  <div class="card" style="margin-bottom:14px" id="metricsWrap" hidden>
    <h3>各代训练指标</h3>
    <table id="metricsTbl"><thead><tr><th>阶段</th><th>valPolicyLoss</th><th>valWdlLoss</th><th>rnadKl</th><th>BelTop10</th><th>TrainRows</th></tr></thead><tbody></tbody></table>
  </div>
  <div class="card">
    <h3>实时训练日志 (train.log)</h3>
    <pre id="log">等待日志...</pre>
  </div>
<script>
async function refresh() {
  try {
    const r = await fetch('/api/status');
    const d = await r.json();
    document.getElementById('meta').innerHTML =
      (d.ok ? '<span class="ok">● 在线</span>' : '<span class="err">● 离线: ' + (d.error || '') + '</span>') +
      ' | 更新时间: ' + (d.updatedAt || '-') + ' | 每 8 秒自动刷新 | 目录: ${RUN_DIR}';
    document.getElementById('stage').textContent = d.stageSummary || '-';
    document.getElementById('gpu').textContent = d.gpu || '等待 GPU 推理/训练启动...';
    document.getElementById('proc').textContent = (d.proc || '无活动进程') + '\\n磁盘: ' + (d.disk || '-');
    const logEl = document.getElementById('log');
    const atBottom = logEl.scrollTop + logEl.clientHeight >= logEl.scrollHeight - 40;
    logEl.textContent = d.logTail || '暂无日志';
    if (atBottom) logEl.scrollTop = logEl.scrollHeight;
    if (d.genEvals && d.genEvals.length) {
      document.getElementById('genEvalWrap').hidden = false;
      const tb = document.querySelector('#genEvalTbl tbody');
      const fmtBo10 = x => {
        if (!x) return '<span style="color:#6e7681">-</span>';
        const score = x.wins + '-' + x.losses + (x.draws ? '-' + x.draws : '');
        const pct = Math.round(x.winRate * 100) + '%';
        const c = x.winRate >= 0.6 ? '#3fb950' : x.winRate >= 0.4 ? '#58a6ff' : '#f0883e';
        return '<span style="color:' + c + ';font-weight:bold">' + score + '</span> <span style="color:#8b949e">(' + pct + ')</span>';
      };
      tb.innerHTML = d.genEvals.map(g => {
        const wr = (g.winRate * 100).toFixed(1) + '%';
        const ci = '[' + (g.low95 * 100).toFixed(1) + '%, ' + (g.high95 * 100).toFixed(1) + '%]';
        const color = g.winRate >= 0.85 ? '#3fb950' : g.winRate >= 0.78 ? '#58a6ff' : '#e6edf3';
        const b = g.bo10 || {};
        return '<tr><td><b>' + g.label + '</b></td><td style="color:' + color + ';font-weight:bold">' + wr + '</td><td>' + fmtBo10(b.roach_vs_sword) + '</td><td>' + fmtBo10(b.artifact_vs_sword) + '</td><td>' + fmtBo10(b.roach_vs_rune) + '</td><td style="color:#8b949e">' + ci + '</td></tr>';
      }).join('');
    }
    if (d.metrics && d.metrics.length) {
      document.getElementById('metricsWrap').hidden = false;
      const tb = document.querySelector('#metricsTbl tbody');
      const mRank = s => {
        if (s === 'bc-metrics.json') return -2;
        if (s === 'stage4_metrics.json') return -1;
        const mm = /gen(\d+)_/.exec(s || '');
        return mm ? Number(mm[1]) : 999;
      };
      const sorted = [...d.metrics].sort((a, b) => mRank(a.name) - mRank(b.name));
      tb.innerHTML = sorted.map(m => {
        const fm = m.finalMetrics || {};
        const vp = fm.valPolicyLoss != null ? Number(fm.valPolicyLoss).toFixed(4) : '-';
        const vw = fm.valWdlLoss != null ? Number(fm.valWdlLoss).toFixed(4) : '-';
        const kl = fm.rnadKl != null ? Number(fm.rnadKl).toFixed(4) : '-';
        const bel = m.beliefRecall && m.beliefRecall.modelTop10Recall != null ? (m.beliefRecall.modelTop10Recall * 100).toFixed(2) + '%' : '-';
        const n = m.trainSamples || '-';
        return '<tr><td>' + m.name.replace('_metrics.json','').replace('-metrics.json','') + '</td><td>' + vp + '</td><td>' + vw + '</td><td>' + kl + '</td><td>' + bel + '</td><td>' + n + '</td></tr>';
      }).join('');
    }
  } catch (e) {}
}
refresh();
setInterval(refresh, 5000);
</script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.url === '/api/status') {
    res.writeHead(200, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify(cache));
    return;
  }
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(HTML);
}).listen(PORT, '127.0.0.1', () => {
  console.log(`AutoDL Training Monitor listening at http://127.0.0.1:${PORT}`);
});
