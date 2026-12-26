"""Play learned interventions on fresh training starts and keep changed outcomes."""
import torch
from pathlib import Path
from frontier import collect, parser
from learn_interventions import load
from wave import sha, save


class Calibrate:
    def __init__(self,args):
        self.net,meta = load(args.student,"cuda")
        if meta["reference"]!=sha(args.init):
            raise ValueError("wrong frozen actor")
        self.branches=args.branches
        self.cutoffs=torch.as_tensor(args.cutoffs,device="cuda")
        if len(args.cutoffs)!=self.branches-1:
            raise ValueError("one cutoff per candidate")

    def __call__(self,q,g,x,legal,ep,pad,logits,c,base):
        arm=(q[:,0].long()%self.branches)
        s=self.net(g,x,legal,ep,pad,base)
        s=s.scatter(1,base[:,None],self.cutoffs[(arm-1).clamp_min(0),None])
        return s.argmax(-1)


if __name__=="__main__":
    p=parser()
    p.add_argument("--student",type=Path,required=True)
    p.add_argument("--cutoffs",type=float,nargs="+",default=[0,1.5,3,5])
    args=p.parse_args()
    save(args.job/"deployed.json",dict(model=sha(args.student),cutoffs=args.cutoffs))
    collect(args,Calibrate(args))
