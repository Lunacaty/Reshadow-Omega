"""Independent deployment of the public option path, no planner."""
from pathlib import Path
import torch
from option_memory import OptionMemory,DEPTH,VERSION
from wave import sha

class PublicChooser:
    def __init__(self,c,n):
        q=torch.load(c.option,map_location="cuda",weights_only=True)
        if (q["kind"]!=VERSION or q["init"]!=sha(c.init)
              or q["source"]!=sha(Path(__file__).with_name("option_memory.py"))
              or q["loader"]!=sha(Path(__file__).with_name("mentor_actor.py"))):
            raise ValueError("unmatched policy")
        self.model=OptionMemory(q["context"],q["width"]).cuda().eval()
        self.model.load_state_dict(q["state"])
        self.history=torch.zeros((n,DEPTH,16+172+1),dtype=torch.float16,device="cuda")
        self.cut=q["stats"]["threshold"]
        self.consulted=0

    def decide(self,key,ctx,y,pad,g,x,ep,score,base):
        # One private rolling buffer per own physical game. Exactly the
        # same event representation as training, including skipped singletons.
        def pack(z):return z.half().float()
        action,gate,_,_,_=self.model(pack(ctx),pack(y),pad,pack(g),pack(x),ep,pack(score),
                                      base,self.history[key].float())
        choice=torch.where(gate>=self.cut,action.argmax(1),base)
        record=torch.cat((g,y[torch.arange(len(base),device=g.device),choice],
                         torch.ones_like(g[:,:1])),1).half()
        recent=self.history[key,1:]
        self.history[key,:-1]=recent
        self.history[key,-1]=record
        self.consulted+=len(key)
        return choice

