"""Preference for two public operations in context, antisymmetric by design.

One paired terminal difference per independent deal. Swapping the offered
actions swaps the sign of the fitted effect even when their costs differ.
Never condition learning on both second actions remaining feasible.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
from wave import save, sha, V8RuleBank
from program_student import CAPSULE
from order_match import VERSION


def encode(q):
    # Exclude the frozen rank and probability so the preference cannot
    # specialize to always endorsing whatever the reference ranked first.
    g=q[:,:15]
    actor=q[:,15:207]
    pair=q[:,207:].reshape(-1,2,192)[:,:,:190]
    def normal(x):
        return x / x.norm(dim=-1,keepdim=True).clamp_min(.25)
    # A legal move, its anonymous rules and the visible successor roles.
    moves=torch.cat((normal(pair[:,:,:15]), normal(pair[:,:,32:64]),
                     normal(pair[:,:,166:]), normal(pair)),2)*.5
    context=torch.cat((normal(g),normal(actor)),1)/2**.5
    return moves[:,0],moves[:,1],context


def kernel(rows,others):
    x,y,s=rows
    a,b,t=others
    aa=x@a.T
    bb=y@b.T
    ab=x@b.T
    ba=y@a.T
    # Both the difference of unary effects and the alternating product of
    # action features are odd under reversal. The board is the same.
    unary=aa+bb-ab-ba
    directed=aa*bb-ab*ba
    context=torch.exp(-.75*torch.cdist(s,t).square())
    return (.5*unary+directed)*(.35+.65*context)


def solve(x,reward):
    gram=kernel(x,x)
    gram.diagonal().add_(5.)
    return torch.linalg.solve(gram,reward)


def report(x):
    return dict(gains=int((x>0).sum()),losses=int((x<0).sum()),
                net=float(x.sum()),variation=float(x.square().sum().sqrt()))


def train(c):
    p=c.source
    protocol=json.loads((p/"protocol.json").read_text())
    result=json.loads((p/"summary.json").read_text())
    design=json.loads((p/"arena/design.json").read_text())
    if (protocol["split"]!="train" or not design["training_critic"] or
            design["seed"]!=protocol["seed"] or protocol["policy"]!=CAPSULE or
            protocol["version"]!=VERSION or protocol["solver"] or result["unknown"] or
            result["order"]["file"]!=sha(p/"order.npz") or result["receipt"]!=sha(p/"arena/games.jsonl") or
            protocol["bank"]!=V8RuleBank.from_json(c.bank).rules_hash):
        raise ValueError("wrong sample source")
    with np.load(p/"order.npz",allow_pickle=False) as z:
        active=z["active"]
        eligible=z["turn"][active]>0
        i=active[eligible]
        delta=z["delta"][eligible]
        raw=z["inputs"][i]
    if len(i)!=len(set(i//2)) or delta.sum()!=result["all_effect"]["net"]:
        raise ValueError("misaligned openings")
    c.out.mkdir()
    n=len(i)
    outcome=torch.as_tensor(delta,dtype=torch.double,device="cuda")
    feature=encode(torch.as_tensor(raw,dtype=torch.double,device="cuda"))
    fold=torch.as_tensor(np.random.default_rng(c.seed).permutation(n)%5,device="cuda")
    pred=torch.empty_like(outcome)
    for v in range(5):
        seen=fold!=v
        left=tuple(x[seen] for x in feature)
        right=tuple(x[~seen] for x in feature)
        weights=solve(left,outcome[seen])
        pred[~seen]=kernel(right,left)@weights
    swap=pred>0
    vs_forward=report(outcome*swap)
    vs_reverse=report(-outcome*(~swap))
    eligible=all(r["net"]>1.65*r["variation"] for r in (vs_forward,vs_reverse))
    spec=dict(source=sha(p/"order.npz"),driver=sha(__file__),seed=c.seed,version=VERSION,
              rules=protocol["bank"],origins=n,swaps=int(swap.sum()),eligible=eligible,
              against_AB=vs_forward,against_BA=vs_reverse)
    np.savez_compressed(c.out/"out_of_fold.npz",opening=i//2,fold=fold.cpu().numpy(),pred=pred.cpu().numpy())
    if eligible:
        weights=solve(feature,outcome)
        torch.save(dict(spec=spec,keys=tuple(x.float() for x in feature),coeff=weights.float()),c.out/"order.pt")
        spec["weights"]=sha(c.out/"order.pt")
    save(c.out/"summary.json",spec)
    print(json.dumps(spec),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("out","source","bank"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--seed",type=int,required=True)
    with torch.inference_mode():
        train(p.parse_args())
