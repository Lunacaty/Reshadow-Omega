# RSC 物语重归 · 进化后效果补全与审阅

> 进度：76 / 76（通过 75 / 错误 1 / 悬置 0）

---

### 121741020 《收获的参谋长·喵鲁》
**PyAST**
```
card 121741020 "收获的参谋长·喵鲁" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=4):
    keywords: [rush]
    fanfare:
        deal 1 damage to opponent:board<Follower> Random(1)
        deal 1 damage to opponent:leader
        draw 1
    turn_end zone=Hand turn=Self on($self):
        repeat 9 times:
            if count(self:board<Amulet> All where has state EnteredThisTurn) > 0:
                counter amulet_cnt on $self = count(self:board<Amulet> All where has state EnteredThisTurn)
                if ctr:amulet_cnt >= 3:
                    grant_ability to $self:
                        fanfare:
                            draw 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进（入场曲为随从进场前效果，进化后手牌回合结束能力与进化前一致）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 121321010 《绽花魔术师·玛莉》
**PyAST**
```
card 121321010 "绽花魔术师·玛莉" (Follower, clan=巫师, cost=1, atk=0, life=1, evolved_attack=1, evolved_life=2, rarity=2):
    on_play on(self:hand<Spell> All):
        evolve $self
    on_play turn=Self max=1 on(self:hand<Spell> All) if $self is Evolved:
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 1/2（非标准 +1/+1）；若已进化，在自己的回合中每当自己使用法术卡时，随机给予 1 个敌方从者 2 点伤害（每回合限 1 次）。
**原文描述**
进化后 1/2：当自己使用法术卡时，随机给予1个敌方的从者2点伤害。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 121811010 《机装英雄》
**PyAST**
```
card 121811010 "机装英雄" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        spawn 1 #121811010 to Deck
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            buff $self +10/+10
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进与谢幕曲（将 1 张机装英雄洗入牌堆）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121731020 《神威独角兽》
**PyAST**
```
card 121731020 "神威独角兽" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=3):
    keywords: [ward]
    evolve:
        grant_ability to self:leader unique="121731020_leader":
            turn_end turn=Self:
                if prop:Life(self:leader) >= 3 and prop:Life(self:leader) <= 18 and prop:Life(self:leader) % 3 == 0:
                    deal 2 damage to opponent:leader
                if prop:Life(self:leader) >= 4 and prop:Life(self:leader) <= 20 and prop:Life(self:leader) % 4 == 0:
                    draw 1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留守护；进化时给予自己主战者不可重复叠加的能力：自己的回合结束时，若自己主战者生命值为 3、6、9、12、15、18，则给予敌方主战者 2 点伤害；若为 4、8、12、16、20，则抽取 1 张卡片。
**原文描述**
进化后 3/4：守护 
进化时 这场对战中，给予自己的主战者「自己的回合结束时，如果自己主战者的生命值为3、6、9、12、15、18，则会给予敌方的主战者2点伤害。如果为4、8、12、16、20，则会抽取1张卡片」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 121541010 《永续的机械·尼古拉》
**PyAST**
```
card 121541010 "永续的机械·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=4):
    keywords: [rush]
    strike:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            grant_keyword bane to $self [dur=ThisTurn]
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has trait 机械) >= 7:
            add_to_hand 1 #900534020 -> $s
            set_cost $s to 2
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留突进与攻击时能力（场上有其他机械从者时本回合获得必杀；本局自己已被破坏的机械卡达 7 张以上时增加 1 张消费变为 2 的禁断的一击到手牌）。
**原文描述**
进化后 3/5：与进化前能力相同。
**结论**
通过

---

### 121641010 《悠久的绯红·莫诺》
**PyAST**
```
card 121641010 "悠久的绯红·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, evolved_attack=6, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if is Vengeance(self:leader):
            buff self:board<Follower> All +0/+1
    aura if $self is Evolved:
        grant_keyword storm to $self
    strike if $self is Evolved:
        grant_keyword storm to self:board<Follower> other All where is Evolved
```
**真实效果**
进化后身材为 6/6（非标准 +4/+4）；进化后具有疾驰，且攻击时给予自己战场上其他所有已进化的从者疾驰效果；但进化前后共有的「自己在场时，己方进化前从者获得本回合第 3 次以上被能力增益或回复生命值时进化」光环能力未在 PyAST 中实现。
**原文描述**
进化后 6/6：只要这个从者在战场上，自己的进化前从者全体与所有新进入自己战场的进化前从者获得「当这个从者的攻击力或生命值因能力而获得+效果，或是这个从者回复生命值时，如果该次为自己本回合中合计的第3次以上，则会使这个从者进化」效果。
疾驰 
攻击时 给予自己的其他进化后从者全体疾驰 效果。
**结论**
错误：进化后卡面仍保留的「自己进化前从者本回合第3次以上被能力增益或回复生命值时使其进化」光环能力在进化前PyAST中缺失（进化后新增 6/6 身材、疾驰与攻击时赋予其他进化后从者疾驰已补全）

---

### 121841010 《肃清之器·梅希亚》
**PyAST**
```
card 121841010 "肃清之器·梅希亚" (Follower, clan=复仇者, cost=2, atk=1, life=1, evolved_attack=1, evolved_life=1, rarity=4):
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
    aura if $self is Evolved:
        grant_keyword storm to $self
    evolve:
        if ctr:pp >= 8:
            counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All)
            buff $self +ctr:X/+0
```
**真实效果**
进化后身材为 1/1（非标准 +0/+0）；进化后具有疾驰；进化时若自己剩余 PP 为 8 以上，则获得 +X/+0（X 为本局自己已被破坏的从者数）。
**原文描述**
进化后 1/1：疾驰 
进化时 如果自己剩余的PP为8以上，则会获得+X/+0效果。
**结论**
通过

---

### 121341020 《荣耀之花·爱莲娜》
**PyAST**
```
card 121341020 "荣耀之花·爱莲娜" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if count(self:hand<Card> other All) >= 5:
            add_to_hand 1 #900334070
        if ctr:spellboost >= 10:
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All):
                    spellboost self:hand All by 1
    evolve:
        select self:hand<Card> Choose(1)
        grant_ability to self:leader:
            turn_start turn=Self:
                grant_ability to self:leader:
                    turn_start turn=Self:
                        spawn_copy 1 of $selected to Hand
                        lose_this_ability
                lose_this_ability
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时指定 1 张自己手牌，给予自己主战者能力，使其在下下个自己的回合开始时将 1 张该卡的复制加入手牌并失去此能力。
**原文描述**
进化后 4/4：进化时 指定1张自己手牌中的卡片。给予自己的主战者「下下个自己的回合开始时，增加1张与之同名的卡片到手牌中，并失去此能力」效果。
**结论**
通过

---

### 121121010 《采集的兽人》
**PyAST**
```
card 121121010 "采集的兽人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900034030
    evolve:
        select self:hand<Amulet> Random(1) where base_card_id==900034030
        set_cost $selected to 0
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时随机使自己手牌中 1 张那塔拉的大树消费转变为 0。
**原文描述**
进化后 4/4：进化时 随机使1张自己手牌中的那塔拉的大树卡片消费转变为0。
**结论**
通过

---

### 121111010 《治愈妖精》
**PyAST**
```
card 121111010 "治愈妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Card> other All) > 0:
            select self:board<Card> other Choose(1)
            bounce $selected
            restore 4 life to self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 121221020 《圣剑之光的小队长》
**PyAST**
```
card 121221020 "圣剑之光的小队长" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #900211010
        if ctr:ep@self > ctr:ep@opp:
            evolve $created
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 121211010 《无晓的余党》
**PyAST**
```
card 121211010 "无晓的余党" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留潜行（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121211030 《鼯鼠传令兵》
**PyAST**
```
card 121211030 "鼯鼠传令兵" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 10:
            draw 2
        else:
            draw 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 121311020 《持心机械》
**PyAST**
```
card 121311020 "持心机械" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 2 #900011040
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900011050
            evolve $created
            evolve $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲（增加 2 张修复模式到手牌中）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121421010 《爪牙的战斗兵》
**PyAST**
```
card 121421010 "爪牙的战斗兵" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900034030
    evolve:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
        else:
            add_to_hand 1 #900034030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时若自己战场上没有那塔拉的大树则召唤 1 个到战场上，否则增加 1 张那塔拉的大树到手牌中。
**原文描述**
进化后 4/4：进化时 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。如果自己的战场上有那塔拉的大树，则会增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121521010 《怨念咒杀者》
**PyAST**
```
card 121521010 "怨念咒杀者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        pay shadow(2):
            draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时选择 1 个敌方从者并给予 3 点伤害。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者3点伤害。
**结论**
通过

---

### 121511020 《灵魂指挥者》
**PyAST**
```
card 121511020 "灵魂指挥者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=1):
    on_burial_rite turn=Self on(self:leader):
        summon 1 #900511010
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留每当自己发动葬送时召唤 1 个骷髅士兵到战场上的能力（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121621010 《收割的恶魔》
**PyAST**
```
card 121621010 "收割的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        draw 1
```
**真实效果**
进化后身材为 4/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 121611010 《鲜血妖精》
**PyAST**
```
card 121611010 "鲜血妖精" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane]
    evolve:
        summon 1 #900111010
        grant_keyword bane to $created
        affiliation clan=吸血鬼 on $created
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留必杀；进化时召唤 1 个妖精到战场上，给予其必杀并使其职业转变为吸血鬼。
**原文描述**
进化后 4/4：必杀 
进化时 召唤1个妖精到战场上，给予该从者必杀 效果，并使其转变为吸血鬼从者。
**结论**
通过

---

### 121711020 《孔苏》
**PyAST**
```
card 121711020 "孔苏" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 5
            if ctr:countdown <= 0:
                destroy opponent:board<Follower> Random(1)
        else:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121821010 《截线人偶》
**PyAST**
```
card 121821010 "截线人偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        silence $trigger
    fanfare:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留当悬丝傀儡进入自己战场时使其失去所有能力的能力（每回合限 1 次，入场曲除外）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121821020 《机械兵》
**PyAST**
```
card 121821020 "机械兵" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) > 0:
            buff $self +2/+0
    last_words:
        add_to_hand 1 #900011050
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进与谢幕曲（增加 1 张生产器械与 1 张修复模式到手牌中，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121011020 《迷宫牛头人》
**PyAST**
```
card 121011020 "迷宫牛头人" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    keywords: [ward]
    aura:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留守护与使自己受到的伤害 -1 的光环。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 121031020 《一流厨师》
**PyAST**
```
card 121031020 "一流厨师" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        buff self:leader +0/+1
        restore 1 life to self:leader
    evolve:
        buff self:leader +0/+1
        restore 1 life to self:leader
        draw 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护；进化时使自己主战者生命值上限 +1、回复 1 点生命值并抽取 1 张卡片。
**原文描述**
进化后 4/4：守护 
进化时 使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。抽取1张卡片。
**结论**
通过

---

### 121331020 《翔伞魔女》
**PyAST**
```
card 121331020 "翔伞魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:evolve_count >= 5:
            draw 1
            restore 3 life to self:leader
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            if ctr:evolve_count >= 3:
                draw 1
                restore 3 life to self:leader
            else:
                if ctr:evolve_count >= 1:
                    draw 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 121241020 《月光执行者·里欧德》
**PyAST**
```
card 121241020 "月光执行者·里欧德" (Follower, clan=皇家护卫, cost=3, atk=1, life=4, rarity=4):
    keywords: [ambush]
    turn_start turn=Self:
        if $self is Evolved:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
        else:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            evolve $self
```
**真实效果**
进化后身材为 3/6（标准 +2/+2）；保留潜行；进化后自己的回合开始时，给予敌方主战者与敌方从者全体 3 点伤害。
**原文描述**
进化后 3/6：潜行 
自己的回合开始时，给予敌方的主战者与敌方的从者全体3点伤害。
**结论**
通过

---

### 121831010 《大型机械兵》
**PyAST**
```
card 121831010 "大型机械兵" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    turn_end turn=Self:
        if count(self:hand<Card> All where has trait 机械) >= 3:
            recover_ep 1
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) > 0:
            draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留回合结束时手牌机械卡 3 张以上回复 1 点 EP；进化时给予 1 个敌方从者 4 点伤害。
**原文描述**
进化后 5/5：自己的回合结束时，如果自己手牌中的机械卡张数为3张以上，则会回复自己的EP 1点。
进化时 给予1个敌方的从者4点伤害。
**结论**
通过

---

### 121431010 《奋勇的兽人·吉娜》
**PyAST**
```
card 121431010 "奋勇的兽人·吉娜" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=3):
    fuse: self:hand All where base_card_id==900034030
    fanfare:
        if ctr:fuse_count >= 1:
            gain_max_pp 1
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            buff $self +1/+1
            grant_keyword rush to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 121411010 《激进派的侦察兵》
**PyAST**
```
card 121411010 "激进派的侦察兵" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        add_to_hand 2 #900034030
    evolve:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；进化时选择敌方主战者或 1 个敌方从者并给予 2 点伤害。
**原文描述**
进化后 5/4：进化时 给予敌方的主战者或1个敌方的从者2点伤害。
**结论**
通过

---

### 121541020 《创造的丹紫·安涅儿》
**PyAST**
```
card 121541020 "创造的丹紫·安涅儿" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    on_necromancy turn=Self max=1 on(self:leader):
        summon 1 #116531010
    turn_end turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            summon 1 #112511030
        else:
            summon 1 #900011050
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #116541020
            summon 1 #112541030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留发动死灵术时召唤机动刃凿掘者（每回合 1 次）与回合结束时召唤生产器械或骸骨翔机的能力（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121741010 《平稳制定者·马龙》
**PyAST**
```
card 121741010 "平稳制定者·马龙" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        counter X on $self = count(opponent:board<Follower> All) - count(self:board<Follower> All)
        repeat ctr:X times:
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 121341010 《清澄的苍蓝·坦忒菈》
**PyAST**
```
card 121341010 "清澄的苍蓝·坦忒菈" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    on_play on(self:hand<Card> All where has trait 机械):
        grant_keyword free_evolve to $self
    fanfare:
        if ctr:evolve_count >= 5:
            add_to_hand 2 #900344030
    evolve:
        add_to_hand 1 #900344030
        counter pp by 2
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时增加 1 张苍奏之四到手牌中，并回复自己的 PP 2 点。
**原文描述**
进化后 5/5：进化时 增加1张苍奏之四卡片到手牌中。回复自己的PP 2点。
**结论**
通过

---

### 121131010 《妖精贤者》
**PyAST**
```
card 121131010 "妖精贤者" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    on_play on(self:hand<Card> All where prop:BaseCost <= 1):
        draw 1
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留使用原始消费 1 以下卡片时抽 1 张牌的能力（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121111020 《稳健派的探索者》
**PyAST**
```
card 121111020 "稳健派的探索者" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
    last_words:
        add_to_hand 1 #900034030
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留谢幕曲（增加 1 张那塔拉的大树到手牌中，入场曲除外）。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121221010 《瓦罗纳商贩》
**PyAST**
```
card 121221010 "瓦罗纳商贩" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        if has kind Amulet($discarded):
            draw 2
        else:
            draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时给予 1 个敌方从者 5 点伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的从者5点伤害。
**结论**
通过

---

### 121321020 《玛绮斯的魔导士》
**PyAST**
```
card 121321020 "玛绮斯的魔导士" (Follower, clan=巫师, cost=3, atk=1, life=3, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 121311010 《灵药鍊金术师》
**PyAST**
```
card 121311010 "灵药鍊金术师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            restore 4 life to self:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 121411020 《幻梦人鱼》
**PyAST**
```
card 121411020 "幻梦人鱼" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 5:
            draw 2
        else:
            draw 1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 121511010 《链杖死灵法师》
**PyAST**
```
card 121511010 "链杖死灵法师" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            buff $self +2/+2
            grant_keyword storm to $self
    last_words:
        draw 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲（抽取 1 张卡片，入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121611020 《狂爪恶魔》
**PyAST**
```
card 121611020 "狂爪恶魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    keywords: [drain]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            grant_keyword rush to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留吸血（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121711010 《耶斯嘉马利的建言者》
**PyAST**
```
card 121711010 "耶斯嘉马利的建言者" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        draw 1
        restore 1 life to opponent:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121021010 《愤怒的鱼人智者》
**PyAST**
```
card 121021010 "愤怒的鱼人智者" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All) > 0 and count(self:board<Follower> other All) == 0:
            buff $self +1/+1
            grant_keyword rush to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 121131020 《幻惑的浣熊》
**PyAST**
```
card 121131020 "幻惑的浣熊" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            draw 2
            buff $self +2/+0
        else:
            draw 1
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121141020 《万绿的回归·拉缇卡》
**PyAST**
```
card 121141020 "万绿的回归·拉缇卡" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    on_play on(self:leader):
        if ctr:combo == 4:
            counter pp by 3
        if ctr:combo == 8:
            evolve $self
        if ctr:combo == 12:
            buff $self +3/+3
            grant_keyword storm to $self
    fanfare:
        add_to_hand 1 #900134050
    aura if $self is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化后 1 回合中可进行 2 次攻击；保留使用本回合第 4 张卡时回复 3 点 PP、第 12 张卡时获得 +3/+3 与疾驰的能力。
**原文描述**
进化后 5/5：1回合中可进行2次攻击。
当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会回复自己的PP 3点。
如果为第12张，则会获得+3/+3与疾驰 效果。
**结论**
通过

---

### 121211020 《骇浪海盗》
**PyAST**
```
card 121211020 "骇浪海盗" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        summon 1 #900211120
        if ctr:pp_at_play >= 6:
            summon 1 #900211050
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121521020 《火焰僵尸》
**PyAST**
```
card 121521020 "火焰僵尸" (Follower, clan=死灵术士, cost=4, atk=5, life=5, rarity=2):
    turn_end turn=Opponent:
        deal 5 damage to opponent:leader
        deal 5 damage to $self
    fanfare:
        pay shadow(8):
            grant_keyword ambush to $self
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留敌方回合结束时给予敌方主战者与自身各 5 点伤害的能力（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121441020 《崇高的雳雷·罗玛洛尼雅》
**PyAST**
```
card 121441020 "崇高的雳雷·罗玛洛尼雅" (Follower, clan=龙族, cost=4, atk=2, life=4, rarity=4):
    keywords: [rush, bane]
    strike:
        select self:hand<Follower> Random(1) where has clan 龙
        buff $selected +0/+2
        grant_keyword rush to $selected
        grant_keyword bane to $selected
    on_leave on($self):
        summon 1 #900443010
```
**真实效果**
进化后身材为 4/6（标准 +2/+2）；保留突进、必杀、攻击时随机增益手牌 1 张龙族从者并赋予突进与必杀、离场时召唤遗留的电击。
**原文描述**
进化后 4/6：与进化前能力相同。
**结论**
通过

---

### 121331010 《奇美拉创造师》
**PyAST**
```
card 121331010 "奇美拉创造师" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=3):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #110341010
            evolve self:board<Follower> All where (has clan 巫师 and not is Evolved)
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        add_to_hand 1 #106341020
        spellboost $created by 4
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化时给予 1 个敌方从者 4 点伤害，增加 1 张巨兽奇美拉到手牌中并使其发动 4 次魔力增幅。
**原文描述**
进化后 6/6：进化时 给予1个敌方的从者4点伤害。增加1张巨兽奇美拉卡片到手牌中。使其发动4次魔力增幅。
**结论**
通过

---

### 121121020 《幻兽保卫者》
**PyAST**
```
card 121121020 "幻兽保卫者" (Follower, clan=精灵, cost=4, atk=4, life=1, rarity=2):
    on_return_to_hand on($self):
        counter pp by 4
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
    evolve:
        bounce $self
```
**真实效果**
进化后身材为 6/3（标准 +2/+2）；保留由战场返回手牌时回复自己 4 点 PP 的能力；进化时使自身返回手牌中。
**原文描述**
进化后 6/3：这个从者由战场返回手牌中时，回复自己的PP 4点。
进化时 使这个从者返回手牌中。
**结论**
通过

---

### 121111030 《树角雄鹿》
**PyAST**
```
card 121111030 "树角雄鹿" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            summon 1 #121111030
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121411030 《冰霜蜥蜴》
**PyAST**
```
card 121411030 "冰霜蜥蜴" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
    keywords: [bane]
    fanfare:
        if overflow:
            destroy opponent:board<Follower> All where has state Damaged
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留必杀（入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121511030 《骸骨首领》
**PyAST**
```
card 121511030 "骸骨首领" (Follower, clan=死灵术士, cost=4, atk=3, life=2, rarity=1):
    fanfare [enhance(7)]:
        summon 1 #900544100
        grant_keyword rush to $created
        if ctr:pp_at_play >= 7:
            buff $created +3/+3
            buff $self +3/+3
```
**真实效果**
进化后身材为 5/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 121621020 《恶魔狩猎者》
**PyAST**
```
card 121621020 "恶魔狩猎者" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if distinct(self:deck<Card> All) >= 20:
            destroy opponent:board<Follower> All where prop:Cost <= 3
        else:
            destroy opponent:board<Follower> All where prop:Cost <= 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 121811030 《迷你战车》
**PyAST**
```
card 121811030 "迷你战车" (Follower, clan=复仇者, cost=4, atk=2, life=3, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #100811030
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留守护与谢幕曲（召唤 1 个机偶骑士到战场上）。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 121231020 《灾患弑杀者》
**PyAST**
```
card 121231020 "灾患弑杀者" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [bane]
    fanfare:
        if ctr:evolve_count >= 3:
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Card> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留必杀；进化时选择 1 个敌方战场上的从者或护符使其消失。
**原文描述**
进化后 6/6：必杀 
进化时 使1个敌方的从者或1个敌方的护符消失。
**结论**
通过

---

### 121531010 《圆滚滚2号》
**PyAST**
```
card 121531010 "圆滚滚2号" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=3):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=2 mask=All reduce on $self
    turn_end turn=Self:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 3
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留守护、受到 3 以上伤害转变为 2 的减伤光环，以及自己回合结束时场上有其他机械从者则打敌方主战者 2 并回复自己主战者 2 的能力（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121031010 《永恒天使》
**PyAST**
```
card 121031010 "永恒天使" (Follower, clan=中立, cost=5, atk=3, life=6, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 5:
            invoke_self
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
    last_words:
        restore 3 life to self:leader
```
**真实效果**
进化后身材为 5/8（标准 +2/+2）；保留守护与谢幕曲（回复自己主战者 3 点生命值，入场曲除外）。
**原文描述**
进化后 5/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121731010 《圣晶大神官》
**PyAST**
```
card 121731010 "圣晶大神官" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        move self:deck<Amulet> Random(1) to Board -> $slot
        invoke_ability on_play on $slot where prop:Cost <= 5
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121311030 《魔书怪》
**PyAST**
```
card 121311030 "魔书怪" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has kind Spell) > 0:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 121721020 《耶斯嘉马利的巡视者》
**PyAST**
```
card 121721020 "耶斯嘉马利的巡视者" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        if ctr:ep@self == ctr:ep@opp:
            evolve $self
    last_words:
        restore 4 life to self:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留谢幕曲（回复自己主战者 4 点生命值，入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121631020 《恶意之壁》
**PyAST**
```
card 121631020 "恶意之壁" (Follower, clan=吸血鬼, cost=5, atk=1, life=9, rarity=3):
    crystallize #121631020 (cost=1):
        countdown(10)
        on_attack turn=Opponent on(opponent:board<Follower> All):
            advance_countdown $self by 1
        last_words:
            summon 1 #121631020
    on_attack turn=Opponent on(opponent:board<Follower> All):
        modes Random(pick=1):
            option 1:
                summon 1 #107811140
            option 2:
                deal 2 damage to opponent:board<Follower> All
            option 3:
                deal 2 damage to opponent:leader
                restore 2 life to self:leader
```
**真实效果**
进化后身材为 3/11（标准 +2/+2）；保留敌方回合中敌方从者攻击时随机发动 3 选 1 的能力。
**原文描述**
进化后 3/11：与进化前能力相同。
**结论**
通过

---

### 121831020 《机械神女》
**PyAST**
```
card 121831020 "机械神女" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=3):
    turn_end turn=Self:
        if ctr:resonance_count >= 10:
            invoke_self
    keywords: [ward]
    fanfare:
        draw 1
    last_words:
        draw 1
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留守护与谢幕曲（抽取 1 张卡片，入场曲除外）。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121441010 《森林之影·拜迪》
**PyAST**
```
card 121441010 "森林之影·拜迪" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    fuse: self:hand All where base_card_id==900034030
    on_fuse:
        if ctr:fuse_kinds == 1:
            grant_keyword bane to $self
        if ctr:fuse_kinds == 2:
            grant_keyword ward to $self
        if ctr:fuse_kinds >= 3:
            buff $self +1/+1
    keywords: [storm]
    turn_end turn=Self:
        restore 5 life to self:leader
        restore 5 life to $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），卡面无进化后独立描述。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 121711030 《猫熊圣骑士》
**PyAST**
```
card 121711030 "猫熊圣骑士" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=1):
    crystallize #121711030 (cost=4):
        countdown(2)
        last_words:
            summon 1 #121711030
    keywords: [rush]
    strike:
        deal 3 damage to opponent:leader
        draw 1
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留突进与攻击时给予敌方主战者 3 点伤害并抽 1 张卡片的能力。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 121141010 《太阳勇士·赛德斯》
**PyAST**
```
card 121141010 "太阳勇士·赛德斯" (Follower, clan=精灵, cost=6, atk=3, life=6, rarity=4):
    accelerate #121141010 (cost=1):
        on_play:
            add_to_hand 1 #900134030
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            grant_keyword free_evolve to $self
    last_words if $self is Evolved:
        summon 1 #121141010
    evolve:
        restore 2 life to self:leader
        counter pp by 2
```
**真实效果**
进化后身材为 5/8（标准 +2/+2）；保留守护；进化后具有谢幕曲「召唤 1 个太阳勇士·赛德斯到战场上」；进化时回复自己主战者 2 点生命值并回复自己的 PP 2 点。
**原文描述**
进化后 5/8：守护 
谢幕曲 召唤1个太阳勇士·赛德斯到战场上。
进化时 回复自己的主战者2点生命值。回复自己的PP 2点。
**结论**
通过

---

### 121231010 《绝灭之士兵长》
**PyAST**
```
card 121231010 "绝灭之士兵长" (Follower, clan=皇家护卫, cost=6, atk=4, life=4, rarity=3):
    accelerate #121231010 (cost=3):
        on_play:
            summon 1 #900211010
            summon 1 #900211020
    turn_end turn=Self:
        if ctr:rally >= 10:
            invoke_self
    keywords: [ward]
    fanfare:
        if ctr:rally >= 20:
            destroy opponent:board<Card> Random(5)
        else:
            if ctr:rally >= 10:
                destroy opponent:board<Card> Random(3)
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121241010 《光耀导引·米丝特莉娜与贝里昂》
**PyAST**
```
card 121241010 "光耀导引·米丝特莉娜与贝里昂" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=4):
    keywords: [storm, ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> Random(1)
        if count(self:hand<Card> All where has kind Amulet) > 0:
            select self:hand<Card> Choose(1) where has kind Amulet -> $discarded
            discard $discarded
            buff $self +2/+1
            if base_card_id==900034030:
                counter pp by 3
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留疾驰与守护（入场曲除外）。
**原文描述**
进化后 6/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121041010 《黄昏的神枪·奥丁》
**PyAST**
```
card 121041010 "黄昏的神枪·奥丁" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=4):
    keywords: [storm]
    on_leave on($self):
        summon 1 #900041140
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰与离场时召唤斯雷普尼尔的能力（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121421020 《岩石巨鲸》
**PyAST**
```
card 121421020 "岩石巨鲸" (Follower, clan=龙族, cost=6, atk=5, life=7, rarity=2):
    accelerate #121421020 (cost=1):
        on_play:
            if prop:Life($self) >= 9:
                deal 3 damage to opponent:leader
                tutor self:deck<Follower> Random(1) where has clan 龙
    fanfare:
        deal 3 damage to opponent:leader
        tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
进化后身材为 7/9（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/9：(无效果)
**结论**
通过

---

### 121611030 《蹂躏的恶魔》
**PyAST**
```
card 121611030 "蹂躏的恶魔" (Follower, clan=吸血鬼, cost=6, atk=4, life=5, rarity=1):
    accelerate #121611030 (cost=1):
        on_play:
            deal 1 damage to self:leader
            draw 1
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if ctr:wrath >= 7:
            deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 121721010 《明光的翼人》
**PyAST**
```
card 121721010 "明光的翼人" (Follower, clan=主教, cost=6, atk=2, life=6, rarity=2):
    crystallize #121721010 (cost=2):
        countdown(2)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                restore 2 life to self:leader
        last_words:
            draw 2
    keywords: [storm]
```
**真实效果**
进化后身材为 4/8（标准 +2/+2）；保留疾驰。
**原文描述**
进化后 4/8：与进化前能力相同。
**结论**
通过

---

### 121641020 《百兽大恶鬼》
**PyAST**
```
card 121641020 "百兽大恶鬼" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    keywords: [bane, ward]
    fanfare:
        repeat 3 times:
            if ctr:wrath >= 7:
                deal 5 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
                restore 2 life to self:leader
        if ctr:wrath < 7:
            deal 5 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留必杀与守护（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121811020 《线圈发明家》
**PyAST**
```
card 121811020 "线圈发明家" (Follower, clan=复仇者, cost=7, atk=2, life=2, rarity=1):
    accelerate #121811020 (cost=2):
        on_play:
            add_to_hand 1 #900811070
            add_to_hand 1 #900814010
    fanfare:
        summon 1 #900811070
        summon 1 #900811080
        add_to_hand 1 #900814010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 121531020 《死亡违背者》
**PyAST**
```
card 121531020 "死亡违背者" (Follower, clan=死灵术士, cost=7, atk=2, life=2, rarity=3):
    accelerate #121531020 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
            burial_rite 1 -> $buried
            if count($buried) > 0:
                draw 1
    keywords: [rush, bane]
    fanfare:
        reanimate(8)
        reanimate(4)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留突进与必杀（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121431020 《神谕翼龙》
**PyAST**
```
card 121431020 "神谕翼龙" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=3):
    accelerate #121431020 (cost=1):
        on_play:
            if prop:Life($self) >= 7:
                gain_max_pp 1
                if overflow:
                    draw 1
    keywords: [ward]
    fanfare:
        summon 2 #121431020
        set_stats self:board<Follower> All where base_card_id==121431020 to _/prop:Life($self)
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 121841020 《极致的创造主·贝尔弗特》
**PyAST**
```
card 121841020 "极致的创造主·贝尔弗特" (Follower, clan=复仇者, cost=9, atk=6, life=6, rarity=4):
    fuse: self:hand All where has trait 机械
    on_fuse:
        if (ctr:fuse_count == 2 or ctr:fuse_count == 4) and ctr:pp >= 3:
            counter pp by -3
            summon 1 #900841120
        if (ctr:fuse_count == 3 or ctr:fuse_count == 5) and ctr:pp >= 3:
            counter pp by -3
            summon 1 #900841130
    fanfare:
        summon 1 #900841270
        if ctr:fuse_count >= 1:
            summon 1 #900841280
        if ctr:fuse_count >= 2:
            summon 1 #900841290
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过
