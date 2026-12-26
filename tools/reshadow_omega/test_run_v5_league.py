import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_v5_league as league


class LeagueResumeTest(unittest.TestCase):
    def test_pruned_checkpoint_and_interrupted_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            paths = {}
            for name in ("bank.json", "decksearch", "peak1.rnet", "genesis.pt", "genesis.rnet"):
                paths[name] = work / name
                paths[name].write_text('{"cards": []}', encoding="utf-8")
            for gen in (1, 2, 3):
                for suffix in (".pt", ".rnet", "_metrics.json"):
                    (work / f"gen{gen:03d}{suffix}").write_text('{"finalMetrics": {}}', encoding="utf-8")
                if gen > 1:
                    (work / f"gen{gen:03d}.otraj").touch()
            log = work / "league_progress.jsonl"
            log.write_text('{"gen": 1}\n{"gen": 2}\n{"gen":', encoding="utf-8")
            (work / "eval_gen003_bare.json").write_text('{"avgWinRate": 0.6}', encoding="utf-8")
            args = SimpleNamespace(
                decksearch_bin=paths["decksearch"], ast_bank=paths["bank.json"], mode="league",
                d_model=192, n_heads=6, n_layers=4, pol_heads=4, workers=2, gens=4,
                games_per_gen=8, sims=4, epochs=2, window_gens=2, batch_size=4, lr=0.0003,
                focus_decks="", focus_weight_pct=45, eval_every=3, learn_choice_policy=False, value_surprise_mix=0.0,
                eval_games_per_deck=4, benchmark_rnet=paths["peak1.rnet"], seed=123,
            )
            labels = []
            training_state = work / "gen004.pt.training-state.pt"
            training_state.touch()

            def run_fake(command, *, label, **kwargs):
                labels.append(label)
                if "--omega-deck-bench" in command:
                    Path(command[-1]).write_text('{"avgWinRate": 0.4}', encoding="utf-8")
                elif "--omega-collect-gumbel" in command:
                    self.assertEqual(Path(command[2]), work / "gen003.pt")
                    Path(command[6]).touch()
                elif "--out-ckpt" in command:
                    self.assertIn(str(training_state), command)
                    self.assertEqual(command[command.index("--traj-files") + 1:command.index("--init-ckpt")],
                                     [str(work / "gen003.otraj"), str(work / "gen004.otraj")])
                    for option in ("--out-ckpt", "--out-rnet", "--out-metrics"):
                        Path(command[command.index(option) + 1]).write_text('{"finalMetrics": {}}', encoding="utf-8")
                return 1.0

            with patch.object(league, "run_cmd", side_effect=run_fake), \
                    patch.object(league, "audit_otraj010", return_value=(10, 4, {})):
                league.run(args, work)
                self.assertEqual(labels, ["probe-genesis", "gen003-eval-sims8", "gen003-bench-bare",
                                          "gen003-bench-sims8", "gen004-collect", "gen004-train"])
                labels.clear()
                league.run(args, work)
                self.assertEqual(labels, ["probe-genesis"])
            self.assertEqual(league.committed_generations(log), {1, 2, 3, 4})
            self.assertFalse((work / "gen001.otraj").exists())
            records = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()
                       if line != '{"gen":']
            self.assertEqual(records[2]["eval_bare"]["avg"], 0.6)
            self.assertEqual(records[2]["vs_bench_sims8"]["avg"], 0.4)
