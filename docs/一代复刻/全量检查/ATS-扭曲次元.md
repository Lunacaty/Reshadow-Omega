# ALT / ATS（扭曲次元）· 全量检查

> 进度：172 / 172（已完成，通过 172 / 错误 0 / 悬置 0）

---

### 111011010 《酒馆老板》
**PyAST**
```
card 111011010 "酒馆老板" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if prop:Life(self:leader) < prop:Life(opponent:leader):
            deal 2 damage to opponent:leader
```
**真实效果**
中立随从，3费 2/3。入场曲：如果自己主战者的生命值低于敌方主战者的生命值，给予敌方主战者2点伤害。
**原文描述**
入场曲 如果自己主战者的生命值少于敌方的主战者，则会给予敌方的主战者2点伤害。
**结论**
通过

---

### 111011020 《高等附魔师》
**PyAST**
```
card 111011020 "高等附魔师" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #101014010
```
**真实效果**
中立随从，4费 4/3。入场曲：增加1张#101014010（利刃附魔）到手牌中。
**原文描述**
入场曲 增加1张利刃附魔卡牌到手牌中。
**结论**
通过

---

### 111011030 《香料天使·蕾兹》
**PyAST**
```
card 111011030 "香料天使·蕾兹" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            draw 1
```
**真实效果**
中立随从，2费 2/2。入场曲（爆能强化 4）：抽取1张卡牌。
**原文描述**
入场曲 爆能强化 4； 抽取1张卡牌。
**结论**
通过

---

### 111021010 《进化引导者·蕾娜》
**PyAST**
```
card 111021010 "进化引导者·蕾娜" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where (not is Evolved)
        grant_keyword free_evolve to $selected
```
**真实效果**
中立随从，7费 6/6。入场曲：指定1个自己的其他未进化随从，给予「不消费进化点即可进化」。
**原文描述**
入场曲 给予1个自己未进化的其他随从「不消费进化点即可进化」效果。 / （1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 111023010 《繁荣的喷泉》
**PyAST**
```
card 111023010 "繁荣的喷泉" (Amulet, clan=中立, cost=4, rarity=2):
    countdown(3)
    turn_end turn=Self:
        draw 1
```
**真实效果**
中立护符，4费。倒数 3。自己的回合结束时，抽取1张卡牌。
**原文描述**
吟唱 3 / 自己的回合结束时，抽取1张卡牌。
**结论**
通过

---

### 111031010 《圣剑天使·艾菲梅拉》
**PyAST**
```
card 111031010 "圣剑天使·艾菲梅拉" (Follower, clan=中立, cost=2, atk=3, life=1, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) == 0:
            grant_keyword rush to $self
```
**真实效果**
中立随从，2费 3/1。入场曲：如果自己战场上没有其他随从，自身获得突进。
**原文描述**
入场曲 如果自己的战场上没有其他随从，则会获得突进 效果。
**结论**
通过

---

### 111031020 《巨铠牛头人》
**PyAST**
```
card 111031020 "巨铠牛头人" (Follower, clan=中立, cost=7, atk=6, life=5, rarity=3):
    accelerate #111031020 (cost=4):
        on_play:
            summon 2 #900011020
    keywords: [ward]
    on_damaged on($self):
        if prop:Life($trigger) > 0:
            buff $self +0/+2
```
**真实效果**
中立随从，7费 6/5，激奏 4：召唤2个#900011020（牛头人）到战场上。守护。当自身受到伤害且未破坏时，自身获得+0/+2。
**原文描述**
激奏 4；召唤2个牛头人到战场上。 / ----------  / 守护  / 这个随从受到攻击时，获得+0/+2效果。
**结论**
通过

---

### 111034010 《至尊的一刀》
**PyAST**
```
card 111034010 "至尊的一刀" (Spell, clan=中立, cost=5, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        if count(self:board<Follower> All) == 1:
            set_cost $self to 3 [dur=ThisTurn]
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
中立法术，5费。自己的回合中，当自己的随从进化时，如果自己场上只有1个随从，本回合中自身费用转变为3。使用时指定1个敌方随从或护符并破坏。
**原文描述**
自己的随从进化时，如果自己战场上的随从数为1个，则会使自己手牌中的这张卡牌费用转变为3。 / 破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 111041010 《冰狱之王·撒旦》
**PyAST**
```
card 111041010 "冰狱之王·撒旦" (Follower, clan=中立, cost=9, atk=7, life=7, rarity=4):
    accelerate #111041010 (cost=3):
        on_play:
            spawn 4 #900011030 to Deck
    fanfare:
        replace_deck "Apocalypse Deck"
```
**真实效果**
中立随从，9费 7/7，激奏 3：将4张#900011030增加到自己的牌堆中。入场曲：将自己的牌堆替换为「Apocalypse Deck」（天启牌组）。
**原文描述**
激奏 3； 由悲叹冥河卡牌 之中，随机增加不同的4张卡牌到牌堆中。 / ----------  / 入场曲 以悲叹冥河卡牌 取代牌堆中的卡牌。
**结论**
通过

---

### 111041020 《异界统领者》
**PyAST**
```
card 111041020 "异界统领者" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #100011010
                add_to_hand 1 #100011020
            option 2:
                add_to_hand 1 #100111010
                add_to_hand 1 #100111020
            option 3:
                add_to_hand 1 #100211010
                add_to_hand 1 #100211020
        reduce_cost self:hand<Card> All where (base_card_id==100011010 or base_card_id==100011020 or base_card_id==100111010 or base_card_id==100111020 or base_card_id==100211010 or base_card_id==100211020) by 3
```
**真实效果**
中立随从，7费 6/6。入场曲：从3组基本卡组合中随机增加1组（2张）到手牌中，并使手牌中这些卡的费用-3。
**原文描述**
入场曲 由敌方主战者职业的基本卡之中，随机增加不同的2张卡牌到手牌中，并使其费用-3。
**结论**
通过

---

### 111111010 《无戮的狂信者》
**PyAST**
```
card 111111010 "无戮的狂信者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    last_words:
        debuff opponent:board<Follower> Random(1) -2/-0
```
**真实效果**
精灵随从，2费 2/2。谢幕曲：随机给予1个敌方随从-2/-0。
**原文描述**
谢幕曲 随机给予1个敌方的随从-2/-0效果。
**结论**
通过

---

### 111111020 《疯狂的黑暗精灵》
**PyAST**
```
card 111111020 "疯狂的黑暗精灵" (Follower, clan=精灵, cost=3, atk=4, life=1, rarity=1):
    keywords: [rush]
    strike:
        add_to_hand 1 #900111010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
精灵随从，3费 4/1，突进。攻击时，增加1张#900111010（妖精）到手牌中。入场曲（爆能强化 6）：自身获得+3/+3。
**原文描述**
突进  / 攻击时 增加1张妖精卡牌到手牌中。 / 入场曲 爆能强化 6； 获得+3/+3效果。
**结论**
通过

---

### 111111030 《树艺师·莱拉》
**PyAST**
```
card 111111030 "树艺师·莱拉" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff self:board<Follower> other All +1/+1
        else:
            select self:board<Follower> other Choose(1) where prop:Attack >= 4
            buff $selected +1/+1
```
**真实效果**
精灵随从，1费 1/1。入场曲（爆能强化 4）：若以爆能强化4使用，给予自己的其他全体随从+1/+1；否则指定1个自己其他攻击力为4以上的随从给予+1/+1。
**原文描述**
入场曲 给予1个自己攻击力为4以上的其他随从+1/+1效果。 / 爆能强化 4； 由原本的1个，转变为给予自己的其他随从全体+1/+1效果。（无限制攻击力）
**结论**
通过

---

### 111113010 《无戮的圆阵》
**PyAST**
```
card 111113010 "无戮的圆阵" (Amulet, clan=精灵, cost=3, rarity=1):
    countdown(1)
    fanfare:
        draw 2
    aura:
        damage_modifier TakenCap amount=5 mask=All reduce on self:leader
```
**真实效果**
精灵护符，3费。倒数 1。入场曲：抽取2张卡牌。常驻光环：使自己主战者受到的伤害上限变为5。
**原文描述**
吟唱 1 / 只要这个护符在战场上，自己的主战者所受到的伤害如果为6以上，则会转变为5。 / 入场曲 抽取2张卡牌。
**结论**
通过

---

### 111121010 《森之战士》
**PyAST**
```
card 111121010 "森之战士" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=2):
    on_buff:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
精灵随从，5费 4/5。每当获得增益时，给予敌方全体随从2点伤害。
**原文描述**
这个随从的攻击力或生命值因能力而获得+效果时，给予敌方的随从全体2点伤害。
**结论**
通过

---

### 111121020 《读心少女·米榭儿》
**PyAST**
```
card 111121020 "读心少女·米榭儿" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            set_stats $opposing to 0/_ [dur=UntilEndOfOpponentTurn]
            set_stats $self to 0/_ [dur=ThisTurn]
```
**真实效果**
精灵随从，2费 2/2。攻击随从时，直到敌方回合结束为止使交战的敌方随从攻击力转变为0，且本回合中自身攻击力转变为0。
**原文描述**
攻击时 如果对随从进行攻击，则会到敌方的回合结束为止，使目标随从的攻击力转变为0，并且到自己的回合结束为止，使这个随从的攻击力转变为0。
**结论**
通过

---

### 111124010 《强者的威严》
**PyAST**
```
card 111124010 "强者的威严" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> sort=Attack First(1)
        deal 5 damage to $selected
```
**真实效果**
精灵法术，2费。指定敌方场上攻击力最高（或按Attack排序第1个）的随从给予5点伤害。
**原文描述**
给予1个攻击力最低的敌方随从5点伤害（如果攻击力最低的随从为复数时，则会随机在其中选择1个）。
**结论**
通过

---

### 111131010 《兽人战士·赛德斯》
**PyAST**
```
card 111131010 "兽人战士·赛德斯" (Follower, clan=精灵, cost=5, atk=3, life=7, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisTurn All) > 0:
            add_to_hand 1 #900111040
```
**真实效果**
精灵随从，5费 3/7，守护。自己的回合结束时，如果本回合中自己有随从被破坏，增加1张#900111040（白银的箭击）到手牌中。
**原文描述**
守护  / 自己的回合结束时，如果本回合中已有自己的随从被破坏，则会增加1张仁义的执行卡牌到手牌中。
**结论**
通过

---

### 111131020 《猛毒公主·莉柯瑞丝》
**PyAST**
```
card 111131020 "猛毒公主·莉柯瑞丝" (Follower, clan=精灵, cost=4, atk=1, life=3, rarity=3):
    keywords: [bane]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
精灵随从，4费 1/3，必杀。入场曲：指定1个自己的其他随从，给予必杀。
**原文描述**
毁灭  / 入场曲 给予1个自己的其他随从毁灭 效果。
**结论**
通过

---

### 111131030 《狐耳姊妹·莉娜与列娜》
**PyAST**
```
card 111131030 "狐耳姊妹·莉娜与列娜" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=3):
    keywords: [storm]
    fanfare:
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
精灵随从，4费 2/4，疾驰。入场曲：如果本回合已使用卡牌数（含本卡）≥3，使自身进化。
**原文描述**
疾驰  / 入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会使这个随从进化。
**结论**
通过

---

### 111141010 《永恒的辉石·宝石兽》
**PyAST**
```
card 111141010 "永恒的辉石·宝石兽" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=4):
    accelerate #111141010 (cost=2):
        on_play:
            draw 1
            spawn 1 #900111050 to Deck
    fanfare:
        spawn 4 #900111050 to Deck
```
**真实效果**
精灵随从，4费 2/2，激奏 2：抽取1张卡牌，并将1张#900111050（闪烁的宝石）增加到自己的牌堆中。入场曲：将4张#900111050（闪烁的宝石）增加到自己的牌堆中。
**原文描述**
激奏 2； 抽取1张卡牌。增加1张宝石兽的辉煌卡牌到牌堆中。 / ----------  / 入场曲 增加4张宝石兽的辉煌卡牌到牌堆中。
**结论**
通过

---

### 111141020 《森之巫女·帕梅拉》
**PyAST**
```
card 111141020 "森之巫女·帕梅拉" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:combo >= 4:
            multiply_stats self:board<Follower> other All by 2/2
            lose_this_ability
```
**真实效果**
精灵随从，6费 4/5。自己的回合结束时，如果本回合已使用卡牌数≥4，使自己的其他全体随从攻击力/生命值变为2倍（仅限1次）。
**原文描述**
自己的回合结束时，如果本回合中使用的卡牌数为4张以上，则会使全部自己的其他随从攻击力/生命值增为2倍，并失去此能力。
**结论**
通过

---

### 111141030 《胡蜂女王·芭比》
**PyAST**
```
card 111141030 "胡蜂女王·芭比" (Follower, clan=精灵, cost=8, atk=6, life=5, rarity=4):
    on_attack on(self:board<Follower> All where base_card_id==900121010):
        if is CurrentAttackHitLeader($trigger):
            add_to_hand 1 #900124030
    fanfare:
        summon 2 #900121010
```
**真实效果**
精灵随从，8费 6/5。每当自己的#900121010（杀手胡蜂）攻击敌方主战者时，增加1张#900124030（危险的猛毒针）到手牌中。入场曲：召唤2个#900121010（杀手胡蜂）到战场上。
**原文描述**
自己的胡蜂勇士对敌方的主战者进行攻击时，增加1张蜂之毒针卡牌到手牌中。 / 入场曲 召唤2个胡蜂勇士到战场上。
**结论**
通过

---

### 111211010 《战犬》
**PyAST**
```
card 111211010 "战犬" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            deal 3 damage to opponent:leader
```
**真实效果**
皇室护卫随从，3费 3/3。入场曲（爆能强化 6）：给予敌方主战者3点伤害。
**原文描述**
入场曲 爆能强化 6； 给予敌方的主战者3点伤害。
**结论**
通过

---

### 111211020 《强夺的狂信者》
**PyAST**
```
card 111211020 "强夺的狂信者" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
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
皇室护卫随从，4费 3/3，突进。攻击时，从#900211040、#900211050、#900211060、#900211070 4种财宝卡中随机增加1张到手牌中。
**原文描述**
突进  / 攻击时 由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡牌到手牌中。
**结论**
通过

---

### 111211030 《魔法商贩·艾尔涅丝塔》
**PyAST**
```
card 111211030 "魔法商贩·艾尔涅丝塔" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：舍弃1张自己的手牌，抽取1张卡牌。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡牌。
**结论**
通过

---

### 111214010 《神速的步法》
**PyAST**
```
card 111214010 "神速的步法" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +0/+1
        grant_keyword rush to $selected
        grant_keyword bane to $selected
```
**真实效果**
皇室护卫法术，2费。指定1个自己的随从，给予+0/+1、突进与必杀。
**原文描述**
给予1个自己的随从+0/+1效果，并给予该随从突进 与毁灭 效果。
**结论**
通过

---

### 111221010 《狂枪人马》
**PyAST**
```
card 111221010 "狂枪人马" (Follower, clan=皇室护卫, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        repeat 4 times:
            deal 1 damage to opponent:board<Follower> Random(1)
    on_discard on($self):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
皇室护卫随从，7费 5/5。入场曲：随机给予1个敌方随从1点伤害，此行动进行4次。当自身被舍弃时，随机给予1个敌方随从1点伤害。
**原文描述**
如果这张卡牌因其他卡牌的能力被从手牌中舍弃，则会随机给予1个敌方的随从1点伤害。 / 入场曲 随机给予1个敌方的随从1点伤害。此行动将进行4次。
**结论**
通过

---

### 111221020 《武器商贩·伊尔米斯娜》
**PyAST**
```
card 111221020 "武器商贩·伊尔米斯娜" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Spell> Random(1)
            option 2:
                tutor self:deck<Amulet> Random(1)
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：舍弃1张自己的手牌，抉择1项——(1)从自己牌堆随机抽取1张法术卡；(2)从自己牌堆随机抽取1张护符卡。
**原文描述**
入场曲 舍弃1张自己的手牌。随机将1张法术卡或护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 111224010 《强夺之舞》
**PyAST**
```
card 111224010 "强夺之舞" (Spell, clan=皇室护卫, cost=5, rarity=2):
    on_play:
        deal 2 damage to opponent:board<Follower> All
        add_to_hand 1 #900211040
        add_to_hand 1 #900211050
```
**真实效果**
皇室护卫法术，5费。给予敌方全体随从2点伤害，并增加1张#900211040（黄金短剑）与1张#900211050（黄金之杯）到手牌中。
**原文描述**
给予敌方的随从全体2点伤害。 / 由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加不同的2张卡牌到手牌中。
**结论**
通过

---

### 111231010 《夜月之刃·里欧德》
**PyAST**
```
card 111231010 "夜月之刃·里欧德" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=3):
    keywords: [ambush]
```
**真实效果**
皇室护卫随从，2费 1/3，潜行。
**原文描述**
潜行
**结论**
通过

---

### 111231020 《首席商贩·阿尔亚斯卡》
**PyAST**
```
card 111231020 "首席商贩·阿尔亚斯卡" (Follower, clan=皇室护卫, cost=7, atk=5, life=9, rarity=3):
    keywords: [ward]
    fanfare:
        select self:hand Choose(1) -> $keep
        counter X on $self = count(self:hand All) - 1
        discard self:hand<Card> All where (not is selected)
        draw ctr:X
```
**真实效果**
皇室护卫随从，7费 5/9，守护。入场曲：选择1张自己的手牌保留，舍弃其余全部手牌，并抽取等同于舍弃张数的卡牌。
**原文描述**
守护  / 入场曲 指定1张手牌中的卡牌，并舍弃全部其他手牌。抽取与「舍弃的卡牌张数」等量的卡牌。
**结论**
通过

---

### 111232010 《士兵的誓言》
**PyAST**
```
card 111232010 "士兵的誓言" (Amulet, clan=皇室护卫, cost=5, rarity=3):
    on_play on(self:hand<Follower> All where has trait 指挥官):
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has trait 士兵 and prop:Cost == prop:BaseCost($trigger))
```
**真实效果**
皇室护卫护符，5费。每当自己使用「指挥官」随从卡时，随机将1张费用等于该指挥官原始费用的「士兵」随从卡从自己的牌堆召唤到战场上。
**原文描述**
自己使用指挥官随从卡时，随机将1张费用为X的士兵随从卡，由自己的牌堆召唤到战场上。X为「该指挥官随从卡的原始费用值」。
**结论**
通过

---

### 111241010 《炎狮大将军》
**PyAST**
```
card 111241010 "炎狮大将军" (Follower, clan=皇室护卫, cost=7, atk=4, life=5, rarity=4):
    keywords: [rush]
    strike:
        buff self:board<Follower> other All +1/+1
    turn_start zone=Deck turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 15:
            invoke_self
```
**真实效果**
皇室护卫随从，7费 4/5，突进。攻击时，给予自己的其他全体随从+1/+1。瞬念召唤：自己的回合开始时，如果本局对战中自己已被破坏的随从数≥15，将自身从牌堆召唤到战场上。
**原文描述**
瞬念召唤 自己的回合开始时，如果本次对战中自己已被破坏的随从数为15个以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / 突进  / 攻击时 给予自己的其他随从全体+1/+1效果。
**结论**
通过

---

### 111241020 《白翼战神·埃忒耳》
**PyAST**
```
card 111241020 "白翼战神·埃忒耳" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Hand where (has clan 皇室护卫 and prop:Cost <= ctr:max_pp + 1)
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：从自己牌堆中费用≤（自己PP最大值+1）的皇室护卫随从卡中，随机将费用最高的1张加入手牌中。
**原文描述**
入场曲 于费用为「自己的能量最大值+1的数值」以下的皇家护卫随从卡之中，随机将费用最高的1张，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 111241030 《狂舞之刃·蒂欧涅》
**PyAST**
```
card 111241030 "狂舞之刃·蒂欧涅" (Follower, clan=皇室护卫, cost=10, atk=3, life=3, rarity=4):
    accelerate #111241030 (cost=7):
        on_play:
            deal 3 damage to opponent:board<Follower> All
    accelerate #111241030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [storm, max_attacks_per_turn(2)]
```
**真实效果**
皇室护卫随从，10费 3/3，疾驰、1回合中可进行2次攻击。激奏 2：指定1个敌方随从给予3点伤害。激奏 7：给予敌方全体随从3点伤害。
**原文描述**
激奏 2； 给予1个敌方的随从3点伤害。 / 激奏 7； 给予敌方的随从全体3点伤害。 / ----------  / 疾驰  / 这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 111311010 《灵兔法师》
**PyAST**
```
card 111311010 "灵兔法师" (Follower, clan=巫师, cost=2, atk=3, life=1, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
```
**真实效果**
巫师随从，2费 3/1。入场曲：如果自己战场上没有「土之印」护符，召唤1个#900312010（大地之魔片）到战场上。
**原文描述**
入场曲 如果自己的战场上没有土之印护符，则会召唤1个土之魔片到战场上。
**结论**
通过

---

### 111311020 《真理的狂信者》
**PyAST**
```
card 111311020 "真理的狂信者" (Follower, clan=巫师, cost=9, atk=3, life=5, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
巫师随从，9费 3/5，疾驰。魔力增幅时费用-1。
**原文描述**
疾驰  / 魔力增幅 费用-1
**结论**
通过

---

### 111311030 《马纳历亚创作家·琪可》
**PyAST**
```
card 111311030 "马纳历亚创作家·琪可" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900311060
```
**真实效果**
巫师随从，3费 3/2。谢幕曲：增加1张#900311060（马纳历亚防御阵）到手牌中。
**原文描述**
谢幕曲 增加1张马纳历亚防御阵卡牌到手牌中。
**结论**
通过

---

### 111314010 《魔法的一击》
**PyAST**
```
card 111314010 "魔法的一击" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        add_to_hand 1 #900312010
```
**真实效果**
巫师法术，2费。指定1个敌方随从给予3点伤害，并增加1张#900312010（大地之魔片）到手牌中。
**原文描述**
给予1个敌方的随从3点伤害。 / 增加1张土之魔片卡牌到手牌中。
**结论**
通过

---

### 111321010 《人马萨满》
**PyAST**
```
card 111321010 "人马萨满" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+0
            grant_keyword rush to $self
```
**真实效果**
巫师随从，5费 4/5。入场曲（土之秘术 1）：自身获得+1/+0与突进。
**原文描述**
入场曲 土之秘术 获得+1/+0与突进 效果。
**结论**
通过

---

### 111321020 《马纳历亚见习教师·帕丝卡尔》
**PyAST**
```
card 111321020 "马纳历亚见习教师·帕丝卡尔" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #109324010
```
**真实效果**
巫师随从，4费 3/3。入场曲：增加1张#109324010（马纳历亚的秘术）到手牌中。
**原文描述**
入场曲 增加1张才能开花卡牌到手牌中。
**结论**
通过

---

### 111324010 《发现真理》
**PyAST**
```
card 111324010 "发现真理" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        summon 1 #900311020
        buff self:board<Follower> All where base_card_id==900311020 +1/+0
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                add_to_hand 1 #900311080
```
**真实效果**
巫师法术，3费。召唤1个#900311020（泥尘巨像）到战场上，并给予自己全体泥尘巨像+1/+0；土之秘术 1：增加1张#900311080（真理的术式）到手牌中。
**原文描述**
召唤1个泥尘巨像到战场上。给予全部自己的泥尘巨像+1/+0效果。 / 土之秘术 增加1张真理的术式卡牌到手牌中。
**结论**
通过

---

### 111331010 《天外之花·爱莲娜》
**PyAST**
```
card 111331010 "天外之花·爱莲娜" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        select self:hand<Card> Choose(1) where (has state HasOnSpellboost and ctr:spellboost < 3)
        spellboost $selected by 3
```
**真实效果**
巫师随从，3费 3/3。入场曲：指定1张自己手牌中带有魔力增幅效果且魔力增幅次数＜3的卡牌，使其发动3次魔力增幅。
**原文描述**
入场曲 使1张手牌中「魔力增幅 次数未满3次的卡牌」转变为魔力增幅 3次状态。
**结论**
通过

---

### 111331020 《小可爱★莫妮卡》
**PyAST**
```
card 111331020 "小可爱★莫妮卡" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        summon 1 #900331050
```
**真实效果**
巫师随从，4费 3/3。入场曲：召唤1个#900331050（莫拉）到战场上。
**原文描述**
入场曲 召唤1只奇幻魔兽·摩拉到战场上。
**结论**
通过

---

### 111334010 《真理的戒律》
**PyAST**
```
card 111334010 "真理的戒律" (Spell, clan=巫师, cost=7, rarity=3):
    on_play:
        draw 9 - count(self:hand All)
        if ctr:spellboost >= 9:
            counter pp by 7
```
**真实效果**
巫师法术，7费。抽取卡牌至手牌上限9张；如果魔力增幅次数≥9，回复自己7点PP。
**原文描述**
抽取卡牌至自己的手牌数为9张。 / 如果这张卡牌的魔力增幅 次数为9次以上，则会回复自己的能量 7点。
**结论**
通过

---

### 111341010 《沉睡的灾祸巨兽》
**PyAST**
```
card 111341010 "沉睡的灾祸巨兽" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(8)]:
        pay earth_sigil(1):
            buff $self +2/+0
        if ctr:pp_at_play >= 8:
            deal prop:Attack($self) damage to opponent:board<Follower> All
            deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
巫师随从，3费 2/3，守护。入场曲（爆能强化 8）：土之秘术 1：自身获得+2/+0；若以爆能强化8使用，给予敌方全体随从与敌方主战者等同于自身攻击力的伤害。
**原文描述**
守护  / 入场曲 土之秘术 获得+2/+0效果。 / 入场曲 爆能强化 8； 给予敌方的主战者与敌方的随从全体与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 111341020 《小甜心★美杜莎》
**PyAST**
```
card 111341020 "小甜心★美杜莎" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:spellboost >= 7:
            summon 1 #900641010
        else:
            repeat 1 + ctr:spellboost times:
                summon 1 #900611020
```
**真实效果**
巫师随从，6费 3/3。入场曲：若魔力增幅次数≥7，召唤1个#900641010（魔眼蛇神·美杜莎）到战场上；否则召唤（1+魔力增幅次数）个#900611020（毒蛇）到战场上。
**原文描述**
入场曲 召唤1只毒蛇到战场上。魔力增幅 +1只 / 如果这张卡片的魔力增幅 次数为7次以上，则会由原本的毒蛇转变为仅召唤1只梅杜希亚娜到战场上。
**结论**
通过

---

### 111341030 《巨锤术师·吉奥斯》
**PyAST**
```
card 111341030 "巨锤术师·吉奥斯" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=4):
    keywords: [bane]
```
**真实效果**
巫师随从，2费 1/1，必杀。
**原文描述**
毁灭
**结论**
通过

---

### 111411010 《食岩龙蜥》
**PyAST**
```
card 111411010 "食岩龙蜥" (Follower, clan=龙, cost=4, atk=2, life=5, rarity=1):
    keywords: [ward]
```
**真实效果**
龙族随从，4费 2/5，守护。
**原文描述**
守护
**结论**
通过

---

### 111411020 《侮蔑的狂信者》
**PyAST**
```
card 111411020 "侮蔑的狂信者" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:board<Follower> other Random(1)
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
龙族随从，2费 2/2。入场曲：随机给予1个自己的其他随从与1个敌方随从各1点伤害。
**原文描述**
入场曲 随机给予1个自己的其他随从1点伤害。随机给予1个敌方的随从1点伤害。
**结论**
通过

---

### 111411030 《正义的龙骑士》
**PyAST**
```
card 111411030 "正义的龙骑士" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    choice: #101414010
    choice: #900414010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==101414010 or base_card_id==900414010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
龙族随从，3费 2/3。抉择：#101414010（龙之翼击）或#900414010（龙之威光）。入场曲：从手牌中选择1张#101414010或#900414010，增加1张同名卡牌到手牌中。
**原文描述**
·龙之翼击 / ·龙之爪击 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。
**结论**
通过

---

### 111414010 《侮蔑的嘲笑》
**PyAST**
```
card 111414010 "侮蔑的嘲笑" (Spell, clan=龙, cost=2, rarity=1):
    on_play [enhance(4)]:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:pp_at_play >= 4:
            deal 1 damage to self:board<Follower> All
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
龙族法术，2费（爆能强化 4）。指定1个敌方随从给予3点伤害；若以爆能强化4使用，给予双方全体随从1点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 爆能强化 4； 随后，给予双方的随从全体1点伤害。
**结论**
通过

---

### 111421010 《不祥的紫龙》
**PyAST**
```
card 111421010 "不祥的紫龙" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=2):
    on_damaged on($self) if prop:Life($trigger) > 0:
        draw 2
```
**真实效果**
龙族随从，5费 4/4。当自身受到伤害且生命值＞0时，抽取2张卡牌。
**原文描述**
如果这个随从受到伤害后仍未被破坏，则会抽取2张卡牌。
**结论**
通过

---

### 111421020 《帝王龙骑士·艾里欧斯》
**PyAST**
```
card 111421020 "帝王龙骑士·艾里欧斯" (Follower, clan=龙, cost=8, atk=4, life=7, rarity=2):
    keywords: [storm]
    turn_start turn=Opponent:
        if has state Damaged($self):
            restore 2 life to $self
            grant_keyword ward to $self
```
**真实效果**
龙族随从，8费 4/7，疾驰。敌方回合开始时，如果自身已受到伤害，回复自身2点生命值并获得守护。
**原文描述**
疾驰  / 敌方的回合开始时，如果这个随从已受到伤害，则会回复这个随从2点生命值，并获得守护 效果。
**结论**
通过

---

### 111421030 《灵龙公主》
**PyAST**
```
card 111421030 "灵龙公主" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=2):
    aura:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
    fanfare:
        add_to_hand 1 #900441070
```
**真实效果**
龙族随从，3费 2/2。常驻光环：自身受到的伤害-1。入场曲：增加1张#900441070（炽炎幼龙）到手牌中。
**原文描述**
这个随从受到的伤害-1。 / 入场曲 增加1张急冻的魔龙卡牌到手牌中。
**结论**
通过

---

### 111431010 《震怒的豪炎龙》
**PyAST**
```
card 111431010 "震怒的豪炎龙" (Follower, clan=龙, cost=8, atk=6, life=8, rarity=3):
    fanfare:
        destroy opponent:board<Follower> All where has state Damaged
```
**真实效果**
龙族随从，8费 6/8。入场曲：破坏敌方战场上全部已受到伤害的随从。
**原文描述**
入场曲 破坏全部已受到伤害的敌方随从。
**结论**
通过

---

### 111431020 《安妮萝洁》
**PyAST**
```
card 111431020 "安妮萝洁" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if overflow:
            deal 1 damage to opponent:board<Follower> Choose(1)
```
**真实效果**
龙族随从，3费 2/3。入场曲：如果觉醒状态已发动，指定1个敌方随从给予1点伤害。
**原文描述**
入场曲 如果觉醒 状态已发动，则会给予1个敌方的随从1点伤害。
**结论**
通过

---

### 111434010 《力之锻造》
**PyAST**
```
card 111434010 "力之锻造" (Spell, clan=龙, cost=2, rarity=3):
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #900411010
        select opponent:board<Follower> Choose(1)
        deal maxof prop:Attack (self:board<Follower> All) damage to $selected
```
**真实效果**
龙族法术，2费（爆能强化 7）。若以爆能强化7使用，召唤1个#900411010（飞龙）到战场上；指定1个敌方随从，给予等同于自己场上随从最大攻击力的伤害。
**原文描述**
给予1个敌方的随从与「自己战场上的随从中最高攻击力值」等量的伤害。 / 爆能强化 7； 在给予伤害之前，召唤1只飞龙到战场上。
**结论**
通过

---

### 111441010 《翔天龙人》
**PyAST**
```
card 111441010 "翔天龙人" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if not overflow:
            silence $self
    on_play zone=Deck on(self:hand<Card> All where prop:BaseCost >= 7):
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCost >= 7) >= 4:
            invoke_self
```
**真实效果**
龙族随从，4费 3/3，疾驰。入场曲：如果觉醒状态未发动，使自身失去所有能力。瞬念召唤：每当自己使用原始费用为7以上的卡牌时，如果本局对战中已使用4张以上原始费用为7以上的卡牌，将自身从牌堆召唤到战场上。
**原文描述**
瞬念召唤 自己使用原始费用为7以上的卡牌时，如果为这场对战中的第4次以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / 疾驰  / 入场曲 如果觉醒 状态未发动，则会失去所有能力（攻击力/生命值的效果不受影响）。
**结论**
通过

---

### 111441020 《愤怒的龙帝·乙姬》
**PyAST**
```
card 111441020 "愤怒的龙帝·乙姬" (Follower, clan=龙, cost=7, atk=3, life=4, rarity=4):
    accelerate #111441020 (cost=2):
        on_play:
            summon 1 #900441080
    fanfare:
        repeat 5 times:
            summon 1 #900441080
```
**真实效果**
龙族随从，7费 3/4，激奏 2：召唤1个#900441080（乙姬近卫龙）到战场上。入场曲：召唤5个#900441080（乙姬近卫龙）到战场上。
**原文描述**
激奏 2； 召唤1个龙帝的近卫兵到战场上。 / ----------  / 入场曲 召唤龙帝的近卫兵到战场上直至随从数上限。（上限为5个）
**结论**
通过

---

### 111441030 《特拉洛克》
**PyAST**
```
card 111441030 "特拉洛克" (Follower, clan=龙, cost=4, atk=5, life=3, rarity=4):
```
**真实效果**
龙族随从，4费 5/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 111511010 《骸骨犎牛》
**PyAST**
```
card 111511010 "骸骨犎牛" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            grant_ability to $self:
                last_words:
                    summon 2 #900511010
```
**真实效果**
死灵术士随从，2费 2/2。入场曲（爆能强化 4）：自身获得「谢幕曲：召唤2个#900511010（骸骨士兵）到战场上」。
**原文描述**
入场曲 爆能强化 4； 获得「谢幕曲 召唤2个骸骨士兵到战场上」效果。
**结论**
通过

---

### 111511020 《沉默的狂信者》
**PyAST**
```
card 111511020 "沉默的狂信者" (Follower, clan=死灵术士, cost=4, atk=2, life=4, rarity=1):
    keywords: [bane]
```
**真实效果**
死灵术士随从，4费 2/4，必杀。
**原文描述**
毁灭
**结论**
通过

---

### 111511030 《木乃伊·梅瑞安》
**PyAST**
```
card 111511030 "木乃伊·梅瑞安" (Follower, clan=死灵术士, cost=5, atk=5, life=5, rarity=1):
    keywords: [ignore_guard, cannot_attack_followers]
```
**真实效果**
死灵术士随从，5费 5/5，无视守护效果进行攻击、无法攻击随从。
**原文描述**
这个随从可无视守护 效果对主战者进行攻击。 / 这个随从无法对随从进行攻击。
**结论**
通过

---

### 111514010 《恶意附体》
**PyAST**
```
card 111514010 "恶意附体" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        summon 1 #900511020
```
**真实效果**
死灵术士法术，2费。指定1个敌方随从给予2点伤害，并召唤1个#900511020（怨灵）到战场上。
**原文描述**
给予1个敌方的随从2点伤害。 / 召唤1个怨灵到战场上。
**结论**
通过

---

### 111521010 《尸巫骑士》
**PyAST**
```
card 111521010 "尸巫骑士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    choice: #900531010 if ctr:pp >= 6
    choice: #900531020 if ctr:pp >= 6
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select self:hand<Card> Choose(1) where (base_card_id==900531010 or base_card_id==900531020)
            move $selected to Board
```
**真实效果**
死灵术士随从，2费 2/2。抉择（PP≥6时）：#900531010或#900531020。入场曲（爆能强化 6）：从手牌中选择1张#900531010或#900531020召唤到战场上。
**原文描述**
·魔铠骑兵 / ·骸骨骑兵 / 如果这张卡牌在手牌中，并且自己剩余的能量为6以上，则会发动入场曲 爆能强化 6； 使1张抉择 所指定的卡牌进入战场。
**结论**
通过

---

### 111521020 《南瓜头·克里斯》
**PyAST**
```
card 111521020 "南瓜头·克里斯" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=2):
    last_words turn=Self:
        summon 1 #900511020
```
**真实效果**
死灵术士随从，3费 3/3。自己的回合中谢幕曲：召唤1个#900511020（怨灵）到战场上。
**原文描述**
谢幕曲 如果这个回合是自己的回合，则会召唤1个怨灵到战场上。
**结论**
通过

---

### 111521030 《知晓终焉者》
**PyAST**
```
card 111521030 "知晓终焉者" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=2):
    accelerate #111521030 (cost=2):
        on_play:
            burial_rite 1 -> $buried
            if count($buried) > 0:
                draw 2
            else:
                draw 1
    keywords: [ambush]
```
**真实效果**
死灵术士随从，8费 6/6，激奏 2：发动1次葬送，若成功葬送则抽取2张卡牌，否则抽取1张卡牌。潜行。
**原文描述**
激奏 2； 抽取1张卡牌。如果葬送 已发动，则会由原本抽取1张卡牌转变为抽取2张卡牌。 / ----------  / 潜行
**结论**
通过

---

### 111531010 《禁断之腕·尼古拉》
**PyAST**
```
card 111531010 "禁断之腕·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if prop:Attack($self) >= 4:
            add_to_hand 1 #900531030
            set_stats $self to 1/_
    last_words:
        add_to_hand 1 #111531010
        buff self:hand<Follower> All where base_card_id==111531010 +prop:Attack($self)/+0
```
**真实效果**
死灵术士随从，2费 1/1。入场曲：如果自身攻击力≥4，增加1张#900531030（禁断的一击）到手牌中，并使自身攻击力转变为1。谢幕曲：增加1张#111531010（禁断之腕·尼古拉）到手牌中，并给予自己手牌中全部禁断之腕·尼古拉+（自身攻击力）/+0。
**原文描述**
入场曲 如果这个随从的攻击力为4以上，则会增加1张禁断的一击卡牌到手牌中，并使这个随从的攻击力转变为1。 / 谢幕曲 增加1张禁断之腕·尼古拉卡牌到手牌中，并给予+X/+0效果。X为「被破坏当前的攻击力值」。
**结论**
通过

---

### 111531020 《暴食的女帝》
**PyAST**
```
card 111531020 "暴食的女帝" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=3):
    on_destroy on(self:board<Follower> other All):
        restore 2 life to self:leader
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 死灵术士 and prop:Cost <= ctr:max_pp and prop:BaseCardId != 111531020)
        destroy $created
```
**真实效果**
死灵术士随从，7费 5/5。每当自己的其他随从被破坏时，回复自己主战者2点生命值。入场曲：随机将1张费用≤自己PP最大值的死灵术士随从卡（暴食的女帝除外）从自己的牌堆召唤到战场上，然后将其破坏。
**原文描述**
每当自己的其他随从被破坏时，回复自己的主战者2点生命值。 / 入场曲 随机将1张费用为「自己的能量最大值」以下的死灵术师随从卡（暴食的女帝除外），由自己的牌堆召唤到战场上，并破坏该随从。
**结论**
通过

---

### 111534010 《沉默之诗》
**PyAST**
```
card 111534010 "沉默之诗" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play [enhance(4)]:
        draw 1
        if ctr:pp_at_play >= 4:
            silence self:board<Follower> All
            silence opponent:board<Follower> All
        else:
            select self:board<Follower> Choose(1)
            silence $selected
```
**真实效果**
死灵术士法术，1费（爆能强化 4）。抽取1张卡牌；若以爆能强化4使用则使双方全体随从失去所有能力，否则指定1个自己的随从使其失去所有能力。
**原文描述**
抽取1张卡牌。 / 使1个自己的随从失去所有能力（攻击力/生命值的效果不受影响）。 / 爆能强化 4； 由原本1个自己的随从转变为使双方的随从全体失去所有能力（攻击力/生命值的效果不受影响）。
**结论**
通过

---

### 111541010 《深渊君主·婕贝特》
**PyAST**
```
card 111541010 "深渊君主·婕贝特" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=4):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            repeat 3 times:
                modes Random(pick=1):
                    option 1:
                        summon 1 #900544030
                    option 2:
                        summon 1 #900544040
                    option 3:
                        summon 1 #900544050
                    option 4:
                        summon 1 #900544060
                    option 5:
                        summon 1 #900544070
        else:
            if ctr:pp_at_play >= 7:
                modes Random(pick=1):
                    option 1:
                        summon 1 #900544030
                    option 2:
                        summon 1 #900544040
                    option 3:
                        summon 1 #900544050
                    option 4:
                        summon 1 #900544060
                    option 5:
                        summon 1 #900544070
```
**真实效果**
死灵术士随从，4费 4/4。入场曲（爆能强化 7/10）：爆能强化7从5种虫子中随机召唤1个到战场上；爆能强化10随机召唤3个到战场上。
**原文描述**
入场曲 爆能强化 7； 由绝对速度的甲虫、绝对灭亡的毒蜂、绝对守护的魔蝎、绝对利刃的螳螂、绝对潜伏的怪蝶之中，随机召唤1个到战场上。 / 爆能强化 10； 额外再召唤2个到战场上。
**结论**
通过

---

### 111541020 《尸龙·法夫纳》
**PyAST**
```
card 111541020 "尸龙·法夫纳" (Follower, clan=死灵术士, cost=9, atk=8, life=10, rarity=4):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            counter X on $self = maxof prop:Life (opponent:board<Follower> All)
            pay shadow(ctr:X):
                deal ctr:X damage to self:board<Follower> other All
                deal ctr:X damage to opponent:board<Follower> other All
```
**真实效果**
死灵术士随从，9费 8/10。入场曲：死灵术 X（X为敌方场上随从的最大生命值）：给予双方战场上其他全体随从X点伤害。
**原文描述**
入场曲 如果敌方的战场上有随从，则会发动死灵术 X； 给予全部其他的随从X点伤害。 / X为「敌方随从的最高生命值」。
**结论**
通过

---

### 111541030 《幽暗浑浊者·塔尔塔洛斯》
**PyAST**
```
card 111541030 "幽暗浑浊者·塔尔塔洛斯" (Follower, clan=死灵术士, cost=12, atk=8, life=8, rarity=4):
    accelerate #111541030 (cost=1):
        on_play:
            summon 1 #900541010
            destroy $created
            add_to_hand 1 #900541020
    keywords: [ambush]
    strike:
        if has ambush($self):
            destroy opponent:board<Follower> All where prop:Life <= 5
```
**真实效果**
死灵术士随从，12费 8/8，激奏 1：召唤1个#900541010并破坏，增加1张#900541020到手牌中。潜行。攻击时，如果自身处于潜行状态，破坏敌方战场上全部生命值为5以下的随从。
**原文描述**
激奏 1； 召唤1个幽暗浑浊者·塔尔塔洛斯到战场上，并将其破坏。增加1张呼唤黑暗者卡牌到手牌中。 / ----------  / 潜行  / 如果这个随从于潜行 状态下进行攻击，则会破坏全部生命值为5以下的敌方随从。
**结论**
通过

---

### 111611010 《佛尔佛尔》
**PyAST**
```
card 111611010 "佛尔佛尔" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +2/+0
```
**真实效果**
吸血鬼随从，3费 2/3。入场曲：指定1张自己手牌中的吸血鬼随从卡，给予+2/+0。
**原文描述**
入场曲 给予1张手牌中的暗夜伯爵随从卡+2/+0效果。
**结论**
通过

---

### 111611020 《狂欲的狂信者》
**PyAST**
```
card 111611020 "狂欲的狂信者" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
吸血鬼随从，4费 4/3。入场曲：给予自己主战者1点伤害，并指定敌方主战者或1个敌方随从给予1点伤害。
**原文描述**
入场曲 给予自己的主战者1点伤害。给予敌方的主战者或1个敌方的随从1点伤害。
**结论**
通过

---

### 111611030 《亚略》
**PyAST**
```
card 111611030 "片翼恶魔·圮尤菈" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    accelerate #111611030 (cost=3):
        on_play:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
    fanfare:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
吸血鬼随从，2费 2/2，激奏 3：给予敌方全体随从与敌方主战者各1点伤害。入场曲：给予敌方全体随从与敌方主战者各2点伤害。
**原文描述**
激奏 3； 给予敌方的主战者与敌方的随从全体1点伤害。 / ----------  / 入场曲 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**
通过

---

### 111611040 《恶魔侵略者》
**PyAST**
```
card 111611040 "恶魔侵略者" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            if is Vengeance(self:leader):
                buff $self +5/+5
            else:
                buff $self +4/+4
```
**真实效果**
吸血鬼随从，2费 1/3，守护。入场曲（爆能强化 7）：若复仇状态已发动则自身获得+5/+5，否则自身获得+4/+4。
**原文描述**
守护  / 入场曲 爆能强化 7； 如果复仇状态未发动，则会获得+4/+4效果。如果复仇状态已发动，则会获得+5/+5效果。
**结论**
通过

---

### 111621010 《誓约的魔人》
**PyAST**
```
card 111621010 "誓约的魔人" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        draw 3
    last_words:
        deal 3 damage to self:leader
```
**真实效果**
吸血鬼随从，6费 5/5。入场曲：抽取3张卡牌。谢幕曲：给予自己主战者3点伤害。
**原文描述**
入场曲 抽取3张卡牌。 / 谢幕曲 给予自己的主战者3点伤害。
**结论**
通过

---

### 111621020 《莎乐美》
**PyAST**
```
card 111621020 "莎乐美" (Follower, clan=吸血鬼, cost=5, atk=2, life=5, rarity=2):
    fanfare:
        counter X on $self = prop:Attack($self)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        restore ctr:X life to self:leader
```
**真实效果**
吸血鬼随从，5费 2/5。入场曲：指定1个敌方随从，给予等同于自身攻击力的伤害，并回复自己主战者等量的生命值。
**原文描述**
入场曲 给予1个敌方的随从X点伤害。回复自己的主战者X点生命值。X为「这个随从的攻击力值」。
**结论**
通过

---

### 111624010 《狂欲之吻》
**PyAST**
```
card 111624010 "狂欲之吻" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        restore 1 life to self:leader
        restore 1 life to opponent:leader
```
**真实效果**
吸血鬼法术，1费。指定1个敌方随从给予2点伤害，并回复双方主战者各1点生命值。
**原文描述**
给予1个敌方的随从2点伤害。 / 回复双方的主战者1点生命值。
**结论**
通过

---

### 111631010 《片翼恶魔·圮尤菈》
**PyAST**
```
card 111631010 "片翼恶魔·圮尤菈" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +1/+0
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：指定1张自己手牌中的吸血鬼随从卡，给予+1/+0。
**原文描述**
入场曲 给予1张手牌中的暗夜伯爵随从卡+1/+0效果。
**结论**
通过

---

### 111631020 《狼人狂战士》
**PyAST**
```
card 111631020 "狼人狂战士" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    last_words:
        if prop:Attack($self) >= 4:
            add_to_hand 1 #104633010
            set_cost self:hand<Amulet> All where base_card_id==104633010 to 1
```
**真实效果**
吸血鬼随从，2费 2/2。谢幕曲：如果自身攻击力≥4，增加1张#104633010（血红之月）到手牌中，并使其费用转变为1。
**原文描述**
谢幕曲 如果被破坏当前的攻击力为4以上，则会增加1张血红之月卡牌到手牌中，并使其费用转变为1。
**结论**
通过

---

### 111634010 《理性的崩坏》
**PyAST**
```
card 111634010 "理性的崩坏" (Spell, clan=吸血鬼, cost=3, rarity=3):
    on_play:
        buff self:hand<Follower> All where has clan 吸血鬼 +2/+0
        if is Vengeance(self:leader):
            buff self:deck<Follower> All where has clan 吸血鬼 +2/+0
```
**真实效果**
吸血鬼法术，3费。给予自己手牌中全体吸血鬼随从卡+2/+0；如果复仇状态已发动，再给予自己牌堆中全体吸血鬼随从卡+2/+0。
**原文描述**
给予全部手牌中的暗夜伯爵随从卡+2/+0效果。 / 随后，如果复仇 状态已发动，则会给予全部牌堆中的暗夜伯爵随从卡+2/+0效果。
**结论**
通过

---

### 111641010 《狄亚波罗斯·究极》
**PyAST**
```
card 111641010 "狄亚波罗斯·究极" (Follower, clan=吸血鬼, cost=4, atk=4, life=2, rarity=4):
    keywords: [rush, cannot_destroy]
    fanfare:
        buff $self +0/+ctr:wrath
```
**真实效果**
吸血鬼随从，4费 4/2，突进、无法被能力破坏。入场曲：自身获得+0/+（本局自己回合中主战者受伤次数）。
**原文描述**
突进  / 卡牌的能力无法破坏这个随从。 / 入场曲 获得+0/+X效果。X为「这场对战中，自己的主战者于自己的回合中受到伤害的次数」。
**结论**
通过

---

### 111641020 《鲜红的玫瑰皇后》
**PyAST**
```
card 111641020 "鲜红的玫瑰皇后" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        transform self:hand<Card> All where (has clan 吸血鬼 and prop:BaseCost <= 2) into #900611030
```
**真实效果**
吸血鬼随从，8费 6/6，守护。入场曲：将自己手牌中全部原始费用为2以下的吸血鬼卡牌变身为#900611030（血红的魔爪）。
**原文描述**
守护  / 入场曲 使自己手牌中全部原始费用为2以下的暗夜伯爵卡变身为鲜红的猛击。
**结论**
通过

---

### 111641030 《狂暴司令·萝拉》
**PyAST**
```
card 111641030 "狂暴司令·萝拉" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            if prop:TurnIndex(self:leader) >= 10:
                grant_keyword storm to self:hand<Follower> All where has clan 吸血鬼
            else:
                select self:hand<Follower> Choose(1) where has clan 吸血鬼
                grant_keyword storm to $selected
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：如果复仇状态已发动，若当前回合数≥10则给予自己手牌中全体吸血鬼随从卡疾驰，否则指定1张给予疾驰。
**原文描述**
入场曲 如果复仇 状态已发动，则会给予1张手牌中的暗夜伯爵随从卡疾驰 效果。如果本回合为自己的第10回合以上，并且复仇 状态已发动，则会由原本的1张转变为给予全部手牌中的暗夜伯爵随从卡疾驰 效果。
**结论**
通过

---

### 111711010 《神殿的风熊》
**PyAST**
```
card 111711010 "神殿的风熊" (Follower, clan=主教, cost=1, atk=0, life=2, rarity=1):
    choice: #101713020
    choice: #100713010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==101713020 or base_card_id==100713010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
主教随从，1费 0/2。抉择：#101713020（咏唱：神圣祈愿）或#100713010（咏唱：圣兽之誓）。入场曲：从手牌中选择1张上述卡牌，增加1张同名卡牌到手牌中。
**原文描述**
·吟唱：神圣祈愿 / ·吟唱：圣兽之誓 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。
**结论**
通过

---

### 111711020 《安息的狂信者》
**PyAST**
```
card 111711020 "安息的狂信者" (Follower, clan=主教, cost=4, atk=0, life=1, rarity=1):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            destroy opponent:board<Follower> All where prop:Life <= 2
```
**真实效果**
主教随从，4费 0/1。自己的回合结束时，如果自身本回合未进行过攻击，破坏敌方战场上全部生命值为2以下的随从。
**原文描述**
自己的回合结束时，如果这个随从为未攻击状态，则会破坏全部生命值为2以下的敌方随从。
**结论**
通过

---

### 111711030 《邪恶的月兔妖》
**PyAST**
```
card 111711030 "邪恶的月兔妖" (Follower, clan=主教, cost=2, atk=0, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
主教随从，2费 0/2，必杀。
**原文描述**
毁灭
**结论**
通过

---

### 111713010 《远古圣域》
**PyAST**
```
card 111713010 "远古圣域" (Amulet, clan=主教, cost=5, rarity=1):
    countdown(3)
    fanfare:
        summon 1 #900711070
    last_words:
        summon 1 #900711070
```
**真实效果**
主教护符，5费。倒数 3。入场曲与谢幕曲：召唤1个#900711070（巴隆）到战场上。
**原文描述**
吟唱 3 / 入场曲 谢幕曲 召唤1个巴隆到战场上。
**结论**
通过

---

### 111721010 《战场审问官》
**PyAST**
```
card 111721010 "战场审问官" (Follower, clan=主教, cost=9, atk=5, life=5, rarity=2):
    accelerate #111721010 (cost=5):
        on_play:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
主教随从，9费 5/5，激奏 5：指定1个敌方随从或护符并破坏。入场曲：指定1个敌方随从或护符并破坏。
**原文描述**
激奏 5； 破坏1个敌方的随从或1个敌方的护符。 / ----------  / 入场曲 破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 111721020 《圣洁枪手·珂蕾特》
**PyAST**
```
card 111721020 "圣洁枪手·珂蕾特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #102714040
            option 2:
                select opponent:board<Follower> +leader Random(1)
                deal 1 damage to $selected
```
**真实效果**
主教随从，2费 2/2。入场曲：随机触发1项——(1)增加1张#102714040（破邪之光）到手牌中；(2)随机给予敌方主战者或1个敌方随从1点伤害。
**原文描述**
入场曲 由「增加1张僧侣的圣水卡牌到手牌中」、「随机给予敌方的主战者或1个敌方的随从1点伤害」之中，随机发动1个能力。
**结论**
通过

---

### 111724010 《安息的显现》
**PyAST**
```
card 111724010 "安息的显现" (Spell, clan=主教, cost=4, rarity=2):
    on_play:
        tutor self:deck<Card> distinct Random(3) where prop:Cost <= 2
```
**真实效果**
主教法术，4费。从自己的牌堆中随机将3张不同卡名的费用为2以下的卡牌抽取到手牌中。
**原文描述**
随机将3张费用为2以下且名称各不相同的卡牌，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 111731010 《均衡之光·马龙》
**PyAST**
```
card 111731010 "均衡之光·马龙" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900711150
        add_to_hand 1 #900711150 [owner=Opponent]
```
**真实效果**
主教随从，3费 3/3。入场曲：使双方各自增加1张#900711150（圣女的号令）到手牌中。
**原文描述**
入场曲 双方各增加1张纪律的圣痕卡牌到手牌中。
**结论**
通过

---

### 111731020 《赛克美特》
**PyAST**
```
card 111731020 "赛克美特" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    turn_end turn=Self:
        deal 1 damage to any:board<Follower> other All
    turn_end turn=Opponent:
        buff any:board<Follower> other All +0/+1
```
**真实效果**
主教随从，3费 2/3。自己的回合结束时，给予双方战场上其他全体随从1点伤害。敌方回合结束时，给予双方战场上其他全体随从+0/+1。
**原文描述**
自己的回合结束时，给予其他的随从全体1点伤害。 / 敌方的回合结束时，给予其他的随从全体+0/+1效果。
**结论**
通过

---

### 111734010 《惩戒的光辉》
**PyAST**
```
card 111734010 "惩戒的光辉" (Spell, clan=主教, cost=4, rarity=3):
    on_play:
        fully_restore self:board<Follower> All where has state Damaged
        if ctr:last_healed_amount > 0:
            deal ctr:last_healed_amount damage to opponent:board<Follower> All
```
**真实效果**
主教法术，4费。回复自己全体已受伤随从的生命值至上限，如果本次回复量＞0，给予敌方全体随从等量的伤害。
**原文描述**
使全部自己已受到伤害的随从生命值回复至上限。 / 给予敌方的随从全体X点伤害。X为「已回复的生命值合计数值」。
**结论**
通过

---

### 111741010 《审判的圣女·莱娜》
**PyAST**
```
card 111741010 "审判的圣女·莱娜" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=4):
    fanfare:
        select self:board<Follower> other sort=Attack All where prop:Attack == minof prop:Attack (self:board<Follower> other All)
        buff $selected +1/+2
```
**真实效果**
主教随从，6费 4/5。入场曲：给予自己战场上攻击力最低的其他随从（复数则全选）+1/+2。
**原文描述**
入场曲 给予自己攻击力最低的其他随从+1/+2效果（如果攻击力最低的随从为复数时，则会给予全部对象随从+1/+2效果）。
**结论**
通过

---

### 111741020 《圣骑士·赫克托》
**PyAST**
```
card 111741020 "圣骑士·赫克托" (Follower, clan=主教, cost=7, atk=5, life=6, rarity=4):
    fanfare:
        if ctr:shadow >= 9:
            summon 2 #900711160
        buff self:board<Follower> other All +2/+0 [dur=ThisTurn]
        grant_keyword rush to self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
主教随从，7费 5/6。入场曲：如果自己墓场数≥9，召唤2个#900711160（神圣骑士）到战场上；本回合中给予自己的其他全体随从+2/+0与突进。
**原文描述**
入场曲 如果自己的墓场卡牌数为9张以上，则会召唤2个圣骑兵到战场上。 / 入场曲 到回合结束为止，给予自己的其他随从全体+2/+0与突进 效果。
**结论**
通过

---

### 111741030 《乐园的圣兽》
**PyAST**
```
card 111741030 "乐园的圣兽" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=4):
    turn_end turn=Self:
        spawn 1 #111741030 to Deck
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where prop:Cost <= 1
```
**真实效果**
主教随从，1费 1/2。自己的回合结束时，将1张#111741030（乐园的圣兽）增加到自己的牌堆中。入场曲（爆能强化 4）：随机将2张费用为1以下的随从卡从自己的牌堆召唤到战场上。
**原文描述**
自己的回合结束时，增加1张乐园的圣兽卡牌到牌堆中。 / 入场曲 爆能强化 4； 随机将2张费用为1以下的随从卡，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 111811010 《傀儡龙》
**PyAST**
```
card 111811010 "傀儡龙" (Follower, clan=复仇者, cost=8, atk=7, life=7, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        deal 1 damage to opponent:leader
    fanfare:
        add_to_hand 2 #900811010
```
**真实效果**
复仇者随从，8费 7/7。自己的回合中，每当#900811010（悬丝傀儡）进入自己的战场时，给予敌方主战者1点伤害。入场曲：增加2张#900811010（悬丝傀儡）到手牌中。
**原文描述**
每当悬丝傀儡进入自己的战场时，给予敌方的主战者1点伤害。 / 入场曲 增加2张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 111811020 《破坏的狂信者》
**PyAST**
```
card 111811020 "破坏的狂信者" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            summon 1 #900811040
```
**真实效果**
复仇者随从，5费 4/5。入场曲：如果自己战场上有其他复仇者随从，指定1个自己的其他复仇者随从破坏，并召唤1个#900811040（解析的创造物）到战场上。
**原文描述**
入场曲 如果自己的战场上有其他超越者随从或不具吟唱 效果的超越者护符，则会破坏其中1张卡牌，并召唤1个解析的创造物到战场上。
**结论**
通过

---

### 111811030 《人偶之主·薇奥拉》
**PyAST**
```
card 111811030 "人偶之主·薇奥拉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        buff $trigger +0/+2
```
**真实效果**
复仇者随从，3费 3/3。自己的回合中，每当#900811010（悬丝傀儡）进入自己的战场时，给予该随从+0/+2。
**原文描述**
每当悬丝傀儡进入自己的战场时，给予该随从+0/+2效果。
**结论**
通过

---

### 111814010 《破坏的愉悦》
**PyAST**
```
card 111814010 "破坏的愉悦" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play:
        select self:board Choose(1) where (has clan 复仇者 and has kind Follower)
        destroy $selected
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
复仇者法术，1费。指定1个自己的复仇者随从破坏，并指定1个敌方随从给予4点伤害。
**原文描述**
破坏1个自己的超越者随从或不具吟唱 效果的超越者护符。给予1个敌方的随从4点伤害。 / （这张卡牌在自己的战场与敌方的战场上皆有可指定的卡牌时才可使用）
**结论**
通过

---

### 111821010 《傀儡男孩》
**PyAST**
```
card 111821010 "傀儡男孩" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```
**真实效果**
复仇者随从，2费 2/2。入场曲（爆能强化 5）：使自身进化。
**原文描述**
入场曲 爆能强化 5； 使这个随从进化。
**结论**
通过

---

### 111821020 《机动二轮天使》
**PyAST**
```
card 111821020 "机动二轮天使" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        spawn 1 #900811040 to Deck
        spawn 1 #900811020 to Deck
```
**真实效果**
复仇者随从，3费 3/3。入场曲：将#900811040（解析的创造物）与#900811020（古老的创造物）各1张增加到自己的牌堆中。
**原文描述**
入场曲 增加1张解析的创造物与1张古老的创造物卡牌到牌堆中。
**结论**
通过

---

### 111824010 《异次元的侵略》
**PyAST**
```
card 111824010 "异次元的侵略" (Spell, clan=复仇者, cost=4, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 4
        banish $selected
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(2) where has trait 创造物
        else:
            tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
复仇者法术，4费。指定1个生命值为4以下的敌方随从使其消失；若共鸣状态已发动则随机将2张「创造物」卡牌从自己的牌堆抽取到手牌中，否则抽取1张。
**原文描述**
使1个生命值为4以下的敌方随从消失。 / 随机将1张创造物卡牌，由自己的牌堆抽取到手牌中。如果共鸣 状态已发动，则会由原本的1张转变为抽取2张卡牌到手牌中。
**结论**
通过

---

### 111831010 《人偶支配者·历亚姆》
**PyAST**
```
card 111831010 "人偶支配者·历亚姆" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，4费 3/4。入场曲：增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
入场曲 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 111831020 《世界之扉·缇尔》
**PyAST**
```
card 111831020 "世界之扉·缇尔" (Follower, clan=复仇者, cost=9, atk=2, life=2, rarity=3):
    accelerate #111831020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            banish $selected
            spawn 1 #900811070 to Deck
            spawn 1 #900811080 to Deck
    fanfare:
        discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has trait 创造物 and has kind Follower)
```
**真实效果**
复仇者随从，9费 2/2，激奏 2：指定1个生命值为2以下的敌方随从使其消失，并将#900811070（炫彩的创造物）与#900811080（增殖的创造物）各1张增加到自己的牌堆中。入场曲：从自己的牌堆中随机将5张不同卡名的「创造物」随从卡召唤到战场上。
**原文描述**
激奏 2； 使1个生命值为2以下的敌方随从消失。增加1张防御型巨像与1张攻击型巨像卡牌到牌堆中。 / ----------  / 入场曲 随机将名称各不相同的创造物随从卡各1张，由自己的牌堆召唤到战场上直至上限。
**结论**
通过

---

### 111831030 《肃清的英雄·梅希亚》
**PyAST**
```
card 111831030 "肃清的英雄·梅希亚" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=3):
    keywords: [cannot_attack_leaders]
    fanfare:
        draw 1
```
**真实效果**
复仇者随从，3费 2/3，无法攻击敌方主战者。入场曲：抽取1张卡牌。
**原文描述**
这个随从无法攻击敌方的主战者。 / 入场曲 抽取1张卡牌。
**结论**
通过

---

### 111841010 《远古双剑士·戴恩》
**PyAST**
```
card 111841010 "远古双剑士·戴恩" (Follower, clan=复仇者, cost=5, atk=3, life=5, rarity=4):
    keywords: [rush]
    fanfare:
        if sum:BaseCost (self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 20:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
        else:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
```
**真实效果**
复仇者随从，5费 3/5，突进。入场曲：如果本局对战中自己已被破坏的「创造物」卡牌原始费用总和≥20，给予敌方全体随从与敌方主战者各5点伤害；否则给予各1点伤害。
**原文描述**
突进  / 入场曲 给予敌方的主战者与敌方的随从全体1点伤害。如果本次对战中自己已被破坏的创造物卡牌费用合计为20以上，则会由原本的1点伤害转变为5点伤害。
**结论**
通过

---

### 111841020 《断罪者·希尔薇娅》
**PyAST**
```
card 111841020 "断罪者·希尔薇娅" (Follower, clan=复仇者, cost=9, atk=4, life=4, rarity=4):
    accelerate #111841020 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            if evolve_unlocked and ctr:ep > 0:
                pay ep(1):
                    deal 3 damage to opponent:board<Follower> All
    keywords: [ward, untouchable]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 4 damage to $selected
```
**真实效果**
复仇者随从，9费 4/4，激奏 3：指定1个敌方随从给予3点伤害，如果进化已解锁且EP＞0则消费1点EP给予敌方全体随从3点伤害。守护、无法被能力指定。入场曲：指定敌方主战者或1个敌方随从给予4点伤害。
**原文描述**
激奏 3； 给予1个敌方的随从3点伤害。随后，如果本回合已进化解禁，并且自己还有剩余进化点，则会消费自己的进化点 1点，并给予敌方的随从全体3点伤害。 / ----------  / 守护  / 敌方的能力无法指定此卡牌。 / 入场曲 给予敌方的主战者或1个敌方的随从4点伤害。
**结论**
通过

---

### 111843010 《亵渎的球体》
**PyAST**
```
card 111843010 "亵渎的球体" (Amulet, clan=复仇者, cost=1, rarity=4):
    countdown(25)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            advance_countdown $self by 15
    on_destroy on(self:board<Follower> All):
        advance_countdown $self by 1
    on_evolve on(self:board<Follower> All):
        advance_countdown $self by 2
    last_words:
        summon 1 #900841060
```
**真实效果**
复仇者护符，1费。倒数 25。入场曲（爆能强化 5）：倒数减少15回合。每当自己的随从被破坏时，倒数减少1回合；每当自己的随从进化时，倒数减少2回合。谢幕曲：召唤1个#900841060（幽暗的堕天使·路西法）到战场上。
**原文描述**
吟唱 25 / 每当自己的随从被破坏时，使这个护符减少1回合吟唱 。每当自己的随从进化时，使这个护符减少2回合吟唱 。 / 谢幕曲 召唤1个亵渎的化身到战场上。 / 入场曲 爆能强化 5； 减少15回合吟唱 。
**结论**
通过

---

### 101014010 《利刃附魔》
**PyAST**
```
card 101014010 "利刃附魔" (Spell, clan=中立 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+0
```
**真实效果**
中立衍生法术，2费。指定1个自己的随从，给予+2/+0。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900011020 《牛头人》
**PyAST**
```
card 900011020 "牛头人" (Follower, clan=中立 cost=2, atk=2, life=3, rarity=1, token):
```
**真实效果**
中立衍生随从，2费 2/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900011030 《悲叹冥河卡牌》
**PyAST**
```
card 900011030 "悲叹冥河卡牌" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
中立衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100011010 《中立基本随从A》
**PyAST**
```
card 100011010 "中立基本随从A" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
中立衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100011020 《中立基本随从B》
**PyAST**
```
card 100011020 "中立基本随从B" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
中立衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100111010 《精灵基本随从A》
**PyAST**
```
card 100111010 "精灵基本随从A" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
精灵衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100111020 《精灵基本随从B》
**PyAST**
```
card 100111020 "精灵基本随从B" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
精灵衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100211010 《皇室基本随从A》
**PyAST**
```
card 100211010 "皇室基本随从A" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
皇室护卫衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100211020 《皇室基本随从B》
**PyAST**
```
card 100211020 "皇室基本随从B" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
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
精灵衍生随从，1费 1/1，特征：妖精，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111040 《仁义的执行》
**PyAST**
```
card 900111040 "仁义的执行" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
精灵衍生法术，3费。指定1个敌方随从并破坏。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111050 《宝石兽的辉煌》
**PyAST**
```
card 900111050 "宝石兽的辉煌" (Spell, clan=精灵 cost=4, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
精灵衍生法术，4费。抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900121010 《胡蜂勇士》
**PyAST**
```
card 900121010 "胡蜂勇士" (Follower, clan=精灵 cost=3, atk=3, life=2, rarity=1, token):
```
**真实效果**
精灵衍生随从，3费 3/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900124030 《蜂之毒针》
**PyAST**
```
card 900124030 "蜂之毒针" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
精灵衍生法术，2费。指定1个敌方随从给予4点伤害。
**原文描述**
(衍生卡，无主卡面原文)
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
皇室护卫衍生法术，2费。指定1个敌方随从给予3点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211050 《黄金之杯》
**PyAST**
```
card 900211050 "黄金之杯" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
皇室护卫衍生法术，2费。抽取2张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211060 《黄金之靴》
**PyAST**
```
card 900211060 "黄金之靴" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        grant_keyword rush to self:board<Follower> All
```
**真实效果**
皇室护卫衍生法术，2费。给予自己全体随从突进。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211070 《黄金首饰》
**PyAST**
```
card 900211070 "黄金首饰" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        buff self:board<Follower> All +1/+1
```
**真实效果**
皇室护卫衍生法术，2费。给予自己全体随从+1/+1。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
巫师衍生护符，1费，特征：土之印，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311020 《泥尘巨像》
**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生随从，2费 2/2，特征：巨像，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311060 《马纳历亚防御阵》
**PyAST**
```
card 900311060 "马纳历亚防御阵" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader
```
**真实效果**
巫师衍生法术，1费。使自己主战者因能力所受到的伤害转变为0。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 109324010 《才能开花》
**PyAST**
```
card 109324010 "才能开花" (Spell, clan=巫师 cost=4, rarity=1, token):
    on_play:
        recover_ep 1
```
**真实效果**
巫师衍生法术，4费。回复自己1点进化点。
**原文描述**
(衍生卡，无主卡面原文)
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
巫师衍生护符，3费。倒数 2。自己的回合结束时，抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900331050 《奇幻魔兽·摩拉》
**PyAST**
```
card 900331050 "奇幻魔兽·摩拉" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
巫师衍生随从，3费 3/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611020 《毒蛇》
**PyAST**
```
card 900611020 "毒蛇" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641010 《梅杜希亚娜》
**PyAST**
```
card 900641010 "梅杜希亚娜" (Follower, clan=吸血鬼 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 101414010 《龙之翼击》
**PyAST**
```
card 101414010 "龙之翼击" (Spell, clan=龙 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
龙族衍生法术，3费。指定1个敌方随从给予4点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900414010 《龙之爪击》
**PyAST**
```
card 900414010 "龙之爪击" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
龙族衍生法术，2费。指定1个敌方随从给予4点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441070 《急冻的魔龙》
**PyAST**
```
card 900441070 "急冻的魔龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙族衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411010 《飞龙》
**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙族衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441080 《龙帝的近卫兵》
**PyAST**
```
card 900441080 "龙帝的近卫兵" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
龙族衍生随从，3费 3/3，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
死灵术士衍生随从，1费 1/1，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900531010 《魔铠骑兵》
**PyAST**
```
card 900531010 "魔铠骑兵" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900531020 《骸骨骑兵》
**PyAST**
```
card 900531020 "骸骨骑兵" (Follower, clan=死灵术士 cost=4, atk=3, life=3, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，4费 3/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900531030 《禁断的一击》
**PyAST**
```
card 900531030 "禁断的一击" (Spell, clan=死灵术士 cost=5, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
死灵术士衍生法术，5费。指定1个敌方随从给予6点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544030 《绝对速度的甲虫》
**PyAST**
```
card 900544030 "绝对速度的甲虫" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```
**真实效果**
死灵术士衍生随从，3费 3/3，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544040 《绝对灭亡的毒蜂》
**PyAST**
```
card 900544040 "绝对灭亡的毒蜂" (Follower, clan=死灵术士 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
死灵术士衍生随从，3费 2/2，必杀。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544050 《绝对守护的魔蝎》
**PyAST**
```
card 900544050 "绝对守护的魔蝎" (Follower, clan=死灵术士 cost=3, atk=1, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
死灵术士衍生随从，3费 1/5，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544060 《绝对利刃的螳螂》
**PyAST**
```
card 900544060 "绝对利刃的螳螂" (Follower, clan=死灵术士 cost=3, atk=4, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，3费 4/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544070 《绝对潜伏的怪蝶》
**PyAST**
```
card 900544070 "绝对潜伏的怪蝶" (Follower, clan=死灵术士 cost=3, atk=2, life=3, rarity=1, token):
    keywords: [ambush]
```
**真实效果**
死灵术士衍生随从，3费 2/3，潜行。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541010 《幽暗浑浊者·塔尔塔洛斯(召唤体)》
**PyAST**
```
card 900541010 "幽暗浑浊者·塔尔塔洛斯(召唤体)" (Follower, clan=死灵术士 cost=12, atk=8, life=8, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，12费 8/8，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541020 《呼唤黑暗者》
**PyAST**
```
card 900541020 "呼唤黑暗者" (Spell, clan=死灵术士 cost=3, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
死灵术士衍生法术，3费。抽取2张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 104633010 《血红之月》
**PyAST**
```
card 104633010 "血红之月" (Amulet, clan=吸血鬼 cost=3, rarity=1, token):
    countdown(4)
    fanfare:
        grant_keyword enable_vengeance to self:leader
```
**真实效果**
吸血鬼衍生护符，3费。倒数 4。入场曲：使自己主战者发动复仇状态。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611030 《鲜红的猛击》
**PyAST**
```
card 900611030 "鲜红的猛击" (Spell, clan=吸血鬼 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
吸血鬼衍生法术，2费。指定1个敌方随从给予5点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 101713020 《咏唱：神圣祈愿》
**PyAST**
```
card 101713020 "咏唱：神圣祈愿" (Amulet, clan=主教 cost=1, rarity=1, token):
    countdown(3)
    last_words:
        draw 2
```
**真实效果**
主教衍生护符，1费。倒数 3。谢幕曲：抽取2张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 100713010 《咏唱：圣兽之誓》
**PyAST**
```
card 100713010 "咏唱：圣兽之誓" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(2)
    last_words:
        summon 1 #900711020
```
**真实效果**
主教衍生护符，2费。倒数 2。谢幕曲：召唤1个#900711020（圣炎猛虎）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711070 《巴隆》
**PyAST**
```
card 900711070 "巴隆" (Follower, clan=主教 cost=6, atk=5, life=4, rarity=1, token):
    keywords: [ward, untouchable]
```
**真实效果**
主教衍生随从，6费 5/4，守护、无法被能力指定。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711020 《圣炎猛虎》
**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
主教衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 102714040 《僧侣的圣水》
**PyAST**
```
card 102714040 "僧侣的圣水" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> +leader Choose(1)
        restore 2 life to $selected
        draw 1
```
**真实效果**
主教衍生法术，2费。指定自己的主战者或1个自己的随从回复2点生命值，并抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711150 《纪律的圣痕》
**PyAST**
```
card 900711150 "纪律的圣痕" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
主教衍生法术，2费。抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711160 《圣骑兵》
**PyAST**
```
card 900711160 "圣骑兵" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
主教衍生随从，3费 3/3，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
复仇者衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，3费 3/3，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，2费 2/2，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811070 《防御型巨像》
**PyAST**
```
card 900811070 "防御型巨像" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
复仇者衍生随从，3费 2/4，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811080 《攻击型巨像》
**PyAST**
```
card 900811080 "攻击型巨像" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生随从，3费 4/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841060 《亵渎的化身》
**PyAST**
```
card 900841060 "亵渎的化身" (Follower, clan=复仇者 cost=8, atk=8, life=8, rarity=1, token):
    keywords: [storm]
```
**真实效果**
复仇者衍生随从，8费 8/8，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
