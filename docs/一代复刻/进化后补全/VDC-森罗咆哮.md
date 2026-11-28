# VDC 森罗咆哮 · 进化后效果补全与审阅

> 进度：87 / 87（通过 86 / 错误 1 / 悬置 0）

---

### 114721010 《警察神官·帕茵》
**PyAST**
```
card 114721010 "警察神官·帕茵" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword rush to $selected
        deal 1 damage to $selected
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 114521020 《死尸犬》
**PyAST**
```
card 114521020 "死尸犬" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        buff $self +2/+2
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进，且每当自己的那塔拉的大树被破坏时，获得 +2/+2 效果。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 114431020 《华丽龙人·玛利翁》
**PyAST**
```
card 114431020 "华丽龙人·玛利翁" (Follower, clan=龙族, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if overflow:
            tutor self:deck<Follower> Random(1) where (has clan 龙 and base_card_id != 114431020)
            buff $created +1/+0
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 114031010 《荒野领路人》
**PyAST**
```
card 114031010 "荒野领路人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
    evolve:
        add_to_hand 1 #900034030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；谢幕曲若自己战场上没有那塔拉的大树，则召唤 1 个那塔拉的大树到战场上；进化时增加 1 张那塔拉的大树到手牌中。
**原文描述**
进化后 4/4：谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
进化时 增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 114721020 《翼族制裁者》
**PyAST**
```
card 114721020 "翼族制裁者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_enter on(self:board<Amulet> All):
        deal 1 damage to opponent:leader
    on_enter on(self:board<Amulet> All where base_card_id==900034030):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每当护符进入自己战场时给予敌方主战者 1 点伤害、每当那塔拉的大树进入自己战场时随机给予 1 个敌方随从 1 点伤害的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 114011020 《甜品侦探》
**PyAST**
```
card 114011020 "甜品侦探" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #109014010
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 114311010 《大地元素使》
**PyAST**
```
card 114311010 "大地元素使" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if prop:DeckCount <= 20:
            buff $self +2/+2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114121020 《花艳之魂》
**PyAST**
```
card 114121020 "花艳之魂" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=2):
    turn_end turn=Self:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            summon 1 #900111010
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        buff $trigger +1/+1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留自己回合结束时若有那塔拉的大树则召唤 1 个妖精、每当妖精进入自己战场时给予该随从 +1/+1 的能力。
**原文描述**
进化后 3/5：与进化前能力相同。
**结论**
通过

---

### 114711030 《天翼之鼠》
**PyAST**
```
card 114711030 "天翼之鼠" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if count(self:board<Amulet> All) >= 2:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114811020 《人偶宗师》
**PyAST**
```
card 114811020 "人偶宗师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 1 #900811050
            grant_keyword bane to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114811030 《尖钻刺猬》
**PyAST**
```
card 114811030 "尖钻刺猬" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114511030 《羊骸之灵》
**PyAST**
```
card 114511030 "羊骸之灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
    last_words:
        gain_shadows 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；谢幕曲使自己的墓场 +1。
**原文描述**
进化后 4/4：谢幕曲 自己的墓场+1。
**结论**
通过

---

### 114421010 《碧沫人鱼》
**PyAST**
```
card 114421010 "碧沫人鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #110421020
            option 2:
                add_to_hand 1 #113411010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114411030 《雷电迅猛龙》
**PyAST**
```
card 114411030 "雷电迅猛龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if overflow:
            add_to_hand 2 #900034030
        else:
            add_to_hand 1 #900034030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114541020 《托特》
**PyAST**
```
card 114541020 "托特" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=4):
    last_words:
        draw 1
    fanfare:
        if count(self:shadow<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            grant_ability to self:leader:
                on_enter on(self:board<Card> All):
                    grant_ability to $trigger:
                        last_words:
                            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；谢幕曲抽取 1 张卡片。
**原文描述**
进化后 3/4：谢幕曲 抽取1张卡片。
**结论**
通过

---

### 114221020 《神准狙击手·瓦路兹》
**PyAST**
```
card 114221020 "神准狙击手·瓦路兹" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            banish $selected
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        destroy $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时选择 1 个生命值为 3 以下的敌方随从将其破坏。
**原文描述**
进化后 4/4：进化时 破坏1个生命值为3以下的敌方随从。
**结论**
通过

---

### 114311030 《豪腕巨像》
**PyAST**
```
card 114311030 "豪腕巨像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                grant_keyword rush to $self
                summon 1 #900311110
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114211030 《斧枪战狼》
**PyAST**
```
card 114211030 "斧枪战狼" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            counter pp by 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114611030 《躁狂蝙蝠》
**PyAST**
```
card 114611030 "躁狂蝙蝠" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if is Vengeance(self:leader):
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114611010 《蕾拉洁》
**PyAST**
```
card 114611010 "蕾拉洁" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        draw 1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 114111030 《骇世树精》
**PyAST**
```
card 114111030 "骇世树精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if ctr:combo >= 3:
            add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114131020 《萌芽的化身》
**PyAST**
```
card 114131020 "萌芽的化身" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=3):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            add_to_hand 2 #900111010
            grant_keyword rush to $self
        else:
            add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 5/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 114021010 《极品大萝卜》
**PyAST**
```
card 114021010 "极品大萝卜" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            add_to_hand 1 #114021010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲若自己战场上有那塔拉的大树则增加 1 张极品大萝卜到手牌中的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 114831020 《净化之辉·慕妮耶》
**PyAST**
```
card 114831020 "净化之辉·慕妮耶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        silence any:board<Follower> other All
    evolve:
        select opponent:board<Amulet> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时选择 1 个敌方的护符使其消失。
**原文描述**
进化后 4/4：进化时 使1个敌方的护符消失。
**结论**
通过

---

### 114541030 《传奇之骸》
**PyAST**
```
card 114541030 "传奇之骸" (Follower, clan=死灵术士, cost=2, atk=1, life=1, evolved_attack=5, evolved_life=5, rarity=4):
    keywords: [bane, untouchable, cannot_evolve_with_ep]
    fanfare:
        pay shadow(8):
            evolve $self
```
**真实效果**
进化后身材为 5/5（非标准身材）；保留必杀与敌方能力无法指定此卡片的效果。
**原文描述**
进化后 5/5：必杀 
敌方的能力无法指定此卡片。
**结论**
通过

---

### 114411020 《龙族大厨》
**PyAST**
```
card 114411020 "龙族大厨" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            restore 3 life to self:leader
        else:
            restore 1 life to self:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 114531010 《不容侵犯之死灵·黑利欧》
**PyAST**
```
card 114531010 "不容侵犯之死灵·黑利欧" (Follower, clan=死灵术士, cost=3, atk=2, life=1, evolved_attack=3, evolved_life=2, rarity=3):
    last_words:
        if $self is Evolved:
            grant_ability to self:leader:
                turn_end turn=Opponent:
                    summon 1 #900511040
                    lose_this_ability
        else:
            grant_ability to self:leader:
                turn_end turn=Opponent:
                    summon 1 #900512020
                    lose_this_ability
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            evolve $self
```
**真实效果**
进化后身材为 3/2（非标准身材）；进化后的谢幕曲给予自己主战者「敌方回合结束时，召唤 1 个巫妖（#900511040）到战场上，并失去此能力」效果。
**原文描述**
进化后 3/2：谢幕曲 给予自己的主战者「敌方的回合结束时，召唤1个巫妖到战场上，并失去此能力」效果。
**结论**
通过

---

### 114821020 《暗云巫女·叶涅司》
**PyAST**
```
card 114821020 "暗云巫女·叶涅司" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=2):
    keywords: [not_be_attacked]
    on_resonance:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留无法被攻击及每当由非共鸣转变为共鸣时对敌方随从全体与敌方主战者各造成 1 点伤害的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 114511020 《附身的怨灵》
**PyAST**
```
card 114511020 "附身的怨灵" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
            grant_keyword bane to $self
            select self:board<Follower> other Choose(1)
            grant_keyword bane to $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 114011010 《妙厨少女》
**PyAST**
```
card 114011010 "妙厨少女" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Card> distinct Random(2) where has trait 自然
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 114211010 《盗贼少女》
**PyAST**
```
card 114211010 "盗贼少女" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=1):
    choice: #900214030
    choice: #900214040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900214030 or base_card_id==900214040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 114421020 《旋风翼龙》
**PyAST**
```
card 114421020 "旋风翼龙" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            select self:board<Amulet> Choose(1) where base_card_id==900034030
            destroy $selected
            gain_max_pp 1
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；谢幕曲若自己战场上没有那塔拉的大树，则召唤 1 个那塔拉的大树到战场上。
**原文描述**
进化后 4/4：谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 114341020 《魔神使役者》
**PyAST**
```
card 114341020 "魔神使役者" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:spellboost >= 12:
            add_to_hand 1 #106141010
            add_to_hand 1 #110241020
            add_to_hand 1 #109441020
        else:
            if ctr:spellboost >= 6:
                add_to_hand 1 #106141010
                add_to_hand 1 #110241020
            else:
                add_to_hand 1 #106141010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 114321010 《炎元素术师》
**PyAST**
```
card 114321010 "炎元素术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1) -> $tree
            bounce $selected
            if prop:BaseCardId($selected) == 900034030:
                deal 2 damage to self:board<Follower> All
                deal 2 damage to opponent:board<Follower> All
            else:
                deal 1 damage to self:board<Follower> All
                deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 114621020 《狂气的狼人》
**PyAST**
```
card 114621020 "狂气的狼人" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword bane to $self
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留突进效果。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 114131010 《丰饶斗士·爱莉涅》
**PyAST**
```
card 114131010 "丰饶斗士·爱莉涅" (Follower, clan=精灵, cost=3, atk=3, life=3, evolved_attack=4, evolved_life=4, rarity=3):
    fanfare:
        if ctr:combo >= 5:
            evolve $self
    aura if $self is Evolved:
        grant_keyword ward to $self
        grant_keyword max_attacks_per_turn(2) to $self
    strike if $self is Evolved:
        damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
进化后身材为 4/4（非标准身材）；进化后具有守护与每回合可攻击 2 次的效果，且攻击时到回合结束为止自身受到的所有伤害均降为 0。
**原文描述**
进化后 4/4：守护 
这个随从在1回合中可进行2次攻击。
攻击时 到回合结束为止，这个随从受到的伤害皆转变为0。
**结论**
通过

---

### 114311020 《激欲的炼金术师》
**PyAST**
```
card 114311020 "激欲的炼金术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        spawn_copy 1 of $selected to Hand
        reduce_cost self:hand<Amulet> All where base_card_id==prop:BaseCardId($selected) by 1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 114611020 《激斩巨魔》
**PyAST**
```
card 114611020 "激斩巨魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            deal 3 damage to opponent:board<Follower> Choose(1)
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 114141010 《妖精剑师·阿玛兹》
**PyAST**
```
card 114141010 "妖精剑师·阿玛兹" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if count(self:hand<Card> All where base_card_id==900111010) >= 2:
            buff $self +1/+1
            grant_keyword ward to $self
        if count(self:hand<Card> All where base_card_id==900111010) >= 4:
            buff $self +1/+1
            grant_keyword bane to $self
        if count(self:hand<Card> All where base_card_id==900111010) >= 6:
            buff self:hand<Card> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:hand<Card> All where base_card_id==900111010
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 114641030 《库德拉克》
**PyAST**
```
card 114641030 "库德拉克" (Follower, clan=吸血鬼, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        deal 1 damage to self:leader
        deal prop:Attack($self) damage to opponent:board<Follower> All
    last_words:
        deal 1 damage to self:leader
        if $self is Evolved:
            spawn 3 #114641030 to Deck
            set_stats $created to 3/5
        else:
            spawn 1 #114641030 to Deck
            set_stats $created to 3/5
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；进化后的谢幕曲给予自己主战者 1 点伤害，并增加 3 张攻击力 3/生命值 5 的库德拉克卡片到牌堆中。
**原文描述**
进化后 3/5：谢幕曲 给予自己的主战者1点伤害。增加3张攻击力3/生命值5的库德拉克卡片到牌堆中。
**结论**
通过

---

### 114531030 《热战的僵尸少女》
**PyAST**
```
card 114531030 "热战的僵尸少女" (Follower, clan=死灵术士, cost=3, atk=3, life=3, evolved_attack=4, evolved_life=4, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            reanimate(3)
    on_reanimate:
        evolve $self
    last_words if $self is Evolved:
        gain_shadows 4
```
**真实效果**
进化后身材为 4/4（非标准身材）；进化后具有谢幕曲使自己的墓场 +4 的效果。
**原文描述**
进化后 4/4：谢幕曲 自己的墓场+4。
**结论**
通过

---

### 114241030 《妖刃之鬼·椿》
**PyAST**
```
card 114241030 "妖刃之鬼·椿" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=4):
    keywords: [ambush]
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
            buff $self +1/+1
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留潜行效果。
**原文描述**
进化后 5/4：潜行
**结论**
通过

---

### 114241020 《王者威光·贝里昂》
**PyAST**
```
card 114241020 "王者威光·贝里昂" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            on_counter_change on(self:leader) max=1:
                add_to_hand 1 #900244020
    evolve:
        counter pp by 1
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留守护；进化时回复自己的 PP 1 点。
**原文描述**
进化后 6/6：守护 
进化时 回复自己的PP 1点。
**结论**
通过

---

### 114111010 《调皮的精灵》
**PyAST**
```
card 114111010 "调皮的精灵" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    crystallize #114111010 (cost=1):
        countdown(3)
        turn_end turn=Self:
            add_to_hand 1 #900111010
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 114441020 《诅咒之影·拜迪》
**PyAST**
```
card 114441020 "诅咒之影·拜迪" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900441130
    aura if $self is Evolved:
        grant_keyword bane to $self
    evolve:
        reduce_cost self:hand<Card> All where base_card_id==900441130 by 2
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化后具有必杀效果；进化时使自己手牌中的影之侵蚀卡片全部消费 -2。
**原文描述**
进化后 6/6：必杀 
进化时 使自己手牌中的影之侵蚀卡片全部消费-2。
**结论**
通过

---

### 114121010 《尖枪精灵》
**PyAST**
```
card 114121010 "尖枪精灵" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=2):
    keywords: [storm]
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留疾驰，且谢幕曲给予敌方主战者 2 点伤害。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 114621010 《吸血鬼探索者·尤娜》
**PyAST**
```
card 114621010 "吸血鬼探索者·尤娜" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        draw 5 - count(self:hand All)
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 114821010 《机动猛虎》
**PyAST**
```
card 114821010 "机动猛虎" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    keywords: [rush]
    strike:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
        else:
            buff $self +1/+1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留突进，以及攻击时若自己战场上没有那塔拉的大树则召唤 1 个、若有则获得 +1/+1 的能力。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 114511010 《灵魂掠夺者》
**PyAST**
```
card 114511010 "灵魂掠夺者" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        pay shadow(3):
            summon 1 #900512020
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 114741010 《灵鼠族公主·蜜尔菲》
**PyAST**
```
card 114741010 "灵鼠族公主·蜜尔菲" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    on_enter on(self:board<Amulet> All where base_card_id==900034030):
        if count(self:board<Follower> All where base_card_id==900741050) == 0:
            summon 1 #900741050
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 3 #900034030
            counter pp by 3
        else:
            add_to_hand 1 #900034030
    strike if $self is Evolved:
        counter pp by 1
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留每当那塔拉的大树进入自己战场时若无灵鼠族小小骑士则召唤 1 个的能力；进化后攻击时回复自己的 PP 1 点。
**原文描述**
进化后 6/5：每当那塔拉的大树进入自己的战场时，如果自己的战场上没有灵鼠族小小骑士，则会召唤1个灵鼠族小小骑士到战场上。
攻击时 回复自己的PP 1点。
**结论**
通过

---

### 114841020 《绝高无上·谦恭》
**PyAST**
```
card 114841020 "绝高无上·谦恭" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=4):
    accelerate #114841020 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal count(self:deck<Card> All where has trait 创造物) damage to $selected
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword free_evolve to $self
            reduce_cost self:hand<Card> All where has trait 创造物 by 1
    evolve:
        grant_ability to self:leader:
            turn_end turn=Self:
                counter X on $self = distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
                if count(opponent:board<Follower> All) > 0:
                    deal ctr:X damage to opponent:board<Follower> Random(1)
                else:
                    deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；进化时给予自己的主战者「自己的回合结束时，若敌方战场上有随从，则随机给予 1 个敌方随从与本次对战中自己已被破坏的创造物卡名称种类数等量的伤害；若敌方战场上没有随从，则给予敌方主战者等量伤害」效果。
**原文描述**
进化后 5/6：进化时 这场对战中，给予自己的主战者「自己的回合结束时，如果敌方的战场上有随从，则会随机给予1个敌方的随从与「本次对战中自己已被破坏的创造物卡名称之种类」等量的伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 114141020 《回归的拥抱·拉缇卡》
**PyAST**
```
card 114141020 "回归的拥抱·拉缇卡" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        if count(self:hand<Card> All where base_card_id==900111010) > 0:
            deal 2 damage to opponent:board<Follower> All
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword free_evolve to $self
    evolve:
        add_to_hand 1 #900144020
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化时增加 1 张宏大的回归（#900144020）卡片到手牌中。
**原文描述**
进化后 6/6：进化时 增加1张宏大的回归卡片到手牌中。
**结论**
错误（卡包缺口）：衍生物《宏大的回归》(#900144020) 未收录于 sv1-vdc/pack.json

---

### 114541010 《死灵聚集体·鲁蓓露》
**PyAST**
```
card 114541010 "死灵聚集体·鲁蓓露" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=4):
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        summon 1 #900541060
    fanfare:
        add_to_hand 1 #900034030
        summon 1 #900541060
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留每当自己的那塔拉的大树被破坏时召唤 1 个死灵兽群到战场上的能力。
**原文描述**
进化后 5/7：每当自己的那塔拉的大树被破坏时，召唤1个死灵兽群到战场上。
**结论**
通过

---

### 114411040 《刺针龙人》
**PyAST**
```
card 114411040 "刺针龙人" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if has state Damaged($selected):
            deal 3 damage to $selected
        else:
            deal 1 damage to $selected
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 114711010 《圣具修女》
**PyAST**
```
card 114711010 "圣具修女" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(1)
    aura if $self is Evolved:
        grant_keyword bane to $self
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；进化后具有必杀效果。
**原文描述**
进化后 5/7：必杀
**结论**
通过

---

### 114021020 《美食传教士》
**PyAST**
```
card 114021020 "美食传教士" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        if count(self:hand<Card> All where has trait 自然) > 0:
            buff $selected +2/+2
        else:
            buff $selected +1/+1
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 114511040 《孤寂鬼魂》
**PyAST**
```
card 114511040 "孤寂鬼魂" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=1):
    last_words:
        grant_ability to self:leader:
            turn_end turn=Opponent:
                summon 2 #900511020
                lose_this_ability
```
**真实效果**
进化后身材为 7/6（标准 +2/+2）；保留谢幕曲给予自己主战者「敌方回合结束时，召唤 2 个怨灵到战场上，并失去此能力」的效果。
**原文描述**
进化后 7/6：与进化前能力相同。
**结论**
通过

---

### 114531020 《不灭巨象》
**PyAST**
```
card 114531020 "不灭巨象" (Follower, clan=死灵术士, cost=5, atk=4, life=3, rarity=3):
    keywords: [untouchable]
    last_words:
        grant_ability to self:board<Amulet> Random(1) where base_card_id==900034030:
            last_words:
                summon 1 #114531020
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留敌方能力无法指定此卡片，以及谢幕曲随机给予 1 个自己的那塔拉的大树「谢幕曲 召唤 1 只不灭巨象到战场上」的能力。
**原文描述**
进化后 6/5：与进化前能力相同。
**结论**
通过

---

### 114211020 《雷维翁探索者》
**PyAST**
```
card 114211020 "雷维翁探索者" (Follower, clan=皇家护卫, cost=5, atk=3, life=4, rarity=1):
    traits: [雷维翁]
    keywords: [ward]
    fanfare:
        tutor self:deck<Card> distinct Random(2) where (has trait 雷维翁 and base_card_id != 114211020)
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；保留守护效果。
**原文描述**
进化后 5/6：守护
**结论**
通过

---

### 114221010 《疾跃的兽人战士》
**PyAST**
```
card 114221010 "疾跃的兽人战士" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare [enhance(8)]:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            counter pp by 3
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留突进效果。
**原文描述**
进化后 6/6：突进
**结论**
通过

---

### 114631010 《蒙面斗士·莎兰婕亚》
**PyAST**
```
card 114631010 "蒙面斗士·莎兰婕亚" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=3):
    keywords: [bane]
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留必杀效果。
**原文描述**
进化后 6/7：必杀
**结论**
通过

---

### 114731010 《审判之圣枪执行者》
**PyAST**
```
card 114731010 "审判之圣枪执行者" (Follower, clan=主教, cost=5, atk=5, life=4, rarity=3):
    crystallize #114731010 (cost=2):
        countdown(3)
        last_words:
            summon 1 #114731010
    keywords: [rush]
    strike:
        if ctr:ep@self > ctr:ep@opp:
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
进化后身材为 7/6（标准 +2/+2）；保留突进，以及攻击时若自己剩余 EP 多于敌方 EP 则到回合结束为止受到的伤害均降为 0 的能力。
**原文描述**
进化后 7/6：突进 
攻击时 如果自己剩余的EP多于敌方的EP，则到回合结束为止，这个随从受到的伤害皆转变为0。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 114331020 《混沌巫术师》
**PyAST**
```
card 114331020 "混沌巫术师" (Follower, clan=巫师, cost=5, atk=1, life=2, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 2
    evolve:
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；进化时使自己手牌中的卡片全部发动 1 次魔力增幅。
**原文描述**
进化后 3/4：进化时 发动魔力增幅 。
**结论**
通过

---

### 114341030 《秘仪魔女·梅蒂亚》
**PyAST**
```
card 114341030 "秘仪魔女·梅蒂亚" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    last_words:
        summon 1 #113312010
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #900311030
            recover_ep 1
    evolve:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
                transform $selected into #900311020
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留谢幕曲召唤 1 个魔女的大锅炉到战场上；进化时发动土之秘术，使 1 个敌方随从或敌方护符变身为泥尘巨像（#900311020）。
**原文描述**
进化后 6/7：谢幕曲 召唤1个魔女的大锅炉到战场上。
进化时 土之秘术 使1个敌方的随从或1个敌方的护符变身为泥尘巨像。
**结论**
通过

---

### 114631030 《恶怨保镖·巴尔特》
**PyAST**
```
card 114631030 "恶怨保镖·巴尔特" (Follower, clan=吸血鬼, cost=5, atk=5, life=3, rarity=3):
    accelerate #114631030 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal ctr:wrath damage to $selected
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为 7/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/5：(无效果)
**结论**
通过

---

### 114711020 《过拥神宠的圣职者》
**PyAST**
```
card 114711020 "过拥神宠的圣职者" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=1):
    crystallize #114711020 (cost=2):
        countdown(1)
        last_words:
            banish opponent:board<Follower> Random(1)
    last_words:
        banish opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留谢幕曲随机使 1 个敌方随从消失的能力。
**原文描述**
进化后 7/7：谢幕曲 随机使1个敌方的随从消失。
**结论**
通过

---

### 114041020 《希瓦》
**PyAST**
```
card 114041020 "希瓦" (Follower, clan=中立, cost=6, atk=5, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:TurnIndex % 3 == 0:
                    restore 2 life to self:leader
                if prop:TurnIndex % 3 == 1:
                    buff self:board<Follower> All +1/+0
                if prop:TurnIndex % 3 == 2:
                    deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；保留守护效果。
**原文描述**
进化后 7/8：守护
**结论**
通过

---

### 114111020 《强袭精灵》
**PyAST**
```
card 114111020 "强袭精灵" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=1):
    keywords: [rush]
    fanfare:
        buff $self +count(self:hand<Card> All where base_card_id==900111010)/+count(self:hand<Card> All where base_card_id==900111010)
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留突进效果。
**原文描述**
进化后 6/6：突进
**结论**
通过

---

### 114641010 《仁义恶魔·夕月》
**PyAST**
```
card 114641010 "仁义恶魔·夕月" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=4):
    accelerate #114641010 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1) where prop:Life <= 4
            destroy $selected
            deal 1 damage to self:leader
    fanfare:
        destroy opponent:board<Follower> Random(2)
        if not is Vengeance(self:leader):
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                turn_start turn=Self:
                    counter pp by -2
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 114831010 《加农炮寄居蟹》
**PyAST**
```
card 114831010 "加农炮寄居蟹" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=3):
    turn_end turn=Self:
        if prop:DeckCount % 2 == 0 or count(self:board<Amulet> All where base_card_id==900034030) > 0:
            summon 1 #114831010
            buff $created -(prop:Attack($self) / 2)/-(prop:Life($self) / 2)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留自己回合结束时若共鸣或有那塔拉的大树则召唤 1 只半数身材的加农炮寄居蟹到战场上的能力。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 114631020 《夜袭的吸血鬼》
**PyAST**
```
card 114631020 "夜袭的吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=3):
    crystallize #114631020 (cost=1):
        countdown(1)
        last_words:
            tutor self:deck<Card> Random(1) where has trait 自然
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            deal 2 damage to opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为 7/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 114431010 《雾冰三角龙》
**PyAST**
```
card 114431010 "雾冰三角龙" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            select self:board<Amulet> Choose(1) where base_card_id==900034030
            destroy $selected
            select opponent:board<Follower> Choose(1)
            destroy $selected
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留谢幕曲若自己战场上没有那塔拉的大树则召唤 1 个那塔拉的大树到战场上的能力。
**原文描述**
进化后 7/7：谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 114231010 《森林公主·米丝特莉娜》
**PyAST**
```
card 114231010 "森林公主·米丝特莉娜" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=3):
    accelerate #114231010 (cost=1):
        on_play:
            add_to_hand 1 #900234030
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900234030
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            counter pp by 2
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留守护效果。
**原文描述**
进化后 6/8：守护
**结论**
通过

---

### 114241010 《君临的猛虎》
**PyAST**
```
card 114241010 "君临的猛虎" (Follower, clan=皇家护卫, cost=7, atk=4, life=4, rarity=4):
    accelerate #114241010 (cost=3):
        on_play:
            summon 3 #900211070
    keywords: [storm]
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
            select self:board<Follower> other Choose(1)
            buff $selected +2/+2
            grant_keyword storm to $selected
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留疾驰效果。
**原文描述**
进化后 6/6：疾驰
**结论**
通过

---

### 114641020 《胎动的魔神》
**PyAST**
```
card 114641020 "胎动的魔神" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    fanfare:
        restore 3 life to self:leader
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword free_evolve to $self
    evolve:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:hand All) >= 8:
                    counter X on $self = count(self:hand All) - 7
                    repeat ctr:X times:
                        select self:hand Random(1)
                        discard $selected
                    deal ctr:X * 2 damage to opponent:leader
            turn_start turn=Self:
                draw 1
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；进化时给予自己主战者「自己回合结束时若自己手牌张数为 8 以上则随机舍弃至 7 张并给予敌方主战者舍弃张数 2 倍的伤害」及「自己回合开始时抽取 1 张卡片」效果。
**原文描述**
进化后 6/7：进化时 这场对战中，给予自己的主战者「自己的回合结束时，如果自己手牌中的卡片张数为8以上，则会随机舍弃至7张，并给予敌方的主战者与「舍弃的卡片张数的2倍」等量的伤害」及「自己的回合开始时，抽取1张卡片」效果。主战者无法重复迭加上述效果。
**结论**
通过

---

### 114811010 《光明射手》
**PyAST**
```
card 114811010 "光明射手" (Follower, clan=复仇者, cost=7, atk=4, life=6, rarity=1):
    crystallize #114811010 (cost=1):
        countdown(2)
        turn_end turn=Self:
            spawn 1 #900811030 to Deck
            spawn 1 #900811010 to Deck
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为 6/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/8：(无效果)
**结论**
通过

---

### 114341010 《究极元素》
**PyAST**
```
card 114341010 "究极元素" (Follower, clan=巫师, cost=7, atk=3, life=3, rarity=4):
    accelerate #114341010 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            bounce $selected
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留守护效果。
**原文描述**
进化后 5/5：守护
**结论**
通过

---

### 114741030 《炎冰司祭·卡拉特》
**PyAST**
```
card 114741030 "炎冰司祭·卡拉特" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        counter X on $self = count(self:shadow<Amulet> history=DestroyedThisMatch All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        counter pp by ctr:X
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 114521010 《生存之刃·吉尔特》
**PyAST**
```
card 114521010 "生存之刃·吉尔特" (Follower, clan=死灵术士, cost=8, atk=6, life=8, rarity=2):
    accelerate #114521010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            draw 2
    keywords: [rush]
```
**真实效果**
进化后身材为 8/10（标准 +2/+2）；保留突进效果。
**原文描述**
进化后 8/10：突进
**结论**
通过

---

### 114841010 《极限机铠巨猩》
**PyAST**
```
card 114841010 "极限机铠巨猩" (Follower, clan=复仇者, cost=8, atk=8, life=8, rarity=4):
    fanfare:
        if prop:DeckCount % 2 == 0 or count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 10/10（标准 +2/+2），无进化后能力。
**原文描述**
进化后 10/10：(无效果)
**结论**
通过

---

### 114441010 《苍海霸主·尼普顿》
**PyAST**
```
card 114441010 "苍海霸主·尼普顿" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=4):
    accelerate #114441010 (cost=3):
        on_play:
            summon 1 #900444020
            grant_keyword storm to $created
    keywords: [ward]
    on_enter on(self:board<Follower> All where base_card_id==900444020):
        grant_keyword storm to $trigger
    fanfare:
        summon 2 #900444020
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留守护，以及每当虎鲸进入自己战场时给予该随从疾驰的能力。
**原文描述**
进化后 7/7：守护 
每当虎鲸进入自己的战场时，给予该随从疾驰 效果。
**结论**
通过

---

### 114731020 《复仇的白刃·阿尼耶丝》
**PyAST**
```
card 114731020 "复仇的白刃·阿尼耶丝" (Follower, clan=主教, cost=8, atk=3, life=4, rarity=3):
    keywords: [storm]
    on_destroy on(self:board<Amulet> All):
        reduce_cost $self by 1
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        reduce_cost $self by 1
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；保留疾驰效果。
**原文描述**
进化后 5/6：疾驰
**结论**
通过

---

### 114741020 《圣波动之斯芬克斯》
**PyAST**
```
card 114741020 "圣波动之斯芬克斯" (Follower, clan=主教, cost=8, atk=4, life=6, rarity=4):
    crystallize #114741020 (cost=3):
        countdown(2)
        last_words:
            summon 1 #108741030
    keywords: [ward]
    fanfare:
        summon 1 #108741030
        grant_keyword ambush to $created
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留守护效果。
**原文描述**
进化后 6/8：守护
**结论**
通过

---

### 114411010 《龙战剑士》
**PyAST**
```
card 114411010 "龙战剑士" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=1):
    crystallize #114411010 (cost=5):
        countdown(3)
        fanfare:
            summon 1 #900411010
        last_words:
            summon 1 #900411010
    fanfare:
        summon 1 #900411010
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 114331010 《元素萨满·莱莉》
**PyAST**
```
card 114331010 "元素萨满·莱莉" (Follower, clan=巫师, cost=9, atk=1, life=6, rarity=3):
    keywords: [storm]
    turn_start zone=Deck turn=Self:
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==900034030) >= 7:
            invoke_self
    on_enter on($self):
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where base_card_id==900034030)
        buff $self +ctr:X/+0
```
**真实效果**
进化后身材为 3/8（标准 +2/+2）；保留疾驰效果。
**原文描述**
进化后 3/8：疾驰
**结论**
通过

---

### 114441030 《猛焰暴龙》
**PyAST**
```
card 114441030 "猛焰暴龙" (Follower, clan=龙族, cost=9, atk=6, life=6, rarity=4):
    accelerate #114441030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            add_to_hand 1 #900034030
    fanfare:
        counter X on $self = count(self:hand<Card> All where has trait 自然)
        discard self:hand<Card> All where has trait 自然
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 114141030 《始源巨兽》
**PyAST**
```
card 114141030 "始源巨兽" (Follower, clan=精灵, cost=9, atk=7, life=7, rarity=4):
    accelerate #114141030 (cost=1):
        on_play:
            restore 4 life to self:leader
    keywords: [ward]
    fanfare:
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch RandomDistinctCost(5) offer=5 to Board where (has clan 精灵 and base_card_id != 114141030)
    on_leave on($self):
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch RandomDistinctCost(5) offer=5 to Board where (has clan 精灵 and base_card_id != 114141030)
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留守护，以及离场时随机将消费各不相同的已被破坏的精灵随从（始源巨兽除外）各 1 张召唤到战场上直至上限的能力。
**原文描述**
进化后 9/9：守护 
这个随从离场时，随机将消费各不相同并与「本次对战中自己已被破坏的精灵随从（始源巨兽除外）」同名的随从卡各1张，召唤到战场上直至上限。（变身除外）
**结论**
通过
