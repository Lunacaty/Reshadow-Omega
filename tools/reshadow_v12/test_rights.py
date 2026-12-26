"""Contract checks on finite decision problems. No game engine, cards or weights."""
from fractions import Fraction as F
import itertools
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from .rights import Planner, End, Menu, advance
from .rights_live import Trace, collect, reprice


def menu(tag,t,actions,uses=(),alive=True):
    return Menu(tag,t,tuple(actions),frozenset(uses),alive)


def root(n=2,**kw):
    p=Planner({str(j):1 for j in range(n)},**kw)
    for w in p.weights:
        p.add(w,(),menu("root",3,("a","b"),("a",)))
    return p


def timing(pressure=False,partial=False,substitute=False):
    """Accounting fixture, identical local payload at T7, different early losses."""
    p=root(10)
    for w in p.weights:
        i=int(w)
        p.add(w,("a",),End(int(i<6)))
        if i>=7 or (pressure and i<2):
            p.add(w,("b",),End(0))
            continue
        path=("b",)
        for j in range(36):
            p.add(w,path,menu("observed"+str(j),4+min(j//10,3),("p",)))
            path+=("p",)
        p.add(w,path,menu("choice",7,("x","y"),("x",)))
        if not partial:
            p.add(w,path+("x",),End(1))
            p.add(w,path+("y",),End(int(i<4 or substitute)))
    return p


class Rights(unittest.TestCase):
    def test_long_gap_price_reversal(self):
        a,b=[timing(v).solve() for v in (False,True)]
        self.assertEqual(a.late_gain,b.late_gain)
        self.assertEqual(a.turn_gain,(F(3,10),)*2)
        self.assertEqual(a.cost,(F(1,5),)*2)
        self.assertEqual(b.cost,(F(2,5),)*2)
        self.assertEqual((a.verdict,b.verdict),("defer","use_now"))
        self.assertEqual((a.action("root"),b.action("root")),("b","a"))
        self.assertEqual(a.action("choice"),"x")

    def test_preterminal_rejection_and_abstention(self):
        a,b=[timing(v,True).solve() for v in (False,True)]
        self.assertEqual(a.verdict,"unknown")
        self.assertEqual(a.net,(-F(6,10),F(1,10)))
        self.assertEqual(b.verdict,"use_now")
        self.assertEqual(b.net,(-F(6,10),-F(1,10)))
        self.assertIsNone(b.next_probe())

    def test_substitute_and_missing_alternative(self):
        p=timing(substitute=True)
        self.assertEqual(p.solve().late_gain,(0,0))
        q=root()
        for w in q.weights:
            q.add(w,("b",),menu("late",7,("x","y"),("x",)))
            q.add(w,("b","x"),End(1))
        self.assertEqual(q.solve().late_gain,(0,1))

    def test_break_even_when_no_late_success_was_seen(self):
        p=root(10)
        for w in p.weights:
            i=int(w)
            p.add(w,("a",),End(int(i<6)))
            # Independent non-target evidence accounts for 4/10 points.
            if i<4 or i>=7:
                p.add(w,("b",),End(int(i<4)))
            else:
                p.add(w,("b",),menu("opportunity",7,("x","y"),("x",)))
                p.add(w,("b","y"),End(0))
        value=p.solve()
        self.assertEqual(value.cost,(F(1,5),)*2)
        self.assertEqual(value.net,(-F(1,5),F(1,10)))
        self.assertEqual(value.verdict,"unknown")
        self.assertAlmostEqual(value.report()["min_cost_over_max_reach"],2/3)
        # Two proven failures and a third untested possibility suffice to stop.
        for w in ("4","5"):
            p.add(w,("b","x"),End(0))
        self.assertEqual(p.solve().verdict,"use_now")
        self.assertEqual(p.solve().late_gain,(0,F(1,10)))

    def test_finite_policy_result_does_not_prove_all_legal(self):
        p=root(deviations=0)
        for w in p.weights:
            p.add(w,("a",),End(.5))
            p.add(w,("b",),menu("split",4,("x","y")))
            p.add(w,("b","x"),End(0))
        self.assertEqual(p.solve().verdict,"use_now")
        self.assertEqual(p.unrestricted().verdict,"unknown")

    def test_observation_not_oracle(self):
        for public in (False,True):
            p=root()
            for w in p.weights:
                p.add(w,("a",),End(.5))
                p.add(w,("b",),menu(w if public else "same",5,("x","y")))
                for j,a in enumerate(("x","y")):
                    p.add(w,("b",a),End(int(w==str(j))))
            solved=p.solve()
            self.assertEqual(solved.values["H"].low,1 if public else F(1,2))
            self.assertEqual(solved.verdict,"defer" if public else "tie")

    def test_does_not_assign_t8_to_t7(self):
        p=root()
        for w in p.weights:
            p.add(w,("b",),menu("later",8,("x","y"),("x",)))
            p.add(w,("b","x"),End(1))
            p.add(w,("b","y"),End(0))
        self.assertEqual(p.solve().turn_gain,(0,0))
        self.assertEqual(p.solve().late_gain,(1,1))

    def test_forced_use_is_not_an_optional_right(self):
        p=root()
        for w in p.weights:
            p.add(w,("b",),menu("forced",7,("x",),("x",)))
            p.add(w,("b","x"),End(1))
        self.assertEqual(p.solve().late_gain,(0,0))

    def test_invalid_replay_and_epoch(self):
        p=root()
        p.add("0",("b",),menu("gone",4,("x",),alive=False))
        with self.assertRaises(ValueError):
            p.add("0",("b","x"),menu("reentry",7,("y",)))
        with self.assertRaises(ValueError):
            p.add("1",("b",),menu("gone",4,("y",)))
        with self.assertRaises(ValueError):
            p.add("1",("c",),End(0))
        with self.assertRaises(ValueError):
            p.add("1",(),menu("different",3,("a","b"),("a",)))
        with self.assertRaises(ValueError):
            End(.73)

    def test_open_unseen_actions_and_budget(self):
        p=root()
        def transition(world,path):
            if path==("a",): return End(.5)
            if path==("b",): return menu("T4",4,("c","d"))
            return End(int(path[-1]=="d"))
        first,cost=advance(p,transition,1)
        self.assertEqual((first.verdict,cost),("unknown",0))
        final,cost=advance(p,transition,20)
        self.assertEqual(final.verdict,"defer")
        self.assertEqual(final.action("T4"),"d")
        self.assertLessEqual(cost,8)
        narrow,_=advance(root(deviations=0),transition,20)
        self.assertEqual(narrow.verdict,"use_now")

    def test_random_partial_tables_contain_every_full_value(self):
        # Independent brute force over four policies for a revealed two-way split.
        rng=Random(3471)
        for _ in range(100):
            p=root(4)
            payouts=[[F(rng.randrange(3),2) for _ in range(3)] for _ in range(4)]
            for j,w in enumerate(p.weights):
                if rng.randrange(2): p.add(w,("a",),End(payouts[j][0]))
                p.add(w,("b",),menu(str(j//2),7,("x","y"),("x",)))
                for idx,a in enumerate(("x","y"),1):
                    if rng.randrange(2): p.add(w,("b",a),End(payouts[j][idx]))
            price=p.solve()
            s=sum(row[0] for row in payouts)/4
            b=sum(row[2] for row in payouts)/4
            h=max(sum(row[c[j//2]] for j,row in enumerate(payouts))/4
                  for c in itertools.product((1,2),repeat=2))
            for (l,u),target in [(price.net,h-s),(price.cost,s-b),(price.late_gain,h-b)]:
                self.assertLessEqual(l,target)
                self.assertGreaterEqual(u,target)

    def test_offline_collector_handles_duplicate_and_returned_cards(self):
        def frame(turn,version=1):
            rows=[[0.]*16 for _ in range(2)]
            for j,r in enumerate(rows):
                r[15]=(j+1)/32
                r[12]=version/4
            g=[1.]*90
            options=[dict(entity_index=j,step=0,kind=0) for j in (0,1)]
            return dict(observation=dict(turn=turn,entity=rows,own_hand_rows=(0,1),
                        global_vec=g,is_choice_prompt=False),prefix=[],options=options)
        t=Trace(0,1,1)
        t.observe_frame(frame(3),"first",0)
        self.assertEqual(t.nodes[0].uses,{"1"})
        t.observe_frame(frame(7,2),"second",0)
        self.assertFalse(t.nodes[-1].alive)
        self.assertFalse(t.nodes[-1].uses)
        class Sim:
            identity="fabricated"
            scored=0
            def play(self,tasks,opening_tails=None):
                out=[]
                for _,a in tasks:
                    act=a.actor()
                    a.observe_frame(frame(3),"root",0)
                    s=act(0,SimpleNamespace(base=0,seal="root"))
                    if s==1:
                        value=.5
                    else:
                        a.observe_frame(frame(7),"last",0)
                        value=act(1,SimpleNamespace(base=0,seal="last"))
                    out.append(SimpleNamespace(result=value))
                    self.scored+=1
                return out
            def stats(self):
                return dict(scored=self.scored)
        with TemporaryDirectory() as temp:
            out=Path(temp)/"p"
            value=collect(Sim(),out,dict(seat=0),worlds=4,cap=16,deviations=1,slot=1)
            self.assertEqual(value.verdict,"defer")
            self.assertEqual(value.late_gain,(1,1))
            self.assertTrue(json.loads((out/"result.json").read_text())["exact"])
            self.assertEqual(reprice(out,deviations=1).report(),value.report())
            self.assertEqual(reprice(out,late=8).late_gain,(0,0))
