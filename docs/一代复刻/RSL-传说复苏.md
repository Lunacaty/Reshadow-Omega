# RSL（传说复苏）· 缺口与错误

**一代第 31 弹**（series 45）　主卡 117 · 衍生 49 · 合计 **166** · 编译 **0 失败**

---

## 一、引擎缺口

**本包无未决缺口。**

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《死者之都支配者》 | `reanimate(2) where has clan 中立` —— `reanimate` 不接受过滤 | 改 `discover 1 from self:cemetery ... to Board where (...)` |
| 《契约管理者》 | 关键词 `damage_reduce_1` 不存在 | 改 `damage_modifier TakenDelta amount=1 mask=All reduce on self:leader` |
| 《威狂咒言·洋荷》 | `where has trait 任何` —— 无「任何兵种」谓词 | 去掉过滤条件 |

---

## 三、语法要点

### 3.1 `reanimate` 不能带过滤条件

```
reanimate(2) where has clan 中立                       ❌ 未知动作 where
discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (prop:BaseCost <= 2 and has clan 中立)   ✅
```

`ParseReanimate()` 只读一个数字参数，没有 `Where` 槽位。需要按条件召还时改用 `discover`。

### 3.2 「受到的伤害 -1」用 `damage_modifier` 不用关键词

```
damage_modifier TakenDelta amount=1 mask=All reduce on self:leader     ✅
grant_keyword damage_reduce_1 to self:leader                          ❌ 关键词不存在
```

`mask` 可取 `All`（攻击+能力）/ `Attack` / `Ability`。

### 3.3 没有「任何兵种」谓词

想表达「每当使用拥有兵种的卡」时，`has trait 任何` 不成立。目前只能去掉过滤，或按具体兵种逐个写。

### 3.4 「牌库张数 ≤ N 时从牌堆抽到手上触发」

```
on_deck_to_hand zone=Hand on($self):
    if count(self:deck<Card> All) <= 10:
        reveal $self
        buff $self +4/+4
        recover_ep 1
```

本包 4 张吸血鬼卡用这个模式（《解脱束缚的暗夜眷属》《碎恋恶魔》《酷虐恶魔·米尔兰特》等）。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 26 |
| 突进 | 24 |
| 爆能强化 | 16 |
| 疾驰 | 13 |
| 抉择 | 10 |
| 结晶 | 8 |
| 激奏 | 6 |
| 融合 | 5 |
| 觉醒 | 3 |
| 魔力增幅 | 3 |
| 交战时 | 2 |
| 潜行 | 1 |
| 机械 | 1 |
| 狂乱 | 1 |
| 共鸣 | 1 |
| 八狱 | 1 |
