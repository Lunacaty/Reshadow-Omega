"""First search-improvement feedback generation. No blind game is ingested.
Collect engine-only games with G3+bounded look on the owner, the same G3
opponent, real terminal WDL and supported soft targets on the SAME menus.
Training improves the network below the search; it does not install it.
"""
from collections import Counter,defaultdict
from pathlib import Path
import argparse,time
import numpy as np
import torch
import torch.nn.functional as F
from .episode_bank import Episodes,frames
from .episode_course import ACTOR,WEIGHTS,origin
from .bridge_fit import ROSTER,graph_for,read,sha,write
from .paired_evidence import weights_sha256
from .search_policy_targets import target
from .train_v9 import _build_adaptive_batches,_commit_generation,_resume_generation,_save_json,load_checkpoint
from .wave_client import collate_samples_to_batch,run_v9_wave
from . import resource_guard

class SearchEpisodes(Episodes):
    # Physical role 7 writes real owner menus only. The validation wave does
    # not receive a sink and cannot write this file.
    slate=True

def lock(out,r,book,starts,model=None):
    w=out/"wave";p=read(w/"protocol.json");o=read(w/"isolated_arms.json")
    if (not book.f.closed or r.samples or r.cost["fork_fallbacks"] or p["split"]!="train"
        or p["seed_domain"]!=0 or p["roster_sha256"]!=ROSTER or not p["runtime_look"] or
        not p["runtime_corpus"]or not p["runtime_look_parallel"]or
        r.cost["emitted_roles"]!=[128]*starts or o["accepted_parent_prefix"]!=starts):
        raise ValueError("invalid data source")
    if model and set(read(w/"models.json")["weights"].values())!={model}:
        raise ValueError("different network in one source")
    by=defaultdict(list)
    for j,x in enumerate(book.index):
        pid,role,*_=x
        if role not in (-7,7):raise ValueError("not the actor's recorded decision")
        by[pid].append(j)
    ends={g["parent"]:g for g in o["rows"]}
    watch={z["parent"]:z for z in r.cost["runtime_search"]}
    if not len(ends)==len(watch)==len(o["rows"])==len(r.cost["runtime_search"])==starts:
        raise ValueError("missing natural start")
    if any(x["role"]!=7 or x["matchup"]!="train"or x["score"]not in (0,.5,1.,None)for x in ends.values()):
        raise ValueError("nontraining endpoint")
    stats=Counter();games=[]
    for i in range(starts):
        seq=by[i];g=ends[i];lu=watch[i]
        keys={}
        for q in lu["decisions"]:
            k=q["menu"]
            if not 0<=k<len(seq)or k in keys:raise ValueError("misaligned live decision ordinal")
            row=book.index[seq[k]]
            if row[1]!=7 or (row[2],row[3])!=(q["turn"],q["options"][0])or max(q["options"])>=row[5]:
                raise ValueError("search compared a different legal menu")
            keys[k]=q
        if len(keys)!=lu["calls"]:raise ValueError("lost search decision")
        score=g["score"]
        stats["games"]+=1;stats["unknown"]+=score is None;stats["menus"]+=len(seq);stats["queries"]+=len(keys)
        stats["search_changes"]+=lu["changed"];stats["proof_choices"]+=lu["proof_edits"]
        games.append(dict(parent=i,score=score,opening=g["opening_sha256"],deck=g["deck"],other=g["other"],
              record=seq,queries=[dict(**q,frame=seq[k])for k,q in sorted(keys.items())],mechanism=g["mechanism"]))
    return p,games,dict(stats)

def prepare(out,rows):
    source={}
    for a in rows:
        if a["score"]is None:continue
        key=int(a["opening"][:12],16)%8==0
        opts={q["frame"]:q for q in a["queries"]}
        m=len(a["record"])
        for j in a["record"]:
            if j in source:raise ValueError("nonseparable game labels")
            source[j]=(a["parent"],a["score"],key,m,opts.get(j))
    train=[];held=[];n=Counter()
    for p in frames(out/"episodes.v9.gz"):
        j=p.step
        if j not in source:continue
        parent,score,validation,count,q=source[j]
        if p.parent_id!=parent or count<=0:raise ValueError("neighboring history changed")
        if q is not None:
            row=target(p.old_logits,q["options"],q["worlds"],split="train",seed_domain=0,score=score)
            raw=row["policy"];p.policy_weight=row["weight"]
            n["supported"]+=row["compared"]>1
            n["search_target_diff"]+=int(raw.argmax())!=p.b
        else:
            logits=p.old_logits.astype(np.float64);x=np.exp(logits-np.max(logits));raw=(x/x.sum()).astype(np.float32)
            p.policy_weight=0.
            if p.proof:
                # Tactical proof is an exact legal alternative, not a label
                # invented for all untested siblings at the same position.
                raw*=.6;raw[p.a]+=.4;p.policy_weight=.7
                n["verified_proof"]+=1
        if not np.isclose(raw.sum(),1.)or np.any(raw<0):raise ValueError("invalid training preference")
        p.soft=raw;p.public_wdl=int(round(score*2));p.row_weight=min(1.4,4./np.sqrt(count))
        (held if validation else train).append(p)
        n["samples"]+=1;n["held"]+=validation
    if n["samples"]!=len(source):raise ValueError("missing collected tensors")
    return train,held,dict(n)

def adam(m,p):
    return torch.optim.AdamW(m.parameters(),lr=p["lr"],betas=(.9,.98),weight_decay=.009)
def terms(m,g,rows,d):
    b=collate_samples_to_batch(rows,device=d,spec=m.spec)
    out=m(g,b,use_rule_cache=not m.training)
    y=out["logits"].float().masked_fill(~b.legal_valid,-1e4)
    soft=torch.zeros_like(y)
    for i,q in enumerate(rows):
        soft[i,:len(q.soft)]=torch.as_tensor(q.soft,device=d)
    w=torch.tensor([q.row_weight for q in rows],device=d)
    score=torch.tensor([q.public_wdl for q in rows],dtype=torch.long,device=d)
    conf=torch.tensor([q.policy_weight for q in rows],device=d)
    pi=F.kl_div(y.log_softmax(-1),soft,reduction="none").sum(-1)
    v=F.cross_entropy(out["wdl"].float(),score,reduction="none")
    h=w*(.45+conf)
    return torch.stack([(h*pi).sum()/len(rows),(w*v).sum()/len(rows)])

@torch.no_grad()
def diagnostic(m,g,rows,d):
    m.eval();m.invalidate_rule_cache();v=torch.zeros(2,device=d)
    for i in range(0,len(rows),24):
        q=rows[i:i+24];v+=len(q)*terms(m,g,q,d)
    return (v/max(1,len(rows))).tolist()

def main(out,dll,smoke=False):
    p=read(out/"plan.json");ticket=sha(out/"plan.json")
    if (out.resolve()!=out or sha(dll)!=p["engine"]or p["experiment"]!="search-selfplay/1"or
        p["source"]!=WEIGHTS or (out/"wave").exists()or not torch.cuda.is_available()or
        p["starts"] not in ((4,)if smoke else (544,1088))):raise ValueError("unauthenticated search feedback")
    d=torch.device("cuda:0");resource_guard.configure(out,d)
    def state(phase,**k):_save_json(out/"public.json",dict(phase=phase,**k));print(phase,k,flush=True)
    t=time.monotonic();m=origin(out.parent,d).eval()
    state("self-play",starts=p["starts"],controller="one-step replan / same-deal policy comparisons")
    with SearchEpisodes(out)as book:
        r,_=run_v9_wave(["dotnet",str(dll)],out/"wave",m,d,mode="natural",split="train",
            seed=p["seed"],count=p["starts"],lanes=p["lanes"],workers=p["workers"],solver_budget=p["budget"],
            max_turn_span=0,k_schedule="1",opponent_model=m,amp_bf16=False,max_action_budget=12288,
            record_natural_steps=False,runtime_look=True,runtime_parallel=True,runtime_probe=smoke,
            runtime_book=book,engine_lock=out/"runtime_v9.json")
    protocol,games,counts=lock(out,r,book,p["starts"],ACTOR)
    write(out/"games.json",games)
    keys=("episodes.v9.gz","games.json","wave/isolated_arms.json","wave/wave_accounting.json","wave/protocol.json",
          "wave/models.json","runtime_v9.json")
    data=dict(counts=counts,actor=ACTOR,seconds=r.elapsed_sec,
              training_domain=0,sha={f:sha(out/f)for f in keys})
    write(out/"corpus.json",data)
    training,held,n=prepare(out,games)
    state("corpus",**n,counts=counts)
    if smoke:
        if not counts["queries"]or n["samples"]<12:raise ValueError("new search did not produce real learning tuples")
        print("new search training receipt passes without updates",counts,n,flush=True)
        return
    if n["samples"]<4000 or n.get("supported",0)<120 or len(held)<250:
        outlog=dict(reason="insufficient autonomous search labels",corpus=data,training=n)
        write(out/"outcome.json",outlog);state("done",reason=outlog["reason"]);return
    rng=np.random.default_rng(p["seed"]^4157);torch.manual_seed(p["seed"])
    g=graph_for(out/"wave",protocol,m,d);o=adam(m,p)
    base=diagnostic(m,g,held,d);steps=0;scores=[]
    for epoch in range(p["epochs"]):
        m.train();m.invalidate_rule_cache();terms_sum=torch.zeros(2,device=d)
        for z in _build_adaptive_batches(training,p["batch"],9300,rng):
            resource_guard.poll();o.zero_grad(set_to_none=True)
            with torch.autocast("cuda",dtype=torch.bfloat16):
                q=terms(m,g,z,d);loss=1.15*q[0]+.52*q[1]
            loss.backward();torch.nn.utils.clip_grad_norm_(m.parameters(),.8,error_if_nonfinite=True)
            o.step();steps+=1;terms_sum+=q.detach()
        v=diagnostic(m,g,held,d)
        scores.append(v);state("train",epoch=epoch+1,steps=steps,policy_value_losses=v,initial=base)
    w=weights_sha256(m);ck=out/"model/v9.pt";ck.parent.mkdir()
    meta=dict(group="search-feedback",generation=1,parent_sha256=WEIGHTS,campaign_sha256=ticket,actor=ACTOR,
              weights_sha256=w,train=dict(steps=steps),corpus=sha(out/"corpus.json"))
    _commit_generation(ck,m,o,meta)
    del m,o,g,z,q
    model,_=load_checkpoint(ck,d);opt=adam(model,p)
    if _resume_generation(ck,d,model,opt,group="search-feedback",generation=1,parent=WEIGHTS,campaign=ticket)!=meta:
        raise ValueError("candidate not resumable")
    a=dict(checkpoint=sha(ck),model=w,corpus=data,supervision=n,held_before=base,held_after=scores,
           steps=steps,seconds=time.monotonic()-t,resumable=True,not_evaluated=True)
    write(out/"outcome.json",a);state("done",steps=steps,checkpoint=a["checkpoint"],note="no promotion before same-search match")
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--out",type=Path,required=True);a.add_argument("--dll",type=Path,required=True)
    a.add_argument("--smoke",action="store_true");x=a.parse_args();main(x.out,x.dll,x.smoke)
