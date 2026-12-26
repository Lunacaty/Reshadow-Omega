import unittest
from types import SimpleNamespace
import numpy as np
import torch

from tools.reshadow_v8.ops.segment_pairs import Segments, paired_loss, learn


class SegmentTests(unittest.TestCase):
    def test_all_pairs_reach_update_even_in_single_pair_chunks(self):
        class Policy(torch.nn.Module):
            def __init__(self):
                super().__init__()
                self.w = torch.nn.Parameter(torch.zeros(2))

            def public_actions(self, ctx, legal, **kwargs):
                return (ctx @ self.w)[:, None] * legal[:, :, 0], None

        policy = Policy()
        # The two comparisons affect disjoint parameters in opposite directions.
        data = dict(idx=torch.arange(4), game=np.arange(4), n=torch.full((4,), 2),
                    offsets=torch.arange(4)*2, context=torch.eye(2).repeat_interleave(2, dim=0),
                    act=torch.tensor([0,1,0,1]), target=torch.tensor([-1.,1.,1.,-1.]),
                    legal=torch.tensor([0.,1.]*4)[:, None], old=torch.full((4,), -np.log(2)),
                    obs=torch.zeros(4), ent=torch.zeros(4), epad=torch.zeros(4),
                    steps=4, behavior_change=0.)
        result = learn(policy, torch.optim.SGD(policy.parameters(), lr=.1), data,
                       SimpleNamespace(batch=1, passes=1), 43)
        self.assertEqual((result["pairs"],result["updates"]), (2,1))
        self.assertGreater(policy.w[0].item(), 0.)
        self.assertAlmostEqual(policy.w[0].item(), -policy.w[1].item())

    def test_sequence_credit_and_sign(self):
        x = torch.zeros(5, requires_grad=True)
        arm = torch.tensor([0, 1, 1, 1, 1])
        pair = torch.zeros_like(arm)
        paired_loss(x, arm, pair, arm.float()*2-1, 1).backward()
        self.assertGreater(x.grad[0].item(), 0)
        self.assertTrue(torch.all(x.grad[1:] < 0))
        self.assertAlmostEqual(x.grad.sum().item(), 0)

    def test_no_gradient_for_ties(self):
        x = torch.zeros(2, requires_grad=True)
        paired_loss(x, torch.arange(2), torch.tensor([0, 0]), torch.ones(2), 1).backward()
        self.assertEqual(x.grad.abs().sum().item(), 0)

    def test_control_and_boundaries(self):
        s = Segments(16, 91, "cpu")
        s.start.fill_(2)
        s.stop.fill_(4)
        focal = torch.zeros(8, dtype=torch.long)
        legal = torch.zeros(16, 3, 172)
        legal[:, 0, 0] = legal[:, 1, 1] = 1
        pad = torch.tensor([[False,False,True]]).repeat(16, 1)
        logits = torch.tensor([[2.,1.,10.]]).repeat(16, 1)
        for seat, turn in [(0,1),(0,2),(0,3),(0,4),(1,2)]:
            q = torch.zeros(16, 5, dtype=torch.int32)
            q[:, 0] = torch.arange(16)
            q[:, 1] = seat
            q[:, 4] = turn
            pick, active = s.choose(q, legal, pad, logits, focal)
            self.assertEqual(bool(active.all()), seat == 0 and 2 <= turn < 4)
            self.assertFalse(pick[::2].any())
            self.assertFalse(pick[~active].any())
            self.assertFalse((pick == 2).any())

    def test_outcomes_from_either_seat_and_unknown_pair(self):
        s = Segments(8, 13, "cpu")
        s.fixed[:] = torch.tensor([True,True,False,False])
        got = s.report(np.array([1,0,0,1,1,0,-1,0]), torch.tensor([0,1,1,0]),
                       np.array([True,True,True,False]))
        self.assertEqual(got["persistent"], dict(n=2, better=2, worse=0, rescued=2))
        self.assertEqual(got["redraw"], dict(n=1, better=0, worse=1, rescued=0))
