import contextlib
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from audit_selfplay_sources import SOURCE_KEYS, audit, main, run


def fixture():
    counts = dict.fromkeys(SOURCE_KEYS, 0)
    counts["search"] = 10
    return dict(labelSources=counts, replayBcFraction=0.0, replayBcTrainRows=0,
                replayedBcRows=0, counterfactualTrainRows=0)


class AuditTests(unittest.TestCase):
    def test_search_rows_alone_are_not_imitation_evidence(self):
        self.assertEqual(audit(fixture())["rowEvidence"], "no-explicit-expert-or-bc-observed")

    def test_expert_signal_and_replayed_rows(self):
        for key in ("teacher", "dagger", "tacticalDrill", "replayedBcRows"):
            with self.subTest(key=key):
                d = fixture()
                (d if key == "replayedBcRows" else d["labelSources"])[key] = 1
                self.assertEqual(audit(d)["rowEvidence"], "expert-or-bc-observed")

    def test_available_rows_not_same_as_consumed_rows(self):
        d = fixture()
        d["replayBcTrainRows"] = 12
        self.assertEqual(audit(d)["rowEvidence"], "incomplete")

    def test_unattributed_or_counterfactual(self):
        d = fixture()
        d["labelSources"]["unspecified"] = 1
        d["counterfactualTrainRows"] = 4
        self.assertEqual(len(audit(d)["findings"]), 2)

    def test_schema_and_negative_counts_fail(self):
        for k in ("teacher", "search"):
            d = fixture()
            del d["labelSources"][k]
            with self.assertRaises(ValueError):
                audit(d)
        for value in (-1, True, 1.5):
            d = fixture()
            d["labelSources"]["search"] = value
            with self.assertRaises(ValueError):
                audit(d)

    def test_real_cli_entry_refuses_to_certify_pure_from_clean_metrics(self):
        import json
        with patch.object(Path, "is_file", return_value=True), \
             patch.object(Path, "read_text", return_value=json.dumps(fixture())), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["metrics.json", "--require-pure"]), 1)
            self.assertEqual(main(["metrics.json"]), 0)
            self.assertEqual(run("metrics.json")["strictSelfPlay"], "not-certified")

    def test_bad_input_never_passes(self):
        with patch.object(Path, "is_file", return_value=True), \
             patch.object(Path, "read_text", return_value="{}"), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["bad.json"]), 2)


if __name__ == "__main__":
    unittest.main()