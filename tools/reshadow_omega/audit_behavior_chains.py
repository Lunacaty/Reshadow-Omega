#!/usr/bin/env python3
"""Post-hoc behavioral-chain audit for Reshadow .otraj files (v2: strict per-side isolation).
Card names are resolved strictly post-hoc for reporting (0% used in training/collection).
Splits every episode cleanly by (episode, side) using feats[0, 2] (isFirstPlayer bit),
asserts single-side WDL/head_idx consistency, and tracks mid-turn 0-cost creation & EndTurn retention.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import train_omega as to


def load_card_names(ast_bank_path: str):
    with open(ast_bank_path, "r", encoding="utf-8") as f:
        cards = json.load(f)["cards"]
    id_to_name = {i: c.get("name", f"#{i}") for i, c in enumerate(cards)}
    name_to_ids = defaultdict(set)
    for i, n in id_to_name.items():
        name_to_ids[n].add(i)
    return id_to_name, name_to_ids, len(cards)


def identify_deck_from_side_frames(side_frames, name_to_ids) -> str:
    # Combine own_bag + hand card_ids across the side's frames so deck ID is never missed even if a card is already in hand
    seen_ids = set()
    bag_max = side_frames["own_bag"].max(axis=0)
    for cid in np.where(bag_max > 0)[0]:
        seen_ids.add(int(cid))
    for fr in side_frames:
        f = fr["feats"]
        p = fr["pad_mask"]
        c = fr["card_idx"]
        hm = (p == 0) & (np.abs(f[:, 0] - 4.0) < 0.1) & (c >= 0)
        for pos in np.where(hm)[0]:
            seen_ids.add(int(c[pos]))

    def has(name):
        return bool(seen_ids & name_to_ids.get(name, set()))

    if has("屠戮破魔虫"):
        return "虫妖"
    if has("未来核心") or has("过往核心"):
        return "造物鱼"
    if has("超越次元") or has("五行之巅·久苑"):
        return "混土增幅法"
    return "其他"


def split_episode_by_side(ep_frames):
    """Split an episode's frames strictly by acting player side (feats[0, 2] isFirstPlayer bit)."""
    sides = defaultdict(list)
    for idx in range(len(ep_frames)):
        side_bit = int(round(float(ep_frames[idx]["feats"][0, 2])))
        sides[side_bit].append(idx)
    out = []
    for side_bit in sorted(sides.keys()):
        sub = ep_frames[sides[side_bit]]
        # Hard consistency checks: a single side in one episode must have a single outcome & single member head
        wdls = set(int(x) for x in sub["wdl"])
        assert len(wdls) == 1, f"Side {side_bit} mixed WDL values: {wdls}"
        heads = set(int(x) for x in sub["head_idx"])
        assert len(heads) == 1, f"Side {side_bit} mixed head_idx values: {heads}"
        out.append((side_bit, sub))
    return out


def analyze_roach_side(side_frames, roach_ids, id_to_name=None, trace=False):
    """Analyze one player's single-side trajectory for Roach 0-cost retention->burst chain (count proxy)."""
    won = (int(side_frames[0]["wdl"]) == 2)
    gained_zero = False
    had_legal_zero_turn = set()
    turn_zero_start = {}
    turn_zero_end = {}
    turn_played_zero = defaultdict(int)
    turn_played_roach = defaultdict(int)
    turn_opp_hp_start = {}
    turn_opp_hp_min = {}
    early_roach_dump = False
    trace_lines = []

    main_frames = [fr for fr in side_frames if (int(fr["phase_flag"]) & 3) == 0]
    for fr in main_frames:
        feats = fr["feats"]
        cidx = fr["card_idx"]
        pad = fr["pad_mask"]
        turn = int(round(float(feats[0, 1]) * 10.0))
        opp_hp = round(float(feats[1, 3]) * 20.0, 2)
        if turn not in turn_opp_hp_start:
            turn_opp_hp_start[turn] = opp_hp
        turn_opp_hp_min[turn] = min(turn_opp_hp_min.get(turn, opp_hp), opp_hp)

        hand_mask = (pad == 0) & (np.abs(feats[:, 0] - 4.0) < 0.1) & (cidx >= 0)
        hand_pos = np.where(hand_mask)[0]
        zero_slots = {int(pos) for pos in hand_pos if float(feats[pos, 2]) * 10.0 <= 0.05}
        if zero_slots:
            gained_zero = True
        if turn not in turn_zero_start:
            turn_zero_start[turn] = len(zero_slots)

        chosen = int(fr["chosen_action"])
        a_knd = fr["act_kind"]
        a_src = fr["act_src"]
        l_msk = fr["legal_mask"] != 0
        legal_zero_now = False
        if zero_slots:
            for ai in np.where(l_msk)[0]:
                if int(a_knd[ai]) == 0 and int(a_src[ai]) in zero_slots:
                    legal_zero_now = True
                    had_legal_zero_turn.add(turn)
                    break

        played_zero_this_step = False
        act_desc = "none"
        if 0 <= chosen < len(a_knd) and l_msk[chosen]:
            ck = int(a_knd[chosen])
            cs = int(a_src[chosen])
            if ck == 0 and 0 <= cs < len(cidx):
                cid = int(cidx[cs])
                cname = id_to_name.get(cid, f"#{cid}") if id_to_name else f"#{cid}"
                act_desc = f"Play({cname}, cost={float(feats[cs,2])*10:.0f})"
                if cs in zero_slots:
                    turn_played_zero[turn] += 1
                    played_zero_this_step = True
                if cid in roach_ids:
                    turn_played_roach[turn] += 1
                    if turn <= 5 and opp_hp > 6.0:
                        early_roach_dump = True
            else:
                act_desc = f"Kind{ck}"
        # Track remaining 0-cost cards AFTER this frame's chosen action (captures mid-turn creation + EndTurn retention!)
        rem_zero_after = max(0, len(zero_slots) - (1 if played_zero_this_step else 0))
        turn_zero_end[turn] = rem_zero_after

        if trace:
            z_names = [id_to_name.get(int(cidx[p]), f"#{int(cidx[p])}") for p in sorted(zero_slots)] if id_to_name else []
            trace_lines.append(
                f"  T{turn} oppHP={opp_hp:.0f} zeroInHand={len(zero_slots)}{z_names} legalZero={legal_zero_now} -> {act_desc} (remZeroAfter={rem_zero_after})"
            )

    turns_sorted = sorted(turn_zero_start.keys())
    retained_turns = []
    for ti, t in enumerate(turns_sorted[:-1]):
        t_next = turns_sorted[ti + 1]
        # Mid-turn creation OR start-of-turn: had legal chance to spend 0-cost on turn t,
        # ended turn t with >=1 zero-cost still in hand, and started turn t_next with >=1 zero-cost in hand.
        if (t in had_legal_zero_turn) and (turn_zero_end.get(t, 0) > 0) and (turn_zero_start.get(t_next, 0) > 0):
            retained_turns.append(t)

    max_turn_dmg = 0.0
    zero_burst_12 = False
    zero_burst_15 = False
    first_ret = retained_turns[0] if retained_turns else None
    for t in turns_sorted:
        dmg = max(0.0, turn_opp_hp_start.get(t, 0.0) - turn_opp_hp_min.get(t, 0.0))
        if dmg > max_turn_dmg:
            max_turn_dmg = dmg
        if first_ret is not None and t > first_ret and turn_played_zero.get(t, 0) > 0:
            if dmg >= 12.0:
                zero_burst_12 = True
            if dmg >= 15.0:
                zero_burst_15 = True

    held_roach = False
    if main_frames:
        fl = main_frames[-1]
        hl = (fl["pad_mask"] == 0) & (np.abs(fl["feats"][:, 0] - 4.0) < 0.1) & (fl["card_idx"] >= 0)
        if any(int(fl["card_idx"][pos]) in roach_ids for pos in np.where(hl)[0]) and not early_roach_dump:
            held_roach = True

    return {
        "won": won,
        "gained_zero": gained_zero,
        "eligible_zero_spend": len(had_legal_zero_turn) > 0,
        "retained_zero": len(retained_turns) > 0,
        "retained_turns": retained_turns,
        "zero_burst_12": zero_burst_12,
        "zero_burst_15": zero_burst_15,
        "early_roach_dump": early_roach_dump,
        "held_roach": held_roach,
        "max_turn_dmg": max_turn_dmg,
        "zero_t4": turn_zero_start.get(4),
        "zero_t5": turn_zero_start.get(5),
        "zero_t6": turn_zero_start.get(6),
        "trace_lines": trace_lines,
    }


def run_synthetic_unit_test(num_cards: int, roach_ids):
    """Hard unit test: 2-player episode where Side 1 creates a 0-cost mid-T4, has legal play, keeps it to T5, bursts 14 dmg and wins."""
    dt = to.build_traj_dtype(num_cards)
    # Build 6 frames: 2 frames for Side 0 (opponent, loses, wdl=0), 4 frames for Side 1 (Roach, wins, wdl=2)
    arr = np.zeros(6, dtype=dt)
    arr["pad_mask"] = 1
    arr["card_idx"] = -1
    r_id = next(iter(roach_ids))
    z_id = 1  # arbitrary 0-cost card id

    def set_frame(i, side, wdl, head, turn, opp_hp, hand_cards_costs, legal_play_slot=None, chosen_play_slot=None):
        arr[i]["phase_flag"] = 0
        arr[i]["wdl"] = wdl
        arr[i]["head_idx"] = head
        arr[i]["feats"][0, 0] = 1.0
        arr[i]["feats"][0, 1] = turn / 10.0
        arr[i]["feats"][0, 2] = float(side)
        arr[i]["feats"][0, 3] = 1.0
        arr[i]["feats"][1, 0] = 2.0
        arr[i]["feats"][1, 3] = opp_hp / 20.0
        arr[i]["pad_mask"][0] = 0
        arr[i]["pad_mask"][1] = 0
        for k, (cid, cost) in enumerate(hand_cards_costs):
            pos = 3 + k
            arr[i]["pad_mask"][pos] = 0
            arr[i]["card_idx"][pos] = cid
            arr[i]["feats"][pos, 0] = 4.0
            arr[i]["feats"][pos, 2] = cost / 10.0
        # Action 0: EndTurn (kind=6)
        arr[i]["legal_mask"][0] = 1
        arr[i]["act_kind"][0] = 6
        if legal_play_slot is not None:
            arr[i]["legal_mask"][1] = 1
            arr[i]["act_kind"][1] = 0
            arr[i]["act_src"][1] = legal_play_slot
        arr[i]["chosen_action"] = 1 if chosen_play_slot is not None else 0

    # Side 0 (opponent, loses): T4 & T5
    set_frame(0, side=0, wdl=0, head=0, turn=4, opp_hp=20, hand_cards_costs=[(z_id, 0)], legal_play_slot=3, chosen_play_slot=3)
    set_frame(3, side=0, wdl=0, head=0, turn=5, opp_hp=20, hand_cards_costs=[], legal_play_slot=None, chosen_play_slot=None)
    # Side 1 (Roach, wins): T4 frame 1 starts with NO 0-cost; T4 frame 2 creates 0-cost mid-turn & keeps it (chooses EndTurn!)
    set_frame(1, side=1, wdl=2, head=2, turn=4, opp_hp=20, hand_cards_costs=[(r_id, 3)], legal_play_slot=None, chosen_play_slot=None)
    set_frame(2, side=1, wdl=2, head=2, turn=4, opp_hp=20, hand_cards_costs=[(r_id, 3), (z_id, 0)], legal_play_slot=4, chosen_play_slot=None)
    # Side 1 T5: plays 0-cost, opp HP drops from 20 -> 6 (14 dmg burst!)
    set_frame(4, side=1, wdl=2, head=2, turn=5, opp_hp=20, hand_cards_costs=[(r_id, 3), (z_id, 0)], legal_play_slot=4, chosen_play_slot=4)
    set_frame(5, side=1, wdl=2, head=2, turn=5, opp_hp=6, hand_cards_costs=[], legal_play_slot=None, chosen_play_slot=None)

    sides = split_episode_by_side(arr)
    assert len(sides) == 2
    s0_res = analyze_roach_side(sides[0][1], roach_ids)
    s1_res = analyze_roach_side(sides[1][1], roach_ids)
    assert s0_res["won"] is False and s0_res["retained_zero"] is False
    assert s1_res["won"] is True and s1_res["gained_zero"] is True
    assert s1_res["eligible_zero_spend"] is True and s1_res["retained_zero"] is True and s1_res["retained_turns"] == [4]
    assert s1_res["zero_burst_12"] is True and s1_res["zero_burst_15"] is False and s1_res["max_turn_dmg"] == 14.0
    return True


def audit_trajs(traj_paths, ast_bank_path: str, verify_trace: bool = False):
    id_to_name, name_to_ids, num_cards = load_card_names(ast_bank_path)
    dt = to.build_traj_dtype(num_cards)
    roach_ids = name_to_ids.get("屠戮破魔虫", set())
    assert run_synthetic_unit_test(num_cards, roach_ids), "Synthetic mid-turn 0-cost unit test failed!"

    art_map = {
        "攻击": name_to_ids.get("攻击创造物", set()),
        "城堡": name_to_ids.get("城堡创造物", set()),
        "α": name_to_ids.get("毁灭创造物α", set()),
        "β": name_to_ids.get("毁灭创造物β", set()),
        "γ": name_to_ids.get("毁灭创造物γ", set()),
        "Ω": name_to_ids.get("卓越创造物Ω", set()),
    }
    anne_ids = name_to_ids.get("玛纳利亚密友·安&古蕾雅", set())
    kuon_ids = name_to_ids.get("五行之巅·久苑", set())
    dclimb_ids = name_to_ids.get("超越次元", set())

    def new_roach_bucket():
        return {
            "games": 0, "wins": 0,
            "gained_zero": 0, "eligible_zero_spend": 0,
            "retained_zero": 0, "zero_burst_12": 0, "zero_burst_15": 0,
            "early_roach_dump_games": 0, "early_roach_dump_wins": 0,
            "held_roach_games": 0, "held_roach_losses": 0,
            "burst_15_games": 0, "max_turn_dmg_sum": 0.0,
            "zero_t4_sum": 0.0, "zero_t4_n": 0,
            "zero_t5_sum": 0.0, "zero_t5_n": 0,
            "zero_t6_sum": 0.0, "zero_t6_n": 0,
        }

    def new_art_bucket():
        return {
            "games": 0, "wins": 0,
            "fused_games": 0,
            "created": defaultdict(int),
            "played": defaultdict(int),
            "play_turn_sum": defaultdict(float),
            "play_turn_n": defaultdict(int),
        }

    def new_rune_bucket():
        return {
            "games": 0, "wins": 0,
            "anne_played": 0, "kuon_played": 0, "dclimb_played": 0,
            "hp_t5_sum": 0.0, "hp_t5_n": 0,
        }

    roach_by_head = defaultdict(new_roach_bucket)
    art_by_head = defaultdict(new_art_bucket)
    rune_by_head = defaultdict(new_rune_bucket)
    total_episodes = 0
    total_sides = 0
    sample_trace = None

    existing_paths = [str(Path(tp)) for tp in traj_paths if Path(tp).is_file()]
    if not existing_paths:
        return {"totalEpisodes": 0, "totalSides": 0, "roach": {}, "artifact": {}, "rune": {}}

    groups = to.split_episode_frames(existing_paths, dt)
    all_eps = [ep for g in groups for ep in g]
    for ep_idx, ep in enumerate(all_eps):
        ep_frames = to.materialize_episode_frames([ep], dt)
        if len(ep_frames) == 0:
            continue
        total_episodes += 1
        sides = split_episode_by_side(ep_frames)
        for side_bit, s_frames in sides:
            total_sides += 1
            head_idx = int(s_frames[0]["head_idx"])
            deck = identify_deck_from_side_frames(s_frames, name_to_ids)
            if deck == "其他":
                continue
            won = (int(s_frames[0]["wdl"]) == 2)

            if deck == "虫妖":
                want_trace = verify_trace and sample_trace is None
                r = analyze_roach_side(s_frames, roach_ids, id_to_name=id_to_name if want_trace else None, trace=want_trace)
                if want_trace and r["retained_zero"]:
                    sample_trace = {
                        "episodeIdx": ep_idx,
                        "numSidesInEpisode": len(sides),
                        "sideBit": side_bit,
                        "headIdx": head_idx,
                        "won": r["won"],
                        "retainedTurns": r["retained_turns"],
                        "maxTurnDmg": r["max_turn_dmg"],
                        "zeroBurst12": r["zero_burst_12"],
                        "steps": r["trace_lines"][:35],
                    }
                for key in ("ALL", f"H{head_idx}"):
                    b = roach_by_head[key]
                    b["games"] += 1
                    b["wins"] += int(r["won"])
                    b["gained_zero"] += int(r["gained_zero"])
                    b["eligible_zero_spend"] += int(r["eligible_zero_spend"])
                    b["retained_zero"] += int(r["retained_zero"])
                    b["zero_burst_12"] += int(r["zero_burst_12"])
                    b["zero_burst_15"] += int(r["zero_burst_15"])
                    b["early_roach_dump_games"] += int(r["early_roach_dump"])
                    b["early_roach_dump_wins"] += int(r["early_roach_dump"] and r["won"])
                    b["held_roach_games"] += int(r["held_roach"])
                    b["held_roach_losses"] += int(r["held_roach"] and not r["won"])
                    b["burst_15_games"] += int(r["max_turn_dmg"] >= 15.0)
                    b["max_turn_dmg_sum"] += r["max_turn_dmg"]
                    for k_val, sk, nk in ((r["zero_t4"], "zero_t4_sum", "zero_t4_n"),
                                          (r["zero_t5"], "zero_t5_sum", "zero_t5_n"),
                                          (r["zero_t6"], "zero_t6_sum", "zero_t6_n")):
                        if k_val is not None:
                            b[sk] += k_val
                            b[nk] += 1

            elif deck == "造物鱼":
                fused = False
                seen_created = set()
                played_first_turn = {}
                for fr in s_frames:
                    if (int(fr["phase_flag"]) & 3) != 0:
                        continue
                    feats = fr["feats"]
                    cidx = fr["card_idx"]
                    pad = fr["pad_mask"]
                    turn = int(round(float(feats[0, 1]) * 10.0))
                    hand_mask = (pad == 0) & (np.abs(feats[:, 0] - 4.0) < 0.1) & (cidx >= 0)
                    for pos in np.where(hand_mask)[0]:
                        cid = int(cidx[pos])
                        for aname, aset in art_map.items():
                            if cid in aset:
                                seen_created.add(aname)
                    chosen = int(fr["chosen_action"])
                    a_knd = fr["act_kind"]
                    a_src = fr["act_src"]
                    l_msk = fr["legal_mask"] != 0
                    if 0 <= chosen < len(a_knd) and l_msk[chosen]:
                        ck = int(a_knd[chosen])
                        cs = int(a_src[chosen])
                        if ck == 7:
                            fused = True
                        elif ck == 0 and 0 <= cs < len(cidx):
                            cid = int(cidx[cs])
                            for aname, aset in art_map.items():
                                if cid in aset and aname not in played_first_turn:
                                    played_first_turn[aname] = turn
                for key in ("ALL", f"H{head_idx}"):
                    b = art_by_head[key]
                    b["games"] += 1
                    b["wins"] += int(won)
                    b["fused_games"] += int(fused)
                    for aname in seen_created:
                        b["created"][aname] += 1
                    for aname, pturn in played_first_turn.items():
                        b["played"][aname] += 1
                        b["play_turn_sum"][aname] += pturn
                        b["play_turn_n"][aname] += 1

            elif deck == "混土增幅法":
                anne_p = kuon_p = dclimb_p = False
                hp_t5 = None
                for fr in s_frames:
                    if (int(fr["phase_flag"]) & 3) != 0:
                        continue
                    feats = fr["feats"]
                    cidx = fr["card_idx"]
                    turn = int(round(float(feats[0, 1]) * 10.0))
                    if turn == 5 and hp_t5 is None:
                        hp_t5 = float(feats[0, 3]) * 20.0
                    chosen = int(fr["chosen_action"])
                    a_knd = fr["act_kind"]
                    a_src = fr["act_src"]
                    l_msk = fr["legal_mask"] != 0
                    if 0 <= chosen < len(a_knd) and l_msk[chosen] and int(a_knd[chosen]) == 0:
                        cs = int(a_src[chosen])
                        if 0 <= cs < len(cidx):
                            cid = int(cidx[cs])
                            if cid in anne_ids:
                                anne_p = True
                            if cid in kuon_ids:
                                kuon_p = True
                            if cid in dclimb_ids:
                                dclimb_p = True
                for key in ("ALL", f"H{head_idx}"):
                    b = rune_by_head[key]
                    b["games"] += 1
                    b["wins"] += int(won)
                    b["anne_played"] += int(anne_p)
                    b["kuon_played"] += int(kuon_p)
                    b["dclimb_played"] += int(dclimb_p)
                    if hp_t5 is not None:
                        b["hp_t5_sum"] += hp_t5
                        b["hp_t5_n"] += 1

    def fmt_roach(b):
        g = max(1, b["games"])
        elig = max(1, b["eligible_zero_spend"])
        return {
            "sideGames": b["games"],
            "winRate": round(b["wins"] / g, 4),
            "gainedZeroRate": round(b["gained_zero"] / g, 4),
            "eligibleZeroSpendGames": b["eligible_zero_spend"],
            "retainedZeroCountProxyGames": b["retained_zero"],
            "retainedZeroRateAmongEligible": round(b["retained_zero"] / elig, 4) if b["eligible_zero_spend"] > 0 else 0.0,
            "zeroUsedInBurst12CountProxyRate": round(b["zero_burst_12"] / g, 4),
            "zeroUsedInBurst15CountProxyRate": round(b["zero_burst_15"] / g, 4),
            "earlyRoachDumpRate": round(b["early_roach_dump_games"] / g, 4),
            "earlyRoachDumpWins": b["early_roach_dump_wins"],
            "heldRoachGames": b["held_roach_games"],
            "heldRoachLosses": b["held_roach_losses"],
            "burst15Rate": round(b["burst_15_games"] / g, 4),
            "avgMaxTurnDmg": round(b["max_turn_dmg_sum"] / g, 2),
            "avgZeroT4": round(b["zero_t4_sum"] / max(1, b["zero_t4_n"]), 2),
            "avgZeroT5": round(b["zero_t5_sum"] / max(1, b["zero_t5_n"]), 2),
            "avgZeroT6": round(b["zero_t6_sum"] / max(1, b["zero_t6_n"]), 2),
        }

    def fmt_art(b):
        g = max(1, b["games"])
        opts = {}
        for aname in ("攻击", "城堡", "α", "β", "γ", "Ω"):
            c = b["created"][aname]
            p = b["played"][aname]
            opts[aname] = {
                "createdRate": round(c / g, 4),
                "playedRate": round(p / g, 4),
                "realizeRate": round(p / max(1, c), 4) if c > 0 else 0.0,
                "avgPlayTurn": round(b["play_turn_sum"][aname] / max(1, b["play_turn_n"][aname]), 2) if b["play_turn_n"][aname] > 0 else None,
            }
        return {
            "sideGames": b["games"],
            "winRate": round(b["wins"] / g, 4),
            "fusedRate": round(b["fused_games"] / g, 4),
            "options": opts,
        }

    def fmt_rune(b):
        g = max(1, b["games"])
        return {
            "sideGames": b["games"],
            "winRate": round(b["wins"] / g, 4),
            "anneRate": round(b["anne_played"] / g, 4),
            "kuonRate": round(b["kuon_played"] / g, 4),
            "dclimbRate": round(b["dclimb_played"] / g, 4),
            "avgHpT5": round(b["hp_t5_sum"] / max(1, b["hp_t5_n"]), 2),
        }

    out = {
        "auditVersion": "v2_per_side_isolated",
        "syntheticUnitTestPassed": True,
        "totalEpisodes": total_episodes,
        "totalSides": total_sides,
        "roach": {k: fmt_roach(v) for k, v in sorted(roach_by_head.items())},
        "artifact": {k: fmt_art(v) for k, v in sorted(art_by_head.items())},
        "rune": {k: fmt_rune(v) for k, v in sorted(rune_by_head.items())},
    }
    if verify_trace:
        out["sampleRetainTrace"] = sample_trace
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ast-bank", default="tools/decksearch/models/adapted_43d39ed55785_ast.json")
    p.add_argument("--out-json", default="")
    p.add_argument("--verify-trace", action="store_true")
    p.add_argument("trajs", nargs="+")
    args = p.parse_args()
    report = audit_trajs(args.trajs, args.ast_bank, verify_trace=args.verify_trace)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        Path(args.out_json).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
