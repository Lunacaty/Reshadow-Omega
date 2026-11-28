# HOR（密斯塔尔西亚的英雄）· 缺口与错误

**一代第 29 弹**（series 46）　主卡 121 · 衍生 60 · 合计 **181** · 编译 **0 失败**

---

## 一、引擎缺口（已解决）

### H1 · 检索「有某某效果的卡」—— ✅ 已解决

引擎新增 `UnitState.HasNecromancy` / `HasEarthRite`，语法糖为 `has necromancy` / `has earth_rite`。

**卡**：`129541030`《死亡摇篮·命忒》

```
fanfare:
    burial_rite 1 -> $b
    if count($b) > 0:
        tutor self:deck<Follower> Random(1) where has necromancy
```

**卡**：`129314020`《与使魔的契约》

```
on_play:
    tutor self:deck<Follower> Random(1) where has earth_rite
    summon 1 #900311120
```

**顺带修**：EAA 的 `127321020`《水晶魔女》也用了同类检索，已改为 `where has earth_rite`。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《与使魔的契约》 | 原先 `HasEarthRite` 状态未实现被迫降级为 `has clan 巫师` | 已补齐 `UnitState.HasEarthRite`，正式改用 `where is HasEarthRite` |

---

## 三、语法要点

### 3.1 两张同名卡用不同 card_id 时都要落地

本包有 3 组同名双卡号（`129624010`/`720624010`、`129831010`/`720831010`、`718441010` 等）。

`7xxxxxxx` 段是**异画/复刻版**，卡面效果与主版相同，但 card_id 不同。都要单独写，否则引用会悬空。

### 3.2 多次伤害的「次数」由计数器控制

```
counter X on $self = ctr:evolve_count
repeat ctr:X times:
    select opponent:board<Follower> +leader Random(1)
    deal 2 damage to $selected
```

可表达「此行动进行 X 次，X 为本局进化次数」这类动态次数。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 爆能强化 | 16 |
| 守护 | 20 |
| 突进 | 15 |
| 疾驰 | 10 |
| 激奏 | 9 |
| 抉择 | 8 |
| 结晶 | 5 |
| 交战时 | 3 |
| 土之秘术 | 3 |
| 觉醒 | 3 |
| 葬送 | 2 |
| 瞬念召唤 | 2 |
| 魔力增幅 | 1 |
| 财宝 | 1 |
