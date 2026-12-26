"""Gen4 only: acceptance binds real source/parent; process execution is synthetic."""
import contextlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import pure_cpu_pilot_queue as q
import pure_gen4_queue_worker as worker
import pure_gen4_worker_preflight as pf
import test_pure_gen3_queue_worker as previous_tests


class Gen4Tests(unittest.TestCase):
    def setUp(self):
        self.helper=previous_tests.WorkerTests(methodName="test_real_dry_run_does_not_reserve")
        self.helper.setUp();self.addCleanup(self.helper.doCleanups)
        self.fx=self.helper.fx;self.root=self.helper.root;self.w=self.helper.w
        for kind in ("collect","learn"):
            a=self.fx.call("claim");h=self.fx.fixture(a);self.fx.call("accept",h)
        self.parent=h;self.reg=q.sha(self.w/"registration.json")

    def fixture_parent(self,w,root,pin):
        stage=w/"g03-learn";r=q.read(stage/"worker-receipt.json")
        q.pin(stage/"worker-receipt.json",pin)
        q.need(q.read(stage/"accepted.json")["receiptPin"]==pin,"unaccepted fixture")
        for n in ("policy_v2_raw.pt","policy_v2_raw.rnet"):
            q.pin(stage/"learner"/n,r["files"]["learner/"+n])

    def simulated(self,kind="collect",capture=None,parent=None,pre=None):
        def check(repo,w,st,kind,reg,ip,cp,remaining):
            r=self.helper.fake_pre(repo,w,st,kind,reg,ip,cp,remaining)
            if kind=="collect":r["seed"]=9216412
            return r
        with patch.object(worker,"PARENT_RECEIPT",self.parent), \
             patch.object(worker,"pin_parent",side_effect=self.fixture_parent):
            return worker.run_one(self.helper.fx.base,self.w,self.root,kind,Path("dotnet"),self.reg,capture,
                parent or self.parent,pre=pre or check,compute=self.helper.fake_compute,
                probe=lambda *args:self.helper.events.append("probe"))

    def test_simulated_final_generation_consumes_gen3_then_exhausts_queue(self):
        c=self.simulated();self.assertEqual(c["stage"],"g04-collect")
        spec=q.read(self.w/"g04-collect/intent.json")["spec"]
        self.assertIn("g03-learn",spec["behaviorRnet"])
        self.assertEqual(spec["seed"],9216412)
        with self.assertRaises(ValueError):self.simulated("learn",c["receiptSha256"])
        self.fx.call("accept",c["receiptSha256"])
        with self.assertRaises(ValueError):self.simulated("learn","f"*64)
        r=self.simulated("learn",c["receiptSha256"]);self.fx.call("accept",r["receiptSha256"])
        self.assertEqual(self.fx.call()["status"],"queue-complete-no-replay")
        self.assertEqual(self.helper.events,["check-collect","simulate-collect","check-learn","simulate-learn","probe"])
        with self.assertRaises(ValueError):self.simulated()

    def test_wrong_gen3_pin_or_preflight_failure_blocks_execution(self):
        with self.assertRaises(ValueError):self.simulated(parent="f"*64)
        self.assertFalse((self.w/"g04-collect").exists())
        def reject(*args):raise ValueError("stale/contaminated input")
        with self.assertRaisesRegex(ValueError,"contaminated"):self.simulated(pre=reject)
        self.assertFalse(self.helper.events)
        self.assertTrue((self.w/"g04-collect/failure.json").is_file())
        with self.assertRaises(ValueError):self.simulated()

    def test_real_parent_and_exact_config_readonly(self):
        repo=Path(worker.__file__).resolve().parents[2]; w=repo/"game/.omega-work/pure-queue-dot-gen34"
        root=q.checked_root(repo); parent=pf.current_parent(w,root,worker.PARENT_RECEIPT)
        self.assertEqual((parent["ptSha"],parent["rnetSha"]),(pf.PARENT_PT,pf.PARENT_RNET))
        with self.assertRaises(ValueError):pf.current_parent(w,root,"0"*64)
        c=dict(path=str(w/"g04-collect/fresh.otraj"),sha256="b"*64,rows=8)
        st,sp=q.envelope(w,root,4,"learn",parent,c);cfg=sp["config"];pf.check_config(cfg,repo,w,st,parent,c,sp)
        for k,val in [("seed",9216411),("initCheckpoint",root["pt"]),("trajectories",["old.otraj"]),
                      ("trainerStateIn","old.pt"),("privCriticCoef",1),("epochs",2),("batchSize",128)]:
            bad=dict(cfg,**{k:val})
            with self.subTest(k=k),self.assertRaises(ValueError):
                pf.check_config(bad,repo,w,st,parent,c,dict(sp,config=bad))

    def test_real_default_is_readonly(self):
        with patch.object(worker,"run_one",side_effect=AssertionError("must not execute")), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(worker.main(["--name","pure-queue-dot-gen34"]),0)
        r=json.loads(out.getvalue())
        self.assertEqual((r["writes"],r["childProcesses"],r["trainingStarted"]),(0,0,False))
        self.assertEqual(r["requiredGen3Parent"],worker.PARENT_RECEIPT)


if __name__=="__main__":unittest.main()