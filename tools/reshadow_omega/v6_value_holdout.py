"""Read-only public WDL holdout scoring; never updates a parameter or writes a model."""
import json
from pathlib import Path
from statistics import mean
import torch
import omega_core as core
from v6_c_omega_step import sha, _encode
from v6_c_reanalysis import observation, strict_projection

HOLDOUT=frozenset(range(2026121201,2026121209))

def score_models(base_pt,candidate_pt,bank,architecture,rows):
    base,candidate,bankfile=map(Path,(base_pt,candidate_pt,bank))
    if not rows or any(not isinstance(r,dict) or set(r)!={"obs","label","episodeSeed"} or
                        type(r["episodeSeed"]) is not int or type(r["label"]) is not int or
                        r["label"] not in (0,1,2) for r in rows):
        raise ValueError("holdout rows require only public observations, episode seeds and terminal WDL")
    if {r["episodeSeed"] for r in rows}!=HOLDOUT:raise ValueError("exact eight preregistered holdout seeds required")
    for row in rows:
        o=row["obs"];observation(o,len(o["legal_mask"]));strict_projection(o)
    paths=(base,candidate,bankfile)
    pins=tuple(architecture[k].lower() for k in ("baseSha256","candidateSha256","bankSha256"))
    if tuple(map(sha,paths))!=pins:raise ValueError("holdout model or AST bank digest mismatch")
    if architecture["version"]!=5:raise ValueError("unsupported architecture")
    rules=json.loads(bankfile.read_text(encoding="utf-8-sig"))
    old_threads=torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]), torch.device("cpu"), torch.inference_mode():
            def evaluate(path):
                torch.manual_seed(0)
                m=core.ReshadowOmegaModel(rules,d_model=architecture["dim"],n_heads=architecture["heads"],
                    n_layers=architecture["layers"],arch_version=architecture["version"]).eval()
                raw=torch.load(path,map_location="cpu",weights_only=True)
                if not isinstance(raw,dict) or not raw or not all(isinstance(k,str) and torch.is_tensor(v) for k,v in raw.items()):
                    raise ValueError("raw Omega state dict required")
                m.load_state_dict(raw,strict=True)
                mask=None
                if architecture.get("heldOutIndices"):
                    idx=architecture["heldOutIndices"]
                    if any(type(i) is not int or not 0<=i<m.num_cards for i in idx):
                        raise ValueError("invalid heldout index")
                    mask=torch.zeros(m.num_cards,dtype=torch.bool);mask[idx]=True
                tables=m.ast_enc.compute_card_tables(training_mode=False,zero_shot_mask=mask)
                result=[]
                for row in rows:
                    inp=_encode(row["obs"],m.num_cards)
                    pol,z,*_=m(*inp,training_mode=False,apply_id_dropout=False,compute_aux=False,
                               return_context=False,precomputed_tables=tables,zero_shot_mask=mask)
                    if not torch.isfinite(pol).all() or z.shape!=(1,3) or not torch.isfinite(z).all():
                        raise ValueError("invalid public model outputs")
                    logp=z[0].double().log_softmax(0);probs=logp.exp();y=row["label"]
                    onehot=torch.zeros(3,dtype=torch.float64);onehot[y]=1.
                    result.append((pol.cpu().clone(),dict(probabilities=probs.tolist(),
                                   nll=float(-logp[y]),brier=float((probs-onehot).square().sum()))))
                return result
            before,after=evaluate(base),evaluate(candidate)
            by={seed:[] for seed in sorted(HOLDOUT)}
            for i,((bp,b),(cp,c),r) in enumerate(zip(before,after,rows)):
                if not torch.equal(bp,cp):raise ValueError("policy logits differ on held-out root")
                by[r["episodeSeed"]].append(dict(rowOrdinal=i,label=r["label"],base=b,candidate=c))
            def reduce(rr):
                return {side:{k:mean(r[side][k] for r in rr) for k in ("nll","brier")}
                        for side in ("base","candidate")}
            seeds={s:dict(rows=len(rr),predictions=rr,**reduce(rr)) for s,rr in by.items()}
            summary=reduce(list(seeds.values()))
            summary["candidateMinusBase"]={k:summary["candidate"][k]-summary["base"][k] for k in ("nll","brier")}
            if tuple(map(sha,paths))!=pins:raise RuntimeError("inputs changed while scoring")
            return dict(schema="reshadow-v6-terminal-public-WDL-holdout/v1",labelOrder=["loss","draw","win"],
                summary=summary,perSeed=seeds,rows=len(rows),games=len(seeds),policyLogitsBitwiseIdentical=True,
                scoring="Natural-log NLL; multiclass Brier sum over 3 outcomes. Per-game mean across roots, then equal game weights.",
                optimizationSteps=0,baseSha256=pins[0],candidateSha256=pins[1],bankSha256=pins[2])
    finally:torch.set_num_threads(old_threads)