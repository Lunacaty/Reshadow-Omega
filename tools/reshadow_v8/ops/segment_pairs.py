"""Randomized multi-turn interventions, followed by whole-segment terminal preferences.

On a training deal, arm A plays the frozen actor. Arm B changes one seat during
a preselected window. A balanced randomized control redraws the priority vector
every decision. Outcomes, deal IDs and group priorities never enter the student.
"""
import numpy as np
import torch
import torch.nn.functional as F


class Segments:
    def __init__(self, games, seed, device):
        pairs = games // 2
        rng = np.random.default_rng(seed + 293743)
        self.start = torch.as_tensor(rng.integers(1, 7, pairs), device=device)
        self.stop = self.start + torch.as_tensor(rng.integers(2, 5, pairs), device=device)
        self.fixed = torch.as_tensor(rng.permutation(pairs) % 2 == 0, device=device)
        self.generator = torch.Generator(device=device).manual_seed(seed + 95171)
        self.rank = torch.rand(pairs, 9, generator=self.generator, device=device)

    def choose(self, q, legal, pad, logits, focal):
        gid, seat, turn = q[:, 0].long(), q[:, 1], q[:, 4]
        pair = gid // 2
        active = (seat == focal[pair]) & (turn >= self.start[pair]) & (turn < self.stop[pair])
        # Each present family has the same chance to rank first, independent
        # of how many targets/material sets that family offers.
        fresh = torch.rand(len(q), 9, device=q.device, generator=self.generator)
        rank = torch.where(self.fixed[pair, None], self.rank[pair], fresh)
        family = torch.where(legal[:, :, 0] < 0, 8, legal[:, :, :8].argmax(-1))
        priority = rank.gather(1, family).masked_fill(pad, -1)
        top = priority == priority.max(1, keepdim=True).values
        # Subchoices remain stochastic, including single-family prompts.
        u = torch.rand(logits.shape, device=q.device, generator=self.generator).clamp_min(1e-7)
        sample = (logits / 1.5 - (-u.log()).log()).masked_fill(~top | pad, -torch.inf).argmax(-1)
        greedy = logits.masked_fill(pad, -torch.inf).argmax(-1)
        intervene = torch.rand(len(q), device=q.device, generator=self.generator) < .38
        return torch.where(active & (gid % 2 == 1) & intervene, sample, greedy), active

    def report(self, winners, focal, live):
        seat = focal.cpu().numpy()
        fixed = self.fixed.cpu().numpy()
        score = np.where(winners == -2, 0, np.where(winners == np.repeat(seat, 2), 1, -1))
        delta = score[1::2] - score[0::2]
        return {name: dict(n=int(mask.sum()), better=int((mask & (delta > 0)).sum()),
                           worse=int((mask & (delta < 0)).sum()), rescued=int((mask & (delta == 2)).sum()))
                for name, mask in (("persistent", live & fixed), ("redraw", live & ~fixed))}


def paired_loss(log_ratio, arm, pair, returns, pairs):
    """Each observed win reversal casts a single vote, regardless of sequence length."""
    address = 2 * pair + arm
    count = torch.bincount(address, minlength=2*pairs).clamp_min(1)
    def mean(x):
        return (x.new_zeros(2*pairs).scatter_add_(0, address, x) / count).view(pairs, 2)
    score = mean(log_ratio)
    target = mean(returns)
    sign = (target[:, 1] - target[:, 0]).sign()
    gap = score[:, 1] - score[:, 0]
    return F.softplus(-2 * sign * gap).mean()


def learn(net, optimizer, data, cfg, seed):
    """Fit preferences on the unperturbed policy, never imitate the exploratory mixture."""
    device = data["idx"].device
    ids = data["idx"].cpu().numpy()
    games = data["game"][ids]
    targets = data["target"][data["idx"]].cpu().numpy()
    rows = {}
    for i, game, target in zip(ids, games, targets):
        rows.setdefault(game // 2, [[], []])[game % 2].append((int(i), target))
    groups = []
    for a, b in rows.values():
        if not a or not b:
            raise ValueError("incomplete paired segment")
        if a[0][1] != b[0][1]:
            groups.append([x[0] for x in a + b])
    if not groups:
        raise ValueError("no outcome-changing segments")
    sizes = data["n"].cpu().numpy()
    rng = np.random.default_rng(seed)
    params = [p for group in optimizer.param_groups for p in group["params"]]
    stats = []
    maxerror = 0.
    halt = None
    for epoch in range(cfg.passes):
        rng.shuffle(groups)
        # One update per complete pass. Large menus may require separate
        # forward passes, but no early minibatch can silence later reversals.
        optimizer.zero_grad(set_to_none=True)
        mean_pref = mean_drift = 0.
        for start in range(0, len(groups), cfg.batch):
            batch = groups[start:start + cfg.batch]
            loc = np.array([i for row in batch for i in row], dtype=np.int64)
            ix = torch.as_tensor(loc, device=device)
            arm = torch.as_tensor(data["game"][loc] % 2, device=device)
            pair = torch.repeat_interleave(torch.arange(len(batch), device=device),
                                           torch.tensor(list(map(len, batch)), device=device))
            # Bucket by menu width before assembling the sequence-level objective.
            parts, positions = [], []
            buckets = np.ceil(np.log2(sizes[loc])).astype(int)
            for bucket in np.unique(buckets):
                pos = torch.as_tensor(np.flatnonzero(buckets == bucket), device=device)
                sel = ix[pos]
                j = torch.arange(2**int(bucket), device=device)[None, :]
                pad = j >= data["n"][sel, None]
                at = data["offsets"][sel, None] + j.masked_fill(pad, 0)
                logits = net.public_actions(data["context"][sel], data["legal"][at], legal_pad_mask=pad,
                    with_pairs=False, global_vec=data["obs"][sel], entity_feats=data["ent"][sel],
                    entity_pad_mask=data["epad"][sel])[0]
                lp = F.log_softmax(logits.masked_fill(pad, -torch.inf), -1)
                parts.append(lp.gather(1, data["act"][sel, None]).squeeze(1))
                positions.append(pos)
            chosen = torch.cat(parts)[torch.cat(positions).argsort()]
            diff = chosen - data["old"][ix]
            if epoch == 0:
                maxerror = max(maxerror, float(diff.detach().abs().max()))
                if maxerror > .006:
                    raise ValueError("reference policy mismatch")
            # Penalize large changes on the sampled decisions. This is a local
            # reference penalty, not an estimated KL under the perturbed policy.
            drift = diff.square().mean()
            pref = paired_loss(diff, arm, pair, data["target"][ix], len(batch))
            weight = len(batch) / len(groups)
            loss = weight * (pref + .2 * drift)
            if not torch.isfinite(loss):
                raise FloatingPointError("preference loss")
            loss.backward()
            mean_pref += weight * float(pref.detach())
            mean_drift += weight * float(drift.detach())
        if mean_drift > .16 and stats:
            optimizer.zero_grad(set_to_none=True)
            halt = "reference drift"
            break
        norm = torch.nn.utils.clip_grad_norm_(params, 1., error_if_nonfinite=True)
        optimizer.step()
        stats.append((mean_pref, mean_drift, float(norm)))
    loss, drift, grad = np.mean(stats, axis=0)
    return dict(loss=float(loss), reference_msd=float(drift), grad_norm=float(grad), steps=data["steps"],
                nonforced=len(ids), pairs=len(groups), updates=len(stats), stop=halt,
                max_logprob_error=maxerror, critic="unchanged", behavior_change=data["behavior_change"])
