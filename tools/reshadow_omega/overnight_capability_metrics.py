"""Outcome-only analysis of a complete, independently replayed native capability trace. No trainer imports."""
from collections import Counter,defaultdict
ROACH=10113140
def parse(r):
 if not(r.get('schema')=='reshadow-overnight-capability-replay/v1' and r.get('trainingAllowed') is False and r.get('independentReplay') is True):raise ValueError('unverified or training trace')
 f=r['owner'];opp=1-f;g=r['game'];steps=g['steps'];assert f in (0,1) and g['winner'] in (-2,0,1) and g['decisions']==len(steps) and [s['n'] for s in steps]==list(range(1,len(steps)+1))
 counts=Counter(); variants=Counter(); menus=Counter(); reps=[]; poolbank={};bought={}; used_hosts=set(); turns=defaultdict(lambda:dict(dmg=0,uncertain=0,roach=[],banked=[],attack=[],ns=[],bankStarts=[],face=0))
 evidence=lambda s:dict(n=s['n'],active=s['active'],actor=s['actor'],turn=s['turn'],kind=s['kind'],entity=s['sid'],card=s['card'],leaderTarget=s['face'],legalHash=s.get('legalHash'),hp=s.get('hp'),after=s.get('after'),events=s.get('events'),chosenFuse=s.get('chosenFuse'))
 def note(kind,indices,**extra):
  if sum(z['kind']==kind for z in reps)<2:
   reps.append(dict(kind=kind,indices=sorted(set(indices)),sequence=[evidence(steps[i-1]) for i in sorted(set(indices)) if 0<i<=len(steps)],**extra))
 counts['games']=1;counts['wins']=int(g['winner']==f);counts['draws']=int(g['winner']==-2);counts['losses']=int(g['winner']==opp)
 for s in steps:
  assert s['actor'] in (0,1) and s['active'] in (0,1) and s['legalCount']>=0
  n=s['n']; t=s['turn'];q=turns[t] if s['active']==f else None
  for id in list(bought):
   if id not in s['held']:del bought[id]
  if q is not None:
   q['ns'].append(n)
   face=sum(e['amount'] for e in s['events'] if e['kind']=='OnDamaged' and e['target']==opp)
   if s['boundary']:q['uncertain']+=face
   else:q['dmg']+=face
   if face>0:q['face']+=1
  if s['actor']==f and s['active']==f and s['phase']=='main':
   if s['playable']:
    counts['legalRoachDecisionOpportunities']+=1
    if 'hasOpportunity' not in q:counts['legalRoachTurns']+=1;q['hasOpportunity']=True
   if s['kind']=='PlayCard' and s['card']==ROACH:
    assert s['sid'] in s['playable'];q['roach'].append((n,s['sid']));counts['roachPlayed']+=1
    if s['sid'] in bought and bought[s['sid']][0]<t:q['banked'].append((n,s['sid'],bought[s['sid']][1],bought[s['sid']][2]));counts['bankedEntityLaterPlayed']+=1
   if s['kind']=='Attack' and s['card']==ROACH and s['face']==opp:q['attack'].append(n)
   for id in s['playable']:
    if id in s['heldAfter'] and not(s['kind']=='PlayCard' and s['sid']==id):poolbank.setdefault((t,id),n)
   fs=s['fusion']; cc=s.get('chosenFuse')
   if fs:
    counts['fusionDecisionOpportunities']+=1
    hosts={z['host'] for z in fs};counts['secondStageHostOpportunities']+=len(hosts & used_hosts)
    if any(len(z['materials'])>=2 for z in fs):counts['multiMaterialDecisionOpportunities']+=1
    for v in set(str(z['source'])+' x'+str(len(z['materials'])) for z in fs):menus[v]+=1
   if cc is not None:
    assert cc in fs and s['kind']=='FuseCards' and s['sid']==cc['host'] and s['card']==cc['source']
    counts['fusionExecuted']+=1;counts['multiMaterialExecuted']+=int(len(cc['materials'])>=2)
    counts['secondStageHostExecuted']+=int(cc['host'] in used_hosts);used_hosts.add(cc['host'])
    v=str(cc['source'])+'->'+str(s['postCard'])+' / '+','.join(map(str,sorted(m['card'] for m in cc['materials'])));variants[v]+=1
    if s['postCard']!=cc['source']:counts['observedImmediateTransforms']+=1
    note('fusion', [n],variant=v,legalVariantsAtDecision=len(fs))
  if q is not None and s['boundary']:
   for (tt,id),ni in list(poolbank.items()):
    if tt==t and id in s['heldAfter']:
     bought.setdefault(id,(tt,ni,n));counts['bankedEntityTurnOpportunities']+=1;q['bankStarts'].append(id)
   poolbank={p:ni for p,ni in poolbank.items() if p[0]!=t}
  for id in list(bought):
   if id not in s['heldAfter']:del bought[id]
  for k in list(poolbank):
   if k[1] not in s['heldAfter']:del poolbank[k]
 for t,q in turns.items():
  if t>=6:
   counts['lateOwnTurns']+=1
   if q['banked']:counts['lateBankedRoachPlayedTurns']+=1
   if q['uncertain']:counts['lateBoundaryDamageUnattributedTurns']+=1
   if 16<=q['dmg']<=20 and not q['uncertain']:
    counts['late16to20FaceDamageTurns']+=1
    if q['banked']:
     counts['bankThenLate16to20Turns']+=1
     note('bankThenLate16to20',[q['banked'][0][2],q['banked'][0][3]]+q['ns'],turn=t,grossFaceDamage=q['dmg'],roachAttackFaceSeen=bool(q['attack']))
   if q['dmg']>20 and not q['uncertain']:counts['lateGreaterThan20FaceDamageTurns']+=1
  if not q['dmg'] or q['uncertain'] or not q['ns']:continue
  last=q['ns'][-1];end=steps[last-1]
  if end['after'][opp]<=0 or not end['boundary']:continue
  counts['firstNonlethalDamagingTurns']+=1
  nxt=turns.get(t+1)
  if not nxt:continue
  counts['firstDamageThenReachedNextOwnTurn']+=1;first=nxt['ns'][0]
  reply=[s for s in steps[last:first-1] if s['active']==opp]
  if not(reply and nxt['dmg']>0 and not nxt['uncertain'] and nxt['ns'][-1]==len(steps) and g['winner']==f and steps[-1]['after'][opp]<=0):continue
  final=steps[-1]
  if not any(e['kind']=='OnDamaged' and e['target']==opp and e['amount']>0 for e in final['events']):continue
  counts['twoOwnTurnVerifiedLethals']+=1
  responded=any(s['actor']==opp and s['phase']=='main' and s['legalCount']>0 for s in reply);drain=any(s['actor']==opp and s['healCapable']>0 for s in reply)
  heal=sum(e['amount'] for s in reply if not s['boundary'] for e in s['events'] if e['kind']=='OnHealed' and e['target']==opp)
  uncertain=any(e['kind']=='OnHealed' and e['target']==opp for s in reply if s['boundary'] for e in s['events'])
  reason='healed' if heal else 'boundaryHealUnknown' if uncertain else 'noReplyDecision' if not responded else 'legalDrainOptionNoHeal' if drain else 'replyNoHealOtherOptionsUnknown'
  counts['twoTurnHealWindow:'+reason]+=1
  note('twoOwnTurnLethal',q['ns']+[s['n'] for s in reply]+nxt['ns'],grossFirst=q['dmg'],grossSecond=nxt['dmg'],intermediateHp=end['after'][opp],healed=heal,legalDrainWitness=drain,reply=reason,roachPlayed=bool(q['roach'] or nxt['roach']))
 return dict(counts=dict(counts),fusionExecutionVariants=dict(variants),fusionMenuDenominators=dict(menus),representatives=reps,seed=r['seed'],seat=f,first=r['first'],target=r['target'],opponent=r['opp'],mode=r['mode'],winner=g['winner'],simulations=g['simulations'],traceSha=r.get('traceSha'))
