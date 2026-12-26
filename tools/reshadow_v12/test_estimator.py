"""Exact enumeration of two-stage Bernoulli policies. No game or network."""

from itertools import product
import unittest

import torch

from .crossed import weights


def binary_logprob(p, action):
    return torch.log(p) if action else torch.log1p(-p)


def outcomes(p, q, early_death):
    """Each column uses a single uniform variate at both row-specific thresholds."""
    # These are integration weights at the policy being tested. Differentiating
    # them again inside the score-function surrogate would double count effects.
    a = p.detach().item()
    b = q.detach().tolist()
    cuts = sorted({0., *b, 1.})
    columns = [((lo + hi) / 2, hi - lo) for lo, hi in zip(cuts, cuts[1:])]
    for rows in product((0, 1), repeat=2):
        row_mass = (a if rows[0] else 1-a) * (a if rows[1] else 1-a)
        for (u, du), (v, dv) in product(columns, repeat=2):
            scores, terms = [], []
            for x, coin in product(rows, (u, v)):
                y = int(coin < b[x])
                dead = early_death and x == 0
                scores.append(0. if dead else ((1., .5), (0., 1.))[x][y])
                terms.append(torch.stack((
                    binary_logprob(p, x),
                    p.new_zeros(()) if dead else binary_logprob(q[x], y),
                )))
            yield row_mass * du * dv, scores, torch.stack(terms)


class EstimatorTest(unittest.TestCase):
    def test_both_gradients_match_exact_value(self):
        for dead, offsets in product((False, True), ((-.8, 1.2), (1., -.5))):
            with self.subTest(early_death=dead, offsets=offsets):
                # One parameter is shared across both stages.
                t = torch.tensor([-.3, *offsets, .2], dtype=torch.float64, requires_grad=True)
                p, *late = (t[:3] + t[3]).sigmoid().unbind()
                q = torch.stack(late)
                value = p*q[1] + (1-p)*(0. if dead else 1-.5*q[0])
                exact, = torch.autograd.grad(value, t, retain_graph=True)
                mass, y, terms = zip(*outcomes(p, q, dead))
                self.assertAlmostEqual(sum(mass), 1.)
                probs = t.new_tensor(mass)
                logp = torch.stack(terms)
                for method in ("cross", "diagonal"):
                    w = weights(y, method=method)
                    self.assertEqual(w.shape, (len(mass), 4, 2))
                    surrogate = (logp*w).sum((1, 2)).dot(probs)/4
                    got, = torch.autograd.grad(surrogate, t, retain_graph=True)
                    torch.testing.assert_close(got, exact, rtol=1e-12, atol=1e-12)

    def test_early_score_is_identical_after_summing_columns(self):
        # For fixed early row scores, swapping the two baseline columns
        # leaves their sum unchanged, even for a late-only win or a draw.
        y = list(product((0., .5, 1.), repeat=4))
        early = [weights(y, method=m)[:, :, 0].reshape(-1, 2, 2).sum(-1)
                 for m in ("cross", "diagonal")]
        torch.testing.assert_close(*early, rtol=0, atol=0)

    def test_early_only_reward_eliminates_spurious_late_gradient(self):
        # The early choice decides the outcome. For late logits sharing a
        # bias, q0=.25 and q1=.75 give these scores at coins .10 and .50.
        y = [[0., 0., 1., 1.]]
        score = torch.tensor([.75, -.25, .25, .25], dtype=torch.float64)
        def estimate(method):
            return weights(y, method=method)[0, :, 1].dot(score).item()/4
        self.assertEqual(estimate("cross"), 0.)
        # Both rows currently sum to .5. Move coin .50 to .90 to make
        # the samplewise difference visible while keeping rewards fixed.
        score[3] = -.75
        self.assertEqual(estimate("cross"), 0.)
        self.assertEqual(estimate("diagonal"), -.25)

    def test_cross_can_have_larger_late_variance(self):
        # Row choice zero ends the game. Otherwise a fair late coin wins.
        # Both estimators have the same mean, but neither dominates in general.
        y, score = [], []
        for x0, x1, u, v in product((0, 1), repeat=4):
            cells = list(product((x0, x1), (u, v)))
            y.append([x*b for x, b in cells])
            score.append([x*(b-.5) for x, b in cells])
        variance = {}
        for method in ("cross", "diagonal"):
            late = weights(y, method=method)[:, :, 1]
            g = (late*late.new_tensor(score)).sum(-1)/4
            self.assertEqual(g.mean().item(), .125)
            variance[method] = g.var(unbiased=False).item()
        self.assertEqual(variance["cross"]-variance["diagonal"], 1/256)


if __name__ == "__main__":
    unittest.main()
