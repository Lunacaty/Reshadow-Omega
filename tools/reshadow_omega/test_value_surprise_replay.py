import unittest

import torch

from train_omega import terminal_head_losses, value_surprise_replay_weights


class ValueSurpriseReplayTest(unittest.TestCase):
    def test_priority_uses_terminal_errors_and_cannot_backpropagate(self):
        logits = torch.tensor([[8.0, 0.0, 0.0], [8.0, 0.0, 0.0], [0.0, 0.0, 8.0]], requires_grad=True)
        outcomes = torch.tensor([0, 2, 0])
        terminal = torch.tensor([True, True, False])
        weights = value_surprise_replay_weights(logits, outcomes, terminal, 0.5)
        self.assertLess(weights[0].item(), 1)
        self.assertGreater(weights[1].item(), 1)
        self.assertEqual(weights[2].item(), 1)
        self.assertFalse(weights.requires_grad)

        pred_aux = torch.zeros(3, 4)
        target_aux = torch.ones(3, 4)
        reference = terminal_head_losses(logits, outcomes, pred_aux, target_aux, terminal)
        prioritized = terminal_head_losses(logits, outcomes, pred_aux, target_aux, terminal, weights)
        self.assertTrue(torch.equal(reference[1], prioritized[1]))
        self.assertGreater(prioritized[0].item(), reference[0].item())
        prioritized[0].backward()
        self.assertTrue(torch.equal(logits.grad[2], torch.zeros(3)))

    def test_uniform_mix_and_no_terminal_rows_are_safe(self):
        logits = torch.zeros(3, 3)
        outcomes = torch.tensor([0, 1, 2])
        terminal = torch.tensor([True, False, True])
        self.assertTrue(torch.equal(
            value_surprise_replay_weights(logits, outcomes, terminal, 0), torch.ones(3)))
        self.assertTrue(torch.equal(
            value_surprise_replay_weights(logits, outcomes, torch.zeros_like(terminal), 1), torch.ones(3)))
