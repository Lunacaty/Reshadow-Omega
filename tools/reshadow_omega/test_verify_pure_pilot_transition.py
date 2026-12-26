import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import verify_pure_pilot_transition as gate


class TransitionTests(unittest.TestCase):
    def test_missing_independent_pins_never_uses_sibling_digests(self):
        with contextlib.redirect_stdout(io.StringIO()) as text:
            self.assertEqual(gate.main(["--repo",".","--parent","."]),2)
        self.assertIn("invalid SHA-256",text.getvalue())

    def test_registration_pins_both_sides_and_candidate_not_genesis(self):
        p=Path("/test"); w=p/"parent"; d=p/"pure-transition-next"
        info=dict(parentCompletionSha256="a",parentReportSha256="b",parentTrajectorySha256="c",
            currentPtSha256="d",currentRnetSha256="e",ruleBankSha256="f",vocabSha256="g")
        r=gate.registration(p,w,d,info)
        self.assertEqual(r["currentRnetSha256"],r["opponentRnetSha256"])
        self.assertEqual(r["argv"][3],str(w/"learner/policy_v2_raw.rnet"))
        self.assertEqual(r["argv"][5:12],["4",str(gate.NEXT_SEED),"1.0","0","1","self","0"])

    def test_parent_replay_or_output_must_not_be_the_next_batch(self):
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td); w=repo/"parent";w.mkdir()
            d=repo/"pure-transition-a";d.mkdir()
            pin="a"*64; info={"parentTrajectorySha256":pin}
            with self.assertRaisesRegex(ValueError,"replayed"):
                gate.next_capture(repo,w,d,info,pin,pin,pin)
            with self.assertRaisesRegex(ValueError,"separate"):
                gate.next_capture(repo,w,w,info,pin,pin,"b"*64)
            with self.assertRaisesRegex(ValueError,"missing"):
                gate.next_capture(repo,w,d,info,pin,pin,"b"*64)

    def test_old_teacher_or_resumed_next_episode_refused(self):
        v=gate.checked_verifier(); fp="a"*64; seed=gate.NEXT_SEED
        m=dict(protocol="omega-onpolicy-match-evidence-v1",learner=fp,backendIdentity=fp,
           backend="NativeSIMD(v5,d=32,L=1)",opponents=[fp],opponentBackends=["NativeSIMD(v5,d=32,L=1)"],
           inference=None,matchupSchedule=None,restoredPrefixes=0,matches=[
           dict(episode=(seed<<32)|i,lineage=seed<<32,learnerSeat=i%2,firstSeat=i//2,opponentSlot=0,
                resumed=False,excluded=False,resumeSeed=None,captureSeed=None,winner=0) for i in range(4)])
        self.assertEqual(len(v.matches_check(m,fp,seed)),4)
        for val in [["b"*64],["teacher"]]:
            with self.assertRaises(ValueError):v.matches_check(dict(m,opponents=val),fp,seed)
        with self.assertRaises(ValueError):v.matches_check(dict(m,restoredPrefixes=1),fp,seed)
        with self.assertRaises(ValueError):v.matches_check(m,fp,9216402)


if __name__=="__main__":
    unittest.main()