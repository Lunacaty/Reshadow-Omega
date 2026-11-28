# ETA 十天觉醒 · 进化后效果补全与审阅

> 进度：100 / 100（通过 98 / 错误 2 / 悬置 0）

---

### 119031010 《娇小的赤红之龙·碧》
**PyAST**
```
card 119031010 "娇小的赤红之龙·碧" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=3, evolved_attack=2, evolved_life=2):
    fanfare:
        evolve $self
        if ctr:ep@self > ctr:ep@opp:
            draw 1
```
**真实效果**
进化后身材为 2/2（非标准 +1/+1），无进化后能力。
**原文描述**
进化后 2/2：(无效果)
**结论**
通过

---

### 119721010 《爱好魔物的黑闇圣职者·威尔》
**PyAST**
```
card 119721010 "爱好魔物的黑闇圣职者·威尔" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 119121010 《森林游侠·维尔达》
**PyAST**
```
card 119121010 "森林游侠·维尔达" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [storm]
    on_accelerate zone=Deck turn=Self on(self:leader):
        if ctr:accelerate_this_turn == 2:
            invoke_self
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +ctr:accelerate_count/+ctr:accelerate_count
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留疾驰（以及牌堆内的瞬念召唤能力，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119321020 《小小魔法师·阿里斯特拉》
**PyAST**
```
card 119321020 "小小魔法师·阿里斯特拉" (Follower, clan=巫师, cost=1, atk=0, life=1, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal (prop:Life(self:leader) % 10) damage to $selected
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为 2/3（标准 +2/+2）；保留谢幕曲「发动 1 次魔力增幅」（入场曲除外）。
**原文描述**
进化后 2/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119521010 《妖惑的药师·宵》
**PyAST**
```
card 119521010 "妖惑的药师·宵" (Follower, clan=死灵术士, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        pay shadow(6):
            reanimate(4)
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 119611010 《殷红吸血鬼》
**PyAST**
```
card 119611010 "殷红吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1):
    keywords: [drain]
    fanfare:
        if ctr:wrath >= 7:
            buff $self +2/+2
            grant_keyword rush to $self
        else:
            deal 1 damage to self:leader
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留吸血（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119541010 《细腻的奏魔者·妮欧》
**PyAST**
```
card 119541010 "细腻的奏魔者·妮欧" (Follower, clan=死灵术士, cost=2, atk=1, life=4, rarity=4):
    keywords: [ambush, ward]
    fanfare:
        if skybound_art:
            buff self:board<Follower> All +1/+1
            grant_keyword bane to self:board<Follower> All
        if super_skybound_art:
            remove_keyword ward from opponent:board<Follower> All
            grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为 3/6（标准 +2/+2）；保留潜行与守护（入场曲除外）。
**原文描述**
进化后 3/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119031020 《追忆的大天使》
**PyAST**
```
card 119031020 "追忆的大天使" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life == 1
        banish $selected
    evolve:
        select self:hand Choose(1)
        banish $selected
        spawn_copy 1 of $selected to Deck
        draw 2
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；进化时使 1 张自己的手牌消失，并增加 1 张与之同名的卡片到牌堆中，抽取 2 张卡片。
**原文描述**
进化后 4/3：进化时 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。抽取2张卡片。
**结论**
通过

---

### 119841020 《闪耀双剑·卡托鲁》
**PyAST**
```
card 119841020 "闪耀双剑·卡托鲁" (Follower, clan=复仇者, cost=2, atk=4, life=2, rarity=4):
    fanfare:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        debuff $selected -4/-0 [dur=UntilEndOfOpponentTurn]
        if skybound_art:
            repeat 3 times:
                deal 4 damage to opponent:board<Follower> Random(1)
        if super_skybound_art:
            grant_keyword max_attacks_per_turn(2) to self:board<Follower> All
    turn_end turn=Self:
        if not evolve_unlocked:
            bounce $self
```
**真实效果**
进化后身材为 6/4（标准 +2/+2）；原文进化后无效果，保留己方「尚未进化解禁的回合」结束时返回手牌的效果（若已进化则进化已解禁，不再触发）。
**原文描述**
进化后 6/4：(无效果)
**结论**
通过

---

### 119231010 《武魂梦想家·味琳》
**PyAST**
```
card 119231010 "武魂梦想家·味琳" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=3):
    fanfare:
        if skybound_art:
            if super_skybound_art:
                deal 6 damage to opponent:leader
            else:
                deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 5/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 119741010 《开眼者·乌诺》
**PyAST**
```
card 119741010 "开眼者·乌诺" (Follower, clan=主教, cost=2, atk=1, life=1, rarity=4):
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if skybound_art:
            select opponent:board<Follower> Choose(1)
            deal 11 damage to $selected
        if super_skybound_art:
            damage_modifier TakenCap amount=1 mask=All reduce on self:leader
            damage_modifier TakenCap amount=1 mask=All reduce on self:board<Follower> other All
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119831010 《妄想少女A·璐娜露》
**PyAST**
```
card 119831010 "妄想少女A·璐娜露" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
            evolve $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；缺少进化后谢幕曲「增加 1 张临摹卡片到手牌中」。
**原文描述**
进化后 4/4：谢幕曲 增加1张临摹卡片到手牌中。
**结论**
错误（引擎缺口）：衍生 token 卡片「临摹」未收录于 pack.json，无法生成 add_to_hand 指令

---

### 119121020 《随性的笛奏者·米莫尔梅梅尔》
**PyAST**
```
card 119121020 "随性的笛奏者·米莫尔梅梅尔" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2, evolved_attack=3, evolved_life=3):
    fanfare:
        if ctr:combo >= 3:
            summon 1 #900121020
```
**真实效果**
进化后身材为 3/3（非标准 +1/+1），无其他进化后常驻能力（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119111010 《精灵咒术师》
**PyAST**
```
card 119111010 "精灵咒术师" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900111010
    evolve:
        grant_keyword bane to self:hand<Follower> All where base_card_id==900111010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时给予自己手牌中全部的妖精必杀效果。
**原文描述**
进化后 4/4：进化时 给予自己手牌中全部的妖精 必杀 效果。
**结论**
通过

---

### 119221010 《沉睡的辉龙·亚瑟》
**PyAST**
```
card 119221010 "沉睡的辉龙·亚瑟" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=2):
    turn_end turn=Self:
        if ctr:rally >= 10:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
    evolve:
        if count(self:board<Follower> All where base_card_id==119221020) == 0:
            summon 1 #119221020
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留自己的回合结束时协作 10 使主战者下一次受到的伤害转变为 0 的效果；进化时若自己的战场上没有沉睡的狮子·莫德雷德，则召唤 1 个到战场上。
**原文描述**
进化后 3/5：自己的回合结束时，协作 10； 给予自己的主战者「使下一次受到的伤害转变为0」效果。
进化时 如果自己的战场上没有沉睡的狮子·莫德雷德，则会召唤1个到战场上。
**结论**
通过

---

### 119221020 《沉睡的狮子·莫德雷德》
**PyAST**
```
card 119221020 "沉睡的狮子·莫德雷德" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    turn_end turn=Self:
        if ctr:rally >= 5:
            deal 1 damage to opponent:board<Follower> All
    evolve:
        if count(self:board<Follower> All where base_card_id==119221010) == 0:
            summon 1 #119221010
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留自己的回合结束时协作 5 给予敌方从者全体 1 点伤害的效果；进化时若自己的战场上没有沉睡的辉龙·亚瑟，则召唤 1 个到战场上。
**原文描述**
进化后 4/3：自己的回合结束时，协作 5； 给予敌方的从者全体1点伤害。
进化时 如果自己的战场上没有沉睡的辉龙·亚瑟，则会召唤1个到战场上。
**结论**
通过

---

### 119321010 《炎狱的葬送者·艾尔蒙特》
**PyAST**
```
card 119321010 "炎狱的葬送者·艾尔蒙特" (Follower, clan=巫师, cost=2, atk=3, life=1, rarity=2):
    fanfare:
        counter X on $self = ctr:spellboost
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        if ctr:X >= 10:
            deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 5/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 119411030 《鲨鱼战士》
**PyAST**
```
card 119411030 "鲨鱼战士" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        select self:hand Choose(1)
        discard $selected
        restore 4 life to self:leader
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
            draw 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 119411040 《人鱼弓手》
**PyAST**
```
card 119411040 "人鱼弓手" (Follower, clan=龙族, cost=2, atk=0, life=5, rarity=1):
    on_damaged on($self) max=1 if prop:Life($trigger) > 0:
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 2/7（标准 +2/+2）；保留「如果这个从者受到伤害后仍未被破坏，则会随机给予 1 个敌方的从者 2 点伤害（每回合限 1 次）」能力。
**原文描述**
进化后 2/7：与进化前能力相同。
**结论**
通过

---

### 119511030 《骨翼僵尸》
**PyAST**
```
card 119511030 "骨翼僵尸" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    on_necromancy on(self:leader):
        grant_keyword storm to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留「当自己发动死灵术时，获得疾驰效果」。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 119511040 《灵魂向导》
**PyAST**
```
card 119511040 "灵魂向导" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            draw 2
```
**真实效果**
进化后身材为 4/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 119621020 《追逐自由的男子汉·斯卡尔》
**PyAST**
```
card 119621020 "追逐自由的男子汉·斯卡尔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +2/+2
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119611030 《邪恶魔狼》
**PyAST**
```
card 119611030 "邪恶魔狼" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 3 #119611030
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All where base_card_id==119611030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留必杀（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119711010 《钟楼的修女》
**PyAST**
```
card 119711010 "钟楼的修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            grant_keyword free_evolve to $self
    evolve:
        if count(self:board<Amulet> All) > 0:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时若自己的战场上有护符，则给予 1 个敌方的从者 4 点伤害。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有护符，则会给予1个敌方的从者4点伤害。
**结论**
通过

---

### 119821010 《夜隐的桃烟·凯萨琳》
**PyAST**
```
card 119821010 "夜隐的桃烟·凯萨琳" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=2):
    keywords: [ambush]
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900214020
            option 2:
                add_to_hand 1 #900214030
            option 3:
                add_to_hand 1 #900214040
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留潜行（入场曲除外）。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119821020 《回旋的艺术家·斯毕拿》
**PyAST**
```
card 119821020 "回旋的艺术家·斯毕拿" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    strike:
        if prop:DeckCount % 2 == 0:
            grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            evolve $self
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留攻击时共鸣状态下回合结束前获得 1 回合可进行 2 次攻击的能力（入场曲除外）。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119811010 《机械化步兵》
**PyAST**
```
card 119811010 "机械化步兵" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #119811010
            grant_keyword free_evolve to self:board<Follower> All where base_card_id==119811010
        else:
            if ctr:pp_at_play >= 6:
                summon 2 #119811010
            else:
                if ctr:pp_at_play >= 4:
                    summon 1 #119811010
    evolve:
        buff self:board<Follower> other All where base_card_id==119811010 +1/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时给予全部自己的其他机械化步兵 +1/+1 效果。
**原文描述**
进化后 4/4：进化时 给予全部自己的其他机械化步兵+1/+1效果。
**结论**
通过

---

### 119021020 《苍心的少女·伊欧》
**PyAST**
```
card 119021020 "苍心的少女·伊欧" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
            deal 4 damage to opponent:leader
            restore 4 life to self:leader
            buff $self +4/+4
        else:
            if ctr:pp_at_play >= 5:
                select opponent:board<Follower> Choose(1)
                deal 2 damage to $selected
                deal 2 damage to opponent:leader
                restore 2 life to self:leader
                buff $self +2/+2
            else:
                select opponent:board<Follower> Choose(1)
                deal 1 damage to $selected
                deal 1 damage to opponent:leader
                restore 1 life to self:leader
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 119011020 《熟练的侦探》
**PyAST**
```
card 119011020 "熟练的侦探" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    last_words if $self is Evolved:
        summon 1 #119011020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化后拥有谢幕曲「召唤 1 个熟练的侦探到战场上」。
**原文描述**
进化后 4/4：谢幕曲 召唤1个熟练的侦探到战场上。
**结论**
通过

---

### 119131030 《岚爪的猫女·千茵》
**PyAST**
```
card 119131030 "岚爪的猫女·千茵" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=3):
    clash:
        debuff $opposing -2/-0
    fanfare:
        if ctr:combo >= 3:
            grant_keyword free_evolve to $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留交战时给予敌方交战从者 -2/-0 效果；缺少进化时「增加 1 张年轻又自由的猫卡片到手牌中」。
**原文描述**
进化后 3/3：交战时 给予与这个从者交战的敌方从者-2/-0效果。
进化时 增加1张年轻又自由的猫卡片到手牌中。
**结论**
错误（引擎缺口）：衍生 token 卡片「年轻又自由的猫」未收录于 pack.json，无法生成 add_to_hand 指令

---

### 119331020 《星辰舞者》
**PyAST**
```
card 119331020 "星辰舞者" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +0/+1
    evolve:
        grant_ability to self:leader unique="119331020_leader":
            on_play on(self:hand<Follower> All):
                buff $trigger +0/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时在这场对战中给予自己的主战者「当自己使用从者卡时，给予该从者卡 +0/+1 效果」（不可重复叠加）。
**原文描述**
进化后 4/4：进化时 这场对战中，给予自己的主战者「当自己使用从者卡时，给予该从者卡+0/+1效果」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 119841010 《魔弹射手·艾席儿》
**PyAST**
```
card 119841010 "魔弹射手·艾席儿" (Follower, clan=复仇者, cost=3, atk=2, life=4, rarity=4):
    fanfare:
        draw 1
        if skybound_art:
            buff $self +2/+0
            grant_keyword storm to $self
        if super_skybound_art:
            grant_keyword storm to self:hand<Follower> All
    turn_end turn=Self:
        if not evolve_unlocked:
            bounce $self
```
**真实效果**
进化后身材为 4/6（标准 +2/+2）；原文进化后无效果，保留己方「尚未进化解禁的回合」结束时返回手牌的效果（若已进化则进化已解禁，不再触发）。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 119341010 《魔导的神子·芬芙》
**PyAST**
```
card 119341010 "魔导的神子·芬芙" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_ability to $selected:
            last_words:
                spawn_copy 1 of $self to Board
        if skybound_art:
            discover 2 from self:shadow<Follower> distinct Random(2) offer=2 to Board where prop:BaseCost >= 5
        if super_skybound_art:
            buff self:board<Follower> All +5/+5
            restore 5 life to self:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 119531020 《三头犬》
**PyAST**
```
card 119531020 "三头犬" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=3):
    last_words:
        summon 1 #119531020
        set_cost $created to 5
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留谢幕曲能力。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 119731010 《日轮的巫女·萨哈梅莉娜》
**PyAST**
```
card 119731010 "日轮的巫女·萨哈梅莉娜" (Follower, clan=主教, cost=3, atk=1, life=5, rarity=3):
    keywords: [ward]
    on_attack on(self:board<Follower> All):
        if prop:Life($self) <= 2:
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留守护，以及生命值为 2 以下时己方从者攻击给予敌方主战者 2 点伤害的能力。
**原文描述**
进化后 3/7：与进化前能力相同。
**结论**
通过

---

### 119211020 《残刃蛮贼》
**PyAST**
```
card 119211020 "残刃蛮贼" (Follower, clan=皇家护卫, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
    last_words:
        summon 1 #900012030
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留疾驰及谢幕曲召唤 1 个机动二轮车的能力。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 119311010 《博学的魔导士》
**PyAST**
```
card 119311010 "博学的魔导士" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if prop:DeckCount <= 20:
            deal 3 damage to $selected
            deal 3 damage to opponent:leader
        else:
            deal 1 damage to $selected
            deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 119511020 《骸骨鱼》
**PyAST**
```
card 119511020 "骸骨鱼" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    last_words:
        pay shadow(2):
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留突进及谢幕曲死灵术 2 给予敌方主战者 2 点伤害的能力。
**原文描述**
进化后 5/4：与进化前能力相同。
**结论**
通过

---

### 119621010 《坏天之灾·哈勒婕娜》
**PyAST**
```
card 119621010 "坏天之灾·哈勒婕娜" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=2):
    keywords: [not_be_attacked]
    strike:
        buff $self +1/+0
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；保留无法被攻击及攻击时获得 +1/+0 效果（入场曲除外）。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119811020 《间谍装置》
**PyAST**
```
card 119811020 "间谍装置" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    on_play turn=Opponent max=1 on(opponent:leader):
        add_to_hand 1 #900814010
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留敌方使用卡片时增加 1 张典范转移到手牌中的能力（每敌方回合限 1 次）。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 119811040 《突破自我的操偶师》
**PyAST**
```
card 119811040 "突破自我的操偶师" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
    evolve:
        select self:hand<Follower> Random(1) where base_card_id==900811050
        grant_ability to $selected:
            fanfare:
                evolve $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时随机给予自己手牌中的 1 张悬丝傀儡「入场曲 使这个从者进化」效果。
**原文描述**
进化后 4/4：进化时 随机给予自己手牌中的1张悬丝傀儡「入场曲 使这个从者进化」效果。
**结论**
通过

---

### 119011010 《飘柔天使》
**PyAST**
```
card 119011010 "飘柔天使" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
    last_words:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留守护及谢幕曲回复自己主战者 2 点生命值的能力（入场曲除外）。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119141030 《闪光精灵·艾珥芭塔》
**PyAST**
```
card 119141030 "闪光精灵·艾珥芭塔" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    keywords: [storm]
    on_after_attack:
        banish $self
    on_banish on($self):
        if event_secondary_amount == 1:
            grant_ability to self:leader unique="119141030_leader":
                on_play on(self:leader):
                    if ctr:combo == 4:
                        summon 1 #119141030
                        lose_this_ability
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留疾驰、攻击后未破坏则消失、及消失时给予主战者第 4 张牌召唤自身的能力。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 119231030 《武装管家》
**PyAST**
```
card 119231030 "武装管家" (Follower, clan=皇家护卫, cost=3, atk=1, life=2, rarity=3):
    fanfare:
        deal prop:Attack($self) damage to opponent:board<Follower> All
        tutor self:deck<Card> Random(1) where has trait 指挥官
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 119631030 《灰白之豹·艾路》
**PyAST**
```
card 119631030 "灰白之豹·艾路" (Follower, clan=吸血鬼, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    strike:
        if is Evolved($opposing):
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
    clash:
        draw 5 - count(self:hand All)
```
**真实效果**
进化后身材为 5/3（标准 +2/+2）；保留突进、攻击进化后从者时下一次受到的伤害转变为 0、以及交战时抽牌至 5 张的能力。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 119031030 《烬燃恶魔》
**PyAST**
```
card 119031030 "烬燃恶魔" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #119031030
            evolve self:board<Follower> All where (base_card_id==119031030 and not is Evolved)
        select opponent:board<Follower> Choose(1)
        grant_ability to $selected:
            on_leave on($self):
                banish $self
    turn_end turn=Self if $self is Evolved:
        deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化后在自己的回合结束时，随机给予 1 个敌方的从者 5 点伤害。
**原文描述**
进化后 5/5：自己的回合结束时，随机给予1个敌方的从者5点伤害。
**结论**
通过

---

### 119241020 《天星剑王·席耶提》
**PyAST**
```
card 119241020 "天星剑王·席耶提" (Follower, clan=皇家护卫, cost=4, atk=5, life=3, rarity=4):
    fanfare:
        tutor self:deck<Card> Random(1) where (has enhance or has super_skybound_art)
        if skybound_art:
            evolve self:board<Follower> All where (has clan 皇室护卫 and not is Evolved)
        if super_skybound_art:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
            grant_keyword cannot_destroy to $self
```
**真实效果**
进化后身材为 7/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/5：(无效果)
**结论**
通过

---

### 119441010 《怪力乱神·萨拉莎》
**PyAST**
```
card 119441010 "怪力乱神·萨拉莎" (Follower, clan=龙族, cost=4, atk=4, life=3, rarity=4):
    keywords: [rush]
    fanfare:
        if overflow:
            damage_modifier TakenCap amount=(prop:Life($self) - 1) mask=All reduce on $self [dur=UntilEndOfOpponentTurn]
        if skybound_art:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
        if super_skybound_art:
            grant_keyword max_attacks_per_turn(3) to $self
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119631020 《炼狱之黑暗骑士》
**PyAST**
```
card 119631020 "炼狱之黑暗骑士" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        restore 4 life to self:leader
    turn_end zone=Deck turn=Self:
        if ctr:wrath >= 7:
            invoke_self
            banish self:deck<Card> All where base_card_id==119631020
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119131020 《阿斯塔蒂》
**PyAST**
```
card 119131020 "阿斯塔蒂" (Follower, clan=精灵, cost=4, atk=4, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            evolve $self
    strike if $self is Evolved:
        restore 2 life to self:leader
        draw 1
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留守护；进化后在攻击时回复自己的主战者 2 点生命值，并抽取 1 张卡片。
**原文描述**
进化后 6/6：守护 
攻击时 回复自己的主战者2点生命值。抽取1张卡片。
**结论**
通过

---

### 119631010 《暴食的恶魔》
**PyAST**
```
card 119631010 "暴食的恶魔" (Follower, clan=吸血鬼, cost=4, atk=2, life=8, rarity=3, evolved_attack=2, evolved_life=8):
    keywords: [cannot_attack]
    on_buff max=1:
        destroy opponent:board<Follower> Random(1)
        restore 3 life to self:leader
    turn_end turn=Self:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +2/+0
    on_evolve on($self):
        remove_keyword cannot_attack from $self
```
**真实效果**
进化后身材为 2/8（非标准 +0/+0）；进化时移除「无法进行攻击」；保留被 buff 时随机破坏 1 个敌方从者并回复主战者 3 点生命（每回合限 1 次）及回合结束时渴望状态 +2/+0 的能力。
**原文描述**
进化后 2/8：（可以进行攻击）
当这个从者的攻击力或生命值因能力而获得+效果时，随机破坏1个敌方的从者。回复自己的主战者3点生命值。（每个自己的回合仅限发动1次）
自己的回合结束时，如果渴望 状态已发动，则会获得+2/+0效果。
**结论**
通过

---

### 119141010 《魔眼的猎手·苏恩》
**PyAST**
```
card 119141010 "魔眼的猎手·苏恩" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    keywords: [bane]
    fanfare:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        if skybound_art:
            evolve $self
            buff self:board<Follower> other All +2/+0
        if super_skybound_art:
            grant_ability to $self:
                strike:
                    deal prop:Attack($self) damage to opponent:board<Follower> All
                    deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留必杀（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119431010 《天穿的铳枪骑士·拉丝提娜》
**PyAST**
```
card 119431010 "天穿的铳枪骑士·拉丝提娜" (Follower, clan=龙族, cost=4, atk=2, life=4, rarity=3):
    keywords: [ward]
    clash:
        buff $self +1/+0
    last_words:
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为 4/6（标准 +2/+2）；保留守护、交战时 +1/+0、以及谢幕曲给予敌方主战者等同于自身攻击力的伤害。
**原文描述**
进化后 4/6：与进化前能力相同。
**结论**
通过

---

### 119111030 《盛绽树精》
**PyAST**
```
card 119111030 "盛绽树精" (Follower, clan=精灵, cost=4, atk=1, life=6, rarity=1, evolved_attack=5, evolved_life=6):
    turn_start turn=Self:
        evolve $self
    last_words:
        draw 1
    on_evolve on($self):
        grant_keyword ward to $self
```
**真实效果**
进化后身材为 5/6（非标准 +4/+0）；进化时获得守护；保留谢幕曲抽取 1 张卡片。
**原文描述**
进化后 5/6：守护 
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 119211040 《奇石商贩》
**PyAST**
```
card 119211040 "奇石商贩" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #900211240
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 119411010 《残影龙人》
**PyAST**
```
card 119411010 "残影龙人" (Follower, clan=龙族, cost=4, atk=3, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        if overflow:
            grant_ability to $self:
                last_words:
                    summon 1 #119411010
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119411020 《巨型巴西利斯克》
**PyAST**
```
card 119411020 "巨型巴西利斯克" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
    keywords: [bane]
    fanfare:
        if ctr:discard_this_turn > 0:
            evolve $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留必杀（入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119521020 《坏妄的狂战士·沙萨》
**PyAST**
```
card 119521020 "坏妄的狂战士·沙萨" (Follower, clan=死灵术士, cost=4, atk=3, life=5, rarity=2):
    keywords: [ward]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            grant_keyword free_evolve to $self
    clash if $self is Evolved:
        draw 1
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留守护；进化后在交战时抽取 1 张卡片。
**原文描述**
进化后 5/7：守护 
交战时 抽取1张卡片。
**结论**
通过

---

### 119611040 《洞察的恶魔》
**PyAST**
```
card 119611040 "洞察的恶魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        draw 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲下个自己的回合开始时抽取 1 张卡片（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119021010 《苍烈的志士·尤金》
**PyAST**
```
card 119021010 "苍烈的志士·尤金" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=2):
    keywords: [free_evolve]
    clash:
        buff self:board<Follower> All +1/+0
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留交战时给予己方从者全体 +1/+0 的能力。
**原文描述**
进化后 6/5：与进化前能力相同。
**结论**
通过

---

### 119441030 《神异形·迪亚马特》
**PyAST**
```
card 119441030 "神异形·迪亚马特" (Follower, clan=龙族, cost=4, atk=3, life=4, rarity=4):
    crystallize #119441030 (cost=1):
        countdown(1)
        fanfare:
            select self:board<Follower> Choose(1)
            grant_keyword not_be_attacked to $selected [dur=UntilEndOfOpponentTurn]
        last_words:
            buff self:board<Follower> Random(1) +1/+1
    fanfare:
        if overflow:
            restore 4 life to self:leader
            debuff opponent:board<Follower> All -2/-2
        else:
            restore 2 life to self:leader
            debuff opponent:board<Follower> All -1/-1
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 119641030 《桑杨沙》
**PyAST**
```
card 119641030 "桑杨沙" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4, evolved_attack=4, evolved_life=4):
    fanfare:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 3
    last_words:
        grant_ability to self:leader:
            turn_end turn=Self:
                discard self:hand<Card> All
    evolve:
        destroy self:board<Follower> other All
        destroy opponent:board<Follower> All
```
**真实效果**
进化后身材为 4/4（非标准 +0/+0）；进化时破坏全部其他的从者；保留谢幕曲给予主战者「自己的回合结束时舍弃自己全部的手牌」的效果（不可重复叠加）。
**原文描述**
进化后 4/4：进化时 破坏全部其他的从者。
谢幕曲 这场对战中，给予自己的主战者「自己的回合结束时，舍弃自己全部的手牌」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 119741020 《异幻·沃芙玛纳芙》
**PyAST**
```
card 119741020 "异幻·沃芙玛纳芙" (Follower, clan=主教, cost=5, atk=2, life=6, rarity=4):
    crystallize #119741020 (cost=3):
        countdown(4)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #119741020
    keywords: [free_evolve]
    turn_end turn=Self:
        restore 4 life to $self
    on_damaged on($self):
        if prop:Life($trigger) > 0:
            grant_keyword not_be_attacked to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为 4/8（标准 +2/+2）；保留自己的回合结束时回复自身 4 点生命，以及受到伤害未被破坏时到敌方回合结束为止无法被攻击的能力。
**原文描述**
进化后 4/8：与进化前能力相同。
**结论**
通过

---

### 119431020 《风霆之龙》
**PyAST**
```
card 119431020 "风霆之龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=3):
    turn_end turn=Self:
        tutor self:deck<Follower> Random(1) where (has clan 龙 and prop:BaseCost % 2 == 0)
    evolve:
        buff self:deck<Follower> All where (has clan 龙 and prop:BaseCost % 2 == 0) +2/+2
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留自己的回合结束时检索牌堆中原始消费为偶数的龙族从者卡的能力；进化时给予自己牌堆内全部原始消费为 2、4、6、8、10 的龙族从者卡 +2/+2 效果。
**原文描述**
进化后 7/7：自己的回合结束时，由自己牌堆内「原始消费为2、4、6、8、10的龙族从者卡」之中，随机抽取1张卡片到手牌中。
进化时 给予自己牌堆内全部「原始消费为2、4、6、8、10的龙族从者卡」+2/+2效果。
**结论**
通过

---

### 119111020 《深绿驯鹿》
**PyAST**
```
card 119111020 "深绿驯鹿" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            buff $self +0/+5
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119211010 《武斗女兵》
**PyAST**
```
card 119211010 "武斗女兵" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, rarity=1):
    clash:
        deal 2 damage to opponent:leader
    fanfare:
        grant_ability to self:board<Follower> All where has trait 士兵:
            clash:
                deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留交战时给予敌方的主战者 2 点伤害的能力（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119311020 《石英魔女》
**PyAST**
```
card 119311020 "石英魔女" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 1
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 119611020 《恶魔狂战士》
**PyAST**
```
card 119611020 "恶魔狂战士" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        repeat 3 times:
            modes Random(pick=1):
                option 1:
                    deal 1 damage to self:leader
                option 2:
                    deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119711030 《跃剑月兔妖》
**PyAST**
```
card 119711030 "跃剑月兔妖" (Follower, clan=主教, cost=5, atk=3, life=6, rarity=1):
    keywords: [rush]
    turn_end turn=Self:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为 5/8（标准 +2/+2）；保留突进及自己的回合结束时回复自己主战者 2 点生命值的能力。
**原文描述**
进化后 5/8：与进化前能力相同。
**结论**
通过

---

### 119341030 《银灰之星·阿莱斯特》
**PyAST**
```
card 119341030 "银灰之星·阿莱斯特" (Follower, clan=巫师, cost=5, atk=2, life=6, rarity=4):
    accelerate #119341030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            banish $selected
            banish self:deck<Card> Random(2)
    keywords: [drain]
    fanfare:
        if prop:DeckCount <= 20:
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        banish $selected
        banish self:deck<Card> Random(2)
```
**真实效果**
进化后身材为 4/8（标准 +2/+2）；保留吸血；进化时使 1 个敌方的从者消失，并随机使 2 张自己牌堆中的卡片消失。
**原文描述**
进化后 4/8：吸血 
进化时 使1个敌方的从者消失。随机使2张自己牌堆中的卡片消失。
**结论**
通过

---

### 119731020 《狐耳神父》
**PyAST**
```
card 119731020 "狐耳神父" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=3):
    accelerate #119731020 (cost=0):
        on_play:
            restore 2 life to self:leader
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 119831030 《山宏巨偶》
**PyAST**
```
card 119831030 "山宏巨偶" (Follower, clan=复仇者, cost=5, atk=5, life=5, rarity=3):
    accelerate #119831030 (cost=1):
        on_play:
            select self:board<Follower> Choose(1) where (base_card_id==900811010 and not is Evolved)
            evolve $selected
            draw 1
    fanfare:
        summon 3 #900811050
    last_words:
        add_to_hand 2 #900811050
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留谢幕曲增加 2 张悬丝傀儡到手牌中的能力（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119641010 《神狼·希斯》
**PyAST**
```
card 119641010 "神狼·希斯" (Follower, clan=吸血鬼, cost=6, atk=4, life=2, rarity=4):
    keywords: [rush, max_attacks_per_turn(2)]
    strike:
        grant_keyword storm to $self
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        lose_this_ability
    fanfare:
        if super_skybound_art:
            summon 2 #119641010
        else:
            if skybound_art:
                summon 1 #119641010
```
**真实效果**
进化后身材为 6/4（标准 +2/+2）；保留突进、1 回合可进行 2 次攻击、以及攻击时获得疾驰与下一次受到伤害转变为 0 后失去该攻击时能力的效果（入场曲除外）。
**原文描述**
进化后 6/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119141020 《异幻·天宫人马》
**PyAST**
```
card 119141020 "异幻·天宫人马" (Follower, clan=精灵, cost=6, atk=6, life=4, rarity=4):
    crystallize #119141020 (cost=1):
        countdown(1)
        last_words:
            draw 1
        on_return_to_hand on($self):
            draw 1
    strike:
        deal 1 damage to opponent:board<Follower> All
    on_return_to_hand on($self):
        deal 1 damage to opponent:board<Follower> All
    fanfare:
        set_stats opponent:board<Follower> All to _/1
```
**真实效果**
进化后身材为 8/6（标准 +2/+2）；保留攻击时或返回手牌时给予敌方从者全体 1 点伤害的能力（入场曲除外）。
**原文描述**
进化后 8/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119341020 《异幻·伊弗利特》
**PyAST**
```
card 119341020 "异幻·伊弗利特" (Follower, clan=巫师, cost=6, atk=5, life=4, rarity=4):
    crystallize #119341020 (cost=3):
        countdown(5)
        on_play on(self:hand<Follower> All) max=1:
            buff $trigger +1/+0
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #119341020
    on_enter on($self):
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 7/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 119421010 《爱的大殿堂·法斯堤巴》
**PyAST**
```
card 119421010 "爱的大殿堂·法斯堤巴" (Follower, clan=龙族, cost=6, atk=4, life=6, rarity=2):
    clash:
        debuff $opposing -2/-0
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            counter max_pp by -1
            evolve $self
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留交战时给予敌方交战从者 -2/-0 的能力（入场曲除外）。
**原文描述**
进化后 6/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119511010 《友善的死灵法师》
**PyAST**
```
card 119511010 "友善的死灵法师" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=1):
    fanfare:
        summon 1 #900511020
        reanimate(4)
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 119811030 《玩具修缮师》
**PyAST**
```
card 119811030 "玩具修缮师" (Follower, clan=复仇者, cost=6, atk=2, life=4, rarity=1):
    fanfare:
        summon 1 #900811080
```
**真实效果**
进化后身材为 4/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 119541030 《神异形·赛勒斯特号》
**PyAST**
```
card 119541030 "神异形·赛勒斯特号" (Follower, clan=死灵术士, cost=6, atk=3, life=5, rarity=4):
    crystallize #119541030 (cost=2):
        countdown(2)
        fanfare:
            grant_ability to opponent:leader [dur=UntilEndOfOpponentTurn]:
                aura:
                    damage_modifier HealedCap amount=1 mask=All reduce on $self
        last_words:
            summon 1 #119541030
    fanfare:
        grant_keyword suppress_spell to opponent:leader [dur=UntilEndOfOpponentTurn]
        grant_keyword suppress_amulet to opponent:leader [dur=UntilEndOfOpponentTurn]
    last_words:
        reanimate(2)
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留谢幕曲亡者召还 2 的能力（入场曲除外）。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119741030 《弗丽嘉》
**PyAST**
```
card 119741030 "弗丽嘉" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        discover 4 from self:shadow<Amulet> history=DestroyedThisMatch distinct Random(4) offer=4 to Board
        counter X on $self = count($created)
        destroy $created
        if ctr:X == 4:
            evolve $self
    strike if $self is Evolved:
        restore 4 life to self:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化后在攻击时回复自己的主战者 4 点生命值。
**原文描述**
进化后 6/6：攻击时 回复自己的主战者4点生命值。
**结论**
通过

---

### 119331010 《逍遥隐居的前国王·芙莉亚》
**PyAST**
```
card 119331010 "逍遥隐居的前国王·芙莉亚" (Follower, clan=巫师, cost=7, atk=4, life=4, rarity=3):
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        summon 1 #900331070
    evolve:
        evolve self:board<Follower> All where (base_card_id==900331070 and not is Evolved)
        grant_ability to self:board<Follower> All:
            turn_end turn=Self:
                restore 2 life to self:leader
                restore 2 life to $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化时使自己未进化的白泽全部进化，并给予自己的从者全体「自己的回合结束时，回复自己的主战者与这个从者 2 点生命值」效果。
**原文描述**
进化后 6/6：进化时 使自己未进化的白泽全部进化。给予自己的从者全体「自己的回合结束时，回复自己的主战者与这个从者2点生命值」效果。
**结论**
通过

---

### 119531010 《冥暗的钢刃·巴萨拉加》
**PyAST**
```
card 119531010 "冥暗的钢刃·巴萨拉加" (Follower, clan=死灵术士, cost=7, atk=4, life=7, rarity=3):
    keywords: [untouchable]
    last_words:
        summon 1 #119531010
```
**真实效果**
进化后身材为 6/9（标准 +2/+2）；保留敌方能力无法指定与谢幕曲召唤 1 个冥暗的钢刃·巴萨拉加的能力。
**原文描述**
进化后 6/9：与进化前能力相同。
**结论**
通过

---

### 119131010 《原始的恶神》
**PyAST**
```
card 119131010 "原始的恶神" (Follower, clan=精灵, cost=7, atk=4, life=6, rarity=3):
    accelerate #119131010 (cost=1):
        on_play:
            select self:board Choose(1) where (has kind Follower or has kind Amulet)
            bounce $selected
            deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        grant_ability to self:leader:
            on_play on(self:leader) max=1:
                counter pp by 2
                counter combo by 2
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；进化时回复自己的 PP 2 点。
**原文描述**
进化后 6/8：进化时 回复自己的PP 2点。
**结论**
通过

---

### 119231020 《锐斧战士》
**PyAST**
```
card 119231020 "锐斧战士" (Follower, clan=皇家护卫, cost=7, atk=2, life=7, rarity=3):
    keywords: [storm, bane]
    strike:
        counter pp by prop:Attack($self)
```
**真实效果**
进化后身材为 4/9（标准 +2/+2）；保留疾驰、必杀与攻击时回复等量于自身攻击力 PP 值的能力。
**原文描述**
进化后 4/9：与进化前能力相同。
**结论**
通过

---

### 119641020 《异幻·迪亚波罗斯》
**PyAST**
```
card 119641020 "异幻·迪亚波罗斯" (Follower, clan=吸血鬼, cost=7, atk=10, life=2, rarity=4):
    crystallize #119641020 (cost=3):
        countdown(7)
        turn_start turn=Self:
            restore 1 life to self:leader
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #119641020
    last_words:
        if is Vengeance(self:leader):
            deal 4 damage to opponent:board<Follower> All
            deal 4 damage to opponent:leader
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            deal 4 damage to opponent:board<Follower> All
            deal 4 damage to opponent:leader
        if ctr:wrath >= 7:
            deal 4 damage to opponent:board<Follower> All
            deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 12/4（标准 +2/+2）；保留谢幕曲（复仇/渴望/狂乱各给予敌方主战者与敌方从者全体 4 点伤害）的能力。
**原文描述**
进化后 12/4：与进化前能力相同。
**结论**
通过

---

### 119721020 《星界的艇人·诺亚》
**PyAST**
```
card 119721020 "星界的艇人·诺亚" (Follower, clan=主教, cost=7, atk=1, life=1, rarity=2):
    crystallize #119721020 (cost=1):
        countdown(4)
        last_words:
            summon 1 #119721020
    on_enter on($self):
        buff $self +ctr:rally/+ctr:rally
        if ctr:rally >= 10:
            evolve $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        silence $selected
        debuff $selected -0/-5
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 119711020 《圣洁之虎》
**PyAST**
```
card 119711020 "圣洁之虎" (Follower, clan=主教, cost=7, atk=3, life=3, rarity=1):
    crystallize #119711020 (cost=3):
        countdown(2)
        last_words:
            summon 1 #900741030
            summon 1 #900711020
    keywords: [storm]
    fanfare:
        summon 1 #900741030
        summon 1 #900711020
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119241030 《神异形·舒瓦莉》
**PyAST**
```
card 119241030 "神异形·舒瓦莉" (Follower, clan=皇家护卫, cost=7, atk=5, life=9, rarity=4):
    fuse: any:board All where has trait 指挥官
    crystallize #119241030 (cost=1):
        countdown(1)
        fanfare:
            if ctr:fuse_count >= 1:
                silence opponent:board<Follower> All
        last_words:
            draw 1
    keywords: [ward]
    fanfare:
        if ctr:fuse_count >= 1:
            damage_modifier TakenCap amount=4 mask=All reduce on self:leader
            damage_modifier TakenCap amount=4 mask=All reduce on self:board<Follower> All
```
**真实效果**
进化后身材为 7/11（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 7/11：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119431030 《加鲁古尤》
**PyAST**
```
card 119431030 "加鲁古尤" (Follower, clan=龙族, cost=7, atk=4, life=6, rarity=3):
    keywords: [storm, bane, ward]
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留疾驰、必杀与守护。
**原文描述**
进化后 6/8：与进化前能力相同。
**结论**
通过

---

### 119841030 《神异形·克罗萨斯》
**PyAST**
```
card 119841030 "神异形·克罗萨斯" (Follower, clan=复仇者, cost=7, atk=8, life=7, rarity=4, evolved_attack=8, evolved_life=7):
    crystallize #119841030 (cost=3):
        countdown(3)
        fanfare:
            select opponent:board<Follower> Choose(1)
            if prop:DeckCount % 2 == 0:
                deal 5 damage to $selected
            else:
                deal 3 damage to $selected
        last_words:
            summon 1 #119841030
            evolve $created
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 5 damage to $selected
        deal 5 damage to opponent:leader
    on_evolve on($self):
        remove_keyword ward from $self
        grant_keyword cannot_attack to $self
    turn_end turn=Self if $self is Evolved:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
        set_stats $self to _/1
```
**真实效果**
进化后身材为 8/7（非标准 +0/+0）；进化时失去守护并获得无法进行攻击；进化后在自己的回合结束时，随机给予 1 个敌方的从者与敌方的主战者各 3 点伤害，并使这个从者的生命值转变为 1。
**原文描述**
进化后 8/7：（没有守护效果）
无法进行攻击。
自己的回合结束时，给予随机1个敌方的从者与敌方的主战者各3点伤害。使这个从者的生命值转变为1。
**结论**
通过

---

### 119241010 《刀神·欧克托》
**PyAST**
```
card 119241010 "刀神·欧克托" (Follower, clan=皇家护卫, cost=8, atk=7, life=6, rarity=4):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            evolve $self
    fanfare:
        if skybound_art:
            reduce_cost self:hand<Card> All where (has clan 皇室护卫 and has kind Follower) by 5
        if super_skybound_art:
            reduce_cost self:deck<Card> All where (has clan 皇室护卫 and has kind Follower) by 5
    on_evolve on($self):
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为 9/8（标准 +2/+2）；保留突进；进化时获得「1 回合中可进行 2 次攻击」。
**原文描述**
进化后 9/8：突进 
1回合中可进行2次攻击。
**结论**
通过

---

### 119211030 《蛮冲铁犀》
**PyAST**
```
card 119211030 "蛮冲铁犀" (Follower, clan=皇家护卫, cost=8, atk=8, life=4, rarity=1):
    keywords: [rush]
    fanfare:
        select opponent:board Random(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后身材为 10/6（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 10/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119311030 《暴烈巨像》
**PyAST**
```
card 119311030 "暴烈巨像" (Follower, clan=巫师, cost=8, atk=6, life=6, rarity=1):
    crystallize #119311030 (cost=2):
        traits: [土之印]
        last_words:
            summon 1 #900311030
    keywords: [rush]
    last_words:
        summon 2 #900311030
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留突进与谢幕曲召唤 2 个守护者巨像的能力。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 119531030 《骸骨支配者》
**PyAST**
```
card 119531030 "骸骨支配者" (Follower, clan=死灵术士, cost=8, atk=5, life=5, rarity=3):
    accelerate #119531030 (cost=1):
        on_play:
            draw 1
            burial_rite 1 -> $buried
            if count($buried) > 0:
                restore 2 life to self:leader
    keywords: [ward]
    fanfare:
        summon 1 #900541060
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 119111040 《迅风妖精》
**PyAST**
```
card 119111040 "迅风妖精" (Follower, clan=精灵, cost=9, atk=3, life=3, rarity=1):
    accelerate #119111040 (cost=1):
        on_play:
            select self:board Choose(1) where (has kind Follower or has kind Amulet)
            bounce $selected
            add_to_hand 1 #900111020
    keywords: [storm, max_attacks_per_turn(2)]
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰与 1 回合中可进行 2 次攻击。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 119421020 《独步古今的大拳豪·刚特克泽》
**PyAST**
```
card 119421020 "独步古今的大拳豪·刚特克泽" (Follower, clan=龙族, cost=9, atk=8, life=7, rarity=2):
    keywords: [rush]
    strike:
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为 10/9（标准 +2/+2）；保留突进与攻击时给予敌方主战者等同于自身攻击力伤害的能力。
**原文描述**
进化后 10/9：与进化前能力相同。
**结论**
通过

---

### 119831020 《巨械工厂》
**PyAST**
```
card 119831020 "巨械工厂" (Follower, clan=复仇者, cost=10, atk=6, life=6, rarity=3):
    crystallize #119831020 (cost=5):
        on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
            grant_keyword rush to $trigger
            counter pp by 1
            draw 1
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/+distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)
        grant_keyword storm to $selected
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 119541020 《死灭之剑皇》
**PyAST**
```
card 119541020 "死灭之剑皇" (Follower, clan=死灵术士, cost=10, atk=1, life=7, rarity=4, evolved_attack=7, evolved_life=7):
    keywords: [bane, cannot_evolve_with_ep]
    turn_end turn=Self:
        if count(self:board<Card> All) == 5 and ctr:shadow >= 15:
            set_cost $self to 0
    on_enter on($self):
        pay shadow(20):
            evolve $self
    on_evolve on($self):
        grant_ability to $self:
            turn_end turn=Self:
                banish opponent:board<Card> All
```
**真实效果**
进化后身材为 7/7（非标准 +6/+0）；保留必杀；进化后拥有「自己的回合结束时，使敌方的从者与护符全部消失」的能力。
**原文描述**
进化后 7/7：必杀 
自己的回合结束时，使敌方的从者与护符全部消失。
**结论**
通过

---

### 119041010 《原始之龙·巴哈姆特》
**PyAST**
```
card 119041010 "原始之龙·巴哈姆特" (Follower, clan=中立, cost=10, atk=12, life=10, rarity=4):
    accelerate #119041010 (cost=5):
        on_play:
            deal 4 damage to self:board<Follower> All
            deal 4 damage to opponent:board<Follower> All
            damage_modifier DealtDelta amount=1 mask=All increase on self:leader [dur=ThisTurn]
    fanfare:
        repeat 12 times:
            if count(self:board<Follower> other All) > 0:
                deal 1 damage to self:board<Follower> other Random(1)
            else:
                deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 14/12（标准 +2/+2），无进化后能力。
**原文描述**
进化后 14/12：(无效果)
**结论**
通过

---

### 119441020 《神鱼·迪兹列斯坦》
**PyAST**
```
card 119441020 "神鱼·迪兹列斯坦" (Follower, clan=龙族, cost=17, atk=13, life=13, rarity=4):
    accelerate #119441020 (cost=1):
        on_play:
            draw 1
            if ctr:ep@self > ctr:ep@opp:
                summon 1 #900444020
    turn_end turn=Self:
        if ctr:max_pp >= 10:
            reduce_cost $self by 10
    fanfare:
        debuff opponent:board<Follower> All -(ctr:pp)/-(ctr:pp)
    evolve:
        select any:board other Choose(1)
        bounce $selected
```
**真实效果**
进化后身材为 15/15（标准 +2/+2）；进化时使 1 张战场上的其他卡片返回手牌中。
**原文描述**
进化后 15/15：进化时 使1张战场上的其他卡片返回手牌中。
**结论**
通过
