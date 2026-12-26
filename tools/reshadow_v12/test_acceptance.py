"""Synthetic records only. Run with python -B -m unittest tools.reshadow_v12.test_acceptance."""

import json
import math
import unittest

from .acceptance import summarize


def openings(n):
    return [
        dict(seed=i, seat=i % 2, first=(i // 2) % 2, B=0, E=0, L=0, J=0, C=0)
        for i in range(n)
    ]


class AcceptanceTest(unittest.TestCase):
    def test_paired_variance_draw_and_interaction(self):
        data = openings(8)
        data[0].update(B=0.5, E=1, L=1, J=0, C=1)
        data[4].update(B=0, E=0, L=0.5, J=0.5, C=0)
        result = summarize(iter(data), expected=8)
        self.assertEqual(result["totals"], dict(B=0.5, E=1, L=1.5, J=0.5, C=1))
        got = result["comparisons"]
        self.assertEqual(
            {key: v["net"] for key, v in got.items()},
            {"J-B": 0, "J-L": -1, "J-E": -0.5, "J-C": -0.5,
             "E-B": 0.5, "L-B": 1, "J-L-E+B": -1.5},
        )
        # A single cell has paired differences [-0.5,+0.5], s²=0.5.
        self.assertAlmostEqual(got["J-B"]["se"], 0.125)
        self.assertAlmostEqual(got["J-B"]["ci95"][0], -0.2449954981)
        self.assertAlmostEqual(got["J-B"]["ci95"][1], 0.2449954981)
        self.assertEqual(got["J-L"]["by_cell"]["0,0"], dict(n=2, net=-1, mean=-0.5))
        self.assertFalse(result["pass_gate"])
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)

    def test_strata_and_constant_differences(self):
        data = openings(8)
        for row in data:
            row["J"] = row["seat"]
        contrast = summarize(data, expected=8)["comparisons"]["J-B"]
        self.assertTrue(contrast["degenerate"])
        self.assertEqual(contrast["ci95"], [0.5, 0.5])
        self.assertIsNone(summarize(data[:4], expected=4)["comparisons"]["J-B"]["ci95"])
        self.assertFalse(summarize(data[:4], expected=4)["pass_gate"])

    def test_fixed_gate_all_requirements(self):
        data = openings(1024)
        for row in data[:20]:
            row["J"] = 1
        self.assertFalse(summarize(data)["pass_gate"])
        data[20]["J"] = 0.5
        self.assertTrue(summarize(data)["pass_gate"])
        for arm in ("L", "E", "C"):
            tied = [dict(row, **{arm: row["J"]}) for row in data]
            self.assertFalse(summarize(tied)["pass_gate"])
        noisy = openings(40)
        noisy[0]["J"] = 1
        result = summarize(noisy, expected=40)
        self.assertGreater(result["comparisons"]["J-B"]["mean"], 0.02)
        self.assertFalse(result["pass_gate"])

    def test_bad_run_rejected(self):
        for key, bad in (
            ("J", math.nan), ("L", 2), ("E", 0.2), ("C", True), ("B", "1"),
            ("first", 2), ("seat", 0.0), ("seed", False), ("seed", 7),
            ("seat", 1),  # Valid value, unequal stratum counts.
        ):
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                data = openings(8)
                data[0][key] = bad
                summarize(data, expected=8)
        for expected in (0, 6, 8.0, 12):
            with self.assertRaises(ValueError):
                summarize(openings(8), expected=expected)
        data = openings(8)
        del data[1]["B"]
        with self.assertRaises(ValueError):
            summarize(data, expected=8)


if __name__ == "__main__":
    unittest.main()
