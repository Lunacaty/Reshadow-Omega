# DN（灾祸十杰）· 缺口与错误

主卡 114 · 衍生 78 · 合计 **192** · 编译 **0 失败**

本包核心机制是「**抉择**」—— 28 张卡带抉择形态，是本代最集中的一次。

---

## 一、抉择机制的实现

### 1.1 语法

抉择写在**卡片头部**，可带触发条件：

```
choice: #<变体卡号>
choice: #<变体卡号> if <条件>
```

### 1.2 变体卡号从哪来

iyingdi 与 SV1 客户端卡表都**查不到**变体卡（它们不出现在常规卡池）。真正的来源是 `_card_master.csv` 的**列 21**：

```
card_id=900041040:900041050
```

冒号分隔的两个卡号就是两个变体。本包 28 张抉择卡全部据此提取。

### 1.3 两类抉择

| 类型 | 表现 | 实现 |
| --- | --- | --- |
| **改变自身** | 「使用这张卡时将其转变为抉择所指定的卡」 | 卡头 `choice: #id if <条件>`，无条件时直接 `choice: #id` |
| **加入手牌** | 「增加 1 张抉择所指定的卡牌到手牌中」 | 卡头声明两个变体 + fanfare 里让玩家选 |

第二类的写法：

```
choice: #900034010
choice: #900034020
fanfare:
    select self:hand<Card> Choose(1) where (base_card_id==900034010 or base_card_id==900034020)
    spawn_copy 1 of $selected to Hand
```

---

## 二、曾判为缺口、实际有现成机制

### D1 · 本局受伤次数（用 `wrath` 计数器）

**卡**：`108641020`《噬暗巨蝠》吸血鬼 7 费 5/5

**卡面**：「入场曲 对敌方主战者或敌方 1 个随从造成与『**本次对战中，你的回合中你的主战者受到的伤害的次数**』相同的伤害。」

**已实现**：`ctr:wrath` 正是这个语义。`GameSchema.cs:113` 注释原文：

> 狂乱（Wrath）：本局**自己回合内**我方主战者累计受伤次数。

`CombatResolver.cs:465-470` 补充了关键细节：

> 狂乱：**自己回合内**我方主战者每受到一次伤害就 +1。
> 必须发生在**该主战者自己的回合** —— 对手回合挨打不加狂乱。

**最终写法**：

```
select opponent:board<Follower> +leader Choose(1)
deal ctr:wrath damage to $selected
```

**我之前的误判**：先写成 `ctr:damage_taken_this_turn`（语义完全不同），又断言「无本局累计计数器」。原因是只按英文猜名（`damage_count` / `times_damaged`）搜，没按中文卡面措辞「**受伤次数**」搜 —— 搜中文立刻命中 `wrath` 的注释。

### D2 · 死神卡转胜利卡（机制存在，已接入）

**卡**：`108241030`《斯巴达克斯》皇室护卫 6 费 4/5

**卡面**：「入场曲 把己方牌库底的**死神卡**转化为**胜利卡**。回合结束，随机将 2 张士兵随从由自己的牌堆抽取到手牌中。」

**已实现**：引擎有专用动作 `mark_victory_card`（`AstCanonicalParser.cs:983`）：

```
fanfare:
    mark_victory_card
```

运行期走 `MarkVictoryCardNode` → `BattleState.SetVictoryCard(pid)`，注释原文是「把牌组底部的卡变成『胜利的卡牌』（官方『胜利的卡牌』机制）」（`BattleState.cs:3478-3483`）。

**当前实现**：入场曲 `mark_victory_card` + 回合结束抽 2 张士兵，与卡面一致。

**我之前的误判**：先前只 grep 了 `DeathCard` / `WinCard` / `death_card` 这些**猜测的名字**，没命中就断言「无机制」。实际动词叫 `mark_victory_card`，中文打印是「将××牌组底部的死神卡变为【胜利卡】」（`ChineseCardPrinter.cs`）。查机制应该按**中文卡面措辞**搜，而不是按英文猜测名。

---

---

## 三、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《无面魔女》 | fanfare 写成重复加 `#900331040`（洋葱军团兵），与卡面完全无关 | 改为 `spawn_copy 1 of $selected` 复制玩家选中的那张 |
| 《火箭喷射拳》 | 先选敌方目标，再 `discard $selected` —— `$selected` 被覆盖，伤害打到被弃的卡上 | 敌方目标存入 `-> $target`，后续用 `$target` |
| 《圣狮结晶》 | `ctr:lion_crystal` 计数器不存在，恒为 0，永远走 else 分支 | 补 `counter lion_crystal by 1`，使其成为真实累加计数 |
| 《马尔杜克》 | `aura` 块里嵌 `on_play` —— aura 不接受 | 三条效果拆成独立顶层能力 |
| 《龙铠战士》 | 同上 | 同上 |

---

## 四、语法要点：`-> $slot` 显式存目标

`select ... Choose(1)` 默认写入 `$selected`。当后续还要做**第二次** `select` 时，第一次的结果会被覆盖：

```
# 错误：discard 的 select 覆盖了 $selected
select opponent:board<Follower> Choose(1)
select self:hand<Card> Random(1)
discard $selected
deal 6 damage to $selected      # ← 打的是被弃的那张
```

用 `-> $name` 把第一次的选择存到独立槽位即可：

```
select opponent:board<Follower> Choose(1) -> $target
select self:hand<Card> Random(1)
discard $selected
deal 6 damage to $target
```

---

## 逐张重核（全 114 张）

**数据源**：卡号段 `108x`，对应 `series=10`（114 张完全吻合）。

改写 10 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《马尔杜克》 | 「无法使用手牌随从」是**永久关键词**，随从离场不会撤销 | 补 `on_leave` 撤销；且 aura 内不能嵌 `on_play`，拆成三条顶层 |
| 《瞬速的巨狼》 | 监听 `self:board`（已入场） | 卡面是「**使用**其它随从时」→ `self:hand` |
| 《世界树》 | 卡面末尾有「虹吸」（吸血），实现漏了 | 补 `keywords: [drain]` |
| 《龙翼偷袭者》 | 只监听法术 | 卡面是「**非随从**卡牌」（含护符） |
| 《阿卡斯》 | `destroy` 后读 `$trigger` 的费用（槽位失效） | 先存进计数器再破坏 |
| 《图坦卡门》 | `prop:Life($self) >= 2` —— **谢幕曲时生命已为 0，条件恒假** | 见 D3 |
| 《巨镰修女》 | `aura turn=Opponent` 内写 `grant_keyword`（aura 是静态，不随回合切换） | 改两条 `turn_start` |
| 《天曜战骑》(cgs) | `dur=UntilEndOfMyTurn` 非法 | 改 `UntilStartOfOwnTurn` |
| 《圣狮结晶》《虎鲸巨涡》 等 | 经核对**写法正确** | — |

### 合法的持续时间全表

```
DurationKind = Permanent | ThisTurn | ThisMatch | UntilEndOfOpponentTurn | UntilStartOfOwnTurn
```

**没有** `UntilEndOfMyTurn`。「到下个自己的回合开始为止」用 `UntilStartOfOwnTurn`。

### 缺口

见 [缺口总表](./缺口总表.md)。
