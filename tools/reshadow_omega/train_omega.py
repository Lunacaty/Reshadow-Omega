import argparse
import copy
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from training_state import atomic_save, capture_rng, load_training_state, restore_rng, training_identity
from training_columns import (
    ACTION_COLUMNS, CONTINUATION_PAGE, COLUMN_TYPES, DecisionPages, DoubleBufferedBatches, load_columnar_splits,
    materialize_episode_frames, split_episode_frames,
)
from gpu_timeslice import gpu_slice

from omega_core import (
    cuda_amp_dtype,
    smoothed_wdl_cross_entropy,
    ACT_FEAT_DIM,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    DEFAULT_D_MODEL, DEFAULT_N_HEADS, DEFAULT_N_LAYERS, hl_gauss_targets,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
    use_checkpoint_semantics,
)
from omega_optim import HybridMuonAdamW, ModelEma, adam_decay_exempt
from v7_her_goals import extract_hindsight_goals


def build_traj_dtype(num_cards: int) -> np.dtype:
    return np.dtype([
        ("wdl", "u1"),
        ("opp_clan", "u1"),
        ("act_cnt", "u1"),
        ("phase_flag", "u1"),
        ("card_idx", "<i2", (MAX_TOKENS,)),
        ("pad_mask", "u1", (MAX_TOKENS,)),
        ("feats", "<f4", (MAX_TOKENS, FEAT_DIM)),
        ("own_bag", "u1", (num_cards,)),
        ("opp_bag", "u1", (num_cards,)),
        ("act_kind", "u1", (MAX_ACTIONS,)),
        ("act_src", "u1", (MAX_ACTIONS,)),
        ("act_dst", "u1", (MAX_ACTIONS,)),
        ("act_feats", "<f4", (MAX_ACTIONS, ACT_FEAT_DIM)),
        ("legal_mask", "u1", (MAX_ACTIONS,)),
        ("target_pol", "<f4", (MAX_ACTIONS,)),
        ("true_opp_hid_bag", "u1", (num_cards,)),
        ("true_slot_cards", "<i2", (MAX_TOKENS,)),
        ("aux_targets", "<f4", (4,)),
        ("head_idx", "u1"),
        ("dyn_valid", "u1"),
        ("chosen_action", "<i2"),
        ("dyn_pad", "<u2"),
        ("dyn_scalars", "<f4", (8,)),
        ("dyn_hand_transform", "<i2", (9,)),
    ])


def load_trajectory_splits(paths, dtype, cache_directory=None, split_sources=None, *, verify_cache=False):
    if cache_directory:
        return load_columnar_splits(paths, dtype, cache_directory, split_sources, verify_cache=verify_cache)
    sources = paths if split_sources is None else split_sources
    selected = {Path(path).resolve() for path in paths}
    groups = [[frame for frame in group if frame[2] in selected]
              for group in split_episode_frames(sources, dtype)]
    if split_sources is None and not all(groups):
        raise ValueError("Train and validation both require independent episodes")
    return (*[materialize_episode_frames(group, dtype) for group in groups], *map(len, groups))


def evaluate_belief_recall(model: ReshadowOmegaModel, data: np.ndarray, device: torch.device,
                           non_token_mask: torch.Tensor, train_data: np.ndarray,
                           *, zero_shot_mask=None, batch_size: int = 256) -> dict:
    model.eval()
    turns = data["feats"][:, 0, 1] * 10.0
    mid_idx = np.where((turns >= 4.5) & (data["true_opp_hid_bag"].sum(axis=1) >= 5))[0]
    if len(mid_idx) == 0:
        mid_idx = np.arange(min(len(data), 512))
    else:
        # val_data 是按轨迹文件顺序直接拼接的（boot → drill → dagger → gumbel gen1..N），
        # 直接取前 1024 条会让 Gate 4A 的召回率**只反映最早那个分片**的质量，
        # 最新自对弈分片上的信念退化完全测不出来。改为等步长系统抽样，覆盖全部切片。
        if len(mid_idx) > 1024:
            pick = np.linspace(0, len(mid_idx) - 1, 1024).round().astype(np.int64)
            mid_idx = mid_idx[np.unique(pick)]

    sub = data[mid_idx]
    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.bfloat16
    with torch.no_grad(), gpu_slice("learning", torch.cuda.synchronize if use_amp else None):
        deck_post_parts = []
        slot_logits_parts = []
        tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
        step_bs = max(1, int(batch_size))
        for st in range(0, len(sub), step_bs):
            chunk = sub[st:st + step_bs]
            c_idx = torch.from_numpy(chunk["card_idx"].astype(np.int64)).to(device)
            p_msk = torch.from_numpy(chunk["pad_mask"] != 0).to(device)
            e_fts = torch.from_numpy(chunk["feats"].copy()).to(device)
            own_b = torch.from_numpy(chunk["own_bag"].astype(np.float32)).to(device)
            opp_b = torch.from_numpy(chunk["opp_bag"].astype(np.float32)).to(device)
            clan_c = torch.from_numpy(chunk["opp_clan"].astype(np.int64)).to(device)
            a_knd = torch.from_numpy(chunk["act_kind"].astype(np.int64)).to(device)
            a_src = torch.from_numpy(chunk["act_src"].astype(np.int64)).to(device)
            a_dst = torch.from_numpy(chunk["act_dst"].astype(np.int64)).to(device)
            a_fts = torch.from_numpy(chunk["act_feats"].copy()).to(device)
            l_msk = torch.from_numpy(chunk["legal_mask"] != 0).to(device)
            with torch.amp.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                _, _, _, _, dp, sl, _ = model(
                    c_idx, p_msk, e_fts, own_b, opp_b, clan_c, a_knd, a_src, a_dst, a_fts, l_msk,
                    training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=tables,
                )
            deck_post_parts.append(dp.float())
            if sl is not None:
                slot_logits_parts.append(sl.float())
        deck_post = torch.cat(deck_post_parts, dim=0)
        slot_logits = torch.cat(slot_logits_parts, dim=0) if slot_logits_parts else None
        opp_b = torch.from_numpy(sub["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(sub["opp_clan"].astype(np.int64)).to(device)
        true_bag = torch.from_numpy(sub["true_opp_hid_bag"].astype(np.float32)).to(device)

        card_clan = model.card_clan_idx.unsqueeze(0)
        legal = non_token_mask.bool().unsqueeze(0) & ((clan[:, None] == 0)
                | (card_clan == 0) | (card_clan == clan[:, None])) & (opp_b < 3)
        if zero_shot_mask is not None:
            legal = legal & (~zero_shot_mask.to(device=device, dtype=torch.bool).unsqueeze(0))
        top_k = min(10, legal.shape[1])
        topk_pred = deck_post.masked_fill(~legal, -1).topk(k=top_k, dim=-1).indices
        true_present = (true_bag > 0.5).float()

        hits_model = (torch.gather(true_present, 1, topk_pred) * legal.gather(1, topk_pred)).sum(dim=-1)
        total_distinct = true_present.sum(dim=-1).clamp(min=1.0)
        model_recall = (hits_model / total_distinct).mean().item()

        num_constructible = non_token_mask.sum().item()
        uniform_recall = top_k / max(1.0, num_constructible)
        legal_count = legal.sum(dim=-1).clamp_min(1)
        clan_uniform = ((top_k / legal_count).clamp_max(1) * (true_present * legal).sum(dim=-1) / total_distinct).mean().item()
        train_clans = train_data["opp_clan"]
        train_bags = train_data["true_opp_hid_bag"]
        frequency = np.zeros((8, train_bags.shape[1]), dtype=np.int64)
        for st in range(0, len(train_clans), 65536):
            c_chunk = np.clip(np.asarray(train_clans[st:st + 65536], dtype=np.int64), 0, 7)
            b_chunk = np.asarray(train_bags[st:st + 65536]) > 0
            for clan_id in range(8):
                mask = c_chunk == clan_id
                if mask.any():
                    frequency[clan_id] += b_chunk[mask].sum(axis=0, dtype=np.int64)
        freq = torch.as_tensor(frequency, device=device)[clan.clamp(0, 7)]
        freq_idx = freq.masked_fill(~legal, -1).topk(k=top_k, dim=-1).indices
        freq_recall = ((true_present.gather(1, freq_idx) * legal.gather(1, freq_idx)).sum(dim=-1) / total_distinct).mean().item()
        targets = torch.from_numpy(sub["true_slot_cards"].astype(np.int64)).to(device)
        slot_rows, slot_cols = torch.where(targets >= 0)
        slot_metrics = {}
        if len(slot_rows) and slot_logits is not None:
            probs = model.slot_log_probabilities(slot_logits[slot_rows, slot_cols]).exp()
            truth = targets[slot_rows, slot_cols]
            true_prob = probs[torch.arange(len(truth), device=device), truth]
            slot_metrics = {
                "slots": len(truth),
                "slotNll": round(-true_prob.clamp_min(1e-9).log().mean().item(), 4),
                "slotBrier": round((probs.square().sum(dim=-1) - 2 * true_prob + 1).mean().item(), 4),
            }
        ratio = model_recall / max(1e-6, uniform_recall)
        return {
            "samples": int(len(mid_idx)),
            "modelTop10Recall": round(model_recall, 4),
            "uniformTop10Recall": round(uniform_recall, 4),
            "liftOverUniform": round(ratio, 2),
            "clanUniformTop10Recall": round(clan_uniform, 4),
            "trainFrequencyTop10Recall": round(freq_recall, 4),
            **slot_metrics,
        }


def value_surprise_replay_weights(wdl_logits, wdl_targets, valid, mix):
    # Integrate over a uniform/surprise replay mixture with partial importance correction.
    probabilities = F.softmax(wdl_logits.detach().float(), dim=-1)
    expected_score = probabilities[:, 2] + 0.5 * probabilities[:, 1]
    surprise = (expected_score - wdl_targets.float() / 2).abs()
    valid_weights = valid.float()
    mean_surprise = (surprise * valid_weights).sum() / valid_weights.sum().clamp_min(1)
    relative_surprise = torch.where(mean_surprise > 1e-6, surprise / mean_surprise.clamp_min(1e-6), 1.0)
    relative_mass = (1 - mix) + mix * relative_surprise
    return torch.where(valid, relative_mass.clamp(0.25, 4).sqrt(), torch.ones_like(relative_mass))


def terminal_head_losses(wdl_logits, wdl_targets, auxiliary_predictions, auxiliary_targets, valid, replay_weights=None, label_smooth=0.0):
    weights = valid.to(dtype=torch.float32)
    denominator = weights.sum().clamp_min(1)
    if label_smooth > 0.0:
        lbl = wdl_targets.clamp(0, 2).long()
        logp = F.log_softmax(wdl_logits.float(), dim=-1)
        chosen = logp.gather(-1, lbl.unsqueeze(-1)).squeeze(-1)
        opposite = logp.gather(-1, (2 - lbl).unsqueeze(-1)).squeeze(-1)
        draw_sym = 0.5 * (logp[..., 0] + logp[..., 2])
        smooth_other = torch.where(lbl == 1, draw_sym, opposite)
        outcome_rows = -((1.0 - label_smooth) * chosen + label_smooth * smooth_other)
    else:
        outcome_rows = smoothed_wdl_cross_entropy(wdl_logits, wdl_targets)
    outcome_weights = weights if replay_weights is None else weights * replay_weights
    outcome_loss = (outcome_rows * outcome_weights).sum() / outcome_weights.sum().clamp_min(1e-6)
    safe_auxiliary = torch.where(valid.unsqueeze(-1), auxiliary_targets, torch.zeros_like(auxiliary_targets))
    auxiliary_rows = F.smooth_l1_loss(auxiliary_predictions.float(), safe_auxiliary, reduction="none").mean(dim=-1)
    auxiliary_loss = (auxiliary_rows * weights).sum() / denominator
    return outcome_loss, auxiliary_loss


def policy_target_loss(log_probabilities, targets, row_weights=None, legal_mask=None):
    valid = targets.sum(dim=-1) > 0
    if legal_mask is not None:
        valid = valid & (legal_mask.sum(dim=-1) > 1)
    weights = valid.float()
    if row_weights is not None:
        weights = weights * row_weights
    return (-(targets * log_probabilities).sum(dim=-1) * weights).sum() / weights.sum().clamp_min(1)


def recorded_choice_rows(phase_flags, chosen_actions):
    phase = phase_flags & 3
    return (phase >= 1) & (phase <= 2) & (((phase_flags >> 4) & 7) == 4) & (chosen_actions >= 0)


def terminal_choice_policy_loss(logits, behavior_policy, chosen_actions, wdl_logits, outcomes, eligible):
    # The behavior distribution identifies the options available at this selection prefix.
    chosen = chosen_actions.clamp(0, logits.shape[-1] - 1).unsqueeze(-1)
    old_prob = behavior_policy.gather(1, chosen).squeeze(-1)
    eligible = eligible & (chosen_actions < logits.shape[-1]) & (old_prob > 0)
    restricted = logits.float().masked_fill(behavior_policy <= 0, -1e9)
    log_prob = F.log_softmax(restricted, dim=-1).gather(1, chosen).squeeze(-1)
    ratio = (log_prob - old_prob.clamp_min(1e-8).log()).clamp(-12, 4).exp()
    wdl = F.softmax(wdl_logits.detach().float(), dim=-1)
    advantage = outcomes.float() / 2.0 - (wdl[:, 2] + 0.5 * wdl[:, 1])
    improvement = torch.minimum(ratio * advantage, ratio.clamp(0.8, 1.2) * advantage)
    return -(improvement * eligible).sum() / eligible.sum().clamp_min(1)


def train_pipeline(args):
    with ExitStack() as batch_scope:
        return _train_pipeline(args, batch_scope)


def _train_pipeline(args, batch_scope):
    if os.environ.get("OMEGA_GPU_SLICE_DIRECTORY") and (args.prefetch_training or args.preload_training):
        raise ValueError("GPU microbatch arbitration requires on-demand batches without independent CUDA prefetch")
    if args.prefetch_training and args.preload_training:
        raise ValueError("Select either preloaded columns or bounded double buffering")
    if args.calibrate_wdl and not args.calibration_traj_files:
        raise ValueError("WDL calibration requires independent --calibration-traj-files")
    if not 0 <= args.policy_prior_weight <= 1:
        raise ValueError("Policy-prior weight must be in [0,1]")
    if not 0 <= args.value_surprise_mix <= 1:
        raise ValueError("Value surprise replay mix must be in [0,1]")
    if args.checkpoint_every < 1 or args.stop_after_steps < 0:
        raise ValueError("Checkpoint interval must be positive and stop step nonnegative")
    identity = training_identity(args)
    if args.verify_preloaded_batches and not args.preload_training:
        raise ValueError("Batch verification requires --preload-training")
    if args.deterministic:
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        torch.use_deterministic_algorithms(True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.set_float32_matmul_precision("highest" if args.deterministic else "high")
        torch.backends.cudnn.allow_tf32 = not args.deterministic
        env_bs = os.environ.get("OMEGA_TRAIN_BATCH_SIZE")
        if env_bs:
            args.batch_size = max(16, int(env_bs))
        elif args.batch_size > 128 and torch.cuda.get_device_properties(device).total_memory <= 17 * (1024 ** 3):
            args.batch_size = 128
        if getattr(args, "auto_prefetch_training", False) and not args.preload_training and not os.environ.get("OMEGA_GPU_SLICE_DIRECTORY"):
            args.prefetch_training = True
    if args.prefetch_training and device.type != "cuda":
        raise ValueError("--prefetch-training requires CUDA")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    use_checkpoint_semantics(ast_bank, args.init_ckpt)
    if args.omega_v4 is not None:
        ast_bank["omegaV4"] = args.omega_v4
        ast_bank["clanDeckContext"] = args.omega_v4
    elif not args.init_ckpt:
        ast_bank["omegaV4"] = True
    if args.sv2_rule_features is not None:
        if args.sv2_rule_features and not ast_bank.get("omegaV4"):
            raise ValueError("--sv2-rule-features requires Omega V4")
        ast_bank["sv2RuleFeatures"] = args.sv2_rule_features
    ast_bank["semanticMode"] = args.semantics
    if getattr(args, "deep_ast_attention", False):
        ast_bank["deepAstAttention"] = True
    if getattr(args, "ast_tree_bias", None) is not None:
        ast_bank["astTreeBias"] = bool(args.ast_tree_bias)
    if getattr(args, "ast_meta_root", None) is not None:
        ast_bank["astMetaRoot"] = bool(args.ast_meta_root)
    if getattr(args, "ast_rel_pos", None) is not None:
        ast_bank["astRelPos"] = bool(args.ast_rel_pos)
    if getattr(args, "semantic_deck_belief", False):
        ast_bank["semanticDeckBelief"] = True
    if getattr(args, "action_set_block", False):
        ast_bank["actionSetBlock"] = True
    if getattr(args, "slot_capacity", False):
        ast_bank["slotCapacity"] = True
    if getattr(args, "history_belief", False):
        ast_bank["slotCapacity"] = True
        ast_bank["historyBelief"] = True
    d_model = getattr(args, "d_model", None)
    n_heads = getattr(args, "n_heads", None)
    n_layers = getattr(args, "n_layers", None)
    arch_version = getattr(args, "arch_version", None)
    if args.init_ckpt and os.path.exists(args.init_ckpt) and any(v is None for v in (d_model, n_heads, n_layers, arch_version)):
        inf_d, inf_h, inf_l, inf_v = infer_model_config_from_checkpoint(args.init_ckpt)
        d_model = inf_d if d_model is None else d_model
        n_heads = inf_h if n_heads is None else n_heads
        n_layers = inf_l if n_layers is None else n_layers
        arch_version = inf_v if arch_version is None else arch_version
    model = ReshadowOmegaModel(
        ast_bank,
        d_model=DEFAULT_D_MODEL if d_model is None else int(d_model),
        n_heads=DEFAULT_N_HEADS if n_heads is None else int(n_heads),
        n_layers=DEFAULT_N_LAYERS if n_layers is None else int(n_layers),
        arch_version=2 if arch_version is None else int(arch_version),
        pol_heads=int(getattr(args, "pol_heads", 4)),
    ).to(device)
    if args.init_ckpt and os.path.exists(args.init_ckpt):
        load_compatible_state_dict(model, args.init_ckpt, ast_bank, device)
        if args.upgrade_ast_parents:
            model.ast_enc.configure_ast_parents(True)
    model.wdl_dropout = float(getattr(args, "wdl_dropout", 0.0) or 0.0)
    pol_prior_scale = float(getattr(args, "pol_prior_scale", 0.0) or 0.0)
    if pol_prior_scale > 0.0:
        model.init_pol_prior(pol_prior_scale, seed=20261210)
    wdl_prior_scale = float(getattr(args, "wdl_prior_scale", 0.0) or 0.0)
    if wdl_prior_scale > 0.0:
        model.init_wdl_prior(wdl_prior_scale, seed=20261211)
    pop_iso = bool(getattr(args, "pop_member_isolation", False))
    if pop_iso:
        assert model.pol_heads > 1, "--pop-member-isolation requires --pol-heads > 1"
        assert model.pol_member_w2 is not None and model.wdl_member_w2 is not None, (
            "Hard assertion failed: per-member adapter/value parameters missing on model"
        )
    if wdl_prior_scale > 0.0 and model.pol_heads > 1:
        assert model.wdl_prior_w2.abs().max().item() > 0.0, (
            "Hard assertion failed: wdl_prior_w2 is all zero despite --wdl-prior-scale > 0"
        )

    num_cards = model.num_cards
    zero_shot_mask = torch.zeros(num_cards, dtype=torch.bool, device=device)
    if args.zero_shot_indices:
        for idx in args.zero_shot_indices:
            if 0 <= idx < num_cards:
                zero_shot_mask[idx] = True
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0
    has_zero_shot = bool(zero_shot_mask.any())

    anchor_model = None
    if args.rnad_anchor and os.path.exists(args.rnad_anchor):
        anchor_model = copy.deepcopy(model).to(device)
        load_compatible_state_dict(anchor_model, args.rnad_anchor, ast_bank, device)
        anchor_model.eval()
        for p in anchor_model.parameters():
            p.requires_grad_(False)

    # 多山头排斥档案库（Quality-Diversity / Min-KL Bounded Repulsion）：
    # 支持任意 K 个已封存局部最优检查点；仅对离当前策略最近的那个山头施加有界排斥，
    # 一旦远离所有已存山头超过 repel_kl_cap（默认 0.80 nats），排斥梯度自动归零，让模型自由收敛到新山头。
    repel_models = []
    if getattr(args, "repel_ckpts", None):
        for rpath in args.repel_ckpts:
            if rpath and os.path.exists(rpath):
                rm = copy.deepcopy(model).to(device)
                load_compatible_state_dict(rm, rpath, ast_bank, device)
                rm.eval()
                for p in rm.parameters():
                    p.requires_grad_(False)
                repel_models.append(rm)

    # 按卡组粒度归类（14 套标准构筑向量做 Argmax 最近邻归类，避免同职业近亲构筑误伤）：
    # 同时服务于：1) --repel-decks 精准排斥；2) --locked-decks 锁定卡组 2x R-NaD 锚定；3) 验证集分卡组 peakKl/stepKl/entropy 诊断
    all_deck_names = []
    all_deck_vecs = None
    all_deck_is_repel = None
    all_deck_is_locked = None
    repel_decks_arg = getattr(args, "repel_decks", None)
    locked_decks_arg = getattr(args, "locked_decks", None)
    decks_dir = getattr(args, "repel_decks_dir", None)
    if not decks_dir:
        decks_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "game", "decks", "ladder-sv2-01")
    if os.path.isdir(decks_dir):
        cid_to_idx = {}
        for idx_c, cobj in enumerate(ast_bank.get("cards", [])):
            cid_val = cobj.get("cardId") if isinstance(cobj, dict) else None
            if cid_val is not None:
                cid_to_idx[int(cid_val)] = idx_c
        wanted_repel = {}
        for raw_item in (repel_decks_arg or "").split(","):
            raw_item = raw_item.strip()
            if not raw_item:
                continue
            if ":" in raw_item:
                dn_part, mult_part = raw_item.rsplit(":", 1)
                dn_part = dn_part.strip()
                try:
                    mult_val = max(0.0, float(mult_part.strip()))
                except ValueError:
                    mult_val = 1.0
                if dn_part:
                    wanted_repel[dn_part] = mult_val
            else:
                wanted_repel[raw_item] = 1.0
        wanted_locked = {s.strip() for s in (locked_decks_arg or "").split(",") if s.strip()}
        vecs = []
        r_flags = []
        l_flags = []
        for fn in sorted(os.listdir(decks_dir)):
            if not fn.endswith(".deck.json"):
                continue
            try:
                dj = json.load(open(os.path.join(decks_dir, fn), encoding="utf-8"))
                dname = str(dj.get("name", "")).strip()
                v = np.zeros(num_cards, dtype=np.float32)
                for item in dj.get("cards", []):
                    cid_val = int(item.get("card_id", item.get("cardId", -1)))
                    cnt_val = float(item.get("count", 1))
                    if cid_val in cid_to_idx:
                        v[cid_to_idx[cid_val]] += cnt_val
                norm = float(np.linalg.norm(v))
                if norm > 1e-6:
                    all_deck_names.append(dname)
                    vecs.append(v / norm)
                    r_flags.append(float(wanted_repel.get(dname, 0.0)))
                    l_flags.append(dname in wanted_locked)
            except Exception:
                pass
        if vecs:
            all_deck_vecs = torch.from_numpy(np.stack(vecs, axis=0)).to(device)
            if wanted_repel and any(x > 0.0 for x in r_flags):
                all_deck_is_repel = torch.tensor(r_flags, dtype=torch.float32, device=device)
            if wanted_locked and any(l_flags):
                all_deck_is_locked = torch.tensor(l_flags, dtype=torch.float32, device=device)

    non_token_mask = (~model.card_is_token).float()
    bel_card_mask = non_token_mask.masked_fill(zero_shot_mask, 0.0)
    trajectory_dtype = build_traj_dtype(num_cards)
    bc_train = None
    if not 0 <= args.replay_bc_fraction < 1:
        raise ValueError("Replay BC fraction must be in [0, 1)")
    if args.replay_bc_fraction > 0 and not args.replay_bc_file:
        raise ValueError("Positive BC fraction requires --replay-bc-file")
    active_traj_files = [p for p in args.traj_files if os.path.exists(p) and os.path.getsize(p) > 0]
    if not active_traj_files:
        active_traj_files = list(args.traj_files)
    split_sources = [*active_traj_files, args.replay_bc_file] if args.replay_bc_file else None
    train_data, val_data, train_episodes, val_episodes = load_trajectory_splits(
        active_traj_files, trajectory_dtype, args.columnar_cache, split_sources, verify_cache=args.verify_cache)
    bc_train, bc_val = None, None
    effective_replay_fraction = float(args.replay_bc_fraction)
    if args.replay_bc_file:
        if os.path.abspath(args.replay_bc_file) in {os.path.abspath(p) for p in args.traj_files}:
            raise ValueError("BC replay must be supplied separately from the active trajectories")
        bc_train, bc_val, bc_train_episodes, bc_val_episodes = load_trajectory_splits(
            [args.replay_bc_file], trajectory_dtype, args.columnar_cache, split_sources, verify_cache=args.verify_cache)
        # 266.md P0-4：保持主轨迹 val_data 纯净，不将旧 DAgger/BC 验证集无权拼入 val_data（单独评估监控防遗忘）
        if args.replay_bc_fraction:
            train_episodes += bc_train_episodes
        else:
            bc_train = None
    elif getattr(args, "elite_traj_file", None) and float(getattr(args, "elite_fraction", 0.0) or 0.0) > 0.0:
        elite_path = args.elite_traj_file
        if os.path.isfile(elite_path) and os.path.getsize(elite_path) > 0:
            # Independent episode-hash split preserves exact train/val isolation while avoiding duplicate-content errors
            # when an elite episode is still inside the sliding window.
            elite_train, _, elite_tr_ep, _ = load_trajectory_splits(
                [elite_path], trajectory_dtype, args.columnar_cache, None, verify_cache=args.verify_cache)
            if len(elite_train):
                bc_train = elite_train
                effective_replay_fraction = float(args.elite_fraction)
                train_episodes += elite_tr_ep
    cf_train, cf_val = None, None
    if args.counterfactual_weight > 0:
        if not args.counterfactual_file:
            raise ValueError("A counterfactual file is required when that loss is enabled")
        cf_train, cf_val, _, _ = load_trajectory_splits(
            [args.counterfactual_file], trajectory_dtype, args.columnar_cache, verify_cache=args.verify_cache)
        for shard in (cf_train, cf_val):
            if np.any((shard["phase_flag"] & 3) != 3):
                raise ValueError("Ordinary trajectory rows supplied as counterfactual labels")
    if any(np.any((rows["phase_flag"] & 3) == 3) for rows in (train_data, val_data, bc_train) if rows is not None):
        raise ValueError("Counterfactual rows cannot supervise ordinary policy, value or belief")
    total_samples = len(train_data) + len(val_data)

    def transition_loss(rows, training, card_tables=None, eval_model=None):
        def tensor(field, dtype):
            return torch.from_numpy(rows[field].astype(dtype)).to(device)

        target_model = model if eval_model is None else eval_model
        logits = target_model(
            tensor("card_idx", np.int64), tensor("pad_mask", bool), tensor("feats", np.float32),
            tensor("own_bag", np.float32), tensor("opp_bag", np.float32), tensor("opp_clan", np.int64),
            tensor("act_kind", np.int64), tensor("act_src", np.int64), tensor("act_dst", np.int64),
            tensor("act_feats", np.float32), tensor("legal_mask", bool),
            training_mode=training, zero_shot_mask=zero_shot_mask, precomputed_tables=card_tables,
            transition_action=tensor("target_pol", np.float32).argmax(dim=-1))[-1]
        return F.smooth_l1_loss(logits.float(), tensor("aux_targets", np.float32))

    calibration_rows = None
    if args.calibrate_wdl:
        sources = [*(split_sources or args.traj_files), *(args.counterfactual_file and [args.counterfactual_file] or []),
                   *args.calibration_traj_files]
        groups = split_episode_frames(sources, trajectory_dtype)
        calibration_paths = {Path(path).resolve() for path in args.calibration_traj_files}
        calibration_frames = [frame for group in groups for frame in group if frame[2] in calibration_paths]
        training_groups = {frame[6] for group in groups for frame in group if frame[2] not in calibration_paths}
        if any(frame[6] in training_groups for frame in calibration_frames):
            raise ValueError("WDL calibration overlaps the training or model-selection lineage")
        calibration_rows = materialize_episode_frames(calibration_frames, trajectory_dtype)

    train_pages = DecisionPages(train_data)
    replay_pages = None if bc_train is None else DecisionPages(bc_train)
    if not len(train_pages.heads) or not len(val_data):
        raise ValueError("Training requires an active training partition and a validation partition")
    if replay_pages is not None and not len(replay_pages.heads):
        raise ValueError("BC replay was enabled but has no training decisions")

    class _MultiScheduler:
        def __init__(self, scheds):
            self.scheds = [s for s in scheds if s is not None]

        def step(self):
            for s in self.scheds:
                s.step()

        def state_dict(self):
            return {"scheds": [s.state_dict() for s in self.scheds]}

        def load_state_dict(self, state):
            items = state.get("scheds", []) if isinstance(state, dict) else []
            for s, st in zip(self.scheds, items):
                s.load_state_dict(st)

    use_muon = bool(getattr(args, "use_muon", False))
    bc_count_cfg = (min(args.batch_size - 1, round(args.batch_size * effective_replay_fraction))
                    if bc_train is not None else 0)
    active_stride_cfg = max(1, args.batch_size - bc_count_cfg)
    total_steps = max(1, args.epochs * ((len(train_pages.heads) + active_stride_cfg - 1) // active_stride_cfg))
    warmup_steps = max(1, math.ceil(total_steps * 0.03)) if total_steps > 4 else 0

    def lr_factor(step_idx: int) -> float:
        if step_idx < warmup_steps:
            return 0.1 + 0.9 * step_idx / warmup_steps
        progress = min(1.0, (step_idx - warmup_steps) / max(1, total_steps - warmup_steps))
        return 0.08 + 0.46 * (1.0 + math.cos(math.pi * progress))

    if use_muon:
        optimizer = HybridMuonAdamW(model, lr_adam=args.lr, lr_muon=args.lr * 3.5, weight_decay=1e-3)
        scheds = [torch.optim.lr_scheduler.LambdaLR(optimizer.adam, lr_lambda=lr_factor)]
        if optimizer.muon is not None:
            scheds.append(torch.optim.lr_scheduler.LambdaLR(optimizer.muon, lr_lambda=lr_factor))
        scheduler = _MultiScheduler(scheds)
    else:
        wdl_wd = float(getattr(args, "wdl_weight_decay", 1e-4) or 1e-4)
        decay_p, wdl_decay_p, nodecay_p = [], [], []
        for pname, p in model.named_parameters():
            if not p.requires_grad:
                continue
            if adam_decay_exempt(pname, p):
                nodecay_p.append(p)
            elif wdl_wd != 1e-4 and (pname.startswith("wdl_hid.") or pname.startswith("wdl_out.")):
                wdl_decay_p.append(p)
            else:
                decay_p.append(p)
        param_groups = [{"params": decay_p, "weight_decay": 1e-4}]
        if wdl_decay_p:
            param_groups.append({"params": wdl_decay_p, "weight_decay": wdl_wd})
        param_groups.append({"params": nodecay_p, "weight_decay": 0.0})
        optimizer = torch.optim.AdamW(
            param_groups,
            lr=args.lr, fused=(device.type == "cuda"),
        )
        scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda=lr_factor)

    ema_decay = float(getattr(args, "ema_decay", 0.0))
    # 264.md §3.2.2：按总步数自适应收紧 EMA 衰减率，避免短程 Stage 5 微调被 0.995 锁死在旧权重
    if ema_decay > 0.0:
        ema_decay = min(ema_decay, 1.0 - 4.0 / max(20, total_steps))
    ema = ModelEma(model, decay=ema_decay, warmup_steps=min(200, max(1, total_steps // 4))) if ema_decay > 0.0 else None

    use_amp = device.type == "cuda"
    amp_dtype = cuda_amp_dtype(device) if use_amp else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))
    optimizer_parts = optimizer.parts if use_muon else [optimizer]
    clip_groups = [(list(model.parameters()), 2.0)]
    if use_muon:
        clip_groups = [([param for group in part.param_groups for param in group["params"]],
                        10.0 if part is optimizer.muon else 2.0) for part in optimizer_parts]
    anchor_tables = None
    if anchor_model is not None and args.rnad_kl > 0:
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            anchor_tables = anchor_model.ast_enc.compute_card_tables(
                training_mode=False, zero_shot_mask=zero_shot_mask)
    repel_tables = []
    if repel_models:
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            for rm in repel_models:
                repel_tables.append(rm.ast_enc.compute_card_tables(
                    training_mode=False, zero_shot_mask=zero_shot_mask))

    val_pages = DecisionPages(val_data)
    bc_val_pages = DecisionPages(bc_val) if (bc_val is not None and len(bc_val)) else None

    def eval_validation_losses(eval_model: ReshadowOmegaModel, v_data: np.ndarray, pages: DecisionPages = None) -> dict:
        eval_model.eval()
        val_sums = torch.zeros(4, device=device, dtype=torch.float64)
        v_cnt, value_count, policy_count = 0, 0, 0
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            card_tables = eval_model.ast_enc.compute_card_tables(
                training_mode=False, zero_shot_mask=zero_shot_mask
            )
            pages = pages if pages is not None else DecisionPages(v_data)
            for st in range(0, len(pages.heads), args.batch_size):
                heads = pages.heads[st:st + args.batch_size]
                vb = v_data[heads]
                width = pages.width(heads) if pages.wide else 1
                actions = pages.actions(vb, heads, width) if width > 1 else vb
                if len(vb) == 0:
                    continue
                with gpu_slice("learning", torch.cuda.synchronize if device.type == "cuda" else None):
                    c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
                    p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
                    e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
                    own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
                    opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
                    clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
                    a_knd = torch.from_numpy(actions["act_kind"].astype(np.int64)).to(device)
                    a_src = torch.from_numpy(actions["act_src"].astype(np.int64)).to(device)
                    a_dst = torch.from_numpy(actions["act_dst"].astype(np.int64)).to(device)
                    a_fts = torch.from_numpy(actions["act_feats"].copy()).to(device)
                    l_msk = torch.from_numpy(actions["legal_mask"] != 0).to(device)
                    distill_rows = ~recorded_choice_rows(vb["phase_flag"], vb["chosen_action"])
                    target_policies = actions["target_pol"] * distill_rows[:, None]
                    t_pol = torch.from_numpy(target_policies).to(device)
                    t_wdl = torch.from_numpy(vb["wdl"].astype(np.int64)).to(device)
                    t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
                    t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)
                    t_aux = torch.from_numpy(vb["aux_targets"].copy()).to(device)

                    pol_l, wdl_l, _, d_post_l, _, v_slot_l, v_aux_p = eval_model(
                        c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                        training_mode=True, apply_id_dropout=False, zero_shot_mask=zero_shot_mask,
                        wdl_deck_dropout=0.0, precomputed_tables=card_tables
                    )

                    l_pi = torch.where(l_msk, F.log_softmax(pol_l.float(), dim=-1), torch.zeros_like(pol_l, dtype=torch.float32))
                    vp = policy_target_loss(l_pi, t_pol, legal_mask=l_msk)
                    known_policies = int(np.count_nonzero(
                        (target_policies.sum(axis=-1) > 0) & (actions["legal_mask"].sum(axis=-1) > 1)
                    ))
                    terminal_valid = torch.from_numpy((vb["phase_flag"] & 8) == 0).to(device)
                    value_loss, auxiliary_loss = terminal_head_losses(wdl_l, t_wdl, v_aux_p, t_aux, terminal_valid)
                    known_values = int(np.count_nonzero((vb["phase_flag"] & 8) == 0))

                    v_bel_mask = eval_model.belief_candidates(clan, opp_b, zero_shot_mask)
                    vb_deck = eval_model.belief_deck_loss(d_post_l, t_bag, opp_b, v_bel_mask)
                    vb_slot = eval_model.belief_slot_loss(v_slot_l, t_slots, v_bel_mask)
                    vb_loss = vb_deck + 0.35 * vb_slot

                    w_n = len(vb)
                    val_sums[0] += vp.detach().to(torch.float64) * known_policies
                    val_sums[1] += value_loss.detach().to(torch.float64) * known_values
                    val_sums[2] += auxiliary_loss.detach().to(torch.float64) * known_values
                    val_sums[3] += vb_loss.detach().to(torch.float64) * w_n
                    policy_count += known_policies
                    value_count += known_values
                    v_cnt += w_n
        vp_sum, vw_sum, va_sum, vb_sum = val_sums.cpu().tolist()
        d_n = max(1, v_cnt)
        vp_m, vw_m, va_m, vb_m = vp_sum / max(1, policy_count), vw_sum / max(1, value_count), va_sum / max(1, value_count), vb_sum / d_n
        bel_comp_w = 0.0 if getattr(args, "disable_belief_loss", False) else 0.15
        return {
            "valPolicyLoss": round(vp_m, 4),
            "valPolicyRows": policy_count,
            "valWdlLoss": round(vw_m, 4),
            "valAuxLoss": round(va_m, 4),
            "valBeliefLoss": round(vb_m, 4),
            "valComposite": round(vp_m + 0.30 * vw_m + 0.05 * va_m + bel_comp_w * vb_m, 4),
            "valOutcomeRows": value_count,
        }

    t0 = time.time()
    history = []
    best_val_comp = float("inf")
    best_state = None
    best_epoch_metrics = None
    replay_rng = np.random.default_rng(args.seed)
    optimized_rows = replayed_rows = optimizer_steps = optimized_outcome_rows = 0
    first_epoch, next_batch, saved_epoch = 1, 0, None
    state_path = args.out_ckpt + ".training-state.pt"
    if args.resume_training_state:
        saved = load_training_state(args.resume_training_state, identity)
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        # 232.md 维度8 P0 修复：--use-muon 时 scheduler 为 None，需判空保护并同步恢复 ema 状态
        if scheduler is not None and saved.get("scheduler") is not None:
            scheduler.load_state_dict(saved["scheduler"])
        if ema is not None and saved.get("ema") is not None:
            ema.shadow.load_state_dict(saved["ema"])
            ema.num_updates = int(saved.get("ema_updates", ema.num_updates))
        scaler.load_state_dict(saved["scaler"])
        history, best_val_comp = saved["history"], saved["best_val_comp"]
        best_state, best_epoch_metrics = saved["best_state"], saved["best_epoch_metrics"]
        optimized_rows, replayed_rows, optimizer_steps, optimized_outcome_rows = saved["counts"]
        first_epoch, next_batch = saved["epoch"], saved["next_batch"]
        replay_rng.bit_generator.state = saved["replay_rng"]
        saved_epoch = saved["epoch_state"]
        restore_rng(saved["rng"])

    def checkpoint(epoch, offset, epoch_state):
        atomic_save({"version": 1, "identity": identity, "model": model.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict() if scheduler is not None else None,
            "ema": ema.shadow.state_dict() if ema is not None else None,
            "ema_updates": ema.num_updates if ema is not None else 0,
            "scaler": scaler.state_dict(), "rng": capture_rng(),
            "epoch": epoch, "next_batch": offset, "epoch_state": epoch_state,
            "replay_rng": replay_rng.bit_generator.state, "history": history,
            "best_val_comp": best_val_comp, "best_state": best_state,
            "best_epoch_metrics": best_epoch_metrics,
            "counts": (optimized_rows, replayed_rows, optimizer_steps, optimized_outcome_rows)}, state_path)

    training_columns = replay_columns = None
    preloaded_bytes = 0
    if args.preload_training:
        target_dtypes = {field: torch.from_numpy(np.empty((), dtype=dtype)).dtype
                         for field, dtype in COLUMN_TYPES.items()}
        preloaded_bytes = sum(len(rows) * sum(rows.dtype[field].itemsize for field in COLUMN_TYPES)
                              for rows in (train_data, bc_train) if rows is not None)
        if device.type == "cuda" and preloaded_bytes > torch.cuda.mem_get_info()[0] // 3:
            raise ValueError("Preloaded training columns exceed one third of free GPU memory")
        def preload(rows):
            return {field: torch.from_numpy(rows[field].copy()).to(device) for field in COLUMN_TYPES}
        training_columns = preload(train_data)
        replay_columns = None if bc_train is None else preload(bc_train)

    replay_host = {}
    replay_transfer = None
    if args.prefetch_training and bc_count_cfg > 0:
        for field in COLUMN_TYPES:
            column = bc_train[field]
            dtype = torch.from_numpy(np.empty((), dtype=column.dtype)).dtype
            replay_host[field] = torch.empty((bc_count_cfg, *column.shape[1:]), dtype=dtype, pin_memory=True)

    no_improve_epochs = 0
    early_stop_patience = int(getattr(args, "early_stop_patience", 0) or 0)
    save_resume_state = bool(
        getattr(args, "save_resume_state", False)
        or getattr(args, "resume_training_state", None)
        or int(getattr(args, "stop_after_steps", 0) or 0) > 0
    )
    if anchor_model is not None and args.rnad_kl > 0 and model.ast_enc.id_dropout > 0.15:
        model.ast_enc.id_dropout = 0.15

    v7_her_w = float(getattr(args, "v7_her_weight", 0.0) or 0.0)
    her_train = None
    her_bc = None
    if v7_her_w > 0.0:
        t_her0 = time.time()
        her_train = extract_hindsight_goals(train_data, seed=args.seed)
        if bc_train is not None:
            her_bc = extract_hindsight_goals(bc_train, seed=args.seed + 13)
        n_her_valid = int(her_train[2].sum())
        n_her_cards = int((her_train[1] >= 0).sum())
        print(f"[V7-HER] Extracted hindsight goals in {time.time()-t_her0:.2f}s: valid={n_her_valid}/{len(train_data)} ({100.0*n_her_valid/max(1,len(train_data)):.1f}%), withNovelCard={n_her_cards}", flush=True)

    for epoch in range(first_epoch, args.epochs + 1):
        model.train()
        if saved_epoch is not None:
            ep_perm = saved_epoch["permutation"]
        elif train_pages.wide:
            # Bucket single-page vs multi-page heads into batch-sized chunks, then shuffle chunk order
            # so 99% of batches stay at width=64 without clustering all late-game wide boards at epoch tail.
            single_perm = np.random.permutation(train_pages.single)
            wide_perm = np.random.permutation(train_pages.wide_heads)
            bsz = max(1, int(active_stride_cfg))
            full_end = (len(single_perm) // bsz) * bsz
            chunks = [single_perm[i:i + bsz] for i in range(0, full_end, bsz)]
            wide_full_end = (len(wide_perm) // bsz) * bsz
            chunks.extend(wide_perm[i:i + bsz] for i in range(0, wide_full_end, bsz))
            order = np.random.permutation(len(chunks))
            ordered = [chunks[i] for i in order]
            if full_end < len(single_perm):
                ordered.append(single_perm[full_end:])
            if wide_full_end < len(wide_perm):
                ordered.append(wide_perm[wide_full_end:])
            ep_perm = np.concatenate(ordered)
        else:
            ep_perm = np.random.permutation(train_pages.heads)
        # Accumulate detached metrics on device, transferring once per epoch.
        loss_sums = torch.zeros(9, device=device, dtype=torch.float64)
        outcome_rows = torch.zeros((), device=device, dtype=torch.long)
        n_batches = 0
        cf_rng = np.random.default_rng(args.seed + epoch)
        if saved_epoch is not None:
            loss_sums.copy_(saved_epoch["loss_sums"].to(device))
            n_batches = saved_epoch["batches"]
            cf_rng.bit_generator.state = saved_epoch["cf_rng"]
            saved_epoch = None

        bc_count = (min(args.batch_size - 1, round(args.batch_size * effective_replay_fraction))
                    if bc_train is not None else 0)
        active_stride = max(1, args.batch_size - bc_count)
        raw_batches = (batch_scope.enter_context(DoubleBufferedBatches(train_data, ep_perm, next_batch, active_stride, device))
                       if args.prefetch_training else
                       ((start, ep_perm[start:start + active_stride], None, None)
                        for start in range(next_batch, len(ep_perm), active_stride)))
        def _split_wide_batches():
            for start, active_indices, buffered_batch, buffered_columns in raw_batches:
                if train_pages.wide and len(active_indices) > 4:
                    w_check = train_pages.width(active_indices)
                    if w_check > 1:
                        # ActionSetAttention is O(B * (64*width)^2): split wide-action batches into VRAM-safe chunks.
                        sub_bsz = max(2, min(len(active_indices), 1024 // (w_check * w_check)))
                        if sub_bsz < len(active_indices):
                            for off in range(0, len(active_indices), sub_bsz):
                                yield start + off, active_indices[off:off + sub_bsz], None, None
                            continue
                yield start, active_indices, buffered_batch, buffered_columns
        for start, active_indices, buffered_batch, buffered_columns in _split_wide_batches():
            batch = buffered_batch
            if batch is None and buffered_columns is None and (training_columns is None or args.verify_preloaded_batches):
                batch = train_data[active_indices]
            bc_indices = None
            n_rows = len(active_indices)
            width = train_pages.width(active_indices) if train_pages.wide else 1
            replay_count = 0
            if bc_train is not None and bc_count > 0:
                # Keep single-page active batches bucket-pure so wide replay rows do not inflate ActionSetBlock 4x.
                if width == 1 and len(replay_pages.single):
                    replay_pool = replay_pages.single
                elif width > 1 and len(replay_pages.wide_heads):
                    replay_pool = replay_pages.wide_heads
                else:
                    replay_pool = replay_pages.heads
                if len(replay_pool):
                    count = min(bc_count, n_rows)
                    bc_indices = replay_rng.choice(replay_pool, size=count)
                    if batch is not None:
                        batch = np.concatenate([batch, bc_train[bc_indices]])
                    if replay_transfer is not None:
                        replay_transfer.synchronize()
                    replay_count = count
                    n_rows += count

            wide_actions = None
            active_heads = active_indices
            if train_pages.wide or (replay_pages is not None and replay_pages.wide):
                if bc_indices is not None:
                    width = max(width, replay_pages.width(bc_indices))
                if width > 1:
                    action_heads = (batch[:len(active_heads)] if batch is not None else
                                    {field: train_data[field][active_heads] for field in ACTION_COLUMNS})
                    wide_actions = train_pages.actions(action_heads, active_heads, width)
                    if bc_indices is not None:
                        replay_heads = (batch[len(active_heads):] if batch is not None else
                                        {field: bc_train[field][bc_indices] for field in ACTION_COLUMNS})
                        replay_actions = replay_pages.actions(replay_heads, bc_indices, width)
                        wide_actions = {field: np.concatenate((values, replay_actions[field]))
                                        for field, values in wide_actions.items()}

            def batch_tensor(field, dtype):
                if wide_actions is not None and field in wide_actions:
                    return torch.from_numpy(wide_actions[field].astype(dtype, copy=False)).to(device)
                if buffered_columns is not None:
                    current = buffered_columns[field]
                    if bc_indices is None:
                        return current
                    host = replay_host[field][:len(bc_indices)]
                    np.take(bc_train[field], bc_indices, axis=0, out=host.numpy(), mode="clip")
                    replay = host.to(device, non_blocking=True).to(current.dtype)
                    return torch.cat((current, replay))
                if training_columns is None:
                    return torch.from_numpy(batch[field].astype(dtype, copy=True)).to(device)
                current = training_columns[field][active_device_indices]
                result = current if bc_indices is None else torch.cat(
                    (current, replay_columns[field][bc_device_indices]))
                result = result.to(target_dtypes[field])
                if args.verify_preloaded_batches:
                    reference = torch.from_numpy(batch[field].astype(dtype, copy=True)).to(device)
                    if not torch.equal(reference, result):
                        raise ValueError(f"Preloaded batch differs in {field}")
                return result

            with gpu_slice("learning", torch.cuda.synchronize if device.type == "cuda" else None):
                active_device_indices = (None if training_columns is None else
                                         torch.as_tensor(active_indices, dtype=torch.long, device=device))
                bc_device_indices = (None if bc_indices is None or training_columns is None else
                                     torch.as_tensor(bc_indices, dtype=torch.long, device=device))
                c_idx = batch_tensor("card_idx", np.int64)
                p_msk = batch_tensor("pad_mask", np.bool_)
                e_fts = batch_tensor("feats", np.float32)
                own_b = batch_tensor("own_bag", np.float32)
                opp_b = batch_tensor("opp_bag", np.float32)
                clan = batch_tensor("opp_clan", np.int64)
                a_knd = batch_tensor("act_kind", np.int64)
                a_src = batch_tensor("act_src", np.int64)
                a_dst = batch_tensor("act_dst", np.int64)
                a_fts = batch_tensor("act_feats", np.float32)
                l_msk = batch_tensor("legal_mask", np.bool_)
                target_pol = batch_tensor("target_pol", np.float32)
                wdl_target = batch_tensor("wdl", np.int64)
                true_hid_bag = batch_tensor("true_opp_hid_bag", np.float32)
                true_slots = batch_tensor("true_slot_cards", np.int64)
                aux_targets = batch_tensor("aux_targets", np.float32)
                phases = batch_tensor("phase_flag", np.int64)
                head_idx_t = batch_tensor("head_idx", np.int64)
                dyn_valid_t = batch_tensor("dyn_valid", np.bool_)
                chosen_act_t = batch_tensor("chosen_action", np.int64)
                dyn_scalars_t = batch_tensor("dyn_scalars", np.float32)
                dyn_hand_t = batch_tensor("dyn_hand_transform", np.int64)
                if replay_host and bc_indices is not None:
                    replay_transfer = torch.cuda.Event()
                    replay_transfer.record()
                terminal_valid = (phases & 8) == 0
                outcome_rows.add_(terminal_valid.sum())
                prior_rows = ((phases >> 4) & 7) == 4
                lethal_rows = ((phases >> 4) & 7) == 6
                source_weight = torch.where(prior_rows, args.policy_prior_weight, 1.0)
                source_weight = torch.where(lethal_rows, 1.5, source_weight)
                phase_actor_rows = recorded_choice_rows(phases, chosen_act_t)
                distill_pol = target_pol.masked_fill(phase_actor_rows[:, None], 0.0)

                # 对己方牌库袋施加轻量单卡伯努利扰动 (默认 12%) 防止死记特定 40 张牌表签名，同时完整保留构筑条件化能力
                if args.deck_dropout > 0.0:
                    deck_noise = (torch.rand_like(own_b) >= args.deck_dropout).float()
                    own_b_reg = own_b * deck_noise
                else:
                    own_b_reg = own_b

                with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                    # 264.md P0-6：Stage 5 R-NaD 保留轻量 id_dropout(<=0.15)，并让 student 与 anchor 共享同一 deck_drop_mask 消除常数 KL 偏置
                    use_id_drop = True
                    deck_drop_mask = None
                    if args.wdl_deck_dropout > 0.0:
                        deck_drop_mask = torch.rand((len(c_idx),), device=device) < args.wdl_deck_dropout
                    card_tables = (model.ast_enc.compute_card_tables(training_mode=use_id_drop, zero_shot_mask=zero_shot_mask)
                                   if cf_train is not None else None)
                    pol_logits, wdl_logits, _, deck_post_logits, deck_posterior, slot_logits_all, aux_preds, critic = model(
                        c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                        training_mode=True, apply_id_dropout=use_id_drop,
                        zero_shot_mask=zero_shot_mask, wdl_deck_dropout=args.wdl_deck_dropout,
                        precomputed_tables=card_tables, return_context=True,
                        deck_drop_mask=deck_drop_mask,
                    )
                    surprise_weights = None
                    if args.value_surprise_mix:
                        surprise_weights = value_surprise_replay_weights(
                            wdl_logits, wdl_target, terminal_valid, args.value_surprise_mix)
                        search_supervision = (((phases >> 4) & 7) == 5) | (((phases >> 4) & 7) == 6)
                        source_weight = source_weight * torch.where(search_supervision, surprise_weights, 1.0)

                    # 1. Phase 1.4 K=4 整局一致探索头联合更新（采样头权重 1.0 + 其余头独立 Bootstrap 掩码 0.25）
                    free_actions = l_msk.sum(dim=-1) > 1
                    pol_all = critic.get("pol_all") if isinstance(critic, dict) else None
                    log_pi = F.log_softmax(pol_logits.float(), dim=-1)
                    log_pi = torch.where(l_msk, log_pi, torch.zeros_like(log_pi))
                    choice_logits = pol_logits
                    if pol_all is not None and pol_all.shape[-1] > 1:
                        k_heads = pol_all.shape[-1]
                        log_pi_all = F.log_softmax(pol_all.float(), dim=1)  # [B, A, K] softmax over actions A
                        log_pi_all = torch.where(l_msk.unsqueeze(-1), log_pi_all, torch.zeros_like(log_pi_all))
                        per_head_ce = -(distill_pol.unsqueeze(-1) * log_pi_all).sum(dim=1)  # [B, K]
                        safe_h = head_idx_t.clamp(0, k_heads - 1)
                        head_index = safe_h[:, None, None].expand(-1, pol_all.shape[1], 1)
                        choice_logits = pol_all.gather(2, head_index).squeeze(-1)
                        active_mask = F.one_hot(safe_h, num_classes=k_heads).float()
                        if pop_iso:
                            # 严格整局成员隔离：成员 k 仅由 head_idx == k 的整局经验更新，零跨头平均污染
                            head_weights = active_mask
                        else:
                            boot_p = float(getattr(args, "bootstrap_mask_prob", 0.5))
                            boot_mask = (torch.rand_like(active_mask) < boot_p).float() * (1.0 - active_mask) * 0.15
                            head_weights = active_mask + boot_mask
                            lethal_head_weights = active_mask + (1.0 - active_mask) * 0.35
                            head_weights = torch.where(lethal_rows.unsqueeze(-1), lethal_head_weights, head_weights)
                        row_valid = ((distill_pol.sum(dim=-1) > 0) & free_actions).float() * source_weight
                        w_hk = head_weights * row_valid.unsqueeze(-1)
                        loss_pol = (per_head_ce * w_hk).sum() / w_hk.sum().clamp_min(1.0)
                    else:
                        loss_pol = policy_target_loss(log_pi, distill_pol, source_weight, legal_mask=l_msk)

                    wdl_all = critic.get("wdl_all") if isinstance(critic, dict) else None
                    if pop_iso and wdl_all is not None and wdl_all.shape[1] > 1:
                        safe_wh = head_idx_t.clamp(0, wdl_all.shape[1] - 1)
                        active_wdl_logits = wdl_all[torch.arange(len(safe_wh), device=device), safe_wh]
                    else:
                        active_wdl_logits = wdl_logits
                    loss_choice = terminal_choice_policy_loss(choice_logits, target_pol, chosen_act_t, active_wdl_logits,
                        wdl_target, phase_actor_rows & terminal_valid & free_actions)

                    # 世界线/精英全胜样本策略专用开关：仅更新策略与选择头，屏蔽价值头防止全胜幸存者偏差污染
                    value_valid = terminal_valid
                    elite_value_mask = None
                    if getattr(args, "elite_policy_only", False) and replay_count > 0:
                        value_valid = terminal_valid.clone()
                        value_valid[-replay_count:] = False
                        elite_value_mask = torch.ones((len(terminal_valid),), device=device, dtype=torch.bool)
                        elite_value_mask[-replay_count:] = False

                    # 2. 100% 真实对局胜平负 WDL 交叉熵（pop_iso 开启时严格按整局成员隔离更新各自价值头）
                    loss_wdl, loss_aux = terminal_head_losses(active_wdl_logits, wdl_target, aux_preds, aux_targets,
                        value_valid, replay_weights=None, label_smooth=0.14)

                    # 4. Opponent Belief Loss (masked out when --disable-belief-loss is set for deckless dummy bootcamp)
                    if getattr(args, "disable_belief_loss", False):
                        loss_bel = torch.zeros((), device=device, dtype=torch.float32)
                    else:
                        b_bel_mask = model.belief_candidates(clan, opp_b, zero_shot_mask)
                        loss_bel_deck = model.belief_deck_loss(deck_post_logits, true_hid_bag, opp_b, b_bel_mask)
                        loss_bel_slot = model.belief_slot_loss(slot_logits_all, true_slots, b_bel_mask)

                        prediction_count = (deck_posterior.float() * b_bel_mask).sum(dim=1) / 40.
                        observed_count = (true_hid_bag * b_bel_mask).sum(dim=1) / 40.
                        loss_bel = loss_bel_deck + 0.25 * loss_bel_slot + 0.05 * F.smooth_l1_loss(
                            prediction_count, observed_count)

                    # 5. R-NaD 正则化锚点策略变换 (排除强制单动作行)
                    loss_rnad = torch.tensor(0.0, device=device)
                    policy_valid = ((distill_pol.sum(dim=-1) > 0) & free_actions).float() * source_weight
                    pi = F.softmax(pol_logits.float(), dim=-1) * l_msk.float()
                    if anchor_model is not None and args.rnad_kl > 0:
                        with torch.no_grad():
                            anc_pol, _, _, _, _, _, _ = anchor_model(
                                c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                                training_mode=False, zero_shot_mask=zero_shot_mask,
                                precomputed_tables=anchor_tables, output_mode=2,
                                wdl_deck_dropout=args.wdl_deck_dropout, deck_drop_mask=deck_drop_mask,
                            )
                            log_anc = F.log_softmax(anc_pol.float(), dim=-1)
                            log_anc = torch.where(l_msk, log_anc, torch.zeros_like(log_anc))
                        rnad_w = policy_valid
                        if all_deck_vecs is not None and all_deck_is_locked is not None:
                            locked_mult = float(getattr(args, "locked_rnad_mult", 2.0) or 2.0)
                            own_norm_l = F.normalize(own_b.float(), dim=-1)
                            best_idx_l = (own_norm_l @ all_deck_vecs.t()).argmax(dim=-1)
                            rnad_w = rnad_w * (1.0 + (locked_mult - 1.0) * all_deck_is_locked[best_idx_l])
                        loss_rnad = ((pi * (log_pi - log_anc)).sum(dim=-1) * rnad_w).sum() / policy_valid.sum().clamp_min(1.0)

                    # 5b. 多山头有界排斥（Min-KL Repulsion）：L_repel = -beta * mean(min(cap, min_j KL(pi || pi_j)))
                    loss_repel = torch.tensor(0.0, device=device)
                    repel_w = float(getattr(args, "repel_kl", 0.0) or 0.0)
                    if repel_models and repel_w > 0.0:
                        repel_cap = float(getattr(args, "repel_kl_cap", 0.80) or 0.80)
                        kls_per_peak = []
                        for rm, rtab in zip(repel_models, repel_tables):
                            with torch.no_grad():
                                r_pol, _, _, _, _, _, _ = rm(
                                    c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                                    training_mode=False, zero_shot_mask=zero_shot_mask,
                                    precomputed_tables=rtab, output_mode=2,
                                    wdl_deck_dropout=args.wdl_deck_dropout, deck_drop_mask=deck_drop_mask,
                                )
                                log_r = F.log_softmax(r_pol.float(), dim=-1)
                                log_r = torch.where(l_msk, log_r, torch.zeros_like(log_r))
                            kls_per_peak.append((pi * (log_pi - log_r)).sum(dim=-1))
                        min_peak_kl = torch.stack(kls_per_peak, dim=0).min(dim=0).values
                        bounded_kl = min_peak_kl.clamp_max(repel_cap)
                        repel_valid = policy_valid
                        repel_mult = torch.ones_like(policy_valid)
                        if all_deck_vecs is not None and all_deck_is_repel is not None:
                            own_norm = F.normalize(own_b.float(), dim=-1)
                            best_idx = (own_norm @ all_deck_vecs.t()).argmax(dim=-1)
                            deck_mult = all_deck_is_repel[best_idx]
                            repel_valid = repel_valid * (deck_mult > 0.0).float()
                            repel_mult = deck_mult
                        loss_repel = -((bounded_kl * repel_valid * repel_mult).sum() / repel_valid.sum().clamp_min(1.0))

                    # V5: 策略主导的均衡损失配比，防止辅助/信念头在早期压垮策略头并引发 Epoch-2 过拟合早停
                    total_loss = loss_pol + 0.25 * loss_wdl + 0.10 * loss_aux + 0.35 * loss_bel + args.rnad_kl * loss_rnad + repel_w * loss_repel
                    total_loss = total_loss + args.phase_policy_weight * loss_choice
                    # V5.3 通用自模仿学习 (Self-Imitation Learning): 对超预期胜局的实际执行动作施加正优势加权 NLL
                    sil_w = float(getattr(args, "sil_weight", 0.0) or 0.0)
                    if sil_w > 0.0:
                        sil_ok = ((phases & 3) == 0) & terminal_valid & free_actions & (chosen_act_t >= 0) & (chosen_act_t < l_msk.shape[1])
                        if sil_ok.any():
                            safe_c = chosen_act_t.clamp(0, l_msk.shape[1] - 1)
                            sil_legal = l_msk.gather(1, safe_c.unsqueeze(-1)).squeeze(-1)
                            sil_ok = sil_ok & sil_legal
                            if sil_ok.any():
                                wdl_p = F.softmax(wdl_logits.detach().float(), dim=-1)
                                v_exp = wdl_p[:, 2] + 0.5 * wdl_p[:, 1]
                                z_out = wdl_target.float() / 2.0
                                adv_pos = torch.clamp(z_out - v_exp, min=0.0)
                                sil_logp = F.log_softmax(
                                    choice_logits.float().masked_fill(~l_msk, -1e9), dim=-1
                                ).gather(1, safe_c.unsqueeze(-1)).squeeze(-1)
                                sil_mask_f = sil_ok.float()
                                loss_sil = -((adv_pos * sil_logp * sil_mask_f).sum() / sil_mask_f.sum().clamp_min(1.0))
                                total_loss = total_loss + sil_w * loss_sil
                    # 双边主阶段优势更新（正优势强化超预期赢法 + 负优势有界 Unlikelihood 抑制早期乱交败着）
                    bi_adv_w = float(getattr(args, "bilateral_adv_weight", 0.0) or 0.0)
                    if bi_adv_w > 0.0:
                        bi_ok = ((phases & 3) == 0) & terminal_valid & free_actions & (chosen_act_t >= 0) & (chosen_act_t < l_msk.shape[1])
                        if bi_ok.any():
                            safe_bc = chosen_act_t.clamp(0, l_msk.shape[1] - 1)
                            bi_ok = bi_ok & l_msk.gather(1, safe_bc.unsqueeze(-1)).squeeze(-1)
                            if bi_ok.any():
                                wdl_bp = F.softmax(active_wdl_logits.detach().float(), dim=-1)
                                v_b = wdl_bp[:, 2] + 0.5 * wdl_bp[:, 1]
                                z_b = wdl_target.float() / 2.0
                                adv_b = torch.clamp(z_b - v_b, min=-1.0, max=1.0)
                                bi_logits = choice_logits.float().masked_fill(~l_msk, -1e9)
                                bi_logp = F.log_softmax(bi_logits, dim=-1).gather(1, safe_bc.unsqueeze(-1)).squeeze(-1)
                                bi_prob = bi_logp.exp().clamp(1e-6, 1.0 - 1e-4)
                                pos_term = torch.clamp(adv_b, min=0.0) * (-bi_logp)
                                neg_term = torch.clamp(-adv_b, min=0.0) * (-torch.log((1.0 - bi_prob).clamp_min(1e-4)))
                                bi_mask_f = bi_ok.float()
                                loss_bi_adv = ((pos_term + neg_term) * bi_mask_f).sum() / bi_mask_f.sum().clamp_min(1.0)
                                total_loss = total_loss + bi_adv_w * loss_bi_adv
                    # Phase 1.3 方案 A：动作后果辅助学习（DynamicsAuxHead，与主干联合反向传播）
                    loss_dyn_s = torch.zeros((), device=device, dtype=torch.float32)
                    loss_dyn_h = torch.zeros((), device=device, dtype=torch.float32)
                    k_head_kl = torch.zeros((), device=device, dtype=torch.float32)
                    if isinstance(critic, dict) and "pol_all" in critic and critic["pol_all"].shape[-1] > 1:
                        head_div_w = float(getattr(args, "head_diversity_kl", 0.0) or 0.0)
                        with torch.enable_grad() if head_div_w > 0.0 else torch.no_grad():
                            # pol_all shape: (B, A, K)
                            pa_m = critic["pol_all"].float().masked_fill(~l_msk.unsqueeze(-1), -1e9)
                            pa_logp = F.log_softmax(pa_m, dim=1)
                            pa_p = pa_logp.exp()
                            p_bar = pa_p.mean(dim=-1, keepdim=True).clamp_min(1e-8)
                            kl_row = (pa_p * (pa_logp - p_bar.log())).sum(dim=1).mean(dim=-1)
                            k_head_kl = (kl_row * policy_valid).sum() / policy_valid.sum().clamp_min(1.0)
                            if head_div_w > 0.0:
                                div_cap = float(getattr(args, "head_diversity_cap", 0.15) or 0.15)
                                bounded_div = (kl_row.clamp_max(div_cap) * policy_valid).sum() / policy_valid.sum().clamp_min(1.0)
                                total_loss = total_loss - head_div_w * bounded_div
                                k_head_kl = k_head_kl.detach()
                    dyn_s_w = float(getattr(args, "dyn_loss_weight", 0.25))
                    dyn_h_w = float(getattr(args, "dyn_hand_weight", 0.15))
                    if (dyn_s_w > 0.0 or dyn_h_w > 0.0) and isinstance(critic, dict) and "joint" in critic and hasattr(model, "compute_dynamics_aux"):
                        dyn_row_ok = dyn_valid_t & (chosen_act_t >= 0) & (chosen_act_t < l_msk.shape[1])
                        if dyn_row_ok.any():
                            pred_dyn_s, pred_dyn_h = model.compute_dynamics_aux(critic["x"], critic["joint"], chosen_act_t)
                            if dyn_s_w > 0.0:
                                s_err = F.smooth_l1_loss(pred_dyn_s.float(), dyn_scalars_t.float(), reduction="none").mean(dim=-1)
                                dv_f = dyn_row_ok.float()
                                loss_dyn_s = (s_err * dv_f).sum() / dv_f.sum().clamp_min(1.0)
                                total_loss = total_loss + dyn_s_w * loss_dyn_s
                            if dyn_h_w > 0.0:
                                h_tgt = torch.where(dyn_row_ok.unsqueeze(-1), dyn_hand_t, torch.full_like(dyn_hand_t, -100))
                                if (h_tgt != -100).any():
                                    loss_dyn_h = F.cross_entropy(
                                        pred_dyn_h.float().reshape(-1, pred_dyn_h.shape[-1]),
                                        h_tgt.reshape(-1),
                                        ignore_index=-100,
                                    )
                                    total_loss = total_loss + dyn_h_w * loss_dyn_h
                    priv_ctx = critic["critic"] if isinstance(critic, dict) and "critic" in critic else critic
                    priv_w = 0.0 if getattr(args, "disable_belief_loss", False) else float(getattr(args, "priv_critic_weight", 0.25))
                    if priv_w > 0.0 and hasattr(model, "compute_privileged_wdl"):
                        priv_logits = model.compute_privileged_wdl(true_hid_bag, true_slots, context=priv_ctx, detach_public=True)
                        priv_ce = smoothed_wdl_cross_entropy(priv_logits, wdl_target)
                        tv_f = value_valid.float()
                        loss_priv = (priv_ce * tv_f).sum() / tv_f.sum().clamp_min(1.0)
                        total_loss = total_loss + priv_w * loss_priv
                    hl_w = float(getattr(args, "hl_gauss_weight", 0.05))
                    if hl_w > 0.0 and hasattr(model, "compute_hl_gauss_logits"):
                        m_log, r_log = model.compute_hl_gauss_logits(priv_ctx)
                        safe_aux = torch.where(value_valid[:, None], aux_targets, 0.0)
                        m_tgt = hl_gauss_targets(safe_aux[:, 1] + safe_aux[:, 2], -3.0, 3.0, 15)
                        r_tgt = hl_gauss_targets(safe_aux[:, 3], 0.0, 1.5, 15)
                        # 263.md 4.1：对两个 HL-Gauss 头取均值而非相加，防止辅助损失压垮策略梯度
                        hl_row = 0.5 * (-(m_tgt * F.log_softmax(m_log.float(), dim=-1)).sum(dim=-1) - (r_tgt * F.log_softmax(r_log.float(), dim=-1)).sum(dim=-1))
                        tv_f = value_valid.float()
                        total_loss = total_loss + hl_w * ((hl_row * tv_f).sum() / tv_f.sum().clamp_min(1.0))
                    dc_w = float(getattr(args, "dual_clock_weight", 0.10))
                    if dc_w > 0.0 and hasattr(model, "compute_dual_clock_preds"):
                        dc_pred = model.compute_dual_clock_preds(priv_ctx).float()
                        own_life = e_fts[:, 0, 3].clamp_min(0.0) * 20.0
                        foe_life = e_fts[:, 0, 4].clamp_min(0.0) * 20.0
                        is_board = (~p_msk) & ((e_fts[:, :, 0] == 6.0) | (e_fts[:, :, 0] == 7.0)) & (e_fts[:, :, 7] > 0.5)
                        own_b_atk = ((is_board & (e_fts[:, :, 1] > 0.0)).float() * (e_fts[:, :, 4].clamp_min(0.0) * 10.0)).sum(dim=-1)
                        foe_b_atk = ((is_board & (e_fts[:, :, 1] < 0.0)).float() * (e_fts[:, :, 4].clamp_min(0.0) * 10.0)).sum(dim=-1)
                        own_ward = ((is_board & (e_fts[:, :, 1] > 0.0) & (e_fts[:, :, 12] > 0.5)).float() * (e_fts[:, :, 5].clamp_min(0.0) * 10.0)).sum(dim=-1)
                        foe_ward = ((is_board & (e_fts[:, :, 1] < 0.0) & (e_fts[:, :, 12] > 0.5)).float() * (e_fts[:, :, 5].clamp_min(0.0) * 10.0)).sum(dim=-1)
                        static_def = ((own_life + own_ward) / foe_b_atk.clamp_min(1.0) / 10.0).clamp(0.0, 1.5)
                        static_off = ((foe_life + foe_ward) / own_b_atk.clamp_min(1.0) / 10.0).clamp(0.0, 1.5)
                        rem_t = aux_targets[:, 3].float().clamp(0.0, 1.5)
                        dc_tgt = torch.stack([rem_t, rem_t, static_def, static_off], dim=-1)
                        loss_m = (value_valid & (wdl_target == 0)).float()
                        win_m = (value_valid & (wdl_target == 2)).float()
                        all_m = elite_value_mask.float() if elite_value_mask is not None else torch.ones_like(loss_m)
                        dc_mask = torch.stack([loss_m, win_m, all_m, all_m], dim=-1)
                        dc_err = F.smooth_l1_loss(dc_pred, dc_tgt, reduction="none") * dc_mask
                        total_loss = total_loss + dc_w * (dc_err.sum() / dc_mask.sum().clamp_min(1.0))
                    if v7_her_w > 0.0 and her_train is not None and isinstance(critic, dict) and "joint" in critic and hasattr(model, "compute_v7_her_losses"):
                        g_sc_np = her_train[0][active_indices]
                        g_cid_np = her_train[1][active_indices]
                        g_val_np = her_train[2][active_indices]
                        if bc_indices is not None and her_bc is not None:
                            g_sc_np = np.concatenate([g_sc_np, her_bc[0][bc_indices]], axis=0)
                            g_cid_np = np.concatenate([g_cid_np, her_bc[1][bc_indices]], axis=0)
                            g_val_np = np.concatenate([g_val_np, her_bc[2][bc_indices]], axis=0)
                        elif bc_indices is not None:
                            pad_n = len(bc_indices)
                            g_sc_np = np.concatenate([g_sc_np, np.zeros((pad_n, 8), dtype=np.float32)], axis=0)
                            g_cid_np = np.concatenate([g_cid_np, np.full((pad_n,), -1, dtype=np.int64)], axis=0)
                            g_val_np = np.concatenate([g_val_np, np.zeros((pad_n,), dtype=np.bool_)], axis=0)
                        g_sc_t = torch.from_numpy(g_sc_np).to(device)
                        g_cid_t = torch.from_numpy(g_cid_np).to(device)
                        g_val_t = torch.from_numpy(g_val_np).to(device)
                        l_gc, l_reach, l_g2w = model.compute_v7_her_losses(
                            priv_ctx.state_sum, critic["joint"], l_msk, chosen_act_t,
                            wdl_target, terminal_valid, priv_ctx.card_embeddings,
                            g_sc_t, g_cid_t, g_val_t,
                        )
                        total_loss = total_loss + v7_her_w * (l_gc + 0.5 * l_reach + 0.35 * l_g2w)
                    if cf_train is not None:
                        subset = cf_train[cf_rng.integers(len(cf_train), size=min(64, len(cf_train)))]
                        cf_loss = transition_loss(subset, training=True, card_tables=card_tables)
                        total_loss = total_loss + args.counterfactual_weight * cf_loss

                def _zero_heldout_grad():
                    if has_zero_shot and model.ast_enc.id_residual.grad is not None:
                        model.ast_enc.id_residual.grad[zero_shot_mask] = 0.0

                optimizer.zero_grad(set_to_none=True)
                scaled = scaler.is_enabled()
                if scaled:
                    scaler.scale(total_loss).backward()
                    _zero_heldout_grad()
                    for part in optimizer_parts:
                        scaler.unscale_(part)
                else:
                    total_loss.backward()
                    _zero_heldout_grad()
                grad_norms = [torch.nn.utils.clip_grad_norm_(params, limit, error_if_nonfinite=not use_amp)
                              for params, limit in clip_groups]
                is_finite = torch.stack([*grad_norms, total_loss.detach()]).isfinite().all()
                if not use_amp:
                    stepped = bool(is_finite.item())
                    if not stepped:
                        raise RuntimeError("Non-finite SFT loss or gradient norm")
                    for part in optimizer_parts:
                        part.step()
                elif scaled:
                    extra_inf = (~is_finite).to(torch.float32)
                    for part in optimizer_parts:
                        per_dev = scaler._found_inf_per_device(part)
                        if device in per_dev:
                            extra_inf = extra_inf + per_dev[device]
                    for part in optimizer_parts:
                        per_dev = scaler._found_inf_per_device(part)
                        if device in per_dev:
                            per_dev[device].copy_(extra_inf)
                        scaler.step(part)
                    old_scale = scaler.get_scale()
                    scaler.update()
                    # V5 修复：仅当 GradScaler 未降 scale 时本步才真正执行了优化器更新，避免空步推进 scheduler/EMA
                    stepped = scaler.get_scale() >= old_scale
                else:
                    # V5 修复：BF16 非有限梯度时真正跳过 optimizer.step()，杜绝 Muon 用旧动量走满步！
                    stepped = bool(is_finite.item())
                    if stepped:
                        for part in optimizer_parts:
                            part.step()

                if has_zero_shot:
                    with torch.no_grad():
                        model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

                if stepped:
                    optimized_rows += n_rows
                    replayed_rows += replay_count
                    optimizer_steps += 1
                    if ema is not None:
                        ema.update(model)
                    if scheduler is not None:
                        scheduler.step()

                    step_losses = torch.stack((loss_pol, loss_wdl, loss_bel, loss_aux, loss_rnad)).detach()
                    loss_sums[:5] += step_losses
                    if cf_train is not None:
                        loss_sums[5] += cf_loss.detach()
                    loss_sums[6] += loss_dyn_s.detach()
                    loss_sums[7] += loss_dyn_h.detach()
                    loss_sums[8] += k_head_kl.detach()
                    n_batches += 1
            if stepped and (optimizer_steps % args.checkpoint_every == 0 or (args.stop_after_steps > 0 and optimizer_steps == args.stop_after_steps)):
                optimized_outcome_rows += int(outcome_rows.item())
                outcome_rows.zero_()
                checkpoint(epoch, start + active_stride, {"permutation": ep_perm,
                    "loss_sums": loss_sums.detach().cpu(), "batches": n_batches,
                    "cf_rng": cf_rng.bit_generator.state})
            if args.stop_after_steps and optimizer_steps >= args.stop_after_steps:
                print("TRAIN_PAUSED " + state_path, flush=True)
                batch_scope.close()
                for dataset in (train_data, bc_train, cf_train):
                    if hasattr(dataset, "close"):
                        dataset.close()
                return

        batch_scope.close()
        optimized_outcome_rows += int(outcome_rows.item())
        denom = max(1, n_batches)
        pol_loss_sum, wdl_loss_sum, bel_loss_sum, aux_loss_sum, rnad_loss_sum, cf_loss_sum, dyn_s_sum, dyn_h_sum, kh_kl_sum = loss_sums.cpu().tolist()
        eval_target = ema.shadow if ema is not None else model
        val_m = eval_validation_losses(eval_target, val_data, val_pages)
        if bc_val_pages is not None:
            bc_val_m = eval_validation_losses(eval_target, bc_val, bc_val_pages)
            val_m["valReplayComposite"] = bc_val_m["valComposite"]
            val_m["valReplayPolicyLoss"] = bc_val_m["valPolicyLoss"]
        if cf_val is not None:
            eval_target.eval()
            with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                cf_tables = eval_target.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
                losses = [(len(chunk), transition_loss(chunk, training=False, card_tables=cf_tables, eval_model=eval_target).item())
                          for start in range(0, len(cf_val), args.batch_size)
                          if len(chunk := cf_val[start:start + args.batch_size])]
            val_m["valCounterfactualLoss"] = round(sum(n * loss for n, loss in losses) / len(cf_val), 4)
            val_m["trainCounterfactualLoss"] = round(cf_loss_sum / denom, 4)
        ep_entry = {
            "epoch": epoch,
            "policyLoss": round(pol_loss_sum / denom, 4),
            "wdlLoss": round(wdl_loss_sum / denom, 4),
            "auxLoss": round(aux_loss_sum / denom, 4),
            "beliefLoss": round(bel_loss_sum / denom, 4),
            "rnadKl": round(rnad_loss_sum / denom, 4),
            "dynScalarLoss": round(dyn_s_sum / denom, 4),
            "dynHandLoss": round(dyn_h_sum / denom, 4),
            "kHeadMeanKl": round(kh_kl_sum / denom, 4),
            **val_m,
        }
        if val_m["valComposite"] <= best_val_comp - 1e-4:
            best_val_comp = val_m["valComposite"]
            best_state = {k: v.detach().cpu().clone() for k, v in eval_target.state_dict().items()}
            best_epoch_metrics = ep_entry
            no_improve_epochs = 0
        else:
            if val_m["valComposite"] <= best_val_comp:
                best_val_comp = val_m["valComposite"]
                best_state = {k: v.detach().cpu().clone() for k, v in eval_target.state_dict().items()}
                best_epoch_metrics = ep_entry
            no_improve_epochs += 1

        history.append(ep_entry)
        if save_resume_state:
            checkpoint(epoch + 1, 0, None)
        print("TRAIN_EPOCH " + json.dumps({"epoch": epoch, "epochs": args.epochs,
            "optimizerBatches": optimizer_steps, "elapsedSec": round(time.time() - t0, 2),
            "dynScalarLoss": ep_entry["dynScalarLoss"], "dynHandLoss": ep_entry["dynHandLoss"],
            "kHeadMeanKl": ep_entry["kHeadMeanKl"], **val_m}), flush=True)
        if device.type == "cuda":
            torch.cuda.empty_cache()
        next_batch = 0
        if early_stop_patience > 0 and no_improve_epochs >= early_stop_patience:
            print(f"[train_omega] early stopping at epoch {epoch} (no improvement for {no_improve_epochs} epochs)", flush=True)
            break

    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    if zero_shot_mask.any():
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0
            model.bel_obs.weight.data[:, zero_shot_mask] = 0.0
            model.bel_deck.weight.data[zero_shot_mask] = 0.0
            if getattr(model, "omega_v4", False) and hasattr(model, "bel_prototypes"):
                model.bel_prototypes.weight.data[zero_shot_mask] = 0.0
            c_emb = model.clan_emb.weight[1:8]
            b_obs0 = model.bel_obs.bias.unsqueeze(0).expand(7, -1)
            b_h0 = F.silu(model.bel_hid(torch.cat([c_emb, b_obs0], dim=-1)))
            seen_non_tok = (bel_card_mask > 0.5)
            if seen_non_tok.any():
                ast_only_cal, _ = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
                logits0 = F.linear(b_h0, model.deck_belief_weight(ast_only_cal), model.bel_deck.bias)[:, seen_non_tok]
                calib_bias = float(logits0.median().clamp(-3.2, -1.6).item())
            else:
                calib_bias = -2.30
            model.bel_deck.bias.data[zero_shot_mask] = calib_bias
            # 这里不再事后把衍生卡 bias 改成 -8.0：前向已经按「非衍生且职业合法」施加了
            # 掩码，衍生卡与外职业卡的 deck_posterior 恒为 0，既不会进入 slot_probs，
            # 其梯度也因掩码乘法恒为 0。训练期与推理期口径完全一致，不存在突改权重的跳变。

    belief_metrics = evaluate_belief_recall(
        model, val_data[DecisionPages(val_data).heads], device, non_token_mask, train_data,
        zero_shot_mask=zero_shot_mask if zero_shot_mask.any() else None)
    cards = ast_bank["cards"]
    seen = np.zeros(num_cards, dtype=bool)
    for shard in (train_data, val_data, bc_train, cf_train, cf_val):
        if shard is None:
            continue
        shard_len = len(shard)
        for off in range(0, shard_len, 65536):
            sl = slice(off, min(off + 65536, shard_len))
            encoded = shard["card_idx"][sl]
            known_indices = np.unique(np.where(encoded <= -2, -2 - encoded, encoded))
            seen[known_indices[known_indices >= 0]] = True
            seen |= shard["own_bag"][sl].any(axis=0) | shard["opp_bag"][sl].any(axis=0) | shard["true_opp_hid_bag"][sl].any(axis=0)
    wdl_calibration = None
    cal_source = calibration_rows if calibration_rows is not None else (val_data if len(val_data) >= 64 else None)
    if cal_source is not None:
        from calibrate_wdl_temperature import fit_and_apply_wdl_temperature
        model.eval()
        cal_logits, cal_targets = [], []
        with torch.no_grad():
            cal_tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
            cal_indices = (
                np.unique(np.linspace(0, len(cal_source) - 1, 4000).round().astype(np.int64))
                if len(cal_source) > 4000
                else np.arange(len(cal_source), dtype=np.int64)
            )
            for st in range(0, len(cal_indices), args.batch_size):
                vb = cal_source[cal_indices[st:st + args.batch_size]]
                valid_out = (vb["phase_flag"] & (8 | CONTINUATION_PAGE)) == 0
                if not valid_out.any():
                    continue
                vb = vb[valid_out]
                # 265.md §3.3.10：校准仅需 WDL logits，走 encode_state(output_mode=2) + autocast，跳过无用动作头与信念头
                with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                    _, wl, _, _, _, _, _ = model.encode_state(
                        torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device),
                        torch.from_numpy(vb["pad_mask"] != 0).to(device),
                        torch.from_numpy(vb["feats"].copy()).to(device),
                        torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device),
                        torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device),
                        torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device),
                        training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=cal_tables,
                        output_mode=2,
                    )
                cal_logits.append(wl.float().cpu())
                cal_targets.append(torch.from_numpy(vb["wdl"].astype(np.int64)))
        if cal_logits and sum(len(logits) for logits in cal_logits) >= 32:
            wdl_calibration = fit_and_apply_wdl_temperature(
                model, torch.cat(cal_logits, dim=0), torch.cat(cal_targets, dim=0), min_temp=0.7, max_temp=4.0
            )
            print("[wdl-cal] " + json.dumps(wdl_calibration, ensure_ascii=False), flush=True)
        elif calibration_rows is not None:
            raise ValueError("WDL calibration requires at least 32 valid held-out decisions")

    # 分卡组策略诊断（entropy / stepKl / peakKl）：供动态 Peak 状态机判断是否已偏离旧峰与是否收敛
    deck_stats = {}
    if all_deck_vecs is not None and len(all_deck_names) > 0 and len(val_pages.heads) > 0:
        model.eval()
        n_decks = len(all_deck_names)
        d_rows = np.zeros(n_decks, dtype=np.int64)
        d_ent = np.zeros(n_decks, dtype=np.float64)
        d_step_kl = np.zeros(n_decks, dtype=np.float64)
        d_peak_kl = np.zeros(n_decks, dtype=np.float64)
        with torch.no_grad(), torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
            d_card_tables = model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask)
            d_anc_tables = anchor_model.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask) if anchor_model is not None else None
            d_rep_tables = [rm.ast_enc.compute_card_tables(training_mode=False, zero_shot_mask=zero_shot_mask) for rm in repel_models] if repel_models else []
            for st in range(0, len(val_pages.heads), args.batch_size):
                heads = val_pages.heads[st:st + args.batch_size]
                vb = val_data[heads]
                width = val_pages.width(heads) if val_pages.wide else 1
                actions = val_pages.actions(vb, heads, width) if width > 1 else vb
                if len(vb) == 0:
                    continue
                c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
                p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
                e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
                own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
                opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
                clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
                a_knd = torch.from_numpy(actions["act_kind"].astype(np.int64)).to(device)
                a_src = torch.from_numpy(actions["act_src"].astype(np.int64)).to(device)
                a_dst = torch.from_numpy(actions["act_dst"].astype(np.int64)).to(device)
                a_fts = torch.from_numpy(actions["act_feats"].copy()).to(device)
                l_msk = torch.from_numpy(actions["legal_mask"] != 0).to(device)
                t_pol = torch.from_numpy(actions["target_pol"].copy()).to(device)
                valid_m = (t_pol.sum(dim=-1) > 0) & (l_msk.sum(dim=-1) > 1)
                if not valid_m.any():
                    continue
                pol_l, _, _, _, _, _, _ = model(
                    c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                    training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=d_card_tables, output_mode=2
                )
                log_p = torch.where(l_msk, F.log_softmax(pol_l.float(), dim=-1), torch.zeros_like(pol_l, dtype=torch.float32))
                p_prob = F.softmax(pol_l.float(), dim=-1) * l_msk.float()
                ent_vec = -(p_prob * log_p).sum(dim=-1)
                step_vec = torch.zeros_like(ent_vec)
                if anchor_model is not None:
                    ap, _, _, _, _, _, _ = anchor_model(
                        c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                        training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=d_anc_tables, output_mode=2
                    )
                    log_a = torch.where(l_msk, F.log_softmax(ap.float(), dim=-1), torch.zeros_like(ap, dtype=torch.float32))
                    step_vec = (p_prob * (log_p - log_a)).sum(dim=-1)
                peak_vec = torch.zeros_like(ent_vec)
                if repel_models:
                    pk_kls = []
                    for rm, rtab in zip(repel_models, d_rep_tables):
                        rp, _, _, _, _, _, _ = rm(
                            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                            training_mode=False, zero_shot_mask=zero_shot_mask, precomputed_tables=rtab, output_mode=2
                        )
                        log_r = torch.where(l_msk, F.log_softmax(rp.float(), dim=-1), torch.zeros_like(rp, dtype=torch.float32))
                        pk_kls.append((p_prob * (log_p - log_r)).sum(dim=-1))
                    peak_vec = torch.stack(pk_kls, dim=0).min(dim=0).values
                own_norm = F.normalize(own_b.float(), dim=-1)
                b_idx = (own_norm @ all_deck_vecs.t()).argmax(dim=-1)
                vm_np = valid_m.cpu().numpy()
                bi_np = b_idx.cpu().numpy()[vm_np]
                en_np = ent_vec.cpu().numpy()[vm_np]
                st_np = step_vec.cpu().numpy()[vm_np]
                pk_np = peak_vec.cpu().numpy()[vm_np]
                np.add.at(d_rows, bi_np, 1)
                np.add.at(d_ent, bi_np, en_np)
                np.add.at(d_step_kl, bi_np, st_np)
                np.add.at(d_peak_kl, bi_np, pk_np)
        for i_d, dname in enumerate(all_deck_names):
            cnt_d = int(d_rows[i_d])
            if cnt_d > 0:
                deck_stats[dname] = {
                    "rows": cnt_d,
                    "entropy": round(float(d_ent[i_d] / cnt_d), 4),
                    "stepKl": round(float(d_step_kl[i_d] / cnt_d), 4) if anchor_model is not None else 0.0,
                    "peakKl": round(float(d_peak_kl[i_d] / cnt_d), 4) if repel_models else 0.0,
                }

    out_dir = os.path.dirname(os.path.abspath(args.out_ckpt))
    os.makedirs(out_dir, exist_ok=True)
    torch.save(model.state_dict(), args.out_ckpt)
    base_vocab_meta = {
        "poolId": ast_bank.get("poolId", "standard-subset"),
        "tokenVocab": ast_bank.get("tokenVocab", {}),
        "baseCardIds": [int(c["cardId"]) for c in ast_bank.get("cards", [])],
    }
    stem = os.path.splitext(os.path.basename(args.out_ckpt))[0]
    with open(os.path.join(out_dir, f"{stem}_base_vocab.json"), "w", encoding="utf-8") as vf:
        json.dump(base_vocab_meta, vf, ensure_ascii=False, indent=2)
    if args.out_rnet:
        model.export_rnet(args.out_rnet, zero_shot_mask=zero_shot_mask if zero_shot_mask.any() else None)

    summary = {
        "device": str(device),
        "gpuName": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "modelParams": int(sum(p.numel() for p in model.parameters())),
        "totalSamples": int(total_samples),
        "trainSamples": int(len(train_data)),
        "valSamples": int(len(val_data)),
        "trainEpisodes": train_episodes,
        "valEpisodes": val_episodes,
        "semantics": args.semantics,
        "heldoutCandidateIsolation": args.heldout_candidate_isolation,
        "counterfactualWeight": args.counterfactual_weight,
        "valueSurpriseMix": args.value_surprise_mix,
        "counterfactualTrainRows": 0 if cf_train is None else len(cf_train),
        "replayBcFraction": args.replay_bc_fraction,
        "replayBcTrainRows": 0 if bc_train is None else len(bc_train),
        "optimizerBatches": optimizer_steps,
        "trainingState": state_path,
        "trainingInputFingerprint": identity["sha256"],
        "resumedTraining": bool(args.resume_training_state),
        "deterministic": args.deterministic,
        "preloadedTrainingBytes": preloaded_bytes,
        "prefetchedTraining": args.prefetch_training,
        "columnarTraining": bool(args.columnar_cache),
        "optimizedRows": optimized_rows,
        "optimizedOutcomeRows": optimized_outcome_rows,
        "trainOutcomeRows": int(np.count_nonzero((train_data["phase_flag"][train_pages.heads] & 8) == 0)),
        "trainChoicePolicyRows": int(np.count_nonzero(recorded_choice_rows(
            train_data["phase_flag"][train_pages.heads], train_data["chosen_action"][train_pages.heads]))),
        "trainPolicyRows": sum(
            int(np.count_nonzero(train_data["target_pol"][train_pages.heads[s:s + 65536]].sum(axis=-1) > 0))
            for s in range(0, len(train_pages.heads), 65536)
        ),
        "replayedBcRows": replayed_rows,
        "labelSources": dict(zip(
            ("unspecified", "teacher", "dagger", "tacticalDrill", "policyPrior", "search", "sampledLethal", "publicTransition"),
            np.bincount((train_data["phase_flag"][train_pages.heads] >> 4) & 7, minlength=8).tolist())),
        "recordedExposureCardIds": [int(cards[i]["cardId"]) for i in np.flatnonzero(seen)],
        "epochs": args.epochs,
        "elapsedSec": round(time.time() - t0, 2),
        "finalMetrics": best_epoch_metrics if best_epoch_metrics is not None else (history[-1] if history else {}),
        "beliefRecall": belief_metrics,
        "deckStats": deck_stats,
    }
    if args.out_metrics:
        with open(args.out_metrics, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
    print("TRAIN_DONE " + json.dumps(summary, ensure_ascii=False), flush=True)
    for dataset in (train_data, bc_train, cf_train):
        if hasattr(dataset, "close"):
            dataset.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--policy-prior-weight", type=float, default=.25,
                   help="Relative curriculum policy weight for bare-network prior targets")
    p.add_argument("--upgrade-ast-parents", action="store_true",
                   help="Relearn explicit exported tree edges when fine-tuning a legacy checkpoint")
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--traj-files", nargs="+", required=True)
    p.add_argument("--replay-bc-file")
    p.add_argument("--replay-bc-fraction", type=float, default=0.0)
    p.add_argument("--semantics", choices=["legacy", "ordered", "text", "id"], default="ordered")
    p.add_argument("--heldout-candidate-isolation", choices=["strict-v1"], default="strict-v1")
    p.add_argument("--counterfactual-file")
    p.add_argument("--counterfactual-weight", type=float, default=0.0)
    p.add_argument("--init-ckpt", default=None)
    p.add_argument("--rnad-anchor", default=None)
    p.add_argument("--pol-heads", type=int, default=4, help="Phase 1.4 整局一致探索策略头数量（默认 K=4）")
    p.add_argument("--dyn-loss-weight", type=float, default=0.25, help="Phase 1.3 方案 A 标量差值辅助损失权重")
    p.add_argument("--dyn-hand-weight", type=float, default=0.15, help="Phase 1.3 方案 A 手牌变形分类辅助损失权重")
    p.add_argument("--bootstrap-mask-prob", type=float, default=0.5, help="Phase 1.4 非活跃探索头独立 Bootstrap 掩码概率")
    p.add_argument("--pol-prior-scale", type=float, default=0.0, help="Frozen zero-mean orthogonal randomized prior scale for K>1 policy heads")
    p.add_argument("--wdl-prior-scale", type=float, default=0.0, help="Frozen zero-mean randomized value prior scale on player-visible state_sum")
    p.add_argument("--pop-member-isolation", action="store_true", help="Strict per-episode member isolation for K>1 policy & value heads")
    p.add_argument("--bilateral-adv-weight", type=float, default=0.0, help="Bilateral main-phase advantage weight (positive NLL + bounded negative unlikelihood)")
    p.add_argument("--head-diversity-kl", type=float, default=0.0, help="Bounded inter-head JS diversity weight")
    p.add_argument("--head-diversity-cap", type=float, default=0.15, help="Per-state cap (nats) for inter-head JS diversity")
    p.add_argument("--wdl-dropout", type=float, default=0.0, help="Dropout applied to WDL value head hidden layer during training")
    p.add_argument("--wdl-weight-decay", type=float, default=1e-4, help="Weight decay specifically for WDL value head weights")
    p.add_argument("--rnad-kl", type=float, default=0.05)
    p.add_argument("--repel-ckpts", nargs="*", default=None, help="Frozen archive peak checkpoints for bounded Min-KL repulsion")
    p.add_argument("--repel-kl", type=float, default=0.0, help="Bounded repulsive KL weight (0=disabled)")
    p.add_argument("--repel-kl-cap", type=float, default=0.80, help="Upper bound (nats) for repulsive KL so gradient vanishes once clear of all peaks")
    p.add_argument("--repel-decks", default=None, help="Comma-separated deck names (e.g. '虫妖,造物鱼') to restrict repulsion to weak decks only")
    p.add_argument("--repel-decks-dir", default=None, help="Directory of ladder .deck.json files for --repel-decks matching")
    p.add_argument("--zero-shot-indices", nargs="*", type=int, default=None)
    p.add_argument("--out-ckpt", required=True)
    p.add_argument("--out-rnet", required=True)
    p.add_argument("--out-metrics", default=None)
    p.add_argument("--preload-training", action="store_true")
    p.add_argument("--prefetch-training", action="store_true")
    p.add_argument("--auto-prefetch-training", action="store_true", help="Prefetch on CUDA when compatible with other settings")
    p.add_argument("--columnar-cache")
    p.add_argument("--verify-cache", action="store_true", help="Hash trajectory inputs and cached columns on cache hits")
    p.add_argument("--deterministic", action="store_true")
    p.add_argument("--verify-preloaded-batches", action="store_true")
    p.add_argument("--resume-training-state")
    p.add_argument("--checkpoint-every", type=int, default=1000)
    p.add_argument("--stop-after-steps", type=int, default=0,
                   help="Save an exact optimizer checkpoint and pause at this global update count")
    p.add_argument("--d-model", type=int, default=None, help="Transformer hidden width (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--n-heads", type=int, default=None, help="Attention head count (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--n-layers", type=int, default=None, help="Transformer layer count (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--arch-version", type=int, default=None, help="Model architecture version (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--deep-ast-attention", action="store_true",
                   help="Use metadata-conditioned AST layers with tree and relative position bias")
    p.add_argument("--omega-v4", action=argparse.BooleanOptionalAction, default=None,
                   help="Select the V4 architecture for a new training run")
    p.add_argument("--sv2-rule-features", action=argparse.BooleanOptionalAction, default=None,
                   help="Override the public Extra PP and follower feature contract for V4")
    p.add_argument("--ast-tree-bias", action=argparse.BooleanOptionalAction, default=None,
                   help="Independently toggle deep AST tree bias for ablation")
    p.add_argument("--ast-meta-root", action=argparse.BooleanOptionalAction, default=None,
                   help="Independently toggle AST metadata root node early fusion for ablation")
    p.add_argument("--ast-rel-pos", action=argparse.BooleanOptionalAction, default=None,
                   help="Independently toggle AST relative token position bias for ablation")
    p.add_argument("--semantic-deck-belief", action="store_true",
                   help="Learn a shared AST prior alongside card-specific deck logits")
    p.add_argument("--action-set-block", action="store_true",
                   help="Add learnable null pointers and an action FFN; export RNETv216")
    p.add_argument("--slot-capacity", action="store_true",
                   help="Cap across-slot card mass by the deck posterior; export RNETv217")
    p.add_argument("--history-belief", action="store_true",
                   help="Condition the capacity-aware belief head on public opponent board and recent plays")
    p.add_argument("--phase-policy-weight", type=float, default=0.15,
                   help="Terminal-outcome policy loss for logged mulligan and prompt decisions")
    p.add_argument("--value-surprise-mix", type=float, default=0.0,
                   help="Mixture proportion for terminal WDL surprise replay with partial importance correction")
    p.add_argument("--sil-weight", type=float, default=0.0,
                   help="Generic Self-Imitation Learning weight on positive-advantage chosen actions")
    p.add_argument("--v7-her-weight", type=float, default=0.0,
                   help="V7-HER training-time Hindsight Goal-Conditioned Policy + Reachability + G2W weight")
    p.add_argument("--disable-belief-loss", action="store_true",
                   help="Zero out opponent belief & privileged critic losses (for deckless dummy bootcamp)")
    p.add_argument("--elite-traj-file", default=None,
                   help="Optional mined positive-surprise elite trajectory (.otraj) for upsampled replay")
    p.add_argument("--elite-fraction", type=float, default=0.0,
                   help="Per-batch sampling fraction from --elite-traj-file (in [0, 0.5])")
    p.add_argument("--elite-policy-only", action="store_true",
                   help="Mask WDL/Priv/HL-Gauss/Dual-Clock value losses on --elite-traj-file rows so all-win worldline samples train policy/choice heads only")
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=1.5e-3)
    p.add_argument("--deck-dropout", type=float, default=0.12)
    p.add_argument("--wdl-deck-dropout", type=float, default=0.35)
    p.add_argument("--priv-critic-weight", type=float, default=0.25)
    p.add_argument("--hl-gauss-weight", type=float, default=0.05)
    p.add_argument("--dual-clock-weight", type=float, default=0.10, help="双时钟辅助头损失权重（防御生存/进攻斩杀时钟）")
    p.add_argument("--ema-decay", type=float, default=0.0)
    p.add_argument("--use-muon", action="store_true")
    p.add_argument("--confident-prob-thresh", type=float, default=0.92)
    p.add_argument("--confident-keep-prob", type=float, default=1.0)
    p.add_argument("--exit-margin-boost", type=float, default=0.0)
    p.add_argument("--calibrate-wdl", action="store_true")
    p.add_argument("--calibration-traj-files", nargs="+")
    p.add_argument("--early-stop-patience", type=int, default=0)
    p.add_argument("--save-resume-state", action="store_true")
    p.add_argument("--locked-decks", default=None,
                   help="Comma-separated deck names that are converged/locked and receive boosted R-NaD anchoring")
    p.add_argument("--locked-rnad-mult", type=float, default=2.0,
                   help="R-NaD KL multiplier applied to locked decks to prevent drift while other decks explore")
    p.add_argument("--seed", type=int, default=20260417)
    train_pipeline(p.parse_args())
