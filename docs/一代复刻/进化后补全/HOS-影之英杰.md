# 影之英杰（HOS） · 进化后效果补全与审阅

> 进度：79 / 79（通过 78 / 错误 1 / 悬置 0）

---

### 132011020 《勒比卢的恶党》
**PyAST**
```
card 132011020 "勒比卢的恶党" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #900012020
```
**真实效果**
进化后身材为标准 3/3；保留突进与谢幕曲（增加 1 张顺从的骏马 `#900012020` 到手牌中）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 132041010 《因果抵抗者·艾琳奈》
**PyAST**
```
card 132041010 "因果抵抗者·艾琳奈" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        select self:hand<Card> Choose(1) where not has clan 中立 -> $t
        counter CLAN on $self = 0
        if has clan 精灵($t):
            add_to_hand 1 #121141030
        if has clan 皇室护卫($t):
            add_to_hand 1 #121241030
        if has clan 巫师($t):
            add_to_hand 1 #121341030
        if has clan 龙($t):
            add_to_hand 1 #121441030
        if has clan 死灵术士($t):
            add_to_hand 1 #121541030
        if has clan 吸血鬼($t):
            add_to_hand 1 #121641030
        if has clan 主教($t):
            add_to_hand 1 #121741030
        if has clan 复仇者($t):
            add_to_hand 1 #121841030
        discard $t
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
        if ctr:max_pp@self == 10 and ctr:max_pp@opp == 10:
            deal 10 damage to opponent:leader
```
**真实效果**
进化后身材为标准 3/3；进化时选择 1 个生命值为 3 以下的敌方随从使其消失，若自己与敌方的能量点最大值均为 10，则给予敌方主战者 10 点伤害。
**原文描述**
进化后 3/3：进化时 使1个生命值为3以下的敌方随从消失。如果自己与敌方的能量点最大值为10，则会给予敌方的主战者10点伤害。
**结论**
通过

---

### 132111020 《绿叶精灵》
**PyAST**
```
card 132111020 "绿叶精灵" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+0
            grant_keyword rush to $self
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132211020 《突刺狐枪兵》
**PyAST**
```
card 132211020 "突刺狐枪兵" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 3/3；保留疾驰与谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 132211030 《无晓的战士》
**PyAST**
```
card 132211030 "无晓的战士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #132211030
```
**真实效果**
进化后身材为标准 3/3；保留潜行（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132241010 《洁萝露尔》
**PyAST**
```
card 132241010 "洁萝露尔" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, evolved_attack=1, evolved_life=3, rarity=4):
    keywords: [bane]
    on_evolve on(self:board<Follower> other All):
        evolve $self
    strike if $self is Evolved:
        if ctr:evolve_count >= 5:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
```
**真实效果**
进化后身材为非标准 1/3（已标注 `evolved_attack=1, evolved_life=3`）；保留必杀；进化后攻击时，若本局对战中自己随从进化的次数为 5 次以上，则给予自己的主战者与自身「使下一次受到的伤害转变为 0」效果。
**原文描述**
进化后 1/3：毁灭 
攻击时 如果「这场对战中，自己的随从进化的次数」为5次以上，则会给予自己的主战者与这个随从「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 132311010 《增速巫师》
**PyAST**
```
card 132311010 "增速巫师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            buff $self +2/+0 [dur=ThisTurn]
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 3/3；保留突进与谢幕曲（增加 1 张修缮复原 `#900011040` 到手牌中）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132341030 《疾速巩固者·麦哲》
**PyAST**
```
card 132341030 "疾速巩固者·麦哲" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if ctr:spellboost >= 5:
            add_to_hand 2 #900344040
        else:
            add_to_hand 1 #900344040
    evolve:
        reduce_cost self:hand<Card> All where base_card_id==900344040 by 1
```
**真实效果**
进化后身材为标准 3/4；进化时使自己手牌中全部的加速的信念（`#900344040`）费用-1。
**原文描述**
进化后 3/4：进化时 使全部自己手牌中的加速的信念费用-1。
**结论**
通过

---

### 132411030 《激进派的伺探者》
**PyAST**
```
card 132411030 "激进派的伺探者" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            restore 2 life to self:leader
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132511030 《圆梦骸骨》
**PyAST**
```
card 132511030 "圆梦骸骨" (Follower, clan=死灵术士, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        pay shadow(4):
            add_to_hand 1 #900012020
            set_cost self:hand<Card> All where base_card_id==900041470 to 0
    last_words:
        deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 3/4；保留谢幕曲（给予敌方的主战者 1 点伤害）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132611010 《钢铁夜蝠》
**PyAST**
```
card 132611010 "钢铁夜蝠" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, evolved_attack=2, evolved_life=2, rarity=2):
    on_healed turn=Self on(self:leader):
        evolve $self
    last_words:
        add_to_hand 1 #900011050
```
**真实效果**
进化后身材为非标准 2/2（已标注 `evolved_attack=2, evolved_life=2`）；保留进化前能力（自己的回合中主战者回复生命值时使自身进化；谢幕曲增加 1 张生产器械 `#900011050` 到手牌中）。
**原文描述**
进化后 2/2：与进化前能力相同。
**结论**
通过

---

### 132611020 《兵器调教师》
**PyAST**
```
card 132611020 "兵器调教师" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=1):
    on_enter on(self:board<Follower> All where prop:BaseLife == 1):
        grant_keyword rush to $trigger
        deal 1 damage to self:leader
    fanfare:
        add_to_hand 1 #900611020
        deal 1 damage to self:leader
```
**真实效果**
进化后身材为标准 3/4；保留进化前常驻能力（每当原始生命值为 1 的随从进入自己战场时给予其突进并给予自己主战者 1 点伤害）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132841030 《行进虚无·依璐凯诺》
**PyAST**
```
card 132841030 "行进虚无·依璐凯诺" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:rally >= 20:
            add_to_hand 1 #900844040
            banish $self
    last_words:
        add_to_hand 1 #132841030
    evolve:
        debuff opponent:board<Follower> All -1/-1
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲（增加 1 张《行进虚无·依璐凯诺》到手牌中）；进化时给予敌方的随从全体 -1/-1 效果。
**原文描述**
进化后 3/3：进化时 给予敌方的随从全体-1/-1效果。
谢幕曲 增加1张行进虚无·依璐凯诺卡牌到手牌中。
**结论**
通过

---

### 132011010 《机板骑手》
**PyAST**
```
card 132011010 "机板骑手" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 机械
    evolve:
        if count(self:hand<Card> All where has trait 机械) >= 3:
            restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 4/3；进化时若自己手牌中的机械卡张数为 3 张以上，则回复自己的主战者 3 点生命值。
**原文描述**
进化后 4/3：进化时 如果自己手牌中的机械卡张数为3张以上，则会回复自己的主战者3点生命值。
**结论**
通过

---

### 132031010 《荒野旅人》
**PyAST**
```
card 132031010 "荒野旅人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #107011030
    evolve:
        summon 1 #107011030
        counter pp by 1
```
**真实效果**
进化后身材为标准 4/4；进化时召唤 1 个那塔拉的宝树（`#107011030`）到战场上，并回复自己的能量点 1 点。
**原文描述**
进化后 4/4：进化时 召唤1个那塔拉的宝树到战场上。回复自己的能量点 1点。
**结论**
通过

---

### 132121010 《摘果的兽人》
**PyAST**
```
card 132121010 "摘果的兽人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #107011030
    evolve:
        add_to_hand 1 #107011030 -> $t
        set_cost $t to 0
```
**真实效果**
进化后身材为标准 4/4；进化时增加 1 张那塔拉的宝树（`#107011030`）到手牌中，并使其费用转变为 0。
**原文描述**
进化后 4/4：进化时 增加1张那塔拉的宝树卡牌到手牌中。使其费用转变为0。
**结论**
通过

---

### 132141010 《荆棘少女》
**PyAST**
```
card 132141010 "荆棘少女" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [free_evolve, ward]
    on_enter on(self:board<Follower> other All):
        grant_ability to $trigger:
            clash:
                deal 1 damage to $opposing
    fanfare:
        grant_ability to self:board<Follower> All:
            clash:
                deal 1 damage to $opposing
    evolve:
        summon 2 #900111010
        grant_keyword rush to self:board<Follower> All
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            grant_ability to $self:
                clash:
                    deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 4/4；保留守护与「其他随从进入自己战场时给予其交战时对敌方交战随从造成 1 点伤害」效果；进化时召唤 2 个妖精（`#900111010`）到战场上，给予自己全体随从突进，若本局对战中自己已离场的精灵随从数为 10 个以上，则自身获得「交战时给予敌方主战者 1 点伤害」效果。
**原文描述**
进化后 4/4：守护 
当其他随从进入自己的战场时，给予该随从「交战时 给予与这个随从交战的敌方随从1点伤害」效果。
进化时 召唤2个妖精到战场上。给予自己的随从全体突进 效果。如果本次对战中自己已离场的精灵随从数为10个以上，则会获得「交战时 给予敌方的主战者1点伤害」效果。
**结论**
通过

---

### 132211010 《猛击战狼》
**PyAST**
```
card 132211010 "猛击战狼" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        summon 1 #107011030
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 5:
            counter pp by 1
```
**真实效果**
进化后身材为标准 5/3；保留突进（入场曲除外）。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132311020 《精巧占卜师》
**PyAST**
```
card 132311020 "精巧占卜师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Card> other All where has trait 机械) >= 2:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 4/4；保留守护与谢幕曲（增加 1 张修缮复原 `#900011040` 到手牌中）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132311030 《勒比卢的搜查官》
**PyAST**
```
card 132311030 "勒比卢的搜查官" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
        spellboost self:hand All by 1
        if ctr:spellboost >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 3/4；无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 132311040 《纯心机械》
**PyAST**
```
card 132311040 "纯心机械" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    on_healed turn=Self max=1 on($self):
        draw 1
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 4/4；保留常驻能力（每个自己的回合仅限 1 次，当自身回复生命值时抽取 1 张卡牌）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132321020 《地表魔女》
**PyAST**
```
card 132321020 "地表魔女" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        summon 1 #900312010
        draw 1
    evolve:
        pay earth_sigil(1):
            restore 3 life to self:leader
            draw 1
```
**真实效果**
进化后身材为标准 3/5；保留守护；进化时发动土之秘术（消耗 1 点土之印），回复自己的主战者 3 点生命值并抽取 1 张卡牌。
**原文描述**
进化后 3/5：守护 
进化时 土之秘术 回复自己的主战者3点生命值。抽取1张卡牌。
**结论**
通过

---

### 132411010 《轰雷迅猛龙》
**PyAST**
```
card 132411010 "轰雷迅猛龙" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    last_words:
        summon 1 #107011030
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #132411010
            grant_keyword storm to self:board<Follower> All where base_card_id==132411010
```
**真实效果**
进化后身材为标准 5/3；保留突进与谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132421020 《那塔拉的战斗兵》
**PyAST**
```
card 132421020 "那塔拉的战斗兵" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    on_destroy on(self:board<Amulet> All where base_card_id==900031110):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        add_to_hand 1 #107011030
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 4/4；保留常驻能力（自己的回合中，当自己的那塔拉的宝树被破坏时，随机给予 1 个敌方随从 2 点伤害）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132531010 《禁断之光·尼古拉》
**PyAST**
```
card 132531010 "禁断之光·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    keywords: [untouchable]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            grant_ability to $self:
                last_words:
                    add_to_hand 1 #132531010
    evolve:
        add_to_hand 1 #900534020
```
**真实效果**
进化后身材为标准 3/3；保留「敌方的能力无法指定此卡牌」；进化时增加 1 张禁断的威压（`#900534020`）到手牌中。
**原文描述**
进化后 3/3：敌方的能力无法指定此卡牌。
进化时 增加1张禁断的威压卡牌到手牌中。
**结论**
通过

---

### 132541020 《丹紫创造者·安涅儿》
**PyAST**
```
card 132541020 "丹紫创造者·安涅儿" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        summon 1 #900541120
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 机械) >= 10:
            grant_ability to self:board<Card> other All where has trait 机械:
                last_words:
                    summon 1 #900011050
        add_to_hand 1 #900541130
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 132621020 《掷骰恶魔》
**PyAST**
```
card 132621020 "掷骰恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=2):
    turn_end turn=Self:
        deal 1 damage to self:leader
    turn_start turn=Opponent:
        if ctr:wrath >= 7:
            if $self is Evolved:
                counter X on $self = rand(4, 6)
            else:
                counter X on $self = rand(1, 6)
            restore ctr:X life to self:leader
```
**真实效果**
进化后身材为标准 5/4；保留「自己的回合结束时给予自己的主战者 1 点伤害」；进化后在敌方的回合开始时，若狂乱状态已发动，则回复自己的主战者 4～6 点随机生命值（未进化为 1～6 点）。
**原文描述**
进化后 5/4：自己的回合结束时，给予自己的主战者1点伤害。
敌方的回合开始时，如果狂乱 状态已发动，则会回复自己的主战者X点生命值。X由4至6之中随机指定。
**结论**
通过

---

### 132631010 《医护恶魔》
**PyAST**
```
card 132631010 "医护恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    keywords: [free_evolve]
    fanfare:
        if ctr:evolve_count >= 3:
            grant_keyword drain to $self
    evolve:
        grant_ability to self:leader unique="132631010_leader":
            turn_end turn=Opponent:
                summon 1 #900011050
```
**真实效果**
进化后身材为标准 4/4；进化时在本局对战中给予自己的主战者「敌方的回合结束时召唤 1 个生产器械 `#900011050` 到战场上」效果（不可重复叠加）。
**原文描述**
进化后 4/4：进化时 这场对战中，给予自己的主战者「敌方的回合结束时，召唤1个生产器械到战场上」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 132641020 《绯红挑战者·莫诺》
**PyAST**
```
card 132641020 "绯红挑战者·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, evolved_attack=6, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if ctr:evolve_count >= 5:
            add_to_hand 1 #900644010
    on_evolve on($self):
        grant_keyword storm to $self
    strike if $self is Evolved:
        if ctr:evolve_count >= 10:
            grant_keyword storm to self:board<Follower> other All where is Evolved
```
**真实效果**
进化后身材为非标准 6/6（已标注 `evolved_attack=6, evolved_life=6`）；进化时获得疾驰；进化后攻击时，若本局对战中自己随从进化的次数为 10 次以上，则给予自己其他进化后随从全体疾驰。
**原文描述**
进化后 6/6：疾驰 
攻击时 如果「这场对战中，自己的随从进化的次数」为10次以上，则会给予自己的其他进化后随从全体疾驰 效果。
**结论**
通过

---

### 132721010 《恩典灵鼠族》
**PyAST**
```
card 132721010 "恩典灵鼠族" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        summon 1 #107011030
        if count(opponent:board<Follower> All where prop:Cost >= 2) > 0:
            buff $self +1/+0
```
**真实效果**
进化后身材为标准 3/5；保留守护（入场曲除外）。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132821020 《量产型机械兵》
**PyAST**
```
card 132821020 "量产型机械兵" (Follower, clan=复仇者, cost=2, atk=3, life=1, rarity=2):
    fuse: any:board All
    on_fuse:
        if count(self:hand<Card> All where prop:BaseCost >= 8) > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [rush]
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 5/3；保留突进与谢幕曲（增加 1 张修缮复原 `#900011040` 到手牌中）。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 132021010 《不羁的蜥蜴》
**PyAST**
```
card 132021010 "不羁的蜥蜴" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    last_words:
        summon 1 #900012030
    evolve:
        summon 1 #132021010
```
**真实效果**
进化后身材为标准 5/5；保留守护与谢幕曲（召唤 1 个机动二轮车 `#900012030` 到战场上）；进化时召唤 1 个《不羁的蜥蜴》到战场上。
**原文描述**
进化后 5/5：守护 
谢幕曲 召唤1个机动二轮车到战场上。
进化时 召唤1个不羁的蜥蜴到战场上。
**结论**
通过

---

### 132131010 《植被的化身》
**PyAST**
```
card 132131010 "植被的化身" (Follower, clan=精灵, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    last_words:
        deal 2 damage to opponent:leader
        grant_ability to self:leader:
            on_leave on(self:board<Amulet> All):
                counter X on $self = 0
                summon 1 #132131010
                lose_this_ability
```
**真实效果**
进化后身材为标准 5/3；保留突进与谢幕曲（给予敌方主战者 2 点伤害，并给予自己主战者「本回合中第 2 张护符离场时召唤 1 个《植被的化身》到战场上并失去此能力」效果）。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 132231010 《锐利月光·里欧德》
**PyAST**
```
card 132231010 "锐利月光·里欧德" (Follower, clan=皇家护卫, cost=3, atk=1, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        if ctr:evolve_count >= 5:
            evolve $self
```
**真实效果**
进化后身材为标准 3/6；保留守护；缺少「这个随从进化时，增加 1 张隐伏天下卡牌到手牌中」的效果。
**原文描述**
进化后 3/6：守护 
这个随从进化时，增加1张隐伏天下卡牌到手牌中。
**结论**
错误（缺失衍生卡）：衍生卡「隐伏天下」尚未在 pack.json 中收录，这个随从进化时增加该卡的效果暂缺

---

### 132241020 《王者曙光·贝里昂》
**PyAST**
```
card 132241020 "王者曙光·贝里昂" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 10:
            evolve $self
    on_evolve on($self):
        grant_keyword storm to $self
        grant_ability to self:leader unique="132241020_leader":
            on_destroy on(self:board<Amulet> All where base_card_id==900031110) max=1:
                add_to_hand 1 #900244020
```
**真实效果**
进化后身材为标准 5/5；保留守护；这个随从进化时获得疾驰，并在本局对战中给予自己的主战者「每回合限 1 次，当自己的那塔拉的宝树被破坏时增加 1 张光之剑闪 `#900244020` 到手牌中」效果（不可重复叠加）。
**原文描述**
进化后 5/5：疾驰 
守护 
这个随从进化时，这场对战中，给予自己的主战者「当自己的那塔拉的宝树被破坏时，增加1张光之剑闪卡牌到手牌中，此效果每个回合仅限发动1次」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 132321010 《数据魔导书士》
**PyAST**
```
card 132321010 "数据魔导书士" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    fanfare [enhance(5)]:
        add_to_hand 1 #900011050
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            fanfare:
                evolve $self
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            turn_end turn=Self:
                destroy $self
        if ctr:pp_at_play >= 5:
            reduce_cost self:hand<Card> All where has trait 机械 by 1
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 132331010 《友爱之花·爱莲娜》
**PyAST**
```
card 132331010 "友爱之花·爱莲娜" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900344050
        draw 1
        spellboost self:hand All by 1
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 132341020 《苍蓝领导者·坦忒拉》
**PyAST**
```
card 132341020 "苍蓝领导者·坦忒拉" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    on_play on(self:hand<Card> All where has trait 机械):
        evolve $self
    fanfare:
        add_to_hand 1 #900011040
    on_play on(self:hand<Card> All where has trait 机械) max=3 if $self is Evolved:
        counter STEP on $self by 1
        if ctr:STEP % 3 == 1:
            counter pp by 2
        if ctr:STEP % 3 == 2:
            deal 2 damage to opponent:board<Follower> Random(1)
        if ctr:STEP % 3 == 0:
            add_to_hand 1 #900344030
```
**真实效果**
进化后身材为标准 5/5；进化后当自己使用机械卡时，每回合最多 3 次依序发动以下能力 1 次：（1）回复自己 2 点能量点；（2）随机给予 1 个敌方随从 2 点伤害；（3）增加 1 张苍蓝的释放（`#900344030`）到手牌中。
**原文描述**
进化后 5/5：（1）回复自己的能量点 2点。
（2）随机给予1个敌方的随从2点伤害。
（3）增加1张苍蓝的释放卡牌到手牌中。
当自己使用机械卡时，依序发动上述能力1次。1回合内的上限为3次。
**结论**
通过

---

### 132431010 《飞跃的兽人·吉娜》
**PyAST**
```
card 132431010 "飞跃的兽人·吉娜" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            gain_max_pp 1
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            evolve $self
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 5/5；保留谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132441010 《水晶龙人》
**PyAST**
```
card 132441010 "水晶龙人" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward, cannot_destroy]
    on_destroy turn=Self on(self:board<Card> other All):
        counter N on $self = 0
        counter N on $self = count(self:cemetery<Card> history=DestroyedThisTurn All) - 1
        if ctr:N == 1:
            destroy opponent:board<Follower> Random(1)
        if ctr:N == 2:
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
        if ctr:N == 3:
            buff $self +3/+3
            counter pp by 3
```
**真实效果**
进化后身材为标准 5/5；保留守护、无法被能力破坏与「自己的回合中自己场上其他卡牌被破坏时」的阶梯触发效果。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 132511020 《机械锯伐魂者》
**PyAST**
```
card 132511020 "机械锯伐魂者" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 机械) >= 10:
            buff $self +2/+0
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 132711030 《耶斯嘉马利的援助者》
**PyAST**
```
card 132711030 "耶斯嘉马利的援助者" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        discover 1 from self:cemetery<Amulet> history=DestroyedThisMatch Random(1) offer=1 to Board
    turn_end turn=Self if $self is Evolved:
        if count(self:board<Amulet> All) > 0:
            restore 3 life to self:leader
    evolve:
        if ctr:pp >= 3:
            counter pp by -3
            summon 1 #132711030
            evolve $created
```
**真实效果**
进化后身材为标准 3/6；保留守护；进化后自己的回合结束时，若自己战场上有护符，则回复自己的主战者 3 点生命值；进化时若自己剩余能量点为 3 以上，则消耗 3 点能量点，召唤 1 个《耶斯嘉马利的援助者》到战场上并使其进化。
**原文描述**
进化后 3/6：守护 
自己的回合结束时，如果自己的战场上有护符，则会回复自己的主战者3点生命值。
进化时 如果自己剩余的能量点为3以上，则会消费自己的能量点 3点，召唤1个耶斯嘉马利的援助者到战场上，并使其进化。
**结论**
通过

---

### 132811010 《旧型机械兵》
**PyAST**
```
card 132811010 "旧型机械兵" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900811070
        set_cost self:hand<Card> All where base_card_id==900811070 to 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 5/5；进化时选择 1 个敌方随从给予 3 点伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的随从3点伤害。
**结论**
通过

---

### 132811030 《蔓延的异形》
**PyAST**
```
card 132811030 "蔓延的异形" (Follower, clan=复仇者, cost=3, atk=4, life=1, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            deal 3 damage to $self
```
**真实效果**
进化后身材为标准 6/3；保留疾驰与「攻击并给予敌方主战者伤害后给予自身 3 点伤害」效果。
**原文描述**
进化后 6/3：与进化前能力相同。
**结论**
通过

---

### 132041030 《恩宠之母》
**PyAST**
```
card 132041030 "恩宠之母" (Follower, clan=中立, cost=4, atk=0, life=4, evolved_attack=6, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep, rush, bane, max_attacks_per_turn(2)]
    on_evolve on($self):
        grant_keyword ward to $self
    turn_end turn=Self if $self is Evolved:
        restore 6 life to self:leader
    last_words:
        if $self is Evolved:
            summon 2 #107011030
        else:
            if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
                summon 1 #132041030
                evolve $created
            else:
                summon 2 #107011030
```
**真实效果**
进化后身材为非标准 6/6（已标注 `evolved_attack=6, evolved_life=6`）；进化时获得守护；进化后自己的回合结束时回复自己的主战者 6 点生命值；进化后谢幕曲召唤 2 个那塔拉的宝树（`#107011030`）到战场上。
**原文描述**
进化后 6/6：守护 
自己的回合结束时，回复自己的主战者6点生命值。
谢幕曲 召唤2个那塔拉的宝树到战场上。
**结论**
通过

---

### 132111030 《稳健派的守护者》
**PyAST**
```
card 132111030 "稳健派的守护者" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=2):
    on_leave turn=Self on(self:board<Amulet> All):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #107011030
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为标准 4/4；保留「自己的回合中每当自己的护符离场时给予敌方主战者与敌方随从全体 1 点伤害」；进化时回复自己的能量点 2 点。
**原文描述**
进化后 4/4：自己的回合中，每当自己的护符离场时，给予敌方的主战者与敌方的随从全体1点伤害。
进化时 回复自己的能量点 2点。
**结论**
通过

---

### 132221010 《飞驰的兽人战士》
**PyAST**
```
card 132221010 "飞驰的兽人战士" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 5:
            restore 2 life to self:leader
            counter pp by 2
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 6/6；保留突进与谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132241030 《反叛拍档·巴妮与巴隆》
**PyAST**
```
card 132241030 "反叛拍档·巴妮与巴隆" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            add_to_hand 2 #900214030
        else:
            add_to_hand 1 #900214030
        grant_ability to self:hand<Card> All where base_card_id==900214030:
            turn_end turn=Self:
                discard $self
    evolve:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900211220
                lose_this_ability
```
**真实效果**
进化后身材为标准 5/5；保留疾驰；进化时给予自己主战者「下个自己的回合开始时召唤 1 个高机动性魔导车·V（`#900211220`）到战场上并失去此能力」效果。
**原文描述**
进化后 5/5：疾驰 
进化时 下个自己的回合开始时，召唤1个高机动性魔导车·V到战场上。
**结论**
通过

---

### 132441020 《咒缚闪影·拜迪》
**PyAST**
```
card 132441020 "咒缚闪影·拜迪" (Follower, clan=龙族, cost=4, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900444040
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 10:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为非标准 4/4（已标注 `evolved_attack=4, evolved_life=4`）；无进化后额外效果（仅重复进化前入场曲描述）。
**原文描述**
进化后 4/4：入场曲 增加1张影之拒抗卡牌到手牌中。如果本次对战中自己已被破坏的那塔拉的宝树为10张以上，则会获得疾驰 效果。
**结论**
通过

---

### 132511010 《亡骨翔机》
**PyAST**
```
card 132511010 "亡骨翔机" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush, ward]
    last_words:
        deal 2 damage to opponent:leader
        add_to_hand 1 #900011040
        set_cost self:hand<Card> All where base_card_id==900011040 to 0
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #132511010
```
**真实效果**
进化后身材为标准 5/5；保留突进、守护与谢幕曲（给予敌方主战者 2 点伤害，增加 1 张修缮复原 `#900011040` 到手牌中并使其费用转变为 0）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132541030 《再生的慈爱·鲁蓓露》
**PyAST**
```
card 132541030 "再生的慈爱·鲁蓓露" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        if ctr:shadow >= 10:
            pay shadow(10):
                repeat 3 times:
                    summon 1 #900541140
        else:
            summon 1 #900541140
    evolve:
        summon 1 #900541140
        pay shadow(10):
            grant_keyword storm to self:board<Follower> All where base_card_id==900541140
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 5/6；进化时召唤 1 个重生的兽群（`#900541140`）到战场上，并发动唤灵 10：给予自己场上全部的重生的兽群与自身疾驰。
**原文描述**
进化后 5/6：进化时 召唤1个重生的兽群到战场上。唤灵 10； 给予全部自己的重生的兽群与这个随从疾驰 效果。
**结论**
通过

---

### 132621010 《创夜者》
**PyAST**
```
card 132621010 "创夜者" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900011050):
        evolve $self
    fanfare [enhance(7)]:
        add_to_hand 1 #900011050
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
            evolve $self
    on_evolve on($self):
        summon 1 #900011050
```
**真实效果**
进化后身材为标准 5/5；保留「每当生产器械进入自己的战场时使该随从进化」；这个随从进化时召唤 1 个生产器械（`#900011050`）到战场上。
**原文描述**
进化后 5/5：每当生产器械进入自己的战场时，使该随从进化。
这个随从进化时，召唤1个生产器械到战场上。
**结论**
通过

---

### 132711010 《奋进翼人》
**PyAST**
```
card 132711010 "奋进翼人" (Follower, clan=主教, cost=4, atk=3, life=5, rarity=1):
    keywords: [rush, max_attacks_per_turn(2)]
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 5/7；保留突进与 1 回合中可进行 2 次攻击（入场曲除外）。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132741030 《审判修女·圣里奈》
**PyAST**
```
card 132741030 "审判修女·圣里奈" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900744020
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
    evolve:
        add_to_hand 1 #900744020
```
**真实效果**
进化后身材为标准 5/6；保留守护；进化时增加 1 张判罪的燃烧（`#900744020`）到手牌中。
**原文描述**
进化后 5/6：守护 
进化时 增加1张判罪的燃烧卡牌到手牌中。
**结论**
通过

---

### 132831010 《爆能灭击者》
**PyAST**
```
card 132831010 "爆能灭击者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        summon 1 #900811010
        spawn 2 #900811010 to Deck
    evolve:
        summon 1 #900841410
        spawn 2 #900841410 to Deck -> $sp
        set_cost $sp to 0
```
**真实效果**
进化后身材为标准 6/5；进化时召唤 1 个锋锐的创造物（`#900841410`）到战场上，并增加 2 张锋锐的创造物到牌堆中且使其费用转变为 0。
**原文描述**
进化后 6/5：进化时 召唤1个锋锐的创造物到战场上。增加2张锋锐的创造物卡牌到牌堆中。使上述卡牌费用转变为0。
**结论**
通过

---

### 132141020 《大自然的拥抱·拉缇卡》
**PyAST**
```
card 132141020 "大自然的拥抱·拉缇卡" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_play on(self:hand<Card> All where has trait 自然):
        counter pp by 1
        if ctr:combo >= 5:
            evolve $self
    on_evolve on($self):
        grant_keyword storm to $self
        add_to_hand 1 #900144020
```
**真实效果**
进化后身材为标准 6/6；这个随从进化时获得疾驰，并增加 1 张回归自然（`#900144020`）到手牌中。
**原文描述**
进化后 6/6：疾驰 
这个随从进化时，增加1张回归自然卡牌到手牌中。
**结论**
通过

---

### 132141030 《穿凿铁腕·达米安》
**PyAST**
```
card 132141030 "穿凿铁腕·达米安" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=4):
    keywords: [storm]
    strike:
        counter X on $self = ctr:evolve_count
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
    fanfare:
        if ctr:evolve_count >= 7:
            counter pp by 3
            grant_keyword ignore_guard to $self
        else:
            if ctr:evolve_count >= 5:
                counter pp by 3
```
**真实效果**
进化后身材为标准 6/7；保留疾驰与攻击时能力（给予敌方随从与本局进化次数等量的伤害）。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132221020 《圣剑之光的菁英》
**PyAST**
```
card 132221020 "圣剑之光的菁英" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where has trait 士兵):
        restore 1 life to self:leader
    fanfare:
        summon 2 #900211060
        if ctr:ep@self > ctr:ep@opp:
            evolve self:board<Follower> All where base_card_id==900211310
```
**真实效果**
进化后身材为标准 5/5；保留「每当士兵随从进入自己战场时回复自己主战者 1 点生命值」（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132611030 《轮转暗夜眷属》
**PyAST**
```
card 132611030 "轮转暗夜眷属" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=3):
    crystallize #132611030 (cost=2):
        countdown(2)
        turn_end turn=Self:
            deal 1 damage to self:leader
        last_words:
            summon 1 #132611030
    keywords: [rush]
    strike:
        if ctr:wrath >= 7:
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
    last_words:
        restore 4 life to self:leader
```
**真实效果**
进化后身材为标准 5/7；保留突进、攻击时扫场（2 点或狂乱时 4 点）与谢幕曲（回复自己主战者 4 点生命值）。
**原文描述**
进化后 5/7：与进化前能力相同。
**结论**
通过

---

### 132731010 《均衡的导引·马龙》
**PyAST**
```
card 132731010 "均衡的导引·马龙" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        banish self:board<Follower> other All
        banish opponent:board<Follower> All
    evolve:
        add_to_hand 1 #900734030
```
**真实效果**
进化后身材为标准 6/6；进化时增加 1 张纪律的指标（`#900734030`）到手牌中。
**原文描述**
进化后 6/6：进化时 增加1张纪律的指标卡牌到手牌中。
**结论**
通过

---

### 132741010 《康考迪亚》
**PyAST**
```
card 132741010 "康考迪亚" (Follower, clan=主教, cost=5, atk=1, life=1, rarity=4):
    turn_end zone=Deck turn=Self if ctr:ep >= 1 and ctr:spent_ep_this_turn >= 1:
        invoke_self
    keywords: [ward]
    on_play turn=Opponent on(opponent:hand<Follower> All) max=1:
        if $self is Evolved:
            debuff $trigger -2/-2
        restore 2 life to self:leader
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
        evolve $self
```
**真实效果**
进化后身材为标准 3/3；保留守护；进化后当敌方使用随从卡时，每个敌方回合限 1 次给予该随从 -2/-2 效果，并回复自己的主战者 2 点生命值。
**原文描述**
进化后 3/3：守护 
当敌方使用随从卡时，给予该随从-2/-2效果（每个敌方的回合仅限发动1次）。回复自己的主战者2点生命值。
**结论**
通过

---

### 132741020 《耿直的参谋长·喵鲁》
**PyAST**
```
card 132741020 "耿直的参谋长·喵鲁" (Follower, clan=主教, cost=5, atk=2, life=1, rarity=4):
    crystallize #132741020 (cost=1):
        countdown(2)
        last_words:
            summon 1 #132741020
    keywords: [rush]
    fanfare:
        deal 2 damage to opponent:board<Follower> Random(1)
        restore 2 life to self:leader
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            recover_ep 1
            counter pp by 3
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 4/3；保留突进与谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132821010 《修复机狼》
**PyAST**
```
card 132821010 "修复机狼" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    keywords: [rush]
    fanfare:
        counter pp by 4
    last_words:
        summon 1 #900012020
```
**真实效果**
进化后身材为标准 6/6；保留突进与谢幕曲（召唤 1 个顺从的骏马 `#900012020` 到战场上）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132111010 《惊悚树精》
**PyAST**
```
card 132111010 "惊悚树精" (Follower, clan=精灵, cost=6, atk=2, life=5, rarity=1):
    on_enter on($self):
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            evolve $self
    on_evolve on($self):
        grant_keyword ward to $self
    fanfare:
        summon 1 #132111010
    last_words:
        summon 1 #107011030
```
**真实效果**
进化后身材为标准 4/7；进化时获得守护；保留谢幕曲（召唤 1 个那塔拉的宝树 `#107011030` 到战场上）。
**原文描述**
进化后 4/7：守护 
谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132421010 《繁盛的剑龙》
**PyAST**
```
card 132421010 "繁盛的剑龙" (Follower, clan=龙族, cost=6, atk=3, life=6, rarity=2):
    accelerate #132421010 (cost=1):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            add_to_hand 1 #107011030
    keywords: [rush, ward]
    turn_end turn=Self:
        summon 1 #107011030
        restore 2 life to self:leader
    fanfare:
        summon 1 #132421010
```
**真实效果**
进化后身材为标准 5/8；保留突进、守护与「自己的回合结束时召唤 1 个那塔拉的宝树并回复自己主战者 2 点生命值」。
**原文描述**
进化后 5/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132521010 《钢甲傀儡》
**PyAST**
```
card 132521010 "钢甲傀儡" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=3):
    on_play on(self:hand<Card> All where has trait 机械):
        reduce_cost $self by 1
    keywords: [rush, bane]
```
**真实效果**
进化后身材为标准 5/5；保留突进与必杀。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 132521020 《金矿唤灵术师》
**PyAST**
```
card 132521020 "金矿唤灵术师" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        reanimate(4)
        deal 4 damage to opponent:board<Follower> All
        restore 4 life to self:leader
    last_words:
        draw 2
```
**真实效果**
进化后身材为标准 6/6；保留谢幕曲（抽取 2 张卡牌）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132711020 《青空旗手》
**PyAST**
```
card 132711020 "青空旗手" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=3):
    keywords: [rush]
    strike:
        restore 2 life to self:leader
    on_enter on($self):
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            grant_keyword storm to $self
    fanfare:
        summon 1 #132711020
```
**真实效果**
进化后身材为标准 5/5；保留突进与攻击时（回复自己主战者 2 点生命值）等能力（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132721020 《耶斯嘉马利的调停者》
**PyAST**
```
card 132721020 "耶斯嘉马利的调停者" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=2):
    strike:
        banish opponent:board<Follower> Random(1) where prop:Attack == maxof:Attack(opponent:board<Follower> All)
        restore 2 life to self:leader
        draw 1
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
进化后身材为标准 6/6；保留攻击时（使 1 个攻击最高的敌方随从消失，回复自己主战者 2 点生命值并抽取 1 张卡牌）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132411020 《腐蚀双冠龙》
**PyAST**
```
card 132411020 "腐蚀双冠龙" (Follower, clan=龙族, cost=7, atk=7, life=7, rarity=1):
    keywords: [bane, ward]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            deal 7 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 9/9；保留必杀与守护（入场曲除外）。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132441030 《坏灭龙骑士·洛乐》
**PyAST**
```
card 132441030 "坏灭龙骑士·洛乐" (Follower, clan=龙族, cost=7, atk=4, life=6, rarity=4):
    keywords: [storm]
    fanfare:
        gain_max_pp 1
        if count(self:hand<Follower> All where (has clan 龙 and prop:BaseCost >= 7 and base_card_id != 132441030)) >= 3:
            deal 6 damage to opponent:board<Follower> All
            grant_keyword bane to $self
            grant_keyword ward to $self
            grant_keyword drain to $self
        else:
            deal 4 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 6/8；保留疾驰（入场曲除外）。
**原文描述**
进化后 6/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132541010 《阿图姆》
**PyAST**
```
card 132541010 "阿图姆" (Follower, clan=死灵术士, cost=7, atk=7, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        deal 7 damage to opponent:leader
        if ctr:necromancy_total >= 20:
            counter pp by 4
            evolve $self
    on_evolve on($self):
        grant_ability to $self:
            damage_modifier TakenCap amount=2 mask=All reduce on $self
        counter shadow by 10
```
**真实效果**
进化后身材为标准 9/6；保留守护；这个随从进化时获得「受到的伤害若为 3 以上则转变为 2」效果，并使自己的墓场 +10。
**原文描述**
进化后 9/6：守护 
这个随从受到的伤害如果为3以上，则会转变为2。
这个随从进化时，自己的墓场+10。
**结论**
通过

---

### 132341010 《玫瑰宫殿法师》
**PyAST**
```
card 132341010 "玫瑰宫殿法师" (Follower, clan=巫师, cost=8, atk=2, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    keywords: [ward, untouchable]
    on_play on(self:hand<Card> All where has state HasOnSpellboost):
        evolve $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        restore 3 life to self:leader
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为标准 4/6；保留守护、敌方能力无法指定与「使用有魔力增幅效果的卡牌时使自身进化」（入场曲除外）。
**原文描述**
进化后 4/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132811020 《合金猛玛象》
**PyAST**
```
card 132811020 "合金猛玛象" (Follower, clan=复仇者, cost=8, atk=6, life=7, rarity=1):
    keywords: [ward]
    fanfare:
        summon 2 #132811020
        if prop:DeckCount % 2 == 0:
            evolve self:board<Follower> All where (base_card_id==132811020 and not is Evolved)
```
**真实效果**
进化后身材为标准 8/9；保留守护（入场曲除外）。
**原文描述**
进化后 8/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132841020 《已知掌握者·贝尔弗特》
**PyAST**
```
card 132841020 "已知掌握者·贝尔弗特" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fuse: any:board All where has trait 机械
    on_fuse:
        if ctr:fuse_count == 1 and ctr:pp == 4:
            counter pp by -4
            summon 1 #900844070
        if ctr:fuse_count == 2 and ctr:pp >= 6:
            counter pp by -6
            summon 1 #900844080
    fanfare:
        if ctr:fuse_count >= 2:
            summon 1 #900844070
            summon 1 #900844080
            summon 1 #900844090
    evolve:
        select self:board<Follower> Choose(1) where (has trait 机械 and not is Evolved)
        evolve $selected
```
**真实效果**
进化后身材为标准 8/8；进化时选择 1 个自己未进化的机械随从使其进化（不触发手动进化时能力）。
**原文描述**
进化后 8/8：进化时 使1个自己「未进化的机械随从」进化。（进化时的能力将无法发动）
**结论**
通过

---

### 132041020 《始源机械神》
**PyAST**
```
card 132041020 "始源机械神" (Follower, clan=中立, cost=9, atk=6, life=6, rarity=4):
    accelerate #132041020 (cost=1):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where has trait 机械)
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 132641030 《贪婪巨蛛》
**PyAST**
```
card 132641030 "贪婪巨蛛" (Follower, clan=吸血鬼, cost=10, atk=5, life=10, rarity=4):
    crystallize #132641030 (cost=2):
        countdown(3)
        fanfare:
            banish self:deck<Card> Random(2)
            if count(self:deck<Card> All) <= 10:
                advance_countdown $self by 2
        last_words:
            summon 1 #132641030
    keywords: [bane]
    on_enter on($self):
        grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
        counter X on $self = count(self:deck<Card> All) - 10
        debuff $self -ctr:X/-ctr:X
```
**真实效果**
进化后身材为标准 7/12；保留必杀等随从能力。
**原文描述**
进化后 7/12：与进化前能力相同。
**结论**
通过

---

### 132641010 《混浊的魔狮》
**PyAST**
```
card 132641010 "混浊的魔狮" (Follower, clan=吸血鬼, cost=12, atk=6, life=6, rarity=4):
    fuse: any:board All
    on_fuse:
        if ctr:wrath >= 7:
            reduce_cost $self by 3
    keywords: [ward]
    fanfare:
        deal 6 damage to opponent:board<Follower> All
        deal 6 damage to opponent:leader
        restore 6 life to self:leader
        draw 3
```
**真实效果**
进化后身材为标准 8/8；保留守护（入场曲与融合除外）。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 132841010 《终末的少女们》
**PyAST**
```
card 132841010 "终末的少女们" (Follower, clan=复仇者, cost=12, atk=5, life=5, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        counter X on $self = ctr:resonance_count
        if ctr:X >= 1:
            reduce_cost $self by ctr:X
            reveal $self
    accelerate #132841010 (cost=1):
        on_play:
            spawn 2 #900811030 to Deck
            spawn 1 #132841010 to Deck
            grant_ability to self:leader:
                turn_end turn=Self:
                    draw 1
                    lose_this_ability
    fanfare:
        restore 5 life to self:leader
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过
