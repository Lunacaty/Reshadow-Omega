import copy
import unittest
import torch
from tools.reshadow_v10.v107_step0 import led, kl, validate_source, Reject, paired_summary

def demo():
    m=[dict(actor=0,turn=4,action="Attack|11:1:3|21:1:8|",draw=False,random=False)]
    a=[dict(actor=0,turn=4,action=m[0]["action"],nativeMove=0,pick=0,width=2,hash="a"*64,commit=False),
       dict(actor=0,turn=4,action=m[0]["action"],nativeMove=0,pick=1,width=2,hash="b"*64,commit=True)]
    return dict(status="candidate",deterministicCertified=True,exactReplay=True,hiddenReplayWins=5,
        sourceGameId="1:0:0",seed=1,roach=0,first=0,ar=a,moves=m,arT0=0,nativeT0=0,rootHash="a"*64,turn=4)
class TestV107(unittest.TestCase):
    def test_good(self):
        validate_source(demo())
    def test_reject(self):
        for name,fn in [
          ("same-card-diff-entity",lambda x:x["ar"][1].update(action="Attack|12:1:3|21:1:8|")),
          ("swapped-target",lambda x:x["ar"][1].update(action="Attack|11:1:3|22:1:8|")),
          ("bad-pick",lambda x:x["ar"][1].update(pick=2)),
          ("missing-step",lambda x:x["ar"].pop()),
          ("cross-turn",lambda x:x["ar"][1].update(turn=5)),
          ("draw",lambda x:x["moves"][0].update(draw=True)),
          ("rng",lambda x:x["moves"][0].update(random=True)),
          ("hidden",lambda x:x.update(hiddenReplayWins=4)),
          ("no-exact",lambda x:x.update(exactReplay=False)),
        ]:
            with self.subTest(name=name), self.assertRaises(Reject):
                x=demo();fn(x);validate_source(x)
    def test_loss(self):
        z=torch.tensor([0.,1.,2.],requires_grad=True)
        self.assertAlmostEqual(float(led(z,{0,1})),float(led(z[[1,0,2]],{0,1})),places=6)
        self.assertEqual(float(led(torch.tensor([2.]),{0})),0.)
        self.assertAlmostEqual(float(kl(z,z)),0.,places=6)
        led(z,{0,1}).backward();self.assertTrue(torch.isfinite(z.grad).all())
        with self.assertRaises(Reject):led(z,set())
        with self.assertRaises(Reject):led(z,{3})
    def test_duplicate_source(self):
        a=dict(valid=True,success=False,key="1:0:0",turn=4,roach=0,first=0)
        b=dict(a,success=True)
        with self.assertRaises(Reject):paired_summary([a,a],[b,b],1)
        with self.assertRaises(Reject):paired_summary([a],[dict(b,key="2:0:0")],1)

if __name__=="__main__":unittest.main()
