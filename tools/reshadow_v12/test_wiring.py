"""Tiny interfaces and fabricated numbers only. No model weights, engine or optimizer."""
import random
import unittest

import numpy as np
import torch
from torch import nn

from .crossed import actor_sum, capture, perturb, phase, sample, weights
from .train import ARMS, collect, controller, make_keys, matchup, schedule, score, update, verify_histories


class FakeHead(nn.Module):
    def invalidate_rule_cache(self):
        pass

    def __init__(self, sign=1):
        super().__init__()
        self.policy_head = nn.Sequential(nn.Linear(2,1,bias=False))
        with torch.no_grad():
            self.policy_head[-1].weight.copy_(torch.tensor([[sign, -sign]]))
        self.eval()

    def forward(self, graph, frames, use_rule_cache=False):
        x = torch.eye(2).expand(len(frames),2,2)
        y = self.policy_head(x).squeeze(-1)
        return dict(logits=y, option_log_probs=y.log_softmax(-1),
                    option_valid=torch.ones_like(y,dtype=torch.bool))


class ScriptedWire:
    """Seven fabricated two-option menus. Terminal data describe scripted bits, not real play."""
    def __init__(self,n):
        self.n = n
        self.steps = []
        self.turn = 1
        self.frames = self.emit()

    def emit(self):
        return [dict(episode=1,seat=0,deck=8,turn_actions=0,observation=dict(turn=self.turn),
                     min_select=0,max_select=1,options=[0,1],prefix=[],opponent_prior=np.array([1.]),
                     outcome=-2) for _ in range(self.n)]

    def step(self, actions):
        self.steps.append(actions.tolist())
        self.turn += 1
        self.frames = self.emit()
        if self.turn==8:
            for i,f in enumerate(self.frames):
                f.update(episode=2,outcome=self.steps[2][i],operating_telemetry=[8,4,0])
        return self.frames


class WireTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_routing(self):
        self.assertEqual([phase(t) for t in range(1,8)], [None,None,0,0,1,1,None])
        for arm in ARMS:
            for t in range(12):
                self.assertEqual(controller(False,t,arm),"foe")
                if t not in (3,4,5,6):
                    self.assertEqual(controller(True,t,arm),"base")
        self.assertEqual(controller(True,3,"E"),"student")
        self.assertEqual(controller(True,5,"L"),"student")

    def test_no_illegal_results(self):
        row = dict(seat=1,first=0)
        self.assertEqual(score(-1,row,[4,8,0]),0.5)
        self.assertEqual(score(1,row,[4,8,0]),1)
        for out,receipt in ((-3,[4,8,0]), (1,[4,8,1]), (1,None)):
            with self.assertRaises(ValueError):
                score(out,row,receipt)
        for scores in ([[0.,1.,0.,-1.]], [[1.,0.]], [[0.,0.,0.,float("nan")]]):
            with self.assertRaises(ValueError):
                weights(scores)

    def test_keys(self):
        keys = make_keys(random.Random(3), 6, "cross")
        self.assertEqual(keys[0][0],keys[1][0])
        self.assertEqual(keys[0][1],keys[2][1])
        self.assertNotEqual(keys[0][0],keys[2][0])
        self.assertNotEqual(keys[0][1].coin(5,1),keys[0][1].coin(6,1))
        control = make_keys(random.Random(3),6,"diagonal")
        self.assertEqual(len(set(z for k in control for z in k)),8)
        self.assertEqual(sample([-.69314718,-.69314718],0.85),1)
        tr = schedule(3072)
        ev = schedule(1024,True)
        self.assertEqual(len({k["seed"] for k in tr+ev}),4096)
        self.assertEqual(len({matchup(k)[0] for k in ev}),4)

    def test_mask_and_loss(self):
        z = torch.zeros(1,3,requires_grad=True)
        h = torch.tensor([[[1.,2.],[.5,3.],[1.,1.]]],requires_grad=True)
        valid = torch.tensor([[True,True,False]])
        lp, _ = perturb(z,h,valid,torch.tensor([[.5,1.]]),0.8)
        self.assertTrue(torch.isneginf(lp[0,2]))
        loss = actor_sum(lp,torch.tensor([1]),torch.tensor([1.]),2)
        torch.testing.assert_close(loss,-lp[0,1]/8)
        loss.backward()
        self.assertTrue(h.grad.abs().sum()>0)
        self.assertEqual(float(h.grad[0,2].abs().sum()),0.)

    def test_mismatch_stops(self):
        with self.assertRaises(RuntimeError):
            verify_histories([[[],[0]], [[],[1]], [[],[]], [[],[]]],4,range(4),"cross")

    def test_replay_with_no_optimizer(self):
        class NoStep:
            def zero_grad(self, **kwargs):
                pass

            def step(self):
                pass

        models = dict(base=FakeHead(),student=FakeHead(-1))
        _, records, _ = collect(ScriptedWire(4), schedule(1), None, models, "cpu",
                                "cross", random.Random(72))
        for rec in records:
            rec[3]["observation"].update(entity=[],event=[])
        def walk(scores):
            models["student"].zero_grad()
            return update(models["student"],None,"cpu",NoStep(),[scores],records,"cross",
                          planner=lambda rows, **kw: [range(len(rows))])
        self.assertFalse(walk([0,0,0,0])["stepped"])
        only_late = walk([0,1,1,0])
        self.assertEqual((only_late["early_deals"],only_late["late_deals"]),(0,1))
        only_early = walk([0,0,1,1])
        self.assertEqual((only_early["early_deals"],only_early["late_deals"]),(1,0))

    def test_scripted_wire(self):
        models = dict(base=FakeHead(),student=FakeHead(-1),control=FakeHead(-1),foe=FakeHead())
        for mode in ("cross","diagonal","eval"):
            wire = ScriptedWire(5 if mode=="eval" else 4)
            ys, records, stats = collect(wire,schedule(1),None,models,"cpu",mode,random.Random(99))
            if mode=="eval":
                self.assertEqual(wire.steps[2],[0,1,0,1,1])
                self.assertEqual(wire.steps[5],[0,0,1,1,1])
                self.assertEqual(ys,[[1.,0.,1.,0.,0.]])
                self.assertFalse(records)
            else:
                self.assertEqual(len(records),16)
                if mode=="cross":
                    self.assertEqual(wire.steps[2][::2],wire.steps[2][1::2])
                lp, _ = capture(models["student"],None,[r[3] for r in records],
                                [r[5] for r in records],0.8)
                for i, r in enumerate(records):
                    self.assertAlmostEqual(lp[i,r[4]].item(),r[6],places=5)
                self.assertEqual(len(models["student"].policy_head[-1]._forward_pre_hooks),0)
            self.assertEqual(stats["idle_steps"],0)


if __name__=="__main__":
    unittest.main()
