# EOP（天象乐土）· 缺口与错误

**一代第 24 弹**　主卡 114 · 衍生 34 · 合计 **148** · 编译 **0 失败**

---

## 一、引擎缺口（全部已解决）

### E1 · 「禁止瞬念召唤」关键词 —— ✅ 已解决

引擎新增 `suppress_invoke` 关键词。

**卡**：`124031020`《闪耀天使》

**改后**：

```
keywords: [ward]
fanfare:
    grant_keyword suppress_invoke to opponent:leader [dur=UntilEndOfOpponentTurn]
```

### E2 · `discover` 数量的计数器 —— ✅ 已解决

`discover` 现在接受 `ctr:X` 作为数量。

**卡**：`124141010`《狸惑的女将·穗澄》

**改后**：

```
fanfare:
    if ctr:combo >= 5:
        counter X on $self = count(self:board<Follower> other All)
        banish self:board<Follower> other All
        discover ctr:X from self:deck<Follower> distinct Random(ctr:X) offer=ctr:X to Board where (has clan 精灵 and base_card_id != 124141010)
```

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《绝地生还》 | `where has state DestroyedThisMatch` —— 不是合法状态 | 改用 `history=DestroyedThisMatch` |
| 《神伟的剑士》 | 把 `pilot` 当成触发头写，且缺少 `maneuver` 关键词与正确触发时机 | 补齐 `keywords: [maneuver]`、`on_enter` `mount_pilot $trigger` 与 `on_maneuver` 群体伤害 |
| 《永久之盾·席翁》 | 关键词 `cannot_banish` 不存在 | 补回引擎内置的 `destroy_instead_of_banish` 与 `cannot_destroy` 组合（被消失改为被破坏 + 无法被破坏，完全还原 SV1 效果） |
| 《幽魂的歧路·拉卡德勒》 | 瞬念召唤缺少 `zone=Deck`，且跳场后 `bounce $self` 流水号过期 | 改为 `turn_end zone=Deck turn=Self:` + `invoke_self` + `bounce $created` |

---

## 三、语法要点

### 3.1 `mount_pilot` 是动作不是触发头

```
fanfare:
    mount_pilot self:board<Follower> other Choose(1) where prop:BaseCost <= 4
    deal 6 damage to opponent:board<Follower> All
```

写成 `pilot: ...` 会报「未知的触发头」。

### 3.2 历史筛选要写在槽位里，不是 `has state`

```
discover 2 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand   ✅
where has state DestroyedThisMatch                                                                  ❌
```

### 3.3 `suppress_*` 系列关键词

引擎内置主战者封锁关键词：`suppress_spell` / `suppress_amulet` / `suppress_invoke`（已为本包补齐）。

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 20 |
| 疾驰 | 15 |
| 突进 | 10 |
| 激奏 | 9 |
| 爆能强化 | 7 |
| 必杀 | 6 |
| 葬送 | 6 |
| 觉醒 | 5 |
| 倒数 | 5 |
| 土之秘术 | 4 |
| 吸血 | 4 |
| 复仇 | 3 |
| 结晶 | 3 |
| 瞬念召唤 | 3 |
| 魔力增幅 | 2 |
| 潜行 | 2 |
| 死灵术 | 1 |
| 抉择 | 1 |
| 交战时 | 1 |
| 渴望 | 1 |
| 融合 | 1 |
| 共鸣 | 1 |
