import argparse
import json
import math
import os
import time
from typing import Dict, List, Tuple

import numpy as np
import scipy.stats as stats
import torch
import torch.nn as nn
import torch.nn.functional as F


class DeckSetEncoder(nn.Module):
    """
    Set-Transformer 构筑编码器 (Lee et al., ICML 2019)：
    将任意 40 张合法构筑的多重集 {(card_feat, count/3)} 映射为置换不变的构筑表征（支持最多 40 种单卡无截断）。
    """
    def __init__(self, card_feat_dim: int, d_model: int = 128):
        super().__init__()
        self.in_proj = nn.Linear(card_feat_dim + 2, d_model)
        enc_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=4, dim_feedforward=d_model * 2,
            dropout=0.05, activation="gelu", batch_first=True, norm_first=True
        )
        self.sab = nn.TransformerEncoder(enc_layer, num_layers=2, enable_nested_tensor=False)
        self.pma_seed = nn.Parameter(torch.randn(1, 2, d_model) * 0.02)
        self.pma_attn = nn.MultiheadAttention(d_model, num_heads=4, batch_first=True)
        self.summary_dim = min(17, card_feat_dim)
        self.summary_proj = nn.Linear(self.summary_dim, d_model)
        self.out_proj = nn.Linear(d_model * 2, d_model)
        self.out_norm = nn.LayerNorm(d_model)

    def forward(self, card_feats: torch.Tensor, deck_counts: torch.Tensor) -> torch.Tensor:
        bsz, num_c = deck_counts.shape
        k = min(40, num_c)
        top_cnt, top_idx = torch.topk(deck_counts, k=k, dim=-1)  # [B, K]
        pad_mask = top_cnt <= 1e-5
        pad_mask[:, 0] = False

        picked_feats = card_feats[top_idx]  # [B, K, F]
        cnt_norm = (top_cnt / 3.0).unsqueeze(-1)
        is_full_playset = (top_cnt >= 2.9).float().unsqueeze(-1)
        tok_in = torch.cat([picked_feats, cnt_norm, is_full_playset], dim=-1)

        h = self.sab(self.in_proj(tok_in), src_key_padding_mask=pad_mask)
        seed = self.pma_seed.expand(bsz, -1, -1)
        pooled, _ = self.pma_attn(seed, h, h, key_padding_mask=pad_mask)
        pooled_flat = pooled.reshape(bsz, -1)

        # 注入整副构筑曲线统计矩（全 17 维静态特征：职业、随从/法术/护符比、费用/攻血均值、节奏/爆发均值及AST复杂度）
        weights = deck_counts / deck_counts.sum(dim=-1, keepdim=True).clamp(min=1.0)
        mean_feat = torch.matmul(weights, card_feats[:, :self.summary_dim])
        return self.out_norm(self.out_proj(pooled_flat) + self.summary_proj(mean_feat))


class AntisymmetricMatchupSurrogate(nn.Module):
    """
    严格反对称构筑胜率与二维行为代理网络 (Zhang et al. GECCO 2022)：
      w_hat(A, B) = sigmoid(g(z_A, z_B) - g(z_B, z_A))
    恒满足 w_hat(A, A) == 0.5 且 w_hat(A, B) + w_hat(B, A) == 1.0！
    """
    def __init__(self, card_feat_dim: int, d_model: int = 128):
        super().__init__()
        self.encoder = DeckSetEncoder(card_feat_dim, d_model=d_model)
        self.adv_mlp = nn.Sequential(
            nn.Linear(d_model * 4, d_model),
            nn.SiLU(),
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 1),
        )
        self.beh_head = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Linear(d_model // 2, 2),
            nn.Sigmoid(),
        )

    def encode_decks(self, card_feats: torch.Tensor, deck_counts: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        z = self.encoder(card_feats, deck_counts)
        beh = self.beh_head(z)
        return z, beh

    def score_latent_pairs(self, z_a: torch.Tensor, z_b: torch.Tensor) -> torch.Tensor:
        in_ab = torch.cat([z_a, z_b, z_a * z_b, z_a - z_b], dim=-1)
        in_ba = torch.cat([z_b, z_a, z_b * z_a, z_b - z_a], dim=-1)
        logit = self.adv_mlp(in_ab) - self.adv_mlp(in_ba)
        return torch.sigmoid(logit).squeeze(-1)

    def forward(self, card_feats: torch.Tensor, deck_a: torch.Tensor, deck_b: torch.Tensor):
        z_a, beh_a = self.encode_decks(card_feats, deck_a)
        z_b, _ = self.encode_decks(card_feats, deck_b)
        win_ab = self.score_latent_pairs(z_a, z_b)
        return win_ab, beh_a


def build_static_card_features(ast_bank: dict, device: torch.device) -> torch.Tensor:
    cards = ast_bank["cards"]
    vocab_size = max(ast_bank["tokenVocab"].values()) + 2
    # 232.md 维度5 修复：职业改用 8 维 One-Hot（替代连续标量 clanIdx / 7.0）
    feat_dim = 17 + min(vocab_size, 64)
    mat = np.zeros((len(cards), feat_dim), dtype=np.float32)

    for i, c in enumerate(cards):
        c_idx = max(0, min(7, int(c["clanIdx"])))
        mat[i, c_idx] = 1.0
        mat[i, 8] = 1.0 if c["kindIdx"] == 0 else 0.0
        mat[i, 9] = 1.0 if c["kindIdx"] == 1 else 0.0
        mat[i, 10] = 1.0 if c["kindIdx"] == 2 else 0.0
        mat[i, 11] = c["baseCost"] / 10.0
        mat[i, 12] = c["baseAtk"] / 10.0
        mat[i, 13] = c["baseLife"] / 10.0
        # 255 号文档：移除对静态 paceRole / burstRole 启发式的硬依赖，保留基础数值与 AST 特征，由实战遥测监督 beh_head
        mat[i, 14] = 1.0 if c.get("isToken", False) else 0.0
        mat[i, 15] = 0.0
        mat[i, 16] = min(len(c["tokens"]), 40) / 40.0
        for tk in c["tokens"]:
            bucket = 17 + (tk["typeId"] % (feat_dim - 17))
            mat[i, bucket] += 0.25
    return torch.from_numpy(np.clip(mat, -3.0, 5.0)).to(device)


def project_batch_vectors_to_legal_decks(
    u_pop: np.ndarray,
    copy_limits: np.ndarray,
    min_copies: np.ndarray = None,
    deck_size: int = 40,
) -> np.ndarray:
    pop_size, e_len = u_pop.shape
    order = np.argsort(-u_pop, axis=1)
    local_counts = np.zeros((pop_size, e_len), dtype=np.float32)
    if min_copies is not None:
        base_min = np.clip(min_copies, 0, copy_limits).astype(np.float32)
        local_counts[:] = base_min[None, :]

    for p in range(pop_size):
        rem = deck_size - int(local_counts[p].sum())
        for pos in range(e_len):
            if rem <= 0:
                break
            c_local = order[p, pos]
            avail = int(copy_limits[c_local] - local_counts[p, c_local])
            if avail <= 0:
                continue
            # 242.md 维度7：连续张数映射支持 1-of/2-of 科技单卡与 3-of 核心卡，不再锁死 13x3+1
            score_val = float(u_pop[p, c_local])
            soft_copies = 3.0 / (1.0 + math.exp(-max(-12.0, min(12.0, score_val))))
            desired = min(avail, max(1, int(round(soft_copies))))
            take = min(desired, rem)
            local_counts[p, c_local] += take
            rem -= take
        if rem > 0:
            for pos in range(e_len):
                if rem <= 0:
                    break
                c_local = order[p, pos]
                avail = int(copy_limits[c_local] - local_counts[p, c_local])
                if avail > 0:
                    take = min(avail, rem)
                    local_counts[p, c_local] += take
                    rem -= take
    return local_counts


def uncertainty_calibration(prediction, actual, counts):
    mean = prediction.mean(axis=0)
    ensemble_std = prediction.std(axis=0, ddof=1)
    match_noise = np.sqrt(.25 / np.maximum(1., 2. * counts))
    scale = np.hypot(ensemble_std, match_noise)
    errors = np.abs(actual - mean)
    multiplier = float(np.quantile(errors / scale, .90, method="higher"))
    return multiplier, float(np.mean(errors <= multiplier * scale))


def run_surrogate_cmamae(args):
    t0 = time.time()
    requested = os.environ.get("OMEGA_SURROGATE_DEVICE", "auto")
    if requested not in ("auto", "cpu", "cuda"):
        raise ValueError("OMEGA_SURROGATE_DEVICE must be auto, cpu or cuda")
    device = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if requested == "auto" else requested)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    with open(args.ast_bank, "r", encoding="utf-8") as f:
        ast_bank = json.load(f)
    with open(args.request_json, "r", encoding="utf-8") as f:
        req = json.load(f)

    cards = ast_bank["cards"]
    num_cards = len(cards)
    card_feats = build_static_card_features(ast_bank, device)
    # 236.md 5.4：支持传入已训练 Omega 权重迁移冻结 ast_only_emb（PCA 降维至 32 维拼接进静态特征）
    omega_ckpt = getattr(args, "omega_ckpt", None)
    if omega_ckpt and os.path.isfile(omega_ckpt):
        from omega_core import ReshadowOmegaModel, infer_model_config_from_checkpoint, load_compatible_state_dict, use_checkpoint_semantics
        bank_copy = dict(ast_bank)
        use_checkpoint_semantics(bank_copy, omega_ckpt)
        dm, nh, nl, av = infer_model_config_from_checkpoint(omega_ckpt)
        om = ReshadowOmegaModel(bank_copy, d_model=dm, n_heads=nh, n_layers=nl, arch_version=av).to(device)
        load_compatible_state_dict(om, omega_ckpt, bank_copy, device)
        om.eval()
        with torch.no_grad():
            ast_emb, _ = om.ast_enc.compute_card_tables(training_mode=False)
            ast_c = ast_emb.float() - ast_emb.float().mean(dim=0, keepdim=True)
            k_svd = min(32, ast_c.shape[0], ast_c.shape[1])
            _, _, vh = torch.linalg.svd(ast_c, full_matrices=False)
            ast_proj = torch.matmul(ast_c, vh[:k_svd].T)
            ast_proj = ast_proj / ast_proj.std(dim=0, keepdim=True).clamp_min(1e-4)
            card_feats = torch.cat([card_feats, ast_proj.to(device)], dim=-1)
    feat_dim = card_feats.shape[1]

    records = list(req["matchupRecords"])
    time_out = list(req.get("timeHoldoutRecords", ()))
    measured_records = len(records)
    records.extend(time_out)
    # 仅按无序对分组做训练/留出划分（严禁让 (A,B) 在训练集而镜像 (B,A) 在验证集造成反对称泄漏！）
    pair_groups: Dict[Tuple, List[int]] = {}
    for i, r in enumerate(records):
        ka = tuple(sorted((int(x[0]), int(x[1])) for x in r["deckA"]))
        kb = tuple(sorted((int(x[0]), int(x[1])) for x in r["deckB"]))
        canon = (ka, kb) if ka <= kb else (kb, ka)
        pair_groups.setdefault(canon, []).append(i)

    n_rec = len(records)
    deck_a_np = np.zeros((n_rec, num_cards), dtype=np.float32)
    deck_b_np = np.zeros((n_rec, num_cards), dtype=np.float32)
    scores_np = np.zeros(n_rec, dtype=np.float32)
    pairs_np = np.zeros(n_rec, dtype=np.int32)
    weights_np = np.zeros(n_rec, dtype=np.float32)
    beh_a_np = np.zeros((n_rec, 2), dtype=np.float32)
    beh_w_np = np.ones(n_rec, dtype=np.float32)

    for i, r in enumerate(records):
        for cid_idx, cnt in r["deckA"]:
            deck_a_np[i, cid_idx] = cnt
        for cid_idx, cnt in r["deckB"]:
            deck_b_np[i, cid_idx] = cnt
        scores_np[i] = r["scoreAB"]
        pairs_np[i] = int(r["pairs"])
        weights_np[i] = float(max(1, r["pairs"]))
        beh_a_np[i, 0] = r["paceA"]
        beh_a_np[i, 1] = r["burstA"]
        beh_w_np[i] = float(r.get("behWeightA", 1.0))

    all_keys = [key for key, indices in pair_groups.items() if indices[0] < measured_records]
    deck_keys = sorted({d for pair in all_keys for d in pair})
    # Neither orientation of a held-out matchup may train the model. More importantly,
    # every validation matchup has a deck that never occurs on either training side.
    holdout_count = max(1, len(deck_keys) // 6) if len(deck_keys) >= 6 else 0
    holdout_order = [deck_keys[i] for i in np.random.permutation(len(deck_keys))[:holdout_count]]
    holdout_decks = set(holdout_order)
    calib_decks = set(holdout_order[::2]) if len(holdout_order) >= 2 else set()
    test_decks = holdout_decks - calib_decks
    val_keys = [key for key in all_keys if any(d in test_decks for d in key)
                and all(d not in calib_decks for d in key)]
    calib_keys = [key for key in all_keys if any(d in calib_decks for d in key)
                  and all(d not in test_decks for d in key)]
    train_keys = [key for key in all_keys if all(d not in holdout_decks for d in key)]
    if not train_keys:
        train_keys, val_keys, calib_keys, holdout_decks = all_keys, [], [], set()
    val_idx = np.array([pair_groups[key][0] for key in val_keys], dtype=np.int64)
    calib_idx = np.array([pair_groups[key][0] for key in calib_keys], dtype=np.int64)
    trn_idx = np.array([i for key in train_keys for i in pair_groups[key] if i < measured_records], dtype=np.int64)
    if len(trn_idx) == 0:
        raise ValueError("No measured matchups to train the surrogate")

    ensemble_size = 5
    ensemble: List[AntisymmetricMatchupSurrogate] = []

    deck_a_t = torch.from_numpy(deck_a_np).to(device)
    deck_b_t = torch.from_numpy(deck_b_np).to(device)
    # 经验贝叶斯 Beta(0.5, 0.5) 平滑收缩：每个 pair 为 2 局镜像对局，总对局数 = 2 * pairs_np
    total_games_np = 2.0 * pairs_np
    smoothed_scores_np = ((scores_np * total_games_np + 0.5) / (total_games_np + 1.0)).astype(np.float32)
    scores_t = torch.from_numpy(smoothed_scores_np).to(device)
    weights_t = (torch.from_numpy(weights_np).to(device) / max(1.0, float(weights_np[trn_idx].mean())))
    beh_a_t = torch.from_numpy(beh_a_np).to(device)
    beh_w_t = torch.from_numpy(beh_w_np).to(device)

    # 232.md 维度5 修复：按无序对局对 (min(A,B), max(A,B)) 分组做 Bootstrap，避免双向行被独立抽样导致集成不确定度 std_w 系统性低估
    pair_groups: dict = {}
    for idx in trn_idx:
        ka = deck_a_np[idx].tobytes()
        kb = deck_b_np[idx].tobytes()
        pkey = (ka, kb) if ka <= kb else (kb, ka)
        pair_groups.setdefault(pkey, []).append(int(idx))
    unique_pair_lists = list(pair_groups.values())

    for m_idx in range(ensemble_size):
        torch.manual_seed(args.seed + m_idx * 101)
        net = AntisymmetricMatchupSurrogate(feat_dim, d_model=128).to(device)
        opt = torch.optim.AdamW(net.parameters(), lr=2.2e-3, weight_decay=3e-4)
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, args.epochs), eta_min=2e-4)

        picked_pairs = np.random.choice(len(unique_pair_lists), size=len(unique_pair_lists), replace=True)
        boot_choices = np.array([r for p_i in picked_pairs for r in unique_pair_lists[p_i]], dtype=np.int64)
        for _ in range(args.epochs):
            net.train()
            shuf = np.random.permutation(boot_choices)
            for st in range(0, len(shuf), 64):
                b_ids = shuf[st:st + 64]
                da, db = deck_a_t[b_ids], deck_b_t[b_ids]
                sc, wt, ba, bw = scores_t[b_ids], weights_t[b_ids], beh_a_t[b_ids], beh_w_t[b_ids]

                pred_w, pred_beh = net(card_feats, da, db)
                eps_p = pred_w.clamp(1e-5, 1.0 - 1e-5)
                bce = -(sc * torch.log(eps_p) + (1.0 - sc) * torch.log(1.0 - eps_p))
                loss_w = (bce * wt).mean()
                loss_b = ((pred_beh - ba).square().mean(dim=-1) * bw).sum() / bw.sum().clamp_min(1e-4)
                loss = loss_w + 0.20 * loss_b

                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 2.0)
                opt.step()
            sched.step()

        net.eval()
        ensemble.append(net)

    @torch.no_grad()
    def predict(indices):
        a, b = deck_a_t[indices], deck_b_t[indices]
        return torch.stack([model(card_feats, a, b)[0] for model in ensemble]).cpu().numpy()

    uncertainty_scale = None
    calibration_coverage = None
    if len(calib_idx) >= 4:
        uncertainty_scale, calibration_coverage = uncertainty_calibration(
            predict(calib_idx), scores_np[calib_idx], pairs_np[calib_idx])

    def validate(indices):
        if not len(indices):
            return None
        samples = predict(indices)
        mean = samples.mean(axis=0)
        expected = scores_np[indices]
        p = np.clip(mean, 1e-5, 1 - 1e-5)
        matches = pairs_np[indices]
        spread = np.hypot(samples.std(axis=0, ddof=1), np.sqrt(.25 / np.maximum(1., 2. * matches)))
        return {
            "records": len(indices),
            "brier": float(np.mean((mean - expected) ** 2)),
            "nll": float(np.mean(-expected * np.log(p) - (1 - expected) * np.log1p(-p))),
            "intervalCoverage": None if uncertainty_scale is None else
                float(np.mean(np.abs(mean - expected) <= uncertainty_scale * spread)),
        }

    independent_validation = validate(val_idx)
    time_validation = validate(np.arange(measured_records, n_rec))
    kendall_tau, spearman_rho, antisym_err = 0.0, 0.0, 0.0
    val_measured = False
    if len(val_idx) >= 4:
        val_measured = True
        with torch.no_grad():
            va, vb = deck_a_t[val_idx], deck_b_t[val_idx]
            preds_ab = torch.stack([m(card_feats, va, vb)[0] for m in ensemble], dim=0).mean(dim=0)
            preds_ba = torch.stack([m(card_feats, vb, va)[0] for m in ensemble], dim=0).mean(dim=0)
            antisym_err = float((preds_ab + preds_ba - 1.0).abs().max().item())
            p_np = preds_ab.cpu().numpy()
            t_np = scores_np[val_idx]
            if np.std(t_np) > 1e-5 and np.std(p_np) > 1e-5:
                kt = float(stats.kendalltau(p_np, t_np).statistic)
                sr = float(stats.spearmanr(p_np, t_np).statistic)
                kendall_tau = kt if math.isfinite(kt) else 0.0
                spearman_rho = sr if math.isfinite(sr) else 0.0

    elites = req["metaElites"]
    m_elites = len(elites)
    elite_decks_np = np.zeros((m_elites, num_cards), dtype=np.float32)
    pi_weights = np.zeros(m_elites, dtype=np.float32)
    for j, el in enumerate(elites):
        pi_weights[j] = el["metaShare"]
        for cid_idx, cnt in el["deck"]:
            elite_decks_np[j, cid_idx] = cnt
    pi_weights = pi_weights / max(1e-8, pi_weights.sum())
    elite_decks_t = torch.from_numpy(elite_decks_np).to(device)
    pi_t = torch.from_numpy(pi_weights).to(device)

    with torch.no_grad():
        elite_latents = [m.encode_decks(card_feats, elite_decks_t)[0] for m in ensemble]

    # CMA-MAE 连续潜空间 4x4 质量多样性演化
    proposed_by_clan = {}
    total_virtual_evals = 0

    for clan_cfg in req["clanConfigs"]:
        clan_name = clan_cfg["clan"]
        elig_idx = np.array(clan_cfg["eligibleCardIndices"], dtype=np.int64)
        copy_lim = np.array(clan_cfg["copyLimits"], dtype=np.float32)
        min_cop = (
            np.array(clan_cfg["minCopies"], dtype=np.float32)
            if clan_cfg.get("minCopies") is not None
            else np.zeros(len(elig_idx), dtype=np.float32)
        )
        deck_sz = int(clan_cfg.get("deckSize") or 40)
        e_dim = len(elig_idx)

        grid_t = np.full((4, 4), 0.35, dtype=np.float32)
        grid_best_score = np.full((4, 4), -1.0, dtype=np.float32)
        grid_best_deck: Dict[Tuple[int, int], Tuple[float, float, float, List[List[int]]]] = {}
        alpha_mae = 0.25

        mean_u = np.zeros(e_dim, dtype=np.float32)
        if clan_cfg.get("seedLocalCounts"):
            seed_arr = np.array(clan_cfg["seedLocalCounts"], dtype=np.float32)
            mean_u = (seed_arr / 3.0) * 1.2
        niche_means = []
        if clan_cfg.get("nicheSeedLocalCounts"):
            for ns in clan_cfg["nicheSeedLocalCounts"]:
                if ns and len(ns) == e_dim:
                    niche_means.append((np.array(ns, dtype=np.float32) / 3.0) * 1.2)
        # Separable CMA-MAE (Fontaine & Nikolaidis, GECCO 2023; Ros & Hansen, PPSN 2008)：
        # 完整维护各向同性步长演化路径 p_sigma (CSA) 与各向异性演化路径 p_c + Rank-1 / Rank-mu 对角协方差更新，
        # 并将多中心生态位锚点探索样本与主 CMA 分布采样解耦，杜绝跨生态位中心差污染协方差估计。
        cov_diag = np.ones(e_dim, dtype=np.float32)
        p_sigma = np.zeros(e_dim, dtype=np.float32)
        p_c = np.zeros(e_dim, dtype=np.float32)
        sigma = 0.85

        pop_size = args.cma_pop
        iters = args.cma_iters
        anchor_quota = max(4, pop_size // 4) if niche_means else 0
        cma_pop_n = max(8, pop_size - anchor_quota)
        mu = max(4, cma_pop_n // 2)

        raw_w = np.log(mu + 0.5) - np.log(np.arange(1, mu + 1, dtype=np.float64))
        w_cma = (raw_w / raw_w.sum()).astype(np.float32)
        mu_eff = float(1.0 / np.sum(w_cma.astype(np.float64) ** 2))
        d_flt = float(max(2, e_dim))
        c_sigma = (mu_eff + 2.0) / (d_flt + mu_eff + 3.0)
        d_sigma = 1.0 + 2.0 * max(0.0, math.sqrt((mu_eff - 1.0) / (d_flt + 1.0)) - 1.0) + c_sigma
        chi_d = math.sqrt(d_flt) * (1.0 - 1.0 / (4.0 * d_flt) + 1.0 / (21.0 * d_flt * d_flt))
        c_c = 4.0 / (d_flt + 4.0)
        sep_factor = (d_flt + 2.0) / 3.0
        c_1 = min(0.5, sep_factor * 2.0 / ((d_flt + 1.3) ** 2 + mu_eff))
        c_mu = min(1.0 - c_1, sep_factor * 2.0 * (mu_eff - 2.0 + 1.0 / mu_eff) / ((d_flt + 2.0) ** 2 + mu_eff))

        for gen_step in range(1, iters + 1):
            sqrt_c = np.sqrt(cov_diag)
            z_cma = np.random.randn(cma_pop_n, e_dim).astype(np.float32)
            u_cma = mean_u[None, :] + sigma * (z_cma * sqrt_c[None, :])

            if anchor_quota > 0:
                u_anc = np.zeros((anchor_quota, e_dim), dtype=np.float32)
                for k_idx in range(anchor_quota):
                    nm = niche_means[k_idx % len(niche_means)]
                    u_anc[k_idx] = nm + np.random.randn(e_dim).astype(np.float32) * 0.90
                u_pop = np.concatenate([u_cma, u_anc], axis=0)
            else:
                u_pop = u_cma

            eval_n = u_pop.shape[0]
            local_cnts = project_batch_vectors_to_legal_decks(
                u_pop, copy_lim, min_copies=min_cop, deck_size=deck_sz
            )
            full_decks_np = np.zeros((eval_n, num_cards), dtype=np.float32)
            full_decks_np[:, elig_idx] = local_cnts
            total_virtual_evals += eval_n

            with torch.no_grad():
                cand_t = torch.from_numpy(full_decks_np).to(device)
                ens_meta_scores = []
                ens_behs = []
                for m_idx, net in enumerate(ensemble):
                    z_c, beh_c = net.encode_decks(card_feats, cand_t)
                    z_e = elite_latents[m_idx]
                    z_c_exp = z_c.unsqueeze(1).expand(-1, m_elites, -1).reshape(-1, z_c.shape[-1])
                    z_e_exp = z_e.unsqueeze(0).expand(eval_n, -1, -1).reshape(-1, z_e.shape[-1])
                    w_pm = net.score_latent_pairs(z_c_exp, z_e_exp).view(eval_n, m_elites)
                    meta_w = torch.matmul(w_pm, pi_t)
                    ens_meta_scores.append(meta_w)
                    ens_behs.append(beh_c)

                stacked_w = torch.stack(ens_meta_scores, dim=0)
                mu_w = stacked_w.mean(dim=0).cpu().numpy()
                std_w = stacked_w.std(dim=0).cpu().numpy()
                beh_mean = torch.stack(ens_behs, dim=0).mean(dim=0).cpu().numpy()

            calibrated_std = np.minimum(1., std_w * uncertainty_scale) if uncertainty_scale is not None else std_w
            ucb_w = mu_w + args.ucb_beta * calibrated_std
            pre_grid_t = grid_t.copy()
            raw_diffs = np.zeros(eval_n, dtype=np.float32)
            improvements = np.zeros(eval_n, dtype=np.float32)

            # 严格对齐 Fontaine & Nikolaidis (GECCO 2023, Algorithm 1)：同批次候选统一相对批前阈值 pre_grid_t 计算改进量以消除下标顺序偏置，
            # 未突破阈值的个体保留有符号差值 f_val - t_e 排序，杜绝 imp==0 时退化回单峰全局 UCB 排序！
            for p in range(eval_n):
                bx = min(3, max(0, int(beh_mean[p, 0] * 4.0)))
                by = min(3, max(0, int(beh_mean[p, 1] * 4.0)))
                f_val = float(ucb_w[p])
                diff = f_val - float(pre_grid_t[bx, by])
                raw_diffs[p] = diff
                improvements[p] = max(0.0, diff)
                if f_val > grid_t[bx, by]:
                    grid_t[bx, by] = (1.0 - alpha_mae) * grid_t[bx, by] + alpha_mae * f_val
                # 235.md 维度5 修复：探索目标使用 UCB，但 Archive 格内精英替换判据采用均值 mu_w，防止高方差不确定卡组挤掉真正强构筑
                mu_val = float(mu_w[p])
                if mu_val > grid_best_score[bx, by]:
                    grid_best_score[bx, by] = mu_val
                    nz = np.where(local_cnts[p] > 0)[0]
                    deck_pairs = [[int(elig_idx[k]), int(local_cnts[p, k])] for k in nz]
                    grid_best_deck[(bx, by)] = (f_val, mu_val, float(std_w[p]), deck_pairs)

            cma_imp = improvements[:cma_pop_n]
            cma_diff = raw_diffs[:cma_pop_n]
            cma_rank_score = np.where(cma_imp > 0.0, 10.0 + cma_imp, cma_diff)
            rank_idx = np.argsort(-cma_rank_score)[:mu]

            old_mean = mean_u.copy()
            mean_u = (u_cma[rank_idx] * w_cma[:, None]).sum(axis=0)
            z_mean = (z_cma[rank_idx] * w_cma[:, None]).sum(axis=0)
            y_w = (mean_u - old_mean) / max(1e-5, sigma)

            p_sigma = (1.0 - c_sigma) * p_sigma + math.sqrt(c_sigma * (2.0 - c_sigma) * mu_eff) * z_mean
            norm_ps = float(np.linalg.norm(p_sigma))
            h_sigma = 1.0 if (norm_ps / math.sqrt(max(1e-8, 1.0 - (1.0 - c_sigma) ** (2 * gen_step)))) < (1.4 + 2.0 / (d_flt + 1.0)) * chi_d else 0.0
            p_c = (1.0 - c_c) * p_c + h_sigma * math.sqrt(c_c * (2.0 - c_c) * mu_eff) * y_w

            rank_one = p_c ** 2
            step_sq = ((u_cma[rank_idx] - old_mean[None, :]) / max(1e-5, sigma)) ** 2
            rank_mu = (step_sq * w_cma[:, None]).sum(axis=0)
            delta_h = (1.0 - h_sigma) * c_c * (2.0 - c_c)
            cov_diag = np.clip((1.0 - c_1 - c_mu + c_1 * delta_h) * cov_diag + c_1 * rank_one + c_mu * rank_mu, 0.12, 3.8)
            sigma = float(np.clip(sigma * math.exp((c_sigma / d_sigma) * (norm_ps / chi_d - 1.0)), 0.25, 1.80))

        all_cells = sorted(grid_best_deck.items(), key=lambda kv: -kv[1][0])
        selected = []
        selected_vecs = []

        def try_add_cell(bx: int, by: int, entry, source, min_l1: float = 6.0) -> bool:
            ucb_v, mu_v, std_v, dpairs = entry
            vec = np.zeros(num_cards, dtype=np.float32)
            for c_i, c_n in dpairs:
                vec[c_i] = c_n
            if any(np.abs(vec - sv).sum() < min_l1 for sv in selected_vecs):
                return False
            selected_vecs.append(vec)
            cards_meta = ast_bank.get("cards", []) if "ast_bank" in locals() and isinstance(ast_bank, dict) else []
            card_counts = {}
            for c_i, c_n in dpairs:
                cid = int(cards_meta[c_i].get("cardId", c_i)) if 0 <= c_i < len(cards_meta) else int(c_i)
                card_counts[str(cid)] = card_counts.get(str(cid), 0) + int(c_n)
            selected.append({
                "name": f"cmamae_{clan_name}_{bx}_{by}_{len(selected)}",
                "clan": clan_name,
                "cardCounts": card_counts,
                "cell": [int(bx), int(by)],
                "ucbScore": round(ucb_v, 4),
                "predWinRate": round(mu_v, 4),
                "predStd": round(std_v, 4),
                "calibratedStd": None if uncertainty_scale is None else round(min(1., std_v * uncertainty_scale), 4),
                "source": source,
                "deck": dpairs,
            })
            return True

        used_coords = set()
        if args.challengers_per_clan >= 3:
            exploit = sorted(all_cells, key=lambda entry: -entry[1][1])
            random_order = np.random.default_rng(args.seed + int(elig_idx[0])).permutation(len(all_cells))
            for source, ordered_cells in (("predicted-mean", exploit), ("random-cell", [all_cells[i] for i in random_order])):
                for cell, entry in ordered_cells:
                    if cell not in used_coords and try_add_cell(*cell, entry, source):
                        used_coords.add(cell)
                        break

        # 255 号文档：移除写死的 4 个固定象限锚点 niche_targets，改为 Novelty-UCB（最远行为网格 + 最高 UCB）自然探索空白行为区
        reference_coords = [(float(bx) + 0.5, float(by) + 0.5) for (bx, by) in used_coords]
        for eb in clan_cfg.get("eliteBehaviors") or ():
            if isinstance(eb, (list, tuple)) and len(eb) >= 2:
                reference_coords.append((float(eb[0]) * 4.0, float(eb[1]) * 4.0))

        while len(selected) < args.challengers_per_clan:
            best_novel = None
            best_obj = -1e9
            for (bx, by), entry in all_cells:
                if (bx, by) in used_coords:
                    continue
                cx, cy = float(bx) + 0.5, float(by) + 0.5
                novelty = min((math.hypot(cx - rx, cy - ry) for (rx, ry) in reference_coords), default=4.0)
                obj = float(entry[0]) + 0.08 * novelty
                if obj > best_obj:
                    best_obj = obj
                    best_novel = ((bx, by), entry)
            if best_novel is None:
                break
            (bx, by), entry = best_novel
            used_coords.add((bx, by))
            if try_add_cell(bx, by, entry, "novelty-ucb"):
                reference_coords.append((float(bx) + 0.5, float(by) + 0.5))

        for (bx, by), entry in all_cells:
            if len(selected) >= args.challengers_per_clan:
                break
            if (bx, by) in used_coords:
                continue
            if try_add_cell(bx, by, entry, "upper-confidence"):
                used_coords.add((bx, by))
        proposed_by_clan[clan_name] = selected

    out_payload = {
        "device": str(device),
        "gpuName": torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu",
        "recordsUsed": int(len(trn_idx)),
        "modelFingerprint": req.get("modelFingerprint"),
        "generation": req.get("generation"),
        "uncertaintyCalibration": {"pairs": int(len(calib_idx)), "scale": uncertainty_scale, "coverage": calibration_coverage},
        "independentValidation": independent_validation,
        "timeValidation": time_validation,
        "valPairsCount": int(len(val_idx)),
        "valMeasured": bool(val_measured),
        "heldOutDecks": len(holdout_decks),
        "validationSplit": "unseen-deck",
        "virtualDecksEvaluated": total_virtual_evals,
        "kendallTau": round(kendall_tau, 4),
        "spearmanRho": round(spearman_rho, 4),
        "antisymmetryMaxError": round(antisym_err, 8),
        "elapsedSec": round(time.time() - t0, 2),
        "proposedByClan": proposed_by_clan,
    }
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(out_payload, f, ensure_ascii=False, allow_nan=False, indent=2)
    print("SURROGATE_CMAMAE_DONE " + json.dumps({
        "virtualEvals": total_virtual_evals,
        "valPairs": out_payload["valPairsCount"],
        "kendallTau": out_payload["kendallTau"],
        "spearmanRho": out_payload["spearmanRho"],
        "antisymErr": out_payload["antisymmetryMaxError"],
        "elapsedSec": out_payload["elapsedSec"],
    }, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ast-bank", required=True)
    ap.add_argument("--request-json", required=True)
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--epochs", type=int, default=36)
    ap.add_argument("--cma-pop", type=int, default=224)
    ap.add_argument("--cma-iters", type=int, default=28)
    ap.add_argument("--ucb-beta", type=float, default=0.85)
    ap.add_argument("--challengers-per-clan", type=int, default=4)
    ap.add_argument("--omega-ckpt", default=None, help="Optional trained ReshadowOmegaModel .pt to transfer frozen ast_only_emb")
    ap.add_argument("--seed", type=int, default=20260501)
    run_surrogate_cmamae(ap.parse_args())
