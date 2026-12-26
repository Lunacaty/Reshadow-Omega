"""One registered F3 continuation block only. No provider controls, external model data or evaluator data."""
import argparse,contextlib,hashlib,importlib.util,json,math,os,re,shutil,signal,stat,subprocess,sys,time,uuid
from pathlib import Path
F3=Path('/workspace/reshadow-fighter3-20261210');F2=Path('/workspace/reshadow-fighter2-20261210-v2');CAP=Path('/workspace/reshadow-fighter-20261210/capsule')
P2='4d4afad74bf3feb18a10fd8ced668174c31d67a0d363ca78f4985a7c6bd39091'
CORE='ed805f788536c318d087bed06a8bccbe6400ceadc63127cebe249e375387e79a'
EXP='c6ef0cf5f3f054a7d58bba9ef645170ed7f5a7e93738b15e5e06d04de4eb181d'
OV2='da6af764801fed03a37751e89da104db62b2963e7b85e2c7552b9e1dd60ff8c8'
RID='fighter3-terminal-control-20261210-b01';CORES=[1,3,4,5];T0=1796878800;FIRST=129;LAST=240
def ck(v,msg):
    if not v:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def issha(x):return type(x)==str and bool(re.fullmatch('[0-9a-f]{64}',x))
def fields(x,n):ck(type(x)==dict and set(x)==set(n.split()),'unexpected fields')
def load(name,path,pin):
    ck(path.resolve()==path and digest(path.read_bytes())==pin,'code drift '+name)
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def plan(p):
    fields(p,'schema runId parentPlanSha overlaySha first last games cpus maxSeconds notBeforeUnix')
    ck(p==dict(schema='fighter3-plan/v1',runId=RID,parentPlanSha=P2,overlaySha=p['overlaySha'],first=FIRST,last=LAST,games=16,cpus=CORES,maxSeconds=14400,notBeforeUnix=T0) and issha(p['overlaySha']),'plan drift')
def seeds(i):
    ck(type(i)==int and FIRST<=i<=LAST,'unregistered ordinal');s=1539100000+16*(i-1);return list(range(s,s+16))
def gate(b,ps,now,fresh):
    fields(b,'schema instance planSha observedUnix f2RunSha f2DoneSha f2CommitSha snapshotSha externalBackupReceiptSha f2ProcessesAbsent f2RedispatchRetired')
    ck(b['schema']=='fighter3-cutover/v1' and b['instance']=='64861024' and b['planSha']==ps and issha(ps) and all(issha(b[k]) for k in ('f2RunSha','f2DoneSha','f2CommitSha','snapshotSha','externalBackupReceiptSha')) and b['f2ProcessesAbsent'] is True and b['f2RedispatchRetired'] is True and type(b['observedUnix'])==int and b['observedUnix']<=now+5 and (not fresh or now-b['observedUnix']<=600),'invalid/stale cutover')
def qual(q,rnet,commit,now):
    if q is None:return False
    fields(q,'schema instance candidateRnetSha candidateCommitSha preregistrationSha blindedReceiptSha independentlyBlinded bothDecksQualified passed observedUnix')
    ck(q['schema']=='fighter3-blinded-qualification/v1' and q['instance']=='64861024' and all(issha(q[k]) for k in ('candidateRnetSha','candidateCommitSha','preregistrationSha','blindedReceiptSha')) and all(type(q[k]) is bool for k in ('independentlyBlinded','bothDecksQualified','passed')) and type(q['observedUnix'])==int and q['observedUnix']<=now+5,'invalid blinded attestation')
    return now>=T0 and q['candidateRnetSha']==rnet and q['candidateCommitSha']==commit and all(q[k] is True for k in ('independentlyBlinded','bothDecksQualified','passed'))
def parent(c,x,b):
    snaps=x.collect(P2,through_generation=128);ck(snaps is not None and 'DONE.json' in snaps,'F2 g128+DONE required')
    meta=c.parse(snaps['snapshot.json']);dn=c.parse(snaps['DONE.json']);r=c.parse(snaps['RUN.json']);cc=c.parse(snaps['g128/COMMITTED.json'])
    ck(meta['gen']==128 and b['snapshotSha']==digest(snaps['snapshot.json']) and b['f2DoneSha']==digest(snaps['DONE.json']) and b['f2RunSha']==digest(snaps['RUN.json']) and b['f2CommitSha']==meta['currentCommit']==digest(snaps['g128/COMMITTED.json'])==dn['finalCommitSha'] and dn['stateFiles']==cc['stateFiles'] and dn['generations']==128 and dn['episodes']==2048 and dn['totalSteps']==r['parentGeneration']+128 and not dn['skillClaim'],'source seal')
    orig=F2/'run';ck(not any(int(z.parent.name[1:])>128 for z in orig.glob('g[0-9][0-9][0-9]/COMMITTED.json')),'unexpected later F2 state')
    st=cc['stateFiles'];bk=c.obj(F3/'ops/EXTERNAL-BACKUP.json',b['externalBackupReceiptSha'])
    fields(bk,'schema instance f2RunSha f2DoneSha f2CommitSha snapshotSha stateFiles verifiedOffhost receiverReceiptSha')
    ck(bk['schema']=='fighter3-offhost-archive-proof/v1' and bk['instance']=='64861024' and bk['verifiedOffhost'] is True and issha(bk['receiverReceiptSha']) and bk['stateFiles']==st and all(bk[k]==b[k] for k in ('f2RunSha','f2DoneSha','f2CommitSha','snapshotSha')),'third-party backup pin not bound')
    c.secure(F3/'ops/RECEIVER-RECEIPT.json',want=bk['receiverReceiptSha'],cap=256*1024)
    me=c.parse(snaps['current/metrics.json']);ck(me['totalSteps']==dn['totalSteps'] and me['optimizerSteps']==1 and me['generation']==128,'parent optimizer ancestry')
    return dict(pd=orig/'g128'/cc['attempt']/'state',pf=st,prior=b['f2CommitSha'],steps=dn['totalSteps'],rules=orig/'base/rules.json')
def job(t,i,pd,pf,prev,at,ws,ns,ps):
    return dict(schema='fighter2-step/v1',mode='terminal-control-v1',parentDir=str(pd),rulesPath=str(t['rules']),capsuleDir=str(CAP),overlayDir=str(F2/'overlay'),attemptDir=str(at),parentFiles=pf,rulesSha='d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b',parentCommitSha=prev,sourceGeneration=t['steps']+i-FIRST,generation=i,seeds=seeds(i),initSeed=2036121007+i,workerSha=ws,assemblySha=ns,planSha=ps)
def claim_state(has_done,has_commit,created):
    if has_done:return 'read-sealed'
    ck(created and not has_commit,'uncertain optimizer claim: no automatic rerun');return 'run-once'
def space(c,out,deadline):
    ck(time.time()<deadline,'four-hour budget reached; incomplete');ck(os.getpid()==os.getpgrp() and os.sched_getaffinity(0)==set(CORES) and os.getpriority(os.PRIO_PROCESS,0)>=15,'need dedicated external PGID, nice15 and CPUs 1,3,4,5')
    ck(c.memfree()>=4*c.G and shutil.disk_usage(out).free>=12*c.G and c.group_rss(os.getpgrp())<2*c.G,'resource reserve/RSS')
    size=0
    for f in out.rglob('*'):
        try:s=f.lstat()
        except FileNotFoundError:continue
        ck(not stat.S_ISLNK(s.st_mode),'linked output');size+=s.st_size if stat.S_ISREG(s.st_mode) else 0
    ck(size<6*c.G,'output limit')
def launch(c,argv,out,dl,log):
    space(c,out,dl)
    with c.plain(log).open('xb') as f:
        sub=subprocess.Popen(list(map(str,argv)),cwd=CAP,env=c.childenv(),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
        try:
            while sub.poll() is None:space(c,out,dl);time.sleep(.7)
            ck(sub.returncode==0,'worker/native failed; inspect isolated log')
        except BaseException:
            # No signals to old F1/F2: only our fresh child and its exact group descendants. External supervisor also owns this group.
            for ff in Path('/proc').glob('[0-9]*/stat'):
                try:
                    pid=int(ff.parent.name);g=int(ff.read_text().rsplit(')',1)[1].split()[2])
                    if g==os.getpgrp() and pid!=os.getpid():os.kill(pid,signal.SIGKILL)
                except (FileNotFoundError,ProcessLookupError):pass
            sub.wait(timeout=5);raise
    space(c,out,dl)
def immutable(c,p,o):
    if p.exists():ck(c.obj(p)==o,'changed immutable '+p.name)
    else:c.emit(p,o)
def blocks(c,t,o,pin,gpin,ws,ns,now,q,*,qualification_sha=None,call=launch):
    rp=o/'RUN.json'
    if rp.exists():
        r=c.obj(rp);created=r['createdUnix'];ck(type(created)==int and 0<created<=now,'invalid admission time')
    else:
        ck(all(z.name=='LOCK' for z in o.iterdir()),'orphaned work');created=now
    r=dict(schema='fighter3-run/v1',runId=RID,planSha=pin,gateSha=gpin,parentCommitSha=t['prior'],parentState=t['pf'],sourceSteps=t['steps'],createdUnix=created,deadlineUnix=created+14400,first=FIRST,last=LAST)
    immutable(c,rp,r);rh=c.rdsha(rp);prev=t['prior'];pd=t['pd'];pf=t['pf']
    def verdict(i):
        if qual(q,pf['network.rnet'],prev,int(time.time())):
            z=dict(schema='fighter3-qualified-stop/v1',runSha=rh,generation=i,candidateCommitSha=prev,candidateRnetSha=pf['network.rnet'],qualificationSha=c.secure(F3/'ops/QUALIFICATION.json',want=qualification_sha),notBeforeUnix=T0)
            immutable(c,o/'QUALIFIED-STOP.json',z);return z
    # Reconstruct all sealed history before considering incumbent; never stop on a stale historical candidate.
    for i in range(FIRST,LAST+1):
        gd=c.plain(o/f'g{i:03d}');mp=gd/'COMMITTED.json';claim=gd/'CLAIM.json'
        if not mp.exists() and not claim.exists():
            ck(not any(x for x in o.glob('g[0-9][0-9][0-9]/COMMITTED.json') if int(x.parent.name[1:])>=i),'gapped history')
            result=verdict(i-1)
            if result:return result
            ck(not (o/'QUALIFIED-STOP.json').exists(),'previous independent stop is immutable');space(c,o,r['deadlineUnix'])
        gd.mkdir(exist_ok=True);new=False
        if not claim.exists():
            ck(not any(gd.iterdir()),'orphaned partial; refuse');an='attempt-'+uuid.uuid4().hex;at=gd/an;at.mkdir()
            j=job(t,i,pd,pf,prev,at,ws,ns,pin);c.emit(at/'JOB.json',j);c.emit(claim,dict(attempt=an,jobSha=c.rdsha(at/'JOB.json')));new=True
        cl=c.obj(claim);fields(cl,'attempt jobSha');ck(re.fullmatch('attempt-[0-9a-f]{32}',cl['attempt']) and issha(cl['jobSha']),'invalid claim');at=c.plain(gd/cl['attempt']);jh=cl['jobSha']
        j=job(t,i,pd,pf,prev,at,ws,ns,pin);ck(c.obj(at/'JOB.json',jh)==j,'job/seed/parent drift')
        if claim_state((at/'WORKER-DONE.json').exists(),mp.exists(),new)=='run-once':
            call(c,[sys.executable,'-I','-B',F3/'overlay/fighter3_worker.py','--job',at/'JOB.json','--job-sha',jh],o,r['deadlineUnix'],at/'worker.log')
        w,wh=c.state_done(at,j,jh);nf=at/'NATIVE.json'
        if not nf.exists():
            ck(not mp.exists(),'missing old native');lg=at/('native-'+uuid.uuid4().hex+'.log')
            call(c,[CAP/'native/OvernightFighter','probe-network',at/'state/network.rnet',w['stateFiles']['network.rnet']],o,r['deadlineUnix'],lg)
            n=c.parse(c.secure(lg,read=True,cap=131072).splitlines()[-1]);c.native_ok(n,w['stateFiles']['network.rnet']);c.emit(nf,n)
        c.native_ok(c.obj(nf),w['stateFiles']['network.rnet'])
        z=dict(schema='fighter3-commit/v1',generation=i,sourceGeneration=j['sourceGeneration'],parentCommitSha=prev,planSha=pin,runSha=rh,jobSha=jh,attempt=at.name,workerDoneSha=wh,collectSha=w['collectSha'],nativeSha=c.rdsha(nf),stateFiles=w['stateFiles'])
        if not mp.exists():space(c,o,r['deadlineUnix'])
        immutable(c,mp,z);prev=c.rdsha(mp);pf=z['stateFiles'];pd=at/'state'
    done=dict(schema='fighter3-block-completed/v1',runSha=rh,planSha=pin,gateSha=gpin,first=FIRST,last=LAST,episodes=(LAST-FIRST+1)*16,totalSteps=t['steps']+LAST-FIRST+1,finalCommitSha=prev,stateFiles=pf,skillClaim=False,nextAction='separately-register-new-block-unless-independent-time-and-skill-gate')
    immutable(c,o/'BLOCK-COMPLETED.json',done);return verdict(LAST) or done
def main():
    ap=argparse.ArgumentParser();ap.add_argument('phase',choices=('check','run'));ap.add_argument('--plan-sha',required=True);ap.add_argument('--gate-sha',required=True);ap.add_argument('--qualification-sha');a=ap.parse_args()
    ck(sys.platform=='linux' and os.geteuid()==0 and os.uname().nodename=='4861f184e4c6' and all(issha(h) for h in (a.plan_sha,a.gate_sha)),'wrong instance or external pin')
    c=load('f2gate',F2/'overlay/fighter2_state.py',CORE);ops=F3/'ops';o=F3/'run';ov=F3/'overlay';p=c.obj(F3/'PLAN.json',a.plan_sha);plan(p);b=c.obj(ops/'GATE.json',a.gate_sha)
    vv=c.verify_tree(ov,'OVERLAY.json',p['overlaySha'],'fighter3-overlay/v1',{'fighter3_worker.py','fighter3_continue.py','verified_successor_snapshot_v2.py'},True)
    ck(Path(__file__).resolve()==ov/'fighter3_continue.py','wrong entry');x=load('proof',ov/'verified_successor_snapshot_v2.py',EXP)
    v2=c.verify_tree(F2/'overlay','OVERLAY.json',OV2,'fighter2-overlay/v1',{'fighter2_state.py','fighter2_learn.py','native2/OvernightControl.dll'},True)
    c.verify_tree(CAP,'MANIFEST.json',c.CAPSULE,'fighter-capsule-files/v1',{'native/OvernightFighter'},True)
    q=c.obj(ops/'QUALIFICATION.json',a.qualification_sha) if issha(a.qualification_sha) else None
    ck(a.qualification_sha is None or q is not None,'invalid qualification pointer')
    with c.lock(F2/'run/LOCK'):
        now=int(time.time());gate(b,a.plan_sha,now,not(o/'RUN.json').exists());t=parent(c,x,b)
        if a.phase=='check':return dict(status='verified-parent-not-launched',sourceGeneration=t['steps'],f2CommitSha=t['prior'],stateFiles=t['pf'],firstSeed=seeds(FIRST)[0],lastSeed=seeds(LAST)[-1],role='not-independent-dispatch-approval')
        o.mkdir(exist_ok=True)
        with c.lock(o/'LOCK',True):return blocks(c,t,o,a.plan_sha,a.gate_sha,vv['fighter3_worker.py']['sha256'],v2['native2/OvernightControl.dll']['sha256'],now,q,qualification_sha=a.qualification_sha)
if __name__=='__main__':
    try:print(json.dumps(main(),sort_keys=True))
    except Exception as e:print('F3 refused: '+str(e),file=sys.stderr);sys.exit(65)
