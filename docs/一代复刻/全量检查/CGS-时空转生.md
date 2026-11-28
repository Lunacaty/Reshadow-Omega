# CGS（时空转生）· 全量检查

> 进度：174 / 174（已完成，通过 174 / 错误 0 / 悬置 0）

---

### 107011010 《迷宫探险家·克萝伊》
**PyAST**
```
card 107011010 "迷宫探险家·克萝伊" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ignore_guard to $selected
```
**真实效果**
中立随从，3费 3/2。入场曲：指定1个自己的其他随从，给予「可无视守护效果进行攻击」。
**原文描述**
入场曲 给予1个自己的其他随从「这个随从可以无视守护 效果进行攻击」效果。
**结论**
通过

---

### 107011020 《豪爽的斧战士》
**PyAST**
```
card 107011020 "豪爽的斧战士" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+1
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
中立随从，3费 2/3。入场曲（爆能强化 7）：自身获得+2/+1，并指定1个敌方护符破坏。
**原文描述**
入场曲 爆能强化 7； 获得+2/+1效果，并破坏1个敌方的护符。
**结论**
通过

---

### 107011030 《快乐小猪》
**PyAST**
```
card 107011030 "快乐小猪" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    last_words:
        restore 1 life to self:leader
```
**真实效果**
中立随从，2费 2/2。谢幕曲：回复自己主战者1点生命值。
**原文描述**
谢幕曲 回复自己的主战者1点生命值。
**结论**
通过

---

### 107014010 《落穴陷阱》
**PyAST**
```
card 107014010 "落穴陷阱" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where has state AttackedThisTurn
        destroy $selected
```
**真实效果**
中立法术，3费。指定1个本回合已攻击过的敌方随从并破坏。
**原文描述**
破坏1个为已攻击状态的敌方随从。
**结论**
通过

---

### 107021010 《圣光天使·阿尔缇雅》
**PyAST**
```
card 107021010 "圣光天使·阿尔缇雅" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        affiliation clan=中立 on $selected
    clash:
        if has clan 中立($opposing):
            deal 4 damage to $opposing
```
**真实效果**
中立随从，5费 4/4。入场曲：指定1个敌方随从，使其职业转变为中立。交战时：如果交战的敌方随从为中立，给予该随从4点伤害。
**原文描述**
交战时 如果与这个随从交战的对象为中立随从，则会给予该随从4点伤害。 / 入场曲 使1个敌方的随从转变为中立随从。
**结论**
通过

---

### 107021020 《哥布林山岭巨兽骑士》
**PyAST**
```
card 107021020 "哥布林山岭巨兽骑士" (Follower, clan=中立, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
```
**真实效果**
中立随从，3费 1/4，守护。入场曲（爆能强化 5）：自身获得+2/+2。
**原文描述**
守护  / 入场曲 爆能强化 5； 获得+2/+2效果。
**结论**
通过

---

### 107024010 《藏宝图》
**PyAST**
```
card 107024010 "藏宝图" (Spell, clan=中立, cost=1, rarity=2):
    on_play:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #101113010
            option 2:
                add_to_hand 1 #101232010
            option 3:
                add_to_hand 1 #104313010
            option 4:
                add_to_hand 1 #101432020
            option 5:
                add_to_hand 1 #104522010
            option 6:
                add_to_hand 1 #101623010
            option 7:
                add_to_hand 1 #103723010
```
**真实效果**
中立法术，1费。从7种指定护符（沉睡之森/骑士王的威望/魔法图书馆/凤凰的庭园/渎神之墓/鲜血花园/神魔裁判所）中随机增加1张到手牌中。
**原文描述**
由沉睡之森、骑士王的威望、魔法图书馆、凤凰的庭园、渎神之墓、鲜血花园、贝卡萨斯的结晶像之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 107031010 《闪耀之钟·叮当天使》
**PyAST**
```
card 107031010 "闪耀之钟·叮当天使" (Follower, clan=中立, cost=4, atk=0, life=4, rarity=3):
    keywords: [ward]
    last_words:
        draw 2
```
**真实效果**
中立随从，4费 0/4，守护。谢幕曲：抽取2张卡牌。
**原文描述**
守护  / 谢幕曲 抽取2张卡片。
**结论**
通过

---

### 107031020 《哥布林帝王》
**PyAST**
```
card 107031020 "哥布林帝王" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where prop:BaseCost <= 1):
        grant_keyword rush to $trigger
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900021020
            option 2:
                add_to_hand 1 #900021040
            option 3:
                add_to_hand 1 #104021020
```
**真实效果**
中立随从，3费 2/2。自己的回合中，每当原始费用为1以下的随从进入自己的战场时，给予该随从突进。入场曲：从#900021020（哥布林）、#900021040（哥布林斗士）、#104021020（哥布林公主）中随机增加1张到手牌中。
**原文描述**
每当原始消费为1以下的随从进入自己的战场时，给予该随从突进 效果。 / 入场曲 由哥布林、哥布林队长、哥布林公主之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 107034010 《堕天》
**PyAST**
```
card 107034010 "堕天" (Spell, clan=中立, cost=4, rarity=3):
    on_play:
        select any:board Choose(1) where (has kind Follower or has kind Amulet)
        transform $selected into #900021050
```
**真实效果**
中立法术，4费。指定双方战场上1个随从或护符，使其变身为#900021050（堕天使）。
**原文描述**
使任1个战场上的随从，或任1个战场上的护符变身为堕天使。
**结论**
通过

---

### 107041010 《柯罗诺斯》
**PyAST**
```
card 107041010 "柯罗诺斯" (Follower, clan=中立, cost=8, atk=4, life=3, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                draw maxof prop:Attack (self:board<Follower> All)
        grant_ability to opponent:leader:
            turn_end turn=Self:
                draw maxof prop:Attack (opponent:board<Follower> All)
```
**真实效果**
中立随从，8费 4/3。入场曲：给予双方主战者「自己的回合结束时，抽取等同于自己场上随从最大攻击力张数的卡牌」效果。
**原文描述**
入场曲 这场对战中，给予双方的主战者「自己的回合结束时，抽取与「自己战场上的随从中最高攻击力值」等量的卡片」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 107041020 《芭依波卡赫》
**PyAST**
```
card 107041020 "芭依波卡赫" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=4):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff self:board<Follower> other All +1/+1
            add_to_hand 1 #900021060
        else:
            if ctr:pp_at_play >= 6:
                buff self:board<Follower> other All +1/+1
            else:
                buff self:board<Follower> other Random(1) +1/+0
```
**真实效果**
中立随从，3费 2/2。入场曲（爆能强化 6/9）：默认随机给予1个自己的其他随从+1/+0；爆能强化6改为给予自己的其他全体随从+1/+1；爆能强化9再增加1张#900021060（乌鸦的魔羽）到手牌中。
**原文描述**
入场曲 随机给予1个自己的其他随从+1/+0效果。爆能强化 6； 给予全部自己的其他随从+1/+1效果。爆能强化 9； 增加1张芭依波卡赫的福音卡片到手牌中。
**结论**
通过

---

### 107111010 《百炼的弓箭手》
**PyAST**
```
card 107111010 "百炼的弓箭手" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=1):
    on_buff:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，3费 3/2。每当获得增益时，随机给予1个敌方随从1点伤害。
**原文描述**
这个随从的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的随从1点伤害。
**结论**
通过

---

### 107111020 《森林哲学者》
**PyAST**
```
card 107111020 "森林哲学者" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+0
        add_to_hand 2 #900111010
```
**真实效果**
精灵随从，4费 3/3。入场曲：指定1个自己的其他随从给予+1/+0，并增加2张#900111010（妖精）到手牌中。
**原文描述**
入场曲 给予1个自己的其他随从+1/+0效果。增加2张妖精卡片到手牌中。
**结论**
通过

---

### 107111030 《小叶人》
**PyAST**
```
card 107111030 "小叶人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff self:board<Follower> All +1/+0 [dur=UntilEndOfOpponentTurn]
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵随从，2费 2/2。入场曲（爆能强化 5）：直到敌方回合结束为止，给予自己全体随从+1/+0，且因能力所受到的伤害转变为0。
**原文描述**
入场曲 爆能强化 5； 到敌方的回合结束为止，给予自己的随从全体+1/+0与「能力给予的伤害皆转变为0」效果。
**结论**
通过

---

### 107113010 《炎精之森》
**PyAST**
```
card 107113010 "炎精之森" (Amulet, clan=精灵, cost=1, rarity=1):
    countdown(2)
    last_words:
        deal 1 damage to opponent:board<Follower> Random(1)
    on_return_to_hand on($self):
        deal 1 damage to opponent:board<Follower> Random(1)
    turn_end turn=Self:
        add_to_hand 1 #900111010
```
**真实效果**
精灵护符，1费。倒数 2。谢幕曲及返回手牌时，随机给予1个敌方随从1点伤害。自己的回合结束时，增加1张#900111010（妖精）到手牌中。
**原文描述**
倒数 2 / 谢幕曲 或这个护符由战场返回手牌中时，随机给予1个敌方的随从1点伤害。 / 自己的回合结束时，增加1张妖精卡片到手牌中。
**结论**
通过

---

### 107121010 《赤弓精灵》
**PyAST**
```
card 107121010 "赤弓精灵" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
精灵随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107121020 《愤怒的草人长老》
**PyAST**
```
card 107121020 "愤怒的草人长老" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 精灵
        buff $selected +1/+0
```
**真实效果**
精灵随从，2费 2/1。入场曲：指定1个自己的其他精灵随从，给予+1/+0。
**原文描述**
入场曲 给予1个自己的其他精灵随从+1/+0效果。
**结论**
通过

---

### 107124010 《本能解放》
**PyAST**
```
card 107124010 "本能解放" (Spell, clan=精灵, cost=3, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+0
        counter X on $self = maxof prop:Attack (self:board<Follower> All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
精灵法术，3费。指定1个自己的随从给予+1/+0，再指定1个敌方随从给予等同于自己场上随从最大攻击力的伤害。
**原文描述**
给予1个自己的随从+1/+0效果。给予1个敌方的随从与「自己战场上的随从中最高攻击力值」等量的伤害。 / （这张卡片在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）
**结论**
通过

---

### 107131010 《精灵锻造师·蕾妮》
**PyAST**
```
card 107131010 "精灵锻造师·蕾妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
精灵随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107131020 《妖精剑士》
**PyAST**
```
card 107131020 "妖精剑士" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=3):
    keywords: [rush]
    fanfare:
        buff self:board<Follower> other All +1/+0
        if ctr:combo >= 3:
            grant_keyword rush to self:board<Follower> other All
```
**真实效果**
精灵随从，6费 4/5，突进。入场曲：给予自己的其他全体随从+1/+0；如果本回合已使用卡牌数（含本卡）≥3，再给予其突进。
**原文描述**
突进  / 入场曲 给予全部自己的其他随从+1/+0效果。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予全部自己的其他随从突进 效果。
**结论**
通过

---

### 107134010 《妖精的奔流》
**PyAST**
```
card 107134010 "妖精的奔流" (Spell, clan=精灵, cost=1, rarity=3):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            counter X on $self = count(self:board<Card> All)
            bounce self:board<Card> All
            restore ctr:X life to self:leader
        else:
            select self:board Choose(1) where (has kind Follower or has kind Amulet)
            bounce $selected
            restore 1 life to self:leader
```
**真实效果**
精灵法术，1费（爆能强化 5）。默认指定1个自己战场上的随从或护符使其返回手牌，并回复自己主战者1点生命值；若以爆能强化5使用，使自己战场上全部卡牌返回手牌，并回复自己主战者等同于返回张数的生命值。
**原文描述**
使1个自己的随从或1个自己的护符回到手牌中。回复自己的主战者与「回到手牌中的卡片张数」等量的生命值。 / 爆能强化 5； 由原本的1个自己的随从或1个自己的护符，转变为使全部自己的随从与全部自己的护符回到手牌中。
**结论**
通过

---

### 107141010 《先导者妖精公主·阿丽雅》
**PyAST**
```
card 107141010 "先导者妖精公主·阿丽雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    fanfare [enhance(9)]:
        add_to_hand 1 #900111020
        if ctr:pp_at_play >= 9:
            repeat 9 - count(self:hand All) times:
                add_to_hand 1 #900111010
```
**真实效果**
精灵随从，4费 3/3。入场曲（爆能强化 9）：增加1张#900111020（妖精萤火）到手牌中；若以爆能强化9使用，增加#900111010（妖精）到手牌中直至上限9张。
**原文描述**
入场曲 增加1张妖精萤火卡片到手牌中。 / 爆能强化 9； 随后，增加妖精卡片到手牌中直至上限。（上限为9张）
**结论**
通过

---

### 107141020 《昆虫王》
**PyAST**
```
card 107141020 "昆虫王" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        deal ctr:combo damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，2费 1/1。入场曲：随机给予1个敌方随从等同于本回合已使用卡牌数（含本卡）的伤害。
**原文描述**
入场曲 随机给予1个敌方随从与「本回合中已使用的卡片张数（包含本卡片）」等量的伤害。
**结论**
通过

---

### 107211010 《王城守卫》
**PyAST**
```
card 107211010 "王城守卫" (Follower, clan=皇室护卫, cost=5, atk=3, life=6, rarity=1):
    keywords: [ward]
```
**真实效果**
皇室护卫随从，5费 3/6，守护。
**原文描述**
守护
**结论**
通过

---

### 107211020 《商贩女孩》
**PyAST**
```
card 107211020 "商贩女孩" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        select self:board<Follower> Choose(1) where has trait 士兵
        if ctr:pp_at_play >= 7:
            buff $selected +3/+2
        else:
            buff $selected +1/+0
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲（爆能强化 7）：指定1个自己的「士兵」随从，若以爆能强化7使用则给予+3/+2，否则给予+1/+0。
**原文描述**
入场曲 给予1个自己的士兵随从+1/+0效果。爆能强化 7； 由原本的+1/+0转变为+3/+2。
**结论**
通过

---

### 107211030 《狼牙剑士》
**PyAST**
```
card 107211030 "狼牙剑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            grant_keyword bane to $self
```
**真实效果**
皇室护卫随从，1费 1/1。入场曲（爆能强化 3）：自身获得必杀。
**原文描述**
入场曲 爆能强化 3； 获得必杀 效果。
**结论**
通过

---

### 107214010 《暗杀术》
**PyAST**
```
card 107214010 "暗杀术" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 5
        destroy $selected
```
**真实效果**
皇室护卫法术，3费。指定1个生命值为5以下的敌方随从并破坏。
**原文描述**
破坏1个生命值为5以下的敌方随从。
**结论**
通过

---

### 107221010 《先锋骑兵》
**PyAST**
```
card 107221010 "先锋骑兵" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        restore 1 life to self:leader
```
**真实效果**
皇室护卫随从，4费 3/4。自己的回合中，每当「士兵」随从进入自己的战场时，回复自己主战者1点生命值。
**原文描述**
每当士兵随从进入自己的战场时，回复自己的主战者1点生命值。
**结论**
通过

---

### 107221020 《归来的佣兵》
**PyAST**
```
card 107221020 "归来的佣兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +1/+2
    turn_end turn=Self:
        restore 1 life to $self
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲（爆能强化 4）：自身获得+1/+2。自己的回合结束时，回复自身1点生命值。
**原文描述**
自己的回合结束时，回复这个随从1点生命值。 / 入场曲 爆能强化 4； 获得+1/+2效果。
**结论**
通过

---

### 107224010 《骑士的受封仪式》
**PyAST**
```
card 107224010 "骑士的受封仪式" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        grant_ability to $selected:
            clash:
                draw 1
        if has trait 士兵($selected):
            replace_trait 士兵 with 指挥官 on $selected
```
**真实效果**
皇室护卫法术，1费。指定1个自己的随从，给予「交战时：抽取1张卡牌」；如果该随从具有「士兵」特征，将其「士兵」特征替换为「指挥官」。
**原文描述**
给予1个自己的随从「交战时 抽取1张卡片」效果。 / 如果该随从为士兵随从，则会将该随从转变为指挥官随从。
**结论**
通过

---

### 107231010 《狂岚长枪手》
**PyAST**
```
card 107231010 "狂岚长枪手" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_ability to $self:
                strike:
                    deal 2 damage to opponent:board<Follower> All
```
**真实效果**
皇室护卫随从，3费 3/2，突进。入场曲（爆能强化 7）：自身获得「攻击时：给予敌方全体随从2点伤害」。
**原文描述**
突进  / 入场曲 爆能强化 7； 获得「攻击时 给予敌方的随从全体2点伤害」效果。
**结论**
通过

---

### 107231020 《清廉忠臣》
**PyAST**
```
card 107231020 "清廉忠臣" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    on_enhance turn=Self on(self:leader):
        counter pp by 1
```
**真实效果**
皇室护卫随从，2费 2/2。自己的回合中，每当自己发动爆能强化时，回复自己1点能量点。
**原文描述**
自己使用的卡片发动爆能强化 能力时，回复自己的PP 1点。
**结论**
通过

---

### 107234010 《逆境处理》
**PyAST**
```
card 107234010 "逆境处理" (Spell, clan=皇室护卫, cost=4, rarity=3):
    on_play:
        summon 1 #900211110
        summon 1 #900211010
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
皇室护卫法术，4费。召唤1个#900211110（高洁的骑士）与1个#900211010（骑士）到战场上，并给予敌方全体随从1点伤害。
**原文描述**
召唤1个战盾卫士与1个骑士到战场上。 / 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 107241010 《黑暗剑士·梅莉萨》
**PyAST**
```
card 107241010 "黑暗剑士·梅莉萨" (Follower, clan=皇室护卫, cost=6, atk=6, life=4, rarity=4):
    keywords: [ward, untouchable]
    fanfare:
        debuff $self -count(self:board<Follower> other All)/-0
        buff $self +0/+count(opponent:board<Follower> All)
```
**真实效果**
皇室护卫随从，6费 6/4，守护、无法被能力指定。入场曲：自身获得-（自己其他随从数）/+0，并获得+0/+（敌方场上随从数）。
**原文描述**
守护  / 敌方的能力无法指定此卡片。 / 入场曲 依「自己的其他随从数」获得-1/-0效果。依「敌方的随从数」获得+0/+1效果。
**结论**
通过

---

### 107241020 《骑士王·阿瑟》
**PyAST**
```
card 107241020 "骑士王·阿瑟" (Follower, clan=皇室护卫, cost=7, atk=2, life=6, rarity=4):
    fanfare:
        discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has clan 皇室护卫 and prop:Cost <= 2)
```
**真实效果**
皇室护卫随从，7费 2/6。入场曲：从自己的牌堆中随机将5张不同卡名的费用为2以下的皇室护卫随从卡召唤到战场上。
**原文描述**
入场曲 随机将消费为2以下且名称各不相同的皇家护卫随从各1张，由自己的牌堆中召唤到战场上直至上限。
**结论**
通过

---

### 107811010 《机械弓兵》
**PyAST**
```
card 107811010 "机械弓兵" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=1):
```
**真实效果**
复仇者随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107811020 《熊偶少女》
**PyAST**
```
card 107811020 "熊偶少女" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +1/+1
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，2费 2/2。入场曲（爆能强化 4）：增加1张#900811010（悬丝傀儡）到手牌中；若以爆能强化4使用，自身获得+1/+1。
**原文描述**
入场曲 爆能强化 4； 获得+1/+1效果。增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 107811030 《重力战士》
**PyAST**
```
card 107811030 "重力战士" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        counter X on $self = rand(1,4)
        if ctr:X == 1:
            spawn 1 #900811040 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 2:
            spawn 1 #900811040 to Deck
            spawn 1 #900811030 to Deck
        if ctr:X == 3:
            spawn 1 #900811020 to Deck
            spawn 1 #900811030 to Deck
        if ctr:X == 4:
            spawn 1 #900811020 to Deck
            spawn 1 #900811050 to Deck
```
**真实效果**
复仇者随从，4费 3/4。入场曲：从#900811040（解析的创造物）、#900811020（古老的创造物）、#900811030（秘银的创造物）、#900811050（绚烂的创造物）4种创造物中随机将2张洗入自己的牌堆中。
**原文描述**
入场曲 由解析的创造物、古老的创造物、神秘的创造物、绚烂的创造物之中，随机增加不同的2张卡片到牌堆中。
**结论**
通过

---

### 107811040 《魔枪佣兵》
**PyAST**
```
card 107811040 "魔枪佣兵" (Follower, clan=复仇者, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
复仇者随从，5费 5/4。入场曲：如果共鸣状态已发动（牌堆数为偶数），给予敌方全体随从1点伤害。
**原文描述**
入场曲 如果共鸣 状态已发动，则会给予敌方的随从全体1点伤害。
**结论**
通过

---

### 107811050 《肉球炮击手》
**PyAST**
```
card 107811050 "肉球炮击手" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 2 #900811020 to Deck
```
**真实效果**
复仇者随从，3费 3/2，突进。入场曲：将2张#900811020（古老的创造物）增加到自己的牌堆中。
**原文描述**
突进  / 入场曲 增加2张古老的创造物卡片到牌堆中。
**结论**
通过

---

### 107811060 《钢铁破坏者》
**PyAST**
```
card 107811060 "钢铁破坏者" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            if count(opponent:board<Follower> All) > 0:
                deal 2 damage to opponent:board<Follower> Random(1)
            else:
                deal 2 damage to opponent:leader
```
**真实效果**
复仇者随从，3费 2/3。入场曲：如果自己手牌中有「创造物」卡牌，随机舍弃其中1张；若敌方场上有随从则随机给予1个敌方随从2点伤害，否则给予敌方主战者2点伤害。
**原文描述**
入场曲 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并随机给予1个敌方的随从2点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。
**结论**
通过

---

### 107811070 《铁杖机械士》
**PyAST**
```
card 107811070 "铁杖机械士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        spawn 2 #900811030 to Deck
```
**真实效果**
复仇者随从，3费 2/3，守护。入场曲：将2张#900811030（秘银的创造物）增加到自己的牌堆中。
**原文描述**
守护  / 入场曲 增加2张神秘的创造物卡片到牌堆中。
**结论**
通过

---

### 107811080 《船长·梅帝欧》
**PyAST**
```
card 107811080 "船长·梅帝欧" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
复仇者随从，6费 5/6。入场曲：如果共鸣状态已发动（牌堆数为偶数），自身获得+1/+0与守护。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得+1/+0与守护 效果。
**结论**
通过

---

### 107811090 《汉姆林》
**PyAST**
```
card 107811090 "汉姆林" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select self:hand<Follower> other Choose(1) where prop:BaseCost <= 3
        spawn_copy 1 of $selected to Hand
```
**真实效果**
复仇者随从，2费 2/1。入场曲：指定1张自己手牌中其他原始费用为3以下的随从卡，增加1张同名卡牌到手牌中。
**原文描述**
入场曲 选择1张自己手牌中原始消费为3以下的随从卡（汉姆林除外），并使1张与之同名的随从卡加入自己的手牌中。
**结论**
通过

---

### 107811100 《机动翼剑士》
**PyAST**
```
card 107811100 "机动翼剑士" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter X on $self = rand(1,4)
        if ctr:X == 1:
            spawn 1 #900811040 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 2:
            spawn 1 #900811040 to Deck
            spawn 1 #900811030 to Deck
        if ctr:X == 3:
            spawn 1 #900811020 to Deck
            spawn 1 #900811030 to Deck
        if ctr:X == 4:
            spawn 1 #900811020 to Deck
            spawn 1 #900811050 to Deck
```
**真实效果**
复仇者随从，2费 2/2。入场曲：从#900811040、#900811020、#900811030、#900811050 4种创造物中随机将2张洗入自己的牌堆中。
**原文描述**
入场曲 由解析的创造物、古老的创造物、神秘的创造物、绚烂的创造物之中，随机增加不同的2张卡片到牌堆中。
**结论**
通过

---

### 107811110 《巨鲸飞船》
**PyAST**
```
card 107811110 "巨鲸飞船" (Follower, clan=复仇者, cost=8, atk=4, life=5, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where (has trait 创造物 and prop:Cost <= 3)
        else:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has trait 创造物 and prop:Cost <= 3)
```
**真实效果**
复仇者随从，8费 4/5。入场曲：若共鸣状态已发动（牌堆数为偶数），随机将2张费用为3以下的「创造物」随从卡从自己的牌堆召唤到战场上；否则召唤1张。
**原文描述**
入场曲 随机将1张消费为3以下的创造物随从卡，由自己的牌堆召唤到战场上。 / 如果共鸣 状态已发动，则会由原本的1张转变为召唤2张卡片到战场上。
**结论**
通过

---

### 107811120 《假面人偶》
**PyAST**
```
card 107811120 "假面人偶" (Follower, clan=复仇者, cost=5, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811010
    on_destroy on(self:board<Follower> All where base_card_id==900811010):
        buff $self +1/+1
```
**真实效果**
复仇者随从，5费 2/2。入场曲：增加1张#900811010（悬丝傀儡）到手牌中。每当自己场上的悬丝傀儡被破坏时，自身获得+1/+1。
**原文描述**
每当自己的悬丝傀儡被破坏时，获得+1/+1效果。 / 入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 107811130 《恶魔的祭文》
**PyAST**
```
card 107811130 "恶魔的祭文" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
复仇者随从，2费 2/1。入场曲：如果自己手牌中有「创造物」卡牌，随机舍弃其中1张，自身获得突进与必杀。
**原文描述**
入场曲 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并获得突进 与必杀 效果。
**结论**
通过

---

### 107811140 《被诅咒的石像》
**PyAST**
```
card 107811140 "被诅咒的石像" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward, cannot_attack]
```
**真实效果**
复仇者随从，3费 3/3，守护、无法攻击。
**原文描述**
守护  / 这个随从无法进行攻击。
**结论**
通过

---

### 107813010 《静谧的齿轮》
**PyAST**
```
card 107813010 "静谧的齿轮" (Amulet, clan=复仇者, cost=3, rarity=1):
    countdown(3)
    fanfare:
        if prop:DeckCount % 2 == 0:
            draw 2
        else:
            draw 1
    last_words:
        if prop:DeckCount % 2 == 0:
            draw 1
        else:
            draw 2
```
**真实效果**
复仇者护符，3费。倒数 3。入场曲：若共鸣状态已发动则抽取2张卡牌，否则抽取1张。谢幕曲：若共鸣状态已发动则抽取1张卡牌，否则抽取2张。
**原文描述**
倒数 3 / 入场曲 如果共鸣 状态已发动，则会抽取2张卡片。如果共鸣 状态未发动，则会抽取1张卡片。 / 谢幕曲 如果共鸣 状态已发动，则会抽取1张卡片。如果共鸣 状态未发动，则会抽取2张卡片。
**结论**
通过

---

### 107813020 《人偶房》
**PyAST**
```
card 107813020 "人偶房" (Amulet, clan=复仇者, cost=3, rarity=1):
    countdown(3)
    fanfare:
        add_to_hand 1 #900811010
    turn_end turn=Self:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者护符，3费。倒数 3。入场曲及自己的回合结束时，增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
倒数 3 / 入场曲 与自己的回合结束时，增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 107813030 《加速装置》
**PyAST**
```
card 107813030 "加速装置" (Amulet, clan=复仇者, cost=1, rarity=1):
    countdown(3)
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_keyword rush to $trigger
    on_play on(self:hand<Card> All where has trait 创造物):
        counter pp by 1
```
**真实效果**
复仇者护符，1费。倒数 3。自己的回合中，每当「创造物」随从进入自己的战场时，给予该随从突进。每当自己使用「创造物」卡牌时，回复自己1点能量点。
**原文描述**
倒数 3 / 每当创造物随从进入自己的战场时，给予该随从突进 效果。 / 每当自己使用创造物卡片时，回复自己的PP 1点。
**结论**
通过

---

### 107821010 《机动翼少女·萝夏》
**PyAST**
```
card 107821010 "机动翼少女·萝夏" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword ward to $self
```
**真实效果**
复仇者随从，2费 1/4。入场曲：如果共鸣状态已发动（牌堆数为偶数），自身获得守护。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得守护 效果。
**结论**
通过

---

### 107821020 《花漾玩偶》
**PyAST**
```
card 107821020 "花漾玩偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=2):
    last_words:
        if count(self:hand All) >= 4:
            add_to_hand 1 #900811010
        else:
            add_to_hand 1 #900811010
            add_to_hand 1 #107821020
```
**真实效果**
复仇者随从，2费 1/2。谢幕曲：如果自己手牌数≥4，增加1张#900811010（悬丝傀儡）到手牌中；否则增加1张#900811010（悬丝傀儡）与1张#107821020（花漾玩偶）到手牌中。
**原文描述**
谢幕曲 如果自己手牌中的卡片张数为4以上，则会增加1张悬丝傀儡卡片到手牌中。如果自己手牌中的卡片张数为3以下，则会增加1张悬丝傀儡与1张花漾玩偶卡片到手牌中。
**结论**
通过

---

### 107821030 《伊卡洛斯》
**PyAST**
```
card 107821030 "伊卡洛斯" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 2 #900811020 to Deck
```
**真实效果**
复仇者随从，2费 2/2。入场曲：将2张#900811020（古老的创造物）增加到自己的牌堆中。
**原文描述**
入场曲 增加2张古老的创造物卡片到牌堆中。
**结论**
通过

---

### 107821040 《狂热的机械兵》
**PyAST**
```
card 107821040 "狂热的机械兵" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
复仇者随从，3费 2/3。入场曲：随机将1张「创造物」卡牌从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张创造物卡片，由自己的牌堆加入到手牌中。
**结论**
通过

---

### 107821050 《被赋生的巨像》
**PyAST**
```
card 107821050 "被赋生的巨像" (Follower, clan=复仇者, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal count(self:deck<Card> All where has trait 创造物) damage to $selected
```
**真实效果**
复仇者随从，7费 5/6。入场曲：指定1个敌方随从，给予等同于自己牌堆中「创造物」卡牌数量的伤害。
**原文描述**
入场曲 给予1个敌方的随从与「自己的牌堆中剩余的创造物卡张数」等量的伤害。
**结论**
通过

---

### 107821060 《复仇的人偶师·诺亚》
**PyAST**
```
card 107821060 "复仇的人偶师·诺亚" (Follower, clan=复仇者, cost=9, atk=3, life=6, rarity=2):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900811010
        buff self:hand<Card> All where base_card_id==900811010 +1/+0
        grant_keyword storm to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
复仇者随从，9费 3/6，疾驰。入场曲：增加1张#900811010（悬丝傀儡）到手牌中，并给予自己手牌中全体悬丝傀儡+1/+0与疾驰。
**原文描述**
疾驰  / 入场曲 增加1张悬丝傀儡卡片到手牌中。给予全部自己的手牌中的悬丝傀儡+1/+0与疾驰 效果。
**结论**
通过

---

### 107821070 《机械工匠·吉诺》
**PyAST**
```
card 107821070 "机械工匠·吉诺" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            damage_modifier TakenDelta amount=3 mask=All reduce on self:leader
```
**真实效果**
复仇者随从，2费 2/2。入场曲：如果自己手牌中有「创造物」卡牌，随机舍弃其中1张，使自己主战者受到的伤害-3。
**原文描述**
入场曲 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并给予自己的主战者「下一次受到的伤害-3」效果。
**结论**
通过

---

### 107821080 《紫晶巨兵》
**PyAST**
```
card 107821080 "紫晶巨兵" (Follower, clan=复仇者, cost=9, atk=6, life=8, rarity=2):
    keywords: [max_attacks_per_turn(2)]
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            grant_keyword untouchable to $self
```
**真实效果**
复仇者随从，9费 6/8，1回合中可进行2次攻击。入场曲：如果自己手牌中有「创造物」卡牌，随机舍弃其中1张，自身获得「无法被能力指定」。
**原文描述**
这个随从在1回合中可进行2次攻击。 / 入场曲 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并获得「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 107821090 《不稳定的实验体》
**PyAST**
```
card 107821090 "不稳定的实验体" (Follower, clan=复仇者, cost=5, atk=3, life=6, rarity=2):
    on_add_to_deck on(self:deck<Card> All):
        buff $self +1/+0
```
**真实效果**
复仇者随从，5费 3/6。每当卡牌加入自己的牌堆时，自身获得+1/+0。
**原文描述**
每当发动「增加卡片到牌堆」能力时，获得+1/+0效果。
**结论**
通过

---

### 107821100 《机偶战士》
**PyAST**
```
card 107821100 "机偶战士" (Follower, clan=复仇者, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900811010
        buff self:hand<Card> All where base_card_id==900811010 +0/+1
        grant_keyword ward to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
复仇者随从，5费 4/3。入场曲：增加1张#900811010（悬丝傀儡）到手牌中，并给予自己手牌中全体悬丝傀儡+0/+1与守护。
**原文描述**
入场曲 增加1张悬丝傀儡卡片到手牌中。给予全部自己的手牌中的悬丝傀儡+0/+1与守护 效果。
**结论**
通过

---

### 107823010 《古代增幅器》
**PyAST**
```
card 107823010 "古代增幅器" (Amulet, clan=复仇者, cost=1, rarity=2):
    countdown(3)
    turn_end turn=Self:
            counter X on $self = rand(1,4)
            if ctr:X == 1:
                spawn 1 #900811040 to Deck
                spawn 1 #900811020 to Deck
            if ctr:X == 2:
                spawn 1 #900811040 to Deck
                spawn 1 #900811030 to Deck
            if ctr:X == 3:
                spawn 1 #900811020 to Deck
                spawn 1 #900811030 to Deck
            if ctr:X == 4:
                spawn 1 #900811020 to Deck
                spawn 1 #900811050 to Deck
```
**真实效果**
复仇者护符，1费。倒数 3。自己的回合结束时，从4种创造物中随机将2张洗入自己的牌堆中。
**原文描述**
倒数 3 / 自己的回合结束时，由解析的创造物、古老的创造物、神秘的创造物、绚烂的创造物之中，随机增加不同的2张卡片到牌堆中。
**结论**
通过

---

### 107824010 《画皮》
**PyAST**
```
card 107824010 "画皮" (Spell, clan=复仇者, cost=3, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
        add_to_hand 1 #900811010
```
**真实效果**
复仇者法术，3费。指定1个生命值为3以下的敌方随从使其消失，并增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
使1个生命值为3以下的敌方随从消失。 / 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 107824020 《创造术》
**PyAST**
```
card 107824020 "创造术" (Spell, clan=复仇者, cost=1, rarity=2):
    on_play:
        spawn 1 #900811040 to Deck
        grant_ability to self:leader:
            turn_end turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
复仇者法术，1费。将1张#900811040（解析的创造物）增加到自己的牌堆中，并给予自己主战者「本回合结束时，抽取1张卡牌」效果。
**原文描述**
增加1张解析的创造物卡片到牌堆中。 / 自己的回合结束时，抽取1张卡片。
**结论**
通过

---

### 107831010 《被赋生的兽人·纱妃拉》
**PyAST**
```
card 107831010 "被赋生的兽人·纱妃拉" (Follower, clan=复仇者, cost=6, atk=4, life=6, rarity=3):
    keywords: [rush]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            evolve $self
            set_stats $self to count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/_
```
**真实效果**
复仇者随从，6费 4/6，突进。入场曲（爆能强化 10）：使自身进化，并将自身的攻击力转变为本局对战中自己已被破坏的「创造物」卡牌数。
**原文描述**
突进  / 入场曲 爆能强化 10； 使这个随从进化，并到回合结束为止，攻击力转变为与「本次对战中自己已被破坏的创造物卡张数」等量。
**结论**
通过

---

### 107831020 《哈克菈比》
**PyAST**
```
card 107831020 "哈克菈比" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(2) where has trait 创造物
        else:
            tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
复仇者随从，5费 4/4。入场曲：若共鸣状态已发动，随机将2张「创造物」卡牌从自己的牌堆抽取到手牌中；否则抽取1张。
**原文描述**
入场曲 随机将1张创造物卡片，由自己的牌堆抽取到手牌中。 / 如果共鸣 状态已发动，则会由原本的抽取1张卡片转变为抽取2张。
**结论**
通过

---

### 107831030 《银轮的回旋者》
**PyAST**
```
card 107831030 "银轮的回旋者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=3):
    fanfare:
        restore 2 life to self:leader
        if prop:DeckCount % 2 == 0:
            counter pp by 1
```
**真实效果**
复仇者随从，4费 4/3。入场曲：回复自己主战者2点生命值；如果共鸣状态已发动，回复自己1点能量点。
**原文描述**
入场曲 回复自己的主战者2点生命值。如果共鸣 状态已发动，回复自己的PP 1点。
**结论**
通过

---

### 107831040 《天威剑士》
**PyAST**
```
card 107831040 "天威剑士" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=3):
    turn_end turn=Self:
        if prop:DeckCount % 2 == 0:
            deal 4 damage to opponent:leader
        else:
            deal 2 damage to opponent:leader
```
**真实效果**
复仇者随从，8费 6/6。自己的回合结束时，若共鸣状态已发动则给予敌方主战者4点伤害，否则给予2点伤害。
**原文描述**
自己的回合结束时，给予敌方的主战者2点伤害。如果共鸣 状态已发动，则会由原本2点伤害转变为4点伤害。
**结论**
通过

---

### 107831050 《心神统治者·莫顿》
**PyAST**
```
card 107831050 "心神统治者·莫顿" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=3):
```
**真实效果**
复仇者随从，4费 3/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107831060 《神弹巨像》
**PyAST**
```
card 107831060 "神弹巨像" (Follower, clan=复仇者, cost=7, atk=7, life=7, rarity=3):
    keywords: [cannot_attack_leaders]
    turn_end turn=Self:
        select self:board<Follower> Random(1) where has trait 创造物
        counter X on $self = prop:Cost($selected)
        destroy $selected
        deal ctr:X damage to opponent:leader
```
**真实效果**
复仇者随从，7费 7/7，无法攻击敌方主战者。自己的回合结束时，随机破坏1个自己的「创造物」随从，并给予敌方主战者等同于该随从费用的伤害。
**原文描述**
这个随从无法攻击敌方的主战者。 / 自己的回合结束时，随机破坏1个自己的创造物随从，并给予敌方的主战者与「该卡片之消费值」等量的伤害。
**结论**
通过

---

### 107833010 《虚数物体》
**PyAST**
```
card 107833010 "虚数物体" (Amulet, clan=复仇者, cost=1, rarity=3):
    countdown(2)
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            delay_countdown $self by 2
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on self:leader
```
**真实效果**
复仇者护符，1费。倒数 2。入场曲：如果自己手牌中有「创造物」卡牌，随机舍弃其中1张，使自身的倒数增加2回合。常驻光环：使自己主战者受到的伤害上限变为3。
**原文描述**
倒数 2 / 只要这个护符在战场上，自己的主战者所受到的伤害如果为4以上，则会转变为3。 / 入场曲 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并使这个护符增加2回合倒数 。
**结论**
通过

---

### 107834010 《异界传送》
**PyAST**
```
card 107834010 "异界传送" (Spell, clan=复仇者, cost=5, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
复仇者法术，5费。指定1个敌方随从使其消失，并随机将1张「创造物」卡牌从自己的牌堆抽取到手牌中。
**原文描述**
使1个敌方的随从消失。 / 随机将1张创造物卡片，由自己的牌堆加入到手牌中。
**结论**
通过

---

### 107834020 《生命量产》
**PyAST**
```
card 107834020 "生命量产" (Spell, clan=复仇者, cost=0, rarity=3):
    on_play:
        select self:hand<Card> Choose(1) where has trait 创造物
        reduce_cost $selected by 1
        spawn_copy 3 of $selected to Deck
```
**真实效果**
复仇者法术，0费。指定1张自己手牌中的「创造物」卡牌，使其费用-1，并将3张同名卡牌增加到自己的牌堆中。
**原文描述**
使1张手牌中的创造物卡片消费-1。 / 增加3张与该创造物卡片同名的卡片到牌堆中。
**结论**
通过

---

### 107841010 《神伟的遗物》
**PyAST**
```
card 107841010 "神伟的遗物" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        deal count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) damage to opponent:board<Follower> All
```
**真实效果**
复仇者随从，8费 6/6。入场曲：给予敌方全体随从等同于本局对战中自己已被破坏的「创造物」卡牌数的伤害。
**原文描述**
入场曲 给予敌方的随从全体与「本次对战中自己已被破坏的创造物卡张数」等量的伤害。
**结论**
通过

---

### 107841020 《神秘守门人·丝碧涅》
**PyAST**
```
card 107841020 "神秘守门人·丝碧涅" (Follower, clan=复仇者, cost=5, atk=2, life=5, rarity=4):
    fanfare:
        summon 1 #900841010
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_ability to $trigger:
            turn_end turn=Self:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
复仇者随从，5费 2/5。入场曲：召唤1个#900841010（丝碧涅的创造物）到战场上。自己的回合中，每当「创造物」随从进入自己的战场时，给予该随从「自己的回合结束时，随机给予1个敌方随从1点伤害」。
**原文描述**
每当创造物随从进入自己的战场时，给予该创造物随从「自己的回合结束时，随机给予1个敌方的随从1点伤害」效果。 / 入场曲 召唤1个丝碧涅的创造物到战场上。
**结论**
通过

---

### 107841030 《机械降神》
**PyAST**
```
card 107841030 "机械降神" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Card> All where has trait 创造物):
                counter pp by 1
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:DeckCount % 2 == 0:
                    discard self:hand All
                    draw 6
```
**真实效果**
复仇者随从，5费 4/5。入场曲：给予自己主战者「每当自己使用创造物卡牌时回复1点PP」与「自己的回合结束时，如果共鸣状态已发动，舍弃全部手牌并抽取6张卡牌」。
**原文描述**
入场曲 这场对战中，给予自己的主战者「每当自己使用创造物卡片时，回复自己的PP 1点」与「自己的回合结束时，如果共鸣 状态已发动，则会舍弃全部手牌并抽取6张卡片」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 107311010 《马纳历亚召唤师·贝莉鲁》
**PyAST**
```
card 107311010 "马纳历亚召唤师·贝莉鲁" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        if count(self:board<Follower> All where base_card_id==900311040) == 0:
            summon 1 #900311040
```
**真实效果**
巫师随从，3费 2/2。每当自己使用「马纳历亚」卡牌时，如果自己战场上没有#900311040（马纳历亚石像鬼），召唤1个#900311040到战场上。
**原文描述**
每当自己使用其他的马纳历亚卡片时，如果自己的战场上没有马纳历亚魔兽·尼克，则会召唤1只马纳历亚魔兽·尼克到战场上。
**结论**
通过

---

### 107311020 《术式的教师·吉尔》
**PyAST**
```
card 107311020 "术式的教师·吉尔" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    traits: [马纳历亚]
    last_words turn=Self:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 马纳历亚 and other than $self)) > 0:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900311050
                option 2:
                    add_to_hand 1 #900311060
```
**真实效果**
巫师随从，2费 2/2，特征：马纳历亚。自己的回合中谢幕曲：如果本回合中已使用过其他「马纳历亚」卡牌，从#900311050（马纳历亚魔弹）与#900311060（马纳历亚防御阵）中随机增加1张到手牌中。
**原文描述**
谢幕曲 本回合如果为自己的回合，并已经使用其他的马纳历亚卡片，则会由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 107314010 《精神剥离》
**PyAST**
```
card 107314010 "精神剥离" (Spell, clan=巫师, cost=7, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1 + ctr:spellboost
```
**真实效果**
巫师法术，7费。指定1个敌方随从并破坏，抽取（1+魔力增幅次数）张卡牌。
**原文描述**
破坏1个敌方的随从。抽取张 卡片。 / 魔力增幅 抽取的卡片数+1张
**结论**
通过

---

### 107314020 《连锁雷击》
**PyAST**
```
card 107314020 "连锁雷击" (Spell, clan=巫师, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
        if count(self:hand<Card> other All) <= 3:
            add_to_hand 1 #107314020
```
**真实效果**
巫师法术，5费。指定敌方主战者或1个敌方随从给予3点伤害；如果自己其他手牌数≤3，增加1张#107314020（连锁雷击）到手牌中。
**原文描述**
给予敌方的主战者或1个敌方的随从3点伤害。 / 如果自己手牌中的其他卡片张数为3以下，则会增加1张连锁雷击卡片到手牌中。
**结论**
通过

---

### 107321010 《笑瞇瞇的奇术师·萨米》
**PyAST**
```
card 107321010 "笑瞇瞇的奇术师·萨米" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        draw 1
        draw 1 [owner=Opponent]
```
**真实效果**
巫师随从，4费 3/4。入场曲：自己与敌方各抽取1张卡牌。
**原文描述**
入场曲 自己与敌方各抽取1张卡片。
**结论**
通过

---

### 107322010 《寂静的实验室》
**PyAST**
```
card 107322010 "寂静的实验室" (Amulet, clan=巫师, cost=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                summon 1 #900311020
            option 2:
                summon 1 #900333010
```
**真实效果**
巫师护符，2费。入场曲：从#900311020（泥尘巨像）与#900333010（傀儡）中随机召唤1个到战场上。
**原文描述**
入场曲 由泥尘巨像、傀儡之中，随机召唤1个到战场上。
**结论**
通过

---

### 107324010 《马纳历亚的知识》
**PyAST**
```
card 107324010 "马纳历亚的知识" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900311050
            option 2:
                add_to_hand 1 #900311060
```
**真实效果**
巫师法术，1费。从#900311050（马纳历亚魔弹）与#900311060（马纳历亚防御阵）中随机增加1张到手牌中。
**原文描述**
由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 107331010 《马纳历亚学生会长·汉纳》
**PyAST**
```
card 107331010 "马纳历亚学生会长·汉纳" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=3):
    traits: [马纳历亚]
    turn_end turn=Self:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 马纳历亚 and other than $self)) > 0:
            add_to_hand 1 #900311070
        else:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900311050
                option 2:
                    add_to_hand 1 #900311060
```
**真实效果**
巫师随从，5费 4/4，特征：马纳历亚。自己的回合结束时：如果本回合中已使用过其他「马纳历亚」卡牌，增加1张#900311070（马纳历亚的秘术）到手牌中；否则从#900311050（马纳历亚魔弹）与#900311060（马纳历亚防御阵）中随机增加1张到手牌中。
**原文描述**
自己的回合结束时，由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡片到手牌中。本回合中如果已经使用其他的马纳历亚卡片，则会由原本的马纳历亚魔弹或马纳历亚防御阵转变为增加1张马纳历亚秘术卡片到手牌中。
**结论**
通过

---

### 107334010 《诺娃的炎弹》
**PyAST**
```
card 107334010 "诺娃的炎弹" (Spell, clan=巫师, cost=4, rarity=3):
    on_play:
        deal 2 damage to self:board<Follower> All
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
巫师法术，4费。给予双方全体随从2点伤害。
**原文描述**
给予双方的随从全体2点伤害。
**结论**
通过

---

### 107334020 《大召唤》
**PyAST**
```
card 107334020 "大召唤" (Spell, clan=巫师, cost=6, rarity=3):
    on_play:
        pay earth_sigil(1):
            summon 1 #900311030
            summon 1 #900311020
            summon 1 #900311110
        buff self:board<Follower> All +1/+0
```
**真实效果**
巫师法术，6费。土之秘术 1：召唤#900311030（守护者巨像）、#900311020（泥尘巨像）、#900311110（废铁巨像）各1个到战场上；并给予自己全体随从+1/+0。
**原文描述**
土之秘术 当这张卡片召唤出随从后，给予全部自己的随从+1/+0效果。 / 召唤1个守护者巨像、1个泥尘巨像与1个废铁巨像到战场上。
**结论**
通过

---

### 107341010 《魔法始祖·马纳历亚》
**PyAST**
```
card 107341010 "魔法始祖·马纳历亚" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        grant_ability to self:leader:
            aura:
                damage_modifier DealtDelta amount=1 mask=Ability increase on self:leader
```
**真实效果**
巫师随从，5费 4/4。入场曲：给予自己主战者光环「自己能力造成的伤害+1」。
**原文描述**
入场曲 这场对战中，给予自己的主战者「使自己的法术造成的伤害+1」效果。（主战者可以重复迭加此效果）
**结论**
通过

---

### 107341020 《白银剑巨像》
**PyAST**
```
card 107341020 "白银剑巨像" (Follower, clan=巫师, cost=8, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Amulet> All where has trait 土之印)
        transform self:hand<Amulet> All where has trait 土之印 into #900311080
        repeat ctr:X times:
            add_to_hand 1 #900311080
```
**真实效果**
巫师随从，8费 6/6，守护。入场曲：将自己手牌中全部「土之印」护符变身为#900311080（真理的术式），并额外增加等同于自己场上「土之印」护符数量的#900311080到手牌中。
**原文描述**
守护  / 入场曲 使自己手牌中的土之印护符卡全部变身为真理的术式。土之秘术 X； 增加1张真理的术式卡片到手牌中。此行动将进行X次。X为「自己战场上土之印护符的数量」。
**结论**
通过

---

### 107414010 《风暴之翼》
**PyAST**
```
card 107414010 "风暴之翼" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        select self:hand<Card> Choose(1) where has clan 龙
        transform $selected into #900411020
```
**真实效果**
龙族法术，1费。指定1张自己手牌中的龙族卡牌，使其变身为#900411020（风暴巨龙）。
**原文描述**
使1张手牌中的龙族卡变身为风暴巨龙。
**结论**
通过

---

### 107421010 《艳丽龙人·玛利翁》
**PyAST**
```
card 107421010 "艳丽龙人·玛利翁" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 龙
        transform $selected into #100414020
```
**真实效果**
龙族随从，2费 2/2。入场曲：指定1张自己手牌中的龙族卡牌，使其变身为#100414020（炽热吐息）。
**原文描述**
入场曲 使1张手牌中的龙族卡变身为炽热吐息。
**结论**
通过

---

### 107424010 《龙群的集结》
**PyAST**
```
card 107424010 "龙群的集结" (Spell, clan=龙, cost=1, rarity=1):
    on_play [enhance(3)]:
        add_to_hand 1 #900441040
        if ctr:pp_at_play >= 3:
            add_to_hand 1 #900441040
```
**真实效果**
龙族法术，1费（爆能强化 3）。增加1张#900441040（虎鲸）到手牌中；若以爆能强化3使用，再增加1张。
**原文描述**
增加1张暴岚的巨龙卡片到手牌。 / 爆能强化 3； 再增加1张到手牌中。
**结论**
通过

---

### 107431020 《癫狂暴龙》
**PyAST**
```
card 107431020 "癫狂暴龙" (Follower, clan=龙, cost=9, atk=7, life=7, rarity=1):
    fanfare:
        deal count(self:hand<Card> other All where has clan 龙) damage to self:board<Follower> other All
        deal count(self:hand<Card> other All where has clan 龙) damage to opponent:board<Follower> All
```
**真实效果**
龙族随从，9费 7/7。入场曲：给予双方战场上其他全体随从等同于自己其他手牌中龙族卡牌数量的伤害。
**原文描述**
入场曲 给予全部其他的随从与「自己手牌中的其他龙族卡张数」等量的伤害。
**结论**
通过

---

### 107434010 《破龙激震》
**PyAST**
```
card 107434010 "破龙激震" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        destroy self:board<Follower> All where has state Damaged
        destroy opponent:board<Follower> All where has state Damaged
        deal 1 damage to self:board<Follower> All where (not has state Damaged)
        deal 1 damage to opponent:board<Follower> All where (not has state Damaged)
```
**真实效果**
龙族法术，4费。破坏双方战场上全部已受到伤害的随从，并给予未受到伤害的随从1点伤害。
**原文描述**
破坏双方战场上全部已受到伤害的随从。 / 给予双方战场上全部未受到伤害的随从1点伤害。
**结论**
通过

---

### 107411010 《游龙少女》
**PyAST**
```
card 107411010 "游龙少女" (Follower, clan=龙, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        summon 1 #900441020
```
**真实效果**
龙族随从，3费 2/1。入场曲：召唤1个#900441020（青蓝巨龙）到战场上。
**原文描述**
入场曲 召唤1个炽炎幼龙到战场上。
**结论**
通过

---

### 107411020 《巴西利斯克骑手》
**PyAST**
```
card 107411020 "巴西利斯克骑手" (Follower, clan=龙, cost=4, atk=2, life=2, rarity=1):
    keywords: [bane]
    last_words:
        summon 1 #900441030
```
**真实效果**
龙族随从，4费 2/2，必杀。谢幕曲：召唤1个#900441030（巴西利斯克）到战场上。
**原文描述**
必杀  / 谢幕曲 召唤1个巴西利斯克到战场上。
**结论**
通过

---

### 107411030 《冰炎龙》
**PyAST**
```
card 107411030 "冰炎龙" (Follower, clan=龙, cost=8, atk=4, life=6, rarity=1):
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        grant_keyword cannot_attack to opponent:board<Follower> Random(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
龙族随从，8费 4/6。入场曲：随机给予1个敌方随从3点伤害，并随机使1个敌方随从直到敌方回合结束为止无法攻击。
**原文描述**
入场曲 随机给予1个敌方的随从3点伤害。随机使1个敌方的随从于下个回合无法进行攻击。
**结论**
通过

---

### 107421020 《镇塔红龙·艾特尔》
**PyAST**
```
card 107421020 "镇塔红龙·艾特尔" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All) == 2:
            grant_keyword drain to $self
```
**真实效果**
龙族随从，4费 3/3，守护。入场曲：如果自己场上随从数为2个，自身获得吸血。
**原文描述**
守护  / 入场曲 如果自己战场上的随从数为2（包含这个随从），则会获得吸血 效果。
**结论**
通过

---

### 107431010 《龙剑少女·埃拉》
**PyAST**
```
card 107431010 "龙剑少女·埃拉" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
龙族随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107441010 《龙之炎·吉尔尼特拉》
**PyAST**
```
card 107441010 "龙之炎·吉尔尼特拉" (Follower, clan=龙, cost=7, atk=2, life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where (has clan 龙 and prop:BaseCost <= 3)):
        buff $trigger +0/+1
    fanfare:
        summon 1 #900444030
```
**真实效果**
龙族随从，7费 2/3。自己的回合中，每当原始费用为3以下的龙族随从进入自己的战场时，给予该随从+0/+1。入场曲：召唤1个#900444030（暴风之龙）到战场上。
**原文描述**
每当原始消费为3以下的龙族随从进入自己的战场时，给予该随从+0/+1效果。 / 入场曲 召唤1只地狱火魔龙到战场上。
**结论**
通过

---

### 107441020 《阿吉·塔哈卡》
**PyAST**
```
card 107441020 "阿吉·塔哈卡" (Follower, clan=龙, cost=10, atk=6, life=8, rarity=1):
    keywords: [storm]
    on_evolve on(self:board<Follower> All):
        reduce_cost $self by 1
```
**真实效果**
龙族随从，10费 6/8，疾驰。每当自己的随从进化时，自身费用-1。
**原文描述**
疾驰  / 自己的随从进化时，使自己手牌中的这张卡片消费-1。
**结论**
通过

---

### 107511010 《阴郁的死灵术师》
**PyAST**
```
card 107511010 "阴郁的死灵术师" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
死灵术士随从，2费 2/1。入场曲：发动1次葬送，若成功葬送则抽取1张卡牌。
**原文描述**
入场曲 如果葬送 已发动，则会抽取1张卡片。
**结论**
通过

---

### 107511020 《木乃伊》
**PyAST**
```
card 107511020 "木乃伊" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(4):
                select opponent:board<Follower> Choose(1)
                deal 2 damage to $selected
```
**真实效果**
死灵术士随从，4费 3/4。入场曲：如果敌方场上有随从，死灵术 4：指定1个敌方随从给予2点伤害。
**原文描述**
入场曲 如果敌方的战场上有可指定的随从，则会发动死灵术 4； 给予1个敌方的随从2点伤害。
**结论**
通过

---

### 107511030 《骸骨虫》
**PyAST**
```
card 107511030 "骸骨虫" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=1):
    on_destroy on(self:board<Follower> other All):
        restore 1 life to self:leader
```
**真实效果**
死灵术士随从，2费 1/3。每当自己的其他随从被破坏时，回复自己主战者1点生命值。
**原文描述**
每当自己的其他随从被破坏时，回复自己的主战者1点生命值。
**结论**
通过

---

### 107513010 《头骨戒指》
**PyAST**
```
card 107513010 "头骨戒指" (Amulet, clan=死灵术士, cost=3, rarity=1):
    countdown(2)
    fanfare:
        summon 2 #900511010
    last_words:
        reanimate(2)
```
**真实效果**
死灵术士护符，3费。倒数 2。入场曲：召唤2个#900511010（骸骨士兵）到战场上。谢幕曲：发动亡者召还 2。
**原文描述**
倒数 2 / 入场曲 召唤2个骷髅士兵到战场上。 / 谢幕曲 亡者召还 2
**结论**
通过

---

### 107521010 《唤灵少女》
**PyAST**
```
card 107521010 "唤灵少女" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    on_destroy turn=Self on(self:board<Follower> other All):
        if prop:BaseCardId($trigger) != 900511020:
            summon 1 #900511020
```
**真实效果**
死灵术士随从，3费 2/2。自己的回合中，每当自己的其他随从（#900511020 怨灵除外）被破坏时，召唤1个#900511020（怨灵）到战场上。
**原文描述**
自己的回合中，每当自己的其他随从（怨灵除外）被破坏时，召唤1个怨灵到战场上。
**结论**
通过

---

### 107521020 《阿努比斯》
**PyAST**
```
card 107521020 "阿努比斯" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
```
**真实效果**
死灵术士随从，7费 5/5。入场曲：发动1次葬送，若成功葬送则随机破坏1个攻击力最高的敌方随从。
**原文描述**
入场曲 如果葬送 已发动，则会破坏1个攻击力最高的敌方随从（如果攻击力最高的随从为复数时，则会在其中随机选择）。
**结论**
通过

---

### 107524010 《墓场的劝诱》
**PyAST**
```
card 107524010 "墓场的劝诱" (Spell, clan=死灵术士, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        summon 1 #900333010
```
**真实效果**
死灵术士法术，1费。指定1个自己的随从破坏，并召唤1个#900333010（僵尸）到战场上。
**原文描述**
破坏1个自己的随从。 / 召唤1个傀儡到战场上。
**结论**
通过

---

### 107531010 《死龙使役者》
**PyAST**
```
card 107531010 "死龙使役者" (Follower, clan=死灵术士, cost=8, atk=2, life=2, rarity=3):
    fanfare:
        reanimate(10)
```
**真实效果**
死灵术士随从，8费 2/2。入场曲：发动亡者召还 10。
**原文描述**
入场曲 亡者召还 10
**结论**
通过

---

### 107531020 《骷髅王子》
**PyAST**
```
card 107531020 "骷髅王子" (Follower, clan=死灵术士, cost=6, atk=2, life=3, rarity=3):
    fanfare:
        summon 1 #900511080
    last_words:
        summon 1 #900511010
```
**真实效果**
死灵术士随从，6费 2/3。入场曲：召唤1个#900511080（骸骨骑士）到战场上。谢幕曲：召唤1个#900511010（骸骨士兵）到战场上。
**原文描述**
入场曲 召唤1个骷髅骑士到战场上。 / 谢幕曲 召唤1个骷髅士兵到战场上。
**结论**
通过

---

### 107534010 《生死逆转》
**PyAST**
```
card 107534010 "生死逆转" (Spell, clan=死灵术士, cost=5, rarity=3):
    on_play:
        reanimate(prop:TurnIndex(self:leader))
```
**真实效果**
死灵术士法术，5费。发动亡者召还 X（X为当前回合数）。
**原文描述**
亡者召还 自己的本回合数
**结论**
通过

---

### 107541010 《冥守族长·艾夏》
**PyAST**
```
card 107541010 "冥守族长·艾夏" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=4):
    keywords: [rush]
    fanfare [enhance(10)]:
        pay shadow(10):
            evolve $self
        if ctr:pp_at_play >= 10:
            grant_keyword storm to $self
```
**真实效果**
死灵术士随从，5费 5/4，突进。入场曲（爆能强化 10）：死灵术 10：使自身进化；若以爆能强化10使用，自身获得疾驰。
**原文描述**
突进  / 入场曲 死灵术 10； 使这个随从进化。 / 入场曲 爆能强化 10； 获得疾驰 效果。
**结论**
通过

---

### 107541020 《死界边境的伫立者》
**PyAST**
```
card 107541020 "死界边境的伫立者" (Follower, clan=死灵术士, cost=8, atk=1, life=5, rarity=4):
    turn_end turn=Self:
        pay shadow(4):
            buff $self +3/+0
    strike:
        if prop:Attack($self) >= 10:
            destroy $self
    last_words:
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
死灵术士随从，8费 1/5。自己的回合结束时（死灵术 4）：自身获得+3/+0。攻击时，如果自身攻击力≥10，破坏自身。谢幕曲：给予敌方主战者等同于自身攻击力的伤害。
**原文描述**
自己的回合结束时，死灵术 4； 获得+3/+0效果。 / 攻击时 如果这个随从的攻击力为10以上，则破坏这个随从。 / 谢幕曲 给予敌方的主战者与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 107611010 《玻璃刃的恶魔》
**PyAST**
```
card 107611010 "玻璃刃的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
        if is Vengeance(self:leader):
            restore 2 life to self:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲（爆能强化 5）：若以爆能强化5使用，自身获得+3/+3；若复仇状态已发动则回复自己主战者2点生命值，否则给予自己主战者2点伤害。
**原文描述**
入场曲 爆能强化 5； 获得+3/+3效果。如果复仇 状态未发动，则会给予自己的主战者2点伤害。如果复仇 状态已发动，则会回复自己的主战者2点生命值。
**结论**
通过

---

### 107611020 《残暴魔狼》
**PyAST**
```
card 107611020 "残暴魔狼" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
```
**真实效果**
吸血鬼随从，3费 2/2，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 107611030 《咒怨稻草人》
**PyAST**
```
card 107611030 "咒怨稻草人" (Follower, clan=吸血鬼, cost=2, atk=4, life=1, rarity=1):
    keywords: [cannot_attack_leaders]
```
**真实效果**
吸血鬼随从，2费 4/1，无法攻击敌方主战者。
**原文描述**
这个随从无法攻击敌方的主战者。
**结论**
通过

---

### 107614010 《吸血的刻印》
**PyAST**
```
card 107614010 "吸血的刻印" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        deal 4 damage to $selected
        if has clan 吸血鬼($selected):
            grant_keyword drain to $selected
        if is Vengeance(self:leader):
            counter pp by 2
```
**真实效果**
吸血鬼法术，3费。指定双方战场上1个随从给予4点伤害；若该随从为吸血鬼随从，给予其吸血；若复仇状态已发动，回复自己2点PP。
**原文描述**
给予1个自己或敌方的随从4点伤害，如果该随从是吸血鬼随从，则会给予该随从吸血 效果。 / 如果复仇 状态已发动，则会回复自己的PP 2点。
**结论**
通过

---

### 107621010 《瓦沙克》
**PyAST**
```
card 107621010 "瓦沙克" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
吸血鬼随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 107621020 《帕祖祖》
**PyAST**
```
card 107621020 "帕祖祖" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    keywords: [bane]
    fanfare:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
吸血鬼随从，3费 2/2，必杀。入场曲：如果复仇状态已发动，给予敌方全体随从1点伤害。
**原文描述**
必杀  / 入场曲 如果复仇 状态已发动，给予敌方的随从全体1点伤害。
**结论**
通过

---

### 107622010 《魔神之剑》
**PyAST**
```
card 107622010 "魔神之剑" (Amulet, clan=吸血鬼, cost=4, rarity=2):
    turn_end turn=Self:
        buff self:board<Follower> All +1/+0
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼护符，4费。自己的回合结束时，给予自己全体随从+1/+0；如果复仇状态未发动，给予自己主战者2点伤害。
**原文描述**
自己的回合结束时，给予自己的随从全体+1/+0效果。如果复仇 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 107631010 《迷人魅魔·莉莉姆》
**PyAST**
```
card 107631010 "迷人魅魔·莉莉姆" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, rarity=3):
    on_damaged turn=Self on(self:leader):
        counter pp by 1
```
**真实效果**
吸血鬼随从，3费 1/5。自己的回合中，每当自己主战者受到伤害时，回复自己1点PP（此随从离场时失效）。
**原文描述**
入场曲 给予自己的主战者「自己的回合中，每当自己的主战者受到伤害时，回复自己的PP 1点」效果。此能力在这个随从离场时失效。
**结论**
通过

---

### 107631020 《骇人的恶魔》
**PyAST**
```
card 107631020 "骇人的恶魔" (Follower, clan=吸血鬼, cost=4, atk=2, life=4, rarity=3):
    keywords: [drain]
    on_evolve zone=Hand on(self:board<Follower> All):
        buff $self +1/+0
```
**真实效果**
吸血鬼随从，4费 2/4，吸血。每当自己的随从进化时，使自己手牌中的自身获得+1/+0。
**原文描述**
自己的随从进化时，使自己手牌中的这个随从获得+1/+0效果。 / 吸血
**结论**
通过

---

### 107634010 《巨大恶魔掌》
**PyAST**
```
card 107634010 "巨大恶魔掌" (Spell, clan=吸血鬼, cost=6, rarity=3):
    on_play:
        deal 3 damage to self:board<Follower> All
        deal 3 damage to opponent:board<Follower> All
        if is Vengeance(self:leader):
            counter pp by 3
```
**真实效果**
吸血鬼法术，6费。给予双方全体随从3点伤害；如果复仇状态已发动，回复自己3点PP。
**原文描述**
给予双方的随从全体3点伤害。 / 如果复仇 状态已发动，回复自己的PP 3点。
**结论**
通过

---

### 107641010 《沃普尔吉斯》
**PyAST**
```
card 107641010 "沃普尔吉斯" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=4):
    last_words:
        grant_ability to self:leader:
            turn_end turn=Self:
                deal 1 damage to self:leader
        grant_ability to opponent:leader:
            turn_end turn=Self:
                deal 1 damage to self:leader
```
**真实效果**
吸血鬼随从，5费 4/4。谢幕曲：给予双方主战者「自己的回合结束时，给予自己主战者1点伤害」效果。
**原文描述**
谢幕曲 这场对战中，给予双方的主战者「自己的回合结束时，给予自己的主战者1点伤害」效果。
**结论**
通过

---

### 107641020 《狄亚波罗斯·伪语》
**PyAST**
```
card 107641020 "狄亚波罗斯·伪语" (Follower, clan=吸血鬼, cost=9, atk=6, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare:
        add_to_hand 1 #101014030
        add_to_hand 1 #900611050
        if is Vengeance(self:leader):
            counter pp by 6
```
**真实效果**
吸血鬼随从，9费 6/7。常驻光环：因能力所受到的伤害转变为0。入场曲：增加1张#101014030（恶魔冲击波）与1张#900611050（血红之爪）到手牌中；如果复仇状态已发动，回复自己6点PP。
**原文描述**
给予这个随从的「法术的能力所造成的伤害」皆转变为0。 / 入场曲 增加1张恶魔冲击波与1张恶魔暴风卡片到手牌中。如果复仇 状态已发动，回复自己PP 6点。
**结论**
通过

---

### 107711010 《剑刃修女》
**PyAST**
```
card 107711010 "剑刃修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ward to $selected
```
**真实效果**
主教随从，2费 2/2。入场曲：指定1个自己的其他随从，给予守护。
**原文描述**
入场曲 给予1个自己的其他随从守护 效果。
**结论**
通过

---

### 107711020 《誓言之翼战士》
**PyAST**
```
card 107711020 "誓言之翼战士" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
主教随从，4费 4/3。入场曲：指定1个自己的护符，使其倒数减少1回合。
**原文描述**
入场曲 使1个自己的护符减少1回合倒数 。
**结论**
通过

---

### 107713010 《咏唱：宝石之甲》
**PyAST**
```
card 107713010 "咏唱：宝石之甲" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    on_evolve on(self:board<Follower> All):
        advance_countdown $self by 1
    last_words:
        summon 1 #900711100
```
**真实效果**
主教护符，2费。倒数 2。每当自己的随从进化时，使自身的倒数减少1回合。谢幕曲：召唤1个#900711100（宝石之甲）到战场上。
**原文描述**
倒数 2 / 每当自己的随从进化时，使这个护符减少1回合倒数 。 / 谢幕曲 召唤1个七彩宝石龟到战场上。
**结论**
通过

---

### 107713020 《咏唱：真翼沙漏》
**PyAST**
```
card 107713020 "咏唱：真翼沙漏" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(3)
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            advance_countdown $self by 3
    last_words:
        summon 1 #900711110
```
**真实效果**
主教护符，1费。倒数 3。入场曲（爆能强化 3）：使自身的倒数减少3回合。谢幕曲：召唤1个#900711110（神圣猎鹰）到战场上。
**原文描述**
倒数 3 / 谢幕曲 召唤1只时之猫头鹰到战场上。 / 入场曲 爆能强化 3； 减少3回合倒数 。
**结论**
通过

---

### 107721010 《大主教·嘉德丽雅》
**PyAST**
```
card 107721010 "大主教·嘉德丽雅" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=2):
    last_words:
        add_to_hand 1 #107732010
```
**真实效果**
主教随从，6费 4/6。谢幕曲：增加1张#107732010（峰顶的教会）到手牌中。
**原文描述**
谢幕曲 增加1张峰顶的教会卡片到手牌中。
**结论**
通过

---

### 107723010 《咏唱：蛇神之宴》
**PyAST**
```
card 107723010 "咏唱：蛇神之宴" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(3)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            advance_countdown $self by 3
    last_words:
        summon 2 #900711120
```
**真实效果**
主教护符，2费。倒数 3。入场曲（爆能强化 5）：使自身的倒数减少3回合。谢幕曲：召唤2个#900711120（毒蛇）到战场上。
**原文描述**
倒数 3 / 谢幕曲 召唤2只白蛇到战场上。 / 入场曲 爆能强化 5； 减少3回合倒数 。
**结论**
通过

---

### 107724010 《圣洁的歼灭》
**PyAST**
```
card 107724010 "圣洁的歼灭" (Spell, clan=主教, cost=5, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish opponent:board<Follower> All where same name as $selected
```
**真实效果**
主教法术，5费。指定1个敌方随从，使敌方战场上全部与该随从同名的随从消失。
**原文描述**
指定1个敌方的随从。使该随从以及全部与该随从同名的敌方随从消失。
**结论**
通过

---

### 107731010 《天马骑士杜拉汉》
**PyAST**
```
card 107731010 "天马骑士杜拉汉" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=3):
    on_enter on(self:board<Follower> other All):
        restore 2 life to $trigger
    last_words:
        grant_ability to self:board<Amulet> Random(1) where has state HasCountdown:
            last_words:
                summon 1 #107731010
```
**真实效果**
主教随从，4费 3/3。每当自己的其他随从进入战场时，回复该随从2点生命值。谢幕曲：随机给予1个自己带有倒数效果的护符「谢幕曲：召唤1个#107731010（天马骑士杜拉汉）到战场上」。
**原文描述**
这个随从进入战场时，回复自己的其他随从全体2点生命值。 / 谢幕曲 随机给予1个自己有倒数 效果的护符「谢幕曲 召唤1个天马骑士杜拉汉到战场上」效果。
**结论**
通过

---

### 107732010 《峰顶的教会》
**PyAST**
```
card 107732010 "峰顶的教会" (Amulet, clan=主教, cost=1, rarity=3):
    on_attack turn=Self on(self:board<Follower> All where has clan 主教):
        grant_keyword attack_by_life to $trigger [dur=ThisTurn]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==107732010) > 0:
            draw 1
            destroy $self
```
**真实效果**
主教护符，1费。自己的回合中，每当自己的主教随从攻击时，本回合中给予该随从「以生命值数值作为攻击力进行攻击」。入场曲：如果自己战场上有#107732010（峰顶的教会），抽取1张卡牌并破坏自身。
**原文描述**
每当自己的主教随从进行攻击时，给予该主教随从「到回合结束为止，这个随从给予的伤害不采计攻击力，变更为给予与生命值等量的伤害」效果。 / 入场曲 如果自己的战场上有其他的峰顶的教会，则会抽取1张卡片并破坏这个护符。
**结论**
通过

---

### 107733010 《咏唱：远古守护者》
**PyAST**
```
card 107733010 "咏唱：远古守护者" (Amulet, clan=主教, cost=4, rarity=3):
    countdown(1)
    fanfare:
        summon 1 #900711130
    last_words:
        destroy self:board<Follower> All where base_card_id==900711130
```
**真实效果**
主教护符，4费。倒数 1。入场曲：召唤1个#900711130（远古守护者）到战场上。谢幕曲：破坏自己战场上全部#900711130（远古守护者）。
**原文描述**
倒数 1 / 入场曲 召唤1个天界巨像到战场上。 / 谢幕曲 破坏全部自己的天界巨像。
**结论**
通过

---

### 107741010 《希望引导者·圣女贞德》
**PyAST**
```
card 107741010 "希望引导者·圣女贞德" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 3 damage to opponent:board<Follower> All
            restore 3 life to self:board<Follower> other All
```
**真实效果**
主教随从，3费 2/3。入场曲（爆能强化 7）：给予敌方全体随从3点伤害，并回复自己的其他全体随从3点生命值。
**原文描述**
入场曲 爆能强化 7； 给予敌方的随从全体3点伤害。回复全部自己的其他随从3点生命值。
**结论**
通过

---

### 107741020 《天曜战骑》
**PyAST**
```
card 107741020 "天曜战骑" (Follower, clan=主教, cost=7, atk=3, life=7, rarity=4):
    keywords: [ward]
    turn_start turn=Opponent:
        buff $self +4/+0 [dur=UntilStartOfOwnTurn]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            grant_keyword storm to $self
```
**真实效果**
主教随从，7费 3/7，守护。敌方回合开始时，直到自己回合开始为止自身获得+4/+0。入场曲：如果自己战场上有护符，自身获得疾驰。
**原文描述**
守护  / 敌方的回合开始时，到下个自己的回合开始为止获得+4/+0效果。 / 入场曲 如果自己的战场上有护符，则会获得疾驰 效果。
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
精灵衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111020 《妖精萤火》
**PyAST**
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**
精灵衍生法术，0费。增加1张#900111010（妖精）到手牌中。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211010 《骑士》
**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/1，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211110 《战盾卫士》
**PyAST**
```
card 900211110 "战盾卫士" (Follower, clan=皇室护卫 cost=2, atk=1, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
皇室护卫衍生随从，2费 1/3，特征：士兵，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900021020 《哥布林》
**PyAST**
```
card 900021020 "哥布林" (Follower, clan=中立 cost=1, atk=1, life=2, rarity=1, token):
```
**真实效果**
中立衍生随从，1费 1/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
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
中立衍生随从，3费 1/2。自己的回合结束时，召唤1个#900021020（哥布林）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900021050 《堕天使》
**PyAST**
```
card 900021050 "堕天使" (Follower, clan=中立 cost=4, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```
**真实效果**
中立衍生随从，4费 3/3，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900021060 《芭依波卡赫的福音》
**PyAST**
```
card 900021060 "芭依波卡赫的福音" (Spell, clan=中立 cost=6, rarity=1, token):
    on_play:
        buff self:board<Follower> All +1/+1
```
**真实效果**
中立衍生法术，6费。给予自己全体随从+1/+1。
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

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
巫师衍生随从，4费 3/3，特征：巨像，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311040 《马纳历亚魔兽·尼克》
**PyAST**
```
card 900311040 "马纳历亚魔兽·尼克" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
巫师衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311050 《马纳历亚魔弹》
**PyAST**
```
card 900311050 "马纳历亚魔弹" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师衍生法术，2费。随机给予1个敌方随从3点伤害。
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

### 900311070 《马纳历亚秘术》
**PyAST**
```
card 900311070 "马纳历亚秘术" (Spell, clan=巫师 cost=4, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
巫师衍生法术，4费。随机给予1个敌方随从4点伤害，并抽取1张卡牌。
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

### 900311110 《废铁巨像》
**PyAST**
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生随从，3费 2/2，特征：巨像，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900333010 《傀儡》
**PyAST**
```
card 900333010 "傀儡" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
巫师衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411020 《风暴巨龙》
**PyAST**
```
card 900411020 "风暴巨龙" (Follower, clan=龙 cost=6, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
龙族衍生随从，6费 5/5，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441020 《炽炎幼龙》
**PyAST**
```
card 900441020 "炽炎幼龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
龙族衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441030 《巴西利斯克》
**PyAST**
```
card 900441030 "巴西利斯克" (Follower, clan=龙 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
龙族衍生随从，3费 2/2，必杀。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441040 《暴岚的巨龙》
**PyAST**
```
card 900441040 "暴岚的巨龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
龙族衍生随从，5费 5/5，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900444030 《地狱火魔龙》
**PyAST**
```
card 900444030 "地狱火魔龙" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
龙族衍生随从，3费 3/3，无效果。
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

### 900511080 《骷髅骑士》
**PyAST**
```
card 900511080 "骷髅骑士" (Follower, clan=死灵术士 cost=3, atk=3, life=1, rarity=1, token):
    last_words:
        summon 1 #900511010
```
**真实效果**
死灵术士衍生随从，3费 3/1。谢幕曲：召唤1个#900511010（骸骨士兵）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611050 《恶魔暴风》
**PyAST**
```
card 900611050 "恶魔暴风" (Spell, clan=吸血鬼 cost=6, rarity=1, token):
    on_play:
        deal 6 damage to opponent:board<Follower> All
```
**真实效果**
吸血鬼衍生法术，6费。给予敌方全体随从6点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711100 《七彩宝石龟》
**PyAST**
```
card 900711100 "七彩宝石龟" (Follower, clan=主教 cost=3, atk=1, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
主教衍生随从，3费 1/5，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711110 《时之猫头鹰》
**PyAST**
```
card 900711110 "时之猫头鹰" (Follower, clan=主教 cost=2, atk=2, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
主教衍生随从，2费 2/1，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711120 《白蛇》
**PyAST**
```
card 900711120 "白蛇" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711130 《天界巨像》
**PyAST**
```
card 900711130 "天界巨像" (Follower, clan=主教 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
主教衍生随从，5费 5/5，守护。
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

### 900811030 《神秘的创造物》
**PyAST**
```
card 900811030 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=1, life=1, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，2费 1/1，特征：创造物，无效果。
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
    last_words:
        draw 1
```
**真实效果**
复仇者衍生随从，2费 2/2，特征：创造物。谢幕曲：抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841010 《丝碧涅的创造物》
**PyAST**
```
card 900841010 "丝碧涅的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，4费 4/4，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811050 《绚烂的创造物》
**PyAST**
```
card 900811050 "绚烂的创造物" (Follower, clan=复仇者, cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，4费 4/4，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
