# UCL-极斗之巅 (sv1-ulc) 全量检查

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
入场曲 如果自己场上没有那塔拉的大树(900034030)，则召唤1个那塔拉的大树；否则自身+2/+2。

**原文描述**
入场曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。如果自己的战场上有那塔拉的大树，则会获得+2/+2效果。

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
入场曲 对对方场上所有潜行随从造成3点伤害。

**原文描述**
入场曲 给予有潜行 状态的敌方随从全体3点伤害。

**结论**
通过

---

### 115013010 《压迫的关口》

**PyAST**
```
card 115013010 "压迫的关口" (Amulet, clan=中立, cost=1, rarity=1):
    countdown(3)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            destroy $selected
    on_evolve turn=Opponent on(opponent:board<Follower> All):
        deal 2 damage to $trigger
```

**真实效果**
倒数3。入场曲 [爆能强化5] 若使用时的PP>=5，选择1个对方随从破坏。对方回合中对方随从进化时，对其造成2点伤害。

**原文描述**
倒数 3
在敌方的回合中，当敌方的随从进化时，给予该随从2点伤害。
入场曲 爆能强化 5； 破坏1个敌方的随从。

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
其他己方随从进场时，使其获得守护。入场曲 使所有其他己方随从获得守护。

**原文描述**
每当其他随从进入自己的战场时，给予该随从守护 效果。
入场曲 给予自己的其他随从全体守护 效果。

**结论**
通过

---

### 115024010 《双雄激斗》

**PyAST**
```
card 115024010 "双雄激斗" (Spell, clan=中立, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) -> $a
        select opponent:board<Follower> Choose(1) -> $b
        deal prop:Attack($b) damage to $a
        deal prop:Attack($a) damage to $b
```

**真实效果**
选择1个己方随从和1个对方随从，互相造成等同于对方攻击力的伤害。

**原文描述**
指定1个自己的随从与1个敌方的随从。
给予前者与「后者的攻击力」等量的伤害，并给予后者与「前者的攻击力」等量的伤害。
（在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）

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
```

**真实效果**
入场曲 抽3张牌，随机舍弃2张手牌。

**原文描述**
入场曲 抽取3张卡片。随机舍弃2张自己的手牌。

**结论**
通过

---

### 115031020 《公主骑士》

**PyAST**
```
card 115031020 "公主骑士" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has fanfare and base_card_id != 115031020)
```

**真实效果**
入场曲 从牌库随机抽取1张非同名(115031020)的具有入场曲的随从。

**原文描述**
入场曲 随机将1张有「入场曲 效果」的随从卡（公主骑士除外），由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 115032010 《巅峰斗技场》

**PyAST**
```
card 115032010 "巅峰斗技场" (Amulet, clan=中立, cost=3, rarity=3):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==115032010) > 0:
            draw 2
            destroy $self
    turn_end zone=Deck turn=Self:
        if ctr:pp >= 4 and count(self:board<Amulet> All where base_card_id==115032010) == 0:
            invoke_self
    aura:
        grant_ability to self:leader:
            on_play on(self:leader) max=1:
                buff $trigger +2/+2
                grant_keyword rush to $trigger
        grant_ability to opponent:leader:
            on_play on(self:leader) max=1:
                buff $trigger +2/+2
                grant_keyword rush to $trigger
```

**真实效果**
入场曲 若己方场上已有同名护符(115032010)，则抽2张牌并破坏自身。己方回合结束时若在牌库且PP>=4且场上没有同名护符，则瞬念召唤自身。光环：赋予双方主战者“每回合1次，使用牌时使其+2/+2并获得突进”。

**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的PP为4以上，并且自己的战场上没有巅峰斗技场，则会将1张此卡片由自己的牌堆召唤到战场上。
只要这个护符在战场上，给予双方的主战者「当自己使用随从卡时，给予该随从+2/+2与突进 效果（每个自己的回合仅限发动1次）」效果。
入场曲 如果自己的战场上有其他的巅峰斗技场，则会抽取2张卡片，并破坏这个护符。

**结论**
悬置：aura 中 on_play on(self:leader) max=1 未显式限定仅随从卡触发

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
守护。入场曲 使己方主战者和其他己方随从受到的所有伤害变为0（TakenCap amount=0）。

**原文描述**
守护 
入场曲 给予自己的主战者与自己的其他随从全体「下一次受到的伤害转变为0」效果。

**结论**
错误：damage_modifier TakenCap amount=0 缺少单次生效限制，变成了永久伤害变为0而非仅下一次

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
突进。入场曲 从对方场上攻击力最高的随从中随机保留1个，破坏其余所有双方其他随从；若本回合被破坏的随从总数>=4，召唤1个帝国猛玛象(900041140)。

**原文描述**
突进 
入场曲 破坏「1个攻击力最高的敌方随从与这个随从」之外的双方战场上的全体随从（如果攻击力最高的随从为复数时，则会在其中随机选择）。随后，如果本回合中已被破坏的双方随从数为4个以上，则会召唤1只帝国猛玛象到战场上。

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
入场曲 统计本局游戏已使用的其他同名随从(115111010)数量X，若X>=3则+1/+1，若X>=6则获得守护。

**原文描述**
入场曲 如果自己在这场对战中已使用的密林守卫者卡片张数（不包含这张卡片）为3张以上，则会获得+1/+1效果。如果为6张以上，则会额外再获得守护 效果。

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
谢幕曲 将1张密林守卫者(115111010)加入手牌。

**原文描述**
谢幕曲 增加1张密林守卫者卡片到手牌中。

**结论**
通过

---

### 115111030 《战锤小猕猴》

**PyAST**
```
card 115111030 "战锤小猕猴" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 6:
            summon 1 #115111030
        if ctr:pp_at_play >= 9:
            summon 1 #115111030
```

**真实效果**
疾驰。入场曲 [爆能强化9] 若PP>=6召唤1个战锤小猕猴，若PP>=9再召唤1个战锤小猕猴。

**原文描述**
疾驰 
入场曲 爆能强化 6； 召唤1只战锤小猕猴到战场上。
爆能强化 9； 额外再召唤1只到战场上。

**结论**
错误：PyAST 只标注了 [enhance(9)]，缺少 enhance(6) 导致6-8费时无法触发爆能强化6

---

### 115114010 《交叉合击》

**PyAST**
```
card 115114010 "交叉合击" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        if ctr:combo >= 3:
            add_to_hand 1 #115111010
```

**真实效果**
选择1个对方随从造成2点伤害；若连击>=3，将1张密林守卫者(115111010)加入手牌。

**原文描述**
给予1个敌方的随从2点伤害。
本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会增加1张密林守卫者卡片到手牌中。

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
入场曲 将1张密林守卫者(115111010)加入手牌；若本局已使用密林守卫者>=3张，选择1个对方随从造成2点伤害。

**原文描述**
入场曲 增加1张密林守卫者卡片到手牌中。如果自己在这场对战中已使用的密林守卫者卡片张数为3张以上，则会给予1个敌方的随从2点伤害。

**结论**
通过

---

### 115121020 《冲锋迅豹》

**PyAST**
```
card 115121020 "冲锋迅豹" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #115111010
```

**真实效果**
突进。谢幕曲 将1张密林守卫者(115111010)加入手牌。

**原文描述**
突进 
谢幕曲 增加1张密林守卫者卡片到手牌中。

**结论**
通过

---

### 115124010 《灵之光耀》

**PyAST**
```
card 115124010 "灵之光耀" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        add_to_hand 2 #900111010
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            counter combo by 1
```

**真实效果**
将2张妖精(900111010)加入手牌；若自己场上有那塔拉的大树(900034030)，连击数+1。

**原文描述**
增加2张妖精卡片到手牌中。
如果自己的战场上有那塔拉的大树，则会使这个回合中已使用的卡片张数+1。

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
```

**真实效果**
攻击时 使自己手牌中所有费用>=2的密林守卫者(115111010)费用变为1。入场曲 若本局已使用密林守卫者>=3张，自身获得疾驰。

**原文描述**
攻击时 使自己手牌中消费为2以上的密林守卫者全部消费转变为1。
入场曲 如果自己在这场对战中已使用的密林守卫者卡片张数为3张以上，则会获得疾驰 效果。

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
```

**真实效果**
入场曲 若发动连结爆发(7)，随机对1个对方随从造成4点伤害，再随机对1个对方随从造成4点伤害；否则对所有对方随从造成2点伤害。

**原文描述**
入场曲 连结爆发 ； 给予敌方的随从全体2点伤害或4点伤害。给予的伤害值将依各随从随机指定。

**结论**
错误：连结爆发效果应为对敌方随从全体各自随机造成2或4点伤害，PyAST写成了随机对1个敌方随从造成4点伤害两次

---

### 115131030 《植蔓精灵》

**PyAST**
```
card 115131030 "植蔓精灵" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #115111010
```

**真实效果**
入场曲 将1张密林守卫者(115111010)加入手牌。

**原文描述**
入场曲 增加1张密林守卫者卡片到手牌中。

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
            spawn 1 #900141070 to Deck
    keywords: [storm]
    turn_start zone=Deck turn=Self:
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==115111010) >= 6:
            invoke_self
```

**真实效果**
激奏1：将1张密林守卫者(115111010)加入手牌，将1张900141070置入牌库。本体：疾驰。己方回合开始时若在牌库且本局已使用密林守卫者>=6张，瞬念召唤自身。

**原文描述**
激奏 1； 增加1张密林守卫者卡片到手牌中。增加1张消费为7，并且没有激奏 效果的森林精锐·丽梅格卡片到牌堆中。
---------- 
瞬念召唤 自己的回合开始时，如果自己在这场对战中已使用的密林守卫者卡片张数为6张以上，则会将1张此卡片由自己的牌堆召唤到战场上。
疾驰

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
入场曲 若连击>=3则抽2张牌，否则抽1张牌。若发动连结爆发(7)，使自己场上所有随从+1/+1，回复己方主战者3点生命。

**原文描述**
入场曲 抽取1张卡片。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的抽取1张转变为抽取2张。
连结爆发 ； 给予自己的随从全体+1/+1效果。回复自己的主战者3点生命值。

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
守护，无法攻击主战者。入场曲 统计本局被破坏的己方费用<=1的卡牌数量X，自身获得+0/+X；若X>=5，进化自身。

**原文描述**
守护 
无法攻击敌方的主战者。
入场曲 获得+0/+X效果。X为「本次对战中自己已被破坏且消费为1以下的卡片数」。如果X为5以上，则会使这个随从进化。

**结论**
通过

---

### 115211010 《花艳骑士》

**PyAST**
```
card 115211010 "花艳骑士" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=1):
    traits: [雷维翁]
    on_destroy on(opponent:board<Follower> All):
        buff $self +1/+1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
雷维翁。每当对方随从被破坏时，自身+1/+1。入场曲 选择1个对方随从造成3点伤害。

**原文描述**
每当敌方的随从被破坏时，获得+1/+1效果。
入场曲 给予1个敌方的随从3点伤害。

**结论**
通过

---

### 115211020 《放浪野武士》

**PyAST**
```
card 115211020 "雷维翁冲锋兵" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=1):
    traits: [雷维翁]
    clash:
        buff $self +1/+1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            evolve $self
```

**真实效果**
雷维翁。交战时自身+1/+1。入场曲 [爆能强化7] 若PP>=7，自身+2/+2并进化自身。

**原文描述**
交战时 获得+1/+1效果。
入场曲 爆能强化 7； 获得+2/+2效果，并使这个随从进化。

**结论**
通过

---

### 115211030 《矫捷狐枪兵》

**PyAST**
```
card 115211030 "迅捷的骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1):
    on_buff:
        grant_keyword storm to $self
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            counter pp by 1
```

**真实效果**
受到增益时自身获得疾驰。入场曲 若自己场上有那塔拉的大树(900034030)，回复1点PP。

**原文描述**
这个随从的攻击力或生命值因能力而获得+效果时，获得疾驰 效果。
入场曲 如果自己的战场上有那塔拉的大树，则会回复自己的PP 1点。

**结论**
通过

---

### 115214010 《居合的精髓》

**PyAST**
```
card 115214010 "居合的精髓" (Spell, clan=皇室护卫, cost=4, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        draw 2
```

**真实效果**
选择1个对方随从造成4点伤害，抽2张牌。

**原文描述**
给予1个敌方的随从4点伤害。
抽取2张卡片。

**结论**
通过

---

### 115221010 《秘传拔刀者》

**PyAST**
```
card 115221010 "恶戏的士兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [士兵]
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            evolve $self
```

**真实效果**
士兵，突进。每当对方随从被破坏时，若自身生命值>0，进化自身。

**原文描述**
突进 
自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会使这个随从进化。

**结论**
错误：PyAST 使用 on_destroy on(opponent:board<Follower> All)，未限定己方回合及自身攻击破坏

---

### 115221020 《迅斩双刀士》

**PyAST**
```
card 115221020 "反叛的王国士兵" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    traits: [士兵]
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword free_evolve to $self
```

**真实效果**
士兵。入场曲 若自己场上有指挥官，自身获得免费进化。

**原文描述**
入场曲 如果自己的战场上有指挥官卡，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

---

### 115224010 《绚烂的劫夺》

**PyAST**
```
card 115224010 "雷维翁的智将" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=2):
    choice: #900214010
    choice: #900214020
    choice: #900214030
    choice: #900214040
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 1 #900214010
            add_to_hand 1 #900214020
            add_to_hand 1 #900214030
            add_to_hand 1 #900214040
            counter pp by 6
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900214010 or base_card_id==900214020 or base_card_id==900214030 or base_card_id==900214040)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择4种财宝(900214010~900214040)。[爆能强化6] 若PP>=6，将4种财宝各1张加入手牌，并回复6点PP；否则选择手牌中1张财宝复制1张加入手牌。

**原文描述**
·黄金短剑
·黄金之杯
·黄金之靴
·黄金首饰
增加1张抉择 所指定的卡片到手牌中。
爆能强化 6； 由原本的抉择 转变为各增加1张卡片到手牌中，并回复自己的PP 6点。

**结论**
错误：非爆能强化时应从4种财宝中抉择1张加入手牌，PyAST else 分支写成了从手牌选择1张财宝复制

---

### 115231010 《刚毅卓绝的武士》

**PyAST**
```
card 115231010 "苍蓝骑士·威尔伯特" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=3):
    traits: [士兵]
    clash:
        damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```

**真实效果**
士兵。交战时本回合自身受到的所有伤害变为0。入场曲 [爆能强化5] 若PP>=5，进化自身。

**原文描述**
交战时 到回合结束为止，这个随从受到的伤害皆转变为0。
入场曲 爆能强化 5； 使这个随从进化。

**结论**
通过

---

### 115231020 《姐姐剑士·静流》

**PyAST**
```
card 115231020 "迅雷的骑士·格尔德" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=3):
    traits: [雷维翁, 指挥官]
    keywords: [ward]
    fanfare:
        if union_burst(7):
            deal 3 damage to opponent:leader
            grant_keyword free_evolve to $self
```

**真实效果**
雷维翁，指挥官，守护。入场曲 若发动连结爆发(7)，对对方主战者造成3点伤害，自身获得免费进化。

**原文描述**
守护 
入场曲 连结爆发 ； 给予敌方的主战者3点伤害。获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

---

### 115234010 《贵族的舞蹈》

**PyAST**
```
card 115234010 "贵族的舞蹈" (Spell, clan=皇室护卫, cost=3, rarity=2):
    on_play [enhance(8)]:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 2)
        if ctr:pp_at_play >= 8:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 3)
            evolve $created
```

**真实效果**
[爆能强化8] 从牌库随机检索1张1费皇室随从和1张2费皇室随从直接召唤到场上；若PP>=8，再检索1张3费皇室随从召唤到场上并进化。

**原文描述**
随机将消费为1的皇家护卫随从卡与消费为2的皇家护卫随从卡各1张，由自己的牌堆召唤到战场上。
爆能强化 8； 再随机将1张消费为3的皇家护卫随从卡，由自己的牌堆召唤到战场上。使因此能力进入战场的随从全部进化。（进化时的能力将无法发动）

**结论**
错误：爆能强化8时应使因此能力进入战场的全部随从进化，PyAST只进化了最后一个3费随从

---

### 115241010 《不败剑圣·景光》

**PyAST**
```
card 115241010 "迅捷的雷维翁·尤斯提亚" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=4):
    traits: [雷维翁, 指挥官]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #115241010
                evolve $created
                lose_this_ability
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            buff $self +2/+0
            grant_keyword rush to $self
```

**真实效果**
雷维翁，指挥官。谢幕曲 赋予己方主战者“己方回合开始时，召唤1个景光(115241010)并使其进化，然后失去此能力”。入场曲 [爆能强化3] 若PP>=3，自身+2/+0并获得突进。

**原文描述**
谢幕曲 如果是自己的回合，则会给予自己的主战者「自己的回合开始时，召唤1个不败剑圣·景光到战场上并使其进化，而后失去此能力」效果。
入场曲 爆能强化 3； 获得+2/+0与突进 效果。

**结论**
错误：谢幕曲缺少「如果是自己的回合」的限定条件

---

### 115241020 《空腹公主·贪吃佩可》

**PyAST**
```
card 115241020 "空腹公主·贪吃佩可" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=4):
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
突进。己方回合结束时，自身+0/+1。入场曲 若发动连结爆发(7)，自身+3/+3，选择1个对方随从造成5点伤害。

**原文描述**
突进 
自己的回合结束时，获得+0/+1效果。
入场曲 连结爆发 ； 获得+3/+3效果。给予1个敌方的随从5点伤害。

**结论**
通过

---

### 115241030 《煌剑战士·亨莉雅妲》

**PyAST**
```
card 115241030 "煌剑战士·亨莉雅妲" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=4):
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
入场曲 若本局进化次数>=1获得守护；>=3回复3点PP；>=5回复己方主战者5点生命；>=7抽牌至手牌7张。

**原文描述**
入场曲 如果「这场对战中，自己的随从进化的次数」为1次以上，则会获得守护 效果。
如果为3次以上，则会额外再回复自己的PP 3点。
如果为5次以上，则会额外再回复自己的主战者5点生命值。
如果为7次以上，则会额外再抽取卡片至自己的手牌数为7张。

**结论**
通过

---

### 115311010 《符术的门生》

**PyAST**
```
card 115311010 "式神使者" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    choice: #900311090
    choice: #900311100
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900311090 or base_card_id==900311100)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
抉择式神·形代(900311090)或式神·纸人(900311100)。入场曲 选择手牌中1张式神·形代或式神·纸人复制1张加入手牌。

**原文描述**
·式神·小纸人
·式神·暴鬼
入场曲 增加1张抉择 所指定的卡片到手牌中。
---------- 
守护

**结论**
错误：1) 缺少守护关键词；2) 入场曲写成了从手牌选择复制，而非从抉择项中选择加入手牌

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
突进。入场曲 从本局被破坏的己方护符中随机选择1张复制1张加入手牌；若为那塔拉的大树(900034030)，自身+2/+2。

**原文描述**
突进 
入场曲 复制1张自己在本次对战里已被破坏的护符卡，并将该卡片加入自己的手牌中。如果加入的卡片为那塔拉的大树，则会获得+2/+2效果。（如果已被破坏的护符为复数时，则会在其中随机选择）

**结论**
通过

---

### 115311030 《奇幻魔鼠》

**PyAST**
```
card 115311030 "魔术师少女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(10)]:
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
入场曲 [爆能强化10] PP>=10召唤3个自身并使场上所有同名随从+3/+3；否则PP>=8召唤2个并+2/+2；否则PP>=5召唤1个并+1/+1。

**原文描述**
入场曲 爆能强化 5； 召唤1只奇幻魔鼠到战场上。给予全部自己的奇幻魔鼠+1/+1效果。
爆能强化 8； 由原本的召唤1只转变为召唤2只到战场上。由原本的+1/+1转变为+2/+2。
爆能强化 10； 由原本的召唤2只转变为召唤3只到战场上。由原本的+2/+2转变为+3/+3。

**结论**
错误：PyAST 只标注了 [enhance(10)]，缺少 enhance(5) 和 enhance(8)

---

### 115314010 《式神役使之术》

**PyAST**
```
card 115314010 "真理之钥" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        if prop:DeckCount <= 20:
            summon 1 #900311100
        else:
            summon 1 #900311090
```

**真实效果**
若己方牌库<=20张，召唤1个式神·纸人(900311100)；否则召唤1个式神·形代(900311090)。

**原文描述**
召唤1个式神·小纸人到战场上。
如果自己牌堆中的卡片张数为20以下，则会由原本的式神·小纸人转变为召唤1个式神·暴鬼到战场上。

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
魔力增幅：自身费用-1。己方式神·形代或式神·纸人进场时，使其获得守护。入场曲 召唤1个式神·形代(900311090)。

**原文描述**
魔力增幅 消费-1
每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从守护 效果。
入场曲 召唤1个式神·小纸人到战场上。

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
魔力增幅：自身费用-1。己方式神·形代或式神·纸人进场时，使其+1/+0并获得突进。入场曲 召唤1个式神·纸人(900311100)。

**原文描述**
魔力增幅 消费-1
每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从+1/+0与突进 效果。
入场曲 召唤1个式神·暴鬼到战场上。

**结论**
通过

---

### 115324010 《大红莲之术》

**PyAST**
```
card 115324010 "大红莲之术" (Spell, clan=巫师, cost=6, rarity=2):
    on_play:
        deal 3 damage to opponent:board<Follower> All
        if prop:DeckCount <= 20:
            add_to_hand 1 #900314030
```

**真实效果**
对所有对方随从造成3点伤害；若己方牌库<=20张，将1张红莲的法术(900314030)加入手牌。

**原文描述**
给予敌方的随从全体3点伤害。
如果自己牌堆中的卡片张数为20以下，则会增加1张红莲的法术卡片到手牌中。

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
```

**真实效果**
入场曲 使自己所有手牌魔力增幅1次。若发动连结爆发(7)，选择1个对方随从造成7点伤害，对对方主战者造成2点伤害。

**原文描述**
入场曲 发动魔力增幅 。
连结爆发 ； 给予1个敌方的随从7点伤害，并给予敌方的主战者2点伤害。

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
```

**真实效果**
入场曲 召唤1个式神·纸人(900311100)，从牌库随机抽取2张不同名的具有魔力增幅的随从。

**原文描述**
入场曲 召唤1个式神·暴鬼到战场上。随机将2张名称各不相同并有「魔力增幅 效果」的随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 115332010 《真理的魔镜》

**PyAST**
```
card 115332010 "真理的魔镜" (Amulet, clan=巫师, cost=2, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 2
        spawn_copy 1 of $selected to Board
        if count(self:board<Amulet> other All where has trait 土之印) > 0:
            add_to_hand 1 #900311080
```

**真实效果**
入场曲 选择1个费用<=2的对方随从复制1个召唤到场上；若自己场上有其他土之印护符，将1张真理的术式(900311080)加入手牌。

**原文描述**
入场曲 指定1个消费为2以下的敌方随从，并使1个与之同名的随从进入自己的战场。
入场曲 如果自己的战场上有其他的土之印护符，则会增加1张真理的术式卡片到手牌中。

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
魔力增幅：自身费用-1。己方形代或纸人进场时使其获得疾驰。入场曲 召唤形代、纸人、天后(900311120)各1个。

**原文描述**
魔力增幅 消费-1
每当式神·小纸人或式神·暴鬼进入自己的战场时，给予该随从疾驰 效果。
入场曲 召唤1个式神·天后、1个式神·暴鬼与1个式神·小纸人到战场上。

**结论**
通过

---

### 115341020 《猫耳魔法使·凯留》

**PyAST**
```
card 115341020 "猫耳魔法使·凯留" (Follower, clan=巫师, cost=6, atk=4, life=6, rarity=4):
    fanfare:
        set_stats opponent:leader to _/(prop:MaxLife(opponent:leader) - 5)
        if union_burst(7):
            repeat 5 times:
                deal 1 damage to opponent:board<Follower> Random(1)
                deal 1 damage to opponent:leader
```

**真实效果**
入场曲 使对方主战者生命上限变为(当前上限-5)。若发动连结爆发(7)，重复5次：随机对1个对方随从造成1点伤害，对对方主战者造成1点伤害。

**原文描述**
入场曲 使敌方主战者生命值的最大值-5。
连结爆发 ； 给予随机1个敌方的随从与敌方的主战者各1点伤害。此行动将进行5次。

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
            damage_modifier TakenCap amount=4 mask=All reduce on self:leader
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
结晶1（土之印，无倒数），在场期间己方主战者受到的伤害被压到 4；己方回合结束时抽1张牌，己方回合开始时回复己方主战者1点生命并发动1次土之秘术。本体入场曲：自身获得+X/+X（X为本局被破坏的己方土之印数量），选择1个对方随从或主战者造成等同于自身攻击力的伤害。

**原文描述**
结晶 1； 土之印
只要这个护符在战场上，自己的主战者所受到的伤害如果为5以上，则会转变为4。
自己的回合结束时，抽取1张卡片。
自己的回合开始时，回复自己的主战者1点生命值，发动1次土之秘术。
---------- 
入场曲 获得+X/+X效果。X为「本次对战中自己已被破坏的土之印护符数」。给予敌方的主战者或1个敌方的随从与「这个随从的攻击力」等量的伤害。

**结论**
通过（原记的四处缺陷均已修复：结晶补上土之印特性、补上主战者减伤光环、"turn_start" 补上土之秘术、去掉误加的 countdown(3)）。
减伤光环用 `damage_modifier TakenCap amount=4`（伤害统一压到 4 以下）表达「受到 5 以上伤害转变为 4」，与原记的 `max_incoming=5` 相反——`max_incoming` 的语义是「不超过该值的伤害才受修正」，写成 5 会让 6 点以上伤害原样通过。

---

### 115411010 《蛇腹剑龙骑士》

**PyAST**
```
card 115411010 "蛇腹剑龙骑士" (Follower, clan=龙, cost=2, atk=1, life=1, rarity=1):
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
入场曲 [爆能强化6] 若PP>=6，重复2次随机对1个对方随从造成2点伤害，且自身+3/+3；否则重复2次随机对1个对方随从造成1点伤害。

**原文描述**
入场曲 随机给予2个敌方的随从各1点伤害。
爆能强化 6； 由原本的1点伤害转变为2点伤害。获得+3/+3效果。

**结论**
通过

---

### 115411020 《三戟鱼人》

**PyAST**
```
card 115411020 "三戟鱼人" (Follower, clan=龙, cost=7, atk=6, life=6, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900444020):
        buff $trigger +1/+1
        grant_keyword ward to $trigger
    fanfare:
        summon 1 #900444020
```

**真实效果**
每当己方虎鲸(900444020)进场时，使其+1/+1并获得守护。入场曲 召唤1个虎鲸。

**原文描述**
每当虎鲸进入自己的战场时，给予该随从+1/+1与守护 效果。
入场曲 召唤1只虎鲸到战场上。

**结论**
通过

---

### 115411030 《猛毒双冠龙》

**PyAST**
```
card 115411030 "猛毒双冠龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=1):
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
入场曲 若自己场上有那塔拉的大树(900034030)，选择1个破坏并使自身获得必杀。谢幕曲 若自己场上没有那塔拉的大树，召唤1个那塔拉的大树。

**原文描述**
入场曲 如果自己的战场上有那塔拉的大树，则会随机破坏1个该护符，并获得必杀 效果。
谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。

**结论**
通过

---

### 115414010 《武力炎翔》

**PyAST**
```
card 115414010 "武力炎翔" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+0 [dur=ThisTurn]
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```

**真实效果**
选择1个己方随从本回合+1/+0，选择1个对方随从造成2点伤害。

**原文描述**
到回合结束为止，给予1个自己的随从+1/+0效果。
给予1个敌方的随从2点伤害。
（在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）

**结论**
通过

---

### 115421010 《松绿龙军师》

**PyAST**
```
card 115421010 "松绿龙军师" (Follower, clan=龙, cost=6, atk=3, life=5, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
疾驰。攻击时 若攻击对象为主战者，随机对1个对方随从造成3点伤害。

**原文描述**
疾驰 
攻击时 如果对敌方的主战者进行攻击，则会随机给予1个敌方的随从3点伤害。

**结论**
通过

---

### 115421020 《水鳞猛将》

**PyAST**
```
card 115421020 "水鳞猛将" (Follower, clan=龙, cost=3, atk=1, life=4, rarity=2):
    on_destroy on(self:board<Follower> other All) max=1:
        spawn_copy 1 of $trigger to Hand
    clash:
        buff $self +0/+1
```

**真实效果**
每回合1次，其他己方随从被破坏时，将1张其复制加入手牌。交战时 自身+0/+1。

**原文描述**
当自己的其他随从被破坏时，则会使1张与之同名的随从卡加入自己的手牌中。（每个回合仅限发动1次）
交战时 获得+0/+1效果。

**结论**
通过

---

### 115421030 《履冰龙战士》

**PyAST**
```
card 115421030 "履冰龙战士" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```

**真实效果**
入场曲 若觉醒状态，自身获得疾驰。

**原文描述**
入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。

**结论**
通过

---

### 115431010 《不死鸟女帝》

**PyAST**
```
card 115431010 "不死鸟女帝" (Follower, clan=龙, cost=5, atk=5, life=4, rarity=3):
    keywords: [rush]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ambush to $selected
```

**真实效果**
突进。入场曲 选择1个其他己方随从使其获得潜行。

**原文描述**
突进 
入场曲 给予1个自己的其他随从潜行 效果。

**结论**
通过

---

### 115431020 《懦弱的龙少女·祈梨》

**PyAST**
```
card 115431020 "懦弱的龙少女·祈梨" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    keywords: [ambush]
    fanfare:
        if union_burst(7):
            grant_ability to opponent:board<Follower> All:
                turn_start turn=Self:
                    deal 1 damage to self:leader
                    deal 2 damage to $self
```

**真实效果**
潜行。入场曲 若发动连结爆发(7)，赋予所有对方随从“己方回合开始时，对己方主战者造成1点伤害，对自身造成2点伤害”。

**原文描述**
潜行 
入场曲 连结爆发 ； 给予敌方的随从全体「自己的回合开始时，给予自己的主战者1点伤害，并给予这个随从2点伤害」效果。

**结论**
通过

---

### 115431030 《稀世金属秘龙》

**PyAST**
```
card 115431030 "稀世金属秘龙" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=3):
    aura:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
    on_damaged on($self):
        buff $self -1/-1
```

**真实效果**
光环：自身受到的所有伤害变为0。自身受到伤害时，自身-1/-1。

**原文描述**
这个随从受到的伤害皆转变为0。
这个随从受到伤害时，获得-1/-1效果。（伤害值为0也会发动）（生命值的最大值为0以下的随从将会被破坏）

**结论**
通过

---

### 115441010 《霸业龙人·卧龙》

**PyAST**
```
card 115441010 "霸业龙人·卧龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    choice: #900441070 if ctr:pp >= 5
    choice: #900441080 if ctr:pp >= 5
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #900441070
            summon 1 #900441080
        else:
            if ctr:pp_at_play >= 5:
                select self:hand<Card> Choose(1) where (base_card_id==900441070 or base_card_id==900441080)
                move $selected to Board
```

**真实效果**
抉择(若PP>=5)：霸业之金龙(900441070)或霸业之银龙(900441080)。入场曲 [爆能强化9] 若PP>=9，召唤各1个；否则若PP>=5，将抉择的牌移至战场。

**原文描述**
·霸业之金龙
·霸业之银龙
如果这张卡片在手牌中，并且自己剩余的PP为5以上，则会发动入场曲 爆能强化 5； 使1张抉择 所指定的卡片到战场上。
爆能强化 9； 由原本的抉择 转变为各召唤1只到战场上。

**结论**
错误：PyAST 只标注了 [enhance(9)]，缺少 enhance(5)

---

### 115441020 《挑衅少女·嘉夜》

**PyAST**
```
card 115441020 "挑衅少女·嘉夜" (Follower, clan=龙, cost=7, atk=4, life=5, rarity=4):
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
突进。攻击时 若攻击对象不是主战者，自身+2/+2且本回合可攻击次数变为2。入场曲 若发动连结爆发(7)，自身获得疾驰且受到的所有伤害变为0。

**原文描述**
突进 
攻击时 如果对随从进行攻击，则会获得+2/+2效果，并到回合结束为止，获得「这个随从在1回合中可进行2次攻击」效果。
入场曲 连结爆发 ； 获得疾驰 与「下一次受到的伤害转变为0」效果。

**结论**
错误：damage_modifier TakenCap amount=0 缺少单次生效限制，变成了永久伤害变为0而非仅下一次

---

### 115441030 《暗夜狱龙》

**PyAST**
```
card 115441030 "暗夜狱龙" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=4):
    keywords: [ambush]
    fanfare:
        if overflow:
            counter max_pp by -1
            buff $self +1/+1
            grant_keyword storm to $self
```

**真实效果**
潜行。入场曲 若觉醒状态，最大PP-1，自身+1/+1并获得疾驰。

**原文描述**
潜行 
入场曲 如果觉醒 状态已发动，则会使自己的PP最大值-1，并获得+1/+1与疾驰 效果。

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
无法被攻击。入场曲 [爆能强化6] 若PP>=6进化自身。攻击时 若攻击对象不是主战者且目标生命<=2，消耗3墓地将目标消失。

**原文描述**
无法对这个随从进行攻击。
攻击时 如果对生命值为2以下的随从进行攻击，（在计算伤害之前）则会发动死灵术 3； 使该随从消失。
入场曲 爆能强化 6； 使这个随从进化。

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
谢幕曲 若自己场上有那塔拉的大树(900034030)，召唤1个骷髅(900511010)；否则将1张骷髅加入手牌。

**原文描述**
谢幕曲 增加1张骷髅士兵卡片到手牌中。如果自己的战场上有那塔拉的大树，则会由原本的增加到手牌中转变为召唤到战场上。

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
入场曲 若自己场上有其他随从，选择1个破坏，抽1张牌并回复己方主战者4点生命。

**原文描述**
入场曲 如果自己的战场上有其他随从，则会破坏1个自己的其他随从，并抽取1张卡片，而后回复自己的主战者4点生命值。

**结论**
通过

---

### 115514010 《百鬼夜行》

**PyAST**
```
card 115514010 "百鬼夜行" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            tutor self:deck<Follower> Random(1) where has clan 死灵术士
            if prop:BaseAttack($buried) == 1 or prop:BaseLife($buried) == 1:
                draw 1
```

**真实效果**
葬送1张随从；若成功葬送，从牌库随机抽取1张死灵随从，且若被葬送随从基础攻击力为1或基础生命值为1，抽1张牌。

**原文描述**
如果葬送 已发动，则会随机将1张死灵法师随从卡，由自己的牌堆抽取到手牌中。
如果葬送 的对象为「原始攻击力或原始生命值为1」的随从卡，则会由原本的1张转变为抽取2张卡片到手牌中。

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
入场曲 [爆能强化8] 若PP>=8，自身+4/+4并选择1个对方随从破坏；否则选择1个对方随从使其直到对方回合结束为止无法攻击。

**原文描述**
入场曲 使1个敌方的随从于下个回合无法进行攻击。
爆能强化 8； 获得+4/+4效果，并由原本的于下个回合无法进行攻击转变为破坏1个敌方的随从。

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
入场曲 从牌库随机抽取1张非同名的基础攻击力为1的随从，再随机抽取1张非同名的基础生命值为1的随从。

**原文描述**
入场曲 随机将原始攻击力为1的随从卡与原始生命值为1的随从卡（火之车除外）各1张，由自己的牌堆抽取到手牌中。

**结论**
通过

---

### 115523010 《冥界之入魂道》

**PyAST**
```
card 115523010 "冥界之入魂道" (Amulet, clan=死灵术士, cost=7, rarity=2):
    countdown(3)
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            reanimate(7)
    on_reanimate turn=Self on(self:board<Follower> All):
        pay shadow(4):
            grant_keyword storm to $trigger
```

**真实效果**
倒数3。入场曲 葬送1张随从，若成功则唤灵(7)。己方回合中己方随从被唤灵时，消耗4墓地使其获得疾驰。

**原文描述**
倒数 3
自己的回合中，每当有随从因亡者召还 进入自己的战场时，发动死灵术 4； 给予该随从疾驰 效果。
入场曲 如果葬送 已发动，则会发动亡者召还 7

**结论**
通过

---

### 115531010 《布丁幽灵·宫子》

**PyAST**
```
card 115531010 "布丁幽灵·宫子" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        if union_burst(7):
            add_to_hand 1 #900511180
```

**真实效果**
入场曲 自身受到的所有伤害变为0（TakenCap amount=0）。若发动连结爆发(7)，将1张900511180加入手牌。

**原文描述**
入场曲 获得「下一次受到的伤害转变为0」效果。
连结爆发 ； 增加1张把你变成布丁哟卡片到手牌中。

**结论**
错误：damage_modifier TakenCap amount=0 缺少单次生效限制，变成了永久伤害变为0而非仅下一次

---

### 115531020 《酒吞童子》

**PyAST**
```
card 115531020 "酒吞童子" (Follower, clan=死灵术士, cost=4, atk=1, life=4, rarity=3):
    keywords: [bane]
    fanfare:
        pay shadow(8):
            recover_ep 1
```

**真实效果**
必杀。入场曲 消耗8墓地回复1点EP。

**原文描述**
必杀 
入场曲 死灵术 8； 回复自己的EP 1点。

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
谢幕曲 回复己方主战者等同于自身攻击力的生命。入场曲 [爆能强化7] 若PP>=7，自身+3/+3，获得守护，选择1个对方随从破坏。

**原文描述**
谢幕曲 回复自己的主战者X点生命值。X为「这个随从的攻击力值」。
入场曲 爆能强化 7； 获得+3/+3与守护 效果。破坏1个敌方的随从。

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
激奏5召唤3个一尾狐(900511190)；激奏2召唤1个900511190。己方900511190进场时使其+1/+0并获得吸血。本体入场曲 召唤4个900511190。

**原文描述**
激奏 2； 召唤1只一尾狐到战场上。
激奏 5； 召唤3只一尾狐到战场上。
---------- 
每当一尾狐进入自己的战场时，给予该随从+1/+0与吸血 效果。
入场曲 召唤4只一尾狐到战场上。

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
入场曲 若发动连结爆发(7)，选择1个对方随从造成4点伤害；若其原本生命<=4，对所有对方随从和对方主战者各造成2点伤害。

**原文描述**
入场曲 连结爆发 ； 指定1个敌方的随从，并给予该随从4点伤害。如果指定的随从（在给予伤害之前）的生命值为4以下，则会额外再给予敌方的主战者与敌方的随从全体2点伤害。

**结论**
通过

---

### 115541030 《驭魂苏生者·阿卡斯》

**PyAST**
```
card 115541030 "驭魂苏生者·阿卡斯" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    crystallize #115541030 (cost=3):
        countdown(10)
        on_evolve on(self:board<Follower> All):
            summon 1 #900511020
            advance_countdown $self by 2
        last_words:
            summon 1 #115541030
    keywords: [untouchable]
    turn_end turn=Self:
        set_stats $self to (prop:TurnIndex)/(prop:TurnIndex)
```

**真实效果**
结晶3：倒数10，己方随从进化时召唤1个怨灵(900511020)并使自身倒数减少2；谢幕曲召唤1个阿卡斯(115541030)。本体：无法被能力指定(untouchable)。己方回合结束时，将自身攻防变为(回合数)/(回合数)。

**原文描述**
结晶 3； 倒数 10
能力无法破坏或使这个护符消失。（倒数 效果可以破坏这个护符）
每当自己的随从进化时，召唤1个怨灵到战场上，并使这个护符减少2回合倒数 。
谢幕曲 召唤1个驭魂苏生者·阿卡斯到战场上。
---------- 
能力无法破坏或使这个随从消失。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
自己的回合结束时，使这个随从的攻击力/生命值转变为X/X。X为「自己的本回合数」。

**结论**
错误：1) 结晶3缺少「能力无法破坏或使这个护符消失」；2) 本体缺少「能力无法破坏或使这个随从消失」，错写成了 untouchable（无法被能力指定）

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
入场曲 对己方主战者造成1点伤害，召唤1个丛林蝙蝠(900611010)。

**原文描述**
入场曲 给予自己的主战者1点伤害。召唤1只丛林蝙蝠到战场上。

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
入场曲 若狂乱(wrath>=7)，赋予自身“己方回合结束时回复己方主战者3点生命”；否则赋予自身“己方回合结束时对己方主战者和自身各造成1点伤害”。

**原文描述**
入场曲 如果狂乱 状态未发动，则会获得「自己的回合结束时，给予自己的主战者与这个随从1点伤害」效果。如果狂乱 状态已发动，则会获得「自己的回合结束时，回复自己的主战者3点生命值」效果。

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
激奏2：召唤2个毒蛇(900611020)。本体：守护。入场曲 选择1个对方随从造成3点伤害；若复仇状态，回复己方主战者3点生命。

**原文描述**
激奏 2； 召唤2只毒蛇到战场上。
---------- 
守护 
入场曲 给予1个敌方的随从3点伤害。如果复仇 状态已发动，则会回复自己的主战者3点生命值。

**结论**
通过

---

### 115613010 《疾奔的兽皮》

**PyAST**
```
card 115613010 "疾奔的兽皮" (Amulet, clan=吸血鬼, cost=2, rarity=1):
    countdown(3)
    turn_start turn=Opponent:
        select self:board<Follower> Random(1) where has clan 吸血鬼
        grant_keyword bane to $selected
        if ctr:leader_damaged_last_turn > 0:
            buff $selected +1/+1
```

**真实效果**
倒数3。对方回合开始时，随机使1个己方吸血鬼随从获得必杀；若上回合己方主战者受到过伤害，使其+1/+1。

**原文描述**
倒数 3
敌方的回合开始时，随机给予1个自己的吸血鬼随从必杀 效果。如果上个自己的回合中自己的主战者已受到伤害，则会额外再给予该随从+1/+1效果。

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
突进。入场曲 若狂乱(wrath>=7)，召唤2个狮爪少女(115621010)。

**原文描述**
突进 
入场曲 如果狂乱 状态已发动，则会召唤2个狮爪少女到战场上。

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
入场曲 若非复仇状态，对己方主战者造成1点伤害，本回合使己方主战者视为处于复仇状态。

**原文描述**
入场曲 如果复仇 状态未发动，则会给予自己的主战者1点伤害，并到回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。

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
```

**真实效果**
入场曲 [爆能强化7] 若对方场上卡牌>=4张，自身获得免费进化；若PP>=7，自身+5/+5并获得必杀。

**原文描述**
入场曲 如果敌方战场上的卡片张数为4以上，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
爆能强化 7； 获得+5/+5与必杀 效果。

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
        restore 2 life to self:leader
```

**真实效果**
入场曲 对双方主战者各造成1点伤害；若本回合从牌库加入手牌的牌>=2张，再对双方主战者各造成1点伤害。谢幕曲 回复己方主战者2点生命。

**原文描述**
入场曲 给予双方的主战者各1点伤害。如果渴望 状态已发动则会使上述效果再发动1次。（所抽取之卡片也列入计算）
谢幕曲 回复自己的主战者2点生命值。

**结论**
通过

---

### 115631020 《魅惑的教鞭·伊绪》

**PyAST**
```
card 115631020 "魅惑的教鞭·伊绪" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    keywords: [drain]
    fanfare:
        if union_burst(7):
            select opponent:board<Follower> Choose(1) -> $a
            select opponent:board<Follower> other Choose(1) -> $b
            deal prop:Attack($b) damage to $a
            deal prop:Attack($a) damage to $b
```

**真实效果**
吸血。入场曲 若发动连结爆发(7)，选择2个对方随从互相造成等同于对方攻击力的伤害。

**原文描述**
吸血 
入场曲 连结爆发 ； 指定2个敌方的随从。给予前者与「后者的攻击力」等量的伤害，并给予后者与「前者的攻击力」等量的伤害。

**结论**
通过

---

### 115634010 《不祥的侵蚀》

**PyAST**
```
card 115634010 "永冻土之贝西摩斯" (Follower, clan=吸血鬼, cost=9, atk=8, life=8, rarity=3):
    crystallize #115634010 (cost=2):
        countdown(2)
        fanfare:
            draw 2
        last_words:
            deal 2 damage to self:leader
    fanfare:
        deal 5 damage to opponent:board<Follower> Random(1)
        deal 5 damage to opponent:leader
        if ctr:wrath >= 7:
            deal 5 damage to opponent:board<Follower> Random(1)
            deal 5 damage to opponent:leader
```

**真实效果**
9费8/8随从（PyAST内名字为永冻土之贝西摩斯）。结晶2：倒数2，入场曲抽2张牌，谢幕曲对己方主战者造成2点伤害。本体入场曲：随机对1个对方随从和对方主战者造成5点伤害；若狂乱，再随机对1个对方随从和对方主战者造成5点伤害。

**原文描述**
给予自己的主战者1点伤害。
抽取1张卡片。
如果自己的战场上有那塔拉的大树，则会回复自己的主战者2点生命值。回复自己的PP 1点。

**结论**
错误：整张卡的数据与永冻土之贝西摩斯错位，实际应为法术而非9费随从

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
```

**真实效果**
对方回合开始时若上回合己方主战者受到过伤害，回复己方主战者3点生命。入场曲 若狂乱，自身获得免费进化。

**原文描述**
敌方的回合开始时，如果上个自己的回合中自己的主战者已受到伤害，则会回复自己的主战者3点生命值。
入场曲 如果狂乱 状态已发动，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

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
对方回合开始时若上回合己方主战者受到过伤害，自身+1/+1。交战时回满生命。入场曲 若发动连结爆发(7)，选择1个对方随从造成3点伤害，对对方主战者造成3点伤害，回复己方主战者3点生命。

**原文描述**
敌方的回合开始时，如果上个自己的回合中自己的主战者已受到伤害，则会获得+1/+1效果。
与敌方的随从交战过后，如果这个随从仍未被破坏，则会使这个随从的生命值回复至上限。
入场曲 连结爆发 ； 给予1个敌方的随从3点伤害，并给予敌方的主战者3点伤害。回复自己的主战者3点生命值。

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
结晶2：倒数2，入场曲抽2张，谢幕曲对己方主战者造成2点伤害。本体入场曲：随机对1个对方随从造成5点伤害（狂乱时10点），对对方主战者造成5点伤害（狂乱时10点）。

**原文描述**
结晶 2； 倒数 2
入场曲 抽取2张卡片。
谢幕曲 给予自己的主战者2点伤害。
---------- 
入场曲 给予随机1个敌方的随从与敌方的主战者各5点伤害。如果狂乱 状态已发动，则会由原本的5点伤害转变为10点伤害。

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
                summon 1 #900711160
                lose_this_ability
```

**真实效果**
谢幕曲 赋予己方主战者“己方回合开始时召唤1个圣骑兵(900711160)，然后失去此能力”。

**原文描述**
谢幕曲 给予自己的主战者「自己的回合开始时，召唤1个圣骑兵到战场上，并失去此能力」效果。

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
结晶1：倒数4，谢幕曲召唤1个自身。本体进场时回复己方主战者3点生命。

**原文描述**
结晶 1； 倒数 4
谢幕曲 召唤1个心静之翼族到战场上。
---------- 
这个随从进入战场时，回复自己的主战者3点生命值。

**结论**
通过

---

### 115711030 《圣洁狮鹫兽》

**PyAST**
```
card 115711030 "圣洁狮鹫兽" (Follower, clan=主教, cost=3, atk=1, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            grant_keyword ward to $self
        else:
            discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost <= 1
```

**真实效果**
入场曲 [爆能强化7] 若PP>=7，自身+4/+4并获得守护；否则从牌库随机检索1张费用<=1的护符召唤到场上。

**原文描述**
入场曲 随机将1张消费为1以下的护符卡，由自己的牌堆召唤到战场上。
爆能强化 7； 获得+4/+4与守护 效果。

**结论**
错误：爆能强化7应在召唤护符的基础上额外+4/+4与守护，PyAST写成了 if/else 互斥

---

### 115714010 《崇高的反击》

**PyAST**
```
card 115714010 "崇高的反击" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1) -> $a
        select opponent:board<Follower> Choose(1) -> $b
        if has ward($a):
            buff $a +1/+1
        deal prop:Attack($a) damage to $b
```

**真实效果**
选择1个己方随从和1个对方随从；若己方随从有守护，使其+1/+1；对对方随从造成等同于己方随从攻击力的伤害。

**原文描述**
指定1个自己的随从与1个敌方的随从。
如果前者有守护 效果，则会使其获得+1/+1效果。
给予后者与「前者的攻击力」等量的伤害。
（在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）

**结论**
通过

---

### 115721010 《神圣长枪手》

**PyAST**
```
card 115721010 "神圣长枪手" (Follower, clan=主教, cost=5, atk=2, life=5, rarity=2):
    keywords: [ward]
    turn_end turn=Self:
        summon 1 #900711160
        buff self:board<Follower> All where base_card_id==900711160 +1/+1
```

**真实效果**
守护。己方回合结束时，召唤1个圣骑兵(900711160)，使己方场上所有圣骑兵+1/+1。

**原文描述**
守护 
自己的回合结束时，召唤1个圣骑兵到战场上，并给予全部自己的圣骑兵+1/+1效果。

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
入场曲 若自己场上有其他守护随从，自身获得疾驰。

**原文描述**
入场曲 如果自己的战场上有其他拥有「守护 效果」的随从，则会获得疾驰 效果。

**结论**
通过

---

### 115723010 《翼之圣域》

**PyAST**
```
card 115723010 "翼之圣域" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(2)
    last_words:
        summon 1 #900711060
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            restore 2 life to self:leader
```

**真实效果**
倒数2。谢幕曲 召唤1个壮丽大神隼(900711060)；若自己场上有那塔拉的大树(900034030)，回复己方主战者2点生命。

**原文描述**
倒数 2
谢幕曲 召唤1只壮丽大神隼到战场上。如果自己的战场上有那塔拉的大树，则会回复自己的主战者2点生命值。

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
入场曲 [爆能强化5] 统计本局被破坏的己方守护随从数量X，自身+X/+X；若PP>=5，选择1个对方随从造成X点伤害。

**原文描述**
入场曲 获得+X/+X效果。X为「被破坏时拥有守护 效果之自己的随从数」。
爆能强化 5； 给予1个敌方的随从X点伤害。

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
入场曲 回复己方主战者2点生命。若发动连结爆发(7)，直到对方回合结束为止，使己方主战者和所有己方随从受到的能力伤害变为0。

**原文描述**
入场曲 回复自己的主战者2点生命值。
连结爆发 ； 到敌方的回合结束为止，给予自己的主战者与自己的随从全体「能力给予的伤害皆转变为0（攻击给予的伤害不受影响）」效果。

**结论**
通过

---

### 115734010 《崇敬的实现》

**PyAST**
```
card 115734010 "崇敬的实现" (Spell, clan=主教, cost=5, rarity=3):
    on_play:
        select self:board<Amulet> Choose(1)
        spawn_copy 4 of $selected to Board
```

**真实效果**
选择1个己方护符，召唤4个其复制。

**原文描述**
指定1个自己的护符，并召唤4个与之同名的护符到战场上。

**结论**
通过

---

### 115741010 《尊荣骑士·维尔伯特》

**PyAST**
```
card 115741010 "尊荣骑士·维尔伯特" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=4):
    accelerate #115741010 (cost=3):
        on_play:
            summon 2 #900711160
    keywords: [ward]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 2 #900711160
    fanfare:
        grant_ability to self:leader:
            on_attack turn=Opponent on(opponent:board<Follower> All):
                if has ward($trigger):
                    deal 2 damage to opponent:leader
```

**真实效果**
激奏3：召唤2个圣骑兵(900711160)。本体：守护。谢幕曲 赋予己方主战者“己方回合开始时召唤2个圣骑兵”。入场曲 赋予己方主战者“对方回合中对方随从攻击时，若攻击者($trigger)有守护，对对方主战者造成2点伤害”。

**原文描述**
激奏 3； 召唤2个圣骑兵到战场上。
---------- 
守护 
谢幕曲 给予自己的主战者「自己的回合开始时，召唤2个圣骑兵到战场上，并失去此能力」效果。
入场曲 这场对战中，给予自己的主战者「敌方的回合中，当敌方随从对有守护 效果的我方随从进行攻击时，给予敌方的主战者2点伤害」效果。主战者无法重复迭加此效果。

**结论**
错误：1) 谢幕曲缺少 lose_this_ability；2) 入场曲判断的是攻击者($trigger)是否有守护，而非被攻击的我方随从是否有守护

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
```

**真实效果**
入场曲 若自己场上护符>=2，自身获得免费进化。若发动连结爆发(7)，若己方主战者生命<=5，对所有对方随从造成5点伤害，否则造成3点伤害。

**原文描述**
入场曲 如果自己战场上的护符数为2以上，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
连结爆发 ； 给予敌方的随从全体3点伤害。如果自己主战者的生命值为5以下，则会由原本的3点伤害转变为5点伤害。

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
入场曲 从牌库随机检索2张不同名的基础攻击力<=2的主教随从召唤到场上。

**原文描述**
入场曲 随机将2张名称各不相同且「原始攻击力为2以下」的主教随从卡，由自己的牌堆召唤到战场上。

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
入场曲 选择1个受到增益的对方随从破坏。

**原文描述**
入场曲 破坏1个攻击力或生命值因能力而获得+效果的敌方随从。

**结论**
通过

---

### 115811020 《重力柔术士》

**PyAST**
```
card 115811020 "重力柔术士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    turn_end turn=Self:
        if ctr:pp >= 1:
            summon 1 #900811040
        if ctr:pp >= 3:
            summon 1 #900811030
```

**真实效果**
己方回合结束时，若PP>=1召唤1个解析的创造物(900811040)；若PP>=3召唤1个神秘的创造物(900811030)。

**原文描述**
自己的回合结束时，如果自己剩余的PP为1以上，则会召唤1个解析的创造物到战场上。如果为3以上，则会额外再召唤1个神秘的创造物到战场上。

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
入场曲 若己方牌库张数为偶数或自己场上有那塔拉的大树(900034030)，自身获得潜行直到对方回合结束。

**原文描述**
入场曲 如果共鸣 状态已发动或自己的战场上有那塔拉的大树，则到敌方的回合结束为止，获得潜行 效果。

**结论**
通过

---

### 115814010 《全神贯注》

**PyAST**
```
card 115814010 "全神贯注" (Spell, clan=复仇者, cost=0, rarity=1):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:pp >= 3:
                    draw 2
                    restore 2 life to self:leader
                else:
                    if ctr:pp >= 1:
                        draw 1
```

**真实效果**
赋予己方主战者“己方回合结束时，若PP>=3抽2张牌并回复2点生命；否则若PP>=1抽1张牌”。

**原文描述**
给予自己的主战者「自己的回合结束时，如果自己剩余的PP为1以上，则会抽取1张卡片。如果为3以上，则会由原本的抽取1张转变为抽取2张，并回复自己的主战者2点生命值。自己的回合结束时，失去此能力」效果。（主战者可以重复迭加此效果）

**结论**
错误：缺少 lose_this_ability，导致变成永久主战者效果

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
己方回合结束时，若PP>=3随机对1个对方随从造成2点伤害并对对方主战者造成1点伤害；否则若PP>=1随机对1个对方随从造成1点伤害。

**原文描述**
自己的回合结束时，如果自己剩余的PP为1以上，则会随机给予1个敌方的随从1点伤害。如果为3以上，则会由原本的随机给予1个敌方的随从1点伤害，转变为随机给予1个敌方的随从2点伤害，并给予敌方的主战者1点伤害。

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
己方回合结束时，对所有对方随从造成等同于当前PP的伤害，然后失去此能力。

**原文描述**
自己的回合结束时，给予敌方的随从全体X点伤害，并失去此能力。X为「自己剩余的PP值」。

**结论**
通过

---

### 115823010 《布偶收藏箱》

**PyAST**
```
card 115823010 "布偶收藏箱" (Amulet, clan=复仇者, cost=3, rarity=2):
    countdown(1)
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        transform $selected into #900841040
    last_words:
        summon 1 #900841040
```

**真实效果**
倒数1。入场曲 选择1个对方随从或护符，变身为洛可可的泰迪熊(900841040)。谢幕曲 召唤1个洛可可的泰迪熊(900841040)。

**原文描述**
倒数 1
入场曲 使1个敌方的随从或1个敌方的护符变身为洛可可的泰迪熊。
谢幕曲 召唤1个洛可可的泰迪熊到战场上。

**结论**
通过

---

### 115831010 《钢刃暗器师》

**PyAST**
```
card 115831010 "钢刃暗器师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 1:
            add_to_hand 1 #900811010
        if ctr:pp >= 3:
            buff self:hand<Card> All where base_card_id==900811010 +4/+0
```

**真实效果**
己方回合结束时，若PP>=1将1张悬丝傀儡(900811010)加入手牌；若PP>=3使手牌中所有悬丝傀儡+4/+0。

**原文描述**
自己的回合结束时，如果自己剩余的PP为1以上，则会增加1张悬丝傀儡卡片到手牌中。如果为3以上，则会给予该随从+4/+0效果。

**结论**
错误：PP>=3时应只给予刚加入手牌的那张悬丝傀儡+4/+0，PyAST写成了给手牌中所有悬丝傀儡+4/+0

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
守护。入场曲 若己方牌库张数为偶数，自身+3/+3。

**原文描述**
守护 
入场曲 如果共鸣 状态已发动，则会获得+3/+3效果。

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
入场曲 选择1个其他己方随从使其获得守护；若其已进化，使其+1/+1，抽1张牌并回复1点PP。

**原文描述**
入场曲 给予1个自己的其他随从守护 效果。如果该随从为进化后状态，则会额外再获得+1/+1效果，并抽取1张卡片，而后回复自己的PP 1点。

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
```

**真实效果**
己方回合结束时，若PP>=1自身+1/+1；若PP>=3随机破坏1个对方随从。入场曲 [爆能强化6] 若PP>=6，自身+1/+1并获得免费进化。

**原文描述**
自己的回合结束时，如果自己剩余的PP为1以上，则会获得+1/+1效果。如果为3以上，则会额外再随机破坏1个敌方的随从。
入场曲 爆能强化 6； 获得+1/+1与「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

---

### 115841020 《霸瞳皇帝》

**PyAST**
```
card 115841020 "霸瞳皇帝" (Follower, clan=复仇者, cost=10, atk=7, life=7, rarity=4):
    accelerate #115841020 (cost=1):
        on_play:
            select self:hand<Card> Choose(1) -> $keep
            counter X on $self = count(self:hand All) - 1
            banish self:hand<Card> All where (not is selected)
            draw ctr:X
    fanfare:
        deal 7 damage to opponent:board<Follower> Random(1)
        deal 7 damage to opponent:leader
        restore 7 life to self:leader
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```

**真实效果**
激奏1：选择1张手牌保留，将手牌中其余所有牌消失，抽取等同于消失数量的牌。本体入场曲：随机对1个对方随从造成7点伤害，对对方主战者造成7点伤害，回复己方主战者7点生命，自身获得潜行直到对方回合结束。

**原文描述**
激奏 1； 指定1张手牌中的卡片后，使该卡片之外的其他手牌全部消失，并抽取与「消失的卡片张数」等量的卡片。如果为第1回合，则会额外再抽取1张。
---------- 
入场曲 给予随机1个敌方的随从与敌方的主战者各7点伤害。回复自己的主战者7点生命值。到敌方的回合结束为止，获得潜行 效果。

**结论**
错误：激奏1缺少「如果为第1回合，则会额外再抽取1张」

---

### 115841030 《天境兵器群》

**PyAST**
```
card 115841030 "天境兵器群" (Follower, clan=复仇者, cost=9, atk=5, life=7, rarity=4):
    crystallize #115841030 (cost=2):
        countdown(2)
        turn_end turn=Self:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900811070
                option 2:
                    add_to_hand 1 #900811080
    keywords: [ward]
    fanfare:
        counter X on $self = distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```

**真实效果**
结晶2：倒数2，己方回合结束时随机将1张900811070或900811080加入手牌。本体：守护。入场曲 统计本局被破坏的己方不同名创造物数量X，对所有对方随从和对方主战者各造成X点伤害。

**原文描述**
结晶 2； 倒数 2
自己的回合结束时，由防御型巨像、攻击型巨像之中，随机增加1张「尚未因此能力加入至手牌中的随从卡」到手牌中。
---------- 
守护 
入场曲 给予敌方的主战者与敌方的随从全体X点伤害。X为「本次对战中自己已被破坏的创造物卡名称之种类」。

**结论**
悬置：结晶2回合结束时 modes Random(pick=1) 未实现“尚未因此能力加入至手牌中”的去重逻辑

---

### 900214010 《黄金短剑》

**PyAST**
```
card 900214010 "黄金短剑" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900214020 《黄金之杯》

**PyAST**
```
card 900214020 "黄金之杯" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900214030 《黄金之靴》

**PyAST**
```
card 900214030 "黄金之靴" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900214040 《黄金首饰》

**PyAST**
```
card 900214040 "黄金首饰" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900311090 《式神》

**PyAST**
```
card 900311090 "式神" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900311100 《小纸人》

**PyAST**
```
card 900311100 "小纸人" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900441070 《霸业之金龙》

**PyAST**
```
card 900441070 "霸业之金龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900441080 《霸业之银龙》

**PyAST**
```
card 900441080 "霸业之银龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900034030 《那塔拉的大树》

**PyAST**
```
card 900034030 "那塔拉的大树" (Amulet, clan=中立 cost=1, rarity=1, token):
    countdown(1)
    last_words:
        counter pp by 1
```

**真实效果**
1费护符（token），倒数1，谢幕曲回复1点PP。

**原文描述**
（Token卡）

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
1费1/1白板随从（token），妖精。

**原文描述**
（Token卡）

**结论**
通过

---

### 100241010 《骑士团长的剑》

**PyAST**
```
card 100241010 "骑士团长的剑" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        grant_keyword ward to $selected
```

**真实效果**
2费法术（token），选择1个己方随从+1/+1并获得守护。

**原文描述**
（Token卡）

**结论**
通过

---

### 900311120 《式神·天后》

**PyAST**
```
card 900311120 "式神·天后" (Amulet, clan=巫师 cost=5, rarity=1, token):
    traits: [式神]
    countdown(3)
    turn_end turn=Self:
        draw 1
```

**真实效果**
5费护符（token），式神，倒数3，己方回合结束时抽1张牌。

**原文描述**
（Token卡）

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
1费护符（token），土之印。

**原文描述**
（Token卡）

**结论**
通过

---

### 900314030 《红莲的法术》

**PyAST**
```
card 900314030 "红莲的法术" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        draw 1
```

**真实效果**
2费法术（token），选择1个对方随从造成3点伤害，抽1张牌。

**原文描述**
（Token卡）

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
3费护符（token），倒数2，己方回合结束时抽1张牌。

**原文描述**
（Token卡）

**结论**
通过

---

### 900444020 《虎鲸》

**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
4费4/4白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900511010 《骸骨士兵》

**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1白板随从（token）。

**原文描述**
（Token卡）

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
1费1/1疾驰随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900511180 《把你变成布丁哟》

**PyAST**
```
card 900511180 "把你变成布丁哟" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to 1/1
```

**真实效果**
2费法术（token），选择1个对方随从将其攻防变为1/1。

**原文描述**
（Token卡）

**结论**
通过

---

### 900511190 《一尾狐》

**PyAST**
```
card 900511190 "一尾狐" (Follower, clan=死灵术士 cost=2, atk=1, life=1, rarity=1, token):
```

**真实效果**
2费1/1白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900611010 《丛林蝙蝠》

**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900611020 《毒蛇》

**PyAST**
```
card 900611020 "毒蛇" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1白板随从（token）。

**原文描述**
（Token卡）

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
5费3/4疾驰随从（token）。

**原文描述**
（Token卡）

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
3费3/3守护随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900811010 《悬丝傀儡》

**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1白板随从（token）。

**原文描述**
（Token卡）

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
2费1/1创造物随从（token）。

**原文描述**
（Token卡）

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
2费2/2创造物随从（token）。

**原文描述**
（Token卡）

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
3费2/4守护随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900811080 《攻击型巨像》

**PyAST**
```
card 900811080 "攻击型巨像" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
```

**真实效果**
3费4/2白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900841040 《洛可可的泰迪熊》

**PyAST**
```
card 900841040 "洛可可的泰迪熊" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
```

**真实效果**
3费3/3白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900041140 《帝国猛玛象》

**PyAST**
```
card 900041140 "帝国猛玛象" (Follower, clan=中立, cost=8, atk=8, life=8, rarity=1, token):
```

**真实效果**
8费8/8白板随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

### 900141070 《森林精锐·丽梅格(7费)》

**PyAST**
```
card 900141070 "森林精锐·丽梅格(7费)" (Follower, clan=精灵, cost=7, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```

**真实效果**
7费5/5疾驰随从（token）。

**原文描述**
（Token卡）

**结论**
通过

---

