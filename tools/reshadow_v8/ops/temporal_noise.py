"""Coherence probe on natural training cells. No payoff/identity-dependent direction.
Inputs to the actor are its own visible slots, public clock, legal menu, and
private independent noise. The scalar winner vector is read only after action.
"""
import torch

class TemporalNoise:
    def __init__(self,mode,players,seed,device):
        if mode not in ("step","pivot","session","turn"):raise ValueError("temporal mode")
        self.mode=mode
        self.gen=torch.Generator(device=device).manual_seed(seed+1001297)
        self.device=device
        self.base=torch.randn(players,172,generator=self.gen,device=device)
        self.pivot=torch.randint(1,13,(players,),generator=self.gen,device=device)
        self.last=torch.full((players,),-1,dtype=torch.int64,device=device)

    def __call__(self,key,turn):
        if self.mode=="session":return self.base[key]
        if self.mode=="pivot":
            sign=torch.where(turn>=self.pivot[key],-1.,1.)
            return self.base[key]*sign[:,None]
        sample=torch.randn(len(key),172,generator=self.gen,device=self.device)
        if self.mode=="step":return sample
        refresh=self.last[key]!=turn
        result=torch.where(refresh[:,None],sample,self.base[key])
        self.last[key]=turn.long()
        self.base[key]=result
        return result

def perturb(legal,eps):
    # The normalised vector gives an unbiased unit-variance perturbation to
    # each non-empty legal feature vector, independent of the number of choices.
    return (legal*eps[:,None,:]).sum(-1)/legal.square().sum(-1).sqrt().clamp(min=1)

