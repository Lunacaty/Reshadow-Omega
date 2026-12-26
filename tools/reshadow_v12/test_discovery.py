"""Fabricated menus and outcomes only. No game or checkpoint is needed."""
from copy import deepcopy
import unittest

import numpy as np
import torch

from .coverage import WORDS, ALL, compact, selected, fit, budget_summary, index
from .operators import Path, public, reserve, contest
from .discovery import play, eval_arms, paired, openings, audit_paths


def leaves(exposed=False, hidden=False, all_lose=False):
    target=(1,1,2 if exposed else 1,2)
    seen=int(exposed and not hidden)
    return {w:dict(facts=[0,0,seen,0], prefix=[str(w[:d]) for d in range(4)],
                   score=int(w==target and not all_lose), reach=int(w==target), safe=int(w==target),
                   digest=str(w), assists=0, changed=sum(a!=0 for a in w)) for w in WORDS}


def frame(turn):
    g=np.zeros(100)
    g[1]=.9
    e=np.zeros((4,50))
    legal=np.zeros((3,32))
    legal[2,16]=1
    p=dict(hand_rows=[0,1],hand_ast_role=[4,1],hand_eff_cost=[0,3],
           raw_delta=np.ones((2,8)),valid=np.ones((2,8),bool),
           base_capacity=np.zeros(8),cond_valid=np.ones(8,bool))
    obs=dict(turn=turn,is_choice_prompt=False,global_vec=g,entity=e,legal=legal,
             subject=[-1,-1,2],target=[-1,-1,-1])
    opts=[dict(step=0,kind=k,entity_index=i-1,native_indices=(i,)) for i,k in enumerate((7,0,6))]
    if turn==7:
        opts=[dict(step=6,kind=-1,extra=[0]*15+[12.])]
    return dict(seat=0,deck=8,episode=1,options=opts,prefix=[],observation=obs,min_select=0,
                max_select=1,turn_actions=0,opponent_prior=np.zeros(15),v106_probe=p,outcome=-2)


class FakeWire:
    def __init__(self,n):
        self.steps=[]
        self.frames=[frame(3)]*n

    def step(self, picks):
        self.steps.append(picks.copy())
        turn=3+len(self.steps)
        self.frames=[frame(turn) for _ in picks]
        if turn==8:
            for i,f in enumerate(self.frames):
                won=tuple(row[i] for row in self.steps[:4])==(1,1,2,1)
                f.update(episode=2,outcome=0 if won else 1,operating_telemetry=[8,4,0])
        return self.frames


class TestDiscovery(unittest.TestCase):
    def test_no_lucky_first_action_needed(self):
        table=[compact(leaves(x)) for x in (False,True)]
        self.assertEqual((len(ALL),len(WORDS)),(83521,81))
        result=fit(table)
        self.assertEqual(result["constant"]["sum"],1)
        self.assertEqual(result["score"]["sum"],2)
        for t in table:
            for arm,policy in eval_arms(result).items():
                if arm in ("B","E","L","J"):
                    self.assertEqual(t["score"][selected(t,policy)],int(arm=="J"))
        self.assertEqual(budget_summary(table)["wins_requiring_at_least_two_nonbase_turns"],2)

    def test_hidden_information_cannot_break_tie(self):
        table=[compact(leaves(x,hidden=True)) for x in (False,True)]
        self.assertEqual(budget_summary(table)["rootwise_oracle_net"],2)
        self.assertEqual(fit(table)["score"]["sum"],1)

    def test_all_loss_separates_capability_from_score(self):
        table=[compact(leaves(x,all_lose=True)) for x in (False,True)]
        result=fit(table)
        self.assertEqual(result["score"]["policy"],[0]*4)
        self.assertEqual(result["safe"]["sum"],2)
        self.assertEqual(budget_summary(table)["all_loss"],2)
        for t in table:
            t["reach"]=t["safe"]=[0]*81
        self.assertTrue(all(v["policy"]==[0]*4 for v in fit(table).values()))

    def test_prefix_refusal(self):
        data=leaves()
        data[WORDS[-1]]["prefix"][2]="future leaked"
        with self.assertRaisesRegex(ValueError,"Prefix"):
            compact(data)
        data.pop(WORDS[0])
        with self.assertRaisesRegex(ValueError,"Incomplete"):
            compact(data)
        data=leaves()
        for w in data:
            data[w]["facts"][3]=-1
        with self.assertRaisesRegex(ValueError,"Inactive"):
            compact(data)

    def test_seat_and_start_balance(self):
        a,b=openings(128),openings(512,True)
        self.assertEqual(len(set(r["seed"] for r in a+b)),640)
        self.assertTrue(paired(a,{"z":{"first":1}})["z"]["degenerate"])
        with self.assertRaises(ValueError):
            paired(b+[b[-1]],{})

    def test_roles_and_targets(self):
        f=frame(5)
        self.assertEqual(public(f),(2,1,1))
        self.assertEqual(reserve(f,[1,0,2],True),(0,True))
        p=f["v106_probe"]
        p["valid"][:]=False
        self.assertEqual(reserve(f,[1,0,2],True),(1,True))
        p["hand_ast_role"]=[1,0]  # a free finisher cannot pair with itself
        self.assertEqual(public(f)[1],0)
        obs=f["observation"]
        obs["entity"][2,16]=.4
        obs["entity"][3,[1,7,16,18]]=[1,-1,1.5,.3]
        self.assertEqual(public(f)[0],1)
        obs["subject"][1]=2
        obs["target"][1]=3
        f["options"][1].update(kind=6,step=1)
        self.assertEqual(contest(f,[0,2,1]),1)
        obs["entity"][3,34]=1
        self.assertEqual(contest(f,[0,2,1]),2)

    def test_probe_history_and_opponent_privacy(self):
        f=frame(3)
        other=deepcopy(f)
        other["v106_probe"]["raw_delta"][0,0]=9
        a,b=Path((0,)*4),Path((0,)*4)
        for actor,fr,i in ((a,f,0),(b,other,1)):
            actor.act(fr,[i,1-i,-1],False,bytes([i]))
        self.assertEqual(a.trace.digest(),b.trace.digest())
        a.act(f,[1,0,0],True,b"")
        b.act(other,[1,0,0],True,b"")
        self.assertNotEqual(a.prefixes[0],b.prefixes[0])

    def test_full_scripted_wire(self):
        def net(graph,batch,use_rule_cache):
            return {"logits":torch.tensor([[0.,-1000.,-2000.]]*len(batch))}
        client=FakeWire(162)
        data,idle=play(client,[dict(seat=0,first=0)],WORDS+[None]*81,None,{True:net},ongoing=-2)
        audit_paths(WORDS,data[0][:81])
        tree=compact(dict(zip(WORDS,data[0][:81],strict=True)))
        self.assertEqual(idle,0)
        self.assertEqual(sum(tree["assists"]),81)
        self.assertEqual(sum(tree["score"]),1)
        self.assertEqual(tree["score"][index((1,1,2,1))],1)
        self.assertFalse(any(r["score"] for r in data[0][81:]))
        self.assertEqual(list(zip(*(x[:81] for x in client.steps[:4]))),WORDS)
        data[0][1]["prefix"][3]="future"
        with self.assertRaisesRegex(ValueError,"prefix"):
            audit_paths(WORDS,data[0][:81])
