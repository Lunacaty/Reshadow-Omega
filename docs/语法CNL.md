这份文档是基于你项目中 `KernelV3.Lang`（`EnglishCompiler`、`PrefixParser`、`ActionParser`、`TargetParser`、`ConditionCompiler`、`Tokenizer` 以及三大编织器 `EnhanceWeaver` / `InsteadWeaver` / `MetaModeWeaver`）的**真实源码实现**逆向提炼出的 **《受限自然语言端（CNL）DIY 造卡语法手册》**。

在你的四端同构造卡体系（① 表单端、② 积木端、③ PyAST 端、④ 受限自然语言 CNL 端）中，**受限自然语言端（`eng_cnl`）** 遵循《影之诗：超凡世界》官方英文卡面行文规范。只要严格按本手册的句式编写，编译器就能 **100% 零歧义地编译为底层 AST**，并自动生成官方级简中卡面（`ChineseCardPrinter`）与积木树。

---

## 一、 编译器三大铁律（动笔前必读）

为什么随便写一句散漫的英文会编译报错？因为引擎为了消灭“静默吞词、效果偷工减料”，在语法层设立了三条硬性红线：

1. **铁律一：句尾零残留守卫（`AssertEnd`）**
   * 每一个以句号 `.` 结尾的句子，必须从头到尾被游标（`TokenCursor`）100% 消费完毕。**哪怕多写一个编译器不认识的副词或介词，也会立即阻断报错**，绝不静默跳过。
2. **铁律二：代词强制前序绑定（`StrictPronounCheck`）与“最近焦点原则”**
   * 当你在句中使用 `it`、`them`、`its`、`their` 时，当前能力链前面**必须已经出现过产生焦点槽位的动作或主语**，否则直接报 `代词 it 缺少前序绑定`：
     * 执行了 `Select ...` $\rightarrow$ 焦点锁定到 **`$selected`**（所选目标）。
     * 执行了 `Summon ...` / `Add ...` / `Draw ...` $\rightarrow$ 焦点锁定到 **`$created`**（新生成/抽到的卡）。
     * 执行了针对自身的动作（如 `Evolve this follower` / `Give this follower +1/+1`） $\rightarrow$ 焦点切回 **`$self`**（本卡自身）。
     * 触发器带主语（`Whenever an allied follower enters...`） $\rightarrow$ 默认焦点为 **`$trigger`**（触发事件的那张卡）。
     * 交战类触发頭（`Follower Strike:` / `Clash:`） $\rightarrow$ 默认焦点为 **`$opposing`**（交战的敌方随从）。
3. **铁律三：卡名匹配与 `#卡号` 直引机制**
   * 词法器（`Tokenizer`）会按已注册卡名做**最长前缀匹配**（自动支持 `-s`、`-es`、`Fairy -> Fairies` 等复数变形）。
   * **DIY 神器**：如果你引用的是尚未取英文名的中文 DIY 卡，或者想避免同名卡冲突，**可以直接在任何需要写卡名的地方写 `#卡号`**（例如：`Summon 2 #90011110.` 或 `Gain Crest: #10114110.`）！

---

## 二、 卡面段落结构与常驻属性语法

### 2.1 分段符与进化域标签
在一段卡面文本中，编译器按以下符号切分能力段落：
* **换行符 `\n` 或 `<hr>`**：切分为独立的能力段落（每个段落独立结算触发器）。
* **`<ev>...</ev>`**：进化后作用域。包裹在内的能力会自动附加 `is Evolved($self)` 前置条件（未进化时不生效）。
* **`<sev>...</sev>`**：超进化后作用域。包裹在内的能力会自动附加 `is SuperEvolved($self)` 前置条件。

### 2.2 常驻关键词（Innate Keywords）
可直接写在卡面最开头（支持句号分隔，或用 `Keyword:` 引导）：
```text
Ward. Rush.
```
或使用 DIY 专用声明头（逗号或 `and` 分隔）：
```text
Keywords: Ward, Storm, Bane, Drain, Ambush, Aura, Intimidate, Barrier, Ignores Ward.
```

### 2.3 常驻限制与被动光环句（Passive Aura）
直接独立成句即可编译为常驻能力或带参关键词：

| 想要实现的效果                 | 标准 CNL 写法（严格匹配）                                                                      | 编译结果                                             |
| :----------------------------- | :--------------------------------------------------------------------------------------------- | :--------------------------------------------------- |
| **不可打出**（融合配件卡）     | `Can't be played.`                                                                             | `cannot_be_played`                                   |
| **不可攻击**                   | `Can't attack.` 或 `Can't attack followers or leaders.`                                        | `cannot_attack`                                      |
| **不能攻击主战者**             | `Can't attack leaders.`                                                                        | `cannot_attack_leaders`                              |
| **不能攻击随从**               | `Can't attack followers.`                                                                      | `cannot_attack_followers`                            |
| **免能力破坏**                 | `Can't be destroyed by abilities.`                                                             | `cannot_destroy`                                     |
| **一回合可攻击 N / X 次**      | `Can attack 2 times per turn.` / `Can attack twice per turn.` / `Can attack X times per turn.` | `max_attacks_per_turn(N/X)`                          |
| **单次受伤上限（护盾）**       | `Can't take more than 3 damage at a time.`                                                     | `damage_cap(3)`                                      |
| **受到伤害增加（易伤）**       | `Takes 1 more damage.`                                                                         | `damage_taken_bonus(1)`                              |
| **0 进化点免费进化**           | `Can evolve for 0 evolution points.`                                                           | `free_evolve`                                        |
| **0 超进化点免费超进化**       | `Can super-evolve for 0 super-evolution points.`                                               | `free_super_evolve`                                  |
| **嘲讽锁定（敌方只能选本卡）** | `Your opponent can't select anything other than this card.`                                    | `targeting_restriction`                              |
| **封印入场曲 / 爆能强化**      | `Enemy followers' Fanfare and Enhance abilities don't activate.`                               | 授予敌方全场 `suppress_fanfare` / `suppress_enhance` |

### 2.4 护符初始吟唱与手牌融合声明
* **初始吟唱**：`Countdown (3)`（可单独占一行，或直接写在 `Last Words:` 前面）。
* **融合材料声明**：`Fuse: <材料目标描述>`（单独占一行，声明本卡可融合哪些手牌）：
  * 按兵种/卡种：`Fuse: Loot cards.` / `Fuse: Artifact amulets.`
  * 按职业：`Fuse: Forestcraft cards.`
  * 按费用+兵种：`Fuse: 2-cost Artifact cards.`
  * 指定多张特定卡名：`Fuse: Ominous Artifact β and Ominous Artifact γ.`

---

## 三、 触发器与前缀语法（Prefixes & Triggers）

一句完整能力的头部遵循**循环剥离机制**，你可以按以下顺序自由组合前缀：
> **`[区域激活声明] -> [回合归属] -> [频率限制] -> [触发头 / 事件从句] -> [条件从句] -> <动作序列>.`**

### 3.1 监听区域声明（默认在战场 `Board` 监听）
* **在手牌中生效**：`Activates in hand.`（写在段落第一句，本段后续触发器均在手牌中监听）
* **在牌组中生效**（瞬念召唤）：`Activates in deck.`（写在段落第一句，配合 `Invoke this card.` 使用）

### 3.2 回合归属与频率前缀
* **回合归属**：
  * `During your turn,`（我方回合中）
  * `During your opponent's turn,`（敌方回合中）
* **频率限制**（每回合限 1 次）：
  * `Once on each of your turns,`
  * `Once on each of your opponent's turns,`
  * `Once per turn,`

### 3.3 冒号 / 连字符能力头（Keyword Headers）

| 能力头写法                | 含义与底层规则                                                                                  |
| :------------------------ | :---------------------------------------------------------------------------------------------- |
| `Fanfare:`                | **【入场曲】** 从手牌打出时触发（法术卡直接写效果即可，无需写 `Fanfare:`）。                    |
| `Last Words:`             | **【谢幕曲】** 在战场被破坏、或纹章倒计时归零时触发。                                           |
| `Evolve:`                 | **【进化时】** 🚨 **仅限玩家手动消耗 EP 进化（或手动超进化连带触发）**！效果自动进化不触发。     |
| `Super-Evolve:`           | **【超进化时】** 🚨 **仅限玩家手动消耗 SEP 超进化触发**！                                        |
| `On Evolve:`              | **【当本随从进化时】** 无论手动进化还是卡牌效果自动进化都会触发。                               |
| `Strike:`                 | **【攻击时】** 攻击敌方随从或敌方主战者时均触发。                                               |
| `Follower Strike:`        | **【随从攻击时】** 仅在攻击敌方**随从**时触发，自动将目标绑定到 `$opposing`（可用 `it` 指代）。 |
| `Clash:`                  | **【交战时】** 与敌方随从交战（含主动攻击与被攻击）时触发，自动将交战对象绑定到 `$opposing`。   |
| `Engage:` / `Engage (2):` | **【启动】** 护符主动启动能力（括号内为消耗的 PP，每回合限 1 次）。                             |
| `On Spellboost:`          | **【魔力增幅时】** 本卡在手牌中受到魔力增幅时触发。                                             |
| `Enhance (N):`            | **【爆能强化 N】** 可用 PP $\ge N$ 时强制支付 $N$ 费并触发（支持与前文 `Fanfare:` 自动编织）。  |
| `Necromancy (N) -`        | **【唤灵 N】** 墓场数 $\ge N$ 时自动扣除 $N$ 点墓场并触发（`:` 或 `-` 均可）。                  |
| `Combo (N) -`             | **【连击 N】** 本回合已打出卡牌数（含本卡）$\ge N$ 时触发。                                     |
| `Rally (N) -`             | **【协作 N】** 本局已进场友方随从数（不含正在结算入场曲的本卡）$\ge N$ 时触发。                 |
| `Earth Rite (N) -`        | **【土之秘术 N】** 场上土之印层数 $\ge N$ 时扣除 $N$ 层并触发。                                 |
| `Skybound Art:`           | **【奥义】** 奥义槽（当前回合数 + 在手期间我方进化次数）$\ge 10$ 时触发。                       |
| `Super Skybound Art:`     | **【解放奥义】** 奥义槽 $\ge 15$ 时触发。                                                       |

### 3.4 回合边界与 `When / Whenever` 事件从句
* **回合开始 / 结束**：
  * `At the start of your turn,` / `At the end of your turn,`
  * `At the start of your opponent's turn,` / `At the end of your opponent's turn,`
  * `At the start of each turn,` / `At the end of each turn,`
* **玩家行为事件（`Whenever you ...` / `When you ...`）**：
  * `Whenever you draw a card,` / `Whenever you draw <目标>,`
  * `Whenever you play <目标>,`（如：`Whenever you play another card,`, `Whenever you play an Enhanced card,`, `Whenever you play a Runecraft spell,`）
  * `Whenever you play or Fuse <目标>,`（双事件并列监听！）
  * `Whenever you discard <目标>,`
  * `When you Fuse to this card,`（在手牌被融合时触发）
  * `When you've Fused both to this card,`（双材料均已融合进本卡时触发）
  * `Whenever you Fuse [<目标>],`（我方进行任意融合时触发）
  * `Whenever you Engage <目标>,`（启动护符时触发）
  * `Whenever you perform Earth Rite,`（发动土之秘术时触发）
  * `Whenever you select Modes,`（选择模式时触发）
  * `When you gain this crest,`（获得本纹章时立即触发）
  * `Whenever your leader's defense is restored,`（我方主战者回血时触发）
* **单位状态事件（`Whenever / When <主语 Target> <谓语>,`）**：
  * `<主语> enters the field,`（进入战场时；若主语写 `another allied follower` 会自动排除本卡自己）
  * `<主语> leaves the field,`（离开战场时）
  * `<主语> is destroyed,`（被破坏时）
  * `<主语> is banished [from the field],`（被消失时）
  * `<主语> takes damage [but isn't destroyed],` / `<主语> is damaged [but isn't destroyed],`（受到伤害[且存活]时）
  * `<主语> attacks [a follower / a leader / the enemy leader],`（发起攻击时）
  * `<主语> evolves [or super-evolves],`（进化时）
  * `<主语> super-evolves,`（超进化时）
  * `<主语> is given +attack or defense,`（获得攻防增益时）
  * `When this card is discarded,` / `When this card is banished,` / `When this card is invoked,`

---

## 四、 目标选择器语法（TargetSpec NP 公式）

凡是动作或事件中需要写 `<Target>`（目标）的地方，必须严格遵守 `TargetParser` 的语序公式：

$$\text{[量词]} + \text{[前置修饰词]} + \text{[归属方]} + \text{[兵种/职业]} + \text{[核心名词]} + \text{[区域短语]} + \text{[后置定语]}$$

### 4.1 专用固定指代词（最高优先级，直接写）
* **自身与槽位代词**：
  * `this follower` / `this card` / `this amulet` / `this crest` / `itself` $\rightarrow$ 本卡自身（`$self`）
  * `it` / `them` $\rightarrow$ 最近绑定的焦点槽位（`$selected` / `$created` / `$self` / `$trigger` / `$opposing`）
  * `the first selected follower` / `the second selected card`（支持 `first` 到 `ninth`） $\rightarrow$ 多目标选择时的第 $N$ 个目标（`$choose1`..`$choose9`）！
  * `the opposing follower` $\rightarrow$ 交战目标（`$opposing`）
  * `the exact copy` / `the copy` $\rightarrow$ 刚生成的复制体（`$created`）
* **主战者与特殊区**：
  * `your leader` / `yourself` $\rightarrow$ 我方主战者
  * `the enemy leader` / `your opponent` $\rightarrow$ 敌方主战者
  * `both leaders` / `all leaders` / `all leaders with the lowest defense` $\rightarrow$ 双方主战者
  * `all your crests`（我方全部纹章） / `all crests`（双方全部纹章） / `your Crest: <纹章名>`

### 4.2 一般目标短语组装表

| 位置             | 可选词条                                                                                    | 语义说明                                                                                        |
| :--------------- | :------------------------------------------------------------------------------------------ | :---------------------------------------------------------------------------------------------- |
| **1. 量词**      | `a` / `an` / `1` / `2` / `X`                                                                | 默认代表**玩家手选（`Choose`）**对应数量；若后跟 `random` 则变为**随机抽取（`Random`）**。      |
|                  | `all` / `each`                                                                              | 全体满足条件的目标（`SelectMode.All`）。                                                        |
|                  | `leftmost` / `2 leftmost`                                                                   | 最左侧的第 1 个 / 前 N 个（`SelectMode.First`）。                                               |
| **2. 前置修饰**  | `random`                                                                                    | 随机选取（如 `2 random enemy followers`）。                                                     |
|                  | `other` / `another`                                                                         | 其他的（自动排除 `$self` 或 `$trigger`，如 `another allied follower`、`all other followers`）。 |
|                  | `differently named`                                                                         | 不同名的（按卡号去重，如 `3 differently named Artifact followers`）。                           |
|                  | `unselected`                                                                                | 未被选中的（排除 `$selected`）。                                                                |
|                  | `2-cost` / `X-cost` / `1-base-cost`                                                         | 指定当前费用或基础费用（支持枚举：`1-, 3-, or 5-cost`）。                                       |
|                  | `evolved` / `unevolved` / `super-evolved`                                                   | 已进化 / 未进化 / 已超进化的。                                                                  |
|                  | `damaged` / `Enhanced` / `Fused`                                                            | 已受伤的 / 爆能打出的 / 已融合过的。                                                            |
|                  | `non-<Trait>`                                                                               | 非某兵种的（如 `non-Encroacher`）。                                                             |
| **3. 归属方**    | `allied` / `your`                                                                           | 我方的。                                                                                        |
|                  | `enemy` / `your opponent's`                                                                 | 敌方的。                                                                                        |
|                  | `allied and enemy`                                                                          | **敌我双方各选**（专用于 `Select an allied and enemy follower`）。                              |
|                  | *(不写)*                                                                                    | 战场/主战者/纹章区默认为**双方（`Any`）**；手牌/牌组/墓场默认为**我方（`Self`）**。             |
| **4. 兵种/职业** | `<Trait>` / `<Clan>`                                                                        | 如 `Officer`, `Pixie`, `Artifact`, `Loot`, `Swordcraft`, `Runecraft` 等（支持叠加）。           |
| **5. 核心名词**  | `follower(s)` / `amulet(s)` / `spell(s)` / `crest(s)` / `card(s)`                           | 随从 / 护符 / 法术 / 纹章 / 卡牌。                                                              |
|                  | `ally` / `allies`                                                                           | 我方随从与我方主战者（自动带 `+leader`）。                                                      |
|                  | `enemy` / `enemies`                                                                         | 敌方随从与敌方主战者（如 `Deal 2 damage to all enemies.`）。                                    |
|                  | `<CardName>` / `#<CardId>` / `copies of <CardName>`                                         | 指定卡名或卡号。                                                                                |
|                  | `duplicates`                                                                                | 重复的卡牌（用于宇宙卡组：`Banish all duplicates from your deck.`）。                           |
| **6. 区域短语**  | `on the field` / `from the field`                                                           | 战场上（默认区域，通常可省略）。                                                                |
|                  | `in your hand` / `from your hand`                                                           | 我方手牌中（敌方手牌写 `in your opponent's hand`）。                                            |
|                  | `in your deck` / `from your deck`                                                           | 我方牌组中。                                                                                    |
|                  | `in your hand and deck`                                                                     | 🚨 **手牌与牌组双区联动**（编译器会自动把动作克隆成手牌+牌组两条指令！）。                       |
|                  | `in your cemetery`                                                                          | 我方墓场中。                                                                                    |
| **7. 后置定语**  | `or the enemy leader`                                                                       | 额外包含敌方主战者（如 `an enemy follower or the enemy leader`）。                              |
|                  | `with <Keyword>`                                                                            | 持有某关键词（如 `with Ward`, `with Last Words`, `with On Spellboost`, `with Fuse`）。          |
|                  | `with N defense/attack [or less / or more]`                                                 | 攻防条件（如 `with 3 defense or less`、`with 1 defense` 精确等于 1）。                          |
|                  | `that costs N or less/more` / `with a base cost of N or less/more`                          | 费用/基础费用条件。                                                                             |
|                  | `with the same [base] cost`                                                                 | 与触发源（`$trigger`）费用/基础费用相同。                                                       |
|                  | `with the highest/lowest [base] attack/defense/cost`                                        | 极值排序筛选（如 `a random enemy follower with the highest attack`）。                          |
|                  | `whose cost has been changed`                                                               | 费用已被修改过的。                                                                              |
|                  | `that didn't attack this turn`                                                              | 本回合未攻击过的。                                                                              |
|                  | `named <CardName>` / `not named <CardName>`                                                 | 卡名为 / 不为某卡。                                                                             |
|                  | `other than it` / `other than the attack target` / `other than the first selected follower` | 排除特定槽位目标。                                                                              |
|                  | `[that have] entered the field this match`                                                  | **历史池**：本局对战已进入过战场的。                                                            |
|                  | `destroyed this match` / `destroyed this turn`                                              | **历史池**：本局对战 / 本回合已被破坏的。                                                       |

---

## 五、 条件从句与动态变量（Conditions & Variables）

### 5.1 条件从句结构
* **句首条件**：`If <Condition>, <Actions>.`
* **句中条件**：`<Actions1>, and, if <Condition>, <Actions2>.`
* **否则分支（Else）**：紧接在带 `If` 的句子后面写一句 **`Otherwise, <Actions>.`**，编译器会自动将其挂载到上一条条件的 `Else` 分支！
* **复合条件**：支持用 `and` 或 `or` 连接多个原子条件。

### 5.2 支持的原子条件速查表

| 类别           | 标准 CNL 条件写法（`If` 之后、逗号之前）                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| :------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **职业状态**   | `you're in Overflow`（或 `you are in Overflow`，最大 PP $\ge 7$）<br>`you're in Wrath`（或 `in Wrath`，主战者本局受伤 $\ge 7$ 次）<br>`you've unlocked super-evolution`（已解锁超进化）<br>`you've Fused`（本卡已融合过）<br>`there are no duplicates in your deck`（牌组无重复卡）                                                                                                                                                                                                                                                                                              |
| **单位状态**   | `this follower is evolved` / `this follower is unevolved` / `this follower is super-evolved` / `this follower is damaged`<br>`it's evolved` / `it's super-evolved` / `the opposing follower is damaged`<br>`you selected one` / `you selected <目标>`（如 `you selected an allied amulet`）                                                                                                                                                                                                                                                                                      |
| **属性比较**   | `this card's cost is [at least / at most / not] N [or less / or more]`<br>`this follower's attack/defense is [at least / at most] N [or less / or more]`<br>`its/their cost/attack/defense is [at least / at most] N [or less / or more]`<br>`this follower's attack is lower/higher than its defense`<br>`your leader's defense is [at least / at most] N [or less / or more]`<br>`your leader's defense is higher/lower than the enemy leader's defense`<br>`countdown is at least N` / `X is at least N`<br>`your faith's value is at least N`                                |
| **数量与资源** | `there are at least N <目标>`（如 `there are at least 3 allied followers on the field`）<br>`you have [at least] N <资源名>`（支持：`max play points`, `play points`, `combo`, `shadows`, `earth sigils`, `evolution points`, `crests`, `faith`）<br>`you have [at least] N <目标> [or less / or more]`（如 `you have 0 cards in your hand`, `you have at least 2 Loot cards in your hand`）<br>`you have at least N cards with the same cost in your hand`<br>`both players are in Overflow` / `both players have at least N <资源名 / cards in hand / followers on the field>` |
| **对局历史**   | `at least N <带历史定语的目标>`（如 `at least 4 differently named allied Artifact followers have entered the field this match`, `at least 10 allied followers have been destroyed this match`）<br>`allied followers have evolved at least N times this match`<br>`you've Engaged a Clue amulet this turn`<br>`allied followers didn't attack this turn`<br>`an allied follower attacked a leader last turn`                                                                                                                                                                     |

### 5.3 动态变量 `X / Y / Z` 声明语法
你可以在段落任意位置（通常在段末）写一句独立声明，编译器会在**预扫描阶段**将其绑定为动态表达式：
* **数量统计**：
  * `X is the number of <TargetNP>.`（例：`X is the number of allied followers on the field.`、`X is the number of allied followers destroyed this match.`）
  * `X is the number of <TargetA> minus/plus the number of <TargetB>.`
  * `X is the number of <earth sigils / crests / clues / shadows> you have.`
  * `X is the number of differently named cards Fused to this card.`（或去掉 `differently named` 统计融合总张数）
  * `X is the number of <amulets / cards> <destroyed / banished / discarded> by this ability.`
  * `X is the number of cards you returned to your hand this turn.`
* **属性读取**：
  * `X is this follower's <attack / defense / cost>.`
  * `X is your leader's <defense / attack / max defense>.`
  * `X is the enemy leader's max defense minus its defense.`
  * `X is the selected follower's <attack / defense>.` 或 `X is its <attack / defense / cost>.`
  * `X is the <first / second> selected follower's <attack / defense / cost>.`
  * `X is the cost of the card you drew.`
  * `X/Y is the total base attack/defense of <allied Shikigami followers destroyed this turn>.`（同时绑定 `X` 为攻击总和、`Y` 为生命总和！）
* **随机与特殊变量**：
  * `X is a random number between 2 and 10.`（同一次能力结算内锁定同一个随机数！）
  * `X, Y, and Z are determined randomly and add up to your faith's value.`（将信仰值随机拆成三份）
  * `X starts at 0.`（挂载在实体上的持久化计数器，配合 `Increase X by 1.` 使用）
  * `This faith's value starts at 0.`（信仰初始值声明）

---

## 六、 全动作指令集词典（Imperative Actions）

多个动作之间可用句号 `.`、逗号 `,` 或 `and` / `then` 连接。

### 6.1 选择目标（Select）
* `Select <Target>.`
* `Select <Target>, and <后续动作>.`（后续动作中用 `it` / `them` 指代）
* **多目标连选**：`Select an enemy follower, then select another enemy follower.`（可通过 `the first selected follower` 与 `the second selected follower` 分别访问，或用 `them` 同时访问两者！）
* **敌我成对选择**：`Select an allied and enemy follower, and destroy them.`

### 6.2 伤害与回复（Damage & Restore）
* **普通伤害**：`Deal N damage to <Target>.`
* **主战者连带伤害**：`Deal N damage to <Target> and the enemy leader.` 或 `Deal N damage to <Target> and M damage to your leader.`
* **分配伤害（Split）**：`Deal N damage split between all enemies.`（按进场顺序从老到新依次按生命值分配，最后分给主战者）
* **属性等量伤害**：`Deal damage to <Target> equal to <the first selected follower's attack / its attack>.`
* **回复生命**：`Restore N defense to <Target>.`
* **完全回复**：`Restore all defense to <Target>.` 或 `Fully restore the defense of <Target> [and restore the same amount to your leader].`

### 6.3 抽牌与检索（Draw & Tutor）
* **常规抽牌**：`Draw a card.` / `Draw N cards.` / `Draw X cards.`
* **定向检索**：`Draw a <带条件的 Target>.` / `Draw N <带条件的 Target>.`（例：`Draw 2 Swordcraft followers.`、`Draw a 3-cost spell.`）
* **抽光同名卡**：`Draw all copies of <CardName>.`
* **令对手抽牌**：`Your opponent draws a card.`

### 6.4 召唤、生成与亡者召还（Summon, Add & Reanimate）
* **召唤指定卡**：`Summon a <CardName / #CardId>.` / `Summon N copies of <CardName / #CardId>.`
  * 多卡并列召唤：`Summon a <CardA>, <CardB>, and <CardC>.`
  * 随机二选一召唤：`Summon a <CardA> or <CardB> at random.`
  * 召唤到敌方场上：`Summon an enemy <CardName>.` / `Summon N enemy copies of <CardName>.`
* **召唤复制体**：
  * 白板复制：`Summon a copy of <Target>.` / `Summon N copies of <Target>.`
  * 完整状态复制（继承当前攻防、进化、Buff）：`Summon an exact copy of <Target / each of them>.`
* **从牌组/手牌拉出上场**：`Summon <带 from your deck/hand 的 Target>.`（例：`Summon a random 2-cost follower from your deck.`）
* **加入手牌 / 洗入牌组**：
  * `Add a <CardName / #CardId> to your hand.` / `Add N copies of <CardName / #CardId> to your deck.`
  * `Add an exact copy of <Target> to your hand.`
* **亡者召还**：`Reanimate (4).` / `Reanimate (4) and Reanimate (2).`
* **瞬念召唤自身**：`Invoke this card.`

### 6.5 给予 Buff、关键词、纹章与授予能力（Give）
语法：`Give <Target1> [and <Target2>] <授予项1> [, <授予项2>, and <授予项3>] [持续时间].`
* **授予攻防**：`Give it +2/+2.` / `Give all allied followers +X/+0.` / `Give an enemy follower -0/-3.`
* **授予关键词**：`Give it Rush and Bane.` / `Give it Bane or Ward at random.`
* **授予纹章**：`Give your leader Crest: <CardName>.` 或 `Give yourself and your opponent Crest: <CardName>.`
* **授予引号内能力**：`Give it "<任何合法 CNL 句子>".`
  * 例：`Give all allied followers in your hand "Fanfare: Deal 1 damage to the enemy leader."`
  * 例：`Give it "Last Words: Draw a card."`
  * 例：`Give it "Can't attack." until the end of your opponent's turn.`
* **给信仰挂载能力**：`Give your faith "<任何合法 CNL 句子>".`
* **持续时间短语（可选，放在句尾或 `and,` 之后）**：
  * `this turn` 或 `until the end of the turn`（直到本回合结束）
  * `until the end of your opponent's turn`（直到敌方回合结束）
  * `this match`（本局对战永久）

### 6.6 攻防与费用修改（Set, Double, Swap, Cost, Halve）
* **设定攻防**：`Set the attack of <Target> to N.` / `Set its defense to N.` / `Set their attack and defense to X/Y.`
* **主战者生命上限**：`Set your/the enemy leader's max defense to N.` / `Reduce/Increase the enemy leader's max defense by N.` / `Halve the enemy leader's max defense.`
* **翻倍攻防**：`Double the attack and defense of <Target>.`
* **交换攻防**：`Swap the attack and defense of <Target>.` / `Swap this follower's attack and defense.`
* **加减费用**：`Reduce/Increase the cost of <Target> by N [until the end of the turn].` / `Reduce its/their cost(s) by N.`
* **设定费用**：`Set the cost of <Target> to N [until the end of the turn].` / `Set their costs to 0.` / `It costs 0 [until the end of the turn].`（`It costs` 固定修饰刚生成/抽到的 `$created`！）
* **费用减半**：`Halve the cost of <Target>.`（向上取整）

### 6.7 解场、移区与牌组替换（Destroy, Banish, Discard, Return, Replace）
* **破坏**：`Destroy <Target> [and <Target2>].`
* **消失**：`Banish <Target>.` / `Banish all duplicates from your deck.` / `Banish all 1-, 3-, 5-, 7-, and 9-cost cards from your deck.`
* **舍弃手牌**：`Discard <Target>.`（默认从手牌选，如 `Discard a card.`, `Discard all spells.`）
* **回手 / 洗回牌组**：`Return <Target> to your hand.` / `Return <Target> to your deck.`
* **通用移区**：`Move <Target> to the board / hand / deck / cemetery / banished.`
* **替换整副牌组**：`Replace your deck with <DeckName>.`（如 `the Apocalypse Deck`）
* **死神卡变胜利卡**：`Transform the Reaper Card at the bottom of your deck into a Victory Card.`

### 6.8 进化、变身、沉默、公开、复刻、吟唱与增幅
* **效果进化**：`Evolve <Target> [and <Target2>].` / `Super-evolve <Target>.`
* **变身**：`Transform <Target> into <CardName / #CardId>.` 或 `Transform <Target> into an exact copy of <Target2>.`
* **沉默 / 剥夺关键词**：`Remove all abilities from <Target>.` / `Remove Ward from <Target>.` / `Remove Last Words from <Target>.`
* **公开手牌**：`Reveal <Target>.`
* **复刻本卡能力**：`Replicate the effects of this card's <Fanfare / Last Words / Evolve / Strike>.`
* **推进 / 延迟吟唱**：`Advance/Delay the count of <Target> by N.` 或 `Advance this amulet's/crest's count by N.`
* **魔力增幅**：`Spellboost your hand [N/X times].` 或 `Spellboost <Target> [N/X times].`

### 6.9 资源增减与“原子付费动作（PayThenDo）”
* **获得/恢复资源**：
  * `Recover N play point(s) / evolution point(s) / super-evolution point(s).`
  * `Fully recover your play points.`
  * `Gain N max play point(s) / play point(s) / earth sigil(s) / shadow(s) / faith.`
  * `Gain Crest: <CardName / #CardId>.`
  * `Increase this/your faith's value by N.` / `Increase your Combo by N.` / `Increase the Skybound Art gauges of <Target> by N.`
* **原子付费动作（PayThenDo —— 资源不足时整句跳过，绝不白嫖）**：
  * `Spend N play points to <Actions>.`
  * `Consume N clue(s) to <Actions>.`
  * `Reduce your faith's value by N to <Actions>.`

---

## 七、 高级控制流与三大编织器（Weavers & Control Flow）

### 7.1 模式抉择（Mode）与缩进嵌套树
使用以下引导句之一，后接 `1. <动作> 2. <动作> ...`：
1. **玩家手选模式（`Choose`）**：`Select a Mode to activate.` 或 `Select 2 Modes to activate.`
2. **随机发动模式（`Random`）**：`Activate N random abilities from the following.`（或 `Give this follower N random abilities from the following.`）
3. **顺序发动全部/前 N 个模式（`Sequence`）**：`Activate an ability in sequence from the following.`
4. **随机发动尚未激活过的模式（`RandomUnused`）**：`Activate a random ability that hasn't been activated yet from the following.`
* **支持缩进嵌套模式**：如果某个选项内部还需要二段模式抉择，只需在换行后用**更深一层的行首空格缩进**编写内层 `1. ... 2. ...`，编译器会自动按缩进深度构建嵌套 `BranchModeNode`！

### 7.2 元模式缝合器（`MetaModeWeaver`）
在包含 `Select a Mode` 的卡牌上，如果你写一句带条件的：
```text
Enhance (7): Activate all of them instead.
```
或
```text
Super Skybound Art: Activate all of them instead.
```
编译器会自动将该条件与模式块缝合：条件满足时不再弹窗选模式，而是自动按 `1 -> 2 -> 3` 顺序执行全部选项！

### 7.3 替代透镜缝合器（`InsteadWeaver`）
当后一句话以 **`instead.`** 结尾时，编译器会自动找到同一触发时机（或 `Evolve` $\rightarrow$ `Super-Evolve` 跨时机）的前一句话，合成 `If-Then-Else` 互斥分支，并启动**透镜继承（`ApplyLens`）**：
* **省略卡名继承**：前句写 `Summon a Knight.`，后句写 `Rally (10) - Summon 2 instead.` $\rightarrow$ 自动继承 `Knight`！
* **省略目标继承**：前句写 `Select an enemy follower on the field and deal 3 damage to it.`，后句写 `Combo (3) - Deal 5 damage instead.` $\rightarrow$ 自动把 `Select` 提升为公共前置，并对同一个目标打 5 伤！
* **省略伤害量继承**：前句写 `Deal 4 damage to an enemy follower.`，后句写 `Enhance (6): Deal damage to 3 random enemy followers instead.` $\rightarrow$ 自动继承 4 点伤害！

### 7.4 爆能强化缝合器（`EnhanceWeaver`）
* **默认累加型**：`Fanfare: A. Enhance (6): B.` $\rightarrow$ 6 费打出时，**先执行 A，再执行 B**。
* **替换型（加 `instead`）**：`Fanfare: A. Enhance (6): B instead.` $\rightarrow$ 6 费打出时，**只执行 B，不执行 A**。

### 7.5 循环（`Do this N times`）与融合分档表（Switch Table）
* **循环块**：`Do this N/X times: "<Actions>".`（引号内甚至可以包含 `X is ...` 变量声明或 `Select a Mode` 编号块！）。
* **融合分档表**：
  * **按融合张数召唤**：在能力头后直接写 `1: <CardA> 2: <CardB> 3 or more: <CardC>`。
  * **按融合材料总费用变身**：先写一句 `When you Fuse to this card, transform it based on the total cost of the cards fused.`，紧接着写 `1: <CardA> 2: <CardB> 3 or more: <CardC>`。

---

## 八、 实战造卡案例集（附三端对照）

### 案例 1：爆能累加 + 进化召唤 + 超进化透镜替代
* **设计需求**：2 费随从，自带突进。入场曲抽 1 张牌；爆能强化 5 额外破坏 1 个敌方随从。进化时召唤 1 个《骑士》（`#90021110`），超进化时改为召唤 2 个。
* **CNL 源码**：
```text
Rush.
Fanfare: Draw a card.
Enhance (5): Select an enemy follower on the field and destroy it.
Evolve: Summon a #90021110.
Super-Evolve: Summon 2 instead.
```
* **自动生成的简中卡面**：
  > 【突进】
  > 【入场曲】抽取1张卡牌。
  > 【爆能强化】5；额外选择敌方战场的1个随从，破坏该目标。
  > 【进化时】召唤1个《骑士》到战场上。
  > 【超进化时】召唤2个《骑士》到战场上。

---

### 案例 2：双目标序数槽位（`$choose1` / `$choose2`）
* **设计需求**：法术卡。选择 1 个我方随从，再选择 1 个敌方随从；对我方随从赋予 `+0/+X`（X 为所选敌方随从的攻击力），然后对所选敌方随从造成等同于所选我方随从攻击力的伤害。
* **CNL 源码**：
```text
Select an allied follower on the field, then select an enemy follower on the field.
Give the first selected follower +0/+X.
Deal damage to the second selected follower equal to the first selected follower's attack.
X is the second selected follower's attack.
```

---

### 案例 3：模式抉择 + 解放奥义全开（`MetaModeWeaver`）
* **设计需求**：入场曲从 3 个模式中选 1 个发动；若满足【解放奥义 15】，改为按顺序发动全部模式。
* **CNL 源码**：
```text
Fanfare: Select a Mode to activate.
1. Draw 2 cards and recover 2 play points.
2. Deal 4 damage to all enemy followers.
3. Restore 5 defense to your leader and gain Crest: #10114110.
Super Skybound Art: Activate all of them instead.
```

---

### 案例 4：护符吟唱 + 启动（Engage）+ 证据消耗（`PayThenDo`）
* **设计需求**：带【吟唱 3】的护符。启动（消耗 1 费）：获得 1 层证据（Clue），并推进本护符 1 回合吟唱。谢幕曲：消耗 3 层证据，对所有敌方随从和敌方主战者造成 5 点伤害。
* **CNL 源码**：
```text
Countdown (3)
Engage (1): Gain 1 clue and advance this amulet's count by 1.
Last Words: Consume 3 clues to deal 5 damage to all enemies.
```

---

### 案例 5：牌组瞬念召唤（Invoke）+ 亡者召还 + 历史池条件
* **设计需求**：在牌组中生效：我方回合结束时，若本局对战中已被破坏的我方随从数至少为 10，将本卡瞬念召唤上场。谢幕曲：亡者召还 4，并给予它【守护】与【屏障】。
* **CNL 源码**：
```text
Activates in deck. At the end of your turn, if at least 10 allied followers have been destroyed this match, invoke this card.
Last Words: Reanimate (4) and give it Ward and Barrier.
```

---

### 案例 6：手牌融合（Fuse）+ 按材料总费用动态变身表
* **设计需求**：可融合【创造物（Artifact）】卡牌。每当向本卡融合时，根据已融合材料的总费用使本卡变身（1费变 `#90081110`，2费变 `#90081120`，3费及以上变 `#90081130`）。
* **CNL 源码**：
```text
Fuse: Artifact cards.
When you Fuse to this card, transform it based on the total cost of the cards fused.
1: #90081110
2: #90081120
3 or more: #90081130
```

---

### 案例 7：动态变量 `X` + 循环块（`Do this X times`）+ 限时引号能力授予
* **设计需求**：入场曲：将手牌与牌组中所有随从的费用 -1；然后重复 X 次（X 为你拥有的纹章数）：“随机对 1 个敌方随从造成 2 点伤害，并直到敌方回合结束给予它‘无法攻击’”。
* **CNL 源码**：
```text
Fanfare: Reduce the cost of all followers in your hand and deck by 1.
Do this X times: "Deal 2 damage to a random enemy follower on the field and, until the end of your opponent's turn, give it "Can't attack.""
X is the number of crests you have.
```
*(注：当引号内需要再嵌套引号时，也可以直接用 `CompileFromCanonicalAst` 写 PyAST，或在 CNL 中利用单层引号授予关键词)*。

---

### 案例 8：关联纹章（Crest）与信仰（Faith）子卡配置（`CnlCardSpec`）
在调用 `DiyWorkspace.CompileFromEnglishCnl` 时，主卡与子卡（激奏 `Accelerate` / 结晶 `Crystallize` / 纹章 `Crest` / 信仰 `Faith`）通过 `AltModes` 数组传入，主卡与子卡共用完全相同的 CNL 语法：

```csharp
var spec = new DiyWorkspace.CnlCardSpec
{
    CardId = 950001,
    Name = "Arbiter of Faith",
    NameChs = "信仰裁决者",
    Kind = CardKind.Follower,
    Cost = 4, Attack = 4, Life = 4,
    Clan = "主教",
    EngText = @"
        Ward.
        Fanfare: Gain Crest: Arbiter of Faith.
        Evolve: Reduce your faith's value by 5 to banish an enemy follower on the field and give your faith ""At the end of your turn, deal 2 damage to the enemy leader.""
    ",
    AltModes = new[]
    {
        ("Crest", 0, @"
            Countdown (3)
            At the start of your turn, draw a card and increase your faith's value by 2.
        "),
        ("Faith", 0, @"
            This faith's value starts at 0.
            Whenever an allied amulet enters the field, increase this faith's value by 1.
        ")
    }
};
```