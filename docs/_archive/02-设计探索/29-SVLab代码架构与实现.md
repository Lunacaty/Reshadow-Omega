# 29 · SVLab 代码架构与实现方式

> 建档：2026-10-29
> 来源：逐行阅读 `_re/recovered/core/rules_engine.gd`（2621 行）+ client/*.gd
> 定位：**它怎么用代码实现规则**（工程视角）。规则本身见 `docs/28`。

---

## 第一章 · 整体架构

### 1.1 分层

```
┌─────────────────────────────────────────┐
│ client/battle_view.gd     战斗界面渲染     │
│ client/battle_chooser.gd  选择弹窗        │
│ client/card_*             卡牌控件        │
└──────────────┬──────────────────────────┘
               │ submit(command) / view_for(player)
┌──────────────▼──────────────────────────┐
│ core/rules_engine.gd      唯一规则权威     │
│   state: Dictionary     纯数据，可序列化   │
│   submit/_validate/_apply_command        │
└──────────────┬──────────────────────────┘
               │
┌──────────────▼──────────────────────────┐
│ content/cards.gd          卡定义表        │
│   definitions(): { id → {effects…} }    │
└─────────────────────────────────────────┘
```

### 1.2 核心设计原则

| 原则 | 实现方式 |
|---|---|
| **单向数据流** | UI 只发命令，引擎只回视图；UI 不直接改 state |
| **状态可序列化** | `state` 是纯 Dictionary，`save_json/restore_json` 直接存取 |
| **命令即事务** | 每个命令先校验、再执行、失败不改状态 |
| **版本号防并发** | `state.revision` 每次操作 +1 |
| **效果后置结算** | 命令只入队，`_drain()` 统一推进 |

---

## 第二章 · 状态结构（state）

```gdscript
state = {
  version, content_hash,        // 版本与卡池指纹
  rules: { board_limit, hand_limit, emblem_limit, initial_hand,
           mulligan, evolution_profile, evolution_counts_as_buff,
           simultaneous_lethal },
  rng:        int,              // 线性同余随机数种子
  revision:   int,              // 每次操作 +1
  turn:       int,              // 全局回合数
  active:     int,              // 当前行动方 (0/1)

  next_id:      int,            // 实体 id 分配器
  next_context: int,            // 效果上下文 id
  next_choice:  int,            // 选择 id

  entities:  { id → 实体 },      // 所有实体（不分区域）
  players:   [ playstate×2 ],
  frames:    [ ],               // 效果栈
  triggers:  [ ],               // 触发队列
  contexts:  { id → 上下文 },
  pending:   { },               // 待玩家选择
  events:    [ ],               // 事件流（给 UI 做演出）
  receipts:  { },               // 命令回执（去重）
  trigger_marks: { },           // 触发去重标记
  winner:    int,               // -1 未结束 / 0 / 1 / 2 平局
  opening:   { },               // 换牌阶段状态
}
```

### 2.1 玩家状态（playstate）

```gdscript
{
  health, max_health, damage_taken_bonus,
  pp, max_pp, extra_pp_used, extra_pp_first_turn, extra_pp_active,
  ep, sep,                       // 进化点 / 超进化点
  turns,                         // 自己的第几个回合
  manual_evolved,                // 本回合是否手动进化过
  hand: [], deck: [], board: [], emblems: [],
  grave: [], destroyed: [], banished: [],
  cemetery:   int,               // 墓地计数
  counters:   { },               // combo / attacks / spellboost …
}
```

### 2.2 实体（entity）

```gdscript
{
  id, definition,      // 定义 id
  owner, zone,         // 归属与区域
  kind,                // follower / amulet / spell / emblem / faith
  cost, base_cost,
  attack, base_attack, health, base_health,
  countdown,
  keywords: { },       // 集合：ward / rush / storm …
  tags:     { },       // earth_sigil 等
  evolution,           // 0 未进化 / 1 进化 / 2 超进化
  attacks_used, attack_limit,
  entered_turn, entry_serial,   // 入场回合与序号
  silenced, last_words_disabled,
  extra_triggers: [],
  fused_turn, fused_materials,
  activated_turn,
  no_destroy, has_boost_text,
}
```

**关键字段 `entry_serial`**：每次实体进场 +1。触发器的「live」策略用它判断
「这个实体还是不是当初那个」—— 防止「同一个 id 被复用」导致的误触发。

---

## 第三章 · 命令处理流程

### 3.1 三段式

```gdscript
func submit(command) -> Dictionary:
    var err = _validate(command)     // 1. 校验（纯函数，不改状态）
    if err != "": return { ok: false, error: err }

    var backup = state.duplicate(true)   // 2. 快照
    _apply_command(command)              // 3. 执行
    if not settle():                     // 4. 推进效果栈
        state = backup                   //    失败 → 整体回滚
        return { ok: false, error: fault }
    return { ok: true }
```

**这是「事务式命令」**：任何一步出错，整个命令回滚，状态与执行前完全一致。

### 3.2 校验顺序（`_validate`）

```
1. revision 是否匹配          → "局面版本已过期"
2. surrender 特判
3. 是否是当前行动方           → "不是你的回合"
4. 对局是否已结束
5. 有 pending 时只接受 choose
6. 按 action 分派到各自的校验：
   play   → 卡在手牌 / 有合法出牌方式 / 场不满 / 目标足
   attack → attack_targets 包含目标
   evolve → can_evolve
   activate → can_activate
   fuse   → fusion_options 包含全部材料
```

### 3.3 回执去重（receipts）

每个命令带唯一 id，处理结果存入 `receipts`。
重复提交同一 id 直接返回缓存结果 —— **幂等**。

---

## 第四章 · 效果栈（核心机制）

### 4.1 三个数据结构

```
frames    —— 待执行的效果（FIFO 队列）
triggers  —— 待触发的监听（等 frames 空了才转成 frames）
contexts  —— 每次效果结算的上下文
```

### 4.2 主循环（_drain）

```gdscript
while pending 为空 且 (frames 非空 或 triggers 非空) 且 未分胜负:
    if frames 空: _flush_triggers_to_frames()   // 触发转效果
    frame = frames.pop_front()
    if frame 是 start_trigger:
        检查触发源还活着（live 策略校验 zone + entry_serial）
        用快照建立新上下文，把触发的效果压栈
        continue
    context = contexts[frame.context]
    for module in replacements:            // 替换效果（如「伤害减半」）
        effect = module.handler(effect, context)
    if effect_handlers 有该 op: 调注册的处理器
    else: _apply_effect(effect, context)   // 内置 83 种 op
```

### 4.3 上下文与指代消解

```gdscript
contexts[id] = {
  player,                        // 发起方
  source,                        // 来源卡 id
  source_snapshot,               // 来源卡的**快照**
  event,                         // 触发事件
  revealed,                      // 本次揭示的卡
  chosen,                        // 本次选中的卡
}
```

**这是 Bloodymoon 想做没做成的「效果处理前后文」**：
- 效果里说「它」→ 查 `context.event.target`
- 效果里说「这张卡」→ 查 `context.source_snapshot`
- 效果里说「选中的」→ 查 `context.chosen`

用快照而非实体引用，是因为**卡可能已经离场**（谢幕曲场景）。

### 4.4 护栏

```gdscript
if steps > 2000:
    fault = "触发链超过 2000 步，命令已回滚"
    break
```

防止死循环触发（A 触发 B、B 又触发 A）。

---

## 第五章 · 触发器机制

### 5.1 触发器的两种策略

| 策略 | 校验方式 | 用于 |
|---|---|---|
| `live` | 卡仍在合法区域 **且** entry_serial 未变 | 场上随从的持续监听 |
| `last_known` | 不校验，直接用快照 | 谢幕曲（卡已死） |

### 5.2 注册方式

```gdscript
func _grant_trigger(entity, trigger, stackable, expires):
    if not stackable 且 已有同名同源触发: return
    entity.extra_triggers.append({ event, effects, expires })
```

效果 `grant_trigger` 就是往实体的 `extra_triggers` 里塞一条。

### 5.3 过期

`_expire_keywords(player, phase)` / `_expire_turn_effects(player)`
在回合开始/结束时清理带 `expires` 标记的触发与关键词。

---

## 第六章 · 选择系统

### 6.1 pending 结构

```gdscript
state.pending = {
  id,          // 选择 id（客户端回传）
  kind,        // mulligan / scry / select
  player,      // 谁要选
  options,     // 候选（实体 id 或选项下标）
  count,       // 要选几个
  context_id,  // 关联的效果上下文
  inspected_cards,  // scry 专用：看到的牌
}
```

### 6.2 阻塞语义

```
只要 pending 非空：
  · _drain 停止推进
  · 除 choose 外的所有命令被拒
```

**这保证了效果结算的原子性** —— 效果中途要玩家选，整个流程挂起，
选完再继续。不会出现「效果执行了一半」的状态。

### 6.3 scry 的特殊校验

```gdscript
占卜必须提供完整的「牌库顶顺序 + 牌库底顺序」
且不能遗漏或增加卡牌，不能重复
```

---

## 第七章 · 选择器与匹配器

### 7.1 `_select`（选目标）

```gdscript
func _select(effect, context) -> Array:
    候选 = 按 filter 遍历各区域
    filter 字段（52 个）：
      zone / owner / kind / definition / tribes
      cost_min / cost_max / attack_min / health_max
      has_ability / has_trigger / has_last_words
      keyword / keywords / tags
      injured / silenced / has_countdown
      ...
    按 selection 模式处理：
      all / random / choose / first / last / distinct
```

### 7.2 `_matches`（单个实体是否匹配）

逐字段与 (`and`) / 或 (`or`) / 排除 (`not`) 组合。
**没有隐式默认** —— 所有字段都是显式声明的。

### 7.3 优先目标（ability_priority_targets）

有些效果要求「优先指向某个目标」（如守护随从不能被绕过）。
`bypass_redirect` 标志用于跳过这层重定向。

---

## 第八章 · 事件流与视图

### 8.1 双层输出

```gdscript
view_for(player)      → 该玩家能看到的状态（隐藏对手手牌）
view_for_spectator()  → 观战者视角（全知）
events_for(player)    → 该玩家能看到的事件流
```

**UI 不读 state，只读 view** —— 这是防作弊的关键。

### 8.2 事件类型（发布给 UI 做演出）

```
turn_started / mulligan_finished / play_started
damage_dealt / healed / buffed
destroyed / banished / card_drawn
clashed / attack_impact / trigger_resolving
surrendered / emblem_expired
```

每个事件带 `animation_batch`，UI 按批次串行播放动画。

---

## 第九章 · 随机性

```gdscript
state.rng = (rng * 1664525 + 1013904223) & 0xFFFFFFFF
random_index(size) = (rng >> 16) % size
```

线性同余发生器（LCG），种子存在 state 里 —— **同一份存档能完整复现每一步随机**。

---

## 第十章 · 存档与回放

```
save_json()     → JSON.stringify(state)
restore_json()  → 直接反序列化
```

因为 state 是纯数据，存档 = 序列化 state，回放 = 重放命令序列。

---

## 第十一章 · 我们的对照实现

| SVLab | 我们的 | 差异 |
|---|---|---|
| `state` Dictionary | `GameContext` 强类型 | 我们类型安全，它灵活 |
| `submit` 事务 | `DrainTransactional` | 等价 |
| `frames` | `ActionQueue` | 等价 |
| `triggers` | `EffectStack` + `PendingTrigger` | 等价 |
| `contexts` | `EvalScope` | 等价（我们用 `scope.Previous`/`Source`） |
| `entry_serial` | `EntityTag.EntrySerial` | 等价 |
| `view_for` | **无** | ❌ 我们 UI 直接读 state |
| `receipts` | **无** | ❌ 我们没有命令去重 |
| `revision` | **无** | ❌ 我们没有版本号 |
| `animation_batch` | `Battle2Fx` | 我们按 ZIndex 排序，没批次 |

### 11.1 我们的架构缺口

1. **没有 view 层隔离** —— UI 直接读 `GameContext`，理论上能看到对手手牌
2. **没有命令幂等** —— 重复提交会重复执行
3. **没有版本号** —— 无法检测状态漂移
4. **没有回放机制** —— `PowerLog` 只记日志，不能重放

这些在单机 vs AI 下不致命，但联机前必须补。
