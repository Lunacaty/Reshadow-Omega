# DOC（超越灾祸者）· 缺口与错误

**一代第 22 弹**　主卡 114 · 衍生 32 · 合计 **146** · 编译 **0 失败**

---

## 一、引擎缺口（已解决）

### D1 · 「本局已发动的死灵术合计数值」无计数器 —— ✅ 已解决

**卡**：`122531020`《诅咒制造家·丝姞》

**卡面**：「瞬念召唤 自己的回合开始时，如果「这场对战中，自己已发动的死灵术合计数值」为 10 次以上，则会将 1 张此卡片由自己的牌堆召唤到战场上。」

**解决方式**：卡池级计数器 `necromancy_total`

```json
// game/data/pools/official-sv1.pool.json
{
  "name": "necromancy_total",
  "name_chs": "本局死灵术支付总值",
  "min": 0, "max": 2147483647, "initial": 0,
  "lifecycle": "PersistMatch",
  "rules_script": "on_necromancy: counter necromancy_total by event_amount"
}
```

卡面写法：

```
turn_start zone=Deck turn=Self if ctr:necromancy_total >= 10:
    invoke_self
```

实测（`Regress.DawnOfCalamity.cs` 的 `NecromancyPoolTotal`）：

- 支付 4 点死灵术 → `necromancy_total` = 4，实体计数器读到 4
- 支付失败（墓场不足）→ 计数器不变
- 双方独立归属

## 一-B · 卡池配置缺口（我发现并补齐）

### 1. `enabled_packs` 是空的

`official-sv1.pool.json` 配好了一代规则（起手 3 张、进化点 2/3、无超进化），但 `enabled_packs: []` —— **一个卡包都没启用**。

### 2. 缺 `Apocalypse Deck` 具名牌组

《撒旦》《冰狱之王·撒旦》都用 `replace_deck "Apocalypse Deck"`，但该池没有定义这个牌组，构建直接失败：

```
ERR 悬空牌组引用：卡包 [sv1-ats] 的《冰狱之王·撒旦》试图替换牌库为《Apocalypse Deck》，但本卡池未定义该牌组！
```

### 3. 牌组需要的 4 张卡在我的包里不存在

| 卡号 | 卡名 | 状态 |
| --- | --- | --- |
| `90004110` | 沉默的魔将 | ❌ 原先没有 |
| `90004120` | 深渊之主的仆从 | ❌ 原先没有 |
| `90004130` | 边狱的邪祟 | ❌ 原先没有 |
| `90004310` | 阿斯塔罗特的宣判 | ❌ 原先没有 |

**这是 Basic/Standard 复刻时的遗漏** —— 两张撒旦卡写了 `replace_deck`，但牌组内容从没落地。

**处理**：从 `official-sv` 复制这 4 张到 `sv1-basic`（卡号保持一致）。

### 4. 新建正式卡池 `sv1.pool.json`

`official-sv1.pool.json` 被回归测试用作**不含卡包**的规则夹具（`CardPoolBuilder.Build(config, new Dictionary<...>())`），不能塞 `enabled_packs` 和 `named_decks`。

因此新建 `game/data/pools/sv1.pool.json`：

```
pool_id: sv1
name: 一代全卡池
enabled_packs: 23 个 sv1-* 包
leader_counters: necromancy_total（含 rules_script）
named_decks: Apocalypse Deck
rules: 沿用 official-sv1 的一代规则
```

实测构建：

```
sv1 卡池构建 Ok=True
  卡片数=3678  计数器=necromancy_total
```

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《花叶之狐》 | `duplicate_hand_additions` 写在触发能力里 | 必须放进 `aura:` 常驻光环 |
| 《禁书库守卫》 | 结晶子卡段里写 `traits:` | 移除（第三次犯） |
| 《齿轮魔法师·里希特》 | `buff ... where (...) +1/+0` | 改「先 select 存槽位再施动」 |

### 2.1 关于 `where (...)` 后接数值

我原以为这是引擎缺陷，但 **`Regress.DawnOfCalamity` 有专项回归**：「DOC 带括号的 where 可紧接攻防数值」—— 引擎已支持。

我保留槽位写法（更清晰），但这不是必需。

---

## 三、语法要点

### 3.1 卡池级计数器 vs 包级声明

| 位置 | 能写什么 |
| --- | --- |
| `pool.json` 的 `leader_counters` | `name` / `min` / `max` / `initial` / `lifecycle` / **`rules_script`** |
| `pack.json` 的 `counters` | 只有 `name` / `name_chs` / `min` / `max`（**无规则**） |

累积规则只能靠卡池。包级声明只能消除「未声明」警告。

### 3.2 牌库瞬念召唤要加 `zone=Deck`

```
turn_start zone=Deck turn=Self if ctr:necromancy_total >= 10:
    invoke_self
```

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 守护 | 19 |
| 突进 | 16 |
| 疾驰 | 14 |
| 爆能强化 | 13 |
| 激奏 | 10 |
| 倒数 | 10 |
| 必杀 | 9 |
| 死灵术 | 7 |
| 复仇 | 7 |
| 结晶 | 6 |
| 狂乱 | 6 |
| 觉醒 | 3 |
| 交战时 | 3 |
| 土之秘术 | 3 |
| 瞬念召唤 | 3 |
| 抉择 | 2 |
| 融合 | 1 |
