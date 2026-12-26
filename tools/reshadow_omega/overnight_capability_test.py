"""No real games; positive, negative, ambiguous and identity-strict replay fixtures."""
import copy,unittest
from overnight_capability_metrics import parse,ROACH
def row(n,a,t,kind='PlayCard',**kw):
 s=dict(n=n,actor=a,active=a,turn=t,boundary=False,phase='main',legalCount=2,legalHash='mock',kind=kind,sid=-1,card=-1,face=-1,held=[],heldAfter=[],playable=[],fusion=[],chosenFuse=None,postCard=-1,healCapable=0,hp=[20,20],after=[20,20],events=[]);s.update(kw);return s
def ev(k,s,n):return dict(kind=k,target=s,amount=n)
def trace(st,winner=0):
 return dict(schema='reshadow-overnight-capability-replay/v1',independentReplay=True,trainingAllowed=False,owner=0,seed=-111,first=0,target='synthetic',opp='mock',mode='synthetic',game=dict(winner=winner,steps=st,decisions=len(st),simulations=0))
def banking(n=18):
 return [row(1,0,5,'EndTurn',held=[8],heldAfter=[8],playable=[8],boundary=True),row(2,1,5,'EndTurn',held=[8],heldAfter=[8],boundary=True),row(3,0,6,'PlayCard',card=ROACH,sid=8,held=[8],playable=[8]),row(4,0,6,'Attack',card=ROACH,sid=8,face=1,events=[ev('OnDamaged',1,n)],after=[20,0])]
def two():
 return [row(1,0,5,'Attack',face=1,events=[ev('OnDamaged',1,8)],after=[20,12]),row(2,0,5,'EndTurn',boundary=True,after=[20,12]),row(3,1,5,'PlayCard',events=[ev('OnHealed',1,3)],hp=[20,12],after=[20,15]),row(4,1,5,'EndTurn',boundary=True),row(5,0,6,'Attack',face=1,events=[ev('OnDamaged',1,15)],after=[20,0])]
def num(t,k,w=0):return parse(trace(t,w))['counts'].get(k,0)
class CapabilityEvidence(unittest.TestCase):
 def test_bank_positive(self):
  for n in (16,18,20):self.assertEqual(num(banking(n),'bankThenLate16to20Turns'),1)
 def test_bank_wrong_quantity_card_or_early(self):
  for n in (15,21):self.assertEqual(num(banking(n),'bankThenLate16to20Turns'),0)
  a=banking();a[0]['playable']=[];self.assertEqual(num(a,'bankThenLate16to20Turns'),0)
  a=banking();a[1]['heldAfter']=[];a[2].update(sid=9,held=[9],playable=[9]);self.assertEqual(num(a,'bankThenLate16to20Turns'),0)
  a=banking();a[-1]['boundary']=True;self.assertEqual(num(a,'bankThenLate16to20Turns'),0)
 def test_two_turn_observed_heal(self):
  a=two();self.assertEqual(num(a,'twoTurnHealWindow:healed'),1);self.assertEqual(num(a,'twoOwnTurnVerifiedLethals',1),0)
 def test_two_turn_no_heal_and_unknown(self):
  a=two();a[2]['events']=[];a[2]['healCapable']=1;self.assertEqual(num(a,'twoTurnHealWindow:legalDrainOptionNoHeal'),1)
  a[2]['healCapable']=0;self.assertEqual(num(a,'twoTurnHealWindow:replyNoHealOtherOptionsUnknown'),1)
  a[2]['phase']=a[3]['phase']='pending';self.assertEqual(num(a,'twoTurnHealWindow:noReplyDecision'),1)
  a=two();a[2]['boundary']=True;self.assertEqual(num(a,'twoTurnHealWindow:boundaryHealUnknown'),1)
  a=two();a[-1]['events']=[];self.assertEqual(num(a,'twoOwnTurnVerifiedLethals'),0)
 def test_legal_fusion_is_not_execution(self):
  o={'host':5,'source':90073110,'materials':[{'entity':6,'card':1},{'entity':7,'card':2}]}
  t=[row(1,0,3,'EndTurn',fusion=[o])];self.assertEqual(num(t,'multiMaterialDecisionOpportunities'),1);self.assertEqual(num(t,'fusionExecuted'),0)
  t=[row(1,0,3,'FuseCards',sid=5,card=90073110,fusion=[o],chosenFuse=o,postCard=90074110)]
  self.assertEqual(num(t,'observedImmediateTransforms'),1);self.assertEqual(num(t,'secondStageHostExecuted'),0)
  t.append(row(2,0,3,'FuseCards',sid=5,card=90073110,fusion=[o],chosenFuse=o,postCard=90074110));self.assertEqual(num(t,'secondStageHostExecuted'),1)
  t[-1]['fusion']=[];self.assertRaises(AssertionError,num,t,'fusionExecuted')
 def test_decline_uncertified(self):
  a=trace(two());a['independentReplay']=False;self.assertRaises(ValueError,parse,a)
if __name__=='__main__':unittest.main()
