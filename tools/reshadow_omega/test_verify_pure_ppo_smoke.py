from pathlib import Path
import struct
import tempfile
import unittest

import verify_pure_ppo_smoke as v


class Checks(unittest.TestCase):
    def setUp(self):
        self.w=Path(__file__).resolve().parents[2]/"game/.omega-work/pure-smoke-20261209-01"
        g=self.w/"genesis"; out=self.w/"learner"
        self.cfg=dict(astBank=str(g/"genesis_ast_bank.json"),initCheckpoint=str(g/"genesis.pt"),
            behaviorRnet=str(g/"genesis.rnet"),trajectories=[str(self.w/"fresh.otraj")],outDir=str(out),
            trainerStateOut=str(out/"smoke-trainer.pt"),useCuda=False,requireCuda=False,seed=9216403,
            dModel=32,nHeads=4,nLayers=1,archVersion=5,epochs=1,batchSize=640,strictValidation=True,
            enforceRatioGate=True,ratioTol=0.01,advantageBaseline="monte-carlo",valueTargetMode="terminal",
            usePrivilegedGae=False,privCriticCoef=0,auxCoef=0,beliefCoef=0,slotBeliefCoef=0,
            beliefCountCoef=0,astConsistencyCoef=0,idResidualL2Coef=0,magnetKlCoef=0,
            reanalyzePolicyCoef=0,reanalyzeValueCoef=0,useLearnabilityWeight=False,
            validationFraction=0,exportEmaRnet=False)
        self.fp="a"*64
        self.seed=9216402
        self.ids=[(self.seed<<32)|i for i in range(4)]
        self.matches=dict(protocol="omega-onpolicy-match-evidence-v1",learner=self.fp,backendIdentity=self.fp,
            opponents=[self.fp],backend="NativeSIMD(v5,d=32,L=1)",opponentBackends=["NativeSIMD(v5,d=32,L=1)"],
            inference=None,restoredPrefixes=0,matchupSchedule=None,matches=[
            dict(episode=e,lineage=self.seed<<32,learnerSeat=i%2,firstSeat=i//2,opponentSlot=0,
                 resumed=False,excluded=False,captureSeed=None,resumeSeed=None,winner=i%2) for i,e in enumerate(self.ids)])

    def test_only_mirror_fresh_records(self):
        self.assertEqual(len(v.matches_check(self.matches,self.fp)),4)
        for k,val in [("opponents",["b"*64]),("opponentBackends",["BootstrapBeamTeacher"]),
                      ("restoredPrefixes",1),("backendIdentity","b"*64)]:
            with self.subTest(k=k), self.assertRaises(v.Rejected):
                v.matches_check(dict(self.matches,**{k:val}),self.fp)
        self.matches["matches"][0]["resumed"]=True
        with self.assertRaises(v.Rejected):
            v.matches_check(self.matches,self.fp)

    def test_learner_exact_allowlist(self):
        v.verify_config(self.cfg,self.w)
        for k,val in [("initCheckpoint","old.pt"),("trajectories",["old.otraj","fresh.otraj"]),
              ("strictValidation",False),("ratioTol",1),("privCriticCoef",0.5),("usePrivilegedGae",True),
              ("trainerStateIn","old.pt"),("implicitTeacherReward",True),("behaviorRnet","old.rnet"),
              ("auxCoef",1),("epochs",True)]:
            with self.subTest(k=k), self.assertRaises(v.Rejected):
                v.verify_config(dict(self.cfg,**{k:val}),self.w)

    def test_wrong_pin_or_corrupt_wire(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fresh.otraj"
            p.write_bytes(b"OTRAJ009"+struct.pack("<4i",2,56,28,1)+self.fp.encode()+
                          struct.pack("<fq",1.,0)+bytes(22469+3*2))
            known=v.sha(p)
            with self.assertRaisesRegex(v.Rejected,"trajectory row"):
                v.rows_check(p,self.fp,2,dict.fromkeys(self.ids,0))
            with p.open("ab") as f:
                f.write(b"changed")
            with self.assertRaisesRegex(v.Rejected,"hash mismatch"):
                v.pin(p,known)
            with self.assertRaisesRegex(v.Rejected,"trailing"):
                v.rows_check(p,self.fp,2,dict.fromkeys(self.ids,0))

    def test_genesis_cannot_import_old_data(self):
        m=dict(schema="omega-random-genesis/v1",seed=20261209,profile="smoke",semantics="ordered",
            explicitAstParents=True,producer="cpu-random-initialization",parentModels=[],trajectories=[],
            optimizerSteps=0,architecture=dict(version=5,dim=32,heads=4,layers=1),
            runtime=dict(device="cpu",threads=1),stateSha256=self.fp,
            files=dict.fromkeys(("genesis.pt","genesis.rnet","genesis_ast_bank.json","genesis_base_vocab.json"),self.fp),
            sourceSha256=dict.fromkeys(("omega_core.py","gpu_timeslice.py","export_random_genesis.py"),self.fp))
        v.genesis_check(m)
        for k,val in [("parentModels",["peak1.pt"]),("trajectories",["human.otraj"]),("optimizerSteps",1),
                       ("producer","unidentified"),("runtime",dict(device="cuda",threads=1))]:
            with self.subTest(k=k), self.assertRaises(v.Rejected):
                v.genesis_check(dict(m,**{k:val}))


if __name__=="__main__":
    unittest.main()