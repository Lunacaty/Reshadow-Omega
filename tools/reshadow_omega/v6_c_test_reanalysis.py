"""Synthetic, in-memory protocol examples; never usable as training evidence or exported."""
import hashlib
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import v6_c_reanalysis as c

FP="5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a"
CONTRACT="reshadow.v6a.strict_public_action_capture.v1"

def mix(seed,index):  # independent translation of Seeds.Combine, Arena.cs
    x=(seed+0x9e3779b9*(index+1)) & 0xffffffff
    x=((x^(x>>16))*0x85ebca6b)&0xffffffff
    x=((x^(x>>13))*0xc2b2ae35)&0xffffffff
    return ((x^(x>>16))&0x7ffffffe)+1

def dotnet_digest(keys):  # test keys are ASCII with no special chars except double quotes
    wire="["+",".join('"'+k.replace('"',r'\u0022')+'"' for k in keys)+"]"
    return hashlib.sha256(wire.encode("utf8")).hexdigest()

def samples(*rows):
    stream=io.StringIO("".join(json.dumps(row)+"\n" for row in rows))
    with patch.object(Path,"open",return_value=stream):
        return c.read_pairs("synthetic-never-written",FP)[0]

def outcomes(x,control,candidate):
    for arm,winner in (("control",control),("candidate",candidate)):
        x[arm]["winner"]=winner
        x[arm]["outcome"]=.5 if winner==-2 else float(winner==x["viewer"])
    return x

def example(which=1):
    keys=['{"kind":1,"slot":0}','{"kind":2,"slot":1}']
    root="e"*64
    legal=dotnet_digest(keys)
    def arm(i,winner):
        return dict(terminal=True,replayVerified=True,scoreSource="engine-terminal",
                    continuationFingerprint=FP,rootActionIndex=i,plan=[dict(phase="main",key=keys[i],
                    visible=root,legalContext=legal)],replayId="synthetic-id-"+str(which)+"-"+str(i),
                    repeatedReplayTraceHash=hashlib.sha256(f"{which}:{i}".encode()).hexdigest(),
                    outcome=float(winner==0),winner=winner)
    obs=dict(card_idx=[-1]*64,pad_mask=[False]*3+[True]*61,feats=[0.]*(64*56),own_bag=[0,0],
             opp_bag=[0,0],opp_clan=1,act_kind=[1,2],act_src=[0,0],act_dst=[1,2],
             act_feats=[0.]*(2*28),legal_mask=[True,True])
    for slot in range(3): obs["feats"][slot*56] = slot+1
    return outcomes(dict(schema=c.SCHEMA,source="autonomous-selfplay",split="train",episodeSeed=2026120911,
                rnetSha256=FP,viewer=(2026120911//2)%2,firstPlayer=(2026120911//2)%2,worldSeed=mix(2026120911,70421),rolloutRngSeed=mix(2026120911,80880+which),rootVisibleHash=root,
                rootLegalHash=legal,rootLegalKeys=keys,rootObservation=obs,control=arm(0,1),candidate=arm(1,0),
                behaviorProjection=CONTRACT,observationContract=CONTRACT,hiddenPerturbationInvariant=True,
                projectionImplementation="A-ProjectStrict-direct-port",comparison="complete-own-turn-route"),
                    1-((2026120911//2)%2),(2026120911//2)%2)

class Protocol(unittest.TestCase):
    def test_strict_win(self):
        res=samples(example(1),example(2))
        self.assertEqual(len(res),1)
        self.assertEqual((res[0]["candidateIndex"],res[0]["controlIndex"],res[0]["margin"]),(1,0,1.0))
        partial=samples(example(1),outcomes(example(2),1,1))
        self.assertEqual(len(partial),1)
        self.assertEqual(partial[0]["margin"],.5)
        quarter=samples(outcomes(example(2),1,1),outcomes(example(1),0,-2))
        self.assertEqual(quarter[0]["margin"],.25)

    def test_hidden_perturbation_guard(self):
        x=example();x["hiddenPerturbationInvariant"]=False
        with self.assertRaises(ValueError):samples(x,example(2))

    def test_never_label_both_ties_worse_or_mixed_direction(self):
        for control,candidate in ((0,0),(1,0),(-2,-2),(1,1),(-2,0)):
            with self.subTest(returns=(control,candidate)):
                self.assertEqual(samples(outcomes(example(1),control,candidate),
                                         outcomes(example(2),control,candidate)),[])
        self.assertEqual(samples(example(1),outcomes(example(2),1,0)),[])
        self.assertEqual(samples(example(1)),[])
        self.assertEqual(samples(example(2)),[])

    def test_no_terminal_no_verified_replay_no_label(self):
        for changes in ({"terminal":False,"winner":None,"outcome":None},
                        {"scoreSource":"bootstrap-value","winner":None,"outcome":None},
                        {"replayVerified":False}):
            with self.subTest(changes=changes):
                x=example();x["candidate"].update(changes)
                self.assertEqual(samples(x,example(2)),[])

    def test_invalid_null_winner_never_trains(self):
        x=example();x["candidate"]["winner"]=None
        try: rows=samples(x,example(2))
        except ValueError: return
        self.assertEqual(rows,[])

    def test_rerun_evidence_and_salt_must_match(self):
        for fld,val in (("repeatedReplayTraceHash","not-a-digest"),("outcome",.5)):
            x=example();x["candidate"][fld]=val
            with self.subTest(field=fld),self.assertRaises(ValueError):samples(x,example(2))
        for field,value in (("worldSeed",1),("rolloutRngSeed",mix(2026120911,80883))):
            x=example();x[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):samples(x,example(2))

    def test_cross_salt_root_and_route_must_match(self):
        x=example(2)
        x["rootVisibleHash"]="c"*64
        for side in ("candidate","control"):x[side]["plan"][0]["visible"]=x["rootVisibleHash"]
        with self.assertRaises(ValueError):samples(example(),x)
        x=example(2);x["rootLegalHash"]="a"*64
        for side in ("candidate","control"):x[side]["plan"][0]["legalContext"]=x["rootLegalHash"]
        with self.assertRaises(ValueError):samples(example(),x)
        x=example(2);x["candidate"]["plan"].append(dict(x["candidate"]["plan"][0]))
        with self.assertRaises(ValueError):samples(example(),x)

    def test_same_origin_and_canonical_order(self):
        for key,val in (("visible","9"*64),("key",'{"kind":1,"slot":0}'),("legalContext","c"*64)):
            with self.subTest(key=key):
                x=example();x["candidate"]["plan"][0][key]=val
                with self.assertRaises(ValueError):c.evidence_row(x,FP)

    def test_holdout_fixtures_and_forbidden_domains(self):
        for change in ({"episodeSeed":2026120951},{"episodeSeed":2026120901},{"split":"holdout"},
                       {"source":"P02"},{"source":"teacher"},{"source":"archived"},{"source":"human-demo"},
                       {"generationSource":"P02"}):
            with self.subTest(change=change):
                x=example();x.update(change)
                with self.assertRaises(ValueError):c.evidence_row(x,FP)

    def test_formal_observation_projection(self):
        for field,value in (("behaviorProjection","full"),("observationContract","legacy")):
            x=example();x[field]=value
            with self.assertRaises(ValueError):c.evidence_row(x,FP)
        x=example();x["rootObservation"]["own_bag"][0]=1
        with self.assertRaises(ValueError):c.evidence_row(x,FP)

    def test_private_or_disallowed_projection_coordinates(self):
        def check(field,index,value):
            row=example();row["rootObservation"][field][index]=value
            with self.assertRaises(ValueError):
                c.evidence_row(row,FP)
        for f,i,v in (("opp_bag",0,1),("card_idx",0,0),("card_idx",1,0),("card_idx",2,0),
                      ("pad_mask",0,True),("pad_mask",1,True),("pad_mask",2,True),
                      ("feats",0,4),("feats",56,6),("feats",112,7),
                      ("feats",8,.25),("feats",19,.25),("feats",57,.25),("feats",113,.25),
                      ("card_idx",3,1),("feats",3*56+3,.25),("pad_mask",3,False),
                      ("act_feats",18,.25),("act_feats",20,.25),("act_feats",27,.25)):
            with self.subTest(field=f,i=i,v=v):check(f,i,v)
        for zone in (4,6,7):
            with self.subTest(public_zone=zone):
                x=example();o=x["rootObservation"]
                o["pad_mask"][3]=False;o["feats"][3*56]=zone;o["feats"][3*56+9]=1;o["card_idx"][3]=0
                for i in (1,7,12,18):o["feats"][i]=.5
                for i in (19,24,25,26):o["act_feats"][i]=.5
                self.assertIsNotNone(c.evidence_row(x,FP)[1])
                o["feats"][3*56+10]=.5
                with self.assertRaises(ValueError):c.evidence_row(x,FP)
        for zone in (0,1,2,3,5,8):
            x=example();o=x["rootObservation"];o["pad_mask"][3]=False;o["feats"][3*56]=zone
            with self.subTest(forbidden_zone=zone), self.assertRaises(ValueError):c.evidence_row(x,FP)

    def test_duplicate_salt_cannot_duplicate_evidence(self):
        s=json.dumps(example())
        with patch.object(Path,"open",return_value=io.StringIO(s+"\n"+s+"\n")):
            with self.assertRaisesRegex(ValueError,"duplicate"):
                c.read_pairs("synthetic-never-written",FP)

if __name__=="__main__": unittest.main()