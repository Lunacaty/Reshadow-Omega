# Basic（基本卡）· 全量检查

> 进度：114 / 114（已完成，通过 112 / 错误 2 / 悬置 0）

---

### 100011010 《哥布林》
**PyAST**
```
card 100011010 "哥布林" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=1):
```
**真实效果**
中立随从，1费 1/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100011020 《剑斗士》
**PyAST**
```
card 100011020 "剑斗士" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
中立随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100011030 《流浪的佣兵》
**PyAST**
```
card 100011030 "流浪的佣兵" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
```
**真实效果**
中立随从，3费 3/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100011040 《歌利亚》
**PyAST**
```
card 100011040 "歌利亚" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
```
**真实效果**
中立随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100011050 《天女剑士》
**PyAST**
```
card 100011050 "天女剑士" (Follower, clan=中立, cost=5, atk=2, life=6, rarity=1):
    keywords: [ward]
```
**真实效果**
中立随从，5费 2/6，守护。
**原文描述**
守护
**结论**
通过

---

### 100012010 《命运之泉》
**PyAST**
```
card 100012010 "命运之泉" (Amulet, clan=中立, cost=2, rarity=1):
    turn_start turn=Self:
        buff self:board<Follower> Random(1) +1/+1
```
**真实效果**
中立护符，2费。自己的回合开始时，随机给予1个自己的随从+1/+1。
**原文描述**
自己的回合开始时，给予随机1个自己的随从+1/+1效果。
**结论**
通过

---

### 100031010 《被封印的双子·烈焰》
**PyAST**
```
card 100031010 "被封印的双子·烈焰" (Follower, clan=中立, cost=3, atk=2, life=1, rarity=3):
    strike:
        deal 2 damage to opponent:leader
    turn_start turn=Self:
        merge_board self:board<Follower> All where base_card_id==100031020 into #100031030
```
**真实效果**
中立随从，3费 2/1。攻击时，给予敌方主战者2点伤害。自己的回合开始时，与自己战场上卡号为100031020（被封印的双子·琉璃）的随从合体成为#100031030（烈焰·琉璃）。
**原文描述**
攻击时 给予敌方的主战者2点伤害。 / 自己的回合开始时，与自己战场上的1个被封印的双子·琉璃合体成为烈焰·琉璃。
**结论**
通过

---

### 100031020 《被封印的双子·琉璃》
**PyAST**
```
card 100031020 "被封印的双子·琉璃" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=3):
    strike:
        deal 1 damage to opponent:board<Follower> All
    turn_start turn=Self:
        merge_board self:board<Follower> All where base_card_id==100031010 into #100031030
```
**真实效果**
中立随从，3费 1/2。攻击时，给予敌方全体随从1点伤害。自己的回合开始时，与自己战场上卡号为100031010（被封印的双子·烈焰）的随从合体成为#100031030（烈焰·琉璃）。
**原文描述**
攻击时 给予敌方的随从全体1点伤害。 / 自己的回合开始时，与自己战场上的1个被封印的双子·烈焰合体成为烈焰·琉璃。
**结论**
通过

---

### 100031030 《烈焰·琉璃》
**PyAST**
```
card 100031030 "烈焰·琉璃" (Follower, clan=中立, cost=7, atk=7, life=7, rarity=3, token):
    keywords: [storm]
    strike:
        deal 7 damage to opponent:leader
```
**真实效果**
中立衍生随从，7费 7/7，疾驰。攻击时，给予敌方主战者7点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100111010 《水之妖精》
**PyAST**
```
card 100111010 "水之妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，1费 1/1。谢幕曲：增加1张#900111010（妖精）到手牌中。
**原文描述**
谢幕曲 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 100111020 《妖精语森林使者》
**PyAST**
```
card 100111020 "妖精语森林使者" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
精灵随从，2费 1/1。入场曲：增加2张#900111010（妖精）到手牌中。
**原文描述**
入场曲 增加2张妖精卡片到手牌中。
**结论**
通过

---

### 100111030 《巨狼》
**PyAST**
```
card 100111030 "巨狼" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    on_enter on(self:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
精灵随从，4费 3/4。每当自己的其他随从进入战场时，自身获得+1/+0。
**原文描述**
每当自己的其他随从进入战场时，获得+1/+0效果。
**结论**
通过

---

### 100111040 《精灵守卫》
**PyAST**
```
card 100111040 "精灵守卫" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
精灵随从，2费 1/3。入场曲：如果本回合已使用卡牌数（含本卡）≥3，则自身获得+1/+1与守护。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+1/+1与守护 效果。
**结论**
通过

---

### 100111050 《树精》
**PyAST**
```
card 100111050 "树精" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +2/+2
```
**真实效果**
精灵随从，5费 4/4。入场曲：如果本回合已使用卡牌数（含本卡）≥3，则自身获得+2/+2。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+2/+2效果。
**结论**
通过

---

### 100111060 《黑暗精灵·芙蕾》
**PyAST**
```
card 100111060 "黑暗精灵·芙蕾" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    strike:
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，3费 2/3。攻击时，增加1张#900111010（妖精）到手牌中。
**原文描述**
攻击时 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 100111070 《精灵驱逐者》
**PyAST**
```
card 100111070 "精灵驱逐者" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=1):
    fanfare:
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，6费 4/5。入场曲：随机给予1个敌方随从1点伤害，此行动进行2次。
**原文描述**
入场曲 给予随机1个敌方的随从1点伤害。此行动将进行2次。
**结论**
通过

---

### 100114010 《森林的反扑》
**PyAST**
```
card 100114010 "森林的反扑" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        add_to_hand 1 #900111010
```
**真实效果**
精灵法术，2费。指定1个敌方随从，给予2点伤害，并增加1张#900111010（妖精）到手牌中。
**原文描述**
给予1个敌方的随从2点伤害， / 并增加1张妖精卡片到手牌中。
**结论**
通过

---

### 100121010 《伟大的药剂师》
**PyAST**
```
card 100121010 "伟大的药剂师" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+1
```
**真实效果**
精灵随从，6费 5/5。入场曲：如果本回合已使用卡牌数（含本卡）≥3，则给予自己全体随从+1/+1。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予自己的随从全体 / +1/+1效果。
**结论**
通过

---

### 100121020 《金属精灵法师》
**PyAST**
```
card 100121020 "金属精灵法师" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，2费 2/1。入场曲：如果本回合已使用卡牌数（含本卡）≥3，则随机给予1个敌方随从2点伤害。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予1个敌方的随从2点伤害。
**结论**
错误：原文为「给予1个敌方的随从2点伤害」（手选指定目标），PyAST 写成了 Random(1)（随机目标）。

---

### 100121030 《玫瑰花园守卫者》
**PyAST**
```
card 100121030 "玫瑰花园守卫者" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=2):
```
**真实效果**
精灵随从，4费 4/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100211010 《迅捷的剑士》
**PyAST**
```
card 100211010 "迅捷的剑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
```
**真实效果**
皇室护卫随从，1费 1/1，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 100211020 《背水一战的骑士》
**PyAST**
```
card 100211020 "背水一战的骑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900211010
```
**真实效果**
皇室护卫随从，2费 1/1。入场曲：召唤1个#900211010（骑士）到战场上。
**原文描述**
入场曲 召唤1个骑士到战场上。
**结论**
通过

---

### 100211030 《凯旋的骑士》
**PyAST**
```
card 100211030 "凯旋的骑士" (Follower, clan=皇室护卫, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900211020
```
**真实效果**
皇室护卫随从，3费 1/2。入场曲：召唤1个#900211020（重装骑士）到战场上。
**原文描述**
入场曲 召唤1个重装骑士到战场上。
**结论**
通过

---

### 100211040 《白银将军》
**PyAST**
```
card 100211040 "白银将军" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +2/+0
```
**真实效果**
皇室护卫随从，4费 3/3。入场曲：指定1个自己的士兵随从，给予+2/+0。
**原文描述**
入场曲 给予1个自己的士兵随从+2/+0效果。
**结论**
通过

---

### 100211050 《忍者大师》
**PyAST**
```
card 100211050 "忍者大师" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=1):
    keywords: [ambush]
```
**真实效果**
皇室护卫随从，5费 4/4，潜行。
**原文描述**
潜行
**结论**
通过

---

### 100211060 《女忍者学徒》
**PyAST**
```
card 100211060 "女忍者学徒" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [ambush]
```
**真实效果**
皇室护卫随从，2费 2/1，潜行。
**原文描述**
潜行
**结论**
通过

---

### 100214010 《疾风怒涛》
**PyAST**
```
card 100214010 "疾风怒涛" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All) damage to $selected
```
**真实效果**
皇室护卫法术，1费。指定1个敌方随从，给予等同于自己场上随从数量的伤害。
**原文描述**
给予1个敌方的随从与「自己战场上的随从数」等量的伤害。
**结论**
通过

---

### 100214020 《武装强化》
**PyAST**
```
card 100214020 "武装强化" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        if ctr:rally >= 10:
            buff $selected +4/+4
        else:
            buff $selected +2/+2
```
**真实效果**
皇室护卫法术，3费。指定1个自己的随从，若协作≥10则给予+4/+4，否则给予+2/+2。
**原文描述**
给予1个自己的随从+2/+2效果。 / 协作 10； 改为+4/+4。
**结论**
通过

---

### 100221010 《华丽的花园剑士》
**PyAST**
```
card 100221010 "华丽的花园剑士" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
皇室护卫随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100221020 《睿智指挥官》
**PyAST**
```
card 100221020 "睿智指挥官" (Follower, clan=皇室护卫, cost=6, atk=4, life=6, rarity=2):
    fanfare:
        buff self:board<Follower> other All +1/+1
```
**真实效果**
皇室护卫随从，6费 4/6。入场曲：给予自己的其他全体随从+1/+1。
**原文描述**
入场曲 给予自己的其他随从全体+1/+1效果。
**结论**
通过

---

### 100222010 《皇家御用战旗》
**PyAST**
```
card 100222010 "皇家御用战旗" (Amulet, clan=皇室护卫, cost=4, rarity=2):
    fanfare:
        buff self:board<Follower> All where has trait 士兵 +1/+0
    on_enter on(self:board<Follower> All where has trait 士兵):
        buff $trigger +1/+0
```
**真实效果**
皇室护卫护符，4费。入场曲：给予自己的士兵随从全体+1/+0。每当士兵随从进入自己的战场时，给予该随从+1/+0。
**原文描述**
入场曲 给予自己的士兵随从全体+1/+0效果。 / 每当士兵随从进入自己的战场时，给予该随从+1/+0效果。
**结论**
通过

---

### 100311010 《新星魔术师·萨米》
**PyAST**
```
card 100311010 "新星魔术师·萨米" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        draw 1
        draw 1 [owner=Opponent]
```
**真实效果**
巫师随从，2费 2/2。入场曲：自己与敌方各抽取1张卡牌。
**原文描述**
入场曲 自己与敌方各抽取1张卡片。
**结论**
通过

---

### 100314010 《智慧之光》
**PyAST**
```
card 100314010 "智慧之光" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        draw 1
```
**真实效果**
巫师法术，1费。抽取1张卡牌。
**原文描述**
抽取1张卡片。
**结论**
通过

---

### 100314020 《魔导飞弹》
**PyAST**
```
card 100314020 "魔导飞弹" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
        draw 1
```
**真实效果**
巫师法术，2费。指定敌方主战者或1个敌方随从，给予1点伤害，并抽取1张卡牌。
**原文描述**
给予敌方的主战者或1个敌方的随从1点伤害。 / 抽取1张卡片。
**结论**
通过

---

### 100314030 《巨像炼成术》
**PyAST**
```
card 100314030 "巨像炼成术" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        summon 1 #900311020
```
**真实效果**
巫师法术，2费。召唤1个#900311020（泥尘巨像）到战场上。
**原文描述**
召唤1个泥尘巨像到战场上。
**结论**
通过

---

### 100314040 《疾风喷射》
**PyAST**
```
card 100314040 "疾风喷射" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 1 + ctr:spellboost damage to $selected
```
**真实效果**
巫师法术，2费。指定1个敌方随从，给予（1+魔力增幅次数）点伤害。
**原文描述**
给予1个敌方的随从点伤害 。 / 魔力增幅 +1点伤害
**结论**
通过

---

### 100314050 《雪人召唤术》
**PyAST**
```
card 100314050 "雪人召唤术" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        repeat 1 + ctr:spellboost times:
            summon 1 #900311010
```
**真实效果**
巫师法术，3费。召唤（1+魔力增幅次数）个#900311010（雪人）到战场上。
**原文描述**
召唤 个 雪人 到战场上。 / 魔力增幅 +1个
**结论**
通过

---

### 100314060 《二重炼成术》
**PyAST**
```
card 100314060 "二重炼成术" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        summon 2 #900311020
```
**真实效果**
巫师法术，4费。召唤2个#900311020（泥尘巨像）到战场上。
**原文描述**
召唤2个泥尘巨像到战场上。
**结论**
通过

---

### 100314070 《火炎粉碎术》
**PyAST**
```
card 100314070 "火炎粉碎术" (Spell, clan=巫师, cost=8, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
巫师法术，8费。魔力增幅时费用-1。使用时指定1个敌方随从并破坏。
**原文描述**
破坏1个敌方的随从。 / 魔力增幅 消费-1
**结论**
通过

---

### 100321010 《魔炎毁灭者》
**PyAST**
```
card 100321010 "魔炎毁灭者" (Follower, clan=巫师, cost=10, atk=7, life=7, rarity=2):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
巫师随从，10费 7/7。魔力增幅时费用-1。
**原文描述**
魔力增幅 消费-1
**结论**
通过

---

### 100321020 《恶魔炎术师》
**PyAST**
```
card 100321020 "恶魔炎术师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
巫师随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100321030 《雷光射手》
**PyAST**
```
card 100321030 "雷光射手" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 + ctr:spellboost damage to $selected
```
**真实效果**
巫师随从，5费 3/3。入场曲：指定1个敌方随从，给予（1+魔力增幅次数）点伤害。
**原文描述**
入场曲 给予1个敌方的随从点伤害 。 / 魔力增幅 +1点伤害
**结论**
通过

---

### 100411010 《龙骑兵》
**PyAST**
```
card 100411010 "龙骑兵" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    aura:
        if overflow:
            buff $self +2/+0
```
**真实效果**
龙族随从，2费 2/2。常驻光环：如果觉醒状态已发动，自身获得+2/+0。
**原文描述**
如果觉醒 状态已发动，则会获得+2/+0效果。
**结论**
通过

---

### 100411020 《灾祸之龙》
**PyAST**
```
card 100411020 "灾祸之龙" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=1):
    strike:
        buff $self +2/+0 [dur=ThisTurn]
```
**真实效果**
龙族随从，5费 4/5。攻击时，到回合结束为止自身获得+2/+0。
**原文描述**
攻击时 到回合结束为止，获得+2/+0效果。
**结论**
通过

---

### 100411030 《尸腐龙》
**PyAST**
```
card 100411030 "尸腐龙" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=1):
```
**真实效果**
龙族随从，4费 4/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100411040 《龙骑士守护者》
**PyAST**
```
card 100411040 "龙骑士守护者" (Follower, clan=龙, cost=6, atk=5, life=6, rarity=1):
    aura:
        if overflow:
            grant_keyword ward to $self
```
**真实效果**
龙族随从，6费 5/6。常驻光环：如果觉醒状态已发动，自身获得守护。
**原文描述**
如果觉醒 状态已发动，则会获得守护 效果。
**结论**
通过

---

### 100411050 《远古飞龙》
**PyAST**
```
card 100411050 "远古飞龙" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    aura:
        if overflow:
            grant_keyword ward to $self
```
**真实效果**
龙族随从，3费 2/3。常驻光环：如果觉醒状态已发动，自身获得守护。
**原文描述**
如果觉醒 状态已发动，则会获得守护 效果。
**结论**
通过

---

### 100414010 《龙之启示》
**PyAST**
```
card 100414010 "龙之启示" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        if overflow:
            gain_max_pp 1
            draw 1
        else:
            gain_max_pp 1
```
**真实效果**
龙族法术，2费。使自己的PP最大值+1；如果使用时觉醒状态已发动，额外抽取1张卡牌。
**原文描述**
使自己的PP最大值+1。 / 如果使用这张卡片时觉醒 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 100414020 《炽热吐息》
**PyAST**
```
card 100414020 "炽热吐息" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
龙族法术，1费。指定1个敌方随从，给予2点伤害。
**原文描述**
给予1个敌方的随从2点伤害。
**结论**
通过

---

### 100414030 《龙之怒》
**PyAST**
```
card 100414030 "龙之怒" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
龙族法术，4费。指定1个敌方随从，给予6点伤害。
**原文描述**
给予1个敌方的随从6点伤害。
**结论**
通过

---

### 100421010 《龙族勇士》
**PyAST**
```
card 100421010 "龙族勇士" (Follower, clan=龙, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
龙族随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100421020 《恐惧龙兽》
**PyAST**
```
card 100421020 "恐惧龙兽" (Follower, clan=龙, cost=7, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
龙族随从，7费 4/4。入场曲：指定1个敌方随从，给予4点伤害。
**原文描述**
入场曲 给予1个敌方的随从4点伤害。
**结论**
通过

---

### 100424010 《灼热风暴》
**PyAST**
```
card 100424010 "灼热风暴" (Spell, clan=龙, cost=7, rarity=2):
    on_play:
        deal 4 damage to any:board<Follower> All
```
**真实效果**
龙族法术，7费。给予双方全体随从4点伤害。
**原文描述**
给予双方的随从全体4点伤害。
**结论**
通过

---

### 100511010 《尸魂战士》
**PyAST**
```
card 100511010 "尸魂战士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        gain_shadows 1
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：自己的墓场+1。
**原文描述**
入场曲 自己的墓场+1。
**结论**
通过

---

### 100511020 《幽魂》
**PyAST**
```
card 100511020 "幽魂" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    keywords: [bane]
```
**真实效果**
死灵术士随从，2费 2/1，必杀。
**原文描述**
必杀
**结论**
通过

---

### 100511030 《见习死灵法师》
**PyAST**
```
card 100511030 "见习死灵法师" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    fanfare [necromancy(4)]:
        summon 1 #900511030
```
**真实效果**
死灵术士随从，3费 2/3。入场曲（死灵术 4）：召唤1个#900511030（僵尸）到战场上。
**原文描述**
入场曲 死灵术 4； 召唤1个僵尸到战场上。
**结论**
通过

---

### 100511040 《腐朽的骷髅兵》
**PyAST**
```
card 100511040 "腐朽的骷髅兵" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        gain_shadows 2
```
**真实效果**
死灵术士随从，4费 4/3。入场曲：自己的墓场+2。
**原文描述**
入场曲 自己的墓场+2。
**结论**
通过

---

### 100511050 《唤尸掘墓人》
**PyAST**
```
card 100511050 "唤尸掘墓人" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=1):
    last_words:
        summon 1 #900511030
```
**真实效果**
死灵术士随从，5费 3/3。谢幕曲：召唤1个#900511030（僵尸）到战场上。
**原文描述**
谢幕曲 召唤1个僵尸到战场上。
**结论**
通过

---

### 100511060 《死灵骑士》
**PyAST**
```
card 100511060 "死灵骑士" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=1):
    keywords: [ward]
    last_words:
        grant_keyword ward to self:board<Follower> Random(1)
```
**真实效果**
死灵术士随从，6费 5/5，守护。谢幕曲：随机给予1个自己的随从守护。
**原文描述**
守护  / 谢幕曲 给予随机1个自己的随从守护 效果。
**结论**
通过

---

### 100514010 《不灭的怨念》
**PyAST**
```
card 100514010 "不灭的怨念" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:shadow >= 2:
            pay shadow(2):
                deal 5 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
死灵术士法术，2费。指定1个敌方随从；若墓场≥2则消费2墓场给予5点伤害，否则给予3点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 死灵术 2； 原本的3点伤害转变为5点伤害。
**结论**
通过

---

### 100514020 《来自深渊的诱惑》
**PyAST**
```
card 100514020 "来自深渊的诱惑" (Spell, clan=死灵术士, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        pay shadow(4):
            summon 1 #900511040
```
**真实效果**
死灵术士法术，4费。指定1个敌方随从并破坏；死灵术 4：召唤1个#900511040（巫妖）到战场上。
**原文描述**
破坏1个敌方的随从。 / 死灵术 4； 召唤1个巫妖到战场上。
**结论**
通过

---

### 100521010 《爱捣蛋的死灵法师》
**PyAST**
```
card 100521010 "爱捣蛋的死灵法师" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
```
**真实效果**
死灵术士随从，4费 4/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100521020 《地狱献祭者》
**PyAST**
```
card 100521020 "地狱献祭者" (Follower, clan=死灵术士, cost=4, atk=1, life=1, rarity=2):
    last_words:
        summon 1 #900511040
```
**真实效果**
死灵术士随从，4费 1/1。谢幕曲：召唤1个#900511040（巫妖）到战场上。
**原文描述**
谢幕曲 召唤1个巫妖到战场上。
**结论**
通过

---

### 100521030 《不死之王》
**PyAST**
```
card 100521030 "不死之王" (Follower, clan=死灵术士, cost=7, atk=4, life=4, rarity=2):
    last_words:
        summon 2 #900511030
```
**真实效果**
死灵术士随从，7费 4/4。谢幕曲：召唤2个#900511030（僵尸）到战场上。
**原文描述**
谢幕曲 召唤2个僵尸到战场上。
**结论**
通过

---

### 100611010 《梦魔》
**PyAST**
```
card 100611010 "梦魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：如果复仇状态已发动，自身获得+2/+0。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+2/+0效果。
**结论**
通过

---

### 100611020 《魅惑的吸血鬼》
**PyAST**
```
card 100611020 "魅惑的吸血鬼" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    keywords: [drain]
```
**真实效果**
吸血鬼随从，2费 1/3，吸血。
**原文描述**
吸血
**结论**
通过

---

### 100611030 《疯狂的刽子手》
**PyAST**
```
card 100611030 "疯狂的刽子手" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，3费 3/3。入场曲：给予自己的主战者2点伤害。
**原文描述**
入场曲 给予自己的主战者2点伤害。
**结论**
通过

---

### 100611040 《恶魔追猎者》
**PyAST**
```
card 100611040 "恶魔追猎者" (Follower, clan=吸血鬼, cost=6, atk=3, life=6, rarity=1):
    keywords: [storm]
```
**真实效果**
吸血鬼随从，6费 3/6，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 100611050 《暗魔女将》
**PyAST**
```
card 100611050 "暗魔女将" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
```
**真实效果**
吸血鬼随从，4费 4/3。入场曲：如果复仇状态已发动，自身获得疾驰。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 100614010 《血之契约》
**PyAST**
```
card 100614010 "血之契约" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        deal 2 damage to self:leader
        draw 2
```
**真实效果**
吸血鬼法术，2费。给予自己的主战者2点伤害，并抽取2张卡牌。
**原文描述**
给予自己的主战者2点伤害， / 并抽取2张卡片。
**结论**
通过

---

### 100614020 《利爪的一击》
**PyAST**
```
card 100614020 "利爪的一击" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        deal 2 damage to self:leader
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
吸血鬼法术，2费。给予自己的主战者2点伤害，并指定敌方主战者或1个敌方随从，给予3点伤害。
**原文描述**
给予自己的主战者2点伤害， / 并给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 100614030 《血红净化》
**PyAST**
```
card 100614030 "血红净化" (Spell, clan=吸血鬼, cost=4, rarity=1):
    on_play:
        deal 2 damage to self:leader
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
吸血鬼法术，4费。给予自己的主战者2点伤害，并指定1个敌方随从破坏。
**原文描述**
给予自己的主战者2点伤害， / 并破坏1个敌方的随从。
**结论**
通过

---

### 100621010 《深渊巨兽》
**PyAST**
```
card 100621010 "深渊巨兽" (Follower, clan=吸血鬼, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
```
**真实效果**
吸血鬼随从，7费 5/6。入场曲：如果复仇状态已发动，指定1个敌方随从给予5点伤害。
**原文描述**
入场曲 如果复仇 状态已发动，给予1个敌方的随从5点伤害。
**结论**
通过

---

### 100621020 《血祭侵略者》
**PyAST**
```
card 100621020 "血祭侵略者" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
吸血鬼随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100624010 《恶魔暴风》
**PyAST**
```
card 100624010 "恶魔暴风" (Spell, clan=吸血鬼, cost=6, rarity=2):
    on_play:
        deal 3 damage to any:board<Follower> All
        deal 3 damage to self:leader
        deal 3 damage to opponent:leader
```
**真实效果**
吸血鬼法术，6费。给予双方全体随从及双方主战者各3点伤害。
**原文描述**
给予双方的主战者及随从全体3点伤害。
**结论**
通过

---

### 100711010 《蛇神女祭司》
**PyAST**
```
card 100711010 "蛇神女祭司" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
```
**真实效果**
主教随从，2费 1/3，守护。
**原文描述**
守护
**结论**
通过

---

### 100711020 《伟大的女修士》
**PyAST**
```
card 100711020 "伟大的女修士" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        select self:board<Follower> +leader Choose(1)
        restore 5 life to $selected
```
**真实效果**
主教随从，7费 5/5。入场曲：指定自己的主战者或1个自己的随从，回复5点生命值。
**原文描述**
入场曲 回复自己的主战者或1个自己的随从5点生命值。
**结论**
通过

---

### 100713010 《咏唱：圣兽之誓》
**PyAST**
```
card 100713010 "咏唱：圣兽之誓" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900711020
```
**真实效果**
主教护符，2费。倒数 2。谢幕曲：召唤1个#900711020（圣炎猛虎）到战场上。
**原文描述**
倒数 2 / 谢幕曲 召唤1只圣炎猛虎到战场上。
**结论**
通过

---

### 100713020 《咏唱：召唤天马》
**PyAST**
```
card 100713020 "咏唱：召唤天马" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(4)
    last_words:
        summon 1 #900711030
```
**真实效果**
主教护符，1费。倒数 4。谢幕曲：召唤1个#900711030（贝卡萨斯）到战场上。
**原文描述**
倒数 4 / 谢幕曲 召唤1只贝卡萨斯到战场上。
**结论**
通过

---

### 100713030 《咏唱：白龙降临》
**PyAST**
```
card 100713030 "咏唱：白龙降临" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(3)
    last_words:
        summon 1 #900711050
```
**真实效果**
主教护符，3费。倒数 3。谢幕曲：召唤1个#900711050（圣翼的白龙）到战场上。
**原文描述**
倒数 3 / 谢幕曲 召唤1只圣翼的白龙到战场上。
**结论**
通过

---

### 100714010 《崇高的教义》
**PyAST**
```
card 100714010 "崇高的教义" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 2
        draw 1
```
**真实效果**
主教法术，2费。指定1个自己的护符，使其倒数减少2回合，并抽取1张卡牌。
**原文描述**
使1个自己的护符减少2回合倒数 ，并抽取1张卡片。
**结论**
通过

---

### 100714020 《漆黑法典》
**PyAST**
```
card 100714020 "漆黑法典" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
主教法术，2费。指定1个生命值为3以下的敌方随从，使其消失。
**原文描述**
使1个生命值为3以下的敌方随从消失。
**结论**
通过

---

### 100714030 《破邪圣光》
**PyAST**
```
card 100714030 "破邪圣光" (Spell, clan=主教, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        restore prop:Life($selected) life to self:leader
```
**真实效果**
主教法术，5费。指定1个敌方随从使其消失，并回复自己主战者等同于该随从生命值的生命值。
**原文描述**
使1个敌方的随从消失。 / 恢复自己的主战者与「该随从生命值」等量的生命值。
**结论**
通过

---

### 100721010 《高阶牧师》
**PyAST**
```
card 100721010 "高阶牧师" (Follower, clan=主教, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
主教随从，5费 3/4。入场曲：使自己的护符全体减少1回合倒数。
**原文描述**
入场曲 使自己的护符全部减少1回合倒数 。
**结论**
通过

---

### 100721020 《持矛锤的僧侣》
**PyAST**
```
card 100721020 "持矛锤的僧侣" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
主教随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100723010 《咏唱：双生之炎》
**PyAST**
```
card 100723010 "咏唱：双生之炎" (Amulet, clan=主教, cost=5, rarity=1):
    countdown(2)
    last_words:
        summon 2 #900711020
```
**真实效果**
主教护符，5费。倒数 2。谢幕曲：召唤2个#900711020（圣炎猛虎）到战场上。
**原文描述**
倒数 2 / 谢幕曲 召唤2只圣炎猛虎到战场上。
**结论**
通过

---

### 100811010 《玩具士兵》
**PyAST**
```
card 100811010 "玩具士兵" (Follower, clan=复仇者, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
```
**真实效果**
复仇者随从，3费 2/1。入场曲：增加1张#900811050（悬丝傀儡）到手牌中。
**原文描述**
入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 100811020 《操偶师》
**PyAST**
```
card 100811020 "操偶师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
复仇者随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100811030 《机偶骑士》
**PyAST**
```
card 100811030 "机偶骑士" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811050
```
**真实效果**
复仇者随从，3费 3/2。谢幕曲：增加1张#900811050（悬丝傀儡）到手牌中。
**原文描述**
谢幕曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 100811040 《钢铁拳斗士》
**PyAST**
```
card 100811040 "钢铁拳斗士" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        spawn 2 #900811040 to Deck
```
**真实效果**
复仇者随从，4费 4/3。入场曲：增加2张#900811040（绚烂的创造物）到牌堆中。
**原文描述**
入场曲 增加2张绚烂的创造物卡片到牌堆中。
**结论**
通过

---

### 100811050 《黑铁士兵》
**PyAST**
```
card 100811050 "黑铁士兵" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 创造物
```
**真实效果**
复仇者随从，6费 5/6。入场曲：随机将1张带有「创造物」特征的随从卡从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张创造物卡片，由自己的牌堆抽取到手牌中。
**结论**
错误：原文为「创造物卡片」（应为 `self:deck<Card>`），PyAST 写成了 `self:deck<Follower>`（仅限随从）。

---

### 100811060 《机械女仆》
**PyAST**
```
card 100811060 "机械女仆" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
```
**真实效果**
复仇者随从，2费 2/2。入场曲：如果共鸣状态已发动（牌堆数为偶数），自身获得突进。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得突进 效果。
**结论**
通过

---

### 100811070 《魔铁狂狮》
**PyAST**
```
card 100811070 "魔铁狂狮" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spawn 2 #900811030 to Deck
```
**真实效果**
复仇者随从，2费 2/2。入场曲：增加2张#900811030（解析的创造物）到牌堆中。
**原文描述**
入场曲 增加2张解析的创造物卡片到牌堆中。
**结论**
通过

---

### 100814010 《次元断》
**PyAST**
```
card 100814010 "次元断" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if prop:DeckCount % 2 == 0:
            deal 5 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
复仇者法术，2费。指定1个敌方随从；如果共鸣状态已发动（牌堆数为偶数）则给予5点伤害，否则给予3点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 如果共鸣 状态已发动，则会由原本的3点伤害转变为5点伤害。
**结论**
通过

---

### 100821010 《魔钢傀儡》
**PyAST**
```
card 100821010 "魔钢傀儡" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
复仇者随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100821020 《白黑双翼·涅克丝》
**PyAST**
```
card 100821020 "白黑双翼·涅克丝" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
复仇者随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 100824010 《人偶师的线》
**PyAST**
```
card 100824010 "人偶师的线" (Spell, clan=复仇者, cost=4, rarity=2):
    on_play:
        add_to_hand 3 #900811050
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
复仇者法术，4费。增加3张#900811050（悬丝傀儡）到手牌中，并给予敌方全体随从1点伤害。
**原文描述**
增加3张悬丝傀儡卡片到手牌中。 / 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
精灵衍生随从，1费 1/1，特征：妖精，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211010 《骑士》
**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/1，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211020 《重装骑士》
**PyAST**
```
card 900211020 "重装骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/2，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311010 《雪人》
**PyAST**
```
card 900311010 "雪人" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
巫师衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311020 《泥尘巨像》
**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生随从，2费 2/2，特征：巨像，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511030 《僵尸》
**PyAST**
```
card 900511030 "僵尸" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511040 《巫妖》
**PyAST**
```
card 900511040 "巫妖" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711020 《圣炎猛虎》
**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
主教衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711030 《贝卡萨斯》
**PyAST**
```
card 900711030 "贝卡萨斯" (Follower, clan=主教, cost=5, atk=5, life=3, rarity=1, token):
```
**真实效果**
主教衍生随从，5费 5/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711050 《圣翼的白龙》
**PyAST**
```
card 900711050 "圣翼的白龙" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
主教衍生随从，6费 6/6，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811030 《解析的创造物》
**PyAST**
```
card 900811030 "解析的创造物" (Follower, clan=复仇者, cost=1, atk=2, life=1, rarity=1, token):
    traits: [创造物]
    last_words:
        draw 1
```
**真实效果**
复仇者衍生随从，1费 2/1，特征：创造物。谢幕曲：抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811040 《绚烂的创造物》
**PyAST**
```
card 900811040 "绚烂的创造物" (Follower, clan=复仇者, cost=5, atk=4, life=3, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
复仇者衍生随从，5费 4/3，特征：创造物，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811050 《悬丝傀儡》
**PyAST**
```
card 900811050 "悬丝傀儡" (Follower, clan=复仇者, cost=0, atk=1, life=1, rarity=1, token):
    traits: [人偶]
    keywords: [rush]
```
**真实效果**
复仇者衍生随从，0费 1/1，特征：人偶，突进。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 90004110 《沉默的魔将》
**PyAST**
```
card 90004110 "沉默的魔将" (Follower, clan=中立, cost=6, atk=10, life=10, rarity=4, token):
    keywords: [storm]
```
**真实效果**
中立衍生随从（天启牌组），6费 10/10，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 90004120 《深渊之主的仆从》
**PyAST**
```
card 90004120 "深渊之主的仆从" (Follower, clan=中立, cost=1, atk=13, life=13, rarity=4, token):
```
**真实效果**
中立衍生随从（天启牌组），1费 13/13，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 90004130 《边狱的邪祟》
**PyAST**
```
card 90004130 "边狱的邪祟" (Follower, clan=中立, cost=5, atk=9, life=6, rarity=4, token):
    fanfare:
        select opponent:board<Follower> Choose(2)
        deal 6 damage to $selected
        deal 6 damage to opponent:leader
```
**真实效果**
中立衍生随从（天启牌组），5费 9/6。入场曲：指定2个敌方随从各给予6点伤害，并给予敌方主战者6点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 90004310 《阿斯塔罗特的宣判》
**PyAST**
```
card 90004310 "阿斯塔罗特的宣判" (Spell, clan=中立, cost=10, rarity=4, token):
    on_play:
        set_stats opponent:leader to _/1
```
**真实效果**
中立衍生法术（天启牌组），10费。将敌方主战者的生命值转变为1。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
