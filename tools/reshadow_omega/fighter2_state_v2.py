"""Pinned parent admission and transaction coordinator for the isolated fighter2 CPU successor. No provider/API calls."""
from __future__ import annotations
import argparse, contextlib, hashlib, json, math, os, re, shutil, signal, stat, subprocess, sys, time, uuid
from pathlib import Path

ROOT=Path('/workspace/reshadow-fighter2-20261210-v2')
CAS=Path('/workspace/reshadow-ops-64861024-v1')
OWNER_MESSAGE='Sentinel_e2b30e14caec819180ce0da44d46cb87'
OLDROOT=Path('/workspace/reshadow-fighter-20261210')
ORUN='5577417e52618622567f795641c171abf2e100bb82f532dced66d0f136130e96'
GEN0='9bc65e4ef965d83eef0dea5d7401cdda376d25ceccf9279acd7901f19a90b8de'
RULE='d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b'
CAPSULE='f57db0765045a5f61245910c8b16d2c60830e4ec14fbbeee08c35305fb8cce21'
RUNID='fighter2-terminal-control-20261210-v1'
MODE='terminal-control-v1'; BASESEED=1539100000; INIT=2036121007
M=1<<20; G=1<<30; LIMIT={'network.pt':32*M,'network.rnet':32*M,'trainer.pt':32*M,'archive.json':8*M,'metrics.json':256*1024}
SIX=set(LIMIT)|{'rules.json'}
class Refused(ValueError):pass
def need(v,m):
    if not v:raise Refused(m)
def keys(d,k):need(type(d)==dict and set(d)==set(k.split()),'unexpected object shape')
def issha(s):return isinstance(s,str) and re.fullmatch(r'[0-9a-f]{64}',s) is not None
def integer(x):return type(x)==int
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse(b):
    def pairs(p):
        d={}
        for k,v in p:need(k not in d,'duplicate key');d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'nonfinite JSON'))
def plain(p):
    p=Path(p);need(p.is_absolute() and '..' not in p.parts,'absolute nontraversing path')
    for q in (*reversed(p.parents),p):
        try:s=q.lstat()
        except FileNotFoundError:continue
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&1024,'symlink/reparse path')
    return p
def secure(p,*,cap=32*M,want=None,read=False,cas_blob=False):
    p=plain(p);f=os.open(p,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_NONBLOCK',0)|getattr(os,'O_BINARY',0))
    with os.fdopen(f,'rb') as fd:
        a=os.fstat(f);need(stat.S_ISREG(a.st_mode) and (a.st_nlink>=1 if cas_blob else a.st_nlink==1) and 0<a.st_size<=cap,'invalid bounded regular file: '+p.name)
        h=hashlib.sha256();data=[];num=0
        while chunk:=fd.read(min(M,cap+1-num)):
            h.update(chunk);num+=len(chunk)
            if read:data.append(chunk)
            need(num<=cap,'overflow')
        z=os.fstat(f);end=p.lstat()
        need(a.st_size==z.st_size==num and a.st_mtime_ns==z.st_mtime_ns==end.st_mtime_ns and a.st_ino==end.st_ino and a.st_dev==end.st_dev,'changed file during read')
        val=h.hexdigest();need(want is None or val==want,'hash mismatch: '+p.name)
        return b''.join(data) if read else val
def obj(p,expect=None,cap=512*1024):return parse(secure(p,cap=cap,want=expect,read=True))
def syncdir(p):
    if os.name=='posix':
        d=os.open(p,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(d)
        finally:os.close(d)
def once(p,b):
    p=plain(p);need(not p.exists(),'immutable file exists: '+p.name)
    tmp=p.with_name('.new-'+uuid.uuid4().hex)
    with tmp.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    try:os.link(tmp,p);syncdir(p.parent)
    finally:tmp.unlink()
def emit(p,v):once(p,canonical(v))
def rdsha(p):return secure(p,cap=4*M)
def validate_set(d,names):
    need(type(d)==dict and set(d)==set(names) and all(issha(h) for h in d.values()),'digest names')
def verify_state(p,files):
    validate_set(files,LIMIT)
    for k,m in LIMIT.items():secure(p/k,cap=m,want=files[k])
def attest(b,plan_sha,run,g0,now,fresh):
    need(type(b)==dict,'invalid boundary')
    promoted=b.get('reason')=='owner-promoted'
    keys(b,'schema instance planSha originalRunSha genesisCommitSha tipGeneration tipCommitSha reason doneSha observedUnix originalProcessesAbsent originalRedispatchRetired'+(' ownerDecisionId' if promoted else ''))
    if promoted:need(b['ownerDecisionId']==OWNER_MESSAGE and integer(b.get('tipGeneration')) and 40<=b['tipGeneration']<320,'owner promotion identity or generation')
    need(b['schema']=='fighter2-cutover/v1' and b['instance']=='64861024' and b['planSha']==plan_sha and b['originalRunSha']==run and b['genesisCommitSha']==g0,'unrecognized cutover')
    need(b['reason'] in ('natural','deadline','owner-promoted') and (issha(b['doneSha']) if b['reason']=='natural' else b['doneSha'] is None),'unsupported cutover reason/DONE')
    need(integer(b['tipGeneration']) and 1<=b['tipGeneration']<=320 and issha(b['tipCommitSha']),'invalid parent tip')
    need(b['originalProcessesAbsent'] is True and b['originalRedispatchRetired'] is True,'ops has not retired source')
    need(integer(b['observedUnix']) and b['observedUnix']<=now+5 and (not fresh or now-b['observedUnix']<=600),'stale/future cutover')
def parent_tip(root,b,plan_sha,*,run=ORUN,g0=GEN0,rule=RULE,now=None,fresh=True,cas=CAS):
    now=int(time.time()) if now is None else now;attest(b,plan_sha,run,g0,now,fresh)
    cfg=obj(root/'RUN.json',run);n=b['tipGeneration'];goal=cfg['gens'];games=cfg['episodesPerGen']
    need(cfg['schema']=='fighter-run/v1' and cfg['dim']==64 and cfg['layers']==2 and cfg['weightParent'] is None and cfg['teacher'] is False and cfg['cuda'] is False and cfg['cpuThreads']==1,'source contract')
    found=[]
    for p in root.glob('g*/COMMITTED.json'):
        need(re.fullmatch(r'g[0-9]{3}',p.parent.name),'unrecognized sealed generation');found.append(int(p.parent.name[1:]))
    need(sorted(found)==list(range(n+1)) and n<=goal,'not latest contiguous tip')
    if b['reason']=='natural':need(n==goal and issha(b['doneSha']),'not natural')
    elif b['reason']=='deadline':need(not (root/'DONE.json').exists() and b['observedUnix']>=cfg['deadlineUnix'] and now>=cfg['deadlineUnix'],'deadline has not been reached')
    else:need(goal==320 and n<goal and not (root/'DONE.json').exists() and b['observedUnix']<cfg['deadlineUnix'] and (not fresh or now<cfg['deadlineUnix']),'promotion cannot fake deadline/DONE')
    prev=None;prior_files=None;rules=None
    for i in range(n+1):
        gd=root/f'g{i:03d}';mp=gd/'COMMITTED.json';mb=secure(mp,read=True,cap=32768);m=parse(mb)
        keys(m,'schema generation attempt contract parentCommit collectReceipt files nativeProbeLog')
        need(m['schema']=='fighter-gen-commit/v1' and m['generation']==i and m['contract']==run and m['parentCommit']==prev and re.fullmatch(r'attempt-[0-9a-f]{32}',m['attempt']),'source marker chain')
        files=m['files'];validate_set(files,SIX if i==0 else LIMIT);ds=gd/m['attempt'];digest=sha(mb)
        if i==0:
            need(digest==g0 and m['collectReceipt'] is None and files['rules.json']==rule,'genesis mismatch')
            rules=ds/'rules.json';secure(rules,cap=8*M,want=rule)
        else:
            cc=obj(gd/'COLLECTED.json',m['collectReceipt'])
            need(cc['schema']=='fighter-fresh-batch/v1' and cc['parentCommit']==prev and cc['actorSha']==prior_files['network.rnet'] and cc['archiveSha']==prior_files['archive.json'] and issha(cc['dataSha']) and cc['seeds']==list(range(cfg['baseSeed']+(i-1)*games,cfg['baseSeed']+i*games)),'old collection lineage')
        log=secure(gd/'native.log',cap=256*1024,want=m['nativeProbeLog'],read=True)
        native=parse(log.splitlines()[-1]);native_ok(native,files['network.rnet'])
        if i==n:
            need(digest==b['tipCommitSha'],'cutover tip changed');verify_state(ds,files)
            met=obj(ds/'metrics.json',files['metrics.json'])
            need(met['generation']==i and met['totalSteps']==i and met['optimizerSteps']==1 and met['dataSha']==cc['dataSha'] and met['seeds']==cc['seeds'] and met['episodes']==games and met['parentPt']==prior_files['network.pt'] and met['parentNative']==prior_files['network.rnet'] and met['parentTrainer']==prior_files['trainer.pt'] and met['cardThreatSum']==0,'tip learner binding')
        prev=digest;prior_files=files
    if b['reason']=='natural':
        d=obj(root/'DONE.json',b['doneSha'])
        need(d['schema']=='fighter-done/v1' and d['finalCommit']==prev and d['run']==run and d['steps']==goal and d['generations']==goal and d['episodes']==goal*games and d['files']==files and d['nativeProbeLog']==m['nativeProbeLog'] and d['finalDir']==f'g{n:03d}/'+m['attempt'],'source completion mismatch')
    if b['reason']=='owner-promoted':
        cas_admit(cas,n,run,g0,rule,prev,m['collectReceipt'],files)
    return {'generation':n,'parentCommitSha':prev,'sourceDir':str(ds),'stateFiles':files,'rulesPath':str(rules),'rulesSha':rule}
def cas_admit(cas,n,run,g0,rule,tip,col,files):
    """Independently check the existing original lane's verified CAS, not a caller-supplied list or new copy."""
    idx=obj(cas/'lane-index.json',cap=2*M);prefix='pure-lane/fighter-20261210-v1/'
    need(type(idx)==dict and len(idx)<=4096,'invalid old CAS index')
    sel={'g000/RUN.json':(run,32768),'g000/COMMITTED.json':(g0,32768),'g000/rules.json':(rule,8*M),
         f'g{n:03d}/COMMITTED.json':(tip,32768),f'g{n:03d}/COLLECTED.json':(col,32768)}
    sel.update({f'g{n:03d}/'+k:(h,LIMIT[k]) for k,h in files.items()})
    for rel,(h,lim) in sel.items():
        key=prefix+rel;need(key in idx,'CAS has not committed the promoted source yet: '+rel);v=idx[key];keys(v,'sha256 size fileSig')
        need(v['sha256']==h and integer(v['size']) and 0<v['size']<=lim and type(v['fileSig'])==list and len(v['fileSig'])==4 and v['fileSig'][2]==v['size'],'old CAS disagrees with original sealed state')
        receipt=obj(cas/'versions'/(sha((key+':'+h).encode())+'.json'),cap=8192);keys(receipt,'path sha256 size verifiedAt')
        need(receipt['path']==key and receipt['sha256']==h and receipt['size']==v['size'],'old CAS immutable version mismatch')
        dest=cas/'blobs'/h;need(dest.stat().st_size==v['size'],'old CAS blob size mismatch');secure(dest,want=h,cap=lim,cas_blob=True)
def native_ok(n,h):
    need(n['schema']=='fighter-native-reload/v1' and n['sha']==h and n['cards']==293 and all(type(n[k]) in (int,float) and math.isfinite(n[k]) for k in ('logit','winScore')),'native load not proven')
def plan_ok(p):
    keys(p,'schema runId mode overlaySha capsuleManifestSha generations games pilotGens baseSeed initSeed maxSeconds')
    need(p['schema']=='fighter2-plan/v1' and p['runId']==RUNID and p['mode']==MODE and issha(p['overlaySha']) and p['capsuleManifestSha']==CAPSULE,'wrong registered plan')
    need(integer(p['generations']) and 2<=p['generations']<=256 and p['games']==16 and p['pilotGens']==2 and p['baseSeed']==BASESEED and p['initSeed']==INIT and integer(p['maxSeconds']) and 120<=p['maxSeconds']<=14400,'plan limit')
def verify_tree(root,manifest,expect,schema,required,strict):
    m=obj(root/manifest,expect,cap=2*M);need(m['schema']==schema and type(m['files'])==dict and 1<=len(m['files'])<=1536 and set(required)<=set(m['files']),'release manifest')
    for n,v in m['files'].items():
        need(type(n)==str and '\x00' not in n,'invalid filename')
        parts=n.split('/');need(not n.startswith('/') and '\\' not in n and ':' not in n and all(x not in ('','.','..') for x in parts),'release traversal')
        keys(v,'sha256 bytes');need(issha(v['sha256']) and integer(v['bytes']) and 0<v['bytes']<=150*M and (root/n).stat().st_size==v['bytes'],'release size')
        secure(root/n,want=v['sha256'],cap=v['bytes'])
    if strict:
        actual=set()
        for q in root.rglob('*'):
            plain(q)
            if q.is_file():actual.add(q.relative_to(root).as_posix())
        need(actual==set(m['files'])|{manifest},'unlisted overlay bytes')
    return m['files']

@contextlib.contextmanager
def lock(p,create=False):
    import fcntl
    plain(p);flag=os.O_RDWR|os.O_CREAT if create else os.O_RDONLY
    f=os.open(p,flag|os.O_NOFOLLOW,0o600)
    try:
        s=os.fstat(f);need(stat.S_ISREG(s.st_mode) and s.st_nlink==1,'invalid lock')
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);yield
    finally:os.close(f)
def memfree():
    # Never fall back to host meminfo when the cgroup quota is missing/unparseable.
    root=Path('/sys/fs/cgroup');mx=(root/'memory.max').read_text().strip()
    host=int(next(l.split()[1] for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')))*1024
    return host if mx=='max' else min(host,int(mx)-int((root/'memory.current').read_text()))
def group_rss(pg):
    pages=0
    for f in Path('/proc').iterdir():
        if not f.name.isdecimal():continue
        try:
            z=(f/'stat').read_text().rsplit(')',1)[1].split()
            if int(z[2])==pg:pages+=int((f/'statm').read_text().split()[1])
        except (FileNotFoundError,ProcessLookupError,PermissionError):continue
    return pages*os.sysconf('SC_PAGE_SIZE')
def guard(out,deadline):
    pg=os.getpgrp();need(pg==os.getpid() and len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)>=15,'requires wrapper-owned process group/one low-priority CPU')
    need(time.time()<deadline,'absolute lane budget exhausted; incomplete')
    need(shutil.disk_usage(out).free>=12*G and memfree()>=4*G and group_rss(pg)<2*G,'resource ceiling: incomplete')
    total=0
    for p in out.rglob('*'):
        try:st=p.lstat()
        except FileNotFoundError:continue  # atomic receipt/temporary replacement during accounting
        need(not stat.S_ISLNK(st.st_mode),'unexpected symlink in work')
        if stat.S_ISREG(st.st_mode):total+=st.st_size
    need(total<6*G,'work cap: incomplete')
def childenv():
    # No inherited tokens, cloud configuration, training overrides, PYTHONPATH or CUDA.
    return dict(PATH='/usr/local/bin:/usr/bin:/bin',LANG='C.UTF-8',HOME='/nonexistent',TMPDIR='/tmp',CUDA_VISIBLE_DEVICES='-1',
        PYTHONDONTWRITEBYTECODE='1',DOTNET_PROCESSOR_COUNT='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
def child(cmd,out,work,deadline,log):
    guard(out,deadline)
    with plain(log).open('xb') as f:
        q=subprocess.Popen(list(map(str,cmd)),cwd=work,env=childenv(),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
        try:
            while q.poll() is None:
                guard(out,deadline);time.sleep(.7)
            need(q.returncode==0,'worker/probe exited '+str(q.returncode)+'; inspect isolated log')
        finally:
            # Our external wrapper retains exclusive ownership of *all* descendants in same PGID.
            if q.poll() is None:
                q.terminate()
                try:q.wait(timeout=2)
                except subprocess.TimeoutExpired:q.kill();q.wait()
    guard(out,deadline)
def prep(out,p,b,tip,psha,bsha,now):
    target=out/'base';rp=out/'RUN.json';bp=out/'BASE.json'
    base={'schema':'fighter2-base/v1','parentGeneration':tip['generation'],'parentCommitSha':tip['parentCommitSha'],'stateFiles':tip['stateFiles'],'rulesSha':tip['rulesSha'],'sourceDir':tip['sourceDir']}
    if rp.exists():
        r=obj(rp);keys(r,'schema runId planSha boundarySha parentTipSha parentGeneration createdUnix deadlineUnix')
        need(r['schema']=='fighter2-run/v1' and r['runId']==RUNID and r['planSha']==psha and r['boundarySha']==bsha and r['parentTipSha']==tip['parentCommitSha'] and r['parentGeneration']==tip['generation'] and integer(r['createdUnix']) and r['deadlineUnix']==r['createdUnix']+p['maxSeconds'],'successor RUN drift')
        need(obj(bp)==base,'bootstrap marker mismatch');verify_state(target,base['stateFiles']);secure(target/'rules.json',cap=8*M,want=base['rulesSha'])
        return r
    # Bootstrap has no state-changing optimizer work. Recover only byte-identical partial copies.
    need(all(q.name in ('base','BASE.json','LOCK') or q.name.startswith('.new-') for q in out.iterdir()),'nonempty arbitrary successor root')
    target.mkdir(exist_ok=True);plain(target)
    names=set(tip['stateFiles'])|{'rules.json'}
    need(all(q.name in names or q.name.startswith('.new-') for q in target.iterdir()),'unknown bootstrap files')
    for k in sorted(names):
        src=Path(tip['rulesPath']) if k=='rules.json' else Path(tip['sourceDir'])/k
        h=tip['rulesSha'] if k=='rules.json' else tip['stateFiles'][k];lim=8*M if k=='rules.json' else LIMIT[k];dst=target/k
        if not dst.exists():once(dst,secure(src,want=h,cap=lim,read=True))
        secure(dst,want=h,cap=lim)
    if bp.exists():need(obj(bp)==base,'bootstrap anchor changed')
    else:emit(bp,base)
    r=dict(schema='fighter2-run/v1',runId=RUNID,planSha=psha,boundarySha=bsha,parentTipSha=tip['parentCommitSha'],parentGeneration=tip['generation'],createdUnix=now,deadlineUnix=now+p['maxSeconds'])
    emit(rp,r);return r
def job(out,ov,cap,v,tip,ordinal,parentdir,pfiles,prev,att,psha):
    s=BASESEED+(ordinal-1)*16
    return dict(schema='fighter2-step/v1',mode=MODE,parentDir=str(parentdir),rulesPath=str(out/'base/rules.json'),capsuleDir=str(cap),overlayDir=str(ov),attemptDir=str(att),parentFiles=pfiles,rulesSha=tip['rulesSha'],parentCommitSha=prev,sourceGeneration=tip['generation']+ordinal-1,generation=ordinal,seeds=list(range(s,s+16)),initSeed=INIT+ordinal,workerSha=v['fighter2_worker.py']['sha256'],assemblySha=v['native2/OvernightControl.dll']['sha256'],planSha=psha)
def collect_ok(c,j,attempt):
    keys(c,'schema file seeds dataSha actorSha archiveSha parentCommit childRows promptRows mulliganRows')
    need(c['schema']=='fighter2-fresh/v1' and c['file']=='fresh.jsonl.gz' and c['seeds']==j['seeds'] and c['actorSha']==j['parentFiles']['network.rnet'] and c['archiveSha']==j['parentFiles']['archive.json'] and c['parentCommit']==j['parentCommitSha'] and all(integer(c[k]) and c[k]>=0 for k in ('childRows','promptRows','mulliganRows')) and c['childRows']>0 and c['childRows']>=c['promptRows']+c['mulliganRows'],'fresh data not bound')
    need(issha(c['dataSha']),'invalid data digest');secure(attempt/c['file'],cap=128*M,want=c['dataSha'])
def state_done(att,j,jh):
    wb=secure(att/'WORKER-DONE.json',cap=32768,read=True);w=parse(wb);keys(w,'schema jobSha stateFiles collectSha')
    need(w['schema']=='fighter2-worker-done/v1' and w['jobSha']==jh and issha(w['collectSha']),'worker did not seal correct job')
    pf=j['parentFiles'];cf=w['stateFiles'];verify_state(att/'state',cf)
    c=obj(att/'COLLECTED.json',w['collectSha']);collect_ok(c,j,att)
    m=obj(att/'state/metrics.json',cf['metrics.json'])
    need(m['totalSteps']==j['sourceGeneration']+1 and m['optimizerSteps']==1 and m['seeds']==j['seeds'] and m['episodes']==len(j['seeds']) and integer(m['rows']) and m['rows']==c['childRows'] and m['cardThreatSum']==0 and m['parentPt']==pf['network.pt'] and m['parentNative']==pf['network.rnet'] and m['parentTrainer']==pf['trainer.pt'] and m['dataSha']==c['dataSha'],'new optimizer/row provenance mismatch')
    need(m.get('schema')=='fighter2-update/v1' and m.get('generation')==j['generation'] and m.get('sourceGeneration')==j['sourceGeneration'] and m.get('moveTypeReward') is False and m.get('skillClaim') is False,'method/step mismatch')
    pr=m.get('phaseRows');need(type(pr)==dict and set(pr)=={'main','mulligan','prompt'} and all(integer(z) and z>=0 for z in pr.values()) and pr['main']>0 and pr['mulligan']==c['mulliganRows']>0 and pr['prompt']==c['promptRows'] and sum(pr.values())==m['rows'],'new phase coverage mismatch')
    kd=m.get('kindMaxDelta');need(type(kd)==dict and all(type(kd.get(str(z))) in (int,float) and math.isfinite(kd[str(z)]) for z in (10,11)) and max(kd['10'],kd['11'])>0,'mulligan policy parameter did not change')
    need(all(cf[k]!=pf[k] for k in ('network.pt','network.rnet','trainer.pt')),'expected real network + optimizer transition')
    return w,sha(wb)
def run_generations(out,p,tip,overlay,cap,v,r,phase,call=child):
    """Internal entrypoint supports process stubs in tests; production CLI always binds real call."""
    psha=r['planSha'];bsha=r['boundarySha'];rh=rdsha(out/'RUN.json');deadline=r['deadlineUnix'];prior=tip['parentCommitSha'];pf=tip['stateFiles'];pd=out/'base';history=[]
    target=2 if phase=='pilot' else p['generations']
    if phase=='finish':need((out/'PILOT.json').is_file(),'pilot not sealed')
    for i in range(1,target+1):
        gd=out/f'g{i:03d}';plain(gd);gd.mkdir(exist_ok=True);commit=gd/'COMMITTED.json';claim=gd/'CLAIM.json';fresh=False
        if not claim.exists():
            # Unknown evidence is not an invitation to perform another optimizer update.
            need(time.time()+1<deadline,'time ceiling before claim; incomplete')
            need(not commit.exists() and not any(gd.iterdir()),'orphaned work before claim; inspect')
            an='attempt-'+uuid.uuid4().hex;att=gd/an;att.mkdir()
            j=job(out,overlay,cap,v,tip,i,pd,pf,prior,att,psha)
            emit(att/'JOB.json',j);emit(claim,{'attempt':an,'jobSha':rdsha(att/'JOB.json')});fresh=True
        q=obj(claim);keys(q,'attempt jobSha');an=q['attempt'];need(re.fullmatch(r'attempt-[0-9a-f]{32}',an) and issha(q['jobSha']),'invalid gate claim');att=plain(gd/an)
        j=job(out,overlay,cap,v,tip,i,pd,pf,prior,att,psha)
        need(obj(att/'JOB.json',q['jobSha'])==j,'claimed job no longer matches')
        jh=q['jobSha']
        if not (att/'WORKER-DONE.json').exists():
            need(fresh and not commit.exists(),'ambiguous prior claim; never rerun its optimizer automatically')
            need(time.time()<deadline,'deadline before worker: incomplete')
            call([sys.executable,'-I','-B',overlay/'fighter2_worker.py','--job',att/'JOB.json','--job-sha',jh],out,cap,deadline,att/'worker.log')
        w,wh=state_done(att,j,jh)
        if not (att/'NATIVE.json').exists():
            need(not commit.exists() and time.time()<deadline,'missing native receipt or expired')
            # A crash between native evaluation and NATIVE.json is safe to probe again (read-only evaluation).
            nh='native-'+uuid.uuid4().hex+'.log';call([cap/'native/OvernightFighter','probe-network',att/'state/network.rnet',w['stateFiles']['network.rnet']],out,cap,deadline,att/nh)
            line=secure(att/nh,cap=128*1024,read=True).splitlines()[-1];n=parse(line);native_ok(n,w['stateFiles']['network.rnet']);emit(att/'NATIVE.json',n)
        nh=rdsha(att/'NATIVE.json');native_ok(obj(att/'NATIVE.json'),w['stateFiles']['network.rnet'])
        marker=dict(schema='fighter2-commit/v1',generation=i,sourceGeneration=j['sourceGeneration'],parentCommitSha=prior,planSha=psha,runSha=rh,jobSha=jh,attempt=an,workerDoneSha=wh,collectSha=w['collectSha'],nativeSha=nh,stateFiles=w['stateFiles'])
        if commit.exists():need(obj(commit)==marker,'committed transition drift')
        else:need(time.time()<deadline,'deadline before commit, incomplete');emit(commit,marker)
        pd=att/'state';pf=marker['stateFiles'];prior=rdsha(commit);history.append(prior)
        if i==2:
            pilot=dict(schema='fighter2-pilot/v1',runSha=rh,planSha=psha,boundarySha=bsha,parentTipSha=tip['parentCommitSha'],commits=history.copy(),totalSteps=tip['generation']+2,games=32)
            if (out/'PILOT.json').exists():need(obj(out/'PILOT.json')==pilot,'pilot receipt mismatch')
            else:emit(out/'PILOT.json',pilot)
    if phase=='finish':
        final=dict(schema='fighter2-done/v1',runSha=rh,planSha=psha,boundarySha=bsha,parentTipSha=tip['parentCommitSha'],generations=target,episodes=16*target,totalSteps=tip['generation']+target,finalCommitSha=prior,stateFiles=pf,skillClaim=False)
        if (out/'DONE.json').exists():need(obj(out/'DONE.json')==final,'completion mismatch')
        else:emit(out/'DONE.json',final)
    return {'status':'pilot-sealed' if phase=='pilot' else 'bounded-training-complete-not-skill','successorGenerations':target,'absoluteSteps':tip['generation']+target,'lastCommit':prior}
def cli():
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=['check','pilot','finish']);ap.add_argument('--plan-sha',required=True);ap.add_argument('--boundary-sha',required=True);a=ap.parse_args()
    need(sys.platform=='linux' and os.geteuid()==0 and os.uname().nodename=='4861f184e4c6','only designated isolated Linux instance');need(issha(a.plan_sha) and issha(a.boundary_sha),'explicit external pins required')
    ov=plain(ROOT/'overlay');cap=plain(OLDROOT/'capsule');out=plain(ROOT/'run');old=plain(OLDROOT/'run')
    p=obj(ROOT/'PLAN.json',a.plan_sha);plan_ok(p);bc=obj(ROOT/'ops/CUTOVER.json',a.boundary_sha)
    verify_tree(cap,'MANIFEST.json',CAPSULE,'fighter-capsule-files/v1',{'native/OvernightFighter','native/OvernightFighter.dll','rules/base_vocab.json'},True)
    v=verify_tree(ov,'OVERLAY.json',p['overlaySha'],'fighter2-overlay/v1',{'fighter2_state.py','fighter2_worker.py','native2/OvernightControl','native2/OvernightControl.dll'},True)
    need(Path(__file__).resolve()==(ov/'fighter2_state.py').resolve(),'wrong entry file')
    with lock(old/'LOCK'):
        fresh=not(out/'RUN.json').exists();now=int(time.time());tip=parent_tip(old,bc,a.plan_sha,now=now,fresh=fresh)
        if a.phase=='check':
            if not fresh:
                e=obj(out/'RUN.json');need(e['planSha']==a.plan_sha and e['boundarySha']==a.boundary_sha and e['parentTipSha']==tip['parentCommitSha'],'changed admission')
            return {'status':'checked-not-launched','parentGeneration':tip['generation'],'parentTipSha':tip['parentCommitSha'],'boundaryReason':bc['reason'],'planSha':a.plan_sha,'boundarySha':a.boundary_sha,'sourceStateFiles':tip['stateFiles']}
        out.mkdir(exist_ok=True)
        with lock(out/'LOCK',True):
            # Fast safety check prior to copying the sealed source state. Resources are checked again in every worker/probe.
            guard(out,now+p['maxSeconds']);r=prep(out,p,bc,tip,a.plan_sha,a.boundary_sha,now)
            return run_generations(out,p,tip,ov,cap,v,r,a.phase)
if __name__=='__main__':
    try:print(json.dumps(cli(),sort_keys=True))
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError) as e:print('fighter2 gate refused: '+str(e),file=sys.stderr);sys.exit(65)

