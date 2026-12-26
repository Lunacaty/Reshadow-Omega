"""One common ticket per physical deal, drawn before the first move.

Two copies of the same actor see the same prefixes. At one eligible offer
one plays the nominated program and one declines it. They then independently
resume the frozen controller. Neither policy can inspect the other game.
"""
from pathlib import Path
import numpy as np
import torch
from commit_policy import DirectProgram, features, forecast
from wave import sha


class Intervention(DirectProgram):
    def __init__(self, path, bank, active, seed):
        super().__init__(path, bank)
        n = len(active)
        self.active = active
        self.enabled = torch.zeros(n*2, dtype=torch.bool, device="cuda")
        self.enabled[torch.as_tensor(active, device="cuda")] = True
        rng = np.random.default_rng(seed+98031)
        # Three quarters probe an actual endorsement after a varying prefix.
        # The remaining deals probe the best non-default plan at a fixed offer.
        self.index = torch.as_tensor(rng.integers(0, 5, n), device="cuda")
        self.force = torch.as_tensor(rng.random(n) < .25, device="cuda")
        self.ordinal = torch.zeros(n*2, dtype=torch.long, device="cuda")
        self.done = torch.zeros_like(self.enabled)
        self.records = []

    def intervene(self, games, turn, *args):
        packet = features(*args)
        prob, joint = forecast(self.models, packet)
        program = joint.argmax(1) + 1
        fire = prob >= self.cut
        deal = games//2
        step = self.ordinal[games]
        probe = (~self.done[games]) & (step >= self.index[deal]) & (fire | self.force[deal])
        self.ordinal[games] += 1
        self.done[games] |= probe
        move = torch.where(probe, torch.where(self.enabled[games], program, 0),
                           torch.where(fire, program, 0))
        i = torch.where(probe)[0]
        if len(i):
            meta = torch.stack((games, step, turn, program, move, fire.long(), self.force[deal].long()), 1)
            features0 = [x[i].clone() for x in packet]
            self.records.append((meta[i], features0, torch.cat((prob[:,None],joint),1)[i]))
        return move

    def seal(self, root, raw, tape, delta):
        torch.save({"records":[(r[0].cpu(),[x.cpu() for x in r[1]],r[2].cpu()) for r in self.records],
                    "active":torch.as_tensor(self.active),"delta":torch.as_tensor(delta)},
                   Path(root)/"decisions.pt")
        h = torch.cat([r[0] for r in self.records]).cpu().numpy()
        pos = np.full(len(raw), -1, int)
        pos[h[:,0]] = np.arange(len(h))
        if len(set(h[:,0])) != len(h) or np.any((pos[::2]>=0) != (pos[1::2]>=0)):
            raise ValueError("unpaired intervention")
        used = pos[self.active] >= 0
        a = self.active[used]
        m, n = pos[a], pos[a^1]
        if (np.any(h[m,4] != h[m,3]) or np.any(h[n,4] != 0) or
                not np.array_equal(h[m,1:4],h[n,1:4])):
            raise ValueError("changed ticket")
        # The paired actual actions, menu and controller states must coincide
        # up to the choice. All later discrepancies belong to its effect.
        traces = [[] for _ in raw]
        for j,t,b,p,k,*_ in tape:
            traces[j].append((int(t),int(b),int(p),int(k)))
        def prefix(j, offer):
            seen = -1
            for i, row in enumerate(traces[j]):
                if row[3] >= 8192:
                    seen += 1
                    if seen == offer:
                        return traces[j][:i]+[(*row[:3],row[3]&4095)]
            raise ValueError("unseen offer")
        for key, k in zip(a, h[m,1]):
            if prefix(key,k) != prefix(key^1,k):
                raise ValueError("prefix drift")
            left = raw[key]["ballot"]["commits"][k]
            right = raw[key^1]["ballot"]["commits"][k]
            if any(left[v]!=right[v] for v in ("turn","step","initial","alternative")):
                raise ValueError("different legal pair")
        max_e = max(r[1][2].size(1) for r in self.records)
        output = {}
        keys = ("scene","actor","entities","pair","menu","mask","pointers")
        for i,key in enumerate(keys):
            def pad(x):
                if i==2:return torch.nn.functional.pad(x,(0,0,0,max_e-x.size(1)))
                if i==5:return torch.nn.functional.pad(x,(0,max_e-x.size(1)),value=True)
                return x
            col = torch.cat([pad(r[1][i]) for r in self.records]).cpu().numpy()
            if key in ("scene","entities","mask","pointers") and not np.array_equal(col[m],col[n]):
                raise ValueError("different offer inputs " + key)
            if key in ("actor","menu","pair") and not np.allclose(col[m],col[n],rtol=.003,atol=.003):
                raise ValueError("input drift " + key)
            output[key] = col[m]
        pred = torch.cat([r[2] for r in self.records]).cpu().numpy()[m]
        data = Path(root)/"interventions.npz"
        np.savez_compressed(data, **output, prediction=pred, metadata=h[m], delta=delta[used])
        summary = []
        for program in range(1,6):
            ix = h[m,3] == program
            result = delta[used][ix]
            summary.append(dict(program=program, n=int(ix.sum()), better=int((result>0).sum()),
                                worse=int((result<0).sum()), net=float(result.sum())))
        return used,dict(offers=len(a), digest=sha(data), groups=summary, endorsed=int(h[m,5].sum()))
