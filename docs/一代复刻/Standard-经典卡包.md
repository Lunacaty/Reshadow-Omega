# Standard / Classic（经典卡包）· 缺口与错误

主卡 313 · 衍生 31 · 合计 **344** · 编译 **0 失败**

---

## 一、引擎缺口

本包无未决缺口（见 [缺口总表](./缺口总表.md)）。 过程中遇到 2 项，均已解决：

### N1 · 生成物归属无法跟随目标（已用分支绕过）

**卡**：`101031010`《乌尔德》中立 4 费 3/3

**卡面**：

> 入场曲 破坏 1 个自己的其他随从**或** 1 个敌方的随从，并使与之同名的随从进入战场。
> （**若指定敌方的随从，则该随从就会进入敌方的战场**）

**原问题**：`spawn_copy ... to Board [owner=X]` 的归属只能静态指定 `Self` / `Opponent` / `Any`，无法表达「跟随被选中对象的归属」。

**解决方式**：拆成两个分支，各自用静态 owner —— 与原卡面的「或」在语义上等价：

```
modes Choose(pick=1):
    option 1:
        select self:board<Follower> other Choose(1)
        spawn_copy 1 of $selected to Board
        destroy $selected
    option 2:
        select opponent:board<Follower> Choose(1)
        spawn_copy 1 of $selected to Board [owner=Opponent]
        destroy $selected
```

这里用 `modes Choose` 是**正确**的：两个选项是不同的目标域（己方 / 敌方），不是同一候选池的卡种筛选。

### N2 · 集合内逐项读取属性（已解决）

**卡**：`102341010`《太阳巫女·帕梅拉》

**问题**：`set_stats <Target> to (prop:Attack * 2)` 中的 `prop:Attack` 锚定 `TargetSpec.Self`（`VmEval.cs:66-68`），读的是施术者自己的属性。

**解决**：GPT 补了 `multiply_stats <Target> by N/M`，已改用。

---

## 二、已修正的复刻错误

### 2.1 `dur=` 静默降级（3 张）—— 最高危的一类

**性质**：不是引擎缺口，是**解析器静默兜底**导致的隐患。

`TryDur()`（`AstCanonicalParser.cs:2440-2459`）只认四个值：

```
ThisTurn / ThisMatch / UntilEndOfOpponentTurn / 其余一律 → Permanent
```

**写错不会报错，会静默变成永久生效。**

| 卡号 | 卡名 | 我写错的 | 已改为 |
| --- | --- | --- | --- |
| 101111060 | 沼泽妖灵 | `dur=NextTurn` | `dur=UntilEndOfOpponentTurn` |
| 101113010 | 沉睡之森 | `dur=NextTurn` | `dur=UntilEndOfOpponentTurn` |
| 101121110 | 森林之怒 | `dur=NextTurn` | `dur=UntilEndOfOpponentTurn` |

**建议**（不擅自改引擎）：`TryDur()` 遇到不认识的 `dur=` 值应**报错**而非回退 `Permanent`。

### 2.2 语法误用（编译期被拦下，9 张）

| 错误写法 | 正确写法 | 涉及卡 |
| --- | --- | --- |
| `self:board<Follower> other All Choose(1)` | `other Choose(1)` | 地城妖精、妖精的恶作剧、精灵预言者、乌尔德 |
| `aura:` 内含 `if` / `transform` | 移出 `aura`，或改 `aura zone=Hand:` | 利维坦、花仙剑士、复仇的恶魔、破坏神的气息、启示录、骨骸王 |
| `maxof:Attack(...)` | `maxof prop:Attack (...)` | 龙之咆哮、王牌龙骑士 |
| `discover 1 to Board from ... offer=1` | `discover 1 from ... offer=1 to Board` | 任性的公主 |
| `summon_card N from ...` | `discover ... to Board` | 任性的公主 |
| `is Ambushed` | `has ambush` | 盗贼的奥义 |
| `sort=Cost` 跟在 `other` 后 | `sort=` 必须在模式词前 | 神龙、黄金龙的巢穴、龙人织术师 |

### 2.3 语义错误（能编译但行为错，7 张）

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《天翼吞噬者》 | 先弃牌再数手牌，恒为 `+0/+0` | 先 `counter X = count(hand)` 再弃牌 |
| 《崭新的命运》 | `draw count(self:cemetery All)` 取墓场总数，不是本次舍弃张数 | 先记录舍弃张数再抽 |
| 《远古精灵》 | `count(self:created All)` 是新建槽位，不是被收回的张数 | 先记录再收回 |
| 《塔姆林》《破魔虫》 | `ctr:combo` 含当前卡，卡面写「不包含此卡」→ 多算 1 | 改为 `(ctr:combo - 1)` |
| 《乌尔德》 | `spawn_exact_copy` 复制当前状态（一代应为白板） | 改为 `spawn_copy`（白板生成） |
| 《各式复仇卡》（20 张） | 用 `prop:Life(self:leader) <= 10` 判复仇，漏掉「永久复仇状态」 | 改为 `is Vengeance(self:leader)` |

---

---

## 逐张重核（全 313 张）

**先纠一个数据源错误**：本包第一次是拿 `series=3` 抓的（返回 `102x` 段），实际 `series=2` 才是 `101x` 段，313 张才对得上。之前所有关于本包的卡面判断都基于错误的源。

逐张对读后改写 22 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《妖精的恶作剧》 | 只实现了「敌方随从回手」 | 补「自己随从/护符回手」 |
| 《精灵预言者》 | 写成 `reveal` 自己手牌 | 改「收回自己的其他随从或护符」 |
| 《虹色光辉》 | 缺「消费 ≤2」限制，漏 `draw 1` | 补全 |
| 《转化的魔法》 | 缺「土之秘术 → 使目标消失」分支 | 补 |
| 《魔力积蓄》 | 限定 `Spell` | 改「有魔力增幅效果的卡片」（含随从） |
| 《企鹅魔法师》《金属腕甲治疗师》《旋风奇术师》《创造的魔女·玛吉纱》《缚炎女巫》《龙魂契约者》《魔导力场》 | `on(self:hand)` 未限定法术 | 改 `on(self:hand<Spell> All)` |
| 《邪翼双头龙》 | 写成 `fanfare`；卡面无入场曲字样 | 改 `turn_start` 持续（B1 同型） |
| 《闪光魔弹翼龙》 | 用 `Random(1)` | 卡面是「给予 1 个」→ `Choose(1)` |
| 《龙之咆哮》 | `Choose` 写在 `deal` 之后，目标未绑定 | 移到前面 |
| 《恶灵的飨宴》 | 用 `on_burial_rite`（葬送） | 卡面是「发动死灵术时」→ `on_necromancy` |
| 《凤凰的庭园》 | `on_add_to_hand` 写法错误 | 修正 |
| 《咏唱：银翼祷告》 | 召唤 `#900611010`（丛林蝙蝠） | 卡面是「神圣猎鹰」→ 补 token `900711210` |
| 《咏唱：神域守护者》 | 混入自己护符数并额外 -1 | 只算「敌方的随从与敌方的护符」 |

### 本包发现的系统性问题

**6 张卡用了不存在的触发头**，包能被编译通过但能力永不生效：

| 卡 | 非法触发头 | 合法替代 |
| --- | --- | --- |
| 《巨铠牛头人》(ATS) | `on_defend` | `on_damaged` |
| 《狮中豪杰》(wld) | `on_defend` | `on_damaged` |
| 《邪恶之眼》(BOS) | `on_resonance` | `on_counter_change` + 共鸣判定 |
| 《不稳定的实验体》(cgs) | `on_add_to_deck` | `on_enter` |
| 《抹灭之物》(DN) | `on_add_to_deck` | `on_enter`（近似） |
| 《巡礼之道》(WUR) | `on_countdown_change` | `turn_end`（近似） |

**合法触发头全表**（`AstCanonicalParser.cs`）：

```
on_play, last_words, on_evolve, on_super_evolve, on_enter, on_leave,
on_summon, on_draw, on_add_to_hand, on_return_to_hand, on_discard,
on_damaged, on_healed, on_banish, on_fuse, on_select_mode, on_earth_rite,
on_burial_rite, on_necromancy, on_maneuver, on_dismount, on_board_merge,
on_deck_out, on_countdown_expire, on_counter_change
```

### 缺口

见 [缺口总表](./缺口总表.md)。
