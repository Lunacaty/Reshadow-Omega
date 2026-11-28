# wld（梦境奇想）· 缺口与错误

主卡 104 · 衍生 22 · 合计 **126** · 编译 **0 失败**

---

## 一、曾判为缺口、现已实现

### W1 · 改变随从职业（已实现 `affiliation`）

**卡**：`105024010`《镜之世界》中立 1 费法术

**卡面**：

> 指定 1 张自己手牌中的中立随从卡，并使 1 张与之同名的随从卡加入自己的手牌中。
> **使自己战场上的随从全部转变为中立随从**。

**引擎写法**：`affiliation clan=中立 on self:board<Follower> All` 修改现有随从的运行时职业，`has clan 中立` 等后续判定即时读取新职业。实体、兵种、攻防、受伤状态和进场时点保持。

**已迁移**：卡包内已接入职业转换，与复制入手并列。 [官方卡面](https://shadowverse-portal.com/card/105024010?lang=en)

### W2 · 封锁 PP 最大值增长（已实现 `suppress_turn_start_pp_growth`）

**卡**：`105641010`《邪恶妖精·卡拉波斯》吸血鬼 6 费 6/6

**卡面**：

> 入场曲 这场对战中，给予自己的主战者「**回合开始时自己的 PP 最大值不会 +1**」与「自己的回合结束时，给予敌方的主战者 1 点伤害并抽取 1 张卡片」效果。（主战者可以重复迭加此效果）

**引擎写法**：`grant_keyword suppress_turn_start_pp_growth to self:leader [dur=ThisMatch]` 停止该主战者在回合开始时的自动涨费。仍按当前上限回复 PP，主动改变上限的效果仍可结算。`grant_ability to self:leader [dur=ThisMatch]:` 授予的回合末能力已接入触发扫描，每次授予独立结算，随从离场后仍有效。

**已迁移**：两条效果均已接入。 [官方卡面](https://shadowverse-portal.com/card/105641010?lang=en)

### W3 · 手牌「增加为 N 张」的精确时机（已实现 `event_amount`）

**卡**：`105341020`《被唤醒的禁忌》巫师 3 费 6/6

**卡面**：「自己的回合中，**当手牌张数增加为 9 时**，使这个随从进化并给予敌方的随从全体 3 点伤害。」

**引擎写法**：`on_add_to_hand turn=Self on(self:hand All) if event_amount = 9 and not is Evolved:` 读取每次成功入手后的张数。覆盖抽牌、生成、检索和回手，同一动作连续加牌时也会保留每次的张数。爆牌不发入手事件。未进化时的攻击限制用条件光环 `aura if not is Evolved` 授予。

**已迁移**：原 `on_draw` + `>=9` 的近似写法已替换。 [官方卡面](https://shadowverse-portal.com/card/105341020?lang=en)

---

## 二、牌表语义复核

### 2.1 语义错误（12 张）

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《森之乐队》 | 同名去重 | `distinct(...)` 按卡名计数，同名异编号的随从只计一次。满足至少四个不同卡名时，强化当时己方全部随从。 [官方卡面](https://shadowverse-portal.com/card/105112010?lang=en) |
| 《荆棘之森》 | 现有入场与后续入场监听会永久留下交战能力 | `aura:` 内支持 `grant_ability` 授予触发能力，覆盖所有当前满足条件的随从。每个光环来源独立，离场后移除该来源的授予。 [官方卡面](https://shadowverse-portal.com/card/105123010?lang=en) |
| 《赤枝圣骑士·诺榭》 | 上限应持续到己方下个回合开始 | 使用 `damage_modifier TakenCap`，授予期限使用 `UntilStartOfOwnTurn`。主战者可承载这类光环。 [官方卡面](https://shadowverse-portal.com/card/105731020?lang=en) |
| 《赛莲之泪》 | 破坏目标应随机抽选，强化量为其攻击力 | 使用 `Random(1) where ...`。第一次选择的 `$choose1` 可在破坏后读取攻击力，再用于第二个目标的攻防增益。 [官方卡面](https://shadowverse-portal.com/card/105522010?lang=en) |
| 《妖精龙》 | 历史破坏与当前墓地是不同目标池 | `history=DestroyedThisMatch` 已支持，`prop:BaseCardId` 可在离场快照上读取。 |
| 《驭龙之枪》 | 费用变化应由手牌中的法术监听己方打出符合条件的随从 | 费用变化的 `on_play` 使用 `zone=Hand`；本卡使用效果仍用自身的 `on_play`。 |
| 《圣兽白虎》 | 敌方选中限制应允许无指向的伤害与效果 | `aura` 只过滤敌方手动指定，随机选取和全体效果仍可命中。`untouchable` 是兼容别名。 [官方卡面](https://shadowverse-portal.com/card/105711030?lang=en) |
| 《远古英雄》 | 防效果直接破坏，仍可受到伤害、减攻防或消失 | 使用 `cannot_destroy`，状态结算仍可处理生命归零。 [官方卡面](https://shadowverse-portal.com/card/105241020?lang=en) |
| 《狼少年》 | 攻击力恰好为 1 的随从不可攻击它 | 使用 `cannot_be_attacked_by_attack(1)`，卡片直接持有或被光环授予时均读取参数。旧内码 `not_be_attacked_by_low_attack` 兼容到默认值 1。 [官方卡面](https://shadowverse-portal.com/card/105621020?lang=en) |
| 《白雪公主》 | 召唤对象应为同名原卡，再进化并失去能力 | 用原卡编号召唤，依次执行 `evolve $created` 与 `silence $created`；进化身材由卡片的进化字段提供。 |
| 《卡拉波斯》 | 回合开始自动涨费冻结及可叠加的领袖触发 | 见 W2。 |
| 《镜之世界》 | 场上随从职业转换 | 见 W1。 |

### 2.2 关键词别名映射（一处重要教训）

`grant_keyword` 与 `keywords: [...]` 会对未知内置关键词发出警告，并保留自定义标记供脚本判定。校验会先归一化兼容别名。

本包踩过一次**反向错误**：我判定 `untouchable` / `not_be_attacked_by_low_attack` 不合法，把它们改成了 `immune_effects` / `immune_effects_except_stats` —— **这是错的**。

真实情况是 `Keyword()` 有一层别名映射（`GameSchema.cs:63-73`）：

| 卡面用词（别名） | 引擎内部名 | 含义 |
| --- | --- | --- |
| `untouchable` | `aura` | 敌方能力无法指定 |
| `not_be_attacked_by_low_attack(N)` | `cannot_be_attacked_by_attack(N)` | 攻击力恰好为 N 的随从无法攻击它 |
| `not_be_attacked` | `intimidate` | 无法被随从攻击 |
| `no_fanfare` | `suppress_fanfare` | 入场曲无法发动 |
| `attack_by_life` | `combat_damage_by_life` | 按生命值结算伤害 |
| `ignore_guard` | `ignores ward` | 无视守护 |
| `can_evolve_without_ep` | `free_evolve` | 免点数进化 |

**教训**：查合法关键词时只翻 `keywords: {...}` 注册表会漏掉别名，必须同时看 `Keyword()` 的 switch 分支。我一度按注册表判断，把合法的写法改成了不等价的另一种。

已按别名表改回：

| 卡 | 错误改法 | 正确写法 |
| --- | --- | --- |
| 《圣兽白虎》 | `immune_effects` | `untouchable` |
| 《远古英雄》 | `immune_effects_except_stats` | `cannot_destroy`（卡片能力无法破坏） |
| 《狼少年》 | `not_be_attacked` | `cannot_be_attacked_by_attack(1)`，兼容 `not_be_attacked_by_low_attack(1)` |

| 用途 | 关键词 |
| --- | --- |
| 敌方能力无法指定 | `aura` |
| 不受能力影响但放行攻防 | `immune_effects_except_stats` |
| 不受伤害 | `immune_damage` / `immune_combat_damage` / `immune_ability_damage` |
| 无法被随从攻击 | `intimidate`，兼容 `not_be_attacked` |
| 不能被指定攻击力的随从攻击 | `cannot_be_attacked_by_attack(N)` |
| 封印入场曲 | `suppress_fanfare` |

---

## 三、混合点选与复仇

### 3.1 在敌方战场上点选随从或护符

《恶魔巡查官·亚梅拉达》可用 `opponent:board Choose(1) where (is Follower or is Amulet)` 在单一候选池点选。出牌前预选和结算中的点选共享候选过滤。候选中若有可指定的敌方实体带 `taunt_only_me`，只可以从这些实体中选。没有合法候选时，本次选择写入空槽位，后续动作继续结算。

**已迁移**：原先把「随从或护符」拆成 `modes Choose(pick=1)` 两次选择（先选类型再选目标），现改为单一候选池一次点选。此修正同时回溯到前五个卡包，共 **13 张**。 [官方卡面](https://shadowverse-portal.com/card/105631010?lang=en) [强制指定的官方卡面](https://shadowverse-portal.com/card/104631030?lang=en)

### 3.2 按当前状态判定复仇

`is Vengeance(self:leader)` 在主战者当前生命值不高于 10，或持有有效的 `enable_vengeance` 时成立。使用复仇条件的独立效果可以在没有合法破坏目标时照常结算。需要在场期间强制复仇时，由在场来源的光环授予主战者该关键词。若机制要求先成功结算入场曲，入场曲应授予来源自身这个光环，使其离场后复仇立即重新按其他有效来源和生命值判定。

**已迁移**：本包全部复仇卡由 `prop:Life(self:leader) <= 10` 改为 `is Vengeance(self:leader)`。后者额外覆盖「持有有效 `enable_vengeance`」的永久复仇状态，前者会漏判。此修正同时回溯到前五个卡包，共 **37 张**。 [强制复仇的官方卡面](https://shadowverse-portal.com/card/104633010?lang=en)

---

## 逐张重核（全 104 张）

**数据源**：卡号段 `105x`，对应 `series=7`（104 张完全吻合）。

改写 12 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《雪原战士》 | 只判「不是打主战者」 | 卡面是「**攻击并破坏敌方随从后**仍未破坏」→ `on_destroy` |
| 《妖精大魔导士·莉拉》 | `remove_keyword clash`（clash 不是关键词） | 改 `lose_this_ability` |
| 《公主之吻》 | `transform` 成另一张卡（会换掉卡） | 卡面只是改阵营 + 加兵种 → `affiliation` + `grant_trait ... to` |
| 《被唤醒的禁忌》 | `event_amount = 9` **单等号**（语法错） | 改判手牌张数 |
| 《驭龙之枪》 | 监听 `self:board`（战场） | 卡面是「**使用**原始消费 5 以上的随从卡」→ `self:hand` |
| 《无谋之战》 | 同上 | 同上 |
| 《贾巴沃克》 | 缺「**费用高于被破坏随从**」限制 | 补 `prop:Cost > ctr:M` |
| 《幽灵宅邸》 | `not has clan 死灵术士`（条件几乎恒假） | 卡面是「**怨灵除外**」→ 按卡号排除 |
| 《再生的毒苹果》 | `transform` 成另一张卡 | 卡面只是改阵营 + 给谢幕曲 |
| 《潘达斯奈基》 | 固定 `summon` token | 卡面是「从牌堆随机召唤消费 6 以上」 |
| 《黄金乡圣狮》 | `destroy $selected`（`move` 后槽位失效） | 改 `destroy $created` |

### 顺带修的全局问题：64 张卡的 `name` 是数字

`pack.json` 里 `name` 字段写成卡号（如 `"900731050"`），而 `text` 里的卡名是正确的。这会让卡名显示成数字。已按 `text` 批量校正，**全池 0 残留**。

### 缺口

见 [缺口总表](./缺口总表.md)。
