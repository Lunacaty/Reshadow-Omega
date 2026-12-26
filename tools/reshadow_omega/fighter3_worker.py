"""Post-g128 fixed four-core collection, one unchanged learner/Adam step, no old replay."""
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
CORES=(1,3,4,5)
def shard_spec(seeds):
    ck(len(seeds)==16 and len(set(seeds))==16 and seeds[0]%2==0 and all(x==seeds[0]+i for i,x in enumerate(seeds)),'balanced 16-seed cohort required')
    return [seeds[i:i+4] for i in range(0,16,4)]
def collect_sharded(cmd,prev,rules,j,out,at,env,caps):
    seeds=j['seeds'];groups=shard_spec(seeds);parts=[];children=[];logs=[];start=time.monotonic()
    # Keep the worker and all four children in the SAME external process group so the stage's total RSS/time guard covers all of them.
    # Children inherit no network, previous trajectories, teacher, or special state; only deterministic rules/model/own seed.
    try:
        for i,subset in enumerate(groups):
            f=(at/f'collector-part-{i}.log').open('xb');logs.append(f);gz=at/f'part-{i}.jsonl.gz';parts.append(gz)
            if os.name=='posix':
                def setup(cpu=CORES[i]):os.sched_setaffinity(0,{cpu})
                extra={'preexec_fn':setup}
            else:extra={}
            children.append(subprocess.Popen([*cmd,'collect',str(prev/'network.rnet'),j['parentFiles']['network.rnet'],str(rules),str(prev/'archive.json'),j['parentFiles']['archive.json'],','.join(map(str,subset)),str(gz)],env=env,cwd=caps,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,**extra))
        while any(x.poll() is None for x in children):
            ck(time.monotonic()-start<700 and all(x.poll() in (0,None) for x in children),'shard failed or timed out');time.sleep(.1)
        ck(all(x.returncode==0 for x in children),'incomplete shard')
    finally:
        for x in children:
            if x.poll() is None:
                x.terminate()
                try:x.wait(timeout=2)
                except subprocess.TimeoutExpired:x.kill();x.wait()
        for f in logs:f.close()
    hashes={};tmp=at/'.merging-fresh.gz'
    with tmp.open('xb') as raw:
        with gzip.GzipFile(fileobj=raw,filename='',mode='wb',compresslevel=1,mtime=0) as merged:
            for gz,subset in zip(parts,groups):
                ck(gz.stat().st_size<96*1024*1024,'overfull shard')
                with gzip.open(gz,'rb') as f:
                    for seed in subset:
                        line=f.readline(50_000_001);ck(0<len(line)<=50_000_000,'unsafe frame')
                        z=json.loads(line);ck(z['seed']==seed and z['complete'] is True and z['schema']=='fighter2-selfplay/v1' and z['actorSha']==j['parentFiles']['network.rnet'] and z['archiveSha']==j['parentFiles']['archive.json'],'unexpected seed or policy')
                        hashes[str(seed)]=h(line.rstrip(b'\r\n'));merged.write(line)
                    ck(not f.read(1),'extra episode')
        raw.flush();os.fsync(raw.fileno())
    ck(len(hashes)==16 and 0<tmp.stat().st_size<128*1024**2,'incomplete planned cohort');os.replace(tmp,out)
    write(at/'SHARDS.json',dict(schema='fighter3-deterministic-shards/v1',cores=list(CORES),seeds=seeds,canonicalShaBySeed=hashes,gzipSha=sha(out),inputParts=[sha(p) for p in parts],collectPlusMergeSeconds=time.monotonic()-start,optimizerUpdates=0))
def work(job,pin):
    job=checked(job);ck(sha(job)==pin,'job hash');j=rd(job)
    req=set('schema mode parentDir rulesPath capsuleDir overlayDir attemptDir parentFiles rulesSha parentCommitSha sourceGeneration generation seeds initSeed workerSha assemblySha planSha'.split());ck(set(j)==req and j['schema']=='fighter2-step/v1' and j['mode']=='terminal-control-v1','job fields')
    at,prev,rules,caps,over=[checked(j[n]) for n in ('attemptDir','parentDir','rulesPath','capsuleDir','overlayDir')]
    ck(job.parent==at and at.is_dir() and re.fullmatch(r'attempt-[0-9a-f]{32}',at.name) and job.name=='JOB.json','wrong attempt claim')
    ck(not any(p.name in ('fresh.jsonl.gz','COLLECTED.json','state','WORKER-DONE.json') for p in at.iterdir()),'work already attempted')
    ck(set(j['parentFiles'])==NAMES and all(checked(prev/n).is_file() and sha(prev/n)==v for n,v in j['parentFiles'].items()),'parent payload drift')
    ck(sha(over/'OVERLAY.json')=='da6af764801fed03a37751e89da104db62b2963e7b85e2c7552b9e1dd60ff8c8','not the frozen F2 dependency overlay');ck(sha(rules)==j['rulesSha']=='d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b' and sha(Path(__file__))==j['workerSha'],'worker/rule pin')
    ck(sha(caps/'MANIFEST.json')=='f57db0765045a5f61245910c8b16d2c60830e4ec14fbbeee08c35305fb8cce21','wrong original capsule')
    manifest=rd(over/'OVERLAY.json')['files'];ck(set(('fighter2_learn.py','fighter2_worker.py','native2/OvernightControl.dll'))<=set(manifest),'missing new method binaries')
    for rel in ('fighter2_learn.py','fighter2_worker.py','native2/OvernightControl.dll'):
        ck(sha(checked(over/rel))==manifest[rel]['sha256'],'changed method')
    dll=over/'native2/OvernightControl.dll';ck(sha(dll)==j['assemblySha'],'assembly')
    ck(all(re.fullmatch('[0-9a-f]{64}',j[n]) for n in ('parentCommitSha','planSha')) and 0<=j['sourceGeneration']<=1024 and 129<=j['generation']<=240,'parent coordinates')
    seeds=j['seeds'];ck(2<=len(seeds)<=16 and len(seeds)%2==0 and len(set(seeds))==len(seeds) and all(type(x)==int and 0<x<2**31 for x in seeds) and all(y==x+1 for x,y in zip(seeds,seeds[1:])),'fresh seed layout')
    # Production gate binds 16 exact preregistered seeds and RNG before dispatch. Additional worker-side defense in depth.
    if os.name=='posix':ck(seeds==list(range(1539100000+(j['generation']-1)*16,1539100000+j['generation']*16)) and j['initSeed']==2036121007+j['generation'],'registered production seeds')
    env={k:v for k,v in os.environ.items() if not k.startswith(('OMEGA_','CUDA_','PYTHONPATH','OMP_','MKL_','OPENBLAS_'))};env.update(OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',DOTNET_PROCESSOR_COUNT='1',CUDA_VISIBLE_DEVICES='-1',PYTHONDONTWRITEBYTECODE='1')
    for name in list(os.environ):
        if name not in env:del os.environ[name]
    os.environ.update(env)
    cmd=[str(over/'native2/OvernightControl')] if os.name=='posix' else ['dotnet',str(dll)]
    out=at/'fresh.jsonl.gz'
    collect_sharded(cmd,prev,rules,j,out,at,env,caps)
    if os.name=='posix':os.sched_setaffinity(0,{CORES[0]})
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

