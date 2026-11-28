# ROG 荣耀再临 · 进化后效果补全与审阅

> 进度：87 / 87（通过 85 / 错误 2 / 悬置 0）

---

### 113331010 《巫魔公主·梅薇》
**PyAST**
```
card 113331010 "巫魔公主·梅薇" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=3):
    on_play on(self:hand<Follower> All) if not is Evolved:
        buff $self +0/+1
    on_play on(self:hand<Follower> All) if is Evolved:
        buff $self +0/+2
    on_play on(self:hand<Spell> All) if is Evolved:
        buff $self +2/+0
```
**真实效果**
进化后 3/3。进化后：每当自己使用随从卡时，获得+0/+2效果；每当自己使用法术卡时，获得+2/+0效果。
**原文描述**
进化后 3/3：每当自己使用随从卡时，获得+0/+2效果。 | 每当自己使用法术卡时，获得+2/+0效果。
**结论**
通过

---

### 113131010 《豪风破魔虫》
**PyAST**
```
card 113131010 "豪风破魔虫" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where (base_card_id==113131010 and other than $self))
        buff $self +ctr:X/+0
        if ctr:X >= 5:
            grant_keyword storm to $self
    turn_end turn=Self if is Evolved:
        bounce $self
```
**真实效果**
进化后 3/3。进化后：自己的回合结束时，使这个随从回到手牌中。
**原文描述**
进化后 3/3：自己的回合结束时，使这个随从回到手牌中。
**结论**
通过

---

### 113711010 《温情的兔耳治愈师》
**PyAST**
```
card 113711010 "温情的兔耳治愈师" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            restore 4 life to self:leader
            restore 4 life to self:board<Follower> All
        else:
            restore 1 life to self:leader
            restore 1 life to self:board<Follower> All
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 113511010 《秀逸亡者之王·蜜诺》
**PyAST**
```
card 113511010 "秀逸亡者之王·蜜诺" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    last_words:
        gain_shadows 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +5/+5
            gain_shadows 3
```
**真实效果**
进化后 3/3。谢幕曲：自己的墓场+1（与进化前相同）。
**原文描述**
进化后 3/3：谢幕曲 自己的墓场+1。
**结论**
通过

---

### 113211010 《雷维翁见习兵·璐涅丝》
**PyAST**
```
card 113211010 "雷维翁见习兵·璐涅丝" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    traits: [雷维翁]
    fanfare [enhance(3)]:
        buff $self +0/+count(self:hand<Card> other All where has trait 雷维翁)
        if ctr:pp_at_play >= 3:
            grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 113131030 《活泼的精灵·小梅》
**PyAST**
```
card 113131030 "活泼的精灵·小梅" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:combo >= 5:
            deal 4 damage to opponent:board<Follower> Random(1)
    on_play zone=Deck on(self:leader):
        if ctr:combo == 4:
            invoke_self
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 113741030 《天命翼骑》
**PyAST**
```
card 113741030 "天命翼骑" (Follower, clan=主教, cost=1, atk=2, life=2, rarity=4):
    turn_end turn=Self:
        if count(self:board<Amulet> All) >= 2:
            buff $self +1/+1
    turn_start turn=Self:
        if not has state Buffed($self):
            destroy $self
```
**真实效果**
进化后 4/4。自己的回合结束时，如果自己战场上的护符数为2以上，则获得+1/+1效果（与进化前相同）。
**原文描述**
进化后 4/4：自己的回合结束时，如果自己战场上的护符数为2以上，则会获得+1/+1效果。
**结论**
通过

---

### 113221020 《雷维翁猛者·杰诺》
**PyAST**
```
card 113221020 "雷维翁猛者·杰诺" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [雷维翁]
    aura:
        grant_keyword free_evolve to self:board<Follower> All where (has trait 雷维翁 and base_card_id != 113221020)
```
**真实效果**
进化后 4/4。光环：自己的其他《雷维翁》随从获得不消费EP即可进化的效果（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 113211020 《雷维翁弓箭手》
**PyAST**
```
card 113211020 "雷维翁弓箭手" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    traits: [雷维翁]
    evolve:
        if count(self:hand<Card> All where has trait 雷维翁) > 0:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后 4/4。进化时：如果自己的手牌中有《雷维翁》卡片，则选择1个敌方的随从，给予3点伤害。
**原文描述**
进化后 4/4：进化时 如果自己的手牌中有雷维翁卡片，则会给予1个敌方的随从3点伤害。
**结论**
通过

---

### 113021020 《阿波罗》
**PyAST**
```
card 113021020 "阿波罗" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=2):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff $self +7/+7
            grant_keyword ward to $self
    turn_end zone=Deck turn=Self:
        if ctr:pp >= 2 and count(self:board All) == 0 and count(opponent:board All) > 0:
            invoke_self
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 113131020 《机械树守卫》
**PyAST**
```
card 113131020 "机械树守卫" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    traits: [机械]
    keywords: [ward]
    fanfare:
        select self:board<Card> other Choose(1)
        bounce $selected
        if has trait 机械($selected):
            draw 1
```
**真实效果**
进化后 4/4。守护（已补全原PyAST缺失的`ward`关键词）。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 113611010 《机蛇教育师》
**PyAST**
```
card 113611010 "机蛇教育师" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611020):
        affiliation trait=机械 on $trigger
    evolve:
        summon 2 #900611020
```
**真实效果**
进化后 3/5。每当《毒蛇》进入自己的战场时，使其转变为《机械》随从（与进化前相同）。进化时：召唤2只《毒蛇》到战场上。
**原文描述**
进化后 3/5：每当毒蛇进入自己的战场时，使其转变为机械随从。 | 进化时 召唤2只毒蛇到战场上。
**结论**
通过

---

### 113011010 《机板佣兵》
**PyAST**
```
card 113011010 "机板佣兵" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 机械
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 113711030 《愤怒的天界忠犬》
**PyAST**
```
card 113711030 "愤怒的天界忠犬" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +2/+0
```
**真实效果**
进化后 3/5。守护（与进化前相同）。
**原文描述**
进化后 3/5：守护
**结论**
通过

---

### 113521020 《铁械医师》
**PyAST**
```
card 113521020 "铁械医师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        pay shadow(6):
            select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) where has trait 机械
            spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/4。守护（与进化前相同）。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 113021010 《独角兽巫女·独角子》
**PyAST**
```
card 113021010 "独角兽巫女·独角子" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    strike:
        restore 2 life to self:leader
```
**真实效果**
进化后 4/4。攻击时：回复自己的主战者2点生命值（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 113311010 《喷射巫师》
**PyAST**
```
card 113311010 "喷射巫师" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=1):
    choice: #900011050
    choice: #900014010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900011080 or base_card_id==900014010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 113511030 《伟大的小木乃伊》
**PyAST**
```
card 113511030 "伟大的小木乃伊" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    evolve:
        if count(self:board<Follower> other All) > 0:
            pay shadow(8):
                select self:board<Follower> other Choose(1)
                grant_keyword storm to $selected
```
**真实效果**
进化后 4/4。进化时：如果自己的战场上有其他随从，则发动死灵术8，选择1个自己的其他随从并给予疾驰效果。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有其他随从，则会发动死灵术 8； 给予1个自己的其他随从疾驰 效果。
**结论**
通过

---

### 113741020 《清纯祈祷者·耶拉》
**PyAST**
```
card 113741020 "清纯祈祷者·耶拉" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    evolve:
        summon 1 #102732020
```
**真实效果**
进化后 4/4。守护（与进化前相同）。进化时：召唤1个《耶拉的祈祷》到战场上。
**原文描述**
进化后 4/4：守护  | 进化时 召唤1个耶菈的祈祷到战场上。
**结论**
通过

---

### 113611030 《蠢动的恶魔》
**PyAST**
```
card 113611030 "蠢动的恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            deal 2 damage to opponent:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 113621010 《破灭欲想·梦魔》
**PyAST**
```
card 113621010 "破灭欲想·梦魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
    last_words:
        summon 1 #900611010
        buff $created +prop:Attack($self)/+0
```
**真实效果**
进化后 3/3。谢幕曲：召唤1只《丛林蝙蝠》到战场上，并给予+X/+0效果（X为被破坏当前的攻击力值，与进化前相同）。
**原文描述**
进化后 3/3：谢幕曲 召唤1只丛林蝙蝠到战场上，并给予+X/+0效果。X为「被破坏当前的攻击力值」。
**结论**
通过

---

### 113821010 《齿轮运行者·里希特》
**PyAST**
```
card 113821010 "齿轮运行者·里希特" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900811010):
        restore 1 life to self:leader
    fanfare:
        add_to_hand 1 #900811050
    evolve:
        add_to_hand 1 #900811050
```
**真实效果**
进化后 3/3。每当《悬丝傀儡》进入自己的战场时，回复自己的主战者1点生命值（与进化前相同）。进化时：增加1张《悬丝傀儡》卡片到手牌中。
**原文描述**
进化后 3/3：每当悬丝傀儡进入自己的战场时，回复自己的主战者1点生命值。 | 进化时 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 113121010 《清泉的魔法精灵公主》
**PyAST**
```
card 113121010 "清泉的魔法精灵公主" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    evolve:
        add_to_hand 1 #900111020
        add_to_hand 1 #900111010
```
**真实效果**
进化后 4/4。进化时：增加1张《妖精萤火》与1张《妖精》卡片到手牌中。
**原文描述**
进化后 4/4：进化时 增加1张妖精萤火与1张妖精卡片到手牌中。
**结论**
通过

---

### 113721010 《机械腕祈祷师》
**PyAST**
```
card 113721010 "机械腕祈祷师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_play on(self:hand<Card> All where has trait 机械):
        grant_keyword bane to $self
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
进化后 4/4。当自己使用其他《机械》卡片时，使这个随从获得必杀效果（与进化前相同）。
**原文描述**
进化后 4/4：当自己使用其他的机械卡片时，使这个随从获得必杀 效果。
**结论**
通过

---

### 113221010 《绚丽的剑术教官》
**PyAST**
```
card 113221010 "绚丽的剑术教官" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(5)]:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+0
        if ctr:pp_at_play >= 5:
            grant_keyword storm to $selected
```
**真实效果**
进化后 4/3，无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 113811010 《灵猫枪手》
**PyAST**
```
card 113811010 "灵猫枪手" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 2 #900811010 to Deck
```
**真实效果**
进化后 4/3。突进（与进化前相同）。
**原文描述**
进化后 4/3：突进
**结论**
通过

---

### 113731020 《调和的圣女·雷莉亚》
**PyAST**
```
card 113731020 "调和的圣女·雷莉亚" (Follower, clan=主教, cost=2, atk=1, life=4, rarity=3):
    turn_end turn=Opponent:
        destroy self:board<Follower> All
        destroy opponent:board<Follower> All
    evolve:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 3/6。敌方的回合结束时，破坏双方战场上的全体随从（与进化前相同）。进化时：直到敌方的回合结束为止，获得潜行效果。
**原文描述**
进化后 3/6：敌方的回合结束时，破坏双方战场上的全体随从。 | 进化时 到敌方的回合结束为止，获得潜行 效果。
**结论**
通过

---

### 113531020 《魔拳法·索拉》
**PyAST**
```
card 113531020 "魔拳法·索拉" (Follower, clan=死灵术士, cost=2, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=3):
    fanfare:
        pay shadow(4):
            buff $self +2/+2
    evolve:
        select opponent:board<Follower> Choose(1)
        deal prop:Attack($self) damage to $selected
```
**真实效果**
进化后 3/3（非标准身材，已标注 `evolved_attack=3, evolved_life=3`）。进化时：选择1个敌方的随从，给予与这个随从的攻击力等量的伤害。
**原文描述**
进化后 3/3：进化时 给予1个敌方的随从X点伤害。X为「这个随从的攻击力值」。
**结论**
通过

---

### 113831030 《人偶虐待者·菲亚》
**PyAST**
```
card 113831030 "人偶虐待者·菲亚" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=3):
    keywords: [bane]
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        if ctr:pp >= 2:
            counter pp by -2
            transform $trigger into #900811110
    last_words:
        select self:board<Follower> Random(1) where base_card_id==900811110
        transform $selected into #113831030
```
**真实效果**
进化后 3/4。必杀；每当《悬丝傀儡》进入自己的战场时可消费2PP使其变身为《虐杀人偶》；谢幕曲使随机1个《虐杀人偶》变身为《人偶虐待者·菲亚》（与进化前相同）。
**原文描述**
进化后 3/4：与进化前能力相同。
**结论**
通过

---

### 113111030 《机刃爪精灵》
**PyAST**
```
card 113111030 "机刃爪精灵" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Card> history=PlayedThisTurn other All where has trait 机械) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 113231010 《机械刃斥侯》
**PyAST**
```
card 113231010 "机械刃斥侯" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 2:
            buff $self +2/+2
    evolve:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 4/4。进化时：如果自己的战场上有其他《机械》随从，则选择1个敌方的随从并将其破坏。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有其他机械随从，则会破坏1个敌方的随从。
**结论**
通过

---

### 113211030 《历战的旅者蛙》
**PyAST**
```
card 113211030 "历战的旅者蛙" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, evolved_attack=2, evolved_life=3, rarity=1):
    fanfare [enhance(6)]:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
    turn_end turn=Self if is Evolved:
        grant_keyword ambush to $self
```
**真实效果**
进化后 2/3（非标准身材，已标注 `evolved_attack=2, evolved_life=3`）。进化后：自己的回合结束时，获得潜行效果。
**原文描述**
进化后 2/3：自己的回合结束时，获得潜行 效果。
**结论**
通过

---

### 113611020 《恸哭魔人·涅菲里欧》
**PyAST**
```
card 113611020 "恸哭魔人·涅菲里欧" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    keywords: [untouchable]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
```
**真实效果**
进化后 5/5。敌方的能力无法指定此卡片（与进化前相同）。
**原文描述**
进化后 5/5：敌方的能力无法指定此卡片。
**结论**
通过

---

### 113121020 《裂翅者·梅里拉》
**PyAST**
```
card 113121020 "裂翅者·梅里拉" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    on_enter on(self:board<Follower> All where has trait 妖精):
        destroy $trigger
    on_destroy on(self:board<Follower> All where has trait 妖精):
        buff $self +1/+1
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/4。突进；每当《妖精》进入自己的战场时将其破坏；每当自己的《妖精》被破坏时获得+1/+1并给予敌方主战者1点伤害（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 113531010 《冥守继承者·卡穆拉》
**PyAST**
```
card 113531010 "冥守继承者·卡穆拉" (Follower, clan=死灵术士, cost=3, atk=3, life=3, evolved_attack=3, evolved_life=3, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
    aura if is Evolved:
        grant_keyword storm to $self
    strike vs(opponent:leader) if is Evolved:
        reanimate(4)
```
**真实效果**
进化后 3/3（非标准身材，已标注 `evolved_attack=3, evolved_life=3`）。进化后：疾驰；攻击时，如果对敌方的主战者进行攻击，则发动亡者召还4。
**原文描述**
进化后 3/3：疾驰  | 攻击时 如果对敌方的主战者进行攻击，则会发动亡者召还 4
**结论**
通过

---

### 113421020 《钢爪龙战士》
**PyAST**
```
card 113421020 "钢爪龙战士" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900011050
    evolve:
        if count(self:hand<Card> All where has trait 机械) >= 2:
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后 4/5。进化时：如果自己手牌中的《机械》卡片张数为2张以上，则选择敌方的主战者或1个敌方的随从，给予3点伤害。
**原文描述**
进化后 4/5：进化时 如果自己手牌中的机械卡片张数为2张以上，则会给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 113511020 《机械锯残酷使者》
**PyAST**
```
card 113511020 "机械锯残酷使者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后 3/3。谢幕曲：随机破坏1个敌方的随从（与进化前相同）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 113321010 《笑颜魔女·爱蜜儿》
**PyAST**
```
card 113321010 "笑颜魔女·爱蜜儿" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    on_enter on(self:board<Amulet> All where has trait 土之印):
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900312010
```
**真实效果**
进化后 4/5。每当《土之印》护符进入自己的战场时，给予敌方的主战者1点伤害（与进化前相同）。
**原文描述**
进化后 4/5：每当土之印护符进入自己的战场时，给予敌方的主战者1点伤害。
**结论**
通过

---

### 113431010 《聪慧的龙人织术师》
**PyAST**
```
card 113431010 "聪慧的龙人织术师" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=3):
    keywords: [not_be_attacked]
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 4/4。无法对这个随从进行攻击（与进化前相同）。进化时：舍弃1张自己的手牌，抽取1张卡片（与入场曲相同）。
**原文描述**
进化后 4/4：无法对这个随从进行攻击。 | 进化时 舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

---

### 113411030 《雄伟的大鹏鸟》
**PyAST**
```
card 113411030 "雄伟的大鹏鸟" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    strike:
        buff $self +1/+0 [dur=ThisTurn]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve $self
```
**真实效果**
进化后 5/5。攻击时：直到回合结束为止获得+1/+0效果（与进化前相同）。
**原文描述**
进化后 5/5：攻击时 到回合结束为止获得+1/+0效果。
**结论**
通过

---

### 113641020 《恶逆公爵·尤里乌斯》
**PyAST**
```
card 113641020 "恶逆公爵·尤里乌斯" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, evolved_attack=5, evolved_life=5, rarity=4):
    on_enter on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword free_evolve to $self
    on_attack_destroy turn=Self if is Evolved:
        restore 4 life to $self
```
**真实效果**
进化后 5/5（非标准身材，已标注 `evolved_attack=5, evolved_life=5`）。每当有随从进入敌方的战场时，给予敌方的主战者1点伤害，并回复自己的主战者1点生命值（与进化前相同）。进化后：自己的回合中，如果攻击并破坏敌方的随从后这个随从仍未被破坏，则回复这个随从4点生命值。
**原文描述**
进化后 5/5：每当有随从进入敌方的战场时，给予敌方的主战者1点伤害，并回复自己的主战者1点生命值。 | 自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会回复这个随从4点生命值。
**结论**
通过

---

### 113031020 《圣鸟·汉萨》
**PyAST**
```
card 113031020 "圣鸟·汉萨" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            select opponent:board<Follower> Random(1) -> $ref
            set_stats $self to prop:Attack($ref)/prop:Life($ref)
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 113141020 《慈爱之翅·缇丝塔》
**PyAST**
```
card 113141020 "慈爱之翅·缇丝塔" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    evolve:
        grant_ability to self:leader unique="113141020_leader":
            on_add_to_hand turn=Self on(self:hand<Follower> All):
                buff $trigger +1/+1
```
**真实效果**
进化后 5/5。进化时：这场对战中，给予自己的主战者「自己的回合中，每当有随从卡以抽牌之外的方式增加至手牌中时，给予该随从卡+1/+1效果」能力，且主战者无法重复叠加此效果。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「自己的回合中，每当有随从卡以「由自己的牌堆抽取到手牌中」之外的方式增加至手牌中时，给予该随从卡+1/+1效果」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 113831020 《空翔战机》
**PyAST**
```
card 113831020 "空翔战机" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    strike:
        reduce_cost self:hand<Card> All where has trait 机械 by 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
进化后 5/6。攻击时：使自己手牌中全部的《机械》卡消费-1（与进化前相同）。
**原文描述**
进化后 5/6：攻击时 使自己手牌中全部的机械卡消费-1。
**结论**
通过

---

### 113111010 《不屈的妖精勇者》
**PyAST**
```
card 113111010 "不屈的妖精勇者" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(8)]:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if ctr:pp_at_play >= 8:
            buff $self +3/+3
```
**真实效果**
进化后 4/4。守护（与进化前相同）。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 113621020 《机臂恶魔》
**PyAST**
```
card 113621020 "机臂恶魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900011050
    evolve:
        add_to_hand 1 #900011040
        counter pp by 2
```
**真实效果**
进化后 5/5。进化时：增加1张《修复模式》卡片到手牌中，并回复自己的PP 2点。
**原文描述**
进化后 5/5：进化时 增加1张修复模式卡片到手牌中，并回复自己的PP 2点。
**结论**
通过

---

### 113821020 《翔天的伊卡洛斯》
**PyAST**
```
card 113821020 "翔天的伊卡洛斯" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where (prop:Cost <= 1 and not has trait 创造物)
    evolve:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (prop:Cost <= 1 and has trait 创造物)
```
**真实效果**
进化后 5/5。进化时：随机将1张消费为1以下的《创造物》随从卡，由自己的牌堆召唤到战场上。
**原文描述**
进化后 5/5：进化时 随机将1张消费为1以下的创造物随从卡，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 113811020 《魔笛奏者·汉姆林》
**PyAST**
```
card 113811020 "魔笛奏者·汉姆林" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        select self:hand<Follower> other Choose(1) where prop:BaseCost <= 3
        spawn_copy 1 of $selected to Hand
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 6/5。进化时：选择1张自己手牌中原始消费为3以下的随从卡，并使1张与之同名的随从卡加入自己的手牌中（与入场曲相同）。
**原文描述**
进化后 6/5：进化时 选择1张自己手牌中原始消费为3以下的随从卡，并使1张与之同名的随从卡加入自己的手牌中。
**结论**
通过

---

### 113731010 《圣弓使役者·库鲁特》
**PyAST**
```
card 113731010 "圣弓使役者·库鲁特" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=3):
    on_healed on(self:leader) if not is Evolved:
        deal 1 damage to opponent:board<Follower> All
    on_healed on(self:leader) if is Evolved:
        deal 2 damage to opponent:board<Follower> All
    evolve:
        restore 2 life to self:leader
```
**真实效果**
进化后 6/5。进化后：每当自己的主战者回复生命值，给予敌方的随从全体2点伤害。进化时：回复自己的主战者2点生命值。
**原文描述**
进化后 6/5：每当自己的主战者回复生命值，给予敌方的随从全体2点伤害。 | 进化时 回复自己的主战者2点生命值。
**结论**
通过

---

### 113631010 《堕落的漆黑·阿萨谢尔》
**PyAST**
```
card 113631010 "堕落的漆黑·阿萨谢尔" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if is Vengeance(self:leader):
            deal 6 damage to $selected
        else:
            deal 2 damage to $selected
    evolve:
        set_stats self:leader to _/10
        grant_ability to self:leader unique="113631010_leader":
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
进化后 5/5。进化时：使自己主战者生命值的最大值转变为10（剩余生命值如果为10以下则不会变动）；这场对战中给予自己的主战者「所受伤害为4以上时转变为3」的能力，且主战者无法重复叠加此效果。
**原文描述**
进化后 5/5：进化时 使自己主战者生命值的最大值转变为10（剩余生命值如果为10以下，则不会随最大值而变动）。这场对战中，给予自己的主战者「自己的主战者所受到的伤害如果为4以上，则会转变为3」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 113011020 《重装歌利亚》
**PyAST**
```
card 113011020 "重装歌利亚" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
        if ctr:pp_at_play >= 10:
            buff $self +4/+4
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 113741010 《咏赞的狂魔像·壹米纳》
**PyAST**
```
card 113741010 "咏赞的狂魔像·壹米纳" (Follower, clan=主教, cost=4, atk=1, life=3, rarity=4):
    clash:
        if count(opponent:board<Follower> All where base_card_id==900721050) > 0:
            debuff $opposing -4/-0 [dur=UntilEndOfOpponentTurn]
    fanfare:
        if count(opponent:board<Follower> All where base_card_id==900721050) == 0:
            select opponent:board<Follower> Choose(1) where base_card_id != 113741010
            transform $selected into #900743040
    on_play turn=Self max=1 if is Evolved on(self:hand<Amulet> All where is HasCountdown):
        advance_countdown $trigger by 4
```
**真实效果**
进化后 3/5。交战时如果敌方战场上有《疯狂的咒器》，则给予交战的敌方随从直到敌方回合结束为止-4/-0效果（与进化前相同）。进化后：每当自己使用有倒数效果的护符卡时，使该护符减少4回合倒数，每个自己的回合仅限发动1次。
**原文描述**
进化后 3/5：交战时 如果敌方的战场上有疯狂的咒器，则会给予与这个随从交战的敌方随从到敌方的回合结束为止-4/-0效果。 | 每当自己使用有倒数 效果的护符卡时，使该护符减少4回合倒数 。此效果每个自己的回合仅限发动1次。
**结论**
通过

---

### 113541020 《冥守之巅·艾夏》
**PyAST**
```
card 113541020 "冥守之巅·艾夏" (Follower, clan=死灵术士, cost=4, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    turn_start zone=Deck turn=Self:
        if ctr:shadow >= 16:
            invoke_self
            gain_shadows -8
    on_attack_damage on(self:board<Follower> other All) vs(opponent:leader):
        if not has state AttackedThisTurn($self):
            pay shadow(8):
                evolve $self
    aura if is Evolved:
        grant_keyword storm to $self
        grant_keyword bane to $self
```
**真实效果**
进化后 4/4（非标准身材，已标注 `evolved_attack=4, evolved_life=4`）。进化后：疾驰、必杀。
**原文描述**
进化后 4/4：疾驰  | 必杀
**结论**
通过

---

### 113421010 《乘风者·叶花》
**PyAST**
```
card 113421010 "乘风者·叶花" (Follower, clan=龙族, cost=4, atk=2, life=1, rarity=2):
    keywords: [storm, not_be_attacked]
```
**真实效果**
进化后 4/3。疾驰、无法对这个随从进行攻击（与进化前相同）。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 113431020 《弑龙者·尹安》
**PyAST**
```
card 113431020 "弑龙者·尹安" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=3):
    choice: #900431020
    choice: #900431030
    fanfare:
        modes Choose(pick=1):
            option 1:
                transform $self into #900431020
            option 2:
                summon 1 #900431030 [owner=Opponent]
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后 5/5。进化时：选择1个敌方的随从，给予3点伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的随从3点伤害。
**结论**
通过

---

### 113541030 《狩魂者·拉拉》
**PyAST**
```
card 113541030 "狩魂者·拉拉" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisTurn All where base_card_id != 113541030) > 0:
            spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisTurn Random(1) where base_card_id != 113541030 to Hand -> $c
            set_cost $c to 0
            grant_ability to $c:
                turn_end turn=Self:
                    destroy $self
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 113331020 《睿智的魔法师·里维》
**PyAST**
```
card 113331020 "睿智的魔法师·里维" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal (count(self:board<Amulet> All) * 2) damage to $selected
    evolve:
        pay earth_sigil(1):
            tutor self:deck<Amulet> Random(1) where has trait 土之印
            tutor self:deck<Card> Random(1) where has earth_rite
```
**真实效果**
进化后 5/5。进化时：土之秘术，随机将1张《土之印》护符卡与1张有土之秘术效果的卡片由自己的牌堆抽取到手牌中。
**原文描述**
进化后 5/5：进化时 土之秘术 随机将1张土之印护符卡与1张有土之秘术效果的卡片，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 113241020 《雷维翁英雄·阿尔贝尔》
**PyAST**
```
card 113241020 "雷维翁英雄·阿尔贝尔" (Follower, clan=皇家护卫, cost=5, atk=3, life=5, rarity=4):
    traits: [雷维翁]
    keywords: [storm]
    strike:
        if count(self:board<Card> other All where has trait 雷维翁) > 0:
            buff $self +1/+0
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has trait 雷维翁 and base_card_id != 113241020)
```
**真实效果**
进化后 5/7。疾驰；攻击时如果自己的战场上有其他《雷维翁》卡片，则获得+1/+0效果（与进化前相同）。
**原文描述**
进化后 5/7：疾驰  | 攻击时 如果自己的战场上有其他雷维翁卡片，则会获得+1/+0效果。
**结论**
通过

---

### 113111020 《树影之绿荫木灵》
**PyAST**
```
card 113111020 "树影之绿荫木灵" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=1):
    clash:
        debuff $opposing -2/-0
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
进化后 6/6。交战时：给予与这个随从交战的敌方随从-2/-0效果（与进化前相同）。
**原文描述**
进化后 6/6：交战时 给予与这个随从交战的随从-2/-0效果。
**结论**
通过

---

### 113321020 《机学魔导书士》
**PyAST**
```
card 113321020 "机学魔导书士" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        grant_ability to self:leader unique="113321020_leader":
            on_play on(self:hand<Card> All where has trait 机械):
                counter pp by 1
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 113411020 《知风者·杰鲁》
**PyAST**
```
card 113411020 "知风者·杰鲁" (Follower, clan=龙族, cost=5, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
    evolve:
        if is Overflow(self:leader):
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
```
**真实效果**
进化后 5/5。进化时：如果觉醒状态已发动，则选择1个自己的其他随从，给予疾驰效果。
**原文描述**
进化后 5/5：进化时 如果觉醒 状态已发动，则会给予1个自己的其他随从疾驰 效果。
**结论**
通过

---

### 113711020 《钢铁翼人》
**PyAST**
```
card 113711020 "钢铁翼人" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    keywords: [rush]
    strike:
        summon 1 #900011050
```
**真实效果**
进化后 6/7。突进；攻击时召唤1个《生产器械》到战场上（与进化前相同）。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 113841020 《回响之心·枷薇》
**PyAST**
```
card 113841020 "回响之心·枷薇" (Follower, clan=复仇者, cost=5, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    accelerate #113841020 (cost=2):
        on_play:
            summon 2 #900811050
    fanfare:
        add_to_hand 2 #900811050
    evolve:
        summon 1 #900841040
```
**真实效果**
进化后 4/4（非标准身材，已标注 `evolved_attack=4, evolved_life=4`）。进化时：召唤1个《维多利亚》到战场上。
**原文描述**
进化后 4/4：进化时 召唤1个维多利亚到战场上。
**结论**
通过

---

### 113341020 《老练的大魔法师·伊拉斯莫斯》
**PyAST**
```
card 113341020 "老练的大魔法师·伊拉斯莫斯" (Follower, clan=巫师, cost=6, atk=4, life=6, rarity=4):
    turn_end turn=Self:
        deal 4 damage to opponent:board<Follower> Random(1)
    turn_end turn=Self:
        pay earth_sigil(1):
            deal 4 damage to opponent:leader
```
**真实效果**
进化后 6/8。自己的回合结束时随机给予1个敌方随从4点伤害；自己的回合结束时土之秘术给予敌方主战者4点伤害（与进化前相同）。
**原文描述**
进化后 6/8：与进化前能力相同。
**结论**
通过

---

### 113811030 《机兽猛玛象》
**PyAST**
```
card 113811030 "机兽猛玛象" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare [enhance(9)]:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
        if ctr:pp_at_play >= 9:
            buff $self +3/+3
```
**真实效果**
进化后 7/8，无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 113631020 《哀戚的恶魔》
**PyAST**
```
card 113631020 "哀戚的恶魔" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            select self:hand<Card> Random(2) where (has clan 吸血鬼 and base_card_id != 113631020)
            reduce_cost $selected by 1
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 113721020 《叛逆神父》
**PyAST**
```
card 113721020 "叛逆神父" (Follower, clan=主教, cost=6, atk=6, life=5, rarity=2):
    choice: #900713020
    choice: #106713010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900713020 or base_card_id==106713010)
        spawn_copy 1 of $selected to Hand
        set_cost self:hand<Card> All where (base_card_id==900713020 or base_card_id==106713010) to 0
```
**真实效果**
进化后 8/7，无进化后效果。
**原文描述**
进化后 8/7：(无效果)
**结论**
通过

---

### 113031010 《再临的女神·乌尔德》
**PyAST**
```
card 113031010 "再临的女神·乌尔德" (Follower, clan=中立, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                select self:board<Follower> other Choose(1)
                destroy $selected
                discover 1 from self:shadow<Follower> Random(1) offer=1 to Board where same name as $selected
            option 2:
                select opponent:board<Follower> Choose(1)
                destroy $selected
                discover 1 from opponent:shadow<Follower> Random(1) offer=1 to Board where same name as $selected
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 113441030 《羁绊龙剑士·艾拉》
**PyAST**
```
card 113441030 "羁绊龙剑士·艾拉" (Follower, clan=龙族, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        gain_max_pp 1
        counter pp by 3
```
**真实效果**
进化后 6/6。当前未包含进化后效果（缺失衍生物《羁绊之霸龙》）。
**原文描述**
进化后 6/6：只要自己的战场上有羁绊之霸龙，则使这个随从受到的伤害皆转变为0。 | 进化时 如果自己的剩余PP为6以上，则会消费自己的PP 6点，并召唤1只羁绊之霸龙到战场上。
**结论**
错误（缺失衍生物）：牌库中未收录衍生物《羁绊之霸龙》，无法编写进化后召唤及减伤光环

---

### 113631030 《暗影恶魔·摩里亚娜》
**PyAST**
```
card 113631030 "暗影恶魔·摩里亚娜" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            recover_ep 2
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 113841030 《连结之心·奥契丝》
**PyAST**
```
card 113841030 "连结之心·奥契丝" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    choice: #900841040
    choice: #900841050
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900841040 or base_card_id==900841050)
        move $selected to Board
    on_enter on(self:board<Follower> All where base_card_id==900841040):
        buff $trigger +2/+2
    on_enter on(self:board<Follower> All where base_card_id==900841050):
        summon 1 #900841110
```
**真实效果**
进化后 7/7。每当《洛伊德》进入自己的战场时给予+2/+2效果；每当《提线傀儡·舞诺》进入自己的战场时召唤1个《提线傀儡·朵叶》到战场上（与进化前相同）。当前未包含进化时变身效果（缺失衍生物《提线傀儡·托蕾》）。
**原文描述**
进化后 7/7：每当洛伊德进入自己的战场时，给予该随从+2/+2效果。 | 每当提线傀儡·舞诺进入自己的战场时，召唤1个提线傀儡·朵叶到战场上。 | 进化时 使手牌中的1张悬丝傀儡卡片，变身为提线傀儡·托蕾。
**结论**
错误（缺失衍生物）：牌库中未收录衍生物《提线傀儡·托蕾》，无法编写进化时变身效果

---

### 113421030 《螺旋赤怒蛇》
**PyAST**
```
card 113421030 "螺旋赤怒蛇" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=2):
    accelerate #113421030 (cost=4):
        on_play:
            summon 2 #900441100
    last_words:
        summon 2 #900441100
```
**真实效果**
进化后 7/7。谢幕曲：召唤2只《巴西利斯克》到战场上（与进化前相同）。
**原文描述**
进化后 7/7：谢幕曲 召唤2只巴西利斯克到战场上。
**结论**
通过

---

### 113241010 《海贼女王·亚尔丽妲》
**PyAST**
```
card 113241010 "海贼女王·亚尔丽妲" (Follower, clan=皇家护卫, cost=7, atk=5, life=5, rarity=4):
    accelerate #113241010 (cost=4):
        on_play:
            modes Random(pick=2):
                option 1:
                    summon 1 #900211120
                option 2:
                    summon 1 #900211350
                option 3:
                    summon 1 #900211040
    on_play turn=Self max=1 on(self:hand<Card> All where (base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070)):
        summon 1 #900211040
        summon 1 #900211050
```
**真实效果**
进化后 7/7。每当自己使用财宝卡片时，召唤1个《海盗》与1个《维京战士》到战场上（每个自己的回合仅限发动1次，与进化前相同）。
**原文描述**
进化后 7/7：每当自己使用财宝卡片时，召唤1个海盗与1个维京战士到战场上。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 113831010 《创造物再制者》
**PyAST**
```
card 113831010 "创造物再制者" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        discover 5 from self:shadow<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where has trait 创造物
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 113521010 《冥守祈祷师·缇缇》
**PyAST**
```
card 113521010 "冥守祈祷师·缇缇" (Follower, clan=死灵术士, cost=7, atk=1, life=9, rarity=2):
    keywords: [ward]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 3
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 1
```
**真实效果**
进化后 3/11。守护（与进化前相同）。
**原文描述**
进化后 3/11：守护
**结论**
通过

---

### 113841010 《神伟的巨人》
**PyAST**
```
card 113841010 "神伟的巨人" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=4):
    accelerate #113841010 (cost=1):
        on_play:
            tutor self:deck<Card> Random(1) where (has trait 机械 and base_card_id != 113841010)
    keywords: [ward]
    fanfare:
        deal count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) damage to opponent:board<Follower> All
```
**真实效果**
进化后 7/7。守护（与进化前相同）。
**原文描述**
进化后 7/7：守护
**结论**
通过

---

### 113141010 《始祖的巨狼·奥姆尼斯》
**PyAST**
```
card 113141010 "始祖的巨狼·奥姆尼斯" (Follower, clan=精灵, cost=7, atk=4, life=5, rarity=4):
    keywords: [storm]
    on_enter on(self:board<Follower> All where base_card_id==900141040):
        grant_keyword rush to $trigger
    fanfare:
        counter X on $self = count(self:board<Card> other All)
        bounce self:board<Card> other All
        repeat ctr:X times:
            summon 1 #108131020
```
**真实效果**
进化后 6/7。疾驰；每当《巨狼》进入自己的战场时，给予该随从突进效果（与进化前相同）。
**原文描述**
进化后 6/7：疾驰 | 每当巨狼进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 113231020 《荣耀的铁卫战将》
**PyAST**
```
card 113231020 "荣耀的铁卫战将" (Follower, clan=皇家护卫, cost=7, atk=5, life=6, rarity=3):
    keywords: [ward, untouchable]
    last_words:
        summon 1 #900211070
        buff $created +ctr:evolve_count/+ctr:evolve_count
```
**真实效果**
进化后 7/8。守护；敌方的能力无法指定此卡片；谢幕曲召唤1个《战盾卫士》到战场上并给予+X/+X效果（与进化前相同）。
**原文描述**
进化后 7/8：与进化前能力相同。
**结论**
通过

---

### 113311020 《双刃魔剑士》
**PyAST**
```
card 113311020 "双刃魔剑士" (Follower, clan=巫师, cost=8, atk=2, life=2, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后 4/4。疾驰（与进化前相同）。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 113641010 《绚烂的妖艳暗夜眷属》
**PyAST**
```
card 113641010 "绚烂的妖艳暗夜眷属" (Follower, clan=吸血鬼, cost=8, atk=4, life=4, rarity=4):
    on_draw on($self):
        if not is Vengeance(self:leader):
            reveal $self
            grant_keyword enable_vengeance to self:leader
            banish $self
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 4 damage to $selected
        restore 4 life to self:leader
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 113441020 《巨威龙人》
**PyAST**
```
card 113441020 "巨威龙人" (Follower, clan=龙族, cost=8, atk=7, life=4, evolved_attack=7, evolved_life=4, rarity=4):
    keywords: [rush, ward]
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on $self
    aura if is Evolved:
        grant_keyword cannot_destroy to $self
```
**真实效果**
进化后 7/4（非标准身材，已标注 `evolved_attack=7, evolved_life=4`）。突进、守护、受到的伤害为2以上时转变为1（与进化前相同）。进化后：卡片的能力无法破坏这个随从。
**原文描述**
进化后 7/4：突进  | 守护  | 这个随从受到的伤害如果为2以上，则会转变为1。 | 卡片的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 113041010 《暗之翼·奥莉薇》
**PyAST**
```
card 113041010 "暗之翼·奥莉薇" (Follower, clan=中立, cost=8, atk=5, life=5, rarity=4):
    on_play on(self:hand<Follower> other All) max=1:
        grant_keyword free_evolve to $trigger
    fanfare:
        counter pp by ctr:evolve_count
```
**真实效果**
进化后 7/7。每当自己使用其他随从卡时，使该随从获得不消费EP即可进化效果，每个自己的回合仅限发动1次（与进化前相同）。
**原文描述**
进化后 7/7：每当自己使用其他随从卡时，使该随从获得「这个随从不消费EP即可进化」效果。此效果每个自己的回合仅限发动1次。
**结论**
通过

---

### 113641030 《覆天之深渊来访者》
**PyAST**
```
card 113641030 "覆天之深渊来访者" (Follower, clan=吸血鬼, cost=8, atk=6, life=7, rarity=4):
    accelerate #113641030 (cost=2):
        on_play:
            summon 1 #900641050
    keywords: [ambush]
    strike:
        if has ambush($self):
            if not is Evolved:
                summon 3 #900641050
            else:
                summon 4 #900641050
```
**真实效果**
进化后 8/9。潜行（与进化前相同）。进化后：如果这个随从于潜行状态下进行攻击，则召唤4个《呢喃的深渊来访者》到战场上。
**原文描述**
进化后 8/9：潜行  | 如果这个随从于潜行 状态下进行攻击，则会召唤4个呢喃的深渊来访者到战场上。
**结论**
通过

---

### 113341010 《厄咒言灵·洋荷》
**PyAST**
```
card 113341010 "厄咒言灵·洋荷" (Follower, clan=巫师, cost=9, atk=5, life=5, rarity=4):
    on_evolve zone=Hand turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    fanfare:
        add_to_hand 1 #900311160
    evolve:
        grant_ability to self:leader unique="113341010_leader":
            turn_start turn=Self:
                add_to_hand 1 #900311160
```
**真实效果**
进化后 7/7。进化时：这场对战中，给予自己的主战者「自己的回合开始时，增加1张《洋荷的言灵之术》卡片到手牌中」能力，且主战者无法重复叠加此效果。
**原文描述**
进化后 7/7：进化时 这场对战中，给予自己的主战者「自己的回合开始时，增加1张洋荷的言灵之术卡片到手牌中」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 113041020 《至高之神·宙斯》
**PyAST**
```
card 113041020 "至高之神·宙斯" (Follower, clan=中立, cost=10, atk=5, life=5, rarity=4):
    fanfare:
        repeat ctr:evolve_count times:
            modes Random(pick=1):
                option 1:
                    restore 5 life to self:leader
                option 2:
                    buff $self +3/+0
                    grant_keyword ignore_guard to $self
                option 3:
                    buff $self +2/+1
                    grant_keyword storm to $self
                option 4:
                    buff $self +1/+2
                    grant_keyword bane to $self
                option 5:
                    buff $self +0/+3
                    grant_keyword ward to $self
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 113441010 《天厄的创世龙》
**PyAST**
```
card 113441010 "天厄的创世龙" (Follower, clan=龙族, cost=10, atk=7, life=8, rarity=4):
    accelerate #113441010 (cost=4):
        on_play:
            gain_max_pp 1
            if ctr:ep >= 1:
                pay ep(1):
                    deal 3 damage to self:board<Follower> All
                    deal 3 damage to opponent:board<Follower> All
    keywords: [storm]
```
**真实效果**
进化后 9/10。疾驰（与进化前相同）。
**原文描述**
进化后 9/10：疾驰
**结论**
通过

---

### 113541010 《冥界之神·哈迪斯》
**PyAST**
```
card 113541010 "冥界之神·哈迪斯" (Follower, clan=死灵术士, cost=12, atk=6, life=6, rarity=4):
    accelerate #113541010 (cost=6):
        on_play:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
            summon 1 #101032010
            spawn 1 #101521090 to Deck
    last_words:
        summon 1 #101032010
        gain_shadows 6
```
**真实效果**
进化后 8/8。谢幕曲：召唤1个《冥府之路》到战场上，并使自己的墓场+6（与进化前相同）。
**原文描述**
进化后 8/8：谢幕曲 召唤1个冥府之路到战场上，并使自己的墓场+6。
**结论**
通过
