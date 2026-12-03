import argparse
import copy
import json
import os
from pathlib import Path
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from training_state import atomic_save, capture_rng, load_training_state, restore_rng, training_identity
from training_columns import (
    CONTINUATION_PAGE, COLUMN_TYPES, DecisionPages, DoubleBufferedBatches, load_columnar_splits,
    materialize_episode_frames, split_episode_frames,
)
from gpu_timeslice import gpu_slice

from omega_core import (
    ACT_FEAT_DIM,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    hl_gauss_targets,
    infer_model_config_from_checkpoint,
    load_compatible_state_dict,
)
from omega_optim import HybridMuonAdamW, ModelEma, learnability_weights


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
    ])


def load_trajectory_splits(paths, dtype, cache_directory=None, split_sources=None):
    if cache_directory:
        return load_columnar_splits(paths, dtype, cache_directory, split_sources)
    sources = paths if split_sources is None else split_sources
    selected = {Path(path).resolve() for path in paths}
    groups = [[frame for frame in group if frame[2] in selected]
              for group in split_episode_frames(sources, dtype)]
    if split_sources is None and not all(groups):
        raise ValueError("Train and validation both require independent episodes")
    return (*[materialize_episode_frames(group, dtype) for group in groups], *map(len, groups))


def evaluate_belief_recall(model: ReshadowOmegaModel, data: np.ndarray, device: torch.device,
                           non_token_mask: torch.Tensor, train_data: np.ndarray) -> dict:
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
    with torch.no_grad(), gpu_slice("learning", torch.cuda.synchronize if device.type == "cuda" else None):
        c_idx = torch.from_numpy(sub["card_idx"].astype(np.int64)).to(device)
        p_msk = torch.from_numpy(sub["pad_mask"] != 0).to(device)
        e_fts = torch.from_numpy(sub["feats"].copy()).to(device)
        own_b = torch.from_numpy(sub["own_bag"].astype(np.float32)).to(device)
        opp_b = torch.from_numpy(sub["opp_bag"].astype(np.float32)).to(device)
        clan = torch.from_numpy(sub["opp_clan"].astype(np.int64)).to(device)
        a_knd = torch.from_numpy(sub["act_kind"].astype(np.int64)).to(device)
        a_src = torch.from_numpy(sub["act_src"].astype(np.int64)).to(device)
        a_dst = torch.from_numpy(sub["act_dst"].astype(np.int64)).to(device)
        a_fts = torch.from_numpy(sub["act_feats"].copy()).to(device)
        l_msk = torch.from_numpy(sub["legal_mask"] != 0).to(device)
        true_bag = torch.from_numpy(sub["true_opp_hid_bag"].astype(np.float32)).to(device)

        _, _, _, _, deck_post, slot_logits, _ = model(
            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk, training_mode=False
        )

        card_clan = model.card_clan_idx.unsqueeze(0)
        legal = non_token_mask.bool().unsqueeze(0) & ((clan[:, None] == 0)
                | (card_clan == 0) | (card_clan == clan[:, None])) & (opp_b < 3)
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
        frequency = np.stack([
            (train_data["true_opp_hid_bag"][train_data["opp_clan"] == c] > 0).sum(axis=0)
            for c in range(8)
        ])
        freq = torch.as_tensor(frequency, device=device)[clan.clamp(0, 7)]
        freq_idx = freq.masked_fill(~legal, -1).topk(k=top_k, dim=-1).indices
        freq_recall = ((true_present.gather(1, freq_idx) * legal.gather(1, freq_idx)).sum(dim=-1) / total_distinct).mean().item()
        targets = torch.from_numpy(sub["true_slot_cards"].astype(np.int64)).to(device)
        slot_rows, slot_cols = torch.where(targets >= 0)
        slot_metrics = {}
        if len(slot_rows) and slot_logits is not None:
            probs = slot_logits[slot_rows, slot_cols].float().softmax(dim=-1)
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


def terminal_head_losses(wdl_logits, wdl_targets, auxiliary_predictions, auxiliary_targets, valid):
    weights = valid.to(dtype=torch.float32)
    denominator = weights.sum().clamp_min(1)
    hard = F.one_hot(wdl_targets.clamp(0, 2), num_classes=3).float()
    smooth = .97 * hard + .01
    outcome_rows = -(smooth * F.log_softmax(wdl_logits.float(), dim=-1)).sum(dim=-1)
    outcome_loss = (outcome_rows * weights).sum() / denominator
    safe_auxiliary = torch.where(valid.unsqueeze(-1), auxiliary_targets, torch.zeros_like(auxiliary_targets))
    auxiliary_rows = F.smooth_l1_loss(auxiliary_predictions.float(), safe_auxiliary, reduction="none").mean(dim=-1)
    auxiliary_loss = (auxiliary_rows * weights).sum() / denominator
    return outcome_loss, auxiliary_loss


def policy_target_loss(log_probabilities, targets, row_weights=None):
    valid = targets.sum(dim=-1) > 0
    weights = valid.float()
    if row_weights is not None:
        weights = weights * row_weights
    return (-(targets * log_probabilities).sum(dim=-1) * weights).sum() / weights.sum().clamp_min(1)


def train_pipeline(args):
    if os.environ.get("OMEGA_GPU_SLICE_DIRECTORY") and (args.prefetch_training or args.preload_training):
        raise ValueError("GPU microbatch arbitration requires on-demand batches without independent CUDA prefetch")
    if args.prefetch_training and args.preload_training:
        raise ValueError("Select either preloaded columns or bounded double buffering")
    if args.calibrate_wdl and not args.calibration_traj_files:
        raise ValueError("WDL calibration requires independent --calibration-traj-files")
    if not 0 <= args.policy_prior_weight <= 1:
        raise ValueError("Policy-prior weight must be in [0,1]")
    if args.checkpoint_every < 1 or args.stop_after_steps < 0:
        raise ValueError("Checkpoint interval must be positive and stop step nonnegative")
    identity = training_identity(args)
    if args.verify_preloaded_batches and not args.preload_training:
        raise ValueError("Batch verification requires --preload-training")
    if args.deterministic:
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
        torch.use_deterministic_algorithms(True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if args.prefetch_training and device.type != "cuda":
        raise ValueError("--prefetch-training requires CUDA")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    ast_bank["semanticMode"] = args.semantics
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
        d_model=128 if d_model is None else int(d_model),
        n_heads=4 if n_heads is None else int(n_heads),
        n_layers=3 if n_layers is None else int(n_layers),
        arch_version=2 if arch_version is None else int(arch_version),
    ).to(device)
    if args.init_ckpt and os.path.exists(args.init_ckpt):
        load_compatible_state_dict(model, args.init_ckpt, ast_bank, device)
        if args.upgrade_ast_parents:
            model.ast_enc.configure_ast_parents(True)

    num_cards = model.num_cards
    zero_shot_mask = torch.zeros(num_cards, dtype=torch.bool, device=device)
    if args.zero_shot_indices:
        for idx in args.zero_shot_indices:
            if 0 <= idx < num_cards:
                zero_shot_mask[idx] = True
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

    anchor_model = None
    if args.rnad_anchor and os.path.exists(args.rnad_anchor):
        anchor_model = copy.deepcopy(model).to(device)
        load_compatible_state_dict(anchor_model, args.rnad_anchor, ast_bank, device)
        anchor_model.eval()
        for p in anchor_model.parameters():
            p.requires_grad_(False)

    non_token_mask = torch.tensor(
        [0.0 if c["isToken"] else 1.0 for c in ast_bank["cards"]],
        dtype=torch.float32, device=device
    )
    card_clan_idx = torch.tensor(
        [int(c["clanIdx"]) for c in ast_bank["cards"]],
        dtype=torch.long, device=device
    )
    bel_card_mask = non_token_mask.clone()
    if zero_shot_mask.any():
        bel_card_mask[zero_shot_mask] = 0.0

    def build_sample_belief_mask(opp_clan_col: torch.Tensor) -> torch.Tensor:
        # 仅对「非衍生构筑卡、非物理隔离零样本卡、且属于敌方主职业或中立」的合法候选卡计算牌库后验 BCE，
        # 既杜绝将零样本留出卡误训成 0% 携带负样本，又将模型容量聚焦于敌方职业真实构筑空间。
        c_row = card_clan_idx.unsqueeze(0)
        o_col = opp_clan_col.unsqueeze(1)
        legal_clan = (c_row == 0) | (c_row == o_col) | (o_col <= 0)
        return legal_clan.float() * bel_card_mask.unsqueeze(0)

    trajectory_dtype = build_traj_dtype(num_cards)
    bc_train = None
    if not 0 <= args.replay_bc_fraction < 1:
        raise ValueError("Replay BC fraction must be in [0, 1)")
    if args.replay_bc_fraction > 0 and not args.replay_bc_file:
        raise ValueError("Positive BC fraction requires --replay-bc-file")
    split_sources = [*args.traj_files, args.replay_bc_file] if args.replay_bc_file else None
    train_data, val_data, train_episodes, val_episodes = load_trajectory_splits(
        args.traj_files, trajectory_dtype, args.columnar_cache, split_sources)
    if args.replay_bc_file:
        if os.path.abspath(args.replay_bc_file) in {os.path.abspath(p) for p in args.traj_files}:
            raise ValueError("BC replay must be supplied separately from the active trajectories")
        bc_train, bc_val, bc_train_episodes, bc_val_episodes = load_trajectory_splits(
            [args.replay_bc_file], trajectory_dtype, args.columnar_cache, split_sources)
        # Both the zero-replay control and mixed-replay treatment see this validation panel.
        val_data = np.concatenate([val_data, bc_val])
        val_episodes += bc_val_episodes
        if args.replay_bc_fraction:
            train_episodes += bc_train_episodes
        else:
            bc_train = None
    cf_train, cf_val = None, None
    if args.counterfactual_weight > 0:
        if not args.counterfactual_file:
            raise ValueError("A counterfactual file is required when that loss is enabled")
        cf_train, cf_val, _, _ = load_trajectory_splits([args.counterfactual_file], build_traj_dtype(num_cards), args.columnar_cache)
        for shard in (cf_train, cf_val):
            if np.any((shard["phase_flag"] & 3) != 3):
                raise ValueError("Ordinary trajectory rows supplied as counterfactual labels")
    if any(np.any((rows["phase_flag"] & 3) == 3) for rows in (train_data, val_data, bc_train) if rows is not None):
        raise ValueError("Counterfactual rows cannot supervise ordinary policy, value or belief")
    total_samples = len(train_data) + len(val_data)

    def transition_loss(rows, training):
        def tensor(field, dtype):
            return torch.from_numpy(rows[field].astype(dtype)).to(device)

        logits = model(
            tensor("card_idx", np.int64), tensor("pad_mask", bool), tensor("feats", np.float32),
            tensor("own_bag", np.float32), tensor("opp_bag", np.float32), tensor("opp_clan", np.int64),
            tensor("act_kind", np.int64), tensor("act_src", np.int64), tensor("act_dst", np.int64),
            tensor("act_feats", np.float32), tensor("legal_mask", bool),
            training_mode=training, zero_shot_mask=zero_shot_mask,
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
    total_steps = max(1, args.epochs * ((len(train_pages.heads) + args.batch_size - 1) // args.batch_size))
    if use_muon:
        optimizer = HybridMuonAdamW(model, lr_adam=args.lr, lr_muon=args.lr * 8.0, weight_decay=1e-4)
        # 235.md 维度4 修复：为 --use-muon 补齐余弦退火调度，避免后期恒定高 LR 震荡
        scheds = [torch.optim.lr_scheduler.CosineAnnealingLR(optimizer.adam, T_max=total_steps, eta_min=args.lr * 0.08)]
        if optimizer.muon is not None:
            scheds.append(torch.optim.lr_scheduler.CosineAnnealingLR(optimizer.muon, T_max=total_steps, eta_min=args.lr * 8.0 * 0.08))
        scheduler = _MultiScheduler(scheds)
    else:
        optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=total_steps, eta_min=args.lr * 0.08)

    ema_decay = float(getattr(args, "ema_decay", 0.0))
    ema = ModelEma(model, decay=ema_decay, warmup_steps=0) if ema_decay > 0.0 else None

    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))

    def eval_validation_losses(eval_model: ReshadowOmegaModel, v_data: np.ndarray) -> dict:
        eval_model.eval()
        vp_sum, vw_sum, va_sum, vb_sum, v_cnt, value_count, policy_count = 0.0, 0.0, 0.0, 0.0, 0, 0, 0
        with torch.no_grad():
            # 卡牌 AST 嵌入表在整轮验证中恒定不变（权重不变、id_dropout 恒 0），
            # 每个 batch 重算一遍等于对全卡池重复跑 2 层 Transformer，纯属浪费。
            # 先整体算一次，再按 batch 复用，与 CUDA 守护进程的 precomputed_tables 同口径。
            # 注意：这里必须先关掉 id_dropout 再算表。compute_card_tables(training_mode=False)
            # 本身不做 dropout，但下面每 batch 的 forward 是以 training_mode=True 调用的
            # （为了拿 aux_preds 与未截断 slot_logits），若 id_dropout>0 就会在 forward 内部
            # 重新抽一次 keep_mask —— 那样「预计算的表」与「forward 内部算的表」就不是同一份，
            # 验证 loss 会带随机噪声。把 dropout 归零后两者逐位相同（已实测 maxdiff = 0.0）。
            saved_drop_tbl = eval_model.ast_enc.id_dropout
            eval_model.ast_enc.id_dropout = 0.0
            try:
                card_tables = eval_model.ast_enc.compute_card_tables(
                    training_mode=False, zero_shot_mask=zero_shot_mask
                )
            finally:
                eval_model.ast_enc.id_dropout = saved_drop_tbl

            pages = DecisionPages(v_data)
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
                    t_pol = torch.from_numpy(actions["target_pol"].copy()).to(device)
                    t_wdl = torch.from_numpy(vb["wdl"].astype(np.int64)).to(device)
                    t_bag = torch.from_numpy(vb["true_opp_hid_bag"].astype(np.float32)).to(device)
                    t_slots = torch.from_numpy(vb["true_slot_cards"].astype(np.int64)).to(device)
                    t_aux = torch.from_numpy(vb["aux_targets"].copy()).to(device)

                    # training_mode=True 仅在 id_dropout=0 下用于获取 aux_preds 与未截断 slot_logits（先暂时关闭 id_dropout）
                    saved_id_drop = eval_model.ast_enc.id_dropout
                    eval_model.ast_enc.id_dropout = 0.0
                    try:
                        pol_l, wdl_l, _, d_post_l, _, v_slot_l, v_aux_p = eval_model(
                            c_idx, p_msk, e_fts, own_b, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                            training_mode=True, zero_shot_mask=zero_shot_mask, wdl_deck_dropout=0.0,
                            precomputed_tables=card_tables
                        )
                    finally:
                        eval_model.ast_enc.id_dropout = saved_id_drop

                    l_pi = torch.where(l_msk, F.log_softmax(pol_l.float(), dim=-1), torch.zeros_like(pol_l, dtype=torch.float32))
                    vp = policy_target_loss(l_pi, t_pol).item()
                    known_policies = int(np.count_nonzero(actions["target_pol"].sum(axis=-1) > 0))
                    terminal_valid = torch.from_numpy((vb["phase_flag"] & 8) == 0).to(device)
                    value_loss, auxiliary_loss = terminal_head_losses(wdl_l, t_wdl, v_aux_p, t_aux, terminal_valid)
                    vw, va = value_loss.item(), auxiliary_loss.item()
                    known_values = int(np.count_nonzero((vb["phase_flag"] & 8) == 0))

                    m_rem = (3.0 - opp_b).clamp(min=1e-4)
                    v_bel_mask = build_sample_belief_mask(clan)
                    vb_raw = F.binary_cross_entropy_with_logits(d_post_l.float(), (t_bag / m_rem).clamp(0.0, 1.0), reduction="none")
                    vb_deck = ((vb_raw * v_bel_mask).sum() / v_bel_mask.sum().clamp(min=1.0)).item()
                    vb_slot = 0.0
                    if v_slot_l is not None:
                        v_valid_slot = (t_slots >= 0) & (t_slots < num_cards)
                        if zero_shot_mask.any():
                            v_valid_slot = v_valid_slot & (~zero_shot_mask[t_slots.clamp(0, num_cards - 1)])
                        if v_valid_slot.any():
                            vs_raw = v_slot_l.float()[v_valid_slot]
                            vs_logits = torch.where(vs_raw > -1e8, vs_raw.clamp(min=-20.0), vs_raw)
                            vb_slot = F.cross_entropy(vs_logits, t_slots[v_valid_slot]).item()
                    vb_loss = vb_deck + 0.35 * vb_slot

                    w_n = len(vb)
                    vp_sum += vp * known_policies
                    policy_count += known_policies
                    vw_sum += vw * known_values
                    va_sum += va * known_values
                    value_count += known_values
                    vb_sum += vb_loss * w_n
                    v_cnt += w_n
        d_n = max(1, v_cnt)
        vp_m, vw_m, va_m, vb_m = vp_sum / max(1, policy_count), vw_sum / max(1, value_count), va_sum / max(1, value_count), vb_sum / d_n
        return {
            "valPolicyLoss": round(vp_m, 4),
            "valPolicyRows": policy_count,
            "valWdlLoss": round(vw_m, 4),
            "valAuxLoss": round(va_m, 4),
            "valBeliefLoss": round(vb_m, 4),
            "valComposite": round(vp_m + 0.85 * vw_m + 0.30 * va_m + 0.80 * vb_m, 4),
            "valOutcomeRows": value_count,
        }

    t0 = time.time()
    history = []
    best_val_comp = float("inf")
    best_state = None
    best_epoch_metrics = None
    replay_rng = np.random.default_rng(args.seed)
    optimized_rows = replayed_rows = optimizer_steps = optimized_outcome_rows = 0
    ema_rnad_kl = 0.0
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
        ema_rnad_kl = saved.get("ema_rnad_kl", 0.)
        restore_rng(saved["rng"])

    def checkpoint(epoch, offset, epoch_state):
        atomic_save({"version": 1, "identity": identity, "model": model.state_dict(),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict() if scheduler is not None else None,
            "ema": ema.shadow.state_dict() if ema is not None else None,
            "ema_updates": ema.num_updates if ema is not None else 0,
            "scaler": scaler.state_dict(), "rng": capture_rng(),
            "epoch": epoch, "next_batch": offset, "epoch_state": epoch_state,
            "replay_rng": replay_rng.bit_generator.state, "history": history, "ema_rnad_kl": ema_rnad_kl,
            "best_val_comp": best_val_comp, "best_state": best_state,
            "best_epoch_metrics": best_epoch_metrics,
            "counts": (optimized_rows, replayed_rows, optimizer_steps, optimized_outcome_rows)}, state_path)

    training_columns = replay_columns = None
    preloaded_bytes = 0
    if args.preload_training:
        column_types = {
            "phase_flag": np.int64,
            "card_idx": np.int64,
            "pad_mask": np.bool_,
            "feats": np.float32,
            "own_bag": np.float32,
            "opp_bag": np.float32,
            "opp_clan": np.int64,
            "act_kind": np.int64,
            "act_src": np.int64,
            "act_dst": np.int64,
            "act_feats": np.float32,
            "legal_mask": np.bool_,
            "target_pol": np.float32,
            "wdl": np.int64,
            "true_opp_hid_bag": np.float32,
            "true_slot_cards": np.int64,
            "aux_targets": np.float32,
        }
        preloaded_bytes = sum(
            len(rows) * int(np.prod(rows.dtype[field].shape or (1,))) * np.dtype(dtype).itemsize
            for rows in (train_data, bc_train) if rows is not None
            for field, dtype in column_types.items())
        if device.type == "cuda" and preloaded_bytes > torch.cuda.mem_get_info()[0] // 3:
            raise ValueError("Preloaded training columns exceed one third of free GPU memory")
        def preload(rows):
            return {field: torch.from_numpy(rows[field].astype(dtype, copy=True)).to(device)
                    for field, dtype in column_types.items()}
        training_columns = preload(train_data)
        replay_columns = None if bc_train is None else preload(bc_train)

    for epoch in range(first_epoch, args.epochs + 1):
        model.train()
        ep_perm = (saved_epoch["permutation"] if saved_epoch is not None else
                   np.random.permutation(train_pages.heads))
        # Accumulate detached metrics on device, transferring once per epoch.
        loss_sums = torch.zeros(6, device=device, dtype=torch.float64)
        n_batches = 0
        cf_rng = np.random.default_rng(args.seed + epoch)
        if saved_epoch is not None:
            loss_sums.copy_(saved_epoch["loss_sums"].to(device))
            n_batches = saved_epoch["batches"]
            cf_rng.bit_generator.state = saved_epoch["cf_rng"]
            saved_epoch = None

        batches = (DoubleBufferedBatches(train_data, ep_perm, next_batch, args.batch_size, device)
                   if args.prefetch_training else
                   ((start, ep_perm[start:start + args.batch_size], None, None)
                    for start in range(next_batch, len(ep_perm), args.batch_size)))
        for start, active_indices, buffered_batch, buffered_columns in batches:
            batch = train_data[active_indices] if buffered_batch is None else buffered_batch
            bc_indices = None
            if bc_train is not None:
                count = min(len(batch) - 1, round(len(batch) * args.replay_bc_fraction))
                if count:
                    bc_indices = replay_rng.choice(replay_pages.heads, size=count)
                    batch = np.concatenate([batch[:-count], bc_train[bc_indices]])
                    replayed_rows += count
            optimized_rows += len(batch)
            optimized_outcome_rows += int(np.count_nonzero((batch["phase_flag"] & 8) == 0))
            optimizer_steps += 1

            wide_actions = None
            active_heads = active_indices if bc_indices is None else active_indices[:-len(bc_indices)]
            if train_pages.wide or (replay_pages is not None and replay_pages.wide):
                width = train_pages.width(active_heads)
                if bc_indices is not None:
                    width = max(width, replay_pages.width(bc_indices))
                if width > 1:
                    wide_actions = train_pages.actions(batch[:len(active_heads)], active_heads, width)
                    if bc_indices is not None:
                        replay_actions = replay_pages.actions(batch[len(active_heads):], bc_indices, width)
                        wide_actions = {field: np.concatenate((values, replay_actions[field]))
                                        for field, values in wide_actions.items()}

            def batch_tensor(field, dtype):
                if wide_actions is not None and field in wide_actions:
                    return torch.from_numpy(wide_actions[field].astype(dtype, copy=False)).to(device)
                if buffered_columns is not None:
                    current = buffered_columns[field]
                    return current if bc_indices is None else torch.cat((current[:-len(bc_indices)],
                        torch.from_numpy(bc_train[field][bc_indices].astype(dtype, copy=True)).to(device)))
                if training_columns is None:
                    return torch.from_numpy(batch[field].astype(dtype, copy=True)).to(device)
                current = training_columns[field][active_device_indices]
                result = current if bc_indices is None else torch.cat(
                    (current[:-len(bc_indices)], replay_columns[field][bc_device_indices]))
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
                terminal_valid = (phases & 8) == 0
                prior_rows = ((phases >> 4) & 7) == 4
                source_weight = torch.where(prior_rows, args.policy_prior_weight, 1.0)

                # 对己方牌库袋施加轻量单卡伯努利扰动 (默认 12%) 防止死记特定 40 张牌表签名，同时完整保留构筑条件化能力
                if args.deck_dropout > 0.0:
                    deck_noise = (torch.rand_like(own_b) >= args.deck_dropout).float()
                    own_b_reg = own_b * deck_noise
                else:
                    own_b_reg = own_b

                with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                    pol_logits, wdl_logits, _, deck_post_logits, deck_posterior, slot_logits_all, aux_preds = model(
                        c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                        training_mode=True, zero_shot_mask=zero_shot_mask, wdl_deck_dropout=args.wdl_deck_dropout
                    )

                    # 1. Policy KL / Cross-Entropy vs Teacher or Gumbel Improved Policy
                    log_pi = F.log_softmax(pol_logits.float(), dim=-1)
                    log_pi = torch.where(l_msk, log_pi, torch.zeros_like(log_pi))
                    conf_keep = float(getattr(args, "confident_keep_prob", 1.0))
                    exit_boost = float(getattr(args, "exit_margin_boost", 0.0))
                    if conf_keep < 1.0 or exit_boost > 0.0:
                        with torch.no_grad():
                            pi_p = F.softmax(pol_logits.detach().float(), dim=-1) * l_msk.float()
                            pi_max, pi_top = pi_p.max(dim=-1)
                            tgt_max, tgt_top = target_pol.max(dim=-1)
                            pol_w = torch.ones_like(pi_max)
                            exempt = (e_fts[:, 0, 24] > 0.1) | (e_fts[:, 0, 3] <= 0.5) | (e_fts[:, 0, 4] <= 0.5)
                            if conf_keep < 1.0:
                                easy = (pi_max > float(getattr(args, "confident_prob_thresh", 0.92))) & (pi_top == tgt_top) & (~exempt)
                                pol_w = torch.where(easy, pol_w * conf_keep, pol_w)
                            if exit_boost > 0.0:
                                override = (tgt_top != pi_top) & (tgt_max > 0.5)
                                pol_w = torch.where(override, pol_w * (1.0 + exit_boost), pol_w)
                        per_row_ce = -(target_pol * log_pi).sum(dim=-1)
                        pol_valid_w = (target_pol.sum(dim=-1) > 0).float() * pol_w * source_weight
                        loss_pol = (per_row_ce * pol_valid_w).sum() / pol_valid_w.sum().clamp_min(1.0)
                    else:
                        loss_pol = policy_target_loss(log_pi, target_pol, source_weight)

                    # 2. 100% 真实对局胜平负 WDL 交叉熵（彻底移除人工血差/场攻公式掺杂！）
                    loss_wdl, loss_aux = terminal_head_losses(wdl_logits, wdl_target, aux_preds, aux_targets, terminal_valid)

                    # 4. Opponent Belief Loss (Deck Remaining Fraction BCE on legal non-heldout cards + Hidden Hand Slot CE)
                    max_rem = (3.0 - opp_b).clamp(min=1e-4)
                    target_frac = (true_hid_bag / max_rem).clamp(0.0, 1.0)
                    b_bel_mask = build_sample_belief_mask(clan)
                    bce_deck_raw = F.binary_cross_entropy_with_logits(deck_post_logits.float(), target_frac, reduction="none")
                    loss_bel_deck = (bce_deck_raw * b_bel_mask).sum() / b_bel_mask.sum().clamp(min=1.0)

                    loss_bel_slot = torch.tensor(0.0, device=device)
                    if slot_logits_all is not None:
                        valid_slot = (true_slots >= 0) & (true_slots < num_cards)
                        # 留出零样本卡必须与 loss_bel_deck 保持同一口径：它们的 id_residual 被强制清零、
                        # 牌库后验被校准成中性先验，模型在结构上就无法（也不应该）逐卡辨识它们。
                        # 若仍拿它们当槽位 CE 的正类目标，等于用「学不到的标签」持续注入噪声梯度，
                        # 并把留出卡训成暗牌槽位的高置信答案（破坏 Gate 5C 的零样本隔离前提）。
                        if zero_shot_mask.any():
                            valid_slot = valid_slot & (~zero_shot_mask[true_slots.clamp(0, num_cards - 1)])
                        if valid_slot.any():
                            s_raw = slot_logits_all.float()[valid_slot]
                            # 235.md 维度4 修复：仅稳定有效列下界，禁止把 -1e9 掩码掉的留出卡/非法列抬升到 -20.0
                            s_logits = torch.where(s_raw > -1e8, s_raw.clamp(min=-20.0), s_raw)
                            s_targets = true_slots[valid_slot]
                            loss_bel_slot = F.cross_entropy(s_logits, s_targets)

                    prediction_count = (deck_posterior.float() * b_bel_mask).sum(dim=1) / 40.
                    observed_count = (true_hid_bag * b_bel_mask).sum(dim=1) / 40.
                    loss_bel = loss_bel_deck + 0.35 * loss_bel_slot + 0.05 * F.smooth_l1_loss(
                        prediction_count, observed_count)

                    # 5. R-NaD 正则化锚点策略变换（236.md 4.4 修复：使用纯 KL 阻尼，不再用 clamp(1e-4) 篡改搜索目标或复活 0 概率动作）
                    loss_rnad = torch.tensor(0.0, device=device)
                    if anchor_model is not None and args.rnad_kl > 0:
                        with torch.no_grad():
                            anc_pol, _, _, _, _, _, _ = anchor_model(
                                c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                                training_mode=False, zero_shot_mask=zero_shot_mask
                            )
                            log_anc = F.log_softmax(anc_pol.float(), dim=-1)
                            log_anc = torch.where(l_msk, log_anc, torch.zeros_like(log_anc))
                        policy_valid = target_pol.sum(dim=-1) > 0
                        pi = F.softmax(pol_logits.float(), dim=-1) * l_msk.float()
                        loss_rnad = ((pi * (log_pi - log_anc)).sum(dim=-1) * policy_valid.float()).sum() / policy_valid.sum().clamp_min(1)
                        kl_lr_tgt = float(getattr(args, "kl_lr_target", 0.0))
                        if kl_lr_tgt > 0.0:
                            cur_rnad_kl = float(loss_rnad.detach().cpu())
                            ema_rnad_kl = cur_rnad_kl if optimizer_steps <= 1 else (0.8 * ema_rnad_kl + 0.2 * cur_rnad_kl)
                            if optimizer_steps % 8 == 0 and ema_rnad_kl > kl_lr_tgt:
                                for opt_part in ([optimizer.adam, optimizer.muon] if hasattr(optimizer, "adam") else [optimizer]):
                                    if opt_part is not None:
                                        for pg in opt_part.param_groups:
                                            pg["lr"] = max(1e-6, float(pg["lr"]) * 0.85)

                    total_loss = loss_pol + 0.85 * loss_wdl + 0.30 * loss_aux + 0.80 * loss_bel + args.rnad_kl * loss_rnad
                    # V2 增强：不对称特权 Critic 损失 + HL-Gauss 分布辅助损失（仅训练期启用，零推理开销）
                    priv_w = float(getattr(args, "priv_critic_weight", 0.35))
                    if priv_w > 0.0 and hasattr(model, "compute_privileged_wdl") and terminal_valid.any():
                        priv_logits = model.compute_privileged_wdl(true_hid_bag)
                        priv_ce = F.cross_entropy(priv_logits.float(), wdl_target.clamp(0, 2), reduction="none")
                        tv_f = terminal_valid.float()
                        loss_priv = (priv_ce * tv_f).sum() / tv_f.sum().clamp_min(1.0)
                        total_loss = total_loss + priv_w * loss_priv
                    hl_w = float(getattr(args, "hl_gauss_weight", 0.15))
                    if hl_w > 0.0 and hasattr(model, "compute_hl_gauss_logits") and terminal_valid.any():
                        m_log, r_log = model.compute_hl_gauss_logits()
                        m_tgt = hl_gauss_targets(aux_targets[:, 1] + aux_targets[:, 2], -1.5, 1.5, 15)
                        r_tgt = hl_gauss_targets(aux_targets[:, 3], 0.0, 1.5, 15)
                        hl_row = -(m_tgt * F.log_softmax(m_log.float(), dim=-1)).sum(dim=-1) - (r_tgt * F.log_softmax(r_log.float(), dim=-1)).sum(dim=-1)
                        tv_f = terminal_valid.float()
                        total_loss = total_loss + hl_w * ((hl_row * tv_f).sum() / tv_f.sum().clamp_min(1.0))
                    if cf_train is not None:
                        subset = cf_train[cf_rng.integers(len(cf_train), size=min(64, len(cf_train)))]
                        cf_loss = transition_loss(subset, training=True)
                        loss_sums[5] += cf_loss.detach()
                        total_loss = total_loss + args.counterfactual_weight * cf_loss

                def _zero_heldout_grad():
                    if zero_shot_mask.any() and model.ast_enc.id_residual.grad is not None:
                        model.ast_enc.id_residual.grad[zero_shot_mask] = 0.0

                if use_muon:
                    optimizer.zero_grad()
                    if scaler.is_enabled():
                        scaler.scale(total_loss).backward()
                        scaler.unscale_(optimizer.adam)
                        if optimizer.muon is not None:
                            scaler.unscale_(optimizer.muon)
                        _zero_heldout_grad()
                        # 235.md 维度4 修复：FP16 + HybridMuonAdamW 原子有限性门控，避免两个子优化器半边步进半边跳过
                        all_finite = all(
                            bool(torch.isfinite(p.grad).all())
                            for p in model.parameters()
                            if p.grad is not None
                        )
                        if all_finite:
                            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                            scaler.step(optimizer.adam)
                            if optimizer.muon is not None:
                                scaler.step(optimizer.muon)
                        scaler.update()
                    else:
                        total_loss.backward()
                        _zero_heldout_grad()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                        optimizer.step()
                else:
                    optimizer.zero_grad(set_to_none=True)
                    if scaler.is_enabled():
                        scaler.scale(total_loss).backward()
                        scaler.unscale_(optimizer)
                        _zero_heldout_grad()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                        scaler.step(optimizer)
                        scaler.update()
                    else:
                        total_loss.backward()
                        _zero_heldout_grad()
                        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                        optimizer.step()

                if zero_shot_mask.any():
                    with torch.no_grad():
                        model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

                if ema is not None:
                    ema.update(model)
                if scheduler is not None:
                    scheduler.step()

                loss_sums[:5] += torch.stack((loss_pol, loss_wdl, loss_bel, loss_aux, loss_rnad)).detach()
                n_batches += 1
            if optimizer_steps % args.checkpoint_every == 0 or optimizer_steps == args.stop_after_steps:
                checkpoint(epoch, start + args.batch_size, {"permutation": ep_perm,
                    "loss_sums": loss_sums.detach().cpu(), "batches": n_batches,
                    "cf_rng": cf_rng.bit_generator.state})
            if args.stop_after_steps and optimizer_steps >= args.stop_after_steps:
                print("TRAIN_PAUSED " + state_path, flush=True)
                for dataset in (train_data, bc_train, cf_train):
                    if hasattr(dataset, "close"):
                        dataset.close()
                return

        denom = max(1, n_batches)
        pol_loss_sum, wdl_loss_sum, bel_loss_sum, aux_loss_sum, rnad_loss_sum, cf_loss_sum = loss_sums.cpu().tolist()
        eval_target = ema.shadow if ema is not None else model
        val_m = eval_validation_losses(eval_target, val_data)
        if cf_val is not None:
            with torch.no_grad():
                losses = [(len(chunk), transition_loss(chunk, training=False).item())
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
            **val_m,
        }
        if val_m["valComposite"] <= best_val_comp:
            best_val_comp = val_m["valComposite"]
            best_state = {k: v.detach().cpu().clone() for k, v in eval_target.state_dict().items()}
            best_epoch_metrics = ep_entry

        history.append(ep_entry)
        checkpoint(epoch + 1, 0, None)
        print("TRAIN_EPOCH " + json.dumps({"epoch": epoch, "epochs": args.epochs,
            "optimizerBatches": optimizer_steps, "elapsedSec": round(time.time() - t0, 2), **val_m}), flush=True)
        next_batch = 0

    if best_state is not None:
        model.load_state_dict({k: v.to(device) for k, v in best_state.items()})

    if zero_shot_mask.any():
        with torch.no_grad():
            model.ast_enc.id_residual.data[zero_shot_mask] = 0.0
            model.bel_obs.weight.data[:, zero_shot_mask] = 0.0
            model.bel_deck.weight.data[zero_shot_mask] = 0.0
            c_emb = model.clan_emb.weight[1:8]
            b_obs0 = model.bel_obs.bias.unsqueeze(0).expand(7, -1)
            b_h0 = F.silu(model.bel_hid(torch.cat([c_emb, b_obs0], dim=-1)))
            seen_non_tok = (bel_card_mask > 0.5)
            if seen_non_tok.any():
                logits0 = model.bel_deck(b_h0)[:, seen_non_tok]
                calib_bias = float(logits0.median().clamp(-3.2, -1.6).item())
            else:
                calib_bias = -2.30
            model.bel_deck.bias.data[zero_shot_mask] = calib_bias
            # 这里不再事后把衍生卡 bias 改成 -8.0：前向已经按「非衍生且职业合法」施加了
            # 掩码，衍生卡与外职业卡的 deck_posterior 恒为 0，既不会进入 slot_probs，
            # 其梯度也因掩码乘法恒为 0。训练期与推理期口径完全一致，不存在突改权重的跳变。

    belief_metrics = evaluate_belief_recall(model, val_data[DecisionPages(val_data).heads], device, non_token_mask, train_data)
    cards = ast_bank["cards"]
    seen = np.zeros(num_cards, dtype=bool)
    for shard in (train_data, val_data, bc_train, cf_train, cf_val):
        if shard is None:
            continue
        encoded = shard["card_idx"]
        known_indices = np.unique(np.where(encoded <= -2, -2 - encoded, encoded))
        seen[known_indices[known_indices >= 0]] = True
        seen |= shard["own_bag"].any(axis=0) | shard["opp_bag"].any(axis=0) | shard["true_opp_hid_bag"].any(axis=0)
    wdl_calibration = None
    if calibration_rows is not None:
        from calibrate_wdl_temperature import fit_and_apply_wdl_temperature
        model.eval()
        cal_logits, cal_targets = [], []
        with torch.no_grad():
            for st in range(0, min(len(calibration_rows), 4000), args.batch_size):
                vb = calibration_rows[st:st + args.batch_size]
                valid_out = (vb["phase_flag"] & (8 | CONTINUATION_PAGE)) == 0
                if not valid_out.any():
                    continue
                vb = vb[valid_out]
                _, wl, _, _, _, _, _ = model(
                    torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device),
                    torch.from_numpy(vb["pad_mask"] != 0).to(device),
                    torch.from_numpy(vb["feats"].copy()).to(device),
                    torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device),
                    torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device),
                    torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device),
                    torch.from_numpy(vb["act_kind"].astype(np.int64)).to(device),
                    torch.from_numpy(vb["act_src"].astype(np.int64)).to(device),
                    torch.from_numpy(vb["act_dst"].astype(np.int64)).to(device),
                    torch.from_numpy(vb["act_feats"].copy()).to(device),
                    torch.from_numpy(vb["legal_mask"] != 0).to(device),
                    training_mode=False, zero_shot_mask=zero_shot_mask,
                )
                cal_logits.append(wl.float().cpu())
                cal_targets.append(torch.from_numpy(vb["wdl"].astype(np.int64)))
        if not cal_logits or sum(len(logits) for logits in cal_logits) < 32:
            raise ValueError("WDL calibration requires at least 32 valid held-out decisions")
        if cal_logits:
            wdl_calibration = fit_and_apply_wdl_temperature(model, torch.cat(cal_logits, dim=0), torch.cat(cal_targets, dim=0))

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
        "trainOutcomeRows": int(np.count_nonzero((train_data["phase_flag"] & 8) == 0)),
        "trainPolicyRows": int(np.count_nonzero(train_data["target_pol"].sum(axis=-1) > 0)),
        "replayedBcRows": replayed_rows,
        "labelSources": dict(zip(
            ("unspecified", "teacher", "dagger", "tacticalDrill", "policyPrior", "search", "sampledLethal", "publicTransition"),
            np.bincount((train_data["phase_flag"][train_pages.heads] >> 4) & 7, minlength=8).tolist())),
        "recordedExposureCardIds": [int(cards[i]["cardId"]) for i in np.flatnonzero(seen)],
        "epochs": args.epochs,
        "elapsedSec": round(time.time() - t0, 2),
        "finalMetrics": best_epoch_metrics if best_epoch_metrics is not None else (history[-1] if history else {}),
        "beliefRecall": belief_metrics,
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
    p.add_argument("--rnad-kl", type=float, default=0.05)
    p.add_argument("--zero-shot-indices", nargs="*", type=int, default=None)
    p.add_argument("--out-ckpt", required=True)
    p.add_argument("--out-rnet", required=True)
    p.add_argument("--out-metrics", default=None)
    p.add_argument("--preload-training", action="store_true")
    p.add_argument("--prefetch-training", action="store_true")
    p.add_argument("--columnar-cache")
    p.add_argument("--deterministic", action="store_true")
    p.add_argument("--verify-preloaded-batches", action="store_true")
    p.add_argument("--resume-training-state")
    p.add_argument("--checkpoint-every", type=int, default=100)
    p.add_argument("--stop-after-steps", type=int, default=0,
                   help="Save an exact optimizer checkpoint and pause at this global update count")
    p.add_argument("--d-model", type=int, default=None, help="Transformer hidden width (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--n-heads", type=int, default=None, help="Attention head count (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--n-layers", type=int, default=None, help="Transformer layer count (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--arch-version", type=int, default=None, help="Model architecture version (auto-inferred from --init-ckpt if omitted)")
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=1.5e-3)
    p.add_argument("--deck-dropout", type=float, default=0.12)
    p.add_argument("--wdl-deck-dropout", type=float, default=0.35)
    p.add_argument("--priv-critic-weight", type=float, default=0.35)
    p.add_argument("--hl-gauss-weight", type=float, default=0.15)
    p.add_argument("--ema-decay", type=float, default=0.0)
    p.add_argument("--use-muon", action="store_true")
    p.add_argument("--confident-prob-thresh", type=float, default=0.92)
    p.add_argument("--confident-keep-prob", type=float, default=1.0)
    p.add_argument("--exit-margin-boost", type=float, default=0.0)
    p.add_argument("--kl-lr-target", type=float, default=0.0)
    p.add_argument("--calibrate-wdl", action="store_true")
    p.add_argument("--calibration-traj-files", nargs="+")
    p.add_argument("--seed", type=int, default=20260417)
    train_pipeline(p.parse_args())
