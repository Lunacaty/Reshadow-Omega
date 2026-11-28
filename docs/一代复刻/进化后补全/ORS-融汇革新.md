# 融汇革新（ORS） · 进化后效果补全与审阅

> 进度：84 / 84（通过 84 / 错误 0 / 悬置 0）

---

### 130011010 《草原战士》
**PyAST**
```
card 130011010 "草原战士" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=2):
    keywords: [rush]
    last_words:
        summon 1 #900012020
    evolve:
        summon 1 #130011010
```
**真实效果**
进化后身材为标准 6/5；保留突进与谢幕曲（召唤 1 个顺从的骏马 `#900012020` 到战场上）；进化时召唤 1 个草原战士（`#130011010`）到战场上。
**原文描述**
进化后 6/5：突进 
谢幕曲 召唤1个顺从的骏马到战场上。
进化时 召唤1个草原战士到战场上。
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
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 130021010 《漆黑使徒》
**PyAST**
```
card 130021010 "漆黑使徒" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    evolve:
        destroy opponent:board<Follower> All where has state Buffed
```
**真实效果**
进化后身材为标准 4/4；保留突进；进化时破坏全部具有增益状态（攻击或生命值因能力而获得+效果）的敌方随从。
**原文描述**
进化后 4/4：突进 
进化时 破坏全部攻击或生命值因能力而获得+效果的敌方随从。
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
            transform $t into #900031020
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==900031020
        buff $selected +2/+0
```
**真实效果**
进化后身材为标准 3/3；进化时选择 1 个自己的堕天使（`#900031020`），给予其 +2/+0 效果。
**原文描述**
进化后 3/3：进化时 给予1个自己的堕天使+2/+0效果。
**结论**
通过

---

### 130031020 《污浊的天兵》
**PyAST**
```
card 130031020 "污浊的天兵" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Spell> Random(1) where has clan 中立
    evolve:
        summon 1 #900031020
```
**真实效果**
进化后身材为标准 5/5；进化时召唤 1 个堕天使（`#900031020`）到战场上。
**原文描述**
进化后 5/5：进化时 召唤1个堕天使到战场上。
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
            transform $self into #920041010
    fanfare:
        if ctr:fuse_count >= 1 and ctr:ep@self > ctr:ep@opp:
            gain_max_pp 1
    evolve:
        debuff opponent:board<Follower> All -2/-2
```
**真实效果**
进化后身材为标准 5/5；进化时给予敌方场上全体随从 -2/-2 效果。
**原文描述**
进化后 5/5：进化时 给予敌方的随从全体-2/-2效果。
**结论**
通过

---

### 130041020 《半神·吉尔伽美什》
**PyAST**
```
card 130041020 "半神·吉尔伽美什" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    keywords: [storm]
    fanfare:
        summon 1 #109811030
        counter X on $self = count(opponent:board<Follower> All)
        destroy opponent:board<Follower> Random(2)
        draw ctr:X
```
**真实效果**
进化后身材为标准 8/8；保留疾驰。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 6/6；保留常驻触发能力（每当妖精进入自己的战场时，给予敌方主战者 1 点伤害并回复自己主战者 1 点生命值）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130111020 《眺望的精灵》
**PyAST**
```
card 130111020 "眺望的精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    evolve:
        add_to_hand 2 #900111020
```
**真实效果**
进化后身材为标准 4/4；保留突进；进化时增加 2 张妖精萤火（`#900111020`）到手牌中。
**原文描述**
进化后 4/4：突进 
进化时 增加2张妖精萤火卡牌到手牌中。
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 4/3；保留疾驰；进化时选择 1 个敌方随从，给予其 3 点伤害。
**原文描述**
进化后 4/3：疾驰 
进化时 给予1个敌方的随从3点伤害。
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
    evolve:
        summon 1 #900541070
```
**真实效果**
进化后身材为标准 5/5；保留守护；进化时召唤 1 个被藏匿的财宝（`#900541070`）到战场上。
**原文描述**
进化后 5/5：守护 
进化时 召唤1个被藏匿的财宝到战场上。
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
                add_to_hand 1 #101113010
            option 2:
                add_to_hand 1 #105123010
            option 3:
                add_to_hand 1 #105112010
        reduce_cost self:hand<Card> All where (base_card_id==900141270 or base_card_id==900141280 or base_card_id==900141290) by 1
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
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
    strike if $self is Evolved:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；进化后攻击时回复自己的主战者 2 点生命值。
**原文描述**
进化后 4/4：攻击时 回复自己的主战者2点生命值。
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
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
            summon 1 #105711030
        evolve self:board<Follower> All where base_card_id==900711480
```
**真实效果**
进化后身材为标准 8/8；保留疾驰与毁灭。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130211010 《双刃剑士》
**PyAST**
```
card 130211010 "双刃剑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #130211010
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 130211020 《猛碎勇士》
**PyAST**
```
card 130211020 "猛碎勇士" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=2):
    keywords: [rush]
    on_destroy turn=Self max=5 on(opponent:board<Follower> All):
        deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 7/8；保留突进与常驻触发能力（自己回合中，每当敌方随从被破坏时随机给予 1 个敌方随从 5 点伤害，1 回合上限 5 次）。
**原文描述**
进化后 7/8：与进化前能力相同。
**结论**
通过

---

### 130211030 《宫廷骑士》
**PyAST**
```
card 130211030 "宫廷骑士" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if ctr:rally >= 10:
            summon 1 #900211030
        else:
            summon 1 #900211020
```
**真实效果**
进化后身材为标准 4/5；无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 130221010 《盘上独裁者》
**PyAST**
```
card 130221010 "盘上独裁者" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword rush to $trigger
    evolve:
        summon 3 #900211010
```
**真实效果**
进化后身材为标准 4/4；保留常驻触发能力（每当士兵随从进入自己战场时给予该随从突进）；进化时召唤 3 个骑士（`#900211010`）到战场上。
**原文描述**
进化后 4/4：每当士兵随从进入自己的战场时，给予该随从突进 效果。
进化时 召唤3个骑士到战场上。
**结论**
通过

---

### 130221020 《枪兵部队长》
**PyAST**
```
card 130221020 "枪兵部队长" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    keywords: [storm]
    fanfare:
        if ctr:rally >= 10:
            select self:board<Follower> Choose(1) where has trait 士兵
            buff $selected +1/+0
```
**真实效果**
进化后身材为标准 3/3；保留疾驰。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130231010 《冰结骑士》
**PyAST**
```
card 130231010 "冰结骑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=4, rarity=3):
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
进化后身材为标准 3/6；保留谢幕曲（下个自己回合开始时从牌堆随机抽取 1 张英雄随从卡到手牌中）。
**原文描述**
进化后 3/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130231020 《避忌的佣兵》
**PyAST**
```
card 130231020 "避忌的佣兵" (Follower, clan=皇家护卫, cost=7, atk=5, life=5, rarity=3):
    keywords: [not_be_attacked]
    turn_end turn=Self:
        deal 5 damage to opponent:board<Follower> All
        deal 5 damage to opponent:leader
    fanfare:
        if ctr:rally >= 10:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 7/7；保留无法被攻击与自己回合结束时对敌方主战者及敌方全体随从造成 5 点伤害的能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130241010 《漆黑残光·罗莎》
**PyAST**
```
card 130241010 "漆黑残光·罗莎" (Follower, clan=皇家护卫, cost=6, atk=6, life=6, rarity=4):
    fuse: any:board All where has kind Follower
    on_fuse:
        if event_amount >= 3:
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
进化后身材为标准 8/8；保留守护、能力无法破坏及使能力所受伤害变为 0 的光环效果。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130241020 《富丽的美剑士》
**PyAST**
```
card 130241020 "富丽的美剑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=4):
    fanfare:
        if has clan 精灵(opponent:leader) or has clan 皇室护卫(opponent:leader) or has clan 巫师(opponent:leader) or has clan 吸血鬼(opponent:leader):
            grant_keyword ward to $self
        else:
            grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        draw 1
        if ctr:rally >= 10:
            recover_ep 1
    evolve:
        if ctr:rally >= 20:
            deal 4 damage to opponent:board<Follower> All
            deal 4 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 3/5；进化时给予敌方主战者与敌方全体随从 2 点伤害，若协作 20 已达成则改为 4 点伤害。
**原文描述**
进化后 3/5：进化时 给予敌方的主战者与敌方的随从全体2点伤害。协作 20； 由原本的2点伤害转变为4点伤害。
**结论**
通过

---

### 130241030 《诛戮狂武士》
**PyAST**
```
card 130241030 "诛戮狂武士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=4):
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
进化后身材为标准 3/3；保留谢幕曲（将 1 张诛戮狂武士加入手牌并使其费用与身材按本局已破坏数量增加）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 130311010 《装甲雪人》
**PyAST**
```
card 130311010 "装甲雪人" (Follower, clan=巫师, cost=8, atk=8, life=8, rarity=3):
    accelerate #130311010 (cost=2):
        on_play:
            summon 1 #900331020
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900311010
    last_words:
        repeat 3 times:
            summon 1 #900331010
```
**真实效果**
进化后身材为标准 10/10；保留守护与谢幕曲（召唤 3 个雪人骑士到战场上）。
**原文描述**
进化后 10/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130311020 《冷毒魔女》
**PyAST**
```
card 130311020 "冷毒魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [drain]
    fanfare:
        summon 1 #900312010
        if ctr:earth_sigil >= 7:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 4/4；保留虹吸（吸血）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
        summon 1 #900312010
```
**真实效果**
进化后身材为标准 5/5；保留谢幕曲（召唤 1 个大地之魔片 `#900312010` 到战场上）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        if ctr:pp >= 3:
            pay pp(3):
                summon 2 #130321020
        else:
            summon 1 #130321020
```
**真实效果**
进化后身材为标准 6/3；保留突进与攻击时抽 1 张牌并发动 1 次魔力增幅；进化时召唤 1 个水银魔女（`#130321020`），若自己剩余能量点为 3 以上则消费 3 点能量点改为召唤 2 个。
**原文描述**
进化后 6/3：突进 
攻击时 抽取1张卡牌。发动1次魔力增幅。
进化时 召唤1个水银魔女到战场上。如果自己剩余的能量点为3以上，则会消费自己的能量点 3点，并由原本的1个转变为2个。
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
        summon 1 #900312010
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 2
        destroy $selected
        pay earth_sigil(1):
            spawn_copy 1 of $selected to Board
            grant_ability to $created:
                last_words:
                    summon 1 #900312010
```
**真实效果**
进化后身材为标准 4/4；进化时破坏 1 个费用为 2 以下的敌方随从，并发动土之秘术 1：召唤 1 个与之同名的随从到自己战场上，且给予该随从「谢幕曲：召唤 1 个大地之魔片（`#900312010`）到战场上」。
**原文描述**
进化后 4/4：进化时 破坏1个费用为2以下的敌方随从。土之秘术 使1个与之同名的随从进入自己的战场。给予该随从「谢幕曲 召唤1个大地之魔片到战场上」效果。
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
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
    on_evolve on($self):
        grant_ability to self:leader:
            on_earth_rite turn=Self max=1:
                counter pp by event_amount
```
**真实效果**
进化后身材为标准 3/3；这个随从进化时，给予自己主战者本局对战常驻能力「自己回合中消耗蓄积时，回复等于消耗值（`event_amount`）的能量点（每回合上限 1 次）」。
**原文描述**
进化后 3/3：这个随从进化时，这场对战中，给予自己的主战者「当自己消耗蓄积 时，回复自己的能量点 X点。X为消耗的蓄积 值。此效果每个自己的回合仅限发动1次」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 130341030 《埃尔》
**PyAST**
```
card 130341030 "埃尔" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=4):
    fanfare:
        reanimate(ctr:spellboost)
    on_evolve on($self):
        spellboost self:hand All by 2
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
进化后身材为标准 4/3；这个随从进化时，发动 2 次魔力增幅，并给予自己的主战者「使下一次受到的伤害转变为 0」效果。
**原文描述**
进化后 4/3：这个随从进化时，发动2次魔力增幅。给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 130411010 《坚鳞钢鱼》
**PyAST**
```
card 130411010 "坚鳞钢鱼" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=1):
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
进化后身材为标准 5/4；保留突进与守护。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130411020 《无声蛇龙》
**PyAST**
```
card 130411020 "无声蛇龙" (Follower, clan=龙族, cost=7, atk=4, life=7, rarity=1):
    keywords: [storm, not_be_attacked]
    strike:
        restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 6/9；保留疾驰、无法被攻击以及攻击时回复自己主战者 3 点生命值的能力。
**原文描述**
进化后 6/9：与进化前能力相同。
**结论**
通过

---

### 130411030 《护海人鱼》
**PyAST**
```
card 130411030 "护海人鱼" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=2):
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 3:
            restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 3/3；保留守护。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130421010 《追忆的白龙》
**PyAST**
```
card 130421010 "追忆的白龙" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #103424010
    evolve:
        reduce_cost self:hand<Card> Random(1) where base_card_id==103424010 by 4
```
**真实效果**
进化后身材为标准 5/5；进化时随机使自己手牌中 1 张龙之斗气（`#103424010`）费用 -4。
**原文描述**
进化后 5/5：进化时 随机使1张自己手牌中的龙之斗气卡牌费用-4。
**结论**
通过

---

### 130421020 《蜥蜴猎人》
**PyAST**
```
card 130421020 "蜥蜴猎人" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane]
    evolve:
        if ctr:pp >= 2:
            pay pp(2):
                destroy opponent:board<Follower> Random(1) where prop:Attack >= 5
        else:
            destroy opponent:board<Follower> Random(1) where prop:Attack <= 4
```
**真实效果**
进化后身材为标准 4/4；保留毁灭（必杀）；进化时若自己剩余能量点为 2 以上则消费 2 点能量点并随机破坏 1 个攻击力 5 以上的敌方随从，否则随机破坏 1 个攻击力 4 以下的敌方随从。
**原文描述**
进化后 4/4：毁灭 
进化时 随机破坏1个攻击为4以下的敌方随从。如果自己剩余的能量点为2以上，则会消费自己的能量点 2点，并随机破坏1个攻击力为5以上的敌方随从。
**结论**
通过

---

### 130431010 《瑰逸龙人》
**PyAST**
```
card 130431010 "瑰逸龙人" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #900422010
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has trait 武装) >= 4:
            buff $self +2/+0
            grant_keyword storm to $self
            discover 1 from self:cemetery<Follower> history=EnteredThisMatch sort=Cost -desc Random(1) offer=1 to Hand where has trait 武装
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 130431020 《浮华美人鱼》
**PyAST**
```
card 130431020 "浮华美人鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    on_discard on($self):
        restore 3 life to self:leader
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
        restore 1 life to self:leader
    evolve:
        select self:hand Choose(1)
        discard $selected
        draw 1
        restore 1 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；进化时舍弃 1 张自己的手牌，抽取 1 张卡牌，并回复自己主战者 1 点生命值。
**原文描述**
进化后 4/4：进化时 舍弃1张自己的手牌。抽取1张卡牌。回复自己的主战者1点生命值。
**结论**
通过

---

### 130441010 《龙国王女·伊露玛》
**PyAST**
```
card 130441010 "龙国王女·伊露玛" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All where prop:BaseCost >= 7
    on_fuse:
        if ctr:max_pp >= 10:
            transform $self into #900441480
    evolve:
        gain_max_pp 1
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；进化时使自己的能量点最大值 +1，并回复自己的主战者 2 点生命值。
**原文描述**
进化后 4/4：进化时 使自己的能量点最大值+1。回复自己的主战者2点生命值。
**结论**
通过

---

### 130441020 《苦痛之饥饿龙》
**PyAST**
```
card 130441020 "苦痛之饥饿龙" (Follower, clan=龙族, cost=10, atk=10, life=5, rarity=4):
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
进化后身材为标准 12/7；无进化后效果。
**原文描述**
进化后 12/7：(无效果)
**结论**
通过

---

### 130441030 《虚饰之龙》
**PyAST**
```
card 130441030 "虚饰之龙" (Follower, clan=龙族, cost=10, atk=6, life=8, rarity=3):
    keywords: [ward]
    fanfare:
        select self:hand<Follower> Choose(1)
        set_cost $selected to 0 [dur=ThisTurn]
        select self:hand<Spell> Choose(1)
        set_cost $selected to 0 [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 8/10；保留守护。
**原文描述**
进化后 8/10：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 4/4；保留疾驰。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
        summon 1 #900512020
    evolve:
        summon 1 #900512020
```
**真实效果**
进化后身材为标准 5/5；保留常驻触发能力（傀儡进入自己战场时给予突进与毁灭）；进化时召唤 1 个傀儡（`#900512020`）到战场上。
**原文描述**
进化后 5/5：当傀儡进入自己的战场时，给予该随从突进 与毁灭 效果。
进化时 召唤1个傀儡到战场上。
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
进化后身材为标准 5/3；保留突进与攻击时墓场 +2 的能力。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130521010 《苏醒的邪恶》
**PyAST**
```
card 130521010 "苏醒的邪恶" (Follower, clan=死灵术士, cost=3, atk=0, life=1, evolved_attack=4, evolved_life=5, rarity=3):
    fanfare:
        pay shadow(6):
            summon 1 #130521010
    last_words:
        summon 1 #130521010
        evolve $created
    aura if $self is Evolved:
        grant_keyword ward to $self
```
**真实效果**
进化后身材为非标准 4/5；进化后获得守护（注：谢幕曲在进化前后均有，保留不变）。
**原文描述**
进化后 4/5：守护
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
        summon 1 #101521090
```
**真实效果**
进化后身材为标准 6/9；保留突进、守护与谢幕曲（召唤 1 个灵魂收割者 `#101521090` 到战场上）。
**原文描述**
进化后 6/9：与进化前能力相同。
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
进化后身材为标准 4/4；保留守护与谢幕曲（增加 1 张怨灵 `#900511020` 到手牌中）。
**原文描述**
进化后 4/4：与进化前能力相同。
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
    evolve:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            summon 1 #900511020
            draw 1
```
**真实效果**
进化后身材为标准 4/4；进化时若自己战场上有其他随从，破坏其中 1 个随从，召唤 1 个怨灵（`#900511020`）到战场上，并抽取 1 张卡牌。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有其他随从，则会破坏其中1个随从，并召唤1个怨灵到战场上。抽取1张卡牌。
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；进化时选择 1 个敌方随从给予 4 点伤害，并回复自己的主战者 2 点生命值。
**原文描述**
进化后 4/4：进化时 给予1个敌方的随从4点伤害。回复自己的主战者2点生命值。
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
进化后身材为标准 6/6；保留疾驰。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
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
    on_evolve on($self):
        destroy opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
进化后身材为标准 4/4；保留毁灭（必杀）；这个随从进化时随机破坏 1 个敌方随从，并抽取 1 张卡牌。
**原文描述**
进化后 4/4：毁灭 
这个随从进化时，随机破坏1个敌方的随从。抽取1张卡牌。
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
    strike if $self is Evolved:
        deal 2 damage to opponent:board<Follower> All
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 3/5；保留守护；进化后攻击时给予敌方全体随从 2 点伤害，并回复自己的主战者 2 点生命值。
**原文描述**
进化后 3/5：守护 
攻击时 给予敌方的随从全体2点伤害。回复自己的主战者2点生命值。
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        deal 2 damage to opponent:leader
        draw 1
```
**真实效果**
进化后身材为标准 6/8；进化时选择 1 个敌方随从给予 4 点伤害，给予敌方主战者 2 点伤害，并抽取 1 张卡牌。
**原文描述**
进化后 6/8：进化时 给予1个敌方的随从4点伤害，并给予敌方的主战者2点伤害。抽取1张卡牌。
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
进化后身材为标准 3/4；无进化后效果。
**原文描述**
进化后 3/4：(无效果)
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
        summon 1 #900611020
    evolve:
        add_to_hand 1 #115611030
```
**真实效果**
进化后身材为标准 3/4；保留常驻触发能力（每当毒蛇进入自己战场时使其进化）；进化时增加 1 张虐毒巨蛇（`#115611030`）到手牌中。
**原文描述**
进化后 3/4：每当毒蛇进入自己的战场时，使该随从进化。
进化时 增加1张虐毒巨蛇卡牌到手牌中。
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
    evolve:
        summon 1 #900611160
```
**真实效果**
进化后身材为标准 2/3；保留常驻触发能力（每当恶魔进入自己战场时给予其虹吸并对自己主战者造成 1 点伤害）；进化时召唤 1 个恶魔（`#900611160`）到战场上。
**原文描述**
进化后 2/3：每当恶魔进入自己的战场时，给予该随从虹吸 效果。给予自己的主战者1点伤害。
进化时 召唤1个恶魔到战场上。
**结论**
通过

---

### 130631010 《恶名昭彰的战将》
**PyAST**
```
card 130631010 "恶名昭彰的战将" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=3):
    fanfare [enhance(8)]:
        add_to_hand 2 #115611030
        set_cost self:hand<Card> All where base_card_id==900641420 to 1
        if ctr:pp_at_play >= 8:
            grant_keyword storm to self:hand<Card> All where base_card_id==900641420
    evolve:
        reduce_cost self:hand<Card> All where base_card_id==115611030 by 1
```
**真实效果**
进化后身材为标准 6/6；进化时使自己手牌中全部虐毒巨蛇（`#115611030`）费用 -1。
**原文描述**
进化后 6/6：进化时 使自己手牌中全部的虐毒巨蛇卡牌费用-1。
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
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
        if $self is Evolved:
            deal 3 damage to $opposing
        else:
            deal 1 damage to $opposing
    on_evolve on(self:board<Follower> other All):
        evolve $self
```
**真实效果**
进化后身材为标准 4/4；保留守护；进化后交战时给予交战的敌方随从 3 点伤害（进化前为 1 点）。
**原文描述**
进化后 4/4：守护 
交战时 给予与这个随从交战的敌方随从3点伤害。
**结论**
通过

---

### 130641020 《狄亚波罗斯·欢愉》
**PyAST**
```
card 130641020 "狄亚波罗斯·欢愉" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, evolved_attack=6, evolved_life=4, rarity=4):
    keywords: [rush]
    fanfare:
        deal 1 damage to self:leader
    evolve:
        if ctr:wrath >= 7:
            grant_keyword storm to $self
            destroy opponent:board<Follower> All
```
**真实效果**
进化后身材为非标准 6/4；保留突进；进化时若狂乱状态已发动，获得疾驰并破坏全部敌方随从。
**原文描述**
进化后 6/4：突进 
进化时 如果狂乱 状态已发动，则会获得疾驰 效果。破坏全部的敌方随从。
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
进化后身材为标准 4/6；保留突进、毁灭、敌方随从被破坏时重置攻击次数（上限 5 次）以及攻击随从时获得伤害护盾并自伤 1 点的能力。
**原文描述**
进化后 4/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130711010 《寻觅美食的月兔妖》
**PyAST**
```
card 130711010 "寻觅美食的月兔妖" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        tutor self:deck<Amulet> Random(1) where has state HasCountdown
    evolve:
        select self:hand<Amulet> Choose(1) where has state HasCountdown
        reduce_cost $selected by 1
```
**真实效果**
进化后身材为标准 3/5；进化时选择自己手牌中 1 张有吟唱效果的护符卡，使其费用 -1。
**原文描述**
进化后 3/5：进化时 使1张自己手牌中「有吟唱 效果的护符卡」费用-1。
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
进化后身材为标准 4/6；保留疾驰与攻击时抽取 1 张卡牌的能力。
**原文描述**
进化后 4/6：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 3/5；无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 2 life to self:leader
        draw 1
```
**真实效果**
进化后身材为标准 5/7；进化时选择 1 个敌方随从将其破坏，回复自己主战者 2 点生命值，并抽取 1 张卡牌。
**原文描述**
进化后 5/7：进化时 破坏1个敌方的随从。回复自己的主战者2点生命值。抽取1张卡牌。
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
    on_evolve on($self):
        deal 2 damage to opponent:board<Follower> Random(1)
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 3/4；这个随从进化时随机给予 1 个敌方随从 2 点伤害，并回复自己的主战者 2 点生命值。
**原文描述**
进化后 3/4：这个随从进化时，随机给予1个敌方的随从2点伤害。回复自己的主战者2点生命值。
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
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
进化后身材为标准 3/3；保留回合结束时（本回合有己方护符被破坏则回手）的效果；进化时选择 1 个生命值为 3 以下的敌方随从使其消失。
**原文描述**
进化后 3/3：自己的回合结束时，如果本回合中已有自己的护符被破坏，则会使这张卡牌返回手牌中。
进化时 使1个生命值为3以下的敌方随从消失。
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
进化后身材为标准 4/4；保留疾驰、自己回合结束时双方主战者各回复 1 点生命值以及受增益时获得不可指定（至敌方回合结束）的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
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
进化后身材为标准 3/4；保留疾驰与毁灭。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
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
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 4/4；保留谢幕曲（增加 1 张悬丝傀儡 `#900811050` 到手牌中）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130811030 《玩赏的操纵者》
**PyAST**
```
card 130811030 "玩赏的操纵者" (Follower, clan=复仇者, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #900811280
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为标准 6/6；进化时回复自己的能量点 2 点。
**原文描述**
进化后 6/6：进化时 回复自己的能量点 2点。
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
    strike if $self is Evolved:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 6/6；进化后攻击时给予敌方全体随从 4 点伤害。
**原文描述**
进化后 6/6：攻击时 给予敌方的随从全体4点伤害。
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
            spawn 2 #900811100 to Deck
            counter pp by 1
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 8/8；保留守护。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 130831020 《忌讳的雕像》
**PyAST**
```
card 130831020 "忌讳的雕像" (Follower, clan=复仇者, cost=3, atk=7, life=7, evolved_attack=7, evolved_life=7, rarity=3):
    keywords: [cannot_evolve_with_ep, cannot_attack]
    fanfare [enhance(6)]:
        draw 1
        if ctr:pp_at_play >= 6:
            counter pp by 3
            evolve $self
    aura if $self is Evolved:
        grant_keyword ward to $self
    on_evolve on($self):
        remove_keyword cannot_attack from $self
```
**真实效果**
进化后身材为非标准 7/7；进化时移除无法攻击关键字（可以进行攻击），且进化后获得守护。
**原文描述**
进化后 7/7：（可以进行攻击）
守护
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
            transform $self into #920841010
        else:
            spawn 2 #900811030 to Deck
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 创造物 and base_card_id != 130841010)
```
**真实效果**
进化后身材为标准 4/3；无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 130841020 《人造乐园》
**PyAST**
```
card 130841020 "人造乐园" (Follower, clan=复仇者, cost=7, atk=0, life=10, evolved_attack=3, evolved_life=11, rarity=4):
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
进化后身材为非标准 3/11；保留守护与自己回合结束时按条件触发的效果。
**原文描述**
进化后 3/11：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        select self:hand<Card> Choose(1) where has clan 复仇者
        spawn_copy 1 of $selected to Hand
        spawn_copy 1 of $selected to Deck
```
**真实效果**
进化后身材为标准 4/4；进化时选择自己手牌中 1 张复仇者卡，增加 1 张同名卡牌到手牌中并增加 1 张同名卡牌到牌堆中。
**原文描述**
进化后 4/4：进化时 指定1张自己手牌中的超越者卡，并增加1张同名的卡牌到手牌中。增加1张同名的卡牌到牌堆中。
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 721241010 《出航的罪人·巴巴洛丝》
**PyAST**
```
card 721241010 "出航的罪人·巴巴洛丝" (Follower, clan=皇家护卫, cost=4, atk=5, life=3, rarity=4):
    fuse: any:board All where has trait 财宝
    on_fuse:
        grant_keyword free_evolve to $self
    fanfare [enhance(7)]:
        add_to_hand 1 #900214060
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            counter pp by 3
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 7/5；无进化后效果。
**原文描述**
进化后 7/5：(无效果)
**结论**
通过
