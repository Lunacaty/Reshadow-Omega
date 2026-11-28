# 一代复刻 · 缺口与错误档案

## 口径

- **复刻包 = `sv1-*`**，当前 **23 个**（一代 Basic → DOC）
- 校验器输出的 `packs=25` 还含两个非复刻包：`official-sv`（二代官方卡池）与 `testset-v2`（测试集）
- 卡包序号按 **iyingdi 的 series 编号**标注，不按复刻顺序
- 卡数 = 主卡 + 衍生（token）

按**卡包为单位**分开记录。每包一份，记录：引擎缺口、已修正的复刻错误、语法要点。

数据源：`https://www.iyingdi.com/web/tools/verse/cards?pagetype=inquire&series=N`（逐张读卡面）
变体卡号来源：`Shadowverse1/_card_master.csv` 列 21 的 `card_id=A:B`

---

## 未决缺口

**全部 33 个卡包无未决缺口。**

## 已解决缺口（最近）

| 编号 | 缺口 | 卡包 | 解决方式 |
| --- | --- | --- | --- |
| H2 | 本回合已支付的进化点 | HOS | 池级计数器 `spent_ep_this_turn` 加 `on_spend_ep`，每次开始回合清零双方计数 |
| §3.2 | 读取实际舍弃的卡 | HOS | `discard $pick -> $discarded` 加 `has clan X($discarded)` |
| D1 | 「本局死灵术合计数值」无计数器 | DOC | 池级计数器 `necromancy_total` + `on_necromancy: counter ... by event_amount` |
| V1 | 「非共鸣→共鸣转变次数」无计数器 | DOV | 内置 `ctr:resonance_count` + `CoreEvent.OnResonance`（`on_resonance`） |
| O1 | 按入场顺序排序键 | OOS | `sort=EnterOrder` 配合 `deal [数值列表] damage to …` 一次确定目标 |
| O2 | 给敌方手牌加费用 | OOS | `modify_cost opponent:hand<Card> All by N` |
| O3 | 主动发动谢幕曲 | OOS | `trigger_last_words <目标>` 已可用，《怨仇的绝叫》已实战验证 |
| R1 | 实付 PP 累计和牌库超过指定张数的随机放逐 | RGW | 卡池 `spent_pp_this_match` 加 `on_spend_pp`，动态数量放逐 |
| R2 | 限制主战者治疗量 | RGW | `heal_cap_one` |
| R3 | 统计入场时为指定兵种的卡 | RGW | `history=EnteredThisMatch` 的入场快照 |
| R4 | 给手牌和牌库追加兵种 | RGW | `grant_trait` |
| R5 | 按单次实际伤害触发 | RGW | `on_damaged` 的 `event_amount` |
| E1 | 禁止瞬念召唤 | EOP | 新增关键词 `suppress_invoke` |
| E2 | discover 数量用计数器 | EOP | `discover ctr:X from ...` 现可用 |
| O3 | 主动触发谢幕曲 | OOS | `trigger_last_words <目标>`（引擎早已支持） |
| C1 | 返回手牌计数器 | CDB | 内置 `bounce_count` / `bounce_this_turn` |
| C2 | 本回合亡者召还次数 | CDB | 内置 `reanimate_this_turn` |
| C3 | draw_to（抽至 N 张） | CDB | 新增动作 `draw_to N` |
| A1 | 融合或已使用的财宝卡张数 | EAA | 新增 `HistoryScope.FusedThisMatch`，写法含 `history=FusedThisMatch` |
| A2 | 上个自己回合是否使用八狱卡 | EAA | 新增 `HistoryScope.PlayedLastOwnTurn` |
| H1 | 检索「有某某效果的卡」 | HOR | `UnitState.HasNecromancy` / `HasEarthRite`，语法糖 `has necromancy` / `has earth_rite` |
| R1 | 本局已消费 PP + 设置牌库张数 | RGW | 池级计数器 `spent_pp_this_match`；牌库用 `banish ... Random(max(0, N-5))` |
| R2 | 使回复数值转变为 1 | RGW | 关键词 `heal_cap_one` |
| R4 | 给卡加兵种 | RGW | 动作 `grant_trait` |
| R3 | 本局进入战场的指挥官张数 | RGW | `count(... history=EnteredThisMatch ... where has trait 指挥官)`（入场当时兵种，`other than $self` 排除本次） |
| R5 | 最近一次受到的伤害量 | RGW | `on_damaged on(self:leader) if event_amount >= 4:` |

---

## 复审记录

**2025 逐张重核**：对 `vdc / ulc / wur / fth / sor / eta` 六个包**全 684 张卡**，逐张拉取卡面原文与实现对照重写。

| 包 | 重写张数 | 主要问题 |
| --- | --- | --- |
| ULC | — | 效果整段套模板、卡面与实现完全不符 |
| WUR | — | 含创造物 token 全线卡号错乱 |
| VDC | — | 缺 lose_this_ability、条件写反 |
| FTH | — | 恒假条件、监听挂错对象 |
| SOR | — | 计数器从不累加、占位 token 当真实卡 |
| ETA | — | 空实现、数值/符号写反 |

根因：卡号反复错乱时效果被对到了别的卡号，且只凭 `failures=0` 就宣布通过。
**编译通过 ≠ 语义正确。**

---

## 卡包进度

| 卡包 | 主卡 | 衍生 | 合计 | 编译 | 修正项 | 文档 |
| --- | --- | --- | --- | --- | --- | --- |
| Basic 基本卡 | 96 | 14 | **110** | ✅ | 3 | [Basic](./Basic-基本卡.md) |
| Standard 经典卡包 | 313 | 32 | **345** | ✅ | 22 | [Standard](./Standard-经典卡包.md) |
| Darkness 暗影进化 | 108 | 24 | **132** | ✅ | 13 | [Darkness](./Darkness-暗影进化.md) |
| Bahamut 巴哈姆特降临 | 105 | 24 | **129** | ✅ | 15 | [Bahamut](./Bahamut-巴哈姆特降临.md) |
| Tempest 诸神狂岚 | 104 | 18 | **122** | ✅ | 22 | [Tempest](./Tempest-诸神狂岚.md) |
| wld 梦境奇想 | 104 | 22 | **126** | ✅ | 12 | [wld](./wld-梦境奇想.md) |
| slc 星神传说 | 104 | 9 | **113** | ✅ | 13 | [slc](./slc-星神传说.md) |
| cgs 时空转生 | 138 | 36 | **174** | ✅ | 11 | [cgs](./cgs-时空转生.md) |
| DN 灾祸十杰 | 114 | 78 | **192** | ✅ | 15 | [DN](./DN-灾祸十杰.md) |
| BOS 苍空骑翔 | 114 | 57 | **171** | ✅ | 14 | [BOS](./BOS-苍空骑翔.md) |
| OOT 起源之光·终焉之暗 | 114 | 56 | **170** | ✅ | 11 | [OOT](./OOT-起源之光·终焉之暗.md) |
| ATS 扭曲次元 | 114 | 58 | **172** | ✅ | 17 | [ATS](./ATS-扭曲次元.md) |
| SRN 钢铁的反叛者 | 114 | 41 | **155** | ✅ | 12 | [SRN](./SRN-钢铁的反叛者.md) |
| ROG 荣耀再临 | 114 | 49 | **163** | ✅ | 7 | [ROG](./ROG-荣耀再临.md) |
| VDC 森罗咆哮 | 114 | 47 | **161** | ✅ | 17 | [VDC](./VDC-森罗咆哮.md) |
| ULC 极斗之巅 | 114 | 32 | **146** | ✅ | 26 | [ULC](./ULC-极斗之巅.md) |
| WUR 那塔拉的崩坏 | 114 | 60 | **174** | ✅ | 16 | [WUR](./WUR-那塔拉的崩坏.md) |
| FTH 命运诸神 | 114 | 47 | **161** | ✅ | 15 | [FTH](./FTH-命运诸神.md) |
| SOR 勒比卢的旋风 | 114 | 38 | **152** | ✅ | 12 | [SOR](./SOR-勒比卢的旋风.md) |
| ETA 十天觉醒 | 114 | 28 | **142** | ✅ | 11 | [ETA](./ETA-十天觉醒.md) |
| DOV 暗黑的威尔萨 | 114 | 43 | **157** | ✅ | 4 | [DOV](./DOV-暗黑的威尔萨.md) |
| RSC 物语重归 | 114 | 47 | **161** | ✅ | 1 | [RSC](./RSC-物语重归.md) |
| DOC 超越灾祸者 | 114 | 32 | **146** | ✅ | 3 | [DOC](./DOC-超越灾祸者.md) |
| OOS 十祸斗争 | 123 | 51 | **174** | ✅ | 4 | [OOS](./OOS-十祸斗争.md) |
| EOP 天象乐土 | 114 | 34 | **148** | ✅ | 3 | [EOP](./EOP-天象乐土.md) |
| RGW 极天龙鸣 | 115 | 52 | **167** | ✅ | 5 | [RGW](./RGW-极天龙鸣.md) |
| CDB 示天龙剑 | 114 | 42 | **156** | ✅ | 3 | [CDB](./CDB-示天龙剑.md) |
| EAA 八狱魔境·阿兹弗特 | 115 | 33 | **148** | ✅ | 4 | [EAA](./EAA-八狱魔境·阿兹弗特.md) |
| AOA 悠久学园 | 119 | 53 | **172** | ✅ | 11 | [AOA](./AOA-悠久学园.md) |
| HOR 密斯塔尔西亚的英雄 | 121 | 60 | **181** | ✅ | 2 | [HOR](./HOR-密斯塔尔西亚的英雄.md) |
| ORS 变革的恒规 | 119 | 56 | **175** | ✅ | 1 | [ORS](./ORS-变革的恒规.md) |
| RSL 传说复苏 | 117 | 49 | **166** | ✅ | 3 | [RSL](./RSL-传说复苏.md) |
| HOS 影之英杰 | 106 | 36 | **142** | ✅ | 0 | [HOS](./HOS-影之英杰.md) |
| **合计** | **3945** | **1358** | **5303** | **0 失败** | **316** | — |

---

## 缺口登记

**所有缺口统一记录在 [缺口总表](./缺口总表.md)。**

本文件只保留各卡包的复刻错误记录；缺口、近似实现、误判撤回都在总表里。
