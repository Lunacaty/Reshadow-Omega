"""Inject one search-free execution policy on both sides of the planning fork.

This is a *policy*, not a terminal checker: it has no access to search
actions or the opponent's cards, and is run identically in all three
hypothetical worlds, the clean sibling, and the live planner.
"""
from pathlib import Path
import torch
from finish_sequence import Finish,decode
from public_bundle import load,mount
from wave import sha

class SharedClosing:
    def __init__(self,c,program):
        if not (program is not None and c.harvest and c.merge and c.lines==0 and not c.teach_finish
                and c.generation==6 and bool(c.test)!=bool(c.learn_live)
                and not c.evidence and not c.credit and not c.compare):
            raise ValueError("disjoint self-play training or pure held-out test required")
        seq=load(c.sequence,"cuda");d=load(c.program,"cpu")
        if (seq["kind"]!="terminal-suffix-1" or seq["base"]!=d["provenance"]["init"] or
            seq["source"]!=sha(Path(__file__).with_name("finish_sequence.py"))):
            raise ValueError("sequence mismatch")
        self.net=mount(Finish(seq["width"]).cuda(),seq["state"])
        self.seen=torch.zeros((2,3),dtype=torch.long,device="cuda")
    @torch.inference_mode()
    def apply(self,g,x,y,context,ep,pad,scores,stage,real):
        active=torch.zeros_like(real)
        if stage is None:return active
        i=stage[0]
        original=scores[i].float()
        win,_,_,merit,_,_=decode(self.net,g[i],x[i],y[i],context[i],ep[i],pad[i],original)
        claim=merit>=.35
        prior=original.argmax(1)
        edit=claim&(win!=prior)
        # Keep all original scores and gaps on unmodified choices. For a
        # changed choice the gate supplies an unambiguous new top rank.
        scores[i[edit],win[edit]]=(original.amax(1)[edit]+.125).to(scores.dtype)
        active[i]=claim
        for row,mask in enumerate((real[i],~real[i])):
            self.seen[row]+=torch.stack((mask.sum(),(mask&claim).sum(),(mask&edit).sum()))
        return active
    def seal(self):
        actual,shadow=self.seen.cpu().tolist()
        return dict(live=actual,imagined=shadow,columns=["seen","enabled","edited"],
          opening="G81",solver=0,threshold=.35,all_branches=True)
