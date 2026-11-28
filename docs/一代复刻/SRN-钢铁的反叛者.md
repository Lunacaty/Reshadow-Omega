# STR（钢铁的反叛者）· 缺口与错误

主卡 114 · 衍生 41 · 合计 **155** · 编译 **0 失败**

---

## 一、引擎缺口

本包无未决缺口（见 [缺口总表](./缺口总表.md)）。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《水银圣盾·席翁》 | 否定 trait 写成 `where (not has trait 创造物)` —— 带括号解析失败 | 改 `where not has trait 创造物`（**不带括号**） |

---

## 三、语法要点：否定 trait 的写法

正确：

```
buff self:board<Follower> All where not has trait 创造物 +1/+1
```

错误（会报「括号数值缺少右括号」）：

```
buff self:board<Follower> All where (not has trait 创造物) +1/+1
```

对比：需要**组合条件**时才用括号，例如
`where (has trait 机械 or has trait 自然)`。

---

## 四、本包机制

| 机制 | 数量 | 备注 |
| --- | --- | --- |
| 激奏 | 6 | `accelerate #卡号 (cost=N)` |
| 抉择 | 2 | 变体号取自 `_card_master.csv` 列 21 |
| 瞬念召唤 | 2 | `invoke_self` |
| 核（进化时触发并消失的护符） | 8 | 统一 `on_evolve ... banish $self` |

「核」族：森林之核、荣耀之核、睿智之核、龙威之核、灵魂之核、圣洁之核、血红之核、起源之核。

