# SLC-星神传说 全量检查报告

### 106011010 《倪克斯》

**PyAST**
```
card 106011010 "倪克斯" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
```

**真实效果**
入场曲：选择1个其他己方随从，使其获得「无法被能力指定」（untouchable）。

**原文描述**
入场曲 给予1个自己的其他随从「敌方的能力无法指定此卡片」效果。

**结论**
通过

---

### 106011020 《满月先生》

**PyAST**
```
card 106011020 "满月先生" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        set_stats $selected to 1/_
```

**真实效果**
入场曲：随机选择1个攻击力最高的敌方随从，使其攻击力变为1（生命值不变）。

**原文描述**
入场曲 使1个攻击力最高的敌方随从其攻击力转变为1。（如果攻击力最高的随从为复数时，则会在其中随机选择）

**结论**
通过

---

### 106011030 《暴躁猛玛象》

**PyAST**
```
card 106011030 "暴躁猛玛象" (Follower, clan=中立, cost=8, atk=7, life=8, rarity=1):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106013010 《天之河》

**PyAST**
```
card 106013010 "天之河" (Amulet, clan=中立, cost=3, rarity=1):
    countdown(1)
    fanfare [enhance(5)]:
        draw 1
        if ctr:pp_at_play >= 5:
            delay_countdown $self by 3
    turn_end turn=Self:
        draw 1
```

**真实效果**
倒数1。入场曲（爆能强化5）：抽1张牌；若使用时PP>=5，使自身倒数+3。己方回合结束时：抽1张牌。

**原文描述**
倒数 1 自己的回合结束时，抽取1张卡片。 入场曲 抽取1张卡片。 爆能强化 5； 增加3回合倒数 。

**结论**
通过

---

### 106021010 《堕天使·伊芙莉西亚》

**PyAST**
```
card 106021010 "堕天使·伊芙莉西亚" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        deal 1 damage to opponent:leader
```

**真实效果**
入场曲：对敌方主战者造成1点伤害。

**原文描述**
入场曲 给予敌方的主战者1点伤害。

**结论**
通过

---

### 106021020 《纯真的歌唱者》

**PyAST**
```
card 106021020 "纯真的歌唱者" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
    last_words:
        draw 1
```

**真实效果**
入场曲：抽1张牌。谢幕曲：抽1张牌。

**原文描述**
入场曲 谢幕曲 抽取1张卡片。

**结论**
通过

---

### 106021030 《癸干忒斯》

**PyAST**
```
card 106021030 "癸干忒斯" (Follower, clan=中立, cost=7, atk=7, life=5, rarity=2):
    clash:
        damage_modifier TakenCap amount=3 mask=All reduce on $self [dur=UntilEndOfOpponentTurn]
```

**真实效果**
交战时：使自身获得「受到的所有伤害上限为3」（持续至敌方回合结束）。

**原文描述**
交战时 到敌方的回合结束为止，这个随从受到的伤害如果为4以上，则会转变为3。

**结论**
通过

---

### 106024010 《神秘的戒指》

**PyAST**
```
card 106024010 "神秘的戒指" (Spell, clan=中立, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        banish $selected
        spawn_copy 1 of $selected to Deck
        draw 1
```

**真实效果**
使用时：选择1张己方手牌使其消失，将1张该牌的复制加入己方牌堆，抽1张牌。

**原文描述**
使1张自己的手牌消失。 将1张与消失的卡片同名的卡片加入到牌堆中。 抽取1张卡片。

**结论**
通过

---

### 106031020 《芙琳蒂》

**PyAST**
```
card 106031020 "芙琳蒂" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_ability to $self:
                turn_end turn=Self:
                    repeat 2 times:
                        deal 2 damage to opponent:board<Follower> Random(1)
                        deal 2 damage to opponent:leader
```

**真实效果**
入场曲（爆能强化7）：若使用时PP>=7，使自身获得「己方回合结束时：重复2次（对随机1个敌方随从造成2点伤害，并对敌方主战者造成2点伤害）」。

**原文描述**
入场曲 爆能强化 7； 获得「自己的回合结束时，随机给予敌方的主战者或1个敌方的随从2点伤害。此行动将进行2次」效果。

**结论**
错误：PyAST 对随机1个敌方随从和敌方主战者各造成2点伤害（共4点），原文为「随机给予敌方的主战者或1个敌方的随从2点伤害」

---

### 106031030 《麒麟》

**PyAST**
```
card 106031030 "麒麟" (Follower, clan=中立, cost=5, atk=0, life=5, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        buff $self +2/+0
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to $opposing
```

**真实效果**
守护。己方回合结束时：使自身+2/+0。攻击时：若未攻击敌方主战者，对交战的敌方随从造成等同于自身攻击力的伤害。

**原文描述**
守护  自己的回合结束时，获得+2/+0效果。 攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。

**结论**
通过

---

### 106033010 《天国的阶梯》

**PyAST**
```
card 106033010 "天国的阶梯" (Amulet, clan=中立, cost=1, rarity=3):
    countdown(7)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            advance_countdown $self by 7
    on_destroy on(self:board<Follower> All):
        advance_countdown $self by 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Follower> Random(3)
```

**真实效果**
倒数7。入场曲（爆能强化5）：若使用时PP>=5，使自身倒数-7。每当己方随从被破坏时：使自身倒数-1。谢幕曲：使己方主战者获得「己方回合开始时：从己方牌堆随机检索3张随从牌」。

**原文描述**
倒数 7  每当自己的随从被破坏时，这个护符减少1回合倒数 。 谢幕曲 下个自己的回合开始时，随机将3张随从卡，由自己的牌堆抽取到手牌中。 入场曲 爆能强化 5； 减少7回合倒数 。

**结论**
错误：PyAST 给主战者赋予了永久回合开始检索3随从的能力，原文为「下个自己的回合开始时」（仅限1次）

---

### 106041010 《洛基》

**PyAST**
```
card 106041010 "洛基" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        grant_keyword double_fanfare_once to self:leader [dur=ThisMatch]
```

**真实效果**
入场曲：使己方主战者在本局对战中获得「下一次使用随从的入场曲发动2次」（double_fanfare_once）。

**原文描述**
入场曲 给予自己的主战者「下个自己随从的入场曲 能力发动时，使该能力再发动1次（限非指定对象的能力）」效果。主战者无法重复迭加此效果。

**结论**
通过

---

### 106041020 《黄道天魔》

**PyAST**
```
card 106041020 "黄道天魔" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where prop:BaseCost <= 7
        counter X on $self = prop:Attack($selected)
        move $selected to Board
        destroy $created
        if count(opponent:board<Follower> All) > 0:
            deal ctr:X damage to opponent:board<Follower> Random(1)
        else:
            deal ctr:X damage to opponent:leader
```

**真实效果**
入场曲：选择1张己方手牌中基础费用<=7的随从牌，记录其攻击力X，将其置入战场并破坏；若敌方场上有随从，对随机1个敌方随从造成X点伤害，否则对敌方主战者造成X点伤害。

**原文描述**
入场曲 使1张手牌中原始消费为7以下的随从卡进入战场，并将其破坏。如果敌方的战场上有随从，则会随机给予1个敌方随从与「该随从之攻击力」等量的伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。

**结论**
通过

---

### 106111010 《和善的精灵·斐特》

**PyAST**
```
card 106111010 "和善的精灵·斐特" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_buff:
        draw 1
```

**真实效果**
每当自身获得增益（on_buff）时：抽1张牌。

**原文描述**
这个随从的攻击力或生命值因能力而获得+效果时，抽取1张卡片。

**结论**
通过

---

### 106111020 《星光精灵》

**PyAST**
```
card 106111020 "星光精灵" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(1)
```

**真实效果**
入场曲：从己方牌堆随机检索1张护符牌。

**原文描述**
入场曲 随机将1张护符卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 106111030 《虹灵巨蜥》

**PyAST**
```
card 106111030 "虹灵巨蜥" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：使自身获得「潜行」（持续至敌方回合结束）。

**原文描述**
入场曲 到敌方的回合结束为止，获得潜行 效果。

**结论**
通过

---

### 106114010 《对空射击》

**PyAST**
```
card 106114010 "对空射击" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
使用时：选择1个己方场上的随从或护符使其返回手牌，选择1个敌方随从对其造成3点伤害。

**原文描述**
使1个自己的随从或1个自己的护符返回手牌中。给予1个敌方的随从3点伤害。 （这张卡片在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）

**结论**
通过

---

### 106121010 《精灵歌手·柏尔嘉》

**PyAST**
```
card 106121010 "精灵歌手·柏尔嘉" (Follower, clan=精灵, cost=2, atk=3, life=2, rarity=2):
    fanfare:
        grant_ability to self:leader:
            aura:
                grant_keyword cannot_be_played to self:hand<Follower> All
```

**真实效果**
入场曲：使己方主战者获得「光环：己方手牌中的所有随从牌获得『无法被使用』（cannot_be_played）」。

**原文描述**
入场曲 给予自己的主战者「无法使用手牌中的随从卡」效果。此能力在这个随从离场时失效。

**结论**
错误：PyAST 将光环赋予了 self:leader（离场后仍永久生效），原文为「此能力在这个随从离场时失效」（应为随从自身的光环）

---

### 106121020 《大自然的教师·阿蕾雅》

**PyAST**
```
card 106121020 "大自然的教师·阿蕾雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #104114010
        if count(self:board<Follower> All) >= 3:
            set_cost self:hand<Spell> All where base_card_id==104114010 to 1
```

**真实效果**
入场曲：将1张#104114010加入手牌；若己方场上随从数>=3，使己方手牌中所有#104114010的费用变为1。

**原文描述**
入场曲 增加1张蔓藤魔弹卡片到手牌中，如果自己战场上的随从数为3个以上（包含这个随从），则会使其消费转变为1。

**结论**
通过

---

### 106121030 《忌刃鬼》

**PyAST**
```
card 106121030 "忌刃鬼" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=2):
    clash:
        deal 1 damage to opponent:board<Follower> All
```

**真实效果**
交战时：对所有敌方随从造成1点伤害。

**原文描述**
交战时 给予敌方的随从全体1点伤害。

**结论**
通过

---

### 106124010 《妖精的旋律》

**PyAST**
```
card 106124010 "妖精的旋律" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        add_to_hand 2 #900111010
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+1
```

**真实效果**
使用时：将2张#900111010（妖精）加入手牌；若本回合已使用卡牌数（combo）>=3，使己方所有随从+1/+1。

**原文描述**
增加2张妖精卡片到手牌中。 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予自己的随从全体+1/+1效果。

**结论**
通过

---

### 106131010 《维纳斯》

**PyAST**
```
card 106131010 "维纳斯" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=3):
    fanfare:
        add_to_hand 1 #900120010
        set_cost self:hand<Card> All where base_card_id==900120010 to 0
```

**真实效果**
入场曲：将1张#900120010加入手牌，并使己方手牌中所有#900120010的费用变为0。

**原文描述**
入场曲 增加1张丰年祭卡片到手牌中，并使其消费转变为0。

**结论**
通过

---

### 106131020 《魔族少年·翟恩》

**PyAST**
```
card 106131020 "魔族少年·翟恩" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
    clash:
        if count(self:board<Follower> other All) == 0:
            buff $self +1/+0
```

**真实效果**
守护。交战时：若己方场上没有其他随从，使自身+1/+0。

**原文描述**
守护  交战时 如果自己的战场上没有其他随从，则会使这个随从获得+1/+0效果。

**结论**
通过

---

### 106133010 《新绿的加护》

**PyAST**
```
card 106133010 "新绿的加护" (Amulet, clan=精灵, cost=1, rarity=3):
    countdown(3)
    last_words:
        draw 1
    on_return_to_hand on($self):
        draw 1
    turn_end turn=Self:
        buff self:board<Follower> Random(1) +1/+0
```

**真实效果**
倒数3。谢幕曲：抽1张牌。自身返回手牌时：抽1张牌。己方回合结束时：随机使1个己方随从+1/+0。

**原文描述**
倒数 3 谢幕曲 或这个护符由战场返回手牌中时，抽取1张卡片。 自己的回合结束时，随机给予1个自己的随从+1/+0效果。

**结论**
通过

---

### 106141010 《卡西欧佩亚》

**PyAST**
```
card 106141010 "卡西欧佩亚" (Follower, clan=精灵, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        counter X on $self = count(self:hand<Card> other All)
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
入场曲：记录其他己方手牌数量X，重复X次「对随机1个敌方随从造成1点伤害」。

**原文描述**
入场曲 随机给予1个敌方的随从1点伤害。这个行动将进行与「自己的其他手牌张数」同等次数。

**结论**
通过

---

### 106141020 《王者巨象》

**PyAST**
```
card 106141020 "王者巨象" (Follower, clan=精灵, cost=10, atk=1, life=1, rarity=4):
    keywords: [storm, ignore_guard]
    fanfare:
        bounce self:board<Follower> other All
        buff $self +count(self:hand<Card> other All)/+count(self:hand<Card> other All)
```

**真实效果**
疾驰，无视守护。入场曲：将所有其他己方随从返回手牌，使自身获得+X/+X（X为其他己方手牌数）。

**原文描述**
疾驰  这个随从可无视守护 效果进行攻击。 入场曲 使自己的全部其他随从返回到手牌中。随后，依「自己的其他手牌张数」获得+1/+1效果。

**结论**
通过

---

### 106211010 《星锤骑士》

**PyAST**
```
card 106211010 "星锤骑士" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1):
    clash:
        deal 1 damage to $opposing
```

**真实效果**
交战时：对交战的敌方随从造成1点伤害。

**原文描述**
交战时 给予与这个随从交战的敌方随从1点伤害。

**结论**
通过

---

### 106211020 《角冠之王》

**PyAST**
```
card 106211020 "角冠之王" (Follower, clan=皇室护卫, cost=8, atk=7, life=7, rarity=1):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
    strike:
        deal 1 damage to opponent:board<Follower> All
```

**真实效果**
入场曲：对所有敌方随从造成1点伤害。攻击时：对所有敌方随从造成1点伤害。

**原文描述**
入场曲 与攻击时 给予敌方的随从全体1点伤害。

**结论**
通过

---

### 106211030 《波鲁克斯》

**PyAST**
```
card 106211030 "波鲁克斯" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if count(self:board<Follower> All where (not has clan 皇室护卫)) > 0:
            evolve $self
```

**真实效果**
入场曲：若己方场上有非皇室护卫职业的随从，使自身进化。

**原文描述**
入场曲 如果自己的战场上有非皇家护卫随从，则会使这个随从进化。

**结论**
通过

---

### 106214010 《拔刀术》

**PyAST**
```
card 106214010 "拔刀术" (Spell, clan=皇室护卫, cost=5, rarity=1):
    on_play:
        select self:hand<Follower> Choose(1) where has clan 皇室护卫
        move $selected to Board
        grant_keyword rush to $selected
        grant_ability to $selected:
            turn_end turn=Self:
                bounce $self
```

**真实效果**
使用时：选择1张己方手牌中的皇室护卫随从牌置入战场，使其获得「突进」和「己方回合结束时：使自身返回手牌」。

**原文描述**
使1张手牌中的皇家护卫随从进入战场，并给予该随从突进 与「自己的回合结束时返回手牌中」效果。

**结论**
通过

---

### 106221010 《库胡林》

**PyAST**
```
card 106221010 "库胡林" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword bane to $self [dur=ThisTurn]
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```

**真实效果**
突进。入场曲（爆能强化6）：若使用时PP>=6，使自身在本回合中获得「必杀」和「受到的所有伤害变为0」。

**原文描述**
突进  入场曲 爆能强化 6； 到回合结束为止，获得必杀 效果。到回合结束为止，这个随从受到的伤害皆转变为0。

**结论**
通过

---

### 106221020 《战地王女·朱丽叶》

**PyAST**
```
card 106221020 "战地王女·朱丽叶" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    traits: [指挥官]
    keywords: [storm]
    on_play on(self:hand<Follower> All where (prop:BaseCost == 3 and has trait 指挥官)):
        if prop:Cost($self) == 3:
            set_cost $self to 2 [dur=ThisTurn]
```

**真实效果**
疾驰。每当自己使用手牌中基础费用为3的指挥官随从时：若自身当前费用为3，使自身在本回合中费用变为2。

**原文描述**
疾驰  每当自己使用原始消费为3的指挥官卡时，如果这张卡片的消费为3，则到回合结束为止，使自己手牌中的这张卡片消费转变为2。

**结论**
通过

---

### 106221030 《领主将军·罗密欧》

**PyAST**
```
card 106221030 "领主将军·罗密欧" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    traits: [指挥官]
    keywords: [ward]
    on_play on(self:hand<Follower> All where (prop:BaseCost == 3 and has trait 指挥官)):
        if prop:Cost($self) == 3:
            set_cost $self to 2 [dur=ThisTurn]
```

**真实效果**
守护。每当自己使用手牌中基础费用为3的指挥官随从时：若自身当前费用为3，使自身在本回合中费用变为2。

**原文描述**
守护  每当自己使用原始消费为3的指挥官卡时，如果这张卡片的消费为3，则到回合结束为止，使自己手牌中的这张卡片消费转变为2。

**结论**
通过

---

### 106224010 《星之铠甲》

**PyAST**
```
card 106224010 "星之铠甲" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword untouchable to $selected
        buff $selected +0/+2
```

**真实效果**
使用时：选择1个己方随从，使其获得「无法被能力指定」（untouchable）和+0/+2。

**原文描述**
给予1个自己的随从「敌方的能力无法指定此卡片」与+0/+2效果。

**结论**
通过

---

### 106231010 《太阳之枪·璐》

**PyAST**
```
card 106231010 "太阳之枪·璐" (Follower, clan=皇室护卫, cost=2, atk=1, life=2, rarity=3):
    fanfare [enhance(4)]:
        tutor self:deck<Follower> Random(1) where (has trait 指挥官 and prop:Cost <= 5)
        if ctr:pp_at_play >= 4:
            tutor self:deck<Follower> Random(1) where (has trait 指挥官 and prop:Cost >= 6)
```

**真实效果**
入场曲（爆能强化4）：从己方牌堆随机检索1张费用<=5的指挥官随从牌；若使用时PP>=4，再从己方牌堆随机检索1张费用>=6的指挥官随从牌。

**原文描述**
入场曲 随机将1张消费为5以下的指挥官卡，由自己的牌堆抽取到手牌中。 爆能强化 4； 随后，随机将1张消费为6以上的指挥官卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 106231020 《帕尔修斯》

**PyAST**
```
card 106231020 "帕尔修斯" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=3):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106234010 《圆桌会议》

**PyAST**
```
card 106234010 "圆桌会议" (Spell, clan=皇室护卫, cost=5, rarity=3):
    on_play:
        discover 2 from self:deck<Follower> Random(2) offer=2 to Board where (has trait 指挥官 and prop:Cost == 3)
```

**真实效果**
使用时：从己方牌堆随机检索并置入战场2张费用为3的指挥官随从（不同名/discover 2 offer=2 to Board）。

**原文描述**
随机将2张消费为3的指挥官卡，由自己的牌堆召唤到战场上。

**结论**
通过

---

### 106241010 《沉默的炎将·玛尔斯》

**PyAST**
```
card 106241010 "沉默的炎将·玛尔斯" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    on_enter turn=Self on(self:board<Follower> other All where has clan 皇室护卫):
        buff $trigger +0/+1
        grant_ability to $trigger:
            clash:
                buff $self +1/+0
```

**真实效果**
己方回合中，每当其他皇室护卫随从进入己方战场时：使其获得+0/+1和「交战时：使自身+1/+0」。

**原文描述**
每当自己的其他皇家护卫随从进入战场时，使该随从获得+0/+1与「交战时 获得+1/+0」效果。

**结论**
通过

---

### 106241020 《巴巴洛萨》

**PyAST**
```
card 106241020 "巴巴洛萨" (Follower, clan=皇室护卫, cost=5, atk=5, life=4, rarity=4):
    keywords: [rush]
    last_words:
        add_to_hand 1 #106241020
        if count(opponent:board<Follower> All) <= 2:
            set_cost self:hand<Follower> All where base_card_id==106241020 to 8
        else:
            set_cost self:hand<Follower> All where base_card_id==106241020 to 2
```

**真实效果**
突进。谢幕曲：将1张#106241020（巴巴洛萨）加入手牌；若敌方场上随从数<=2，使手牌中所有#106241020费用变为8，否则变为2。

**原文描述**
突进  谢幕曲 下个自己的回合开始时，增加1张巴巴洛萨卡片到手牌中。如果敌方战场上的随从数为2个以下，则使其消费转变为8；如果敌方战场上的随从数为3个以上，则使其消费转变为2。

**结论**
错误：PyAST 谢幕曲立即将巴巴洛萨加入手牌，原文为「下个自己的回合开始时」加入手牌并判定敌方随从数

---

### 106311010 《雷光长枪手》

**PyAST**
```
card 106311010 "雷光长枪手" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=1):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106311020 《神秘占星者》

**PyAST**
```
card 106311020 "神秘占星者" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            pay earth_sigil(1):
                select self:board<Follower> other Choose(1)
                buff $selected +1/+1
                grant_keyword ward to $selected
```

**真实效果**
入场曲：若己方场上有其他随从，消耗1个土之印：选择1个其他己方随从，使其获得+1/+1和「守护」。

**原文描述**
入场曲 如果自己的战场上有其他的随从，则会发动土之秘术 给予1个自己的其他随从+1/+1与守护 效果。

**结论**
通过

---

### 106311030 《魔法猫头鹰》

**PyAST**
```
card 106311030 "魔法猫头鹰" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106312010 《观星望远镜》

**PyAST**
```
card 106312010 "观星望远镜" (Amulet, clan=巫师, cost=1, rarity=1):
    fanfare:
        pay earth_sigil(1):
            draw 1
            counter pp by 1
```

**真实效果**
入场曲：消耗1个土之印：抽1张牌，恢复1点PP。

**原文描述**
入场曲 土之秘术 抽取1张卡片。回复自己的PP 1点。 （这个护符的土之秘术能力，须在使用这张卡片时战场上已有其他土之印护符才可发动）

**结论**
通过

---

### 106321010 《太阳舞者·萝莉亚》

**PyAST**
```
card 106321010 "太阳舞者·萝莉亚" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    fanfare [enhance(10)]:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
        if ctr:pp_at_play >= 10:
            multiply_stats self:board<Follower> other All by 2/2
```

**真实效果**
入场曲（爆能强化10）：若己方场上没有土之印护符，召唤1个#900312010（土之魔片）；若使用时PP>=10，使其他所有己方随从的攻击力和生命值变为2倍。

**原文描述**
入场曲 如果自己的战场上没有土之印护符，则会召唤1个土之魔片到战场上。 爆能强化 10； 使自己的其他随从全部攻击力/生命值增为2倍。

**结论**
通过

---

### 106321020 《魔枪狩猎者》

**PyAST**
```
card 106321020 "魔枪狩猎者" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) == 0:
            grant_keyword rush to $self
            grant_ability to $self:
                last_words:
                    add_to_hand 1 #106321020
```

**真实效果**
入场曲：若己方场上没有其他随从，使自身获得「突进」和「谢幕曲：将1张#106321020（魔枪狩猎者）加入手牌」。

**原文描述**
入场曲 如果自己的战场上没有其他随从，获得突进 与到回合结束为止「谢幕曲 增加1张魔枪狩猎者卡片到手牌中」效果。

**结论**
错误：PyAST 赋予的谢幕曲为永久效果，原文为「到回合结束为止」

---

### 106321030 《圣魔法教师·费洛》

**PyAST**
```
card 106321030 "圣魔法教师·费洛" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    on_enter turn=Self on(self:board<Amulet> All where has trait 土之印):
        restore 1 life to self:leader
    fanfare:
        summon 1 #900312010
```

**真实效果**
己方回合中，每当土之印护符进入己方战场时：恢复己方主战者1点生命值。入场曲：召唤1个#900312010（土之魔片）。

**原文描述**
每当土之印护符进入自己的战场时，回复自己的主战者1点生命值。 入场曲 召唤1个土之魔片到战场上。

**结论**
通过

---

### 106324010 《精神统一》

**PyAST**
```
card 106324010 "精神统一" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                draw 3
                restore 1 life to self:leader
        else:
            draw 2
```

**真实效果**
使用时：若己方场上有土之印（earth_sigil > 0），消耗1个土之印：抽3张牌，恢复己方主战者1点生命值；否则抽2张牌。

**原文描述**
抽取2张卡片。 土之秘术 由原本的2张卡片转变为抽取3张卡片。回复自己的主战者1点生命值。

**结论**
通过

---

### 106331010 《欧罗芭》

**PyAST**
```
card 106331010 "欧罗芭" (Follower, clan=巫师, cost=3, atk=1, life=4, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```

**真实效果**
入场曲（爆能强化5）：若使用时PP>=5，使自身进化。

**原文描述**
入场曲 爆能强化 5； 使这个随从进化。

**结论**
通过

---

### 106331020 《暴虐的巨像》

**PyAST**
```
card 106331020 "暴虐的巨像" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=3):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+2
    turn_end turn=Self:
        repeat prop:Attack($self) times (max=10):
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
入场曲：消耗1个土之印：使自身+1/+2。己方回合结束时：重复等同于自身攻击力次数（最多10次）「对随机1个敌方随从造成1点伤害」。

**原文描述**
自己的回合结束时，随机给予1个敌方的随从1点伤害。这个行动将进行与「这个随从的攻击力」同等次数（上限为10次）。 入场曲 土之秘术 获得+1/+2效果。

**结论**
通过

---

### 106334010 《连锁呼唤》

**PyAST**
```
card 106334010 "连锁呼唤" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        tutor self:deck<Follower> Random(1) where has clan 巫师
```

**真实效果**
使用时：从己方牌堆随机检索1张巫师职业随从牌。

**原文描述**
随机将1张巫师随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 106341010 《观星魔女·丝特拉》

**PyAST**
```
card 106341010 "观星魔女·丝特拉" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=4):
    turn_end turn=Self:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #106131010
            option 2:
                add_to_hand 1 #106211030
            option 3:
                add_to_hand 1 #106431020
            option 4:
                add_to_hand 1 #106511020
            option 5:
                add_to_hand 1 #106611030
            option 6:
                add_to_hand 1 #106731010
```

**真实效果**
己方回合结束时：从6张指定星神随从（维纳斯/波鲁克斯/星之不死鸟/卡斯托尔/蝎子/天蝎座等）中随机1张加入手牌。

**原文描述**
自己的回合结束时，由维纳斯、波鲁克斯、星之不死鸟、卡斯托尔、邪毒天蝎、安朵美达之中，随机增加1张卡片到手牌中。

**结论**
通过

---

### 106341020 《巨兽奇美拉》

**PyAST**
```
card 106341020 "巨兽奇美拉" (Follower, clan=巫师, cost=9, atk=6, life=6, rarity=4):
    fanfare:
        deal (3 + ctr:spellboost) damage to opponent:board<Follower> +leader All split
```

**真实效果**
入场曲：对敌方所有随从和敌方主战者分配造成总计（3+魔力增幅次数）点伤害（split）。

**原文描述**
入场曲 轮流给予敌方的主战者与敌方随从全体共计点伤害 （由最先进入敌方战场的随从开始，依序给予与该敌方随从生命值等量的伤害，最后进入战场的随从受到伤害之后，给予敌方的主战者剩余的伤害）。 魔力增幅 +1点伤害

**结论**
通过

---

### 106411010 《育龙者·玛蒂达》

**PyAST**
```
card 106411010 "育龙者·玛蒂达" (Follower, clan=龙, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900441010
```

**真实效果**
入场曲：将1张#900441010加入手牌。

**原文描述**
入场曲 增加1张火焰蜥蜴卡片到手牌中。

**结论**
通过

---

### 106411020 《铁鳞狂战士》

**PyAST**
```
card 106411020 "铁鳞狂战士" (Follower, clan=龙, cost=6, atk=4, life=5, rarity=1):
    keywords: [bane]
```

**真实效果**
必杀。

**原文描述**
必杀

**结论**
通过

---

### 106411030 《星辰兽》

**PyAST**
```
card 106411030 "星辰兽" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    keywords: [untouchable]
```

**真实效果**
无法被能力指定（untouchable）。

**原文描述**
敌方的能力无法指定此卡片。

**结论**
通过

---

### 106414010 《龙瞳的预视》

**PyAST**
```
card 106414010 "龙瞳的预视" (Spell, clan=龙, cost=2, rarity=1):
    on_play [enhance(4)]:
        tutor self:deck<Follower> Random(1)
        if ctr:pp_at_play >= 4:
            tutor self:deck<Follower> Random(1) where prop:Life >= 5
```

**真实效果**
使用时（爆能强化4）：从己方牌堆随机检索1张随从牌；若使用时PP>=4，再从己方牌堆随机检索1张生命值>=5的随从牌。

**原文描述**
随机将1张随从卡，由自己的牌堆抽取到手牌中。 爆能强化 4； 再随机将1张生命值为5以上的随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 106421010 《魔兽骑手》

**PyAST**
```
card 106421010 "魔兽骑手" (Follower, clan=龙, cost=5, atk=2, life=6, rarity=2):
    keywords: [rush]
    strike:
        multiply_stats $self by 2/2
```

**真实效果**
突进。攻击时：使自身的攻击力和生命值变为2倍。

**原文描述**
突进  自己的回合中，这个随从攻击并给予敌方的主战者或随从伤害后，使这个随从的攻击力转变为2倍。

**结论**
错误：PyAST 攻击时同时翻倍攻击力和生命值（2/2），原文为「给予伤害后，使攻击力转变为2倍」

---

### 106421020 《贝奥武夫》

**PyAST**
```
card 106421020 "贝奥武夫" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1) where prop:Life >= 5
            destroy $selected
```

**真实效果**
入场曲（爆能强化6）：若使用时PP>=6，选择1个生命值>=5的敌方随从并破坏。

**原文描述**
入场曲 爆能强化 6； 破坏1个生命值为5以上的敌方随从。

**结论**
通过

---

### 106421030 《塞特斯》

**PyAST**
```
card 106421030 "塞特斯" (Follower, clan=龙, cost=9, atk=6, life=7, rarity=2):
    fanfare:
        select opponent:board<Follower> sort=Cost First(1)
        destroy $selected
```

**真实效果**
入场曲：选择1个费用最高的敌方随从（sort=Cost First(1)）并破坏。

**原文描述**
入场曲 破坏1个消费最低的敌方随从（如果消费最低的随从为复数时，则会在其中随机选择）。

**结论**
错误：PyAST 选择费用最高的敌方随从（sort=Cost First(1)），原文为「消费最低的敌方随从」

---

### 106423010 《龙之峡谷》

**PyAST**
```
card 106423010 "龙之峡谷" (Amulet, clan=龙, cost=7, rarity=2):
    countdown(3)
    turn_end turn=Self:
        summon 1 #900411010
```

**真实效果**
倒数3。己方回合结束时：召唤1个#900411010。

**原文描述**
倒数 3 自己的回合结束时，召唤1只飞龙到战场上。

**结论**
通过

---

### 106431010 《驭龙歌姬》

**PyAST**
```
card 106431010 "驭龙歌姬" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        select self:hand Choose(1) where has clan 龙
        reduce_cost $selected by 1
```

**真实效果**
入场曲：选择1张己方手牌中的龙族卡牌，使其费用-1。

**原文描述**
入场曲 使1张手牌中的龙族卡消费-1。

**结论**
通过

---

### 106431020 《星之不死鸟》

**PyAST**
```
card 106431020 "星之不死鸟" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=3):
    keywords: [rush]
    last_words:
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                add_to_hand 1 #106431020
```

**真实效果**
突进。谢幕曲：使己方主战者获得「每当自己使用手牌中的法术牌时：将1张#106431020（星之不死鸟）加入手牌」。

**原文描述**
突进  谢幕曲 给予自己的主战者「下次自己使用法术卡时，增加1张星之不死鸟卡片到手牌中」效果。

**结论**
错误：PyAST 赋予主战者永久能力（每次使用法术均回手），原文为「下次自己使用法术卡时」（仅限1次）

---

### 106434010 《誓灭暴击》

**PyAST**
```
card 106434010 "誓灭暴击" (Spell, clan=龙, cost=3, rarity=3):
    on_play [enhance(7)]:
        select opponent:board<Follower> Choose(1)
        if ctr:pp_at_play >= 7:
            deal count(self:hand<Card> other All where has clan 龙) * 2 damage to $selected
            draw 2
        else:
            deal count(self:hand<Card> other All where has clan 龙) damage to $selected
```

**真实效果**
使用时（爆能强化7）：选择1个敌方随从；若使用时PP>=7，对其造成（其他己方龙族手牌数*2）点伤害并抽2张牌；否则对其造成（其他己方龙族手牌数）点伤害。

**原文描述**
给予1个敌方的随从与「自己手牌中的其他龙族卡张数」等量的伤害。 爆能强化 7； 抽取2张卡片。由原本的给予与「自己手牌中的其他龙族卡张数」等量的伤害，转变为给予其2倍的伤害。

**结论**
通过

---

### 106441010 《元祖驭龙使》

**PyAST**
```
card 106441010 "元祖驭龙使" (Follower, clan=龙, cost=3, atk=1, life=5, rarity=4):
    turn_start turn=Self:
        if overflow:
            grant_keyword intimidate to $self
        else:
            remove_keyword intimidate from $self
    on_enter turn=Self on(self:board<Follower> other All where (has clan 龙 and prop:BaseCost <= 3)):
        if overflow:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
```

**真实效果**
己方回合开始时：若已觉醒，使自身获得「威慑」，否则移除「威慑」。己方回合中，每当其他基础费用<=3的龙族随从进入己方战场时：若已觉醒，对随机1个敌方随从造成2点伤害，并对敌方主战者造成1点伤害。

**原文描述**
如果觉醒 状态已发动，则无法对这个随从进行攻击。 如果觉醒 状态已发动，每当其他原始消费为3以下的龙族随从进入自己的战场时，随机给予1个敌方的随从2点伤害并给予敌方的主战者1点伤害。

**结论**
通过

---

### 106441020 《培冬》

**PyAST**
```
card 106441020 "培冬" (Follower, clan=龙, cost=10, atk=8, life=9, rarity=4):
    fanfare:
        banish self:deck<Card> All where prop:Cost <= 7
```

**真实效果**
入场曲：使己方牌堆中所有费用<=7的卡牌消失。

**原文描述**
入场曲 使自己牌堆中消费为7以下的卡片全部消失。

**结论**
通过

---

### 106511010 《漆黑之剑鬼》

**PyAST**
```
card 106511010 "漆黑之剑鬼" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    turn_end turn=Self:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(2):
                deal 2 damage to opponent:board<Follower> Random(1)
```

**真实效果**
守护。己方回合结束时：若敌方场上有随从，消耗2个墓地：对随机1个敌方随从造成2点伤害。

**原文描述**
守护  自己的回合结束时，如果敌方的战场上有随从，则会发动死灵术 2； 随机给予1个敌方的随从2点伤害。

**结论**
通过

---

### 106511020 《卡斯托尔》

**PyAST**
```
card 106511020 "卡斯托尔" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:board<Follower> All) == 2:
            grant_ability to $self:
                last_words:
                    summon 1 #106511020
```

**真实效果**
入场曲：若己方场上随从数为2，使自身获得「谢幕曲：召唤1个#106511020（卡斯托尔）」。

**原文描述**
入场曲 如果自己战场上的随从数为2个（包含这个随从），则会获得「谢幕曲 召唤1个卡斯托尔到战场上」效果。

**结论**
通过

---

### 106511030 《百勒努斯》

**PyAST**
```
card 106511030 "百勒努斯" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
谢幕曲：对随机1个敌方随从造成1点伤害。

**原文描述**
谢幕曲 随机给予1个敌方的随从1点伤害。

**结论**
通过

---

### 106512010 《林立的墓地》

**PyAST**
```
card 106512010 "林立的墓地" (Amulet, clan=死灵术士, cost=2, rarity=1):
    on_enter turn=Self on(self:board<Follower> All):
        gain_shadows 1
```

**真实效果**
己方回合中，每当随从进入己方战场时：获得1个墓地。

**原文描述**
每当有随从进入自己的战场时，使自己的墓场+1。

**结论**
通过

---

### 106521010 《恶魔拳法家·索拉》

**PyAST**
```
card 106521010 "恶魔拳法家·索拉" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106521020 《鲁纳尔的死灵术师·琉特》

**PyAST**
```
card 106521020 "鲁纳尔的死灵术师·琉特" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=2):
    fanfare:
        summon 3 #900511010
    turn_end turn=Self:
        if count(self:board<Follower> All) >= 4:
            debuff opponent:board<Follower> Random(1) -4/-0 [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：召唤3个#900511010。己方回合结束时：若己方场上随从数>=4，使随机1个敌方随从-4/-0（持续至敌方回合结束）。

**原文描述**
自己的回合结束时，如果自己战场的随从数为4个以上，则会随机给予1个敌方的随从到敌方的回合结束为止-4/-0效果。 入场曲 召唤3个骷髅士兵到战场上。

**结论**
通过

---

### 106521030 《赫拉斯瓦格尔》

**PyAST**
```
card 106521030 "赫拉斯瓦格尔" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=2):
    on_destroy on(self:board<Follower> other All):
        draw 1
```

**真实效果**
每当其他己方随从被破坏时：抽1张牌。

**原文描述**
每当自己的其他随从被破坏时，抽取1张卡片。

**结论**
通过

---

### 106524010 《死咒之忠诚》

**PyAST**
```
card 106524010 "死咒之忠诚" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        select opponent:board<Follower> Choose(1)
        destroy $selected
```

**真实效果**
使用时：选择1个己方随从并破坏，选择1个敌方随从并破坏。

**原文描述**
破坏1个自己的随从与1个敌方的随从。 （这张卡片在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）

**结论**
通过

---

### 106531010 《闇夜千金·赛蕾丝》

**PyAST**
```
card 106531010 "闇夜千金·赛蕾丝" (Follower, clan=死灵术士, cost=4, atk=1, life=4, rarity=3):
    turn_end turn=Self:
        restore 2 life to self:leader
    clash:
        deal 2 damage to $opposing
```

**真实效果**
己方回合结束时：恢复己方主战者2点生命值。交战时：对交战的敌方随从造成2点伤害。

**原文描述**
自己的回合结束时，回复自己的主战者2点生命值。 交战时 给予与这个随从交战的敌方随从2点伤害。

**结论**
通过

---

### 106531020 《安德雷斐斯》

**PyAST**
```
card 106531020 "安德雷斐斯" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=3):
    last_words:
        draw 1
```

**真实效果**
谢幕曲：抽1张牌。

**原文描述**
谢幕曲 抽取1张卡片。

**结论**
通过

---

### 106534010 《死灭之雾》

**PyAST**
```
card 106534010 "死灭之雾" (Spell, clan=死灵术士, cost=7, rarity=3):
    on_play:
        destroy opponent:board<Follower> All where prop:Life <= 4
```

**真实效果**
使用时：破坏所有生命值<=4的敌方随从。

**原文描述**
破坏全部生命值为4以下的敌方随从。

**结论**
通过

---

### 106541010 《暮光女皇》

**PyAST**
```
card 106541010 "暮光女皇" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=4):
    last_words:
        grant_keyword double_last_words_once to self:leader
```

**真实效果**
谢幕曲：使己方主战者获得「下一次己方随从的谢幕曲发动2次」（double_last_words_once）。

**原文描述**
谢幕曲 给予自己的主战者「下个自己随从的谢幕曲 能力发动时，使该能力再发动1次」效果。主战者无法重复迭加此效果。

**结论**
通过

---

### 106541020 《灭杀之铠》

**PyAST**
```
card 106541020 "灭杀之铠" (Follower, clan=死灵术士, cost=7, atk=0, life=7, rarity=4):
    fanfare:
        buff $self +count(self:shadow<Follower> history=DestroyedThisMatch All)/+0
```

**真实效果**
入场曲：使自身获得+X/+0（X为本局对战中被破坏的己方随从数量）。

**原文描述**
入场曲 依「本次对战中自己被破坏的随从数量」获得+1/+0效果。

**结论**
通过

---

### 106611010 《格萝德》

**PyAST**
```
card 106611010 "格萝德" (Follower, clan=吸血鬼, cost=7, atk=4, life=7, rarity=1):
    clash:
        buff $self +3/+0
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```

**真实效果**
交战时：使自身+3/+0；若己方未处于复仇状态，对己方主战者造成2点伤害。

**原文描述**
交战时 获得+3/+0效果。如果复仇 状态未发动，则会给予自己的主战者2点伤害。

**结论**
通过

---

### 106611020 《狂牙巨蛇》

**PyAST**
```
card 106611020 "狂牙巨蛇" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    last_words:
        restore 2 life to self:leader
```

**真实效果**
守护。谢幕曲：恢复己方主战者2点生命值。

**原文描述**
守护  谢幕曲 回复自己的主战者2点生命值。

**结论**
通过

---

### 106611030 《邪毒天蝎》

**PyAST**
```
card 106611030 "邪毒天蝎" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=1):
    keywords: [bane]
    strike:
        deal 1 damage to self:leader
```

**真实效果**
必杀。攻击时：对己方主战者造成1点伤害。

**原文描述**
必杀  攻击时 给予自己的主战者1点伤害。

**结论**
通过

---

### 106614010 《剧毒蛇吻》

**PyAST**
```
card 106614010 "剧毒蛇吻" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        add_to_hand 1 #900611020
```

**真实效果**
使用时：选择1个敌方随从对其造成4点伤害，将1张#900611020加入手牌。

**原文描述**
给予1个敌方的随从4点伤害。 增加1张毒蛇卡片到手牌中。

**结论**
通过

---

### 106621010 《尤芮艾莉》

**PyAST**
```
card 106621010 "尤芮艾莉" (Follower, clan=吸血鬼, cost=4, atk=2, life=3, rarity=2):
    keywords: [bane, ward]
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 吸血鬼
        grant_keyword untouchable to $selected
```

**真实效果**
必杀，守护。入场曲：选择1个其他己方吸血鬼随从，使其获得「无法被能力指定」（untouchable）。

**原文描述**
必杀  守护  入场曲 给予1个自己的其他吸血鬼随从「敌方的能力无法指定此卡片」效果。

**结论**
通过

---

### 106621020 《芬里尔》

**PyAST**
```
card 106621020 "芬里尔" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=2):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            deal 2 damage to opponent:board<Follower> Random(1)
```

**真实效果**
突进。每当敌方随从被破坏时：若自身生命值>0，对随机1个敌方随从造成2点伤害。

**原文描述**
突进  自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会随机给予1个敌方的随从2点伤害。

**结论**
错误：PyAST 监听任意敌方随从被破坏（含法术/他随从/敌方回合），原文为「自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏」

---

### 106621030 《恶夜魔羊》

**PyAST**
```
card 106621030 "恶夜魔羊" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        grant_ability to self:leader:
            on_damaged turn=Self max=1 on(self:leader):
                restore 2 life to self:leader
```

**真实效果**
入场曲：使己方主战者获得「己方回合中，每当己方主战者受到伤害时（每回合限1次）：恢复己方主战者2点生命值」。

**原文描述**
入场曲 给予自己的主战者「自己的回合中，每当自己的主战者受到伤害，回复自己的主战者2点生命值」效果。此能力在这个随从离场时失效。

**结论**
错误：PyAST 赋予主战者永久能力且限制每回合1次，原文为「此能力在这个随从离场时失效」且无每回合1次限制

---

### 106624010 《缚命之锁》

**PyAST**
```
card 106624010 "缚命之锁" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
使用时：对双方主战者各造成1点伤害，选择1个敌方随从对其造成3点伤害。

**原文描述**
给予双方的主战者各1点伤害。 给予1个敌方的随从3点伤害。

**结论**
通过

---

### 106631010 《斯忒诺》

**PyAST**
```
card 106631010 "斯忒诺" (Follower, clan=吸血鬼, cost=7, atk=3, life=6, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611020):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        summon 2 #900611020
```

**真实效果**
己方回合中，每当#900611020（毒蛇）进入己方战场时：对随机1个敌方随从造成2点伤害。入场曲：召唤2个#900611020。

**原文描述**
每当毒蛇进入自己的战场时，随机给予1个敌方的随从2点伤害。 入场曲 召唤2只毒蛇到战场上。

**结论**
通过

---

### 106631020 《轰雷的恶魔》

**PyAST**
```
card 106631020 "轰雷的恶魔" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=3):
    turn_end turn=Self:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
        else:
            deal 1 damage to self:leader
            deal 1 damage to opponent:leader
```

**真实效果**
己方回合结束时：若己方处于复仇状态，对所有敌方随从和敌方主战者各造成1点伤害；否则对双方主战者各造成1点伤害。

**原文描述**
自己的回合结束时，如果复仇 状态未发动，则会给予双方的主战者各1点伤害。如果复仇 状态已发动，则会给予敌方的主战者与敌方的随从全体1点伤害。

**结论**
通过

---

### 106634010 《戈尔贡的试炼》

**PyAST**
```
card 106634010 "戈尔贡的试炼" (Spell, clan=吸血鬼, cost=3, rarity=3):
    on_play:
        summon 2 #900611020
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #106641010
            option 2:
                add_to_hand 1 #106621010
            option 3:
                add_to_hand 1 #106631010
```

**真实效果**
使用时：召唤2个#900611020（毒蛇），从#106641010（梅杜莎）/ #106621010（尤芮艾莉）/ #106631010（斯忒诺）中随机1张加入手牌。

**原文描述**
召唤2只毒蛇到战场上。 由毒牙公主·梅杜莎、尤芮艾莉、斯忒诺之中，随机增加1张卡片到手牌中。

**结论**
通过

---

### 106641010 《毒牙公主·梅杜莎》

**PyAST**
```
card 106641010 "毒牙公主·梅杜莎" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900611020
    turn_start turn=Self:
        if count(self:board<Follower> All where base_card_id==900611020) >= 2:
            merge_board self:board<Follower> All where base_card_id==900611020 into #900641010
```

**真实效果**
入场曲：召唤1个#900611020（毒蛇）。己方回合开始时：若己方场上有>=2个#900611020，将它们合体为#900641010（梅杜莎雅娜）。

**原文描述**
自己的回合开始时，如果自己战场上的毒蛇数量为2只以上，则会使2只毒蛇合体为梅杜希亚娜。 入场曲 召唤1只毒蛇到战场上。

**结论**
通过

---

### 106641020 《耶梦加得》

**PyAST**
```
card 106641020 "耶梦加得" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=4):
    last_words:
        grant_ability to self:leader:
            on_damaged on(self:leader) max=1:
                deal 3 damage to opponent:board<Follower> All
                deal 3 damage to opponent:leader
```

**真实效果**
谢幕曲：使己方主战者获得「每当己方主战者受到伤害时（每回合限1次）：对所有敌方随从和敌方主战者各造成3点伤害」。

**原文描述**
谢幕曲 这场对战中，给予自己的主战者「自己的主战者受到伤害时，给予敌方的主战者与敌方的随从全体3点伤害（每个自己的回合仅限发动1次）」效果。主战者无法重复叠加此效果。

**结论**
通过

---

### 106711010 《惩戒的修女》

**PyAST**
```
card 106711010 "惩戒的修女" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1) where has state Buffed
        deal 2 damage to $selected
```

**真实效果**
入场曲：选择1个获得过增益（Buffed）的敌方随从，对其造成2点伤害。

**原文描述**
入场曲 给予1个攻击力或生命值因能力而获得+效果的敌方随从2点伤害。

**结论**
通过

---

### 106711020 《追逐繁星的精灵》

**PyAST**
```
card 106711020 "追逐繁星的精灵" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        draw count(self:board<Amulet> All)
```

**真实效果**
入场曲：抽取等同于己方场上护符数量的卡牌。

**原文描述**
入场曲 抽取与「自己战场上的护符数」等量的卡片。

**结论**
通过

---

### 106711030 《星辰主教》

**PyAST**
```
card 106711030 "星辰主教" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        restore 2 life to $selected
```

**真实效果**
入场曲：选择1个其他己方随从，使其恢复2点生命值。

**原文描述**
入场曲 回复1个自己的其他随从2点生命值。

**结论**
通过

---

### 106713010 《炎熔铁靴》

**PyAST**
```
card 106713010 "炎熔铁靴" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(3)
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
    last_words:
        deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
倒数3。入场曲：选择1个敌方随从对其造成3点伤害。谢幕曲：对随机1个敌方随从造成1点伤害。

**原文描述**
倒数 3 入场曲 给予1个敌方的随从3点伤害。 谢幕曲 随机给予1个敌方的随从1点伤害。

**结论**
通过

---

### 106721010 《星辰女神官》

**PyAST**
```
card 106721010 "星辰女神官" (Follower, clan=主教, cost=6, atk=2, life=3, rarity=2):
    fanfare:
        select self:board other Choose(1) where (has kind Follower or (has kind Amulet and has state HasCountdown))
        spawn_copy 1 of $selected to Board
        destroy $selected
```

**真实效果**
入场曲：选择1个其他己方随从或带有倒数的护符，在己方场上召唤1个该牌的复制，然后破坏原目标。

**原文描述**
入场曲 破坏1个自己其他的随从或1个自己有倒数 效果的护符，并使与之同名的卡片进入战场。

**结论**
通过

---

### 106721020 《埃癸娜》

**PyAST**
```
card 106721020 "埃癸娜" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        grant_ability to $self:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on self:leader
```

**真实效果**
入场曲：使自身获得「光环：己方主战者受到的所有伤害上限为3」。

**原文描述**
入场曲 给予自己的主战者「受到的伤害-3」效果。此能力在这个随从离场时失效。

**结论**
错误：PyAST 为受到伤害上限为3（TakenCap），原文为「受到的伤害-3」

---

### 106721030 《神殿的狂鬼》

**PyAST**
```
card 106721030 "神殿的狂鬼" (Follower, clan=主教, cost=5, atk=4, life=3, rarity=2):
    keywords: [damage_cap(2)]
    strike:
        buff $self +0/+1
```

**真实效果**
受到的伤害上限为2（damage_cap(2)）。攻击时：使自身+0/+1。

**原文描述**
这个随从受到2点以下的伤害皆转变为0。 攻击时 获得+0/+1效果。

**结论**
错误：PyAST 为受到伤害上限为2（damage_cap(2)），原文为「受到2点以下的伤害皆转变为0」

---

### 106724010 《星之奔流》

**PyAST**
```
card 106724010 "星之奔流" (Spell, clan=主教, cost=3, rarity=2):
    on_play:
        deal 1 damage to opponent:board<Follower> All
        advance_countdown self:board<Amulet> All by 1
```

**真实效果**
使用时：对所有敌方随从造成1点伤害，使己方所有护符倒数-1。

**原文描述**
给予敌方的随从全体1点伤害。 使自己的护符全部减少1回合倒数 。

**结论**
通过

---

### 106731010 《安朵美达》

**PyAST**
```
card 106731010 "安朵美达" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
```

**真实效果**
无效果（白板随从）。

**原文描述**
（无效果）

**结论**
通过

---

### 106731020 《巨天金牛》

**PyAST**
```
card 106731020 "巨天金牛" (Follower, clan=主教, cost=8, atk=5, life=3, rarity=3):
    keywords: [storm]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to $opposing
```

**真实效果**
疾驰。攻击时：若未攻击敌方主战者，对交战的敌方随从造成等同于自身攻击力的伤害。

**原文描述**
疾驰  攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。

**结论**
通过

---

### 106733010 《星导天球仪》

**PyAST**
```
card 106733010 "星导天球仪" (Amulet, clan=主教, cost=1, rarity=3):
    countdown(3)
    fanfare:
        tutor self:deck<Amulet> Random(1) where has state HasCountdown
    last_words:
        draw 1
```

**真实效果**
倒数3。入场曲：从己方牌堆随机检索1张带有倒数的护符牌。谢幕曲：抽1张牌。

**原文描述**
倒数 3 入场曲 随机将1张有倒数 效果的护符卡，由自己的牌堆抽取到手牌中。 谢幕曲 抽取1张卡片。

**结论**
通过

---

### 106741010 《白翼守护神·埃忒耳》

**PyAST**
```
card 106741010 "白翼守护神·埃忒耳" (Follower, clan=主教, cost=6, atk=1, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where (has clan 主教 and prop:Cost < prop:MaxPlayPoint(self:leader) and prop:BaseCardId != 106741010)
        buff self:board<Follower> other All +0/+1
```

**真实效果**
入场曲：从己方牌堆随机检索并置入战场1张费用最高且费用<己方最大PP的主教随从（非白翼守护神·埃忒耳），并使其他所有己方随从+0/+1。

**原文描述**
入场曲 于消费低于「自己的PP最大值」的主教随从卡中，随机将消费最高的1张（白翼守护神·埃忒耳除外），由自己的牌堆召唤到战场上。给予全部自己的其他随从+0/+1效果。

**结论**
通过

---

### 106741020 《邪教化身》

**PyAST**
```
card 106741020 "邪教化身" (Follower, clan=主教, cost=7, atk=6, life=5, rarity=4):
    last_words:
        grant_ability to self:leader:
            on_play on(self:hand<Amulet> All where has state HasCountdown):
                destroy $trigger
```

**真实效果**
谢幕曲：使己方主战者获得「每当自己使用手牌中带有倒数的护符牌时：破坏该护符」。

**原文描述**
谢幕曲 这场对战中，给予自己的主战者「每当自己使用有倒数 效果的护符卡时，破坏该护符」效果。

**结论**
通过

---

### 900111010 《妖精》

**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900120010 《丰年祭》

**PyAST**
```
card 900120010 "丰年祭" (Amulet, clan=精灵, cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        buff self:board<Follower> All +1/+0
```

**真实效果**
倒数2。己方回合结束时：使己方所有随从+1/+0。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900312010 《土之魔片》

**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师, cost=1, rarity=1, token):
    traits: [土之印]
```

**真实效果**
土之印（衍生护符）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900441010 《火焰蜥蜴》

**PyAST**
```
card 900441010 "火焰蜥蜴" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900411010 《飞龙》

**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=1, token):
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900511010 《骸骨士兵》

**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900611020 《毒蛇》

**PyAST**
```
card 900611020 "毒蛇" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 900641010 《梅杜希亚娜》

**PyAST**
```
card 900641010 "梅杜希亚娜" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=1, token):
```

**真实效果**
无效果（衍生白板随从）。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

### 104114010 《蔓藤魔弹》

**PyAST**
```
card 104114010 "蔓藤魔弹" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:combo >= 3:
            deal 2 damage to opponent:leader
```

**真实效果**
使用时：选择1个敌方随从对其造成3点伤害；若本回合已使用卡牌数（combo）>=3，对敌方主战者造成2点伤害。

**原文描述**
（衍生卡/标准效果）

**结论**
通过

---

