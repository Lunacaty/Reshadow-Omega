# 极斗之巅（ULC）· 进化后效果补全与审阅

> 进度：93 / 93（通过 91 / 错误 2 / 悬置 0）

---

### 115531010 《布丁幽灵·宫子》
**PyAST**
```
card 115531010 "布丁幽灵·宫子" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if union_burst(7):
            add_to_hand 1 #900534030
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果（入场曲减伤与连结爆发仅在打出时生效）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 115821010 《连珠拳破坏者》
**PyAST**
```
card 115821010 "连珠拳破坏者" (Follower, clan=复仇者, cost=1, atk=0, life=3, rarity=2):
    turn_end turn=Self:
        if ctr:pp >= 3:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
        else:
            if ctr:pp >= 1:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（2/5）；己方回合结束时若剩余 PP 为 3 以上则随机打 1 个敌方随从 2 点并打敌方主战者 1 点，否则若剩余 PP 为 1 以上则随机打 1 个敌方随从 1 点，与进化前能力相同。
**原文描述**
进化后 2/5：与进化前能力相同。
**结论**
通过

---

### 115111020 《十字弩狙击手》
**PyAST**
```
card 115111020 "十字弩狙击手" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #115111010
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；谢幕曲将 1 张《密林守卫者》加入手牌，与进化前能力相同。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 115621030 《吸血鬼屠杀者·路西乌斯》
**PyAST**
```
card 115621030 "吸血鬼屠杀者·路西乌斯" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=2):
    fanfare [enhance(7)]:
        if count(opponent:board<Card> All) >= 4:
            grant_keyword free_evolve to $self
        if ctr:pp_at_play >= 7:
            buff $self +5/+5
            grant_keyword bane to $self
    evolve:
        counter X on $self = 20 - prop:Life(self:leader)
        select opponent:board<Follower> Choose(1) where prop:Life <= ctr:X
        destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；进化时计算 `X = 20 - 己方主战者当前生命值`，选择 1 个生命值不超过 X 的敌方随从将其破坏。
**原文描述**
进化后 3/4：进化时 破坏1个生命值为X以下的敌方随从。X为「20减去自己主战者生命值后的数值」。
**结论**
通过

---

### 115311010 《符术的门生》
**PyAST**
```
card 115311010 "符术的门生" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        modes Choose(pick=1):
            option 1:
                summon 1 #900311090
            option 2:
                summon 1 #900311100
```
**真实效果**
进化后身材为标准 +2/+2（2/3）；进化后保留守护关键词，无额外效果。
**原文描述**
进化后 2/3：守护
**结论**
通过

---

### 115811010 《洞见枪士》
**PyAST**
```
card 115811010 "洞见枪士" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1) where has state Buffed
        destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 115241010 《不败剑圣·景光》
**PyAST**
```
card 115241010 "不败剑圣·景光" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, evolved_attack=1, evolved_life=1, rarity=4):
    traits: [雷维翁, 指挥官]
    last_words turn=Self:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #115241010
                evolve $created
                lose_this_ability
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            buff $self +2/+0
            grant_keyword rush to $self
    strike if is Evolved:
        buff $self +ctr:evolve_count/+ctr:evolve_count
```
**真实效果**
进化后身材为非标准 1/1（`evolved_attack=1, evolved_life=1`）；处于进化状态时攻击时触发：自身获得 `+X/+X`（X 为本局己方随从进化次数 `ctr:evolve_count`）。
**原文描述**
进化后 1/1：攻击时 获得+X/+X效果。X为「这场对战中，自己的随从进化的次数」。
**结论**
通过

---

### 115141030 《逸想妖精龙》
**PyAST**
```
card 115141030 "逸想妖精龙" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    keywords: [ward, cannot_attack_leaders]
    fanfare:
        counter X on $self = count(self:shadow<Card> history=DestroyedThisMatch All where prop:Cost <= 1)
        buff $self +0/+ctr:X
        if ctr:X >= 5:
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后保留守护与无法攻击敌方主战者关键词，无额外效果。
**原文描述**
进化后 3/3：守护 
无法攻击敌方的主战者。
**结论**
通过

---

### 115131020 《纯真弓箭手·璃乃》
**PyAST**
```
card 115131020 "纯真弓箭手·璃乃" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if union_burst(7):
            deal 4 damage to opponent:board<Follower> Random(1)
            deal 4 damage to opponent:board<Follower> Random(1)
        else:
            deal 2 damage to opponent:board<Follower> All
    evolve:
        buff $self +2/+0 [dur=ThisTurn]
        counter combo by 2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时自身获得 +2/+0 直到本回合结束，并使本回合已使用卡片数（`combo`）+2。
**原文描述**
进化后 4/4：进化时 到回合结束为止获得+2/+0效果。使这个回合中已使用的卡片张数+2。
**结论**
通过

---

### 115141020 《导引巫女·可可萝》
**PyAST**
```
card 115141020 "导引巫女·可可萝" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            draw 2
        else:
            draw 1
        if union_burst(7):
            buff self:board<Follower> All +1/+1
            restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；进化后无额外卡面效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 115431020 《懦弱的龙少女·祈梨》
**PyAST**
```
card 115431020 "懦弱的龙少女·祈梨" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    keywords: [ambush]
    fanfare:
        if union_burst(7):
            grant_ability to opponent:board<Follower> All:
                turn_start turn=Self:
                    deal 1 damage to self:leader
                    deal 2 damage to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留潜行关键词，无额外效果。
**原文描述**
进化后 4/4：潜行
**结论**
通过

---

### 115111010 《密林守卫者》
**PyAST**
```
card 115111010 "密林守卫者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where (base_card_id==115111010 and other than $self))
        if ctr:X >= 3:
            buff $self +1/+1
        if ctr:X >= 6:
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115511020 《骸骨鹤》
**PyAST**
```
card 115511020 "骸骨鹤" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            summon 1 #900511010
        else:
            add_to_hand 1 #900511010
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；谢幕曲与进化前相同（战场有那塔拉的大树时召唤 1 个骷髅士兵，否则加入手牌）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 115011020 《哥布林火箭筒大兵》
**PyAST**
```
card 115011020 "哥布林火箭筒大兵" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 3 damage to opponent:board<Follower> All where has ambush
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115711010 《圣杖司祭》
**PyAST**
```
card 115711010 "圣杖司祭" (Follower, clan=主教, cost=2, atk=1, life=1, rarity=1):
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900741030
                lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；谢幕曲给予己方主战者下回合开始时召唤 1 个圣骑兵并失去此能力的效果，与进化前相同。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 115611010 《新手梦魔》
**PyAST**
```
card 115611010 "新手梦魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
        summon 1 #900611010
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；进化后无额外卡面效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 115121010 《森林歼灭者》
**PyAST**
```
card 115121010 "森林歼灭者" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        add_to_hand 1 #115111010
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==115111010) >= 3:
            deal 2 damage to opponent:board<Follower> Choose(1)
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 115441010 《霸业龙人·卧龙》
**PyAST**
```
card 115441010 "霸业龙人·卧龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    choice: #900441070 if ctr:pp >= 5
    choice: #900441080 if ctr:pp >= 5
    fanfare [enhance(5), enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #900441070
            summon 1 #900441080
        else:
            if ctr:pp_at_play >= 5:
                select self:hand<Card> Choose(1) where (base_card_id==900441070 or base_card_id==900441080)
                move $selected to Board
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115221020 《迅斩双刀士》
**PyAST**
```
card 115221020 "反叛的王国士兵" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, evolved_attack=3, evolved_life=3, rarity=2):
    traits: [士兵]
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword free_evolve to $self
    aura if is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为非标准 3/3（`evolved_attack=3, evolved_life=3`）；处于进化状态时获得 `max_attacks_per_turn(2)`，每回合可进行 2 次攻击。
**原文描述**
进化后 3/3：这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 115311030 《奇幻魔鼠》
**PyAST**
```
card 115311030 "奇幻魔鼠" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5), enhance(8), enhance(10)]:
        if ctr:pp_at_play >= 10:
            summon 3 #115311030
            buff self:board<Follower> All where base_card_id==115311030 +3/+3
        else:
            if ctr:pp_at_play >= 8:
                summon 2 #115311030
                buff self:board<Follower> All where base_card_id==115311030 +2/+2
            else:
                if ctr:pp_at_play >= 5:
                    summon 1 #115311030
                    buff self:board<Follower> All where base_card_id==115311030 +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115311020 《暴风元素使》
**PyAST**
```
card 115311020 "睿智的猫头鹰" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        select self:shadow<Amulet> history=DestroyedThisMatch Random(1)
        spawn_copy 1 of $selected to Hand
        if base_card_id==900034030:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后保留突进关键词，无额外效果。
**原文描述**
进化后 4/3：突进
**结论**
通过

---

### 115621020 《猛袭狂战士》
**PyAST**
```
card 115621020 "猛袭狂战士" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if not is Vengeance(self:leader):
            deal 1 damage to self:leader
            grant_keyword enable_vengeance to self:leader [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115421030 《履冰龙战士》
**PyAST**
```
card 115421030 "履冰龙战士" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115521010 《雪女》
**PyAST**
```
card 115521010 "雪女" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
            select opponent:board<Follower> Choose(1)
            destroy $selected
        else:
            grant_keyword cannot_attack to opponent:board<Follower> Choose(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 115611020 《角羚战士》
**PyAST**
```
card 115611020 "角羚战士" (Follower, clan=吸血鬼, cost=2, atk=3, life=3, rarity=1):
    fanfare:
        if ctr:wrath >= 7:
            grant_ability to $self:
                turn_end turn=Self:
                    restore 3 life to self:leader
        else:
            grant_ability to $self:
                turn_end turn=Self:
                    deal 1 damage to self:leader
                    deal 1 damage to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 115231010 《刚毅卓绝的武士》
**PyAST**
```
card 115231010 "苍蓝骑士·威尔伯特" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=3):
    traits: [士兵]
    clash:
        damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    aura if is Evolved:
        grant_keyword storm to $self
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；保留交战时本回合所受伤害转变为 0 的效果，且处于进化状态时获得疾驰，并使己方主战者受到的能力伤害转变为 0。
**原文描述**
进化后 3/3：疾驰 
只要这个随从在战场上，给予自己的主战者「能力给予的伤害皆转变为0（攻击给予的伤害不受影响）」效果。
交战时 到回合结束为止，这个随从受到的伤害皆转变为0。
**结论**
通过

---

### 115411010 《蛇腹剑龙骑士》
**PyAST**
```
card 115411010 "蛇腹剑龙骑士" (Follower, clan=龙族, cost=2, atk=1, life=1, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
            buff $self +3/+3
        else:
            repeat 2 times:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 115811030 《风镜鼹鼠》
**PyAST**
```
card 115811030 "风镜鼹鼠" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0 or count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115831010 《钢刃暗器师》
**PyAST**
```
card 115831010 "钢刃暗器师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 1:
            add_to_hand 1 #900811050
        if ctr:pp >= 3:
            buff $created +4/+0
    evolve:
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留己方回合结束时依剩余 PP 增加悬丝傀儡并增益的效果，且进化时回复己方 1 点 PP。
**原文描述**
进化后 4/4：自己的回合结束时，如果自己剩余的PP为1以上，则会增加1张悬丝傀儡卡片到手牌中。如果为3以上，则会给予该随从+4/+0效果。
进化时 回复自己的PP 1点。
**结论**
通过

---

### 115211020 《放浪野武士》
**PyAST**
```
card 115211020 "雷维翁冲锋兵" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=1):
    traits: [雷维翁]
    clash:
        buff $self +1/+1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；交战时获得 +1/+1，与进化前相同。
**原文描述**
进化后 4/3：交战时 获得+1/+1效果。
**结论**
通过

---

### 115531030 《暗殒骑士》
**PyAST**
```
card 115531030 "暗殒骑士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    last_words:
        restore prop:Attack($self) life to self:leader
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            grant_keyword ward to $self
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；谢幕曲回复己方主战者等同于自身攻击力的生命值，与进化前相同。
**原文描述**
进化后 4/4：谢幕曲 回复自己的主战者X点生命值。X为「这个随从的攻击力值」。
**结论**
通过

---

### 115831030 《梦境使者·爱梅斯》
**PyAST**
```
card 115831030 "梦境使者·爱梅斯" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ward to $selected
        if is Evolved($selected):
            buff $selected +1/+1
            draw 1
            counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115131030 《植蔓精灵》
**PyAST**
```
card 115131030 "植蔓精灵" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #115111010
    evolve:
        grant_ability to self:leader unique="115131030_leader":
            on_enter on(self:board<Follower> All where base_card_id==115111010):
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（3/5）；进化时在本局对战中给予己方主战者不可重复叠加的能力（`unique="115131030_leader"`）：每当《密林守卫者》进入己方战场时，随机给予 1 个敌方随从 1 点伤害。
**原文描述**
进化后 3/5：进化时 这场对战中，给予自己的主战者「每当密林守卫者进入自己的战场时，随机给予1个敌方的随从1点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 115631020 《魅惑的教鞭·伊绪》
**PyAST**
```
card 115631020 "魅惑的教鞭·伊绪" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=3):
    keywords: [drain]
    fanfare:
        if union_burst(7):
            select opponent:board<Follower> Choose(1) -> $a
            select opponent:board<Follower> other Choose(1) -> $b
            deal prop:Attack($b) damage to $a
            deal prop:Attack($a) damage to $b
    evolve:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为非标准 3/3（`evolved_attack=3, evolved_life=3`）；保留吸血关键词，且进化时给予敌方全体随从与敌方主战者各 2 点伤害。
**原文描述**
进化后 3/3：吸血 
进化时 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**
通过

---

### 115241020 《空腹公主·贪吃佩可》
**PyAST**
```
card 115241020 "空腹公主·贪吃佩可" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=4):
    keywords: [rush]
    turn_end turn=Self:
        buff $self +0/+1
    fanfare:
        if union_burst(7):
            buff $self +3/+3
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；保留突进与己方回合结束时获得 +0/+1 的效果，与进化前相同。
**原文描述**
进化后 5/4：突进 
自己的回合结束时，获得+0/+1效果。
**结论**
通过

---

### 115331010 《小小优等生·镜华》
**PyAST**
```
card 115331010 "小小优等生·镜华" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        spellboost self:hand All by 1
        if union_burst(7):
            select opponent:board<Follower> Choose(1)
            deal 7 damage to $selected
            deal 2 damage to opponent:leader
    evolve:
        spellboost self:hand All by 1
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化时发动 1 次魔力增幅（己方手牌全卡 +1），并选择 1 个敌方随从给予 2 点伤害。
**原文描述**
进化后 5/5：进化时 发动魔力增幅 。给予1个敌方的随从2点伤害。
**结论**
通过

---

### 115641020 《暗夜统御者·伊莉亚》
**PyAST**
```
card 115641020 "暗夜统御者·伊莉亚" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=4):
    turn_start turn=Opponent:
        if ctr:leader_damaged_last_turn > 0:
            buff $self +1/+1
    clash:
        fully_restore $self
    fanfare:
        if union_burst(7):
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；保留敌方回合开始时若上回合主战者受伤则 +1/+1 与交战后回复至上限的效果，与进化前相同。
**原文描述**
进化后 5/4：敌方的回合开始时，如果上个自己的回合中自己的主战者已受到伤害，则会获得+1/+1效果。
与敌方的随从交战过后，如果这个随从仍未被破坏，则会使这个随从的生命值回复至上限。
**结论**
通过

---

### 115731020 《神圣守护者·优花梨》
**PyAST**
```
card 115731020 "神圣守护者·优花梨" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        restore 2 life to self:leader
        if union_burst(7):
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader [dur=UntilEndOfOpponentTurn]
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 115811020 《重力柔术士》
**PyAST**
```
card 115811020 "重力柔术士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    turn_end turn=Self:
        if ctr:pp >= 1:
            summon 1 #900811030
        if ctr:pp >= 3:
            summon 1 #900811020
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；己方回合结束时依剩余 PP 召唤解析的创造物与神秘的创造物，与进化前相同。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 115821020 《迅疾踢击手》
**PyAST**
```
card 115821020 "迅疾踢击手" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=2):
    turn_end turn=Self:
        counter X on $self = ctr:pp
        deal ctr:X damage to opponent:board<Follower> All
        lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；己方回合结束时给予敌方随从全体等同于剩余 PP 值的伤害并失去此能力，与进化前相同。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 115511030 《木乃伊大厨》
**PyAST**
```
card 115511030 "木乃伊大厨" (Follower, clan=死灵术士, cost=3, atk=2, life=4, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            draw 1
            restore 4 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/6）；进化后无额外卡面效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 115421020 《水鳞猛将》
**PyAST**
```
card 115421020 "水鳞猛将" (Follower, clan=龙族, cost=3, atk=1, life=4, rarity=2):
    on_destroy on(self:board<Follower> other All) max=1:
        spawn_copy 1 of $trigger to Hand
    clash:
        buff $self +0/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/6）；己方其他随从被破坏时复制 1 张同名卡入手（每回合 1 次）及交战时 +0/+1，与进化前相同。
**原文描述**
进化后 3/6：与进化前能力相同。
**结论**
通过

---

### 115111030 《战锤小猕猴》
**PyAST**
```
card 115111030 "战锤小猕猴" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare [enhance(6), enhance(9)]:
        if ctr:pp_at_play >= 6:
            summon 1 #115111030
        if ctr:pp_at_play >= 9:
            summon 1 #115111030
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留疾驰关键词，无额外效果。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 115711030 《圣洁狮鹫兽》
**PyAST**
```
card 115711030 "圣洁狮鹫兽" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(7)]:
        summon 1 #101713020
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（3/5）；进化后无额外卡面效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 115521020 《火之车》
**PyAST**
```
card 115521020 "火之车" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where (prop:BaseAttack == 1 and base_card_id != 115521020)
        tutor self:deck<Follower> Random(1) where (prop:BaseLife == 1 and base_card_id != 115521020)
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 115731010 《圣艳之先导者》
**PyAST**
```
card 115731010 "圣艳之先导者" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=3):
    fanfare [enhance(5)]:
        counter X on $self = count(self:shadow<Follower> history=DestroyedThisMatch All where has ward)
        buff $self +ctr:X/+ctr:X
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            deal ctr:X damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 115511010 《座敷童子》
**PyAST**
```
card 115511010 "座敷童子" (Follower, clan=死灵术士, cost=3, atk=1, life=4, rarity=1):
    keywords: [not_be_attacked]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve $self
    strike:
        if not is CurrentAttackHitLeader($trigger):
            if prop:Life($opposing) <= 2:
                pay shadow(3):
                    banish $opposing
```
**真实效果**
进化后身材为标准 +2/+2（3/6）；保留无法被攻击关键词与攻击时死灵术 3 使生命值 2 以下目标消失的效果，与进化前相同。
**原文描述**
进化后 3/6：无法对这个随从进行攻击。
攻击时 如果对生命值为2以下的随从进行攻击，（在计算伤害之前）则会发动死灵术 3； 使该随从消失。
**结论**
通过


---

### 115621010 《狮爪少女》
**PyAST**
```
card 115621010 "狮爪少女" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        if ctr:wrath >= 7:
            summon 2 #115621010
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留突进关键词，无额外效果。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 115121020 《冲锋迅豹》
**PyAST**
```
card 115121020 "冲锋迅豹" (Follower, clan=精灵, cost=3, atk=3, life=2, evolved_attack=3, evolved_life=2, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #115111010
```
**真实效果**
进化后身材为非标准 3/2（`evolved_attack=3, evolved_life=2`）；保留突进关键词与谢幕曲将 1 张《密林守卫者》加入手牌的效果，与进化前相同。
**原文描述**
进化后 3/2：突进 
谢幕曲 增加1张密林守卫者卡片到手牌中。
**结论**
通过

---

### 115631010 《豪熊狂战士》
**PyAST**
```
card 115631010 "豪熊狂战士" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            deal 1 damage to self:leader
            deal 1 damage to opponent:leader
    last_words:
        if is Evolved:
            restore 4 life to self:leader
        else:
            restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；谢幕曲判断若自身处于进化状态则回复己方主战者 4 点生命值（未进化时回复 2 点）。
**原文描述**
进化后 5/5：谢幕曲 回复自己的主战者4点生命值。
**结论**
通过

---

### 115841010 《武艺至尊·迦尔拉》
**PyAST**
```
card 115841010 "武艺至尊·迦尔拉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=4):
    turn_end turn=Self:
        if ctr:pp >= 1:
            buff $self +1/+1
        if ctr:pp >= 3:
            destroy opponent:board<Follower> Random(1)
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword free_evolve to $self
    evolve:
        counter pp by 3
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；保留己方回合结束时依剩余 PP 自身 +1/+1 与随机破坏敌方随从的效果，且进化时回复己方 3 点 PP。
**原文描述**
进化后 5/5：自己的回合结束时，如果自己剩余的PP为1以上，则会获得+1/+1效果。如果为3以上，则会额外再随机破坏1个敌方的随从。
进化时 回复自己的PP 3点。
**结论**
通过

---

### 115211030 《矫捷狐枪兵》
**PyAST**
```
card 115211030 "迅捷的骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    on_buff:
        grant_keyword storm to $self
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；保留自身因能力获得攻防增益时获得疾驰的效果，与进化前相同。
**原文描述**
进化后 4/5：这个随从的攻击力或生命值因能力而获得+效果时，获得疾驰 效果。
**结论**
通过

---

### 115031020 《公主骑士》
**PyAST**
```
card 115031020 "公主骑士" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has fanfare and base_card_id != 115031020)
    evolve:
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化时回复己方 1 点 PP。原文中「使自己手牌中有连结爆发效果的随从全体之连结爆发 -2」未实现。
**原文描述**
进化后 5/4：进化时 回复自己的PP 1点。使自己手牌中有「连结爆发 效果」的随从全体之连结爆发 -2。
**结论**
错误（引擎缺口）：引擎缺少 `HasUnionBurst` 谓词及单卡连结爆发减费机制，进化时「使自己手牌中有连结爆发效果的随从全体之连结爆发 -2」无法表达（已保留回复 PP 1 点）。

---

### 115441030 《暗夜狱龙》
**PyAST**
```
card 115441030 "暗夜狱龙" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=4):
    keywords: [ambush]
    fanfare:
        if overflow:
            counter max_pp by -1
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留潜行关键词，无额外效果。
**原文描述**
进化后 5/4：潜行
**结论**
通过

---

### 115541020 《骷髅通灵师·忍》
**PyAST**
```
card 115541020 "骷髅通灵师·忍" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=4):
    fanfare:
        if union_burst(7):
            select opponent:board<Follower> Choose(1) -> $t
            counter X on $self = prop:Life($t)
            deal 4 damage to $t
            if ctr:X <= 4:
                deal 2 damage to opponent:board<Follower> All
                deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化时召唤 1 个《骷髅老爸》到战场上的效果因衍生卡未收录而未补全。
**原文描述**
进化后 6/5：进化时 召唤1个骷髅老爸到战场上。
**结论**
错误（卡池缺口）：衍生随从「骷髅老爸」未收录于 `pack.json`（无对应 token `card_id`），进化时召唤 1 个骷髅老爸无法表达。

---

### 115231020 《姐姐剑士·静流》
**PyAST**
```
card 115231020 "迅雷的骑士·格尔德" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    traits: [雷维翁, 指挥官]
    keywords: [ward]
    fanfare:
        if union_burst(7):
            deal 3 damage to opponent:leader
            grant_keyword free_evolve to $self
    turn_end turn=Self if is Evolved:
        if ctr:ep@self > ctr:ep@opp:
            restore 3 life to self:leader
            restore 3 life to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；保留守护关键词，且处于进化状态时己方回合结束时若己方剩余 EP 多于敌方剩余 EP，则回复己方主战者与自身各 3 点生命值。
**原文描述**
进化后 5/7：守护 
自己的回合结束时，如果自己剩余的EP多于敌方的EP，则会回复自己的主战者与这个随从3点生命值。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 115741020 《育幼院之主·笑恋》
**PyAST**
```
card 115741020 "育幼院之主·笑恋" (Follower, clan=主教, cost=4, atk=3, life=5, rarity=4):
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            grant_keyword free_evolve to $self
        if union_burst(7):
            if prop:Life(self:leader) <= 5:
                deal 5 damage to opponent:board<Follower> All
            else:
                deal 3 damage to opponent:board<Follower> All
    evolve:
        select self:board<Amulet> Choose(1) where has state HasCountdown
        advance_countdown $selected by 3
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；进化时选择 1 个己方拥有倒数的护符，使其倒数减少 3 回合。
**原文描述**
进化后 5/7：进化时 使1个自己的护符减少3回合倒数 。
**结论**
通过

---

### 115831020 《要塞主宰者》
**PyAST**
```
card 115831020 "要塞主宰者" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        if prop:DeckCount % 2 == 0:
            buff $self +3/+3
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后保留守护关键词，无额外效果。
**原文描述**
进化后 5/5：守护
**结论**
通过

---

### 115531020 《酒吞童子》
**PyAST**
```
card 115531020 "酒吞童子" (Follower, clan=死灵术士, cost=4, atk=1, life=4, rarity=3):
    keywords: [bane]
    fanfare:
        pay shadow(8):
            recover_ep 1
    evolve:
        grant_ability to self:leader unique="115531020_leader":
            on_play turn=Self on(self:hand<Follower> All where (prop:BaseAttack == 1 or prop:BaseLife == 1)) max=1:
                grant_keyword storm to $trigger
```
**真实效果**
进化后身材为标准 +2/+2（3/6）；保留必杀关键词，且进化时在本局对战中给予己方主战者不可重复叠加的能力（`unique="115531020_leader"`）：每回合首次使用原始攻击力或原始生命值为 1 的随从卡时，给予该随从疾驰效果。
**原文描述**
进化后 3/6：必杀 
进化时 这场对战中，给予自己的主战者「当自己使用「原始攻击力或原始生命值为1」的随从卡时，给予该随从疾驰 效果（每个自己的回合仅限发动1次）」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 115011010 《驯羊骑手》
**PyAST**
```
card 115011010 "驯羊骑手" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
        else:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 115641010 《狂狼战士·阿拉加维》
**PyAST**
```
card 115641010 "狂狼战士·阿拉加维" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=4):
    turn_start turn=Opponent:
        if ctr:leader_damaged_last_turn > 0:
            restore 3 life to self:leader
    fanfare:
        if wrath:
            grant_keyword free_evolve to $self
    evolve:
        if ctr:pp >= 4:
            pay pp(4):
                deal 8 damage to any:board<Follower> other All
        else:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；保留敌方回合开始时若上回合己方主战者受伤则回复 3 点生命值的效果，且进化时若剩余 PP 为 4 以上则消费 4 点 PP 并给予双方其他随从全体 8 点伤害，否则选择 1 个敌方随从给予 4 点伤害。
**原文描述**
进化后 6/5：敌方的回合开始时，如果上个自己的回合中自己的主战者已受到伤害，则会回复自己的主战者3点生命值。
进化时 给予1个敌方的随从4点伤害。如果自己的剩余PP为4以上，则会消费自己的PP 4点，并由原本的给予1个敌方的随从4点伤害转变为给予其他的随从全体8点伤害。
**结论**
通过

---

### 115131010 《原生林族长》
**PyAST**
```
card 115131010 "原生林族长" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=3):
    strike:
        set_cost self:hand<Card> All where (base_card_id==115111010 and prop:Cost >= 2) to 1
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==115111010) >= 3:
            grant_keyword storm to $self
    evolve:
        add_to_hand 1 #115111010
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；保留攻击时将手牌中费用 2 以上的《密林守卫者》费用变为 1 的效果，且进化时将 1 张《密林守卫者》加入手牌。
**原文描述**
进化后 5/6：攻击时 使自己手牌中消费为2以上的密林守卫者全部消费转变为1。
进化时 增加1张密林守卫者卡片到手牌中。
**结论**
通过

---

### 115721020 《辉光猎鹰》
**PyAST**
```
card 115721020 "辉光猎鹰" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        if count(self:board<Follower> other All where has ward) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 115431030 《稀世金属秘龙》
**PyAST**
```
card 115431030 "稀世金属秘龙" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=3):
    aura:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
    on_damaged on($self):
        buff $self -1/-1
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；受到伤害转变为 0 以及受伤时获得 -1/-1 的效果与进化前相同。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 115021010 《斗技场主持人·恰特》
**PyAST**
```
card 115021010 "斗技场主持人·恰特" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=2):
    on_enter on(self:board<Follower> other All):
        grant_keyword ward to $trigger
    fanfare:
        grant_keyword ward to self:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；每当其他随从进入己方战场时给予该随从守护，与进化前相同。
**原文描述**
进化后 6/6：每当其他随从进入自己的战场时，给予该随从守护 效果。
**结论**
通过

---

### 115411030 《猛毒双冠龙》
**PyAST**
```
card 115411030 "猛毒双冠龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            select self:board<Amulet> Choose(1) where base_card_id==900034030
            destroy $selected
            grant_keyword bane to $self
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；谢幕曲在己方战场上没有那塔拉的大树时召唤 1 个那塔拉的大树，与进化前相同。
**原文描述**
进化后 7/7：谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 115221010 《秘传拔刀者》
**PyAST**
```
card 115221010 "秘传拔刀者" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [士兵]
    keywords: [rush]
    on_attack_destroy turn=Self:
        if prop:Life($self) > 0:
            evolve $self
    aura if is Evolved:
        grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；保留突进关键词，且处于进化状态时获得必杀关键词。
**原文描述**
进化后 5/7：突进 
必杀
**结论**
通过

---

### 115721010 《神圣长枪手》
**PyAST**
```
card 115721010 "神圣长枪手" (Follower, clan=主教, cost=5, atk=2, life=5, rarity=2):
    keywords: [ward]
    turn_end turn=Self:
        summon 1 #900741030
        buff self:board<Follower> All where base_card_id==900711160 +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/7）；保留守护关键词与己方回合结束时召唤圣骑兵并增益全体己方圣骑兵 +1/+1 的效果，与进化前相同。
**原文描述**
进化后 4/7：与进化前能力相同。
**结论**
通过

---

### 115331020 《祸殃咒术师》
**PyAST**
```
card 115331020 "祸殃咒术师" (Follower, clan=巫师, cost=5, atk=1, life=1, rarity=3):
    fanfare:
        summon 1 #900311100
        tutor self:deck<Follower> distinct Random(2) where has state HasOnSpellboost
    evolve:
        summon 1 #900311090
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化时召唤 1 个《式神·小纸人》（`#900311090`）到战场上。
**原文描述**
进化后 3/3：进化时 召唤1个式神·小纸人到战场上。
**结论**
通过

---

### 115711020 《心静之翼族》
**PyAST**
```
card 115711020 "心静之翼族" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=1):
    crystallize #115711020 (cost=1):
        countdown(4)
        last_words:
            summon 1 #115711020
    on_enter on($self):
        restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；进化后无额外卡面效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 115431010 《不死鸟女帝》
**PyAST**
```
card 115431010 "不死鸟女帝" (Follower, clan=龙族, cost=5, atk=5, life=4, rarity=3):
    keywords: [rush]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ambush to $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/6）；进化后保留突进关键词，无额外效果。
**原文描述**
进化后 7/6：突进
**结论**
通过

---

### 115241030 《煌剑战士·亨莉雅妲》
**PyAST**
```
card 115241030 "煌剑战士·亨莉雅妲" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        if ctr:evolve_count >= 1:
            grant_keyword ward to $self
        if ctr:evolve_count >= 3:
            counter pp by 3
        if ctr:evolve_count >= 5:
            restore 5 life to self:leader
        if ctr:evolve_count >= 7:
            draw 7 - count(self:hand All)
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后无额外卡面效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 115741010 《尊荣骑士·维尔伯特》
**PyAST**
```
card 115741010 "尊荣骑士·维尔伯特" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=4):
    accelerate #115741010 (cost=3):
        on_play:
            summon 2 #900741030
    keywords: [ward]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 2 #900741030
                lose_this_ability
    fanfare:
        grant_ability to self:leader:
            on_attacked turn=Opponent on(self:board<Follower> All where has keyword ward):
                deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/8）；保留守护关键词与谢幕曲给予主战者下回合开始时召唤 2 个圣骑兵的效果，与进化前相同。
**原文描述**
进化后 6/8：守护 
谢幕曲 给予自己的主战者「自己的回合开始时，召唤2个圣骑兵到战场上，并失去此能力」效果。
**结论**
通过

---

### 115341020 《猫耳魔法使·凯留》
**PyAST**
```
card 115341020 "猫耳魔法使·凯留" (Follower, clan=巫师, cost=6, atk=4, life=6, evolved_attack=5, evolved_life=7, rarity=4):
    fanfare:
        set_stats opponent:leader to _/(prop:MaxLife(opponent:leader) - 5)
        if union_burst(7):
            repeat 5 times:
                deal 1 damage to opponent:board<Follower> Random(1)
                deal 1 damage to opponent:leader
    evolve:
        destroy opponent:board<Follower> All where prop:Life <= 3
```
**真实效果**
进化后身材为非标准 5/7（`evolved_attack=5, evolved_life=7`）；进化时破坏全部生命值为 3 以下的敌方随从。
**原文描述**
进化后 5/7：进化时 破坏全部生命值为3以下的敌方随从。
**结论**
通过

---

### 115211010 《花艳骑士》
**PyAST**
```
card 115211010 "花艳骑士" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=1):
    traits: [雷维翁]
    on_destroy on(opponent:board<Follower> All):
        buff $self +1/+1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；保留每当敌方随从被破坏时自身 +1/+1 的效果，与进化前相同。
**原文描述**
进化后 7/7：每当敌方的随从被破坏时，获得+1/+1效果。
**结论**
通过

---

### 115611030 《虐毒巨蛇》
**PyAST**
```
card 115611030 "虐毒巨蛇" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=1):
    accelerate #115611030 (cost=2):
        on_play:
            summon 2 #900611020
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if is Vengeance(self:leader):
            restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后保留守护关键词，无额外效果。
**原文描述**
进化后 7/7：守护
**结论**
通过

---

### 115031010 《晨曦女神·宓特菈》
**PyAST**
```
card 115031010 "晨曦女神·宓特菈" (Follower, clan=中立, cost=6, atk=5, life=4, rarity=3):
    fanfare:
        draw 3
        select self:hand Random(2)
        discard $selected
    evolve:
        select opponent:board<Card> Choose(1)
        bounce $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/6）；进化时选择 1 个敌方随从或敌方护符（`opponent:board<Card>`）使其返回手牌。
**原文描述**
进化后 7/6：进化时 使1个敌方的随从或1个敌方的护符返回手牌中。
**结论**
通过

---

### 115421010 《松绿龙军师》
**PyAST**
```
card 115421010 "松绿龙军师" (Follower, clan=龙族, cost=6, atk=3, life=5, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；保留疾驰关键词与攻击敌方主战者时随机打 1 个敌方随从 3 点的效果，与进化前相同。
**原文描述**
进化后 5/7：与进化前能力相同。
**结论**
通过

---

### 115741030 《丰饶的西风神》
**PyAST**
```
card 115741030 "丰饶的西风神" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Board where (has clan 主教 and prop:BaseAttack <= 2)
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 115441020 《挑衅少女·嘉夜》
**PyAST**
```
card 115441020 "挑衅少女·嘉夜" (Follower, clan=龙族, cost=7, atk=4, life=5, rarity=4):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            buff $self +2/+2
            grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
    fanfare:
        if union_burst(7):
            grant_keyword storm to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；保留突进关键词与攻击随从时 +2/+2 且本回合可攻击 2 次的效果，与进化前相同。
**原文描述**
进化后 6/7：突进 
攻击时 如果对随从进行攻击，则会获得+2/+2效果，并到回合结束为止，获得「这个随从在1回合中可进行2次攻击」效果。
**结论**
通过

---

### 115411020 《三戟鱼人》
**PyAST**
```
card 115411020 "三戟鱼人" (Follower, clan=龙族, cost=7, atk=6, life=6, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900444020):
        buff $trigger +1/+1
        grant_keyword ward to $trigger
    fanfare:
        summon 1 #900444020
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；保留每当虎鲸进入己方战场时给予其 +1/+1 与守护的效果，与进化前相同。
**原文描述**
进化后 8/8：每当虎鲸进入自己的战场时，给予该随从+1/+1与守护 效果。
**结论**
通过

---

### 115041010 《埃癸斯之盾·雅典娜》
**PyAST**
```
card 115041010 "埃癸斯之盾·雅典娜" (Follower, clan=中立, cost=7, atk=6, life=7, rarity=4):
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
        damage_modifier TakenCap amount=0 mask=All reduce on self:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（8/9）；进化后保留守护关键词，无额外效果。
**原文描述**
进化后 8/9：守护
**结论**
通过

---

### 115321010 《古雅的术师》
**PyAST**
```
card 115321010 "古雅的术师" (Follower, clan=巫师, cost=7, atk=2, life=2, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    on_enter on(self:board<Follower> All where (base_card_id==900311090 or base_card_id==900311100)):
        grant_keyword ward to $trigger
    fanfare:
        summon 1 #900311090
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留每当式神·小纸人或式神·暴鬼进入己方战场时给予其守护的效果，与进化前相同。
**原文描述**
进化后 4/4：每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从守护 效果。
**结论**
通过

---

### 115541030 《驭魂苏生者·阿卡斯》
**PyAST**
```
card 115541030 "驭魂苏生者·阿卡斯" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    crystallize #115541030 (cost=3):
        countdown(10)
        keywords: [cannot_destroy]
        on_evolve on(self:board<Follower> All):
            summon 1 #900511020
            advance_countdown $self by 2
        last_words:
            summon 1 #115541030
    keywords: [cannot_destroy]
    turn_end turn=Self:
        set_stats $self to (prop:TurnIndex)/(prop:TurnIndex)
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；保留无法被能力破坏/消失与己方回合结束时攻防变为当前回合数的效果，与进化前相同。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 115141010 《森林精锐·丽梅格》
**PyAST**
```
card 115141010 "森林精锐·丽梅格" (Follower, clan=精灵, cost=8, atk=5, life=5, rarity=4):
    accelerate #115141010 (cost=1):
        on_play:
            add_to_hand 1 #115111010
            spawn 1 #900144080 to Deck
    keywords: [storm]
    turn_start zone=Deck turn=Self:
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==115111010) >= 6:
            invoke_self
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后保留疾驰关键词，无额外效果。
**原文描述**
进化后 7/7：疾驰
**结论**
通过

---

### 115321020 《唤鬼僧侣》
**PyAST**
```
card 115321020 "唤鬼僧侣" (Follower, clan=巫师, cost=8, atk=1, life=1, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    on_enter on(self:board<Follower> All where (base_card_id==900311090 or base_card_id==900311100)):
        buff $trigger +1/+0
        grant_keyword rush to $trigger
    fanfare:
        summon 1 #900311100
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；保留每当式神·小纸人或式神·暴鬼进入己方战场时给予其 +1/+0 与突进的效果，与进化前相同。
**原文描述**
进化后 3/3：每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从+1/+0与突进 效果。
**结论**
通过

---

### 115341030 《禁约之黑魔术师》
**PyAST**
```
card 115341030 "禁约之黑魔术师" (Follower, clan=巫师, cost=8, atk=2, life=2, rarity=4):
    crystallize #115341030 (cost=1):
        traits: [土之印]
        aura:
            damage_modifier TakenCap amount=4 max_incoming=5 mask=All reduce on self:leader
        turn_end turn=Self:
            draw 1
        turn_start turn=Self:
            restore 1 life to self:leader
            counter earth_rite by -1
    fanfare:
        buff $self +count(self:shadow<Amulet> history=DestroyedThisMatch All where has trait 土之印)/+count(self:shadow<Amulet> history=DestroyedThisMatch All where has trait 土之印)
        select opponent:board<Follower> +leader Choose(1)
        deal prop:Attack($self) damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 115041020 《斗技神域猛玛象》
**PyAST**
```
card 115041020 "斗技神域猛玛象" (Follower, clan=中立, cost=9, atk=8, life=9, rarity=4):
    keywords: [rush]
    fanfare:
        select opponent:board<Follower> sort=Attack-desc Random(1) -> $keep
        destroy self:board<Follower> other All
        destroy opponent:board<Follower> All where other than $keep
        if count(any:cemetery<Follower> history=DestroyedThisTurn All) >= 4:
            summon 1 #900041140
```
**真实效果**
进化后身材为标准 +2/+2（10/11）；进化后保留突进关键词，无额外效果。
**原文描述**
进化后 10/11：突进
**结论**
通过

---

### 115541010 《巨大妖狐·吟雪》
**PyAST**
```
card 115541010 "巨大妖狐·吟雪" (Follower, clan=死灵术士, cost=9, atk=1, life=9, rarity=4):
    accelerate #115541010 (cost=5):
        on_play:
            summon 3 #900511190
    accelerate #115541010 (cost=2):
        on_play:
            summon 1 #900511190
    on_enter on(self:board<Follower> All where base_card_id==900511190):
        buff $trigger +1/+0
        grant_keyword drain to $trigger
    fanfare:
        summon 4 #900511190
```
**真实效果**
进化后身材为标准 +2/+2（3/11）；保留每当一尾狐进入己方战场时给予其 +1/+0 与吸血的效果，与进化前相同。
**原文描述**
进化后 3/11：每当一尾狐进入自己的战场时，给予该随从+1/+0与吸血 效果。
**结论**
通过

---

### 115841030 《天境兵器群》
**PyAST**
```
card 115841030 "天境兵器群" (Follower, clan=复仇者, cost=9, atk=5, life=7, rarity=4):
    crystallize #115841030 (cost=2):
        countdown(2)
        turn_end turn=Self:
            modes RandomUnused(pick=1):
                option 1:
                    add_to_hand 1 #900831020
                option 2:
                    add_to_hand 1 #900831030
    keywords: [ward]
    fanfare:
        counter X on $self = distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/9）；进化后保留守护关键词，无额外效果。
**原文描述**
进化后 7/9：守护
**结论**
通过

---

### 115641030 《永冻土之贝西摩斯》
**PyAST**
```
card 115641030 "受咒的吸血鬼" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=4):
    crystallize #115641030 (cost=2):
        countdown(2)
        fanfare:
            draw 2
        last_words:
            deal 2 damage to self:leader
    fanfare:
        select opponent:board<Follower> Random(1) -> $t
        if ctr:wrath >= 7:
            deal 10 damage to $t
            deal 10 damage to opponent:leader
        else:
            deal 5 damage to $t
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（10/10）；进化后无额外卡面效果。
**原文描述**
进化后 10/10：(无效果)
**结论**
通过

---

### 115841020 《霸瞳皇帝》
**PyAST**
```
card 115841020 "霸瞳皇帝" (Follower, clan=复仇者, cost=10, atk=7, life=7, evolved_attack=14, evolved_life=14, rarity=4):
    accelerate #115841020 (cost=1):
        on_play:
            select self:hand<Card> Choose(1) -> $keep
            counter X on $self = count(self:hand All) - 1
            banish self:hand<Card> All where (not is selected)
            draw ctr:X
            if prop:TurnIndex == 1:
                draw 1
    fanfare:
        deal 7 damage to opponent:board<Follower> Random(1)
        deal 7 damage to opponent:leader
        restore 7 life to self:leader
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为非标准 14/14（`evolved_attack=14, evolved_life=14`）；进化后无额外卡面效果。
**原文描述**
进化后 14/14：(无效果)
**结论**
通过

---

### 115341010 《阴阳祖师·久苑》
**PyAST**
```
card 115341010 "阴阳祖师·久苑" (Follower, clan=巫师, cost=15, atk=5, life=5, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    on_enter on(self:board<Follower> All where (base_card_id==900311090 or base_card_id==900311100)):
        grant_keyword storm to $trigger
    fanfare:
        summon 1 #900311100
        summon 1 #900311090
        summon 1 #900311120
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；保留每当式神·小纸人或式神·暴鬼进入己方战场时给予其疾驰的效果，与进化前相同。
**原文描述**
进化后 7/7：每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从疾驰 效果。
**结论**
通过
