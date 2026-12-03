import unittest

from run_fixed_data_ablation import arm_parameters


class FixedAblationContracts(unittest.TestCase):
    def test_each_comparison_changes_only_its_registered_treatment(self):
        replay = arm_parameters("replay")
        self.assertEqual([arm[1] for arm in replay], [0., .25])
        self.assertEqual(len({arm[2] for arm in replay}), 1)
        anchor = arm_parameters("anchor")
        self.assertEqual([arm[2] for arm in anchor], [0., .03])
        self.assertEqual(len({arm[1] for arm in anchor}), 1)
        with self.assertRaises(ValueError):
            arm_parameters("undeclared")


if __name__ == "__main__":
    unittest.main()
