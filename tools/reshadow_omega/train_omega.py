import argparse
import copy
import json
import os
import time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from omega_core import (
    ACT_FEAT_DIM,
    FEAT_DIM,
    MAX_ACTIONS,
    MAX_TOKENS,
    ReshadowOmegaModel,
    load_compatible_state_dict,
)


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


def load_trajectory_splits(paths, dtype):
    import hashlib
    import struct

    groups = [[], []]
    counts = [0, 0]
    source_names = set()
    for path in paths:
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            continue
        source_name = os.path.basename(path)
        if source_name in source_names:
            raise ValueError(f"Duplicate trajectory source name: {source_name}")
        source_names.add(source_name)
        seen = set()
        episodes = []
        with open(path, "rb") as f:
            if f.read(8) != b"OTRAJ002":
                raise ValueError(f"{path}: explicit episode frames required (OTRAJ002)")
            while header := f.read(12):
                if len(header) != 12:
                    raise ValueError(f"{path}: incomplete episode header")
                episode, length = struct.unpack("<qi", header)
                if episode in seen or not 1 <= length <= 100_000:
                    raise ValueError(f"{path}: invalid or duplicate episode {episode}")
                seen.add(episode)
                data = f.read(length * dtype.itemsize)
                if len(data) != length * dtype.itemsize:
                    raise ValueError(f"{path}: incomplete episode {episode}")
                digest = hashlib.blake2s(f"{source_name}:{episode}".encode(), digest_size=4).digest()
                episodes.append((digest, episode, np.frombuffer(data, dtype=dtype)))
        episodes.sort(key=lambda entry: entry[:2])
        val_count = max(1, len(episodes) // 10) if len(episodes) >= 2 else 0
        for index, (_, episode, rows) in enumerate(episodes):
            group = int(index < val_count)
            groups[group].append((source_name, episode, rows))
            counts[group] += 1
    if not all(counts):
        raise ValueError(f"Train and validation both require independent episodes, got {counts}")
    return (*[np.concatenate([rows for _, _, rows in sorted(group, key=lambda x: x[:2])])
              for group in groups], *counts)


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
    with torch.no_grad():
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


def train_pipeline(args):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)

    ast_bank["semanticMode"] = args.semantics
    model = ReshadowOmegaModel(ast_bank).to(device)
    if args.init_ckpt and os.path.exists(args.init_ckpt):
        load_compatible_state_dict(model, args.init_ckpt, ast_bank, device)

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

    train_data, val_data, train_episodes, val_episodes = load_trajectory_splits(
        args.traj_files, build_traj_dtype(num_cards))
    cf_train, cf_val = None, None
    if args.counterfactual_weight > 0:
        if not args.counterfactual_file:
            raise ValueError("A counterfactual file is required when that loss is enabled")
        cf_train, cf_val, _, _ = load_trajectory_splits([args.counterfactual_file], build_traj_dtype(num_cards))
        for shard in (cf_train, cf_val):
            if np.any((shard["phase_flag"] & 15) != 3):
                raise ValueError("Ordinary trajectory rows supplied as counterfactual labels")
    if np.any((train_data["phase_flag"] & 15) == 3) or np.any((val_data["phase_flag"] & 15) == 3):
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

    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    total_steps = max(1, args.epochs * ((len(train_data) + args.batch_size - 1) // args.batch_size))
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=total_steps, eta_min=args.lr * 0.08)

    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and amp_dtype == torch.float16))

    def eval_validation_losses(eval_model: ReshadowOmegaModel, v_data: np.ndarray) -> dict:
        eval_model.eval()
        vp_sum, vw_sum, va_sum, vb_sum, v_cnt = 0.0, 0.0, 0.0, 0.0, 0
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

            for st in range(0, len(v_data), args.batch_size):
                vb = v_data[st:st + args.batch_size]
                if len(vb) == 0:
                    continue
                c_idx = torch.from_numpy(vb["card_idx"].astype(np.int64)).to(device)
                p_msk = torch.from_numpy(vb["pad_mask"] != 0).to(device)
                e_fts = torch.from_numpy(vb["feats"].copy()).to(device)
                own_b = torch.from_numpy(vb["own_bag"].astype(np.float32)).to(device)
                opp_b = torch.from_numpy(vb["opp_bag"].astype(np.float32)).to(device)
                clan = torch.from_numpy(vb["opp_clan"].astype(np.int64)).to(device)
                a_knd = torch.from_numpy(vb["act_kind"].astype(np.int64)).to(device)
                a_src = torch.from_numpy(vb["act_src"].astype(np.int64)).to(device)
                a_dst = torch.from_numpy(vb["act_dst"].astype(np.int64)).to(device)
                a_fts = torch.from_numpy(vb["act_feats"].copy()).to(device)
                l_msk = torch.from_numpy(vb["legal_mask"] != 0).to(device)
                t_pol = torch.from_numpy(vb["target_pol"].copy()).to(device)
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
                vp = -(t_pol * l_pi).sum(dim=-1).mean().item()
                v_one_hot = F.one_hot(t_wdl.clamp(0, 2), num_classes=3).float()
                v_smooth_wdl = 0.97 * v_one_hot + 0.01
                vw = -(v_smooth_wdl * F.log_softmax(wdl_l.float(), dim=-1)).sum(dim=-1).mean().item()
                va = F.smooth_l1_loss(v_aux_p.float(), t_aux).item() if v_aux_p is not None else 0.0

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
                        vb_slot = F.cross_entropy(v_slot_l.float()[v_valid_slot].clamp(min=-20.0), t_slots[v_valid_slot]).item()
                vb_loss = vb_deck + 0.35 * vb_slot

                w_n = len(vb)
                vp_sum += vp * w_n
                vw_sum += vw * w_n
                va_sum += va * w_n
                vb_sum += vb_loss * w_n
                v_cnt += w_n
        d_n = max(1, v_cnt)
        vp_m, vw_m, va_m, vb_m = vp_sum / d_n, vw_sum / d_n, va_sum / d_n, vb_sum / d_n
        return {
            "valPolicyLoss": round(vp_m, 4),
            "valWdlLoss": round(vw_m, 4),
            "valAuxLoss": round(va_m, 4),
            "valBeliefLoss": round(vb_m, 4),
            "valComposite": round(vp_m + 0.85 * vw_m + 0.30 * va_m + 0.80 * vb_m, 4),
        }

    t0 = time.time()
    history = []
    best_val_comp = float("inf")
    best_state = None
    best_epoch_metrics = None

    for epoch in range(1, args.epochs + 1):
        model.train()
        ep_perm = np.random.permutation(len(train_data))
        pol_loss_sum, wdl_loss_sum, bel_loss_sum, aux_loss_sum, rnad_loss_sum, n_batches = 0.0, 0.0, 0.0, 0.0, 0.0, 0
        cf_loss_sum = 0.0
        cf_rng = np.random.default_rng(args.seed + epoch)

        for start in range(0, len(train_data), args.batch_size):
            batch = train_data[ep_perm[start:start + args.batch_size]]
            if len(batch) < 4:
                continue

            c_idx = torch.from_numpy(batch["card_idx"].astype(np.int64)).to(device, non_blocking=True)
            p_msk = torch.from_numpy(batch["pad_mask"] != 0).to(device, non_blocking=True)
            e_fts = torch.from_numpy(batch["feats"].copy()).to(device, non_blocking=True)
            own_b = torch.from_numpy(batch["own_bag"].astype(np.float32)).to(device, non_blocking=True)
            opp_b = torch.from_numpy(batch["opp_bag"].astype(np.float32)).to(device, non_blocking=True)
            clan = torch.from_numpy(batch["opp_clan"].astype(np.int64)).to(device, non_blocking=True)
            a_knd = torch.from_numpy(batch["act_kind"].astype(np.int64)).to(device, non_blocking=True)
            a_src = torch.from_numpy(batch["act_src"].astype(np.int64)).to(device, non_blocking=True)
            a_dst = torch.from_numpy(batch["act_dst"].astype(np.int64)).to(device, non_blocking=True)
            a_fts = torch.from_numpy(batch["act_feats"].copy()).to(device, non_blocking=True)
            l_msk = torch.from_numpy(batch["legal_mask"] != 0).to(device, non_blocking=True)

            target_pol = torch.from_numpy(batch["target_pol"].copy()).to(device, non_blocking=True)
            wdl_target = torch.from_numpy(batch["wdl"].astype(np.int64)).to(device, non_blocking=True)
            true_hid_bag = torch.from_numpy(batch["true_opp_hid_bag"].astype(np.float32)).to(device, non_blocking=True)
            true_slots = torch.from_numpy(batch["true_slot_cards"].astype(np.int64)).to(device, non_blocking=True)
            aux_targets = torch.from_numpy(batch["aux_targets"].copy()).to(device, non_blocking=True)

            # 对己方牌库袋施加轻量单卡伯努利扰动 (默认 12%) 防止死记特定 40 张牌表签名，同时完整保留构筑条件化能力
            if args.deck_dropout > 0.0:
                deck_noise = (torch.rand_like(own_b) >= args.deck_dropout).float()
                own_b_reg = own_b * deck_noise
            else:
                own_b_reg = own_b

            with torch.autocast(device_type=device.type, dtype=amp_dtype, enabled=use_amp):
                pol_logits, wdl_logits, _, deck_post_logits, _, slot_logits_all, aux_preds = model(
                    c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                    training_mode=True, zero_shot_mask=zero_shot_mask, wdl_deck_dropout=args.wdl_deck_dropout
                )

                # 1. Policy KL / Cross-Entropy vs Teacher or Gumbel Improved Policy
                log_pi = F.log_softmax(pol_logits.float(), dim=-1)
                log_pi = torch.where(l_msk, log_pi, torch.zeros_like(log_pi))
                loss_pol = -(target_pol * log_pi).sum(dim=-1).mean()

                # 2. 100% 真实对局胜平负 WDL 交叉熵（彻底移除人工血差/场攻公式掺杂！）
                hard_one_hot = F.one_hot(wdl_target.clamp(0, 2), num_classes=3).float()
                smooth_wdl = 0.97 * hard_one_hot + 0.01
                loss_wdl = -(smooth_wdl * F.log_softmax(wdl_logits.float(), dim=-1)).sum(dim=-1).mean()

                # 3. KataGo 真实轨迹未来量辅助监督头 (加速表征收敛，推理期零开销)
                loss_aux = F.smooth_l1_loss(aux_preds.float(), aux_targets)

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
                        s_logits = slot_logits_all.float()[valid_slot].clamp(min=-20.0)
                        s_targets = true_slots[valid_slot]
                        loss_bel_slot = F.cross_entropy(s_logits, s_targets)

                loss_bel = loss_bel_deck + 0.35 * loss_bel_slot

                # 5. R-NaD 正则化锚点策略变换 (Perolat et al., Science 2022)：
                #    一方面在改进策略目标中按 eta 几何混合锚点策略 pi_reg（等价于单步熵正则奖励修正 -eta * log(pi/pi_reg)），
                #    另一方面保留前向 KL 阻尼，从变分不等式层面抑制非传递克制循环震荡。
                loss_rnad = torch.tensor(0.0, device=device)
                if anchor_model is not None and args.rnad_kl > 0:
                    with torch.no_grad():
                        anc_pol, _, _, _, _, _, _ = anchor_model(
                            c_idx, p_msk, e_fts, own_b_reg, opp_b, clan, a_knd, a_src, a_dst, a_fts, l_msk,
                            training_mode=False, zero_shot_mask=zero_shot_mask
                        )
                        log_anc = F.log_softmax(anc_pol.float(), dim=-1)
                        log_anc = torch.where(l_msk, log_anc, torch.zeros_like(log_anc))
                        eta_mix = min(0.25, float(args.rnad_kl) * 2.0)
                        reg_log_target = (1.0 - eta_mix) * torch.log(target_pol.clamp(min=1e-4)) + eta_mix * log_anc
                        reg_log_target = reg_log_target.masked_fill(~l_msk, -1e9)
                        reg_target_pol = F.softmax(reg_log_target, dim=-1) * l_msk.float()
                    loss_pol = -(reg_target_pol * log_pi).sum(dim=-1).mean()
                    pi = F.softmax(pol_logits.float(), dim=-1) * l_msk.float()
                    loss_rnad = (pi * (log_pi - log_anc)).sum(dim=-1).mean()

                total_loss = loss_pol + 0.85 * loss_wdl + 0.30 * loss_aux + 0.80 * loss_bel + args.rnad_kl * loss_rnad
                if cf_train is not None:
                    subset = cf_train[cf_rng.integers(len(cf_train), size=min(64, len(cf_train)))]
                    cf_loss = transition_loss(subset, training=True)
                    cf_loss_sum += cf_loss.item()
                    total_loss = total_loss + args.counterfactual_weight * cf_loss

            optimizer.zero_grad(set_to_none=True)
            if scaler.is_enabled():
                scaler.scale(total_loss).backward()
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                total_loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                optimizer.step()

            if zero_shot_mask.any():
                with torch.no_grad():
                    model.ast_enc.id_residual.data[zero_shot_mask] = 0.0

            scheduler.step()

            pol_loss_sum += loss_pol.item()
            wdl_loss_sum += loss_wdl.item()
            bel_loss_sum += loss_bel.item()
            aux_loss_sum += loss_aux.item()
            rnad_loss_sum += loss_rnad.item()
            n_batches += 1

        denom = max(1, n_batches)
        val_m = eval_validation_losses(model, val_data)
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
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            best_epoch_metrics = ep_entry

        history.append(ep_entry)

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

    belief_metrics = evaluate_belief_recall(model, val_data, device, non_token_mask, train_data)
    cards = ast_bank["cards"]
    seen = np.zeros(num_cards, dtype=bool)
    for shard in (train_data, cf_train):
        if shard is None:
            continue
        encoded = shard["card_idx"]
        known_indices = np.unique(np.where(encoded <= -2, -2 - encoded, encoded))
        seen[known_indices[known_indices >= 0]] = True
        seen |= shard["own_bag"].any(axis=0) | shard["opp_bag"].any(axis=0) | shard["true_opp_hid_bag"].any(axis=0)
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
        "counterfactualWeight": args.counterfactual_weight,
        "counterfactualTrainRows": 0 if cf_train is None else len(cf_train),
        "labelSources": dict(zip(
            ("unspecified", "teacher", "dagger", "tacticalDrill", "policyPrior", "search", "sampledLethal", "publicTransition"),
            np.bincount(train_data["phase_flag"] >> 4, minlength=8).tolist())),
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


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ast-bank", required=True)
    p.add_argument("--traj-files", nargs="+", required=True)
    p.add_argument("--semantics", choices=["legacy", "ordered", "text", "id"], default="ordered")
    p.add_argument("--counterfactual-file")
    p.add_argument("--counterfactual-weight", type=float, default=0.0)
    p.add_argument("--init-ckpt", default=None)
    p.add_argument("--rnad-anchor", default=None)
    p.add_argument("--rnad-kl", type=float, default=0.05)
    p.add_argument("--zero-shot-indices", nargs="*", type=int, default=None)
    p.add_argument("--out-ckpt", required=True)
    p.add_argument("--out-rnet", required=True)
    p.add_argument("--out-metrics", default=None)
    p.add_argument("--epochs", type=int, default=10)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=1.5e-3)
    p.add_argument("--deck-dropout", type=float, default=0.12)
    p.add_argument("--wdl-deck-dropout", type=float, default=0.35)
    p.add_argument("--seed", type=int, default=20260417)
    train_pipeline(p.parse_args())
