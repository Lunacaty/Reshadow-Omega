"""Check a fighter export against its committed rule vocabulary; no match is executed."""
import argparse,hashlib,json,pathlib,shutil,subprocess
from overnight_capability_check import ROOT,REG,verify
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def checked(run,gen):
 r=verify();run=pathlib.Path(run).resolve(strict=True);runmeta=run/'RUN.json';cfg=json.loads(runmeta.read_bytes());assert cfg['schema']=='fighter-run/v1' and cfg['weightParent'] is None and not cfg['teacher'] and cfg['source']['ruleBank']=='644d3f27692eba8e7f191e69c6caac7d4cb1b88a50e1b57e8999c15aaa2b2bec';assert 0<=gen<=cfg['gens'];prev=None;rules=None
 reserved=set(range(2026127101,2026127109))|set(range(2026127901,2026127903))|set(range(2026128201,2026128209));assert not reserved.intersection(range(cfg['baseSeed'],cfg['baseSeed']+cfg['gens']*cfg['episodesPerGen'])),'evaluation/training seed collision'
 for g in range(gen+1):
  folder=run/f'g{g:03d}';cp=folder/'COMMITTED.json';receipt=json.loads(cp.read_bytes())
  assert receipt['schema']=='fighter-gen-commit/v1' and receipt['generation']==g and receipt['parentCommit']==prev and receipt['contract']==H(runmeta)
  dst=(folder/receipt['attempt']).resolve(strict=True);assert dst.parent==folder and dst.name.startswith('attempt-');net=dst/'network.rnet';assert H(net)==receipt['files']['network.rnet']
  if g:
   col=folder/'COLLECTED.json';cc=json.loads(col.read_bytes());assert H(col)==receipt['collectReceipt'] and cc['parentCommit']==prev
  else:
   rules=dst/'rules.json';assert H(rules)==receipt['files']['rules.json']=='d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b'
  prev=H(cp)
 b=json.loads(rules.read_bytes());assert b['semanticMode']=='ordered' and [c['index'] for c in b['cards']]==list(range(len(b['cards'])))
 vocab=dict(poolId=b['poolId'],tokenVocab=b['tokenVocab'],baseCardIds=[c['cardId'] for c in b['cards']]);canonical=(json.dumps(vocab,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
 v=ROOT/'game/.omega-work/v6-research-dot-20261209-02/genesis/genesis_base_vocab.json';assert canonical==v.read_bytes() and hashlib.sha256(canonical).hexdigest()==r['referenceVocabSha256']
 return dict(generation=gen,commitSha256=prev,network=str(net),networkSha256=H(net),fighterGenesisRules=str(rules),rulesSha256=H(rules),candidateVocab=str(v),vocabSha256=H(v),orderedCards=len(vocab['baseCardIds']),tokenIndexEntries=len(vocab['tokenVocab']),exactMappedBytes=True,holdoutGames=0)
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--run',required=True,type=pathlib.Path);a.add_argument('--generation',required=True,type=int);a.add_argument('--probe-native',action='store_true');q=a.parse_args();v=checked(q.run,q.generation)
 if q.probe_native:
  exe=shutil.which('pwsh');assert exe,'PowerShell 7.4+ needed for native-only probe'
  p=subprocess.run([exe,'-NoProfile','-File',str(ROOT/'tools/reshadow_omega/overnight_capability_native_probe.ps1'),'-Candidate',v['network'],'-CandidateSha',v['networkSha256']],cwd=ROOT,capture_output=True,timeout=60,check=True)
  z=json.loads(p.stdout.decode('utf-8-sig').strip().splitlines()[-1]);assert z['schema']=='fighter-capability-native-zero-game/v1' and z['noGames'] and z['finiteSyntheticActionValue'] and z['cards']==293 and z['seed'] is None and z['candidate']==v['networkSha256'];v['nativeZeroGamesProbe']=z
 print(json.dumps(v,ensure_ascii=True))
