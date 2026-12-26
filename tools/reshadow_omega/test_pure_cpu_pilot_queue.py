"""State transitions use synthetic byte fixtures, never an engine or optimizer."""
import collections
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import struct
import tempfile
import unittest

import pure_cpu_pilot_queue as q


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve();self.dir=self.base/"q"
        vocab=self.base/"vocab";q.exclusive(vocab,{"baseCardIds":[1,2]})
        pt=self.base/"root.pt";rn=self.base/"root.rnet"
        pt.write_bytes(b"rootpt");rn.write_bytes(b"rootrn")
        self.root=dict(pt=str(pt),rnet=str(rn),ptSha=q.sha(pt),rnetSha=q.sha(rn),parentReceipt="a"*64,
            bank=str(self.base/"bank"),vocab=str(vocab),roster=str(self.base/"roster"),
            bankSha="b"*64,vocabSha=q.sha(vocab),rosterSha="c"*64,deckPair="frozen-roster-pair",
            previousTrajectories=["d"*64],priorCfg=dict(epochs=1,strictValidation=True),
            dll="fixture-engine",learner="fixture-learner")

    def call(self,action="status",pin=None):
        return q.queue(self.dir,self.root,action,pin)

    def fixture(self,reservation,contaminate=False):
        st=self.dir/reservation["stage"];spec=reservation["spec"];is_collect=spec["kind"]=="collect"
        if is_collect:
            seed=spec["seed"];fp=spec["behaviorRnetSha"];winners={((seed<<32)|i):i%2 for i in range(4)}
            f=st/"fresh.otraj"
            with f.open("xb") as out:
                out.write(b"OTRAJ009"+struct.pack("<4i",2,56,28,8)+fp.encode()+struct.pack("<fq",1.0,0))
                for i,(eid,win) in enumerate(winners.items()):
                    for seat in (0,1):
                        row=bytearray(22469+6);wdl=2 if seat==win else 0
                        struct.pack_into("<qBhBBBB",row,0,eid,seat,1,(i+seat)%3,1,1,wdl)
                        struct.pack_into("<f",row,28,wdl/2);out.write(row)
            be="NativeSIMD(v5,d=32,L=1)"
            m=dict(protocol="omega-onpolicy-match-evidence-v1",learner=fp,backendIdentity=fp,backend=be,
                opponents=[fp if not contaminate else "0"*64],opponentBackends=[be],inference=None,
                trajectorySha256=q.sha(f),matchupSchedule=None,restoredPrefixes=0,matches=[
                dict(episode=eid,lineage=seed<<32,learnerSeat=i%2,firstSeat=i//2,opponentSlot=0,deckPair="frozen-roster-pair",
                    resumed=False,excluded=False,resumeSeed=None,captureSeed=None,winner=winner)
                for i,(eid,winner) in enumerate(winners.items())])
            q.exclusive(st/"fresh.otraj.matches.json",m);(st/"collect.log").write_text("fixture")
        else:
            cfg=dict(spec["config"])
            if contaminate:cfg["trainerStateIn"]="unregistered.pt"
            q.exclusive(st/"ppo-config.json",cfg);(st/"learner.log").write_text("fixture")
            pf=dict(schema="omega-bounded-worker-preflight/v1",configSha=q.sha(st/"ppo-config.json"),
                intentSha=q.sha(st/"intent.json"),inputPt=spec["policyPtSha"],inputRnet=spec["behaviorRnetSha"],
                inputTrajectory=spec["trajectory"]["sha256"],hardware="cpu",threads=1,maxOptimizerBatches=1,
                strictStateLoad=True,extraInputs=[])
            q.exclusive(st/"preflight.json",pf)
            learner=st/"learner";learner.mkdir()
            for name in ("policy_v2_raw.pt","policy_v2_raw.rnet","smoke-trainer.pt"):
                (learner/name).write_bytes((st.name+name).encode())
            q.exclusive(learner/"ppo-report.json",dict(schema="omega-ppo-v2-report",
                rawPt=str(learner/"policy_v2_raw.pt"),rawRnet=str(learner/"policy_v2_raw.rnet"),
                numSteps=8,onlineSteps=8,fingerprints=[spec["behaviorRnetSha"]],
                history=[dict(optimizer_batches=1,skipped_updates=0)],atomicRollback=dict(triggered=False),
                preRatioCheck=dict(maxAbsRatioErr=0)))
        files={p.relative_to(st).as_posix():q.sha(p) for p in st.rglob("*") if p.is_file() and p.name!="intent.json"}
        receipt=st/"worker-receipt.json"
        q.exclusive(receipt,dict(schema="omega-pilot-worker-result/v1",intentSha256=q.sha(st/"intent.json"),
            startedUtc="2026-12-09T12:00:00+00:00",finishedUtc="2026-12-09T12:00:01+00:00",elapsedSeconds=1,files=files))
        return q.sha(receipt)

    def test_two_generations_restart_without_replay_and_detect_tamper(self):
        self.assertEqual(self.call()["status"],"dry-run-unregistered");self.assertFalse(self.dir.exists())
        self.call("init");receipts=[]
        for expected in ("g03-collect","g03-learn","g04-collect","g04-learn"):
            a=self.call("claim");self.assertEqual(a["stage"],expected)
            self.assertEqual(self.call()["status"],"reserved-no-reissue")  # restarted process
            with self.assertRaises(ValueError):self.call("claim")
            if expected=="g04-collect":self.assertIn("g03-learn",a["spec"]["behaviorRnet"])
            h=self.fixture(a);receipts.append(h)
            self.assertTrue(self.call()["receiptAvailable"])
            self.assertEqual(self.call("accept",h)["status"],"receipt-committed")
        result=self.call();self.assertEqual(result["status"],"queue-complete-no-replay")
        self.assertEqual(len(set(receipts)),4)
        with self.assertRaises(ValueError):self.call("claim")
        # Every status rechecks prior accepted artifacts, not just directory names.
        (self.dir/"g03-collect"/"fresh.otraj").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError,"hash mismatch"):self.call()

    def test_partial_or_torn_is_not_reissued(self):
        self.call("init");a=self.call("claim");st=self.dir/a["stage"]
        (st/"fresh.otraj").write_bytes(b"incomplete")
        with self.assertRaises((ValueError,FileNotFoundError)):self.call("accept","a"*64)
        self.assertEqual(self.call()["status"],"reserved-no-reissue")
        (st/"intent.json").write_text("{")
        with self.assertRaises(ValueError):self.call("claim")

    def test_untrusted_new_opponent_and_extra_learner_input_refused(self):
        self.call("init");a=self.call("claim");h=self.fixture(a,True)
        with self.assertRaises(ValueError):self.call("accept",h)
        with self.assertRaises(ValueError):self.call("accept","0"*64)
        self.assertFalse((self.dir/"g03-collect"/"accepted.json").exists())
        self.dir=self.base/"another";self.call("init")
        a=self.call("claim");self.call("accept",self.fixture(a))
        b=self.call("claim");h=self.fixture(b,True)
        with self.assertRaisesRegex(ValueError,"allowlist"):self.call("accept",h)

    def test_simultaneous_claim_is_at_most_once(self):
        self.call("init")
        def attempt(_):
            try:return self.call("claim")["status"]
            except (OSError,ValueError):return "denied"
        with ThreadPoolExecutor(max_workers=4) as pool:r=list(pool.map(attempt,range(4)))
        self.assertEqual(r.count("reserved-once"),1)

    def test_wrong_seed_or_out_of_order_stage(self):
        with self.assertRaises(ValueError):q.registration(self.root,[(3,1,2),(4,1,3)])
        with self.assertRaises(ValueError):q.registration(self.root,[(3,9216402,2),(4,4,3)])
        self.call("init");(self.dir/"g04-learn").mkdir()
        with self.assertRaisesRegex(ValueError,"out-of-order"):self.call()


if __name__=="__main__":unittest.main()