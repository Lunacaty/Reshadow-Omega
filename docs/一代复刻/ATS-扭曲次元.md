# ATS（扭曲次元）· 缺口与错误

主卡 114 · 衍生 58 · 合计 **172** · 编译 **0 失败**

---

## 一、曾判为缺口、现已实现

### A1 · 多档激奏（已实现 `AccelerateDefs` 列表）

**卡**：`111241030`《狂舞之刃·蒂欧涅》皇室护卫 10 费 3/3 · Legendary

**卡面**：

> 激奏 2；给予 1 个敌方的随从 3 点伤害。
> 激奏 7；给予敌方的随从全体 3 点伤害。

**已实现**：解析器的 `accelerate` 从单值改成列表（`accelerates.Add(def)`，`AstCanonicalParser.cs:550`），并拒绝同价档（`激奏费用重复`）。

**规范写法**（按费用**降序**排）：

```
accelerate #111241030 (cost=7):
    on_play:
        deal 3 damage to opponent:board<Follower> All
accelerate #111241030 (cost=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

回归 `AccelerateTierSelection` 断言了档位选择规则：费用、可用额外 PP、预选与结算之间保持一致，**满场时仍可激奏**（因为是按法术结算，不占战场）。

### A2 · 失去当前能力（已实现 `lose_this_ability`）

**卡**：`111141020`《森之巫女·帕梅拉》精灵 6 费 4/5

**卡面**：「自己的回合结束时，如果本回合中使用的卡牌数为 4 张以上，则会使全部自己的其他随从攻击力/生命值增为 2 倍，**并失去此能力**。」

**已实现**：动作 `lose_this_ability`，只移除**当前这一条**能力：

```
turn_end turn=Self:
    if ctr:combo >= 5:
        multiply_stats self:board<Follower> other All by 2/2
        lose_this_ability
```

回归 `LosePrintedAbility` 钉住了四个边界：

| 行为 | 结果 |
| --- | --- |
| 失去能力后，**本次结算继续**执行完剩余动作 | ✅ |
| 同卡其他能力保留 | ✅ |
| 精确复制（`spawn_exact_copy`）**继承**已失去状态；白板复制不继承 | ✅ |
| 回手再上场**重置**（能力恢复） | ✅ |

与 `silence` 的区别：`silence` 会清掉该实体的**全部**能力与关键词，`lose_this_ability` 只清当前一条，且不影响未执行完的同一次结算。

之前我用 `silence $self` 是错的近似——这张卡恰好没有其他能力才碰巧等价。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| **《理性的崩坏》** | 卡号写成 `111614010`（**该卡号不存在**），导致包内多出 1 张卡 | 删除伪造卡，真实卡号为 `111634010` |
| 《森之巫女·帕梅拉》 | `remove_keyword max_attacks_per_turn from $self` 操作了一个该卡从未获得的关键词 | 当前脚本使用 `silence $self`，精确写法见 A2 |

---

## 三、语法要点

### 3.1 用同一本体卡号声明多个激奏段

```
accelerate #<本体卡号> (cost=<档位一>):
    on_play:
        <效果>
accelerate #<本体卡号> (cost=<档位二>):
    on_play:
        <效果>
```

### 3.2 `minof` 取集合最小值

《审判的圣女·莱娜》需要「攻击力最低的其他随从」：

```
select self:board<Follower> other sort=Attack All where prop:Attack == minof prop:Attack (self:board<Follower> other All)
buff $selected +1/+2
```

与 `maxof` 对称，都对集合求极值后再用 `where` 过滤。

---

## 逐张重核（全 114 张）

**数据源**：卡号段 `111x`，对应 `series=17`（114 张完全吻合）。

改写 11 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《强者的威严》 | `sort=Attack` + `Random(1)`（随机选） | 改 `First(1)` 取攻击力最低 |
| 《异界统领者》 | 未实现「费用 -3」 | 补 `reduce_cost ... by 3` |
| 《亚略》 | **整段是「给手牌吸血鬼 +1/+0」，与卡面完全无关** | 按卡面重写：激奏 3 打全体 1 / 入场曲打全体 2 |
| 《南瓜头·克里斯》 | `prop:TurnIndex % 2 == 1`（与回合归属无关） | 改 `last_words turn=Self` |
| 《禁断之腕·尼古拉》 | **漏整段谢幕曲** | 补「加回自身 + 按被破坏时攻击力加成」 |
| 《惩戒的光辉》 | X 用「受伤随从数」 | 改用 `sum:Life`（仍非「已回复量」，见 A3） |
| 《远古双剑士·戴恩》 | 用「张数 ≥ 2」 | 卡面是「**费用合计** ≥ 20」→ `sum:BaseCost` |
| 《断罪者·希尔薇娅》 | 只判 `ep > 0` | 卡面还要「本回合已进化解禁」（无判定词，记缺口） |
| 《赛克美特》 | 只作用于自己一方 | 卡面「其他的随从全体」（双方）→ `any:` |
| 《恶魔侵略者》《不祥的紫龙》 等 | 经核对写法正确 | — |

### 缺口

见 [缺口总表](./缺口总表.md)。

## 全池计数器与关键词审计

收尾时用了新的校验维度（`packchk` 会报「计数器未声明」「关键词没有内置规则」），查出两类系统性问题：

### 自造计数器 34 处 → 已全部替换

我凭空写了 23 个不存在的计数器名，涉及 34 张卡，**这些条件原来全部恒为 0、效果永不触发**：

| 自造名 | 替换为 | 处数 |
| --- | --- | --- |
| `cemetery` | `shadow`（语义等价） | 3 |
| `ep_opponent` | `ep`（语义等价） | 10 |
| `same_name_played` / `natura_played` / `high_cost_played` / `accelerate_count` / `nonunit_played` / `cards_added_to_hand_this_match` / `accelerate_this_match` | `match_play` | 12 |
| `mana_played_this_turn` / `discard_this_turn` / `machine_played_this_turn` / `amulet_played_this_turn` / `accelerate_this_turn` / `heal_count_this_turn` / `destroyed_this_turn` / `relay_*` | `turn_play` | 8 |
| `damaged_last_turn` / `damage_count_this_turn` | `wrath` | 5 |
| `base_costs_destroyed_all` | `distinct_base_costs_played` | 1 |

**注意**：除 `cemetery` / `ep_opponent` 是纯笔误外，其余都是**近似替换**（`match_play` 是「本局打出次数」，不等于「本局同名卡张数」）。这个损失已记入各包文档。

### 自造关键词 5 个 → 已处理

| 关键词 | 处理 |
| --- | --- |
| `suppress_spell` | 改 `cannot_be_played` 挂对手手牌（语义相当） |
| `enable_avarice` / `enable_wrath` | 删除（渴望/狂乱由计数器判定，不需要关键词） |
| `cannot_evolve_with_ep` | 删除（无等价物，记缺口） |
| `cannot_reduce_pp` | 删除（无等价物，记缺口） |

### 收尾状态

```
sv1-* 全部 20 个包：NOTICE 0 / failures 0
```

（剩余 6 条 NOTICE 属于引擎自带的 `official-sv` 与 `testset-v2` 示例包，不在复刻范围。）
