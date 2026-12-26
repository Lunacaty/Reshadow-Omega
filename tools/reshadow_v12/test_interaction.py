"""Falsification tasks. No engine, card knowledge, checkpoints, or target hints."""
from hashlib import sha256
from itertools import product
import json
import random
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from .interaction import Book, Controller, Graph, Job, Run, Step, View
from .action_policy import Proposal, Student, alternatives
from .interaction_run import run, limits, schedule


def code(i):
    return sha256(("opaque"+str(i)).encode()).hexdigest()[:10]


def view(seed,t,keys,x,base):
    keys=list(keys)
    random.Random(seed).shuffle(keys)
    return View(t,tuple(keys),tuple(x),keys.index(base),str((seed,t,keys,x)))


def fragment(p,q,lag,seed,kind,choose):
    # All local worlds lose. No task, target, score or reverse plan supplied.
    # Only an intervention at p reveals that q becomes legal or changes effect.
    z=code(-1)
    steps=[]
    def take(s):
        a=choose(len(steps),s)
        steps.append(Step(s,a))
        return s.menu[a]
    a=take(view(seed,3,[p,z],(0,),z))
    turn=3+lag
    menu=[q,z] if kind!="unlock" or a==p else [z]
    b=take(view(seed+1,turn,menu,(int(a==p),),z))
    # Null case includes independent main effects. They must cancel.
    val=int(a==p)+int(b==q)+int(kind=="effect" and a==p and b==q)
    take(view(seed+2,turn,[z],(val,),z))
    return Run(tuple(steps),0)


def expand(p,q,lag,seed,kind):
    book=Book(seed)
    batch=[Job()]
    while batch:
        for job in batch:
            book.add(fragment(p,q,lag,seed,kind,job.pick),job)
        batch=book.jobs(3)
    return book


def pool(kind="effect"):
    return {i*10+k:expand(code(i),code(i+1),i%2,i*10+k,kind)
            for i in range(7) for k in (1,2)}


def whole(seed,choose,gate=None):
    # Each revealed menu has distractors, including earlier actions. No partial
    # rewards or visible progress. Only the full sequence can score.
    steps=[]
    for i in range(8):
        menu={code(-1),code(i),code(40+i)}
        if i:
            menu.add(code(0))
        v=view(seed+i,3+i//2,sorted(menu),(i%2,),code(-1))
        steps.append(Step(v,choose(i,v)))
    correct=all(s.action==code(j) for j,s in enumerate(steps))
    return Run(tuple(steps),int(correct if gate is None else gate(steps)))


class InteractionTest(unittest.TestCase):
    def test_four_cells_and_null_effect(self):
        b=expand(code(1),code(2),1,8,"effect")
        self.assertEqual(len(b.runs),4)
        self.assertEqual([t.witness[-1] for t in b.evidence() if t.hit],[(1,)])
        null=expand(code(1),code(2),1,9,"null")
        self.assertFalse(any(t.hit for t in null.evidence()))

    def test_availability_and_counterexamples(self):
        books=pool("unlock")
        g=Graph.pool(books)
        self.assertEqual(len(g.edges),7)
        self.assertEqual(whole(17,Proposal(g).actor()).result,1)
        e=g.edges[code(0)][0]
        for seed in range(100,103):
            books[seed]=expand(code(0),code(1),0,seed,"null")
        self.assertEqual(Graph.pool(books).weight(e),0)

    def test_unseen_composition(self):
        books=pool()
        self.assertTrue(all(r.result==0 for b in books.values() for r in b.runs.values()))
        self.assertFalse(any(len(r.steps)>3 for b in books.values() for r in b.runs.values()))
        g=Graph.load(json.loads(json.dumps(Graph.pool(books).dump())))
        self.assertEqual(len(g.edges),7)
        for seed in range(331,363):
            self.assertEqual(whole(seed,Proposal(g).actor()).result,1)
            # Same graph with no chain continuation, same starts and menus.
            self.assertEqual(whole(seed,lambda i,v:Controller(g).pick(v)).result,0)
            self.assertEqual(whole(seed,Job().pick).result,0)
        # Each local edge in isolation is inadequate even if one vote suffices.
        for b in books.values():
            one=Graph.pool({0:b},min_roots=1)
            self.assertEqual(whole(331,Proposal(one).actor()).result,0)

    def test_action_policy_no_goal_at_inference(self):
        g=Graph.pool(pool())
        actor=Student()
        for seed in range(1000,1004):
            r=whole(seed,Proposal(g).actor())
            for proposal in alternatives(g,r):
                diff=whole(seed,proposal.actor())
                self.assertEqual(diff.result,0)
                actor.observe(seed,proposal,diff)
        learned=Student.load(json.loads(json.dumps(actor.dump())))
        for seed in range(2100,2132):
            out=whole(seed,learned.actor())
            self.assertEqual(out.result,1)

    def test_no_win_no_adoption_and_hidden_ambiguity(self):
        g=Graph.pool(pool())
        for hidden in (False,True):
            student=Student()
            for seed in range(601,605):
                # Exact public same information, counterbalanced hidden rewards.
                gate=lambda steps: int(steps[0].action==code(0))==seed%2 if hidden else False
                r=whole(seed,Proposal(g).actor(),gate)
                p=next(alternatives(g,r))
                student.observe(seed,p,whole(seed,p.actor(),gate))
            test=whole(709,student.actor())
            self.assertTrue(all(s.slot==s.v.base for s in test.steps))

    def test_new_menu_changes_late_action(self):
        books=pool()
        for k in (3,4):
            books[200+k]=expand(code(3),code(9),1,200+k,"effect")
            books[210+k]=expand(code(9),code(5),0,210+k,"effect")
        g=Graph.pool(books)
        actor=Proposal(g).actor()
        for i in range(6):
            expected=code(9) if i==4 else code(i)
            v=view(10+i,3+i//2,{code(-1),expected,code(0)},(0,),code(-1))
            self.assertEqual(v.menu[actor(i,v)],expected)

    def test_mixed_length_turn_and_submenus(self):
        # Four different choices in T5, including three transitions inside it.
        turns=(3,4,4,5,5,5,5,6)
        books={i*2+k:expand(code(i),code(i+1),turns[i+1]-turns[i],i*2+k,"effect")
               for i in range(7) for k in range(2)}
        g=Graph.pool(books)
        actor=Controller(g)
        for j,t in enumerate(turns):
            v=view(j,t,{code(-1),code(j),code(0)},(0,),code(-1))
            self.assertEqual(v.menu[actor.pick(v)],code(j))
            child=replace(view(100+j,t,[code(85),code(-1)],(0,),code(-1)),fresh=False)
            self.assertEqual(actor.pick(child),child.base)

    def test_cached_binding_cannot_forge_availability(self):
        b=Book()
        root=view(400,3,[code(7),code(-1)],(0,),code(-1))
        end=view(401,3,[code(-1)],(0,),code(-1))
        for j in (0,1):
            child=replace(view(100+j,3,[code(j)],(0,),code(j)),fresh=False)
            b.add(Run((Step(root,j),Step(child,0),Step(end,0)),0))
        self.assertFalse(list(b.evidence()))

    def test_grandchild_before_wide_root_exhausted(self):
        b=Book()
        root=view(40,3,[code(i) for i in range(40)],(0,),code(0))
        def roll(job):
            j=job.pick(0,root)
            w=view(41+j,3,[code(80+j),code(-1)],(j,),code(-1))
            return Run((Step(root,j),Step(w,job.pick(1,w))),0)
        b.add(roll(Job()))
        for _ in range(3):
            j,=b.jobs(1)
            b.add(roll(j),j)
        self.assertTrue(any(all(s.slot!=s.v.base for s in r.steps) for r in b.runs.values()))

    def test_no_coverage_claim_without_intermediate_signal(self):
        g=Graph.pool(pool("null"))
        self.assertEqual(len(g.edges),0)
        self.assertEqual(whole(501,Proposal(g).actor()).result,0)

    def test_recursive_fairness_and_replay_integrity(self):
        def roll(j):
            steps=[]
            for i in range(4):
                v=view(i,3+i,[code(-1),code(i)],(0,),code(-1))
                steps.append(Step(v,j.pick(i,v)))
            return Run(tuple(steps),0)
        b=Book()
        b.add(roll(Job()))
        while batch:=b.jobs(2):
            for j in batch:
                b.add(roll(j),j)
        self.assertEqual(set(b.runs),set(product((0,1),repeat=4)))
        r=next(iter(b.runs.values()))
        with self.assertRaisesRegex(ValueError,"diverged"):
            Job(r.steps).pick(0,view(100,3,[code(-1),code(0)],(0,),code(-1)))

    def test_ambiguous_aliases_stay_greedy(self):
        g=Graph.pool(pool())
        v=view(17,3,[code(-1),code(0),code(0)],(0,),code(-1))
        self.assertEqual(Controller(g).pick(v),v.base)

    def test_same_menu_should_change_choice_with_observable_context(self):
        g=Graph.pool(pool())
        student=Student()
        for seed in range(8):
            s=seed%2
            v=view(seed,5,[code(0),code(-1)],(s*100,),code(-1))
            r=Run((Step(v,Proposal(g).actor()(0,v)),),s)
            p=next(alternatives(g,r))
            other=Run((Step(v,p.actor()(0,v)),),1-s)
            student.observe(seed,p,other)
        for s in (0,1):
            v=view(11,5,[code(0),code(-1)],(s*100,),code(-1))
            self.assertEqual(v.menu[student.actor()(0,v)],code(0) if s else code(-1))

    def test_full_pipeline_from_unlabelled_local_failures(self):
        n,m,h,edits,comparisons=32,8,8,3,8
        class Simulator:
            played=0
            local={r["seed"]:j%7 for j,r in enumerate(schedule(n,0))}
            def play(self,tasks):
                out=[]
                for row,agent in tasks:
                    self.played+=1
                    choose=agent.pick if isinstance(agent,Job) else agent.actor()
                    seed=row["seed"]
                    if seed in self.local:
                        i=self.local[seed]
                        out.append(fragment(code(i),code(i+1),i%2,seed,"effect",choose))
                    else:
                        out.append(whole(seed,choose))
                return out
            def stats(self):
                return {"games":self.played}
        with TemporaryDirectory() as td:
            out=Path(td)/"artificial"
            env=Simulator()
            self.assertTrue(run(env,out,n,m,h,edits,comparisons))
            summary=json.loads((out/"summary.json").read_text())
            self.assertLessEqual(env.played,limits(n,m,h,edits,comparisons))
            self.assertEqual(summary["scores"]["J"],1)
            self.assertEqual(summary["scores"]["G"],1)
            self.assertEqual(summary["new_chain_openings"],h)
            for k in ("B","tail","E","L","reset","shuffle"):
                self.assertEqual(summary["scores"][k],0)
