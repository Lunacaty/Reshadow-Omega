"""V6-C auxiliary step. The caller must verify autonomous provenance/replays first.
This module never reads trajectories, terminal secrets, search traces or teacher labels.
"""
import hashlib
import json
import math
from pathlib import Path

import torch
import torch.nn.functional as F
import omega_core as core

LR = 1e-3  # fixed before any training or evaluation result
FIELDS = ("card_idx", "pad_mask", "feats", "own_bag", "opp_bag", "opp_clan",
          "act_kind", "act_src", "act_dst", "act_feats", "legal_mask")


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _encode(obs, n):
    if set(obs) != set(FIELDS):
        raise ValueError("public observation schema mismatch")
    def t(name, dtype, shape):
        raw = torch.as_tensor(obs[name])
        if not torch.isfinite(raw).all():
            raise ValueError("invalid " + name)
        if dtype == torch.bool and not ((raw == 0) | (raw == 1)).all():
            raise ValueError("non-binary mask " + name)
        if dtype == torch.long and not (raw == raw.to(torch.long)).all():
            raise ValueError("non-integral indices " + name)
        if raw.numel() != math.prod(shape):
            raise ValueError("incorrect element count: " + name)
        canonical = tuple(shape[1:])
        if raw.ndim > 1 and tuple(raw.shape) != canonical and tuple(raw.shape) != tuple(shape):
            raise ValueError("incorrect dimensions: " + name)
        return raw.to(dtype).reshape(shape)
    num = len(obs["legal_mask"])
    if not 2 <= num <= 4096:
        raise ValueError("invalid action support size")
    S, D, A = core.MAX_TOKENS, core.FEAT_DIM, core.ACT_FEAT_DIM
    i, b, f = torch.long, torch.bool, torch.float32
    fields = (t("card_idx",i,(1,S)), t("pad_mask",b,(1,S)), t("feats",f,(1,S,D)),
              t("own_bag",f,(1,n)), t("opp_bag",f,(1,n)), t("opp_clan",i,(1,)),
              t("act_kind",i,(1,num)), t("act_src",i,(1,num)), t("act_dst",i,(1,num)),
              t("act_feats",f,(1,num,A)), t("legal_mask",b,(1,num)))
    if fields[1].all() or fields[-1].sum() < 2:
        raise ValueError("empty observation/support")
    if (fields[0] >= n).any() or (fields[0] < -1-n).any():
        raise ValueError("card index outside pinned bank")
    if (fields[3] < 0).any() or (fields[4] < 0).any():
        raise ValueError("negative deck count")
    return fields


def run_step(base_pt, bank_path, architecture, rows, output_dir):
    """Single supervised pairwise-logistic step using masked SAME-root action logits.

    Rows are emitted by the verified autonomous evidence parser only. This is
    not PPO and does not assert any improved playing strength.
    """
    base, bankfile, dest = map(Path, (base_pt, bank_path, output_dir))
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    if not rows:
        raise ValueError("no accepted autonomous target; no output")
    if not dest.parent.is_dir():
        raise ValueError("output parent does not exist")
    base_sha, bank_sha = sha(base), sha(bankfile)
    if base_sha != architecture["baseSha256"].lower() or bank_sha != architecture["bankSha256"].lower():
        raise ValueError("pinned checkpoint or AST bank mismatch")
    bank = json.loads(bankfile.read_text(encoding="utf-8-sig"))
    if int(architecture["version"]) != 5:
        raise ValueError("unsupported inference architecture")
    raw = torch.load(base, map_location="cpu", weights_only=True)
    if not isinstance(raw, dict) or not raw or not all(isinstance(k,str) and torch.is_tensor(v) for k,v in raw.items()):
        raise ValueError("raw plain Omega state dict required")
    old_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]), torch.device("cpu"):
            torch.manual_seed(0)
            model = core.ReshadowOmegaModel(bank, d_model=architecture["dim"], n_heads=architecture["heads"],
                    n_layers=architecture["layers"], arch_version=architecture["version"]).eval()
            model.load_state_dict(raw, strict=True)
            for name, p in model.named_parameters():
                p.requires_grad_(name.startswith(("pol_hid.", "pol_out.")))
            params = [p for p in model.parameters() if p.requires_grad]
            data = []
            for row in rows:
                o = _encode(row["obs"], model.num_cards)
                a, c, m = row["candidateIndex"], row["controlIndex"], row["margin"]
                if type(a) != int or type(c) != int or not (0 <= a < o[-1].numel() and 0 <= c < o[-1].numel()) or a == c or not (o[-1][0,a] and o[-1][0,c]):
                    raise ValueError("distinct legal pair required")
                if type(m) not in (float,int) or not 0 < m <= 1:
                    raise ValueError("positive finite replay-proven margin required")
                data.append((o,a,c,float(m)))
            mask = None
            if architecture.get("heldOutIndices"):
                idx = architecture["heldOutIndices"]
                if any(type(v) != int or not 0 <= v < model.num_cards for v in idx):
                    raise ValueError("invalid held-out index")
                mask = torch.zeros(model.num_cards, dtype=torch.bool)
                mask[idx] = True
            with torch.no_grad():
                tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=mask)
            def forward():
                ds = []
                for ob, a, c, _ in data:
                    logits = model(*ob, training_mode=False, output_mode=2, apply_id_dropout=False,
                                   precomputed_tables=tables, zero_shot_mask=mask)[0].float()
                    if not torch.isfinite(logits[ob[-1]]).all():
                        raise ValueError("nonfinite legal logits")
                    # log P(candidate)/P(control) on the same masked support; normalizer cancels.
                    ds.append(logits[0,a] - logits[0,c])
                return torch.stack(ds)
            weights = torch.tensor([x[3] for x in data])
            weights = weights / weights.sum()
            opt = torch.optim.SGD(params, lr=LR)
            before = forward()
            loss = (F.softplus(-before) * weights).sum()
            loss.backward()
            norm = torch.sqrt(sum(p.grad.detach().square().sum() for p in params if p.grad is not None)).item()
            if not math.isfinite(norm) or norm <= 0:
                raise ValueError("zero/nonfinite policy gradient")
            opt.step()
            with torch.no_grad():
                after = forward()
                loss_after = (F.softplus(-after)*weights).sum()
            if not (torch.isfinite(after).all() and loss_after < loss.detach()):
                raise ValueError("step did not lower training preference loss")
            state = model.state_dict()
            changed = sorted(k for k, v in state.items() if not torch.equal(v,raw[k]))
            if not changed or not all(k.startswith(("pol_out.","pol_hid.")) for k in changed):
                raise ValueError("unexpected model change outside pairwise policy head")
            if sha(base) != base_sha:
                raise RuntimeError("input checkpoint changed concurrently")
            dest.mkdir(exist_ok=False)
            pt, rnet = dest/"candidate.pt", dest/"candidate.rnet"
            torch.save(state, pt)
            model.export_rnet(str(rnet), zero_shot_mask=mask)
            reread = torch.load(pt, map_location="cpu", weights_only=True)
            if reread.keys() != state.keys() or any(not torch.equal(reread[k], v) for k,v in state.items()):
                raise RuntimeError("checkpoint roundtrip mismatch")
            result = dict(schema="reshadow-v6c-omega-step/v1", objective="paired-route-root-action-preference",
                ppoControl="base checkpoint; identical inputs; no PPO optimizer step", ppoSteps=0,
                auxiliarySteps=1, inputs=len(rows), learningRate=LR, gradientNorm=norm,
                changedKeys=changed, lossBefore=float(loss.detach()), lossAfter=float(loss_after),
                logOddsBefore=before.detach().tolist(), logOddsAfter=after.tolist(),
                baseSha256=base_sha, bankSha256=bank_sha, candidatePtSha256=sha(pt),
                candidateRnetSha256=sha(rnet), checkpointRoundtrip=True)
            with (dest/"step.json").open("x",encoding="utf-8") as f:
                json.dump(result,f,sort_keys=True,indent=2,allow_nan=False)
            return result
    finally:
        torch.set_num_threads(old_threads)