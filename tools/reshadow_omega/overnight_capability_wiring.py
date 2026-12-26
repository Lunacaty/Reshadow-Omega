"""Disjoint 8-game wiring run ONLY upon explicit invocation for a committed trained generation; not strength."""
import argparse,json,subprocess,os
from overnight_capability_check import ROOT,D,REG,H,put,dump,load_trace,verify
from overnight_capability_fighter_preflight import checked
W=D/'wiring';E=W/'bin/Release/net10.0/OvernightCapabilityWiring.dll'
def main():
 p=argparse.ArgumentParser();p.add_argument('--run');p.add_argument('--generation',type=int);p.add_argument('--execute-wiring',action='store_true');a=p.parse_args();r=json.loads((W/'registry.json').read_bytes());verify()
 assert H(E.read_bytes())==r['nativeSha256'] and H((W/'Capability.cs').read_bytes())==r['sourceSha256'] and r['seeds']==list(range(2026128201,2026128209))
 if not a.execute_wiring:print(json.dumps(dict(mode='preflight-only',games=0,seedsReserved=r['seeds'],officialHoldout=False)));return
 assert a.run and a.generation is not None and a.generation>=1;v=checked(a.run,a.generation);sha=v['networkSha256'];out=W/'runs'/sha;out.mkdir(parents=True,exist_ok=False);results=[]
 for i,seed in enumerate(r['seeds']):
  mode='zero' if i%2==0 else 'fixed8'
  try:q=subprocess.run(['dotnet',str(E),'wiring',mode,str(i),v['network'],sha],cwd=ROOT,capture_output=True,timeout=180,env=dict(os.environ,DOTNET_PROCESSOR_COUNT='1'));b,err,rc=q.stdout,q.stderr,q.returncode
  except subprocess.TimeoutExpired as e:b,err,rc=e.stdout or b'',e.stderr or b'',-987
  put(out/f'{i:02d}.jsonl',b);put(out/f'{i:02d}.stderr',err);z={}
  try:
   assert rc==0;z=load_trace(b);assert z['split']=='wiring' and z['mode']==mode and z['ix']==i and z['seed']==seed and z['sha']==sha and z['independentReplay'] and z['trainingAllowed'] is False
   slot=dict(index=i,seed=seed,mode=mode,replayedTerminal=True,decisions=z['game']['decisions'],traceSha=z['traceSha'])
  except (AssertionError,ValueError,KeyError):slot=dict(index=i,seed=seed,mode=mode,replayedTerminal=False,returnCode=rc)
  results.append(slot)
 # Not a strength assay; no ranking, aggregate win rates or target generation.
 put(out/'wiring.json',dump(dict(purpose='wiring-only',strengthInferenceAllowed=False,trainingAllowed=False,officialHoldout=False,candidateSha=sha,slots=results)))
 print(out/'wiring.json')
if __name__=='__main__':main()
