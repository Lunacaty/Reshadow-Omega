# RSC（物语重归）· 缺口与错误

主卡 114 · 衍生 47 · 合计 **161** · 编译 **0 失败**

沿用 DOV 的流程：每张卡单独写 `.txt` → 批量跑校验器 → 全通过才组包。

---

## 一、引擎缺口

**本包无未决缺口。**

---

## 二、已修正的复刻错误

| 卡 | 错误 | 修正 |
| --- | --- | --- |
| 《一流厨师》 | `gain_max_life 1` —— 该动作不存在 | 改 `buff self:leader +0/+1` |

### 2.1 关于主战者生命上限

卡面写「使自己主战者生命值的最大值 +1。回复自己的主战者 1 点生命值」。

引擎**没有** `gain_max_life` 动作。实测确认：

```
初始 Life=21 MaxLife=21
打出 buff self:leader +0/+1 + restore 1 life 后
打出后 Life=22 MaxLife=22
```

`buff self:leader +0/+1` 会**同时**抬升 MaxLife 与 Life，符合卡面。

---

## 三、语法要点

### 3.1 融合计数用 `fuse_count` vs `fuse_kinds`

本包 9 张融合卡，两种计数器按卡面语义分开用：

| 卡面措辞 | 用哪个 | 例子 |
| --- | --- | --- |
| 「与这张卡片融合的**张数**」 | `ctr:fuse_count` | 《母之慈爱》《温暖的拥抱》 |
| 「依融合**张数**随机获得 1 种尚未持有的能力」 | `ctr:fuse_kinds` | 《森林之影·拜迪》 |

### 3.2 `on_fuse` 里可带条件

```
fuse: any:board All where base_card_id==900034030
on_fuse:
    if ctr:fuse_count == 1:
        add_to_hand 1 #900341100
    if ctr:fuse_count == 2:
        add_to_hand 1 #900311140
```

### 3.3 「指定 1 个自己的 + 1 个敌方的」用双槽位

《午夜的对谈》：

```
select self:board<Follower> Choose(1) -> $a
select opponent:board<Follower> Choose(1) -> $b
buff $a +1/+0
deal prop:Attack($a) damage to $b
```

---

## 四、本包机制数量

| 机制 | 数量 |
| --- | --- |
| 融合 | 9 |
| 突进 | 16 |
| 守护 | 19 |
| 机械 | 13 |
| 爆能强化 | 12 |
| 倒数 | 8 |
| 疾驰 | 8 |
| 必杀 | 8 |
| 激奏 | 7 |
| 死灵术 | 5 |
| 自然 | 5 |
| 觉醒 | 3 |
| 复仇 | 3 |
| 结晶 | 3 |
| 瞬念召唤 | 3 |
| 狂乱 | 4 |
| 共鸣 | 2 |
