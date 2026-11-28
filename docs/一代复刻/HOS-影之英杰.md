# HOS（影之英杰）· 缺口与错误

**一代第 32 弹（最终弹）**（series 49）　主卡 106 · 衍生 36 · 合计 **142** · 编译 **0 失败**

---

## 一、引擎支持与接入状态

### H2 · 本回合实际支付的进化点

**卡**：`132741010`《康考迪亚》

**卡面**：「瞬念召唤 自己的回合结束时，如果自己剩余的进化点为 1 以上，**且本回合中自己已消耗的进化点为 1 以上**，则会将 1 张此卡牌由自己的牌堆召唤到战场上。」

两个一代卡池已注册池级计数器 `spent_ep_this_turn`。回合结束时用 `ctr:ep >= 1 and ctr:spent_ep_this_turn >= 1` 检查自己同时满足两项条件。《康考迪亚》的卡牌脚本需要接入第二项。

- 手动普通进化和 `pay_ep N`、`pay ep(N):` 成功支付时触发 `on_spend_ep`，`event_amount` 是实际支付值。免费进化、能力直接进化、超进化和直接修改点数均不计入。
- 卡池规则使用 `on_spend_ep: counter spent_ep_this_turn by event_amount`，回合开始时用 `ResetBothToMinOnTurnStart` 清零双方计数，额外回合也会清零。
- 卡面的一次性主战者护盾可用现有 `grant_keyword barrier to self:leader`。该关键词在挡下首次伤害后移除，适合替换没有移除条件的伤害上限写法。

[官方 HOS 卡包](https://shadowverse.jp/cards/cardpack/heroesofshadowverse?lang=ja)

---

## 二、验证结果

本包 142 张卡全部通过编译。新增的实战回归覆盖实付进化点与瞬念条件、舍弃顺序和职业分支、主战者回复与原始生命值筛选。卡牌脚本的接入事项见第一、三节。

---

## 三、语法要点

### 3.1 监听己方主战者回复

```
on_healed turn=Self on(self:leader):
    evolve $self
```

《钢铁夜蝠》在自己的回合监听己方主战者回复生命。己方从者回复不会触发此能力。现有卡牌脚本已采用 `on(self:leader)`。 [官方卡面](https://shadowverse-portal.com/card/132611010?lang=en)

### 3.2 舍弃后按实际结果的职业分支

《因果抵抗者·艾琳奈》先舍弃选中的非中立手牌，再按实际舍弃的卡的职业给对应英雄卡。用 `discard $pick -> $discarded` 记录实际舍弃结果，再用 `if has clan 精灵($discarded):` 及后续 `elif has clan …($discarded):` 表达互斥分支。若未舍弃，结果槽为空，各职业分支均不成立。先舍弃也为满手牌时增加英雄卡腾出了位置。

结果槽在 PyAST 和 DIY 积木之间保留。现有卡牌脚本需要把职业判断移至舍弃之后。 [官方卡面](https://shadowverse-portal.com/card/132041010?lang=en)

### 3.3 「原始生命值为 1」用 `prop:BaseLife == 1`

《兵器调教师》的条件读取进场从者的原始生命值。伤害和生命增益改变的当前生命值不影响这个判断。 [官方卡面](https://shadowverse-portal.com/card/132611020?lang=en)

```
on_enter on(self:board<Follower> All where prop:BaseLife == 1):
    grant_keyword rush to $trigger
```

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 21 |
| 突进 | 18 |
| 机械 | 18 |
| 疾驰 | 11 |
| 融合 | 9 |
| 爆能强化 | 5 |
| 魔力增幅 | 4 |
| 狂乱 | 4 |
| 潜行 | 3 |
| 结晶 | 3 |
| 激奏 | 3 |
| 自然 | 2 |
| 共鸣 | 2 |
| 抉择 | 1 |
| 瞬念召唤 | 1 |
| 觉醒 | 1 |
| 交战时 | 1 |## 一、引擎缺口（已解决）

### H2 · 「本回合已消费进化点」计数器 —— ✅ 已解决

引擎新增池级计数器 `spent_ep_this_turn`（`on_spend_ep: counter spent_ep_this_turn by event_amount`），两个一代卡池均已声明。

**卡**：`132741010`《康考迪亚》

**改后**：

```
turn_end zone=Deck turn=Self if ctr:ep >= 1 and ctr:spent_ep_this_turn >= 1:
    invoke_self
keywords: [ward]
on_play turn=Opponent on(opponent:hand<Follower> All) max=1:
    restore 2 life to self:leader
fanfare:
    select opponent:board<Follower> Choose(1)
    banish $selected
    damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    evolve $self
```

包级也补了声明（`sv1-hos/pack.json` 的 `counters` 字段），否则包级校验会报「未在卡池声明」。

---


