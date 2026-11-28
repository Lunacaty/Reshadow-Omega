# BOS（苍空骑翔）· 缺口与错误

主卡 114 · 衍生 56 · 合计 **170** · 编译 **0 失败**

本包核心机制是「**激奏**」（13 张）与「**抉择**」（15 张）。

---

## 一、激奏的实现

激奏是**卡片级子卡段**，写在卡片主体之后，语法：

```
accelerate #<卡号> (cost=N):
    on_play:
        <激奏效果>
```

解析在 `AstCanonicalParser.cs:145` 的 `crest` / `faith` / `accelerate` / `crystallize` 子卡段分支，`accelerate` 映射为 `CardKind.Spell`（`:538`）。

**写法以已有卡包为准**：`packs/official-sv` 有 5 张 accelerate、5 张 crystallize 实例，标准写法是 `accelerate #<卡号> (cost=N)`（卡号形式，不带引号名字）：

```
accelerate #10671110 (cost=2):
    on_play:
        summon 1 #10671110
```

`crystallize` 则多带 `countdown` + `last_words`：

```
crystallize #10661110 (cost=2):
    countdown(3)
    last_words:
        summon 1 #10661110
```

**关键语义**：激奏是「以更低费用**作为法术**打出」，效果走 `on_play`，不是入场曲。所以：

- 激奏形态**不触发入场曲**；
- 激奏形态打出后**不进战场**，作为法术结算后进墓地。

本包 13 张激奏卡的费用全部按卡面逐一提取：

| 卡 | 本体 | 激奏 |
| --- | --- | --- |
| 屠戮魔女·薇丝帕 | 4 | 2 |
| 爱好和平的召唤师 | 5 | 2 |
| 忧郁的灵媒师 | 5 | 1 |
| 弑神猎人·塞尔文 | 5 | 2 |
| 邪眼恶魔 | 5 | 2 |
| 奋勉的俊秀·席尔瓦 | 7 | 3 |
| 亚得米勒 | 7 | 3 |
| 高洁的骑士·雷瑟姆 | 8 | 2 |
| 波塞冬 | 8 | 2 |
| 原初的巴哈姆特 | 9 | 7 |
| 烈风翼神·迦楼罗 | 9 | 1 |
| 普尔森 | 10 | 8 |
| 伟大的调停者·佐伊 | 11 | 1 |

---

## 二、抉择的实现

15 张抉择卡，变体卡号同样取自 `_card_master.csv` 列 21：

```
card_id=900113010:900113020
```

带条件的写法（卡面有「如果这张卡牌在手牌中……则会在使用时转变」）：

```
choice: #900113010 if ctr:pp >= 1 and ctr:combo >= 3
choice: #900113020 if ctr:pp >= 1 and ctr:combo >= 3
```

---

## 三、引擎缺口

**本包无未决缺口。**

---

## 四、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《毒尾巨龙》 | `aura` 块内写 `if not overflow` —— aura 不接受条件 | 改用 `turn_start` 维护 `cannot_attack` |

---

## 五、语法要点

### 5.1 `accelerate` 子卡段必须在能力之前

卡片主体先写 `accelerate` 块，再写 `keywords` / `fanfare` 等：

```
card N "名字" (Follower, ...):
    accelerate "名字" (cost=2):
        on_play:
            draw 1
    keywords: [ward]
    fanfare:
        ...
```

### 5.2 `has <带参关键词>($self)`

带参数的关键词（如 `max_attacks_per_turn`）也能用 `has` 判断，参数可省略：

```
if has max_attacks_per_turn($self) and has bane($self) and has rush($self):
```

打印器会回写成 `has max_attacks_per_turn and has bane and has rush`，往返守恒。

---

## 逐张重核（全 114 张）

**数据源**：卡号段 `109x`，对应 `series=13`（114 张完全吻合）。

改写 13 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《乱箭星雨》 | 固定 `repeat 4` | 卡面「每 2 个被破坏的妖精 +1 次」→ `4 + ctr:F/2` |
| 《歌露瓦》 | 固定加 1 张丝线 | 卡面「上回合受伤 4 以上则 2 张」 |
| 《鲜红的穿光·瑟塔》 | 只查手牌，且用了**自己的卡号** | 改查 `#900241040` 且含战场 |
| 《雷瑟姆》 | 只有第一条主战者效果 | 补「原始费用 1 的随从入场时给疾驰」 |
| 《佐伊》 | `grant_ability` 无时限（**永久 0 伤害**） | 补 `[dur=UntilStartOfOwnTurn]` |
| 《尸病之街》 | 未排除傀儡（傀儡变傀儡） | 补「不是傀儡」判定 |
| 《普尔森》 | 无「费用比被破坏卡高」限制 | 补 `prop:Cost > ctr:M` |
| 《席尔瓦》 | `move` 后对 `$selected` 操作 | 改 `$created` |
| 《贝西摩斯》 | 缺 `lose_this_ability`（**每回合无限扣 PP**） | 补 |
| 《古代自动机械》 | 只 spawn 2 种创造物 | 卡面是「神秘的/绚烂的/精奥的三选二」→ 补 `900811060` 并改三支 |

### 语法要点

**`grant_ability` 默认是永久的**。卡面写「到下个自己的回合开始为止」时必须带 `[dur=UntilStartOfOwnTurn]`，否则效果永久生效（《佐伊》原本就是主战者永久 0 伤害，强度完全不同）。

**「并失去此能力」必须写 `lose_this_ability`**，否则每次触发都会重新挂一条，无限累加（《贝西摩斯》每回合扣 3 PP）。
