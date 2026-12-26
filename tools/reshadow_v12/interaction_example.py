"""A reproducible, non-game test of unsegmented exploration and action learning."""
from __future__ import annotations
import json
import random

from .action_policy import Proposal, Student, alternatives
from .interaction import Book, Graph, Job, Run, Step, View, allocate
from .interaction_run import Reset, scrambled


def episode(seed,actor,signal=True,*,family=None):
    """Same world in all splits. Eight binary decisions, no shaped reward.

    The hidden transition law generates unlabelled public readings. Some pairs
    increase and others decrease a reading. The actor receives neither its
    interpretation nor the order of actions. Correct only at the full terminal.
    """
    tokens=random.Random(4502 if family is None else family+52371).sample(
        range(10**7),17 if family is None else 25)
    deck=random.Random(seed)
    labels=[str(z) for z in tokens]
    ss=[]
    prev=0
    meter=0
    won=True
    def move(t,options):
        ref=options[0]
        deck.shuffle(options)
        v=View(t,tuple(options),(meter,),options.index(ref),str((len(ss),options,meter)))
        s=Step(v,actor(len(ss),v))
        ss.append(s)
        return s.action
    for j,t in enumerate((3,3,4,4,5,5,5,6)):
        options=[labels[2*j],labels[2*j+1]]
        if family is not None:
            options.append(labels[16+j])
        chosen=move(t,options)==labels[2*j+1]
        if signal:
            meter+=int(prev and chosen)*(1 if j%3 else -1)
        won=won and chosen
        prev=chosen
        if j in (1,3,6,7):
            move(t,[labels[-1]])
    return Run(tuple(ss),int(won))


def example(signal=True,replicate=True):
    books={}
    for seed in range(10):
        book=books[seed]=Book(8243+seed)
        book.add(episode(seed,Job().pick,signal))
    for _ in range(10):
        for seed,job in allocate(books,replicate).items():
            books[seed].add(episode(seed,job.pick,signal),job)
    graph=Graph.pool(books)
    greedy=Job()
    def wins(agent):
        def play(seed):
            actor=agent.pick if isinstance(agent,Job) else agent.actor()
            return episode(seed,actor,signal).result
        return sum(play(k) for k in range(800,832))
    student=Student()
    proposals=0
    for seed in range(100,104):
        ref=episode(seed,Proposal(graph).actor(),signal)
        proposals+=ref.result
        for p in alternatives(graph,ref):
            student.observe(seed,p,episode(seed,p.actor(),signal))
    data=[r for book in books.values() for r in book.runs.values()]
    return dict(discovery_paths=len(data),discovery_wins=sum(r.result for r in data),
                max_discovery_edits=max(sum(s.slot!=s.v.base for s in r.steps) for r in data),
                supported_links=sum(len(es) for es in graph.edges.values()),
                redirected=sum(b.replications for b in books.values()),
                proposal_wins_out_of_four=proposals,
                shuffled_order_checks=32,base=wins(greedy),linked=wins(Proposal(graph)),
                no_memory=wins(Reset(graph)),permuted=wins(Proposal(scrambled(graph))),
                deployed=wins(Student.load(json.loads(json.dumps(student.dump())))))


def distractors():
    """32 opaque action alphabets. One fresh deal suffices to check the first proposal.

    Each menu has a baseline, a productive alternative and an inert alternative.
    An unobserved terminal score is unavailable to the discovery algorithm.
    """
    results={}
    for arm in ("linked","independent_books","zero_signal","uniform","avoid_base"):
        solved=prior=reset=0
        for family in range(32):
            signal=arm!="zero_signal"
            def play(seed,actor):
                return episode(seed,actor,signal,family=family)
            if arm in ("uniform","avoid_base"):
                rng=random.Random(9120406+family)
                def sample(i,v):
                    slots=list(range(len(v.menu)))
                    if arm=="avoid_base" and len(slots)>1:
                        slots.remove(v.base)
                    return rng.choice(slots)
                prior+=int(any([play(k,sample).result for k in range(256)]))
                continue
            books={seed:Book(20000+family*100+seed) for seed in range(16)}
            for k,b in books.items():
                b.add(play(k,Job().pick))
            for _ in range(15):
                for k,j in allocate(books,arm!="independent_books").items():
                    books[k].add(play(k,j.pick),j)
            assert sum(len(b.runs) for b in books.values())==256
            prior+=int(any(r.result for b in books.values() for r in b.runs.values()))
            g=Graph.pool(books)
            solved+=play(801,Proposal(g).actor()).result
            reset+=play(801,Reset(g).actor()).result
        results[arm]={"any_discovery_win":prior}
        if arm not in ("uniform","avoid_base"):
            results[arm].update(first_composition=solved,no_memory=reset)
    return results


if __name__=="__main__":
    print(json.dumps({"interaction":example(),"no_coordination":example(replicate=False),
                      "no_intermediate_feedback":example(False),
                      "ternary_32_families":distractors()},indent=2))
