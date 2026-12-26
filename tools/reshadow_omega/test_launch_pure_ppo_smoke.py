import contextlib
import io
import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import launch_pure_ppo_smoke as l
import verify_pure_ppo_smoke as v


class LauncherTests(unittest.TestCase):
    def test_pinned_real_default_does_not_launch_or_write(self):
        with patch.object(l,"launch_stage",side_effect=AssertionError("would execute")), \
             patch.object(l,"json_write",side_effect=AssertionError("would write")), \
             contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(l.main([]),0)
        r=json.loads(buf.getvalue())
        self.assertEqual(r["status"],"dry-run-passed")
        self.assertFalse(Path(r["plannedRun"]).exists())

    def test_fixed_plan_matches_independent_config_gate(self):
        repo=Path(l.__file__).resolve().parents[2]; w=l.target(repo,"pure-launch-test-only-dry")
        cfg,cmds,_=l.plan(repo,w)
        v.verify_config(cfg,w)
        self.assertEqual(cmds["collect"][5:12],["4","9216402","1.0","0","1","self","0"])
        cfg["auxCoef"]=1
        with self.assertRaises(v.Rejected):v.verify_config(cfg,w)

    def test_unsafe_names_and_existing_dirs(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve(); base=root/"game/.omega-work"; base.mkdir(parents=True)
            (base/"pure-launch-old").mkdir()
            for name in ("../../outside","pure-launch-old","x","pure-launch-a/b"):
                with self.subTest(name=name),self.assertRaises(ValueError):l.target(root,name)

    def test_preflight_blocks_launcher_on_sw_mismatch(self):
        with patch.object(l,"check_inputs",side_effect=ValueError("pin mismatch")), \
             patch.object(l,"pipeline",side_effect=AssertionError("must not start")), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(l.main(["--execute"]),2)

    def test_gate_rejection_never_reaches_learner(self):
        repo=Path(l.__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as td:
            w=Path(td)/"fresh"; cfg,cmds,roster=l.plan(repo,w); calls=[]
            def fake(command,repo,w,log,timeout):
                calls.append(log)
                if log=="genesis.log":
                    (w/"genesis").mkdir();l.json_write(w/"genesis/manifest.json",{"stateSha256":l.STATE})
                if log=="gate-before.json":raise ValueError("synthetic preflight rejection")
            with patch.object(l,"check_pin"),patch.object(l,"sha",return_value="f"*64), \
                 patch.object(l,"check_inputs"),patch.object(l,"launch_stage",side_effect=fake):
                with self.assertRaisesRegex(ValueError,"preflight rejection"):
                    l.pipeline(repo,w,Path("dotnet"),cfg,cmds,roster)
            self.assertEqual(calls,["genesis.log","collect.log","gate-before.json"])
            self.assertFalse((w/"learner").exists())


if __name__=="__main__":
    unittest.main()