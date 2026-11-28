# CDB（示天龙剑）· 缺口与错误

**一代第 26 弹**　主卡 114 · 衍生 42 · 合计 **156** · 编译 **0 失败**

---

## 一、引擎缺口（全部已解决）

### C1 · 「使战场上的卡片返回手牌」计数器 —— ✅ 已解决

引擎新增内置计数器 `bounce_count`（本局累计）与 `bounce_this_turn`（本回合）。

**卡**：`126131020`《千日菊小熊》

```
fanfare:
    if ctr:bounce_count >= 5:
        grant_keyword storm to $self
last_words:
    add_to_hand 1 #126114010
```

**卡**：`126141010`《波斯菊之牙》

```
turn_end turn=Self:
    counter X on $self = ctr:bounce_this_turn
    bounce self:board<Follower> other All
    restore ctr:X life to self:leader
fanfare:
    grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```

### C2 · 「本回合已发动亡者召还次数」计数器 —— ✅ 已解决

引擎新增 `reanimate_this_turn`。

**卡**：`126541020`《高贵的灵使·忒露雪菈》

```
on_reanimate turn=Self on(self:leader):
    buff $trigger +1/+1
    if ctr:reanimate_this_turn <= 2:
        grant_keyword ward to $trigger
    else:
        grant_keyword storm to $trigger
fanfare:
    reanimate(1)
    reanimate(2)
```

### C3 · `draw_to`（抽至 N 张）—— ✅ 已解决

引擎新增动作 `draw_to N`。

**卡**：`126241010`《骁勇剑士》

```
fanfare [enhance(7)]:
    if ctr:pp_at_play >= 7:
        draw_to 7
        set_cost self:hand<Follower> All where has trait 英雄 to 0 [dur=ThisTurn]
```

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《均衡的天恩》 | `grant_ability to $selected: strike: ... [dur=ThisTurn]` —— `dur` 放在能力内部不合法，且与原卡「以生命值造成战斗伤害」语义不符 | 改用引擎内置的 `combat_damage_by_life` 关键词并补齐「场上有 2 个以上主教从者」条件 |

---

## 三、语法要点

### 3.1 `dur` 只能跟在动作后，不能写在能力内部

```
set_cost $selected to 0 [dur=ThisTurn]        ✅
strike:                                       
    deal X damage to $opposing [dur=ThisTurn]  ❌ 解析失败
```

### 3.2 触发头与动作的区别再确认

| 是触发头 | 是动作 |
| --- | --- |
| `on_play` / `on_enter` / `on_leave` / `on_destroy` / `on_reanimate` / `on_healed` / `on_resonance` / `on_buff` / `on_damaged` / `on_banish` / `on_discard` | `mount_pilot` / `spawn_copy` / `spellboost` / `bounce` / `reanimate` / `silence` |

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 20 |
| 激奏 | 9 |
| 疾驰 | 15 |
| 结晶 | 7 |
| 爆能强化 | 9 |
| 突进 | 10 |
| 必杀 | 6 |
| 死灵术 | 6 |
| 倒数 | 6 |
| 复仇 | 3 |
| 狂乱 | 4 |
| 觉醒 | 2 |
| 融合 | 3 |
| 葬送 | 3 |
| 共鸣 | 1 |
| 渴望 | 1 |
