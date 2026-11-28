# FOH（命运诸神）· 缺口与错误

主卡 114 · 衍生 47 · 合计 **161** · 编译 **0 失败**

---

## 一、曾判为缺口、现已解决

### F1 · 「有激奏效果的从者卡」属性谓词（已实现 `has accelerate`）

**卡**：`117121010`《赞誉之驭兽使》精灵 5 费 4/5

**卡面**：「入场曲 随机将 1 张「**有激奏效果的**从者卡」，由自己的牌堆抽取到手牌中。」

**已实现**：布尔谓词 `has accelerate`：

```
fanfare:
    tutor self:deck<Follower> Random(1) where has accelerate
```

**实现依据**：

- 解析：`AstCanonicalParser.cs:2401-2402` —— `if (MatchIdent("accelerate")) return new HasAccelerateExpr { Of = TryParseOfSuffix() };`
- 求值：`VmEval.cs:263-264` —— `RefDef(r)?.AccelerateDefs.Count > 0`

即**直接查卡上的 `AccelerateDefs` 结构**，不是查关键词表，所以能精确区分「这张卡印了激奏」与「这张卡没印」。

**修正前后**：

| | 写法 |
| --- | --- |
| 修正前（降级） | `where has clan 精灵` —— 抽到的不一定有激奏 |
| 修正后 | `where has accelerate` —— 精确 |

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《降罪之大天使》 | `aura` 里写 `modify_cost` —— 常驻光环不能改费用 | 改为一次性 `modify_cost ... [dur=UntilEndOfOpponentTurn]` |
| 《强制轮回》 | `reanimate(3) [owner=Opponent]` —— `reanimate` 不接受 owner | 去掉 owner |

---

## 三、本包机制

| 机制 | 数量 |
| --- | --- |
| 激奏 | 13 |
| 葬送 | 7 |
| 狂乱 | 6 |
| 结晶 | 3 |
| 融合 | 2 |

本包特色是**围绕激奏/葬送做联动**：

- 「每当自己发动激奏时」→ `on_enhance turn=Self on(self:leader)`
- 「每当自己发动葬送时」→ `on_burial_rite turn=Self on(self:leader)`

这两类监听头都可直接用。

---

## 四、语法要点：`reanimate` 不支持 owner

```
# 错误
reanimate(3) [owner=Opponent]

# 正确（只对己方）
reanimate(3)
```

---

## 六、逐张重核（全 114 张）

重新拉取全部 114 张卡面逐张对读，改写以下 12 张：

| 卡 | 问题 | 修正 |
| --- | --- | --- |
| 《巨人的较劲》 | 谢幕曲缺 `lose_this_ability` | 补（否则每次回合开始都触发） |
| 《预知未来》 | 缺「发动 3 次后失效」 | 补 `max=3` |
| 《精金巨像》 | 漏「土之秘术 X：额外再发动 X 次」整段 | 补 `repeat 1 + ctr:earth_sigil` |
| 《魔导君临者》 | 两条独立入场曲被塞进同一 enhance 块 | 拆开，土之秘术部分不再被爆能档绑定 |
| 《死灭召来者》 | 卡面是「变身为骷髅士兵」，写成 `banish`（消失） | 改 `transform ... into #900511010` |
| 《恋人·米路缇欧》 | `burial_rite 2` 在 enhance 块外无条件执行 | 爆能 9 时应改为「只进化、不葬送」 |
| 《冥府的女主宰·奈芙蒂斯》 | 条件是恒假表达式 `(prop:Cost != prop:Cost)` | 改为按卡号排除自身 + 补爆能 10 胜利判定 |
| 《月下的狼人》 | 「渴望→+0/+2 与守护」被塞进 enhance(5) 块 | 拆成两条独立入场曲 |
| 《节制·卢泽》 | 漏「主战者受伤时敌方生命上限 -3」 | 补 `on_damaged` |
| 《光辉显世·拉》 | 缺「未满 0 不给予伤害」判定（会传负数） | 补 `if TurnIndex >= 6` |
| 《耀钻圣骑士》 | 监听写成 `on_destroy on($self)`（自己死亡） | 改 `on(opponent:board<Follower> All)` |
| 《碎击巨虫》等 | combo 门槛经核对**正确** | — |

### 6.1 保留的近似

《强制轮回》「自己与敌方发动亡者召还 3」——`reanimate` 没有 `owner` 参数，只能两次都召回到自己场上。

