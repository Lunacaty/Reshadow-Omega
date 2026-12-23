"""Train-domain timing pairs under two compatible futures. No deployment intervention."""
from pathlib import Path
import argparse
import torch
from . import resource_guard
from .bridge_fit import actor,sha,read,write,ROSTER
from .paired_evidence import weights_sha256
from .train_v9 import load_checkpoint,_save_json
from .wave_client import run_v9_wave
import numpy as np
import gzip
from collections import Counter

# Never publish an outcome as a command or insert the output in observations.
# Columns 0:16 are same-action deltas, 16:26 are paired continuation deltas,
# 26/27 resolved phase outcome, 28 next decision present and 29 continuation cost.
def validate(table,n):
    if (table.shape!=(n,2,30) or not 2<=n<=32 or not np.isfinite(table).all()
            or not np.isin(table[:,:,26:28],(-2,0,1,2)).all()
            or not ((table[:,:,28]==1)==(table[:,:,27]==0)).all()
            or not np.isin(table[:,:,28],(0,1)).all() or (table[:,:,29]<0).any()
            or ((table[:,:,26]!=0)&(table[:,:,27]!=table[:,:,26])).any()
            or ((table[:,:,28]==0)&(table[:,:,16:26]!=0).any(-1)).any()):
        raise ValueError("invalid measured actions / missing continuation")

class Book:
    def __init__(self,path):
        self.f=gzip.open(Path(path)/"actions.v9.gz","xb",compresslevel=2)
        self.roots=[];self.c=Counter();self.seen=Counter()
    def __enter__(self):return self
    def __exit__(self,*a):self.f.close()
    def add(self,p,t,move,y,x):
        n=len(x[-1]);validate(y,n)
        self.seen[p,t]+=1
        if (p<0 or not 1<=t<=12 or self.seen[p,t]>2 or len(x)!=14 or len(x[6])!=n or
                not np.isfinite(x[-1]).all() or x[-1].argmax()!=move):
            raise ValueError("bad source menu")
        for arr in (*x,y):np.save(self.f,np.ascontiguousarray(arr),allow_pickle=False)
        self.roots.append([p,t,n,move])
        c=self.c
        c["menus"]+=1;c["moves"]+=n;c["compared"]+=n*(n-1)//2
        c["transitions"]+=int(y[:,:,29].sum())+2*n
        c["both_next"]+=int((y[:,:,28]==1).all(1).sum())
        c["same_post"]+=int((y[:,0,:16]==y[:,1,:16]).all(1).sum())
        c["varied"]+=int((y[1:,:,:16]!=y[:1,:,:16]).any())
        for k,col in (("immediate",26),("after_reply",27)):
            z=y[:,:,col];win=(z==2).all(1)
            c[k+"_win"]+=int(win.any())
            c[k+"_other_win"]+=int(win.any() and not win[move])
            c[k+"_disagree"]+=int((z[:,0]!=z[:,1]).sum())
            c[k+"_loss"]+=int((z==-2).all(1).any())
    def seal(self,r):
        c=r.cost["measured"]
        if (not self.f.closed or c["seen"]!=sum(c[k]for k in ("offered","large","unknown","invalid"))
                or len(self.roots)!=c["offered"] or any(p>=r.cost["complete_prefix"]for p,*_ in self.roots)
                or r.cost["total_engine_transitions"]<self.c["transitions"] or r.cost["fork_fallbacks"]):
            raise ValueError("missing condition / truncated recorder")
        return dict(measured=c,stats=dict(self.c))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True);ap.add_argument("--dll",type=Path,required=True)
    args=ap.parse_args();d=args.out.resolve();pl=read(d/"plan.json")
    if (d!=args.out or sha(args.dll)!=pl["engine"] or pl["intervention"]!="motion/1" or pl["budget"]!=0
            or pl["starts"]%272 or (d/"wave").exists()):raise ValueError("unbound trial")
    g=pl["generation"]
    p=d.parent/pl["campaign"]/("group_C/gen_%03d/v9_C_g%03d.pt"%(g,g))
    if p.resolve()!=p or p.parents[3]!=d.parent or sha(p)!=pl["weights"]:
        raise ValueError("wrong starting network")
    dev=torch.device("cuda:0");resource_guard.configure(d,dev)
    net,_=load_checkpoint(p,dev);net.eval().requires_grad_(False)
    opp=actor(d.parent,dev)
    if weights_sha256(net)!=pl["actor"]:raise ValueError("wrong owner")
    write(d/"public.json",dict(phase="estimate_options",parents=pl["starts"],generation=g))
    print("paired observed consequences only",pl["starts"],flush=True)
    with Book(d)as book:
        r,_=run_v9_wave(["dotnet",str(args.dll)],d/"wave",net,dev,opponent_model=opp,
        mode="natural",split="train",seed=pl["seed"],count=pl["starts"],lanes=pl["lanes"],workers=pl["workers"],
        solver_budget=pl["budget"],max_turn_span=0,measure_choices=book,k_schedule="1",
        version_tag=g,max_action_budget=12288,record_natural_steps=False,amp_bf16=False,
        engine_lock=d/"runtime_v9.json")
    proto=read(d/"wave/protocol.json")
    if (r.samples or proto["roster_sha256"]!=ROSTER or not proto["measure_choices"]
            or proto["maturity"] or proto["split"]!="train" or proto["seed_domain"]!=0):
        raise ValueError("not a training-only label study")
    model=read(d/"wave/models.json")["weights"]
    if model["student"]!=model["anchor"] or model["student"]!=pl["actor"] or r.cost["complete_prefix"]!=pl["starts"]:
        raise ValueError("invalid base")
    result=book.seal(r)
    write(d/"roots.json",book.roots)
    print("receipt",result,flush=True)
    write(d/"outcome.json",dict(**result,parents=pl["starts"],network=r.cost["actual_policy_rows"],
            engine=r.cost["total_engine_transitions"],seconds=r.elapsed_sec,
            receipt={k:sha(d/k)for k in ["plan.json","runtime_v9.json","wave/protocol.json",
                "actions.v9.gz","roots.json","wave/wave_accounting.json","wave/models.json"]}))
    _save_json(d/"public.json",dict(phase="done",parents=pl["starts"],generation=g))
if __name__=="__main__":main()
