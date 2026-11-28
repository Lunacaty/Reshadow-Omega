# ORS（变革的恒规）· 缺口与错误

**一代第 30 弹**（series 47）　主卡 119 · 衍生 56 · 合计 **175** · 编译 **0 失败**

---

## 一、引擎缺口

**本包无未决缺口。**

核心机制「**融合变身**」（17 张）用 `on_fuse` + `transform $self into #<卡号>` 完整表达：

```
fuse: any:board All where has clan 精灵
on_fuse:
    if ctr:fuse_kinds >= 3:
        transform $self into #900141300
```

17 张融合变身卡**全部通过核对**（卡面有「融合变身」的卡，实现里都有 `transform $self`）。

> 注：引擎的 `EnglishCompiler.cs` 里另有一套「融合变身表」实现，但那是英文编译路径。本包走 PyAST 的 `on_fuse` + `transform`，语义等价。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《暗黑邪使》 | `base_card_id($t) == ...` —— 不是合法谓词 | 改 **`prop:BaseCardId($t) == ...`** |

---

## 三、语法要点

### 3.1 判断「某个目标是不是指定卡」用 `prop:BaseCardId(<槽位>)`

```
if prop:BaseCardId($t) == 900141210:      ✅
if base_card_id($t) == 900141210:          ❌ 条件需要布尔谓词
if card_id($t) == 900141210:               ❌ 同上
```

### 3.2 融合变身 = `on_fuse` 里 `transform $self`

```
fuse: <融合素材>
on_fuse:
    if <条件>:
        transform $self into #<变身目标卡号>
```

没有 `on_fuse_transform` / `fuse_becomes` 这种专用语法。

### 3.3 三个随机数之和为定值的写法

《苦痛之饥饿龙》要 X+Y+Z = 15：

```
counter TOT on $self = 15
counter X on $self = rand(0, ctr:TOT)
counter Y on $self = rand(0, ctr:TOT - ctr:X)
counter Z on $self = ctr:TOT - ctr:X - ctr:Y
```

逐次扣减，保证和恒等于 TOT。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 融合 | 22 |
| 疾驰 | 17 |
| 守护 | 16 |
| 爆能强化 | 13 |
| 精灵15张/职业 | — |
| 突进 | 12 |
| 激奏 | 4 |
| 抉择 | 4 |
| 葬送 | 4 |
| 狂乱 | 3 |
| 共鸣 | 2 |
| 结晶 | 1 |
| 土之秘术 | 1 |
| 觉醒 | 1 |
| 潜行 | 1 |
| 瞬念召唤 | 1 |
| 财宝 | 1 |
| 英雄 | 1 |
| 武装 | 1 |
| 交战时 | 1 |
