"""Uncensor late offers. No hidden data and no additional ballot per turn."""
import numpy as np
import torch
from wave import sha


class LaterOffer:
    def __init__(self, seed, active, n):
        self.active = active
        rng = np.random.default_rng(seed + 8491)
        # Each deal gets at most one real consultation. Wait for either
        # the first or the second turn with multiple eligible offers.
        self.skip = torch.as_tensor(rng.integers(0,2,n), device="cuda")
        self.last = torch.full((n,), -1, device="cuda", dtype=torch.long)
        self.within = torch.zeros_like(self.last)
        self.opportunities = torch.zeros_like(self.last)
        self.used = torch.zeros_like(self.last, dtype=torch.bool)
        self.when = torch.zeros_like(self.last)

    def filter(self, games, turns, proposal, real):
        idx = torch.where(proposal>=0)[0]
        if not len(idx):return proposal
        if not real[idx].all():raise ValueError("attempted a nested vote")
        j,t = games[idx],turns[idx]
        ordinal = torch.where(t==self.last[j],self.within[j]+1,1)
        self.last[j] = t
        self.within[j] = ordinal
        later = (ordinal==2) & ~self.used[j]
        choose = later & (self.opportunities[j]==self.skip[j])
        self.opportunities[j] += later.long()
        self.when[j[choose]] = t[choose]
        self.used[j] |= choose
        proposal[idx[~choose]] = -1
        return proposal

    def seal(self, root, counts):
        if not np.array_equal(counts,self.used.cpu().numpy().astype(int)):
            raise ValueError("incorrect consultation budget")
        when,skip,seen = (x.cpu().numpy()[self.active] for x in (self.when,self.skip,self.opportunities))
        if np.any((when>0)&(seen!=skip+1)):raise ValueError("unearned vote")
        path=root/"window.npz"
        np.savez_compressed(path,turn=when,skip=skip,opportunities=seen)
        return dict(file=sha(path),voted=int((when>0).sum()),without=int((when==0).sum()),
                    by_turn=np.bincount(when[when>0]).tolist())
