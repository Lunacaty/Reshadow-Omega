"""Private capability for a bounded, aggregate-only monitor. No train control."""
from pathlib import Path
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import datetime, hashlib, hmac, json, os, re, shutil, threading, time
import monitor_v8_14 as source

B=source.BASE
D=B/'ops'/'mobile-20261214'
def approved():
    path=B/"source"/"docs"/"RESHADOW_V8_PERSISTENT_LOG.md"
    try:
        head=path.open('rb').read(4096).decode('utf-8-sig','ignore').split('**资料与口径**')[0]
        date=re.search(r"## 当前判断 · (\d+ 月 \d+ 日 \d\d:\d\d)",head)[1]
        candidate=[date]+[re.search(r'\*\*'+k+r'\*\*：([^\n]{1,160})\n',head)[1] for k in ('进展','证据','下一步')]
        frozen=json.loads((D/'approved.json').read_bytes())
        if candidate!=frozen:return None
        if any(not re.fullmatch(r"[一-鿿0-9A-Za-zαβγΩ,，。％%：；、？！「」“”（）+→·.\- −≈]{1,160}",s) or
            re.search(r"\d{7}|[A-Za-z]{8}|[A-Za-z0-9]{14}|[A-Za-z]\.[A-Za-z]|\d+\.\d+\.\d+|凭据|密钥|口令|密码|私钥|令牌|链接|暗牌|私有|主机",s) for s in candidate[1:]):return None
        return frozen
    except Exception:return None

DESC={'e466':'规划策略 · 独立盲测','e467a':'决策与后续 · 四路对照','e468':'结果预测 · 训练','e469':'路线筛选','e470':'动作择时 · 同局对照','e471':'准备与兑现 · 四路对照','e472':'整局签约 · 训练','e473':'整局签约 · 零搜索','e474':'双方兑现 · 同局对照','e475':'资源保留 · 四路对照','e476':'持有时间 · 学习','e477':'动态持有 · 新起手'}
def jobs():
    rows=[]
    for p in (B/'jobs').iterdir():
        if p.is_symlink() or not source.TAGS.fullmatch(p.name) or int(re.findall(r'\d+',p.name)[0])<466 or not (p/'public.json').is_file():continue
        q=source.doc(p/'public.json')
        if not isinstance(q,dict):continue
        live=source.life(p);ret=source.read(p/'result.code').strip()
        status=('运行中' if live else '已完成' if ret=='0' else '异常结束' if ret else '未检测到进程')
        progress=source.numeric(q,('generation','roots','requested','steps','workers','wins','losses','draws','unknown'))
        touched=max(source.mtime(p/n)for n in ('result.code','public.json','run.log'))
        kind=str(q.get('phase',''))
        phase={'eval':'独立评估','collect':'训练区自博弈','fit':'优化器更新','done':'收据封存' if live else '已完成','train':'权重训练'}.get(kind,'准备中')
        waiting=live and (kind in ('queued','gating') or kind.startswith('waiting'))
        if waiting:status='排队中';phase='等待上游封存'
        if ret and ret!='0':phase='待排查'
        fit=kind in ('fit','train') or p.name in ('e468','e469','e472','e476')
        if fit and 'steps'in progress:progress['roots']=progress['steps']
        rows.append(dict(job=p.name,role=DESC.get(p.name,'策略学习'if fit else'引擎自博弈'),
                         status=status,alive=live,waiting=waiting,phase=phase,unit='步' if fit else'局',
                         update=source.stamp(touched),age_sec=int(time.time()-touched),**progress))
    return sorted(rows,key=lambda q:(not q['alive'],q['waiting'],q['age_sec']))[:18]

def page():
    a=source.page().decode().replace("fetch('/api/status'","fetch('./api/status'")
    a=re.sub(' const names=.*?;\\n',' const names={};\\n',a)
    a=re.sub(r"  el\('div','G'\+x\.generation\+.*?;\n",r"  el('div',x.phase,a);\n",a)
    a=re.sub(r"  el\('b',n\+\(x.wins.*?;\n",r"  el('b',n+' '+x.unit,a);\n",a)
    a=re.sub(r"  if\(x.workers.*?;\n",r"  if(x.workers)el('div','并行 '+x.workers+' 路 · 决策 '+nn(x.steps)+' 步',a);\n",a)
    a=a.replace('胜 / 和 / 负 / 未决：','候选方已结算 胜 / 和 / 负 / 未决：')
    a=a.replace('持久盘可用','云端可用')
    return a.encode()

def main():
    secret=(D/'cap').read_text().strip()
    assert re.fullmatch('[A-Za-z0-9_-]{43}',secret)
    until=int((D/'deadline').read_text())
    prefix='/r/'+secret+'/'
    lock=threading.Lock()
    cache=[0,None]
    def status():
        with lock:
            if time.monotonic()>=cache[0]:
                source.TMP=B/'data'
                machine=source.machine()
                s={k:v for k,v in machine.items() if k in ('gpu','storage','timestamp')}
                s['v8']=dict(time=source.stamp(time.time()),jobs=jobs(),research=approved())
                cache[:]=time.monotonic()+2,json.dumps(s,ensure_ascii=False,allow_nan=False).encode()
            return cache[1]
    body=page()
    assert approved() and jobs() and b"fetch('./api/status'" in body
    class Only(BaseHTTPRequestHandler):
        server_version="Reshadow"
        sys_version=''
        def log_message(self,*_):pass
        def reject(self):
            self.send_response(404);self.send_header("Cache-Control","no-store");self.send_header("Content-Length","0");self.end_headers()
        do_POST=do_PUT=do_DELETE=do_PATCH=do_OPTIONS=do_HEAD=reject
        def do_GET(self):
            if time.time()>=until or not self.path.isascii() or not hmac.compare_digest(self.path[:len(prefix)],prefix):return self.reject()
            sub=self.path[len(prefix):]
            if sub=='':payload,kind=body,'text/html'
            elif sub=='api/status':payload,kind=status(),'application/json'
            else:return self.reject()
            self.send_response(200)
            for k,v in {'Content-Type':kind+'; charset=utf-8','Content-Length':str(len(payload)),'Cache-Control':'private, no-store',
                'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex,nofollow,noarchive',
                'Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}.items():self.send_header(k,v)
            self.end_headers()
            self.wfile.write(payload)
    with ThreadingHTTPServer(('127.0.0.1',18246),Only)as server:
        server.timeout=2
        while time.time()<until:server.handle_request()
if __name__=='__main__':main()
