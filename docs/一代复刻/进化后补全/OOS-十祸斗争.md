# OOS 十祸斗争 · 进化后效果补全与审阅

> 进度：93 / 93（通过 91 / 错误 2 / 悬置 0）

---

### 123841020 《时空掌握者》
**PyAST**
```
card 123841020 "时空掌握者" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4, evolved_attack=1, evolved_life=1):
    on_deck_to_hand zone=Hand on($self):
        set_cost $self to rand(2,10)
        reveal $self
    fanfare:
        set_stats $self to prop:Cost($self)/prop:Cost($self)
        modes Random(pick=1):
            option 1:
                grant_keyword ward to $self
            option 2:
                grant_keyword storm to $self
            option 3:
                grant_keyword bane to $self
            option 4:
                grant_keyword free_evolve to $self
            option 5:
                restore 4 life to self:leader
            option 6:
                counter pp by 2
            option 7:
                deal 3 damage to self:board<Follower> other All
                deal 3 damage to opponent:board<Follower> All
            option 8:
                deal 2 damage to opponent:leader
            option 9:
                destroy opponent:board<Follower> Random(1)
            option 10:
                draw 2
    evolve:
        banish self:deck<Card> Random(10)
        spawn 10 #123841020 to Deck
```
**真实效果**
进化后 1/1（非标准 +0/+0）。进化时，随机使自己牌堆中的10张卡牌消失，并向自己牌堆中加入10张《时空掌握者》。
**原文描述**
进化后 1/1：进化时 随机使10张自己牌堆中的卡片消失。增加10张时空掌握者卡片到牌堆中。
**结论**
通过

---

### 123211030 《企鹅卫兵》
**PyAST**
```
card 123211030 "企鹅卫兵" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=3):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900223010
        if ctr:rally >= 5:
            buff $self +2/+2
```
**真实效果**
进化后 3/3。拥有【守护】。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123521020 《骸骨狂热者》
**PyAST**
```
card 123521020 "骸骨狂热者" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(7)]:
        pay shadow(2):
            summon 1 #900511010
        if ctr:pp_at_play >= 7:
            buff self:board<Follower> All where base_card_id==900511010 +5/+5
            grant_keyword ward to self:board<Follower> All where base_card_id==900511010
            buff $self +5/+5
            grant_keyword ward to $self
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 123621010 《棘刺吸血鬼》
**PyAST**
```
card 123621010 "棘刺吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:hand Choose(2)
        discard $selected
        draw 1
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 123221030 《空绝的崇拜者》
**PyAST**
```
card 123221030 "空绝的崇拜者" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=3, evolved_attack=2, evolved_life=2):
    on_play on(self:hand<Card> All where has trait 财宝):
        evolve $self
    on_evolve on(self:board<Follower> other All):
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900214010
            option 2:
                add_to_hand 1 #900214020
            option 3:
                add_to_hand 1 #900214030
            option 4:
                add_to_hand 1 #900214040
```
**真实效果**
进化后 2/2（非标准 +1/+1）。自己回合中，每当自己的其他从者进化时，从黄金短剑、黄金之杯、黄金之靴、黄金首饰中随机将1张加入手牌。
**原文描述**
进化后 2/2：自己的回合中，当自己的其他从者进化时，由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 123421030 《烈绝的崇拜者》
**PyAST**
```
card 123421030 "烈绝的崇拜者" (Follower, clan=龙族, cost=1, atk=1, life=2, rarity=3):
    on_damaged turn=Self max=1 on($self):
        if prop:Life($self) > 0:
            deal 2 damage to opponent:leader
    fanfare:
        if overflow:
            select self:board<Follower> other Choose(1)
            deal 1 damage to $selected
            deal 1 damage to $self
```
**真实效果**
进化后 3/4。自身受到伤害后若仍未被破坏（每回合限1次），给予敌方主战者2点伤害。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123621030 《爱绝的崇拜者》
**PyAST**
```
card 123621030 "爱绝的崇拜者" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +1/+1
    evolve:
        if wrath:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 3/3。进化时，若【狂乱】状态已发动，给予敌方全体从者2点伤害。
**原文描述**
进化后 3/3：进化时 如果狂乱 状态已发动，则会给予敌方的从者全体2点伤害。
**结论**
通过

---

### 123141010 《逆时剑师·阿玛兹》
**PyAST**
```
card 123141010 "逆时剑师·阿玛兹" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward, cannot_destroy]
    turn_end turn=Self:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 20:
            buff $self +3/+3
            destroy opponent:board<Follower> All
        else:
            if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
                buff $self +3/+3
    evolve:
        counter X on $self = count(self:board<Follower> other All where has clan 精灵)
        bounce self:board<Follower> other All where has clan 精灵
        repeat ctr:X times:
            summon 1 #900111010
```
**真实效果**
进化后 4/4。拥有【守护】与【能力无法破坏】。自己回合结束时，若本局离场的精灵从者数达10个以上则获得+3/+3，达20个以上额外破坏敌方全体从者。进化时，使自己的其他精灵从者全部返回手牌，并召唤等量的《妖精》到战场上。
**原文描述**
进化后 4/4：守护 | 无法被能力破坏。 | 自己的回合结束时，如果本次对战中自己已离场的精灵从者数为10个以上，则会获得+3/+3效果。如果为20个以上，则会额外再破坏全部的敌方从者。 | 进化时 使自己的其他精灵从者全部返回手牌中。召唤与「因该能力而离开战场的张数」等量的妖精到战场上。
**结论**
通过

---

### 123131010 《花绽的狐耳族民》
**PyAST**
```
card 123131010 "花绽的狐耳族民" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +0/+2
        if is Evolved($selected):
            evolve $self
    turn_end turn=Self if $self is Evolved:
        fully_restore self:board<Follower> All
```
**真实效果**
进化后 3/5。拥有【守护】。自己的回合结束时，使自己的全体从者生命值回复至上限。
**原文描述**
进化后 3/5：守护 | 自己的回合结束时，使自己的从者全体生命值回复至上限。
**结论**
通过

---

### 123231020 《亚森·罗萍》
**PyAST**
```
card 123231020 "亚森·罗萍" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=3):
    keywords: [ambush]
    fanfare:
        add_to_hand 1 #900214040
        if ctr:rally >= 15 and ctr:ep@opp >= 1:
            counter ep on opponent:leader by -1
            recover_ep 1
    clash if $self is Evolved:
        silence $opposing
        draw 1
```
**真实效果**
进化后 4/3。拥有【潜行】。交战时，使交战的敌方从者失去所有能力（保留当前攻防数值），并抽取1张卡牌。
**原文描述**
进化后 4/3：潜行 | 交战时 使与这个从者交战的敌方从者失去所有能力（攻击力/生命值的效果不受影响）。抽取1张卡片。
**结论**
通过

---

### 123341020 《睿智的神鸟》
**PyAST**
```
card 123341020 "睿智的神鸟" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    accelerate #123341020 (cost=1):
        on_play:
            restore 2 life to self:leader
            draw 1
    fanfare [enhance(3)]:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
        if ctr:pp_at_play >= 3:
            select self:hand Random(1)
            discard $selected
    evolve:
        if ctr:pp >= 1:
            recover_ep 1
```
**真实效果**
进化后 4/4。进化时，若自己剩余PP为1以上，则回复自己1点EP。
**原文描述**
进化后 4/4：进化时 如果自己剩余的PP为1以上，则会回复自己的EP 1点。
**结论**
通过

---

### 123331010 《强欲魔女》
**PyAST**
```
card 123331010 "强欲魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    keywords: [drain]
    fanfare:
        summon 1 #900312010
    evolve:
        grant_ability to self:leader unique="123331010_leader":
            turn_end turn=Self:
                gain_earth_sigil 1
```
**真实效果**
进化后 4/4。拥有【吸血】。进化时，本局对战中给予自己的主战者「自己的回合结束时，使自己战场上的土之印+1」（不可重复叠加）。
**原文描述**
进化后 4/4：吸血 | 进化时 这场对战中，给予自己的主战者「自己的回合结束时，使自己战场上的蓄积 +1」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123441010 《冻雪冰心·菲琳》
**PyAST**
```
card 123441010 "冻雪冰心·菲琳" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        if overflow:
            modify_cost opponent:hand<Card> All by 1 [dur=UntilStartOfOwnTurn]
    evolve:
        select opponent:board<Follower> Choose(1) where is Damaged
        destroy $selected
```
**真实效果**
进化后 3/4。拥有【必杀】。进化时，选择并破坏1个已受到伤害的敌方从者。
**原文描述**
进化后 3/4：必杀 | 进化时 破坏1个已受到伤害的敌方从者。
**结论**
通过

---

### 123531010 《诛魂的猫死神》
**PyAST**
```
card 123531010 "诛魂的猫死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) > 0 and count(opponent:board<Follower> All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            select opponent:board<Follower> Choose(1)
            destroy $selected
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
进化后 4/4。谢幕曲，给予敌方主战者1点伤害，回复自己主战者1点生命值。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123631010 《迦梨》
**PyAST**
```
card 123631010 "迦梨" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=3, evolved_attack=3, evolved_life=2):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve $self
```
**真实效果**
进化后 3/2（非标准 +1/+1），无进化后效果。
**原文描述**
进化后 3/2：(无效果)
**结论**
通过

---

### 123741010 《光璨圣骑士·维尔伯特》
**PyAST**
```
card 123741010 "光璨圣骑士·维尔伯特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 10:
            buff $self +1/+3
            summon 1 #900741030
            destroy opponent:board<Follower> Random(1)
            grant_ability to self:leader:
                turn_end turn=Self:
                    deal count(self:board<Follower> All where has ward) damage to opponent:leader
        else:
            if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
                buff $self +1/+3
                summon 1 #900741030
                destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/4。拥有【守护】。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123841010 《宇宙之翼·洛菈米亚》
**PyAST**
```
card 123841010 "宇宙之翼·洛菈米亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=4):
    keywords: [rush]
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            deal 4 damage to opponent:board<Follower> All
    aura if $self is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后 4/4。进化后获得【疾驰】。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 123831010 《不祥的人偶师》
**PyAST**
```
card 123831010 "不祥的人偶师" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=3):
    on_destroy on(self:board<Follower> other All):
        debuff opponent:board<Follower> Random(1) -1/-1
    fanfare:
        add_to_hand 1 #900811050
    evolve:
        summon 1 #900811280
```
**真实效果**
进化后 3/3。每当自己的其他从者被破坏时，随机给予1个敌方从者-1/-1。进化时，召唤1个《改良型·悬丝傀儡》到战场上。
**原文描述**
进化后 3/3：每当自己的其他从者被破坏时，随机给予1个敌方的从者-1/-1效果。 | 进化时 召唤1个改良型·悬丝傀儡到战场上。
**结论**
通过

---

### 123031010 《亚拉珥》
**PyAST**
```
card 123031010 "亚拉珥" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    last_words:
        select opponent:board<Follower> Random(1)
        if $self is Evolved:
            debuff $selected -0/-3
        else:
            debuff $selected -0/-1
    evolve:
        select self:hand<Follower> Choose(1)
        buff $selected +0/+1
        if ctr:ep > ctr:ep@opp:
            modify_cost $selected by -1
```
**真实效果**
进化后 4/4。拥有【守护】。谢幕曲随机给予1个敌方从者-0/-3。进化时，选择自己手牌中1张从者卡获得+0/+1；若自己剩余EP多于敌方EP，则使其费用-1。
**原文描述**
进化后 4/4：守护 | 谢幕曲 随机给予1个敌方的从者-0/-3效果。 | 进化时 给予1张自己手牌中的从者卡+0/+1效果。如果自己剩余的EP多于敌方的EP，则会使其消费-1。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 123111020 《花束妖精》
**PyAST**
```
card 123111020 "花束妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #900111020
            summon 1 #900111010
    evolve:
        if count(self:board<Follower> other All) > 0 and count(opponent:board<Follower> All) > 0:
            select self:board<Follower> other Choose(1)
            bounce $selected
            select opponent:board<Follower> Choose(1)
            banish $selected
```
**真实效果**
进化后 4/4。进化时，当场上同时存在可指定的自己其他从者与敌方从者时，使1个自己的其他从者返回手牌，并使1个敌方从者消失。
**原文描述**
进化后 4/4：进化时 使1个自己的其他从者返回手牌中。使1个敌方的从者消失。（有2个可指定的从者时才会发动）
**结论**
通过

---

### 123211020 《强袭盗贼》
**PyAST**
```
card 123211020 "强袭盗贼" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    strike:
        add_to_hand 1 #900214020
```
**真实效果**
进化后 5/3。拥有【突进】。攻击时，增加1张《黄金之杯》到手牌中。
**原文描述**
进化后 5/3：与进化前能力相同，
**结论**
通过

---

### 123321010 《扫帚魔女》
**PyAST**
```
card 123321010 "扫帚魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                draw 2
        else:
            pay earth_sigil(1):
                draw 1
    last_words:
        summon 1 #900312010
```
**真实效果**
进化后 4/4。谢幕曲，召唤1个《大地之魔片》到战场上。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123421010 《风之龙人》
**PyAST**
```
card 123421010 "风之龙人" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=2):
    strike:
        restore 2 life to self:leader
    fanfare:
        if prop:Life($self) >= 3:
            grant_keyword storm to $self
```
**真实效果**
进化后 5/3。攻击时，回复自己主战者2点生命值。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123421020 《迷你龙》
**PyAST**
```
card 123421020 "迷你龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            deal 4 damage to self:board<Follower> other All
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 1 damage to self:board<Follower> other All
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 123411010 《侮蔑的隐者》
**PyAST**
```
card 123411010 "侮蔑的隐者" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    on_damaged on($self):
        if prop:Life($self) > 0:
            draw 1
```
**真实效果**
进化后 3/5。拥有【守护】。受到伤害后若仍未被破坏，抽取1张卡牌。
**原文描述**
进化后 3/5：与进化前能力相同，
**结论**
通过

---

### 123611010 《狂欲的隐者》
**PyAST**
```
card 123611010 "狂欲的隐者" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    strike:
        if ctr:wrath >= 7:
            buff $self +2/+2
        else:
            deal 1 damage to self:leader
```
**真实效果**
进化后 4/4。拥有【潜行】。攻击时，若【狂乱】未发动则给予自己主战者1点伤害；若【狂乱】已发动则自身获得+2/+2。
**原文描述**
进化后 4/4：与进化前能力相同，
**结论**
通过

---

### 123711010 《安息的隐者》
**PyAST**
```
card 123711010 "安息的隐者" (Follower, clan=主教, cost=2, atk=1, life=4, rarity=1):
    aura if $self is Evolved:
        grant_keyword ward to $self
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            if $self is Evolved:
                deal 3 damage to opponent:board<Follower> Random(3)
            else:
                deal 1 damage to opponent:board<Follower> Random(1)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```
**真实效果**
进化后 3/6。进化后获得【守护】；自己回合结束时，若自身处于未攻击状态，随机给予3个敌方从者3点伤害。
**原文描述**
进化后 3/6：守护 | 自己的回合结束时，如果这个从者为未攻击状态，则会随机给予3个敌方的从者3点伤害。
**结论**
通过

---

### 123711020 《神殿的治愈师》
**PyAST**
```
card 123711020 "神殿的治愈师" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
            draw 2
        else:
            draw 1
```
**真实效果**
进化后 3/5。拥有【守护】。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123821010 《矮人技师》
**PyAST**
```
card 123821010 "矮人技师" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900821010
            option 2:
                add_to_hand 1 #900821020
    evolve:
        grant_ability to self:leader unique="123821010_leader":
            turn_end turn=Self:
                debuff opponent:board<Follower> All -1/-1
                counter curse_cnt on $self by 1
                if ctr:curse_cnt >= 3:
                    lose_this_ability
```
**真实效果**
进化后 3/5。进化时，给予自己主战者「自己回合结束时，给予敌方全体从者-1/-1，发动3次后失效（不可重复叠加）」。
**原文描述**
进化后 3/5（iyingdi 抓取误作 0/0）：给予自己的主战者「自己的回合结束时，给予敌方的从者全体-1/-1效果」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 123811020 《少女人偶》
**PyAST**
```
card 123811020 "少女人偶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811280
```
**真实效果**
进化后 4/4。谢幕曲，增加1张《改良型·悬丝傀儡》到手牌中。
**原文描述**
进化后 4/4：与进化前能力相同，
**结论**
通过

---

### 123011010 《流浪指挥家》
**PyAST**
```
card 123011010 "流浪指挥家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 4/4。进化时，复刻发动自身入场曲能力（舍弃1张自己手牌并抽取1张卡牌）。
**原文描述**
进化后 4/4：进化时 舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

---

### 123641030 《爱绝狂欲·瓦娜蕾格》
**PyAST**
```
card 123641030 "爱绝狂欲·瓦娜蕾格" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=4):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900641210
        if ctr:wrath >= 7:
            buff $self +2/+2
    last_words:
        if ctr:wrath >= 7:
            spawn 7 #900641220 to Deck
```
**真实效果**
进化后 3/4。拥有【疾驰】。谢幕曲，若【狂乱】状态已发动，将7张《爱绝奸淫·瓦娜蕾格》加入牌堆。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123041020 《涸绝饥饿·吉鲁涅莉婕》
**PyAST**
```
card 123041020 "涸绝饥饿·吉鲁涅莉婕" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4, evolved_attack=2, evolved_life=2):
    turn_start zone=Deck turn=Self if ctr:max_pp >= 10 and prop:MaxLife(opponent:leader) >= 10:
        invoke_self
    keywords: [drain]
    on_enter on($self):
        add_to_hand 1 #900044110
```
**真实效果**
进化后 2/2（非标准 +0/+0）。拥有【吸血】。
**原文描述**
进化后 2/2：瞬念召唤 自己的回合开始时，如果自己与敌方的PP最大值为10，则会将1张此卡片由自己的牌堆召唤到战场上。随后，增加1张涸绝的甘露卡片到手牌中。 | ---------- | 吸血
**结论**
通过

---

### 123121030 《绝命的崇拜者》
**PyAST**
```
card 123121030 "绝命的崇拜者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    on_stats_modified on(opponent:board<Follower> All):
        draw 1
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    evolve:
        select opponent:board<Follower> Choose(1)
        debuff $selected -4/-0
```
**真实效果**
进化后 4/4。每当敌方从者攻防被修正时抽取1张卡牌。进化时，选择1个敌方从者给予-4/-0。
**原文描述**
进化后 4/4：当「敌方从者的攻击力或生命值获得-效果」能力发动时，抽取1张卡片。 | 进化时 给予1个敌方的从者-4/-0效果。
**结论**
通过

---

### 123721030 《绝望的崇拜者》
**PyAST**
```
card 123721030 "绝望的崇拜者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3, evolved_attack=2, evolved_life=2):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后 2/2（非标准 +0/+0）。自己回合结束时若自身未攻击，给予自己主战者「使下一次受到的伤害转变为0」。进化时，选择并破坏1个敌方从者。
**原文描述**
进化后 2/2：自己的回合结束时，如果这个从者为未攻击状态，则会给予自己的主战者「使下一次受到的伤害转变为0」效果。 | 进化时 破坏1个敌方的从者。
**结论**
通过

---

### 123821030 《奏绝的崇拜者》
**PyAST**
```
card 123821030 "奏绝的崇拜者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 复仇者
        spawn_copy 1 of $selected to Hand
        destroy $selected
        select self:board<Amulet> Choose(1) where has clan 复仇者
        spawn_copy 1 of $selected to Hand
        destroy $selected
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 123241010 《失落武士·景光》
**PyAST**
```
card 123241010 "失落武士·景光" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=4, evolved_attack=2, evolved_life=2):
    on_enter on($self):
        if ctr:rally >= 10:
            evolve $self
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #123241010
                lose_this_ability
    aura if $self is Evolved:
        grant_keyword storm to $self
    strike if $self is Evolved:
        if ctr:evolve_count >= 7:
            deal 4 damage to opponent:leader
            deal 4 damage to opponent:board<Follower> All
        elif ctr:evolve_count >= 5:
            deal 2 damage to opponent:leader
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 2/2（非标准 +0/+0）。进化后获得【疾驰】；攻击时，若本局自己从者进化次数达5次以上则给予敌方主战者与全体敌方从者2点伤害，达7次以上则改为4点伤害。谢幕曲保留进化前效果。
**原文描述**
进化后 2/2：疾驰 | 攻击时 如果「这场对战中，自己的从者进化的次数」为5次以上，则会给予敌方的主战者与敌方的从者全体2点伤害。如果为7次以上，则会由原本的2点伤害转变为4点伤害。
**结论**
通过

---

### 123331020 《酸蚀巨像》
**PyAST**
```
card 123331020 "酸蚀巨像" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:earth_sigil >= 3:
            pay earth_sigil(3):
                deal 6 damage to opponent:leader
        else:
            if ctr:earth_sigil >= 2:
                pay earth_sigil(2):
                    deal 4 damage to opponent:leader
            else:
                pay earth_sigil(1):
                    deal 2 damage to opponent:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        summon 1 #900312010
```
**真实效果**
进化后 5/5。进化时，选择1个敌方从者造成4点伤害，并召唤1个《大地之魔片》到战场上。
**原文描述**
进化后 5/5：进化时 给予1个敌方的从者4点伤害。召唤1个大地之魔片到战场上。
**结论**
通过

---

### 123641010 《血艳领主·夕月》
**PyAST**
```
card 123641010 "血艳领主·夕月" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if ctr:evolve_count >= 5:
            destroy opponent:board<Follower> Random(2)
            draw 2
        else:
            if ctr:evolve_count >= 3:
                destroy opponent:board<Follower> Random(1)
                draw 1
    evolve:
        summon 1 #123641010
        grant_ability to $created:
            turn_end turn=Self:
                banish $self
        evolve $created
```
**真实效果**
进化后 4/5。进化时，召唤1个《血艳领主·夕月》到战场上，赋予其「自己回合结束时消失」，并使其进化。
**原文描述**
进化后 4/5：进化后 4 5 | 进化时 召唤1个血艳领主·夕月到战场上。给予该从者「自己的回合结束时，使这个从者消失」效果，并使其进化。
**结论**
通过

---

### 123111030 《辉角兽》
**PyAST**
```
card 123111030 "辉角兽" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    last_words:
        add_to_hand 1 #112114010
```
**真实效果**
进化后 5/5。谢幕曲，增加1张《大自然的导引》到手牌中。
**原文描述**
进化后 5/5：与进化前能力相同，
**结论**
通过

---

### 123211010 《强夺的隐者》
**PyAST**
```
card 123211010 "强夺的隐者" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 7:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900214010
                option 2:
                    add_to_hand 1 #900214020
                option 3:
                    add_to_hand 1 #900214030
                option 4:
                    add_to_hand 1 #900214040
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900214010
                option 2:
                    add_to_hand 1 #900214020
                option 3:
                    add_to_hand 1 #900214030
                option 4:
                    add_to_hand 1 #900214040
            counter pp by 2
        else:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900214010
                option 2:
                    add_to_hand 1 #900214020
                option 3:
                    add_to_hand 1 #900214030
                option 4:
                    add_to_hand 1 #900214040
            counter pp by 1
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 123411020 《新手龙骑士》
**PyAST**
```
card 123411020 "新手龙骑士" (Follower, clan=龙族, cost=3, atk=1, life=3, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900411010
        else:
            summon 1 #900411030
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 123511010 《沉默的隐者》
**PyAST**
```
card 123511010 "沉默的隐者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    on_attack turn=Opponent on(opponent:board<Follower> All where (has storm or has rush)):
        debuff $trigger -2/-0
    fanfare [enhance(6)]:
        buff $self +2/+2
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 5/5。敌方回合中，每当拥有【疾驰】或【突进】的敌方从者攻击时，给予该从者-2/-0。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123721010 《熟练的翼战士》
**PyAST**
```
card 123721010 "熟练的翼战士" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    keywords: [ward]
    last_words:
        draw 1
    evolve:
        summon 1 #116711020
        grant_keyword ward to $created
```
**真实效果**
进化后 4/4。拥有【守护】；谢幕曲抽取1张卡牌。进化时，召唤1个《扬旗翼族》到战场上，并给予其【守护】。
**原文描述**
进化后 4/4：守护 | 谢幕曲 抽取1张卡片。 | 进化时 召唤1个扬旗翼族到战场上。给予该从者守护 效果。
**结论**
通过

---

### 123141030 《绝命不弑·艾兹迪亚》
**PyAST**
```
card 123141030 "绝命不弑·艾兹迪亚" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900144110
        grant_ability to self:leader:
            turn_start turn=Opponent:
                destroy opponent:board<Follower> Random(1) where prop:Attack <= 0
    evolve:
        grant_ability to self:leader unique="123141030_leader":
            turn_end turn=Self:
                debuff opponent:board<Follower> Random(1) where prop:Attack >= 1 -6/-0
                counter debuff_cnt on $self by 1
                if ctr:debuff_cnt >= 3:
                    lose_this_ability
```
**真实效果**
进化后 5/5。进化时，给予自己主战者「自己回合结束时，随机给予1个攻击力为1以上的敌方从者-6/-0，发动3次后失效（不可重复叠加）」。
**原文描述**
进化后 5/5：进化时 给予自己的主战者「自己的回合结束时，随机给予1个攻击力为1以上的敌方从者-6/-0效果」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 123241020 《空绝篡夺·欧克托莉斯》
**PyAST**
```
card 123241020 "空绝篡夺·欧克托莉斯" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        steal_last_words from $selected
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900214010
            option 2:
                add_to_hand 1 #900214020
            option 3:
                add_to_hand 1 #900214030
            option 4:
                add_to_hand 1 #900214040
        if ctr:rally >= 8:
            grant_keyword free_evolve to $self
```
**真实效果**
进化后 5/5。缺少进化时增加1张《空绝的残光》到手牌中的效果。
**原文描述**
进化后 5/5：进化时 增加1张空绝的残光卡片到手牌中。
**结论**
错误（引擎缺口）：进化时增加到手牌的衍生物「空绝的残光」尚未收录于 sv1-oos 或其他 sv1 卡包中。

---

### 123541030 《绝叫沉默·鲁鲁纳伊》
**PyAST**
```
card 123541030 "绝叫沉默·鲁鲁纳伊" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=4):
    keywords: [rush]
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==123541030)
        buff $self +ctr:X/+0
        if ctr:X >= 10:
            deal 3 damage to opponent:leader
            banish opponent:board<Follower> Random(1)
            banish $self
    last_words:
        add_to_hand 1 #900544100
```
**真实效果**
进化后 4/3。拥有【突进】；谢幕曲增加1张《绝叫的扩散》到手牌中。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123321030 《绝尽的崇拜者》
**PyAST**
```
card 123321030 "绝尽的崇拜者" (Follower, clan=巫师, cost=3, atk=0, life=2, rarity=3):
    keywords: [rush]
    on_play on(self:leader):
        buff $self +1/+1
```
**真实效果**
进化后 2/4。拥有【突进】。每当自己使用卡牌时，获得+1/+1。
**原文描述**
进化后 2/4：与进化前能力相同。
**结论**
通过

---

### 123141020 《冻土女王·皮雅希》
**PyAST**
```
card 123141020 "冻土女王·皮雅希" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        deal 2 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            recover_ep 1
            counter pp by 4
```
**真实效果**
进化后 5/5。自己回合中，每当自己的从者进化时，给予敌方全体从者2点伤害并给予敌方主战者1点伤害。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123741020 《贝勒罗芬》
**PyAST**
```
card 123741020 "贝勒罗芬" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    turn_end turn=Self:
        if $self is Evolved:
            restore 2 life to self:leader
            restore 2 life to self:board<Follower> All
        else:
            restore 1 life to self:leader
            restore 1 life to self:board<Follower> All
    evolve:
        grant_ability to self:leader unique="123741020_leader":
            on_healed turn=Self max=10 on(self:board<Follower> +leader All):
                deal 1 damage to opponent:leader
                deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后 6/5。自己回合结束时，回复自己主战者与全体友方从者2点生命值。进化时，本局对战中给予自己主战者「自己回合中每当回复自己主战者或从者生命值时（每回合限10次），给予敌方主战者与全体敌方从者1点伤害（不可重复叠加）」。
**原文描述**
进化后 6/5：自己的回合结束时，回复自己的主战者与自己的从者全体2点生命值。 | 进化时 这场对战中，给予自己的主战者「自己的回合中，每当发动「回复自己的主战者或自己的从者（或是两者同时）」能力时，给予敌方的主战者与敌方的从者全体1点伤害。1回合内的上限为10次」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123831020 《喷射炮手》
**PyAST**
```
card 123831020 "喷射炮手" (Follower, clan=复仇者, cost=4, atk=2, life=4, rarity=3):
    keywords: [storm]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            grant_keyword max_attacks_per_turn(3) to $self
        else:
            if ctr:pp_at_play >= 6:
                grant_keyword max_attacks_per_turn(2) to $self
    strike if $self is Evolved:
        summon 1 #900811010
```
**真实效果**
进化后 4/6。拥有【疾驰】。攻击时，召唤1个《古老的创造物》到战场上。
**原文描述**
进化后 4/6：疾驰 | 攻击时 召唤1个古老的创造物到战场上。
**结论**
通过

---

### 123121020 《邪弓精灵》
**PyAST**
```
card 123121020 "邪弓精灵" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) -> $t
        if count(self:deck<Card> All) >= 20:
            deal 6 damage to $t
            draw 3
        else:
            deal 2 damage to $t
            draw 1
```
**真实效果**
进化后 4/6，无进化后效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 123321020 《卷轴魔法师》
**PyAST**
```
card 123321020 "卷轴魔法师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:deck<Card> All) <= 20:
            add_to_hand 2 #900311080
            pay earth_sigil(1):
                summon 1 #900312010
                summon 2 #900312010
        else:
            add_to_hand 1 #900311080
            summon 1 #900312010
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 123411030 《深海触手》
**PyAST**
```
card 123411030 "深海触手" (Follower, clan=龙族, cost=4, atk=3, life=5, rarity=1):
    fanfare:
        if overflow:
            evolve $self
```
**真实效果**
进化后 5/7，无进化后效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 123521010 《虚空之船》
**PyAST**
```
card 123521010 "虚空之船" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    keywords: [free_evolve]
    evolve:
        summon 1 #900541070
```
**真实效果**
进化后 5/5。拥有【不消费EP即可进化】。进化时，召唤1个《被藏匿的财宝》到战场上。
**原文描述**
进化后 5/5：进化时 召唤1个被藏匿的财宝到战场上。
**结论**
通过

---

### 123621020 《邪恶黑狮》
**PyAST**
```
card 123621020 "邪恶黑狮" (Follower, clan=吸血鬼, cost=4, atk=2, life=3, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 4/5。进化时，复刻发动自身入场曲能力（给予自己主战者1点伤害，选择1个敌方从者造成3点伤害）。
**原文描述**
进化后 4/5：进化时 给予自己的主战者1点伤害。给予1个敌方的从者3点伤害。
**结论**
通过

---

### 123711030 《医官鸟》
**PyAST**
```
card 123711030 "医官鸟" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    crystallize #123711030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #123711030
    keywords: [rush]
    on_healed turn=Self on(self:leader):
        grant_keyword storm to $self
```
**真实效果**
进化后 5/5。拥有【突进】；自己回合中回复生命值时获得【疾驰】。
**原文描述**
进化后 5/5：与进化前能力相同，
**结论**
通过

---

### 123821020 《光炮鸟》
**PyAST**
```
card 123821020 "光炮鸟" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 123811030 《机械分析器》
**PyAST**
```
card 123811030 "机械分析器" (Follower, clan=复仇者, cost=4, atk=4, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
    last_words:
        draw 2
```
**真实效果**
进化后 6/4。谢幕曲，抽取2张卡牌。
**原文描述**
进化后 6/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123741030 《绝望安息·玛文》
**PyAST**
```
card 123741030 "绝望安息·玛文" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=4):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            counter X on $self = count(self:board<Follower> other All)
            destroy self:board<Follower> other All
            if ctr:X >= 4:
                add_to_hand 1 #900744050
```
**真实效果**
进化后 6/6。自己回合结束时若自身处于未攻击状态，破坏全部其他从者；若破坏了4个以上，增加1张《绝望的奔流》到手牌中。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 123841030 《奏绝破坏·里榭娜》
**PyAST**
```
card 123841030 "奏绝破坏·里榭娜" (Follower, clan=复仇者, cost=4, atk=2, life=4, rarity=4):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            add_to_hand 1 #900841310
            add_to_hand 1 #900841320
            add_to_hand 1 #900841330
        else:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900841310
                option 2:
                    add_to_hand 1 #900841320
                option 3:
                    add_to_hand 1 #900841330
    keywords: [cannot_destroy]
    evolve:
        reanimate(0)
        reanimate(1)
        reanimate(2)
```
**真实效果**
进化后 4/6。拥有【能力无法破坏】。进化时，依次发动【亡者召还】0、【亡者召还】1、【亡者召还】2。
**原文描述**
进化后 4/6：进化时 亡者召还 0、亡者召还 1、亡者召还 2 | 无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者）
**结论**
通过

---

### 123341010 《五行宗师·久苑》
**PyAST**
```
card 123341010 "五行宗师·久苑" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        if ctr:spellboost >= 15:
            counter pp by 4
            summon 1 #900341030
            summon 1 #900312010
        else:
            if ctr:spellboost >= 10:
                counter pp by 4
                summon 1 #900311100
                summon 1 #900312010
            else:
                if ctr:spellboost >= 5:
                    counter pp by 2
                    summon 1 #900311100
                    summon 1 #900311090
    evolve:
        grant_keyword rush to self:board<Follower> All where (base_card_id==900311100 or base_card_id==900311090 or base_card_id==900311120 or base_card_id==900341030)
```
**真实效果**
进化后 6/6。进化时，给予全部自己的《式神·小纸人》、《式神·暴鬼》、《式神·天后》、《式神·贵人》【突进】效果。
**原文描述**
进化后 6/6：进化时 给予全部自己的式神·小纸人、式神·暴鬼、式神·天后、式神·贵人 突进 效果。
**结论**
通过

---

### 123541010 《惊骇盛宴·吟雪》
**PyAST**
```
card 123541010 "惊骇盛宴·吟雪" (Follower, clan=死灵术士, cost=5, atk=1, life=3, rarity=4, evolved_attack=1, evolved_life=9):
    keywords: [cannot_evolve_with_ep]
    on_attack on(self:board<Follower> All where base_card_id==900511040):
        buff $trigger +2/+0
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            destroy self:board<Follower> other All
            evolve $self
        else:
            if ctr:shadow >= 9:
                pay shadow(9):
                    repeat 4 times:
                        summon 1 #900511040
            else:
                summon 2 #900511040
    aura if $self is Evolved:
        grant_keyword storm to $self
        grant_keyword ward to $self
        grant_keyword drain to $self
        grant_keyword ignore_guard to $self
    last_words if $self is Evolved:
        summon 4 #900511040
```
**真实效果**
进化后 1/9（非标准 +0/+6）。进化后获得【疾驰】、【守护】、【吸血】与【无视守护攻击】；谢幕曲召唤4只《一尾狐》到战场上。
**原文描述**
进化后 1/9：疾驰 | 守护 | 吸血 | 可无视守护 效果进行攻击。 | 谢幕曲 召唤4只一尾狐到战场上。
**结论**
通过

---

### 123731020 《独角兽战士》
**PyAST**
```
card 123731020 "独角兽战士" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=3):
    on_healed turn=Self max=10 on(self:leader):
        buff self:board<Follower> All +1/+1
        grant_keyword rush to self:board<Follower> All
    fanfare:
        add_to_hand 1 #900721040
        set_cost self:hand<Card> All where base_card_id==900711390 to 1
```
**真实效果**
进化后 6/7。自己回合中回复生命值时（每回合限10次），给予自己全体从者+1/+1与【突进】。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123121010 《翠玉野狐》
**PyAST**
```
card 123121010 "翠玉野狐" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        counter pp by 4
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 123111010 《不弑的隐者》
**PyAST**
```
card 123111010 "不弑的隐者" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -5/-0
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
进化后 5/7。拥有【守护】。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123221010 《驭剑战将》
**PyAST**
```
card 123221010 "驭剑战将" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900211030):
        modes Random(pick=1):
            option 1:
                buff $trigger +1/+1
            option 2:
                grant_keyword ward to $trigger
    fanfare:
        repeat 4 times:
            summon 1 #900211010
```
**真实效果**
进化后 6/6。每当《骑士》进入自己战场时，随机给予其+1/+1或【守护】。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123311010 《真实的隐者》
**PyAST**
```
card 123311010 "真实的隐者" (Follower, clan=巫师, cost=5, atk=1, life=1, rarity=1):
    fanfare:
        draw 2
        counter pp by 3
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 123311020 《冰结魔兽》
**PyAST**
```
card 123311020 "冰结魔兽" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=1):
    accelerate #123311020 (cost=1):
        on_play:
            pay earth_sigil(1):
                summon 1 #900311030
    fanfare:
        pay earth_sigil(1):
            summon 2 #900311030
            grant_keyword rush to self:board<Follower> All where base_card_id==900311030
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 123511020 《冥府召唤者》
**PyAST**
```
card 123511020 "冥府召唤者" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=1):
    accelerate #123511020 (cost=2):
        on_play:
            summon 2 #900511010
    fanfare:
        summon 1 #107511030
        summon 1 #900511060
```
**真实效果**
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 123611030 《偏执恶魔》
**PyAST**
```
card 123611030 "偏执恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=3, rarity=1):
    crystallize #123611030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #123611030
    keywords: [rush]
    fanfare:
        deal 2 damage to opponent:leader
        restore 2 life to self:leader
```
**真实效果**
进化后 7/5。拥有【突进】。
**原文描述**
进化后 7/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123811010 《破坏的隐者》
**PyAST**
```
card 123811010 "破坏的隐者" (Follower, clan=复仇者, cost=5, atk=5, life=5, rarity=1):
    keywords: [cannot_destroy]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            destroy self:board<Follower> Random(2)
            destroy opponent:board<Follower> Random(2)
        else:
            destroy self:board<Follower> Random(1)
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后 7/7。拥有【能力无法破坏】。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123021010 《天空使者》
**PyAST**
```
card 123021010 "天空使者" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=2, evolved_attack=3, evolved_life=4):
    keywords: [not_be_attacked]
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后 3/4（非标准 +0/+0）。拥有【无法被攻击】。进化时，选择并破坏1个敌方从者。
**原文描述**
进化后 3/4：无法被攻击。 | 进化时 破坏1个敌方的从者。
**结论**
通过

---

### 123441030 《烈绝侮蔑·嘉鲁蜜儿》
**PyAST**
```
card 123441030 "烈绝侮蔑·嘉鲁蜜儿" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4, evolved_attack=5, evolved_life=5):
    fanfare:
        add_to_hand 1 #110434010
        if ctr:max_pp >= 10:
            add_to_hand 1 #900444050
    evolve:
        grant_ability to self:leader unique="123441030_leader":
            on_damaged turn=Self max=1 on(self:board<Follower> All):
                if prop:Life($trigger) > 0:
                    add_to_hand 1 #900444050
```
**真实效果**
进化后 5/5（非标准 +0/+0）。进化时，本局对战中给予自己主战者「自己回合中，若自己的从者受到伤害后仍未被破坏（每回合限1次），增加1张《烈绝的灭牙》到手牌中（不可重复叠加）」。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「如果自己的从者受到伤害后仍未被破坏，则会增加1张烈绝的灭牙卡片到手牌中，此效果每个自己的回合仅限发动1次」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123441020 《繁荣的宝石龙》
**PyAST**
```
card 123441020 "繁荣的宝石龙" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        grant_ability to self:leader:
            on_play turn=Self max=1 on(self:hand<Card> All):
                if ctr:max_pp >= 10:
                    counter pp by 2
```
**真实效果**
进化后 7/7。拥有【守护】。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123541020 《混沌的死物》
**PyAST**
```
card 123541020 "混沌的死物" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=4):
    accelerate #123541020 (cost=1):
        on_play:
            summon 1 #123541020
            destroy self:board<Follower> All where base_card_id==123541020
    keywords: [rush, ward]
    fanfare:
        summon 1 #123541020
    last_words:
        modes Random(pick=1):
            option 1:
                recover_ep 1
            option 2:
                draw 2
            option 3:
                deal 3 damage to opponent:leader
            option 4:
                restore 4 life to self:leader
            option 5:
                deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 7/7。拥有【突进】与【守护】。谢幕曲从「回复1点EP」「抽2张牌」「对敌方主战者造成3点伤害」「回复自己主战者4点生命」「随机对1个敌方从者造成5点伤害」中随机发动1项。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123641020 《永远的惨痛》
**PyAST**
```
card 123641020 "永远的惨痛" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    keywords: [storm, bane, ward]
    strike:
        grant_ability to self:leader [dur=UntilStartOfOwnTurn]:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
进化后 8/8。拥有【疾驰】、【必杀】与【守护】。攻击时，直到下个自己回合开始为止，给予自己主战者「受到的伤害上限为3」。
**原文描述**
进化后 8/8：与进化前能力相同，
**结论**
通过

---

### 123221020 《战乱勇士》
**PyAST**
```
card 123221020 "战乱勇士" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 123611020 《怪腕魔剑士》
**PyAST**
```
card 123611020 "怪腕魔剑士" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=1):
    keywords: [rush]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 8/8。拥有【突进】。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123041010 《绝大唯我·马塞班恩》
**PyAST**
```
card 123041010 "绝大唯我·马塞班恩" (Follower, clan=中立, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        banish self:deck<Card> duplicates All
        if count(self:deck<Card> All) >= 20:
            grant_ability to self:leader:
                turn_end turn=Self:
                    if count(self:board<Follower> All where prop:Cost <= 6) > 0:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    if count(self:board<Follower> All where prop:Cost >= 6) > 0:
                        deal 3 damage to opponent:leader
```
**真实效果**
进化后 7/7。缺少进化时增加1张《绝大的证明》到手牌中的效果。
**原文描述**
进化后 7/7：进化时 增加1张绝大的证明卡片到手牌中。
**结论**
错误（引擎缺口）：进化时增加到手牌的衍生物「绝大的证明」尚未收录于 sv1-oos 或其他 sv1 卡包中。

---

### 123521030 《绝叫的崇拜者》
**PyAST**
```
card 123521030 "绝叫的崇拜者" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=3):
    accelerate #123521030 (cost=2):
        on_play:
            reanimate(3)
    fanfare:
        reanimate(3)
        reanimate(3)
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 123231010 《阔刃熟习者》
**PyAST**
```
card 123231010 "阔刃熟习者" (Follower, clan=皇家护卫, cost=7, atk=4, life=4, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [storm]
    evolve:
        grant_keyword rush to self:board<Follower> All where has trait 士兵
        grant_keyword ward to self:board<Follower> All where has trait 士兵
```
**真实效果**
进化后 6/6。拥有【疾驰】。进化时，给予全部自己的士兵从者【突进】与【守护】效果。
**原文描述**
进化后 6/6：疾驰 | 进化时 给予全部自己的士兵从者突进 与守护 效果。
**结论**
通过

---

### 123431010 《惩治的人鱼》
**PyAST**
```
card 123431010 "惩治的人鱼" (Follower, clan=龙族, cost=7, atk=3, life=3, rarity=3):
    accelerate #123431010 (cost=4):
        on_play:
            buff self:deck<Follower> All where has clan 龙 +0/+1
            summon 2 #900411040
    fanfare:
        if prop:Life($self) >= 5:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 龙 and prop:Cost == 4)
            invoke_ability OnPlay on $created
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 龙 and prop:Cost == 2)
            invoke_ability OnPlay on $created
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 123031020 《荒天雷神》
**PyAST**
```
card 123031020 "荒天雷神" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=3):
    crystallize #123031020 (cost=1):
        countdown(1)
        last_words:
            draw 1
    accelerate #123031020 (cost=3):
        on_play:
            select opponent:board<Amulet> Choose(1)
            destroy $selected
    keywords: [storm, ward]
```
**真实效果**
进化后 7/7。拥有【疾驰】与【守护】。
**原文描述**
进化后 7/7：与进化前能力相同，
**结论**
通过

---

### 123011020 《山之巨人》
**PyAST**
```
card 123011020 "山之巨人" (Follower, clan=中立, cost=7, atk=7, life=7, rarity=1, evolved_attack=11, evolved_life=11):
    keywords: [ward]
    fanfare:
        if prop:Life(self:leader) <= 10:
            evolve $self
```
**真实效果**
进化后 11/11（非标准 +4/+4）。拥有【守护】。
**原文描述**
进化后 11/11：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123731010 《受诅咒的双翼·希萝》
**PyAST**
```
card 123731010 "受诅咒的双翼·希萝" (Follower, clan=主教, cost=8, atk=4, life=5, rarity=3):
    on_destroy turn=Self on(self:board<Follower> All where has ward):
        reduce_cost $self by 1
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Follower> All where has ward)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**
进化后 6/7。拥有【守护】。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123511030 《坎卜斯》
**PyAST**
```
card 123511030 "坎卜斯" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=1):
    accelerate #123511030 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            draw 1
            deal 1 damage to opponent:leader
            gain_shadows 2
    fanfare:
        pass
    last_words:
        destroy opponent:board<Follower> Random(1)
        draw 1
        deal 1 damage to opponent:leader
        gain_shadows 2
```
**真实效果**
进化后 6/6。谢幕曲随机破坏1个敌方从者，抽取1张卡牌，给予敌方主战者1点伤害，并使自己墓场+2。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123721020 《破冰的圣兽》
**PyAST**
```
card 123721020 "破冰的圣兽" (Follower, clan=主教, cost=8, atk=5, life=8, rarity=2):
    accelerate #123721020 (cost=1):
        on_play:
            restore 3 life to self:leader
    keywords: [rush, ward]
    strike:
        restore 3 life to self:leader
        restore 3 life to self:board<Follower> All
    fanfare:
        summon 1 #123721020
```
**真实效果**
进化后 7/10。拥有【突进】与【守护】。攻击时，回复自己主战者与全体友方从者3点生命值。
**原文描述**
进化后 7/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123131020 《螺旋角巨象》
**PyAST**
```
card 123131020 "螺旋角巨象" (Follower, clan=精灵, cost=9, atk=6, life=7, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    turn_end turn=Self:
        deal count(any:cemetery<Follower> history=DestroyedThisTurn All) damage to opponent:leader
    fanfare:
        deal 6 damage to self:board<Follower> other All
        deal 6 damage to opponent:board<Follower> All
```
**真实效果**
进化后 8/9。自己回合结束时，给予敌方主战者本回合已被破坏从者数等量的伤害。
**原文描述**
进化后 8/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123431020 《龙威佣兵》
**PyAST**
```
card 123431020 "龙威佣兵" (Follower, clan=龙族, cost=9, atk=6, life=8, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900441230
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900441240
```
**真实效果**
进化后 8/10。拥有【守护】。
**原文描述**
进化后 8/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 123531020 《食魂者》
**PyAST**
```
card 123531020 "食魂者" (Follower, clan=死灵术士, cost=9, atk=6, life=6, rarity=3):
    crystallize #123531020 (cost=2):
        countdown(8)
        on_necromancy turn=Self on(self:leader):
            advance_countdown $self by 1
        turn_end turn=Self:
            gain_shadows 1
        last_words:
            summon 1 #123531020
    on_enter on($self):
        destroy opponent:board<Follower> Random(2)
    keywords: [bane]
    on_destroy turn=Self max=10 on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
进化后 8/8。拥有【必杀】。每当敌方从者被破坏时（每回合限10次），给予敌方主战者1点伤害，回复自己主战者1点生命值。
**原文描述**
进化后 8/8：与进化前能力相同，
**结论**
通过

---

### 123341030 《绝尽真实·莱欧》
**PyAST**
```
card 123341030 "绝尽真实·莱欧" (Follower, clan=巫师, cost=9, atk=9, life=9, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        reveal $self
        add_to_hand 1 #900344140
    fanfare:
        set_cost self:deck<Card> All to 1
    evolve:
        deal 9 damage to opponent:board<Follower> All
```
**真实效果**
进化后 11/11。进化时，给予敌方全体从者9点伤害。
**原文描述**
进化后 11/11：进化时 给予敌方的从者全体9点伤害。
**结论**
通过

---

### 123631020 《沉醉的大恶魔》
**PyAST**
```
card 123631020 "沉醉的大恶魔" (Follower, clan=吸血鬼, cost=10, atk=7, life=7, rarity=3):
    accelerate #123631020 (cost=1):
        on_play:
            spawn 1 #123631020 to Deck
            draw 1
    accelerate #123631020 (cost=4):
        on_play:
            counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 123631020)
            if ctr:X >= 2:
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
            else:
                deal 4 damage to opponent:board<Follower> Random(1)
    accelerate #123631020 (cost=7):
        on_play:
            restore 7 life to self:leader
            counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 123631020)
            if ctr:X >= 4:
                summon 2 #123631020
    keywords: [storm]
```
**真实效果**
进化后 9/9。拥有【疾驰】。
**原文描述**
进化后 9/9：与进化前能力相同，
**结论**
通过
