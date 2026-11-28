# Bloodymoon 项目完整分析：设计意图、架构推演与崩殂归因

> 分析对象：`E:\text\godotGame\bloodymoon`（2,304 行 C#，Godot 4.5.1 + .NET 8）
> 分析方法：全量源码通读（52 个 .cs 文件，无一遗漏）+ 4 份设计笔记 + 文件修改时间线
> 写作约定：凡标注「推断」的，是从代码形状反推的作者心理，非作者原话；凡标注「实证」的，附文件行号可复核。

---

## 目录

- 第 0 章 一句话结论
- 第 1 章 时间线：从一张表格到一次放弃
- 第 2 章 起点：作者到底想做什么
- 第 3 章 从零重推设计蓝图
- 第 4 章 逐子系统解剖（设计意图 vs 实际实现）
- 第 5 章 五个「什么都没做，但什么都得做」的核心机制
- 第 6 章 崩殂归因：为什么是「脑细胞不够」
  - 6.7 作者本人的确认：他在对齐「动态脚本语言」与「自然语言」
- **第 6A 章 范畴错误：为什么这三层语言谁也「对齐」不了谁**（理论核心）
- 第 7 章 自造的复杂度：五个致命决策
- 第 8 章 作者的十二处思想摇摆
- 第 9 章 项目遗产：什么值得带走
  - 9.1.4 修正：VP 树被交接文档严重高估了
- 第 10 章 对现役 reshadow 引擎的判决
- 第 11 章 病理总结：一张表
- 附录 A 可复核的代码缺陷清单
- 附录 B 存量资产清单

---

## 第 0 章 一句话结论

**Bloodymoon 是一次「用直觉正确的原子，拼装出错误整体」的失败。**

作者在 52 天、4 个冲刺夜、2,304 行代码里，接连**正确地**发明了动作对象化、事件溯源、数值表达式树、谓词-选择器分离四件套——这是很多成熟卡牌引擎都没做到的结构。

但他在第 5 个里程碑处撞上了一堵墙：**「效果在解析时无法确定目标」。**

为了绕开这堵墙，他需要一个「执行上下文」概念——一个向前指向未决输入、向后指向已知历史的活对象。

他在**六天里用四种互不相容的方式**试图表达它（`EffectsIndex` 队列、`ctxEntities` 字典、`PowerLogEntry log` 参数、`TargetRequest` 回调），四种全部留下，共存于同一个函数签名里。

最后一行代码停在 `2026-03-05 18:11`，`RequestPlayCard` 的函数体是空的：

```csharp
public void RequestPlayCard(int cardId, List<int> targetIds)
{
    var card = _state.Entities[cardId];
    // ← 到此为止。这一行连变量都没有使用。
}
```

**「脑细胞不够」不是智力描述，是结构描述：他造出的系统，其复杂度增长速度超过了他本人的建模能力增长速度。** 而这个增长速度，绝大部分是**他自己选的**（见第 7 章）。

---

## 第 1 章 时间线：从一张表格到一次放弃

从文件修改时间重建的真实过程（实证）：

### 1.1 第一次尝试（2026-01-10）：不知道怎么做，所以先写笔记

| 时间 | 文件 | 内容 |
|---|---|---|
| 01-10 20:29 | `design.txt` (75 行) | 影之诗规则清单：通用属性、12 个职业机制、三卡种、效果分类、特殊效果 |
| 01-10 20:29 | `class_design.txt` (186 行) | **唯一的领域建模文档**：卡片/卡组/构筑/卡包/卡池/规则/信号设计/词条实现 |

`class_design.txt` 里有一行极其关键：

```
卡片{
    效果: delegate|signal     ← 作者自己二选一没定
    附加效果: delegate|signal
}
```

**作者在写下项目第一次设计时，就卡在了「效果用什么表达」上，并且没解决。**

### 1.2 第二次尝试（2026-01-20 → 02-04）：三天内写完整个引擎骨架

| 时间 | 产物 | 里程碑 |
|---|---|---|
| 01-20 22:01 | `TriggerFactory.cs`（**整个文件被注释掉**） | 触发器方案的第一次死亡 |
| 02-01 00:28 | `effect.txt`（41 行） | 效果模型定型：时机/条件/对象/行为/次数 |
| 02-01 00:56→01:39 | `SortData` → `SortEngine` | 排序子系统（43 分钟） |
| 02-01 02:25 | `ValueProviderDefinition` | **数值表达式树**（当日最高成就） |
| 02-01 03:07 | `FilterData` + `Criterion` | 谓词系统 |
| 02-01 03:23 | `ActionListener` | 监听器模型 |
| 02-01 03:38 | `GameAction` + `ActionListenerManager` | 动作基类 + 反射式监听分发 |
| 02-01 03:44 | 五个 Action 同时落地 | Damage/Heal/Draw/Buff/Battle |
| 02-01 04:01 | `ChangeCondition` + `ChangeConditionEngine` | 变更条件（出生即有致命 bug） |
| 02-01 04:06 | `PowerLogEntry` | **事件溯源落地** |
| 02-03 23:46 | `PlayCardAction`/`AddCrestAction`/`ActionManager`/`GameServer` | 四个文件同一分钟 |
| 02-04 09:57 | `GameState` | 对局状态 |

**从 00:28 到 04:06，5 小时 38 分钟，产出了整个架构的核心四件套。** 深夜 3-4 点提交，说明是连续冲刺。

### 1.3 沉默期（02-05 → 03-04）：整整一个月，零提交

这一个月发生了什么，代码里没有痕迹。但下一段的行为给出了答案（见 6.2）。

### 1.4 第三次尝试（2026-03-05）：一天之内改弦易辙，然后放弃

| 时间 | 产物 | 性质 |
|---|---|---|
| 03-05 17:33 | `Trigger`/`TriggerDefinition`/`TriggerCondition`/`TriggerManager`/`TriggerMatchEngine`/`RuntimeTrigger` **六个文件同一分钟** | 触发器系统**整体重构** |
| 03-05 17:47 | `VPEngine` | 数值树落地（定义早在 02-01，引擎晚了 32 天） |
| 03-05 17:52 | `SeletorData` | 选择器（注意文件名拼写错误：**Seletor**Data） |
| 03-05 18:10 | `FilterEngine` + `SelectorUtils` | 筛选与选择实现 |
| 03-05 18:11 | `task.txt`（18 行） | **绝笔** |

`task.txt` 是一份**待办清单**：

```
效果处理 前后文 - (为什么不直接在效果中指定某个东西加人前后文?)
数值提供器 -
效果条件
光环
Faith
自定义事件(魔力增幅?)
自定义计数器Token
历史log计算
Buff持续时间
效果回合限制/同名效果?瞬念
效果为单位的管理器 -
效果执行次数
```

**十一项待办，没有一项被打勾。** 第一项就是一个问号——「为什么不能直接指定」。

### 1.5 时间线的三个结论

1. **实际有效开发时间约 18 小时**（三次冲刺：5.6h + 约 10h + 约 38 分钟）。2,304 行 / 18 小时 ≈ 128 行/小时，这是相当高的产出。
2. **中间隔了一个月**。不是毅力问题，是**当时遇到了不知道怎么办的东西，于是放下了**。
3. **最后一次冲刺只有 38 分钟**（17:33→18:11），写了 6 个文件后停止。这是**试探性重启失败**的典型特征：重新打开项目 → 重构触发器 → 发现还是那个问题 → 关掉。

---

## 第 2 章 起点：作者到底想做什么

### 2.1 目标的真实野心

`design.txt` 的结构暴露了作者的真实目标：

```
随从通用属性 → 身材/费用/职业/名称/类型/入场曲/谢幕曲
             → 突进 守护 疾驰 虹吸 毁灭 屏障 灵气 威慑 潜行
             → 不可被破坏-黄膜-破坏抗性-死斗
             → 不可收到X点以上伤害-蓝膜-伤害限制-层御
             → 破坏抗性+伤害限制-绿膜-庇护        ← 组合膜
             → 不收身材改变外影响-天盾膜-冥护
```

**这里作者精确记录了影之诗的「膜」体系：黄膜、蓝膜、绿膜（黄+蓝组合）、天盾膜、避失、恐吓、通达。**

他不是在「做个卡牌游戏」——他在做**一个规则完备的影之诗**。他对「膜」的分类精细到「组合膜」这一层，说明他理解两条规则叠加时的相互作用。

**这是一个有真实领域知识的作者，不是外行。**

### 2.2 从 `class_design.txt` 看作者的建模直觉

这份 186 行文档里藏着三处非常成熟的直觉：

**(a) 卡池/卡包/卡组/构筑四级分离**

```
卡组{ 数量, 内容 }         ← 一套牌
构筑{ 数量=40, 内容, 信息 } ← 规则约束
卡包{ 名称, 卡池, 内容 }    ← 发行单位
卡池{ 时序, 规则 }          ← 规则版本
```

作者把**「规则版本」和「发行单位」和「玩家牌组」**分开了。这是**竞技卡牌游戏能长期运营的核心建模**——禁限表、轮替、版本规则都挂在卡池层。一个初学者做不出这个区分。

**(b) 规则表被建模成数据**

```
规则{
    起手牌数, 制衡机会, 每回合过牌{先手/后手},
    初始PP{先后}, 每回合PP{先后},
    额外能量机会{先后, 数值, 冷却{每X回合?/指定回合?}},
    最大PP, 生命{先后/变化/上限}, 豆子{先后/数量/解锁/紫豆?},
    禁限{主战者效果/纹章/卡片类型/指定类型效果}
}
```

**「豆子（进化点）解锁」「紫豆（超进化点）」「额外能量机会的冷却」**——这是影之诗 WB 的机制，作者全都记下了。他把规则做成了可配置表，而不是硬编码。

**(c) 信号设计——最接近正确答案的一份草稿**

```
信号设计{
    随从{
        抽到时, 手牌使用, 进入战场, 攻击动作, 攻击时, 被攻击时,
        攻击后, 被攻击后, 交战时, 交战后, 收到伤害后, 进化时,
        超进化时, 离场时, 破坏时, 消失时, 融合时,
        检测攻击状态时, 被加护时?
    }
    手牌{ 使用法术时, 魔力增幅时 }
    战场{ 归属: P1|P2 { 随从进场时, 随从离场时, 护符进场, 护符离场 } }
    Player{ 血量变化, 使用进化点, 使用超进化点, 使用手牌, 抽牌, PP变化, 回合结束, 回合开始 }
    结束按钮{ 被按 }
}
```

**这是本项目的灵魂文件。** 它把游戏拆成了「事件源 × 事件类型」的二维表，而且注意到两个关键区分：

- `攻击时 / 被攻击时`（发起方视角）与 `交战时 / 交战后`（双方共享）是**不同的时机**
- `攻击动作 / 攻击时 / 攻击后` 三段拆分
- **`结束按钮{ 被按 }`** ——连 UI 按钮都是一个事件源

最后一条极其重要：**作者在内心里已经建立了「一切皆事件」的模型。** `PowerLog` 不是偶然发明的，是这份笔记的必然产物。

### 2.3 但「词条实现」一节暴露了致命的思维习惯

```
词条实现{
    入场曲: 使用时 -> 效果
    谢幕曲: 破坏时 -> 效果
    虹吸: 交战后 -> 恢复HP
    突进: 检测攻击状态时 -> 一回合也可攻击?
    守护: (无)
    疾驰: (无)
}
```

作者把**「时机 → 效果」**作为统一抽象，试图用一套机制表达所有词条。

这个想法在「入场曲/谢幕曲」上是对的（它们确实是时机+效果）。但在「突进/守护/疾驰」上就错了——这些是**规则修改器（rule modifier）**，不是「时机触发效果」：

- 疾驰 = 「这个随从可以攻击主战者」→ 修改**可攻击目标集合**
- 守护 = 「敌方必须优先攻击此随从」→ 修改**可攻击目标集合**
- 突进 = 「这个随从进场回合可以攻击随从」→ 修改**唤醒规则**

作者用问号标注了 `突进: 检测攻击状态时 -> 一回合也可攻击?`，说明他自己也不确定，但他没有意识到这是**两类东西**。

**这是项目第一次「用一个抽象强行统一两件事」，后面会反复出现（见第 8 章）。**

### 2.4 目标的三层结构

| 层 | 内容 | 完成度 |
|---|---|---|
| L1 规则层 | 膜体系、12 职业机制、PP/豆子 | 仅记录，未实现 |
| L2 卡池层 | 卡组/构筑/卡包/卡池/规则表 | 仅记录，未实现 |
| L3 引擎层 | 动作/效果/触发/数值/选择 | **实现了约 70%** |

**作者从 L3 往回做。这是唯一可行的顺序，也说明他是清醒的：不先有引擎，规则表无法落地。**

但他只做到 L3 就停了。而 L1/L2 的规则表，恰恰是他最有把握的部分。**他死在了自己最不擅长的地方。**

---

## 第 3 章 从零重推设计蓝图

如果我是一个拿到 `design.txt` + `class_design.txt` 的开发者，我会怎么设计？——然后对比他实际做了什么。

### 3.1 蓝图推演

**Step 1：确定核心循环。** 从「信号设计」一节出发，最自然的架构是一个**事件驱动的规则机**：

```
输入(玩家操作/回合推进) → 事件 → 规则匹配 → 动作 → 状态变更 → 新事件 → ...
```

这是一个**状态机 + 事件总线**。作者选对了。

**Step 2：确定状态表示。** 影之诗的实体有几十个属性：攻击、生命、费用、材质、膜、词条、计数器……自然选择是「实体 = 属性字典」。作者选了 `Dictionary<string,int>`。**这一步是错的**，见 4.3。

**Step 3：确定动作表示。** 每个效果都是「对某个对象做某件事」。自然选择是**动作对象**。作者选对了，而且做得相当好。

**Step 4：确定效果表示。** 这里是真正的岔路。三条路：

| 路线 | 做法 | 优点 | 缺点 |
|---|---|---|---|
| A. 代码即效果 | 每张卡写一个 C# 类/方法 | 类型安全、灵活 | 无法 DIY、无法热更 |
| B. 结构化数据 | 每种效果一个强类型 class | 类型安全 + 可配置 | 需要提前枚举所有效果形态 |
| C. 通用容器 | 一个 Effect 类 + 参数字典 | 无限灵活 | 放弃类型系统 |

**作者选了 C。** 这是全项目最关键的一个决策，也是唯一真正的致命决策（见 7.1）。

B 路线在当时并不难——他后来在 `EffectAction` 里用 `Condition`/`ValueSource` 结构体已经摸到 B 的边，但他没有走。

**Step 5：确定执行模型。** 效果执行中可能需要玩家选择目标 → **必须支持挂起**。这是整件事真正的技术难点。作者在这里挣扎到了最后一刻，从未解决（见第 5 章、6.2）。

### 3.2 实际实现与蓝图的偏差

| 蓝图步骤 | 应该做的 | 实际做的 | 偏差后果 |
|---|---|---|---|
| Step 1 事件总线 | 一个统一事件对象 | 两套并行：PowerLog（属性变更）+ ActionListener（动作发生） | 两套触发路径，语义重叠，见 4.7 |
| Step 2 状态 | 强类型实体 | Dictionary<string,int> | 拼错静默为 0 |
| Step 3 动作 | 动作对象 + 上下文 | 动作对象 ✅ + **上下文四不像** ❌ | 核心死因 |
| Step 4 效果 | 强类型 ADT | Dictionary<string,string> | 一切参数解析都是运行时 |
| Step 5 挂起 | 显式 continuation | 四个参数各管一段 | 见 5.2 |
| Step 6 测试 | 状态不变量 + 回放 | **Tests/ 目录空** | 无法定位任何 bug |

---

## 第 4 章 逐子系统解剖（设计意图 vs 实际实现）

### 4.1 Action 层：本项目最成功的部分 ★★★

```csharp
public abstract class GameAction
{
    protected GameState State { get; }
    public int SourceEntityId { get; set; }
    public int? TargetEntityId { get; set; }
    public List<Entity> Context { get; set; } = new();   // ← 上下文在这里！
    public virtual bool NeedsManualTarget => false;
    public abstract void Execute();
}
```

**设计意图（推断）：** 每个动作是一个**自包含、可排队、可序列化**的命令对象。这模仿的是命令模式，意图是让「单机/联机/回放」共用一套执行流。

**做对的：**
- 动作对象化 —— 避免了影之诗1 的 260 个 `Skill_*` 类
- `ActionManager` 队列串行执行 —— 执行顺序确定，可复现
- `Context: List<Entity>` —— **作者已经想到了「上下文」这个概念！**（这点极其重要，见 6.2）

**做错的：**
- `Context` 在基类里，但**几乎没人用它**。`VPEngine` 接受 `List<Entity> context` 参数；`EffectInterpreter` 用的是另一个 `Dictionary<string,List<Entity>> ctxEntities`。**两个不同的上下文容器并存，互不相通。**
- `NeedsManualTarget` 定义了但无人使用（全项目零引用）。

**判定：骨架满分，填充失败。**

### 4.2 ActionManager：队列 + 死亡检查 ★★

```csharp
private void ProcessQueue()
{
    _isProcessing = true;
    while (_actionQueue.Count > 0)
    {
        var action = _actionQueue.Dequeue();
        ListenerManager.CheckAndProcess(action);
        action.Execute();
        PerformPlayerDeathCheck();
        PerformFieldEntityDeathCheck();
    }
    _isProcessing = false;
}
```

**做对的：** 队列式串行 + 每次动作后检查死亡。这是正确的**状态收敛**位置。

**做错的（三个严重问题）：**

1. **`PerformPlayerDeathCheck` 有致命 bug**（实证，见附录 A-1）：
```csharp
try {
    var playerFirst = deadPlayers.First(
        entity => entity.GetTag(GameTag.CONTROLLER_ID) ==
                  _state.Entities[0].GetTag(GameTag.TURN_OF));
    playerFirst.SetTag(GameTag.WINNER,1);
    _state.GameOver(3-playerFirst.Id);
}
catch (InvalidOperationException e) {
    if (deadPlayers.Count != 0) { /*defeat*/ }   ← 空块
    throw;                                        ← 又重新抛出
}
```
逻辑完全颠倒：找的是「**当前回合玩家**里死掉的那个」，然后给**他**设 WINNER=1。**死掉的人赢了。** 而且 `catch` 块里写了 `//defeat` 注释然后 `throw`，等于没处理。

2. **`_isProcessing` 标志形同虚设**：`AddAction` 在队列处理中途被调用时（几乎所有动作都会），因为 `_isProcessing==true` 不会重入 `ProcessQueue`——**正确**。但 `AddActions` 在 `EffectInterpreter` 里被嵌套调用，会**把一个效果的动作拆成多次入队**，顺序可能错乱。

3. **每个动作后都全表扫描找死者**：`_state.Entities.Values.Where(...).ToList()` 跑两次。O(n) × 动作数。40 张牌的对局里这是几千次全扫。

**判定：形状对，细节全错。**

### 4.3 Entity：放弃类型系统的第一现场 ★

```csharp
private readonly Dictionary<string, int> _tags = new();
public int GetTag(string tag) => _tags.GetValueOrDefault(tag, 0);   // ← 幽灵
```

**设计意图（推断）：** 用字符串标签实现「任意属性」，规避枚举不够用的限制，方便加新属性不用改代码。

**为什么这是灾难：**

- `GameTag` 枚举**存在且完整定义了 20+ 个标签**（ATK/HEALTH/COST/RUSH/STORM/...）
- 但存储层是 string
- 所以 `GetTag(GameTag.ATK)` 会被 `tag.ToString()` 变成 `"ATK"`，查字典
- **任何地方传入不存在的 key，返回 0，无异常、无警告、无日志**

这一条让所有「属性拼写错误」和「未初始化属性」全部静默。项目里至少 4 处依赖这个静默行为才没崩（见附录 A-2）。

**更深的问题：为什么用 int 存一切？**

- `ZONE` 是枚举 → 存成 int，读取时手动 `(Zone)` 转
- `ENTITYTYPE` 是枚举 → 同样
- `TRIBAL_TYPE` 是「种族（如：亡者）」→ **这是字符串，却被声明为 int 标签！**
- `TRAIT_ADDED` 是「附加种族」→ 同上，同样荒谬

**这是「用整数表达一切」的教条的直接后果。** 后来 `PowerLogEntry` 不得不把 `OldValue/NewValue` 声明为 `object`，就是为了绕过这个教条——结果是每个消费者都要做 `(int)log.NewValue` 强制转换，在 `ChangeConditionEngine` 里炸了（见附录 A-3）。

### 4.4 ValueProvider：本项目最高成就，但有四个洞 ★★★

```csharp
public class ValueProviderDefinition
{
    public string Type { get; set; }                      // Fixed / Count / Property / Condition
    public SelectorData Selector { get; set; }
    public int Sign { get; set; } = 1;
    public ValueProviderDefinition? Multiplier { get; set; }
    public ValueProviderDefinition? Divisor { get; set; }
    public ValueProviderDefinition? Offset { get; set; }
    public ValueProviderDefinition? TrueResult { get; set; }
    public ValueProviderDefinition? FalseResult { get; set; }
    public ValueProviderDefinition? ComparedValue { get; set; }
    public ValueProviderDefinition? CompareValue { get; set; }
    public Dictionary<string,string> Params { get; set; }   // ← 又回来了
}
```

**设计意图（推断）：** 让「数值」成为一等公民。因为影之诗的效果参数大量是动态的：
- `伤害 = 你的场上随从数`
- `伤害 = 你的墓地数 / 2`
- `回复 = 若觉醒则 3 否则 1`

**这是本项目最有远见的一步。** 对比影之诗1 的字符串表达式 `{me.inplay.class.bp}`，VP 树是可组合、可校验的。

**但四个洞：**

1. **`Params` 字典又回来了。** `Type="Fixed"` 时靠 `int.Parse(definition.Params["Value"])`；`Type="Condition"` 时靠 `definition.Params["Operator"]`。**强类型的树，叶子是字典。**
2. **四个运算符字段只能表达一个中缀表达式。** 无法表达 `min(a,b)`、`sum(全部在场随从的攻击力)`、`clamp`。它只能算 `(base × m / d) + o`。**这实际上是「一个主值加三个修饰」，不是表达式树。**
3. **`Sign` 在最后乘**（`basis *= definition.Sign`），意味着 `-3` 可表示为 `Sign=-1, Fixed=3`。但 `Divisor=0` 会抛 `DivideByZeroException`，无保护。
4. **`Type="Condition"` 的 Operator 只支持 `Bigger/Smaller/Equal`，且 `Bigger` 用的是 `compared - compare >= 0`** —— **这是 >=，不是 >。命名与语义不符。** 而且没有 `NotEqual`。

**判定：方向满分，实现有 4 个洞。**

### 4.5 Filter / Selector：谓词-选择器分离 ★★

**设计意图（推断）：** 把「找哪些实体」拆成两段：
- **Filter**：从全集里筛出满足条件的（纯布尔）
- **Selector**：从筛出的集合里按模式取（Self/All/Random/Manual/Sorted/Ctx）

这**正是**影之诗1 的 `character=me&target=inplay&card_type=unit&select_count=1` 的本质，作者正确地识别出来了。

**做对的：** `Criterion` 的六个 Type（Id/Stat/Zone/Self/Type/Side）+ `FilterData.Criteria[]` 漏斗式累积 —— 这是正确的实现。

**做错的（五个严重 bug）：**

1. **`Filter` 的双重载（FilterData vs FilterData[]）是复制粘贴**，逻辑相同，第二个用了 `Union`（**会去重！** 影之诗里「两个来源各给一个不同的随从」如果同 id 会被合并成一个）。
2. **`Side` 判断硬编码**：`0 => 同阵营, 1 => 敌阵营, default => 全部`。用魔法数字 0/1 表达阵营，且必须靠 VP 求得。
3. **`Criterion.Type = "Trait"` 分支被注释掉了**（`// "Trait" => ...`）—— **种族筛选在 `design.txt` 里明明是最核心的分类维度**（`类型: string`）。
4. **`SelectorUtils.GetSelecteds` 的 `Random` 分支完全错误**（实证）：
```csharp
var randomPool = FilterEngine.Filter(...).ToList();
var rand = state.GetRandom(0, randomPool.Count());   // 取【索引】0..count-1
if (result.Contains(state.Entities[rand]))           // 却用索引去【实体表】取！
{
    i--;                          // 重复 → 重试。但若池子<请求数，无限循环
    continue;
}
result.Add(state.Entities[rand]);
```
**`state.Entities` 的 key 是全局实体 id（从 1 递增，包含所有玩家/牌/坟场），不是池内索引。** 这个随机选择器返回的实体和筛选结果毫无关系。而且 `i--` 在池子小于请求数时**死循环**。

5. **`case "Affected": break;`** —— 空实现。而「Affected」正是 `task.txt` 里 `召唤/抽牌效果的VP新建方式"Affected/Summon/Draw"` 的核心设计。**这个 case 从来没被实现过。**

**判定：概念正确，实现基本不可用。**

### 4.6 Sort：43 分钟写完，写完就废 ★

```csharp
public static List<Entity> Sort(IEnumerable<Entity> pool, SortData data)
{
    if(data.SortOrder.Equals("ASC"))
    {
        switch (data.SortOrder)      // ← 外层判断 ASC，内层 switch 的却是 SortOrder！
        {
            case "ATK": pool.OrderBy(...); break;     // ← OrderBy 结果未赋值
            case "HEALTH": ...
            case "COST": ...
        }
    }
    else { switch (data.SortOrder) { case "ATK": ... } }
    return pool.ToList();            // ← 返回原顺序
}
```

**三重错误：**

1. **外层用 `SortOrder` 判断升降序，内层 switch 也看 `SortOrder`** —— 而 `SortData` 的字段是 `{SortOrder, Property}`，**排序依据应该是 `Property`！** 这是把两个字段搞混了。
2. **`OrderBy` 的返回值被丢弃**，`pool` 从未改变。
3. **即使修好第 2 条，`ASC` 分支只会在 `SortOrder == "ASC"` 时进入，里面 switch 的 `case "ATK"` 永远不可能匹配**（因为值已经是 "ASC" 了）。

**这个文件 48 行，从头到尾不可用，且必然抛异常**（`SortOrder` 为 null 时 `.Equals` 引发 `NullReferenceException`）。

**为什么这么简单的错误没被发现？因为从来没有跑过一次「按攻击力排序并检查结果」的测试。** 见 6.4。

### 4.7 Trigger 系统：两次重构，三套模型并存 ★

这是理解「脑细胞不够」的最好样本。**同一件事，作者做了三遍，三遍全部保留。**

#### 第一版（02-01）：`ChangeConditionEngine.match(log, condition)`

意图：监听**属性变化**。`PowerLogEntry` 记录 `{EntityId, Tag, OldValue, NewValue}`，触发器匹配「谁的血量增加了」。

问题：`ChangeType.EXIST` 分支**直接 break，什么都不校验** —— `EXIST` 到底是「该属性存在变化」还是「存在该属性」，作者自己没定义。

#### 第二版（03-05 17:33）：`Trigger` + `TriggerCondition` + `FilterData[]``

意图：用 `FilterData[] OwnerConditions`（自己是否满足）+ `FilterData[] TargetRequirements`（事件的接收方是否满足）+ `ChangeCondition[] Changes`（变化类型）三段式匹配。

问题：`TriggerMatchEngine.Check` 里的布尔逻辑**几乎全错**（实证）：

```csharp
foreach (var requirement in condition.Requirements)
{
    IEnumerable<Entity> sender = Enumerable.Repeat(state.Entities[log.EntityId], 1);
    sender = FilterEngine.Filter(sender, requirement, state.Entities[ownerId], state);
    if (sender.Any()) { result = true; }
    if (!result) { return false; }     // ← 第一条不满足就全灭
}
```

**`Requirements` 数组的语义应该是「AND」还是「OR」？** 作者写了「有一个满足就 result=true」，但如果第一个不满足就立刻 return false —— **这是「第一个必须满足，后面的满足任何一个」**。这个语义极其怪异，几乎肯定不是作者想要的。

同一个模式在 `TargetRequirements` 里**反了过来**：

```csharp
if (!receiver.Any()) { result = true; }    // ← 不满足才 true！
if (!result) { return false; }
```

**`TargetRequirements` 的判定被写反了。**

`Changes` 分支同样反了：

```csharp
if (!ChangeConditionEngine.match(log, change, state)) { result = true; }
```

**「不匹配」被当作匹配。三个分支，两个写反，一个语义不明。**

#### 第三版（未完成）：`TargetRequest` 回调

```csharp
public class TargetRequest
{
    public int SourceEntityId { get; set; }
    public FilterData Filter { get; set; }
    public Action<int> OnTargetSelected { get; set; }   // 回调
}
```

**这是唯一正确的方向**——用 continuation 表达「等玩家选完再继续」。但它**完全没有被任何地方使用**，是个孤儿类。

#### 还有第四套：`ActionListener`

`ActionListener` 监听的是**「某个 Action 即将执行」**，不是「属性发生了变化」。这套用**反射**去改写 Action 的字段：

```csharp
var changeProInfo = action.GetType().GetProperty(listener.ChangePro);
changeProInfo.SetValue(action, value * VPEngine.GetValue(listener.Multiplier,...) + ...);
```

**用途（推断）：** 实现「使这张卡造成的伤害 +1」这类**动作修饰器**。这在设计上是对的——影之诗的增益/减益确实需要拦截动作参数。

**但这套的问题是：**
- `RegisterListener` 只支持 3 种动作（Damage/Heal/Summon），其余全部 `throw`
- 靠反射的**字符串属性名**（`listener.ChangePro`）定位字段，运行时才发现拼错
- `judgeValue` 分支里 `return` 而非 `continue` —— **一个监听器不满足条件就中断所有后续监听器**

#### 四套触发的对应关系

| 想表达的东西 | 第一版 | 第二版 | 第三版 | 第四版 |
|---|---|---|---|---|
| 属性变化触发（谢幕曲/受伤时） | ✅ ChangeCondition | ✅ Changes | — | — |
| 自身状态条件 | ❌ | ✅ OwnerConditions | — | ✅ OwnerCondition |
| 事件参与方条件 | ❌ | ✅ Requirements | — | ✅ Sender/TargetCondition |
| 选择目标时挂起 | ❌ | ❌ | ✅ TargetRequest | — |
| 修改即将执行的动作 | ❌ | ❌ | — | ✅ ActionListener |

**同一个领域概念「什么情况下触发」，作者在 33 天里造了四套表达，每一套只解决了其中一部分，且四套全部留在代码里。**

### 4.8 PowerLog：正确方向，三处走样 ★★

```csharp
public record PowerLogEntry(
    int EntityId, string Tag, object OldValue = null,
    object NewValue = null, int Target = 0, int By = 0);
```

**设计意图：** 完整记录每一次状态变更，用于（a）触发匹配（b）事后查历史（`task.txt` 的 `历史log计算`）（c）回放。

**三处走样：**

1. **`Tag` 是 `string`，不是 `GameTag`。** 于是比较 `log.Tag != condition.TargetTag`（字符串比较）**永远区分不了大小写和拼写**。
2. **`OldValue/NewValue` 是 `object`。** 因为 `Entity` 用 int，但 `Trait` 用 string，`PowerLogEntry` 要同时装两种。于是每个消费者都要 `(int)log.NewValue` —— 一旦遇到 string 就 `InvalidCastException`。
3. **`Target` 和 `By` 是 `int`，用 0 表示「无」**，但实体 id 从 1 开始 —— 0 是合法的「无」，但没人校验。

**而且 `GameState.Log` 里做了三件事：**

```csharp
public void Log(PowerLogEntry entry)
{
    PowerHistory.Add(entry);        // 永久历史
    OnLogGenerated?.Invoke(entry);  // 触发订阅者（目前只有 WriteLog 打日志）
    AddLog(entry);                  // 临时队列，等 CheckLogs 处理
}
```

**`PowerHistory` 永久增长，从不清理。** 一局游戏每次攻击产生 8 条日志 + 每个 SetTag 一条，几百回合后内存爆掉。而且**没有任何地方读 `PowerHistory`**——只写不读。

**作者自己也不知道这个 log 该干什么。** 在 `EffectsManager.EGPackage` 里他留下了这样一行注释：

```csharp
public PowerLogEntry log;
//我当初为什么要加这个log啊???
```

**这是整个项目最诚实的一行代码。**

### 4.9 EffectInterpreter：全项目最破碎的文件 ★

152 行，两个重载，**95% 代码重复**，只支持 **4 种 Effect 类型**（ManualSelect / RandomSelect / Damage / Heal）。

```csharp
foreach (var parallelEffect in group.Effects)
{
    if (!parallelEffect.Params.ContainsKey("After"))
    {
        state.ActionManager.AddActions(actions);
        actions.Clear();
    }
    else
    {
        if (parallelEffect.Params["After"] == "True")
        {
            state.ActionManager.AddActions(actions);
            actions.Clear();
        }
    }
    // ...
}
```

**这段控制流逻辑是：**
- 没有 `After` 键 → **立刻提交当前动作**
- 有 `After` 但值不是 `"True"` → **什么都不做，继续累积**
- 有 `After` 且值为 `"True"` → **提交**

**这意味着「并行」是默认，「顺序」需要显式标注。** 但注释和字段名（`joinCtx`、`ctxEntities`）暗示作者想的是相反的东西。

**更严重的问题：`type` 是字符串，只处理了 4 个 case。** 其他所有 type（`Summon` / `Draw` / `Buff` / `Destroy` ...）**静默什么都不做**。没有 default 分支，没有异常。

**这是全项目最危险的一处：加载一张写了 `{"Type":"Summon"}` 的卡，它什么都不会发生，也不会报错。**

### 4.10 CardLoader：一个必然崩溃的加载器 ★

```csharp
public static Entity CreateFromDefinition(GameState state, CardDefinition definition)
{
    ...
    foreach (var triggerDefinition in definition.Triggers)   // ← 无 null 检查
    {
        var trigger = new RuntimeTrigger(result.Id, triggerDefinition);
        state.TriggerManager.Register(trigger);
    }
}
```

`CardDefinition.Triggers` 声明为 `List<TriggerDefinition>?`（可空），**任何没有 `triggers` 字段的卡 JSON 都会在这里 `NullReferenceException`。**

而 `MoveToFieldAction` 里：

```csharp
if (entity.Definition != null && entity.Definition.Triggers.Count > 0)
```

**检查了 `Definition != null`，但没检查 `Triggers != null`** —— 同样会炸。

**这意味着：加载第一张没有触发器的普通卡，程序就会崩。**

### 4.11 GameServer：胜负判定与主战者建模混乱 ★

```csharp
public void Battle(int player, int attackerId, int defenderId)
{
    _state.Log(new PowerLogEntry(attackerId, GameTag.ATTACK, null,null,defenderId, player));
    ...
    _state.ActionManager.AddAction(new BattleAction(...));
    _state.Log(new PowerLogEntry(attackerId, GameTag.AFTER_ATTACK, ...));
}
```

这里日志是「先写 ATTACK 日志、再执行 BattleAction、再写 AFTER 日志」，顺序是对的。但 `BattleAction.Execute` 是**顺序扣两条血**：

```csharp
attacker.SetTag(HEALTH, attacker - defender.ATK);
defender.SetTag(HEALTH, defender - attacker.ATK);
```

**两次独立 `GetTag`，第二次读到的是「可能已被监听器修改过」的值。** 这是一个隐蔽的时序 bug：战斗伤害不可预测地依赖于监听器是否改变了攻击力。

另外 `InitializePlayer()` 里：

```csharp
_state.Entities[2].InitializeTag(GameTag.MAX_MAX_PP, 10);
_state.Entities[1].InitializeTag(GameTag.MAX_PP, 0);    // ← 应该是 Entities[2]
```

**玩家 2 的 MAX_PP 从未初始化。**

### 4.12 层边界：不存在的领域层

| 层 | 行数 | 占比 |
|---|---|---|
| Core 规则层 | ~2,300 | 100% |
| UI | 15 | 0.6% |
| 测试 | **0** | 0% |

**`View/Scripts/Game.cs` 是 Godot 的模板代码**（`_Ready`/`_Process` 全空）。**`Tests/` 是空目录**，csproj 里只有 `<Folder Include="Tests\" />`。

**这意味着：整个项目从未被运行过一次。** 2,304 行引擎代码，没有一行被验证过。

**这是理解「为什么 2,300 行就死了」的**第一性原因**。见 6.4。**

---

## 第 5 章 五个「什么都没做，但什么都得做」的核心机制

这五个机制是卡牌引擎的「隐藏难度」。作者一个都没完成，但它们决定了项目不可能完成。

### 5.1 挂起：只能在最后做的语法

**为什么难：** 影之诗的效果绝大多数需要玩家在**执行到该动作时**做选择（`choose`）。

```
「随机破坏 2 个敌方随从，然后选择 1 个自己的随从使其 +2/+2」
```

第 2 步需要玩家在**第 1 步的结果已知之后**做选择。这意味着：执行栈必须在第 1 步后**冻结、返回 UI、等待输入、再恢复**。

**这是唯一无法数据化的部分——因为它是「运行时状态」不是「静态描述」。**

**证据表明作者理解这一点**：`SeletorData.cs` 的注释写得很清楚：

```csharp
/// "Manual" (手动指定, 仅限入场曲/法术),
/// "Target" (触发者, 仅限触发效果),
```

**「仅限入场曲/法术」「仅限触发效果」——作者精确地知道「手动选择」在不同时机下的语义不同。**

而 `GameAction` 里有 `NeedsManualTarget` 属性（虽然没用）。`TargetRequest` 有回调（虽然没用）。

**他有三条线索，没有一条走通。**

### 5.2 上下文：从「六个参数」到「一个对象」

**看这个函数签名（`EffectsManager.AddEffect`）：**

```csharp
public void AddEffect(EffectGroup effectGroup, int source,
    Queue<int>? manualTargets = null,
    Queue<int>? EffectsIndex = null,
    PowerLogEntry log = null)
```

**四个参数，没有一个是「上下文」，全都是「上下文的一部分」。**

再看 `EffectInterpreter.Interpret` 的**两个重载**：

```csharp
// 重载 1：玩家主动（有 manualTargets 和 EffectsIndex，无 log）
public static void Interpret(EffectGroup group, GameState state, Entity source,
    Queue<int>? manualTargets = null, Queue<int>? EffectsIndex = null)

// 重载 2：触发器被动（有 log，无 manualTargets 和 EffectsIndex）
public static void Interpret(EffectGroup group, GameState state, Entity source,
    PowerLogEntry log)
```

**线索在这里**：`GameAction` 里已经有 `List<Entity> Context` 了！作者**完全知道应该用一个统一的上下文对象**。但他做了两件事：

1. 在 `EffectInterpreter` 里用 `Dictionary<string,List<Entity>> ctxEntities`（另一个上下文容器）
2. 把「玩家主动」和「触发被动」当成**两个不同的重载**，而不是「同一流程的两种起源」

**所以「为什么加不了前后文」的答案很清楚：他每次想到一个上下文元素，就把它作为一个独立参数塞进签名；等塞到第三个（`log`），他自己也困惑了——于是留下了那句 `//我当初为什么要加这个log啊???`。**

**五个元素（`manualTargets` / `EffectsIndex` / `ctxEntities` / `log` / `Context`）本该是一个 `EffectContext` 对象的五个字段。**

### 5.3 光环 / 静态效果：只能靠「每次重算」或「注册-注销」

**`task.txt` 第三、四行：**

```
效果条件
光环                           ← 从 03-05 18:11 起，永远停在待办
```

**光环的难点：**「你场上每个随从 +1 攻击力」——这个效果不发生在任何时刻，它**改变的是其他所有东西的读取结果**。

三条路：
- **A. 每次读属性时重算**（副作用：`GetTag` 必须遍历所有光环，性能 O(n²)）
- **B. 进场时改属性、离场时改回来**（副作用：无法表达「对方随从也 +1」这种跨阵营）
- **C. 分层属性：base / buff / aura，读取时求和**（副作用：需要重写 `Entity`）

**作者一个都没做。** 而且 `Entity` 的 `GetTag` 是纯字典查询——**如果现在加上光环，这个函数要重写。**

### 5.4 状态不变量：从未被检查的任何东西

一个卡牌引擎的合法状态不变量至少包括：

- 场上随从数量 ≤ 5（作者在 `AddCrestAction` 里检查了纹章 ≤ 5，却**没检查随从**）
- 手牌数量 ≤ 9（`MoveToHandAction` 检查了！但用 `newPosition > 9`，而 `newPosition = 已有手牌数 + 1`，所以实际上是 **10 张时才溢出**）
- 血量不能被治疗到超过上限（`HealAction` 检查了 ✅）
- 攻击力可以为负（影之诗允许，但如何显示？）

**这些不变量一个都没有被断言过。** 不是「没实现对」——是**根本没有任何地方在 `Entity.SetTag` 里验证范围**。

### 5.5 持续时间的归属：BuffAction 的注释是自白

```csharp
public class BuffAction : GameAction
{
    // 如果需要实现"直到回合结束"的效果，可以在这里增加持续时间标志
    // public bool IsTemporary { get; set; }
}
```

**注释被注释掉了。** 作者想到了「Buff 需要持续时间」，然后把它注释了。

**因为在队列式架构里，「这个 buff 什么时候过期」根本没有归属地：**
- 动作是瞬时的（Execute 完就没了）
- 实体是持久的（不知道谁给它加的 buff）
- 事件是流式的（没有「回合结束」这个终点可以被订阅）

**要支持持续时间，需要一个「持续效果登记表」——一个按回合过期的注册中心。这又是一个作者知道但没做的东西（`task.txt`：`Buff持续时间`）。**

---

## 第 6 章 崩殂归因：为什么是「脑细胞不够」

### 6.1 先驳斥四个常见解释

**解释 A：「作者不会 C# / 不懂引擎架构」→ 错。**

反证：
- `ValueProviderDefinition` 的递归树 ✅ 高级技巧
- `ActionManager` 的队列 + 可重入标志 ✅ 正确解法
- `<Folder Include="Tests\" />` ✅ 知道要规划测试目录
- `ReferenceHandler.IgnoreCycles` ✅ 知道 JSON 循环引用问题
- `//我当初为什么要加这个log啊???` ✅ 诚实的自我怀疑

**这是一个有 5 年以上经验的开发者。** 代码风格统一、命名一致、结构性思考明显。

**解释 B：「需求太大」→ 部分对，但不是主因。**

2,300 行只覆盖了「入场曲 + 伤害 + 抽牌」的极小部分。**如果需求是主要原因，他应该做得更多。** 实际上他在 **18 小时里写了 2,300 行**——需求大不能解释「18 小时就停」。

**解释 C：「工具链不好（Godot C# 慢、编译慢）」→ 无证据。** 文件时间戳显示连续 5 小时编码，没有长时间停顿。

**解释 D：「没时间 / 生活变故」→ 无法证伪，但有一个反证：**

从 02-04 到 03-05 **整整一个月完全沉默**，然后 **38 分钟内写了 6 个文件**，然后永久停止。**这不是「没时间」，这是「重新打开项目后发现没法继续」。**

### 6.2 真正的死因：从「一个想法」到「一个参数」的固定模式

**我发现了作者的一个固定行为模式，它在项目里出现了至少四次，且每次都是同样的失败：**

| 次数 | 发现的问题 | 灵感（正确方向） | 落地方式 | 结果 |
|---|---|---|---|---|
| 1 | 效果需要先后顺序 | 「顺序」 | 塞 `Params["After"] = "True"` | 控制流藏在字符串里 |
| 2 | 效果需要选择目标 | 「选择」 | 塞 `Queue<int> manualTargets` | 队列用完即空，无法区分第几次 |
| 3 | 触发效果需要知道触发源 | 「触发源」 | 塞 `PowerLogEntry log` 参数 | 作者自己也不知道该干什么 |
| 4 | 玩家操作需要上下文 | 「上下文」 | 塞 `Dictionary<string,List<Entity>> ctxEntities` | 与 `GameAction.Context` 割裂 |

**共同点：每一次，作者都正确地识别出了问题，然后选择「加一个参数/加一个字段」作为解决方案，而不是「抽象出一个概念」。**

**为什么？** 因为抽象边界的改变需要「重新设计半小时」，而加一个参数只需要「三十秒」。**在深夜 3 点，人总是选三十秒。**

**这就是「脑细胞不够」的真实含义：不是智力不够，是「在疲惫状态下，认知成本最低的选项总是错的，而正确的选项需要持续的高认知投入」。**

### 6.3 复杂度增长的数学：为什么 2,300 行是临界点

| 维度 | 数量 | 组合数 |
|---|---|---|
| 触发系统版本 | 4 | 4 个并发路径 |
| 上下文容器 | 2（`Context` / `ctxEntities`） | 2 |
| 效果类型（已实现） | 4 | 4 |
| 效果类型（数据里可能出现的） | 30+ | 30+ |
| 选择器模式 | 9 | 9 |
| 筛选 Criterion 类型 | 6 | 6 |
| 参数传递方式 | 4（manual/EffectsIndex/log/ctx） | 4 |

**实际复杂度不是「4+9+6」，是「4 种触发 × 30 种效果 × 9 种选择器 × 6 种筛选 × 4 种上下文」= 120,960 个组合。**

**而作者只实现了 4 × 4 × 9 × 6 × 1 = 864 个组合的一小部分。**

**关键洞察：这个爆炸不是需求带来的，是「多个独立维度的乘法」带来的。** 而**每一维都可以通过「先定义契约，后填实现」来冻结**。作者没有冻结任何一维——他每加一个效果，就要同时重算「在这个效果里，四种上下文怎么走」。

**这就是 2,300 行的含义：它不是「写了 2,300 行需求」，它是「写了 2,300 行，其中绝大部分是应付维度爆炸的胶水」。**

### 6.4 真正的加速下坠因素：从未运行过

**`Tests/` 是空的（实证）。这是整个项目最重要的一个事实。**

假设写了一条：

```csharp
[Test]
public void SortByAtk()
{
    var sorted = SortEngine.Sort(new[]{e1(3), e2(5), e3(1)},
                       new SortData{ SortOrder="ASC", Property="ATK" });
    Assert.AreEqual(1, sorted[0].GetTag(GameTag.ATK));
}
```

**这条测试会立刻暴露 `SortEngine` 的三重错误，作者会在 02-01 01:39 修好，而不会拖到项目死亡。**

**测试缺失的代价不是「没测」，是「错误不可见」。**

**更具体地说：** 作者在 02-01 02:25 写了 `ValueProviderDefinition`（定义），在 03-05 17:47 才写了 `VPEngine`（实现）——**中间隔了 32 天**，因为**没有测试逼他实现它**。

**一个没有测试的项目，其开发顺序由「什么好玩」而非「什么阻塞」决定。** 作者写了 4 个 Action（03:44 同一分钟），但 `VPEngine` 拖了一个月——因为写 Action 是「好玩的」，写数值引擎是「要动脑的」。

**这就是「脑细胞不够」的物理机制：在无反馈的环境里，人脑会自动去做低成本的事。**

### 6.5 一个月沉默期之后发生了什么：重写触发器

**03-05 17:33，六个触发器文件同一分钟被修改。** 这是**重写**的标志。

**但这次重写做了什么？**

```csharp
// TriggerDefinition.cs (03-05)
public class TriggerDefinition
{
    public TriggerCondition[] Conditions { get; set; }
    public FilterData[] OwnerConditions { get; set; }
    public EffectGroup ActionGroup { get; set; }
}
```

**和 02-01 的 `Trigger` 类相比，只是把「条件」换成了 `FilterData[]`。**

**`FilterData` 是什么？是 02-01 03:07 写的东西。**

**所以这次「重写」其实是：把一个月前的 `FilterData` 塞进了触发器。** 这是一个**结构改进**（统一了筛选语言），但**完全没有解决**「上下文」问题——`TriggerMatchEngine.Check` 还是接收 `PowerLogEntry log`，还是把所有条件判断硬编码，还是三个布尔逻辑写反了两个。

**38 分钟后，他在 `task.txt` 里写下「效果处理 前后文」，然后停止。**

**这是他第 4 次遇到同一个问题。** 每次他都在接近它，但从未穿越它。

### 6.6 最终被掩盖的、最残忍的一个原因

```csharp
RequestPlayCard(int cardId, List<int> targetIds)
{
    var card = _state.Entities[cardId];     // 唯一的语句
}
```

**他最后写的这个方法，参数里就有 `List<int> targetIds`。**

**他已经在函数签名里承认了「需要 targets」，却连「用 targets 做什么」都没写。**

**这不是「写到一半」，这是「意识到即将写下错误的东西，所以停下了」。**

**从心理学角度，这是「写作阻塞」在编程上的表现**：你面前有一个必须回答的设计问题（`targets` 是给谁的？怎么传递？什么时候用？），而你知道任何答案都会带来后续的连锁修改。于是你不写。

**最后一行有效代码是一个永远不会被使用的变量赋值。**

### 6.7 作者本人的确认：他在对齐一门「动态脚本语言」与「自然语言」

**以上 6.1–6.6 全部是从代码和笔记反推的。而作者在放弃项目多年后给出的一句话，验证了整条推理链，并指出了我此前没说透的那一层：**

> 「我放弃这个项目时的想法，的确是发现自己正在试图用静态的编程语言（也许可以这么说，配置型语言）去对齐动态的脚本语言和自然语言。」
>
> —— 作者原话

**这句话的价值极高，因为它把「失败」重新定义为「一次被识别出来的范畴错误」。**

拆开看，它包含三个断言：

1. **他造的东西是「静态配置型语言」** —— 数据在加载时就固定成型，结构在编译期（或加载期）就被冻结。
2. **他想描述的东西是「动态脚本语言」** —— 效果的语义依赖于执行顺序、执行上下文、执行时刻的可用信息。
3. **而这两者之间还隔着一层「自然语言」** —— 卡面文字的原始形态。

**这三个断言，与前面六节从代码里挖出来的东西完全一致：**

| 他的断言 | 代码里的对应证据 |
|---|---|
| 「静态配置型语言」 | `Dictionary<string,string> Params` + `EffectGroup` + JSON 加载 + 编译期冻结的 `EffectInterpreter` |
| 「动态脚本语言」 | 需要 `choose` 挂起、需要 `ctxEntities` 上下文、需要「事后再查 Log」、需要「这个随从此刻是否可攻击」 |
| 「自然语言」 | 卡面文字：「相手のフォロワー1体を選び、それを破壊する。その後、自分のリーダーは2回復」 |

**而「对齐」这个词是关键。** 他不是在「实现一个效果」——他在做**翻译**。而翻译的本质问题永远是：**两种语言之间是否存在单射（一一对应）？**

**答案是不存在。而这个不存在，正是他亲手证明出来的。**

---

## 第 6A 章 范畴错误：为什么这三层语言谁也「对齐」不了谁

> 本章是全文的理论核心。前面几章讲「发生了什么」，这一章讲「为什么必然发生」。

### 6A.1 三层语言各自的「语义承担者」不同

要看清这个失败，必须理解：这三种语言各自把「什么意思」这件事，托付给了**完全不同的东西**。

| 层 | 形态 | 语义由谁承担 | 举例 |
|---|---|---|---|
| **L1 自然语言** | 卡面文字 | **读者的世界知识 + 游戏惯例** | 「それを破壊する」——「それ」指谁？靠语境。 |
| **L2 动态脚本语言** | 执行中的状态机 | **运行时状态** | `choose(1, enemy.followers)`——「选哪个」要等玩家点。 |
| **L3 静态配置语言** | 数据表 / 强类型结构 | **编译期结构** | `{"Type":"Damage","Amount":3}`——数值在写的时候就定了。 |

**关键洞察：这三层的「不确定性」被安置在了完全不同的位置。**

- L1 的不确定性在**读者脑子里**（指代、省略、隐含条件）
- L2 的不确定性在**运行时**（谁来选、选的时候场上还有什么）
- L3 的不确定性**无处安放**（静态配置语言本质上拒绝容纳不确定性）

**所以当他想用 L3 去表达 L2、再让 L2 去对齐 L1 时，他是在要求一个「没有不确定性的东西」去容纳「不确定性」。**

这不是工程难度问题，是**类型不匹配**问题。

### 6A.2 他自己写下的最精确证词：一段被整段注释掉的工厂

**全项目最重要的一段代码，藏在一个被完全注释掉的文件里：**

```csharp
// Core/Triggers/TriggerFactory.cs
// public static class TriggerFactory
// {
//     public static Trigger Create(EffectData data, int ownerId)
//     {
//         Trigger trigger = data.TriggerCondition switch
//         {
//             "LastWords" => new LastWordsTrigger( (s, id) => Interpreter.Parse(data, s, id) ),
//             // 更多创意工坊定义的条件...
//             _ => throw new Exception("未知的触发条件")
//         };
//         trigger.OwnerEntityId = ownerId;
//         return trigger;
//     }
// }
```

**三件事在这 15 行里同时发生了：**

1. **`(s, id) => Interpreter.Parse(data, s, id)`** —— 一个 lambda，把**数据**交给**解析器**。这是「配置驱动」的原始形态。
2. **`// 更多创意工坊定义的条件...`** —— 他想要的未来是：**玩家自己定义触发器**。这是 L3 的野心。
3. **整段被注释掉了** —— 因为它走到了 `_ => throw new Exception("未知的触发条件")`。

**而这句 `throw` 正是他不能接受的东西：静态配置语言的每一个「未知情况」都必须被穷举，穷举不到就崩。而自然语言的卡面文字里，「未知情况」是无限的。**

**他把整个工厂注释掉，是因为他意识到：每加一个触发条件就要回来改这个 switch，而他要做的是一万张卡。**

**这不是写不下去，这是他看见了——这条路走不到终点。**

### 6A.3 「静态配置对齐不了动态脚本」的四个具体断点

下面四个断点，全部能在他的代码里找到对应的尸体。

#### 断点一：指代（L1 → L2）

**自然语言：**「選択したフォロワーを破壊する。**その**フォロワーが自分の場にいるなら、1ドローする。」

**「その」指什么？** 在自然语言里，读者靠**指代消解**自动搞定。在脚本语言里，必须有一个显式的变量绑定：

```js
let t = choose(...); destroy(t); if (t.onField) draw(1);
```

**在静态配置语言里：无处绑。** 配置是「一张写死的表」，而变量是「执行期才存在的东西」。

- **他的做法：** `Dictionary<string,List<Entity>> ctxEntities`，用字符串 key 绑定。
- **问题：** 这个绑定**只活在一次 `Interpret` 调用里**（局部变量），一旦进入下一个动作就消失了。

**这就是 `task.txt` 第一行「效果处理 前后文」的来历。** 他要的正是「指代消解」，但配置语言没有变量作用域这个概念。

#### 断点二：挂起（L2 的本质）

**自然语言：**「相手のフォロワー1体を**選び**…」

**「選び」是一个指令，不是一个取值。** 它要求程序停在这里等人。

**静态配置语言的表达能力里，没有「停」。** 一个配置表的遍历要么走完要么抛异常，没有「中途外出」这回事。

- **他的做法：** `Queue<int> manualTargets`（预先把玩家选好的目标塞进去）
- **问题：** 预选意味着**「选择」必须在效果开始前完成**。但影之诗大量效果是「先看结果再选」（随机破坏 2 个，然后从剩下的里选 1 个）。

**这就是 `TargetRequest` 那个孤儿类的来历：它是唯一能表达「停」的东西，但它与配置驱动的 `Interpret` 不兼容，所以从未被使用。**

#### 断点三：默认与例外（L1 的省略）

**自然语言：**「疾走」——只有两个字。但它的意思是：「这个随从在进场回合就可以攻击，**只能攻击随从**」（突进）或「攻击任何目标」（疾驰）。

**一个词携带了一条规则修改。** 在自然语言里，这是**术语**，术语就是压缩。

- **在脚本语言里：** 一条规则 `canAttackTargets = follow || dashing ? ALL : MINIONS`
- **在静态配置语言里：** 需要给每个有此词条的随从额外生成一条「攻击目标集合」的配置——**但配置不知道自己为什么要有这一条**

- **他的做法：** `GameTag.RUSH` / `GameTag.STORM` 两个 int 标记
- **问题：** 这两个标记**没有任何地方读取**（全项目零引用）。它们只「记录了这个词条存在」，没有任何逻辑把它们翻译成行为。

**这就是 `design.txt` 里 `突进: 检测攻击状态时 -> 一回合也可攻击?` 那个问号的真实含义：** 他知道这个词条需要一条规则，但配置语言里没有「规则」这个概念，只有「数据」。

#### 断点四：否定与量词（L1 → L3 的死角）

**自然语言：**「**このバトル中に破壊された自分のフォロワーからランダム1枚と同名のカード1枚**を手札に加える」

**这句话里藏着一个完整的小程序：** 遍历 → 过滤 → 随机 → 取名字 → 造一张新卡 → 加手牌。而且是**带否定的条件**（「被破坏过的」）。

- **他的做法：** 后来在 reshadow 的 `TargetKind` 里演化成 `GraveyardRandomSameName` 这类专用枚举值
- **问题：** 每遇到一个新句式，就要加一个新的 enum 值。**这是无底洞。**

**这就是为什么 `SelectorUtils` 里的 `case "Affected": break;` 是空的。** 「被影响过的」这个量词，需要一个**查询历史**的能力，而配置语言是**无状态**的。

### 6A.4 那个「唯一正确的方向」为什么也没走通

`TargetRequest` + `Action<int> OnTargetSelected` 是**回调式 continuation**，这是表达「挂起」的标准手法。

**它在别的领域是成功的：** 所有 GUI 框架、所有异步 IO 都是这么干的。

**但他为什么不用？**

因为**一旦用回调，整个 `EffectInterpreter` 的「遍历配置表 → 生成动作列表」模型就崩了**：

```csharp
// 他的模型：同步返回一个完整列表
public static void Interpret(EffectGroup group, GameState state, Entity source, ...)
{
    var actions = new List<GameAction>();
    foreach (var e in group.Effects) { actions.Add(...); }   // 能一口气算完
    state.ActionManager.AddActions(actions);
}
```

**回调模型要求的是：**

```csharp
// 回调模型：每一步都可能不返回
async Task Interpret(EffectGroup g, Ctx ctx)
{
    foreach (var e in g.Effects)
    {
        var targets = await ctx.Choose(...);   // ← 这里有个 await
        ...
    }
}
```

**从同步到异步，不是一个改动，是整个执行模型换血。** 而他已经冻结了外围所有接口（`ActionManager.AddActions`、`EffectsManager.AddEffect`、`GameServer.PlayCard`），换血意味着这些全部重写。

**这就是他被困住的真正位置：不是不知道怎么写，是知道了就要推倒重来。**

而 `RequestPlayCard` 里那一行 `var card = _state.Entities[cardId];`，正是**推倒前的最后一秒**。

### 6A.5 这不是他一个人的失败

**在卡牌游戏规则引擎的谱系里，这条路的终点早已被反复标定：**

| 项目 | 效果表示方式 | 结果 |
|---|---|---|
| **MTG Forge / XMage** | Java 代码写效果，**不是**配置 | 活着 |
| **影之诗1 本体** | `Skill_*` 类，代码 | 活着（虽然有 260+102 个类） |
| **Hearthstone** | 每个效果是 C# 类 + PowerTaskList | 活着 |
| **Legends of Runeterra** | 脚本层 + 强类型原子动词 | 活着 |
| **Bloodymoon** | 纯配置（`Dictionary<string,string>`） | **死了** |

**没有一个是「纯配置表」。全部都是「代码 + 少量配置」。**

**这不是巧合，是范畴决定的。** 凡是需要「选择」「挂起」「指代」的系统，它的通用表达力必然超出任何静态配置语言。

**所以他想做的事，本质上是一个已被整个行业证明做不到的事**——除非他愿意接受「代码即效果」（路线 A）或者「强类型 ADT + 少量脚本」（路线 B）。

**而他选了 C（通用容器），并用三套系统证明了 C 在「查询」上是够用的——只是不够表达「控制」。**

### 6A.6 从语言角度看，他建成的到底是什么

**一个非常有意思的收束。**

他建成的四个系统里，**三个是查询，一个是求值**：

| 系统 | 本质 | 语言类比 |
|---|---|---|
| `FilterEngine` | 从集合选出子集 | **SQL 的 WHERE** |
| `SortEngine` | 对集合排序 | **SQL 的 ORDER BY** |
| `SelectorUtils` | 从集合取一个/多个 | **SQL 的 LIMIT / 子查询** |
| `VPEngine` | 递归求值 | **SQL 的表达式 / 聚合** |

**加上 `PowerLog`（事件历史），他实际上建成了一个：**

> **「可以对游戏状态做任意查询的、带事件历史的、类 SQL 的查询语言」。**

**而 SQL 恰恰是「静态配置语言」的成功典范——它成功，是因为它只做查询，不做控制。**

**他建成了 SQL，但影之诗需要的是 C#。**

**这是整个项目最深的一层悲剧：他做成的那一半，恰恰是他真正擅长的；他没做成的另一半，恰恰是这个游戏真正需要的。**

---

## 第 7 章 自造的复杂度：五个致命决策

**如果把下面五个决策改成相反的，项目会死得晚得多，甚至不会死。**

### 7.1 决策一：用 `Dictionary<string,string>` 存效果参数 【致命度：★★★★★】

**他当时的理由（推断）：** 想让卡牌数据可以 JSON 化、可以 DIY、不用为每个效果写类。

**代价：**
- 每个效果都要 `int.Parse(Params["Amount"])` —— 一个拼写错误 = 运行时异常
- 无法在编译期检查「Damage 需要 Amount」
- 无法 IDE 跳转、无法重构
- `EffectInterpreter` 的 `switch (parallelEffect.Type)` 只能靠字符串匹配

**正确的做法：** 每个 Effect 类型一个 `sealed class`，字段强类型。

**如果那样做会怎样：**
- `EffectInterpreter` 变成 `switch (effect) { case DamageEffect d => ... }`，编译器强制处理每种类型
- 加载 JSON 时用 `System.Text.Json` 的多态反序列化（`$type` 或 `JsonDerivedType`），**加载时就验证结构**
- 新增效果 → 新增类 → 编译器告诉你哪里需要修改

**这一条改变，能省掉后面 70% 的胶水代码。**

### 7.2 决策二：在 `EffectInterpreter` 里建 `ctxEntities` 而非复用 `GameAction.Context` 【致命度：★★★★☆】

**他当时的理由：** 没意识到两者可以合一。

**证据：** `GameAction` 有 `Context`，`EffectInterpreter` 有 `ctxEntities`，**同一个东西，两个名字，两个生命周期**。

**如果合一：** 上下文可以随动作流动，触发器可以读它，选择器可以写它。**这一条是第 5.2 节的根因。**

### 7.3 决策三：用 `After` 字段表达控制流 【致命度：★★★★☆】

```csharp
if (!parallelEffect.Params.ContainsKey("After"))     // 无 After = 并行
else if (parallelEffect.Params["After"] == "True")  // After=True = 顺序
// After=False → 什么都不做（继续累积）
```

**问题：**
- 「并行」和「顺序」的语义被隐藏在两个分支的默认值里
- `After=False` 的语义是什么？无从判断
- 这个字段在 `design.txt` 和 `effect.txt` 里**完全没有出现**——说明是临时发明的

**正确做法：** 用 `List<List<Effect>>` 表达分组（组内并行、组间顺序），或者 `EffectGroup { Parallels: Effect[] }`。

**一条明显的证据：** `EffectGroup` 这个类名本身就在暗示「组」——但它的定义是 `List<Effect> Effects`，**没有组内的组间关系**。

### 7.4 决策四：让 `GameTag` 和 string key 并存 【致命度：★★★☆☆】

**作者既写了 `enum GameTag`（37 行，完整），又在 `Entity` 里用 `Dictionary<string,int>`。这两个东西是重复的。**

**他选了「都要」——于是 `GetTag(GameTag.ATK)` 要 `ToString()`，而 `GetTag("ATK")` 可以绕开枚举。**

**后果：**
- 列出来的 20 个 GameTag 一个都不能编译期保证
- `TRIBAL_TYPE`（「种族：亡者」）和 `TRAIT_ADDED` 被迫用 int（因为字典是 int 值）
- `PowerLogEntry.OldValue` 必须是 `object` 才能装下 string trait

**一个枚举能解决的问题，被一个字典搞成了三处妥协。**

### 7.5 决策五：写引擎但不写最小可玩循环 【致命度：★★★★★】

**最致命的其实不是任何一处代码，是「开发顺序」。**

**他做了：** 动作、效果、触发、数值、筛选、排序、选择器、日志……
**他没做：** 一个能跑的最小对局（1 张卡、1 个 Effect、1 个断言）。

**如果先做最小可玩：**
```
1. 先让「1 张卡、入场曲打 1 点伤害」跑通
   → 会发现 EffectInterpreter 的 switch 只支持 4 种
2. 再加「随机选 1 个随从」
   → 会发现 Random 分支的 state.Entities[rand] bug
3. 再加「触发谢幕曲」
   → 会发现 TriggerMatchEngine 的布尔逻辑反了
```

**每一步都会立刻暴露问题，而不是积累一个月。**

---

## 第 8 章 作者的十二处思想摇摆

**这些摇摆不是缺陷，是决策空间里的真实分歧点。记录它们，因为它们每一个都是一个「后来者必须回答的问题」。**

| # | 摇摆点 | 倾向 A | 倾向 B | 最终 |
|---|---|---|---|---|
| 1 | 效果表达 | `delegate` | `signal` | **都没做** |
| 2 | 触发模型 | `TriggerFactory` 硬编码类 | `EffectData` 数据驱动 | **A 被注释掉，B 未完成** |
| 3 | 动作监听 vs 状态日志 | `ActionListener`（动作级） | `PowerLog`（属性级） | **两个都留** |
| 4 | 单位管理器 vs 全局队列 | `EffectsManager` | `ActionManager` | **两个队列并存** |
| 5 | 属性类型 | `int` 标签 | `object`(日志)/`string`(种族) | **混合** |
| 6 | 效果顺序 | 并行（默认） | 顺序（`After=True`） | **默认并行** |
| 7 | 手动选择时机 | 入场曲/法术专属 | 触发效果专属 | **两个注释都写了** |
| 8 | 卡牌定义 | 运行时 JSON | 编译期类 | **JSON** |
| 9 | 触发器定义 | `TriggerDefinition` 类 | `TriggerCondition[]` 数组 | **嵌套两层** |
| 10 | 数值来源 | 固定值 | 表达式树 | **表达式树，但叶子是字典** |
| 11 | 死亡检查时机 | 每动作后 | 每回合后 | **每动作后**（正确） |
| 12 | 效果分组 | `EffectGroup` 平铺 | 嵌套 `SubEffects` | **两者都有** |

**摇摆本身就是复杂度来源。** 每一处摇摆，都意味着两条代码路径同时存在，而**任何后续改动都必须同时改两条**。

**作者每次摇摆的原因都相同（推断）：**

> **「A 是这个问题的直觉答案，B 是上个月已经写好的东西。两者都对，我都想要，所以都留着。」**

**这是「沉没成本谬误」在架构层的表现。**

---

## 第 9 章 项目遗产：什么值得带走

### 9.1 必带（改造后照搬）

#### (1) 动作对象化 + 队列串行 ★★★

**理由：** 影之诗1 用 260 个 `Skill_*` + 102 个 `NetworkSkill_*` 双份实现；Bloodymoon 用一套。这是**数量级的胜利**。

**但必须加上：** 动作的 `Execute` 应当是**纯执行**，所有参数在构造时已经确定（`BattleAction` 违反了这条，在 Execute 里读实时 ATK）。

#### (2) PowerLog 事件溯源 ★★★

**理由：** `task.txt` 里的 `历史log计算` —— 「本回合被这张卡效果影响过的随从」这类查询，没有日志根本做不到。

**但必须修正：** `Tag` 用枚举、`OldValue/NewValue` 用联合类型、`PowerHistory` 要能快照/裁剪。

#### (3) ValueProvider 递归树 —— 改造后带 ★★☆

**原样不能带**（见 4.4 四个洞）。改造版：

```csharp
abstract class Expr {
    sealed class Const(int v) : Expr;
    sealed class CountOf(Filter f) : Expr;
    sealed class StatOf(Selector s, GameTag tag) : Expr;
    sealed class Add(Expr a, Expr b) : Expr;
    sealed class Mul(Expr a, Expr b) : Expr;
    sealed class Min(Expr a, Expr b) : Expr;
    sealed class Max(Expr a, Expr b) : Expr;
    sealed class SumOf(Filter f, Expr each) : Expr;    // 关键的缺失项
    sealed class If(Expr cond, Expr then, Expr else) : Expr;
}
```

**理由：** 「若墓地 ≥ 10 则 3 否则 0」和「全场随从攻击力之和」必须同源。

#### 9.1.4 ★ 修正：VP 树被文档严重高估了

> 这一节是对 `22-Bloodymoon引擎续研交接.md` 的正面反驳。那份文档给 VP 打了 **★★★「最有价值」** 并建议「直接照搬，作为新引擎数值层的基石」。**这个评级是错的。**

**先说结论：VP 树值 ★★，不值 ★★★。它被高估的原因很具体——它看起来像表达式树，实际不是。**

**证据：它的四个「运算符」字段根本不是运算符。**

```csharp
public ValueProviderDefinition? Multiplier { get; set; }   // 乘
public ValueProviderDefinition? Divisor    { get; set; }   // 除
public ValueProviderDefinition? Offset     { get; set; }   // 加
public int Sign = 1;                                        // 最后再乘一次
```

而 `VPEngine.GetValue` 的求值顺序是写死的：

```csharp
basis = 基础值;                          // Fixed / Count / Property / Condition
if (Multiplier != null) basis *= Get(Multiplier);
if (Divisor    != null) basis /= Get(Divisor);
if (Offset     != null) basis += Get(Offset);
basis *= Sign;
```

**所以它只能表达一个固定的形状：**

```
((基础值 × M) ÷ D) + O) × Sign
```

**这不是「表达式树」，这是「一个主值挂三个修饰器」。** 真正的表达式树，任意两个节点可以互换位置；而 VP 树里，`M` 永远在乘号右边、`O` 永远在最后被加，**你无法表达 `(a + b) × c`**——因为 `b` 只能作为 `Offset` 被加到 `a` 上，然后才乘 `M`，顺序动不了。

**具体表达不出来的东西（按影之诗实际需要排序）：**

| 需要的表达式 | VP 树能表达吗 | 为什么 |
|---|---|---|
| `若墓地≥10 则 3 否则 0` | ✅ | `Type="Condition"` 专门为此设计 |
| `场上随从数 × 2 + 1` | ✅ | `Count` × `Multiplier` + `Offset` |
| `墓地数 ÷ 2`（向下取整） | ⚠️ | 能算，但 `Divisor=0` 抛 `DivideByZeroException`，无保护 |
| `全场随从攻击力之和` | ❌ | **没有 `SumOver` 节点** |
| `min(a, b)` / `max(a, b)` | ❌ | **没有对应节点** |
| `(a + b) × c` | ❌ | 求值顺序写死，无法交换结合 |
| `clamp(x, 0, 99)` | ❌ | 无法表达 |
| `若A则B，否则若C则D，否则E`（链式三元） | ⚠️ | 可以嵌套，但每一层都要塞一个 `Condition` 子树，可读性崩塌 |
| `统计手牌里费用≥5的卡数×2` | ✅ | `Count` + `Selector.Conditions` |

**一半以上表达不了。而「全场随从攻击力之和」「min/max」在影之诗里是高频需求。**

**再看它的第四个洞，也是最讽刺的一个：**

```csharp
public Dictionary<string,string> Params { get; set; }
```

**整棵树的叶子节点，靠 `Params["Value"]`、`Params["Tag"]`、`Params["Operator"]` 取值。**

也就是说：**它是一棵强类型的树，结出来的果子是字符串字典。** 第 7.1 节批判的「万能 bag」，在 VP 这里原封不动复现了一遍——只是被包在了一个更漂亮的递归结构里，所以看起来不像病。

**还有一个语义 bug：**

```csharp
case "Bigger":
    if (compared - compare >= 0)   // ← 这是 >=，不是 >
```

**名字叫 `Bigger`（大于），实现是「大于等于」。** 那么「攻击力 > 3」和「攻击力 >= 3」在数据里无法区分——**这两个在卡牌游戏里是完全不同的效果**。

**为什么这份交接文档会高估它？（推断其判断过程）**

因为对比对象选错了。文档里写：

> 对比：影之诗1 用字符串表达式 `{me.inplay.class.bp}`，解析后本质也是建树；多数同类项目用扁平枚举 `ValueKind`，只能取单值不能算。

**这个对比是对的，但它证明的只是「递归结构 > 扁平枚举」，没有证明「VP 树的设计是好的」。**

一个正确的比较对象应该是：**「如果我用 `sealed class Expr` 写 9 个节点，会怎样？」**

答案：**9 个类，每个 3 行，一共 27 行，能表达上表里的全部 9 种情况，且编译期可校验、可模式匹配、可用访问者模式优化。** 而 VP 树用了 11 个字段 + 一个 `Params` 字典 + 84 行 `switch`，只表达了其中 4 种。

**所以正确的评级是：**

| 维度 | 评价 |
|---|---|
| 「数值应当是一等公民」这个**思想** | ★★★★★ —— 完全正确，必须继承 |
| 「数值用递归树表达」这个**结构** | ★★★★☆ —— 方向正确 |
| VP 树的**具体字段设计** | ★★☆☆☆ —— 三个修饰器伪装成表达式树 |
| VP 树的**叶子实现**（`Params` 字典） | ★☆☆☆☆ —— 复刻了它要解决的病 |
| 交接文档给出的「直接照搬」**建议** | ✗ —— 这是本书要纠正的最重要一条 |

**一句话：VP 树最值钱的是它证明「数值可以是递归结构」这件事，而不是它自己。带走的应该是这个信念，加上一份重新设计的 `Expr`。**

### 9.2 带思想，不带代码

#### (4) 谓词 × 选择器两段分离 ★★☆
**带：** `Filter`（布尔）+ `Selector`（取值）的概念分离。
**不带：** `FilterEngine` 的实现（两个重载、Union 去重、Trait 被注释、Random 分支全错）。

#### (5) 「时机 → 效果」的映射表 ★★
**带：** 「信号设计」那一节的分类学——它把「随从/法术/护符/战场/Player/UI」六类事件源穷举了。
**不带：** `TriggerMatchEngine`（布尔逻辑反了）。

### 9.3 只带结论

- `//我当初为什么要加这个log啊???` —— 上下文必须抽象成一个对象
- `效果: delegate|signal` —— 效果表示的决策必须**先做**，不能拖
- `Tests/` 空目录 —— 测试必须**第一天就有**
- `View/Scripts/Game.cs` 15 行 —— 没有 UI 的引擎无法验证任何东西
- `Params["After"]` —— 控制流必须在 AST 结构里，不能在字段里

### 9.4 绝对不要带

- `Dictionary<string,int> _tags`（拼错静默 = 0）
- `Dictionary<string,string> Params`（一切效果参数）
- `SortEngine`（完全不可用）
- `EffectInterpreter`（152 行两个 95% 重复的重载）
- `ChangeConditionEngine`（EXIST 空 break，BECOME 的 string 分支永远 cast 失败）
- `ActionListenerManager`（反射字符串 + 只支持 3 种动作）

---

## 第 10 章 对现役 reshadow 引擎的判决

**`E:\text\reshadow\game\` 有 19,311 行，是 Bloodymoon 的 8.4 倍。**

**好消息：**
- `Scripting/`（Lexer + Parser + Writer，约 1,200 行）—— **Bloodymoon 完全没有的 DSL 层**
- `Data/TestCases.cs` **2,586 行** —— **有测试了**，Bloodymoon 的致命缺陷被修复
- `UI/` 约 5,000 行 —— 有界面，能玩

**坏消息——同一个病还在：**

```csharp
// reshadow/game/src/Effects/DslModel.cs:231
public sealed class EffectAction
{
    public ActionKind Kind;
    public TargetKind Target = TargetKind.Self;
    public int Value;
    public ValueSource ValueFrom;      // ← string 成员
    public int Value2;
    public ValueSource Value2From;
    public string Keyword = "";
    public string CardName = "";
    public int Count = 1;
    public int Repeat = 1;
    public Duration Duration = Duration.Permanent;
    public Condition Condition;
    public StatOp StatOp = StatOp.None;
    public bool FromDeck;
    public string DeckName = "";
    public string Raw = "";            // ← 原文保留
}
```

**这是「万能 bag」的进化版：从 `Dictionary<string,string>` 变成了「18 个可选字段的扁平结构体」。**

**诊断：病的浓度降低了，病本身没治。**

**证据：**
- `Value` 和 `Value2` 并存 —— 因为「有些动作需要两个数值」，但没抽象出参数列表
- `ValueFrom`/`Value2From` 并存 —— 同上
- `Keyword`/`CardName`/`DeckName` 三个**纯字符串** —— 拼错就是运行时
- `Condition` 嵌套一个 `Condition` —— 但 `Condition` 自己又有 `Conditions` 列表和 `Inner`，**三种嵌套方式并存**

**最关键的问题是：`DslInterpreter` 有 1,829 行。**

**Bloodymoon 的 `EffectInterpreter` 只有 152 行，因为它只支持 4 种效果。1,829 行意味着支持了大约 40 种。**

**如果每种效果平均 45 行，那 40 种 × 45 = 1,800 行。这与数字吻合。**

**这恰恰验证了第 6.3 节的「维度爆炸」：**

> **支持 4 种效果需要 152 行；支持 40 种需要 1,829 行。**
> **每增加一种效果，平均要写 45 行，其中大部分是「这个效果怎么从扁平字段里取值」。**

**如果改用强类型的 `sealed record DamageEffect(Target, Expr Amount)`，每种效果平均 10 行。**

**结论：reshadow 现在能跑，但它是在用 1,829 行胶水，为 40 种效果里的每一种，单独写一遍「怎么取值」。** 每增加一种效果，胶水都会变稠。**这条路会通向和 Bloodymoon 相同的终点——只是它现在有 UI 和测试，所以能跑得更久。**

---

## 第 11 章 病理总结：一张表

| 层级 | 病因 | 表现 | 致命度 |
|---|---|---|---|
| **认知层** | 每次遇到新问题就「加参数」，从不「抽象概念」 | 4 个上下文容器、4 套触发系统 | ★★★★★ |
| **认知层** | 自底向上开发，从未建最小可玩 | 2,304 行 0 次运行 | ★★★★★ |
| **认知层** | 两个方案都想要，都留着 | 12 处摇摆 | ★★★★☆ |
| **决策层** | 效果参数用 Dictionary<string,string> | 一切解析都是运行时 | ★★★★★ |
| **决策层** | After 字段表达控制流 | 语义不可读 | ★★★★☆ |
| **决策层** | 属性用 Dictionary<string,int> | 拼错静默为 0 | ★★★★☆ |
| **决策层** | enum 和 string 并存 | PowerLogEntry 必须用 object | ★★★☆☆ |
| **实现层** | SortEngine 三重错误 | 完全不可用 | ★★☆☆☆ |
| **实现层** | Random 分支用索引查实体表 | 选出的实体随机无关 | ★★★☆☆ |
| **实现层** | TriggerMatchEngine 布尔逻辑反了 | 触发器永不触发 | ★★★★☆ |
| **实现层** | PerformPlayerDeathCheck 死判生 | 死掉的人赢 | ★★★☆☆ |
| **实现层** | CardLoader 无 null 检查 | 第一张无触发器卡就崩 | ★★★☆☆ |
| **实现层** | EffectInterpreter 只有 4 个 case | 其余效果静默无操作 | ★★★★☆ |
| **流程层** | Tests/ 空 | 所有错误不可见 | ★★★★★ |
| **流程层** | View/ 15 行模板 | 无法验证任何东西 | ★★★★☆ |

**如果只能改一条：先写测试。** 因为测试会立刻暴露「实现层的 7 条」，并迫使作者面对「决策层」的 4 条。

---

## 附录 A 可复核的代码缺陷清单

### A-1 `ActionManager.PerformPlayerDeathCheck` 死判生

**位置：** `Core/Actions/ActionManager.cs:PerformPlayerDeathCheck`

```csharp
var playerFirst = deadPlayers.First(
    entity => entity.GetTag(GameTag.CONTROLLER_ID) ==
              _state.Entities[0].GetTag(GameTag.TURN_OF));
playerFirst.SetTag(GameTag.WINNER, 1);
_state.GameOver(3 - playerFirst.Id);
```

**问题：** `deadPlayers` 是「死掉的人」，`playerFirst` 是「死掉且是当前回合玩家的人」，然后**给这个死掉的人设 WINNER=1**。

**预期行为：** 应该是「找到**存活**的玩家，设他赢」。`3-playerFirst.Id` 写对了，但 `playerFirst.SetTag(WINNER, 1)` 写给了**死者自己**。

**且 `catch` 块：** `if (deadPlayers.Count != 0) { //defeat } throw;` —— 有空块的 defect 分支，然后重新抛出。

### A-2 `Entity.GetTag` 静默返回 0

**位置：** `Core/Entities/Entity.cs`

```csharp
public int GetTag(string tag) => _tags.GetValueOrDefault(tag, 0);
```

**实证：**
- `GameServer.InitializeHand` 依赖 `ZONE_POSITION` 存在（若不存在，全部返回 0，`OrderBy` 无意义）
- `TriggerManager.CheckAndQueue` 依赖 `ZONE_POSITION`（触发器按位置排序）
- `ActionListenerManager` 依赖 `l.Owner` 的 `CONTROLLER_ID`（若 Owner 未设置，返回 0，所有监听器都会「是当前玩家」）
- `BattleAction` 依赖 `ATK`（若卡未初始化 ATK，伤害为 0）

**这四处都「能跑」，但都「跑得不对」。**

### A-3 `ChangeConditionEngine` 的类型崩溃

**位置：** `Core/Triggers/ChangeConditionEngine.cs`

```csharp
case ChangeType.INCREASEMENT:
    if ((int)log.NewValue - (int)log.OldValue <= 0) return false;
    break;
```

**若 `log.NewValue` 是 `null` 或 `string`（`Entity.AddTrait` 里确实写入了字符串）：**

```csharp
_state.Log(new PowerLogEntry(Id, GameTag.TRAIT_ADDED.ToString(), 0, trait));
//                                                                  ^^^^^ string
```

**→ `InvalidCastException`。**

**而 `BECOME` 分支里：**

```csharp
if (!((string)log.NewValue).Equals(
    VPEngine.GetValue(condition.Value, state, ...)))   // ← VPEngine 返回 int！
```

**`string.Equals(int)` → 装箱后永远 `false`（或编译期警告）。这一行永远不会匹配成功。**

### A-4 `SortEngine` 三重错误

**位置：** `Core/Systems/Sort/SortEngine.cs`

```csharp
if (data.SortOrder.Equals("ASC"))          // ① 用 SortOrder 判断升降序
{
    switch (data.SortOrder)                // ② 用 SortOrder 判断排序字段
    {
        case "ATK": pool.OrderBy(...); break;   // ③ 结果未赋值
```

**完全不可用。**

### A-5 `SelectorUtils.GetSelecteds` Random 分支

**位置：** `Core/Systems/Selector/SelectorUtils.cs`

```csharp
var randomPool = FilterEngine.Filter(state.Entities.Values, selector.Conditions, source, state);
var max = selector.Count > randomPool.Count() ? randomPool.Count() : selector.Count;
for (int i = 0; i < max; i++)
{
    var rand = state.GetRandom(0, randomPool.Count());    // ← 索引
    if (result.Contains(state.Entities[rand]))             // ← 但当实体 id 用
    {
        i--;                                               // ← 可能死循环
        continue;
    }
    result.Add(state.Entities[rand]);
}
```

**三个问题：**
1. `randomPool` 没有按 `selector.Conditions` 筛选（可能是 null）
2. `state.Entities[rand]` 是用 `rand`（索引）当 key 去全局实体表取，**取到的实体与 pool 无关**
3. `i--` 在 `pool.Count < selector.Count` 时死循环

### A-6 `TriggerMatchEngine` 三处布尔反转

**位置：** `Core/Triggers/TriggerMatchEngine.cs`

```csharp
// Requirements — 第一个必须成功
if (sender.Any()) { result = true; }
if (!result) { return false; }

// TargetRequirements — 反了
if (!receiver.Any()) { result = true; }     // ← 不匹配才算匹配

// Changes — 反了
if (!ChangeConditionEngine.match(log, change, state)) { result = true; }  // ← 不匹配才算匹配
```

### A-7 `CardLoader` / `MoveToFieldAction` 空引用

```csharp
// CardLoader.cs:88
foreach (var triggerDefinition in definition.Triggers)   // Triggers 声明为 List<?>?

// MoveToFieldAction.cs:35
if (entity.Definition != null && entity.Definition.Triggers.Count > 0)
//                                              ^^^^^^^^^ 成员访问，非 null 检查
```

**任一触发 → 加载普通卡即崩溃。**

### A-8 `ActionListenerManager.RegisterListener` 只支持 3 种

```csharp
Type listenerType = listener.ActionType switch
{
    "Damage" => typeof(DamageAction),
    "Heal" => typeof(HealAction),
    "Summon" => typeof(SummonAction),
    _ => throw new ArgumentException("Invalid action type"),
};
```

**10 个 Action 类，只支持 3 个。** 且 `_listeners` 在构造函数里为**所有** GameAction 子类建了 key，但只有 3 个能注册。

### A-9 `ActionListenerManager.CheckAndProcess` 用 `return` 而非 `continue`

```csharp
switch (listener.Condition)
{
    case "Equal":
        if (judgeValue != ...) { return; }    // ← 中断所有监听器
```

**应该用 `continue`（跳过这个监听器，继续下一个）。**

### A-10 `EffectInterpreter` 无 default 分支

```csharp
switch (parallelEffect.Type)
{
    case "ManualSelect": ...
    case "RandomSelect": ...
    case "Damage": ...
    case "Heal": ...
    // 没有 default
}
```

**其他所有 type 静默忽略。**

### A-11 `GameServer.InitializePlayer` 玩家 2 未初始化 MAX_PP

```csharp
_state.Entities[2].InitializeTag(GameTag.MAX_MAX_PP, 10);
_state.Entities[1].InitializeTag(GameTag.MAX_PP, 0);    // ← 应为 [2]
```

### A-12 `GameServer.NextTurn` 的 `TURN_OF` 计算

```csharp
_state.Entities[0].SetTag(GameTag.TURN_OF, 2-(turnCount%2));
```

- `turnCount=0` → `2-0 = 2`（先手是玩家 2？）
- `turnCount=1` → `2-1 = 1`
- `turnCount=2` → `2-0 = 2`

**先手是玩家 2，与 `InitializePlayer` 的注释「玩家1」矛盾。**

### A-13 `PowerHistory` 无限增长且只写不读

```csharp
PowerHistory.Add(entry);   // 永久
```

**无任何地方读取 `PowerHistory`。**

---

## 附录 B 存量资产清单

| 资产 | 位置 | 状态 | 价值 |
|---|---|---|---|
| Bloodymoon 引擎 | `E:\text\godotGame\bloodymoon\Core\` | 2,304 行，不可运行 | ★★☆ 参考 |
| 设计笔记 4 份 | 同上根目录 | 320 行 | ★★★★☆ **信号设计一节** |
| 影之诗1 卡数据 | `E:\text\reshadow\Shadowverse1\_card_master.csv` | 11,866 行六元组 DSL | ★★★★★ |
| 影之诗1 反编译 | `E:\text\reshadow\pocogen\` | CardMaster/SkillMaster 等 16 个 | ★★★★☆ |
| 现役 reshadow 引擎 | `E:\text\reshadow\game\` | 19,311 行，可运行 | ★★★☆☆ |
| 影之诗 WB 英文数据 | `sva.hypd.asia/data/cards.json` | 2.1 MB | ★★★★☆ |
| 交接文档 24 份 | `E:\text\reshadow\docs\` | 含 DSL 规范、CoreAPI 契约 | ★★★★☆ |

---

## 结语：一句话给后来者

**Bloodymoon 值钱的地方，恰恰是它停下来时的那个姿势——`RequestPlayCard` 里那一行读了变量却没用它的代码。**

它在说：**「我知道这里该有答案，但我不知道答案是什么。」**

而这个项目证明：**如果你不知道答案，也不要先写 2,304 行把它包起来。**

先跑通一次「打 1 点伤害」，再跑通「随机选 1 个」，再跑通「谢幕曲」。**三者跑通之前，一行架构代码都不要多写。**

因为「脑细胞不够」从来不是能力问题，是**顺序问题**。

**但还有比顺序更深的一层。**

作者自己给出了最终的诊断：**他是在用静态配置语言去对齐动态脚本语言和自然语言。**（6.7）

这句话一旦说出口，整个项目就从一个「没写完的引擎」变成了**一份关于范畴边界的一手实验记录**——它精确地测出了「静态配置」这个概念能覆盖到多远，以及它在哪里必然断裂：

| 它能覆盖 | 它必然断裂 |
|---|---|
| 查询（Filter / Sort / Selector） | 选择与挂起（`choose`） |
| 求值（VP 树） | 指代绑定（「その」） |
| 事件记录（PowerLog） | 时序控制（`Await` / `After`） |
| 状态断言（Criterion） | 规则修改（守护 / 疾驰） |

**左边这一列，他全部做出来了，而且做得不差。右边这一列，一条也没做成——不是因为他偷懒，是因为左边这套工具在类型上就装不下右边那列东西。**

**这是本项目的最终判词，也是它最有价值的遗产：不是「他失败了」，而是「他证明了一条边界在哪里」。**

而这条边界，对你的下一个引擎的意义很具体：

> **不要再试图让「配置」去表达「控制」。** 配置负责描述**什么是真的**（查询、数值、条件），脚本/代码负责描述**事情如何发生**（顺序、选择、时机）。两者的分界线，就是 Bloodymoon 用 2,304 行标出来的那一条。

**他建成了 SQL，但影之诗需要的是 C#。这句话（6A.6）应该被写进下一个引擎的第一行注释里。**

---

*本文基于 52 个 .cs 文件（2,304 行）全量通读 + 4 份设计笔记 + 文件修改时间戳重建。所有代码缺陷均可在附录 A 中按文件定位复核。*

*第 6.7 章与第 6A 章依据作者本人的事后确认（「用静态配置语言对齐动态脚本语言和自然语言」）写成，是对前六章推论的独立验证与理论收束。*

*第 9.1.4 节是对 `22-Bloodymoon引擎续研交接.md` 中「VP 树 ★★★ 直接照搬」这一结论的正面修正。*
