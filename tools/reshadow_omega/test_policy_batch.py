import unittest

import torch

from omega_core import fixed_batch_forward


class FixedPolicyBatchContracts(unittest.TestCase):
    def test_padding_chunking_and_reused_graph_outputs_preserve_rows(self):
        values = torch.arange(19, dtype=torch.float32).reshape(-1, 1)
        graph_storage = torch.zeros(8, 1)
        shapes = []

        def replay(inputs):
            shapes.append(inputs[0].shape)
            graph_storage.copy_(inputs[0] * 3 + inputs[1])
            return graph_storage

        result = fixed_batch_forward((values, values + 1), 8, replay)
        self.assertTrue(torch.equal(result, values * 4 + 1))
        self.assertEqual(shapes, [torch.Size([8, 1])] * 3)
        self.assertTrue(torch.equal(values, torch.arange(19).reshape(-1, 1)))

    def test_scalar_batch_and_permutation_share_one_physical_shape(self):
        values = torch.arange(7, dtype=torch.float32).reshape(-1, 1)
        function = lambda inputs: inputs[0].square()
        scalar = torch.cat([fixed_batch_forward((row.reshape(1, 1),), 8, function) for row in values])
        batch = fixed_batch_forward((values,), 8, function)
        reversed_batch = fixed_batch_forward((values.flip(0),), 8, function).flip(0)
        self.assertTrue(torch.equal(scalar, batch) and torch.equal(batch, reversed_batch))
        with self.assertRaisesRegex(ValueError, "dimensions differ"):
            fixed_batch_forward((values, values[:-1]), 8, function)


if __name__ == "__main__":
    unittest.main()
