"""Held-out cards must not act as differentiable negative belief candidates."""
import unittest

import torch
import torch.nn.functional as F

from omega_core import ACT_FEAT_DIM, FEAT_DIM, ReshadowOmegaModel


def fixture():
    torch.manual_seed(219)
    bank = dict(tokenVocab={"PAD": 0, "X": 1}, cards=[dict(clanIdx=0, kindIdx=1,
        baseCost=1, baseAtk=1, baseLife=1, isToken=False,
        tokens=[dict(typeId=1, depth=0, value=i)]) for i in range(3)])
    model = ReshadowOmegaModel(bank, d_model=16, n_heads=4, n_layers=1)
    ast, full = [torch.randn(3, 16, requires_grad=True) for _ in range(2)]
    features = torch.zeros(1, 4, FEAT_DIM)
    features[0, 3, 0] = 5  # An actual hidden opponent hand slot.
    args = (torch.tensor([[0, -1, -1, -1]]), torch.zeros(1, 4, dtype=torch.bool), features,
        torch.tensor([[10., 0., 0.]]), torch.zeros(1, 3), torch.zeros(1, dtype=torch.long),
        torch.zeros(1, 2, dtype=torch.long), torch.tensor([[0, 3]]), torch.zeros(1, 2, dtype=torch.long),
        torch.zeros(1, 2, ACT_FEAT_DIM), torch.ones(1, 2, dtype=torch.bool))
    return model, ast, full, args


class HeldoutGradientContracts(unittest.TestCase):
    def test_absent_card_has_zero_semantic_and_belief_gradient_only_when_isolated(self):
        for heldout, isolated in ((None, False), (torch.tensor([False, True, False]), True)):
            model, ast, full, args = fixture()
            output = model(*args, training_mode=True, apply_id_dropout=False, zero_shot_mask=heldout, precomputed_tables=(ast, full))
            bel_cands = model.belief_candidates(args[5], args[4], zero_shot_mask=heldout)
            loss = (F.cross_entropy(output[0], torch.tensor([0])) + F.cross_entropy(output[1], torch.tensor([2]))
                    + F.cross_entropy(output[5][:, 3], torch.tensor([0]))
                    + model.belief_deck_loss(output[3], torch.zeros_like(args[4]), args[4], bel_cands))
            loss.backward()
            for gradient in (ast.grad[1], full.grad[1], model.bel_deck.weight.grad[1]):
                if isolated:
                    self.assertEqual(gradient.abs().sum().item(), 0)
                else:
                    self.assertGreater(gradient.abs().sum().item(), 0)
            self.assertGreater(ast.grad[0].abs().sum().item(), 0)
            if isolated:
                self.assertEqual(output[4][0, 1].item(), 0)

    def test_heldout_semantics_cannot_change_training_or_validation_predictions(self):
        model, ast, full, args = fixture()
        heldout = torch.tensor([False, True, False])
        altered_ast, altered_full = ast.detach().clone(), full.detach().clone()
        altered_ast[1].fill_(100)
        altered_full[1].fill_(-100)
        for training in (False, True):
            torch.manual_seed(777)
            original = model(*args, training_mode=training, zero_shot_mask=heldout, precomputed_tables=(ast, full))
            torch.manual_seed(777)
            altered = model(*args, training_mode=training, zero_shot_mask=heldout,
                            precomputed_tables=(altered_ast, altered_full))
            for index in (0, 1, 2, 4, 5):
                self.assertTrue(torch.equal(original[index], altered[index]))


if __name__ == "__main__":
    unittest.main()
