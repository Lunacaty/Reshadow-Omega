"""C2: choose an executable plan from the two actions and three continuations.

All training observations precede the offer. The real continuation determines
whether a commitment ever intervened, and which actions it displaced over
the following turns. No action from a sampled world is a feature or target.
"""
from pathlib import Path
import argparse
import json
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from finish_sequence import anonymous, block
from program_optim import read_intake
from program_student import CAPSULE, EVENT, aggregate, token
from wave import save, sha, V8RuleBank, ROSTER

HERE = Path(__file__).resolve().parent
VERSION = "public-commitment-v1"


def features(g, actor, x, y, extra, ep, pad, logits, pair):
    """Shared between roll-in and optimizer. No offer outcome or clock."""
    e = x.size(1)
    rows = torch.arange(len(g), device=g.device)[:, None]
    objects = torch.cat((x[..., :17], x[..., 18:], extra[:, :e]), -1)
    menu = torch.cat((anonymous(y), extra[:, e:]), -1)
    scores = logits.float().masked_fill(pad, -1e4)
    odds = torch.stack(((scores - scores.amax(1, keepdim=True)).clamp(-8, 0) / 4,
                        scores.softmax(1)), -1)
    pair_inputs = torch.cat((menu[rows, pair], odds[rows, pair]), -1)
    pointers = (y[rows, pair, 12:14] * 32).round().long().clamp(0, e)
    fields = (g[:, :15], actor, objects, pair_inputs, menu.masked_fill(pad[..., None], 0).sum(1)
              / (~pad).sum(1, keepdim=True).clamp_min(1))
    return (*(v.half().float() for v in fields), ep, pointers)


class CommitNet(nn.Module):
    def __init__(self, width):
        super().__init__()
        d = width
        self.actor = nn.LayerNorm(192)
        self.scene = block(15 + 192 + 190, d)
        self.pieces = block(75, d)
        self.offer = block(192, d)
        self.query = block(4*d, d)
        self.context = block(5*d, d)
        self.join = block(4*d, d)
        self.gate = nn.Sequential(nn.LayerNorm(d), nn.SiLU(), nn.Dropout(.16), nn.Linear(d, 1))
        self.plan = nn.Sequential(nn.LayerNorm(d), nn.SiLU(), nn.Dropout(.16), nn.Linear(d, 5))
        self.change = nn.Linear(d, 3 * EVENT)
        self.when = nn.Linear(d, 3)

    def forward(self, g, actor, objects, pair, menu, mask, pointers):
        state = self.scene(torch.cat((g, self.actor(actor), menu), 1))
        items = self.pieces(objects)
        rows = torch.arange(len(g), device=g.device)[:, None, None]
        targets = F.pad(items.masked_fill(mask[..., None], 0), (0, 0, 1, 0))[rows, pointers]
        query = self.query(torch.cat((self.offer(pair), targets.flatten(2),
                                       state[:, None].expand(-1, 2, -1)), -1))
        att = (query @ items.transpose(1, 2)) / math.sqrt(items.size(-1))
        weight = att.masked_fill(mask[:, None], -1e4).softmax(-1)
        view = weight @ items.masked_fill(mask[..., None], 0)
        context = self.context(torch.cat((state, *aggregate(items, mask), view.flatten(1)), 1))
        a, b = query.unbind(1)
        h = self.join(torch.cat((context, a, b - a, context * (b - a)), 1))
        return self.gate(h).flatten().float(), self.plan(h).float(), self.change(h).float(), self.when(h).float()


def episode_labels(z):
    h = z["h"]
    roots = np.flatnonzero(h[:, 7])
    offers = {(int(h[i, 0]), int(h[i, 1])): k for k, i in enumerate(roots)}
    if len(offers) != len(roots) or not z["teacher"][roots].all():
        raise ValueError("ambiguous program")
    program = z["ballot"][roots, 0].astype(int)
    if not np.array_equal(program % 2, z["change"][roots].astype(int)):
        raise ValueError("first move mismatch")
    event = np.zeros((len(roots), 3, EVENT), dtype="f")
    count = np.zeros((len(roots), 3), dtype="f")
    changed = np.flatnonzero(z["change"])
    owner = np.array([offers[(int(h[i, 0]), int(h[i, 1 if h[i, 7] else 9]))] for i in changed])
    age = h[changed, 1] - h[roots[owner], 1]
    if np.any((age < 0) | (age > 2)) or np.any(program[owner] == 0):
        raise ValueError("invalid program attribution")
    off = h[:, 3].cumsum() - h[:, 3]
    def action(idx):
        at = off[changed] + idx[changed]
        return token(torch.from_numpy(z["y"][at]).float(), torch.from_numpy(z["ye"][at]).float()).numpy()
    np.add.at(event, (owner, age), action(z["actual"]) - action(h[:, 4]))
    np.add.at(count, (owner, age), 1)
    event /= np.sqrt(count.clip(min=1))[..., None]
    # A reservation with no change in the actual prefix has no observed
    # action target. Never promote such a sample as an intervention.
    label = np.where(count.sum(1) > 0, program, 0)
    first = np.zeros(len(roots), bool)
    first[owner[z["first"][changed]]] = True
    delta = z["credit"][roots] * first
    return roots, label, delta, event.reshape(len(roots), -1), (count > 0).astype("f")


def data(paths, bank):
    batches, records = [], []
    source = sha(HERE / "program_student.py")
    for path in paths:
        z, rec = read_intake(path, bank, source, 1000)
        r, labels, delta, change, when = episode_labels(z)
        h = z["h"]
        # Split on opening BEFORE sampling any of the offers of that deal.
        split = np.random.default_rng(rec["seed"] + 121).permutation(rec["roots"]) % 5 == 0
        hold = split[h[r, 0] // 2]
        rec.update(queries=len(r), effective=int((labels > 0).sum()), held=int(hold.sum()))
        records.append(rec)
        print("SOURCE", rec, flush=True)
        def ragged(col, keys):
            lens = h[:, col]
            base = (lens.cumsum() - lens)[r]
            seq = np.arange(lens[r].max())[None]
            mask = seq >= lens[r, None]
            idx = np.where(mask, 0, base[:, None] + seq)
            return [torch.from_numpy(z[key][idx]).float() for key in keys] + [torch.from_numpy(mask)]
        x, xe, ep = ragged(2, ("x", "xe"))
        y, ye, scores, pad = ragged(3, ("y", "ye", "p"))
        raw = features(torch.from_numpy(z["g"][r]), torch.from_numpy(z["a"][r]),
                       x, y, torch.cat((xe, ye), 1), ep, pad, scores,
                       torch.from_numpy(h[r][:, [4, 6]]).long())
        batches.append((*raw, torch.from_numpy(labels), torch.from_numpy(delta),
                        torch.from_numpy(change), torch.from_numpy(when), torch.from_numpy(hold)))
        del z, x, xe, y, ye, scores, pad
    if len(set(q["hash"] for q in records)) != len(records):
        raise ValueError("duplicate source")
    e = max(b[2].shape[1] for b in batches)
    def pad_entities(i, v):
        if i == 2:
            return F.pad(v, (0, 0, 0, e - v.size(1)))
        if i == 5:
            return F.pad(v, (0, e - v.size(1)), value=True)
        return v
    merged = [torch.cat([pad_entities(i, v) for v in group]).cuda()
              for i, group in enumerate(zip(*batches))]
    return merged[:7], merged[7:], records


def objective(out, target):
    logit, plan, event, when = out
    label, edge, change, timing = target
    active = label > 0
    # The paired final result gives the first intervention extra or less
    # weight. Later commitments learn the played policy with no invented
    # counterfactual. The action and duration form one joint distribution.
    gate = F.binary_cross_entropy_with_logits(logit, active.float(), reduction="none")
    decision = F.cross_entropy(plan, (label - 1).clamp_min(0), reduction="none")
    phase = F.binary_cross_entropy_with_logits(when, timing, reduction="none").mean(1)
    effect = F.smooth_l1_loss(event, change, beta=.18, reduction="none").mean(1)
    return ((1 + .8 * edge) * (gate + active * decision + .4 * phase + active * effect)).mean()


def forecast(nets, inputs):
    p, q = [], []
    for model in nets:
        gate, plan, _, _ = model(*inputs)
        p.append(gate.sigmoid())
        q.append(plan.softmax(1) * p[-1][:, None])
    return torch.stack(p).mean(0), torch.stack(q).mean(0)


def choose(p, q, cut):
    return torch.where(p >= cut, q.argmax(1) + 1, 0)


def train(c):
    torch.manual_seed(c.seed)
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("high")
    c.out.mkdir()
    bank = V8RuleBank.from_json(c.bank)
    inputs, aux, records = data(c.inputs, bank)
    hold = aux.pop()
    fit, cal = [torch.where(part)[0] for part in (~hold, hold)]
    nets = []
    spec = dict(version=VERSION, width=c.width, seed=c.seed, steps=c.steps, members=c.members,
                policy=CAPSULE, rules=bank.rules_hash, roster=ROSTER, inputs=records,
                source=sha(__file__), split="train only, grouped calibration by physical deal",
                acceptance="match observed intervention frequency on withheld training deals")
    save(c.out / "protocol.json", spec)
    for i in range(c.members):
        model = CommitNet(c.width).cuda()
        opt = torch.optim.AdamW(model.parameters(), lr=.0006, weight_decay=.025, fused=True)
        for k in range(c.steps):
            ids = fit[torch.randint(len(fit), (192,), device=fit.device)]
            opt.param_groups[0]["lr"] = .0006 * min(1., (k+1)/24.) * (.58+.42*math.cos(math.pi*k/c.steps))
            opt.zero_grad(set_to_none=True)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                loss = objective(model(*(x[ids] for x in inputs)), [y[ids] for y in aux])
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
            opt.step()
        nets.append(model.eval())
        print("FIT", i+1, c.steps, float(loss.detach()), flush=True)
    with torch.inference_mode():
        p, q = forecast(nets, [x[cal] for x in inputs])
        label = aux[0][cal]
        yes = label > 0
        cut = float(p.topk(int(yes.sum())).values[-1])
        predicted = choose(p, q, cut)
        stats = dict(queries=len(cal), effective=int(yes.sum()), fired=int((predicted>0).sum()),
                     relevant=int(((predicted>0)&yes).sum()), exact=int(((predicted==label)&yes).sum()),
                     first_odd=int(((predicted%2==1)&(label%2==1)).sum()),
                     histogram=predicted.bincount(minlength=6).tolist(),
                     truth=label.bincount(minlength=6).tolist())
    payload = dict(spec=spec, weights=[m.state_dict() for m in nets], cut=cut)
    torch.save(payload, c.out / "selector.pt")
    result = dict(**spec, cut=cut, calibration=stats, sha=sha(c.out / "selector.pt"))
    save(c.out / "summary.json", result)
    print("SEALED", cut, stats, result["sha"], flush=True)


class DirectProgram:
    def __init__(self, path, bank):
        model = torch.load(path, map_location="cuda", weights_only=True)
        s = model["spec"]
        if (s["policy"] != CAPSULE or s["rules"] != bank.rules_hash or s["version"] != VERSION
                or s["roster"] != ROSTER or s["source"] != sha(__file__)):
            raise ValueError("incompatible selector")
        self.cut = model["cut"]
        self.models = []
        for state in model["weights"]:
            member = CommitNet(s["width"]).cuda()
            member.load_state_dict(state)
            self.models.append(member.eval())

    def __call__(self, *args):
        return choose(*forecast(self.models, features(*args)), self.cut)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--bank", type=Path, required=True)
    p.add_argument("--inputs", type=Path, nargs="+", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--members", type=int, default=3)
    p.add_argument("--steps", type=int, default=330)
    p.add_argument("--width", type=int, default=112)
    train(p.parse_args())
