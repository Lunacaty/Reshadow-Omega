// Omega Live Monitor - tiny local proxy + static page (no credentials in this file)
const http = require('http');
const fs = require('fs');
const path = require('path');

const BASE = (process.env.BRIDGE_URL || '').trim().replace(/\/+$/, '');
const TOKEN = (process.env.BRIDGE_TOKEN || '').trim();
const PORT = parseInt(process.env.PORT || '8787', 10);
if (!BASE || !TOKEN) { console.error('缺少环境变量 BRIDGE_URL / BRIDGE_TOKEN'); process.exit(1); }

const HEADERS = { Authorization: 'Bearer ' + TOKEN, 'User-Agent': 'OmegaLiveMonitor/1.0' };
const PAGE = fs.readFileSync(path.join(__dirname, 'page.html'));

async function proxy(p) {
  const r = await fetch(BASE + p, { headers: HEADERS, signal: AbortSignal.timeout(15000) });
  return { status: r.status, body: await r.text() };
}

http.createServer(async (req, res) => {
  try {
    const u = new URL(req.url, 'http://localhost');
    if (u.pathname === '/' || u.pathname === '/index.html') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end(PAGE);
      return;
    }
    let target = null;
    if (u.pathname === '/api/info') target = '/info';
    else if (u.pathname.indexOf('/api/poll/') === 0) target = '/poll/' + encodeURIComponent(decodeURIComponent(u.pathname.slice('/api/poll/'.length)));
    if (target) {
      const r = await proxy(target);
      res.writeHead(r.status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(r.body);
      return;
    }
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('404');
  } catch (e) {
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: String((e && e.message) || e) }));
  }
}).listen(PORT, '127.0.0.1', () => {
  console.log('Omega Live Monitor -> http://127.0.0.1:' + PORT);
});
