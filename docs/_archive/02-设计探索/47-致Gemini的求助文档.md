# 致 Gemini Argon：守恒校验 73% 停滞，需要方向性建议

> 感谢你的六层设计，架构已按 Stage 1-6 实现。
> **当前困境：解析 100%，但守恒校验停在 73%，连续修复多个真 bug 后总数几乎不动。**
> 附件是 15 张失败卡的「原文 vs 实际 AST」完整对照。

---

## 一、当前成绩

| 指标 | 数值 |
|---|---:|
| 卡池 | 982 |
| 解析通过 | **982（100%）** |
| 守恒校验通过 | **718（73.1%）** |
| ACTION 级错误 | 0 |
| 全量耗时 | ~160ms |

失败分布：

| 类型 | 数量 |
|---|---:|
| NUM_MISSING | 198 |
| KW_MISSING | 56 |
| KW_EXTRA | 9 |
| EMPTY_BODY | 1 |

---

## 二、已实现的部分（对照你的设计）

| Stage | 实现 |
|---|---|
| 1 结构分段 | `TextPreprocessor`：`<hr>`/`<ev>`/`<sev>` → 区域；`<ridx>` → `[[OPT]]` |
| 2 闭环词法 | `CardLexicon`（981 卡名最长匹配）+ `EnglishTokenizer` |
| 3.1 TargetNP | `TargetNPParser`（10 槽位，trait/state 已生成谓词） |
| 3.2 Prefix | `AbilityHeaderParser`：时机/条件/费用三分类 |
| 3.3 动作骨架 | `ActionSkeletonParser`（23 组动词全实现） |
| 4.1 模式树 | `ModeBlockExtractor`（单层） |
| 4.4 Instead | **`InsteadWeaver`（含跨时机覆写）** |
| 6 验证 | `ConservationVerifier`（守恒校验，非字节级） |

---

## 三、核心问题：修了真 bug，总数不动

### 最近修的 6 个真 bug

| # | 问题 | 修复 | 覆盖率变化 |
|---|---|---|---|
| 1 | 词法器 `:` 缺 `i++` | 补上 | 死循环 → 137ms |
| 2 | `Combo(3)` 当成费用 | 改成 Condition | 0 |
| 3 | `Necromancy(4)` 当成费用 | 改成 Condition | 0 |
| 4 | `Reduce cost by 1` → Delta=0 | 句尾取数值 | +1 |
| 5 | `Then, if you have 10 max PP` → PlainAction | 支持 Then 前缀 | +1 |
| 6 | Instead 透镜 | 新建 InsteadWeaver | 0 |

**6 个真实修复，覆盖率从 716 → 718（+2）。**

这说明：**我修的不是那 264 张卡的关键路径。**

---

## 四、附件样本揭示的真实模式

### 模式 1：关键词在复合动作里丢失（56 个 KW_MISSING 的主因）

```
原文：Give this follower +2/+2 and Ward.
AST ：Buff +2/+2                          ← Ward 完全消失

原文：give it +1/+0, Rush, and Ward.
AST ：Buff +1/+0                          ← Rush 和 Ward 都没了

原文：give it +1/+0, Rush, and Ward.      （有 Rush 是单独 KeywordAction）
AST ：Buff +1/+0 + Keyword(rush)          ← Ward 丢失
```

**`Give` 的授予列表只取了第一项。**

### 模式 2：选项行里的动作丢失（NUM_MISSING 主因之一）

```
原文：<ridx=0>1. Spellboost your hand 2 times.</ridx>
      <ridx=1>2. Earth Rite (1) - Give this follower +2/+2 and Ward.</ridx>
AST ：SelectModes
        Counter delta=1        ← Spellboost 20 变成了 delta=1
        Buff +2/+2             ← Ward 丢失
```

**选项内解析时，能力头（`Earth Rite (1)`）的数值和 `and Ward` 都丢了。**

### 模式 3：跨时机覆写后 AST 为空

```
原文：<ev>Evolve: Select an enemy follower with 3 defense or less and banish it.</ev>
      <sev>Super-Evolve: Banish all enemy followers with 3 defense or less instead.</sev>
AST ：[Evolved] If
        Wrapped → ZoneMove target={Opponent,Board,All}   ← 第一条的 target 被覆盖成 All
        Wrapped → ZoneMove target={Self,Board,All}       ← 第二条
      数值 3 完全消失，两条都变成「全体」

原文：<sev>Super-Evolve: Select an allied Golem follower, evolve it, and give it +3/+3.</sev>
AST ：[Super] （空）                                       ← 整段丢失
```

### 模式 4：校验器自身的判据问题

```
原文：Reduce the cost of this card by 1.
AST ：CostChange delta=-1        ← 正确！
错误：NUM_MISSING 原文有数值 1 但 AST 里没有   ← 校验器不认负数
```

**至少有一部分 NUM_MISSING 是校验器误报。**

---

## 五、我需要你回答的问题

### Q1：这个 73% 的停滞，是「还差 N 个实现」还是「架构有系统性缺陷」？

我的判断倾向后者：修了 6 个真 bug 只涨 2 张，说明失败卡集中在**少数几个复合语义**上（Give 列表、选项内解析、跨时机覆写）。

**你的判断是什么？**

### Q2：`Give <Target> <GrantList>` 的正确实现路径

设计 3 §4.3 第 7 条写的是 `Give <TargetNP> <GrantableList>`。

我的实现：

```csharp
// 当前实现（有 bug）
var (target, payload) = SplitGiveTarget(rest);   // 找 +N/+M 或关键词起点
foreach (var piece in SplitGrantList(payload))   // 按 , 和 and 拆
{
    if (p.StartsWith("+")) → BuffAction
    else if (IsKeyword(p)) → KeywordAction
    else → PlainAction（兜底）
}
```

实际效果：`Give this follower +2/+2 and Ward` 只产出 Buff，Ward 丢失。

**正确的拆分策略应该是什么？** 是否需要「先解析完整 GrantableList，再检查全部消费」？

### Q3：模式选项内的解析边界

```
2. Earth Rite (1) - Give this follower +2/+2 and Ward.
```

这行的正确 AST 应该是：

```
SelectModesAction.Options[1] = [
  WrappedAction {
    OverrideCondition = Stat(CemeteryCount, Ge, 1),   // Earth Rite (1)
    Inner = [
      BuffAction { +2/+2, Target = Self },
      KeywordAction { Ward, Target = Self }
    ]
  }
]
```

但我当前的做法是「选项文本 → 剥头 → 再调 ActionSkeletonParser」，
这一步里 `Earth Rite (1)` 的数值和 `and Ward` 都丢了。

**选项解析应该走和主 Ability 完全相同的路径吗？**（即把每个选项当成一个微型 Ability 编译）

### Q4：跨时机 instead 覆写的边界

```
<ev>Evolve: Select an enemy follower with 3 defense or less and banish it.</ev>
<sev>Super-Evolve: Banish all enemy followers with 3 defense or less instead.</sev>
```

我的 `WeaveCrossTiming` 产出：

```
[Evolved] If
  Branch: ZoneMove(All)      ← 第二条（instead）
  Else  : ZoneMove(All)      ← 第一条
```

两条都变成 `target=All`，且 `3 defense or less` 消失。

**这是否意味着 instead 覆写必须先完成「目标谓词树」的构建才能做？**

### Q5：校验器判据

当前 `NUM_MISSING` 的判据：

```csharp
// 原文侧
foreach (Match m in Regex.Matches(plain, @"\b(\d+)\b"))
    if (int.TryParse(...) && v > 0 && v < 100) textNums.Add(v);

// AST 侧（递归扫所有 ValueExpr / Preprocess / Counter）
if (v.Op == ValueOp.Const && v.Scalar > 0 && v.Scalar < 100) astNums.Add(v.Scalar);

// 比对
foreach (var n in textNums)
    if (!astNums.Contains(n)) r.Add("NUM_MISSING", ...);
```

**问题**：`CostChange delta=-1` 是正确表达，但校验器只收正数。

**守恒校验的正确判据应该是什么？** 是否应该：
- 用绝对值？
- 还是应该在 AST 里保留「原文符号」信息？

---

## 六、附件

| 文件 | 内容 |
|---|---|
| `_fail_samples.txt` | 15 张失败卡的完整「原文 vs AST」对照 |
| `game/src/KernelV2/English/Compiler/` | 全部实现代码（3126 行） |
| `game/extensions/official-wb/cards.json` | 982 张卡的当前 AST |

### 核心代码清单

| 文件 | 行数 | 作用 |
|---|---:|---|
| `EnglishCompiler.cs` | 756 | 总入口 + 装配 |
| `ActionSkeletonParser.cs` | 756 | 23 组动词骨架 |
| `TargetNPParser.cs` | 263 | 目标名词短语 |
| `ConditionalClauseParser.cs` | 217 | 条件句 |
| `ConservationVerifier.cs` | 203 | 守恒校验 |
| `EnglishTokenizer.cs` | 179 | 分词 |
| `CardLexicon.cs` | 147 | 词典 |
| `TextPreprocessor.cs` | 121 | 分段 |
| `AbilityHeaderParser.cs` | 111 | 能力头 |
| `KeywordClauseParser.cs` | 110 | 裸关键词 |
| `EventPrefixParser.cs` | 87 | 事件前缀 |
| `ModeBlockExtractor.cs` | 83 | 模式块 |
| `InsteadWeaver.cs` | ~200 | instead 透镜 |
| `Token.cs` | 93 | 词法单元 |

---

## 七、我最想要的答案

**如果只能回答一个问题，请回答：**

> 从 73% 到接近 100%，应该**继续逐个修 bug**，还是**重做某几个模块**？如果是后者，是哪几个？