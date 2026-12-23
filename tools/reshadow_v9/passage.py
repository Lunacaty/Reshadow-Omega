"""A predicted interval of public changes, never a program ID or a teacher input.

Only the current observation and reconstructed actor history enter the forward
pass. Prediction targets live in a separate loader. A legal permutation simply
permutes the choice forecasts. A shared intent can be revised on every menu.
"""
import torch
from torch import nn

WIDTH=32
class Passage(nn.Module):
    def __init__(self,d):
        super().__init__()
        self.anchor=nn.Sequential(nn.Linear(d*2,d),nn.LayerNorm(d),nn.SiLU(),nn.Linear(d,WIDTH))
        self.move=nn.Sequential(nn.Linear(d,d//2),nn.LayerNorm(d//2),nn.SiLU(),nn.Linear(d//2,WIDTH))
        self.read=nn.Linear(WIDTH,d,bias=False)
        self.bind=nn.Sequential(nn.Linear(d+WIDTH*3,d//2),nn.LayerNorm(d//2),nn.SiLU(),nn.Linear(d//2,1))
        nn.init.zeros_(self.bind[-1].weight)
        nn.init.zeros_(self.bind[-1].bias)
    def forward(self,logits,acts,state,memory,mask):
        z=self.anchor(torch.cat((state,memory),-1))
        intent=z[:,None].expand(-1,acts.shape[1],-1)
        predicted=intent+self.move(acts)
        p=intent.sigmoid()
        q=predicted.sigmoid()
        # Both the plan and the effects are uncertain. Learn whether to
        # pursue the plan, hedge or deviate; no hand-scored event preference.
        changes=self.bind(torch.cat((self.read(p)*acts,p,q,(q-p).square()),-1)).squeeze(-1)
        scores=(logits+changes.float()).masked_fill(~mask,-1e4)
        return scores,z.float(),predicted.float()
