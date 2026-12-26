"""V7-HER: 100% Generic Episode-Level Hindsight Goal Extractor (Zero Card-Name / Deck Hardcoding).

Extracts multi-turn engine-observable state-delta goals g = (goal_scalars[8], goal_card_idx)
directly from contiguous .otraj episode rows (both wins AND losses).
"""
import numpy as np


def extract_hindsight_goals(rows, seed: int = 0, max_step_horizon: int = 12, max_turn_horizon: int = 3):
    """
    Vectorized extraction of future hindsight goals for every main-phase decision row.

    Returns:
        goal_scalars:  float32 [N, 8]
            0: delta_foe_hp        (foe_hp[t] - foe_hp[t']) / 20.0  (positive = damage dealt to foe!)
            1: delta_own_hp        (own_hp[t'] - own_hp[t]) / 20.0  (positive = healed/survived!)
            2: delta_foe_board_cnt (foe_cnt[t] - foe_cnt[t']) / 5.0 (positive = enemy followers cleared!)
            3: delta_foe_board_atk (foe_atk[t] - foe_atk[t']) / 15.0(positive = enemy attack removed!)
            4: delta_own_board_atk (own_atk[t'] - own_atk[t]) / 15.0(positive = own board built!)
            5: delta_hand_cnt      (hand[t'] - hand[t]) / 9.0       (positive = hand gained!)
            6: delta_cheap_hand    (cheap[t'] - cheap[t]) / 5.0     (positive = <=1PP cards banked!)
            7: delta_turn          (turn[t'] - turn[t]) / 3.0       (horizon in turns, [0, 1])
        goal_card_idx: int64   [N]  (-1 if none, else AST card index newly appeared/crafted in hand or board)
        goal_valid:    bool    [N]
    """
    n = len(rows)
    goal_scalars = np.zeros((n, 8), dtype=np.float32)
    goal_card_idx = np.full((n,), -1, dtype=np.int64)
    goal_valid = np.zeros((n,), dtype=np.bool_)
    if n < 2:
        return goal_scalars, goal_card_idx, goal_valid

    feats = rows["feats"]            # [N, 64, 56]
    pad_mask = rows["pad_mask"] != 0 # [N, 64]
    card_idx = rows["card_idx"]      # [N, 64]
    phases = rows["phase_flag"]      # [N]
    wdl = rows["wdl"]                # [N]
    opp_clan = rows["opp_clan"]      # [N]

    is_main = (phases & 3) == 0
    is_cont = (phases & 128) != 0
    valid_main = is_main & (~is_cont)

    # Global features from Token 0 (exact OmegaEncoder layout)
    turn = np.rint(feats[:, 0, 1] * 10.0).astype(np.int32)
    own_hp = feats[:, 0, 3] * 20.0
    foe_hp = feats[:, 0, 4] * 20.0

    # Entity zone features (tokens 1..63)
    valid_ent = ~pad_mask[:, 1:]
    zone = np.rint(feats[:, 1:, 0]).astype(np.int32)
    eff_cost = feats[:, 1:, 2] * 10.0
    atk = np.maximum(0.0, feats[:, 1:, 4] * 10.0)

    is_own_hand = valid_ent & (zone == 4)
    is_own_board = valid_ent & (zone == 6)
    is_foe_board = valid_ent & (zone == 7)

    foe_board_cnt = is_foe_board.sum(axis=1).astype(np.float32)
    foe_board_atk = (atk * is_foe_board).sum(axis=1).astype(np.float32)
    own_board_atk = (atk * is_own_board).sum(axis=1).astype(np.float32)
    own_hand_cnt = is_own_hand.sum(axis=1).astype(np.float32)
    own_cheap_cnt = (is_own_hand & (eff_cost <= 1.05)).sum(axis=1).astype(np.float32)

    # Detect episode boundaries cleanly in O(N)
    # Within a single player's trajectory in an episode: turn is non-decreasing, opp_clan & wdl stay constant
    # (and own_bag sum is monotonically non-increasing as cards are drawn, or resets on new episode).
    own_deck_cnt = rows["own_bag"].sum(axis=1).astype(np.int32)
    new_ep = np.zeros(n, dtype=np.bool_)
    new_ep[0] = True
    new_ep[1:] = (
        (turn[1:] < turn[:-1])
        | (turn[1:] - turn[:-1] > 4)
        | (opp_clan[1:] != opp_clan[:-1])
        | (wdl[1:] != wdl[:-1])
        | (own_deck_cnt[1:] > own_deck_cnt[:-1] + 5)
    )
    ep_id = np.cumsum(new_ep)

    # Sample future target j for each main-phase row i within the same episode (1..max_step_horizon ahead)
    rng = np.random.default_rng(seed + 7007)
    offsets = rng.integers(1, max_step_horizon + 1, size=n)
    # Bias 50% of pairs to longer cross-turn horizons (4..max_step_horizon) to teach multi-turn planning
    long_mask = rng.random(n) < 0.50
    if max_step_horizon >= 4:
        offsets[long_mask] = rng.integers(4, max_step_horizon + 1, size=int(long_mask.sum()))

    j = np.minimum(n - 1, np.arange(n) + offsets)
    # If j crossed into next episode, fall back to smaller step within same episode
    same_ep = (ep_id[j] == ep_id) & (j > np.arange(n))
    for fallback_k in (3, 2, 1):
        need_fb = (~same_ep) & valid_main
        if not need_fb.any():
            break
        cand_j = np.minimum(n - 1, np.arange(n) + fallback_k)
        ok_fb = need_fb & (ep_id[cand_j] == ep_id) & (cand_j > np.arange(n))
        j[ok_fb] = cand_j[ok_fb]
        same_ep |= ok_fb

    d_turn = turn[j] - turn
    ok = valid_main & valid_main[j] & same_ep & (d_turn >= 0) & (d_turn <= max_turn_horizon)

    idx = np.flatnonzero(ok)
    if len(idx) == 0:
        return goal_scalars, goal_card_idx, goal_valid

    ji = j[idx]
    goal_scalars[idx, 0] = np.clip((foe_hp[idx] - foe_hp[ji]) / 20.0, -1.5, 1.5)
    goal_scalars[idx, 1] = np.clip((own_hp[ji] - own_hp[idx]) / 20.0, -1.5, 1.5)
    goal_scalars[idx, 2] = np.clip((foe_board_cnt[idx] - foe_board_cnt[ji]) / 5.0, -1.5, 1.5)
    goal_scalars[idx, 3] = np.clip((foe_board_atk[idx] - foe_board_atk[ji]) / 15.0, -1.5, 1.5)
    goal_scalars[idx, 4] = np.clip((own_board_atk[ji] - own_board_atk[idx]) / 15.0, -1.5, 1.5)
    goal_scalars[idx, 5] = np.clip((own_hand_cnt[ji] - own_hand_cnt[idx]) / 9.0, -1.5, 1.5)
    goal_scalars[idx, 6] = np.clip((own_cheap_cnt[ji] - own_cheap_cnt[idx]) / 5.0, -1.5, 1.5)
    goal_scalars[idx, 7] = np.clip(d_turn[idx].astype(np.float32) / float(max(1, max_turn_horizon)), 0.0, 1.0)
    goal_valid[idx] = True

    # Detect newly appeared card in own hand or own board at step j vs step i (pure generic card_idx diff)
    own_hb_i = is_own_hand[idx] | is_own_board[idx]
    own_hb_j = is_own_hand[ji] | is_own_board[ji]
    c_i = np.where(own_hb_i, card_idx[idx, 1:], -1)
    c_j = np.where(own_hb_j, card_idx[ji, 1:], -1)

    # Vectorized check: for each row, find first card in c_j (>=0) not present in c_i
    # Shape: [M, 63, 1] vs [M, 1, 63] would be big for M=150k, so chunk in slices of 4096!
    chunk = 4096
    for s0 in range(0, len(idx), chunk):
        s1 = min(len(idx), s0 + chunk)
        ci_c = c_i[s0:s1]  # [C, 63]
        cj_c = c_j[s0:s1]  # [C, 63]
        # Novel card: cj >= 0 and not equal to any entry in ci
        present = (cj_c[:, :, None] == ci_c[:, None, :]).any(axis=2)  # [C, 63]
        novel = (cj_c >= 0) & (~present)
        has_novel = novel.any(axis=1)
        if has_novel.any():
            first_pos = novel[has_novel].argmax(axis=1)
            novel_cids = cj_c[has_novel, first_pos]
            goal_card_idx[idx[s0:s1][has_novel]] = novel_cids

    return goal_scalars, goal_card_idx, goal_valid
