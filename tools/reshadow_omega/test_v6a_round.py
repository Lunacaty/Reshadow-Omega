import copy, unittest
from pathlib import Path
import torch
import v6a_round as r

class RoundTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        cls.ctx=r.inspect_parent()
        cls.raw=r.load_t(r.FIRST_ROOT/"a/update/v6a_head.pt")
    def test_first_cycle_qualified_and_head_has_exact_values(self):
        c=self.ctx;self.assertEqual(c["parent"],r.FIRST_COMPOSE);self.assertEqual(c["headSha"],r.FIRST_HEAD)
        self.assertTrue(all(torch.equal(v,self.raw["state_dict"][k]) for k,v in c["head"].state_dict().items()))
        self.assertEqual(c["baseSha"],"622b45e594f336126a78e5789346496e5658d38a5adebd53252133beecc3a2c0")
        self.assertRaises(ValueError,r.inspect_parent,r.FIRST_ROOT,"0"*64)
    def test_reject_incompatible_schema_shape_label_order_and_nan(self):
        for change in ("nan","dtype","shape","fields","class","key","dim"):
            with self.subTest(change=change):
                bad=copy.deepcopy(self.raw);weights=bad["state_dict"];k="cards.2.weight"
                if change=="nan":weights[k][0,0]=float("nan")
                if change=="dtype":weights[k]=weights[k].double()
                if change=="shape":weights[k]=weights[k][:2]
                if change=="fields":bad["fields"]=list(reversed(bad["fields"]))
                if change=="class":bad["cardIndexPlusOne"]=False
                if change=="key":del weights["scalars.0.bias"]
                if change=="dim":bad["dim"]=64
                self.assertRaises(ValueError,r.check_head,bad,293)
    def test_plan_blocks_stale_data_splits_and_cross_lane_updates(self):
        c=self.ctx;plan=dict(schema="reshadow-v6-round2-plan/v1",parentPtSha256=c["baseSha"],parentRnetSha256=c["actorSha"],parentCompletionSha256=c["completion"],priorAuxSha256=c["headSha"],bankSha256=r.BANK,allowedTensorChanges={"action":["act_in_norm.weight"]},seeds={"action":[2026120975,2026120976],"value":[2026120967],"turnSearchTrain":[],"turnSearchHoldout":[2026120983],"valueHoldout":[2026121111]})
        self.assertEqual(r.validate_registration(plan,c),[2026120975,2026120976])
        for slot in ("parentPtSha256","priorAuxSha256","parentRnetSha256","parentCompletionSha256","bankSha256","seedReuse","splitOverlap","scope"):
            bad=copy.deepcopy(plan)
            if slot=="seedReuse":bad["seeds"]["action"][0]=2026120905
            elif slot=="splitOverlap":bad["seeds"]["turnSearchHoldout"]=[2026120975]
            elif slot=="scope":bad["allowedTensorChanges"]["action"].append("pol_out.weight")
            else:bad[slot]="0"*64
            with self.subTest(slot=slot), self.assertRaises(ValueError):r.validate_registration(bad,c)
if __name__=="__main__":unittest.main()
