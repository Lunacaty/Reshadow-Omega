"""Finite, closed-loop policy search over exact T3 through T6 experiment trees.

Each observed node has only the predicate bits known before the turn operator.
Leaf fields include actual outcomes and separate capability measurements.
"""
from __future__ import annotations

from itertools import product
import numpy as np

# A rule reads one boolean fact and chooses a public operator. Constants first.
FACTS = ("exposed", "generator", "surplus", "capacity", "behind", "recycler")
BASE, BUILD, FIGHT = range(3)
RULES = ([(0, a, a) for a in range(3)] +
         [(1 << b, 0, a) for b in range(len(FACTS)) for a in (BUILD, FIGHT)] +
         [(1, BUILD, FIGHT), (1, FIGHT, BUILD)])
WORDS = list(product(range(3), repeat=4))
ALL = list(product(range(len(RULES)), repeat=4))
NODES = (1, 3, 9, 27)


def choose(rule, bits):
    mask, no, yes = RULES[rule]
    return 0 if bits < 0 else yes if bits & mask else no


def describe(policy):
    out = []
    for rule in policy:
        mask, no, yes = RULES[rule]
        out.append({"if": FACTS[mask.bit_length()-1] if mask else "constant",
                    "false": no, "true": yes})
    return out


def index(word):
    pos = 0
    for a in word:
        pos = 3*pos+a
    return pos


def compact(leaves):
    """Refuse hidden-state branching or an inconsistent repeated prefix."""
    if set(leaves) != set(WORDS):
        raise ValueError("Incomplete intervention tree")
    nodes = []
    for depth, size in enumerate(NODES):
        layer = [None]*size
        for word, leaf in leaves.items():
            p = index(word[:depth])
            # Digest includes observable menus and earlier actions before this choice.
            item = (leaf["facts"][depth],leaf["prefix"][depth])
            if layer[p] is not None and layer[p]!=item:
                raise ValueError(f"Prefix divergence before T{3+depth} at {word}")
            layer[p]=item
        nodes.append([item[0] for item in layer])
    # If the opportunity was absent the assigned operator could not change the path.
    for word, leaf in leaves.items():
        canonical = tuple(a if leaf["facts"][d]>=0 else 0 for d,a in enumerate(word))
        twin = leaves[canonical]
        if any(leaf[key]!=twin[key] for key in ("digest","score","reach","safe")):
            raise ValueError("Inactive decision affected an outcome")
    return dict(nodes=nodes, **{k:[leaves[w][k] for w in WORDS]
                for k in ("score","reach","safe","digest","assists","changed")})


def selected(tree, policy):
    p = 0
    for rule, layer in zip(policy,tree["nodes"],strict=True):
        p = 3*p+choose(rule,layer[p])
    return p


def fit(trees, chunk=2048):
    """Exact empirical maximization in the finite class, with no root ID feature."""
    if not trees:
        raise ValueError("No openings")
    n=len(trees)
    x=[np.array([r["nodes"][d] for r in trees],dtype=np.int32) for d in range(4)]
    for a,width in zip(x,NODES):
        if a.shape!=(n,width) or np.any((a < -1)|(a >= 1 << len(FACTS))):
            raise ValueError("Bad public predicate table")
    names=("score","reach","safe")
    targets = [np.array([r[name] for r in trees],dtype=np.float64) for name in names]
    if any(y.shape!=(n,81) or not np.isin(y,[0.,.5,1.]).all() for y in targets):
        raise ValueError("Unfinished or invalid labels")
    rules=np.array(RULES,dtype=np.int32)
    src=np.arange(n)[None,:]
    best={k:(-1.,None) for k in (*names,"constant")}
    for start in range(0,len(ALL),chunk):
        block=np.array(ALL[start:start+chunk],dtype=np.int32)
        p=np.zeros((len(block),n),dtype=np.int32)
        for d,layer in enumerate(x):
            bits=layer[src,p]
            mask,no,yes=rules[block[:,d]].T
            action=np.where((bits & mask[:,None])!=0,yes[:,None],no[:,None])
            p=p*3+np.where(bits<0,0,action)
        for name, y in zip(names,targets):
            scores=y[src,p].sum(1)
            k=int(scores.argmax())
            if scores[k]>best[name][0]:
                best[name]=(float(scores[k]),list(ALL[start+k]))
            if name=="score":
                flat=np.flatnonzero((block<3).all(1))
                if len(flat):
                    k=int(flat[scores[flat].argmax()])
                    if scores[k]>best["constant"][0]:
                        best["constant"]=(float(scores[k]),list(ALL[start+k]))
    # Product order makes 0000 win every tie with the original policy.
    return {k:{"sum":v,"policy":pi,"description":describe(pi)}
            for k,(v,pi) in best.items()}


def budget_summary(trees):
    """Oracle coverage is descriptive only. A learner cannot see sibling leaves."""
    def delta(y):
        return sum(max(r[y])-r[y][0] for r in trees)
    changes=[min(sum(a!=0 for a in word) for word,value in zip(WORDS,r["score"])
                 if value==1) for r in trees if r["score"][0]<1 and max(r["score"])==1]
    return dict(openings=len(trees), all_loss=sum(not any(r["score"]) for r in trees),
                distinct_action_traces=sum(len(set(r["digest"])) for r in trees),
                distinct_per_root=[len(set(r["digest"])) for r in trees],
                roots_with_improvement=sum(max(t["score"])>t["score"][0] for t in trees),
                rootwise_oracle_net=delta("score"),reach_oracle_net=delta("reach"),
                safe_oracle_net=delta("safe"),
                wins_requiring_at_least_two_nonbase_turns=sum(d>=2 for d in changes),
                varying_word_beats_repeating_one_operator=sum(max(t["score"])>max(t["score"][index((v,)*4)]
                                                        for v in range(3)) for t in trees))
