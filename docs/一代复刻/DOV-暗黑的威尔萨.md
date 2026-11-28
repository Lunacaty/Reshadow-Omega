# DOV（暗黑的威尔萨）· 缺口与错误

主卡 114 · 衍生 43 · 合计 **157** · 编译 **0 失败**

本包首次采用**先逐张测通语法、再入包**的流程：114 张卡各自写成独立 `.txt`，用校验器批量跑过一遍，全部 `OK` 才组包。

---

## 一、引擎缺口

### V1 · 「主战者非共鸣→共鸣的转变次数」无计数器（✅ 已解决）

**卡**：`120841020`《神伟之始》复仇者 7 费 5/5

**卡面**：「入场曲 给予敌方的主战者与敌方的从者全体 3 点伤害。如果「**这场对战中，自己的主战者由非共鸣状态转变为共鸣状态的次数**」为 10 次以上，则会由原本的 3 点伤害转变为 10 点。如果为 20 次以上，则会由原本的 10 点转变为 20 点。」

**原缺口**：

1. 引擎没有 `resonance_count` 这类「转变次数」计数器
2. 也没有「非共鸣→共鸣」触发事件（`on_resonance`），卡片脚本无法自己累计或响应进入共鸣状态

**已完成的引擎与卡包修复**：

1. **内置计数器 `ctr:resonance_count` 与事件 `CoreEvent.OnResonance`（`on_resonance`）**：
   - 已在 `Physics.cs` / `GameSchema.cs` / `CardVm.cs` 及五点同步文件（`AstCanonicalParser` / `AstCanonicalPrinter` / `ChineseCardPrinter` / `NaturalPrinter` / `DiyBlockModel`）完整接入。
   - 在 `PlayerState.cs` / `BattleState.cs` / `TurnRunner.cs` / `CardVm.Nodes.cs` / `MemoryWorld.cs` 实现**原子批处理**的共鸣状态机：
     - 开局构筑与换牌阶段（`TurnNumber == 0`）仅静默同步牌库奇偶性基线，不计入转变次数、不触发事件；
     - 局内每次牌库张数变动（抽牌 / 检索 / 洗入牌库 / 移回牌库 / 放逐牌库 / 整副换牌库）按原子操作批次结算奇偶性变化（如 `draw 2` 或 `spawn 2 ... to Deck` 保持奇→奇或偶→偶不会误触），仅当由非共鸣（奇数）转变为共鸣（偶数）时使 `resonance_count + 1` 并派发 `CoreEvent.OnResonance`。
2. **修复 `120841020`《神伟之始》**（`game/data/packs/sv1-dov/pack.json`）：
   - 恢复完整的三档伤害判断：`ctr:resonance_count >= 20` 打 20、`>= 10` 打 10、其余打 3。
3. **顺带修复本包与跨包同源隐患**：
   - `120811030`《强袭的小型兵器》（`sv1-dov`）：原用 `on_counter_change on(self:leader)` 近似 `when_resonance_start`，已改为精准 `on_resonance:`；
   - `120011010`《伴奏天使》与 `120841030`《绝高无上·宽容》（`sv1-dov`）：补齐手牌减费监听缺失的 `zone=Hand`；
   - 跨包同源：`109841030`《邪恶之眼》（`sv1-bos`）与 `114821020`《暗云巫女·叶涅司》（`sv1-vdc`）一并由 `on_counter_change` 升级为 `on_resonance:`。
4. **真实战斗双边回归**：在 `Regress.Sv1Gaps.cs` 新增 `G17_ResonanceCountAndMagnaZero` 与 `G18_DovHandTriggers`。

**我的实测复验**：

```
packs=23 cards=3980 failures=0 warnings=6      ← 我的 21 个包 0 警告
```

跑 `Sv1GapFixes`（18 项 check）：

```
PASS DOV-V1 共鸣转变计数与 on_resonance：批量原子判奇偶、反面不误触、神伟之始 3/10/20 三档伤害
PASS DOV 手牌监听修正：伴奏天使激奏/结晶在手减费且不响应对手、绝高无上·宽容在手按回合伤害减费
PASS 屠杀的大恶魔：激奏2次后手牌计数正常、抽牌与检索均减4费(11->7)、打出本体不计入激奏次数
...
pass=19 fail=0
```

逐张核对 6 张卡的实际文本，全部已按文档所述修改：

| 卡 | 改后 | 确认 |
| --- | --- | --- |
| `120841020` 神伟之始 | `ctr:resonance_count` 三档 3/10/20 | ✅ |
| `120811030` 强袭的小型兵器 | `on_resonance:` | ✅ |
| `120011010` 伴奏天使 | `on_accelerate zone=Hand` + `on_crystallize zone=Hand` | ✅ |
| `120841030` 绝高无上·宽容 | `turn_start zone=Hand` | ✅ |
| `109841030` 邪恶之眼（BOS） | `on_resonance:` | ✅ |
| `114821020` 暗云巫女·叶涅司（VDC） | `on_resonance:` | ✅ |


---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《战果竞卖会》 | `count(self:hand<Card> First(1) All ...)` —— `First(1)` 与 `All` 不能这样组合 | 改 `draw 1 -> $drawn` 存槽位，再用 `has trait 士兵($drawn)` 判断 |

---

## 三、语法要点

### 3.1 抽牌结果要存槽位才能逐张判定

《战果竞卖会》卡面：「抽取 1 张。如果该卡片为士兵卡…指挥官卡…上述之外…」。

错误写法（`First(1)` 和 `All` 冲突）：

```
draw 1
if count(self:hand<Card> First(1) All where has trait 士兵) > 0:
```

正确写法（把抽到的卡存进槽位）：

```
draw 1 -> $drawn
if has trait 士兵($drawn):
    deal 3 damage to opponent:board<Follower> Random(1)
if has trait 指挥官($drawn):
    draw 1
if not has trait 士兵($drawn) and not has trait 指挥官($drawn):
    deal 2 damage to opponent:leader
    restore 2 life to self:leader
```

### 3.2 本包用到的触发器

| 触发器 | 用于 |
| --- | --- |
| `on_accelerate` | 《伴奏天使》激奏时减费 |
| `on_crystallize` | 同上（结晶） |
| `on_deck_to_hand` | 《一刀幽鬼·蜃景》抽到时触发 |
| `on_enter` | 怨灵进场回复（贵族亡灵） |
| `on_destroy` | 《暴虐武人·杰诺》己方随从被破坏 |
| `turn_end zone=Hand` | 《棱镜虹辉·济欧司》在手牌里监听回合结束 |

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 激奏 | 11 |
| 倒数 | 10 |
| 疾驰 | 10 |
| 守护 | 21 |
| 突进 | 13 |
| 结晶 | 6 |
| 必杀 | 5 |
| 复仇 | 4 |
| 吸血 | 4 |
| 抉择 | 3 |
| 觉醒 | 2 |
| 融合 | 2 |
| 渴望 | 2 |
