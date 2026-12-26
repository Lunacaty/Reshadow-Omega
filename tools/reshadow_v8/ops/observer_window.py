"""Post-game coverage of human-defined acceptance checks. No policy imports.

Read only archived training trajectories. The owner, menu and chosen move
must join one-to-one. Each type is counted once per owner turn.
"""
import argparse,json
cli=argparse.ArgumentParser()
cli.add_argument("--completed",type=str,required=True)
cli.add_argument("--last",type=int,default=9)
args=cli.parse_args()
import gzip,collections,numpy as np
from pathlib import Path
T=Path(args.completed)
S=collections.Counter();n=0
for d in [T/'e273']+[T/'e300'/f'g{g:03}_collect_1' for g in range(2,args.last+1)]:
 p=json.loads((d/'protocol.json').read_text())
 if p['split']!='train':raise RuntimeError('not for training')
 owner=json.loads((d/'assignment.json').read_text())
 g={o['id']:o for o in map(json.loads,(d/'arena/games.jsonl').open())}
 groups={k:[(q['turn'],q['step'],q['program']) for q in x['ballot']['reviews']] for k,x in g.items()}
 side=set(owner['active']);N=collections.defaultdict(set)
 with np.load(d/'playbook.npz') as store:
  h=store["h"];play=store["actual"]
 pool=collections.defaultdict(collections.deque)
 for e,k in zip(h,play):
  if e[0] in side:pool[e[0]].append((e,k))
 with gzip.open(d/'arena/private_steps.jsonl.gz','rb') as fp:
  for event in map(json.loads,fp):
   x=event.get('stamp')
   if not x:
    j=event["game"]
    if event.get("prompt")=="Mulligan" or event["turn"]<1 or event["legal"]<2 or j not in side or event["seat"]!=owner["seat"][j//2]:continue
    row,k=pool[j].popleft()
    assert row[1]==event["turn"] and row[3]==event["legal"] and k==event["picked"]
    continue
   j=x['i']*2+x['lseat'];seat=x['seat']
   if j not in side or seat!=owner['seat'][j//2]:continue
   if x['legal']<2:continue
   row,k=pool[j].popleft()
   assert row[1]==x['turn'] and row[3]==x['legal'] and k==x['picked']
   deck=g[j]['deck'+str(seat)]
   if deck not in (8,12,13):continue
   q=x['turn'];step=x['step'];valid=set(x['playable'])
   h={k:i for i,k,_ in x['hand']}
   forms={90073110,90073120,90073130,90074110}
   windows=[]
   if deck==8:
    if valid.intersection(x['zero']):windows.append('zero')
    if h.get(10113140) in valid and valid.intersection(x['zero']):windows.append('both')
    if x['kind']=='PlayCard' and x['src'] in x['zero']:windows.append('usezero')
   if deck==12:
    if h.get(10104120) in valid and 10134310 in h:windows.append('tencombo')
   if deck==13:
    if len(set(x.get('forecast') or ())&forms)>=2:windows.append('fusion')
    if any(i in valid for k,i in h.items() if k in forms):windows.append('made')
   for w in windows:
    if (j,q,w) in N['all']:continue
    N['all'].add((j,q,w))
    Q=next((item for item in groups[j] if item[0]==q),None)
    contract=bool(row[8]);S[w,'contract']+=contract;S[w,'picked_earlier']+=int(Q is not None and Q[1]<step and Q[2]==0); S[w,'ballot']+=int(row[7]);S[w,'direct_change']+=int(k!=row[4]); S[w,'after_contract']+=int(contract and row[9]<q)
    group=('earlier' if Q[1]<step else 'at' if Q[1]==step else 'later') if Q else ('bound' if contract else 'skipped')
    S[w,group]+=1;S[w,"total"]+=1
    if Q and Q[2]>0:S[w,group+"+adopted"]+=1
 assert all(not q for q in pool.values())
 n+=len(side)
print(n)
for w in sorted({k for k,v in S}):print(w,{v:S[k,v] for k,v in S if k==w})