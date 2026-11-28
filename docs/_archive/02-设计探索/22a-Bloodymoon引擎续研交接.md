# Bloodymoon 引擎续研交接

> 用途：接手者只读本文即可获得全部上下文，不需要重新考古。
> 项目路径：`E:\text\godotGame\bloodymoon`

---

## 一、这是什么

一个 Godot 4 + C# 的影之诗复刻尝试，**2,278 行，未完成，已弃坑**。

弃坑的原因不是想法错，是**类型信息丢失导致复杂度失控**。

本文的目的：把里面值得留的东西、和必须避开的病因都写清楚，供新引擎设计参考。
**不要直接在这个项目上继续开发**——它已判定为失败品，价值仅在于设计取经。

---

## 二、代码地图（实际文件，非规划）

```
Core/
  GameServer.cs            190   对局初始化、回合推进
  GameState.cs             104   实体表、RNG(带种子)、PowerHistory
  Entities/Entity.cs       103   Tag 字典 + Trait 集合
  Actions/
    GameAction.cs           30   抽象基类：SourceEntityId / TargetEntityId / Context
    ActionManager.cs       113   Action 队列 + Listener 分发
    DamageAction / HealAction / DrawAction / SummonAction
    BuffAction / BattleAction / MoveToField / MoveToHand
    AddCrestAction / PlayCardAction / PowerLogEntry
  Effects/
    Effect.cs                9   {Type, Selector, SubEffects, Params:Dict<string,string>}
    EffectGroup.cs           9   List<Effect>
    EffectInterpreter.cs   152   把 EffectGroup 转成 Action 列表
    EffectsManager.cs       67
  Systems/
    CardDefinition / CardLoader / CrestDefinition
    Filter/{Criterion, FilterData, FilterEngine}      漏斗式筛选
    Selector/{SelectorData, SelectorUtils}            选择器
    Sort/{SortData, SortEngine}                       排序（有 bug，见 4.4）
    ValueProvider/{ValueProviderDefinition, VPEngine} ★递归值树
    Listener/{ActionListener, ActionListenerManager}
    TargetRequest.cs                                  回调式目标请求
  Triggers/
    Trigger.cs / TriggerManager.cs / TriggerMatchEngine.cs / ChangeCondition*.cs
  Enums/{GameTag, Zone, Entitytype, ChangeType}
```

另有 4 份设计笔记：`class_design.txt` / `design.txt` / `effect.txt` / `task.txt`。

---

## 三、值得继承的三个设计

### 3.1 ValueProvider 递归树 ★★★ 最有价值

```csharp
public class ValueProviderDefinition {
    public string Type;                        // Fixed / Count / Property / Condition
    public SelectorData Selector;              // 从哪个集合取
    public int Sign = 1;
    public ValueProviderDefinition? Multiplier;     // 这四个让"值"变成算术表达式
    public ValueProviderDefinition? Divisor;
    public ValueProviderDefinition? Offset;
    public ValueProviderDefinition? ComparedValue;  // 三元运算
    public ValueProviderDefinition? CompareValue;
    public ValueProviderDefinition? TrueResult;
    public ValueProviderDefinition? FalseResult;
}
```

`VPEngine.GetValue` 递归求值。所以 `(场上随从数 × 2) + 若(墓地>=10)则3否则0` 完全是数据，不是代码。

**对比：** 影之诗1 用字符串表达式 `{me.inplay.class.bp}`，解析后本质也是建树；多数同类项目用扁平枚举 `ValueKind`，只能取单值不能算。

### ⚠️ 订正（见 docs/23 第 9.1.4 节）

本文最初给 VP 打 ★★★ 并建议「直接照搬」，**这个评级偏高，现降为 ★★**。原因：

`Multiplier / Divisor / Offset` **不是运算符，是三个固定位置的修饰器**。`VPEngine` 的求值顺序写死为
`((基础值 × M) ÷ D) + O) × Sign`，因此**无法表达 `(a+b)×c`**——`b` 只能作为 Offset 加到 `a` 上再乘 M。
另外叶子靠 `Params` 字符串字典取值（`Params["Value"]` / `["Tag"]` / `["Operator"]`），把第 4.1 节批判的
「万能 bag」原封不动复现了一遍；`Bigger` 的实现是 `>=` 而非 `>`，无法区分两者。

**正确的继承方式**（新引擎已按此实现，见 `Ast/ValueExpr.cs`）：

| 要继承的 | 要抛弃的 |
|---|---|
| 「数值应当是一等公民、可用递归树表达」这个**思想** | 三个修饰器伪装成表达式树 |
| 叶子必须强类型 | `Params` 字符串字典 |
| | 写死的求值顺序 |

新引擎的 `ValueExpr` 用 `Arith(Left, Right, ArithOp)` 二元自由组合，已覆盖 VP 表达不了的
`(a+b)×c` / `Sum` / `Extreme` / 链式三元 / `Clamp`，且 `CompareOp` 明确区分 `Gt` 与 `Ge`。

### 3.2 PowerLog 事件溯源 ★★

`PowerLogEntry` 记录 `{EntityId, Tag, OldValue, NewValue}`，`Entity.SetTag` 时写入 `GameState.PowerHistory`，并触发 `OnLogGenerated` 事件。

原作者在 `effect.txt` 里的原话：

> 召唤/抽牌效果的VP新建方式 "Affected/Summon/Draw"，**事后查询历史 Log 寻找经由此效果被影响的实体**

**比委托回调强在哪：**
- 战斗可回放、可序列化（回调链不行）
- 「本回合被这张卡效果影响过的随从」→ 查 Log 即可
- 联机同步、bug 复现、AI 推演都能直接复用 Log
- 影之诗1 做不到，它靠状态快照比对做联机一致性校验（笨重）

### 3.3 动作对象化 + Listener 订阅 ★★

每个 `GameAction` 是对象，`ActionManager` 统一排队串行执行，`ActionListenerManager` 按 `typeof(action)` 查表分发。

**比影之诗1 强：** 后者有 `Skill_*` 260 个类 + `NetworkSkill_*` 102 个类，**双份实现**（`CreateSkillFactory` 里每个 case 都是 `if (!network) return new Skill_x(); return new NetworkSkill_x();`）。Bloodymoon 只需一套。

---

## 四、弃坑的真实病因（必须避开）

### 4.1 Effect 是万能 bag —— 主因

```csharp
public class Effect {
    public string Type;                        // 字符串，无编译期检查
    public SelectorData Selector;
    public List<EffectGroup>? SubEffects;
    public Dictionary<string, string> Params;  // 一切参数塞字符串字典
}
```

`EffectInterpreter` 里必然到处 `Params.ContainsKey("After")` / `int.Parse(Params["Count"])`。
**参数无类型、无校验、拼错运行时才炸。** 这不是"逻辑复杂"，是类型系统被放弃了。

→ 新设计：AST 必须**强类型**，每个动作有独立参数类，不是字典。

### 4.2 控制流塞进数据字段

```csharp
if (!parallelEffect.Params.ContainsKey("After")) { ...提交上一批... }
else if (parallelEffect.Params["After"] == "True") { ... }
```

用 `"After"="True"` 表达"顺序执行"，用 `ManualSelect`/`RandomSelect` 当语句用。
**控制流硬编码进字段 → 卡片一复杂就失控。**

→ 新设计：控制流用**块结构**（`if / else / repeat / choose`），不做成字段标志。

### 4.3 没有 DSL，直接吃 JSON

无 lexer/parser，卡牌作者要手写嵌套 JSON + 魔法字符串。DIY 无从谈起，自己改卡也痛苦。

### 4.4 具体 bug（说明当时没在跑状态回放）

```csharp
// SortEngine.cs —— 所有 OrderBy 都没赋值回去，排序完全无效
pool.OrderBy(entity => entity.GetTag(GameTag.ATK));   // 应为 pool = pool.OrderBy(...)
```

```csharp
// ChangeConditionEngine.cs —— EXIST 分支直接 break，什么都不校验
case ChangeType.EXIST:
    break;
```

```csharp
// ActionListenerManager.cs —— 只有 3 个动作能注册监听，其余全部 throw
"DAMAGE" => typeof(DamageAction), "HEAL" => typeof(HealAction),
"SUMMON" => typeof(SummonAction), _ => throw new ArgumentException(...)
```

```csharp
// Entity 全部用 Dictionary<string,int>，字符串键拼错静默返回 0
public int GetTag(string tag)   // 不存在 → 返回 0，无异常无告警
```

---

## 五、新引擎的设计结论

### 5.1 三层取长

| 来源 | 取 | 弃 |
|---|---|---|
| **影之诗1** | 102 个原子动词全集、70+ timing、`SkillPreprocess` 生命周期语义、11,866 行真实卡数据 | 362 类双份实现、215 行 target switch、823 个 filter 类、委托回调 |
| **Bloodymoon** | **VP 递归算术树**、**PowerLog 事件溯源**、动作对象化 | 万能 Effect bag、`Params["After"]` 控制流、无 DSL |
| **影之诗 WB（2代）** | 护符启动 Act、纹章 Crest、信仰 Faith、超进化、奥义 —— 必须一等公民 | 影之诗1 完全没有这些 |

### 5.2 核心形状

```
Ability = { Timing[]，Condition(VP树)，Cost(Preprocess)，Target(谓词+选择器)，Action[102动词] }
        —— 全部是数据，无委托、无代码

执行 = Action 对象 → ActionManager 队列 → 每次入队写 PowerLog
触发 = 遍历 Log 新条目 → TriggerMatchEngine 匹配 → 进待机列

单机 / 联机 / 回放 / AI推演 = 同一套 Action 流，只换 IExecutionSink
```

### 5.3 target 必须是「谓词 × 选择器」两段

- **谓词**：`card_type=unit & clan=x & cost>=3` → 纯布尔函数
- **选择器**：`all` / `random(n)` / `choose(1,n)` / `first` → 作用在谓词结果上

任意组合，新增维度零代码。这正是影之诗1 `character=me&target=inplay&card_type=unit&select_count=1` 的本质，但它用 215 行 switch 写坏了；Bloodymoon 的 `FilterData.Criteria[]` 漏斗 + `SelectorData` 方向其实是对的。

### 5.4 语法：块式，一技能一块

弃用影之诗1 的六元组平行数组（`skill,timing,condition,target,option,preprocess` 靠逗号对齐，漏一个逗号整卡错位且不报错）。

```
when play:
  if {me.board.count} >= 3:
    damage 3 to enemy.board.all
  else:
    draw 1
```

### 5.5 工具链目标

- 图形（Scratch 积木）→ 文本：**单向生成**
- 表单式卡片编辑器
- 不要求语言 ↔ 图形完美双向转换

---

## 六、给接手者的三条纪律

1. **AST 强类型**。任何用 `Dictionary<string,string>` 存效果参数的设计都视为回归。
2. **不静默失败**。找不到 tag / 解析不了 / 动作未实现 → 记录并报告，禁止返回默认值。
3. **事件日志优先于回调**。任何"当 X 发生时做 Y"都应先从 PowerLog 查询，而不是注册委托。

---

## 七、进度状态

- Bloodymoon：**只读参考，不继续开发**
- 新引擎落点：`E:\text\reshadow\game\`（Godot 4 + C#）
- 影之诗1 真卡数据已解出：`E:\text\reshadow\Shadowverse1\_card_master.csv`（11,866 行六元组 DSL）
- 2 代英文数据源已验证可用：`https://sva.hypd.asia/data/cards.json`（2.1 MB，含 `text_eng` + `skills[].type/subtype`）
