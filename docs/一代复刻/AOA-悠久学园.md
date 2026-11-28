# AOA（悠久学园）· 缺口与错误

**一代第 28 弹**　主卡 119 · 衍生 53 · 合计 **172** · 编译 **0 失败**

---

## 一、引擎缺口

**本包无未决缺口。**

所需的历史查询（`EnteredThisMatch` / `DestroyedThisMatch` / `PlayedLastOwnTurn` / `FusedThisMatch`）与聚合函数（`sum:Life` / `maxof:Life`）引擎均已有。

---

## 二、已修正的复刻错误

### 2.1 语义走样（7 张，最严重）

卡面写「**已离场**的精灵随从数」，我用了 `history=DestroyedThisMatch`（被破坏）。

**这两个不同**：返回手牌、被消失、被变身都不算「被破坏」，但都算「离场」。

正确写法是 `history=EnteredThisMatch`（本局进入过战场的）。

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《妖精的学习》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《自然驯服师》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《农作精灵》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《伐木斧的矮人》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《嫩绿的新生·卡诗黛儿》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《超快棋》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |
| 《帝王巨像》 | `history=DestroyedThisMatch` | `history=EnteredThisMatch` |

### 2.2 用乘法近似求和

**《热血龙教师·乔》**：卡面「自己随从的**合计生命值**为 20 以上」。

```
counter X on $self = count(self:board<Follower> All) * 5   ❌ 张数×5，与生命值无关
if sum:Life(self:board<Follower> All) >= 20:                 ✅
```

### 2.3 两个随机数加起来不等于定值

**《深根的多臂异种》**：卡面「X 与 Y 的数值为随机指定，**两者相加的总合计数值**为已使用的卡片张数」。

```
buff $self + rand(0, N) / rand(0, N)                        ❌ 两次独立随机，和不是 N
counter TOT on $self = ctr:match_play - 1
counter X on $self = rand(0, ctr:TOT)
counter Y on $self = ctr:TOT - ctr:X
buff $self +ctr:X/+ctr:Y                                    ✅ 和恒等于 TOT
```

### 2.4 抉择退化

**《奥琪朵的试场》**：卡面有三个抉择（班布蒂/麻姆/蒲拉慕的试场），我原先写成了无抉择的普通护符。现补上 `modes Choose(pick=1)`。

### 2.5 其他语法错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《幻想使役者·霏璃》 | `fanfare $created`（`fanfare` 是触发头不是动作） | `invoke_ability OnPlay on $created` |
| 《剧变为恶》 | `summon ... to Board [owner=Opponent]` | `spawn ... to Board [owner=Opponent]` |

---

## 三、语法要点

### 3.1 四种「历史」不要混用

| 卡面措辞 | 正确 Scope |
| --- | --- |
| 已离场 / 已进入战场 | `EnteredThisMatch` |
| 已被破坏 | `DestroyedThisMatch` |
| 已使用（本局） | `PlayedThisMatch` |
| 上个自己回合已使用 | `PlayedLastOwnTurn` |
| 本局已融合 | `FusedThisMatch` |

### 3.2 聚合函数用冒号

```
sum:Life(self:board<Follower> All)        ✅
maxof:Life(opponent:board<Follower> All)  ✅
sum prop:Life (...)                       ❌ 未知动作 prop
```

### 3.3 `fanfare` 是触发头

强制发动某个从者的入场曲要用动作 `invoke_ability OnPlay on <目标>`。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 22 |
| 爆能强化 | 15 |
| 疾驰 | 14 |
| 突进 | 13 |
| 葬送 | 6 |
| 机械 | 6 |
| 护符 | 5 |
| 激奏 | 4 |
| 瞬念召唤 | 4 |
| 融合 | 3 |
| 结晶 | 3 |
| 抉择 | 3 |
| 觉醒 | 2 |
| 土之秘术 | 2 |
| 交战时 | 2 |
| 魔力增幅 | 1 |
| 潜行 | 1 |
| 渴望 | 1 |
| 狂乱 | 1 |
| 英雄 | 1 |
| 武装 | 1 |
