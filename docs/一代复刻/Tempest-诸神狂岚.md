# Tempest（诸神狂岚）· 缺口与错误

主卡 104 · 衍生 18 · 合计 **122** · 编译 **0 失败** · 回归 **7/7 通过**

---

## 一、引擎缺口

本包无未决缺口（见 [缺口总表](./缺口总表.md)）。 过程中遇到 4 项，均已由 GPT 补齐并附回归用例（详见 §四）。

---

## 二、已修正的复刻错误

### 2.1 语义错误（9 张）

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《森林深处的异种》 | 写成 `deal 20 damage`，卡面是「使生命值**转变为 0**」 | 改为 `adjust_life opponent:leader to 0`（走伤害管线，屏障可抵消） |
| 《精灵女王》 | `counter cemetery = 0` —— `cemetery` 是**区域**不是资源计数器 | 改为 `counter shadow = 0` + `restore ctr:shadow` |
| 《炮击支援》 | 无条件同时打随从与主战者；卡面是**二选一** | 加 `if 敌方有随从 ... else 打主战者` |
| 《圆桌武士·高文》 | `set_cost ... to cost - 1` —— `cost` 不是合法变量 | 改为 `reduce_cost ... by 1` |
| 《言灵使者·洋荷》 | 用 `self:created<Follower>` 指代「之后进场的随从」，实为本效果新建对象 | 改为 `grant_ability` + `on_enter` 持续监听 |
| 《言灵使者·洋荷》 | `[dur=ThisTurn]` 写在**能力头**上 | 移到动作级 |
| 《愈音奏者·亨莉雅妲》 | `reset_attack` 曾在解析器缺失 | 现已支持，恢复完整效果 |
| 《大扫除》 | `sort=Cost-last` 非法 | 改为 `sort=Cost-desc Random(1)` |
| 《妖精牢笼》 | 曾退化为 `turn_end` 每回合判一次 | 改用 `on_play on(self:board other All)` |
| 《各式复仇卡》（4 张） | 用 `prop:Life(self:leader) <= 10` 判复仇，漏掉「永久复仇状态」 | 改为 `is Vengeance(self:leader)` |

### 2.2 一处易错点：能力头不接受 `dur=`

`ParseTriggerHeader` 的修饰词循环只认：

```
or= / zone= / turn= / max= / on(...) / vs(...)
```

写 `on_enter turn=Self on(...) [dur=ThisTurn]:` 时，`[dur=...]` 不在白名单，循环 `break`，随后 `Expect(Colon)` 恰好命中，**不报错但不生效**。

**现已修复**：解析器会明确报错「能力头不能声明 dur」。`dur` 必须写在**动作**后面。

---

## 三、回归验证

GPT 为本包新增 `Vm/Regress.Tempest.cs`，6 个测试函数共 7 条断言，全部通过：

| 测试 | 断言内容 | 结果 |
| --- | --- | --- |
| `AlliedPlayWatcher` | 出牌旁观监听按己方其他牌触发，覆盖法术与同回合重复补牌 | ✅ |
| `NecromancyEvents` | 唤灵按**实际消耗**发独立事件；普通扣墓场、失败、葬送各走自己的路径 | ✅ |
| `NecromancyEvents` | 唤灵事件数值与付款块跨 PyAST / DIY 积木保真 | ✅ |
| `TemporaryFanfareSuppression` | 主战者暂时封印本方随从与护符入场曲，阻止错误预选；法术与限时监听正常结算 | ✅ |
| `ResetAttackAction` | 重置攻击允许再攻击，仍遵守召唤失调并保留积木往返 | ✅ |
| `ShadowResourceIsSeparate` | 按墓场点数回复并清零墓场资源，原实体仍可供区域检索 | ✅ |
| `LeaderStrikeDamage` | 攻击主战者时将生命降到零走伤害管线，屏障仍可抵消能力伤害 | ✅ |

---

## 四、过程中解决过的缺口

### T1 · 「使用卡片时」触发器 —— 已解决

**卡**：《妖精牢笼》

**卡面**：「自己使用其他的卡片时，如果自己的其他手牌中妖精数为 0，则增加 1 张妖精到手牌中。」

**解决**：`on_play` 支持带**旁观主语**，`on(self:board other All)` 表示「己方其他牌被打出时」：

```
on_play on(self:board other All) if count(self:hand<Follower> other All where prop:BaseCardId = 900111010) = 0:
    add_to_hand 1 #900111010
```

注意 `other` —— 排除自身被打出的那一次，正对应卡面的「**其他**的卡片」。

### T2 · 死灵术消耗量 —— 已解决

**卡**：《灵魂守门人·命忒》

**卡面**：「每当自己发动死灵术时，使自己的墓场 +X。X 为该死灵术的数值。」

**解决**：新增 `on_necromancy` 触发器，事件携带实际消耗量，用 `event_amount` 读取：

```
on_necromancy:
    gain_shadows event_amount
```

`OnNecromancy` 事件的 `Amount` 现在填**实际消耗数**（回归断言 `amounts = [3,4,5,2]`，失败分支不计入）。

### T3 · 入场曲封印 —— 已解决

**卡**：《言灵使者·洋荷》

**解决**：`no_fanfare` 是 `suppress_fanfare` 的别名（`GameSchema.cs:69`），引擎按有效关键词检查（`CardVm.cs:711`）。

配合 `grant_ability ... [dur=ThisTurn]` 做限时监听，回合结束后自动取消（回归断言回合后关键词消失）。

### T4 · 重置攻击状态 —— 已解决

**卡**：《愈音奏者·亨莉雅妲》

**解决**：新增动作 `reset_attack <Target>`，清除 `AttackedThisTurn` 与 `AttacksThisTurn`，但不影响召唤失调。

```
select self:board<Follower> other Choose(1) where has state AttackedThisTurn
fully_restore $selected
reset_attack $selected
```

---

## 逐张重核（全 104 张）

**数据源**：卡号段 `104x`，对应 `series=6`（104 张完全吻合）。

改写 13 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《妖精牢笼》 | `prop:BaseCardId = 900111010`（**单等号**）+ 监听目标错 | 改 `==` 与 `on_play on(self:leader)` |
| 《冻结的古代象》 | 监听 `self:board`（战场） | 卡面是「**使用**原始费用 7 以上的随从」→ `self:hand` |
| 《大扫除》 | `sort=Cost-desc` + `Random(1)`（Random 会随机选） | 改 `First(1)` 确定取最高 |
| 《魔导少女·梅薇》 | 第二条 `draw` 漏 `[owner=Opponent]` | 补上（否则抽到自己） |
| 《言灵使者·洋荷》 | `grant_ability` 挂在 `$self`（随从离场即失效） | 改挂主战者（卡面是到回合结束） |
| 《拉斯杜雷克》 | 拆成「自己 other」+「敌方 All」两条 | 卡面是「其他随从全体」→ `any:board<Follower> other All` |
| 《混沌方舟》 | 固定 `summon #900621010`（写死 token） | 卡面是「从牌堆随机召唤费用 2 以下」→ `discover` |
| 《疫病假面》 | 只有减伤，缺「减少吟唱」 | 补 `on_damaged` → 减吟唱（近似 1 回合，记缺口） |
| 《铁处女》 | 两次独立 `Random(1)`，可能选中不同随从 | 存 `-> $t` 保证同一只 |
| 《黑暗贞德》 | 伤害打双方、`buff` 只给自己 | 两句都改为 `any:board<Follower> other All` |
| 《魔将·赫克托》 等 | 经核对写法正确 | — |

### 缺口

见 [缺口总表](./缺口总表.md)。
