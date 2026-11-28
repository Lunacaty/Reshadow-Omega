# 测试集 AST 语义核对报告

> 基线：main = `ac71bc4`
> 对象：`game/data/cards/testset_cards.json`（30 张，要素覆盖驱动）
> 方法：逐张编译 → 打印完整 AST → 与卡面原文逐句比对语义
> **未做任何修复**，本报告只做核对。

---

## 一、总体结论

| 分类 | 张数 | 占比 |
|---|---|---|
| ✅ 语义一致 | 22 | 73% |
| ❌ 语义不一致 | **7** | 23% |
| ⚠️ 存在缺陷但可接受 | 1 | 3% |
| **合计** | **30** | |

## 二、缺陷的性质：编译器按语法形式硬塞语义，不校验语义是否成立

7 处缺陷不是随机 bug，而是同一个模式的 7 次复发：

> 编译器看到一个熟悉的**语法形状**，就直接产出对应的 AST，
> 而不检查「这个形状在这句话里表达的是不是那个语义」。

例如 `+X/+X` 与 `+2/+2` 都是 `StatMod` token，编译器一律按「攻击/生命」拆斜杠 ——
在 `+X/+X` 里两侧是同一个变量，拆出来就变成 `X/X` 除法。

---

## 三、7 处语义不一致（按危害排序）

### D-1 `Amataz, Origin Blader` — `+X/+X` 被编成除法，结果恒为 1/1

**卡面**：
```
Fanfare: Give this follower +X/+X. X is the number of Pixie followers in your hand.
```

**实际 AST**：
```
[OnPlay] cond=true
    modifystats Add count(self:hand where Pixie and Follower)
                   / count(self:hand where Pixie and Follower)
                to slot:$self
```

**问题**：`+X/+X` 的攻击与防御是**同一个变量**，但编译器按 `+2/+2` 的斜杠规则拆开，
把 `X/X` 解析成了除法表达式。分子分母恒等，结果永远是 **+1/+1**。

**正确语义**：攻击 +X、生命 +X（X = 手牌中 Pixie 随从数）。

**危害**：直接算错数值。手牌 3 张 Pixie 时该是 +3/+3，实际 +1/+1。

**根因**：`ActionParser` 解析 `TokKind.StatMod` 时无条件按 `/` 切分左右两侧。

---

### D-2 `Sinciro, Heir to Usurpation` — `differently named` 用错数据源，且主战者被重复攻击

**卡面**：
```
Fanfare: Deal X damage to all enemies.
        X is the number of differently named cards Fused to this card.
```

**实际 AST**：
```
[OnPlay] cond=true
    deal count(self:board distinct) damage to opponent:board +leader
    deal count(self:board distinct) damage to opponent:leader      ← 重复！
```

**问题 1**：`X` 的来源错了。卡面说「融合到**这张卡**上的不同名卡」，
实际用的是「**我方场上**不同名的卡数」。应读实体级计数器 `fuse_kinds`。

**问题 2**：`all enemies` 已经被第一条展开成 `opponent:board +leader`，
第二条又单独打一次主战者 —— 主战者总共受 **2X** 点伤害，应为 X。

**危害**：伤害数值错误 + 主战者伤害翻倍。

---

### D-3 `Shakdoh, Nightblossom` — `Draw X` 读了一个从未被定义的计数器 `X`

**卡面**：
```
Fanfare: Do this 2 times: "Return your hand to deck. Draw X cards.
        X is the number of cards you returned. ..."
```

**实际 AST**：
```
[OnPlay] cond=true
    loop Times 2 do
        move self:hand All to Deck
        move self:deck First n=ctr:X to Hand          ← ctr:X 是空槽
        if maxgroup(self:hand) >= 4 then ...
```

**问题**：`X is the number of cards you returned` 应当绑定到计数器
`cards_returned_to_hand`（该计数器的**写入点**已在 Step 5 补上），
但变量绑定没有生效，最终读的是一个从未被赋值的 `X`。

**危害**：`X` 恒为 0，一张牌都抽不回来。

---

### D-4 `Obsessed Test Subject` — 条件漏掉 `allied` 限定与本局累计语义

**卡面**：
```
When this follower enters the field,
  if at least 5 other ALLIED copies of Obsessed Test Subject
     have entered the field THIS MATCH,
  destroy all enemy followers.
```

**实际 AST**：
```
[OnEnterField] cond=(true and count(card:Obsessed Test Subject where other than itself) >= 5)
    move opponent:board All to Cemetery
```

**问题**：
1. 缺 `allied` —— 应只数**我方**的副本，现在把对方的也算进去了
2. 缺 `this match` —— 应数「**本局入场过**的」，实际数的是「**当前活在场上的**」

**危害**：条件过松（对方副本计入）且过严（已死亡/离场的副本不计），两头都错。

---

### D-5 `Sandalphon, Primarch Successor` — `Invoke` 的 `ActiveZone=Deck` 丢失

**卡面**：
```
Activates in deck. At the start of your turn,
  if allied followers have evolved at least 6 times this match, Invoke this card.
```

**实际 AST**：
```
[TurnStart] cond=(true and ctr:evolve_count >= 6)
    move slot:$self All n=1 to Board
```

**问题**：`Activates in deck`（`ActiveZone=Deck`）没有出现在 `Trigger` 上。
没有它，这条能力在**手牌**里也会被触发，把手牌中的卡直接搬上场。
满场拦截也因此绕过（`MoveEntity` 的牌库→战场特例不会命中）。

**危害**：任何持有该卡的手牌都会在回合开始时自动上场。

---

### D-6 `Mjerrabaine, Great Manifest` — `When you gain this crest` 被编成 `OnPlay`

**卡面**：
```
When you gain this crest, replace your deck with a deck of 40 cards.
```

**实际 AST**：
```
[OnPlay] cond=true
    replace deck with a deck of 40 cards
```

**问题**：这条能力的时机是「**获得这个纹章时**」，不是「打出这张卡时」。
`OnPlay` 意味着它只在这张卡被从手牌打出时执行一次，
而纹章可能通过完全不同的途径被获得（对方给予、能力生成）。

**危害**：换牌库的时机错误；若该纹章不走「打出」途径获得，效果永不触发。

---

### D-7 `Octrice, Hollowness Manifest` — `advance` 方向反了，且参数非法

**卡面**：
```
Countdown (8)
Whenever you play or Fuse a Loot card, advance this crest's count by 1.
Last Words: Add a Remnant of Hollowness to your hand.
```

**实际 AST**：
```
[PassiveAura] cond=true                                  ← Countdown (8) 的装配
[OnPlay] cond=true
    counter countdown Add -1 of slot:$self              ← 方向反 + 参数非法
[OnDestroy] cond=true
    spawn 1 Remnant of Hollowness to Hand
```

**问题**：
1. `advance` 是**推进**（计数 +1），实际产出的是 `Add -1`（倒退）
2. `of slot:$self` 不是 `ModifyCounterNode` 的合法字段，属于解析残留
3. 触发时机 `[OnPlay]` 也不对 —— `Whenever you play or Fuse a Loot card`
   应是 `OnPlay` **监听器**（监听别的卡），不是本卡的入场曲

**危害**：纹章计数只减不增；触发时机错误。

---

## 四、⚠️ 存疑 1 张

#### 存疑项：Striker Artifact 的分档表结构（实为通过）

**实际 AST**（结构完全正确）：
```
[OnFuse] cond=true
    if ctr:fuse_cost in [1,1] then transform slot:$self into Ominous Artifact α
    else if ctr:fuse_cost in [2,2] then transform slot:$self into Ominous Artifact β
    else if ctr:fuse_cost >= 3 then transform slot:$self into Ominous Artifact γ
```

判据（`fuse_cost`）、动作（`Transform` 而非 `Spawn`）、档位链（降序 Conditional）全部正确。
`α/β/γ` 打印正常，说明未丢。**此条实际通过**，仅记录以备后查。

---

## 五、22 张语义一致的（逐条已核对）

| 卡 | 核对要点 |
|---|---|
| `Indomitable Fighter` | Fanfare/Evolve/Super-Evolve 三时机、`X is the number` 与 `all enemy followers` 均正确 |
| `Detective's Lens` | `Countdown (2)` 独立 PassiveAura、`Engage: 自毁 + 选友方 + 给 Rush` 顺序正确 |
| `Bug Alert` | 法术正文无头 → `OnPlay`；`3 attack or less` 过滤正确 |
| `Prostrating Coward` | `When enters field`（`OnEnterField`，非 Fanfare）+ `Bane`/`Ward` 两个 PassiveAura；**Crystallize alt 模式编译出 Countdown+LastWords** |
| `Shoddy Plaything` | `Draw 3` + `Ward`；**Accelerate alt 模式编译出 Summon 自身** |
| `Aria, Lady of the Woods` | `Gain Crest` 节点带 **CrestDef**（`OnEnterField` → 给 Pixie 上 Storm） |
| `Witch's New Brew` | `If Overflow` → `ConditionalNode`，**Otherwise 正确进 Else 分支** |
| `Runeblade Conductor` | `X is your Combo count` → `ctr:combo` |
| `Blaze Destroyer` | `Activates in hand` + `On Spellboost: Reduce cost -1` |
| `Godwood Staff` | `At the end of your turn` + `Combo (3)` 代价；`select another` 正确排除自身 |
| `Edelweiss` | `Earth Rite (2)` 作代价 + `Evolve this`；`When this follower evolves` → `OnEvolve` |
| `Reno` | `Clash` → `OnClash`；`Can attack 2 times` 编成 `max_attacks_per_turn` |
| `Ghost` | `Storm` + `When leaves field → banish it`（`$trigger`）+ `TurnEnd → banish this`（`$self`） |
| `Slaus` | `Ambush`；`At the end of your turn, if evolved` → `TurnEnd` + 条件 |
| `Pascale's Dance` | `Earth Rite (10)` 代价 + `Double` → `Set prop:Attack*2 / prop:Life*2` |
| `Glittering Gold` | `Select a Mode` → `BranchModeNode Choose pick 1`，三选项齐全 |
| `City of Babelon` | `Countdown (1)` + `in sequence` → `BranchModeNode Sequence` |
| `Adventurers' Guild` | `Draw a follower`（类型限定）+ `Engage` 三动作顺序 |
| `Ancient Cannon` | `Whenever you Fuse` → `OnFuse` 监听器 + `random enemy follower` |
| `Gear of Ambition` | `When you Fuse to this card, transform it into Striker Artifact` + `Can't be played` |
| `Yuna, Occult Hunter` | `Ward` + `Last Words` 两卡并列 Add |
| `Striker Artifact` | 见第四节 |

---

## 六、缺陷根因归类

| 根因 | 涉及 | 说明 |
|---|---|---|
| **按语法形状硬塞语义，不校验** | D-1、D-4、D-6 | 见到 `StatMod` 就拆斜杠；见到 `if at least N` 就只生成计数比较；见到无头段落就落 `OnPlay` |
| **数据源选错** | D-2、D-3 | `differently named` 该读 `fuse_kinds` 却读了场上；`X is the number of ...` 变量绑定未生效 |
| **时机头未识别** | D-6、D-7 | `When you gain this crest` / `Whenever you play or Fuse` 都落成了 `OnPlay` |
| **区域标记丢失** | D-5 | `Activates in deck` 未写进 `Trigger.ActiveZone` |
| **方向/符号错误** | D-7 | `advance`（+1）被编成 `Add -1` |
| **重复展开** | D-2 | `all enemies` 已含 leader，又单列一条 leader |

---

## 七、核对方法（可复现）

1. `testset_cards.json` 逐张取出 `eng_text` 与 `alt_modes`
2. 用官方卡池建 `Lexicon`（982 个 `name_eng` + 9 个 battle keyword + 兵种/职业）
3. `EnglishCompiler.Compile(text, altModes, cardName)`
4. `AstEnglishPrinter.PrintNode` 递归打印完整 AST（含 `ConditionalNode.Then/Else`）
5. 与卡面逐句人工比对

原始 AST 转储：`game/.tmp_ast_dump.txt`（13,599 字符）

---

## 八、建议修复顺序

| 序 | 缺陷 | 理由 |
|---|---|---|
| 1 | **D-1 `+X/+X`** | 数值直接算错，影响所有带 `+X/+X` 的卡 |
| 2 | **D-2 Sinciro** | 主战者伤害翻倍，对局结果错 |
| 3 | **D-7 Octrice** | 方向反 + 时机错 |
| 4 | **D-5 Sandalphon** | 手牌卡会自动上场 |
| 5 | **D-3 Shakdoh** | X 恒 0 |
| 6 | **D-4 Obsessed** | 条件两头都错 |
| 7 | **D-6 Mjerrabaine** | 时机错 |