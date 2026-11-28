# EAA（八狱魔境·阿兹弗特）· 缺口与错误

**一代第 27 弹**　主卡 115 · 衍生 33 · 合计 **148** · 编译 **0 失败**

---

## 一、引擎缺口（全部已解决）

### A1 · 「融合或已使用的财宝卡张数」—— ✅ 已解决

引擎新增 `HistoryScope.FusedThisMatch`。

**卡**：《大洋斥候》《海潮炮手》《怒涛副船长》《出航的罪人·芭芭萝丝》

**改后**：

```
if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
    add_to_hand 1 #900211370
else:
    add_to_hand 1 #900211060
```

### A2 · 「上个自己的回合是否使用八狱卡」—— ✅ 已解决

引擎新增 `HistoryScope.PlayedLastOwnTurn`。

**卡**：《毁坏的袭击者》《焦土的不法者》《游猎的罪人·安媞马丽亚》

**改后**：

```
if count(self:hand<Card> history=PlayedLastOwnTurn All where has trait 八狱) > 0:
    grant_keyword rush to $self
    gain_max_pp 1
```

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《香风执行者·威默尔》 | 触发头写 `on_bounce`；后续改 `on_return_to_hand` 时漏了 `zone=Hand` 且 `on(self:leader)` 不匹配 | 改为 `on_return_to_hand zone=Hand turn=Self on(any:hand<Card> All):` |
| 《水晶魔女》 | `where has state HasEarthSigil` —— 无此状态 | 已随 `UnitState.HasEarthRite` 补齐，升级为 `reduce_cost self:hand<Follower> Random(2) where is HasEarthRite by 4` |
| 《熔铁亲信》 | `if no duplicates in self:deck:` 解析器因未消费冒号报错；且原卡要求「除八狱卡外无重复」 | 修复 `AstCanonicalParser.cs` 对 `no duplicates in self:deck` 的冒号兼容，并将本卡升级为 `distinct(self:deck<Card> All where not has trait 八狱) == count(self:deck<Card> All where not has trait 八狱)` |
| 《混沌天使》 | `ctr:transform_count` 未声明导致去掉全体变身分支 | 新增内置计数器 `transform_count`（`DoTransform` 累加），恢复 `ctr:transform_count > 0` 时敌方全体变身分支 |

---

## 三、语法要点

### 3.1 「返回手牌」的触发头是 `on_return_to_hand`

```
on_return_to_hand zone=Hand turn=Self on(any:hand<Card> All):  ✅
on_bounce                                                      ❌ 未知触发头
```

### 3.2 「牌库无重复」已兼容 `self:deck` 写法

`AstCanonicalParser.cs` 已修复 `no duplicates in self:deck` 与 `only even-cost cards in self:deck` 冒号消费问题；带条件排除（如排除八狱卡）则使用：

```
if distinct(self:deck<Card> All where not has trait 八狱) == count(self:deck<Card> All where not has trait 八狱):
```

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 23 |
| 爆能强化 | 20 |
| 疾驰 | 19 |
| 突进 | 14 |
| 倒数 | 12 |
| 结晶 | 7 |
| 融合 | 6 |
| 激奏 | 5 |
| 葬送 | 5 |
| 魔力增幅 | 4 |
| 必杀 | 4 |
| 财宝 | 4 |
| 抉择 | 3 |
| 觉醒 | 2 |
| 潜行 | 2 |
| 狂乱 | 2 |
| 吸血 | 2 |
| 复仇 | 1 |
| 土之秘术 | 1 |
| 机械 | 1 |
| 英雄 | 1 |
| 武装 | 1 |
