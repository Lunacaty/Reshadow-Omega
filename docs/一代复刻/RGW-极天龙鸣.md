# RGW（极天龙鸣）· 缺口与错误

**一代第 25 弹**　主卡 115 · 衍生 52 · 合计 **167** · 编译 **0 失败**

---

## 一、引擎支持与脚本接入

### R1 · 实付 PP 累计与随机放逐超出张数

**卡**：`125041010`《究极巴哈姆特》

本局累计实际支付 50 PP 后，在己方回合结束时检查瞬念召唤。成功入场才随机消失敌方牌库中超出 5 张的牌。牌库已达 5 张或更少时保持原样。 [官方卡包](https://shadowverse.jp/cards/cardpack/roarofthegodwyrm?lang=ja)

两个一代卡池均通过 `on_spend_pp: counter spent_pp_this_match by event_amount` 累计。事件记录成功实付的点数，包括普通打出、激奏、结晶、爆能、启动及 `pay pp(...)` 的支付。补充、直接修改资源和支付失败均不计。

`invoke_self -> $invoked` 可记录实际进场结果，后续用 `count($invoked) > 0` 检查。随机放逐剩余张数的通用写法是 `banish opponent:deck<Card> Random(max(0, count(opponent:deck<Card> All) - 5))`。剩余牌保持原有相对顺序。

### R2 · 敌方主战者每次最多回复 1 点

**卡**：`125031020`《超可爱佣兵·菲娜》

用 `grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]`。治疗上限同时作用于普通回复、完全回复、通过回复调整生命以及虹吸。按施术者的敌方回合判断到期，两边治疗独立。 [官方卡面](https://shadowverse-portal.com/card/125031020?lang=en)

### R3 · 查询本局入场时为指挥官的卡

**卡**：《骁战的鲁米那斯骑士》《君主城塞》

`count(self:board<Card> history=EnteredThisMatch All where has trait 指挥官)` 查询入场历史，护符也可计入。离场后的记录仍在，入场后获得或失去兵种不会改写已存历史。需要统计其他入场时，加上 `and other than $self`，只排除当前这次入场。 [骑士官方卡面](https://shadowverse-portal.com/card/125231020?lang=en) · [城塞官方卡面](https://shadowverse-portal.com/card/125241030?lang=en)

### R4 · 给手牌和牌库的法术追加兵种

**卡**：`125341020`《起始魔法·马纳历亚》

对 `self:hand<Spell> All` 与 `self:deck<Spell> All` 分别执行 `grant_trait 马纳历亚 to <目标>`。抽到的牌会保留在牌库中获得的兵种，也可用兵种谓词查询。 [官方卡面](https://shadowverse-portal.com/card/125341020?lang=en)

### R5 · 用本次受伤事件的实际伤害判断阈值

**卡**：`125741010`《崇高圣体》

`on_damaged on(self:leader) if event_amount >= 4:` 读取当前这一次结算后的伤害。连续伤害排队时，每个事件独立判定，减伤后低于阈值不发动。原卡让这条能力仅在未进化的形态生效。 [官方卡面](https://shadowverse-portal.com/card/125741010?lang=en)

R1 至 R5 的引擎支持已通过回归，**五张卡均已接入真实脚本**：

| 编号 | 卡 | 当前脚本 |
| --- | --- | --- |
| R1 | `125041010` 究极巴哈姆特 | `ctr:spent_pp_this_match >= 50` + `banish ... Random(max(0, N - 5))` |
| R2 | `125031020` 超可爱佣兵·菲娜 | `grant_keyword heal_cap_one to opponent:leader` |
| R3 | `125231020` 骁战的鲁米那斯骑士 | `count(... history=EnteredThisMatch ... where has trait 指挥官 and other than $self) >= 5` |
| R3 | `125241030` 君主城塞 | `turn_start zone=Deck ... if count(... history=EnteredThisMatch ...) >= 10:` |
| R4 | `125341020` 起始魔法·马纳历亚 | `grant_trait 马纳历亚 to self:hand<Spell> All` + deck |
| R5 | `125741010` 崇高圣体 | `on_damaged on(self:leader) if event_amount >= 4:` |

**本包无未决缺口。**

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《死冥狩魂者》 | 数据源 faction 标成「唤灵师」 | 按卡号与卡面判为**死灵术士** |
| 《死冥狩魂者》 | 谢幕曲用 `summon_copy 1 of $self` | 正确是 **`spawn_copy 1 of $self to Board`** |

---

## 三、语法要点

### 3.1 `spawn_copy` 而非 `summon_copy`

```
spawn_copy 1 of $self to Board     ✅
summon_copy 1 of $self              ❌
```

### 3.2 操控使用进入战场事件和 `mount_pilot` 动作

```
keywords: [maneuver]
on_enter on(self:board<Follower> other All where has trait 指挥官):
    mount_pilot $trigger
```

### 3.3 数据源 faction 需二次核对

iyingdi 对 `125541010` 的 faction 标注为「唤灵师」，但卡号（`12554**` 段）与卡面文字（通篇「死灵法师」）都指向**死灵术士**。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 21 |
| 激奏 | 12 |
| 疾驰 | 11 |
| 突进 | 11 |
| 爆能强化 | 8 |
| 必杀 | 7 |
| 结晶 | 6 |
| 倒数 | 5 |
| 葬送 | 5 |
| 觉醒 | 4 |
| 潜行 | 2 |
| 复仇 | 2 |
| 狂乱 | 2 |
| 融合 | 2 |
| 操纵 | 2 |
| 渴望 | 1 |
| 共鸣 | 1 |## 一、引擎缺口（3 项已解决，2 项仍未支持）

### R1 · 「本局已消费 PP」+「设置牌库张数」—— ✅ 已解决

**卡**：`125041010`《究极巴哈姆特》

- 新增池级计数器 `spent_pp_this_match`（`on_spend_pp: counter ... by event_amount`）
- 「使敌方牌堆张数转变为 5」用 `banish ... Random(max(0, N - 5))` 实现

**改后**：

```
turn_end zone=Deck turn=Self if ctr:spent_pp_this_match >= 50:
    invoke_self -> $summoned
    if count($summoned) > 0:
        banish opponent:deck<Card> Random(max(0, count(opponent:deck<Card> All) - 5))
fanfare:
    destroy opponent:board<Card> All
```

### R2 · 「使回复数值转变为 1」—— ✅ 已解决

引擎已有关键词 `heal_cap_one`。

**卡**：`125031020`《超可爱佣兵·菲娜》

```
fanfare:
    grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]
```

### R4 · 「给卡加兵种」—— ✅ 已解决

引擎已有动作 `grant_trait`。

**卡**：`125341020`《起始魔法·马纳历亚》

```
fanfare:
    grant_trait 马纳历亚 to self:hand<Spell> All
    grant_trait 马纳历亚 to self:deck<Spell> All
```

### R3 · 「本局已进入战场的指挥官张数」—— ❌ 仍未支持

**卡**：《骁战的鲁米那斯骑士》《君主城塞》

引擎无 `commander_played` 类计数器。`PlayedThisMatch` 能查「已使用的卡」，但「进入战场」与「使用」是两件事（召唤/亡者召还进场的指挥官不算使用）。

**当前实现**：降级为「场上指挥官数」。

### R5 · 「最近一次受到的伤害量」—— ❌ 仍未支持

**卡**：`125741010`《崇高圣体》

引擎无 `last_damage_amount`。内置只有 `damage_dealt_this_turn` / `leader_damaged_this_turn`（累计值，非单次值）。

**当前实现**：只保留 `cannot_evolve_with_ep` 与谢幕曲。

---
