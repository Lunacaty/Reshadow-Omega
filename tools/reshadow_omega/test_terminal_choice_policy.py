import unittest

import torch

from train_omega import recorded_choice_rows, terminal_choice_policy_loss


class TerminalChoicePolicyTest(unittest.TestCase):
    def test_wins_and_losses_push_only_the_sampled_legal_options(self):
        logits = torch.zeros(3, 3, requires_grad=True)
        behavior = torch.tensor([[0.5, 0.5, 0.0], [0.5, 0.5, 0.0], [0.0, 0.0, 0.0]])
        wdl = torch.zeros(3, 3, requires_grad=True)
        chosen = torch.tensor([0, 0, -1])
        # PolicyPrior + known-format flag, with either mulligan or pending-choice phase.
        phase_flags = torch.tensor([69, 70, 70])
        valid = recorded_choice_rows(phase_flags, chosen)
        loss = terminal_choice_policy_loss(logits, behavior, chosen, wdl, torch.tensor([2, 0, 2]), valid)
        loss.backward()
        self.assertLess(logits.grad[0, 0], 0)
        self.assertGreater(logits.grad[1, 0], 0)
        self.assertTrue(torch.equal(logits.grad[:, 2], torch.zeros(3)))
        self.assertTrue(torch.equal(logits.grad[2], torch.zeros(3)))
        self.assertIsNone(wdl.grad)

    def test_search_targets_and_legacy_wdl_only_rows_stay_out_of_policy_gradient(self):
        flags = torch.tensor([70, 102, 68, 70])
        chosen = torch.tensor([2, 0, 0, -1])
        self.assertEqual(recorded_choice_rows(flags, chosen).tolist(), [True, False, False, False])
