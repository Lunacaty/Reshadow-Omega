"""Train to reproduce known legal same-turn completions in one bare network.
A positive is an observed winning continuation, not a handcrafted preference
for a card. Retain the rest of the policy without punishing equivalent
validated winners. Full-game paired val is separate from menu diagnostics.
"""
from collections import Counter
from pathlib import Path
import argparse,gc,time
import numpy as np
import torch
import torch.nn.functional as F
from . import resource_guard
from .bridge_fit import graph_for,read,sha,write,ROSTER
from .bridge_trial import report
from .episode_course import ACTOR,WEIGHTS,origin
from .paired_evidence import weights_sha256
from .terminal_book import BANKS,build
from .train_v9 import _build_adaptive_batches,_commit_generation,_resume_generation,_save_json,load_checkpoint
from .wave_client import collate_samples_to_batch,run_v9_wave

def optimizer(m,p):
    return torch.optim.AdamW(m.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.008)

def objective(net,g,z,d,batch):
    b=collate_samples_to_batch(z,device=d,spec=net.spec)
    y=net(g,b,use_rule_cache=False)["logits"].float()
    mask=b.legal_valid
    win=torch.zeros_like(mask)
    rows=[i for i,s in enumerate(z)if s.wins]
    target=torch.as_tensor(rows,device=d,dtype=torch.long)
    if rows:
        raw=[(i,j)for i in rows for j in z[i].wins]
        ii,jj=zip(*raw)
        win[torch.as_tensor(ii,device=d),torch.as_tensor(jj,device=d)]=True
        if not mask[win].all():raise ValueError("terminal label was not legal")
    # The ordinary relative menu is preserved, but mass can move to one
    # of several actually winning lines without a contradictory CE target.
    preserve=mask&~win
    old=b.old_logits.detach().float().masked_fill(~preserve,-1e4)
    current=y.masked_fill(~preserve,-1e4)
    kl=F.kl_div(F.log_softmax(current,-1),F.softmax(old,-1),reduction="none").sum()/batch
    loss=y.new_zeros(())
    if rows:
        good=y[target].masked_fill(~win[target],-1e4).logsumexp(dim=-1)
        all_actions=y[target].masked_fill(~mask[target],-1e4).logsumexp(dim=-1)
        loss=(all_actions-good).sum()/batch
    return (loss+.9*kl),torch.stack([loss.detach(),kl.detach()])

@torch.no_grad()
def measure(net,g,val,guard,d):
    net.eval();net.invalidate_rule_cache();out=Counter()
    for typ,rows in (("known_end",val),("normal",guard)):
        for j in range(0,len(rows),24):
            group=rows[j:j+24];b=collate_samples_to_batch(group,device=d,spec=net.spec)
            pred=net(g,b,use_rule_cache=True)["logits"].masked_fill(~b.legal_valid,-1e4).argmax(-1).cpu().tolist()
            before=b.old_logits.masked_fill(~b.legal_valid,-1e4).argmax(-1).cpu().tolist()
            for q,a,o in zip(group,pred,before,strict=True):
                out[typ]+=1
                out[typ+"_improved"]+=bool(q.wins)and a in q.wins and o not in q.wins
                out[typ+"_changed"]+=a!=o
                if q.wins and q.rank<=2:
                    out["last_two"]+=1;out["last_two_got"]+=a in q.wins
    return dict(out)

def main(out,dll):
    p=read(out/"plan.json");key=sha(out/"plan.json")
    if (out.resolve()!=out or p["type"]!="sealed-terminal/1"or p["engine"]!=sha(dll) or
          p["starts"]!=392 or (out/"val").exists()or not torch.cuda.is_available()):raise ValueError("unverified terminal campaign")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    def state(phase,**x):_save_json(out/"public.json",dict(phase=phase,**x));print(phase,x,flush=True)
    torch.manual_seed(p["seed"]);rng=np.random.default_rng(p["seed"]);t=time.monotonic()
    a=[];b=[];s=[];v=[];proto=None;books={}
    for name,seal in BANKS.items():
        source=out.parent/f"v9_campaign_{name}"
        x,y,u,w,z,c=build(source,seal)
        if z["roster_sha256"]!=ROSTER or proto and any(z[k]!=proto[k]for k in
           ("rule_tree_sha256","graph_sha256","observation")):raise ValueError("incompatible books")
        proto=z;a.extend(x);b.extend(y);s.extend(u);v.extend(w);books[name]=c
    guard=[v[i]for i in rng.permutation(len(v))[:216]]
    state("corpus",target=len(a),held=len(b),anchor=len(s),guard=len(guard),supports=books)
    if len(a)<180 or len(b)<36 or len(guard)<48:
        o=dict(reason="too little non-duplicate solved support",supports=books);write(out/"outcome.json",o)
        state("done",**o);return
    net=origin(out.parent,d);opt=optimizer(net,p);g=graph_for(source/"wave",proto,net,d)
    if net.options is not None:raise ValueError("must preserve original architecture")
    steps=0;kept=None;trace=[];best=0
    for depth,iterations in ((2,p["warm_epochs"]),(0,p["full_epochs"])):
        group=[z for z in a if not depth or z.rank<=depth]
        for ep in range(iterations):
            net.train();net.invalidate_rule_cache()
            replay=[s[i]for i in rng.permutation(len(s))[:len(group)]]
            tot=torch.zeros(2,device=d)
            for z in _build_adaptive_batches(group+replay,p["batch"],9500,rng):
                resource_guard.poll();opt.zero_grad(set_to_none=True)
                with torch.autocast("cuda",dtype=torch.bfloat16):
                    loss,q=objective(net,g,z,d,p["batch"])
                loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),.72,error_if_nonfinite=True)
                opt.step();steps+=1;tot+=q
            r=measure(net,g,b,guard,d);trace.append(dict(depth=depth,ep=ep,stats=r,steps=steps))
            state("learn-last-moves",**trace[-1])
            benefit=r["known_end_improved"]
            if benefit>=max(8,r["known_end"]//10) and benefit>best and r["normal_changed"]<=r["normal"]//9:
                ck=out/f"sealed_{steps}"/"v9.pt";ck.parent.mkdir()
                meta=dict(group="sealed-terminal",generation=steps,parent_sha256=WEIGHTS,campaign_sha256=key,
                          actor=ACTOR,weights_sha256=weights_sha256(net),train=dict(steps=steps),supports=books)
                _commit_generation(ck,net,opt,meta);kept=(ck,meta);best=benefit
        if kept is None:break
    write(out/"suffix-learning.json",trace)
    if kept is None:
        o=dict(reason="endgame adaptation did not beat its held gate",trace=trace,steps=steps)
        write(out/"outcome.json",o);state("done",reason=o["reason"]);return
    del net,opt,z,loss,q,g,a,b
    gc.collect()
    ck,meta=kept;m,_=load_checkpoint(ck,d);re=optimizer(m,p)
    if _resume_generation(ck,d,m,re,group="sealed-terminal",generation=meta["generation"],parent=WEIGHTS,campaign=key)!=meta:
        raise ValueError("recovery state drift")
    del re
    anchor=origin(out.parent,d).eval().requires_grad_(False)
    state("fresh-val",starts=392,selected=meta["generation"],observed=best)
    r,_=run_v9_wave(["dotnet",str(dll)],out/"val",m,d,mode="natural",split="val",
        seed=p["seed"],count=392,lanes=p["lanes"],workers=p["workers"],
        solver_budget=0,max_turn_span=0,bare_pair=True,opponent_model=anchor,
        amp_bf16=False,max_action_budget=12288,record_natural_steps=False,engine_lock=out/"runtime_v9.json")
    if r.samples or r.cost["complete_prefix"]!=392 or "option_policy"in r.cost or r.cost["fork_fallbacks"]:
        raise ValueError("bare deploy contract changed")
    o=report(out/"val",392,meta["weights_sha256"],ACTOR)
    o.update(trace=trace,support=books,checkpoint=str(ck.relative_to(out)),checkpoint_sha256=sha(ck),steps=steps,seconds=time.monotonic()-t)
    write(out/"outcome.json",o);state("done",net=o["net"],resolved=o["resolved"])
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True);p.add_argument("--dll",type=Path,required=True)
    a=p.parse_args();main(a.out,a.dll)
