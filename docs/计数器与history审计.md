# 计数器 vs history 审计（修订版）

> 本文修正了我上一版里的两处错误判断。

---

## 一、我上一版写错的两句话

### 错误 1：「若某卡的激奏费恰好等于本体费就区分不了」

**这是废话。** 激奏的定义就是「以**更低**费用作为法术打出」，费用必然低于本体费。这个「风险」不存在。

### 错误 2：「用费用区分激奏形态」

**根本不用看费用。** 激奏按法术结算，所以快照的 `Kind` 直接就是 `Spell`。

实测（本体 11 费、激奏 1 费，各打一次）：

```
PlayedThisMatch 共 2 条：
   cardId=99100900 cost=1 kind=Spell       ← 激奏
   cardId=99100900 cost=4 kind=Follower    ← 本体
```

用 `has kind Spell` 就能精确区分，比比费用干净得多。

---

## 二、8 处非内置计数器的最终判定

| 计数器 | 卡 | 用法 | 判定 |
| --- | --- | --- | --- |
| `F` | BOS《乱箭星雨》 | `= count(...history=DestroyedThisMatch...)` 暂存 | ✅ 本身就是 history，正确 |
| `F` | VDC《意外失足》 | `= count(self:hand...)` | ✅ 当前区域，正确 |
| `M` | BOS《普尔森》 | `= maxof prop:Cost(...)` | ✅ 局部极值，正确 |
| `M` | wld《贾巴沃克》 | 同上 | ✅ 正确 |
| `S`/`C`/`A` | FTH《乱无章法的嵌合》 | `count(self:hand...)` 按卡种 | ✅ 正确 |
| `X` | BOS《普尔森》、wld《贾巴沃克》 | `count(self:board...)` | ✅ 正确（`X` 是内置名，这里覆盖为局部值） |
| `slaughter_accel` | SOR《屠杀的大恶魔》 | `by 1` 跨次累计 | ⚠️ 已改为 history 写法，**但遇到引擎 bug** |

---

## 三、《屠杀的大恶魔》为什么还没定案

**卡面**：「当这张牌由牌堆抽到手牌时，这张牌的费用 -X。X 为**本局游戏中自己发动『屠杀的大恶魔』激奏能力的次数的 2 倍**。」

### 我改成了 history 写法

```
accelerate #118641030 (cost=1):
    on_play:
        draw 1
        spawn 1 #118641030 to Deck
on_draw zone=Hand on($self):
    reduce_cost $self by (count(self:hand<Spell> history=PlayedThisMatch All where prop:BaseCardId == 118641030) * 2)
```

### 但这条查询在 DSL 里返回 0

实测：激奏打 2 次后……

```
state.EnumerateHistory(PlayedThisMatch, 0).Count()  →  2      ← C# 直接调用，正确
```

但同样的查询走 DSL 表达式：

```
counter p on $self = count(self:hand<Spell> history=PlayedThisMatch All where prop:BaseCardId == 99101800)
→ p = 0
```

我把各种 zone 都试了：

| 写法 | 结果 |
| --- | --- |
| `<Card>` | 0 |
| `<Spell>` | 0 |
| `<Follower>` | 0 |
| `<Card> and has kind Spell` | 0 |
| `<Spell> and has kind Spell` | 0 |
| `<Follower> and has kind Spell` | 0 |

**全部 0。** 说明 `count(... history=PlayedThisMatch ...)` 这条 DSL 查询路径有问题。

### 观察到的差异

《乱箭星雨》用的是 `count(self:shadow<Follower> history=DestroyedThisMatch All where ...)`，而我的卡用的是 `history=PlayedThisMatch`。

区别可能在 **`PlayedThisMatch` 的历史记录是 `CardDef` 而非 `RuntimeEntity`**：

位置：`TurnRunner.cs:785`
```csharp
p.PlayedThisMatch.Add(card.Def);          // ← 存的是 CardDef
```
位置：`TurnRunner.cs:794`
```csharp
p.PlayedSnapshotsThisMatch.Add(altPlayedSnap); // ← 存的是 Snapshot
```

`EnumerateHistory(PlayedThisMatch, pid)` 返回的是 C# 侧的 `Snapshot` 列表（`VmEval.cs:849`），但我不知道 DSL 的 `count()` 在 `history=PlayedThisMatch` 时是否真的接到了这条路径。

---

## 四、需要引擎确认的一件事

**`count(<zone> history=PlayedThisMatch All ...)` 这条 DSL 查询是否可用？**

| 场景 | C# 侧 | DSL 侧 |
| --- | --- | --- |
| `EnumerateHistory(PlayedThisMatch)` | ✅ 返回 2 条 | — |
| `count(... history=PlayedThisMatch ...)` | — | ❌ 返回 0 |

如果 DSL 侧确实没接通，那《屠杀的大恶魔》这类「本局打出过 N 次某卡」的卡**无法用 history 表达**，只能：

- 用 `counter ... by 1`（但要确认写入目标是主战者级，才能跨卡实例保留）
- 或由引擎补 `count(... history=PlayedThisMatch ...)`

---

## 五、其余 7 处确认无需改动的理由

它们都不是「跨卡持久统计」，而是**同一张卡的能力内、先算一次后面重复用**：

```
counter F on $self = count(...)     ← 算一次
repeat 4 + (ctr:F / 2) times:        ← 用两次
```

这类写法的价值在于避免重复求值（`count` 在 `repeat` 里被求值两次）。用 history 直接写也行，但会算两遍。**保留现状。**
