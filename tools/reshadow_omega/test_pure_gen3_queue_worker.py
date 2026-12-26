"""Synthetic positive/negative worker tests; no real collection or training."""
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import pure_cpu_pilot_queue as q
import pure_gen3_queue_worker as worker
import pure_gen3_worker_preflight as pf
import test_pure_cpu_pilot_queue as fixtures


class WorkerTests(unittest.TestCase):
    def setUp(self):
        # Reuse the immutable OTRAJ fixture writer, not any real weights or replay.
        self.fx=fixtures.QueueTests(methodName="test_partial_or_torn_is_not_reissued")
        self.fx.setUp();self.addCleanup(self.fx.doCleanups)
        self.root=self.fx.root;self.w=self.fx.dir;self.fx.call("init")
        self.reg=q.sha(self.w/"registration.json");self.events=[]

    def fake_pre(self,repo,w,st,kind,reg,ip,cp,deadline):
        self.events.append("check-"+kind);self.assertGreater(deadline,0)
        if kind=="collect":return dict(status="collection-preflight-passed",intentSha=ip,seed=9216410,games=4)
        sp=q.read(st/"intent.json")["spec"]
        return dict(schema="omega-bounded-worker-preflight/v1",configSha=q.sha(st/"ppo-config.json"),
            intentSha=ip,inputPt=sp["policyPtSha"],inputRnet=sp["behaviorRnetSha"],inputTrajectory=sp["trajectory"]["sha256"],
            hardware="cpu",threads=1,maxOptimizerBatches=1,strictStateLoad=True,extraInputs=[])

    def fake_compute(self,repo,w,st,spec,kind,dot,deadline):
        self.events.append("simulate-"+kind); self.assertGreater(deadline,0)
        if kind=="collect":
            self.fx.fixture(dict(stage=st.name,spec=spec))
            # The reused fixture supplies a mock receipt; discard this TEST-ONLY
            # fixture copy so the real worker constructs and checks its own receipt.
            (st/"worker-receipt.json").unlink()
            return
        out=st/"learner";out.mkdir();(st/"learner.log").write_text("synthetic")
        for f in ("policy_v2_raw.pt","policy_v2_raw.rnet","smoke-trainer.pt"):(out/f).write_bytes(f.encode())
        q.exclusive(out/"ppo-report.json",dict(schema="omega-ppo-v2-report",rawPt=str(out/"policy_v2_raw.pt"),
            rawRnet=str(out/"policy_v2_raw.rnet"),numSteps=8,onlineSteps=8,fingerprints=[spec["behaviorRnetSha"]],
            history=[dict(optimizer_batches=1,skipped_updates=0)],atomicRollback=dict(triggered=False),
            preRatioCheck=dict(maxAbsRatioErr=0)))

    def go(self,kind="collect",cap=None,pre=None):
        return worker.run_one(self.fx.base,self.w,self.root,kind,Path("dotnet"),self.reg,cap,
            pre=pre or self.fake_pre,compute=self.fake_compute,probe=lambda *args:self.events.append("probe"))

    def test_real_dry_run_does_not_reserve(self):
        with patch.object(worker,"run_one",side_effect=AssertionError("must not execute")), \
             contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(worker.main(["--name","pure-queue-worker-test-dry"]),0)
        r=json.loads(buf.getvalue());self.assertEqual((r["writes"],r["childProcesses"],r["trainingStarted"]),(0,0,False))

    def test_simulated_both_steps_require_separate_pinned_acceptance(self):
        a=self.go();self.assertFalse(a["queueAdvanced"])
        with self.assertRaises(ValueError):self.go("learn",a["receiptSha256"])
        self.fx.call("accept",a["receiptSha256"])
        with self.assertRaises(ValueError):self.go("learn","f"*64)
        self.assertFalse((self.w/"g03-learn").exists())
        b=self.go("learn",a["receiptSha256"]);self.fx.call("accept",b["receiptSha256"])
        self.assertEqual(self.fx.call()["stage"],"g04-collect")
        with self.assertRaises(ValueError):self.go()
        self.assertEqual(self.events,["check-collect","simulate-collect","check-learn","simulate-learn","probe"])

    def test_failed_preflight_never_calls_engine_and_never_reissues(self):
        def failed(*args):raise ValueError("bad input fingerprint")
        with self.assertRaisesRegex(ValueError,"fingerprint"):self.go(pre=failed)
        self.assertEqual(self.events,[])
        self.assertTrue((self.w/"g03-collect/failure.json").is_file())
        with self.assertRaises(ValueError):self.go()
        self.assertFalse((self.w/"g03-collect/worker-receipt.json").exists())

    def test_bad_registration_without_reserving_or_existing_claim(self):
        self.reg="0"*64
        with self.assertRaises(ValueError):self.go()
        self.assertFalse((self.w/"g03-collect").exists())
        self.reg=q.sha(self.w/"registration.json")
        self.fx.call("claim")
        with self.assertRaises(ValueError):self.go()
        self.assertFalse(self.events)

    def test_independent_config_rejects_extra_criteria_and_wrong_seeds(self):
        repo=Path(worker.__file__).resolve().parents[2];root=q.checked_root(repo)
        w=repo/"game/.omega-work/pure-queue-read-only-fixture"
        c=dict(path=str(w/"g03-collect/fresh.otraj"),sha256="f"*64,rows=8)
        st,spec=q.envelope(w,root,3,"learn",root,c); cfg=spec["config"]
        pf.check_config(cfg,repo,w,st,root,c,spec)
        for k,value in [("privCriticCoef",1),("auxCoef",1),("trainerStateIn","foreign.pt"),
            ("batchSize",128),("useCuda",True),("ratioTol",0.1),("seed",9216405),
            ("initCheckpoint","previous.pt"),("trajectories",["old.otraj","fresh.otraj"])]:
            bad=dict(cfg,**{k:value})
            with self.subTest(k=k), self.assertRaises(ValueError):
                pf.check_config(bad,repo,w,st,root,c,dict(spec,config=bad))


if __name__=="__main__":unittest.main()