# ROG（荣耀再临）· 缺口与错误

主卡 114 · 衍生 49 · 合计 **163** · 编译 **0 失败**

---

## 一、引擎缺口

本包无未决缺口（见 [缺口总表](./缺口总表.md)）。

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| **《咏唱：白翼之湖》** | 卡号编造为 `113723010`（不存在），真实为 `113713010` | 删除假卡 |
| 《机械树守卫》 | `select self:board Choose(1) other where` —— 修饰词顺序错 | 改 `select self:board other Choose(1) where` |

---

## 三、语法要点：select 修饰词顺序

固定顺序：

```
select <zone> [other] [Choose(N)|Random(N)|First(N)] [where <cond>]
```

- `other` / `All` 必须在 `Choose` **之前**
- `where` 必须在 `Choose` **之后**，且不能与 `Random`/`First` 组合

---

## 四、本包特殊机制

- **卡面效果中自我变身**：《弑龙者·尹安》抉择后 `transform $self into #900431020`，或 `summon 1 #900431030 [owner=Opponent]` 召唤到敌方战场
- **战斗前变身**：《人偶虐待者·菲亚》把悬丝傀儡耗 2 PP 变成虐杀人偶，谢幕曲再变回
- 瞬念召唤 3 张、激奏 7 张

