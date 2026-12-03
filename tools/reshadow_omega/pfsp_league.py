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
    elo: float = 1500.0
    added_step: int = 0
    strata: dict = field(default_factory=dict)

    @property
    def win_rate(self) -> float:
        if self.games <= 0:
            return 0.5
        return max(0.0, min(1.0, self.score_sum / self.games))


class PfspLeague:
    def __init__(self, power: float = 2.0, min_prob_floor: float = 0.05, max_historical: int = 24):
        self.power = float(power)
        self.min_prob_floor = float(min_prob_floor)
        self.max_historical = int(max_historical)
        self.opponents: Dict[str, LeagueOpponent] = {}

    def register(self, opponent_id: str, checkpoint_path: str, role: str = "historical", step: int = 0):
        if opponent_id in self.opponents:
            self.opponents[opponent_id].checkpoint_path = checkpoint_path
            self.opponents[opponent_id].role = role
            return
        self.opponents[opponent_id] = LeagueOpponent(
            opponent_id=opponent_id,
            checkpoint_path=checkpoint_path,
            role=role,
            added_step=step,
        )
        self._prune_historical()

    def _prune_historical(self):
        hist = [op for op in self.opponents.values() if op.role == "historical"]
        if len(hist) <= self.max_historical:
            return
        # 235.md P0 修复：新注册对手 (games < 4) 享有保护期，优先淘汰已充分对局且主模型胜率最高（最容易打）的旧对手
        hist.sort(key=lambda op: (1 if op.games >= 4 else 0, op.win_rate, -op.added_step), reverse=True)
        for drop in hist[: len(hist) - self.max_historical]:
            self.opponents.pop(drop.opponent_id, None)

    def record_result(self, opponent_id: str, main_agent_score: float, games: int = 1, ema_alpha: float = 0.1):
        op = self.opponents.get(opponent_id)
        if op is None:
            return
        n_games = int(games)
        if n_games <= 0:
            return
        score = max(0.0, min(1.0, float(main_agent_score)))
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

        # 同步更新 Elo 评分（以主模型当前基准 1500 为参照）
        expected_main = 1.0 / (1.0 + 10.0 ** ((op.elo - 1500.0) / 400.0))
        k_eff = 16.0 * min(1.0, max(1, int(games)) / 10.0)
        op.elo = float(op.elo - k_eff * (score - expected_main))

    def record_match_panel(self, match_evidence, opponent_ids):
        """Update PFSP only with valid fresh games, with evidence keyed by policy and matchup."""
        learner = match_evidence["learner"]
        panel = {}
        for match in match_evidence["matches"]:
            slot = match["opponentSlot"] - 1
            winner = match["winner"]
            if match["resumed"] or winner not in (-2, 0, 1) or not 0 <= slot < len(opponent_ids):
                continue
            opponent_id = opponent_ids[slot]
            opponent = self.opponents[opponent_id]
            first = match["learnerSeat"] == match["firstSeat"]
            key = json.dumps([match["learnerClan"], match["opponentClan"], first], ensure_ascii=False)
            version = opponent.strata.setdefault(learner, {})
            counts = version.setdefault(key, [0, 0, 0])
            outcome = 1 if winner == -2 else 0 if winner == match["learnerSeat"] else 2
            counts[outcome] += 1
            scores = panel.setdefault(opponent_id, [])
            scores.append((1., .5, 0.)[outcome])
        for opponent_id, scores in panel.items():
            self.record_result(opponent_id, sum(scores) / len(scores), len(scores))

    def sampling_probabilities(self) -> Dict[str, float]:
        if not self.opponents:
            return {}
        raw: Dict[str, float] = {}
        for oid, op in self.opponents.items():
            # 胜率越低（越难打的对手）权重越高
            recent = next(reversed(op.strata.values()), {})
            if recent:
                hardness = [((loss + .5 * draw + 1) / (win + draw + loss + 2)) ** self.power
                            for win, draw, loss in recent.values()]
                hard = .5 * (1. - op.win_rate) ** self.power + .5 * sum(hardness) / len(hardness)
            else:
                hard = (1.0 - op.win_rate) ** self.power
            role_bonus = 1.5 if op.role in ("latest", "ema") else 1.0
            raw[oid] = max(self.min_prob_floor, hard * role_bonus)
        total = sum(raw.values())
        return {oid: w / total for oid, w in raw.items()}

    def sample_opponents(self, k: int, seed: Optional[int] = None, reserved_roles: Sequence[str] = ()) -> List[LeagueOpponent]:
        probs = self.sampling_probabilities()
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
        )
        for item in data.get("opponents", []):
            op = LeagueOpponent(**item)
            league.opponents[op.opponent_id] = op
        return league
