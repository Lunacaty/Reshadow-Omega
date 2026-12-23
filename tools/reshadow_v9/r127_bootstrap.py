"""Small, optional S0-only bridge to the sealed R127 *training* bots.

Never deserialize archive code or load a V8 model. Only the two pinned files from
the train region are accepted. No outcome, target deck or old threshold filter.
"""
from __future__ import annotations
from contextlib import nullcontext
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile

import numpy as np
import torch
from torch.nn import functional as F

from .paired_evidence import read_history
from .wave_client import HandoffSample, collate_samples_to_batch

ARCHIVE="e481-20261214.tar.gz"
ACTIONS="e481-20261214-private_steps.jsonl.gz"
ARCHIVE_SHA="e50a3b3d0ed0f6ce96f420af56f973c0efb70d2bf2f9557442e51184f82ae866"
ACTIONS_SHA="7d30161716a22acb37deae40d6bdb76511e9d198ca014485f55cff80d03822c8"


def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1<<20),b""):
            h.update(b)
    return h.hexdigest()


def selected_starts(folder, count):
    # Deterministic leading training cells, before reading any game result. The first
    # 272 cover the full set once. All held-out/external bundles fail the digest gate.
    if not 1<=count<=272:
        raise ValueError("short R127 bootstrap takes 1..272 roots")
    archive,steps=(Path(folder)/name for name in (ARCHIVE,ACTIONS))
    if file_digest(archive)!=ARCHIVE_SHA or file_digest(steps)!=ACTIONS_SHA:
        raise ValueError("R127 bootstrap requires both original E481 train fingerprints")
    roots={}
    with tarfile.open(archive,"r:gz") as ar:
        def item(name):
            return ar.extractfile("e481/"+name)
        contract=json.load(item("protocol.json"))
        assign=json.load(item("assignment.json"))
        if (contract["version"],contract["split"],contract["seed"],contract["solver"])!=(
                "suffix-free-127","train",908247151,0):
            raise ValueError("wrong teacher")
        ids=assign["active"][:count]
        seats=dict(zip(ids,assign["seat"][:count]))
        if len(seats)!=count or any(j//2!=i for i,j in enumerate(ids)):
            raise ValueError("duplicate or missing active arm")
        for line in item("arena/games.jsonl"):
            g=json.loads(line)
            i=g["id"]
            if i not in seats:
                continue
            if i in roots or g["lseat"]!=seats[i]:
                raise ValueError("mismatched actor")
            roots[i]=dict(Seat=seats[i],Cell=(14*g["deck0"]+g["deck1"])*2+g["first"],
                          Seed=g["shuffle"],Main=g["step"],Choices=g["prompts"],Moves=[])
            if len(roots)==count:
                break
    if len({r["Cell"] for r in roots.values()})!=count:
        raise ValueError("training cells are missing or duplicate")
    need=sum(r["Main"]+r["Choices"] for r in roots.values())
    with gzip.open(steps,"rt",encoding="utf-8") as f:
        for line in f:
            x=json.loads(line)
            m=x.get("stamp",x)
            i=m["game"] if "game" in m else 2*m["i"]+m["lseat"]
            if i not in roots:
                continue
            # Keep only the fields required for engine re-execution; do not pass
            # old stats, after-state, hidden snapshots, ratings or outcome keys.
            roots[i]["Moves"].append(dict(Seat=m["seat"],Turn=m["turn"],Legal=m["legal"],
                Pick=m["picked"],Kind=m.get("prompt",m.get("kind")),Card=m.get("card"),
                Source=m.get("src"),Target=m.get("target"),Materials=m.get("mats"),
                Choice=m.get("ids",[]) if "prompt" in m else None))
            need-=1
            if not need:
                break
    if need or any(r["Main"]+r["Choices"]!=len(r["Moves"]) for r in roots.values()):
        raise ValueError("incomplete training log")
    return [roots[i] for i in ids]


def replay(folder, count, command, out_dir, roster_dir, protocol):
    # Read only after the independent no-experience phase has been sealed.
    out_dir=Path(out_dir)
    roots=selected_starts(folder,count)
    out_dir.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out_dir,prefix=".verified-") as td:
        work=Path(td)
        args=list(command)+["--v9-export-rules","--warm-r127","--out",str(work)]
        if roster_dir:
            args.extend(["--roster-dir",str(roster_dir)])
        result=subprocess.run(args,input=b"".join(json.dumps(x).encode()+b"\n" for x in roots),
                              stdout=subprocess.PIPE,check=True)
        stat=json.loads(result.stdout.splitlines()[-1])
        if (stat["starts"],stat["rules"],stat["binary"])!=(count,protocol["rules_digest"],protocol["binary"]):
            raise ValueError("replay has a different ruleset or binary")
        stat.update(source="E481_train_R127",archive=ARCHIVE_SHA,actions=ACTIONS_SHA,
                    label="visible actor action on non-forced primary phase only")
        for name in ("groups.jsonl","visible.v9.gz"):
            source,dest=work/name,out_dir/name
            stat[name]=file_digest(source)
            if dest.exists():
                if file_digest(dest)!=stat[name]:
                    raise ValueError("refusing a different warm-start replay")
            else:
                source.rename(dest)
        receipt=out_dir/"receipt.json"
        if receipt.exists() and json.loads(receipt.read_text(encoding="utf-8"))!=stat:
            raise ValueError("mismatched teacher receipt")
        receipt.write_text(json.dumps(stat,indent=2),encoding="utf-8")
    return stat


def examples(folder, spec):
    folder=Path(folder)
    with (folder/"groups.jsonl").open("rt",encoding="utf-8") as f:
        for descriptor, (n,pick,obs) in zip(f,read_history(folder/"visible.v9.gz",spec),strict=True):
            row,idx,turn=json.loads(descriptor)
            if n!=row or not 0<=pick<len(obs["legal"]) or len(obs["legal"])<=1:
                raise ValueError("misaligned visible legacy row")
            yield HandoffSample(parent_id=idx,version=0,k=0,arm_role=0,seat=0,turn=turn,
                                old_logits=np.zeros(len(obs["legal"]),np.float32),a=pick,b=pick,
                                is_handoff=False,is_natural_student=False,**obs)


def _imitation_batches(selected, batch_size, max_action_budget):
    """Bound padding, not the legal menu. A single wide decision stays intact."""
    if batch_size < 1 or max_action_budget < 1:
        raise ValueError("batch and action budgets must be positive")
    batches=[]
    cur=[]
    cur_max_a=1
    for s in selected:
        sa=max(1, int(s.legal.shape[0]))
        next_max_a=max(cur_max_a, sa)
        event_width = max(len(getattr(row, "event", ())) for row in (*cur, s))
        if cur and (len(cur)>=batch_size or (len(cur)+1)*next_max_a>max_action_budget or
                    (len(cur)+1)*event_width > max(6144,192*batch_size)):
            batches.append(cur)
            cur=[s]
            cur_max_a=sa
        else:
            cur.append(s)
            cur_max_a=next_max_a
    if cur:
        batches.append(cur)
    return batches


def _imitation_optimizer(model, optimizer, lr):
    # The caller checkpoints this very object. Reset moments BEFORE imitation, never
    # keep an extra AdamW and accidentally pair the final weights with stale moments.
    if optimizer is None:
        return torch.optim.AdamW(model.parameters(), lr=1.5e-4 if lr is None else lr, weight_decay=1e-2)
    if not isinstance(optimizer, torch.optim.AdamW):
        raise TypeError("S0 imitation requires the current AdamW")
    optimizer.zero_grad(set_to_none=True)
    optimizer.state.clear()
    if lr is not None:
        for group in optimizer.param_groups:
            group["lr"] = lr
    return optimizer


def brief_imitation(model, optimizer, graph, directory, device, seed, batch_size,
                    amp_bf16=False, max_action_budget=16384, lr=None):
    """S0 only. Pick one real non-forced normal move per parent without using results.
    Starts AdamW with empty state (avoiding stale L_pair/L_WDL moments), adaptive action-budget batching, and optional bf16.
    """
    rng=np.random.default_rng(seed)
    torch.manual_seed(seed)
    reservoir={}
    for row in examples(directory,model.spec):
        i=row.parent_id
        n,prev=reservoir.get(i,(0,None))
        reservoir[i]=(n+1,row if rng.integers(n+1)==0 else prev)
    if not reservoir:
        raise ValueError("no aligned R127 decisions")
    selected=[v[1] for v in reservoir.values()]
    rng.shuffle(selected)

    batches=_imitation_batches(selected, batch_size, max_action_budget)

    dev_obj=torch.device(device)
    use_amp=bool(amp_bf16 and dev_obj.type=="cuda")
    imi_opt=_imitation_optimizer(model, optimizer, lr)

    model.train()
    model.invalidate_rule_cache()
    steps=0
    for sub in batches:
        batch=collate_samples_to_batch(sub,device,model.spec)
        imi_opt.zero_grad(set_to_none=True)
        ctx=torch.autocast(device_type="cuda",dtype=torch.bfloat16) if use_amp else nullcontext()
        with ctx:
            logits=model(graph,batch,use_rule_cache=False)["logits"].float()
        loss=F.cross_entropy(logits.masked_fill(~batch.legal_valid,-torch.inf),batch.a.long())
        if not bool(torch.isfinite(loss)):
            raise ArithmeticError("non-finite R127 cross entropy")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.5,error_if_nonfinite=True)
        imi_opt.step()
        steps+=1
    model.invalidate_rule_cache()
    imi_opt.zero_grad(set_to_none=True)
    return dict(steps=steps,parents=len(selected),weight_after_s0=0.0)
