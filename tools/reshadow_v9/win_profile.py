"""Neon wincon prototype Stage 1b; all axes, no demo fixtures or synthetic games."""
from __future__ import annotations
import pathlib,json
from typing import List,Tuple,Dict
from collections import defaultdict
from dataclasses import dataclass
from .win_capabilities import CardInfo, DECK_DIR, load_all_cards, _normalize_deck_name
@dataclass
class WinAxis:
    axis_id: str
    score: int
    ceiling_desc: str
    payoff_ids: List[int]
    enabler_ids: List[int]
    repeater_ids: List[int]
    scarce_ids: List[int]
    est_burst_ceiling: int = 0


@dataclass
class DeckProfile:
    deck_id: str
    name: str
    clan: str
    avg_cost: float
    deck_counts: Dict[int, int]
    axes: List[WinAxis]


def _dedup_ids(ids: List[int]) -> List[int]:
    out = []
    seen = set()
    for x in ids:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def analyze_deck(deck_path: pathlib.Path, cards: Dict[int, CardInfo], named_decks: Dict[str, List[Tuple[int, int]]]) -> DeckProfile:
    d = json.loads(deck_path.read_text(encoding="utf-8"))
    entries: List[Tuple[int, int]] = [(int(e["card_id"]), int(e.get("count", 1))) for e in d["cards"]]
    count_map = {cid: cnt for cid, cnt in entries}

    axes: List[WinAxis] = []

    scaling_storms = [(cards[cid], cnt) for cid, cnt in entries if (cards[cid].has_storm or cards[cid].has_conditional_storm) and "self_atk_scales" in cards[cid].scaling_counters]
    if scaling_storms:
        reducers = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].cost_reduce_on_leave or cards[cid].other_cost_reduce]
        bouncers = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_bounce_own]
        zero_token_gens = [(cards[cid], cnt) for cid, cnt in entries if any(cards.get(tid) and cards[tid].cost == 0 for _, tid in cards[cid].add_hand_ids)]
        pp_recovers = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_pp_recover]
        n_free = sum(c for _, c in reducers) + sum(c for _, c in zero_token_gens)
        n_bounce = sum(c for _, c in bouncers)
        scaler_cost = min(ci.cost for ci, _ in scaling_storms)
        rem_pp = 9 + (3 if pp_recovers else 0)
        combo = min(3, sum(c for _, c in reducers)) + min(2, sum(c for _, c in zero_token_gens))
        dmg = 0
        min_finisher_pp = scaler_cost + (1 + scaler_cost if n_bounce > 0 else 0)
        while rem_pp > min_finisher_pp and combo < 14:
            rem_pp -= 1
            combo += 1
        if rem_pp >= scaler_cost:
            rem_pp -= scaler_cost
            combo += 1
            dmg += combo
        if n_bounce > 0 and rem_pp >= 1 + scaler_cost:
            rem_pp -= (1 + scaler_cost)
            combo += 2
            dmg += combo
        dmg_sevo = dmg + 3
        axes.append(WinAxis(
            axis_id="COMBO_SCALING_OTK",
            score=min(100, dmg_sevo * 4 + n_bounce * 3),
            ceiling_desc=f"T9估算单回合连击上限 ~{dmg}~{dmg_sevo} 伤 (0费源={n_free}张, 回手={n_bounce}张, 回费源={sum(c for _, c in pp_recovers)}张)",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in scaling_storms]),
            enabler_ids=_dedup_ids([ci.card_id for ci, _ in reducers + zero_token_gens]),
            repeater_ids=_dedup_ids([ci.card_id for ci, _ in bouncers]),
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in scaling_storms + reducers + bouncers]),
            est_burst_ceiling=dmg_sevo,
        ))

    multi_storms = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_multi_attack and (cards[cid].has_storm or cards[cid].has_conditional_storm)]
    if multi_storms:
        top_ci = max((ci for ci, _ in multi_storms), key=lambda x: x.storm_burst_recursive)
        enh = max(top_ci.enhance_costs) if top_ci.enhance_costs else top_ci.cost
        axes.append(WinAxis(
            axis_id="MULTI_ATTACK_STORM_FINISHER",
            score=min(100, top_ci.storm_burst_recursive * 6),
            ceiling_desc=f"T{enh} 单卡超进化双打爆发 ~{top_ci.storm_burst_recursive} 伤",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in multi_storms]),
            enabler_ids=[],
            repeater_ids=[],
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in multi_storms]),
            est_burst_ceiling=top_ci.storm_burst_recursive,
        ))

    sb_cheats = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].spellboost_cost_reduce]
    extra_turns = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_extra_turn_or_pp_reset]
    rep_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].replace_deck_names]
    sb_storm_enhance = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].storm_burst_recursive >= 10 and "spellboost" in cards[cid].scaling_counters]
    rep_ceiling = 0
    rep_finishers: List[str] = []
    for ci, _ in rep_cards:
        for rname in ci.replace_deck_names:
            for tid, tcnt in named_decks.get(rname, []):
                tci = cards.get(tid)
                if tci:
                    eff_dmg = max(tci.storm_burst_recursive, tci.face_burn_recursive)
                    if eff_dmg >= 6 or tci.has_win_match:
                        rep_ceiling = max(rep_ceiling, eff_dmg)
                        rep_finishers.append(f"{tci.name}(x{tcnt},伤{eff_dmg})")
    if sb_cheats or extra_turns:
        sb_enablers = [(cards[cid], cnt) for cid, cnt in entries if (cards[cid].kind == 3 or "spellboost" in cards[cid].scaling_counters) and cards[cid].cost <= 3]
        max_fin = max([rep_ceiling] + [ci.storm_burst_recursive for ci, _ in sb_storm_enhance] + [0])
        desc = f"增幅减费={sum(c for _, c in sb_cheats)}张, 满费刷牌/额外回合={sum(c for _, c in extra_turns)}张"
        if sb_storm_enhance:
            desc += f", 增幅爆能终端={max(ci.storm_burst_recursive for ci, _ in sb_storm_enhance)}伤"
        if rep_cards:
            desc += f", 换库终端x{sum(c for _, c in rep_cards)}→衍生池最高{rep_ceiling}伤({', '.join(rep_finishers[:3])})"
        axes.append(WinAxis(
            axis_id="SPELLBOOST_CHEAT_AND_DECK_REPLACE",
            score=min(100, len(sb_cheats) * 16 + len(extra_turns) * 30 + (25 if rep_cards else 0)),
            ceiling_desc=desc,
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in extra_turns + rep_cards + sb_storm_enhance + sb_cheats]),
            enabler_ids=_dedup_ids([ci.card_id for ci, _ in sb_enablers]),
            repeater_ids=_dedup_ids([ci.card_id for ci, _ in extra_turns]),
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in rep_cards + extra_turns]),
            est_burst_ceiling=max(max_fin, 20 if (rep_cards and extra_turns) else max_fin),
        ))
    elif rep_cards:
        axes.append(WinAxis(
            axis_id="LATE_DECK_REPLACE_WINCON",
            score=62,
            ceiling_desc=f"10费换库终局终端 x{sum(c for _, c in rep_cards)} → 衍生池最高{rep_ceiling}伤({', '.join(rep_finishers[:3])})",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in rep_cards]),
            enabler_ids=[],
            repeater_ids=[],
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in rep_cards]),
            est_burst_ceiling=rep_ceiling,
        ))

    fuse_sources = [(cards[cid], cnt) for cid, cnt in entries if any(cards.get(tid) and cards[tid].has_fuse for _, tid in cards[cid].add_hand_ids) or cards[cid].has_fuse]
    copy_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_copy_from_hand]
    on_fuse_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_on_fuse]
    if fuse_sources or copy_cards:
        fuse_products: List[CardInfo] = []
        seen_fp: Set[int] = set()
        q_fp = [ci.card_id for ci, _ in fuse_sources]
        for ci, _ in fuse_sources:
            for _, tid in ci.add_hand_ids:
                if tid in cards:
                    q_fp.append(tid)
        while q_fp:
            cur = q_fp.pop()
            if cur in seen_fp or cur not in cards:
                continue
            seen_fp.add(cur)
            for nxt in cards[cur].fuse_product_ids:
                if nxt in cards:
                    fuse_products.append(cards[nxt])
                    q_fp.append(nxt)
        prod_burn = max((p.face_burn_recursive for p in fuse_products), default=0)
        prod_storm = max((p.storm_burst_recursive for p in fuse_products), default=0)
        axes.append(WinAxis(
            axis_id="FUSE_SYNTHESIS_AND_COPY_ENGINE",
            score=min(100, sum(c for _, c in fuse_sources) * 3 + sum(c for _, c in copy_cards) * 9 + sum(c for _, c in on_fuse_cards) * 10),
            ceiling_desc=f"融合核心源={sum(c for _, c in fuse_sources)}张, 手牌不消耗复制器={sum(c for _, c in copy_cards)}张, 融合直伤护符={sum(c for _, c in on_fuse_cards)}张, 衍生最高直伤/疾驰={prod_burn}/{prod_storm}",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in copy_cards + on_fuse_cards]),
            enabler_ids=_dedup_ids([ci.card_id for ci, _ in fuse_sources]),
            repeater_ids=_dedup_ids([ci.card_id for ci, _ in copy_cards]),
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in copy_cards + on_fuse_cards]),
            est_burst_ceiling=max(prod_storm + prod_burn, prod_burn * 3),
        ))

    hand_token_traits: Dict[str, List[Tuple[CardInfo, int]]] = defaultdict(list)
    hand_token_ids: Dict[int, List[Tuple[CardInfo, int]]] = defaultdict(list)
    for cid, cnt in entries:
        ci = cards[cid]
        for _, tid in ci.add_hand_ids:
            tci = cards.get(tid)
            if tci and tci.cost <= 1 and tci.kind == 1 and not tci.is_cannot_be_played:
                hand_token_ids[tid].append((ci, cnt))
                for tr in tci.traits:
                    hand_token_traits[tr].append((ci, cnt))

    matched_payoffs: List[Tuple[CardInfo, int]] = []
    matched_enablers: List[Tuple[CardInfo, int]] = []
    for cid, cnt in entries:
        ci = cards[cid]
        hit_traits = (ci.storm_grant_traits | set(ci.grants_burn_lw_traits.keys())) & set(hand_token_traits.keys())
        hit_ids = ci.storm_grant_card_ids & set(hand_token_ids.keys())
        if hit_traits or hit_ids:
            matched_payoffs.append((ci, cnt))
            for tr in hit_traits:
                matched_enablers.extend(hand_token_traits[tr])
            for tid in hit_ids:
                matched_enablers.extend(hand_token_ids[tid])
    if matched_payoffs and matched_enablers:
        en_ids = _dedup_ids([ci.card_id for ci, _ in matched_enablers])
        en_cnt = sum(count_map[i] for i in en_ids)
        pay_ids = _dedup_ids([ci.card_id for ci, _ in matched_payoffs])
        pay_cnt = sum(count_map[i] for i in pay_ids)
        top_pay_burst = max(max(cards[i].storm_burst_recursive, cards[i].face_burn_recursive) for i in pay_ids) + 4
        axes.append(WinAxis(
            axis_id="HAND_TOKEN_BANK_SYNERGY",
            score=min(100, en_cnt * 4 + pay_cnt * 15),
            ceiling_desc=f"同特征手牌低费随从源={en_cnt}张 → 赐疾驰/直伤终端={pay_cnt}张 (单回合爆发~{top_pay_burst}+)",
            payoff_ids=pay_ids,
            enabler_ids=en_ids,
            repeater_ids=[],
            scarce_ids=pay_ids,
            est_burst_ceiling=top_pay_burst,
        ))

    rampers = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_pp_ramp]
    big_finishers = [(cards[cid], cnt) for cid, cnt in entries if max(cards[cid].storm_burst_recursive, cards[cid].face_burn_recursive) >= 5 and cards[cid].cost >= 6]
    if rampers and big_finishers:
        pool_dmg = sum(max(ci.storm_burst_recursive, ci.face_burn_recursive) * cnt for ci, cnt in big_finishers)
        axes.append(WinAxis(
            axis_id="PP_RAMP_TO_HIGH_COST_BURST",
            score=min(100, sum(c for _, c in rampers) * 15 + len(big_finishers) * 12),
            ceiling_desc=f"跳费源={sum(c for _, c in rampers)}张 → 6+费高伤终结器={sum(c for _, c in big_finishers)}张 (总直伤/疾驰池={pool_dmg})",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in big_finishers]),
            enabler_ids=_dedup_ids([ci.card_id for ci, _ in rampers]),
            repeater_ids=[],
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in rampers]),
            est_burst_ceiling=max(max(ci.storm_burst_recursive, ci.face_burn_recursive) for ci, _ in big_finishers) + 3,
        ))

    cd_amulets = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].kind == 2 and cards[cid].countdown is not None and cards[cid].summon_ids]
    board_buffers = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].board_wide_buff_atk >= 1]
    if cd_amulets:
        cd_storm_cnt = sum(cnt for ci, cnt in cd_amulets if any(cards.get(tid) and cards[tid].has_storm for _, tid in ci.summon_ids))
        axes.append(WinAxis(
            axis_id="COUNTDOWN_AMULET_SYNC_BURST",
            score=min(100, sum(c for _, c in cd_amulets) * 8 + cd_storm_cnt * 6 + sum(c for _, c in board_buffers) * 8),
            ceiling_desc=f"倒数召唤护符={sum(c for _, c in cd_amulets)}张 (疾驰孵出={cd_storm_cnt}张) + 群Buff={sum(c for _, c in board_buffers)}张",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in cd_amulets + board_buffers]),
            enabler_ids=[],
            repeater_ids=[],
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in board_buffers]),
            est_burst_ceiling=12 + (4 if board_buffers else 0),
        ))

    burn_storm_cards = [(cards[cid], cnt) for cid, cnt in entries if (cards[cid].storm_burst_recursive >= 2 or cards[cid].face_burn_recursive >= 2)]
    total_face_pool = sum((ci.storm_burst_recursive + ci.face_burn_recursive) * cnt for ci, cnt in burn_storm_cards)
    necro_payoffs = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].uses_necromancy > 0]
    if total_face_pool >= 22:
        axes.append(WinAxis(
            axis_id="DIRECT_BURN_AND_STORM_PRESSURE",
            score=min(100, int(total_face_pool * 1.15) + (12 if necro_payoffs else 0)),
            ceiling_desc=f"递归直伤+疾驰总池={total_face_pool}" + (f", 死灵术终端={len(necro_payoffs)}种" if necro_payoffs else ""),
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in sorted(burn_storm_cards, key=lambda x: -(x[0].storm_burst_recursive + x[0].face_burn_recursive))[:6]]),
            enabler_ids=_dedup_ids([cards[cid].card_id for cid, _ in entries if cards[cid].gains_shadows > 0][:4]),
            repeater_ids=[],
            scarce_ids=[],
            est_burst_ceiling=max((ci.storm_burst_recursive + ci.face_burn_recursive for ci, _ in burn_storm_cards), default=0),
        ))

    early_cards = sum(cnt for cid, cnt in entries if cards[cid].cost <= 3)
    multi_body = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].total_bodies_produced >= 2]
    swarm_score = min(100, early_cards * 2 + sum(c for _, c in multi_body) * 3 + sum(c for _, c in board_buffers) * 10)
    if swarm_score >= 52:
        axes.append(WinAxis(
            axis_id="SWARM_BOARD_TEMPO",
            score=swarm_score,
            ceiling_desc=f"≤3费前中期={early_cards}张, 多体铺场={sum(c for _, c in multi_body)}张, 群Buff={sum(c for _, c in board_buffers)}张",
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in board_buffers + multi_body[:5]]),
            enabler_ids=[],
            repeater_ids=[],
            scarce_ids=[],
            est_burst_ceiling=0,
        ))

    aoe_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].aoe_clear_dmg >= 2]
    heal_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].heal_recursive >= 2]
    ward_cards = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].has_ward]
    inf_res = [(cards[cid], cnt) for cid, cnt in entries if cards[cid].crest_resurrects_self]
    total_heal = sum(ci.heal_recursive * cnt for ci, cnt in heal_cards)
    grind_score = min(100, sum(c for _, c in aoe_cards) * 7 + total_heal * 2 + sum(c for _, c in ward_cards) * 3 + len(inf_res) * 28)
    if grind_score >= 50:
        axes.append(WinAxis(
            axis_id="CONTROL_CLEAR_HEAL_GRIND",
            score=grind_score,
            ceiling_desc=f"扫场={sum(c for _, c in aoe_cards)}张, 递归总回血={total_heal}, 守护={sum(c for _, c in ward_cards)}张" + (f", 无限复活终端={[ci.name for ci, _ in inf_res]}" if inf_res else ""),
            payoff_ids=_dedup_ids([ci.card_id for ci, _ in inf_res + aoe_cards[:3] + heal_cards[:2]]),
            enabler_ids=[],
            repeater_ids=[],
            scarce_ids=_dedup_ids([ci.card_id for ci, _ in inf_res]),
            est_burst_ceiling=max((ci.storm_burst_recursive for ci, _ in inf_res), default=0),
        ))

    axes.sort(key=lambda x: x.score, reverse=True)
    return DeckProfile(
        deck_id=d.get("deck_id",""),
        name=d.get("name",""),
        clan=d.get("leader_clan") or "",
        avg_cost=round(sum(cards[cid].cost * cnt for cid, cnt in entries) / max(1, sum(cnt for _, cnt in entries)), 2),
        deck_counts=count_map,
        axes=axes,
    )

def export_profiles(path):
    """No deck ids, labels, names, per-deck overrides, headline ceilings or scores."""
    cards,named=load_all_cards()
    out={}
    roots=set()
    for p in sorted(DECK_DIR.glob("*.deck.json")):
        if p.name.lower()=="3222d277.deck.json":continue  # same roster exclusion as the engine
        q=analyze_deck(p,cards,named)
        if sum(q.deck_counts.values())!=40:raise ValueError("incomplete pool")
        key=";".join(f"{k}:{n}"for k,n in sorted(q.deck_counts.items()))
        if key in out:raise ValueError("duplicate recipe")
        roots.update(q.deck_counts)
        out[key]=[dict(Axis=a.axis_id,Pay=a.payoff_ids,Open=a.enabler_ids,
                       Reuse=a.repeater_ids,Rare=a.scarce_ids)for a in q.axes]
    if len(out)!=14:raise ValueError("incomplete roster")
    todo=list(roots)
    for pool in named.values():todo.extend(k for k,n in pool)
    done={}
    while todo:
        k=todo.pop()
        if k not in cards or k in done:continue
        f=cards[k]
        kids=[j for n,j in f.add_hand_ids]
        todo.extend(kids+f.fuse_product_ids+[j for n,j in f.summon_ids]+f.crest_ids)
        done[k]=dict(Cost=f.cost,Kind=f.kind,Multi=max(f.enhance_costs,default=0)if f.has_multi_attack else 0,
            Match=sorted([i for i,c in cards.items() if c.kind==1 and c.cost<=1 and not c.is_cannot_be_played
                 and (i in f.storm_grant_card_ids or set(c.traits)&(f.storm_grant_traits|set(f.grants_burn_lw_traits))) ] )
                 if f.storm_grant_card_ids or f.storm_grant_traits or f.grants_burn_lw_traits else [],
            Gift=kids,Draw=f.draw_amount,Bounce=f.has_bounce_own,Ramp=f.has_pp_ramp,Delay=f.countdown or 0,
            Discount=f.spellboost_cost_reduce,Clear=f.aoe_clear_dmg,Team=f.board_wide_buff_atk,
            Burn=f.face_burn_recursive,Dash=f.storm_burst_recursive,Ward=f.has_ward,Heal=f.heal_recursive)
    data=dict(Schema=1,Decks=out,Faces=done)
    with path.open("x",encoding="utf-8")as w:
        json.dump(data,w,sort_keys=True,separators=(",",":"))
    return data
