import json, os, sys, time, urllib.request
sys.stdout.reconfigure(encoding='utf-8')
PROXY = os.environ.get('HTTPS_PROXY') or os.environ.get('HTTP_PROXY') or 'http://127.0.0.1:7897'
URL = os.environ.get('BRIDGE_URL', '').strip().rstrip('/')
TOKEN = os.environ.get('BRIDGE_TOKEN', '').strip()
DOC_PATH = 'E:/text/reshadow/docs/209-AI对弈与生态演化系统重构方案.md'
CLOUD_MARKER = '\n\n### 8.4 Google Colab 云端 GPU 重训与生态演化实时日志\n'
FENCE = chr(96) * 3

opener = urllib.request.build_opener(urllib.request.ProxyHandler({'http': PROXY, 'https': PROXY})) if PROXY else urllib.request.build_opener()
HEADERS = {'Authorization': f'Bearer {TOKEN}', 'User-Agent': 'ReshadowOmegaCtl/2.0'}

def _require_bridge_env():
    if not URL or not TOKEN:
        raise RuntimeError('未配置云端桥接环境变量：请先设置 BRIDGE_URL 与 BRIDGE_TOKEN，严禁在源码中硬编码凭据。')

def req_json(path, method='GET', body=None, content_type='application/json'):
    _require_bridge_env()
    data = json.dumps(body).encode('utf-8') if isinstance(body, (dict, list)) else body
    hdrs = dict(HEADERS)
    if data is not None: hdrs['Content-Type'] = content_type
    last_err = None
    for attempt in range(4):
        try:
            r = urllib.request.Request(URL + path, data=data, headers=hdrs, method=method)
            with opener.open(r, timeout=20) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except Exception as ex:
            last_err = ex
            time.sleep(2.0 * (attempt + 1))
    raise last_err

def upload_file(local_path, remote_path):
    _require_bridge_env()
    from urllib.parse import quote
    raw = open(local_path, 'rb').read()
    hdrs = dict(HEADERS); hdrs['Content-Type'] = 'application/octet-stream'
    r = urllib.request.Request(f'{URL}/upload?path={quote(remote_path)}', data=raw, headers=hdrs, method='POST')
    with opener.open(r, timeout=120) as resp:
        return json.loads(resp.read().decode('utf-8'))

def download_file(remote_path, local_path):
    _require_bridge_env()
    from urllib.parse import quote
    data = None
    for attempt in range(8):
        try:
            r = urllib.request.Request(f'{URL}/download?path={quote(remote_path)}', headers=HEADERS, method='GET')
            with opener.open(r, timeout=120) as resp:
                data = resp.read()
                break
        except Exception:
            if attempt == 7: raise
            time.sleep(3)
    os.makedirs(os.path.dirname(os.path.abspath(local_path)), exist_ok=True)
    open(local_path, 'wb').write(data)
    return len(data)

def sync_doc(tail_text):
    if not os.path.exists(DOC_PATH): return
    try:
        raw = open(DOC_PATH, 'r', encoding='utf-8').read()
        base = raw.split(CLOUD_MARKER)[0].rstrip()
        lines = [ln for ln in tail_text.splitlines() if ln.strip() and 'warning CS' not in ln][-30:]
        block = CLOUD_MARKER + '\n' + FENCE + 'text\n' + '\n'.join(lines) + '\n' + FENCE + '\n'
        open(DOC_PATH, 'w', encoding='utf-8').write(base + block)
    except Exception: pass

def wait_job(jid, timeout_sec=480):
    t0 = time.time(); last_tail = ''
    while time.time() - t0 < timeout_sec:
        res = req_json(f'/poll/{jid}')
        tail = res.get('tail', '')
        if tail != last_tail:
            last_tail = tail; sync_doc(tail)
        if res.get('done'):
            sync_doc(tail)
            print(json.dumps({'done': True, 'code': res.get('code'), 'tail': tail[-4000:]}, ensure_ascii=False))
            return
        time.sleep(4)
    print(json.dumps({'done': False, 'code': None, 'tail': last_tail[-4000:]}, ensure_ascii=False))

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'info': print(json.dumps(req_json('/info'), ensure_ascii=False))
    elif cmd == 'upload': print(json.dumps(upload_file(sys.argv[2], sys.argv[3]), ensure_ascii=False))
    elif cmd == 'exec':
        cwd = sys.argv[4] if len(sys.argv) > 4 else '/content'
        print(json.dumps(req_json('/exec', method='POST', body={'id': sys.argv[2], 'cmd': sys.argv[3], 'cwd': cwd}), ensure_ascii=False))
    elif cmd == 'poll': print(json.dumps(req_json(f'/poll/{sys.argv[2]}'), ensure_ascii=False))
    elif cmd == 'wait': wait_job(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 480)
    elif cmd == 'download':
        n = download_file(sys.argv[2], sys.argv[3])
        print(json.dumps({'ok': True, 'bytes': n, 'local': sys.argv[3]}, ensure_ascii=False))