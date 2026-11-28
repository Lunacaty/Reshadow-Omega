# BOS 苍空骑翔 (sv1-bos) 全量检查报告

### 109011010 《苍穹领路人·拉卡姆》
**PyAST**
```
card 109011010 "苍穹领路人·拉卡姆" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=1):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal 3 damage to $opposing
```
**真实效果**
4费3/3。攻击时：若本次攻击的目标不是敌方主战者，则对交战中的随从造成3点伤害。

**原文描述**
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从3点伤害。

**结论**
通过

### 109011020 《时髦三人组·罗艾因》
**PyAST**
```
card 109011020 "时髦三人组·罗艾因" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900011010
```
**真实效果**
3费2/2。入场曲：将1张#900011010加入手牌。

**原文描述**
入场曲 增加1张时髦三人组·艾尔赛姆卡牌到手牌中。

**结论**
通过

### 109014010 《侦探的调查》
**PyAST**
```
card 109014010 "侦探的调查" (Spell, clan=中立, cost=2, rarity=1):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            draw 3
        else:
            draw 1
```
**真实效果**
2费法术。爆能强化6：抽3张牌；否则抽1张牌。

**原文描述**
抽取1张卡牌。 / 爆能强化 6； 由原本的抽取1张卡牌转变为抽取3张。

**结论**
通过

### 109021010 《苍天守护骑士·卡塔莉娜》
**PyAST**
```
card 109021010 "苍天守护骑士·卡塔莉娜" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=2):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
6费4/4。守护；光环：自身受到的伤害上限为3。

**原文描述**
守护  / 这个随从受到的伤害如果为4以上，则会转变为3。

**结论**
通过

### 109023010 《传说揭幕》
**PyAST**
```
card 109023010 "传说揭幕" (Amulet, clan=中立, cost=2, rarity=2):
    countdown(3)
    turn_end turn=Self:
        select self:board<Follower> Random(1)
        buff $selected +0/+1
        grant_keyword bane to $selected
```
**真实效果**
2费护符。倒数3；己方回合结束时：随机选择己方场上1个随从，使其获得+0/+1并获得必杀。

**原文描述**
吟唱 3 / 自己的回合结束时，随机给予1个自己的随从+0/+1与毁灭 效果。

**结论**
通过

### 109031010 《苍蓝少女·露莉亚》
**PyAST**
```
card 109031010 "苍蓝少女·露莉亚" (Follower, clan=中立, cost=2, atk=1, life=1, rarity=3):
    fanfare [enhance(8)]:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:pp_at_play >= 8:
            tutor self:deck<Follower> Random(1) where (has clan 中立 and prop:Cost >= 7)
            counter pp by 7
```
**真实效果**
2费1/1。入场曲（爆能强化8）：自身受到的伤害上限为0（未限次数，永久生效）；若爆能强化8，从己方牌库随机检索1张7费以上的中立随从加入手牌，并恢复7点PP。

**原文描述**
入场曲 获得「下一次受到的伤害转变为0」效果。 / 爆能强化 8； 随机将1张费用为7以上的中立随从卡，由自己的牌堆抽取到手牌中，并回复自己的能量 7点。

**结论**
错误：原文为「下一次受到的伤害转变为0」，PyAST 缺少 charges=1 限制，变成了永久受到伤害上限为0

### 109031020 《究极霸食帝·凯加》
**PyAST**
```
card 109031020 "究极霸食帝·凯加" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=3):
```
**真实效果**
3费2/3。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109034010 《炽天使之剑》
**PyAST**
```
card 109034010 "炽天使之剑" (Spell, clan=中立, cost=2, rarity=3):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
        else:
            select opponent:board Choose(1) where ((has kind Follower and prop:Cost <= 2) or (has kind Amulet and prop:Cost <= 2))
            destroy $selected
```
**真实效果**
2费法术。爆能强化6：选择敌方场上1个随从或护符破坏；否则选择敌方场上1个2费以下的随从或护符破坏。

**原文描述**
破坏1个费用为2以下的敌方随从，或1个费用为2以下的敌方护符。 / 爆能强化 6； 由原本的费用为2以下，转变为破坏1个敌方的随从或1个敌方的护符（无限制费用）。

**结论**
通过

### 109041010 《原初的巴哈姆特》
**PyAST**
```
card 109041010 "原初的巴哈姆特" (Follower, clan=中立, cost=9, atk=8, life=8, rarity=4):
    accelerate #109041010 (cost=7):
        on_play:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
    turn_end turn=Self:
        deal 3 damage to self:board<Follower> other All
        deal 3 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
9费8/8。激奏7：对己方场上所有随从与敌方场上所有随从各造成3点伤害，并对敌方主战者造成1点伤害。己方回合结束时：对己方场上其他所有随从与敌方场上所有随从各造成3点伤害，并对敌方主战者造成1点伤害。

**原文描述**
激奏 7； 给予双方的随从全体3点伤害，并给予敌方的主战者1点伤害。 / ----------  / 自己的回合结束时，给予其他随从全体3点伤害，并给予敌方的主战者1点伤害。

**结论**
通过

### 109041020 《传奇剑斗士》
**PyAST**
```
card 109041020 "传奇剑斗士" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    on_evolve on(self:board<Follower> other All):
        grant_keyword max_attacks_per_turn(2) to $self
    on_play on(self:hand<Spell> All):
        grant_keyword bane to $self
    on_play on(self:hand<Amulet> All):
        grant_keyword rush to $self
    turn_start turn=Self:
        if has max_attacks_per_turn($self) and has bane($self) and has rush($self):
            buff $self +8/+8
```
**真实效果**
2费2/2。己方场上其他随从进化时：自身获得每回合可攻击2次；自己使用法术时：自身获得必杀；自己使用护符时：自身获得突进；己方回合开始时：若自身同时拥有每回合可攻击2次、必杀、突进，则自身获得+8/+8。

**原文描述**
当自己的其他随从进化时，使这个随从获得「1回合中可进行2次攻击」效果。 / 当自己使用法术卡时，使这个随从获得毁灭 效果。 / 当自己使用护符卡时，使这个随从获得突进 效果。 / 自己的回合开始时，如果这个随从拥有「1回合中可进行2次攻击」毁灭 突进 效果，则会获得+8/+8效果。

**结论**
通过

### 109111010 《恶魔之花》
**PyAST**
```
card 109111010 "恶魔之花" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
2费2/1。入场曲：若连击>=3，选择敌方场上1个护符破坏。

**原文描述**
入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会破坏1个敌方的护符。

**结论**
通过

### 109111020 《香格里拉妖精》
**PyAST**
```
card 109111020 "香格里拉妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select self:board<Follower> other Choose(1)
            buff $selected +1/+2
            restore 3 life to self:leader
```
**真实效果**
2费2/2。入场曲（爆能强化5）：若爆能强化5，选择己方场上其他1个随从使其获得+1/+2，并使己方主战者回复3点生命值。

**原文描述**
入场曲 爆能强化 5； 给予1个自己的其他随从+1/+2效果。回复自己的主战者3点生命值。

**结论**
通过

### 109111030 《真菌人》
**PyAST**
```
card 109111030 "真菌人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    keywords: [ambush]
```
**真实效果**
3费2/3。潜行。

**原文描述**
潜行

**结论**
通过

### 109113010 《沉眠的妖精之森》
**PyAST**
```
card 109113010 "沉眠的妖精之森" (Amulet, clan=精灵, cost=1, rarity=1):
    choice: #900113010 if ctr:pp >= 1 and ctr:combo >= 3
    choice: #900113020 if ctr:pp >= 1 and ctr:combo >= 3
    countdown(2)
    turn_end turn=Self:
        add_to_hand 1 #900111010
```
**真实效果**
1费护符。抉择：当PP>=1且连击>=3时，可抉择变为#900113010或#900113020。倒数2；己方回合结束时：将1张#900111010（妖精）加入手牌。

**原文描述**
·妖精的大呵欠 / ·妖精的苏醒 / 如果这张卡牌在手牌中，自己剩余的能量为1以上，并且本回合中已经使用的卡牌数为2张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ———————— / 倒数 2 / 自己的回合结束时，增加1张妖精卡片到手牌中。

**结论**
通过

### 109121010 《神箭的射手·苏提拉》
**PyAST**
```
card 109121010 "神箭的射手·苏提拉" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        draw 1
```
**真实效果**
4费4/3。入场曲：抽1张牌。

**原文描述**
入场曲 抽取1张卡牌。

**结论**
通过

### 109121020 《枯木守卫》
**PyAST**
```
card 109121020 "枯木守卫" (Follower, clan=精灵, cost=5, atk=3, life=6, rarity=2):
    keywords: [ward]
    on_buff:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
5费3/6。守护；自身获得增益时：随机对敌方场上1个随从造成1点伤害。

**原文描述**
守护  / 这个随从的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的随从1点伤害。

**结论**
通过

### 109121030 《枭面巨熊》
**PyAST**
```
card 109121030 "枭面巨熊" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=2):
    keywords: [ambush]
    strike:
        if has ambush($self):
            debuff opponent:board<Follower> All -1/-0
```
**真实效果**
8费6/6。潜行；攻击时：若自身处于潜行状态，使敌方场上所有随从获得-1/-0。

**原文描述**
潜行  / 如果这个随从于潜行 状态下进行攻击，则会给予敌方的随从全体-1/-0效果。

**结论**
通过

### 109131010 《高贵的猫姊妹·暹罗与暹玛》
**PyAST**
```
card 109131010 "高贵的猫姊妹·暹罗与暹玛" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=3):
    choice: #900134010
    choice: #900134020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900134010 or base_card_id==900134020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
3费2/3。抉择：#900134010 或 #900134020；入场曲：选择手牌中1张基础ID为900134010或900134020的卡牌，生成1张其复制加入手牌。

**原文描述**
·暹罗的恶作剧 / ·暹玛的凝视 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 109131020 《天赋的射手·梅提拉》
**PyAST**
```
card 109131020 "天赋的射手·梅提拉" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=3):
    clash:
        draw 1
```
**真实效果**
4费4/3。交战时：抽1张牌。

**原文描述**
交战时 抽取1张卡牌。

**结论**
通过

### 109134010 《乱箭星雨》
**PyAST**
```
card 109134010 "乱箭星雨" (Spell, clan=精灵, cost=4, rarity=3):
    on_play [enhance(10)]:
        counter F on $self = count(self:shadow<Follower> history=DestroyedThisMatch All where base_card_id==900111010)
        repeat 4 + (ctr:F / 2) times:
            if ctr:pp_at_play >= 10:
                deal 1 damage to opponent:leader
            else:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
4费法术。爆能强化10：统计本局中己方被破坏的#900111010（妖精）数量F，重复4 + F/2次：若爆能强化10，对敌方主战者造成1点伤害；否则随机对敌方场上1个随从造成1点伤害。

**原文描述**
对对方随机1个随从造成1点伤害。本能力发动4次。爆能强化 10；改为对对方主战者造成伤害。本次对战中，你每有2个被破坏的妖精，本能力发动次数就+1。

**结论**
通过

### 109141010 《绚丽的纺织者·歌露瓦》
**PyAST**
```
card 109141010 "绚丽的纺织者·歌露瓦" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    fanfare [enhance(8)]:
        grant_ability to self:leader:
            turn_start turn=Self:
                if ctr:wrath >= 4:
                    add_to_hand 2 #900111030
                else:
                    add_to_hand 1 #900111030
        if ctr:pp_at_play >= 8:
            add_to_hand 3 #900111030
            counter pp by 3
```
**真实效果**
5费4/4。入场曲（爆能强化8）：赋予己方主战者能力「己方回合开始时，若ctr:wrath>=4，则将2张#900111030加入手牌，否则将1张#900111030加入手牌」；若爆能强化8，将3张#900111030加入手牌并恢复3点PP。

**原文描述**
入场曲 这场对战中，给予自己的主战者「自己的回合开始时，增加1张丝线卡牌到手牌中。如果上个敌方的回合中自己的主战者受到的总伤害为4以上，则会由原本的1张转变为增加2张到手牌中」效果。主战者无法重复迭加此效果。 / 爆能强化 8； 增加3张丝线卡牌到手牌中，回复自己的能量 3点。

**结论**
错误：原文为「如果上个敌方的回合中自己的主战者受到的总伤害为4以上，则会由原本的1张转变为增加2张」，PyAST 误写为 `ctr:wrath >= 4`

### 109141020 《弑神猎人·塞尔文》
**PyAST**
```
card 109141020 "弑神猎人·塞尔文" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=4):
    accelerate #109141020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
        if ctr:combo >= 5:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
5费3/5。激奏2：选择敌方场上1个随从造成3点伤害。守护；入场曲：若连击>=3，选择敌方场上1个随从造成4点伤害；若连击>=5，对敌方场上所有随从造成2点伤害。

**原文描述**
激奏 2； 给予1个敌方的随从3点伤害。 / ----------  / 守护  / 入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会给予1个敌方的随从4点伤害。如果已经使用的卡牌数为4张以上，则会额外再给予敌方的随从全体2点伤害。

**结论**
通过

### 109141030 《噬天异种》
**PyAST**
```
card 109141030 "噬天异种" (Follower, clan=精灵, cost=9, atk=6, life=4, rarity=4):
    keywords: [storm]
    turn_end turn=Self:
        if ctr:combo >= 7:
            buff self:hand<Follower> All where base_card_id==109141030 +7/+7
```
**真实效果**
9费6/4。疾驰；己方回合结束时：若连击>=7，使手牌中所有《噬天异种》获得+7/+7。

**原文描述**
自己的回合结束时，若本回合使用了7或7张以上的牌，则使你的手牌中的本随从+7/+7。疾驰 

**结论**
通过

### 109211010 《暗影执法者·塔妮亚》
**PyAST**
```
card 109211010 "暗影执法者·塔妮亚" (Follower, clan=皇室护卫, cost=3, atk=3, life=1, rarity=1):
    keywords: [ambush, bane]
```
**真实效果**
3费3/1。潜行、必杀。

**原文描述**
潜行  / 毁灭

**结论**
通过

### 109211020 《华美公主·汀娜》
**PyAST**
```
card 109211020 "华美公主·汀娜" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=1):
    turn_end turn=Self:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
```
**真实效果**
4费3/3。己方回合结束时：从己方牌库随机检索1张1费皇室护卫随从直接召唤到场上。

**原文描述**
自己的回合结束时，随机将1张费用为1的皇家护卫随从卡，由自己的牌堆召唤到战场上。

**结论**
通过

### 109211030 《大商人》
**PyAST**
```
card 109211030 "大商人" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            draw 5 - count(self:hand All)
```
**真实效果**
2费2/2。入场曲（爆能强化7）：若爆能强化7，自身获得+3/+3，并抽牌直到手牌数为5张。

**原文描述**
入场曲 爆能强化 7； 获得+3/+3效果。抽取卡牌至自己的手牌数为5张。

**结论**
通过

### 109214010 《大甩卖》
**PyAST**
```
card 109214010 "大甩卖" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        select self:hand Choose(1)
        discard $selected
        draw 1
        add_to_hand 1 #109223010
```
**真实效果**
1费法术。选择1张手牌舍弃，抽1张牌，将1张#109223010加入手牌。

**原文描述**
舍弃1张自己的手牌。 / 抽取1张卡牌。 / 增加1张历战的兵器卡牌到手牌中。

**结论**
通过

### 109221010 《娇小的圣骑士·夏绿蒂》
**PyAST**
```
card 109221010 "娇小的圣骑士·夏绿蒂" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
```
**真实效果**
3费2/3。守护。

**原文描述**
守护

**结论**
通过

### 109221020 《冷酷佣兵·路西乌斯》
**PyAST**
```
card 109221020 "冷酷佣兵·路西乌斯" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
1费1/1。入场曲（爆能强化5）：若爆能强化5，选择敌方场上1个随从破坏。

**原文描述**
入场曲 爆能强化 5； 破坏1个敌方的随从。

**结论**
通过

### 109223010 《历战的兵器》
**PyAST**
```
card 109223010 "历战的兵器" (Amulet, clan=皇室护卫, cost=2, rarity=2):
    choice: #900223010 if ctr:pp >= 2 and count(self:board<Follower> All where has clan 皇室护卫) > 0
    choice: #900223020 if ctr:pp >= 2 and count(self:board<Follower> All where has clan 皇室护卫) > 0
    countdown(2)
    turn_end turn=Opponent:
        summon 1 #900211010
```
**真实效果**
2费护符。抉择：当PP>=2且己方场上有皇室护卫随从时，可抉择变为#900223010或#900223020。倒数2；敌方回合结束时：召唤1个#900211010。

**原文描述**
·坚韧之盾 / ·锐利之剑 / 如果这张卡牌在手牌中，自己剩余的能量为2以上，并且自己的战场上有皇家护卫随从，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ———————— / 倒数 2 / 敌方的回合结束时，召唤1个骑士到战场上。

**结论**
通过

### 109231010 《神秘特务·蒂伊》
**PyAST**
```
card 109231010 "神秘特务·蒂伊" (Follower, clan=皇室护卫, cost=4, atk=1, life=1, rarity=3):
    choice: #900231030
    choice: #900234010
    keywords: [ambush]
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900231030 or base_card_id==900234010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
4费1/1。抉择：#900231030或#900234010；潜行；入场曲：选择手牌中1张基础ID为900231030或900234010的卡牌，生成1张其复制加入手牌。

**原文描述**
·新人特务·爱娃 / ·潜入搜查 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。 / ----------  / 潜行

**结论**
通过

### 109231020 《翱翔的剑士》
**PyAST**
```
card 109231020 "翱翔的剑士" (Follower, clan=皇室护卫, cost=5, atk=3, life=3, rarity=3):
    keywords: [not_be_attacked]
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        grant_keyword not_be_attacked to $trigger
```
**真实效果**
5费3/3。无法被攻击；己方回合己方士兵随从进场时：使其获得无法被攻击。

**原文描述**
无法对这个随从进行攻击。每当士兵随从进入自己的战场时，给予该随从「无法对这个随从进行攻击」效果。

**结论**
通过

### 109234010 《龙骑士的集结》
**PyAST**
```
card 109234010 "龙骑士的集结" (Spell, clan=皇室护卫, cost=5, rarity=3):
    choice: #900231040
    choice: #900231050
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            repeat 2 times:
                select self:hand<Card> Choose(1) where (base_card_id==900231040 or base_card_id==900231050)
                move $selected to Board
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900231040 or base_card_id==900231050)
            move $selected to Board
```
**真实效果**
5费法术。抉择：#900231040或#900231050；爆能强化8：重复2次从手牌选择1张基础ID为900231040或900231050的卡牌置入战场；否则选择1张置入战场。

**原文描述**
·不屈不挠的骑士·范恩 / ·屠龙的骑士·齐格菲 / ·杰出的双剑士·兰斯洛特 / ·炎帝·帕西瓦尔 / 使1张抉择 所指定的卡牌进入战场。 / 爆能强化 8； 由原本的1张转变为使2张抉择 所指定的卡牌进入战场。

**结论**
通过

### 109241010 《鲜红的穿光·瑟塔》
**PyAST**
```
card 109241010 "鲜红的穿光·瑟塔" (Follower, clan=皇室护卫, cost=6, atk=6, life=5, rarity=4):
    keywords: [rush]
    strike:
        if count(self:hand<Card> All where base_card_id==900241040) == 0 and count(self:board<Follower> All where base_card_id==900241040) == 0:
            add_to_hand 1 #900241040
```
**真实效果**
6费6/5。突进；攻击时：若己方手牌和场上均没有#900241040，则将1张#900241040加入手牌。

**原文描述**
突进  / 攻击时 如果自己的战场上与手牌中没有不灭的群青·贝雅特丽丝，则会增加1张不灭的群青·贝雅特丽丝卡牌到手牌中。

**结论**
通过

### 109241020 《高洁的骑士·雷瑟姆》
**PyAST**
```
card 109241020 "高洁的骑士·雷瑟姆" (Follower, clan=皇室护卫, cost=8, atk=8, life=7, rarity=4):
    accelerate #109241020 (cost=2):
        on_play:
            summon 2 #900211010
    fanfare:
        grant_ability to self:leader:
            on_attack on(self:board<Follower> All):
                if count(self:board<Follower> All where base_card_id==900211010) == 0:
                    summon 1 #900211010
        grant_ability to self:leader:
            on_enter on(self:board<Follower> All where base_card_id==900211010):
                grant_keyword storm to $trigger
```
**真实效果**
8费8/7。激奏2：召唤2个#900211010。入场曲：赋予己方主战者能力「己方随从攻击时，若己方场上没有#900211010，则召唤1个#900211010」与「己方#900211010进场时，使其获得疾驰」。

**原文描述**
激奏 2； 召唤2个骑士到战场上。 / ----------  / 入场曲 这场对战中，给予自己的主战者「自己的随从进行攻击时，如果自己的战场上没有骑士，则会召唤1个骑士到战场上」与「每当原始费用为1的随从进入自己的战场时，给予该随从疾驰 效果」效果。主战者无法重复迭加上述效果。

**结论**
错误：原文为「每当原始费用为1的随从进入自己的战场时，给予该随从疾驰」，PyAST 仅限 `base_card_id==900211010`（骑士），遗漏了其他原始费用为1的随从

### 109241030 《铁拳兽人战士》
**PyAST**
```
card 109241030 "铁拳兽人战士" (Follower, clan=皇室护卫, cost=6, atk=4, life=6, rarity=4):
    fanfare [enhance(9)]:
        tutor self:deck<Follower> Random(1) where has clan 皇室护卫
        if ctr:pp_at_play >= 9:
            reduce_cost $created by 9
        else:
            reduce_cost $created by 2
```
**真实效果**
6费4/6。入场曲（爆能强化9）：从己方牌库随机检索1张皇室护卫随从加入手牌；若爆能强化9，使其费用-9；否则使其费用-2。

**原文描述**
入场曲 随机将1张皇家护卫随卡牌（铁拳兽人战士除外），由自己的牌堆抽取到手牌中，并使该卡牌的费用-2。爆能强化 9； 由原本的费用-2转变为费用-9。

**结论**
错误：原文为「（铁拳兽人战士除外）」，PyAST 检索条件未排除 `base_card_id != 109241030`

### 109311010 《黑魔女·安娜》
**PyAST**
```
card 109311010 "黑魔女·安娜" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    last_words:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
2费2/1。谢幕曲：随机对敌方场上1个随从造成1点伤害。

**原文描述**
谢幕曲 随机给予1个敌方的随从1点伤害。

**结论**
通过

### 109311020 《爱好和平的召唤师》
**PyAST**
```
card 109311020 "爱好和平的召唤师" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=1):
    accelerate #109311020 (cost=2):
        on_play:
            draw 1
    keywords: [ward]
```
**真实效果**
5费4/5。激奏2：抽1张牌。守护。

**原文描述**
激奏 2； 抽取1张卡牌。 / ----------  / 守护

**结论**
通过

### 109314010 《雄伟之枪》
**PyAST**
```
card 109314010 "雄伟之枪" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                select opponent:board<Follower> Choose(1)
                deal 4 damage to $selected
                deal 1 damage to opponent:leader
        else:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
2费法术。若土之印>0，消耗1点土之印，选择敌方场上1个随从造成4点伤害，并对敌方主战者造成1点伤害；否则选择敌方场上1个随从造成2点伤害。

**原文描述**
给予1个敌方的随从2点伤害。 / 土之秘术 由原本的给予1个敌方随从2点伤害转变为4点伤害，并给予敌方的主战者1点伤害。

**结论**
通过

### 109314020 《命运的指引》
**PyAST**
```
card 109314020 "命运的指引" (Spell, clan=巫师, cost=5, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        draw 2
```
**真实效果**
5费法术。魔力增幅：自身费用-1；抽2张牌。

**原文描述**
抽取2张卡牌。 / 魔力增幅 费用-1

**结论**
通过

### 109321010 《暗黑召唤师》
**PyAST**
```
card 109321010 "暗黑召唤师" (Follower, clan=巫师, cost=7, atk=6, life=6, rarity=2):
    choice: #900321030 if prop:DeckCount <= 20
    choice: #900321040 if prop:DeckCount <= 20
    fanfare:
        if prop:DeckCount <= 20:
            select self:hand<Card> Choose(1) where (base_card_id==900321030 or base_card_id==900321040)
            move $selected to Board
```
**真实效果**
7费6/6。抉择：若牌库数<=20，可抉择#900321030或#900321040；入场曲：若牌库数<=20，从手牌选择1张基础ID为900321030或900321040的卡牌置入战场。

**原文描述**
·暗黑奇美拉 / ·暗黑恶魔 / 如果这张卡牌在手牌中，并且自己牌堆中的卡牌张数为20以下，则会发动入场曲 使1张抉择 所指定的卡牌进入战场。

**结论**
通过

### 109321020 《未完的炼金术师·克拉莉丝》
**PyAST**
```
card 109321020 "未完的炼金术师·克拉莉丝" (Follower, clan=巫师, cost=3, atk=3, life=1, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        silence $selected
```
**真实效果**
3费3/1。入场曲：选择敌方场上1个随从使其沉默（消除能力）。

**原文描述**
入场曲 使1个敌方的随从失去所有能力（攻击力/生命值的效果不受影响）。

**结论**
通过

### 109324010 《才能开花》
**PyAST**
```
card 109324010 "才能开花" (Spell, clan=巫师, cost=4, rarity=2):
    on_play:
        recover_ep 1
        if count(self:deck<Card> All) <= 20:
            summon 1 #900311030
```
**真实效果**
4费法术。恢复1点EP；若己方牌库数<=20，召唤1个#900311030。

**原文描述**
回复自己的进化点 1点。 / 如果自己牌堆中的卡牌张数为20以下，则会召唤1个守护者巨像到战场上。

**结论**
通过

### 109331010 《光魔法教师·米兰》
**PyAST**
```
card 109331010 "光魔法教师·米兰" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=3):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900311050
            option 2:
                add_to_hand 1 #900311060
```
**真实效果**
6费3/3。自己使用马纳历亚卡牌时：自身费用-1；入场曲：随机将1张#900311050或#900311060加入手牌。

**原文描述**
每当自己使用马纳历亚卡牌时，使自己手牌中的这张卡牌费用-1。入场曲 由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡牌到手牌中。

**结论**
通过

### 109331020 《开辟的炼金术师·卡莉欧斯托萝》
**PyAST**
```
card 109331020 "开辟的炼金术师·卡莉欧斯托萝" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=3):
    fanfare [enhance(8)]:
        summon 1 #900312010
        if ctr:pp_at_play >= 8:
            recover_ep 1
```
**真实效果**
4费4/3。入场曲（爆能强化8）：召唤1个#900312010；若爆能强化8，恢复1点EP。

**原文描述**
入场曲 召唤1个土之魔片到战场上。 / 爆能强化 8； 回复自己的进化点 1点。

**结论**
通过

### 109332010 《神秘的魔法阵》
**PyAST**
```
card 109332010 "神秘的魔法阵" (Amulet, clan=巫师, cost=1, rarity=3):
    choice: #900332010 if ctr:pp >= 5
    choice: #900332020 if ctr:pp >= 5
```
**真实效果**
1费护符。抉择：当PP>=5时，可抉择变为#900332010或#900332020。

**原文描述**
·紧急召唤 / ·术式结界 / 如果这张卡牌在手牌中，并且自己剩余的能量为5以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 109341010 《神托的妖童·阿鲁鲁麦雅》
**PyAST**
```
card 109341010 "神托的妖童·阿鲁鲁麦雅" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:hand All) >= 6:
                    spellboost self:hand All by 1
                else:
                    draw 6 - count(self:hand All)
```
**真实效果**
6费5/5。入场曲：赋予己方主战者能力「己方回合结束时：若己方手牌数>=6，使己方所有手牌获得1次魔力增幅；否则抽牌直到手牌数为6张」。

**原文描述**
入场曲 这场对战中，给予自己的主战者「自己的回合结束时，如果自己手牌中的卡牌张数为6以上，则会发动魔力增幅 。如果自己手牌中的卡牌张数为5以下，则会抽取卡牌至自己的手牌数为6张」效果。主战者无法重复迭加此效果。

**结论**
通过

### 109341020 《绝望奇美拉》
**PyAST**
```
card 109341020 "绝望奇美拉" (Follower, clan=巫师, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        if ctr:spellboost >= 6:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
        if ctr:spellboost >= 9:
            counter pp by 3
        if ctr:spellboost >= 12:
            grant_keyword storm to $self
```
**真实效果**
6费6/6。入场曲：若魔力增幅>=6，选择敌方场上1个随从造成3点伤害；若魔力增幅>=9，恢复3点PP；若魔力增幅>=12，自身获得疾驰。

**原文描述**
入场曲 如果这张卡牌的魔力增幅 次数为6次以上，则会给予1个敌方的随从3点伤害。 / 如果为9次以上，则会额外再回复自己的能量 3点。 / 如果为12次以上，则会额外再获得疾驰 效果。

**结论**
通过

### 109341030 《屠戮魔女·薇丝帕》
**PyAST**
```
card 109341030 "屠戮魔女·薇丝帕" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=4):
    accelerate #109341030 (cost=2):
        on_play:
            select opponent:board<Follower> +leader Choose(1)
            deal 1 damage to $selected
            summon 1 #105312010
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            deal 1 damage to opponent:leader
```
**真实效果**
4费3/3。激奏2：选择敌方场上1个随从或敌方主战者造成1点伤害，并召唤1个#105312010。入场曲：土之秘术1：选择敌方场上1个随从造成3点伤害，并对敌方主战者造成1点伤害。

**原文描述**
激奏 2； 给予敌方的主战者或1个敌方的随从1点伤害。召唤1个魔女的大锅炉到战场上。---------- 入场曲 土之秘术 给予1个敌方的随从3点伤害，并给予敌方的主战者1点伤害。

**结论**
通过

### 109411010 《屠龙少女》
**PyAST**
```
card 109411010 "屠龙少女" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    strike:
        if prop:Attack($opposing) >= 5:
            grant_keyword bane to $self
```
**真实效果**
2费2/2。攻击时：若交战中随从的攻击力>=5，则自身获得必杀。

**原文描述**
攻击时  如果对攻击力为5以上的随从进行攻击，则会获得毁灭 效果。

**结论**
通过

### 109411020 《巨大长鳍鲔鱼》
**PyAST**
```
card 109411020 "巨大长鳍鲔鱼" (Follower, clan=龙, cost=7, atk=7, life=5, rarity=1):
    last_words:
        restore 3 life to self:leader
```
**真实效果**
7费7/5。谢幕曲：回复己方主战者3点生命值。

**原文描述**
谢幕曲 回复自己的主战者3点生命值。

**结论**
通过

### 109411030 《毒尾巨龙》
**PyAST**
```
card 109411030 "毒尾巨龙" (Follower, clan=龙, cost=3, atk=1, life=3, rarity=1):
    keywords: [bane, ward]
    turn_start turn=Self:
        if overflow:
            remove_keyword cannot_attack from $self
        else:
            grant_keyword cannot_attack to $self
```
**真实效果**
3费1/3。必杀、守护；己方回合开始时：若觉醒状态，移除自身「无法攻击」；否则自身获得「无法攻击」。

**原文描述**
毁灭  / 守护  / 如果觉醒 状态未发动，则这个随从无法进行攻击。

**结论**
通过

### 109414010 《摆尾强袭》
**PyAST**
```
card 109414010 "摆尾强袭" (Spell, clan=龙, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        destroy $selected
        select self:hand<Card> Choose(1) where has clan 龙
        reduce_cost $selected by 1
```
**真实效果**
5费法术。随机破坏敌方场上攻击力最高的1个随从；选择手牌中1张龙族卡牌使其费用-1。

**原文描述**
破坏1个攻击力最高的敌方随从（如果攻击力最高的随从为复数时，则会随机在其中选择1个）。 / 如果自己的手牌中有龙族卡，则会使1张手牌中的龙族卡费用-1。

**结论**
通过

### 109421010 《炎足的丽姬·艾莉纱》
**PyAST**
```
card 109421010 "炎足的丽姬·艾莉纱" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        if overflow:
            grant_ability to $self:
                clash:
                    buff $self +1/+1
```
**真实效果**
3费3/2。突进；入场曲：若觉醒状态，赋予自身「交战时：自身获得+1/+1」。

**原文描述**
突进  / 入场曲 如果觉醒 状态已发动，则会获得「交战时 获得+1/+1效果」效果。

**结论**
通过

### 109421020 《小小幼龙》
**PyAST**
```
card 109421020 "小小幼龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    choice: #900421010 if ctr:pp >= 7
    choice: #900421020 if ctr:pp >= 7
```
**真实效果**
2费2/2。抉择：当PP>=7时，可抉择变为#900421010或#900421020。

**原文描述**
·白鳞之龙 / ·黑鳞之龙 / 如果这张卡牌在手牌中，并且自己剩余的能量为7以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 109423010 《龙之祠堂》
**PyAST**
```
card 109423010 "龙之祠堂" (Amulet, clan=龙, cost=3, rarity=2):
    choice: #900423010 if ctr:pp >= 3 and overflow
    choice: #900423020 if ctr:pp >= 3 and overflow
    countdown(1)
    last_words:
        gain_max_pp 1
```
**真实效果**
3费护符。抉择：当PP>=3且觉醒状态时，可抉择变为#900423010或#900423020。倒数1；谢幕曲：己方PP最大值+1。

**原文描述**
·猛爪践踏 / ·狂风袭卷 / 如果这张卡牌在手牌中，自己剩余的能量为3以上，并且觉醒 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ---------- / 倒数 1 / 谢幕曲 使自己的PP最大值+1。

**结论**
通过

### 109431010 《护国真龙·斯卡塔赫》
**PyAST**
```
card 109431010 "护国真龙·斯卡塔赫" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        if overflow:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
        else:
            deal 2 damage to $self
            gain_max_pp 1
```
**真实效果**
5费5/5。入场曲：若觉醒状态，使己方主战者受到的伤害上限为0；否则对自身造成2点伤害，己方PP最大值+1。

**原文描述**
入场曲 如果觉醒 状态未发动，则会给予这个随从2点伤害，并使自己的能量最大值+1。如果觉醒 状态已发动，则会给予自己的主战者「下一次受到的伤害-2」效果。

**结论**
错误：原文为「给予自己的主战者「下一次受到的伤害-2」效果」，PyAST 误写为永久受到伤害上限为0（`TakenCap amount=0`）

### 109431020 《炎龙使役者》
**PyAST**
```
card 109431020 "炎龙使役者" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #100414020
```
**真实效果**
4费3/3。入场曲：将1张#100414020加入手牌。

**原文描述**
入场曲 增加1张炽热吐息卡牌到手牌中。

**结论**
通过

### 109431030 《波塞冬》
**PyAST**
```
card 109431030 "波塞冬" (Follower, clan=龙, cost=8, atk=5, life=7, rarity=3):
    accelerate #109431030 (cost=2):
        on_play:
            summon 1 #900441050
    fanfare:
        summon 2 #900441050
```
**真实效果**
8费5/7。激奏2：召唤1个#900441050。入场曲：召唤2个#900441050。

**原文描述**
激奏 2；召唤1个波塞冬的士兵到战场上。---------- 入场曲 召唤2个波塞冬的士兵到战场上。

**结论**
通过

### 109441010 《伟大的调停者·佐伊》
**PyAST**
```
card 109441010 "伟大的调停者·佐伊" (Follower, clan=龙, cost=11, atk=7, life=6, rarity=4):
    accelerate #109441010 (cost=1):
        on_play:
            draw 1
            spawn 1 #900441060 to Deck
    keywords: [storm]
    fanfare:
        deal (prop:Life(self:leader) - 1) damage to self:leader
        grant_ability to self:leader [dur=UntilStartOfOwnTurn]:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
11费7/6。激奏1：抽1张牌，将1张#900441060置入牌库。疾驰；入场曲：对己方主战者造成「当前生命值-1」点伤害，赋予己方主战者能力（持续到自己下回合开始）：光环使己方主战者受到的伤害上限为0。

**原文描述**
激奏 1； 抽取1张卡牌。增加1张费用为10，攻击力6/生命值5并且没有激奏 效果的伟大的调停者·佐伊卡牌到牌堆中。 / ----------  / 疾驰  / 入场曲 给予自己的主战者伤害使其生命值转变为1。到下个自己的回合开始为止，给予自己的主战者「自己的主战者受到的伤害皆转变为0」效果。

**结论**
通过

### 109441020 《亚得米勒》
**PyAST**
```
card 109441020 "亚得米勒" (Follower, clan=龙, cost=7, atk=0, life=6, rarity=4):
    accelerate #109441020 (cost=3):
        on_play:
            draw 2
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where not has kind Follower)
        buff $self +ctr:X/+0
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
7费0/6。激奏3：抽2张牌。入场曲：统计本局中己方使用过的非随从卡牌数X，使自身获得+X/+0，选择敌方场上1个随从造成X点伤害。

**原文描述**
激奏 3； 抽取2张卡牌。 / ----------  / 入场曲 获得 +X/+0效果。给予1个敌方的随从X点伤害。X为「自己在这场对战中已使用的非随从卡张数」

**结论**
通过

### 109441030 《终战龙骑士》
**PyAST**
```
card 109441030 "终战龙骑士" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    keywords: [rush]
    strike:
        select self:hand<Card> Random(2) where (has clan 龙 and has kind Follower)
        reduce_cost $selected by 1
        buff $selected +1/+0
```
**真实效果**
6费5/5。突进；攻击时：随机选择手牌中2张龙族随从牌，使其费用-1且获得+1/+0。

**原文描述**
突进 攻击时 随机使2张自己手牌中的龙族随从卡消费-1，攻击力+1。

**结论**
通过

### 109511010 《忧郁的灵媒师》
**PyAST**
```
card 109511010 "忧郁的灵媒师" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=1):
    accelerate #109511010 (cost=1):
        on_play:
            summon 1 #900511020
    fanfare:
        summon 1 #900511020
```
**真实效果**
5费4/4。激奏1：召唤1个#900511020。入场曲：召唤1个#900511020。

**原文描述**
激奏 1； 召唤1个怨灵到战场上。 / ----------  / 入场曲 召唤1个怨灵到战场上。

**结论**
通过

### 109511020 《禁咒的恋人·萨鲁南》
**PyAST**
```
card 109511020 "禁咒的恋人·萨鲁南" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        pay shadow(6):
            select opponent:board<Follower> Choose(1)
            silence $selected
```
**真实效果**
2费2/2。入场曲：死灵术6：选择敌方场上1个随从使其沉默。

**原文描述**
入场曲 死灵术 6； 使1个敌方的随从失去所有能力（攻击力/生命值的效果不受影响）。

**结论**
通过

### 109512010 《黄金之棺》
**PyAST**
```
card 109512010 "黄金之棺" (Amulet, clan=死灵术士, cost=2, rarity=1):
    choice: #900512010 if ctr:pp >= 5
    choice: #900512020 if ctr:pp >= 5
    on_destroy on(self:board<Follower> All):
        destroy $self
    last_words:
        summon 1 #900333010
```
**真实效果**
2费护符。抉择：当PP>=5时，可抉择变为#900512010或#900512020。当己方随从被破坏时：破坏自身。谢幕曲：召唤1个#900333010。

**原文描述**
·禁忌的复生 / ·被藏匿的财宝 / 如果这张卡牌在手牌中，并且自己剩余的能量为5以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ———————— / 当自己的随从被破坏时，则会破坏这个护符。 / 谢幕曲 召唤1个傀儡到战场上。

**结论**
通过

### 109514010 《灵魂转移》
**PyAST**
```
card 109514010 "灵魂转移" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
1费法术。选择己方场上1个随从破坏，抽2张牌。

**原文描述**
破坏1个自己的随从， / 并抽取2张卡牌。

**结论**
通过

### 109521010 《怪物少女·芙兰》
**PyAST**
```
card 109521010 "怪物少女·芙兰" (Follower, clan=死灵术士, cost=3, atk=0, life=1, rarity=2):
    choice: #900521030
    choice: #900524010
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 1 #900521030
            add_to_hand 1 #900524010
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900521030 or base_card_id==900524010)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
3费0/1。抉择：#900521030或#900524010；入场曲（爆能强化7）：若爆能强化7，将#900521030和#900524010各1张加入手牌；否则选择手牌中1张基础ID为900521030或900524010的卡牌，生成1张其复制加入手牌。

**原文描述**
·芙兰的侍从 / ·芙兰的怨念 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。 / 爆能强化 7； 由原本的抉择 转变为增加1张芙兰的侍从与1张芙兰的怨念卡牌到手牌中。

**结论**
通过

### 109521020 《心眼的双葬女·灰淑女》
**PyAST**
```
card 109521020 "心眼的双葬女·灰淑女" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=2):
    keywords: [drain]
```
**真实效果**
2费1/3。吸血。

**原文描述**
虹吸

**结论**
通过

### 109521030 《冥河引路人》
**PyAST**
```
card 109521030 "冥河引路人" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=2):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
4费2/3。入场曲：葬送1张随从，若葬送成功，随机破坏敌方场上1个随从。

**原文描述**
入场曲 如果葬送 已发动，则会随机破坏1个敌方的随从。

**结论**
通过

### 109531010 《复苏的狂战士》
**PyAST**
```
card 109531010 "复苏的狂战士" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=3):
    fanfare [enhance(5)]:
        grant_ability to $self:
            last_words:
                summon 1 #109531010
        if ctr:pp_at_play >= 5:
            grant_ability to $self:
                last_words:
                    deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
3费2/1。入场曲（爆能强化5）：赋予自身「谢幕曲：召唤1个#109531010」；若爆能强化5，额外赋予自身「谢幕曲：随机对敌方场上1个随从造成3点伤害」。

**原文描述**
入场曲 获得「谢幕曲 召唤1个复苏的狂战士到战场上」效果。 / 爆能强化 5； 获得「谢幕曲 随机给予1个敌方的随从3点伤害」效果。

**结论**
通过

### 109531020 《降魔制御者·妲涅雅》
**PyAST**
```
card 109531020 "降魔制御者·妲涅雅" (Follower, clan=死灵术士, cost=2, atk=3, life=1, rarity=3):
    clash:
        deal 1 damage to $opposing
```
**真实效果**
2费3/1。交战时：对交战中的随从造成1点伤害。

**原文描述**
交战时 给予与这个随从交战的敌方随从1点伤害。

**结论**
通过

### 109533010 《尸病之街》
**PyAST**
```
card 109533010 "尸病之街" (Amulet, clan=死灵术士, cost=7, rarity=3):
    countdown(2)
    on_enter on(any:board<Follower> All):
        if prop:BaseCardId($trigger) != 900333010:
            transform $trigger into #900333010
    fanfare:
        transform self:board<Follower> All into #900333010
        transform opponent:board<Follower> All into #900333010
```
**真实效果**
7费护符。倒数2；每当双方随从进场时，若其基础ID不是900333010，则将其变形为#900333010；入场曲：将双方场上所有随从变形为#900333010。

**原文描述**
吟唱 2 / 每当有随从（傀儡除外）进入任一方战场时，使该随从变身为傀儡。 / 入场曲 使双方的随从全体变身为傀儡。

**结论**
通过

### 109541010 《幽想的少女·菲莉》
**PyAST**
```
card 109541010 "幽想的少女·菲莉" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if prop:TurnIndex >= 10:
            burial_rite 2 -> $buried
        if count($buried) > 0:
            grant_keyword max_attacks_per_turn(3) to self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
2费2/2。入场曲：若回合数>=10，葬送2张随从；若葬送成功（>0张），使己方场上其他所有随从本回合获得每回合可攻击3次。

**原文描述**
入场曲 如果本回合为自己的第10回合以上，则会发动2次葬送。如果葬送 已发动2次，则会到回合结束为止，给予自己的其他随从全体「1回合中可进行3次攻击」效果。 / （在幽想的少女·菲莉进入战场后，自己战场上的空位需有2个以上才可发动2次葬送）

**结论**
错误：原文为「如果葬送已发动2次」，PyAST 写成了 `count($buried) > 0`（应为 `>= 2`）

### 109541020 《永远的决斗者·莫迪凯》
**PyAST**
```
card 109541020 "永远的决斗者·莫迪凯" (Follower, clan=死灵术士, cost=10, atk=7, life=7, rarity=4):
    fanfare:
        pay shadow(6):
            evolve $self
```
**真实效果**
10费7/7。入场曲：死灵术6：使自身进化。

**原文描述**
当这个随从因亡者召还 进入战场时，使这个随从进化。 / 入场曲 死灵术 6； 使这个随从进化。

**结论**
错误：原文包含「当这个随从因亡者召还进入战场时，使这个随从进化」，PyAST 遗漏该效果

### 109541030 《格莫瑞》
**PyAST**
```
card 109541030 "格莫瑞" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve self:board<Follower> other All where (not is Evolved)
    turn_end turn=Self:
        grant_ability to self:board<Follower> All where is Evolved:
            last_words:
                draw 1
```
**真实效果**
1费1/1。入场曲（爆能强化6）：若爆能强化6，使己方场上其他所有未进化的随从进化。己方回合结束时：赋予己方场上所有已进化的随从「谢幕曲：抽1张牌」。

**原文描述**
自己的回合结束时，给予全部自己进化后的随从「谢幕曲 抽取1张卡牌」效果。 / 入场曲 爆能强化 6； 使自己未进化的其他随从全部进化。（进化时的能力将无法发动）

**结论**
通过

### 109611010 《艳丽的魅魔》
**PyAST**
```
card 109611010 "艳丽的魅魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #900611010
```
**真实效果**
2费2/2。入场曲（爆能强化4）：若爆能强化4，召唤2个#900611010。

**原文描述**
入场曲 爆能强化 4； 召唤2只丛林蝙蝠到战场上。

**结论**
通过

### 109611020 《试验品·泽赫克》
**PyAST**
```
card 109611020 "试验品·泽赫克" (Follower, clan=吸血鬼, cost=3, atk=4, life=2, rarity=1):
```
**真实效果**
3费4/2。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109611030 《恶魔之手》
**PyAST**
```
card 109611030 "恶魔之手" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 2 damage to opponent:board<Follower> Random(1)
            buff self:board<Follower> other Random(1) +2/+2
```
**真实效果**
4费3/4。入场曲（爆能强化7）：若爆能强化7，随机对敌方场上1个随从造成2点伤害，并随机使己方场上其他1个随从获得+2/+2。

**原文描述**
入场曲 爆能强化 7； 随机给予1个敌方的随从2点伤害，并随机给予1个自己的其他随从+2/+2效果。

**结论**
通过

### 109614010 《血红渴望》
**PyAST**
```
card 109614010 "血红渴望" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        deal 2 damage to self:leader
        recover_ep 1
```
**真实效果**
3费法术。对己方主战者造成2点伤害，恢复1点EP。

**原文描述**
给予自己的主战者2点伤害。 / 回复自己的进化点 1点。

**结论**
通过

### 109621010 《双石恶魔》
**PyAST**
```
card 109621010 "双石恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    choice: #900623030
    choice: #900623040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900623030 or base_card_id==900623040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
2费2/1。抉择：#900623030或#900623040；入场曲：选择手牌中1张基础ID为900623030或900623040的卡牌，生成1张其复制加入手牌。

**原文描述**
·苍炎的魔石 / ·红炎的魔石 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 109621020 《魔晶上尉·伯梅伦》
**PyAST**
```
card 109621020 "魔晶上尉·伯梅伦" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=2):
    keywords: [ward]
```
**真实效果**
6费4/6。守护。

**原文描述**
守护

**结论**
通过

### 109623010 《诡谲的幽暗街道》
**PyAST**
```
card 109623010 "诡谲的幽暗街道" (Amulet, clan=吸血鬼, cost=0, rarity=2):
    choice: #900623010 if ctr:pp >= 2
    choice: #900623020 if ctr:pp >= 2
    countdown(1)
    fanfare:
        deal 1 damage to self:leader
    last_words:
        draw 1
```
**真实效果**
0费护符。抉择：当PP>=2时，可抉择变为#900623010或#900623020。倒数1；入场曲：对己方主战者造成1点伤害；谢幕曲：抽1张牌。

**原文描述**
·暗夜袭击 / ·狂气现形 / 如果这张卡牌在手牌中，并且自己剩余的能量为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ———————— / 倒数 1 / 入场曲 给予自己的主战者1点伤害。 / 谢幕曲 抽取1张卡片。

**结论**
通过

### 109631010 《邪眼恶魔》
**PyAST**
```
card 109631010 "邪眼恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=4, rarity=3):
    accelerate #109631010 (cost=2):
        on_play:
            deal 1 damage to self:leader
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
5费5/4。激奏2：对己方主战者造成1点伤害，选择敌方场上1个随从造成3点伤害。

**原文描述**
激奏 2； 给予自己的主战者1点伤害，并给予1个敌方的随从3点伤害。

**结论**
通过

### 109631020 《幻形的斩姬·娜鲁梅亚》
**PyAST**
```
card 109631020 "幻形的斩姬·娜鲁梅亚" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=3):
    keywords: [bane]
```
**真实效果**
4费4/3。必杀。

**原文描述**
毁灭

**结论**
通过

### 109631030 《基塔布利鲁》
**PyAST**
```
card 109631030 "基塔布利鲁" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=3):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            set_stats $self to (20 - prop:Life(self:leader))/(20 - prop:Life(self:leader))
```
**真实效果**
3费2/3。入场曲（爆能强化9）：若爆能强化9，将自身的攻击力/生命值设为「20-己方主战者当前生命值」。

**原文描述**
入场曲  / 爆能强化 9； 如果自己主战者的生命值为19以下，则使攻击力/生命值分别转变为X。X为「20减去自己主战者生命值后的数值」。

**结论**
错误：原文为「如果自己主战者的生命值为19以下」，PyAST 缺少 `prop:Life(self:leader) <= 19` 条件判断（满血20时会变为0/0）

### 109641010 《狂恋的华铠·薇拉》
**PyAST**
```
card 109641010 "狂恋的华铠·薇拉" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
```
**真实效果**
2费2/2。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109641020 《普尔森》
**PyAST**
```
card 109641020 "普尔森" (Follower, clan=吸血鬼, cost=10, atk=6, life=6, rarity=4):
    accelerate #109641020 (cost=8):
        on_play:
            counter X on $self = count(self:board<Follower> All) + count(self:board<Amulet> All)
            counter M on $self = maxof prop:Cost (self:board<Follower> All)
            destroy self:board<Follower> All
            destroy self:board<Amulet> All
            repeat ctr:X times:
                discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost > ctr:M
    keywords: [storm, bane]
```
**真实效果**
10费6/6。激奏8：统计己方场上随从数+护符数X，以及己方场上随从的最大费用M，破坏己方场上所有随从与护符，重复X次：从己方牌库随机检索1张费用>M的随从召唤到场上。疾驰、必杀。

**原文描述**
激奏 8； 破坏全部自己的随从与全部自己的护符。每破坏1张卡牌，便会随机将1个「费用比该卡牌高的随从」由自己的牌堆召唤到战场上。 / ----------  / 疾驰  / 毁灭

**结论**
错误：原文为「每破坏1张卡牌，便会随机将1个费用比该卡牌高的随从召唤到战场上」，PyAST 按场上随从最大费用M统一检索，且未计入护符费用

### 109641030 《轰雷的贝西摩斯》
**PyAST**
```
card 109641030 "轰雷的贝西摩斯" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
        grant_ability to self:leader:
            turn_start turn=Self:
                counter pp by -3
                lose_this_ability
```
**真实效果**
5费6/6。入场曲：选择敌方场上1个随从或敌方主战者造成3点伤害，赋予己方主战者能力「己方回合开始时：PP减少3，然后失去此能力」。

**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从3点伤害。给予自己的主战者「下个自己的回合开始时，回复的能量值-3」效果。

**结论**
通过

### 109711010 《内向的月兔妖》
**PyAST**
```
card 109711010 "内向的月兔妖" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+0
            grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    turn_end turn=Self:
        restore 2 life to $self
```
**真实效果**
3费2/3。入场曲（爆能强化5）：若爆能强化5，自身获得+2/+0并获得潜行（持续到敌方回合结束）。己方回合结束时：回复自身2点生命值。

**原文描述**
自己的回合结束时，回复这个随从2点生命值。 / 入场曲 爆能强化 5； 获得+2/+0效果。到敌方的回合结束为止，获得潜行 效果。

**结论**
通过

### 109711020 《风之僧侣·海森》
**PyAST**
```
card 109711020 "风之僧侣·海森" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
```
**真实效果**
2费1/3。守护。

**原文描述**
守护

**结论**
通过

### 109711030 《信仰的天使像》
**PyAST**
```
card 109711030 "信仰的天使像" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=1):
    keywords: [ward, cannot_attack]
    on_destroy turn=Self on(self:board<Amulet> All):
        evolve $self
```
**真实效果**
5费5/5。守护、无法攻击；己方回合己方护符被破坏时：使自身进化。

**原文描述**
守护  / 这个随从无法进行攻击。 / 自己的回合中，当自己的护符被破坏时，使这个随从进化。

**结论**
通过

### 109713010 《被封印的法典》
**PyAST**
```
card 109713010 "被封印的法典" (Amulet, clan=主教, cost=1, rarity=1):
    choice: #900713010 if ctr:pp >= 2
    choice: #900713020 if ctr:pp >= 2
```
**真实效果**
1费护符。抉择：当PP>=2时，可抉择变为#900713010或#900713020。

**原文描述**
·神圣的开示 / ·畏忌的开示 / 如果这张卡牌在手牌中，并且自己剩余的能量为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 109721010 《天谴神父》
**PyAST**
```
card 109721010 "天谴神父" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=2):
```
**真实效果**
1费1/1。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109721020 《星迹的朝圣者·苏菲雅》
**PyAST**
```
card 109721020 "星迹的朝圣者·苏菲雅" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
3费2/3。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109724010 《圣之光棱杖击》
**PyAST**
```
card 109724010 "圣之光棱杖击" (Spell, clan=主教, cost=3, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        add_to_hand 1 #108714010
```
**真实效果**
3费法术。选择敌方场上1个随从造成4点伤害，将1张#108714010加入手牌。

**原文描述**
给予1个敌方的随从4点伤害。 / 增加1张圣狮结晶卡牌到手牌中。

**结论**
通过

### 109731010 《圣光牧师·萝蕾娜》
**PyAST**
```
card 109731010 "圣光牧师·萝蕾娜" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
2费2/2。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109731020 《天象之风·佩德拉》
**PyAST**
```
card 109731020 "天象之风·佩德拉" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword not_be_attacked to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
1费1/2。入场曲：选择己方场上其他1个随从使其获得无法被攻击（持续到敌方回合结束）。

**原文描述**
入场曲 到敌方的回合结束为止，给予1个自己的其他随从「无法对这个随从进行攻击」效果。

**结论**
通过

### 109734010 《忒弥斯的肃清》
**PyAST**
```
card 109734010 "忒弥斯的肃清" (Spell, clan=主教, cost=8, rarity=3):
    on_play:
        banish self:board<Follower> All
        banish opponent:board<Follower> All
```
**真实效果**
8费法术。消灭双方场上所有随从。

**原文描述**
使双方战场上的全体随从消失。

**结论**
通过

### 109741010 《七宝石公主·蕾菲尔》
**PyAST**
```
card 109741010 "七宝石公主·蕾菲尔" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                restore 1 life to self:board<Follower> All
```
**真实效果**
6费4/5。守护；入场曲：赋予己方主战者能力「己方回合结束时：回复己方主战者1点生命值，并回复己方场上所有随从1点生命值」。

**原文描述**
守护  / 入场曲 这场对战中，给予自己的主战者「自己的回合结束时，回复自己的主战者与自己的随从全体1点生命值」效果。主战者无法重复迭加此效果。

**结论**
通过

### 109741020 《烈风翼神·迦楼罗》
**PyAST**
```
card 109741020 "烈风翼神·迦楼罗" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=4):
    accelerate #109741020 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
    on_destroy on(self:board<Amulet> All):
        deal 3 damage to opponent:leader
    fanfare:
        advance_countdown self:board<Amulet> All by 3
```
**真实效果**
9费6/6。激奏1：选择己方场上1个护符使其倒数减少1。每当己方护符被破坏时：对敌方主战者造成3点伤害。入场曲：使己方场上所有护符倒数减少3。

**原文描述**
激奏 1； 使1个自己的护符减少1回合吟唱。 / ----------  / 每当自己的护符被破坏时，给予敌方的主战者3点伤害。 / 入场曲 使自己的护符全部减少3回合吟唱。

**结论**
通过

### 109741030 《破灭之神·切契巴瓦》
**PyAST**
```
card 109741030 "破灭之神·切契巴瓦" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=4):
    fanfare:
        discover 5 from self:deck<Amulet> distinct Random(5) offer=5 to Board where has state HasCountdown
        destroy $created
```
**真实效果**
9费6/6。入场曲：从己方牌库随机检索5张不同名的具有倒数的护符召唤到场上，然后破坏这些召唤出来的护符。

**原文描述**
入场曲 随机将名称各不相同并有「吟唱 效果」的护符卡各1张，由自己的牌堆召唤到战场上直至上限。破坏全部因此能力进入战场的护符。

**结论**
通过

### 109811010 《清新的铳士·洁西卡》
**PyAST**
```
card 109811010 "清新的铳士·洁西卡" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 复仇者
        buff $selected +1/+0
        grant_keyword taunt_only_me to $selected
```
**真实效果**
3费3/2。入场曲：选择己方场上其他1个复仇者随从，使其获得+1/+0并获得taunt_only_me（敌方能力只能指定该随从）。

**原文描述**
入场曲 给予1个自己的其他超越者随从+1/+0与「当敌方发动的能力可指定这个随从时，则只能指定这个随从」效果。

**结论**
通过

### 109811020 《古代机械兵》
**PyAST**
```
card 109811020 "古代机械兵" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_keyword ward to $self
```
**真实效果**
2费1/4。己方回合己方创造物随从进场时：自身获得守护。

**原文描述**
当创造物随从进入自己的战场时，使这个随从获得守护 效果。

**结论**
错误：原文不限己方回合，PyAST 多了 `turn=Self` 限制

### 109811030 《恩奇杜》
**PyAST**
```
card 109811030 "恩奇杜" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if prop:DeckCount % 2 == 0:
            add_to_hand 1 #100021030
```
**真实效果**
5费4/4。守护；入场曲：若己方牌库数为偶数，将1张#100021030加入手牌。

**原文描述**
守护  / 入场曲 如果共鸣 状态已发动，则会增加1张吉尔伽美什卡牌到手牌中。

**结论**
通过

### 109813010 《古代自动机械》
**PyAST**
```
card 109813010 "古代自动机械" (Amulet, clan=复仇者, cost=1, rarity=1):
    choice: #900813010 if ctr:pp >= 1 and prop:DeckCount % 2 == 0
    choice: #900813020 if ctr:pp >= 1 and prop:DeckCount % 2 == 0
    countdown(2)
    turn_end turn=Self:
        counter X on $self = rand(1,3)
        if ctr:X == 1:
            spawn 1 #900811030 to Deck
            spawn 1 #900811050 to Deck
        if ctr:X == 2:
            spawn 1 #900811030 to Deck
            spawn 1 #900811060 to Deck
        if ctr:X == 3:
            spawn 1 #900811050 to Deck
            spawn 1 #900811060 to Deck
```
**真实效果**
1费护符。抉择：当PP>=1且己方牌库数为偶数时，可抉择变为#900813010或#900813020。倒数2；己方回合结束时：从#900811030、#900811050、#900811060中随机选择2张不同的牌置入牌库。

**原文描述**
·创造物兵团召集令 / ·创造物的光辉 / 如果这张卡牌在手牌中，自己剩余的能量为1以上，并且共鸣 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ———————— / 吟唱 2 / 自己的回合结束时，由神秘的创造物、绚烂的创造物、精奥的创造物之中，随机增加不同的2张卡片到牌堆中。

**结论**
通过

### 109821010 《异界入侵者·巴吉里斯》
**PyAST**
```
card 109821010 "异界入侵者·巴吉里斯" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=2):
```
**真实效果**
6费5/6。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109821020 《坚立的钢之战士·四郎》
**PyAST**
```
card 109821020 "坚立的钢之战士·四郎" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=2):
    fanfare [enhance(8)]:
        summon 1 #900821030
        if ctr:pp_at_play >= 8:
            advance_countdown self:board<Amulet> All where base_card_id==900821030 by 3
```
**真实效果**
4费4/3。入场曲（爆能强化8）：召唤1个#900821030；若爆能强化8，使己方场上所有#900821030倒数减少3。

**原文描述**
入场曲 召唤1个机美出击指令到战场上。 / 爆能强化 8； 使全部自己的「机美出击指令」减少3回合倒数。

**结论**
通过

### 109824010 《蛮夺的指挥》
**PyAST**
```
card 109824010 "蛮夺的指挥" (Spell, clan=复仇者, cost=5, rarity=2):
    on_play:
        select any:board<Follower> Choose(1) -> $a
        select any:board<Follower> other Choose(1) -> $b
        deal prop:Attack($b) damage to $a
        deal prop:Attack($a) damage to $b
```
**真实效果**
5费法术。选择场上1个随从a和另1个随从b，使b对a造成等于b攻击力的伤害，使a对b造成等于a攻击力的伤害。

**原文描述**
指定2个战场上的随从。 / 给予前者与「后者的攻击力」等量的伤害，并给予后者与「前者的攻击力」等量的伤害。 / （这张卡牌需在战场上有2个以上可指定的随从时才可使用）

**结论**
通过

### 109831010 《帕拉塞尔苏斯》
**PyAST**
```
card 109831010 "帕拉塞尔苏斯" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
2费2/2。无效果（白板）。

**原文描述**
(无)

**结论**
通过

### 109831020 《清新的枪械设计师·库库璐》
**PyAST**
```
card 109831020 "清新的枪械设计师·库库璐" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900821040
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal 2 damage to $opposing
```
**真实效果**
3费3/2。入场曲（爆能强化5）：若爆能强化5，召唤1个#900821040。攻击时：若本次攻击的目标不是敌方主战者，则对交战中的随从造成2点伤害。

**原文描述**
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从2点伤害。入场曲 爆能强化 5； 召唤1个枪炮火药调合师·库姆悠到战场上。

**结论**
通过

### 109834010 《创造物激光炮》
**PyAST**
```
card 109834010 "创造物激光炮" (Spell, clan=复仇者, cost=5, rarity=3):
    on_play:
        select self:hand<Card> Choose(1) where has trait 创造物
        transform $selected into #900834030
        deal 4 damage to opponent:leader
```
**真实效果**
5费法术。选择手牌中1张创造物卡牌变形为#900834030，并对敌方主战者造成4点伤害。

**原文描述**
使1张手牌中的创造物卡牌变身为创造物激光炮。 / 给予敌方的主战者4点伤害。 / （这张卡牌需在自己的手牌中有可指定的创造物卡牌时才可使用）

**结论**
通过

### 109841010 《奋勉的俊秀·席尔瓦》
**PyAST**
```
card 109841010 "奋勉的俊秀·席尔瓦" (Follower, clan=复仇者, cost=7, atk=6, life=5, rarity=4):
    accelerate #109841010 (cost=3):
        on_play:
            select self:hand<Follower> Choose(1) where prop:BaseCost <= 3
            counter X on $self = 1
            move $selected to Board
            grant_keyword rush to $created
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All) max=1:
                    deal 1 damage to opponent:leader
    keywords: [ambush]
```
**真实效果**
7费6/5。激奏3：从手牌选择1张基础费用<=3的随从置入战场并使其获得突进，赋予己方主战者能力「己方随从攻击时（每回合限1次）：对敌方主战者造成1点伤害」。潜行。

**原文描述**
激奏 3； 使1张手牌中原始费用为3以下的随从卡进入战场，并给予该随从突进 效果。这场对战中，给予自己的主战者「当自己的随从进行攻击时，给予敌方的主战者1点伤害（每个自己的回合仅限发动1次）」效果。（如果奋勉的俊秀·席尔瓦的能力发动复数次，则会给予主战者复数个相同的效果。） / ----------  / 潜行

**结论**
通过

### 109841020 《小小布偶师·洛可可》
**PyAST**
```
card 109841020 "小小布偶师·洛可可" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900841040
```
**真实效果**
2费2/2。入场曲（爆能强化5）：若爆能强化5，选择敌方场上1个随从变形为#900841040。

**原文描述**
入场曲 爆能强化 5； 使1个敌方的随从变身为洛可可的泰迪熊。

**结论**
通过

### 109841030 《邪恶之眼》
**PyAST**
```
card 109841030 "邪恶之眼" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=4):
    on_resonance:
        buff $self +2/+2
    strike:
        if prop:Attack($self) >= 10:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
3费2/2。共鸣状态时：自身获得+2/+2；攻击时：若自身攻击力>=10，对敌方场上所有随从与敌方主战者各造成2点伤害。

**原文描述**
每当自己的主战者由非共鸣 状态转变为共鸣 状态时，获得+2/+2效果。攻击时 如果这个随从的攻击力为10以上，则会给予敌方的主战者与敌方的随从全体2点伤害。

**结论**
通过

### 900113010 《妖精的大呵欠》
**PyAST**
```
card 900113010 "妖精的大呵欠" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900113020 《妖精的苏醒》
**PyAST**
```
card 900113020 "妖精的苏醒" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900134010 《暹罗的恶作剧》
**PyAST**
```
card 900134010 "暹罗的恶作剧" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900134020 《暹玛的凝视》
**PyAST**
```
card 900134020 "暹玛的凝视" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900223010 《坚韧之盾》
**PyAST**
```
card 900223010 "坚韧之盾" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900223020 《锐利之剑》
**PyAST**
```
card 900223020 "锐利之剑" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900231030 《新人特务》
**PyAST**
```
card 900231030 "新人特务" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900234010 《爱娃》
**PyAST**
```
card 900234010 "爱娃" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900231040 《不屈不挠的骑士》
**PyAST**
```
card 900231040 "不屈不挠的骑士" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900231050 《范恩》
**PyAST**
```
card 900231050 "范恩" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900321030 《暗黑奇美拉》
**PyAST**
```
card 900321030 "暗黑奇美拉" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900321040 《暗黑恶魔》
**PyAST**
```
card 900321040 "暗黑恶魔" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900332010 《紧急召唤》
**PyAST**
```
card 900332010 "紧急召唤" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900332020 《术式结界》
**PyAST**
```
card 900332020 "术式结界" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900421010 《白鳞之龙》
**PyAST**
```
card 900421010 "白鳞之龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900421020 《黑鳞之龙》
**PyAST**
```
card 900421020 "黑鳞之龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900423010 《猛爪践踏》
**PyAST**
```
card 900423010 "猛爪践踏" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900423020 《狂风袭卷》
**PyAST**
```
card 900423020 "狂风袭卷" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900512010 《禁忌的复生》
**PyAST**
```
card 900512010 "禁忌的复生" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900512020 《被藏匿的财宝》
**PyAST**
```
card 900512020 "被藏匿的财宝" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900521030 《芙兰的侍从》
**PyAST**
```
card 900521030 "芙兰的侍从" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900524010 《芙兰的怨念》
**PyAST**
```
card 900524010 "芙兰的怨念" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900623030 《苍炎的魔石》
**PyAST**
```
card 900623030 "苍炎的魔石" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900623040 《红炎的魔石》
**PyAST**
```
card 900623040 "红炎的魔石" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900623010 《暗夜袭击》
**PyAST**
```
card 900623010 "暗夜袭击" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900623020 《狂气现形》
**PyAST**
```
card 900623020 "狂气现形" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900713010 《神圣的开示》
**PyAST**
```
card 900713010 "神圣的开示" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900713020 《畏忌的开示》
**PyAST**
```
card 900713020 "畏忌的开示" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900813010 《创造物兵团召集令》
**PyAST**
```
card 900813010 "创造物兵团召集令" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900813020 《创造物的光辉》
**PyAST**
```
card 900813020 "创造物的光辉" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2费2/2白板随从（占位Token）。

**原文描述**
(Token 衍生卡)

**结论**
错误：占位Token，未实现真实效果

### 900011010 《时髦三人组·艾尔赛姆》
**PyAST**
```
card 900011010 "时髦三人组·艾尔赛姆" (Follower, clan=中立 cost=3, atk=2, life=2, rarity=1, token):
```
**真实效果**
3费2/2白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
1费1/1妖精随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900111030 《丝线》
**PyAST**
```
card 900111030 "丝线" (Spell, clan=精灵 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
1费法术。选择敌方场上1个随从造成2点伤害。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900211010 《骑士》
**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
1费1/1士兵随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900241040 《不灭的群青·贝雅特丽丝》
**PyAST**
```
card 900241040 "不灭的群青·贝雅特丽丝" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
5费5/5白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
```
**真实效果**
4费3/3巨像随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900311050 《马纳历亚魔弹》
**PyAST**
```
card 900311050 "马纳历亚魔弹" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
2费法术。随机对敌方场上1个随从造成3点伤害。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900311060 《马纳历亚防御阵》
**PyAST**
```
card 900311060 "马纳历亚防御阵" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader
```
**真实效果**
1费法术。使己方主战者受到的能力伤害上限为0。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
1费土之印护符（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 100414020 《炽热吐息》
**PyAST**
```
card 100414020 "炽热吐息" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
1费法术。选择敌方场上1个随从造成2点伤害。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900441050 《波塞冬的士兵》
**PyAST**
```
card 900441050 "波塞冬的士兵" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
3费3/3守护随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900441060 《伟大的调停者·佐伊(10费)》
**PyAST**
```
card 900441060 "伟大的调停者·佐伊(10费)" (Follower, clan=龙 cost=10, atk=6, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
10费6/5疾驰随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
1费1/1疾驰随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900333010 《傀儡》
**PyAST**
```
card 900333010 "傀儡" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1费1/1白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1费1/1白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 100021030 《吉尔伽美什》
**PyAST**
```
card 100021030 "吉尔伽美什" (Follower, clan=中立 cost=8, atk=5, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
8费5/4疾驰随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900811030 《神秘的创造物》
**PyAST**
```
card 900811030 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=1, life=1, rarity=1, token):
    traits: [创造物]
```
**真实效果**
2费1/1创造物随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900811050 《绚烂的创造物》
**PyAST**
```
card 900811050 "绚烂的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
4费4/4创造物随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900821030 《机美出击指令》
**PyAST**
```
card 900821030 "机美出击指令" (Amulet, clan=复仇者 cost=3, rarity=1, token):
    countdown(3)
    turn_end turn=Self:
        summon 1 #900811010
```
**真实效果**
3费护符。倒数3；己方回合结束时：召唤1个#900811010（悬丝傀儡）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900821040 《枪炮火药调合师·库姆悠》
**PyAST**
```
card 900821040 "枪炮火药调合师·库姆悠" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
3费3/3白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900834030 《创造物激光炮(变身后)》
**PyAST**
```
card 900834030 "创造物激光炮(变身后)" (Spell, clan=复仇者 cost=5, rarity=1, token):
    on_play:
        deal 4 damage to opponent:leader
```
**真实效果**
5费法术。对敌方主战者造成4点伤害。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900841040 《洛可可的泰迪熊》
**PyAST**
```
card 900841040 "洛可可的泰迪熊" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
3费3/3白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1费1/1白板随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 105312010 《魔女的大锅炉》
**PyAST**
```
card 105312010 "魔女的大锅炉" (Amulet, clan=巫师, cost=1, rarity=1, token):
    last_words:
        draw 1
```
**真实效果**
1费护符。谢幕曲：抽1张牌。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 108714010 《圣狮结晶》
**PyAST**
```
card 108714010 "圣狮结晶" (Spell, clan=主教, cost=2, rarity=1, token):
    on_play:
        summon 1 #900711140
```
**真实效果**
2费法术。召唤1个#900711140（圣盾天狮）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900711140 《圣盾天狮》
**PyAST**
```
card 900711140 "圣盾天狮" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
4费3/4守护随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

### 900811060 《精奥的创造物》
**PyAST**
```
card 900811060 "精奥的创造物" (Follower, clan=复仇者, cost=4, atk=4, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
4费4/2创造物随从（衍生Token）。

**原文描述**
(Token 衍生卡)

**结论**
通过

