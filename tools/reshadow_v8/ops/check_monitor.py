import json,sys,urllib.request,time,subprocess,re,shutil
url='http://127.0.0.1:'+sys.argv[1]
for _ in range(25):
    try:
        h=urllib.request.urlopen(url+'/',timeout=2).read().decode()
        raw=urllib.request.urlopen(url+'/api/status',timeout=3).read().decode()
        break
    except OSError: time.sleep(.2)
else: raise RuntimeError('no page')
assert 'drawV8(d.v8)' in h and 'id="v8cards"' in h
r=json.loads(raw)
assert len(r['progress'])>=10 and r['v8']['jobs']
assert not any(x in raw for x in ['/workspace/', 'hidden_meta','cmd":','/root/', 'operator_', 'deck_hash','/dev/shm', 'ssh-', 'payload', '.pt"', 'weights_only'])
for s in re.findall(r'<script>(.*?)</script>',h,re.S):
    if shutil.which('node'):
        subprocess.run(['node','--check'],check=True,input=s,text=True)
print('OK',r['v8'],len(r['progress']),len(raw),len(h))
