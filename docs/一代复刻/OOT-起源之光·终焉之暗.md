# OOT（起源之光·终焉之暗）· 缺口与错误

主卡 114 · 衍生 56 · 合计 **170** · 编译 **0 失败**

---

## 一、引擎缺口

本包无未决缺口（见 [缺口总表](./缺口总表.md)）。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| **狂欲的羽翼** | 卡号写成 `110614010`——**该卡号不存在**，导致包内多出 1 张假卡 | 删除；真实卡号 `110624010`（已另行写入） |
| 《强夺灾杰·奥克托丽丝》 | `copy_abilities` 少写触发事件 | 改 `steal_last_words from $selected` |
| 《开辟的预言者》 | `ctr:base_costs_played_all` 不存在 | 改 `ctr:distinct_base_costs_played` |
| 《沉默灾杰·鲁鲁纳伊》 | `aura` 块里写 `modify_cost` —— aura 不接受 | 改为 `on_play on(self:hand<Spell> All)` 触发式 |
| 《安息的领域》 | `turn_end` 里嵌套 `aura` 块 | aura 提到顶层 |

---

## 三、语法要点

### 3.1 `copy_abilities <事件> from <目标>`

必须指定有效 `CoreEvent`，`PassiveAura` 不合法：

```
copy_abilities OnDestroy from $selected
```

只夺谢幕曲时，用更直接的 `steal_last_words from <目标>`。

### 3.2 `ctr:distinct_base_costs_played`

「本次对战中已使用过的原始费用种类数」。开发时误写成不存在的 `base_costs_played_all`。

---

## 逐张重核（全 114 张）

**数据源**：卡号段 `110x`，对应 `series=14`（114 张完全吻合）。

改写 13 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《神弓座天使·莉莉耶尔》 | 无时限（**永久能力免伤**） | 补 `[dur=UntilEndOfOpponentTurn]` |
| 《吉尔内莉莎》 | 两次 `draw` 都抽自己 | 第二条补 `[owner=Opponent]` |
| 《森之女王·莉莎》 | `Cost == 1` / `Cost == 8` 写死 | 改 `sort=Cost` + `First`，并补 `lose_this_ability` |
| 《强夺的信徒》《使徒》 | 条件未加括号（`and/or` 优先级风险） | 补括号 |
| 《安眠魔法》 | `UntilEndOfOpponentTurn` | 卡面是「到下个自己的回合开始」→ `UntilStartOfOwnTurn` |
| 《奥利哈钢巨像》 | `repeat 1 times`（只发动 1 次） | 卡面是「进行 **X** 次」 |
| 《狂欲的羽翼》 | 只写 `buff +2/+2` | 漏「回合结束自伤」与「爆能 4 给吸血」，补全 |
| 《狂欲的使徒》 | 第二条 `draw` 抽自己 | 卡面是「使**敌方**抽取」 |
| 《佛劳洛斯》 | **只有谢幕曲**，整段瞬念召唤没写 | 补 `on_damaged` + 第 4 次判定 |
| 《安息灾杰·玛温》 | 第一个 `gain_max_pp` 给自己 | 卡面前半「使**敌方**的 PP 最大值 +1」 |
| 《自动化》 | 固定加解析 + 古老 | 卡面是「4 种**选 2 种**」 |

### 缺口

见 [缺口总表](./缺口总表.md)。
