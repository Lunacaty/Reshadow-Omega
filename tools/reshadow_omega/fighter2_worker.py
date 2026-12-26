"""One fresh controlled trajectory generation + one optimizer step; no cloud or duplicate attempts."""
import argparse,hashlib,json,os,pathlib,re,subprocess,sys,time,gzip
from pathlib import Path
NAMES={'network.pt','network.rnet','trainer.pt','metrics.json','archive.json'}
def ck(v,m):
    if not v:raise ValueError(m)
def h(b):return hashlib.sha256(b).hexdigest()
def sha(p):
    q=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):q.update(b)
    return q.hexdigest()
def rd(p):return json.loads(Path(p).read_bytes())
def write(p,obj):
    b=(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode();tmp=p.with_name('.'+p.name+'.tmp')
    with tmp.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)
    if os.name=='posix':
        fd=os.open(p.parent,os.O_DIRECTORY|os.O_RDONLY);os.fsync(fd);os.close(fd)
def checked(p):
    p=Path(p);ck(p.is_absolute(),'relative job path')
    for f in [*reversed(p.parents),p]:ck(not f.is_symlink(),'redirected job path')
    return p
def work(job,pin):
    job=checked(job);ck(sha(job)==pin,'job hash');j=rd(job)
    req=set('schema mode parentDir rulesPath capsuleDir overlayDir attemptDir parentFiles rulesSha parentCommitSha sourceGeneration generation seeds initSeed workerSha assemblySha planSha'.split());ck(set(j)==req and j['schema']=='fighter2-step/v1' and j['mode']=='terminal-control-v1','job fields')
    at,prev,rules,caps,over=[checked(j[n]) for n in ('attemptDir','parentDir','rulesPath','capsuleDir','overlayDir')]
    ck(job.parent==at and at.is_dir() and re.fullmatch(r'attempt-[0-9a-f]{32}',at.name) and job.name=='JOB.json','wrong attempt claim')
    ck(not any(p.name in ('fresh.jsonl.gz','COLLECTED.json','state','WORKER-DONE.json') for p in at.iterdir()),'work already attempted')
    ck(set(j['parentFiles'])==NAMES and all(checked(prev/n).is_file() and sha(prev/n)==v for n,v in j['parentFiles'].items()),'parent payload drift')
    ck(sha(rules)==j['rulesSha']=='d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b' and sha(Path(__file__))==j['workerSha'],'worker/rule pin')
    ck(sha(caps/'MANIFEST.json')=='f57db0765045a5f61245910c8b16d2c60830e4ec14fbbeee08c35305fb8cce21','wrong original capsule')
    manifest=rd(over/'OVERLAY.json')['files'];ck(set(('fighter2_learn.py','fighter2_worker.py','native2/OvernightControl.dll'))<=set(manifest),'missing new method binaries')
    for rel in ('fighter2_learn.py','fighter2_worker.py','native2/OvernightControl.dll'):
        ck(sha(checked(over/rel))==manifest[rel]['sha256'],'changed method')
    dll=over/'native2/OvernightControl.dll';ck(sha(dll)==j['assemblySha'],'assembly')
    ck(all(re.fullmatch('[0-9a-f]{64}',j[n]) for n in ('parentCommitSha','planSha')) and 0<=j['sourceGeneration']<=576 and 1<=j['generation']<=256,'parent coordinates')
    seeds=j['seeds'];ck(2<=len(seeds)<=16 and len(seeds)%2==0 and len(set(seeds))==len(seeds) and all(type(x)==int and 0<x<2**31 for x in seeds) and all(y==x+1 for x,y in zip(seeds,seeds[1:])),'fresh seed layout')
    # Production gate binds 16 exact preregistered seeds and RNG before dispatch. Additional worker-side defense in depth.
    if os.name=='posix':ck(seeds==list(range(1539100000+(j['generation']-1)*16,1539100000+j['generation']*16)) and j['initSeed']==2036121007+j['generation'],'registered production seeds')
    env={k:v for k,v in os.environ.items() if not k.startswith(('OMEGA_','CUDA_','PYTHONPATH','OMP_','MKL_','OPENBLAS_'))};env.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',DOTNET_PROCESSOR_COUNT='1',CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
    for name in list(os.environ):
        if name not in env:del os.environ[name]
    os.environ.update(env)
    cmd=[str(over/'native2/OvernightControl')] if os.name=='posix' else ['dotnet',str(dll)]
    out=at/'fresh.jsonl.gz'
    with (at/'collector.log').open('xb') as f:
        subprocess.run([*cmd,'collect',str(prev/'network.rnet'),j['parentFiles']['network.rnet'],str(rules),str(prev/'archive.json'),j['parentFiles']['archive.json'],','.join(map(str,seeds)),str(out)],env=env,cwd=caps,timeout=700,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,check=True)
        f.flush();os.fsync(f.fileno())
    ck(0<out.stat().st_size<128*1024**2,'fresh size');seen=[];counts={'mulligan':0,'prompt':0,'main':0}
    with gzip.open(out,'rb') as f:
        for ln in iter(lambda:f.readline(50_000_001),b''):
            ck(len(ln)<=50_000_000,'oversize game');g=json.loads(ln);ck(g['schema']=='fighter2-selfplay/v1' and g['complete'] is True and g['actorSha']==j['parentFiles']['network.rnet'] and g['archiveSha']==j['parentFiles']['archive.json'],'wrong new collection')
            for x in g['rows']:counts[x['phase']]+=1
            seen.append(g['seed'])
    ck(seen==seeds,'missing complete game')
    meta=dict(schema='fighter2-fresh/v1',file=out.name,dataSha=sha(out),seeds=seeds,actorSha=j['parentFiles']['network.rnet'],archiveSha=j['parentFiles']['archive.json'],parentCommit=j['parentCommitSha'],childRows=sum(counts.values()),promptRows=counts['prompt'],mulliganRows=counts['mulligan'])
    write(at/'COLLECTED.json',meta)
    # -I omits arbitrary current directory; only pinned overlay and capsule dependencies may be imported.
    sys.path.insert(0,str(over));sys.path.insert(1,str(caps/'tools/reshadow_omega'))
    from fighter2_learn import learn
    learn(j,prev/'archive.json',out,meta,at/'state')
    for n in NAMES:
        with (at/'state'/n).open('r+b') as f:os.fsync(f.fileno())
    files={n:sha(at/'state'/n) for n in sorted(NAMES)};ck(all(files[k]!=j['parentFiles'][k] for k in ('network.pt','network.rnet','trainer.pt')),'no actual update')
    write(at/'WORKER-DONE.json',dict(schema='fighter2-worker-done/v1',jobSha=pin,stateFiles=files,collectSha=sha(at/'COLLECTED.json')))
    print(json.dumps(dict(status='worker-updated-not-committed',generation=j['generation'],rows=meta['childRows'],phases=counts)))
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--job',required=True);ap.add_argument('--job-sha',required=True);a=ap.parse_args();work(a.job,a.job_sha)

