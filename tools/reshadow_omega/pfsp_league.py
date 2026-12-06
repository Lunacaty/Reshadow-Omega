"""
PFSP（Prioritized Fictitious Self-Play）优先虚拟自博弈对手池管理：
  - 维护最新权重、EMA 权重与历史各代强手快照；
  - 按当前主智能体对各对手的近期胜率计算采样优先级 P(i) ∝ (1 - win_rate_i)^p + floor；
  - 防止 7 职业非传递生态中的周期遗忘（例如学了控制后忘记如何打快攻/组合技）。
"""

from __future__ import annotations

import json
import math
import os
import random
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Sequence


@dataclass
class LeagueOpponent:
    opponent_id: str
    checkpoint_path: str
    role: str = "historical"  # latest | ema | historical | specialist
    games: int = 0
    score_sum: float = 0.0
    added_step: int = 0
    strata: dict = field(default_factory=dict)
    prior_games: int = 0
    prior_score: float = 0.0
    last_played_step: int = 0

    @property
    def win_rate(self) -> float:
        if self.games <= 0:
            return 0.5
        return max(0.0, min(1.0, self.score_sum / self.games))


class PfspLeague:
    def __init__(self, power: float = 2.0, min_prob_floor: float = 0.05, max_historical: int = 24,
                 max_specialists: int = 6):
        self.power = float(power)
        self.min_prob_floor = float(min_prob_floor)
        if not 0 <= self.min_prob_floor <= 1:
            raise ValueError("PFSP uniform mixture must be in [0, 1]")
        self.max_historical = int(max_historical)
        self.max_specialists = int(max_specialists)
        if min(self.max_historical, self.max_specialists) < 0:
            raise ValueError("PFSP role caps must be nonnegative")
        self.opponents: Dict[str, LeagueOpponent] = {}
        self.league_step: int = 0

    def register(
        self,
        opponent_id: str,
        checkpoint_path: str,
        role: str = "historical",
        step: int = 0,
        prior_main_score: Optional[float] = None,
        prior_games: int = 0,
    ):
        eff_step = int(step) if int(step) > 0 else self.league_step
        self.league_step = max(self.league_step, eff_step)
        existing = self.opponents.get(opponent_id)
        same_path = (
            existing is not None
            and os.path.normcase(os.path.abspath(existing.checkpoint_path))
            == os.path.normcase(os.path.abspath(checkpoint_path))
        )
        if existing is not None and same_path:
            existing.checkpoint_path = checkpoint_path
            existing.role = role
            if prior_main_score is not None and int(prior_games) > 0 and existing.games == 0 and not existing.strata:
                self.record_result(opponent_id, prior_main_score, games=int(prior_games))
            self._prune_role(role)
            return
        self.opponents[opponent_id] = LeagueOpponent(
            opponent_id=opponent_id,
            checkpoint_path=checkpoint_path,
            role=role,
            added_step=eff_step,
            last_played_step=eff_step,
        )
        if prior_main_score is not None and int(prior_games) > 0:
            self.record_result(opponent_id, prior_main_score, games=int(prior_games))
        self._prune_role(role)

    def _prune_role(self, role):
        cap = {"historical": self.max_historical, "specialist": self.max_specialists}.get(role)
        if cap is None:
            return
        candidates = [op for op in self.opponents.values() if op.role == role]
        # 235.md P0 修复：新注册对手 (games < 4) 享有保护期，优先淘汰已充分对局且主模型胜率最高（最容易打）的旧对手
        candidates.sort(key=lambda op: (op.games >= 4, op.win_rate, -op.added_step), reverse=True)
        for drop in candidates[:max(0, len(candidates) - cap)]:
            self.opponents.pop(drop.opponent_id, None)

    def record_result(self, opponent_id: str, main_agent_score: float, games: int = 1, ema_alpha: float = 0.1):
        op = self.opponents.get(opponent_id)
        if op is None:
            return
        n_games = int(games)
        if n_games <= 0:
            return
        score = max(0.0, min(1.0, float(main_agent_score)))
        if op.games == 0 and not op.strata:
            op.prior_games = int(n_games)
            op.prior_score = float(score) * int(n_games)
        # 先保留当前窗口内精确均值，再更新局数，避免分母先 +1 导致旧均值被稀释
        if op.games < 20:
            exact_take = min(n_games, 20 - op.games)
            op.score_sum += score * exact_take
            op.games += exact_take
            n_games -= exact_take
        if n_games > 0:
            prev_wr = op.win_rate
            eff_alpha = 1.0 - (1.0 - float(ema_alpha)) ** n_games
            nxt = (1.0 - eff_alpha) * prev_wr + eff_alpha * score
            op.games += n_games
            op.score_sum = nxt * op.games
        op.last_played_step = self.league_step


    def record_match_panel(self, match_evidence, opponent_ids):
        """Update PFSP only with valid fresh games, with evidence keyed by policy and matchup."""
        learner = match_evidence["learner"]
        # 265.md P0-1：支持完整槽位表（含多个 None 自博弈槽，如 [None, None, "iter0"]）与旧版不含自博弈槽的列表
        has_explicit_slots = any(oid is None for oid in opponent_ids)
        panel = {}
        for match in match_evidence["matches"]:
            raw_slot = match["opponentSlot"]
            winner = match["winner"]
            if match["resumed"] or winner not in (-2, 0, 1):
                continue
            if has_explicit_slots:
                if not 0 <= raw_slot < len(opponent_ids):
                    continue
                opponent_id = opponent_ids[raw_slot]
                if opponent_id is None:
                    continue
            else:
                slot = raw_slot - 1
                if not 0 <= slot < len(opponent_ids):
                    continue
                opponent_id = opponent_ids[slot]
            opponent = self.opponents.get(opponent_id)
            if opponent is None:
                continue
            first = match["learnerSeat"] == match["firstSeat"]
            key = json.dumps([match["learnerClan"], match["opponentClan"], first], ensure_ascii=False)
            version = opponent.strata.pop(learner, {})
            opponent.strata[learner] = version
            counts = version.setdefault(key, [0, 0, 0])
            outcome = 1 if winner == -2 else 0 if winner == match["learnerSeat"] else 2
            counts[outcome] += 1
            panel[opponent_id] = True
        if panel:
            self.league_step += 1
        for opponent_id in panel:
            # Sliding window: retain only the most recent 3 learner generations per opponent
            strata = self.opponents[opponent_id].strata
            while len(strata) > 3:
                oldest = next(iter(strata))
                del strata[oldest]
            profile = self.opponents[opponent_id]
            profile.last_played_step = self.league_step
            wins, draws, losses = (sum(outcome[i] for generation in strata.values() for outcome in generation.values())
                                   for i in range(3))
            fresh_games = wins + draws + losses
            fresh_score = wins + 0.5 * draws
            # Preserve prior evaluation stats (e.g. 64-game Exploiter eval) until fresh games accumulate.
            if profile.prior_games > 0 and fresh_games < 16:
                prior_w = min(profile.prior_games, 16 - fresh_games)
                prior_rate = profile.prior_score / max(1, profile.prior_games)
                profile.games = fresh_games + prior_w
                profile.score_sum = fresh_score + prior_rate * prior_w
            else:
                profile.games = fresh_games
                profile.score_sum = fresh_score

    def sampling_probabilities(self) -> Dict[str, float]:
        if not self.opponents:
            return {}
        raw: Dict[str, float] = {}
        for oid, op in self.opponents.items():
            # 胜率越低（越难打的对手）权重越高
            wins = draws = losses = 0
            for generation in list(op.strata.values())[-3:]:
                for win, draw, loss in generation.values():
                    wins += win
                    draws += draw
                    losses += loss
            games = wins + draws + losses
            age = max(0, self.league_step - int(op.last_played_step))
            if games and op.prior_games > 0 and games < 16:
                prior_w = min(op.prior_games, 16 - games)
                prior_loss = (1.0 - op.prior_score / max(1, op.prior_games)) * prior_w
                difficulty = (losses + 0.5 * draws + prior_loss + 1.0) / (games + prior_w + 2.0)
            elif games:
                difficulty = (losses + 0.5 * draws + 1.0) / (games + 2.0)
            else:
                eff_games = min(op.games, 20)
                difficulty = ((1.0 - op.win_rate) * eff_games + 1.0) / (eff_games + 2.0)
            # 262.md P1-2：仅对已打爆的简单对手（win_rate > 0.65，即 difficulty < 0.35）衰减采样权；
            # 对难缠/不确定老对手不压低 50%，改为温和 UCB 探索保底，杜绝非传递克制下的遗忘盲区（绝不退回 256 胜率衰减）
            if difficulty < 0.35:
                freshness = max(0.50, math.exp(-age / 48.0)) if age > 0 else 1.0
            else:
                freshness = min(1.25, 1.0 + 0.005 * age) if age > 0 else 1.0
            raw[oid] = (difficulty ** self.power) * freshness
        total = sum(raw.values())
        floor = self.min_prob_floor / len(raw)
        return {oid: (1.0 - self.min_prob_floor) * w / total + floor for oid, w in raw.items()}

    def opponent_conditional_matchup_weights(self, opponent_id: str, include_seat: bool = True) -> List[dict]:
        """Compute opponent-conditioned matchup (and optional first/second seat) sampling weights."""
        if opponent_id not in self.opponents:
            return []
        opponent = self.opponents[opponent_id]
        recent = [entry for generation in list(opponent.strata.values())[-3:] for entry in generation.items()]
        counts: Dict[tuple, List[int]] = {}
        for stratum, outcomes in recent:
            learner, opp_clan, first = json.loads(stratum)
            if not learner or not opp_clan:
                continue
            key = (learner, opp_clan, bool(first)) if include_seat else tuple(sorted((learner, opp_clan)))
            agg = counts.setdefault(key, [0, 0, 0])
            for i, value in enumerate(outcomes):
                agg[i] += int(value)
        # 264.md §3.2.4：层级贝叶斯收缩（prior_n=8），将稀疏 (learner, opp_clan, first) 向对阵对与全局对手胜率收缩，抑制 1-3 局噪声抖动
        global_loss_rate = float(max(0.05, min(0.95, 1.0 - opponent.win_rate)))
        pair_counts: Dict[tuple, List[int]] = {}
        for key, outcomes in counts.items():
            pkey = (key[0], key[1]) if include_seat else key
            pagg = pair_counts.setdefault(pkey, [0, 0, 0])
            for i in range(3):
                pagg[i] += outcomes[i]
        prior_pair = 8.0
        prior_seat = 8.0
        result = []
        for key, (win, draw, loss) in sorted(counts.items()):
            total = win + draw + loss
            pkey = (key[0], key[1]) if include_seat else key
            pw, pd, pl = pair_counts[pkey]
            ptotal = pw + pd + pl
            pair_loss_rate = (pl + 0.5 * pd + prior_pair * global_loss_rate) / (ptotal + prior_pair)
            if include_seat:
                shrunk_loss_rate = (loss + 0.5 * draw + prior_seat * pair_loss_rate) / (total + prior_seat)
            else:
                shrunk_loss_rate = pair_loss_rate
            weight = max(0.1, min(2.0, 2.0 * shrunk_loss_rate))
            if include_seat:
                learner, opp_clan, first = key
                result.append({
                    "opponentId": opponent_id, "clanA": learner, "clanB": opp_clan,
                    "first": first, "games": total, "weight": weight,
                })
            else:
                a, b = key
                result.append({
                    "opponentId": opponent_id, "clanA": a, "clanB": b,
                    "games": total, "weight": weight,
                })
        return result

    def weakest_strata_for(self, opponent_id: str, top_k: int = 5) -> List[dict]:
        """Return the hardest (lowest win-rate) strata against a specific opponent."""
        weights = self.opponent_conditional_matchup_weights(opponent_id, include_seat=True)
        weights.sort(key=lambda item: (-item["weight"], -item["games"]))
        return weights[:max(0, int(top_k))]

    def sample_opponents(self, k: int, seed: Optional[int] = None, reserved_roles: Sequence[str] = (),
                         exclude_rnet: Optional[str] = None) -> List[LeagueOpponent]:
        probs = self.sampling_probabilities()
        if exclude_rnet:
            excl_norm = os.path.normcase(os.path.abspath(exclude_rnet))
            probs = {oid: w for oid, w in probs.items()
                     if os.path.normcase(os.path.abspath(self.opponents[oid].checkpoint_path)) != excl_norm}
        if not probs or k <= 0:
            return []
        rng = random.Random(seed)
        # 232.md 维度5 修复：加权无放回采样，避免同轮重复抽中同一对手并重复记分
        pool_ids = list(probs.keys())
        pool_w = [probs[i] for i in pool_ids]
        take = min(int(k), len(pool_ids))
        chosen: List[str] = []
        for role in reserved_roles:
            if len(chosen) == take:
                break
            eligible = [i for i, key in enumerate(pool_ids) if self.opponents[key].role == role]
            if eligible:
                idx = rng.choices(eligible, weights=[pool_w[i] for i in eligible], k=1)[0]
                chosen.append(pool_ids.pop(idx))
                pool_w.pop(idx)
        for _ in range(take - len(chosen)):
            total_w = sum(pool_w)
            if total_w <= 0.0:
                idx = rng.randrange(len(pool_ids))
            else:
                r = rng.random() * total_w
                acc = 0.0
                idx = len(pool_ids) - 1
                for j, w in enumerate(pool_w):
                    acc += w
                    if acc >= r:
                        idx = j
                        break
            chosen.append(pool_ids.pop(idx))
            pool_w.pop(idx)
        return [self.opponents[i] for i in chosen]

    def save(self, path: str):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        payload = {
            "power": self.power,
            "min_prob_floor": self.min_prob_floor,
            "max_historical": self.max_historical,
            "max_specialists": self.max_specialists,
            "league_step": self.league_step,
            "opponents": [asdict(op) for op in self.opponents.values()],
        }
        tmp_path = path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)

    @classmethod
    def load(cls, path: str) -> "PfspLeague":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        league = cls(
            power=data.get("power", 2.0),
            min_prob_floor=data.get("min_prob_floor", 0.05),
            max_historical=data.get("max_historical", 24),
            max_specialists=data.get("max_specialists", 6),
        )
        league.league_step = int(data.get("league_step", 0))
        for item in data.get("opponents", []):
            op = LeagueOpponent(**{key: value for key, value in item.items() if key != "elo"})
            league.opponents[op.opponent_id] = op
        for role in ("historical", "specialist"):
            league._prune_role(role)
        return league
