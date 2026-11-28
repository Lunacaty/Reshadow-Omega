# 致 Gemini Argon —— 设计 3 落地前的 9 个问题

> 我们决定采信设计 3（六层流水线 + 嵌套模式 + instead 透镜）。
> 但在开工前，我用**实测数据**核对了几个设计里的前提，发现有些需要澄清。
> 本文只问事实，请基于附件数据回答。

---

## 附件

| 文件 | 内容 |
|---|---|
| `_for_gemini_all_sentences.txt` | 全量 1450 个去重句子（已剥离 HTML 标签） |
| `_for_gemini_samples.txt` | 4 类难句的原始样本 |
| `assets/en/cards_eng_flat.json` | 982 张卡的完整原始数据 |

---

## 问题 1：`eng_texts` 恒为 1 块 —— 设计 3 的分段前提不成立

**实测数据**：

```
eng_texts 长度分布:
  0 块: 9 张
  1 块: 973 张      ← 全部卡都只有 1 块
```

设计 3 的 Stage 1 说「按 `<hr>` / `<sev>` 划分 Normal / Evolved / SuperEvolved 域」。
但实测 `eng_texts` 数组恒为 1 个元素，**所有分段信息都在那一个字符串里**。

**实际标签分布**：

| 标签 | 出现次数 | 含义 |
|---|---:|---|
| `<b>` | 2352 | 粗体 |
| `<color>` | 2289 | 颜色 |
| `<hr>` | 568 | **段落分隔（488 张卡有）** |
| `<i>` | 546 | 斜体 |
| `<ev>` | 199 | **？不明** |
| `<ridx>` | 137 | **选项行标记（56 张卡有）** |
| `<sev>` | 105 | **超进化段（105 张卡有）** |

**真实样本**（卡 10031110 Dazzling Runeknight）：

```html
<b><color=Keyword>Fanfare</color></b>: Select a <b><color=Keyword>Mode</color></b> to activate.
<ridx=0>1. Spellboost your hand 2 times.</ridx>
<ridx=1>2. <b><color=Keyword>Earth Rite</color> (1)</b> - Give this follower +2/+2 and <b><color=Keyword>Ward</color></b>.</ridx>
```

**问题**：

1. `<ev>` 是什么？199 次，设计里没提。
2. `<ridx=N>` 承担了「选项行」的职责，Stage 1 是否应该直接用它，而不是靠正则识别 `1.` `2.`？
3. `<hr>` 分割的是「能力段」还是「进化/超进化段」？需要确认。

---

## 问题 2：`skills[]` 与文本块的关系 —— 实测数据推翻「对齐」这个说法

**实测**：

```
skills 数 vs 文本块数（前 10）:
  skills=2  块=1   246 张
  skills=3  块=1   235 张
  skills=4  块=1   166 张
  skills=1  块=1   123 张
  skills=5  块=1    92 张
  skills=6  块=1    57 张
  ...

数量相等的卡: 132 / 982
```

因为文本块恒为 1，所以 `skills=2 块=1` 意味着这个「对不上」是**普遍现象**（850/982），不是异常。

**skills 的 type/subtype 取值**：

| type | subtype | 次数 |
|---:|---:|---:|
| 0 | 0 | 436 |
| 0 | 1 | **2170** |
| 0 | 2 | 2 |
| 1 | 0 | 9 |
| 1 | 1 | 65 |
| 2 | 0 | 493 |
| 2 | 1 | 89 |

**问题**：

1. 设计 3 说 skills 是「扁平化的原子指令带」。但 `type/subtype` 的**含义**是什么？
   - type=0 / 1 / 2 分别代表什么？
   - subtype=0 / 1 / 2 又代表什么？
   - 为什么 subtype=1 占了 2170 次（绝对多数）？

2. 如果文本块恒为 1，设计 2/3 里的「分区对齐（Normal/Evolved/Super）」该如何落地？
   是否只能靠 `<hr>` / `<sev>` 在**字符串内部**切？

3. 「解析出 AST → 拍平 → 与 skills 做子序列类型对齐」这个校验，
   在 `type/subtype` 语义不明的情况下能做到吗？

---

## 问题 3：`instead` 的作用域边界

**实测样本**（附件 `_for_gemini_samples.txt` 有更多）：

```
卡 10002110 Arriet, Luxminstrel
  Evolve: Restore 2 defense to your leader. Super-Evolve: Restore 4 defense instead.

卡 10041310 Strike of the Dragonewt
  Select an enemy follower on the field and deal it 2 damage. If you're in Overflow, deal 4 damage instead.

卡 10072120 Mecha Cavalier
  Ward Evolve: Summon a Mecha Cavalier. Super-Evolve: Summon 2 instead.
```

设计 3 的 `InsteadPatch` 有 6 种。但这里有个问题：

**在 `Super-Evolve: Summon 2 instead` 中，`instead` 指向的是上一个段落的动作（Evolve 段的 `Summon a Mecha Cavalier`）。**

**问题**：

1. `instead` 的作用域是**同段落内**，还是**可跨段落（跨 `<hr>` / `<sev>`）**？
2. 如果是跨段落，那么在 Stage 4 做 Lens 重写时，需要维护跨段落的「前序动作」引用。这个引用在段落切换时如何保持？
3. `Super-Evolve: Summon 2 instead` 的最终 AST 应该是：
   ```
   SuperEvolved 分区里：IfNode(cond=?, Then=Summon(2), Else=Summon(1))
   ```
   但这个 `cond` 是什么？超进化本身就是条件，那 `Else` 分支在超进化分区里会执行吗？

---

## 问题 4：X/Y/Z 变量绑定与「后置定义」

**实测样本**（卡 11023110）：

```
Activates in hand. Whenever you Engage a Clue amulet, swap this follower's attack and defense
and give it +1/+0. Fanfare: Summon 2 copies of Guileless Newsie and set their attack and
defense to X/Y. X and Y are this follower's attack and defense. Evolve: Give all other
allied followers on the field Bane.
```

这里 `X/Y` 在前，定义在后（`X and Y are this follower's attack and defense.`）。

**问题**：

1. 设计 3 的 5.4 节说「变量符号表后置定义消解 Pass」。但 `X/Y` 出现在 `set their attack and defense to X/Y` 里，
   这是一个 **StatMod 槽位**，不是 ValueExpr 槽位。怎么处理？
2. 变量定义句 `X and Y are ...` 本身**不产生任何动作**，它是纯声明。
   在 Stage 3 解析时，它应该被识别成什么节点？还是 Stage 4 之前就剥离掉？
3. 如果变量定义句被剥离，那**反向验证**时怎么把它还原回来？（否则渲染结果会和原句不等）

---

## 问题 5：反向验证的可行性 —— 我认为这是最大风险

设计 3 说：

> 要求归一化后的字符串 **100% 字节级相等**。

**但实测样本里存在这些情况**：

```
① 一条原文包含多段不同 Timing
   "Fanfare: Do this 3 times: \"Deal 2 damage to all followers.\" Ward During your turn,
    whenever this follower takes damage but isn't destroyed, deal 1 damage to the enemy leader.
    Super-Evolve: Fully restore the defense of this follower."

② 同义但结构不同的写法
   "Select an enemy follower on the field and deal it 2 damage."
   vs (被动式) "damage a selected enemy follower"

③ 原文里有纯声明句
   "X and Y are this follower's attack and defense."
```

**问题**：

1. **AST → 英文的渲染顺序**必须和原句完全一致。但原句里 `Ward` 这个词出现在两个能力**中间**，
   AST 里 `Ward` 是一个独立的 `KeywordAction`，它会渲染到哪里？
2. 三个 Timing（Fanfare / 常驻 / Super-Evolve）混在一句里，渲染时如何保证段落顺序和原文一致？
3. 如果某张卡的原文有**拼写错误或语法瑕疵**（官方数据常见），渲染器必须原样复现这个错误才能通过验证。
   这是否意味着渲染器要记住「原文长什么样」？那验证就变成了循环论证。
4. **有没有实测过**：用现有 AST 跑一遍反向验证，通过率是多少？
   我在 `docs/33` 也犯过「声称 100% 但没实测」的错，所以这次必须先看到数字。

---

## 问题 6：28 个骨架的实测覆盖率

设计 3 说「1450 个去重句子，100% 可以由 4 层共 28 个语法产生式完全覆盖」。

**但设计里没给覆盖率的实测数据。**

**问题**：

1. 这 28 个产生式，是把 1450 句**逐句套过一遍**得出的，还是分析归纳后**声称**的？
2. 能否给出**每个产生式覆盖多少句**的统计？
3. 是否存在「一个句子同时匹配多个产生式」的情况？如果有，按什么优先级选？

我附上了全量 1450 句（`_for_gemini_all_sentences.txt`），可以直接用来验证。

---

## 问题 7：`and` 的类型系统如何在 Lexer 层落地

设计 3 说 `and` 连接**同类型的语法节点**，判据是「当前在解析什么类型的列表」。

**但 Lexer 阶段还不知道当前在解析什么** —— 那是 Parser 的事。

**问题**：

1. `and` 应该被 Lexer 输出成什么 Token？普通的 `TokenKind.Word`？还是专门的 `Conjunction`？
2. 如果 Parser 在解析 `List<Grantable>` 时遇到 `and`，它怎么知道「下一个 Grantable 从哪开始」？
   是靠 `Expect(Grantable)` 的解析函数自己跳过 `and`，还是 `and` 作为一个明确的边界？
3. 举个实例：`Give it +1/+0, Rush, and Ward.` —— 这里既有逗号又有 `and`（牛津逗号）。
   列表解析器怎么统一处理 `,` 和 `, and` 两种分隔？

---

## 问题 8：失败粒度的定义

设计 3 说「零兜底」，但没说失败时**卡片状态**是什么。

**问题**：

1. 一张卡有 3 条能力，第 2 条解析失败。这张卡的状态是：
   - 整张卡 `Failed`（3 条都不用）
   - 还是 2 条可用 + 1 条失败？
2. 如果是整张卡 `Failed`，那这张卡在对局里怎么表现？
   - 不出现在牌组可选列表
   - 已组进牌组时拒绝开局
   - 还是以「白板卡」形式出现？
3. 实测：当前 982 张卡里 691 张有 problems。如果严格执行零兜底，**这批卡会全部不可用**。
   这个后果能接受吗？需要一个「分阶段上线」策略吗？

---

## 问题 9：实施依赖顺序

设计 3 给了 5 步 5 天。但有个依赖问题：

```
Step 1  闭环词典 + Tokenizer        ──┐
Step 2  TargetPhraseParser          ──┤
Step 3  28 骨架 + PrefixParser       ──┤
Step 4  Stage 4 控制流 Pass          ──┤
Step 5  双向还原验证                 ──┘
```

**问题**：

1. 设计 3 把「双向还原验证」放在**最后**。但没有验证器，怎么知道 Step 3 写的 28 个骨架是对的？
   我倾向**先做验证器**（用它跑现有 AST，建立基线），再重写。你怎么看？
2. Step 1 的「闭环词典」需要卡名。但实测 `cards_eng_flat.json` 的卡名只有 982 个，
   **衍生物（Token）名在哪里？** 卡池里 `Summon a Knight` 的 `Knight` 是一张没有卡号的 token，
   它不在 `cards` 数组里。这部分词典从哪来？

---

## 附加说明

### 关于 AST 结构

我们的 AST 已定稿（见 `docs/37` 第二部分）：

```
AbilitySet { Normal[], Evolved[], SuperEvolved[] }
Ability { Timings[], Condition, Costs[], Body[] }
ActionNode { Verb, Target, Condition, SourceLine }

19 种动作节点：Damage/Heal/Buff/Draw/ZoneMove/Counter/Keyword/Evolve/
                Transform/CostChange/Modify/InvokeSkill/Plain/
                Sequence/If/Repeat/Choose/SelectModes/Wrapped

TargetSpec { Owner, Zone, Where, Mode, Count, MinCount, Sort, SortDescending, RequireNonEmpty }
Predicate  { Op, Items, Operand, Property, Compare, Right }
ValueExpr  { IsConst, Scalar, Op, Args }
```

**如果设计 3 的方案需要 AST 增加字段，请明确指出加什么、加在哪。**

### 关于范围

本文只涉及**英文解析器**。运行时的执行器补齐不在本次讨论范围。