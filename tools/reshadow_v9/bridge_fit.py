"""Read only complete training forks, fit V9 Bridge by clustered ridge on CUDA.

Each campaign is a fold. A game is one sampling unit, labels are actual terminal
differences, not a preference for the proposal. Neither the isolated evaluation
files nor any synthetic gameplay are needed. The held-out 10b series is diagnostic.
"""
from __future__ import annotations
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import torch

from . import resource_guard
from .paired_evidence import read_history, weights_sha256
from .public_bridge import Bridge, VERSION, MIN_GAIN, features, intervene
from .rule_tree import RuleProgram
from .schema import OBSERVATION_SCHEMA, V9RuleGraphData
from .train_v9 import load_checkpoint
from .wave_client import HandoffSample, collate_samples_to_batch

FIT = ("06_zero","07_zero","08_zero","09_zero")
PROBE = "10b_ladder"
ANCHOR = "0c104e594d0cac559f98651f120a6d57d4167b82f068f6ae93e59f59c75909b3"
CHECKPOINT = "9fe0944484f64850326e2cf7ad3263f00e86d91ca5ff07b632be211737947770"
ROSTER = "F3A7B2DA242E05ECB2BD06F3D64E5F1E75C4BA0AEE9CCBD094D7642EB4CA9A22"
GRAPH = "C14EB14B37527431AEFD2DF4628CD0773F1939EF20C9BF570BE6C46BDCE59AF6"
TREE = "E0CF9DEB868D31708B7C62667689F89C3F3ABB68CF0CB7F8782F08BB9403EA7C"
RHO = .004


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def write(p,data):
    with p.open("x", encoding="utf8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)


def actor(jobs,device):
    p=jobs/"v9_campaign_05_zero/group_C/gen_004/v9_C_g004.pt"
    if p.resolve()!=p or sha(p)!=CHECKPOINT:
        raise ValueError("checkpoint mismatch")
    anchor,_=load_checkpoint(p,device)
    anchor.eval().requires_grad_(False)
    if weights_sha256(anchor)!=ANCHOR:
        raise ValueError("parameter mismatch")
    return anchor


def source(jobs,name):
    if name not in FIT+(PROBE,):
        raise ValueError("unexpected data source")
    d=jobs/("v9_campaign_"+name)/"group_C/gen_001"
    w=d/"wave"
    if w.resolve()!=w:
        raise ValueError("unexpected source path")
    p,r,a=map(lambda fn:read(w/fn),("protocol.json","models.json","wave_accounting.json"))
    cap=a["complete_prefix"]
    if (p["mode"]!="handoff" or p["split"]!="train" or p["seed_domain"]!=0 or
            p["observation"]!=OBSERVATION_SCHEMA or p["roster_sha256"]!=ROSTER or
            p["graph_sha256"]!=GRAPH or p["rule_tree_sha256"]!=TREE or
            sha(w/"rule_graph.json").upper()!=GRAPH or sha(w/"rule_tree.json").upper()!=TREE or
            p["count"]!=cap or r["accepted_parent_prefix"]!=cap or a["fork_fallbacks"] or
            a["split"]!="train" or r["visible_format"]!="V9VIS007" or r["version"]!=1 or
            any(r["weights"][role]!=ANCHOR for role in ("student","anchor","opponent")) or
            set(r["weights"].values())!={ANCHOR}):
        raise ValueError("prior data does not describe the fixed actor and public rules: "+name)
    if name in FIT:
        s=read(d/"summary.json")
        if s["parent_sha256"]!=ANCHOR or s["generation"]!=1 or s["group"]!="C":
            raise ValueError("wrong fork version")
    meta=d/"records/handoff_meta.npz"
    with np.load(meta,allow_pickle=False) as raw:
        m={k:raw[k] for k in ("parent","a","b","za","zb","is_handoff","visible_row",
                                "version","training_eligible","k","pair_mask","role")}
    ids=np.flatnonzero(m["pair_mask"])
    wanted={int(m["visible_row"][i]):int(i) for i in ids}
    if (not len(ids) or len(ids)!=len(wanted) or min(wanted)<0 or max(wanted)>=r["visible_rows"] or
            not m["is_handoff"][ids].all() or not m["training_eligible"][ids].all() or
            (m["version"][ids]!=1).any() or (m["parent"][ids]>=cap).any() or
            (m["parent"][ids]<0).any() or (m["a"][ids]==m["b"][ids]).any() or
            not all(np.isin(m[k][ids],[0,.5,1.]).all() for k in ("za","zb"))):
        raise ValueError("ineligible or corrupt training rows")
    seen=set()
    with gzip.open(w/"links.jsonl.gz","rt") as f:
        for line in f:
            row,pid,role,_,_,_,_,fork,aa,bb=json.loads(line)
            i=wanted.get(row)
            if i is None:continue
            if (row in seen or not fork or (pid,role,aa,bb)!=
                    tuple(m[k][i] for k in ("parent","role","a","b"))):
                raise ValueError("recorded fork and observation disagree")
            seen.add(row)
    if len(seen)!=len(wanted):
        raise ValueError("missing fork edges")
    signature=dict(records=sha(meta), seed=p["seed"], engine=p["binary"], openings=a["openings_sha256"],
                   forks=len(ids), roots=cap, visible=sha(w/"visible.v9.gz"))
    return w,p,m,wanted,signature


def graph_for(w,p,model,dev):
    graph=V9RuleGraphData.from_json(w/"rule_graph.json",spec=model.spec).to(dev)
    graph.program=RuleProgram.read(w/"rule_tree.json",p["rules_digest"],p["rule_count"],dev)
    return graph


def packets(w,m,wanted,spec):
    todo=dict(wanted)
    rows=[]
    for row,pick,obs in read_history(w/"visible.v9.gz",spec):
        i=todo.pop(row,None)
        if i is None:continue
        a,b=int(m['a'][i]),int(m['b'][i])
        n=len(obs["legal"])
        if pick!=-1 or not (0<=a<n and 0<=b<n):
            raise ValueError("not a fork")
        # Remove labels from inputs all the way through collate. Only the outer
        # record-to-feature join receives the chosen actions and final scores.
        bare=HandoffSample(parent_id=0,version=1,k=0,arm_role=0,seat=0,turn=0,
                           old_logits=np.zeros(n,np.float32),a=0,b=0,
                           is_handoff=False,is_natural_student=False,**obs)
        rows.append((bare,i))
        if not todo:break
    if todo:raise ValueError("missing frame")
    rows.sort(key=lambda x:(len(x[0].legal),len(x[0].event)))
    packet=[]
    for row in rows:
        if packet and (len(packet)>=48 or (len(packet)+1)*len(row[0].legal)>3072 or
                max([len(v[0].event) for v in packet]+[len(row[0].event)])*(len(packet)+1)>10000):
            yield packet
            packet=[]
        packet.append(row)
    if packet:yield packet


def extract(sample,model,dev):
    w,p,m,wanted,sig=sample
    graph=graph_for(w,p,model,dev)
    blocks=[]
    skipped=0
    model.invalidate_rule_cache()
    for packet in packets(w,m,wanted,model.spec):
        resource_guard.poll()
        data,idx=zip(*packet)
        batch=collate_samples_to_batch(data,device=dev,spec=model.spec)
        with torch.inference_mode(),torch.autocast(device_type="cuda",dtype=torch.bfloat16):
            out=model(graph,batch,use_rule_cache=True,expose_actions=True)
            x,b,alt=features(out,batch.legal,batch.legal_valid)
        idx=np.asarray(idx)
        ok=(b.cpu().numpy()==m["b"][idx])
        skipped+=int((~ok).sum())
        if not ok.any():continue
        ids=idx[ok]
        if not torch.isfinite(x).all():raise ValueError("non-finite public features")
        # Cache only public model features and deidentified outcome joins.
        def t(field):return torch.as_tensor(m[field][ids])
        blocks.append(dict(x=x[ok].cpu().half(),b=t("b"),alt=alt[ok].cpu(),a=t("a"),
                           root=t("parent"),k=t("k"),y=t("za")-t("zb")))
    model.invalidate_rule_cache()
    if not blocks or skipped>max(10,len(wanted)*.03):
        raise ValueError(("inconsistent actor ranking",skipped,len(wanted)))
    sig.update(ambiguous_argmax_skipped=skipped)
    return blocks


def gram(blocks,device):
    # Treat a parent as ONE independent observation, including multi-cut roots.
    counts=Counter(int(t) for block in blocks for t in block["root"])
    d=blocks[0]["x"].shape[-1]
    gram=torch.zeros(2,d,d+1,device=device,dtype=torch.float64)
    for block in blocks:
        x=block["x"].to(device=device,dtype=torch.float64)
        rows=torch.arange(len(x),device=device)
        n=block["alt"].to(device).sum(1)
        chosen=x[rows,block["a"].to(device)]
        # Contrast with the other alternatives (outcome-blind multinomial proxy).
        proposal=chosen-x.sum(1)/n[:,None]
        design=torch.stack([proposal,chosen])
        y=torch.stack([torch.ones_like(n),block["y"].to(device)]).double()
        mass=torch.tensor([1/counts[int(v)] for v in block["root"]],device=device,dtype=torch.float64)
        gram+=torch.bmm(design.transpose(1,2),torch.cat((design,y[:,:,None]),dim=-1)*mass[None,:,None])
    return gram,len(counts)


def fit(grams,indices):
    # Each fit excludes a whole collection campaign, never a random slice of a game.
    heads=[]
    for hold in indices:
        used=[grams[i] for i in indices if i!=hold]
        matrix=sum(g for g,n in used)
        ridge=RHO*sum(n for g,n in used)
        xx=matrix[:,:,:-1]
        xx.diagonal(dim1=1,dim2=2).add_(ridge)
        heads.append(torch.linalg.solve(xx,matrix[:,:,-1:]).squeeze(-1).float().cpu())
    w=torch.stack(heads)
    return dict(version=VERSION,anchor=ANCHOR,proposer=w[:,0,:].contiguous(),lift=w[:,1,:].contiguous(),
                threshold=torch.tensor(MIN_GAIN,dtype=torch.float32),sources=list(indices))


def counterfactual(blocks,state):
    # Not a game win rate: only the recorded proposal has an observed alternative.
    # Unobserved changes are counted and bounded, not silently treated as neutral.
    out=Counter()
    for row in blocks:
        b=row["b"]
        pick,a,agree,z=intervene(row["x"].float(),b,row["alt"],state["proposer"],state["lift"],state["threshold"])
        changed=pick!=b
        known=changed&(pick==row["a"])
        y=row["y"]
        out.update(dict(rows=len(y),same_nomination=int((a==row["a"]).sum()),all_agree=int(agree.sum()),
                   switches=int(changed.sum()),observed=int(known.sum()),other=int((changed&~known).sum()),
                   plus=int((known&(y>0)).sum()),minus=int((known&(y<0)).sum()),
                   observed_net=float(y[known].sum()),reference_net=float(y.sum())))
    return dict(out)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--probe",action="store_true")
    opt=ap.parse_args()
    out=opt.out.resolve()
    jobs=out.parent
    if not torch.cuda.is_available() or out!=opt.out or not out.is_dir():
        raise RuntimeError("run on the authorized training GPU in a fresh workspace")
    device=torch.device("cuda:0")
    resource_guard.configure(out,device)
    start=time.monotonic()
    model=actor(jobs,device)
    if opt.probe:
        saved=torch.load(out/"bridge.pt",map_location="cpu",weights_only=True)
        if saved["sources"]!=list(FIT):raise ValueError("unexpected fit")
        Bridge(model,saved)
        sample=source(jobs,PROBE)
        blocks=extract(sample,model,device)
        note=dict(probe=sample[-1],online=False,record_only=counterfactual(blocks,saved),
                  bridge=sha(out/"bridge.pt"))
        write(out/"probe.json",note)
        print(note,flush=True)
        return
    records={}
    grams={}
    signatures={}
    for name in FIT:
        resource_guard.poll()
        sample=source(jobs,name)
        sig=sample[-1]
        if any(s["seed"]==sig["seed"] or s["openings"]==sig["openings"] for s in signatures.values()):
            raise ValueError("duplicate training fold")
        signatures[name]=sig
        records[name]=extract(sample,model,device)
        grams[name]=gram(records[name],device)
        print(name,"assigned",len(sample[3]),"independent",grams[name][1],
              "ties_skipped",sig["ambiguous_argmax_skipped"],"seconds",round(time.monotonic()-start,1),flush=True)
    oof={}
    for name in FIT:
        state=fit(grams,[s for s in FIT if s!=name])
        oof[name]=counterfactual(records[name],state)
    trained=fit(grams,list(FIT))
    Bridge(model,trained)
    weights=out/"bridge.pt"
    with weights.open("xb") as f:torch.save(trained,f)
    note=dict(version=VERSION,model=sha(weights),actor=ANCHOR,regularization=RHO,minimum_gain=MIN_GAIN,
              fold_signatures=signatures,excluded_campaign_scores=oof,seconds=round(time.monotonic()-start,1))
    write(out/"fit.json",note)
    print(oof,flush=True)


if __name__=="__main__":
    main()
