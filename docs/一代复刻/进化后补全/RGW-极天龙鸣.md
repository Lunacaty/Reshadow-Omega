# RGW 极天龙鸣 · 进化后效果补全与审阅

> 进度：90 / 90（通过 89 / 错误 1 / 悬置 0）

---

### 125131010 《绿水妖精》
**PyAST**
```
card 125131010 "绿水妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        pass
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前的谢幕曲：增加1张妖精卡片到手牌中。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125121010 《奋发的猫人族少女》
**PyAST**
```
card 125121010 "奋发的猫人族少女" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
            draw 1
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前关键词「突进」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125111010 《红叶的小叶人》
**PyAST**
```
card 125111010 "红叶的小叶人" (Follower, clan=精灵, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            grant_ability to self:board<Follower> All [dur=UntilEndOfOpponentTurn]:
                aura:
                    damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
进化后 3/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 125221010 《英勇的斥候军团兵》
**PyAST**
```
card 125221010 "英勇的斥候军团兵" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(opponent:board<Follower> All) == 5:
            grant_keyword rush to $self
            buff $self +2/+2
            grant_keyword bane to $self
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            if count(opponent:board<Follower> All) >= 3:
                grant_keyword rush to $self
                buff $self +1/+1
                grant_keyword bane to $self
            else:
                if count(opponent:board<Follower> All) >= 1:
                    grant_keyword rush to $self
```
**真实效果**
进化后 3/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 125211030 《军士猫》
**PyAST**
```
card 125211030 "军士猫" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    turn_end turn=Self:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900211030
            summon 1 #103211030
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前的回合结束时效果：自己的回合结束时，回复自己的主战者与自己的从者全体1点生命值。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125521010 《妄想死神·蜜诺》
**PyAST**
```
card 125521010 "妄想死神·蜜诺" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            buff $self +4/+4
            grant_keyword rush to $self
    last_words:
        gain_shadows 1
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前的谢幕曲：自己的墓场+1。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125711010 《天谴司祭》
**PyAST**
```
card 125711010 "天谴司祭" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
    evolve:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后 3/3（标准 +2/+2）。进化时，选择并破坏1个敌方的从者或1个敌方的护符。
**原文描述**
进化后 3/3：进化时 破坏1个敌方的从者或1个敌方的护符。
**结论**
通过

---

### 125811030 《机械犬》
**PyAST**
```
card 125811030 "机械犬" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2, evolved_attack=3, evolved_life=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1) -> $t
            if has trait 创造物($t):
                destroy $t
                draw 1
                evolve $self
            else:
                destroy $t
                draw 1
```
**真实效果**
进化后 3/1（非标准身材，`evolved_attack=3, evolved_life=1`），无进化后效果。
**原文描述**
进化后 3/1：(无效果)
**结论**
通过

---

### 125011010 《漫游的哥布林》
**PyAST**
```
card 125011010 "漫游的哥布林" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if ctr:turn_play == 1:
            draw 1
        if ctr:turn_play >= 8:
            evolve $self
    turn_end turn=Self if $self is Evolved:
        restore 3 life to self:leader
```
**真实效果**
进化后 3/3（标准 +2/+2）。进化后，自己的回合结束时，回复自己的主战者3点生命值。
**原文描述**
进化后 3/3：自己的回合结束时，回复自己的主战者3点生命值。
**结论**
通过

---

### 125631020 《魔刃吸血鬼》
**PyAST**
```
card 125631020 "魔刃吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +1/+1
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
        else:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
进化后 3/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 125141020 《神铁锻造师·蕾妮》
**PyAST**
```
card 125141020 "神铁锻造师·蕾妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    on_play turn=Self on(self:leader):
        if ctr:combo == 4:
            invoke_self
            bounce $self
            reduce_cost $self by 1
    evolve:
        select self:board<Follower> Choose(1) where (has clan 精灵 and not is Evolved)
        evolve $selected
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化时，选择1个自己未进化的精灵从者使其进化（不触发其进化时能力）。
**原文描述**
进化后 4/4：进化时 使1个自己未进化的精灵从者进化。（进化时的能力将无法发动）
**结论**
通过

---

### 125231010 《神速的迅捷剑士》
**PyAST**
```
card 125231010 "神速的迅捷剑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2, evolved_attack=2, evolved_life=1):
    keywords: [storm]
    aura if $self is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后 2/1（非标准身材，`evolved_attack=2, evolved_life=1`）。保留关键词「疾驰」，进化后获得常驻「1回合中可进行2次攻击（max_attacks_per_turn(2)）」。
**原文描述**
进化后 2/1：疾驰
1回合中可进行2次攻击。
**结论**
通过

---

### 125231020 《骁战的鲁米那斯骑士》
**PyAST**
```
card 125231020 "骁战的鲁米那斯骑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        if count(self:board<Card> history=EnteredThisMatch All where has trait 指挥官 and other than $self) >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
            evolve $self
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
```
**真实效果**
进化后 3/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 125541020 《冥焰地狱犬·凯尔贝洛斯》
**PyAST**
```
card 125541020 "冥焰地狱犬·凯尔贝洛斯" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        burial_rite 1 -> $b
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            discover 2 from self:deck<Card> Random(2) offer=2 to Board where (base_card_id==900511330 or base_card_id==900511340)
            grant_keyword storm to self:board<Follower> All where (base_card_id==900511330 or base_card_id==900511340)
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
                summon 1 #900511130
                summon 1 #900511140
                grant_keyword rush to self:board<Follower> All where (base_card_id==900511330 or base_card_id==900511340)
                grant_keyword rush to $self
            else:
                add_to_hand 1 #900511130
                add_to_hand 1 #900511140
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125641020 《赤血女王·斑比》
**PyAST**
```
card 125641020 "赤血女王·斑比" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #108634010
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            add_to_hand 1 #108614010
            grant_keyword free_evolve to $self
    on_enter on(self:board<Follower> All where base_card_id==900611010) if $self is Evolved:
        grant_keyword storm to $trigger
        grant_keyword bane to $trigger
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化后，每当有丛林蝙蝠（`#900611010`）进入自己的战场时，给予该从者「疾驰」与「必杀」，并给予敌方的主战者1点伤害。
**原文描述**
进化后 4/4：每当有丛林蝙蝠进入自己的战场时，给予该从者疾驰 与必杀 效果。给予敌方的主战者1点伤害。
**结论**
通过

---

### 125731010 《天召的圣之光棱牧师》
**PyAST**
```
card 125731010 "天召的圣之光棱牧师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            tutor self:deck<Amulet> distinct Random(2) where (has state HasCountdown and prop:Cost <= 2) -> $d
            reduce_cost $d by 1
        else:
            tutor self:deck<Amulet> Random(1) where (has state HasCountdown and prop:Cost <= 2) -> $d
            reduce_cost $d by 1
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125831010 《次元观测者·缇尔》
**PyAST**
```
card 125831010 "次元观测者·缇尔" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if prop:DeckCount % 2 == 0:
            draw 1
    turn_end turn=Self if $self is Evolved:
        if prop:DeckCount % 2 == 0:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 复仇者 and prop:BaseCost <= 1)
    evolve:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 复仇者 and prop:BaseCost <= 2 and base_card_id != 125831010)
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化后，自己的回合结束时，若共鸣状态已发动，随机将1张原始消费为1以下的复仇者从者卡由自己牌堆召唤到战场上；进化时，随机将1张原始消费为2以下的复仇者从者卡（自身除外）由自己牌堆召唤到战场上。
**原文描述**
进化后 4/4：自己的回合结束时，如果共鸣 状态已发动，则会随机将1张「原始消费为1以下的复仇者从者卡」，由自己的牌堆召唤到战场上。
进化时 随机将1张「原始消费为2以下的复仇者从者卡（次元观测者·缇尔除外）」，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 125041020 《梅丹佐》
**PyAST**
```
card 125041020 "梅丹佐" (Follower, clan=中立, cost=2, atk=1, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    turn_end turn=Self if $self is Evolved:
        if ctr:ep@self > ctr:ep@opp:
            counter max_pp by 1
```
**真实效果**
进化后 3/6（标准 +2/+2）。保留关键词「守护」。进化后，自己的回合结束时，如果自己剩余的EP多于敌方的EP，使自己的PP最大值+1。
**原文描述**
进化后 3/6：守护
自己的回合结束时，如果自己剩余的EP多于敌方的EP，则会使自己的PP最大值+1。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 125111020 《砍刀精灵》
**PyAST**
```
card 125111020 "砍刀精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 3 damage to opponent:leader
        else:
            if ctr:pp_at_play >= 4:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 3 damage to opponent:leader
            else:
                deal 1 damage to opponent:board<Follower> Random(1)
                deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125221030 《鲁米那斯枪士》
**PyAST**
```
card 125221030 "鲁米那斯枪士" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword rush to $trigger
    fanfare [enhance(4)]:
        summon 1 #900211010
        if ctr:pp_at_play >= 4:
            summon 1 #900211020
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前的常驻能力：每当士兵从者进入自己的战场时，给予该从者「突进」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125211010 《出色的盗贼》
**PyAST**
```
card 125211010 "出色的盗贼" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    fanfare:
        add_to_hand 1 #900214030
    evolve:
        select self:hand<Card> Choose(1)
        discard $selected
        draw 2
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留关键词「潜行」。进化时，选择并舍弃1张自己的手牌，抽取2张卡片。
**原文描述**
进化后 4/4：潜行
进化时 舍弃1张自己的手牌。抽取2张卡片。
**结论**
通过

---

### 125211020 《鲁米那斯治疗师·琍菈菈》
**PyAST**
```
card 125211020 "鲁米那斯治疗师·琍菈菈" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
        if count(self:board<Card> All where has trait 指挥官) > 0:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「守护」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125321010 《遥不可及的睿智·里维》
**PyAST**
```
card 125321010 "遥不可及的睿智·里维" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        pay earth_sigil(1):
            add_to_hand 1 #900314030
    evolve:
        pay earth_sigil(1):
            deal 2 damage to opponent:leader
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化时，发动土之秘术：给予敌方的主战者与敌方的从者全体2点伤害。
**原文描述**
进化后 4/4：进化时 土之秘术 给予敌方的主战者与敌方的从者全体2点伤害。
**结论**
通过

---

### 125321020 《马纳历亚女仆·汉娜》
**PyAST**
```
card 125321020 "马纳历亚女仆·汉娜" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 125321020)
    evolve:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900311050
            option 2:
                add_to_hand 1 #900311060
            option 3:
                add_to_hand 1 #900311070
```
**真实效果**
进化后 3/5（标准 +2/+2）。进化时，在「马纳历亚魔弹（`#900311050`）」「马纳历亚防御阵（`#900311060`）」「马纳历亚秘术（`#900311070`）」中抉择1张加入手牌。
**原文描述**
进化后 3/5：·马纳历亚魔弹
·马纳历亚防御阵
·马纳历亚秘术
进化时 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 125421030 《片仓小十郎》
**PyAST**
```
card 125421030 "片仓小十郎" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:max_pp >= 10:
            buff $self +3/+3
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
            grant_keyword ward to $self
        else:
            if overflow:
                buff $self +1/+1
                damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「突进」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125411020 《武斗龙人》
**PyAST**
```
card 125411020 "武斗龙人" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #102424030
        set_cost self:hand<Card> All where base_card_id==102424030 to 0
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前的谢幕曲：增加1张龙人的怒拳卡片到手牌中并使其消费转变为0。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 125511020 《丽墓的幽灵》
**PyAST**
```
card 125511020 "丽墓的幽灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900511020
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #100511060
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前的谢幕曲：增加1张怨灵卡片到手牌中。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125621010 《欢舞的迷你灵魔》
**PyAST**
```
card 125621010 "欢舞的迷你灵魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=2):
    on_evolve on(self:board<Follower> other All):
        evolve $self
    aura if $self is Evolved:
        grant_keyword not_be_attacked to $self
    on_evolve turn=Opponent max=1 on(opponent:board<Follower> All) if $self is Evolved:
        buff $trigger -2/-2
```
**真实效果**
进化后 3/3（标准 +2/+2）。进化后常驻获得「无法被攻击（not_be_attacked）」；且敌方回合中当敌方的从者进化时（每回合限1次），给予该从者-2/-2。
**原文描述**
进化后 3/3：无法被攻击。
当敌方的从者进化时，给予该从者-2/-2效果。（每个敌方的回合仅限发动1次）
**结论**
通过

---

### 125611010 《狡猾的蜘蛛恶魔》
**PyAST**
```
card 125611010 "狡猾的蜘蛛恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if ctr:wrath >= 7:
            buff $self +2/+2
            restore 3 life to self:leader
        else:
            deal 1 damage to self:leader
```
**真实效果**
进化后 3/6（标准 +2/+2）。保留进化前关键词「守护」。
**原文描述**
进化后 3/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125721010 《圣心修女·汀娜》
**PyAST**
```
card 125721010 "圣心修女·汀娜" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
            evolve $self
    turn_end turn=Self if $self is Evolved:
        tutor self:deck<Follower> Random(1) where has clan 主教
```
**真实效果**
进化后 3/5（标准 +2/+2）。保留关键词「守护」。进化后，自己的回合结束时，随机将1张主教从者卡由自己牌堆抽取到手牌中。
**原文描述**
进化后 3/5：守护
自己的回合结束时，随机将1张主教从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 125711020 《假面女修士》
**PyAST**
```
card 125711020 "假面女修士" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane, untouchable]
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「必杀」与「敌方的能力无法指定此卡片（untouchable）」。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 125821010 《解放的少女·萝夏》
**PyAST**
```
card 125821010 "解放的少女·萝夏" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=2):
    on_resonance:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
    fanfare:
        select self:hand<Card> Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        grant_ability to self:leader:
            turn_end turn=Self:
                draw 1
                lose_this_ability
    evolve:
        if count(self:board<Follower> All where base_card_id==125821020) == 0:
            summon 1 #125821020
```
**真实效果**
进化后 3/6（标准 +2/+2）。保留进化前的共鸣触发效果。进化时，如果自己的战场上没有勇敢的少年·卡西姆（`#125821020`），则会召唤1个到战场上。
**原文描述**
进化后 3/6：每当自己的主战者由非共鸣 状态转变为共鸣 状态时，回复自己的主战者与自己的从者全体1点生命值。
进化时 如果自己的战场上没有勇敢的少年·卡西姆，则会召唤1个到战场上。
**结论**
通过

---

### 125821020 《勇敢的少年·卡西姆》
**PyAST**
```
card 125821020 "勇敢的少年·卡西姆" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    on_resonance:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        select self:hand<Card> Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        grant_ability to self:leader:
            turn_end turn=Self:
                draw 1
                lose_this_ability
    evolve:
        if count(self:board<Follower> All where base_card_id==125821010) == 0:
            summon 1 #125821010
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前的共鸣触发效果。进化时，如果自己的战场上没有解放的少女·萝夏（`#125821010`），则会召唤1个到战场上。
**原文描述**
进化后 4/4：每当自己的主战者由非共鸣 状态转变为共鸣 状态时，给予敌方的主战者与敌方的从者全体1点伤害。
进化时 如果自己的战场上没有解放的少女·萝夏，则会召唤1个到战场上。
**结论**
通过

---

### 125811010 《于花园绽放的人偶》
**PyAST**
```
card 125811010 "于花园绽放的人偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where base_card_id==900811010
        grant_ability to $selected:
            last_words:
                summon 1 #125811010
    last_words:
        add_to_hand 1 #900811050
```
**真实效果**
进化后 3/4（标准 +2/+2）。保留进化前的谢幕曲：增加1张悬丝傀儡卡片到手牌中。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125011020 《佳音天使》
**PyAST**
```
card 125011020 "佳音天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #108013010
            option 2:
                add_to_hand 1 #119014010
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125441030 《独眼龙·伊达政宗》
**PyAST**
```
card 125441030 "独眼龙·伊达政宗" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        if overflow:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
            evolve $self
        if ctr:max_pp >= 10:
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All):
                    if not is CurrentAttackHitLeader($trigger):
                        deal 2 damage to opponent:leader
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「必杀」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125341020 《起始魔法·马纳历亚》
**PyAST**
```
card 125341020 "起始魔法·马纳历亚" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        grant_trait 马纳历亚 to self:hand<Spell> All
        grant_trait 马纳历亚 to self:deck<Spell> All
    evolve:
        reduce_cost self:hand<Card> All where has trait 马纳历亚 by 1
```
**真实效果**
进化后 5/5（标准 +2/+2）。进化时，使自己手牌中的马纳历亚卡全部消费-1。
**原文描述**
进化后 5/5：进化时 使自己手牌中的马纳历亚卡全部消费-1。
**结论**
通过

---

### 125531020 《冥域的烈牙·欧特鲁斯》
**PyAST**
```
card 125531020 "冥域的烈牙·欧特鲁斯" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            if has trait 死灵术士($b):
                pass
        tutor self:deck<Follower> Random(1) where (has clan 死灵术士 and base_card_id != 125531020)
    evolve:
        burial_rite 1 -> $b
        if count($b) > 0:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 4/5（标准 +2/+2）。进化时，可执行1次葬送；如果葬送已发动，给予敌方的从者全体2点伤害。
**原文描述**
进化后 4/5：进化时 如果葬送 已发动，则会给予敌方的从者全体2点伤害。
**结论**
通过

---

### 125741020 《救赎的圣女·贞德》
**PyAST**
```
card 125741020 "救赎的圣女·贞德" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(6)]:
        draw 1
        if ctr:pp_at_play >= 6:
            deal 2 damage to opponent:board<Follower> All
            restore 2 life to self:leader
            grant_keyword free_evolve to $self
    evolve:
        deal 2 damage to opponent:board<Follower> All
        restore 2 life to self:leader
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留关键词「守护」。进化时，给予敌方的从者全体2点伤害，回复自己的主战者2点生命值。
**原文描述**
进化后 4/5：守护
进化时 给予敌方的从者全体2点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 125121020 《鲜艳的夜鹰人》
**PyAST**
```
card 125121020 "鲜艳的夜鹰人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
    keywords: [ambush]
    fanfare:
        buff $self + (ctr:combo - 1)/+1
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留进化前关键词「潜行」。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125111030 《胡蜂使役者》
**PyAST**
```
card 125111030 "胡蜂使役者" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            summon 2 #900121010
        else:
            summon 1 #900121010
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125221020 《辉光的鲁米那斯法师》
**PyAST**
```
card 125221020 "辉光的鲁米那斯法师" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 指挥官
    evolve:
        tutor self:deck<Card> Random(1) where (has trait 指挥官 and prop:Cost <= 2) -> $d
        set_cost $d to 0 [dur=ThisTurn]
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留常驻光环：自己的指挥官从者不消费EP即可进化。进化时，随机将1张消费为2以下的指挥官卡由自己牌堆抽取到手牌中，本回合使其消费转变为0。
**原文描述**
进化后 4/5：只要这个从者在战场上，自己的指挥官从者不消费EP即可进化。
进化时 随机将1张「消费为2以下的指挥官卡」，由自己的牌堆抽取到手牌中。到回合结束为止，使其消费转变为0。
**结论**
通过

---

### 125421010 《双龙的引导者》
**PyAST**
```
card 125421010 "双龙的引导者" (Follower, clan=龙族, cost=3, atk=2, life=1, rarity=2):
    on_enter on(self:board<Follower> All where (has clan 龙 and prop:BaseCost <= 1)):
        draw 1
    fanfare:
        summon 1 #900411030
        if overflow:
            tutor self:deck<Follower> Random(1) where (has clan 龙 and prop:BaseCost <= 1)
```
**真实效果**
进化后 4/3（标准 +2/+2）。保留进化前的进场触发效果：当原始消费为1以下的龙族从者进入自己战场时抽取1张卡片。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125521020 《巡视的活尸》
**PyAST**
```
card 125521020 "巡视的活尸" (Follower, clan=死灵术士, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        destroy self:board<Follower> Random(1)
    last_words:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
进化后 3/4（标准 +2/+2）。保留进化前的谢幕曲：随机破坏2个敌方的从者。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125511030 《尸骸买主》
**PyAST**
```
card 125511030 "尸骸买主" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        summon 1 #118513010
```
**真实效果**
进化后 4/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 125621020 《致命毒蛇》
**PyAST**
```
card 125621020 "致命毒蛇" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    last_words:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(6)]:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
        if ctr:pp_at_play >= 6:
            grant_ability to $self:
                last_words:
                    summon 1 #125621020
            evolve $self
    aura if $self is Evolved:
        grant_keyword bane to $self
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化后常驻获得关键词「必杀」，并保留谢幕曲：给予双方主战者及从者全体1点伤害。
**原文描述**
进化后 4/4：必杀
谢幕曲 给予双方的主战者及从者全体1点伤害。
**结论**
通过

---

### 125611020 《熟练的恶魔猎手》
**PyAST**
```
card 125611020 "熟练的恶魔猎手" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #120614010
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「疾驰」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125711030 《金角羚》
**PyAST**
```
card 125711030 "金角羚" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    last_words:
        draw 1
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #125711030
            evolve self:board<Follower> All where (base_card_id==125711030 and not is Evolved)
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留进化前关键词「守护」与谢幕曲：抽取1张卡片。
**原文描述**
进化后 5/4：与进化前能力相同。
**结论**
通过

---

### 125811020 《水枪炮手》
**PyAST**
```
card 125811020 "水枪炮手" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 1 #900811030 to Deck
    last_words:
        spawn 1 #900811030 to Deck
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留进化前关键词「突进」与谢幕曲：增加1张解析的创造物卡片到牌堆中。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125021020 《圣言大天使》
**PyAST**
```
card 125021020 "圣言大天使" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        deal 1 damage to opponent:leader
        deal 1 damage to opponent:board<Follower> All
    evolve:
        destroy opponent:board<Follower> All where prop:Life == 1
```
**真实效果**
进化后 5/4（标准 +2/+2）。进化时，破坏全部生命值为1的敌方从者。
**原文描述**
进化后 5/4：进化时 破坏全部生命值为1的敌方从者。
**结论**
通过

---

### 125131020 《妖精的骑士·塔姆林》
**PyAST**
```
card 125131020 "妖精的骑士·塔姆林" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(self:cemetery<Follower> history=LeftThisMatch All where has clan 精灵) >= 20:
            buff $self +4/+4
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Follower> history=LeftThisMatch All where has clan 精灵) >= 10:
                buff $self +2/+2
                grant_keyword storm to $self
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125431020 《红炎龙爪·艾琪卡》
**PyAST**
```
card 125431020 "红炎龙爪·艾琪卡" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    strike:
        if $self is Evolved:
            deal 3 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
    fanfare:
        if overflow:
            recover_ep 1
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留关键词「突进」。进化后，攻击时给予敌方的从者全体3点伤害（未进化时为1点）。
**原文描述**
进化后 5/4：突进
攻击时 给予敌方的从者全体3点伤害。
**结论**
通过

---

### 125041030 《三相女神·芭依波卡赫》
**PyAST**
```
card 125041030 "三相女神·芭依波卡赫" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        select self:board<Follower> other Random(1)
        buff $selected +1/+1
        draw 1
        restore 1 life to self:leader
        if ctr:sep >= 3:
            add_to_hand 1 #900044030
            set_cost self:hand<Card> All where base_card_id==900044110 to 1
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 125031020 《超可爱佣兵·菲娜》
**PyAST**
```
card 125031020 "超可爱佣兵·菲娜" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    clash:
        buff $self +2/+0
    fanfare:
        grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]
    evolve:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留交战时获得+2/+0效果。进化时，选择并破坏1个敌方的从者或1个敌方的护符。
**原文描述**
进化后 5/5：交战时 获得+2/+0效果。
进化时 破坏1个敌方的从者或1个敌方的护符。
**结论**
通过

---

### 125141010 《辉耀女武神》
**PyAST**
```
card 125141010 "辉耀女武神" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=4):
    keywords: [storm]
    strike:
        counter X on $self = count(self:board<Card> All where base_card_id==900111010) + count(self:hand<Card> All where base_card_id==900111010)
        buff $self + (ctr:X / 2) /+0
    fanfare:
        add_to_hand 2 #900111010
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            fanfare:
                deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        summon 1 #900111010
        evolve $created
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留关键词「疾驰」与攻击时增益效果。进化时，召唤1个妖精（`#900111010`）到战场上并使其进化。
**原文描述**
进化后 4/5：疾驰
攻击时 依自己战场上或自己手牌中的妖精卡片张数，每2张获得+1/+0效果。
进化时 召唤1个妖精到战场上，并使其进化。
**结论**
通过

---

### 125331010 《工房炼金术师·诺诺》
**PyAST**
```
card 125331010 "工房炼金术师·诺诺" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=3):
    fuse: self:hand All where (has clan 巫师 and has kind Follower)
    on_fuse:
        summon 1 #900312010
    fanfare:
        pay earth_sigil(1):
            grant_ability to self:leader:
                turn_end turn=Self:
                    summon 1 #900311030
                    counter sigil_cnt on $self by 1
                    if ctr:sigil_cnt >= 3:
                        lose_this_ability
```
**真实效果**
进化后 5/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 125431010 《激昂的利维坦》
**PyAST**
```
card 125431010 "激昂的利维坦" (Follower, clan=龙族, cost=4, atk=6, life=5, rarity=3, evolved_attack=6, evolved_life=5):
    keywords: [cannot_attack, untouchable]
    on_evolve:
        remove_keyword cannot_attack from $self
    turn_end turn=Self:
        if $self is Evolved:
            deal 6 damage to self:board<Follower> other All
            deal 6 damage to opponent:board<Follower> All
        else:
            if overflow:
                evolve $self
                deal 6 damage to self:board<Follower> other All
                deal 6 damage to opponent:board<Follower> All
```
**真实效果**
进化后 6/5（非标准身材，`evolved_attack=6, evolved_life=5`）。进化时移除「无法进行攻击（cannot_attack）」限制，保留「敌方的能力无法指定此卡片（untouchable）」；进化后，自己的回合结束时直接给予其他从者全体6点伤害。
**原文描述**
进化后 6/5：（可以进行攻击）
敌方的能力无法指定此卡片。
自己的回合结束时，给予其他从者全体6点伤害。
**结论**
通过

---

### 125631010 《高贵的暗夜·拜特》
**PyAST**
```
card 125631010 "高贵的暗夜·拜特" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=3):
    turn_start turn=Opponent:
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            buff self:board<Follower> All where base_card_id==900611010 +1/+1
    fanfare:
        repeat 2 times:
            summon 1 #900611010
            deal 1 damage to self:leader
            draw 1
    evolve:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost == 2
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留敌方回合开始时的复仇/狂乱增益效果。进化时，随机将1张消费为2的护符卡由自己牌堆召唤到战场上，并选择1个敌方的从者给予4点伤害。
**原文描述**
进化后 4/4：敌方的回合开始时，如果复仇 状态或狂乱 状态已发动，则会给予全部自己的丛林蝙蝠+1/+1效果。
进化时 随机将1张消费为2的护符卡，由自己的牌堆召唤到战场上。给予1个敌方的从者4点伤害。
**结论**
通过

---

### 125741010 《崇高圣体》
**PyAST**
```
card 125741010 "崇高圣体" (Follower, clan=主教, cost=4, atk=0, life=8, rarity=4, evolved_attack=4, evolved_life=8):
    keywords: [cannot_evolve_with_ep]
    on_damaged on(self:leader) if event_amount >= 4:
        restore 4 life to self:leader
        deal 4 damage to $self
    last_words:
        summon 1 #125741010
        evolve $created
    aura if $self is Evolved:
        grant_keyword storm to $self
        grant_keyword bane to $self
        grant_keyword ward to $self
```
**真实效果**
进化后 4/8（非标准身材，`evolved_attack=4, evolved_life=8`）。进化后常驻获得关键词「疾驰」「必杀」「守护」。
**原文描述**
进化后 4/8：疾驰
必杀
守护
**结论**
通过

---

### 125421020 《坚鳞的龙首巨蛇》
**PyAST**
```
card 125421020 "坚鳞的龙首巨蛇" (Follower, clan=龙族, cost=4, atk=3, life=2, rarity=2):
    keywords: [rush]
    on_buff turn=Self max=1 on($self):
        summon 1 #125421020
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留进化前关键词「突进」与受增益时召唤同名随从的触发效果。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125411010 《坠敌的龙骑士》
**PyAST**
```
card 125411010 "坠敌的龙骑士" (Follower, clan=龙族, cost=4, atk=2, life=2, rarity=1):
    keywords: [storm, bane]
    fanfare:
        if overflow:
            summon 1 #125411010
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前关键词「疾驰」「必杀」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125511010 《深渊的从魔》
**PyAST**
```
card 125511010 "深渊的从魔" (Follower, clan=死灵术士, cost=4, atk=1, life=1, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #900511040
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #100521030
            evolve $created
            evolve $self
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前关键词「守护」与谢幕曲：召唤1个巫妖到战场上。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125721020 《神圣骑士·路西乌斯》
**PyAST**
```
card 125721020 "神圣骑士·路西乌斯" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(opponent:board<Follower> All) >= 2:
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留关键词「守护」。进化时，选择并破坏1个敌方的从者；如果自己剩余的EP多于敌方的EP，回复自己的PP 2点。
**原文描述**
进化后 5/5：守护
进化时 破坏1个敌方的从者。如果自己剩余的EP多于敌方的EP，则会回复自己的PP 2点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 125821030 《多变的创造者》
**PyAST**
```
card 125821030 "多变的创造者" (Follower, clan=复仇者, cost=4, atk=2, life=3, rarity=2):
    fanfare:
        summon 1 #112811020
    evolve:
        evolve self:board<Follower> Random(1) where (base_card_id==112811020 and not is Evolved)
```
**真实效果**
进化后 4/5（标准 +2/+2）。进化时，随机使1个自己未进化的爬行的史莱姆（`#112811020`）进化。
**原文描述**
进化后 4/5：进化时 随机使1个自己「未进化的爬行的史莱姆」进化。
**结论**
通过

---

### 125241020 《荣光剑士·奥蕾莉亚》
**PyAST**
```
card 125241020 "荣光剑士·奥蕾莉亚" (Follower, clan=皇家护卫, cost=5, atk=2, life=6, rarity=4):
    keywords: [ward, untouchable]
    fanfare:
        if ctr:rally >= 7:
            evolve $self
    aura if $self is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
    strike if $self is Evolved:
        restore prop:MaxLife($self) life to $self
        counter pp by 1
```
**真实效果**
进化后 4/8（标准 +2/+2）。保留关键词「守护」「敌方的能力无法指定此卡片（untouchable）」。进化后常驻获得「1回合中可进行2次攻击（max_attacks_per_turn(2)）」，且攻击时这个从者的生命值回复至上限，并回复自己的PP 1点。
**原文描述**
进化后 4/8：守护
敌方的能力无法指定此卡片。
1回合中可进行2次攻击。
攻击时 这个从者的生命值会回复至上限。回复自己的PP 1点。
**结论**
通过

---

### 125831020 《外界审判者·诺伦》
**PyAST**
```
card 125831020 "外界审判者·诺伦" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        grant_ability to self:leader:
            on_resonance:
                counter pp by 1
    evolve:
        draw 1
```
**真实效果**
进化后 6/6（标准 +2/+2）。进化时，抽取1张卡片。
**原文描述**
进化后 6/6：进化时 抽取1张卡片。
**结论**
通过

---

### 125121030 《驭音的黑暗精灵·亚卢巴》
**PyAST**
```
card 125121030 "驭音的黑暗精灵·亚卢巴" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        summon 1 #105431020
        evolve $created
        if ctr:combo >= 3:
            grant_keyword cannot_destroy to self:board<Follower> All
```
**真实效果**
进化后 6/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 125311020 《高雅的魔女》
**PyAST**
```
card 125311020 "高雅的魔女" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        summon 1 #110341010
        if ctr:pp_at_play >= 7:
            summon 1 #900321040
```
**真实效果**
进化后 4/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 125231030 《战术指挥官》
**PyAST**
```
card 125231030 "战术指挥官" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        buff self:hand<Follower> All where has clan 皇室护卫 +1/+0
        buff self:deck<Follower> All where has clan 皇室护卫 +1/+0
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后 7/7（标准 +2/+2）。进化时，选择1个敌方的从者给予5点伤害。
**原文描述**
进化后 7/7：进化时 给予1个敌方的从者5点伤害。
**结论**
通过

---

### 125341030 《马纳历亚双姬·安与古蕾娅》
**PyAST**
```
card 125341030 "马纳历亚双姬·安与古蕾娅" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(7)]:
        add_to_hand 1 #102341020
        add_to_hand 1 #102341040
        if ctr:pp_at_play >= 7:
            reduce_cost self:hand<Card> All where (base_card_id==102341020 or base_card_id==102341040) by 5
    evolve:
        deal 5 damage to opponent:board<Follower> All
        restore 5 life to self:leader
```
**真实效果**
进化后 7/7（标准 +2/+2）。进化时，给予敌方的从者全体5点伤害，回复自己的主战者5点生命值。
**原文描述**
进化后 7/7：进化时 给予敌方的从者全体5点伤害。回复自己的主战者5点生命值。
**结论**
通过

---

### 125731020 《指引的圣使》
**PyAST**
```
card 125731020 "指引的圣使" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=3):
    accelerate #125731020 (cost=1):
        on_play:
            buff self:leader +0/+1
            restore 1 life to self:leader
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                draw 1
                counter bless_cnt on $self by 1
                if ctr:bless_cnt >= 3:
                    lose_this_ability
```
**真实效果**
进化后 5/7（标准 +2/+2），无进化后效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 125441020 《黑翼霸主·法露特》
**PyAST**
```
card 125441020 "黑翼霸主·法露特" (Follower, clan=龙族, cost=6, atk=5, life=3, rarity=4):
    keywords: [storm]
    on_buff turn=Self max=3 on($self):
        modes Random(pick=1):
            option 1:
                counter pp by 2
            option 2:
                destroy opponent:board<Follower> Random(1)
            option 3:
                grant_keyword not_be_attacked to $self
                damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    on_evolve turn=Self:
        modes Random(pick=1):
            option 1:
                counter pp by 2
            option 2:
                destroy opponent:board<Follower> Random(1)
            option 3:
                grant_keyword not_be_attacked to $self
                damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
进化后 7/5（标准 +2/+2）。保留关键词「疾驰」与受增益触发效果，并补全自己回合中这个从者进化时触发1种能力。
**原文描述**
进化后 7/5：与进化前能力相同。
**结论**
通过

---

### 125531010 《冥河的流葬·凯伦》
**PyAST**
```
card 125531010 "冥河的流葬·凯伦" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=3):
    accelerate #125531010 (cost=1):
        on_play:
            discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where has clan 死灵术士
            silence $created
            destroy $created
    keywords: [ward]
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where has clan 死灵术士
        silence $created
        destroy $created
    evolve:
        reanimate(10) -> $r
        grant_keyword rush to $r
        grant_ability to $r:
            turn_end turn=Self:
                destroy $self
```
**真实效果**
进化后 6/7（标准 +2/+2）。保留关键词「守护」。进化时，发动亡者召还 10，并给予该从者「突进」与「自己的回合结束时，破坏这个从者」效果。
**原文描述**
进化后 6/7：守护
进化时 亡者召还 10
给予该从者突进 与「自己的回合结束时，破坏这个从者」效果。
**结论**
通过

---

### 125841010 《无限世界·奥契丝》
**PyAST**
```
card 125841010 "无限世界·奥契丝" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    fuse: self:hand All where base_card_id==900811010
    on_fuse:
        summon 1 #900811050
        buff $created +1/+0
    fanfare:
        if ctr:fuse_count >= 1:
            summon 1 #900841380
        if ctr:fuse_count >= 3:
            evolve $created
            evolve $self
    on_enter on(self:board<Follower> All where base_card_id==900811050) if $self is Evolved:
        grant_keyword storm to $trigger
```
**真实效果**
进化后 7/7（标准 +2/+2）。进化后，每当悬丝傀儡（`#900811050`）进入自己的战场时，给予该从者「疾驰」。
**原文描述**
进化后 7/7：每当悬丝傀儡进入自己的战场时，给予该从者疾驰 效果。
**结论**
通过

---

### 125031010 《巨型快乐小猪》
**PyAST**
```
card 125031010 "巨型快乐小猪" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=3):
    accelerate #125031010 (cost=2):
        on_play:
            summon 1 #107011030
    fanfare:
        summon 2 #107011030
        buff self:leader +0/+4
    evolve:
        evolve self:board<Follower> Random(1) where (base_card_id==107011030 and not is Evolved)
```
**真实效果**
进化后 6/6（标准 +2/+2）。进化时，随机使1个自己未进化的快乐小猪（`#107011030`）进化。
**原文描述**
进化后 6/6：进化时 随机使1个自己「未进化的快乐小猪」进化。
**结论**
通过

---

### 125611030 《狂诞的恶鬼》
**PyAST**
```
card 125611030 "狂诞的恶鬼" (Follower, clan=吸血鬼, cost=6, atk=6, life=4, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 3 life to self:leader
        draw 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 8/6（标准 +2/+2）。进化时，触发与入场曲相同的效果（破坏1个敌方的从者，回复自己的主战者3点生命值，抽取1张卡片）。
**原文描述**
进化后 8/6：进化时 破坏1个敌方的从者。回复自己的主战者3点生命值。抽取1张卡片。
**结论**
通过

---

### 125241030 《君主城塞》
**PyAST**
```
card 125241030 "君主城塞" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=4, evolved_attack=5, evolved_life=6):
    turn_start zone=Deck turn=Self if count(self:board<Card> history=EnteredThisMatch All where has trait 指挥官) >= 10:
        invoke_self
        evolve $self
    keywords: [storm]
    fanfare:
        mount_pilot self:board<Follower> Choose(1) where has trait 指挥官
    aura if $self is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后 5/6（非标准身材，`evolved_attack=5, evolved_life=6`）。保留关键词「疾驰」，进化后常驻获得「1回合中可进行2次攻击（max_attacks_per_turn(2)）」。
**原文描述**
进化后 5/6：操纵 ； 指挥官从者
疾驰
1回合中可进行2次攻击。
**结论**
通过

---

### 125641030 《月下狼王·华兹》
**PyAST**
```
card 125641030 "月下狼王·华兹" (Follower, clan=吸血鬼, cost=6, atk=3, life=3, rarity=4, evolved_attack=9, evolved_life=9):
    accelerate #125641030 (cost=2):
        on_play:
            grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
            grant_ability to self:leader:
                turn_start turn=Self:
                    draw 1
                    lose_this_ability
    fanfare:
        grant_keyword enable_vengeance to self:leader [dur=ThisMatch]
    aura if $self is Evolved:
        grant_keyword max_attacks_per_turn(3) to $self
```
**真实效果**
进化后 9/9（非标准身材，`evolved_attack=9, evolved_life=9`）。进化后常驻获得「1回合中可进行3次攻击（max_attacks_per_turn(3)）」。
**原文描述**
进化后 9/9：1回合中可进行3次攻击。
**结论**
通过

---

### 125411030 《冰雹龙》
**PyAST**
```
card 125411030 "冰雹龙" (Follower, clan=龙族, cost=7, atk=5, life=8, rarity=1):
    keywords: [ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> All
```
**真实效果**
进化后 7/10（标准 +2/+2）。保留进化前关键词「守护」。
**原文描述**
进化后 7/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125141030 《圣绿的光辉·宝石兽》
**PyAST**
```
card 125141030 "圣绿的光辉·宝石兽" (Follower, clan=精灵, cost=7, atk=2, life=2, rarity=4):
    accelerate #125141030 (cost=1):
        on_play:
            if ctr:evolutions_this_turn > 0:
                add_to_hand 1 #900144050
    fanfare:
        add_to_hand 1 #900144050
        reduce_cost self:hand<Card> All where has clan 精灵 by 1
        reduce_cost self:deck<Card> All where has clan 精灵 by 1
    evolve:
        counter pp by 3
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化时，回复自己的PP 3点。
**原文描述**
进化后 4/4：进化时 回复自己的PP 3点。
**结论**
通过

---

### 125741030 《俱灭之白骨圣堂教主》
**PyAST**
```
card 125741030 "俱灭之白骨圣堂教主" (Follower, clan=主教, cost=7, atk=4, life=4, rarity=4):
    accelerate #125741030 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
            if ctr:countdown <= 0:
                add_to_hand 1 #125741030
    fanfare:
        destroy self:board<Amulet> All
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
        restore 4 life to self:leader
```
**真实效果**
进化后 6/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 125841020 《百兽狮王·格莱亚斯》
**PyAST**
```
card 125841020 "百兽狮王·格莱亚斯" (Follower, clan=复仇者, cost=7, atk=4, life=8, rarity=4):
    accelerate #125841020 (cost=0):
        on_play:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900841080
                option 2:
                    add_to_hand 1 #900841070
    keywords: [storm]
    fanfare:
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where (has trait 机械 and base_card_id != 125841020)
```
**真实效果**
进化后 6/10（标准 +2/+2）。保留进化前关键词「疾驰」。
**原文描述**
进化后 6/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125241010 《传奇剑刃指挥官》
**PyAST**
```
card 125241010 "传奇剑刃指挥官" (Follower, clan=皇家护卫, cost=8, atk=7, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    keywords: [cannot_destroy]
    fanfare:
        summon 1 #900242040
```
**真实效果**
进化后 9/9（标准 +2/+2）。保留进化前的常驻免伤与抗破坏能力。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 125341010 《七能术师》
**PyAST**
```
card 125341010 "七能术师" (Follower, clan=巫师, cost=8, atk=2, life=8, rarity=4):
    on_play turn=Self on(self:hand<Spell> All):
        if ctr:combo == 7:
            deal 20 damage to opponent:leader
    fanfare:
        if count(self:hand<Card> All where has kind Follower) > 0:
            select self:hand<Follower> Choose(1)
            discard $selected
            draw 1
    evolve:
        set_cost self:hand<Spell> All where prop:BaseCost <= 3 to 0
```
**真实效果**
进化后 4/10（标准 +2/+2）。保留第7张法术牌打20伤的触发效果。进化时，使自己手牌中原始消费为3以下的法术卡全部消费转变为0。
**原文描述**
进化后 4/10：当自己使用法术卡时，如果该卡片为本回合中使用的第7张，则会给予敌方的主战者20点伤害。
进化时 使自己手牌中「原始消费为3以下的法术卡」全部消费转变为0。
**结论**
通过

---

### 125641010 《渊厄统治者》
**PyAST**
```
card 125641010 "渊厄统治者" (Follower, clan=吸血鬼, cost=9, atk=6, life=4, rarity=4):
    fuse: self:hand All where has clan 吸血鬼
    on_fuse:
        reduce_cost $self by 3
    keywords: [storm]
    fanfare:
        counter X on $self = prop:Life(self:leader)
        deal ctr:X damage to self:board<Follower> other All
        deal ctr:X damage to opponent:board<Follower> All
        set_stats self:leader to _/1
    evolve:
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader [dur=UntilStartOfOwnTurn]
```
**真实效果**
进化后 8/6（标准 +2/+2）。保留关键词「疾驰」。进化时，到下个自己的回合开始为止，给予自己的主战者「使受到的伤害转变为0」效果。
**原文描述**
进化后 8/6：疾驰
进化时 到下个自己的回合开始为止，给予自己的主战者「使受到的伤害转变为0」效果。
**结论**
通过

---

### 125041010 《究极巴哈姆特》
**PyAST**
```
card 125041010 "究极巴哈姆特" (Follower, clan=中立, cost=9, atk=13, life=13, rarity=4):
    accelerate #125041010 (cost=5):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            spawn 1 #125041010 to Deck
            counter pp by 4
    turn_end zone=Deck turn=Self if ctr:spent_pp_this_match >= 50:
        invoke_self -> $summoned
        if count($summoned) > 0:
            banish opponent:deck<Card> Random(max(0, count(opponent:deck<Card> All) - 5))
    fanfare:
        destroy opponent:board<Card> All
```
**真实效果**
进化后 15/15（标准 +2/+2），无进化后效果。
**原文描述**
进化后 15/15：(无效果)
**结论**
通过

---

### 125331020 《马纳历亚咏唱者·克雷格》
**PyAST**
```
card 125331020 "马纳历亚咏唱者·克雷格" (Follower, clan=巫师, cost=10, atk=3, life=3, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    on_spellboost turn=Self on(self:leader):
        deal 1 damage to opponent:board<Follower> All
    on_play turn=Self on(self:hand<Card> All where has trait 马纳历亚):
        restore 1 life to self:leader
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留进化前的法术与马纳历亚卡使用触发效果。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 125441010 《无尽焰龙》
**PyAST**
```
card 125441010 "无尽焰龙" (Follower, clan=龙族, cost=10, atk=10, life=10, rarity=4, evolved_attack=10, evolved_life=10):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to opponent:leader
    fanfare:
        deal 5 damage to opponent:leader
    evolve:
        destroy self:board<Follower> other All where prop:Life <= 5 -> $d1
        destroy opponent:board<Follower> All where prop:Life <= 5 -> $d2
        counter X on $self = count($d1) + count($d2)
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后 10/10（非标准身材，`evolved_attack=10, evolved_life=10`）。保留攻击随从时对敌方主战者造成等量攻击力伤害的效果。进化时，破坏全部生命值为5以下的其他从者，并给予敌方主战者与所破坏从者数等量的伤害。
**原文描述**
进化后 10/10：攻击时 如果对从者进行攻击，则会给予敌方的主战者与「这个从者的攻击力」等量的伤害。
进化时 破坏全部生命值为5以下的其他从者。给予敌方的主战者与「这个从者所破坏的从者数」等量的伤害。
**结论**
通过

---

### 125541030 《永劫的决斗·莫迪凯》
**PyAST**
```
card 125541030 "永劫的决斗·莫迪凯" (Follower, clan=死灵术士, cost=10, atk=5, life=5, rarity=4):
    keywords: [cannot_evolve_with_ep, untouchable]
    on_enter on($self):
        if count(self:board<Follower> history=EnteredThisMatch All where base_card_id == 125541030) >= 4:
            evolve $self
    aura if $self is Evolved:
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    last_words if $self is Evolved:
        grant_ability to self:leader:
            turn_start turn=Opponent:
                summon 1 #125541030
                lose_this_ability
```
**真实效果**
进化后 7/7（标准 +2/+2）。保留关键词「敌方的能力无法指定此卡片（untouchable）」。进化后常驻给予自己的主战者「受到的伤害皆转变为0」效果；谢幕曲给予自己的主战者「下个敌方的回合开始时，召唤1个永劫的决斗·莫迪凯到战场上，而后失去此能力」效果。缺少「当自己的主战者受到伤害时，给予这个从者所减轻伤害值的伤害」效果。
**原文描述**
进化后 7/7：敌方的能力无法指定此卡片。
只要这个从者在战场上，给予自己的主战者「受到的伤害皆转变为0」效果。
当自己的主战者受到伤害时，给予这个从者X点伤害。X为「至0为止所减轻的伤害值」。
谢幕曲 给予自己的主战者「下个敌方的回合开始时，召唤1个永劫的决斗‧莫迪凯到战场上。而后失去此能力」效果。主战者无法重复叠加此效果。
**结论**
错误（引擎缺口）：主战者伤害减免至 0 后引擎不触发 on_damaged，无法在减免时将减轻的伤害量转移给莫迪凯（已补全主战者免伤光环与谢幕曲）

---

### 125541010 《死冥狩魂者》
**PyAST**
```
card 125541010 "死冥狩魂者" (Follower, clan=死灵术士, cost=13, atk=4, life=7, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 4
    fanfare:
        banish self:board<Follower> other All
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where (has clan 死灵术士 and base_card_id != 125541010)
        grant_ability to self:board<Follower> All where (has clan 死灵术士 and base_card_id != 125541010):
            last_words:
                spawn_copy 1 of $self to Board
        grant_keyword untouchable to self:board<Follower> All where (has clan 死灵术士 and base_card_id != 125541010)
```
**真实效果**
进化后 6/9（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/9：(无效果)
**结论**
通过
