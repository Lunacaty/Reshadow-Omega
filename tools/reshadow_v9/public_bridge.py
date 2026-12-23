"""V9 Bridge: a frozen actor + a small, selective policy correction.

No search, teacher, future outcome or private lane metadata is needed at deployment.
The proposer is learned *without* rewards. The independent gain heads predict the
paired terminal score difference vs. this exact frozen actor, not absolute WDL.
"""
from __future__ import annotations
import torch
from torch import nn
from torch.nn import functional as F

from .paired_evidence import weights_sha256

VERSION = "reshadow.v9.bridge/1"
MIN_GAIN = 0.04


def features(out, legal, valid):
    """Only public tensors. No sample, action labels, PID or outcome arguments."""
    with torch.autocast(device_type=legal.device.type, enabled=False):
        scores = out["logits"].float().masked_fill(~valid, -torch.inf)
        b = scores.argmax(1)
        rows = torch.arange(len(b), device=b.device)
        alt = valid & (torch.arange(scores.shape[1], device=b.device)[None] != b[:, None])
        ae = out["choices"].float()
        ctx = out["context"].float().unsqueeze(1)
        legal = legal.float()
        def diff(x):
            return x - x[rows,b][:,None]
        da = diff(ae)
        # Pairwise action contrast, public state interaction, menu and confidence.
        # No raw card identifier, archetype, or teacher program is available here.
        margin = diff(scores).nan_to_num(0.,0.,0.).clamp(-6.,0.)[...,None]
        value = out["value"].float().view(-1,1,1)
        relative = torch.cat((
            F.normalize(diff(legal), dim=-1), F.normalize(da, dim=-1),
            F.normalize(da * ctx, dim=-1), F.normalize(ae, dim=-1)*0.5,
            F.normalize(diff(legal) * (2*value-1), dim=-1) * (2*value-1).abs(),
            0.5 * margin, torch.ones_like(margin)*0.35,
        ), dim=-1)
        return relative.masked_fill(~alt[...,None],0.), b, alt


def intervene(x, b, alt, proposer, lift, threshold):
    """A candidate must be nominated consistently AND improve the actual game."""
    with torch.autocast(device_type=x.device.type, enabled=False):
        p = (x @ proposer.T).masked_fill(~alt[...,None], -torch.inf)
        proposal = p.mean(-1)
        a = proposal.argmax(-1)
        rows = torch.arange(len(b), device=b.device)
        agree = (p.argmax(1)==a[:,None]).all(-1)
        # Reject indistinguishable ties instead of exploiting a slot ordering.
        unique = ((proposal==proposal[rows,a,None]) & alt).sum(-1)==1
        z = x[rows,a] @ lift.T
        keep = (agree & unique & alt[rows,a] & (z.min(-1).values>0.) &
                (z.mean(-1)>=threshold) & (z.mean(-1)>z.std(-1,unbiased=False)))
        return torch.where(keep,a,b),a,agree,z


class Bridge(nn.Module):
    """Frozen policy at deployment, not a new value function or rollout policy."""
    def __init__(self, anchor, state):
        super().__init__()
        if state["version"]!=VERSION or state["anchor"]!=weights_sha256(anchor):
            raise ValueError("wrong frozen policy")
        self.anchor=anchor
        self.cfg,self.spec=anchor.cfg,anchor.spec
        for key in ("proposer","lift","threshold"):
            t=state[key]
            if not torch.isfinite(t).all():raise ValueError("non-finite bridge")
            self.register_buffer(key,t.detach().clone().float())
        expected=2*self.spec.legal_dim+3*self.cfg.state_dim+2
        if (self.proposer.ndim!=2 or self.proposer.shape!=self.lift.shape or
            self.proposer.shape[0]<2 or self.proposer.shape[1]!=expected or
            self.threshold.ndim or not 0.<float(self.threshold)<1.):
            raise ValueError("unrecognized bridge dimensions")

    def invalidate_rule_cache(self):
        self.anchor.invalidate_rule_cache()

    def forward(self, rule_graph, batch, use_rule_cache=False):
        out=self.anchor(rule_graph,batch,use_rule_cache=use_rule_cache,expose_actions=True)
        out["anchor_logits"]=out["logits"]
        if out["logits"].shape[1]>1:
            x,b,valid=features(out,batch.legal,batch.legal_valid)
            keep,_,_,_=intervene(x,b,valid,self.proposer,self.lift,self.threshold)
            # One bounded ranking change. Preserve every score on abstention.
            logits=out["logits"].clone()
            rows=torch.arange(len(b),device=b.device)
            logits[rows,keep]=logits[rows,b]+(keep!=b).float()*0.01
            out["logits"]=logits
        del out["choices"],out["context"]
        return out
