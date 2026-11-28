# ETA（十天觉醒）· 缺口与错误

主卡 114 · 衍生 28 · 合计 **142** · 编译 **0 失败**

---

## 一、曾判为缺口、现已实现

### E1 · 「仅本次攻击用生命值结算伤害」（已实现限时关键词授予）

**卡**：`119732010`《峰顶的教会》主教 1 费护符

**卡面**：「当自己的主教从者进行攻击时，到回合结束为止给予该从者「**由原本的攻击力转变为给予与生命值等量的伤害**」效果。」

**最终实现**：

```
fanfare:
    if count(self:board<Amulet> other All where base_card_id==119732010) > 0:
        draw 1
        destroy $self
on_attack on(self:board<Follower> All where has clan 主教):
    grant_keyword attack_by_life to $trigger [dur=ThisTurn]
```

三个要求全部满足：

| 卡面要求 | 实现方式 |
| --- | --- |
| 仅限**主教**从者 | `where has clan 主教` |
| **到回合结束为止** | `[dur=ThisTurn]` |
| 按生命值结算 | `attack_by_life`（→ `combat_damage_by_life`） |

**我之前的误判**：我查了 `CombatResolver.cs:373` 的 `Has(unit, "combat_damage_by_life")` 和 `Regress.Core.cs` 里只测「卡面自带关键词」的老回归，就断言「关键词是永久的，无法限时」。实际引擎早已支持 `grant_keyword ... [dur=ThisTurn]`。

---

## 一-A · 回归实证：`Regress.EternalAwakening.cs`

这个回归**就是为《峰顶的教会》写的**，卡面结构逐字对应：

```csharp
var provider = parser.ParseCard("""
    card 870 "Combat grant fixture" (Amulet, cost=2):
        on_attack on(self:board<Follower> All where has clan 主教):
            grant_keyword attack_by_life to $trigger [dur=ThisTurn]
    """);
```

### 覆盖的行为

| 检查项 | 断言内容 |
| --- | --- |
| `startsUnmodified` | 未触发前，词条不生效 |
| `clanScoped` | **只对主教从者生效**（中立随从攻击时主战者不掉血） |
| `beforeDamage` | 关键词在**伤害结算前**生效，且读到**交战效果之后的当前生命** |
| `firstCombat` | 本次战斗按生命值结算（0 攻 5 命 → 打 7 点） |
| `continuesThisTurn` | **同一回合内后续攻击**继续生效 |
| `expired` | 回合结束后失效 |
| `normalRetaliation` | 失效后**反击恢复按攻击力**计算 |

### 额外覆盖：永久与限时重叠

`CombatKeywordGrantOverlap` 测了四种组合：

- 先永久后限时 → 到期后**仍保留永久**
- 先限时后永久 → 到期后**保留永久**
- 只有限时 → 到期后**失效**
- 限时后显式 `remove_keyword` → **立即清除**

**实测结果 3/3 PASS**（本回归三个 check 全过）。

### 我漏掉的一个细节

卡面写「**到回合结束为止**」，我原本连 `[dur=]` 都没加。而回归的 `continuesThisTurn` / `expired` 两条断言正是钉住「同回合内持续、跨回合失效」这个语义 —— 这对局内节奏影响很大（一次触发可以让该随从整回合的攻击都按生命结算）。

---

## 一-B · 已修正的空实现

**《峰顶的教会》初版是空转**：

```
set_stats $trigger to _/_ [dur=ThisTurn]
buff $trigger +0/+0
```

`_` 表示「保持原值」，再 `buff +0/+0` 等于什么都没做。这是我在写卡时为了「先让它编译过」留的占位，**编译能过但效果完全缺失**。审计时才发现。

教训：**编译通过 ≠ 语义正确**，`_/_ + buff +0/+0` 这种写法必须当成红旗。


---

## 二、本包核心机制：奥义 / 解放奥义

本包有 **11 张**卡带奥义或解放奥义（魔眼的猎手·苏恩、武魂梦想家·味琳、天星剑王·席耶提、刀神·欧克托、细腻的奏魔者·妮欧、开眼者·乌诺、神狼·希斯、闪耀双剑·卡托鲁、魔弹射手·艾席儿、怪力乱神·萨拉莎、魔导的神子·芬芙）。

### 2.1 条件糖

| 卡面 | 写法 | 阈值 |
| --- | --- | --- |
| 奥义 | `skybound_art` | `skybound_gauge >= 10` |
| 解放奥义 | `super_skybound_art` | `skybound_gauge >= 15` |

用法：

```
fanfare:
    if skybound_art:
        deal 3 damage to opponent:leader
    if super_skybound_art:
        deal 6 damage to opponent:leader
```

### 2.2 奥义槽怎么累计

`GameSchema.cs:144-146` 的注释：

> 奥义槽 = **当前回合数 + 本卡在手时自己随从进化/超进化的次数**。
> 奥义 >= 10 可发动，解放奥义 >= 15。

`TurnRunner.cs:1150-1159`（`BumpEvolutionGauges`）：

```csharp
/// <summary>一次己方随从进化为当时在手牌中的奥义或连结爆发提供一回合进度。</summary>
```

关键点：**槽挂在手牌实体上**，只有「该卡已在你手牌里」时发生的进化才计入。晚抽到的卡没有历史。

---

## 三、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 结晶 | 12 |
| 激奏 | 9 |
| 奥义 / 解放奥义 | 11 |
| 交战时 | 6 |
| 瞬念召唤 | 2 |
| 融合 | 1 |

本包结晶卡特别多（12 张），多数是「结晶 1~3 / 倒数 1~7 + 谢幕曲召唤本体」的形态。

---

## 四、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| **《龙之养成》** | 卡号编造为 `119414010`（不存在），真实 `119424010` | 删除假卡 |
| **《侵蚀的杀意》** | 卡号编造为 `119614010`（不存在），真实 `119624010` | 删除假卡 |
| **《老练的教鞭》** | 卡号编造为 `119214010`（不存在），真实 `119224010` | 删除假卡 |
| 《蛮冲铁犀》 | `select ... Random(1) where ...` —— `where` 不能在 `Random` 之后 | 改 `select opponent:board Random(1) where ...` |
| 《骨翼僵尸》 | `on_counter_change on(...) when=shadow` —— `when=` 不存在 | 去掉 `when=` |
| 《神狼·希斯》 | ① `remove_ability strike` 不存在；② 「攻击时获得疾驰 + 失去此攻击时能力」整段漏写；③ 解放奥义应召唤 2 个 | 补 `lose_this_ability` 到 strike 末尾；补 `super_skybound_art` 分支 |
| **《峰顶的教会》** | 初版为空操作，当前 ETA 版授予缺少期限 | 限时授予和同名检查的迁移见 E1 |
| 《飞向未来》 | 卡面是**解放奥义**才转召唤，我写成 `skybound_art` | 改 `super_skybound_art` |
| 《闪光精灵·艾珥芭塔》 | 卡面是「**攻击后**仍未被破坏则消失」，我写成 `on_damaged`（受伤时） | 改 `turn_end` + `has state AttackedThisTurn` |

---

## 五、语法要点

### 5.1 `where` 必须在 `Random(N)` 之前

```
# 错误
select opponent:board<Follower> Random(1) where (has kind Follower or ...)

# 正确
select opponent:board Random(1) where (has kind Follower or has kind Amulet)
```

### 5.2 `on_counter_change` 不带 `when=`

```
on_counter_change on(self:leader):
    grant_keyword storm to $self
```

### 5.3 `remove_ability <事件>` 不存在

要「用一次就失去这条能力」，用 `lose_this_ability`（ATS 已实现），不能写 `remove_ability`。

---

## 六、逐张重核（全 114 张）

重新拉取全部 114 张卡面逐张对读，改写以下 18 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《峰顶的教会》 | **空实现**（`set_stats _/_` + `buff +0/+0`） | 改 `grant_keyword attack_by_life [dur=ThisTurn]`（E1 已解决） |
| 《飞向未来》 | 卡面是**解放奥义**才转召唤，写成 `skybound_art` | 改 `super_skybound_art` |
| 《闪光精灵·艾珥芭塔》 | 卡面「**攻击后**仍未被破坏则消失」，写成 `on_damaged` | 改 `turn_end` + `AttackedThisTurn` |
| 《神狼·希斯》 | 缺「攻击时获得疾驰 + 失去此攻击时能力」；解放奥义应召 2 个 | 补 `lose_this_ability` 与两档召唤 |
| 《异幻·天宫人马》 | 结晶段漏「由战场返回手牌中时抽 1」 | 补 |
| 《刀神·欧克托》 | 监听写成 `on_destroy on($self)`（自己死亡） | 改 `on(opponent:board<Follower> All)` |
| 《神异形·舒瓦莉》 | 卡面是「受到的伤害 5 以上转变为 4」，写成 +2/+2 | 改 `TakenCap 4` |
| 《灵药调合》 | 用 `CostModified`（费用改动），卡面是攻防被增益 | **无该状态，用 Damaged 近似，记缺口** |
| 《异幻·伊弗利特》 | 漏本体「进入战场时打 3 点全体 + 打脸 3」 | 补 `on_enter` |
| 《神鱼·迪兹列斯坦》 | 写成「打 X 点伤害」，卡面是「-X/-X」 | 改 `debuff` |
| 《神异形·迪亚麦特》 | 觉醒时仍用 -1/-1 | 补 -2/-2 分支 |
| 《神异形·赛勒斯特号》 | 谢幕曲 `reanimate(4)`，卡面是「亡者召还 2」 | 改 2 |
| 《异幻·迪亚波罗斯》 | 复仇时打 10 点，卡面是复仇/**渴望**/狂乱各 4 点可叠加 | 改为三条独立判定 |
| 《异幻·沃芙玛纳芙》 | 「回复**主战者** 3 点」，卡面是「回复**这个从者** 4 点」 | 改目标与数值 + 补受伤存活给无法被攻击 |
| 《峰顶的教会》等 | 数值报警经核对为括号说明文字误报 | — |

### 6.1 保留的近似

《灵药调合》需要「攻击力或生命值**因能力获得 + 效果**」的从者作为可选目标。`UnitState` 里没有这个状态——`OnBuff` 是**事件**（`BoolExpr` 外的触发头），不是可查询状态。当前用 `Damaged` 近似：会包含「受伤但未被增益」的从者。这是 E2。

