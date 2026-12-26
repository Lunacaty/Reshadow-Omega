"""Run one precommitted candidate's capability holdout once per separate mode; no training import."""
import argparse,hashlib,json,os,pathlib,subprocess,sys,time,uuid
from collections import defaultdict,Counter
from overnight_capability_metrics import parse
ROOT=pathlib.Path(__file__).resolve().parents[2];D=ROOT/'_re/astra_overnight_capability_20261210';E=D/'bin/Release/net10.0/OvernightCapability.dll';REG=D/'registry.json';PIN='f54daf976cbc0c91fa84be82dc1c19a8528e1f84a1a22173833c3a82c1a3f241'
H=lambda b:hashlib.sha256(b).hexdigest()
def dump(v):return (json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode()
def put(p,b):
 with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
def verify():
 r=json.loads(REG.read_bytes());assert H(REG.read_bytes())==PIN
 for key,p in [('sourceSha256',D/'Capability.cs'),('dllSha256',E),('metricsSha256',pathlib.Path(__file__).with_name('overnight_capability_metrics.py')),('referenceSha256',ROOT/'game/.omega-work/v6-research-dot-20261209-02/round2/actor/actor.rnet'),('referenceVocabSha256',ROOT/'game/.omega-work/v6-research-dot-20261209-02/genesis/genesis_base_vocab.json')]:assert H(p.read_bytes())==r[key],key
 return r
def load_trace(b):
 xs=[json.loads(l) for l in b.decode('utf-8-sig').splitlines() if l.startswith('{')]
 if len(xs)!=1:raise ValueError('missing/ambiguous terminal envelope')
 return xs[0]
def aggregate(slots,mode):
 groups=defaultdict(list)
 for v in slots:groups[(v['target'],v['opponent'])].append(v)
 result=[];examples=[]
 for (target,opponent),vs in sorted(groups.items()):
  counts=Counter();variants=Counter();menus=Counter();nt=0;errs=Counter()
  for slot in vs:
   if not slot['ok']:errs[slot['reason']]+=1;continue
   v=slot['parsed'];nt+=1;counts.update(v['counts']);variants.update(v['fusionExecutionVariants']);menus.update(v['fusionMenuDenominators'])
   for ex in v['representatives']:
    if sum(z['target']==target and z['opponent']==opponent and z['kind']==ex['kind'] for z in examples)<2:
     examples.append(dict(target=target,opponent=opponent,mode=mode,index=slot['index'],seed=v['seed'],seat=v['seat'],first=v['first'],traceSha=v['traceSha'],**ex))
  def rate(num,den):return counts[num]/counts[den] if counts[den] else None
  result.append(dict(target=target,opponent=opponent,planned=len(vs),valid=nt,missing=len(vs)-nt,errors=errs,wdl=[counts['wins'],counts['draws'],counts['losses']],eventCounts=counts,executedFusionVariants=variants,offeredHostMaterialCountByDecision=menus,rates=dict(bankedBurstPerLateBankedPlayTurn=rate('bankThenLate16to20Turns','lateBankedRoachPlayedTurns'),twoTurnLethalPerNonlethalDamagingTurn=rate('twoOwnTurnVerifiedLethals','firstNonlethalDamagingTurns'),chosenMultiPerEligibleDecision=rate('multiMaterialExecuted','multiMaterialDecisionOpportunities'),secondFusionPerEligibleHostDecision=rate('secondStageHostExecuted','secondStageHostOpportunities'))))
 group={g['opponent']:g for g in result if g['target']=='造物鱼'};contrast={}
 if len(group)==2:
  a,b=[group[n] for n in ('中速皇','混土增幅法')]
  for k in ('chosenMultiPerEligibleDecision','secondFusionPerEligibleHostDecision'):
   x=a['rates'][k];y=b['rates'][k];contrast[k]=dict(midrange=x,earthSigil=y,earthMinusMid=None if None in (x,y) else y-x)
 return dict(mode=mode,planned=len(slots),valid=sum(s['ok'] for s in slots),groups=result,artifactOpponentConditionalRates=contrast,representativeSequences=examples)
def main():
 ap=argparse.ArgumentParser();sp=ap.add_subparsers(dest='op',required=True);sp.add_parser('preflight');sp.add_parser('smoke-report');p=sp.add_parser('holdout');p.add_argument('--mode',choices=['zero','fixed8'],required=True);p.add_argument('--candidate',type=pathlib.Path,required=True);p.add_argument('--candidate-sha',required=True);p.add_argument('--candidate-vocab',type=pathlib.Path,required=True)
 a=ap.parse_args();reg=verify()
 if a.op=='preflight':print(json.dumps({'registry':PIN,'nativeVerified':True,'simulation':0,'modes':['zero','fixed8'],'slotsPerMode':32}));return
 if a.op=='smoke-report':
  for f in sorted((D/'independent_smoke').glob('*.jsonl')):
   v=parse(load_trace(f.read_bytes()));print(json.dumps({k:v[k] for k in ('mode','seed','target','opponent','winner','simulations','counts')},ensure_ascii=True))
  return
 sha=a.candidate_sha.lower();actual=a.candidate.resolve(strict=True);assert sha!=reg['referenceSha256'] and H(actual.read_bytes())==sha,'candidate must be separately pinned, not reference'
 cv=json.loads(a.candidate_vocab.read_bytes());ref=json.loads((ROOT/'game/.omega-work/v6-research-dot-20261209-02/genesis/genesis_base_vocab.json').read_bytes());assert cv['baseCardIds']==ref['baseCardIds'] and cv['tokenVocab']==ref['tokenVocab'],'incompatible exporter vocab; do not compare'
 out=D/'heldout_runs'/sha/a.mode;out.mkdir(parents=True,exist_ok=False);put(out/'started.json',dump(dict(candidateSha=sha,candidateExportVocabSha=H(a.candidate_vocab.read_bytes()),registry=PIN,mode=a.mode,trainingAllowed=False)))
 slots=[];t=time.monotonic()
 for i in range(32):
  target=['虫妖','虫妖','造物鱼','造物鱼'][i//8];opp=['中速皇','混土增幅法'][i//8%2];seed=2026127101+(i//8)*2+(i//4)%2
  try:p=subprocess.run(['dotnet',str(E),'holdout',a.mode,str(i),str(actual),sha],cwd=ROOT,capture_output=True,timeout=180,env=dict(os.environ,DOTNET_PROCESSOR_COUNT='1'));raw,err,rc=p.stdout,p.stderr,p.returncode
  except subprocess.TimeoutExpired as e:raw,err,rc=e.stdout or b'',e.stderr or b'',-987
  put(out/f'{i:02d}.jsonl',raw);put(out/f'{i:02d}.stderr',err);s=dict(index=i,seed=seed,target=target,opponent=opp,rawSha=H(raw),ok=False)
  try:
   if rc:raise ValueError('timeout' if rc==-987 else 'native error; see stderr')
   z=load_trace(raw);assert [z[k] for k in ('ix','split','mode','sha','reference','target','opp','seed','owner','first')]==[i,'holdout',a.mode,sha,reg['referenceSha256'],target,opp,seed,i%2,(i//2)%2]
   s['parsed']=parse(z);s['ok']=True
  except (AssertionError,ValueError,KeyError) as e:s['reason']=str(e) or type(e).__name__
  slots.append(s);put(out/f'{i:02d}.disposition.json',dump({k:v for k,v in s.items() if k!='parsed'}));print('sealed',i+1,'/32',flush=True)
 report=aggregate(slots,a.mode);put(out/'report.json',dump(dict(registrySha=PIN,candidateSha=sha,seconds=time.monotonic()-t,nonTraining=True,**report)));print(out/'report.json')
if __name__=='__main__':main()
