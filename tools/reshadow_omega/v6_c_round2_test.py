"""Synthetic in-memory B2 receipt and equal-budget acceptance checks; actual B2 evidence never opened."""
import unittest
import v6_c_round2 as c
from v6_c_test_reanalysis import example, outcomes, mix

SEED=2026121101

def ledger(x):
    for side in ("control","candidate"):
        arm=x[side]
        for step in arm["plan"]:
            step.setdefault("choice",[]);step.setdefault("seat",x["viewer"])
        h=c.plan_hash(arm["plan"]);arm["planHash"]=h
        arm["checkpoints"]=[
            dict(netRows=16,engineEdges=15,wallMs=8,planHash=h,completedCount=1,firstFamilies=1),
            dict(netRows=arm["netRows"],engineEdges=arm["engineEdges"],wallMs=arm["wallMs"],
                 planHash=h,completedCount=2,firstFamilies=1)]
    return x

def sample(salt=1,seed=SEED):
    x=example(salt)
    viewer=(seed//2)%2
    x.update(schema="reshadow-v6b2-pair/v1",episodeSeed=seed,viewer=viewer,firstPlayer=viewer,
             worldSeed=mix(seed,70421),rolloutRngSeed=mix(seed,80880+salt),rnetSha256=c.RNET,
             planSha256=c.PLAN,actorReceiptSha256=c.RECEIPT,commonNetRows=48,requestedNetRows=48,edgeCap=256,wallCapMs=1500,hitRequested=True)
    for side in ("control","candidate"):
        x[side].update(continuationFingerprint=c.RNET,netRows=48,engineEdges=50,wallMs=16,
                       paidNetRows=48,paidEngineEdges=60,paidWallMs=20)
    return ledger(outcomes(x,1-viewer,viewer))

def groups(*rows):
    return c.group(list(rows))

class EqualBudget(unittest.TestCase):
    def test_pinned_actor_receipt(self):
        plan,receipt=c.admit_actor()
        self.assertTrue(plan);self.assertTrue(receipt)
        x=sample(1);x["actorReceiptSha256"]="0"*64
        with self.assertRaises(ValueError):groups(x,sample(2))

    def test_both_registered_continuations_and_ties(self):
        a,b=sample(1),sample(2); viewer=a["viewer"]
        rows,counts,seeds=groups(a,b)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]["margin"],1.)
        self.assertEqual(seeds,[SEED])
        self.assertEqual(groups(a,outcomes(b,viewer,viewer))[0][0]["margin"],.5)
        self.assertEqual(groups(a,outcomes(b,viewer,1-viewer))[0],[])
        self.assertEqual(groups(a)[0],[])
        with self.assertRaises(ValueError):groups(a,a)

    def test_no_hidden_or_unregistered_origin(self):
        for mutate in (lambda x:x.update(split="holdout"),lambda x:x.update(hiddenPerturbationInvariant=False),
                       lambda x:x["rootObservation"]["opp_bag"].__setitem__(0,1)):
            x=sample();mutate(x)
            with self.assertRaises(ValueError):groups(x,sample(2))
        for s in (2026120911,2026120951,2026121100):
            with self.subTest(seed=s),self.assertRaises(ValueError):groups(sample(1,s),sample(2,s))

    def test_shortfall_is_not_label(self):
        a,b=sample(1),sample(2)
        for x in (a,b):
            x.update(commonNetRows=32,hitRequested=False)
            for side in ("candidate","control"):x[side].update(netRows=32,paidNetRows=32)
            ledger(x)
        rows,counts,seeds=groups(a,b)
        self.assertEqual(rows,[]);self.assertEqual(counts.get("budget_shortfall"),1)
        self.assertEqual(seeds,[SEED])

    def test_budget_accounting_no_undercounts(self):
        for field,v in (("paidNetRows",1),("paidEngineEdges",1),("paidWallMs",1),("netRows",47)):
            x=sample();x["candidate"][field]=v
            with self.subTest(field=field),self.assertRaises(ValueError):groups(x,sample(2))
        # Arms may use different amounts of compute within the predeclared envelope.
        a,b=sample(1),sample(2)
        for x in (a,b):
            x["candidate"].update(engineEdges=55,wallMs=19,paidEngineEdges=62,paidWallMs=23);ledger(x)
        self.assertEqual(len(groups(a,b)[0]),1)

    def test_native_ledger_corroborates_selected_plan_and_cost(self):
        for mutation in (lambda cps:cps.clear(),lambda cps:cps.append(dict(cps[-1])),
                         lambda cps:cps[-1].update(planHash="a"*64),
                         lambda cps:cps[-1].update(engineEdges=35),
                         lambda cps:cps[-1].update(wallMs=10),
                         lambda cps:cps[0].update(engineEdges=999),
                         lambda cps:cps[0].update(wallMs=999)):
            x=sample();mutation(x["candidate"]["checkpoints"])
            with self.assertRaises(ValueError):groups(x,sample(2))
        x=sample();x["candidate"]["checkpoints"][-1]["completedCount"]=0
        try:r=groups(x,sample(2))[0]
        except ValueError:return
        self.assertEqual(r,[])

    def test_empty_no_common_checkpoint_is_diagnostic(self):
        a,b=sample(1),sample(2)
        for x in (a,b):
            x.update(commonNetRows=0,hitRequested=False)
            for side in ("candidate","control"):
                x[side].update(plan=[],planHash="",rootActionIndex=-1,netRows=0,engineEdges=0,
                               wallMs=0,checkpoints=[],terminal=False,replayVerified=False,
                               winner=None,outcome=None,scoreSource="not-observed")
        self.assertEqual(groups(a,b)[0],[])

    def test_plan_hash_and_families_consistency(self):
        for field,value in (("firstFamilies",0),("firstFamilies",3),("completedCount",0)):
            x=sample();x["candidate"]["checkpoints"][-1][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):groups(x,sample(2))
        x=sample();x["candidate"]["planHash"]="f"*64
        with self.assertRaises(ValueError):groups(x,sample(2))

    def test_same_root_plan_and_snapshot(self):
        x=sample(2);x["candidate"]["plan"].append(dict(x["candidate"]["plan"][0]))
        with self.assertRaises(ValueError):groups(sample(),x)
        x=sample(2);x["rootVisibleHash"]="c"*64
        for side in ("candidate","control"):x[side]["plan"][0]["visible"]=x["rootVisibleHash"]
        with self.assertRaises(ValueError):groups(sample(),x)
        x=sample(2);x["candidate"].update(engineEdges=59)
        with self.assertRaises(ValueError):groups(sample(),x)
if __name__=="__main__":unittest.main()