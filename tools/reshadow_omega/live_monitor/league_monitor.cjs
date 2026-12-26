const http = require("http");
const fs = require("fs");
const path = require("path");

const PORT = Number(process.env.LEAGUE_PORT || 8789);
const REPLAY_DIR = process.env.LEAGUE_REPLAY_DIR || "e:\\text\\reshadow\\game\\build\\replays\\league\\replays";
const LADDER_DECKS_DIR = process.env.LEAGUE_DECKS_DIR || "e:\\text\\reshadow\\game\\decks\\ladder-sv2-01";
const TOTAL_GAMES = Number(process.env.LEAGUE_TOTAL_GAMES || 2730);
const GAMES_PER_PAIR = Number(process.env.LEAGUE_GAMES_PER_PAIR || 30);

function deckFingerprint(cards) {
  if (!Array.isArray(cards)) return "";
  return cards
    .map(c => [Number(c.cardId ?? c.card_id ?? 0), Number(c.count ?? 0)])
    .sort((a, b) => a[0] - b[0])
    .map(([id, cnt]) => `${id}x${cnt}`)
    .join(",");
}

// 从真实天梯卡组目录建立「卡表指纹 -> 真实卡组名/职业」映射
const realDeckByFp = new Map();
const allRealDecks = [];
if (fs.existsSync(LADDER_DECKS_DIR)) {
  const dfiles = fs.readdirSync(LADDER_DECKS_DIR).filter(f => f.endsWith(".deck.json") && !f.startsWith("official")).sort();
  for (const df of dfiles) {
    try {
      const dj = JSON.parse(fs.readFileSync(path.join(LADDER_DECKS_DIR, df), "utf8"));
      const fp = deckFingerprint(dj.cards);
      const info = { name: dj.name || df, clan: dj.leader_clan || dj.leaderClan || "" };
      if (fp) realDeckByFp.set(fp, info);
      allRealDecks.push(info);
    } catch {}
  }
}

function resolveDeckName(deckObj, fallbackLabel) {
  const fp = deckFingerprint(deckObj?.cards);
  if (fp && realDeckByFp.has(fp)) return realDeckByFp.get(fp).name;
  return fallbackLabel || deckObj?.name || "未知卡组";
}

// 内存缓存已解析过的 replay 文件元数据，避免重复读盘
const cache = new Map();
const startWall = Date.now();
let initialCount = null;

function scanReplays() {
  if (!fs.existsSync(REPLAY_DIR)) {
    return { total: TOTAL_GAMES, completed: 0, ratePerMin: 0, etaMin: null, ranking: [], matrix: {}, recent: [] };
  }
  const files = fs.readdirSync(REPLAY_DIR).filter(f => f.endsWith(".replay.json"));
  for (const f of files) {
    if (cache.has(f)) continue;
    // 只统计当前联赛范围内的局（g01..g{GAMES_PER_PAIR}）
    const m = /_g(\d+)\.replay\.json$/i.exec(f);
    const gNum = m ? parseInt(m[1], 10) : 0;
    if (gNum > GAMES_PER_PAIR) continue;
    const full = path.join(REPLAY_DIR, f);
    try {
      const stat = fs.statSync(full);
      const raw = JSON.parse(fs.readFileSync(full, "utf8"));
      cache.set(f, {
        file: f,
        mtime: stat.mtimeMs,
        p0: resolveDeckName(raw.deck0, raw.player0Label),
        p1: resolveDeckName(raw.deck1, raw.player1Label),
        c0: raw.deck0?.leaderClan || "",
        c1: raw.deck1?.leaderClan || "",
        winner: raw.winner,
        turns: raw.turnCount || 0,
        steps: Array.isArray(raw.steps) ? raw.steps.length : 0,
      });
    } catch {
      // 正在写入中的文件，下轮再读
    }
  }

  const entries = Array.from(cache.values());
  const completed = entries.length;
  if (initialCount === null) initialCount = completed;

  // 统计每个卡组与两两对阵
  const deckClan = new Map();
  const stats = new Map(); // name -> { wins, games }
  const pair = new Map();  // "A||B" -> { wins, games }

  function ensureDeck(name, clan) {
    if (!deckClan.has(name) && clan) deckClan.set(name, clan);
    if (!stats.has(name)) stats.set(name, { wins: 0, games: 0 });
  }
  function addPair(a, b, w) {
    const k = a + "||" + b;
    let obj = pair.get(k);
    if (!obj) { obj = { wins: 0, games: 0 }; pair.set(k, obj); }
    obj.wins += w;
    obj.games += 1;
  }

  for (const d of allRealDecks) ensureDeck(d.name, d.clan);

  for (const e of entries) {
    ensureDeck(e.p0, e.c0);
    ensureDeck(e.p1, e.c1);
    const w0 = e.winner === 0 ? 1 : (e.winner === 1 ? 0 : 0.5);
    const w1 = 1 - w0;
    stats.get(e.p0).wins += w0; stats.get(e.p0).games += 1;
    stats.get(e.p1).wins += w1; stats.get(e.p1).games += 1;
    addPair(e.p0, e.p1, w0);
    addPair(e.p1, e.p0, w1);
  }

  const ranking = Array.from(stats.entries())
    .map(([name, s]) => ({
      name,
      clan: deckClan.get(name) || "",
      wins: Number(s.wins.toFixed(1)),
      games: s.games,
      rate: s.games > 0 ? s.wins / s.games : 0,
    }))
    .sort((a, b) => b.rate - a.rate || b.games - a.games);

  const names = ranking.map(r => r.name);
  const matrix = {};
  for (const r of names) {
    matrix[r] = {};
    for (const c of names) {
      if (r === c) { matrix[r][c] = null; continue; }
      const p = pair.get(r + "||" + c);
      matrix[r][c] = p ? { wins: Number(p.wins.toFixed(1)), games: p.games, rate: p.wins / p.games } : { wins: 0, games: 0, rate: null };
    }
  }

  // 近 5 分钟滚动速率
  const now = Date.now();
  const recent5m = entries.filter(e => now - e.mtime <= 5 * 60 * 1000).length;
  const elapsedMin = Math.max(0.1, (now - startWall) / 60000);
  const ratePerMin = recent5m > 0 ? recent5m / Math.min(5, Math.max(1, elapsedMin)) : (completed - initialCount) / elapsedMin;
  const etaMin = ratePerMin > 0.05 ? Math.max(0, (TOTAL_GAMES - completed) / ratePerMin) : null;

  const recent = entries
    .slice()
    .sort((a, b) => b.mtime - a.mtime)
    .slice(0, 12);

  return {
    total: TOTAL_GAMES,
    completed,
    gamesPerPair: GAMES_PER_PAIR,
    ratePerMin: Number(ratePerMin.toFixed(2)),
    etaMin: etaMin !== null ? Number(etaMin.toFixed(1)) : null,
    ranking,
    names,
    matrix,
    recent,
    updatedAt: new Date().toLocaleTimeString(),
  };
}

const HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>Reshadow Omega V5 联赛实时矩阵监控</title>
<style>
  :root { --bg:#0b0f1a; --card:#131a2a; --line:#24304a; --gold:#fde047; --text:#e5e7eb; --muted:#94a3b8; }
  * { box-sizing:border-box; }
  body { margin:0; padding:18px 22px; background:var(--bg); color:var(--text); font-family:"Segoe UI","Microsoft YaHei",sans-serif; }
  h1 { margin:0 0 12px; font-size:20px; color:var(--gold); display:flex; align-items:center; justify-content:space-between; }
  .sub { font-size:12px; color:var(--muted); font-weight:normal; }
  .bar-box { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px 16px; margin-bottom:16px; }
  .stats { display:flex; gap:24px; flex-wrap:wrap; margin-bottom:10px; font-size:14px; }
  .stats b { color:var(--gold); font-size:16px; }
  .progress { width:100%; height:14px; background:#1e293b; border-radius:7px; overflow:hidden; }
  .fill { height:100%; background:linear-gradient(90deg,#38bdf8,#fde047); transition:width .4s ease; }
  .grid { display:grid; grid-template-columns:360px 1fr; gap:16px; align-items:start; }
  @media (max-width:1100px) { .grid { grid-template-columns:1fr; } }
  .panel { background:var(--card); border:1px solid var(--line); border-radius:10px; padding:14px; overflow:auto; }
  .panel h2 { margin:0 0 10px; font-size:15px; color:#38bdf8; }
  table { border-collapse:collapse; width:100%; font-size:12px; }
  th, td { border:1px solid #1e293b; padding:5px 6px; text-align:center; white-space:nowrap; }
  th { background:#0f172a; color:#cbd5e1; position:sticky; top:0; }
  td.name { text-align:left; font-weight:600; color:#f8fafc; }
  .wbar { display:inline-block; height:8px; border-radius:4px; background:#38bdf8; vertical-align:middle; margin-right:6px; }
  .recent { margin-top:16px; }
  .recent-row { font-size:12px; padding:5px 0; border-bottom:1px solid #1e293b; display:flex; justify-content:space-between; color:#cbd5e1; }
  .win0 { color:#4ade80; font-weight:600; }
  .win1 { color:#f87171; font-weight:600; }
</style>
</head>
<body>
  <h1>
    <span>⚔ Reshadow Omega V5 · 14 套真实卡组双 32 联赛实时监控</span>
    <span class="sub" id="updated">连接中...</span>
  </h1>
  <div class="bar-box">
    <div class="stats">
      <span>已完成：<b id="done">-</b> / <span id="total">2730</span> 局 (<b id="pct">0%</b>)</span>
      <span>实时速率：<b id="rate">-</b> 局/分钟</span>
      <span>预计剩余：<b id="eta">-</b></span>
      <span>配置：<b>N=32 · depth=32 · 30局/组</b></span>
    </div>
    <div class="progress"><div class="fill" id="fill" style="width:0%"></div></div>
  </div>
  <div class="grid">
    <div class="panel">
      <h2>🏆 实时总胜率排行</h2>
      <table id="rankTbl">
        <thead><tr><th>#</th><th>卡组</th><th>职业</th><th>胜/场</th><th>胜率</th></tr></thead>
        <tbody></tbody>
      </table>
      <div class="recent">
        <h2>🕒 最新完成对局</h2>
        <div id="recentList"></div>
      </div>
    </div>
    <div class="panel">
      <h2>📊 实时 14 × 14 对阵胜率矩阵（行 vs 列）</h2>
      <table id="matTbl"></table>
    </div>
  </div>
<script>
function cellColor(rate) {
  if (rate === null || rate === undefined) return "transparent";
  if (rate >= 0.65) return "rgba(34,197,94,0.42)";
  if (rate >= 0.55) return "rgba(34,197,94,0.22)";
  if (rate <= 0.35) return "rgba(239,68,68,0.42)";
  if (rate <= 0.45) return "rgba(239,68,68,0.22)";
  return "rgba(250,204,21,0.16)";
}
async function refresh() {
  try {
    const d = await (await fetch("/api/league")).json();
    document.getElementById("done").textContent = d.completed;
    document.getElementById("total").textContent = d.total;
    const pct = d.total > 0 ? (100 * d.completed / d.total) : 0;
    document.getElementById("pct").textContent = pct.toFixed(1) + "%";
    document.getElementById("fill").style.width = Math.min(100, pct) + "%";
    document.getElementById("rate").textContent = d.ratePerMin;
    document.getElementById("eta").textContent = d.etaMin === null ? "估算中..." : (d.etaMin >= 60 ? (d.etaMin/60).toFixed(1) + " 小时" : d.etaMin.toFixed(0) + " 分钟");
    document.getElementById("updated").textContent = "自动刷新 (每3秒) · 更新于 " + d.updatedAt;

    const rbody = document.querySelector("#rankTbl tbody");
    rbody.innerHTML = d.ranking.map((r, i) =>
      \`<tr><td>\${i+1}</td><td class="name">\${r.name}</td><td>\${r.clan}</td><td>\${r.wins}/\${r.games}</td><td><b>\${(r.rate*100).toFixed(1)}%</b></td></tr>\`
    ).join("");

    const names = d.names || [];
    let mh = "<thead><tr><th>卡组 \\\\ 对手</th>" + names.map(n => \`<th>\${n}</th>\`).join("") + "</tr></thead><tbody>";
    for (const r of names) {
      mh += \`<tr><td class="name">\${r}</td>\`;
      for (const c of names) {
        if (r === c) { mh += "<td style='color:#475569'>—</td>"; continue; }
        const cell = d.matrix[r]?.[c];
        if (!cell || cell.games === 0) {
          mh += "<td style='color:#475569'>·</td>";
        } else {
          const pctStr = (cell.rate * 100).toFixed(0) + "%";
          mh += \`<td style="background:\${cellColor(cell.rate)}" title="\${r} vs \${c}: \${cell.wins}/\${cell.games} (\${(cell.rate*100).toFixed(1)}%)"><b>\${pctStr}</b><br><span style="font-size:10px;color:#94a3b8">\${cell.wins}/\${cell.games}</span></td>\`;
        }
      }
      mh += "</tr>";
    }
    mh += "</tbody>";
    document.getElementById("matTbl").innerHTML = mh;

    const rec = document.getElementById("recentList");
    rec.innerHTML = (d.recent || []).map(x => {
      const wTxt = x.winner === 0 ? \`<span class="win0">\${x.p0} 胜</span>\` : (x.winner === 1 ? \`<span class="win1">\${x.p1} 胜</span>\` : "平局");
      return \`<div class="recent-row"><span>\${x.p0} vs \${x.p1} (\${x.turns}T)</span>\${wTxt}</div>\`;
    }).join("");
  } catch (e) {
    document.getElementById("updated").textContent = "刷新失败: " + e.message;
  }
}
refresh();
setInterval(refresh, 3000);
</script>
</body>
</html>`;

const server = http.createServer((req, res) => {
  if (req.url === "/api/league") {
    const data = scanReplays();
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify(data));
    return;
  }
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(HTML);
});

server.listen(PORT, "127.0.0.1", () => {
  console.log("League Live Monitor -> http://127.0.0.1:" + PORT);
});
