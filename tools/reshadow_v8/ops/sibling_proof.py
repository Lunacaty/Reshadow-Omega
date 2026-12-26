"""R59: observe *alternative* ways to complete a discovered sequence.
Only after the actor has committed a move and updated its causal memory,
the native engine runs two hypothetical first actions with a common
starting projection and equal remaining budgets. A failure to prove is
a censored observation, never a ground truth loss.
"""
from pathlib import Path
import argparse,json
import numpy as np
from onpolicy_repair import PolicyCapture,run
from wave import sha

class Siblings(PolicyCapture):
    sibling_proof=True
    def __call__(self,step,h,slab,e,a):
        answer=super().__call__(step,h,slab,e,a)
        trial=(h[:,7]==1)&(h[:,4]>0)&(h[:,3]>1)&(self.pending[:,2]!=answer[:,0])
        if (trial&(~self.authorized[h[:,0]]|(h[:,8]!=0)|(self.side[h[:,0]]!=h[:,1]))).any():
            raise ValueError("wrong side for retrospective comparison")
        answer[trial,1]=self.pending[trial,2]
        return answer

    def training_data(self,root,games,control,active,seat):
        receipt=super().training_data(root,games,control,active,seat)
        with np.load(root/"public_interventions.npz",allow_pickle=False) as data:
            h=data["h"].astype(int);gain=data["gain"]
        audit={}
        for record in map(json.loads,(root/"arena/games.jsonl").open()):
            i=record["id"]
            marks=record.get("siblings") or []
            if (not self.authorized[i] and marks) or i in audit:
                raise ValueError("comparison outside trial")
            audit[i]=marks
        rows=np.zeros((len(h),8),np.int32)
        for index in np.flatnonzero((h[:,5]!=h[:,6])&(h[:,7]==1)):
            i=h[index,0]
            r=audit[i].pop(0)
            if len(r)!=8 or r[1]!=h[index,6] or r[2]!=h[index,5] or r[5]>24 or r[7]<3*((r[3]>0)+(r[4]>0)):
                raise ValueError("unmatched pair or wrong proof budget")
            rows[index]=r
        if any(audit.values()):raise ValueError("unconsumed comparisons")
        guided=rows[:,0]>0
        if not (guided==(h[:,5]!=h[:,6])).all():raise ValueError("missing intervention")
        finish=rows[:,3]>0
        backup=rows[:,4]>0
        category=finish.astype(int)+2*backup.astype(int)
        if (rows[:,3]<0).any() and not np.array_equal(rows[:,3]<0,rows[:,4]<0):
            raise ValueError("asymmetric unresolved comparison")
        category[rows[:,3]<0]=4
        groups=[]
        for code in range(5):
            w=guided&(category==code);k=w&(h[:,8]==0)
            delta=gain[h[k,0]//2]
            groups.append(dict(code=code,n=int(w.sum()),first=int(k.sum()),
                good=int((delta>0).sum()),bad=int((delta<0).sum()),net=float(delta.sum())))
        dst=root/"alternative.npz"
        np.savez_compressed(dst,rows=rows)
        receipt.update(comparisons=groups,extra_paths=int(rows[:,5].sum()),extra_nodes=int(rows[:,6].sum()),
                 paired=sha(dst),policy=sha(Path(__file__).with_name("onpolicy_repair.py")),
                 source=sha(__file__),schema="counterpart-after-commit-v1")
        return receipt

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("job","out","direct","bank","finish","candidate","cohort","correction"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--rivals",type=Path,nargs=3,required=True)
    for k in ("seed","count","generation","workers","lanes","budget"):p.add_argument("--"+k,type=int,required=True)
    p.add_argument("--mode",choices=("collect",),required=True)
    run(p.parse_args(),match=Siblings)
