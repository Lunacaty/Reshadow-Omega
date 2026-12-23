"""Neon wincon prototype, Stage 1a. Proposal-only DSL hints; not a rules interpreter."""
from __future__ import annotations

import json
import pathlib
import re
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "game" / "data"
DECK_DIR = ROOT / "game" / "build" / "decks"


@dataclass
class CardInfo:
    card_id: int
    name: str
    cost: int
    kind: int
    atk: int
    hp: int
    traits: List[str]
    dsl: str
    keywords: Set[str] = field(default_factory=set)
    triggers: Set[str] = field(default_factory=set)
    summon_ids: List[Tuple[int, int]] = field(default_factory=list)
    add_hand_ids: List[Tuple[int, int]] = field(default_factory=list)
    crest_ids: List[int] = field(default_factory=list)
    fuse_product_ids: List[int] = field(default_factory=list)
    replace_deck_names: List[str] = field(default_factory=list)
    has_storm: bool = False
    has_conditional_storm: bool = False
    storm_grant_traits: Set[str] = field(default_factory=set)
    storm_grant_card_ids: Set[int] = field(default_factory=set)
    storm_grant_generic_allies: bool = False
    grants_burn_lw_traits: Dict[str, int] = field(default_factory=dict)
    has_multi_attack: bool = False
    enhance_costs: List[int] = field(default_factory=list)
    countdown: Optional[int] = None
    crest_countdown: Optional[int] = None
    crest_resurrects_self_storm: bool = False
    crest_resurrects_self: bool = False
    has_engage: bool = False
    has_fuse: bool = False
    has_on_fuse: bool = False
    has_spellboost_trigger: bool = False
    spellboost_cost_reduce: bool = False
    other_cost_reduce: bool = False
    cost_reduce_on_leave: bool = False
    has_bounce_own: bool = False
    has_pp_recover: bool = False
    has_pp_ramp: bool = False
    has_extra_turn_or_pp_reset: bool = False
    has_win_match: bool = False
    has_copy_from_hand: bool = False
    copy_from_hand_traits: Set[str] = field(default_factory=set)
    face_burn_direct: int = 0
    face_burn_recursive: int = 0
    storm_burst_recursive: int = 0
    heal_direct: int = 0
    heal_recursive: int = 0
    scaling_counters: Set[str] = field(default_factory=set)
    uses_necromancy: int = 0
    gains_shadows: int = 0
    uses_earth_rite: int = 0
    is_earth_sigil: bool = False
    board_wide_buff_atk: int = 0
    aoe_clear_dmg: int = 0
    has_hard_destroy_or_banish: bool = False
    draw_amount: int = 0
    has_ward: bool = False
    is_cannot_be_played: bool = False
    total_bodies_produced: int = 0
    has_reanimate: bool = False


def _normalize_deck_name(name: str) -> str:
    s = name.strip().lower()
    if s.startswith("the "):
        s = s[4:].strip()
    return s


def load_named_decks() -> Dict[str, List[Tuple[int, int]]]:
    """Read engine's DeckDefTable.cs generically for named replacement decks (e.g. Apocalypse Deck)."""
    named: Dict[str, List[Tuple[int, int]]] = {}
    ddt = ROOT / "game" / "src" / "KernelV3" / "Core" / "DeckDefTable.cs"
    if not ddt.exists():
        return named
    txt = ddt.read_text(encoding="utf-8", errors="replace")
    for m in re.finditer(r'Register\(\s*"([^"]+)"\s*,\s*new\[\]\s*\{(.*?)\}\s*\)', txt, re.S):
        dname = _normalize_deck_name(m.group(1))
        entries = [(int(cid), int(cnt)) for cid, cnt in re.findall(r'new\s+DeckEntry\(\s*(\d+)\s*,\s*(\d+)\s*\)', m.group(2))]
        if entries:
            named[dname] = entries
    return named


def load_all_cards() -> Tuple[Dict[int, CardInfo], Dict[str, List[Tuple[int, int]]]]:
    raw_cards: Dict[int, dict] = {}
    for p in sorted(DATA_DIR.rglob("pack.json")):
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError("invalid pack: "+p.name) from exc
        items = raw if isinstance(raw, list) else raw.get("cards", raw.get("Cards", []))
        if isinstance(items, dict):
            items = list(items.values())
        for c in items:
            if not isinstance(c, dict):
                continue
            cid = c.get("card_id") or c.get("id") or c.get("CardId")
            if cid is not None:
                raw_cards[int(cid)] = c

    named_decks = load_named_decks()
    cards: Dict[int, CardInfo] = {}
    kind_map = {"follower": 1, "amulet": 2, "spell": 3}

    for cid, c in raw_cards.items():
        dsl = c.get("text") or c.get("skill_disc") or c.get("description") or ""
        name = c.get("name") or c.get("card_name") or f"#{cid}"
        cost = int(c.get("cost") or 0)
        raw_kind = c.get("kind") or c.get("type") or c.get("char_type") or 1
        kind = kind_map.get(str(raw_kind).lower(), int(raw_kind) if str(raw_kind).isdigit() else 1)
        m_hdr = re.search(r'\((Follower|Amulet|Spell),', dsl)
        if m_hdr:
            kind = kind_map[m_hdr.group(1).lower()]
        atk = int(c.get("atk") or 0)
        hp = int(c.get("life") or c.get("hp") or 0)
        m_atk = re.search(r'\batk=(\d+)', dsl)
        m_life = re.search(r'\blife=(\d+)', dsl)
        if m_atk:
            atk = int(m_atk.group(1))
        if m_life:
            hp = int(m_life.group(1))
        traits = list(c.get("traits") or [])
        for tm in re.findall(r'traits:\s*\[([^\]]+)\]', dsl):
            for t in tm.split(","):
                ts = t.strip().strip('"').strip("'")
                if ts and ts not in traits:
                    traits.append(ts)
        ci = CardInfo(card_id=cid, name=name, cost=cost, kind=kind, atk=atk, hp=hp, traits=traits, dsl=dsl)
        parse_dsl(ci)
        cards[cid] = ci

    compute_recursive_capabilities(cards)
    return cards, named_decks


def _split_main_and_crest(dsl: str) -> Tuple[str, str]:
    m = re.search(r'\n\s*crest\s+#\d+', dsl)
    if m:
        return dsl[:m.start()], dsl[m.start():]
    return dsl, ""


def parse_dsl(ci: CardInfo) -> None:
    main_dsl, crest_dsl = _split_main_and_crest(ci.dsl)
    dl = ci.dsl.lower()
    ml = main_dsl.lower()
    cl = crest_dsl.lower()

    for km in re.findall(r'keywords:\s*\[([^\]]+)\]', ml):
        for k in km.split(","):
            ks = k.strip()
            if ks:
                ci.keywords.add(ks)

    for trig in ("fanfare", "on_play", "last_words", "evolve", "super_evolve", "engage",
                 "on_spellboost", "turn_end", "turn_start", "on_fuse", "on_leave", "clash",
                 "on_enter", "aura", "strike", "leader_strike"):
        if re.search(rf'\b{trig}\b', dl):
            ci.triggers.add(trig)

    ci.has_ward = "ward" in ci.keywords or bool(re.search(r'grant_keyword[^\n]*\bward\b', ml))
    ci.has_storm = "storm" in ci.keywords
    ci.is_cannot_be_played = "cannot_be_played" in ml
    ci.is_earth_sigil = any("土之印" in t for t in ci.traits)

    if not ci.has_storm and re.search(r'grant_keyword\s+storm\s+to\s+\$self', ml):
        ci.has_conditional_storm = True

    lines = ci.dsl.splitlines()
    for i, line in enumerate(lines):
        ll = line.lower()
        if "grant_keyword storm to" in ll and "$self" not in ll:
            ctx = "\n".join(lines[max(0, i - 3): i + 1])
            m_tr = re.search(r'has trait\s+([^\s\)\]]+)', ctx)
            m_cid = re.search(r'card:#(\d+)', ctx)
            if "$created" in ll and crest_dsl and line in crest_dsl:
                if f"#{ci.card_id}" in crest_dsl:
                    ci.crest_resurrects_self_storm = True
            elif m_tr:
                ci.storm_grant_traits.add(m_tr.group(1))
            elif m_cid:
                ci.storm_grant_card_ids.add(int(m_cid.group(1)))
            else:
                ci.storm_grant_generic_allies = True

        if "grant_ability" in ll and "has trait" in ll:
            m_tr = re.search(r'has trait\s+([^\s\)\]:]+)', line)
            if m_tr:
                sub = "\n".join(lines[i: min(len(lines), i + 5)]).lower()
                m_dmg = re.search(r'deal\s+(\d+)\s+damage\s+to\s+opponent:leader', sub)
                if m_dmg:
                    ci.grants_burn_lw_traits[m_tr.group(1)] = max(
                        ci.grants_burn_lw_traits.get(m_tr.group(1), 0), int(m_dmg.group(1))
                    )

    if re.search(r'reset_attack|max_attacks|attack_count|attacks_per_turn|double_attack|can_attack_twice', dl):
        ci.has_multi_attack = True

    for m in re.finditer(r'enhance\((\d+)\)', ml):
        ci.enhance_costs.append(int(m.group(1)))

    m_cd = re.search(r'countdown\((\d+)\)', ml)
    if m_cd:
        ci.countdown = int(m_cd.group(1))
    m_ccd = re.search(r'countdown\((\d+)\)', cl)
    if m_ccd:
        ci.crest_countdown = int(m_ccd.group(1))
    if cl and re.search(rf'summon\s+\d+\s+#{ci.card_id}\b', cl):
        ci.crest_resurrects_self = True

    ci.has_engage = "engage" in ci.triggers
    ci.has_fuse = bool(re.search(r'\bfuse\b', ml))
    ci.has_on_fuse = "on_fuse" in ci.triggers
    ci.has_reanimate = "reanimate(" in ml

    for m in re.finditer(r'summon\s+(\d+)\s+#(\d+)', ml):
        ci.summon_ids.append((int(m.group(1)), int(m.group(2))))

    if re.search(r'spawn_exact_copy[^\n]*to\s+board', ml):
        ci.has_copy_from_hand = True
        for m_tr in re.finditer(r'select\s+self:hand[^\n]*has trait\s+([^\s\)\]]+)', main_dsl):
            ci.copy_from_hand_traits.add(m_tr.group(1))

    for m in re.finditer(r'add_to_hand\s+(\d+)\s+#(\d+)', ml):
        ci.add_hand_ids.append((int(m.group(1)), int(m.group(2))))
    for m in re.finditer(r'gain_crest\s+#(\d+)', ml):
        ci.crest_ids.append(int(m.group(1)))

    for m in re.finditer(r'transform[^\n]*#(\d+)', ml):
        tid = int(m.group(1))
        if tid != ci.card_id and tid not in ci.fuse_product_ids:
            ci.fuse_product_ids.append(tid)
    if ci.has_fuse or "transform" in ml:
        for m in re.finditer(r'#(\d{6,9})', ml):
            tid = int(m.group(1))
            if tid != ci.card_id and tid not in ci.fuse_product_ids:
                ci.fuse_product_ids.append(tid)

    for m in re.finditer(r'replace_deck\s+"([^"]+)"', main_dsl):
        ci.replace_deck_names.append(_normalize_deck_name(m.group(1)))

    ci.has_spellboost_trigger = "on_spellboost" in ci.triggers
    if ci.has_spellboost_trigger and re.search(r'modify_cost\s+\$self\s+by\s+-', ml):
        ci.spellboost_cost_reduce = True
    if re.search(r'modify_cost[^\n]*by\s+-|set_cost[^\n]*\b0\b', ml):
        if "on_leave" in ci.triggers:
            ci.cost_reduce_on_leave = True
        elif not ci.spellboost_cost_reduce:
            ci.other_cost_reduce = True

    if re.search(r'\bbounce\b|return_to_hand', ml):
        ci.has_bounce_own = True
    if re.search(r'recover_pp|gain_pp\b|modify_pp\b|counter\s+pp\s*=\s*ctr:max_pp', ml):
        ci.has_pp_recover = True
    if re.search(r'gain_max_pp|modify_max_pp', ml):
        ci.has_pp_ramp = True
    if re.search(r'grant_extra_turn|extra_turn', ml) or (
        "return_to_deck self:hand" in ml and "counter pp = ctr:max_pp" in ml
    ):
        ci.has_extra_turn_or_pp_reset = True
    if re.search(r'win_match|mark_victory_card|victory_card', dl):
        ci.has_win_match = True

    if re.search(r'combo\(|ctr:combo|cards_played_this_turn', dl):
        ci.scaling_counters.add("combo")
    if ci.has_spellboost_trigger or "spellboost" in dl:
        ci.scaling_counters.add("spellboost")
    if re.search(r'necromancy\((\d+)\)|pay\s+shadow\((\d+)\)', dl):
        vals = [int(a or b) for a, b in re.findall(r'necromancy\((\d+)\)|pay\s+shadow\((\d+)\)', dl)]
        ci.uses_necromancy = max(vals)
        ci.scaling_counters.add("shadows")
    if re.search(r'gain_shadows\s+(\d+)', dl):
        ci.gains_shadows = sum(int(x) for x in re.findall(r'gain_shadows\s+(\d+)', dl))
    if re.search(r'earth_rite\((\d+)\)', dl):
        ci.uses_earth_rite = max(int(x) for x in re.findall(r'earth_rite\((\d+)\)', dl))
        ci.scaling_counters.add("earth_rite")
    if "overflow" in dl or ci.has_pp_ramp:
        ci.scaling_counters.add("ramp_overflow")
    if ci.has_fuse or ci.has_on_fuse:
        ci.scaling_counters.add("fuse")
    if re.search(r'buff\s+\$self[^\n]*(?:combo|cards_played|ctr:|counter)', dl):
        ci.scaling_counters.add("self_atk_scales")

    for m in re.finditer(r'deal\s+(\d+|x|\$?\w+)\s+damage\s+to\s+([^\n]+)', dl):
        amt_s, tgt = m.group(1), m.group(2)
        if "opponent:leader" in tgt or "opponent:all" in tgt or "+leader" in tgt or "any:all" in tgt:
            amt = int(amt_s) if amt_s.isdigit() else 3
            ci.face_burn_direct = max(ci.face_burn_direct, amt)
        elif "opponent:board" in tgt and ("all" in tgt or "random" in tgt):
            amt = int(amt_s) if amt_s.isdigit() else 3
            ci.aoe_clear_dmg = max(ci.aoe_clear_dmg, amt)

    if re.search(r'set_life|adjust_life[^\n]*opponent:leader|set\s+opponent:leader[^\n]*life', dl):
        ci.face_burn_direct = max(ci.face_burn_direct, 19)

    if re.search(r'\b(?:destroy|banish)\s+(?:opponent:board|any:board|\$selected)', ml):
        ci.has_hard_destroy_or_banish = True
        if re.search(r'\b(?:destroy|banish)\s+(?:opponent:board|any:board)[^\n]*all', ml):
            ci.aoe_clear_dmg = max(ci.aoe_clear_dmg, 99)

    for m in re.finditer(r'buff\s+self:board[^\n]*\+(\d+)/', ml):
        ci.board_wide_buff_atk = max(ci.board_wide_buff_atk, int(m.group(1)))

    for m in re.finditer(r'restore\s+(\d+)\s+life\s+to\s+self:leader|restore_life\s+(?:self:leader\s+)?(\d+)', dl):
        ci.heal_direct = max(ci.heal_direct, int(m.group(1) or m.group(2)))
    if "drain" in ci.keywords:
        ci.heal_direct = max(ci.heal_direct, max(1, ci.atk))

    for m in re.finditer(r'\bdraw\s+(\d+)', ml):
        ci.draw_amount += int(m.group(1))
    if re.search(r'\btutor\b', ml):
        ci.draw_amount = max(ci.draw_amount, 1)

    ci.total_bodies_produced = (1 if ci.kind == 1 else 0) + sum(cnt for cnt, _ in ci.summon_ids)


def compute_recursive_capabilities(cards: Dict[int, CardInfo]) -> None:
    """Recursively aggregate summoned tokens' burn, heal, and storm burst back to parent cards (zero card names!)."""
    for ci in cards.values():
        burn = ci.face_burn_direct
        heal = ci.heal_direct
        storm_burst = ci.atk if (ci.has_storm or ci.has_conditional_storm) else 0
        if ci.has_multi_attack and storm_burst > 0:
            storm_burst = (storm_burst + 3) * 2

        max_summon_per_id: Dict[int, int] = {}
        for cnt, tid in ci.summon_ids:
            max_summon_per_id[tid] = max(max_summon_per_id.get(tid, 0), cnt)

        destroyed_trait_atk_sum: Dict[str, int] = defaultdict(int)
        for tid, cnt in max_summon_per_id.items():
            tci = cards.get(tid)
            if not tci:
                continue
            burn += tci.face_burn_direct * cnt
            heal += tci.heal_direct * cnt
            for tr, dmg in ci.grants_burn_lw_traits.items():
                if tr in tci.traits:
                    burn += dmg * cnt
            token_gets_storm = (
                tci.has_storm
                or (tid in ci.storm_grant_card_ids)
                or any(tr in ci.storm_grant_traits for tr in tci.traits)
            )
            if token_gets_storm:
                if "sum:baseattack" in tci.dsl.lower():
                    bonus = sum(destroyed_trait_atk_sum[tr] for tr in tci.traits)
                    storm_burst += (tci.atk + bonus) * cnt
                else:
                    storm_burst += tci.atk * cnt
            for tr in tci.traits:
                destroyed_trait_atk_sum[tr] += tci.atk * cnt

        for tid, cnt in max_summon_per_id.items():
            tci = cards.get(tid)
            if tci and "sum:baseattack" in tci.dsl.lower():
                if any(tr in ci.storm_grant_traits for tr in tci.traits):
                    bonus = sum(destroyed_trait_atk_sum[tr] for tr in tci.traits) - tci.atk
                    storm_burst = max(storm_burst, (tci.atk + max(0, bonus) + 3) * cnt)

        if ci.has_reanimate and any(cards.get(tid) and cards[tid].cost <= 1 and cards[tid].face_burn_direct > 0 for tid in max_summon_per_id):
            burn += 4

        if ci.crest_resurrects_self_storm:
            storm_burst = max(storm_burst, ci.atk)

        ci.face_burn_recursive = burn
        ci.heal_recursive = heal
        ci.storm_burst_recursive = storm_burst
