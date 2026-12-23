"""Single-network rank guard for unsupported menus; same 108 sources, no blind data."""
import argparse
import random
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

from . import resource_guard
from .bridge_fit import graph_for, sha
from .episode_course import WEIGHTS, origin
from .paired_evidence import weights_sha256
from .plan_feedback import masked_logp
from .plan_input import from_frozen_actor
from .scale_learning import _avg, _load_recovery, _save_recovery, sources
from .train_symmetric import _apply, _read, fold, quote_terms
from .train_v9 import _build_adaptive_batches, _commit_generation, _save_json, load_checkpoint


def rank_guard(prior, logits, valid, teacher, weight):
    """Regularize the ordering, not mean probability distance. Ignore taught menus."""
    legal = valid.bool()
    previous = prior.detach().masked_fill(~legal, -1e4)
    current = logits.masked_fill(~legal, -1e4)
    want = previous.argmax(-1)
    ranking = F.one_hot(want, num_classes=prior.shape[-1]).bool()
    prev_gap = previous.gather(1, want[:, None])[:, 0] - previous.masked_fill(ranking, -1e4).amax(-1)
    new_gap = current.gather(1, want[:, None])[:, 0] - current.masked_fill(ranking, -1e4).amax(-1)
    protect = weight * ((teacher <= 0) & (legal.sum(-1) > 1))
    # Not a reward or a runtime gate; known supported changes remain free to cross.
    loss = _avg(F.relu(prev_gap.clamp(.005, .18) - new_gap), protect)
    mistakes = protect * (want != current.argmax(-1))
    return loss, mistakes.sum(), protect.sum()


def objective(model, reference, g, rows, device):
    b, z = _apply(model, g, rows, device)
    live = z["logits"].float()
    pi = masked_logp(live, b.legal_valid)
    w = torch.tensor([a.weight for a in rows], dtype=torch.float32, device=device)
    target_wdl = torch.tensor([a.target for a in rows], dtype=torch.float32, device=device)
    abs_v = z["wdl"].float().log_softmax(-1)
    with torch.no_grad():
        base = reference(g, b, use_rule_cache=True)["wdl"].float().log_softmax(-1)
    raw = torch.full_like(pi, -1e4)
    target = torch.zeros_like(pi)
    anchor = torch.tensor([a.anchor for a in rows], dtype=torch.float32, device=device)
    teacher = torch.tensor([a.teach for a in rows], dtype=torch.float32, device=device)
    for j, a in enumerate(rows):
        a_logits = torch.as_tensor(a.frame.old_logits, device=device)
        raw[j, :a_logits.numel()] = a_logits
        if a.soft is not None:
            u = torch.as_tensor(a.soft, device=device)
            if u.numel() != a_logits.numel():
                raise ValueError("soft target outside legal menu")
            target[j, :u.numel()] = u
    prior = masked_logp(raw, b.legal_valid)
    nll = _avg(-(target_wdl * abs_v).sum(-1), w)
    trust = _avg(((base - abs_v) * base.exp()).sum(-1), w)
    brier = _avg((abs_v.exp() - target_wdl).square().sum(-1), w)
    anchor_loss = _avg(((prior - pi) * prior.exp()).masked_fill(~b.legal_valid, 0).sum(-1), w * anchor)
    pi_loss = _avg((target * (target.clamp_min(1e-20).log() - pi)).sum(-1), w * teacher)
    rank, wrong, denom = rank_guard(raw, live, b.legal_valid, teacher, w)
    return nll, trust, brier, anchor_loss, pi_loss, rank, wrong, denom


@torch.no_grad()
def diagnostic(model, base, g, rows, device):
    model.eval()
    model.invalidate_rule_cache()
    sums, weights = np.zeros(5), np.zeros(5)
    wrong, denom = 0., 0.
    for j in range(0, len(rows), 16):
        q = rows[j:j+16]
        scores = [float(t) for t in objective(model, base, g, q, device)]
        episode = sum(a.weight for a in q)
        w = np.array([episode] * 3 + [sum(a.anchor*a.weight for a in q), sum(a.teach*a.weight for a in q)])
        sums += w * scores[:5]
        weights += w
        wrong += scores[6]
        denom += scores[7]
    if np.min(weights) <= 0 or denom <= 0:
        raise ValueError("insufficient protected diagnostics")
    keys = ("wdl_nll", "wdl_trust", "wdl_brier", "neutral_policy_kl", "teacher_policy_kl")
    return dict(zip(keys, (sums/weights).tolist()), unsupported_rank_flip=wrong/denom, weight_of_unsupported=denom)


def fit(out, jobs, rejected):
    p = _read(out/"plan.json")
    q = _read(rejected/"receipt.json")
    ck = rejected/"checkpoint/v9_symmetric_g001.pt"
    if (out.resolve() != out or out.parent != rejected.parent or rejected.name != "v9_campaign_108_scale_fit" or
        (out/"receipt.json").exists() or p["type"] != "protected-search-feedback/1" or p["source"] != WEIGHTS or
        p["rejected_comparison"] != sha(ck) or q["finished_checkpoint"] != p["rejected_comparison"] or
        p["sources"] != [sha(j/"receipt.json") for j in jobs] or not torch.cuda.is_available()):
        raise ValueError("fixed 108 training populations only; never input the independent gate")
    d = torch.device("cuda:0")
    resource_guard.configure(out,d)
    rows, quotes, _, cohorts, counts, (wave, proto) = sources(jobs)
    if sum(x["starts"] for x in cohorts) != 1200:
        raise ValueError("fixed controlled scope")
    train = [a for a in rows if not fold(a.game)]
    held = [a for i,a in enumerate(rows) if fold(a.game) and (a.teach>0 or a.cue.any() or i%3==0)]
    train_plan = [x for x in quotes if not fold(x.left.game)]
    torch.manual_seed(187874)
    base = origin(out.parent,d).eval().requires_grad_(False)
    m = from_frozen_actor(base,factorized=True)
    g = graph_for(wave,proto,m,d)
    previous, _ = load_checkpoint(ck,d)
    prior_108 = diagnostic(previous,base,g,held,d)
    del previous
    baseline = diagnostic(m,base,g,held,d)
    if prior_108["unsupported_rank_flip"] - baseline["unsupported_rank_flip"] < .045:
        write = dict(scope="fixed 1200 train origins/in-house held only",admitted=False,
                     reason="premise failed: excess raw-ranking drift is too small",
                     before=baseline,rejected_108=prior_108)
        _save_json(out/"receipt.json",write)
        return
    opt = torch.optim.AdamW(m.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.009)
    rng, rare = np.random.default_rng(p["seed"]), random.Random(p["seed"])
    by = {id(a.frame):a for a in train}
    batches = _build_adaptive_batches([a.frame for a in train],24,12288,rng)
    case = dict(plan=sha(out/"plan.json"),implementation=sha(Path(__file__)),total_steps=len(batches))
    _save_json(out/"public.json",dict(phase="rank-stable real self-play update",step=0,expected=len(batches),
               baseline=baseline,previous_108=prior_108))
    torch.manual_seed(p["seed"])
    for i,b in enumerate(batches):
        resource_guard.poll()
        m.train()
        m.invalidate_rule_cache()
        opt.zero_grad(set_to_none=True)
        v, trust, _, anchor, pi, rank, _, _ = objective(m,base,g,[by[id(t)]for t in b],d)
        loss = .30*v + 4*trust + .50*anchor + 1.8*pi + 1.25*rank
        if train_plan and i%9==0:
            _,gap,policy,_ = quote_terms(m,g,rare.sample(train_plan,min(3,len(train_plan))),d)
            loss = loss + .24*gap + .16*policy
        if not torch.isfinite(loss):
            raise ValueError("nonfinite objective")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(m.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        n=i+1
        if n==len(batches)//2:
            _save_recovery(out,m,opt,rare,d,case,baseline,n)
        if n%120==0:
            _save_json(out/"public.json",dict(phase="rank-stable real self-play update",step=n,expected=len(batches)))
    post = diagnostic(m,base,g,held,d)
    excess = prior_108["unsupported_rank_flip"] - baseline["unsupported_rank_flip"]
    ready = (post["unsupported_rank_flip"] <= baseline["unsupported_rank_flip"]+.65*excess and
        post["teacher_policy_kl"] < .86*baseline["teacher_policy_kl"] and
        post["wdl_nll"] <= baseline["wdl_nll"]+.007)
    output = out/"checkpoint/v9_symmetric_g001.pt"
    meta = dict(group="rank-stable-search",generation=1,parent_sha256=WEIGHTS,
        campaign_sha256=sha(out/"plan.json"),weights_sha256=weights_sha256(m),
        train=dict(steps=len(batches),goal="rank-stable-search-policy"),sources=cohorts)
    _commit_generation(output,m,opt,meta)
    final = dict(before=baseline,rejected_108=prior_108,after=post,eligible_for_natural_gate=ready,
                 update=meta,finished_checkpoint=sha(output),never_auto_promote=True,
                 no_independent_evaluation_data=True)
    _save_json(out/"receipt.json",final)
    _save_json(out/"public.json",dict(phase="rank-stable fit sealed",eligible=ready,steps=len(batches)))
    print(final,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--sources",type=Path,nargs="+",required=True)
    p.add_argument("--rejected",type=Path,required=True)
    n=p.parse_args()
    fit(n.out,n.sources,n.rejected)
