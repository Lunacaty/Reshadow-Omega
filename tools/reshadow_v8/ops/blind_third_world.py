"""Can a consensus-tie admit a rare safe opportunity?

The third test world is chosen by the engine before any action. Exclude
all six of its prices from the proposal, then compare the two-world
decision to all six completed outcomes in the third world. No real game
label or actor parameter is changed here. Resample/group by opening.
"""
import argparse,json
import numpy as np
from pathlib import Path
from hashlib import sha256

def result(worlds,confirmed):
    # The original comparative test with n=2 simplifies to min(d)>0.006.
    base=worlds[:,:,:1]
    delta=worlds-base
    lower=delta.min(1)
    permitted=lower>.006
    for i in (3,5):
        for b in (1,i-1):
            allowed=(worlds[:,:,i]-worlds[:,:,b]).min(1)>.006
            permitted[:,i]&=~permitted[:,b]|allowed
    old=np.where(permitted,lower,0).argmax(1)
    # Nominate only an *entirely resolved* gain in a world with no
    # modeled harm in the other world, and only if baseline abstained.
    strict=confirmed&confirmed[:,:,:1]&(delta>=.5)
    dominant=(lower>=0)&strict.any(1)
    # Identical gain at both ends does not warrant the larger contract.
    score=np.where(dominant,delta.mean(1),0)
    replacement=np.where(old!=0,old,score.argmax(1))
    return old,replacement

def analyze(root):
    p=root/"after_play.npz"
    proof=json.loads((root/"summary.json").read_text())
    if json.loads((root/"protocol.json").read_text())["split"]!="train" or sha256(p.read_bytes()).hexdigest()!=proof["boundaries"]["labels"]:
        raise ValueError("not a sealed training input")
    with np.load(p,allow_pickle=False) as z:
        g=z["cohort"];truth=z["truth"];at=z["at_vote"];price=z["price"]
    # The same preselected index applies to all six hypotheses.
    hold=g[:,2]
    size=len(g);r=np.arange(size)
    other=(np.arange(3)[None,:]!=hold[:,None])
    value=price[other].reshape(size,2,6)
    proven=at[other].reshape(size,2,6)>=-1
    q=(truth+1)/2
    valid=(truth>=-1).all(1)&(value>=0).all((1,2))
    before,after=result(value,proven)
    diff=q[r,after]-q[r,before]
    use=(before!=after)&valid
    def stats(d,mask):
        total=np.bincount(g[mask,0]//2,weights=d[mask])
        return dict(queries=int(mask.sum()),unique_deals=int(len(np.unique(g[mask,0]//2))),
              gains=int((d[mask]>0).sum()),losses=int((d[mask]<0).sum()),
              net=float(d[mask].sum()),scale=float(np.sqrt(total@total)))
    benefit=stats(diff,use)
    old=stats(q[r,before]-q[:,0],valid&(before>0))
    plan=stats(q[r,g[:,3]]-q[:,0],valid&(g[:,3]>0))
    allows=(benefit["gains"]+benefit["losses"]>=20 and benefit["net"]>2*benefit["scale"])
    print(json.dumps(dict(held_world=int(valid.sum()),old_two=old,admitted=benefit,
        original_three_including_own=plan,consider_trial=allows)))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    analyze(p.parse_args().archive)
