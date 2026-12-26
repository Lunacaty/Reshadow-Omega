"""R3 admission tests: freshly constructed in-memory examples. Not training data."""
import unittest
import v6_c_round3 as c
from v6_c_round2_test import sample as r2_sample, ledger
from v6_c_test_reanalysis import outcomes

SEED=2026122101
REG=c.REG3

def fresh(salt=1,seed=SEED):
    x=r2_sample(salt,seed)
    x.update(schema="reshadow-v6b3b-pair/v1",registrySha256=REG,algorithmSha256=c.ALG,frozenSourceSha256=c.FROZEN,planSha256=c.PLAN)
    for side,label in (("control","v6b3b-sequential-limited-discrepancy"),("candidate","v6b3b-sequential-diverse-families")):
        a=x[side];a.update(label=label,completedSteps=len(a["plan"]),continuationDecisions=7,error="")
        a["replayId"]=c.replay_id(seed,x["rolloutRngSeed"],label,a["plan"],a["repeatedReplayTraceHash"])
    return x

def group(*x):return c.group(list(x),REG)

class Round3(unittest.TestCase):
    def test_exact_new_seed_domain(self):
        self.assertEqual(set(c.TRAIN),set(range(2026122101,2026122125)))
        for seed in (*range(2026121101,2026121115),*range(2026122151,2026122165),2026122125,2026121999,17):
            with self.subTest(seed=seed),self.assertRaises(ValueError):
                group(fresh(1,seed),fresh(2,seed))
        self.assertEqual(len(group(fresh(1,2026122124),fresh(2,2026122124))[0]),1)
    def test_truthful_positive_and_quarter_weight(self):
        a,b=fresh(1),fresh(2);v=a["viewer"]
        self.assertEqual(group(a,b)[0][0]["margin"],1.)
        self.assertEqual(group(a,b)[3],1)
        self.assertEqual(group(outcomes(a,1-v,-2),outcomes(b,v,v))[0][0]["margin"],.25)
    def test_not_admitting_singleton_unconfirmed_direction_or_missing_terminal(self):
        a,b=fresh(1),fresh(2);v=a["viewer"]
        self.assertEqual(group(a)[0],[])
        self.assertEqual(group(a,outcomes(b,v,1-v))[0],[])
        self.assertEqual(group(outcomes(a,v,v),outcomes(b,v,v))[0],[])
        self.assertEqual(group(a,b)[3],1)
        a["candidate"].update(terminal=False,replayVerified=False,outcome=None,winner=None)
        self.assertEqual(group(a,fresh(2))[0],[])
    def test_bind_source_registry_actor_and_algo(self):
        for field in ("registrySha256","algorithmSha256","frozenSourceSha256","actorReceiptSha256","rnetSha256"):
            x=fresh();x[field]="0"*64
            with self.subTest(field=field),self.assertRaises(ValueError):group(x,fresh(2))
        x=fresh();x["candidate"]["continuationFingerprint"]="0"*64
        with self.assertRaises(ValueError):group(x,fresh(2))
    def test_exact_cap_and_paid_ledger(self):
        a,b=fresh(),fresh(2)
        for x in (a,b):
            x.update(commonNetRows=32,hitRequested=False)
            for side in ("candidate","control"):x[side].update(netRows=32,paidNetRows=32)
            ledger(x)
        self.assertEqual(group(a,b)[0],[])
        for mutation in (lambda x:x["candidate"]["checkpoints"][-1].update(planHash="a"*64),
                         lambda x:x["candidate"].update(paidEngineEdges=1),
                         lambda x:x.update(edgeCap=1024)):
            x=fresh();mutation(x)
            with self.assertRaises(ValueError):group(x,fresh(2))
    def test_replay_observer_and_root(self):
        for edit in (lambda x:x.update(hiddenPerturbationInvariant=False),
                     lambda x:x["rootObservation"]["opp_bag"].__setitem__(0,1),
                     lambda x:x["candidate"].update(outcome=.5),
                     lambda x:x["candidate"].update(replayId="a"*64),
                     lambda x:x["control"]["plan"][0].update(visible="0"*64)):
            x=fresh();edit(x)
            with self.assertRaises(ValueError):group(x,fresh(2))
if __name__=="__main__":unittest.main()
