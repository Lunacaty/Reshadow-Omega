# 27 · SVLab 规则与命令全量对照表

> 建档：2026-10-29
> 来源：`_re/recovered/core/rules_engine.gd`（2621 行）+ `core/play_restrictions.gd` + 各 client/*.gd
> 用途：**逐条对照我们的实现**，标出「已实现 / 部分 / 缺失」。

---

## 0. 总览

| 维度 | SVLab 数量 | 我们已实现 | 覆盖率 |
|---|---:|---:|---:|
| 效果操作（op） | 83 | 见下表 | — |
| 条件（condition） | 45 | 见下表 | — |
| 选择器字段（filter） | 52 | 见下表 | — |
| 命令（command） | 9 | 6 | 67% |
| 关键词（keyword） | 17 | 15 | 88% |

---

## 1. 命令体系（玩家可执行的操作）

| 命令 | 含义 | 我们的对应 | 状态 |
|---|---|---|---|
| `play` | 出牌（含 enhance/accelerate/crystallize 模式） | `MatchRunner.PlayFromHand` | ✅ |
| `attack` | 攻击 | `MatchRunner.Attack` | ✅ |
| `evolve` | 进化 / 超进化（level 1/2） | `Evolve` / `SuperEvolve` | ✅ |
| `activate` | 护符启动（Act） | `Activate` + 左上详细窗口 | ✅ |
| `fuse` | 融合 | `MatchRunner.Fuse` | ✅ |
| `end_turn` | 结束回合 | `EndTurn` | ✅ |
| `surrender` | 投降 | `ForceResult` | ✅ |
| `extra_pp` | 使用额外能量 | `UseExtraPlayPoint` | ✅ |
| `choose` | 应答选择（mulligan/scry/select） | `ISelector` / `IModeSelector` | 🟡 部分 |

---

## 2. 效果操作 83 项

### 2.1 伤害与回复（8）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `damage` | 造成伤害 | `DamageAction` | ✅ |
| `distribute_damage` | 分配伤害 | — | ❌ |
| `heal_full` | 回复到满 | `Verb.HealFull` | ✅ |
| `attack_impact` | 攻击冲击 | — | ❌ |
| `combat_resolve` | 交战结算 | `Attack` 内部 | 🟡 |
| `leader_damage_bonus` | 主战者伤害加成 | — | ❌ |
| `leader_damage_reduce` | 主战者伤害减免 | — | ❌ |
| `leader_damage_zero` | 主战者免疫伤害 | — | ❌ |

> 注：`heal`（普通回复）在 SVLab 里走 `_heal` 辅助而非 op，我们有 `HealAction` ✅

### 2.2 区域迁移（14）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `destroy` | 破坏 | `ZoneMoveAction(Destroy)` | ✅ |
| `discard` | 弃牌 | `ZoneMoveAction(Discard)` | ✅ |
| `summon` | 召唤 | `ZoneMoveAction(SummonCard)` | ✅ |
| `summon_deck` | 从牌库召唤 | — | ❌ |
| `summon_destroyed` | 召唤已破坏的 | `Reanimate` 部分 | 🟡 |
| `reanimate` | 亡者复活 | — | ❌ |
| `add_deck` | 加入牌库 | — | ❌ |
| `add_destroyed_hand` | 破坏的卡加入手牌 | — | ❌ |
| `return_hand` | 回手 | `ReturnCard` | ✅ |
| `return_deck` | 回牌库 | `UpdateDeck` | ✅ |
| `take_hand` | 拿对手手牌 | — | ❌ |
| `copy` | 复制卡 | — | ❌ |
| `copy_to_hand` | 复制到手牌 | — | ❌ |
| `copy_event` | 复制事件目标 | — | ❌ |
| `transform` | 变形 | `TransformAction` | ✅ |
| `replace_deck` | 替换牌库 | — | ❌ |
| `trim_deck` | 裁切牌库 | — | ❌ |
| `enter_card` | 直接入场 | `SummonCard` | ✅ |

### 2.3 抽牌与资源（9）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `draw` | 抽牌 | `DrawAction` | ✅ |
| `spellboost` | 法术增幅 | `CounterAction(SpellCharge)` | ✅ |
| `earth_rite` | 土之秘术 | `Preprocess(DestroyTribe)` | ✅ |
| `necromancy` | 死灵术 | `Preprocess(Necromance)` | ✅ |
| `sigil_add` | 增加土之秘印 | — | ❌ |
| `pp_cost` | PP 消耗 | `Preprocess(UsePp)` | ✅ |
| `spend_pp` | 消耗 PP | `UsePp` | ✅ |
| `resource` | 通用资源 | — | ❌ |
| `hand_limit` | 手牌上限 | 硬编码 9 | 🟡 |

### 2.4 属性修改（12）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `buff` | 加减身材 | `BuffAction` | ✅ |
| `set_attack` | 设定攻击 | `StatSet` | ✅ |
| `set_health` | 设定生命 | `StatSet` | ✅ |
| `set_leader_max_health` | 设定主战者上限 | `Verb.SetLeaderMaxLife` | ✅ |
| `swap_stats` | 攻守互换 | `Verb.SwapStats` | ✅ |
| `counter` | 计数器增减 | `CounterAction` | ✅ |
| `countdown` | 倒计时设定 | `Countdown` | ✅ |
| `cost_add` | 加费 | `CostChangeAction` | ✅ |
| `cost_set` | 设费 | `CostChangeAction` | ✅ |
| `cost_half` | 费用减半 | — | ❌ |
| `evolve` | 进化（非支付） | `EvolveAction` | ✅ |
| `keyword` | 给予关键词 | `KeywordAction` | ✅ |
| `remove_keyword` | 移除关键词 | — | ❌ |
| `silence` | 沉默 | `Verb.Silence` | ✅ |

### 2.5 关键词与触发（7）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `grant_trigger` | 赋予触发 | — | ❌ |
| `remove_last_words` | 移除谢幕曲 | — | ❌ |
| `random_keywords` | 随机关键词 | — | ❌ |
| `random_unused` | 未使用的随机 | — | ❌ |
| `attack_limit` | 攻击次数上限 | `EntityTag.AttackLimit` | ✅ |
| `attack_finish` | 攻击结束触发 | — | ❌ |
| `run_fanfare` | 重跑入场曲 | — | ❌ |

### 2.6 选择与流程（11）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `select_target` | 选择目标 | `TargetSpec` | ✅ |
| `choose` | 抉择 | `ChooseNode`/`SelectModesAction` | ✅ |
| `conditional` | 条件分支 | `IfNode` | ✅ |
| `sequence` | 序列 | `SequenceNode` | ✅ |
| `repeat` | 重复 | `RepeatNode` | ✅ |
| `random_choice` | 随机选择 | `ChooseNode(Random)` | ✅ |
| `set_chosen` | 设定选中 | `ValueOp.History` | 🟡 |
| `with_target` | 带目标 | `TargetSpec` | ✅ |
| `mode_count_add` | 抉择数量+ | — | ❌ |
| `mode_count` | 抉择数量 | `SelectModesAction.Count` | ✅ |
| `checkpoint` | 检查点（回滚） | `GameSnapshot` | ✅ |

### 2.7 揭示与情报（5）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `reveal` | 揭示 | `Verb.Reveal` | ✅ |
| `reveal_deck` | 揭示牌库 | — | ❌ |
| `reveal_one` | 揭示一张 | — | ❌ |
| `scry` | 占卜 | `Verb.Scry` | ✅ |
| `clue_change` | 线索变更 | — | ❌ |

### 2.8 胜负与特殊（4）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `special_victory` | 特殊胜利 | `Verb.SpecialWin` | ✅ |
| `invoke` | 直接发动 | `InvokeSkillAction` | ✅ |
| `milestone_invoke` | 里程碑发动 | — | ❌ |
| `next_turn` / `begin_turn` | 回合控制 | `MatchRunner` | ✅ |
| `extra_turn` | 额外回合 | — | ❌ |
| `play_lock` | 禁止出牌 | `CantPlay` | ✅ |
| `expire_turn_effects` | 过期回合效果 | `RestoreTags` | 🟡 |

### 2.9 信仰与纹章（3）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `faith_change` | 信仰变化 | `Wb/Faith` | ✅ |
| `faith_split` | 信仰分配 | — | ❌ |
| `union_bonus_add` | 连携加成 | `CounterAction(UnionBurst)` | ✅ |

### 2.10 其他（4）

| op | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `nightfall` | 夜幕值 | — | ❌ |
| `random_choice` | 随机 | ✅ | ✅ |
| `filter` 相关 | — | `Predicate` | ✅ |

---

## 3. 条件 45 项

| 条件 | 含义 | 我们的 | 状态 |
|---|---|---|---|
| `board_has` | 场上有 X | `Predicate.OfType` | ✅ |
| `count_at_least` / `count_at_most` | 数量比较 | `Predicate.Stat` | ✅ |
| `cost_groups` / `cost_in` | 费用分组 | `Predicate.CostIn` | ✅ |
| `hand_cost_group_at_least` | 手牌费用分组 | — | ❌ |
| `hand_top_cost_greater` | 手牌最高费 | — | ❌ |
| `deck_no_duplicates` | 牌库无重复 | — | ❌ |
| `awakening` | 觉醒（PP≥7） | `Predicate.Stat(MaxPlayPoint)` | ✅ |
| `both_max_pp_at_least` | 双方 PP 上限 | — | ❌ |
| `faith_above` / `faith_equals` | 信仰比较 | `Wb/Faith` | ✅ |
| `emblem_count` / `emblem_limit` | 纹章数量 | `CrestCount` | ✅ |
| `fused_count` / `fused_cost` / `fused_kinds` | 融合相关 | — | ❌ |
| `evolution_unlocked` | 进化解锁 | `IsEvolveUnlocked` | ✅ |
| `attacked_leader_last_turn` | 上回合打过脸 | — | ❌ |
| `event_stat_change` | 事件属性变化 | `ValueOp.History` | 🟡 |
| `chosen_matches` | 选中者匹配 | — | ❌ |
| `health_compare` | 生命比较 | `Predicate.Stat(Life)` | ✅ |
| `leader_health_above` / `at_most` | 主战者血量 | `Predicate.Stat` | ✅ |
| `source_attack_above` | 源攻击力 | `Predicate.Stat(Attack)` | ✅ |
| `source_spellboost_at_least` | 源法术增幅 | `Predicate.Stat(SpellCharge)` | ✅ |
| `tribes` / `tribe_found` | 种族 | `Predicate.Tribe` | ✅ |
| `has_ability` / `has_trigger` | 有能力/触发 | — | ❌ |
| `has_countdown` | 有倒计时 | `Predicate.HasCountdown` | ✅ |
| `is_injured` | 受伤 | `Predicate.Stat(Life < MaxLife)` | ✅ |
| `silenced` | 被沉默 | — | ❌ |
| `zone` | 区域 | `TargetSpec.Zone` | ✅ |

---

## 4. 关键词 17 项

| 关键词 | 含义 | 我们的（EntityTag） | 状态 |
|---|---|---|---|
| `ward` | 守护 | `Guard` | ✅ |
| `rush` | 突进 | `Rush` | ✅ |
| `storm` | 疾走 | `Storm` | ✅ |
| `bane` | 必杀 | `Killer` | ✅ |
| `drain` | 吸血 | `Drain` | ✅ |
| `ambush` | 潜伏 | `Ambush` | ✅ |
| `aura` | 光环（不可指定） | `Aura` | ✅ |
| `intimidate` | 威压（不可被攻击） | `Intimidate` | ✅ |
| `barrier` | 屏障（免一次伤害） | `Barrier` | ✅ |
| `cannot_attack` | 不能攻击 | `CantAttack` | ✅ |
| `cannot_attack_leader` | 不能打脸 | `CantAttackLeader` | ✅ |
| `cannot_destroy` | 不可破坏 | `CannotDestroy` | ✅ |
| `cannot_ep_evolve` | 不可进化 | — | ❌ |
| `cannot_sep_evolve` | 不可超进化 | — | ❌ |
| `damage_immune` | 免伤 | `Protected` | 🟡 |
| `ignore_ward` | 无视守护 | `IgnoreGuard` | ✅ |

---

## 5. 优先级

按「影响可玩性」排序，先做这几项：

### P0（会直接卡住对局）
1. `activate`（Act 启动）的 UI 入口
2. `fuse`（融合）全流程
3. `barrier` / `cannot_destroy` / `aura` 在伤害与目标选择里生效

### P1（常见卡依赖）
4. `reveal` / `scry`（揭示与占卜）
5. `random_keywords` / `grant_trigger`
6. `summon_deck` / `reanimate` / `add_deck`
7. `silence` / `remove_keyword`
8. `distribute_damage` / `heal_full`

### P2（稀有但影响正确性）
9. `leader_damage_bonus/reduce/zero`
10. `set_leader_max_health` / `swap_stats`
11. `cost_half` / `extra_turn` / `play_lock`
12. `nightfall` / `clue_change` / `milestone_invoke`

---

## 6. 对照方法

每次实现一项时：
1. 在本文档对应行把状态改成 ✅ 并注明实现位置；
2. 在 `KernelV2/Runtime/ActionQueue.cs` 加对应的 `Execute*` 分派；
3. 补一条 `Battle2FuncSmoke` 或 `Ui2PlaySmoke` 断言；
4. `dotnet build` 0 error + 全量冒烟通过。
