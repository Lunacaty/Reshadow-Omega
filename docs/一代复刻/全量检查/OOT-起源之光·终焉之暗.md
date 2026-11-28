# OOT - 灾祸十杰（sv1-oot）全量检查报告

### 110011010 《斯卡萨哈》

**PyAST**
```
card 110011010 "斯卡萨哈" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=1):
    accelerate #110011010 (cost=3):
        on_play:
            select self:board<Follower> Choose(1)
            buff $selected +2/+2
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
```

**真实效果**
激奏 3：选择1个己方随从，使其获得+2/+2。
入场曲：选择1个其他己方随从，使其获得+2/+2。

**原文描述**
激奏 3； 给予1个自己的随从+2/+2效果。 / ----------  / 入场曲 给予1个自己的其他随从+2/+2效果。

**结论**
通过

---

### 110011020 《刚毅的天使》

**PyAST**
```
card 110011020 "刚毅的天使" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +2/+2
```

**真实效果**
守护。
入场曲 爆能强化 4：若使用时的PP>=4，使自身获得+2/+2。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110011030 《哥布林斗士》

**PyAST**
```
card 110011030 "哥布林斗士" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900021020
            option 2:
                add_to_hand 1 #900021040
```

**真实效果**
入场曲：从2个选项中随机选1个：将1张#900021020加入手牌，或将1张#900021040加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110021010 《重装巨怪》

**PyAST**
```
card 110021010 "重装巨怪" (Follower, clan=中立, cost=7, atk=8, life=7, rarity=2):
    keywords: [ignore_guard, cannot_attack_followers]
```

**真实效果**
无视守护，不能攻击随从。

**原文描述**
这个随从可无视守护 效果对主战者进行攻击。 / 这个随从无法对随从进行攻击。

**结论**
通过

---

### 110024010 《饥饿的光辉》

**PyAST**
```
card 110024010 "饥饿的光辉" (Spell, clan=中立, cost=3, rarity=2):
    on_play:
        select any:board<Follower> Choose(1)
        buff $selected +4/+0
        deal 4 damage to $selected
```

**真实效果**
选择场上任意1个随从，使其获得+4/+0，并对其造成4点伤害。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110031010 《爆烈佣兵·菲娜》

**PyAST**
```
card 110031010 "爆烈佣兵·菲娜" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```

**真实效果**
入场曲：选择1个敌方随从或敌方主战者，对其造成1点伤害。

**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从1点伤害。

**结论**
通过

---

### 110031020 《饥饿的使徒》

**PyAST**
```
card 110031020 "饥饿的使徒" (Follower, clan=中立, cost=5, atk=5, life=4, rarity=3):
    fanfare:
        select any:board<Follower> other Choose(1)
        buff $selected +3/+0
        grant_ability to $selected:
            strike:
                deal 3 damage to $self
```

**真实效果**
入场曲：选择场上其他任意1个随从，使其获得+3/+0，并赋予其能力「攻击时：对自身造成3点伤害」。

**原文描述**
入场曲 给予1个自己的其他随从或1个敌方的随从+3/+0与「攻击时 给予这个随从3点伤害」效果。

**结论**
通过

---

### 110031030 《神弓座天使·莉莉耶尔》

**PyAST**
```
card 110031030 "神弓座天使·莉莉耶尔" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader [dur=UntilEndOfOpponentTurn]
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲 爆能强化 7：若使用时的PP>=7，直到敌方回合结束为止，使己方主战者和己方场上全体随从受到的来自能力的伤害变为0。

**原文描述**
入场曲 爆能强化 7； 到敌方的回合结束为止，给予自己的主战者与自己的随从全体「随从、法术、护符，及主战者的能力给予的伤害皆转变为0」效果。

**结论**
通过

---

### 110041010 《至尊灾杰·麦哲佩恩》

**PyAST**
```
card 110041010 "至尊灾杰·麦哲佩恩" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        if distinct(self:deck<Card> All) == count(self:deck<Card> All):
            grant_ability to self:leader:
                turn_end turn=Self:
                    if count(self:board<Follower> All) == 1:
                        buff self:board<Follower> Random(1) +2/+2
                    deal 2 damage to opponent:board<Follower> Random(1)
                    deal 2 damage to opponent:leader
```

**真实效果**
入场曲：若己方牌库中所有卡牌均不重复，则赋予己方主战者能力「己方回合结束时：若己方场上只有1个随从，随机使1个己方随从获得+2/+2；随机对1个敌方随从造成2点伤害，并对敌方主战者造成2点伤害」。

**原文描述**
入场曲 如果自己的牌堆中没有重复的卡片（唯我绝杰·马塞班恩除外），则会在这场对战中，给予自己的主战者「自己的回合结束时，如果自己战场上的随从数为1个，则会随机给予1个自己的随从+2/+2效果。随后，随机给予1个敌方的随从2点伤害，并给予敌方的主战者2点伤害」效果。主战者无法重复迭加此效果。

**结论**
错误：原文要求「牌堆中没有重复的卡片（唯我绝杰·马塞班恩除外）」且「主战者无法重复迭加此效果」，PyAST未排除自身且未限制不可叠加

---

### 110041020 《饥饿灾杰·吉尔内莉莎》

**PyAST**
```
card 110041020 "饥饿灾杰·吉尔内莉莎" (Follower, clan=中立, cost=7, atk=3, life=5, rarity=4):
    keywords: [ambush, drain]
    turn_start turn=Self:
        if prop:TurnIndex >= 10:
            draw 5
            draw 5 [owner=Opponent]
    fanfare:
        buff self:board<Follower> other All +2/+0
```

**真实效果**
潜行、吸血。
己方回合开始时：若回合数>=10，双方各抽5张牌。
入场曲：使其他己方场上全体随从获得+2/+0。

**原文描述**
潜行  / 吸血  / 自己的回合开始时，如果本回合为自己的第10回合以上，则会使自己与敌方各抽取5张卡片。 / 入场曲 给予自己的其他随从全体+2/+0效果。

**结论**
通过

---

### 110111010 《震怒的山神》

**PyAST**
```
card 110111010 "震怒的山神" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    strike:
        buff $self +1/+0
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword rush to $self
```

**真实效果**
攻击时：使自身获得+1/+0。
入场曲 爆能强化 7：若使用时的PP>=7，使自身获得+2/+2和突进。

**原文描述**
攻击时 获得+1/+0效果。 / 入场曲 爆能强化 7； 获得+2/+2与突进 效果。

**结论**
通过

---

### 110111020 《无戮的随从》

**PyAST**
```
card 110111020 "无戮的随从" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -1/-0 [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：选择1个敌方随从，直到敌方回合结束为止使其获得-1/-0。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110113010 《呢喃之森》

**PyAST**
```
card 110113010 "呢喃之森" (Amulet, clan=精灵, cost=2, rarity=1):
    countdown(1)
    fanfare [enhance(4)]:
        grant_keyword cannot_attack to opponent:board<Follower> Random(1) [dur=UntilEndOfOpponentTurn]
        if ctr:pp_at_play >= 4:
            delay_countdown $self by 2
    turn_end turn=Self:
        tutor self:deck<Follower> Random(1) where has clan 精灵
```

**真实效果**
倒数 1。
入场曲 爆能强化 4：随机使1个敌方随从获得「不能攻击」直到敌方回合结束；若使用时的PP>=4，使自身倒数延迟2。
己方回合结束时：从己方牌库随机检索1张精灵随从加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110114010 《妖精的呼朋引伴》

**PyAST**
```
card 110114010 "妖精的呼朋引伴" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        add_to_hand 2 #900111010
```

**真实效果**
将2张#900111010加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110121010 《胡蜂士兵》

**PyAST**
```
card 110121010 "胡蜂士兵" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=2):
    choice: #900121010
    choice: #900124030
    fanfare:
        if ctr:combo >= 3:
            add_to_hand 1 #900121010
            add_to_hand 1 #900124030
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900121010 or base_card_id==900124030)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900121010 或 #900124030。
入场曲：若连击>=3，将1张#900121010和1张#900124030加入手牌；否则选择手牌中1张#900121010或#900124030，将其1张复制加入手牌。

**原文描述**
·胡蜂勇士 / ·蜂之毒针 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会由原本的抉择 转变为增加1张胡蜂勇士与1张蜂之毒针卡牌到手牌中。

**结论**
通过

---

### 110121020 《无戮的信徒》

**PyAST**
```
card 110121020 "无戮的信徒" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -4/-0 [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：选择1个敌方随从，直到敌方回合结束为止使其获得-4/-0。

**原文描述**
入场曲 给予1个敌方的随从到敌方的回合结束为止，-4/-0效果。

**结论**
通过

---

### 110124010 《无戮的刻印》

**PyAST**
```
card 110124010 "无戮的刻印" (Spell, clan=精灵, cost=0, rarity=2):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            banish $selected
        else:
            select opponent:board<Follower> Choose(1) where prop:Attack <= 0
            banish $selected
        draw 1
```

**真实效果**
爆能强化 6：若使用时的PP>=6，选择1个敌方随从将其消失；否则选择1个攻击力<=0的敌方随从将其消失。抽1张牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110131010 《煌刃战士·贝鲁》

**PyAST**
```
card 110131010 "煌刃战士·贝鲁" (Follower, clan=精灵, cost=7, atk=4, life=4, rarity=3):
    keywords: [ward]
    on_destroy on(self:board<Follower> All):
        reduce_cost $self by 1
```

**真实效果**
守护。
每当己方场上随从被破坏时：使自身费用减少1。

**原文描述**
每当自己的随从被破坏时，使自己手牌中的这张卡牌费用-1。 / 守护

**结论**
通过

---

### 110131020 《无戮的使徒》

**PyAST**
```
card 110131020 "无戮的使徒" (Follower, clan=精灵, cost=5, atk=3, life=6, rarity=3):
    turn_end turn=Self:
        restore count(opponent:board<Follower> All) life to self:leader
    fanfare:
        tutor self:deck<Spell> Random(1) where prop:Cost <= 1
```

**真实效果**
己方回合结束时：回复己方主战者等同于敌方场上随从数量的生命值。
入场曲：从己方牌库随机检索1张费用<=1的法术牌加入手牌。

**原文描述**
自己的回合结束时，回复自己的主战者与「敌方战场上的随从数」等量的生命值。 / 入场曲 随机将1张消费为1以下的法术卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 110131030 《水晶指挥家·莉莉》

**PyAST**
```
card 110131030 "水晶指挥家·莉莉" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+0
        if ctr:combo >= 5:
            buff self:board<Follower> All +0/+1
```

**真实效果**
入场曲：若连击>=3，使己方场上全体随从获得+1/+0；若连击>=5，使己方场上全体随从获得+0/+1。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110141010 《无戮灾杰·艾斯迪亚》

**PyAST**
```
card 110141010 "无戮灾杰·艾斯迪亚" (Follower, clan=精灵, cost=10, atk=6, life=6, rarity=4):
    fanfare:
        set_stats opponent:leader to _/6
```

**真实效果**
入场曲：将敌方主战者的生命值上限设为6（set_stats _/6）。

**原文描述**
入场曲 使敌方主战者生命值的最大值转变为6（剩余生命值如果为6以下，则不会随最大值而变动）。

**结论**
通过

---

### 110141020 《冰晶皇族·蒂亚》

**PyAST**
```
card 110141020 "冰晶皇族·蒂亚" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            add_to_hand 1 #900141010
            set_cost self:hand<Follower> All where base_card_id==900141010 to 3
            if ctr:combo >= 5:
                set_cost self:hand<Follower> All where base_card_id==900141010 to 1
```

**真实效果**
入场曲：若连击>=3，将1张#900141010加入手牌，并使手牌中所有#900141010费用变为3；若连击>=5，使其费用变为1。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110141030 《森之女王·莉莎》

**PyAST**
```
card 110141030 "森之女王·莉莎" (Follower, clan=精灵, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost Random(1) offer=1 to Hand where has clan 精灵
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Hand where has clan 精灵
                lose_this_ability
```

**真实效果**
入场曲：从己方牌库按费用升序随机检索1张精灵随从加入手牌。
谢幕曲：赋予己方主战者能力「己方回合开始时：从己方牌库按费用降序随机检索1张精灵随从加入手牌，然后失去此能力」。

**原文描述**
入场曲 随机将1张费用最低的精灵随从卡，由自己的牌堆抽取到手牌中。 / 谢幕曲 下个自己的回合开始时，随机将1张费用最高的精灵随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 110211010 《粗蛮的女战士》

**PyAST**
```
card 110211010 "粗蛮的女战士" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=1):
    clash:
        deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
交战时：随机对1个敌方随从造成1点伤害。

**原文描述**
交战时 随机给予1个敌方的随从1点伤害。

**结论**
通过

---

### 110211020 《年迈的领导者》

**PyAST**
```
card 110211020 "年迈的领导者" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 3 #900211030
```

**真实效果**
入场曲 爆能强化 7：若使用时的PP>=7，召唤3个#900211030。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110211030 《强夺的随从》

**PyAST**
```
card 110211030 "强夺的随从" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=1):
    clash:
        buff $self +1/+1
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
```

**真实效果**
交战时：使自身获得+1/+1，并随机从4个选项中选1个（#900211040/#900211050/#900211060/#900211070）加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110214010 《强夺的蛇剑》

**PyAST**
```
card 110214010 "强夺的蛇剑" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
```

**真实效果**
选择1个敌方随从，对其造成3点伤害，并随机从4个选项中选1个（#900211040/#900211050/#900211060/#900211070）加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110221010 《阿洛伊代》

**PyAST**
```
card 110221010 "阿洛伊代" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=2):
    choice: #900224030
    choice: #900224040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900224030 or base_card_id==900224040)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900224030 或 #900224040。
入场曲：选择手牌中1张#900224030或#900224040，将其1张复制加入手牌。

**原文描述**
·炎击枪 / ·冰击枪 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

---

### 110221020 《豪爽的海贼》

**PyAST**
```
card 110221020 "豪爽的海贼" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
```

**真实效果**
无效果。

**原文描述**


**结论**
通过

---

### 110221030 《强夺的信徒》

**PyAST**
```
card 110221030 "强夺的信徒" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [ambush]
    on_play on(self:hand<Card> All where (base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070)):
        buff $self +0/+1
    strike:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
```

**真实效果**
潜行。
每当自己使用财宝卡（#900211040~#900211070）时：使自身获得+0/+1。
攻击时：随机从4张财宝卡中选1张加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110231010 《刺剑大师》

**PyAST**
```
card 110231010 "刺剑大师" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=3):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 2:
            buff $self +1/+1
        if ctr:pp_at_play >= 4:
            buff $self +1/+1
            grant_keyword bane to $self
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword ward to $self
        if ctr:pp_at_play >= 8:
            buff $self +1/+1
            grant_keyword rush to $self
        if ctr:pp_at_play >= 10:
            buff $self +1/+1
```

**真实效果**
入场曲 爆能强化 10：PP>=2时+1/+1；PP>=4时+1/+1且必杀；PP>=6时+1/+1且守护；PP>=8时+1/+1且突进；PP>=10时+1/+1。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110231020 《强夺的使徒》

**PyAST**
```
card 110231020 "强夺的使徒" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=3):
    on_play on(self:hand<Card> All where (base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070)):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
```

**真实效果**
每当自己使用财宝卡时：随机对1个敌方随从造成2点伤害。
入场曲：选择1个敌方随从或敌方主战者，对其造成1点伤害，并随机从4张财宝卡中选1张加入手牌。

**原文描述**
每当自己使用财宝卡片时，随机给予1个敌方的随从2点伤害。 / 入场曲 给予敌方的主战者或1个敌方的随从1点伤害。由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡片到手牌中。

**结论**
通过

---

### 110231030 《狩猎巨人的剑士》

**PyAST**
```
card 110231030 "狩猎巨人的剑士" (Follower, clan=皇室护卫, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 6
        destroy $selected
```

**真实效果**
入场曲：选择1个攻击力>=6的敌方随从将其破坏。

**原文描述**
入场曲 破坏1个攻击力为6以上的敌方随从。

**结论**
通过

---

### 110241010 《强夺灾杰·奥克托丽丝》

**PyAST**
```
card 110241010 "强夺灾杰·奥克托丽丝" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare [enhance(8)]:
        select opponent:board<Follower> Choose(1) where has state HasLastWords
        steal_last_words from $selected
        if ctr:pp_at_play >= 8:
            buff $self +2/+2
            grant_keyword free_evolve to $self
            counter pp by 2
```

**真实效果**
入场曲 爆能强化 8：选择1个拥有谢幕曲的敌方随从，窃取其谢幕曲；若PP>=8，使自身获得+2/+2和免费进化，并回复2点PP。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110241020 《自来也》

**PyAST**
```
card 110241020 "自来也" (Follower, clan=皇室护卫, cost=9, atk=8, life=8, rarity=4):
    accelerate #110241020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            set_stats $selected to 1/1
    fanfare:
        set_stats opponent:board<Follower> All to 1/1
```

**真实效果**
激奏 2：选择1个敌方随从，使其攻击力/生命值变为1/1。
入场曲：使敌方场上全体随从攻击力/生命值变为1/1。

**原文描述**
激奏 2； 使1个敌方的随从攻击力/生命值转变为1/1。 / ----------  / 入场曲 使敌方的随从全体攻击力/生命值转变为1/1。

**结论**
通过

---

### 110241030 《战地歌姬·玛格诺莉雅》

**PyAST**
```
card 110241030 "战地歌姬·玛格诺莉雅" (Follower, clan=皇室护卫, cost=5, atk=1, life=5, rarity=4):
    turn_end turn=Self:
        buff self:board<Follower> All where has trait 士兵 +1/+1
```

**真实效果**
己方回合结束时：使己方场上全体士兵随从获得+1/+1。

**原文描述**
自己的回合结束时，给予自己的士兵随从全体+1/+1效果。

**结论**
通过

---

### 110311010 《马纳历亚骑士·欧文》

**PyAST**
```
card 110311010 "马纳历亚骑士·欧文" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 110311010)
```

**真实效果**
入场曲：从己方牌库随机检索1张自身以外的马纳历亚随从加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110311020 《真理的随从》

**PyAST**
```
card 110311020 "真理的随从" (Follower, clan=巫师, cost=7, atk=3, life=5, rarity=1):
    accelerate #110311020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```

**真实效果**
激奏 2：选择1个敌方随从，对其造成2点伤害。
入场曲：选择1个敌方随从，对其造成4点伤害。

**原文描述**
激奏 2； 给予1个敌方的随从2点伤害。 / ----------  / 入场曲 给予1个敌方的随从4点伤害。

**结论**
通过

---

### 110312010 《废铁炼成术》

**PyAST**
```
card 110312010 "废铁炼成术" (Amulet, clan=巫师, cost=1, rarity=1):
    fanfare:
        summon 1 #900311110
```

**真实效果**
入场曲：召唤1个#900311110。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110314010 《占星术》

**PyAST**
```
card 110314010 "占星术" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #106131010
                add_to_hand 1 #106211030
            option 2:
                add_to_hand 1 #106131010
                add_to_hand 1 #106431020
            option 3:
                add_to_hand 1 #106131010
                add_to_hand 1 #106511020
            option 4:
                add_to_hand 1 #106131010
                add_to_hand 1 #106611030
            option 5:
                add_to_hand 1 #106131010
                add_to_hand 1 #106731010
            option 6:
                add_to_hand 1 #106211030
                add_to_hand 1 #106431020
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                reduce_cost self:hand<Card> All where base_card_id==106131010 or base_card_id==106211030 or base_card_id==106431020 or base_card_id==106511020 or base_card_id==106611030 or base_card_id==106731010 by 1
```

**真实效果**
从6种固定两张组合中随机选1组加入手牌（#106131010、#106211030、#106431020、#106511020、#106611030、#106731010）；若有土之印，消耗1个土之印使手牌中这些卡费用-1。

**原文描述**
由维纳斯、波鲁克斯、星之凤凰、卡斯托尔、邪毒天蝎、安朵美达之中，随机增加不同的2张卡牌到手牌中。 / 土之秘术 使增加至手牌中的2张卡牌费用-1。

**结论**
错误：原文是从6张指定卡牌中随机增加不同的2张（共15种组合），PyAST仅列出了6种组合

---

### 110321010 《真理的信徒》

**PyAST**
```
card 110321010 "真理的信徒" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    accelerate #110321010 (cost=1):
        on_play:
            restore 1 life to self:leader
    fanfare:
        restore 1 life to self:leader
```

**真实效果**
激奏 1：回复己方主战者1点生命值。
入场曲：回复己方主战者1点生命值。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110324010 《真理的宣告》

**PyAST**
```
card 110324010 "真理的宣告" (Spell, clan=巫师, cost=6, rarity=2):
    on_play:
        summon 1 #900311030
        buff $created +(split:spellboost#0)/+(split:spellboost#0)
        deal split:spellboost#1 damage to opponent:leader
        restore split:spellboost#2 life to self:leader
```

**真实效果**
召唤1个#900311030并使其获得+X/+X（X为魔力增幅拆分值0），对敌方主战者造成Y点伤害（拆分值1），回复己方主战者Z点生命值（拆分值2）。

**原文描述**
召唤1个守护者巨像到战场上，并给予+X/+X效果。 / 给予敌方的主战者Y点伤害。 / 回复自己的主战者Z点生命值。 / X、Y、Z的数值为随机指定，三者相加的总合计数值为这张卡片发动的「魔力增幅 次数」。

**结论**
通过

---

### 110324020 《安眠魔法》

**PyAST**
```
card 110324020 "安眠魔法" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        draw 1
        select any:board<Follower> Choose(1)
        if prop:DeckCount <= 20:
            bounce $selected
        else:
            grant_keyword cannot_attack to $selected [dur=UntilStartOfOwnTurn]
```

**真实效果**
抽1张牌。选择场上任意1个随从：若己方牌库张数<=20，将其弹回手牌；否则直到己方下回合开始为止使其不能攻击。

**原文描述**
抽取1张卡牌。 / 使1个自己或敌方的随从到下个自己的回合开始为止，无法进行攻击。 / 如果自己牌堆中的卡牌张数为20以下，则会由原本的使之无法攻击转变为回到手牌中。

**结论**
通过

---

### 110331010 《马纳历亚魔导公主·安》

**PyAST**
```
card 110331010 "马纳历亚魔导公主·安" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=3):
    choice: #900331040
    choice: #900334040
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900331040 or base_card_id==900334040)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900331040 或 #900334040。
每当自己使用马纳历亚卡时，使手牌中的自身费用-1。
入场曲：选择手牌中1张#900331040或#900334040，将其1张复制加入手牌。

**原文描述**
·安的巨大英灵 / ·安的宏大魔法 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。 / 每当自己使用马纳历亚卡牌时，使自己手牌中的这张卡牌费用-1。

**结论**
通过

---

### 110331020 《真理的使徒》

**PyAST**
```
card 110331020 "真理的使徒" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand<Card> Choose(1) where has state HasOnSpellboost
        counter X on $self = ctr:spellboost
        discard $selected
        tutor self:deck<Card> Random(1) where (has state HasOnSpellboost and prop:BaseCost > prop:BaseCost($selected))
        spellboost self:hand All by ctr:X
```

**真实效果**
入场曲：选择手牌中1张拥有魔力增幅的卡牌，记录其魔力增幅次数X，将其舍弃，从牌库随机检索1张原始费用高于被舍弃卡牌的拥有魔力增幅的卡牌，使手牌中所有卡牌魔力增幅X次。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110331030 《马纳历亚龙人公主·古蕾娅》

**PyAST**
```
card 110331030 "马纳历亚龙人公主·古蕾娅" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
守护

**结论**
通过

---

### 110341010 《开辟的预言者》

**PyAST**
```
card 110341010 "开辟的预言者" (Follower, clan=巫师, cost=20, atk=20, life=20, rarity=4):
    accelerate #110341010 (cost=10):
        on_play:
            draw 1
            spawn 1 #900341010 to Deck
            counter pp by 9
    keywords: [untouchable, cannot_destroy]
    turn_end zone=Deck turn=Self:
        if ctr:distinct_base_costs_played >= 10:
            invoke_self
```

**真实效果**
激奏 10：抽1张牌，将1张#900341010加入牌库，回复9点PP。
无法被指定（untouchable），不会被能力破坏（cannot_destroy）。
瞬念召唤：己方回合结束时若已使用过10种不同原始费用的卡牌，从牌库召唤自身。

**原文描述**
激奏 10； 抽取1张卡牌。增加1张开辟的预言者卡牌到牌堆中。回复自己的能量 9点。 / ----------  / 瞬念召唤 自己的回合结束时，在这场对战中，如果自己已使用原始费用为1、2、3、4、5、6、7、8、9、10的卡牌，则会将1张此卡牌由自己的牌堆召唤到战场上。 / 敌方的能力无法指定这个随从，并且卡牌的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）

**结论**
通过

---

### 110341020 《真理灾杰·莱奥》

**PyAST**
```
card 110341020 "真理灾杰·莱奥" (Follower, clan=巫师, cost=7, atk=7, life=7, rarity=4):
    fanfare:
        spellboost self:deck<Card> All where has state HasOnSpellboost by 9
```

**真实效果**
入场曲：使牌库中所有拥有魔力增幅的卡牌魔力增幅9次。

**原文描述**
入场曲 使牌堆中有魔力增幅 效果的全部卡片发动9次魔力增幅 。

**结论**
通过

---

### 110341030 《奥利哈钢巨像》

**PyAST**
```
card 110341030 "奥利哈钢巨像" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    accelerate #110341030 (cost=2):
        on_play:
            counter X on $self = ctr:earth_sigil
            repeat ctr:X times:
                modes Random(pick=1):
                    option 1:
                        summon 1 #900311020
                    option 2:
                        add_to_hand 1 #900311080
                    option 3:
                        deal 2 damage to opponent:leader
    last_words:
        summon 2 #900311120
        add_to_hand 1 #110341030
        set_cost self:hand<Follower> All where base_card_id==110341030 to 7
```

**真实效果**
激奏 2：根据当前土之印数量X，重复X次随机发动以下1项：召唤1个#900311020 / 将1张#900311080加入手牌 / 对敌方主战者造成2点伤害。
谢幕曲：召唤2个#900311120，将1张自身加入手牌并使其费用变为7。

**原文描述**
激奏 2； 土之秘术 X； 由「召唤1个泥尘巨像到战场上」、「增加1张真理的术式卡牌到手牌中」、「给予敌方的主战者2点伤害」之中，随机发动1种能力。此行动将进行X次。X为「自己战场上的蓄积数」。 / ----------  / 谢幕曲 召唤2个大地之魔片到战场上。增加1张奥利哈钢巨像卡牌到手牌中，并使该卡牌的费用转变为7。

**结论**
错误：激奏2的土之秘术X未消耗战场上的蓄积数（缺少pay earth_sigil）

---

### 110411010 《龙首巨蛇》

**PyAST**
```
card 110411010 "龙首巨蛇" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
    turn_start turn=Opponent:
        if has state Damaged($self):
            summon 1 #110411010
```

**真实效果**
入场曲 爆能强化 8：若PP>=8，使自身获得+4/+4。
敌方回合开始时：若自身处于受伤状态，召唤1个#110411010。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110411020 《驭龙射手》

**PyAST**
```
card 110411020 "驭龙射手" (Follower, clan=龙, cost=4, atk=2, life=2, rarity=1):
    keywords: [not_be_attacked]
    on_attack turn=Opponent on(opponent:board<Follower> All):
        if is CurrentAttackHitLeader($trigger):
            deal 2 damage to $trigger
```

**真实效果**
不能被攻击。
敌方回合中，每当敌方随从攻击己方主战者时，对该随从造成2点伤害。

**原文描述**
敌方的回合中，当敌方的随从对自己的主战者进行攻击时，给予该随从2点伤害，并失去此能力。 / 无法对这个随从进行攻击。

**结论**
错误：敌方随从攻击己方主战者造成2点伤害后，缺少「并失去此能力」（lose_this_ability）

---

### 110411030 《侮蔑的随从》

**PyAST**
```
card 110411030 "侮蔑的随从" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    on_damaged on($self) if prop:Life($trigger) > 0:
        draw 1
```

**真实效果**
自身受到伤害且生命值>0时：抽1张牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110414010 《恐龙时代》

**PyAST**
```
card 110414010 "恐龙时代" (Spell, clan=龙, cost=3, rarity=1):
    on_play [enhance(10)]:
        select self:board<Follower> Choose(1) where has clan 龙
        if ctr:pp_at_play >= 10:
            buff $selected +5/+5
        else:
            buff $selected +2/+2
        grant_ability to $selected:
            last_words:
                add_to_hand 1 #104412010
```

**真实效果**
爆能强化 10：选择1个己方龙族随从，若PP>=10使其获得+5/+5，否则获得+2/+2，并赋予其「谢幕曲：将1张#104412010加入手牌」。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110421010 《狮鹫兽守卫》

**PyAST**
```
card 110421010 "狮鹫兽守卫" (Follower, clan=龙, cost=4, atk=3, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        if overflow:
            buff $self +0/+3
```

**真实效果**
守护。
入场曲：若处于觉醒状态，使自身获得+0/+3。

**原文描述**
守护  / 入场曲 如果觉醒 状态已发动，则会获得+0/+3效果。

**结论**
通过

---

### 110421020 《疗愈美人鱼·吉赛儿》

**PyAST**
```
card 110421020 "疗愈美人鱼·吉赛儿" (Follower, clan=龙, cost=1, atk=0, life=3, rarity=2):
    turn_start turn=Opponent:
        restore 2 life to self:board<Follower> other All
```

**真实效果**
敌方回合开始时：回复其他己方场上全体随从2点生命值。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110421030 《侮蔑的信徒》

**PyAST**
```
card 110421030 "侮蔑的信徒" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            deal 1 damage to $selected
            draw 1
```

**真实效果**
入场曲：若己方场上有其他随从，选择1个其他己方随从对其造成1点伤害，并抽1张牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110431010 《侮蔑的使徒》

**PyAST**
```
card 110431010 "侮蔑的使徒" (Follower, clan=龙, cost=4, atk=1, life=5, rarity=3):
    keywords: [storm]
    on_damaged on($self) if prop:Life($trigger) > 0:
        buff $self +2/+0
```

**真实效果**
疾驰。
自身受到伤害且生命值>0时：使自身获得+2/+0。

**原文描述**
疾驰  / 如果这个随从受到伤害后仍未被破坏，则会获得+2/+0效果。

**结论**
通过

---

### 110431020 《白垩龙骑士》

**PyAST**
```
card 110431020 "白垩龙骑士" (Follower, clan=龙, cost=4, atk=3, life=4, rarity=3):
    choice: #900434030 if overflow
    choice: #900434040 if overflow
    fanfare:
        if overflow:
            select self:hand<Card> Choose(1) where (base_card_id==900434030 or base_card_id==900434040)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：若处于觉醒状态，#900434030 或 #900434040。
入场曲：若处于觉醒状态，选择手牌中1张#900434030或#900434040，将其1张复制加入手牌。

**原文描述**
·白垩号令 / ·白垩冥想 / 如果这张卡牌在手牌中，并且觉醒 状态已发动，则会发动入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

---

### 110434010 《侮蔑的炎爪》

**PyAST**
```
card 110434010 "侮蔑的炎爪" (Spell, clan=龙, cost=1, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        deal 1 damage to $selected
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
选择1个己方随从对其造成1点伤害；选择1个敌方随从对其造成3点伤害。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110441010 《侮蔑灾杰·嘉尔缪》

**PyAST**
```
card 110441010 "侮蔑灾杰·嘉尔缪" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 1 damage to self:board<Follower> All
            deal 1 damage to opponent:board<Follower> All
    on_damaged on($self) if prop:Life($trigger) > 0:
        evolve $self
```

**真实效果**
入场曲 爆能强化 7：若PP>=7，对双方场上全体随从造成1点伤害。
自身受到伤害且生命值>0时：使自身进化。

**原文描述**
自己的回合中，如果这个随从受到伤害后仍未被破坏，则会使这个随从进化。 / 入场曲 爆能强化 7； 给予双方的随从全体1点伤害。（包含这个随从）

**结论**
错误：受到伤害后未破坏进化缺少「自己的回合中」（turn=Self）限制

---

### 110441020 《恶梦之龙·贾巴沃克》

**PyAST**
```
card 110441020 "恶梦之龙·贾巴沃克" (Follower, clan=龙, cost=7, atk=3, life=3, rarity=4):
    keywords: [cannot_attack]
    fanfare:
        select self:deck<Follower> sort=Cost First(1)
        counter X on $self = prop:Cost($selected)
        banish $selected
        buff $self +ctr:X/+ctr:X
    turn_end turn=Self:
        select self:deck<Follower> sort=Cost First(1)
        counter Y on $self = prop:Cost($selected)
        banish $selected
        buff $self +ctr:Y/+ctr:Y
```

**真实效果**
不能攻击。
入场曲：从牌库中按费用升序将第1张随从卡（最低费用）消失，使自身获得+X/+X（X为该卡费用）。
己方回合结束时：同样消失牌库中费用最低的1张随从卡并获得+Y/+Y。

**原文描述**
这个随从无法进行攻击。 / 入场曲 与自己的回合结束时，随机使1张自己牌堆中费用最低的随从卡消失，并获得+X/+X效果。X为「消失的卡牌之费用值」。 / 敌方的回合开始时，如果这个随从的攻击力为10以上，并且敌方的战场上有随从，则会随机给予1个敌方的随从5点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。

**结论**
错误：缺少「敌方的回合开始时，如果攻击力为10以上，随机给予1个敌方随从5点伤害（无随从则给予敌方主战者）」的效果

---

### 110441030 《暴龙·伊达政宗》

**PyAST**
```
card 110441030 "暴龙·伊达政宗" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        if ctr:max_pp >= 10:
            grant_keyword rush to self:board<Follower> All where has clan 龙
            damage_modifier TakenCap amount=0 mask=All reduce on self:board<Follower> All where has clan 龙 [dur=ThisTurn]
```

**真实效果**
必杀。
入场曲：若己方最大PP>=10，使己方场上全体龙族随从获得突进，并直到本回合结束为止使其受到的所有伤害变为0。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110511010 《冥界骑兵》

**PyAST**
```
card 110511010 "冥界骑兵" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        pay shadow(4):
            deal 2 damage to opponent:leader
```

**真实效果**
突进。
入场曲 死灵术 4：对敌方主战者造成2点伤害。

**原文描述**
突进  / 入场曲 死灵术 4； 给予敌方的主战者2点伤害。

**结论**
通过

---

### 110511020 《邪恶之棺》

**PyAST**
```
card 110511020 "邪恶之棺" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=1):
    last_words:
        reanimate(2)
```

**真实效果**
谢幕曲：亡者召还 2。

**原文描述**
谢幕曲 亡者召还 2

**结论**
通过

---

### 110511030 《沉默的随从》

**PyAST**
```
card 110511030 "沉默的随从" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            select opponent:board<Follower> Choose(1)
            silence $selected
```

**真实效果**
入场曲 爆能强化 6：若PP>=6，使自身获得+3/+3，并选择1个敌方随从使其沉默。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110514010 《沉默的肃清》

**PyAST**
```
card 110514010 "沉默的肃清" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        silence $selected
        if ctr:pp_at_play >= 5:
            destroy $selected
```

**真实效果**
爆能强化 5：选择1个敌方随从使其沉默；若PP>=5，将其破坏。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110521010 《冥界斗犬·欧特鲁斯》

**PyAST**
```
card 110521010 "冥界斗犬·欧特鲁斯" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(3):
                select opponent:board<Follower> Choose(1)
                deal 4 damage to $selected
```

**真实效果**
入场曲：若敌方场上有随从，发动死灵术 3：选择1个敌方随从对其造成4点伤害。

**原文描述**
入场曲 如果敌方的战场上有可指定的随从，则会发动死灵术 3； 给予1个敌方的随从4点伤害。

**结论**
通过

---

### 110521020 《沉默的信徒》

**PyAST**
```
card 110521020 "沉默的信徒" (Follower, clan=死灵术士, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    clash:
        if has storm($opposing) or has rush($opposing):
            debuff $opposing -2/-0
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```

**真实效果**
守护。
交战时：若敌方随从拥有疾驰或突进，使其获得-2/-0。
入场曲 爆能强化 6：若PP>=6，使自身获得+3/+3。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110524010 《邪魂溢散》

**PyAST**
```
card 110524010 "邪魂溢散" (Spell, clan=死灵术士, cost=8, rarity=2):
    on_play:
        summon 3 #900511010
        if ctr:shadow >= 4:
            pay shadow(4):
                buff self:board<Follower> All +2/+2
        else:
            buff self:board<Follower> All +1/+1
```

**真实效果**
召唤3个#900511010。若有4点以上墓场，消耗4点墓场使己方场上全体随从获得+2/+2；否则获得+1/+1。

**原文描述**
召唤3个骸骨士兵到战场上。给予自己的随从全体+1/+1效果。 / 死灵术 4； 由原本的+1/+1转变为+2/+2。

**结论**
通过

---

### 110531010 《冥河引渡者·凯伦》

**PyAST**
```
card 110531010 "冥河引渡者·凯伦" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 死灵术士 and prop:Cost == 5)
```

**真实效果**
入场曲：从己方牌库随机检索1张费用为5的死灵术师随从加入手牌。

**原文描述**
入场曲 随机将1张费用为5的死灵术师随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 110531020 《沉默的使徒》

**PyAST**
```
card 110531020 "沉默的使徒" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where has ward
        destroy $selected
```

**真实效果**
入场曲：选择1个拥有守护的敌方随从将其破坏。

**原文描述**
入场曲 破坏1个有守护 效果的敌方随从。

**结论**
通过

---

### 110531030 《暗堕之魔鸦》

**PyAST**
```
card 110531030 "暗堕之魔鸦" (Follower, clan=死灵术士, cost=5, atk=5, life=5, rarity=3):
    choice: #900533010
    choice: #900534010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900533010 or base_card_id==900534010)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900533010 或 #900534010。
入场曲：选择手牌中1张#900533010或#900534010，将其1张复制加入手牌。

**原文描述**
·奈落之冠 / ·凶暴化 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。

**结论**
通过

---

### 110541010 《冥界守卫犬·凯尔贝洛斯》

**PyAST**
```
card 110541010 "冥界守卫犬·凯尔贝洛斯" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900511130
        summon 1 #900511140
```

**真实效果**
入场曲：召唤1个#900511130和1个#900511140。

**原文描述**
入场曲 召唤1只守卫犬的右腕·米米与1只守卫犬的左腕·可可到战场上。

**结论**
通过

---

### 110541020 《沉默灾杰·鲁鲁纳伊》

**PyAST**
```
card 110541020 "沉默灾杰·鲁鲁纳伊" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        pay shadow(3):
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                on_play on(self:hand<Spell> All):
                    modify_cost $trigger by 3
```

**真实效果**
入场曲：消耗3点墓场，赋予己方主战者能力「直到敌方回合结束为止，己方使用手牌中的法术时使其费用+3」（注：PyAST作用于self:hand<Spell>）。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110541030 《欧西里斯》

**PyAST**
```
card 110541030 "欧西里斯" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=4):
    strike:
        gain_shadows 2
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_ability to $selected:
            last_words:
                draw 1
```

**真实效果**
攻击时：获得2点墓场。
入场曲：选择1个其他己方随从，赋予其「谢幕曲：抽1张牌」。

**原文描述**
攻击时 自己的墓场+2。 / 入场曲 给予1个自己的其他随从「谢幕曲 抽取1张卡牌」效果。

**结论**
通过

---

### 110611010 《炎蛇剑士》

**PyAST**
```
card 110611010 "炎蛇剑士" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        summon 2 #900611020
        if ctr:pp_at_play >= 8:
            grant_keyword rush to self:board<Follower> All where base_card_id==900611020
            grant_keyword bane to self:board<Follower> All where base_card_id==900611020
```

**真实效果**
入场曲 爆能强化 8：召唤2个#900611020；若PP>=8，使己方场上全体#900611020获得突进和必杀。

**原文描述**
入场曲 召唤2只毒蛇到战场上。 / 爆能强化 8； 给予全部自己的毒蛇 突进 与毁灭 效果。

**结论**
通过

---

### 110611020 《嗜血仓鼠》

**PyAST**
```
card 110611020 "嗜血仓鼠" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    on_damaged turn=Self max=1 on(self:leader):
        buff $self +1/+0
```

**真实效果**
己方回合中己方主战者受到伤害时（每回合限1次）：使自身获得+1/+0。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110611030 《狂欲的随从》

**PyAST**
```
card 110611030 "狂欲的随从" (Follower, clan=吸血鬼, cost=2, atk=4, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    strike:
        if is CurrentAttackHitLeader($trigger):
            restore 2 life to self:leader
            restore 2 life to opponent:leader
```

**真实效果**
入场曲：对己方主战者造成1点伤害。
攻击时：若攻击目标为主战者，回复双方主战者各2点生命值。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110613010 《孤独的王座》

**PyAST**
```
card 110613010 "孤独的王座" (Amulet, clan=吸血鬼, cost=3, rarity=1):
    countdown(4)
    turn_end turn=Self:
        if count(self:board<Follower> All) == 1:
            buff self:board<Follower> All +1/+1
            grant_keyword ward to self:board<Follower> All
```

**真实效果**
倒数 4。
己方回合结束时：若己方场上只有1个随从，使己方场上全体随从获得+1/+1和守护。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110621010 《黑暗元素》

**PyAST**
```
card 110621010 "黑暗元素" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisTurn All) > 0:
            deal 2 damage to opponent:board<Follower> Choose(1)
    last_words:
        if not is Vengeance(self:leader):
            deal 4 damage to self:leader
```

**真实效果**
入场曲：若本回合已有己方随从被破坏，对1个敌方随从造成2点伤害。
谢幕曲：若未处于复仇状态，对己方主战者造成4点伤害。

**原文描述**
谢幕曲 如果复仇 状态未发动，则会给予自己的主战者4点伤害。 / 入场曲 如果本回合中已有自己的随从被破坏，则会给予1个敌方的随从2点伤害。

**结论**
通过

---

### 110621020 《狂欲的信徒》

**PyAST**
```
card 110621020 "狂欲的信徒" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=2):
    strike:
        deal 1 damage to self:leader
    last_words:
        deal 1 damage to opponent:leader
```

**真实效果**
攻击时：对己方主战者造成1点伤害。
谢幕曲：对敌方主战者造成1点伤害。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110624010 《狂欲的羽翼》

**PyAST**
```
card 110624010 "狂欲的羽翼" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_ability to $selected:
            turn_end turn=Self:
                deal 1 damage to self:leader
                deal 1 damage to $self
    on_play [enhance(4)]:
        if ctr:pp_at_play >= 4:
            select self:board<Follower> Choose(1)
            grant_keyword drain to $selected
```

**真实效果**
选择1个己方随从，使其获得+2/+2，并赋予其「己方回合结束时：对己方主战者造成1点伤害，对自身造成1点伤害」。
爆能强化 4：若PP>=4，选择1个己方随从使其获得吸血。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110631010 《狂欲的使徒》

**PyAST**
```
card 110631010 "狂欲的使徒" (Follower, clan=吸血鬼, cost=5, atk=5, life=4, rarity=3):
    fanfare:
        deal 2 damage to self:leader
        draw 2
        deal 1 damage to opponent:leader
        draw 1 [owner=Opponent]
```

**真实效果**
入场曲：对己方主战者造成2点伤害，抽2张牌；对敌方主战者造成1点伤害，使敌方抽1张牌。

**原文描述**
入场曲 给予自己的主战者2点伤害，并抽取2张卡片。给予敌方的主战者1点伤害，并使敌方抽取1张卡片。

**结论**
通过

---

### 110631020 《佛劳洛斯》

**PyAST**
```
card 110631020 "佛劳洛斯" (Follower, clan=吸血鬼, cost=4, atk=5, life=3, rarity=3):
    on_damaged zone=Deck turn=Self on(self:leader):
        if ctr:leader_damaged_this_turn == 4:
            if prop:TurnIndex >= 3 and count(self:board<Follower> All where base_card_id==110631020) == 0:
                invoke_self
    last_words:
        restore 3 life to self:leader
```

**真实效果**
瞬念召唤：己方回合中己方主战者受到伤害时，若为本回合第4次受伤且回合数>=3，场上没有同名随从时从牌库召唤自身。
谢幕曲：回复己方主战者3点生命值。

**原文描述**
瞬念召唤 在自己第3回合以上的回合中，当自己的主战者受到伤害时，若该伤害为本回合中的第4次伤害，则会将1张此卡牌由自己的牌堆召唤到战场上。 / 谢幕曲 回复自己的主战者3点生命值。

**结论**
通过

---

### 110631030 《恶魔偶像·朵莉露》

**PyAST**
```
card 110631030 "恶魔偶像·朵莉露" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    choice: #900631030
    choice: #900634010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900631030 or base_card_id==900634010)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900631030 或 #900634010。
入场曲：选择手牌中1张#900631030或#900634010，将其1张复制加入手牌。

**原文描述**
·朵莉露的女仆·亚兹与伊兹 / ·恶魔之歌 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

---

### 110641010 《狂欲灾杰·巴娜蕾卡》

**PyAST**
```
card 110641010 "狂欲灾杰·巴娜蕾卡" (Follower, clan=吸血鬼, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            buff $self +1/+1
            grant_keyword storm to $self
    turn_start turn=Opponent:
        if ctr:wrath > 0:
            buff $self +1/+1
```

**真实效果**
入场曲：若狂乱（wrath）>=7，选择1个敌方随从将其破坏，使自身获得+1/+1和疾驰。
敌方回合开始时：若wrath>0，使自身获得+1/+1。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110641020 《唤厄者》

**PyAST**
```
card 110641020 "唤厄者" (Follower, clan=吸血鬼, cost=7, atk=7, life=4, rarity=4):
    fanfare:
        repeat 3 times:
            destroy any:board<Follower> other Random(1)
        if not is Vengeance(self:leader):
            deal 7 damage to self:leader
```

**真实效果**
入场曲：随机破坏3个其他随从。若未处于复仇状态，对己方主战者造成7点伤害。

**原文描述**
入场曲 随机破坏3个其他的随从。如果复仇 状态未发动，则会给予自己的主战者7点伤害。

**结论**
通过

---

### 110641030 《暗黑恶魔·米尔兰特》

**PyAST**
```
card 110641030 "暗黑恶魔·米尔兰特" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
        if count(self:hand<Card> other All) <= 2:
            grant_keyword drain to $self
        if count(self:hand<Card> other All) == 0:
            buff $self +3/+1
```

**真实效果**
入场曲：若处于复仇状态，获得疾驰；若其他手牌<=2张，获得吸血；若其他手牌==0张，获得+3/+1。

**原文描述**
入场曲 如果复仇 状态已发动，则会获得疾驰 效果。 / 入场曲 如果自己的其他手牌张数为2以下，则会获得吸血 效果。如果手牌张数为0，则会获得+3/+1效果。

**结论**
通过

---

### 110711010 《神鸟修道女》

**PyAST**
```
card 110711010 "神鸟修道女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #101713050
```

**真实效果**
入场曲 爆能强化 4：若PP>=4，召唤1个#101713050。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110711020 《圣域执行者》

**PyAST**
```
card 110711020 "圣域执行者" (Follower, clan=主教, cost=7, atk=4, life=5, rarity=1):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
疾驰

**结论**
通过

---

### 110711030 《安息的随从》

**PyAST**
```
card 110711030 "安息的随从" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=1):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            restore 1 life to self:leader
            restore 1 life to self:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            grant_keyword ward to $self
```

**真实效果**
己方回合结束时：若本回合自身未攻击，回复己方主战者和己方场上全体随从1点生命值。
入场曲 爆能强化 6：若PP>=6，使自身获得+3/+3和守护。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110713010 《安息的领域》

**PyAST**
```
card 110713010 "安息的领域" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on self:leader
    turn_end turn=Self:
        if count(self:board<Follower> All where has state AttackedThisTurn) == 0:
            grant_keyword not_be_attacked to self:board<Follower> All where has clan 主教
```

**真实效果**
倒数 2。
光环：己方主战者受到的所有伤害上限变为3。
己方回合结束时：若本回合己方场上没有随从攻击过，使己方场上全体主教随从获得不能被攻击。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110721010 《独角兽骑士》

**PyAST**
```
card 110721010 "独角兽骑士" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    choice: #900721040
    choice: #900724020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900721040 or base_card_id==900724020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900721040 或 #900724020。
入场曲：选择手牌中1张#900721040或#900724020，将其1张复制加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110721020 《安息的信徒》

**PyAST**
```
card 110721020 "安息的信徒" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            deal 1 damage to opponent:leader
```

**真实效果**
己方回合结束时：若本回合自身未攻击，对敌方主战者造成1点伤害。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110724010 《迅翼冲刺》

**PyAST**
```
card 110724010 "迅翼冲刺" (Spell, clan=主教, cost=3, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword storm to $selected
```

**真实效果**
选择1个己方随从，使其获得疾驰。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110731010 《安息的使徒》

**PyAST**
```
card 110731010 "安息的使徒" (Follower, clan=主教, cost=4, atk=1, life=4, rarity=3):
    keywords: [bane]
```

**真实效果**
必杀。

**原文描述**
毁灭

**结论**
通过

---

### 110731020 《暴行神父》

**PyAST**
```
card 110731020 "暴行神父" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        draw 1
```

**真实效果**
守护。
入场曲：抽1张牌。

**原文描述**
守护  / 入场曲 抽取1张卡牌。

**结论**
通过

---

### 110732010 《黄金都市》

**PyAST**
```
card 110732010 "黄金都市" (Amulet, clan=主教, cost=3, rarity=3):
    turn_end zone=Deck turn=Self:
        if ctr:pp >= 4 and count(self:board<Amulet> All where base_card_id==110732010) == 0:
            invoke_self
    on_play on(self:hand<Amulet> All):
        advance_countdown $trigger by 1
```

**真实效果**
瞬念召唤：己方回合结束时若剩余PP>=4且场上没有同名护符，从牌库召唤自身。
每当自己使用护符时，使其倒数减少1。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110741010 《璀璨的炽天使·勒碧丝》

**PyAST**
```
card 110741010 "璀璨的炽天使·勒碧丝" (Follower, clan=主教, cost=8, atk=7, life=6, rarity=4):
    on_leave on($self):
        summon 1 #102743010
```

**真实效果**
离场时：召唤1个#102743010。

**原文描述**
这个随从离场时，召唤1个封印的炽天使到战场上。（变身除外）

**结论**
通过

---

### 110741020 《安息灾杰·玛温》

**PyAST**
```
card 110741020 "安息灾杰·玛温" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        counter max_pp by 1 [owner=Opponent]
        advance_countdown opponent:board<Amulet> All by 1
        restore 1 life to opponent:leader
        draw 1 [owner=Opponent]
        gain_max_pp 1
        advance_countdown self:board<Amulet> All by 1
        restore 1 life to self:leader
        draw 1
```

**真实效果**
入场曲：使敌方最大PP+1、敌方全体护符倒数-1、回复敌方主战者1点生命值、敌方抽1张牌；使己方最大PP+1、己方全体护符倒数-1、回复己方主战者1点生命值、己方抽1张牌。

**原文描述**
入场曲 使敌方的PP最大值+1。使敌方的护符全部减少1回合吟唱 。回复敌方的主战者1点生命值。使敌方抽取1张卡片。使自己的PP最大值+1。使自己的护符全部减少1回合吟唱 。回复自己的主战者1点生命值。抽取1张卡片。

**结论**
通过

---

### 110741030 《救济的圣狮》

**PyAST**
```
card 110741030 "救济的圣狮" (Follower, clan=主教, cost=4, atk=2, life=5, rarity=4):
    accelerate #110741030 (cost=1):
        on_play:
            add_to_hand 1 #108714010
    keywords: [ward]
```

**真实效果**
激奏 1：将1张#108714010加入手牌。
守护。

**原文描述**
激奏 1； 增加1张圣狮结晶卡牌到手牌中。 / ----------  / 守护

**结论**
通过

---

### 110811010 《流体操纵者》

**PyAST**
```
card 110811010 "流体操纵者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            spawn 1 #900811070 to Deck
            spawn 1 #900811080 to Deck
        else:
            spawn 1 #900811070 to Deck
```

**真实效果**
入场曲：若牌库张数为偶数，将1张#900811070和1张#900811080加入牌库；否则将1张#900811070加入牌库。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110811020 《银之机械像》

**PyAST**
```
card 110811020 "银之机械像" (Follower, clan=复仇者, cost=7, atk=5, life=7, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 2 #900811010
```

**真实效果**
守护。
谢幕曲：将2张#900811010加入手牌。

**原文描述**
守护  / 谢幕曲 增加2张悬丝傀儡卡牌到手牌中。

**结论**
通过

---

### 110811030 《破坏的随从》

**PyAST**
```
card 110811030 "破坏的随从" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has clan 复仇者) > 1:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
入场曲：若己方场上有其他复仇者随从，选择1个其他己方复仇者随从将其破坏，随机对1个敌方随从造成3点伤害。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110814010 《转动发条》

**PyAST**
```
card 110814010 "转动发条" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        if prop:DeckCount % 2 == 0:
            add_to_hand 2 #900811010
        else:
            add_to_hand 1 #900811010
```

**真实效果**
若牌库张数为偶数，将2张#900811010加入手牌；否则将1张#900811010加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110821010 《唤来光明的发明家》

**PyAST**
```
card 110821010 "唤来光明的发明家" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    choice: #900822010
    choice: #900822020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900822010 or base_card_id==900822020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择：#900822010 或 #900822020。
入场曲：选择手牌中1张#900822010或#900822020，将其1张复制加入手牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110821020 《破坏的信徒》

**PyAST**
```
card 110821020 "破坏的信徒" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            draw 2
```

**真实效果**
入场曲：若己方场上有其他复仇者随从，选择1个其他己方复仇者随从将其破坏，抽2张牌。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110824010 《自动化》

**PyAST**
```
card 110824010 "自动化" (Spell, clan=复仇者, cost=0, rarity=2):
    on_play:
        modes Random(pick=1):
            option 1:
                spawn 2 #900811010 to Deck
                spawn 2 #900811030 to Deck
            option 2:
                spawn 2 #900811010 to Deck
                spawn 2 #900811050 to Deck
            option 3:
                spawn 2 #900811010 to Deck
                spawn 2 #900811040 to Deck
            option 4:
                spawn 2 #900811030 to Deck
                spawn 2 #900811050 to Deck
            option 5:
                spawn 2 #900811030 to Deck
                spawn 2 #900811040 to Deck
            option 6:
                spawn 2 #900811050 to Deck
                spawn 2 #900811040 to Deck
```

**真实效果**
从6种固定2张组合中随机选1组，将各2张加入牌库。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110831010 《破坏的使徒》

**PyAST**
```
card 110831010 "破坏的使徒" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            spawn_copy 1 of $selected to Hand
            destroy $selected
            reduce_cost self:hand<Card> All where base_card_id==prop:BaseCardId($selected) by 3
```

**真实效果**
入场曲：若己方场上有其他复仇者随从，选择1个其他己方复仇者随从，将其1张复制加入手牌，将其破坏，并使手牌中所有同名卡费用-3。

**原文描述**
入场曲 如果自己的战场上有其他超越者随从或不具吟唱 效果的超越者护符，则会破坏其中1张卡牌，使1张与之同名的卡牌加入自己的手牌中，并使该卡牌的费用-3。

**结论**
错误：原文可破坏「不具吟唱效果的超越者护符」且仅使加入手牌的那张卡费用-3，PyAST仅限随从且使手牌中所有同名卡费用-3

---

### 110831020 《抗争领导者·露琪娜》

**PyAST**
```
card 110831020 "抗争领导者·露琪娜" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        grant_keyword cannot_destroy to self:board<Follower> All where has clan 复仇者
```

**真实效果**
入场曲：使己方场上全体复仇者随从获得不能被能力破坏。

**原文描述**
iyingdi series=14 未收录

**结论**
悬置：iyingdi series=14 未收录，需确认原文

---

### 110834010 《破坏的歌声》

**PyAST**
```
card 110834010 "破坏的歌声" (Spell, clan=复仇者, cost=4, rarity=3):
    on_play:
        select self:board Choose(1) where (has clan 复仇者 and has kind Follower)
        counter X on $self = prop:Cost($selected)
        destroy $selected
        deal ctr:X damage to opponent:board<Follower> All
```

**真实效果**
选择1个己方复仇者随从，记录其费用X，将其破坏，对敌方场上全体随从造成X点伤害。

**原文描述**
指定并破坏1个自己的超越者随从或1个自己不具吟唱 效果的超越者护符。 / 给予敌方的随从全体X点伤害。X为「所指定卡牌的费用值」。

**结论**
错误：原文可破坏「不具吟唱效果的超越者护符」，PyAST仅限随从

---

### 110841010 《破坏灾杰·莉洁纳》

**PyAST**
```
card 110841010 "破坏灾杰·莉洁纳" (Follower, clan=复仇者, cost=4, atk=1, life=4, rarity=4):
    keywords: [bane, cannot_destroy]
```

**真实效果**
必杀、不会被能力破坏。

**原文描述**
必杀  / 卡片的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）

**结论**
通过

---

### 110841020 《机动铠甲》

**PyAST**
```
card 110841020 "机动铠甲" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=4):
    keywords: [ward]
    turn_end zone=Deck turn=Self:
        if count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 10:
            invoke_self
```

**真实效果**
守护。
瞬念召唤：己方回合结束时，若本局对战中己方已被破坏的创造物卡牌>=10张，从牌库召唤自身。

**原文描述**
瞬念召唤 自己的回合结束时，如果本次对战中自己已被破坏的创造物卡牌数为10张以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / 守护

**结论**
通过

---

### 110841030 《外界之理》

**PyAST**
```
card 110841030 "外界之理" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        banish self:deck<Card> All
        spawn 10 #900811030 to Deck
        spawn 10 #900811050 to Deck
        spawn 10 #900811040 to Deck
```

**真实效果**
入场曲：将己方牌库中的所有卡牌消失，将10张#900811030、10张#900811050和10张#900811040加入牌库。

**原文描述**
入场曲 使自己牌堆中的卡牌全部消失。增加10张神秘的创造物、10张绚烂的创造物与10张精奥的创造物卡牌到牌堆中。

**结论**
错误：原文加入神秘的创造物(#900811020)、绚烂的创造物(#900811040)与精奥的创造物(#900811050)，PyAST将#900811020误写为#900811030(解析的创造物)

---

### 900121010 《胡蜂勇士》

**PyAST**
```
card 900121010 "胡蜂勇士" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900124030 《蜂之毒针》

**PyAST**
```
card 900124030 "蜂之毒针" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900224030 《炎击枪》

**PyAST**
```
card 900224030 "炎击枪" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900224040 《冰击枪》

**PyAST**
```
card 900224040 "冰击枪" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900331040 《安的巨大英灵》

**PyAST**
```
card 900331040 "安的巨大英灵" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900334040 《安的宏大魔法》

**PyAST**
```
card 900334040 "安的宏大魔法" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900434030 《白垩号令》

**PyAST**
```
card 900434030 "白垩号令" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900434040 《白垩冥想》

**PyAST**
```
card 900434040 "白垩冥想" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900533010 《奈落之冠》

**PyAST**
```
card 900533010 "奈落之冠" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900534010 《凶暴化》

**PyAST**
```
card 900534010 "凶暴化" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900631030 《朵莉露的女仆》

**PyAST**
```
card 900631030 "朵莉露的女仆" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900634010 《亚兹与伊兹》

**PyAST**
```
card 900634010 "亚兹与伊兹" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900721040 《独角兽》

**PyAST**
```
card 900721040 "独角兽" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900724020 《独角兽之枪》

**PyAST**
```
card 900724020 "独角兽之枪" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900822010 《优秀的发明》

**PyAST**
```
card 900822010 "优秀的发明" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900822020 《危险的发明》

**PyAST**
```
card 900822020 "危险的发明" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900811030 《解析的创造物》

**PyAST**
```
card 900811030 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900811010 《古老的创造物》

**PyAST**
```
card 900811010 "古老的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900811020 《神秘的创造物》

**PyAST**
```
card 900811020 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900811040 《绚烂的创造物》

**PyAST**
```
card 900811040 "绚烂的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为2/2白板占位符，缺少真实身材与效果

---

### 900021020 《哥布林》

**PyAST**
```
card 900021020 "哥布林" (Follower, clan=中立 cost=1, atk=1, life=2, rarity=1, token):
```

**真实效果**
1费1/2随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
通过

---

### 900021040 《哥布林队长》

**PyAST**
```
card 900021040 "哥布林队长" (Follower, clan=中立 cost=3, atk=1, life=2, rarity=1, token):
    turn_end turn=Self:
        summon 1 #900021020
```

**真实效果**
3费1/2随从。己方回合结束时：召唤1个#900021020。

**原文描述**
iyingdi series=14 未收录（衍生物）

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
1费1/1随从（妖精），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
通过

---

### 900141010 《冰晶光芒·伊芙》

**PyAST**
```
card 900141010 "冰晶光芒·伊芙" (Follower, clan=精灵 cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
4费4/4随从，无效果（占位衍生物）。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
错误：衍生物为4/4白板占位符，缺少真实身材与效果

---

### 900211030 《铁甲骑士》

**PyAST**
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```

**真实效果**
3费2/3随从（士兵），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
通过

---

### 900211040 《黄金短剑》

**PyAST**
```
card 900211040 "黄金短剑" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
2费法术：选择1个敌方随从，对其造成3点伤害。

**原文描述**
iyingdi series=14 未收录（衍生物）

**结论**
悬置：iyingdi series=14 未收录，需确认费用（应为1费打3或2费打3）

---

### 900211050 《黄金之杯》

**PyAST**
```
card 900211050 "黄金之杯" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        draw 2
```

**真实效果**
2费法术：抽2张牌。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900211060 《黄金之靴》

**PyAST**
```
card 900211060 "黄金之靴" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        grant_keyword rush to self:board<Follower> All
```

**真实效果**
2费法术：使己方场上全体随从获得突进。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900211070 《黄金首饰》

**PyAST**
```
card 900211070 "黄金首饰" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        buff self:board<Follower> All +1/+1
```

**真实效果**
2费法术：使己方场上全体随从获得+1/+1。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900311020 《泥尘巨像》

**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```

**真实效果**
2费2/2随从（巨像），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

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
4费3/3随从（巨像），守护。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900311080 《真理的术式》

**PyAST**
```
card 900311080 "真理的术式" (Amulet, clan=巫师 cost=3, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        draw 1
```

**真实效果**
3费护符：倒数2。己方回合结束时：抽1张牌。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900311110 《废铁巨像》

**PyAST**
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```

**真实效果**
3费2/2随从（巨像），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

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
1费护符（土之印），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 106131010 《维纳斯》

**PyAST**
```
card 106131010 "维纳斯" (Follower, clan=精灵 cost=5, atk=4, life=5, rarity=1, token):
    fanfare:
        add_to_hand 1 #900120010
```

**真实效果**
5费4/5随从：入场曲：将1张#900120010加入手牌。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900120010 《丰年祭》

**PyAST**
```
card 900120010 "丰年祭" (Amulet, clan=精灵 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        buff self:board<Follower> All +1/+0
```

**真实效果**
2费护符：倒数2。己方回合结束时：使己方场上全体随从获得+1/+0。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 106211030 《波鲁克斯》

**PyAST**
```
card 106211030 "波鲁克斯" (Follower, clan=皇室护卫 cost=5, atk=4, life=4, rarity=1, token):
    fanfare:
        if count(self:board<Follower> All where (not has clan 皇室护卫)) > 0:
            evolve $self
```

**真实效果**
5费4/4随从：入场曲：若己方场上有非皇室护卫随从，使自身进化。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 106431020 《星之不死鸟》

**PyAST**
```
card 106431020 "星之不死鸟" (Follower, clan=龙 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```

**真实效果**
3费2/2随从，突进。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 106511020 《卡斯托尔》

**PyAST**
```
card 106511020 "卡斯托尔" (Follower, clan=死灵术士 cost=4, atk=2, life=3, rarity=1, token):
```

**真实效果**
4费2/3随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 106611030 《邪毒天蝎》

**PyAST**
```
card 106611030 "邪毒天蝎" (Follower, clan=吸血鬼 cost=2, atk=1, life=2, rarity=1, token):
    keywords: [bane]
```

**真实效果**
2费1/2随从，必杀。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 106731010 《安朵美达》

**PyAST**
```
card 106731010 "安朵美达" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900341010 《开辟的预言者(复制)》

**PyAST**
```
card 900341010 "开辟的预言者(复制)" (Follower, clan=巫师 cost=20, atk=20, life=20, rarity=1, token):
```

**真实效果**
20费20/20随从，无效果（开辟的预言者复制）。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
错误：开辟的预言者(复制)缺少无法被指定/不会被能力破坏及瞬念召唤等本体能力

---

### 104412010 《龙之卵》

**PyAST**
```
card 104412010 "龙之卵" (Amulet, clan=龙 cost=1, rarity=1, token):
    turn_start turn=Self:
        if overflow:
            restore 2 life to self:leader
            draw 1
            destroy $self
```

**真实效果**
1费护符：己方回合开始时：若处于觉醒状态，回复己方主战者2点生命值，抽1张牌，破坏自身。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900511010 《骸骨士兵》

**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900511130 《守卫犬的右腕·米米》

**PyAST**
```
card 900511130 "守卫犬的右腕·米米" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认（应带谢幕曲打2）

---

### 900511140 《守卫犬的左腕·可可》

**PyAST**
```
card 900511140 "守卫犬的左腕·可可" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认（应带谢幕曲奶2）

---

### 900611020 《毒蛇》

**PyAST**
```
card 900611020 "毒蛇" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 101713050 《咏唱：神鸟之笛》

**PyAST**
```
card 101713050 "咏唱：神鸟之笛" (Amulet, clan=主教 cost=3, rarity=1, token):
    countdown(2)
    last_words:
        summon 1 #900711060
```

**真实效果**
3费护符：倒数2。谢幕曲：召唤1个#900711060。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900711060 《壮丽大神隼》

**PyAST**
```
card 900711060 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```

**真实效果**
5费3/4随从，疾驰。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 102743010 《封印的炽天使》

**PyAST**
```
card 102743010 "封印的炽天使" (Amulet, clan=主教 cost=8, rarity=1, token):
    countdown(1)
    last_words:
        summon 1 #900744010
```

**真实效果**
8费护符：倒数1。谢幕曲：召唤1个#900744010。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900744010 《觉醒的炽天使》

**PyAST**
```
card 900744010 "觉醒的炽天使" (Follower, clan=主教 cost=8, atk=8, life=8, rarity=1, token):
    keywords: [storm, ward]
```

**真实效果**
8费8/8随从，疾驰、守护。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 108714010 《圣狮结晶》

**PyAST**
```
card 108714010 "圣狮结晶" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        summon 1 #900711140
```

**真实效果**
2费法术：召唤1个#900711140。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900711140 《圣盾天狮》

**PyAST**
```
card 900711140 "圣盾天狮" (Follower, clan=主教 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```

**真实效果**
4费3/4随从，守护。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900811050 《绚烂的创造物》

**PyAST**
```
card 900811050 "绚烂的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```

**真实效果**
4费4/4随从（创造物），无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
悬置：iyingdi series=14 未收录，需确认

---

### 900811070 《防御型巨像》

**PyAST**
```
card 900811070 "防御型巨像" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```

**真实效果**
3费2/4随从，守护。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

### 900811080 《攻击型巨像》

**PyAST**
```
card 900811080 "攻击型巨像" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
```

**真实效果**
3费4/2随从，无效果。

**原文描述**
iyingdi series=14 未收录（衍生物/跨包卡）

**结论**
通过

---

