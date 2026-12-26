import base64, copy, json, unittest
from pathlib import Path
import numpy as np
import v6a_train_once as a

def v(actor=1,hand=((81,102),(82,102),(83,103)),p=4):
    return dict(actor=actor,pp=p,combo=1,ownHp=18,foeHp=19,
                hand=[dict(entity=i,card=c) for i,c in hand])
V={102:0,103:1,104:2}
class V6Tests(unittest.TestCase):
    def test_order_transform_removed_and_added(self):
        t=a.labels("resolved",v(),v(hand=((83,104),(84,102),(82,102)),p=2),V)
        self.assertEqual(t,([-2,0,0,0],[-100,0,3])) # added 84 is not a guessed 81->84 conversion
    def test_distinct_card_types_no_strategy_rank(self):
        for target in (103,104):
            self.assertEqual(a.labels("terminal",v(),v(hand=((81,target),)),V)[1],[V[target]+1,-100,-100])
    def test_mask_no_zero_target(self):
        for s in ("pending","unknown","turn_boundary"):
            self.assertIsNone(a.labels(s,v(),None,V))
            with self.assertRaises(ValueError):a.labels(s,v(),v(),V)
        self.assertEqual(a.labels("resolved",v(),v(),V)[0],[0]*4)
    def test_reject_hidden_pov_ids_and_fault(self):
        for post in [dict(v(),enemyHand=[]),v(actor=0),v(hand=((81,103),(81,102))),v(hand=((81,999),))]:
            with self.assertRaises(ValueError):a.labels("resolved",v(),post,V)
        with self.assertRaises(ValueError):a.labels("fault",v(),None,V)
    def test_forbidden_wire_and_hidden_zone(self):
        # Construct an independent blank public fixture (not prior match, P02, or locked evaluation data).
        before=v(hand=((81,102),));S,D,W,A=64,56,64,28
        entity=np.zeros((S,D),np.float32)
        entity[:4,0]=[1,2,3,4];entity[0,3:5]=[18/20,19/20];entity[0,12]=np.log(2)/3.5
        ci=np.full(S,-1,dtype=np.int16);ci[3]=0
        pad=np.arange(S)>=4
        raw_arrays=[ci,pad,entity,np.zeros(3,np.uint8),np.zeros(3,np.uint8),
                    *[np.zeros(W,np.uint8) for _ in range(3)],np.zeros((W,A),np.float32),np.arange(W)<2]
        raw={k:base64.b64encode(s.tobytes()).decode() for k,s in zip(a.NAMES,raw_arrays)};raw["OpponentClanIdx"]=0
        self.assertEqual(a.decode(raw,2,1,before,V)[1],[3])
        for key,i,value in (("OwnDeckBag",0,1),("ObservedOppBag",0,1),("EntityFeatures",14,1),
                            ("EntityFeatures",4*D,5),("ActionFeatures",8,1),("CardIndices",11,1)):
            bad=copy.deepcopy(raw);arr=np.frombuffer(base64.b64decode(bad[key]),dtype=a.TYPES[a.NAMES.index(key)]).copy()
            arr[i]=value;bad[key]=base64.b64encode(arr.tobytes()).decode()
            with self.subTest(k=key,i=i),self.assertRaises(ValueError): a.decode(bad,2,1,before,V)
        with self.assertRaises(ValueError):a.decode(raw,2,2,before,V)
        with self.assertRaises(ValueError):a.decode(raw,2,1,v(hand=((81,104),)),V)
if __name__=="__main__":unittest.main()
