"""Single public WDL update on independently verified terminal self-play outcomes.
The orchestrator pins source/replay provenance before constructing rows. No
teacher, private critic, hidden observation, action labels or policy gradient.
"""
from collections import Counter
import json
import math
from pathlib import Path

import torch
import torch.nn.functional as F
import omega_core as core
from v6_c_omega_step import sha, _encode
from v6_c_reanalysis import observation, strict_projection

LR=1e-3
HEADS=("wdl_hid.","wdl_out.")

def run_step(base_pt,bank_path,architecture,rows,output_dir):
    base,bankfile,dest=map(Path,(base_pt,bank_path,output_dir))
    if dest.exists() or dest.is_symlink(): raise FileExistsError(dest)
    if not dest.parent.is_dir(): raise ValueError("output parent missing")
    if not rows: raise ValueError("zero verified terminal outcome rows; no update")
    base_sha,bank_sha=sha(base),sha(bankfile)
    if base_sha!=architecture["baseSha256"].lower() or bank_sha!=architecture["bankSha256"].lower():
        raise ValueError("checkpoint / rule bank pin mismatch")
    if architecture["version"]!=5:raise ValueError("unsupported Omega architecture")
    bank=json.loads(bankfile.read_text(encoding="utf-8-sig"))
    raw=torch.load(base,map_location="cpu",weights_only=True)
    if not isinstance(raw,dict) or not raw or not all(isinstance(k,str) and torch.is_tensor(v) for k,v in raw.items()):
        raise ValueError("expected raw checkpoint state dict")
    counts=Counter()
    for row in rows:
        if set(row)!={"obs","label","episodeSeed"}:raise ValueError("terminal-only input schema mismatch")
        if type(row["episodeSeed"]) is not int or type(row["label"]) is not int or row["label"] not in (0,1,2):
            raise ValueError("invalid episode seed or WDL label")
        counts[row["episodeSeed"]]+=1
        o=row["obs"]
        observation(o,len(o["legal_mask"]))
        strict_projection(o)
    old_threads=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]), torch.device("cpu"):
            torch.manual_seed(0)
            m=core.ReshadowOmegaModel(bank,d_model=architecture["dim"],n_heads=architecture["heads"],
                n_layers=architecture["layers"],arch_version=architecture["version"]).eval()
            m.load_state_dict(raw,strict=True)
            for name,p in m.named_parameters():p.requires_grad_(name.startswith(HEADS))
            params=[p for p in m.parameters() if p.requires_grad]
            mask=None
            if architecture.get("heldOutIndices"):
                indices=architecture["heldOutIndices"]
                if any(type(i) is not int or not 0<=i<m.num_cards for i in indices):
                    raise ValueError("invalid heldout index")
                mask=torch.zeros(m.num_cards,dtype=torch.bool);mask[indices]=True
            data=[_encode(row["obs"],m.num_cards) for row in rows]
            target=torch.tensor([row["label"] for row in rows],dtype=torch.long)
            weights=torch.tensor([1/(len(counts)*counts[row["episodeSeed"]]) for row in rows])
            with torch.no_grad(): tables=m.ast_enc.compute_card_tables(training_mode=False,zero_shot_mask=mask)
            def forward():
                policies=[];wdl=[]
                for x in data:
                    logits,v,*_=m(*x,training_mode=False,output_mode=0,apply_id_dropout=False,
                        zero_shot_mask=mask,precomputed_tables=tables,compute_aux=False,return_context=False)
                    if not (torch.isfinite(logits[x[-1]]).all() and torch.isfinite(v).all() and v.shape==(1,3)):
                        raise ValueError("nonfinite public logits or malformed WDL")
                    policies.append(logits.detach().clone());wdl.append(v)
                return policies,torch.cat(wdl)
            opt=torch.optim.SGD(params,lr=LR)
            oldpol,oldval=forward()
            loss=(weights*F.cross_entropy(oldval,target,reduction="none")).sum()
            loss.backward()
            norm=torch.sqrt(sum(p.grad.detach().square().sum() for p in params if p.grad is not None)).item()
            if not math.isfinite(norm) or norm<=0: raise ValueError("zero or nonfinite WDL gradient")
            opt.step()
            with torch.no_grad():
                newpol,newval=forward()
                after=(weights*F.cross_entropy(newval,target,reduction="none")).sum()
            if not torch.isfinite(after) or not after<loss.detach(): raise ValueError("step did not reduce training loss")
            if any(not torch.equal(a,b) for a,b in zip(oldpol,newpol)):
                raise ValueError("policy logits changed")
            state=m.state_dict()
            changed=sorted(k for k,v in state.items() if not torch.equal(v,raw[k]))
            if not changed or not all(k.startswith(HEADS) for k in changed):raise ValueError("unexpected non-WDL change")
            if sha(base)!=base_sha:raise RuntimeError("source changed")
            dest.mkdir(exist_ok=False)
            pt,rnet=dest/"candidate.pt",dest/"candidate.rnet"
            torch.save(state,pt);m.export_rnet(str(rnet),zero_shot_mask=mask)
            saved=torch.load(pt,map_location="cpu",weights_only=True)
            if saved.keys()!=state.keys() or any(not torch.equal(saved[k],v) for k,v in state.items()):
                raise RuntimeError("raw state-dict roundtrip mismatch")
            wdl=(newval-oldval.detach()).abs().max().item()
            result=dict(schema="reshadow-v6-public-terminal-wdl-step/v1", objective="cross-entropy-public-terminal-viewer-WDL",
                labelOrder=["loss","draw","win"],outcomeCounts={k:int((target==i).sum()) for i,k in enumerate(("loss","draw","win"))},
                rows=len(rows),games=len(counts),episodeSeeds=sorted(counts),rowCountsPerEpisode=dict(counts),
                weightNormalization="each episodeSeed receives 1/gameCount, divided evenly over all of its accepted rows",
                valueSteps=1,policySteps=0,ppoSteps=0,learningRate=LR,gradientNorm=norm,changedKeys=changed,
                policyLogitsBitwiseIdentical=True,policyLogitsMaxAbsDelta=0.0,wdlLogitsMaxAbsDelta=wdl,
                checkpointRoundtrip=True,lossBefore=float(loss.detach()),lossAfter=float(after),
                baseSha256=base_sha,bankSha256=bank_sha,candidatePtSha256=sha(pt),candidateRnetSha256=sha(rnet))
            with (dest/"step.json").open("x",encoding="utf-8") as f:
                json.dump(result,f,sort_keys=True,indent=2,allow_nan=False)
            return result
    finally:
        torch.set_num_threads(old_threads)