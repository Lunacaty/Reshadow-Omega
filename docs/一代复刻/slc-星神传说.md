# slc（星神传说）· 缺口与错误

主卡 104 · 衍生 9 · 合计 **113** · 编译 **0 失败**

---

## 一、引擎支持与脚本迁移

### S1 · 属性被增益时的监听

**卡**：`106111010`《和善的精灵·斐特》精灵 2 费 2/2

**卡面**：「这个随从的攻击力或生命值**因能力而获得 + 效果时**，抽取 1 张卡片。」

**引擎写法**：使用 `on_buff:`。一次能力增益同时增加攻防时只产生一次事件，分开的增益各自触发。事件记录实际攻防增量和变更后的快照。单纯治疗、进化、设定或交换攻防，以及读取常驻光环都不会触发。需要监听所有直接攻防修改时可用 `on_stats_modified:`。

**脚本迁移**：把入场抽牌占位改为监听增益。 [官方卡面索引](https://shadowverse-portal.com/cards?card_offset=84&clan%5B%5D=1&format=1&lang=ja&m=index)

### S2 · 「入场曲再发动 1 次」

**卡**：`106041010`《洛基》中立 5 费 5/5 · Legendary

**资料中的卡面**：「入场曲 给予自己的主战者『**下个自己随从的入场曲能力发动时，使该能力再发动 1 次**（限非指定对象的能力）』效果。主战者无法重复迭加此效果。」 [官方卡面](https://shadowverse-portal.com/card/106041010?lang=ja)

**本项目的重发规则**：以 `double_fanfare_once` 为主战者登记一次待用效果。合格的普通入场曲各重新结算一次，第一次结算完毕后，根据当前局面重新生成候选。手动指定与模式抉择每次独立选择。第二次仍有一个合法目标时，会等待玩家确认。若没有合法目标，该指令跳过，继续结算后续动作。抉择出牌形态时，先确定打出的形态，再在其入场曲中分别处理两次效果选择。

重复授予只保留一次。爆能分段按初次出牌结算。只有爆能入场曲的随从也会消耗待用效果。单纯召唤、打出护符和被封锁的入场曲不会消耗。

**脚本迁移**：在入场曲授予己方主战者该关键词。

### S3 · 谢幕曲再发动 1 次

**卡**：`106541010`《暮光女皇》死灵术士 4 费 4/3 · Legendary

**卡面**：「谢幕曲 给予自己的主战者『**下个自己随从的谢幕曲能力发动时，使该能力再发动 1 次**』效果。主战者无法重复迭加此效果。」

**引擎写法**：`double_last_words_once` 已注册并生效。己方受破坏的随从下一条满足条件及代价的自身谢幕曲获得一次额外结算。护符、对手随从、消失和其他实体的旁观监听保持原有结算。重发不会再次记一次破坏，重复授予只保留一次。现有授予写法可直接生效。 [官方卡面](https://shadowverse-portal.com/card/106541010?lang=ja)

---

## 二、两个容易搞错的概念

### 2.1 「复制」在一代 = 生成一张全新同名卡

一代的「复制」**不等同**于二代的复制。一代通常表述为「增加 1 张同名的卡片」，新卡是**状态全新的新卡**：

- 不继承原卡的费用改动（被减费过也不继承）；
- 不继承身材增减；
- 不继承任何附加效果或关键词。

引擎里用 `spawn_copy`（白板生成）。要真正复制当前状态才用 `spawn_exact_copy` —— 一代极少用到后者。

本包《神秘的戒指》卡面写「将 1 张与消失的卡片**同名**的卡片加入到牌堆中」，正是白板生成，用 `spawn_copy` 正确。

### 2.2 消失后槽位仍保留引用与快照

`select` 写入槽位的不是「活体引用」，而是 `EntityRef`（含 `EntrySerial` + 快照）。实体离场后，槽位仍能读到它的**卡号、原费用、基础身材**等信息。

所以「先 `banish` 再 `spawn_copy 1 of $selected`」是安全的 —— 引擎里 `VmEval` 读取时会退回快照（`Reanimate` 挑最高费时池子里全是快照，走的同一条路径）。

官方包也有同样写法（《星晶兽吸收之力》：`banish $selected` 后 `spawn_copy 1 of $selected to Hand`）。

因此《神秘的戒指》按卡面字面顺序写即可，无需调换：

```
select self:hand Choose(1)
banish $selected
spawn_copy 1 of $selected to Deck
draw 1
```

---

## 三、牌表语义与迁移

### 3.1 语义错误（8 张）

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《对空射击》 | 「随从**或**护符返回手牌」拆成 `modes Choose` 两次选 | 合并候选池 `where (is Follower or is Amulet)`。旧写法 `has kind` 现在也会按卡种判定。 |
| 《精灵歌手·柏尔嘉》 | `grant_ability to $self` —— 效果应给主战者 | 改为 `grant_ability to self:leader` |
| 《观星望远镜》 | `gain_pp 1` 不是合法动作 | 恢复能量使用 `recover_pp` 或 `counter pp by`。 |
| 《元祖驭龙使》 | 回合开始才维护攻击限制会漏掉回合中觉醒变化 | 使用 `aura if overflow:` 常驻授予 `intimidate`。觉醒按卡池阈值求值。符合职业与原始费用的其他随从进场时，两段伤害均在觉醒条件下结算，监听不加回合归属限制。 [官方卡面](https://shadowverse-portal.com/card/106441010?lang=en) |
| 《恶夜魔羊》 | 现有领袖能力限每回合一次，离场后仍有效 | 入场曲把光环授予自身，光环在场时向己方主战者授予 `on_damaged turn=Self on(self:leader)`。每次受到伤害独立触发，来源离场即撤销。 [官方卡面](https://shadowverse-portal.com/card/106621030?lang=en) |
| 《毒牙公主·梅杜莎》 | 破坏两张再召唤会多记破坏与谢幕曲 | `merge_board materials … into … consume=Remove` 从指定目标集合取两件材料，保留施术者。目标可用 `First(2) where …`；原版按目标顺序取前两个匹配素材。进化时生成一张素材另用进化触发。 [官方卡面](https://shadowverse-portal.com/card/706641010?lang=en) |
| 《星辰女神官》 | 应先破坏再召唤，满场时才能腾出位置 | 用 `other Choose(1)` 和 `is Follower or (is Amulet and is HasCountdown)` 合并候选池。先破坏，再从槽位快照生成同名牌。 [官方卡面](https://shadowverse-portal.com/card/106721010?lang=en) |
| 《白翼守护神·埃忒耳》 | `discover` 实际从卡池生成，并会进入发现选择 | 从自己牌组以 `sort=Cost-desc Random(1)` 选取，筛选满足费用上限、职业以及排除同名的随从。用 `move … to Board` 转移选中的牌，再增益其他己方随从。 [官方卡面](https://shadowverse-portal.com/card/106741010?lang=en) |
| 《斐特》 | 入场抽牌占位 | 见 S1。 |
| 《洛基》《暮光女皇》 | 一次性主战者效果 | 见 S2、S3。 |

### 3.2 语法要点：修饰词顺序

本包踩了三次同类错误，`select` 的修饰词有严格顺序：

```
select <区域> [other] [Choose(N) | Random(N) | First(N)] where <条件>
```

| 错误 | 正确 |
| --- | --- |
| `board<Follower> All Choose(1) where ...` | `board<Follower> Choose(1) where ...`（不能有 All） |
| `board Choose(1) other where ...` | `board other Choose(1) where ...` |
| `board<Follower> where ... Random(2)` | `board<Follower> Random(2) where ...` |
| `board<Follower> All where ... First(1)` | `board<Follower> First(1) where ...` |

---

## 四、按进场顺序分伤

### 4.1 巨兽奇美拉的「轮流给予」

**卡面**：「轮流给予敌方的主战者与敌方随从全体共计 X 点伤害（由最先进入敌方战场的随从开始，依序给予与该随从生命值等量的伤害，最后进入战场的随从受到伤害之后，给予敌方的主战者剩余的伤害）。」

**引擎写法**：用 `deal <总量> damage to opponent:board<Follower> +leader All split`。未指定排序时，随从按进场顺序取得各自当前生命值与剩余额度中的较小值，最后由主战者承接余量。减伤和屏障只影响实际受到的伤害，已分配的额度仍会扣除。该动作遍历实际目标数，没有八次上限。

**脚本迁移**：一次性计算总伤害，基础值为 3，每次魔力增幅追加 1。把固定循环及循环计数器替换为顺序分伤动作。 [官方卡面](https://shadowverse-portal.com/card/106341020?lang=en)

---

## 逐张重核（全 104 张）

**数据源**：卡号段 `106x`，对应 `series=8`。

**发现一张跨包误收**：`104114010`《蔓藤魔弹》属于 Tempest（`104x` 段），却出现在本包，导致主卡数 105 而非 104。已删除，并按需作为 token 引入（《大自然的教师·阿蕾雅》要加它到手牌）。

改写 5 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《黄道天魔》 | `move` 后 `destroy $selected`（槽位失效） | 改 `destroy $created` |
| 《塞特斯》 | `sort=Cost` + `Random(1)`（会随机选） | 改 `First(1)` 取最低 |
| 《芬里尔》 | 只判「不是打主战者」 | 卡面是「攻击并**破坏敌方随从**后仍未破坏」→ `on_destroy` |
| 《毒牙公主·梅杜莎》 | `destroy` + `summon`（会触发谢幕曲、进墓地） | 卡面是「**合体**」→ `merge_board` |
| 《暴虐的巨像》《惩戒的修女》 | 近似（见下） | — |

### 缺口

见 [缺口总表](./缺口总表.md)。
