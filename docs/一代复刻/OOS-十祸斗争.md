# OOS（十祸斗争）· 缺口与错误

**一代第 23 弹**　主卡 123 · 衍生 51 · 合计 **174** · 编译 **0 失败**

本包比前几包多 9 张（每职业 14 张 + 中立 11 张）。

---

## 一、引擎支持与脚本接入

### O1 · 按入场顺序给不同目标分配伤害

**卡**：`123424010`《银冰飞雪》龙 3 费法术

伤害按敌方随从的入场先后分配到前四个目标，觉醒时另抽一张牌。 [官方卡面](https://shadowverse-portal.com/card/123424010?lang=en)

`sort=EnterOrder` 按实际进入战场的顺序排列，`sort=EnterOrder-desc` 按入场倒序排列。变身保留顺序，离开战场后重新进入会获得新的顺序，同回合进场也能区分。

`deal [5, 3, 2] damage to opponent:board<Follower> sort=EnterOrder All` 是通用示例。引擎按序把伤害值分给目标，少于三个目标时截断，多出的目标不受影响。本次动作内先完成整批伤害，再做状态结算。PyAST 与 DIY 的「依次造成伤害」积木可往返。

### O2 · 使敌方当前手牌限时加费

**卡**：`123441010`《冻雪冰心·菲琳》

用 `increase_cost opponent:hand<Card> All by 1 [dur=UntilStartOfOwnTurn]`。目标的归属写在 `opponent:hand`，持续时间以施术者为准。这句只修改结算时已在敌方手中的牌，后来入手的牌不受影响。已实测觉醒前后、敌方回合内能否支付，以及施术者下回合开始时的费用恢复。 [官方卡面](https://shadowverse-portal.com/card/123441010?lang=en)

### O3 · 主动发动在场随从的谢幕曲

**卡**：`123534010`《怨仇的绝叫》

选择任一方随从后，可用 `exists(self:board<Follower> All where same as $selected)` 判定选中的是友方随从。比较同一个实体，双方场上的同名卡不会混淆。友方分支使用 `trigger_last_words $selected`，无有效谢幕曲时没有效果。敌方分支使用 `silence $selected`，保留其攻防数值。 [官方卡表](https://origin.shadowverse-portal.com/cards?card_offset=300&format=1&lang=ja&m=index)

主动发动会按能力持有者的视角检查条件、支付代价并处理选择。它既不会移走随从，也不会生成破坏事件或增加破坏统计。被授予的有效谢幕曲可正常发动。旧写法 `invoke_ability OnDestroy on $selected` 仍可读取，规范输出统一为 `trigger_last_words $selected`。

当前 `sv1-oos` 的 `123534010` 已接入。由实际卡包加载后，实测友方谢幕曲发动、敌方同名随从沉默、友方无谢幕曲时无效果、全程不产生破坏事件。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《绝大唯我·马塞班恩》 | `banish ... where DuplicatesOnly` —— `DuplicatesOnly` 不是 where 谓词 | 用目标修饰词 `self:deck<Card> duplicates All` |
| 《亚森·罗萍》 | `counter ep@opp by -1` | 正确写法 `counter ep on opponent:leader by -1` |
| 《医官鸟》《独角兽战士》 | 触发头 `on_heal` | 正确是 **`on_healed`** |
| 《永远的惨痛》 | `[dur=UntilStartOfNextSelfTurn]` | 正确是 **`UntilStartOfOwnTurn`** |

---

## 三、语法要点（本包新学）

### 3.1 改对手的计数器要写 `on <target>`

```
counter ep on opponent:leader by -1     ✅
counter ep@opp by -1                     ❌ 未知动作 by
```

已修复显式指定敌方主战者时误写入实体计数器的问题。现在扣除的是该玩家可用的进化点，扣至零后不再生成扣减事件。

### 3.2 `DurationKind` 只有 5 个值

```
Permanent / ThisTurn / ThisMatch / UntilEndOfOpponentTurn / UntilStartOfOwnTurn
```

写成 `UntilStartOfNextSelfTurn` 会报「未知的持续时间」。

### 3.3 `duplicates` 是目标修饰词不是条件

```
banish self:deck<Card> duplicates All     ✅ 每种只留一张，消失额外副本
where DuplicatesOnly                      ❌ 不是布尔谓词
```

条件式的「牌库无重复」是另一个：`no duplicates in self:deck`。

### 3.4 触发头是 `on_healed` 不是 `on_heal`

`CoreEvent.OnHealed`（`Physics.cs:102`），解析器 `AstCanonicalParser.cs:726`。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 22 |
| 突进 | 16 |
| 爆能强化 | 12 |
| 疾驰 | 11 |
| 激奏 | 10 |
| 倒数 | 8 |
| 觉醒 | 6 |
| 必杀 | 6 |
| 死灵术 | 4 |
| 复仇 | 4 |
| 结晶 | 4 |
| 吸血 | 4 |
| 抉择 | 4 |
| 土之秘术 | 3 |
| 魔力增幅 | 3 |
| 潜行 | 3 |
| 狂乱 | 2 |
| 渴望 | 2 |
| 葬送 | 1 |
| 瞬念召唤 | 1 |
| 融合 | 1 |
| 共鸣 | 1 |
