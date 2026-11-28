# ORS（秩序的革命）· 全量检查

> 进度：175 / 175（已完成，通过 175 / 错误 0 / 悬置 0）

---

### 130011010 《草原战士》
**PyAST**
```
card 130011010 "草原战士" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=2):
    keywords: [rush]
    last_words:
        summon 1 #900041470
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
突进  / 谢幕曲 召唤1个顺从的骏马到战场上。
**结论**
通过

---

### 130011020 《多事的天使》
**PyAST**
```
card 130011020 "多事的天使" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has fuse
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
入场曲 随机将1张「有融合 效果的卡牌」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130014010 《天降剑闪》
**PyAST**
```
card 130014010 "天降剑闪" (Spell, clan=中立, cost=2, rarity=1):
    on_play [enhance(6)]:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if ctr:pp_at_play >= 6:
            deal 5 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
给予1个敌方的随从5点伤害。 / 爆能强化 6； 给予敌方的主战者5点伤害。
**结论**
通过

---

### 130021010 《漆黑使徒》
**PyAST**
```
card 130021010 "漆黑使徒" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
突进 
**结论**
通过

---

### 130024010 《旅行的筹备》
**PyAST**
```
card 130024010 "旅行的筹备" (Spell, clan=中立, cost=2, rarity=3):
    fuse: any:board All
    on_play:
        if ctr:fuse_count >= 1:
            draw 2
        else:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
如果未有卡牌与这张卡牌进行融合，则可发动融合 效果。 / 融合 ； 1张卡牌 / ----------  / 抽取1张卡牌。如果自己在本回合中已进行融合，则会由原本的1张转变为2张。
**结论**
通过

---

### 130031010 《暗黑邪使》
**PyAST**
```
card 130031010 "暗黑邪使" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) -> $t
        if prop:BaseCardId($t) == 900141210:
            draw 1
        else:
            transform $t into #900141210
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
入场曲 指定1个自己的其他随从。如果该随从非堕天使，则会使其变身为堕天使。如果该随从为堕天使，则会抽取1张卡牌。
**结论**
通过

---

### 130031020 《污浊的天兵》
**PyAST**
```
card 130031020 "污浊的天兵" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Spell> Random(1) where has clan 中立
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
入场曲 随机将1张中立法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130034010 《探究真相》
**PyAST**
```
card 130034010 "探究真相" (Spell, clan=中立, cost=2, rarity=2):
    on_play:
        silence opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
使敌方的随从全体失去所有能力（攻击/生命值的效果不受影响）。
**结论**
通过

---

### 130041010 《慈爱的支配者》
**PyAST**
```
card 130041010 "慈爱的支配者" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=4):
    fuse: any:board All where (has kind Spell or has kind Amulet or (has clan 中立 and has kind Follower))
    on_fuse:
        if ctr:fuse_kinds >= 2:
            transform $self into #900041460
    fanfare:
        if ctr:fuse_count >= 1 and ctr:ep@self > ctr:ep@opp:
            gain_max_pp 1
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
融合 ； 法术卡或护符卡或中立随从卡 / 与这张卡牌进行融合 时，如果本次对战中与这张卡牌融合 的卡牌为2种以上，则会使这张卡牌融合变身 为怜爱的支配者。 / ----------  / 入场曲 如果已有卡牌与这张卡牌进行融合，且自己剩余的进化点多于敌方的进化点，则会使自己的能量点最大值+1。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 130041020 《半神·吉尔伽美什》
**PyAST**
```
card 130041020 "半神·吉尔伽美什" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    keywords: [storm]
    fanfare:
        summon 1 #900041480
        counter X on $self = count(opponent:board<Follower> All)
        destroy opponent:board<Follower> Random(2)
        draw ctr:X
```
**真实效果**
已逐卡阅读 PyAST（中立 7费）。
**原文描述**
疾驰  / 入场曲 召唤1个恩奇杜到战场上。破坏2个敌方的随从。抽取与「这张卡牌所破坏的随从数」等量的卡牌。
**结论**
通过

---

### 130111010 《聪颖巨熊》
**PyAST**
```
card 130111010 "聪颖巨熊" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=3):
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        summon 2 #900111010
        evolve self:board<Follower> All where base_card_id==900111010
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
每当妖精进入自己的战场时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。 / 入场曲 召唤2个妖精到战场上。使其全数进化。
**结论**
通过

---

### 130111020 《眺望的精灵》
**PyAST**
```
card 130111020 "眺望的精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
突进 
**结论**
通过

---

### 130111030 《可爱甜心猫》
**PyAST**
```
card 130111030 "可爱甜心猫" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=2):
    keywords: [storm]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #130111030
        else:
            if ctr:pp_at_play >= 5:
                summon 1 #130111030
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
疾驰  / 入场曲 爆能强化 5； 召唤1个可爱甜心猫到战场上。 / 爆能强化 7； 由原本的1个转变为2个。
**结论**
通过

---

### 130114010 《大自然的导引》
**PyAST**
```
card 130114010 "大自然的导引" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board<Card> Choose(1)
        bounce $selected
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
将1个自己的随从或1个自己的护符收回手牌中。 / 抽取1张卡牌。
**结论**
通过

---

### 130121010 《食金甲虫》
**PyAST**
```
card 130121010 "食金甲虫" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
守护  / 入场曲 给予1个敌方的随从3点伤害。
**结论**
通过

---

### 130121020 《森绿的精灵使者》
**PyAST**
```
card 130121020 "森绿的精灵使者" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900141270
            option 2:
                add_to_hand 1 #900141280
            option 3:
                add_to_hand 1 #900141290
        reduce_cost self:hand<Card> All where (base_card_id==900141270 or base_card_id==900141280 or base_card_id==900141290) by 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
·沉睡之森 / ·荆棘之森 / ·森之乐队 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。使其费用-1。
**结论**
通过

---

### 130124010 《对森林的乡愁》
**PyAST**
```
card 130124010 "对森林的乡愁" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        restore 2 life to self:leader
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:combo >= 4:
                    add_to_hand 1 #900111020
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
回复自己的主战者2点生命值。 / 本回合结束时，如果本回合中已经使用的卡牌数为3张以上，则会增加1张妖精萤火卡牌到手牌中。
**结论**
通过

---

### 130131010 《繁荣的栽植者》
**PyAST**
```
card 130131010 "繁荣的栽植者" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) >= 2:
            destroy self:board<Follower> other Random(2)
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
入场曲 如果自己战场上的其他随从数为2个以上，则会破坏其中2个随从，并抽取2张卡牌。
**结论**
通过

---

### 130131020 《高雅的风之精灵》
**PyAST**
```
card 130131020 "高雅的风之精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        draw 1
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 抽取1张卡牌。本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会使这个随从进化。
**结论**
通过

---

### 130134010 《箭雨》
**PyAST**
```
card 130134010 "箭雨" (Spell, clan=精灵, cost=3, rarity=3):
    fuse: any:board All where has clan 精灵
    on_fuse:
        if ctr:fuse_count >= 6:
            transform $self into #900144010
    on_play:
        if ctr:combo >= 3:
            deal 6 damage to opponent:board<Follower> All
            draw 1
        else:
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
融合 ； 精灵卡 / 与这张卡牌进行融合 时，如果一次的张数为6张以上，则会使这张卡牌融合变身 为箭雨狂澜。 / ----------  / 给予敌方的随从全体3点伤害。 / 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会由原本的3点伤害转变为6点伤害。抽取1张卡牌。
**结论**
通过

---

### 130141010 《天空妖精·爱怡璃丝》
**PyAST**
```
card 130141010 "天空妖精·爱怡璃丝" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=4):
    fuse: any:board All where has clan 精灵
    on_fuse:
        if ctr:fuse_kinds >= 3:
            transform $self into #900141300
    fanfare:
        if ctr:fuse_count >= 1:
            draw 2
            counter combo by 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
融合 ； 1张精灵卡 / 与这张卡牌进行融合 时，如果本次对战中与这张卡牌融合 的卡牌为3种以上，则会使这张卡牌融合变身 为乐园妖精·爱怡璃丝。 / ----------  / 入场曲 如果已有卡牌与这张卡牌进行融合，则会抽取2张卡牌。使本回合中已使用的卡牌张数+2。
**结论**
通过

---

### 130141020 《冰霜世纪的公主》
**PyAST**
```
card 130141020 "冰霜世纪的公主" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword storm to $self
        if ctr:combo >= 5:
            evolve $self
        if ctr:combo >= 7:
            grant_ability to $self:
                turn_end turn=Self:
                    bounce $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会获得疾驰 效果。如果已经使用的卡牌数为4张以上，则会使这个随从进化。如果已经使用的卡牌数为6张以上，则会获得「自己的回合结束时，使这个随从返回手牌中」效果。
**结论**
通过

---

### 130141030 《杜尔迦》
**PyAST**
```
card 130141030 "杜尔迦" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=4):
    accelerate #130141030 (cost=0):
        on_play:
            select opponent:board<Follower> Choose(1)
            destroy $selected
    keywords: [storm, bane]
    fanfare:
        repeat 3 times:
            summon 1 #900711480
        evolve self:board<Follower> All where base_card_id==900711480
```
**真实效果**
已逐卡阅读 PyAST（精灵 8费）。
**原文描述**
本回合中如果已经使用的卡牌数为4张以上，则可发动激奏 效果。 / 激奏 0； 破坏1个敌方的随从。 / ----------  / 疾驰  / 毁灭  / 入场曲 召唤3只圣兽白虎到战场上。使其全数进化。
**结论**
通过

---

### 130211010 《双刃剑士》
**PyAST**
```
card 130211010 "双刃剑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #130211010
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 爆能强化 4； 召唤1个双刃剑士到战场上。随机给予2个敌方的随从2点伤害。
**结论**
通过

---

### 130211020 《猛碎勇士》
**PyAST**
```
card 130211020 "猛碎勇士" (Follower, clan=皇室护卫, cost=6, atk=5, life=6, rarity=2):
    keywords: [rush]
    on_destroy turn=Self max=5 on(opponent:board<Follower> All):
        deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 6费）。
**原文描述**
突进  / 自己的回合中，每当敌方的随从被破坏时，随机给予1个敌方的随从5点伤害。1回合内的上限为5次。
**结论**
通过

---

### 130211030 《宫廷骑士》
**PyAST**
```
card 130211030 "宫廷骑士" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if ctr:rally >= 10:
            summon 1 #900211320
        else:
            summon 1 #900211260
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
入场曲 召唤1个重装骑士到战场上。协作 10； 由原本的重装骑士转变为召唤王城守卫到战场上。
**结论**
通过

---

### 130214010 《日常纪录》
**PyAST**
```
card 130214010 "日常纪录" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        counter X on $self = count(self:board<Follower> All) + count(opponent:board<Follower> All)
        draw ctr:X
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
抽取与「战场上的随从数」等量的卡牌。
**结论**
通过

---

### 130221010 《盘上独裁者》
**PyAST**
```
card 130221010 "盘上独裁者" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword rush to $trigger
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
每当士兵随从进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 130221020 《枪兵部队长》
**PyAST**
```
card 130221020 "枪兵部队长" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=2):
    keywords: [storm]
    fanfare:
        if ctr:rally >= 10:
            select self:board<Follower> Choose(1) where has trait 士兵
            buff $selected +1/+0
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
疾驰  / 入场曲 协作 10； 给予1个自己的士兵随从+1/+0效果。
**结论**
通过

---

### 130224010 《崇高的落泪》
**PyAST**
```
card 130224010 "崇高的落泪" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All where has trait 士兵):
                restore 1 life to self:leader
        summon 2 #900211450
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
到回合结束为止，给予自己的主战者「每当士兵随从进入自己的战场时，回复自己的主战者1点生命值」效果。 / 召唤2个战盾卫士到战场上。
**结论**
通过

---

### 130231010 《冰结骑士》
**PyAST**
```
card 130231010 "冰结骑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=4, rarity=3):
    fanfare:
        if count(self:board<Follower> All where has state Damaged) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Follower> Random(1) where has trait 英雄
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 如果自己的战场上有已受到伤害的随从，则会破坏1个敌方的随从。 / 谢幕曲 下个自己的回合开始时，随机将1张英雄随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130231020 《避忌的佣兵》
**PyAST**
```
card 130231020 "避忌的佣兵" (Follower, clan=皇室护卫, cost=7, atk=5, life=5, rarity=3):
    keywords: [not_be_attacked]
    turn_end turn=Self:
        deal 5 damage to opponent:board<Follower> All
        deal 5 damage to opponent:leader
    fanfare:
        if ctr:rally >= 10:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 7费）。
**原文描述**
无法被攻击。 / 自己的回合结束时，给予敌方的主战者与敌方的随从全体5点伤害。 / 入场曲 协作 10； 获得「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 130234010 《气盛踢击》
**PyAST**
```
card 130234010 "气盛踢击" (Spell, clan=皇室护卫, cost=2, rarity=3):
    fuse: any:board All where has kind Follower
    on_fuse:
        transform $self into #900214010
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        summon 1 #900211260
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
融合 ； 随从卡 / 与这张卡牌进行融合 时，使这张卡牌融合变身 为气盛猛踢。 / ----------  / 给予1个敌方的随从3点伤害。 / 召唤1个重装骑士到战场上。
**结论**
通过

---

### 130241010 《漆黑残光·罗莎》
**PyAST**
```
card 130241010 "漆黑残光·罗莎" (Follower, clan=皇室护卫, cost=6, atk=6, life=6, rarity=4):
    fuse: any:board All where has kind Follower
    on_fuse:
        if ctr:fuse_count >= 3:
            transform $self into #900241010
    keywords: [ward, cannot_destroy]
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare:
        counter X on $self = ctr:fuse_count
        restore ctr:X life to self:leader
        counter pp by ctr:X
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 6费）。
**原文描述**
融合 ； 随从卡 / 与这张卡牌进行融合 时，如果一次的张数为3张以上，则会使这张卡牌融合变身 为漆黑曙光·罗莎。 / ----------  / 守护  / 使因能力所受到的伤害转变为0。能力无法破坏或使这个随从消失。（攻击所给予的伤害可以破坏这个随从） / 入场曲 回复自己的主战者X点生命值。回复自己的能量点 X点。X为「与这张卡牌融合 的张数」。
**结论**
通过

---

### 130241020 《富丽的美剑士》
**PyAST**
```
card 130241020 "富丽的美剑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=4):
    fanfare:
        if has clan 精灵(opponent:leader) or has clan 皇室护卫(opponent:leader) or has clan 巫师(opponent:leader) or has clan 吸血鬼(opponent:leader):
            grant_keyword ward to $self
        else:
            grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        draw 1
        if ctr:rally >= 10:
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 如果敌方主战者的职业为精灵或皇家护卫或巫师或暗夜眷属，则会获得守护 效果。如果为龙族或唤灵师或主教或超越者，则到敌方的回合结束为止，获得潜行 效果。 / 入场曲 抽取1张卡牌。协作 10； 回复自己的进化点 1点。
**结论**
通过

---

### 130241030 《诛戮狂武士》
**PyAST**
```
card 130241030 "诛戮狂武士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=4):
    accelerate #130241030 (cost=1):
        on_play:
            select any:board<Follower> Choose(1)
            deal 3 damage to $selected
    accelerate #130241030 (cost=3):
        on_play:
            buff self:board<Follower> All +3/+3
    last_words:
        add_to_hand 1 #130241030
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id == 130241030)
        set_cost self:hand<Card> All where base_card_id==130241030 to ctr:X
        buff self:hand<Card> All where base_card_id==130241030 +ctr:X/+ctr:X
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
激奏 1； 给予1个战场上的随从3点伤害。 / ----------  / 激奏 3； 给予自己的随从全体+3/+3效果。 / ----------  / 谢幕曲 增加1张诛戮狂武士卡牌到手牌中。使其费用+X。使其获得+X/+X效果。X为「本次对战中自己已被破坏的诛戮狂武士数」。
**结论**
通过

---

### 130311010 《装甲雪人》
**PyAST**
```
card 130311010 "装甲雪人" (Follower, clan=巫师, cost=8, atk=8, life=8, rarity=3):
    accelerate #130311010 (cost=2):
        on_play:
            summon 1 #900341460
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900341470
    last_words:
        repeat 3 times:
            summon 1 #900341480
```
**真实效果**
已逐卡阅读 PyAST（巫师 8费）。
**原文描述**
激奏 2； 召唤1个雪人狂战士到战场上。 / ----------  / 守护  / 入场曲 使1个敌方的随从变身为雪人。 / 谢幕曲 召唤3个雪人骑士到战场上。
**结论**
通过

---

### 130311020 《冷毒魔女》
**PyAST**
```
card 130311020 "冷毒魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [drain]
    fanfare:
        summon 1 #900311120
        if ctr:earth_sigil >= 7:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
虹吸  / 入场曲 召唤1个大地之魔片到战场上。如果本次对战中自己已消耗的蓄积 为7以上，则会获得疾驰 效果。
**结论**
通过

---

### 130314010 《炮台》
**PyAST**
```
card 130314010 "炮台" (Spell, clan=巫师, cost=3, rarity=1):
    on_play [enhance(7)]:
        summon 2 #126311010
        if ctr:pp_at_play >= 7:
            buff self:board<Follower> All where base_card_id==126311010 +5/+5
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
召唤2个奇幻城堡到战场上。 / 爆能强化 7； 给予上述随从+5/+5效果。
**结论**
通过

---

### 130314020 《命运的指引》
**PyAST**
```
card 130314020 "命运的指引" (Spell, clan=巫师, cost=5, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
魔力增幅 费用-1 / 抽取2张卡牌。
**结论**
通过

---

### 130321010 《切除的魔法师》
**PyAST**
```
card 130321010 "切除的魔法师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        pay earth_sigil(2):
            deal 3 damage to opponent:board<Follower> All
    last_words:
        summon 1 #900311120
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 土之秘术 2； 给予敌方的随从全体3点伤害。 / 谢幕曲 召唤1个大地之魔片到战场上。
**结论**
通过

---

### 130321020 《水银魔女》
**PyAST**
```
card 130321020 "水银魔女" (Follower, clan=巫师, cost=3, atk=4, life=1, rarity=3):
    keywords: [rush]
    strike:
        draw 1
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
突进  / 攻击时 抽取1张卡牌。发动1次魔力增幅。
**结论**
通过

---

### 130324010 《将死》
**PyAST**
```
card 130324010 "将死" (Spell, clan=巫师, cost=10, rarity=3):
    turn_end zone=Hand turn=Self on($self):
        if count(self:board<Follower> All where prop:Attack >= 8) > 0:
            reduce_cost $self by 3
    on_play:
        repeat 5 times:
            summon 1 #900311090
        buff self:board<Follower> All where base_card_id==900311090 +1/+0
        grant_keyword storm to self:board<Follower> All where base_card_id==900311090
```
**真实效果**
已逐卡阅读 PyAST（巫师 10费）。
**原文描述**
自己的回合结束时，如果自己的战场上有「攻击为8以上的随从」，则会使自己手牌中的这张卡牌费用-3。 / ----------  / 召唤5个奇幻士兵到战场上。给予上述随从+1/+0与疾驰 效果。
**结论**
通过

---

### 130331010 《支配的魔女》
**PyAST**
```
card 130331010 "支配的魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fuse: any:board All
    on_fuse:
        draw 1
    fanfare:
        summon 1 #900311120
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
当这张卡牌被其他卡牌融合 时，抽取1张卡牌。 / ----------  / 入场曲 召唤1个大地之魔片到战场上。
**结论**
通过

---

### 130334010 《掌握天空》
**PyAST**
```
card 130334010 "掌握天空" (Spell, clan=巫师, cost=3, rarity=2):
    fuse: any:board All where has clan 巫师
    on_fuse:
        if ctr:fuse_count >= 2:
            transform $self into #900344010
        else:
            gain_earth_sigil 1
    on_play:
        summon 1 #900311030
        summon 1 #900311120
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
融合 ； 巫师卡 / 与这张卡牌进行融合 时，如果融合 的卡牌为1张，则会使自己战场上的蓄积 +1。如果为2张以上，则会使这张卡牌融合变身 为掌握诸天。 / ----------  / 召唤1个守护者巨像到战场上。召唤1个大地之魔片到战场上。
**结论**
通过

---

### 130334020 《呼唤的旋律》
**PyAST**
```
card 130334020 "呼唤的旋律" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #120311030
            option 2:
                add_to_hand 1 #125311010
        if ctr:spellboost >= 5:
            set_cost self:hand<Card> All where (base_card_id==120311030 or base_card_id==125311010) to 0
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
·魔幻松鼠 / ·聪颖的猫头鹰 / 增加1张抉择 所指定的卡牌到手牌中。如果这张卡牌的魔力增幅 次数为5次以上，则会使其费用转变为0。回复自己的主战者2点生命值。
**结论**
通过

---

### 130341010 《天理的隐者·米德洛》
**PyAST**
```
card 130341010 "天理的隐者·米德洛" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    fuse: any:board All where has clan 巫师
    on_fuse:
        if ctr:fuse_kinds >= 5:
            transform $self into #900341450
    fanfare:
        if ctr:fuse_count >= 1:
            discover 2 from self:deck<Card> distinct Random(2) offer=2 to Hand where has clan 巫师
        else:
            tutor self:deck<Card> Random(1) where has clan 巫师
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
融合 ； 巫师卡 / 与这张卡牌进行融合 时，如果本次对战中与这张卡牌融合 的卡牌为5种以上，则会使这张卡牌融合变身 为隐匿的贤者·米德洛。 / ----------  / 入场曲 随机将1张巫师卡，由自己的牌堆抽取到手牌中。如果已有卡牌与这张卡牌进行融合，则会由原本的1张，转变为2种巫师卡各1张。
**结论**
通过

---

### 130341020 《永生的大魔女》
**PyAST**
```
card 130341020 "永生的大魔女" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if ctr:earth_sigil >= 7:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 入场曲 如果自己的手牌中最先持有的卡牌与上个敌方的回合中敌方使用的卡牌的「卡牌种类」相同，则会召唤1个大地之魔片到战场上。抽取1张卡牌。 / 入场曲 如果本次对战中自己已消耗的蓄积 为7以上，则会使这个随从进化。
**结论**
通过

---

### 130341030 《埃尔》
**PyAST**
```
card 130341030 "埃尔" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=4):
    fanfare:
        reanimate(ctr:spellboost)
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
入场曲 发动亡者召还 X。X为「这张卡牌的魔力增幅 次数」。如果X为10以上，则会使该随从与这个随从进化。
**结论**
通过

---

### 130411010 《坚鳞钢鱼》
**PyAST**
```
card 130411010 "坚鳞钢鱼" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush, ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #130411010
            buff self:board<Follower> All +2/+2
        else:
            if ctr:pp_at_play >= 5:
                summon 2 #130411010
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
突进  / 守护  / 入场曲 爆能强化 5； 召唤2只坚鳞钢鱼到战场上。 / 爆能强化 7； 给予自己的随从全体+2/+2效果。
**结论**
通过

---

### 130411020 《无声蛇龙》
**PyAST**
```
card 130411020 "无声蛇龙" (Follower, clan=龙, cost=7, atk=4, life=7, rarity=1):
    keywords: [storm, not_be_attacked]
    strike:
        restore 3 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 7费）。
**原文描述**
疾驰  / 无法被攻击。 / 攻击时 回复自己的主战者3点生命值。
**结论**
通过

---

### 130411030 《护海人鱼》
**PyAST**
```
card 130411030 "护海人鱼" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=2):
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 3:
            restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
守护  / 入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。如果这个随从的生命值为3以上，则会回复自己的主战者2点生命值。
**结论**
通过

---

### 130414010 《仿制龙姿》
**PyAST**
```
card 130414010 "仿制龙姿" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        buff self:deck<Follower> All where has clan 龙 +0/+1
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
使1张自己的手牌消失。增加1张与之同名的卡牌到牌堆中。 / 给予自己牌堆中全部的龙族随从卡+0/+1效果。 / 抽取2张卡牌。
**结论**
通过

---

### 130421010 《追忆的白龙》
**PyAST**
```
card 130421010 "追忆的白龙" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900441490
```
**真实效果**
已逐卡阅读 PyAST（龙 4费）。
**原文描述**
入场曲 增加1张龙之斗气卡牌到手牌中。
**结论**
通过

---

### 130421020 《蜥蜴猎人》
**PyAST**
```
card 130421020 "蜥蜴猎人" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
毁灭 
**结论**
通过

---

### 130424010 《挑战的代价》
**PyAST**
```
card 130424010 "挑战的代价" (Spell, clan=龙, cost=8, rarity=2):
    on_play:
        recover_ep 1
        select opponent:board<Follower> Random(2)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        draw 3
        select self:board<Follower> Random(1)
        buff $selected +4/+4
        restore 5 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 8费）。
**原文描述**
回复自己的进化点 1点。 / 随机使2个敌方的随从到敌方的回合结束为止无法进行攻击。 / 抽取3张卡牌。 / 随机给予1个自己的随从+4/+4效果。 / 回复自己的主战者5点生命值。
**结论**
通过

---

### 130431010 《瑰逸龙人》
**PyAST**
```
card 130431010 "瑰逸龙人" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #900441290
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has trait 武装) >= 4:
            buff $self +2/+0
            grant_keyword storm to $self
            discover 1 from self:cemetery<Follower> history=EnteredThisMatch sort=Cost -desc Random(1) offer=1 to Hand where has trait 武装
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
入场曲 增加1张龙武装甲卡牌到手牌中。如果本次对战中自己已离场的武装随从数为4个以上，则会获得+2/+0与疾驰 效果。将1张与「本次对战中自己已离场且费用最高的武装随从」同名的随从卡加入自己的手牌中。（如果为复数，则会在其中随机选择）
**结论**
通过

---

### 130431020 《浮华美人鱼》
**PyAST**
```
card 130431020 "浮华美人鱼" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    on_discard on($self):
        restore 3 life to self:leader
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
如果这张卡牌因能力被从手牌中舍弃，则会回复自己的主战者3点生命值。 / ----------  / 入场曲 舍弃1张自己的手牌。抽取1张卡牌。回复自己的主战者1点生命值。
**结论**
通过

---

### 130434010 《龙人的垂钓》
**PyAST**
```
card 130434010 "龙人的垂钓" (Spell, clan=龙, cost=2, rarity=3):
    fuse: any:board All where (has kind Spell or has kind Amulet)
    on_fuse:
        if overflow:
            transform $self into #900444010
    on_play:
        discover 2 from self:cemetery<Card> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand where has clan 龙
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
融合 ； 法术卡或护符卡 / 与这张卡牌进行融合 时，如果觉醒 状态已发动，则会使这张卡牌融合变身 为龙人的豪钓。 / ----------  / 将2种与「本次对战中自己已被融合 的龙族卡或自己因能力被从手牌中舍弃的龙族卡」同名的卡牌各1张公开，并增加到手牌中。
**结论**
通过

---

### 130441010 《龙国王女·伊露玛》
**PyAST**
```
card 130441010 "龙国王女·伊露玛" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All where prop:BaseCost >= 7
    on_fuse:
        if ctr:max_pp >= 10:
            transform $self into #900441480
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
融合 ； 原始费用为7以上的卡牌 / 与这张卡牌进行融合 时，如果自己的能量点最大值为10，则会使这张卡牌融合变身 为辉龙皇女·伊露玛。
**结论**
通过

---

### 130441020 《苦痛之饥饿龙》
**PyAST**
```
card 130441020 "苦痛之饥饿龙" (Follower, clan=龙, cost=10, atk=10, life=5, rarity=4):
    fanfare:
        counter TOT on $self = 15
        counter X on $self = rand(0, ctr:TOT)
        counter Y on $self = rand(0, ctr:TOT - ctr:X)
        counter Z on $self = ctr:TOT - ctr:X - ctr:Y
        debuff opponent:board<Follower> All -ctr:X/-ctr:X
        buff opponent:leader +0/-ctr:Y
        modify_cost opponent:hand<Card> Random(ctr:Z) by 2 [dur=UntilStartOfOwnTurn]
```
**真实效果**
已逐卡阅读 PyAST（龙 10费）。
**原文描述**
入场曲 给予敌方的随从全体-X/-X效果。使敌方主战者生命值的最大值-Y。到下个自己的回合开始为止，随机使敌方手牌中的Z张卡牌费用+2。X、Y、Z的数值为随机指定，三者相加的总合计数值为15。
**结论**
通过

---

### 130441030 《虚饰之龙》
**PyAST**
```
card 130441030 "虚饰之龙" (Follower, clan=龙, cost=10, atk=6, life=8, rarity=3):
    keywords: [ward]
    fanfare:
        select self:hand<Follower> Choose(1)
        set_cost $selected to 0 [dur=ThisTurn]
        select self:hand<Spell> Choose(1)
        set_cost $selected to 0 [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（龙 10费）。
**原文描述**
守护  / 入场曲 到回合结束为止，使自己手牌中的1张随从卡与1张法术卡的费用转变为0。
**结论**
通过

---

### 130511010 《尼米亚猛狮》
**PyAST**
```
card 130511010 "尼米亚猛狮" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    keywords: [storm]
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            tutor self:deck<Follower> Random(1) where has clan 死灵术士
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
疾驰  / 入场曲 如果葬送 已发动，则会随机将1张唤灵师随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130511020 《痛楚幽灵》
**PyAST**
```
card 130511020 "痛楚幽灵" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900511440):
        grant_keyword rush to $trigger
        grant_keyword bane to $trigger
    fanfare:
        summon 1 #900511440
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
当傀儡进入自己的战场时，给予该随从突进 与毁灭 效果。 / 入场曲 召唤1个傀儡到战场上。
**结论**
通过

---

### 130511030 《死尸击灭者》
**PyAST**
```
card 130511030 "死尸击灭者" (Follower, clan=死灵术士, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    strike:
        gain_shadows 2
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #130511030
            grant_keyword storm to self:board<Follower> All where base_card_id==130511030
        else:
            if ctr:pp_at_play >= 5:
                summon 2 #130511030
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
突进  / 攻击时 自己的墓场+2。 / 入场曲 爆能强化 5； 召唤2个死尸击灭者到战场上。 / 爆能强化 7； 给予全部自己的死尸击灭者 疾驰 效果。
**结论**
通过

---

### 130514010 《灵魂的具现化》
**PyAST**
```
card 130514010 "灵魂的具现化" (Spell, clan=死灵术士, cost=5, rarity=2):
    on_play:
        repeat 5 times:
            summon 1 #900511020
        pay shadow(5):
            grant_keyword bane to self:board<Follower> All where base_card_id==900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 5费）。
**原文描述**
召唤5个怨灵到战场上。 / 唤灵 5； 给予上述随从毁灭 效果。
**结论**
通过

---

### 130521010 《苏醒的邪恶》
**PyAST**
```
card 130521010 "苏醒的邪恶" (Follower, clan=死灵术士, cost=3, atk=0, life=1, rarity=3):
    fanfare:
        pay shadow(6):
            summon 1 #130521010
    last_words:
        summon 1 #130521010
        evolve $created
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
入场曲 唤灵 6； 召唤1个苏醒的邪恶到战场上。 / 谢幕曲 召唤1个苏醒的邪恶到战场上，并使其进化。
**结论**
通过

---

### 130521020 《亡咒君主》
**PyAST**
```
card 130521020 "亡咒君主" (Follower, clan=死灵术士, cost=6, atk=4, life=7, rarity=3):
    fuse: any:board All
    on_fuse:
        draw 1
    keywords: [rush, ward]
    last_words:
        summon 1 #900541050
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。
**原文描述**
当这张卡牌被其他卡牌融合 时，抽取1张卡牌。 / ----------  / 突进  / 守护  / 谢幕曲 召唤1个灵魂收割者到战场上。
**结论**
通过

---

### 130524010 《开通死门》
**PyAST**
```
card 130524010 "开通死门" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        discover 2 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand
        grant_ability to self:hand<Card> Random(2):
            turn_end turn=Self:
                discard $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
增加2种与「本次对战中自己已被破坏的随从」同名的随从卡各1张到手牌中。给予上述卡牌「自己的回合结束时，舍弃自己手牌中的这张卡牌」效果。
**结论**
通过

---

### 130531010 《狞恶的残骸》
**PyAST**
```
card 130531010 "狞恶的残骸" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    turn_end zone=Deck turn=Self if ctr:burial_rite >= 5:
        invoke_self
    keywords: [ward]
    last_words:
        add_to_hand 1 #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
瞬念召唤 自己的回合结束时，如果「自己在这场对战中已发动的葬送 次数」为5次以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / ----------  / 守护  / 谢幕曲 增加1张怨灵卡牌到手牌中。
**结论**
通过

---

### 130531020 《不死者杀手》
**PyAST**
```
card 130531020 "不死者杀手" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            summon 1 #900511020
            draw 1
        pay shadow(4):
            grant_keyword free_evolve to $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
入场曲 如果自己的战场上有其他随从，则会破坏其中1个随从，并召唤1个怨灵到战场上。抽取1张卡牌。 / 入场曲 唤灵 4； 获得「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 130534010 《灵魂辉光》
**PyAST**
```
card 130534010 "灵魂辉光" (Spell, clan=死灵术士, cost=3, rarity=2):
    fuse: any:board All where has clan 死灵术士
    on_fuse:
        if ctr:fuse_count >= 2:
            transform $self into #900534010
    on_play:
        draw 2
        if ctr:fuse_count >= 1:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
融合 ； 唤灵师卡 / 与这张卡牌进行融合 时，如果一次的张数为2张以上，则会使这张卡牌融合变身 为生命耀光。 / ----------  / 抽取2张卡牌。 / 如果已有卡牌与这张卡牌进行融合，则会给予敌方的随从全体2点伤害。
**结论**
通过

---

### 130541010 《万死否定者》
**PyAST**
```
card 130541010 "万死否定者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All where has clan 死灵术士
    on_fuse:
        if ctr:fuse_kinds >= 3:
            transform $self into #900541040
        else:
            pay shadow(4):
                tutor self:deck<Follower> Random(1) where has state HasLastWords
    fanfare:
        pay shadow(4):
            grant_keyword free_evolve to $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
融合 ； 唤灵师卡 / 与这张卡牌进行融合 时，如果本次对战中与这张卡牌融合 的卡牌为2种以下，则会发动唤灵 4； 随机将1张「有谢幕曲 效果的唤灵师随从卡」，由自己的牌堆抽取到手牌中。如果为3种以上，则会使这张卡牌融合变身 为全死裁定者。 / ----------  / 入场曲 唤灵 4； 获得「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 130541020 《狂恋的唤灵师》
**PyAST**
```
card 130541020 "狂恋的唤灵师" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    keywords: [storm]
    fanfare:
        burial_rite 3 -> $b
        if count($b) > 0:
            destroy opponent:board<Follower> Random(2)
            counter pp by 2
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。
**原文描述**
疾驰  / 入场曲 如果葬送 已发动3次，则会随机破坏2个敌方的随从。回复自己的能量点 2点。抽取2张卡牌。（在这个随从进入战场后，自己战场上的空位需有3个以上才可发动3次葬送）
**结论**
通过

---

### 130541030 《深渊超越者·薇丝凯丽亚》
**PyAST**
```
card 130541030 "深渊超越者·薇丝凯丽亚" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        if ctr:necromancy_total >= 10:
            evolve $self
        if ctr:necromancy_total >= 20:
            deal 4 damage to opponent:leader
            restore 4 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
毁灭  / 入场曲 如果「这场对战中，自己已发动的唤灵 合计数值」为10以上，则会使这个随从进化。如果为20以上，则会给予敌方的主战者4点伤害。回复自己的主战者4点生命值。
**结论**
通过

---

### 130611010 《琴键恶魔》
**PyAST**
```
card 130611010 "琴键恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
        else:
            deal 1 damage to self:leader
            deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
守护  / 入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。此行动将进行2次。如果狂乱 状态已发动，则会使这个随从进化。
**结论**
通过

---

### 130611020 《开眼魔人》
**PyAST**
```
card 130611020 "开眼魔人" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        deal 2 damage to opponent:leader
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
入场曲 给予1个敌方的随从4点伤害，并给予敌方的主战者2点伤害。抽取1张卡牌。
**结论**
通过

---

### 130611030 《邪恶的收藏家》
**PyAST**
```
card 130611030 "邪恶的收藏家" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 吸血鬼
        buff self:hand<Card> All where has clan 吸血鬼 +1/+1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 随机将1张暗夜眷属随从卡，由自己的牌堆抽取到手牌中。给予该卡牌+1/+1效果。
**结论**
通过

---

### 130614010 《本能的乱击》
**PyAST**
```
card 130614010 "本能的乱击" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        repeat 2 times:
            deal 3 damage to opponent:board<Follower> Random(1)
        if is Vengeance(self:leader):
            deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
随机给予2个敌方的随从3点伤害。 / 如果反击 状态已发动，则会给予敌方的主战者3点伤害。
**结论**
通过

---

### 130621010 《亚乌纳斯》
**PyAST**
```
card 130621010 "亚乌纳斯" (Follower, clan=吸血鬼, cost=4, atk=1, life=2, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900641410):
        evolve $trigger
    fanfare:
        summon 1 #900641410
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
每当毒蛇进入自己的战场时，使该随从进化。 / 入场曲 召唤1只毒蛇到战场上。
**结论**
通过

---

### 130621020 《欲杯诱惑者》
**PyAST**
```
card 130621020 "欲杯诱惑者" (Follower, clan=吸血鬼, cost=2, atk=0, life=1, rarity=3):
    on_enter on(self:board<Follower> All where base_card_id==900611160):
        grant_keyword drain to $trigger
        deal 1 damage to self:leader
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #900611160
        else:
            summon 1 #900611160
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
每当恶魔进入自己的战场时，给予该随从虹吸 效果。给予自己的主战者1点伤害。 / 入场曲 召唤1个恶魔到战场上。 / 爆能强化 4； 由原本的1个转变为2个。
**结论**
通过

---

### 130624010 《银箭狙击》
**PyAST**
```
card 130624010 "银箭狙击" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:wrath >= 7:
            deal 3 damage to opponent:leader
        else:
            deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
随机给予1个敌方的随从3点伤害。 / 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会给予敌方的主战者3点伤害。
**结论**
通过

---

### 130631010 《恶名昭彰的战将》
**PyAST**
```
card 130631010 "恶名昭彰的战将" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=3):
    fanfare [enhance(8)]:
        add_to_hand 2 #900641420
        set_cost self:hand<Card> All where base_card_id==900641420 to 1
        if ctr:pp_at_play >= 8:
            grant_keyword storm to self:hand<Card> All where base_card_id==900641420
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
入场曲 增加2张虐毒巨蛇卡牌到手牌中。使自己手牌中全部的虐毒巨蛇卡牌费用转变为1。 / 爆能强化 8； 给予自己手牌中全部的虐毒巨蛇卡牌疾驰 效果。
**结论**
通过

---

### 130631020 《赫尔薇尔》
**PyAST**
```
card 130631020 "赫尔薇尔" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 7 damage to opponent:board<Follower> All
            restore 7 life to self:leader
            draw 2
        else:
            deal 4 damage to opponent:board<Follower> All
            restore 4 life to self:leader
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 5费）。
**原文描述**
入场曲 给予敌方的随从全体4点伤害。回复自己的主战者4点生命值。抽取1张卡牌。 / 爆能强化 7； 由原本的4点伤害转变为7点伤害。由原本的回复4点转变为回复7点。由原本的1张转变为2张。
**结论**
通过

---

### 130634010 《饲育从魔》
**PyAST**
```
card 130634010 "饲育从魔" (Spell, clan=吸血鬼, cost=2, rarity=2):
    fuse: any:board All
    on_fuse:
        if ctr:wrath >= 7:
            transform $self into #900634010
    on_play:
        deal 1 damage to self:leader
        draw 1
        grant_ability to self:leader:
            turn_start turn=Self:
                deal 1 damage to self:leader
                draw 1
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
如果狂乱 状态已发动，则可发动融合 效果。 / 融合 ； 卡牌 / 与这张卡牌进行融合 时，使这张卡牌融合变身 为养育暗夜伯爵。 / ----------  / 给予自己的主战者1点伤害。抽取1张卡牌。 / 下个自己的回合开始时，给予自己的主战者1点伤害。抽取1张卡牌。
**结论**
通过

---

### 130641010 《日暮猎人·黎昂与艾尔弗》
**PyAST**
```
card 130641010 "日暮猎人·黎昂与艾尔弗" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All
    on_fuse:
        if ctr:evolve_count >= 5:
            transform $self into #900641400
    keywords: [ward]
    clash:
        deal 1 damage to $opposing
    on_evolve on(self:board<Follower> other All):
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
如果「这场对战中，自己的随从进化的次数」为5次以上，则可发动融合 效果。 / 融合 ； 卡牌 / 与这张卡牌进行融合 时，使这张卡牌融合变身 为幽暗狩猎者·黎昂与艾尔弗。 / ----------  / 守护  / 交战时 给予与这个随从交战的敌方随从1点伤害。 / 自己的回合中，当自己的其他随从进化时，使这个随从进化。
**结论**
通过

---

### 130641020 《狄亚波罗斯·欢愉》
**PyAST**
```
card 130641020 "狄亚波罗斯·欢愉" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=4):
    keywords: [rush]
    fanfare:
        deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
突进  / 入场曲 给予自己的主战者1点伤害。
**结论**
通过

---

### 130641030 《薄暮狼人·露茱与葳露》
**PyAST**
```
card 130641030 "薄暮狼人·露茱与葳露" (Follower, clan=吸血鬼, cost=6, atk=2, life=4, rarity=4):
    keywords: [rush, bane]
    on_destroy turn=Self max=5 on(opponent:board<Follower> All):
        reset_attack $self
    strike:
        if not is CurrentAttackHitLeader($trigger):
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            deal 1 damage to self:leader
    fanfare:
        grant_ability to self:leader:
            on_damaged turn=Self max=5 on(self:leader):
                deal 1 damage to opponent:leader
                restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
突进  / 毁灭  / 自己的回合中，每当敌方的随从被破坏时，使这个随从转变为未攻击状态。1回合内的上限为5次。 / 攻击时 如果对随从进行攻击，则会获得「使下一次受到的伤害转变为0」效果。给予自己的主战者1点伤害。 / 入场曲 这场对战中，给予自己的主战者「自己的回合中，每当自己的主战者受到伤害时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。1回合内的上限为5次」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 130711010 《寻觅美食的月兔妖》
**PyAST**
```
card 130711010 "寻觅美食的月兔妖" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        tutor self:deck<Amulet> Random(1) where has state HasCountdown
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
入场曲 随机将1张「有吟唱 效果的护符卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130711020 《配送翼人》
**PyAST**
```
card 130711020 "配送翼人" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=1):
    keywords: [storm]
    strike:
        draw 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #130711020
            evolve self:board<Follower> All where (base_card_id==130711020 and not is Evolved)
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
疾驰  / 攻击时 抽取1张卡牌。 / 入场曲 爆能强化 7； 召唤1个配送翼人到战场上。使自己未进化的配送翼人全部进化。
**结论**
通过

---

### 130713010 《寂寥月光》
**PyAST**
```
card 130713010 "寂寥月光" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(2)
    fanfare:
        debuff opponent:board<Follower> All -2/-2
    last_words:
        debuff opponent:board<Follower> All -2/-2
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
吟唱 2 / 入场曲 谢幕曲 给予敌方的随从全体-2/-2效果。
**结论**
通过

---

### 130713020 《挑选果实》
**PyAST**
```
card 130713020 "挑选果实" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(4)
    on_evolve turn=Self max=1 on(self:board<Follower> All):
        summon 1 #120721010
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
吟唱 4 / 自己的随从进化时，召唤1个圣杖月兔妖到战场上，此效果每个自己的回合仅限发动1次。
**结论**
通过

---

### 130721010 《黄水晶耀兔》
**PyAST**
```
card 130721010 "黄水晶耀兔" (Follower, clan=主教, cost=3, atk=1, life=3, rarity=2):
    fanfare:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has clan 主教 and prop:Attack == 2)
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
入场曲 随机将2种「攻击为2的主教随从卡」各1张，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130721020 《战装月兔妖》
**PyAST**
```
card 130721020 "战装月兔妖" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 2 life to self:leader
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
入场曲 破坏1个敌方的随从。回复自己的主战者2点生命值。抽取1张卡牌。
**结论**
通过

---

### 130724010 《定罪的祷告》
**PyAST**
```
card 130724010 "定罪的祷告" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        restore 1 life to self:leader
        restore 1 life to opponent:leader
        draw 1
        grant_ability to opponent:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
使1个敌方的随从消失。 / 回复双方的主战者1点生命值。自己与敌方各抽取1张卡牌。
**结论**
通过

---

### 130731010 《灵鼠族妙厨》
**PyAST**
```
card 130731010 "灵鼠族妙厨" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        restore 1 life to self:leader
        if ctr:evolve_count >= 3:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
入场曲 给予1个敌方的随从1点伤害。回复自己的主战者1点生命值。如果「这场对战中，自己的随从进化的次数」为3次以上，则会使这个随从进化。
**结论**
通过

---

### 130732010 《翅翼的光明》
**PyAST**
```
card 130732010 "翅翼的光明" (Amulet, clan=主教, cost=2, rarity=2):
    fuse: any:board All where has clan 主教
    on_fuse:
        if ctr:fuse_count >= 2:
            transform $self into #900734010
    on_play on(self:hand<Amulet> All):
        advance_countdown $trigger by 1
    fanfare:
        if count(self:board<Amulet> other All where base_card_id==130732010) > 0:
            draw 1
            destroy $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
融合 ； 主教卡 / 与这张卡牌进行融合 时，如果一次的张数为2张以上，则会使这张卡牌融合变身 为展翼的灯火。 / ----------  / 每当自己使用护符卡时，使该护符减少1回合吟唱。 / 入场曲 如果自己的战场上有其他的翅翼的光明，则会抽取1张卡牌。破坏这个护符。
**结论**
通过

---

### 130733010 《振翅的祈愿》
**PyAST**
```
card 130733010 "振翅的祈愿" (Amulet, clan=主教, cost=6, rarity=3):
    on_destroy turn=Self on(self:board<Amulet> All):
        reduce_cost $self by 1
    countdown(1)
    last_words:
        summon 2 #900711470
        grant_keyword ward to self:board<Follower> All where base_card_id==900711470
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
每当自己的护符被破坏时，使自己手牌中的这张卡牌费用-1。 / ----------  / 吟唱 1 / 谢幕曲 召唤2只金刚神鹰到战场上。给予上述随从守护 效果。
**结论**
通过

---

### 130741010 《契约之双天使》
**PyAST**
```
card 130741010 "契约之双天使" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=4):
    fuse: any:board All where has clan 主教
    on_fuse:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 10:
            transform $self into #900744010
    turn_end turn=Self:
        if count(self:cemetery<Amulet> history=DestroyedThisTurn All) > 0:
            bounce $self
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
融合 ； 主教卡 / 与这张卡牌进行融合 时，如果本次对战中自己已被破坏的护符数为10以上，则会使这张卡牌融合变身 为誓约之炽天使。 / ----------  / 自己的回合结束时，如果本回合中已有自己的护符被破坏，则会使这张卡牌返回手牌中。 / 入场曲 使1个自己的护符减少1回合吟唱。
**结论**
通过

---

### 130741020 《丹泉石定罪者》
**PyAST**
```
card 130741020 "丹泉石定罪者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [storm]
    turn_end turn=Self:
        restore 1 life to self:leader
        restore 1 life to opponent:leader
    on_buff turn=Self max=1 on($self):
        grant_keyword untouchable to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
疾驰  / 自己的回合结束时，回复双方的主战者1点生命值。 / 当这个随从的攻击或生命值因能力而获得+效果时，到敌方的回合结束为止获得「敌方的能力无法指定此卡牌」效果。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 130743010 《咏唱：圣蛇的加护》
**PyAST**
```
card 130743010 "咏唱：圣蛇的加护" (Amulet, clan=主教, cost=3, rarity=3):
    countdown(1)
    fanfare:
        modes Choose(pick=1):
            option 1:
                summon 1 #900711530
            option 2:
                summon 1 #130743010
    turn_end turn=Self:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 10:
            deal 3 damage to opponent:board<Follower> Random(1)
            restore 3 life to self:leader
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
            restore 1 life to self:leader
        select self:board<Follower> Random(1)
        buff $selected +2/+2
        grant_keyword untouchable to $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
·白蛇 / ·咏唱：圣蛇的加护 / 入场曲 使1张抉择 所指定的卡牌进入战场。 / ----------  / 吟唱 1 / 自己的回合结束时，随机给予1个敌方的随从1点伤害。回复自己的主战者1点生命值。如果本次对战中自己已被破坏的护符数为10以上，则会由原本的1点伤害转变为3点伤害。由原本的回复1点转变为回复3点。随机给予1个自己的随从+2/+2与「敌方的能力无法指定此卡牌」效果。
**结论**
通过

---

### 130811010 《校准枪手》
**PyAST**
```
card 130811010 "校准枪手" (Follower, clan=复仇者, cost=3, atk=1, life=2, rarity=1):
    keywords: [storm, bane]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #130811010
            evolve self:board<Follower> All where (base_card_id==130811010 and not is Evolved)
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
疾驰  / 毁灭  / 入场曲 爆能强化 8； 召唤2个校准枪手到战场上。使自己未进化的校准枪手全部进化。
**结论**
通过

---

### 130811020 《怀梦人偶》
**PyAST**
```
card 130811020 "怀梦人偶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        pass
    last_words:
        add_to_hand 1 #900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 谢幕曲 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 130811030 《玩赏的操纵者》
**PyAST**
```
card 130811030 "玩赏的操纵者" (Follower, clan=复仇者, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #900811280
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
入场曲 增加2张改良型·悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 130814010 《傀儡的茶会》
**PyAST**
```
card 130814010 "傀儡的茶会" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        add_to_hand 1 #900811010
        buff self:hand<Card> All where base_card_id==900811010 +3/+3
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            grant_keyword drain to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
增加1张悬丝傀儡卡牌到手牌中。给予该卡牌+3/+3效果。 / 如果本次对战中自己已被破坏的随从数为10个以上，则会使其获得虹吸 效果。
**结论**
通过

---

### 130821010 《权谋的主使者》
**PyAST**
```
card 130821010 "权谋的主使者" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
入场曲 如果共鸣 状态已发动，则会使这个随从进化。
**结论**
通过

---

### 130821020 《秘银信使》
**PyAST**
```
card 130821020 "秘银信使" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) <= 5:
            spawn 2 #900811070 to Deck
        else:
            spawn 2 #900841430 to Deck
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 如果「自己在这场对战中增加到牌堆中的创造物随从卡」为5张以下，则会增加2张增殖的创造物卡牌到牌堆中。使其全数费用转变为1。如果为6张以上，则会增加2张迅袭的创造物卡牌到牌堆中。使其全数费用转变为1。回复自己的能量点 1点。
**结论**
通过

---

### 130824010 《人造体的诞生》
**PyAST**
```
card 130824010 "人造体的诞生" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play:
        spawn 2 #900811040 to Deck
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) <= 5:
                    draw 1
                else:
                    tutor self:deck<Follower> Random(1) where has trait 创造物
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
增加2张解析的创造物卡牌到牌堆中。 / 本回合结束时，如果「自己在这场对战中增加到牌堆中的创造物随从卡」为5张以下，则会抽取1张卡牌。如果为6张以上，则会随机将1张创造物随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130831010 《知性惠施者》
**PyAST**
```
card 130831010 "知性惠施者" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=3):
    accelerate #130831010 (cost=1):
        on_play:
            select self:board<Card> Choose(1) where has trait 创造物
            destroy $selected
            deal 4 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
    keywords: [ward]
    fanfare:
        draw 2
        reduce_cost self:hand<Card> All where has trait 创造物 by 1
```
**真实效果**
已逐卡阅读 PyAST（复仇者 6费）。
**原文描述**
激奏 1； 破坏1张自己战场上的创造物卡。随机给予1个敌方的随从4点伤害。给予敌方的主战者2点伤害。 / ----------  / 守护  / 入场曲 抽取2张卡牌。使自己手牌中全部的创造物卡费用-1。
**结论**
通过

---

### 130831020 《忌讳的雕像》
**PyAST**
```
card 130831020 "忌讳的雕像" (Follower, clan=复仇者, cost=3, atk=7, life=7, rarity=3):
    keywords: [cannot_evolve_with_ep, cannot_attack]
    fanfare [enhance(6)]:
        draw 1
        if ctr:pp_at_play >= 6:
            counter pp by 3
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 无法进行攻击。 / 当自己以爆能强化 效果使用其他卡牌时，使这个随从进化。使这个随从的攻击/生命值转变为X/X。X为「该爆能强化 的数值」。 / 入场曲 抽取1张卡牌。 / 爆能强化 6； 回复自己的能量点 3点。使这个随从进化。
**结论**
通过

---

### 130834010 《烈火连珠》
**PyAST**
```
card 130834010 "烈火连珠" (Spell, clan=复仇者, cost=1, rarity=3):
    fuse: any:board All where has clan 复仇者
    on_fuse:
        if prop:DeckCount % 2 == 0:
            transform $self into #900834010
    on_play:
        select opponent:board<Follower> Choose(1)
        silence $selected
        deal 1 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
融合 ； 超越者卡 / 与这张卡牌进行融合 时，如果共鸣 状态已发动，则会使这张卡牌融合变身 为炽焰连珠。 / ----------  / 使1个敌方的随从失去所有能力（攻击/生命值的效果不受影响）。给予该随从1点伤害。
**结论**
通过

---

### 130841010 《真纯的原型·阿纪尔》
**PyAST**
```
card 130841010 "真纯的原型·阿纪尔" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=4):
    fuse: any:board All where has clan 复仇者
    on_fuse:
        if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) >= 6:
            transform $self into #900841510
        else:
            spawn 2 #900811040 to Deck
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 创造物 and base_card_id != 130841010)
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
融合 ； 超越者卡 / 与这张卡牌进行融合 时，如果「自己在这场对战中增加到牌堆中的创造物随从卡」为5张以下，则会增加2张解析的创造物卡牌到牌堆中。如果为6张以上，则会使这张卡牌融合变身 为纯真的模范·阿纪尔。 / ----------  / 入场曲 随机将1张创造物随从卡（真纯的原型·阿纪尔除外），由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 130841020 《人造乐园》
**PyAST**
```
card 130841020 "人造乐园" (Follower, clan=复仇者, cost=7, atk=0, life=10, rarity=4):
    keywords: [ward]
    turn_end turn=Self:
        if ctr:turn_play % 2 == 1:
            deal 7 damage to opponent:leader
            restore 7 life to self:leader
        else:
            draw 4
            reduce_cost self:hand<Card> Random(4) by 4
```
**真实效果**
已逐卡阅读 PyAST（复仇者 7费）。
**原文描述**
守护  / 自己的回合结束时，如果这个随从的攻击为奇数，则会给予敌方的主战者7点伤害。回复自己的主战者7点生命值。如果为偶数，则会抽取4张卡牌。使上述卡牌费用-4。 / 入场曲 指定2个其他的随从，并将其破坏。获得+X/+0效果。X为「被指定的随从的攻击之合计数值」。
**结论**
通过

---

### 130841030 《万千枪炮·安塔妮特》
**PyAST**
```
card 130841030 "万千枪炮·安塔妮特" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 中立
        spawn_copy 1 of $selected to Hand
        spawn_copy 1 of $selected to Deck
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 指定1张自己手牌中的中立卡，并增加1张同名的卡牌到手牌中。增加1张同名的卡牌到牌堆中。
**结论**
通过

---

### 720131010 《繁荣的栽植者》
**PyAST**
```
card 720131010 "繁荣的栽植者" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) >= 2:
            destroy self:board<Follower> other Random(2)
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
入场曲 如果自己战场上的其他随从数为2个以上，则会破坏其中2个随从，并抽取2张卡牌。
**结论**
通过

---

### 720731010 《灵鼠族妙厨》
**PyAST**
```
card 720731010 "灵鼠族妙厨" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        restore 1 life to self:leader
        if ctr:evolve_count >= 3:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
入场曲 给予1个敌方的随从1点伤害。回复自己的主战者1点生命值。如果「这场对战中，自己的随从进化的次数」为3次以上，则会使这个随从进化。
**结论**
通过

---

### 721141010 《修剪的罪人·曲千代》
**PyAST**
```
card 721141010 "修剪的罪人·曲千代" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [free_evolve]
    fanfare:
        counter combo by 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
不消费进化点即可进化。（1回合中依旧只能进化1张卡牌） / 入场曲 使本回合中已使用的卡牌张数+1。
**结论**
通过

---

### 721241010 《出航的罪人·巴巴洛丝》
**PyAST**
```
card 721241010 "出航的罪人·巴巴洛丝" (Follower, clan=皇室护卫, cost=4, atk=5, life=3, rarity=4):
    fuse: any:board All where has trait 财宝
    on_fuse:
        grant_keyword free_evolve to $self
    fanfare [enhance(7)]:
        add_to_hand 1 #900211370
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            counter pp by 3
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
融合 ； 财宝卡 / 与这张卡牌进行融合 时，获得「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌） / ----------  / 入场曲 增加1张战栗的海贼旗卡牌到手牌中。如果自己在这场对战中融合 或已使用的财宝卡张数合计为7张以上，则会回复自己的能量点 3点。 / 入场曲 爆能强化 7； 获得疾驰 效果。
**结论**
通过

---

### 721541010 《双魂的永恒·关德温》
**PyAST**
```
card 721541010 "双魂的永恒·关德温" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    crystallize #721541010 (cost=1):
        countdown(8)
        on_burial_rite turn=Self on(self:leader):
            advance_countdown $self by 1
        fanfare:
            burial_rite 1 -> $b
            if count($b) > 0:
                deal 2 damage to opponent:board<Follower> Random(1)
                draw 1
        last_words:
            reanimate(4)
    keywords: [ward]
    fanfare:
        reanimate(10)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 7费）。
**原文描述**
结晶 1； 吟唱 8 / 每当自己发动葬送 时，使这个护符减少1回合吟唱。 / 入场曲 如果葬送 已发动，则会随机给予1个敌方的随从2点伤害。抽取1张卡牌。 / 谢幕曲 发动亡者召还 4。 / ----------  / 守护  / 入场曲 发动亡者召还 10（双魂的永恒·关德温除外）。如果该卡牌拥有入场曲 能力（抉择 与指定对象的能力除外），则使其发动1次。
**结论**
通过

---

### 120311030 《魔幻松鼠》
**PyAST**
```
card 120311030 "魔幻松鼠" (Follower, clan=巫师 cost=2, atk=1, life=1, rarity=1, token):
    fanfare:
        draw 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 120721010 《圣杖月兔妖》
**PyAST**
```
card 120721010 "圣杖月兔妖" (Follower, clan=主教 cost=4, atk=1, life=1, rarity=1, token):
    keywords: [storm, ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 125311010 《聪颖的猫头鹰》
**PyAST**
```
card 125311010 "聪颖的猫头鹰" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    fanfare:
        spellboost self:hand All by 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 126311010 《奇幻城堡》
**PyAST**
```
card 126311010 "奇幻城堡" (Follower, clan=巫师 cost=3, atk=1, life=2, rarity=1, token):
    keywords: [ward]
    fanfare:
        summon 2 #900311090
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211260 《重装骑士》
**PyAST**
```
card 900211260 "重装骑士" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211320 《王城守卫》
**PyAST**
```
card 900211320 "王城守卫" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211370 《战栗的海贼旗》
**PyAST**
```
card 900211370 "战栗的海贼旗" (Amulet, clan=皇室护卫 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        summon 1 #900211360
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311090 《奇幻士兵》
**PyAST**
```
card 900311090 "奇幻士兵" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311120 《大地之魔片》
**PyAST**
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441290 《龙武装甲》
**PyAST**
```
card 900441290 "龙武装甲" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811070 《增殖的创造物》
**PyAST**
```
card 900811070 "增殖的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811280 《改良型·悬丝傀儡》
**PyAST**
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841430 《迅袭的创造物》
**PyAST**
```
card 900841430 "迅袭的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611160 《恶魔》
**PyAST**
```
card 900611160 "恶魔" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711470 《金刚神鹰》
**PyAST**
```
card 900711470 "金刚神鹰" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711480 《圣兽白虎》
**PyAST**
```
card 900711480 "圣兽白虎" (Follower, clan=主教 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm, ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111020 《妖精萤火》
**PyAST**
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141210 《堕天使》
**PyAST**
```
card 900141210 "堕天使" (Follower, clan=中立 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141270 《沉睡之森》
**PyAST**
```
card 900141270 "沉睡之森" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141280 《荆棘之森》
**PyAST**
```
card 900141280 "荆棘之森" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141290 《森之乐队》
**PyAST**
```
card 900141290 "森之乐队" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141300 《乐园妖精·爱怡璃丝》
**PyAST**
```
card 900141300 "乐园妖精·爱怡璃丝" (Follower, clan=精灵 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900144010 《箭雨狂澜》
**PyAST**
```
card 900144010 "箭雨狂澜" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        deal 6 damage to opponent:board<Follower> All
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041460 《怜爱的支配者》
**PyAST**
```
card 900041460 "怜爱的支配者" (Follower, clan=中立 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041470 《顺从的骏马》
**PyAST**
```
card 900041470 "顺从的骏马" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041480 《恩奇杜》
**PyAST**
```
card 900041480 "恩奇杜" (Follower, clan=中立 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211450 《战盾卫士》
**PyAST**
```
card 900211450 "战盾卫士" (Follower, clan=皇室护卫 cost=2, atk=1, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900214010 《气盛猛踢》
**PyAST**
```
card 900214010 "气盛猛踢" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        summon 2 #900211260
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241010 《漆黑曙光·罗莎》
**PyAST**
```
card 900241010 "漆黑曙光·罗莎" (Follower, clan=皇室护卫 cost=7, atk=7, life=7, rarity=1, token):
    keywords: [ward, cannot_destroy, untouchable]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341450 《隐匿的贤者·米德洛》
**PyAST**
```
card 900341450 "隐匿的贤者·米德洛" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341460 《雪人狂战士》
**PyAST**
```
card 900341460 "雪人狂战士" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341470 《雪人》
**PyAST**
```
card 900341470 "雪人" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341480 《雪人骑士》
**PyAST**
```
card 900341480 "雪人骑士" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900344010 《掌握诸天》
**PyAST**
```
card 900344010 "掌握诸天" (Spell, clan=巫师 cost=3, rarity=1, token):
    on_play:
        summon 2 #900311030
        summon 2 #900311120
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441480 《辉龙皇女·伊露玛》
**PyAST**
```
card 900441480 "辉龙皇女·伊露玛" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441490 《龙之斗气》
**PyAST**
```
card 900441490 "龙之斗气" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        counter pp by 2
        draw 1
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900444010 《龙人的豪钓》
**PyAST**
```
card 900444010 "龙人的豪钓" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        discover 2 from self:cemetery<Card> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand where has clan 龙
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511440 《傀儡》
**PyAST**
```
card 900511440 "傀儡" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900534010 《生命耀光》
**PyAST**
```
card 900534010 "生命耀光" (Spell, clan=死灵术士 cost=3, rarity=1, token):
    on_play:
        draw 3
        restore 3 life to self:leader
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541040 《全死裁定者》
**PyAST**
```
card 900541040 "全死裁定者" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward, bane]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541050 《灵魂收割者》
**PyAST**
```
card 900541050 "灵魂收割者" (Follower, clan=死灵术士 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900634010 《养育暗夜伯爵》
**PyAST**
```
card 900634010 "养育暗夜伯爵" (Spell, clan=吸血鬼 cost=2, rarity=1, token):
    on_play:
        summon 2 #900611160
        restore 3 life to self:leader
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641400 《幽暗狩猎者·黎昂与艾尔弗》
**PyAST**
```
card 900641400 "幽暗狩猎者·黎昂与艾尔弗" (Follower, clan=吸血鬼 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward, storm]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641410 《毒蛇》
**PyAST**
```
card 900641410 "毒蛇" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641420 《虐毒巨蛇》
**PyAST**
```
card 900641420 "虐毒巨蛇" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush, bane]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711530 《白蛇》
**PyAST**
```
card 900711530 "白蛇" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900734010 《展翼的灯火》
**PyAST**
```
card 900734010 "展翼的灯火" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        draw 1
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900744010 《誓约之炽天使》
**PyAST**
```
card 900744010 "誓约之炽天使" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward, storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900834010 《炽焰连珠》
**PyAST**
```
card 900834010 "炽焰连珠" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        silence $selected
        deal 3 damage to $selected
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841510 《纯真的模范·阿纪尔》
**PyAST**
```
card 900841510 "纯真的模范·阿纪尔" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211360 《巡洋突击兵》
**PyAST**
```
card 900211360 "巡洋突击兵" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [rush]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
