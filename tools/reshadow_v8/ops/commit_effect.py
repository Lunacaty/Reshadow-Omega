"""Fitted effect of the C2 nominee, learned on paired one-off interventions.

The response is terminal score with the nominee minus terminal score
without it. No rewards are assigned to individual moves, cards or plans.
One physical opening contributes at most one observation to one fold.
"""
from pathlib import Path
import argparse
import json
import numpy as np
import torch
import torch.nn.functional as F
from commit_policy import DirectProgram, features
from program_student import CAPSULE
from wave import V8RuleBank, save, sha

VERSION = "paired-commit-effect-1"


def representation(models, packet):
    # All encoders were frozen before these games were played.
    g, actor, _, offer = packet[:4]
    pred = [net(*packet) for net in models]
    gate = torch.stack([r[0].sigmoid() for r in pred])
    options = torch.stack([r[1].softmax(1) for r in pred])
    joint = (gate[..., None] * options).mean(0)
    candidate = joint.argmax(1)
    signature = torch.stack([r[2] for r in pred]).mean(0)
    timing = torch.stack([r[3].sigmoid() for r in pred]).mean(0)
    # Regularize toward a common effect and allow deviations in similar
    # contexts. Include who spends a resource, but no transient slot index.
    pair = offer[:,1] - offer[:,0]
    mode = F.one_hot(candidate,5).float()
    context = torch.cat([F.normalize(x.float(),dim=1,eps=.05) for x in
                         (actor,g,offer[:,0],pair,signature)],1) / np.sqrt(5)
    z = torch.cat((context, mode*.7, timing, joint, gate.mean(0)[:,None],
                   (mode[:,:,None]*context[:,None,:]).flatten(1)*.65),1)
    return z, candidate+1, gate.mean(0)


def kernel(x, y):
    return .10 + x @ y.T + .50 * torch.exp(-.75 * torch.cdist(x,y).square())


def fit(x, outcome):
    gram = kernel(x,x)
    gram.diagonal().add_(4.)
    return torch.linalg.solve(gram, outcome)


def record(delta):
    return dict(better=int((delta>0).sum()), worse=int((delta<0).sum()),
                net=float(delta.sum()), variation=float(delta.square().sum().sqrt()))


def train(c):
    c.out.mkdir()
    bank = V8RuleBank.from_json(c.bank)
    player = DirectProgram(c.selector,bank)
    protocol = json.loads((c.source/"protocol.json").read_text())
    design = json.loads((c.source/"arena/design.json").read_text())
    summary = json.loads((c.source/"summary.json").read_text())
    table = c.source/"interventions.npz"
    if (not design["training_critic"] or design["seed"]!=protocol["seed"] or
        protocol["split"]!="train" or protocol["plan"]!="intervene" or protocol["solver"] or
        protocol["weights"]!=sha(c.selector) or protocol["policy"]!=CAPSULE or
        protocol["bank"]!=bank.rules_hash or summary["unknown"] or summary["incomplete"] or
        summary["unchanged_mismatch"] or summary["experiment"]["digest"]!=sha(table) or
        summary["receipt"]!=sha(c.source/"arena/games.jsonl")):
        raise ValueError("invalid intervention experiment")
    def tensor(data):
        return torch.as_tensor(data,device="cuda")
    with np.load(table,allow_pickle=False) as z:
        names = ("scene","actor","entities","pair","menu","mask","pointers")
        packet = [tensor(z[k]) for k in names]
        h = tensor(z["metadata"])
        outcome = tensor(z["delta"]).double()
    n = len(h)
    if (len(torch.unique(h[:,0]//2))!=n or n!=summary["touched"] or
            float(outcome.sum())!=summary["all_effect"]["net"]):
        raise ValueError("mispaired terminal score")
    x, nominee, prob = representation(player.models,packet)
    if not torch.equal(nominee,h[:,3]) or not torch.equal(prob>=player.cut,h[:,5].bool()):
        raise ValueError("deployment mismatch")
    fold = tensor(np.random.default_rng(c.seed).permutation(n)%5)
    x = x.double()
    estimates = torch.empty_like(outcome)
    for f in range(5):
        seen = fold!=f
        weights = fit(x[seen],outcome[seen])
        estimates[~seen] = kernel(x[~seen],x[seen]) @ weights
    decision = estimates>0
    changes = decision.float()-h[:,5]
    absolute = record(decision*outcome)
    improvement = record(changes*outcome)
    eligible = all(row["net"]>1.65*row["variation"] for row in (absolute,improvement))
    info = dict(version=VERSION, rules=bank.rules_hash, seed=c.seed, code=sha(__file__),
                selector=sha(c.selector), source=sha(table), rows=n, folds=5,
                positive=int(decision.sum()), switched=int((changes!=0).sum()),
                against_skip=absolute, against_student=improvement, eligible=eligible,
                student=record(h[:,5]*outcome))
    np.savez_compressed(c.out/"out_of_fold.npz",fold=fold.cpu().numpy(),
                        effect=estimates.cpu().numpy(),action=decision.cpu().numpy())
    # Only a candidate that generalizes across held-out openings goes live.
    if eligible:
        weights = fit(x,outcome)
        torch.save(dict(info=info, keys=x.float(), weights=weights.float()), c.out/"effect.pt")
        info["weights"] = sha(c.out/"effect.pt")
    save(c.out/"summary.json",info)
    print(json.dumps(info),flush=True)


class PairedProgram(DirectProgram):
    def __init__(self,path,bank,effect):
        super().__init__(path,bank)
        state = torch.load(effect,map_location="cuda",weights_only=True)
        info = state["info"]
        if (not info["eligible"] or info["selector"]!=sha(path) or info["code"]!=sha(__file__)
                or info["rules"]!=bank.rules_hash or info["version"]!=VERSION):
            raise ValueError("unapproved corrective policy")
        self.keys,self.weights = state["keys"],state["weights"]

    def __call__(self,*args):
        x, candidate, _ = representation(self.models,features(*args))
        return torch.where((kernel(x,self.keys)@self.weights)>0,candidate,0)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("bank","source","selector","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--seed",type=int,required=True)
    with torch.inference_mode():
        train(parser.parse_args())
