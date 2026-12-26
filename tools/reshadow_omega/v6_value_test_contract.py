"""Read-only R2 sampler gate regression using local verified game records.
Mutations never leave memory and are never passed to a model.
"""
import copy, io, json, unittest
from unittest.mock import patch
from pathlib import Path
import v6_value_contract as v
FILE=Path(__file__).parent/"v6_value_capture/value_terminal_0967_0974.jsonl"
SHA="8c0657b4d3b581be01d732b1e83ab33674c511cdd3f3b33f1524e044dbb20b02"
class Gate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        v.pin(FILE,SHA);cls.lines=[v.parse(i) for i in FILE.read_text("utf-8-sig").splitlines()]
        cls.fp=cls.lines[0]["behaviorRnetSha256"]
    def check(self,lines):
        with patch.object(Path,"open",return_value=io.StringIO("\n".join(json.dumps(i) for i in lines))):
            return v.capture("memory-only",v.TRAIN,self.fp)
    def test_every_loss_included(self):
        rows,proofs=self.check(self.lines)
        self.assertEqual([r["episodeSeed"] for r in rows],v.TRAIN)
        self.assertEqual([r["label"] for r in rows].count(0),5)
        self.assertEqual(len(proofs),8)
    def test_leak_replay_seed_split_and_observation_fail_closed(self):
        for f,value in [("split","value-holdout"),("episodeSeed",2026121201),("source","teacher"),("winner",99),("replayTraceSha256","a"*64),("terminal",False),("behaviorRnetSha256","a"*64),("rootLegalHash","x")]:
            with self.subTest(f=f):
                ls=copy.deepcopy(self.lines);ls[0][f]=value
                with self.assertRaises(ValueError):self.check(ls)
        ls=copy.deepcopy(self.lines);ls[0]["obs"]["opp_bag"][0]=1
        with self.assertRaises(ValueError):self.check(ls)
    def test_no_partial_duplicate_or_sample_weighting(self):
        for ls in (self.lines[:-1],self.lines+[self.lines[-1]],self.lines[1:]+[self.lines[1]]):
            with self.assertRaises(ValueError):self.check(ls)
if __name__=="__main__":unittest.main()
