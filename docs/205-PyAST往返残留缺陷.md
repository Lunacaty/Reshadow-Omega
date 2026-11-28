# 205 · PyAST DSL 往返残留缺陷清单

> 当前状态：**672 / 1021** 张卡往返一致。
> 本文按**缺陷类型**归档剩余 349 张失败卡，每类只保留 2 张代表卡。
> 生成方式：逐卡 `Print → Parse → Print`，比对两次打印的文本逐行差异。

---

## 一、ERR 类（解析直接报错，22 类）

### E1 · `on(...)` 缺少右括号（7 张）

   10151110  午夜眷属·埃拉尔  第 5 行：on 缺少右括号
   10534110  漫步的《愚者》·琳库露  第 12 行：on 缺少右括号

原因：`on(<target>)` 里的目标自身可能带括号（`where (...)`），
`ParseTarget` 提前吃掉外层收尾括号。

### E2 · 未知动作：`turn_end` / `last_words` / `fuse` / `crest`（多张）

   10172320  改境的重启  未知动作：turn_end
   10242210  炎龙之剑      未知动作：last_words
   10213310  花园的指引    未知的触发头：fuse

原因：`turn_end` / `last_words` 出现在**块内**（如 grant_ability 的子能力），
但 `ParseStatement` 只把它们当触发头，没有对应的语句分支。
`fuse` 段同理，属于卡级声明而非能力。

### E3 · 未知动作：`from` / `cost` / `life`（各数张）

   10321120  剑圣的同胞  未知动作：from
   10331110  真理的肯定者  未知动作：cost
   10341110  侮蔑的肯定者  未知动作：life

原因：`remove_keyword <kw> from <t>` / `modify_cost ... by <expr>` 的后续词被当成新语句。
说明这些语句的**参数收集提前结束**了。

### E4 · 未知动作：（空，21 张）

   10051310  混沌诅咒   第 7 行：未知动作：
   10144110  灼热的安纳缇玛·班德奈特  第 8 行：未知动作：

原因：某行以非标识符开头（多半是 `(` 或 `+`），`TakeIdent()` 返回空串。

### E5 · 能力头末尾缺少冒号（7 张）

   10323110  篡夺的团结者  第 5 行
   10324120  空绝的显现·奥克托丽丝  第 11 行

原因：触发头的行内修饰词吃掉了本该属于 `:` 之前的内容。

---

## 二、DIFF 类（能解析，但再打印文本不同，29 类）

### D1 · 表达式型数值退化成常量（影响最大）

| 子类 | 代表卡 | 原文 | 回读 |
|---|---|---|---|
| deal | 10113120 薰交的天宫·巴克伍德 | `deal count(self:hand All) damage` | `deal 1 damage` |
| deal | 10133110 黎明炼金术师·诺诺 | `deal ctr:earth_sigil damage` | `deal 1 damage` |
| restore | 10111130 深奥的妖精守护圣兽 | `restore count(self:hand All) life` | `restore 1 life` |
| restore | 10342110 侮蔑的祈祷者 | `restore (prop:MaxLife($self) - prop:Life($self)) life` | `restore 1 life` |
| buff | 10114130 起源剑师·阿玛兹 | `+count(...)/+count(...)` | `+1/+1` |
| set_stats | 10233310 帕梅拉的舞蹈 | `to (prop:Attack($item) * 2)/(...)` | `to 1/1` |
| set_stats | 11023110 安逸爱好家 | `to prop:Attack($self)/prop:Life($self)` | `to 1/1` |
| repeat | 10313310 驱逐的死矢 | `repeat ctr:combo times:` | `repeat 1 times:` |

**根因**：`ParseNumExpr` 只认裸数字与 `ctr:` 前缀，不认识
`count(...)` / `prop:...` / `(... * 2)` / `(...)` 括号表达式，统一返回 `Const(1)`。

### D2 · where 子句里的复合条件被简化

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10104110 勇武的堕天使·奥莉薇 | `(other than itself and not is Evolved and is Follower)` | `(other than itself and is Follower)` |
| 10341120 风雪龙人 | `(is Damaged and is Follower)` | `(is Follower and is Follower)` |
| 10264120 呜咽的圣骑士·维尔伯特 | `(is Follower and has ward)` | `is Follower` |
| 10332210 真理的研究设施 | `(is Follower and is CostModified)` | `(is Follower and is Follower)` |

**根因**：`ParseWhereTokens` 只认 `is Follower/Spell/Amulet`、`has trait`、`has clan`、`other`，
其它 `is Xxx` 状态词一律当成 Follower。

### D3 · 目标池的量词与排序丢失

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10103310 神之雷霆 | `sort=Attack-desc Random(1)` | `Choose(1)` |
| 10162310 / 10572310 | `history=DestroyedThisMatch sort=BaseCost-desc Random(1)` | `Choose(1)` |
| 10164110 裁决的安纳缇玛·罗德欧 | `distinct Random(3)` | `Choose(1)` |
| 10303210 试炼的石板 | `duplicates All` | `Choose(1)` |

**根因**：`DirectTarget` 不解析 `sort=` / `history=` / `distinct` / `duplicates`，
量词只认紧跟的 `Choose/Random/First`。

### D4 · 具名卡目标的信息丢失

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10022120 魔煌的诡谲者·拉斯提 | `card:Rusty, Luxcard Trickster#10022120@self:deck All` | `card:Rusty , Luxcard Trickster#0@self:board All` |
| 10144130 龙人演义·卧龙 | `card:Supreme Golden Dragon#90044110@self:board All` | `...#0@self:board All` |

**根因**：卡名里的逗号被当成分隔符；`#id` 的值解析后又被清零。

### D5 · 触发头的条件丢失

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10153110 蓝蔷薇千金·赛蕾丝 | `if is SuperEvolved($self):` | `if true:` |
| 10174110 崭新的少女·欧丝 | `if count(self:hand All) <= 5:` | `if true:` |
| 10201110 双刀哥布林 | `fanfare if count(...) >= 1:` | `fanfare:`（条件整个消失）|
| 10154120 剧毒公主·美杜莎 | `strike if not is AttackedLeaderLastTurn($self):` | `strike:` |

**根因**：`ParseBoolExpr` 对 `is SuperEvolved($self)` / `count(...)` 这类形态解析失败，
静默返回 `BoolExpr.True`。

### D6 · 事件名大小写/分支不全

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10032120 魔焰毁灭者 | `on_spellboost:` | `on_play:` |
| 10131110 符文剑操控师 | `on_spellboost:` | `on_play:` |

**根因**：`CoreEvent` 里没有 `OnSpellboost`，打印器输出的名字反向查不到。

### D7 · 时长后缀丢失

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10444120 世界的伙伴·佐伊 | `grant_keyword damage_cap(0) to ... [dur=UntilEndOfOpponentTurn]` | 无 `[dur=...]` |

**根因**：`TryDur()` 在某些语句里没被调用。

### D8 · 目标附加标记丢失

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10123310 触手撕咬 | `select opponent:board +leader Choose(1)` | `select opponent:board Choose(1)` |
| 10972310 屈辱流放 | `... and has bane` | `... and is Follower` |

**根因**：`+leader` 后缀未解析；`has bane` 这类关键词过滤未处理。

### D9 · `is` 状态词被误判

| 代表卡 | 原文 | 回读 |
|---|---|---|
| 10203110 联结的天使·蕾娜 | `where (not is Evolved and is Follower)` | `where is Follower` |

**根因**：与 D2 同源。

---

## 三、按修复收益排序的建议顺序

| 优先级 | 类型 | 影响张数 | 修法 |
|---|---:|---|---|
| 1 | D1 表达式数值 | ~120 | `ParseNumExpr` 支持 `count(...)` / `prop:...` / 括号算术 |
| 2 | D5 条件丢失 | ~90 | `ParseBoolExpr` 支持 `is Xxx($slot)` / `count(...) op N` / `not is ...` |
| 3 | D2/D9 where 复合条件 | ~60 | 扩展 `ParseWhereTokens` 的状态词表 |
| 4 | D3 量词与排序 | ~50 | `DirectTarget` 补 `sort=` / `history=` / `distinct` / `duplicates` |
| 5 | E1/E5 括号配对 | ~15 | `ParseTarget` 的括号配对 + 触发头冒号 |
| 6 | D4 具名卡 | ~12 | 卡名逗号 + `#id` 保留 |
| 7 | D6 事件名 | ~18 | 打印器/解析器统一事件名表 |
| 8 | D7/D8 后缀 | ~10 | `TryDur()` 补调、`+leader` / `has <kw>` |
| 9 | E2/E3/E4 | ~40 | 块内触发头、参数收集边界 |

---

## 四、当前已达标的部分

往返一致的 672 张覆盖了这些形态：

- 普通 `fanfare` / `last_words` / `evolve` / `super_evolve` / `aura` / `strike`
- `modes Choose/Random/Sequence` + `option N:` 块
- `if / else` 缩进块（条件为简单计数器比较时）
- `grant_ability` / `grant_counter_ability` 块级嵌套
- `destroy` / `discard` / `banish` / `draw` / `tutor` / `bounce` / `move`
- `reanimate(n)` / `summon` / `add_to_hand` / `spawn_copy` / `gain_crest`
- `buff` / `set_stats` / `swap_stats` / `grant_keyword` / `silence`
- 纹章 / 信仰 / 激奏 / 结晶四个子卡段

---

## 五、一个必须保留的机制

解析器里有两层防死循环护栏，**不要删**：

```csharp
// 主循环：无进展就强制推进
int guard = _pos;
var node = ParseStatement();
if (_pos == guard) { Error("语句无进展，强制跳过"); _pos++; }

// 最外层：步数预算
private int _budget;
private void ConsumeBudget()
{
    if (_budget-- <= 0) throw new LangException("AST 解析超出步数预算，疑似死循环");
}
```

初版没有这两层，某分支返回 null 却不消费 token 时整机会挂死而不是报错。
