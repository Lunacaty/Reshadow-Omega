"""A real stage-3 disagreement plus negative controls for authorization and unseen futures."""
import sys
from pathlib import Path
import torch
from ..fallback_vote import tally,summarize
from ..vote_trial import ballot
from .test_v9_look import Marks

def main(dll,out):
    torch.set_num_threads(1)
    assert tally([1.]*20,[1.]*20,40,1)["decision"]=="student"
    assert tally([1.]*20,[-1.]*20,40,1)["decision"]=="legacy"
    assert tally([1.],[1.],10,1)["decision"]=="legacy"
    assert tally([1.]*20,[1.]*12+[None]*8,50,1)["decision"]=="legacy"
    assert tally([1.]*13+[None]*12,[1.]*25,25,1)["decision"]=="legacy"
    assert tally([1.,-1.]*12,[.5]*24,24,1)["decision"]=="legacy"
    cfg=dict(seed=223185441,starts=22,workers=1,lanes=5,span=2,budget=96,margin=.02)
    out.mkdir(exist_ok=False)
    m=Marks()
    r,_=ballot(dll,out,m,m,"cpu",cfg)
    p=summarize(r,cfg["starts"],1)
    assert p["pure"]["disputes"]>0 and p["symbol_attempts"]>0
    assert p["hypothetical"]>0 and p["kinds"].get("disputed")==len(r.samples)
    print("gate+fresh",p["kinds"],p["pure"]["disputes"],p["hypothetical"],flush=True)
    before=r.cost["ballot_kind"]
    before[r.samples[0].parent_id]=1
    try:summarize(r,cfg["starts"],1)
    except ValueError:return
    raise AssertionError("symbolic answers must never leak into fallback ballots")


if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
