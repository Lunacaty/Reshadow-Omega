# 01 - Legends Rise / 传说揭幕 (sv2-01) 全量检查

### 10101110 《贪婪的智天使·露比》
- **PyAST**:
```
card 10101110 "贪婪的智天使·露比" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        draw 1
```
- **真实效果**: 2费 2/2 中立随从。入场曲：选择自己1张手牌放回牌堆，抽1张牌。
- **原文描述**: (2费 2/2) 【入场曲】选择自己的1张手牌，使其返回牌组。抽取1张卡牌。
- **结论**: 通过

### 10101120 《观察的侦探》
- **PyAST**:
```
card 10101120 "观察的侦探" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=1):
    last_words:
        add_to_hand 1 #10001210
```
- **真实效果**: 3费 3/3 中立随从。谢幕曲：将1张#10001210（侦探的放大镜）加入手牌。
- **原文描述**: (3费 3/3) 【谢幕曲】将1张『侦探的放大镜』加入手牌。
- **结论**: 通过

### 10101310 《哥布林的偷袭》
- **PyAST**:
```
card 10101310 "哥布林的偷袭" (Spell, clan=中立, cost=5, rarity=1):
    on_play:
        summon 5 #90001110
```
- **真实效果**: 5费 中立法术。使用效果：召唤5个#90001110（哥布林）。
- **原文描述**: (5费 法术) 召唤5个『哥布林』。
- **结论**: 通过

### 10102110 《迸发的光明·阿波罗》
- **PyAST**:
```
card 10102110 "迸发的光明·阿波罗" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 3费 1/2 中立随从。入场曲：对敌方场上所有随从造成1点伤害。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (3费 1/2) 【入场曲】对对手的战场上的所有随从造成1点伤害。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10102310 《炽天使的福音》
- **PyAST**:
```
card 10102310 "炽天使的福音" (Spell, clan=中立, cost=3, rarity=2):
    on_play:
        draw 2
```
- **真实效果**: 3费 中立法术。使用效果：抽2张牌。
- **原文描述**: (3费 法术) 抽取2张卡牌。
- **结论**: 通过

### 10103110 《爽朗的天宫·菲尔德亚》
- **PyAST**:
```
card 10103110 "爽朗的天宫·菲尔德亚" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
- **真实效果**: 2费 2/2 中立随从。进化时：选择1个敌方场上随从并破坏。
- **原文描述**: (2费 2/2) 【进化时】选择对手的战场上的1个随从，破坏该随从。
- **结论**: 通过

### 10103310 《神之雷霆》
- **PyAST**:
```
card 10103310 "神之雷霆" (Spell, clan=中立, cost=4, rarity=3):
    on_play:
        destroy opponent:board<Follower> sort=Attack-desc Random(1)
        deal 1 damage to opponent:board<Follower> All
```
- **真实效果**: 4费 中立法术。使用效果：随机破坏1个敌方场上攻击力最高的随从，对敌方场上所有随从造成1点伤害。
- **原文描述**: (4费 法术) 破坏对手的战场上的随机1个攻击力最大的随从。对对手的战场上的所有随从造成1点伤害。
- **结论**: 通过

### 10104110 《勇武的堕天使·奥莉薇》
- **PyAST**:
```
card 10104110 "勇武的堕天使·奥莉薇" (Follower, clan=中立, cost=7, atk=4, life=4, rarity=4):
    fanfare:
        draw 2
        restore 2 life to self:leader
        recover_pp 2
    super_evolve:
        select self:board<Follower> other Choose(1) where not is Evolved
        super_evolve $selected
```
- **真实效果**: 7费 4/4 中立随从。入场曲：抽2张牌，为自己主战者回复2点生命，回复2点PP。超进化时：选择1个其他未进化的己方场上随从使其超进化。
- **原文描述**: (7费 4/4) 【入场曲】抽取2张卡牌。回复自己的主战者2点生命值。回复自己2点能量点。 / 【超进化时】选择自己的战场上的1张进化前的其他随从，使其超进化。
- **结论**: 通过

### 10104120 《终极之罪·深渊之主》
- **PyAST**:
```
card 10104120 "终极之罪·深渊之主" (Follower, clan=中立, cost=10, atk=10, life=10, rarity=4):
    fanfare:
        replace_deck "the Apocalypse Deck"
```
- **真实效果**: 10费 10/10 中立随从。入场曲：将牌堆替换为“启示录牌堆”（the Apocalypse Deck）。
- **原文描述**: (10费 10/10) 【入场曲】使自己的牌组变为『启示录牌组』。
- **结论**: 通过

### 10111110 《舞动的妖精》
- **PyAST**:
```
card 10111110 "舞动的妖精" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=1):
    fanfare [combo(3)]:
        buff self:board<Follower> other All +1/+1
```
- **真实效果**: 2费 2/1 精灵随从。入场曲[连击3]：使自己场上其他所有随从获得+1/+1。
- **原文描述**: (2费 2/1) 【入场曲】【连击_3】使自己的战场上的其他所有随从+1/+1。
- **结论**: 通过

### 10111120 《恋触妖精》
- **PyAST**:
```
card 10111120 "恋触妖精" (Follower, clan=精灵, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #90011110
        add_to_hand 1 #90011110
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 3费 1/1 精灵随从。入场曲：召唤1个#90011110（妖精），将1张#90011110（妖精）加入手牌。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (3费 1/1) 【入场曲】召唤1个『妖精』。将1张『妖精』加入手牌。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10111130 《深奥的妖精守护圣兽》
- **PyAST**:
```
card 10111130 "深奥的妖精守护圣兽" (Follower, clan=精灵, cost=8, atk=4, life=4, rarity=1):
    fanfare:
        draw 1
        restore count(self:hand All) life to self:leader
```
- **真实效果**: 8费 4/4 精灵随从。入场曲：抽1张牌，为自己主战者回复等于自己手牌数量的生命。
- **原文描述**: (8费 4/4) 【入场曲】抽取1张卡牌。回复自己的主战者X点生命值。X为自己的手牌张数。
- **结论**: 通过

### 10111140 《勤劳的蚂蚱》
- **PyAST**:
```
card 10111140 "勤劳的蚂蚱" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Cost = ctr:combo
```
- **真实效果**: 3费 2/1 精灵随从。入场曲：从自己牌堆随机检索1张费用等于当前连击数(combo)的随从。
- **原文描述**: (3费 2/1) 【入场曲】抽取1张费用为X的随从。X为自己的【连击】。
- **结论**: 通过

### 10111150 《言传的杂草人长老》
- **PyAST**:
```
card 10111150 "言传的杂草人长老" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            deal 3 damage to opponent:board<Follower> Random(3)
        else:
            deal 3 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: 4费 3/3 精灵随从。入场曲：若当前连击数>=3，对随机3个敌方场上随从造成3点伤害；否则对随机1个敌方场上随从造成3点伤害。
- **原文描述**: (4费 3/3) 【入场曲】对对手的战场上的随机1个随从造成3点伤害。【连击_3】改为3个。
- **结论**: 通过

### 10111310 《妖精召集令》
- **PyAST**:
```
card 10111310 "妖精召集令" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        add_to_hand 2 #90011110
```
- **真实效果**: 1费 精灵法术。使用效果：将2张#90011110（妖精）加入手牌。
- **原文描述**: (1费 法术) 将2张『妖精』加入手牌。
- **结论**: 通过

### 10112110 《霜寒冰晶·艾琳》
- **PyAST**:
```
card 10112110 "霜寒冰晶·艾琳" (Follower, clan=精灵, cost=7, atk=6, life=8, rarity=2):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 2 life to self:leader
```
- **真实效果**: 7费 6/8 精灵随从。守护。入场曲：选择1个敌方场上随从并破坏，为自己主战者回复2点生命。
- **原文描述**: (7费 6/8) 【入场曲】选择对手的战场上的1个随从，破坏该随从。回复自己的主战者2点生命值。 / 【守护】
- **结论**: 通过

### 10112120 《纯真的水之妖精》
- **PyAST**:
```
card 10112120 "纯真的水之妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    last_words:
        add_to_hand 1 #90011110
```
- **真实效果**: 1费 1/1 精灵随从。谢幕曲：将1张#90011110（妖精）加入手牌。
- **原文描述**: (1费 1/1) 【谢幕曲】将1张『妖精』加入手牌。
- **结论**: 通过

### 10112130 《年幼宝石兽》
- **PyAST**:
```
card 10112130 "年幼宝石兽" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:board other Choose(1)
        bounce $selected
    super_evolve:
        recover_pp 3
```
- **真实效果**: 2费 2/2 精灵随从。入场曲：选择1个其他己方场上卡牌并使其返回手牌。超进化时：回复3点PP。
- **原文描述**: (2费 2/2) 【入场曲】选择自己的战场上的1张其他卡牌，使其返回手牌。 / 【超进化时】回复自己3点能量点。
- **结论**: 通过

### 10112210 《磷光辉岩》
- **PyAST**:
```
card 10112210 "磷光辉岩" (Amulet, clan=精灵, cost=2, rarity=2):
    fanfare:
        add_to_hand 1 #90011110
        if ctr:combo >= 3:
            add_to_hand 1 #90011310
    engage [engage(0)]:
        destroy $self
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
```
- **真实效果**: 2费 精灵护符。入场曲：将1张#90011110（妖精）加入手牌；若当前连击数>=3，将1张#90011310（森林的奥秘）加入手牌。起动[0]：破坏自身，选择1个己方场上随从使其获得+1/+1。
- **原文描述**: (2费 护符) 【入场曲】将1张『妖精』加入手牌。【连击_3】将1张『森林的奥秘』加入手牌。 / 【启动】破坏本卡牌。选择自己的战场上的1个随从，使其+1/+1。
- **结论**: 通过

### 10112310 《薰交的思慕》
- **PyAST**:
```
card 10112310 "薰交的思慕" (Spell, clan=精灵, cost=3, rarity=2):
    on_play:
        add_to_hand 1 #90011310
        draw 1
```
- **真实效果**: 3费 精灵法术。使用效果：将1张#90011310（森林的奥秘）加入手牌，抽1张牌。
- **原文描述**: (3费 法术) 将1张『森林的奥秘』加入手牌。抽取1张卡牌。
- **结论**: 通过

### 10113110 《纯洁冰晶·莉莉》
- **PyAST**:
```
card 10113110 "纯洁冰晶·莉莉" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    fanfare [combo(3)]:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
    evolve:
        draw 1
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
- **真实效果**: 2费 1/3 精灵随从。入场曲[连击3]：选择1个敌方场上随从，将其生命值设为1。进化时：抽1张牌，选择1个敌方场上随从造成1点伤害。
- **原文描述**: (2费 1/3) 【入场曲】【连击_3】选择对手的战场上的1个随从，使其生命值变为1。 / 【进化时】抽取1张卡牌。选择对手的战场上的1张随从，对其造成1点伤害。
- **结论**: 通过

### 10113120 《薰交的天宫·巴克伍德》
- **PyAST**:
```
card 10113120 "薰交的天宫·巴克伍德" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=3):
    fanfare:
        draw 2
    evolve:
        deal count(self:hand All) damage to opponent:board<Follower> All split
```
- **真实效果**: 5费 3/3 精灵随从。入场曲：抽2张牌。进化时：将等于自己手牌数量的伤害随机分配给敌方场上所有随从。
- **原文描述**: (5费 3/3) 【入场曲】抽取2张卡牌。 / 【进化时】对对手的战场上的所有随从分配X点伤害。X为自己的手牌张数。
- **结论**: 通过

### 10113130 《煌击战士·贝鲁》
- **PyAST**:
```
card 10113130 "煌击战士·贝鲁" (Follower, clan=精灵, cost=8, atk=4, life=4, rarity=3):
    on_leave zone=Hand on(self:board<Follower> All):
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
- **真实效果**: 8费 4/4 精灵随从。在手牌时，每当己方场上随从离场，自身费用-1。入场曲：选择1个敌方场上随从造成4点伤害。
- **原文描述**: (8费 4/4) 在手牌中发动。自己的随从离开战场时，使本卡牌的费用-1。 / 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。
- **结论**: 通过

### 10113140 《屠戮破魔虫》
- **PyAST**:
```
card 10113140 "屠戮破魔虫" (Follower, clan=精灵, cost=3, atk=0, life=2, rarity=3):
    keywords: [storm]
    fanfare:
        buff $self +ctr:combo/+0
```
- **真实效果**: 3费 0/2 精灵随从。疾驰。入场曲：自身获得+X/+0（X为当前连击数）。
- **原文描述**: (3费 0/2) 【入场曲】本随从+X/+0。X为自己的【连击】。 / 【疾驰】
- **结论**: 通过

### 10113210 《圣树法杖》
- **PyAST**:
```
card 10113210 "圣树法杖" (Amulet, clan=精灵, cost=3, rarity=3):
    turn_end turn=Self [combo(3)]:
        draw 1
    engage [engage(0)]:
        destroy $self
        select self:board other Choose(1)
        bounce $selected
```
- **真实效果**: 3费 精灵护符。自己回合结束时[连击3]：抽1张牌。起动[0]：破坏自身，选择1个其他己方场上卡牌使其返回手牌。
- **原文描述**: (3费 护符) 自己的回合结束时，【连击_3】抽取1张卡牌。 / 【启动】破坏本卡牌。选择自己的战场上的1张其他卡牌，使其返回手牌。
- **结论**: 通过

### 10114110 《自然妖精公主·阿丽雅》
- **PyAST**:
```
card 10114110 "自然妖精公主·阿丽雅" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        gain_crest #10114110
    evolve:
        summon 3 #90011110

    crest #10114110 (cost=0):
        on_enter on(self:board<Follower> All where has trait 妖精):
            grant_keyword storm to $trigger
```
- **真实效果**: 6费 4/4 精灵随从。入场曲：获得纹章#10114110。进化时：召唤3个#90011110（妖精）。纹章#10114110：每当带有“妖精”特性的己方随从进场时，使其获得疾驰。
- **原文描述**: (6费 4/4) 【入场曲】使自己获得『纹章：自然妖精公主·阿丽雅』。 / 【进化时】召唤3个『妖精』。
- **结论**: 通过

### 10114120 《丰丽的玫瑰皇后》
- **PyAST**:
```
card 10114120 "丰丽的玫瑰皇后" (Follower, clan=精灵, cost=9, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        transform self:hand All where (has clan 精灵 and prop:Cost <= 2) into #90014310
    aura:
        grant_keyword max_attacks_per_turn(2) to $self
```
- **真实效果**: 9费 6/6 精灵随从。守护。入场曲：将自己手牌中所有费用<=2的精灵卡牌变形为#90014310（蔷薇之闪击）。常驻：每回合最多可攻击2次。
- **原文描述**: (9费 6/6) 【入场曲】使自己的手牌中的所有费用为2或以下的精灵·卡牌变身为『蔷薇之闪击』。 / 【守护】 / 1回合可以攻击2次。
- **结论**: 通过

### 10114130 《起源剑师·阿玛兹》
- **PyAST**:
```
card 10114130 "起源剑师·阿玛兹" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        buff $self +count(self:hand<Follower> All where has trait 妖精)/+count(self:hand<Follower> All where has trait 妖精)
    evolve:
        repeat count(self:hand<Follower> All where has trait 妖精) times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: 3费 2/2 精灵随从。守护。入场曲：自身获得+X/+X（X为自己手牌中“妖精”特性随从的数量）。进化时：重复X次，每次对随机1个敌方场上随从造成1点伤害（X为自己手牌中“妖精”特性随从的数量）。
- **原文描述**: (3费 2/2) 【入场曲】本随从+X/+X。X为自己的手牌中的妖精·随从的张数。 / 【守护】 / 【进化时】发动X次「对对手的战场上的随机1个随从造成1点伤害」。X为自己的手牌中的妖精·随从的张数。
- **结论**: 通过

### 10121110 《爱之骑士·尹安》
- **PyAST**:
```
card 10121110 "爱之骑士·尹安" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
```
- **真实效果**: 3费 2/2 皇家护卫随从。守护。入场曲：选择1个其他己方场上随从使其获得+1/+1。
- **原文描述**: (3费 2/2) 【入场曲】选择自己的战场上的1个其他随从，使其+1/+1。 / 【守护】
- **结论**: 通过

### 10121120 《和平商人·艾尔涅丝塔》
- **PyAST**:
```
card 10121120 "和平商人·艾尔涅丝塔" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=1):
    fanfare:
        buff self:board<Follower> other All +1/+1
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 6费 4/6 皇家护卫随从。入场曲：使自己场上其他所有随从获得+1/+1。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (6费 4/6) 【入场曲】使自己的战场上的其他所有随从+1/+1。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10121130 《救援的鲁米那斯治疗师·莉拉拉》
- **PyAST**:
```
card 10121130 "救援的鲁米那斯治疗师·莉拉拉" (Follower, clan=皇家护卫, cost=3, atk=1, life=2, rarity=1):
    traits: [鲁米那斯]
    fanfare:
        summon 1 #90021120
    on_enter on(self:board<Follower> All where has trait 士兵):
        restore 1 life to self:leader
```
- **真实效果**: 3费 1/2 皇家护卫随从（特性：鲁米那斯）。入场曲：召唤1个#90021120（铁甲骑士）。每当带有“士兵”特性的己方随从进场时，为自己主战者回复1点生命。
- **原文描述**: (3费 1/2) 【入场曲】召唤1个『铁甲骑士』。 / 自己的士兵·随从进入战场时，回复自己的主战者1点生命值。
- **结论**: 通过

### 10121140 《军犬》
- **PyAST**:
```
card 10121140 "军犬" (Follower, clan=皇家护卫, cost=3, atk=4, life=2, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #10121140
```
- **真实效果**: 3费 4/2 皇家护卫随从。突进。入场曲[爆能强化6]：召唤2个#10121140（军犬）。
- **原文描述**: (3费 4/2) 【爆能强化_6】召唤2个『军犬』。 / 【突进】
- **结论**: 通过

### 10121150 《异端武士》
- **PyAST**:
```
card 10121150 "异端武士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    fanfare if ctr:sep >= 1:
        grant_keyword bane to $self
```
- **真实效果**: 2费 2/1 皇家护卫随从。突进。入场曲：若自己SEP（超进化点）>=1，自身获得必杀（毁灭）。
- **原文描述**: (2费 2/1) 【入场曲】若为超进化已解禁的回合，则本随从获得【毁灭】。 / 【突进】
- **结论**: 错误：条件为 ctr:sep >= 1（当前剩余超进化点>=1），而非原文的「超进化已解禁的回合」（用完超进化点后将无法触发）

### 10121310 《剑士的斩击》
- **PyAST**:
```
card 10121310 "剑士的斩击" (Spell, clan=皇家护卫, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        summon 1 #90021120
```
- **真实效果**: 4费 皇家护卫法术。使用效果：选择1个敌方场上随从并破坏，召唤1个#90021120（铁甲骑士）。
- **原文描述**: (4费 法术) 选择对手的战场上的1个随从，破坏该随从。召唤1个『铁甲骑士』。
- **结论**: 通过

### 10122110 《统率的鲁米那斯骑士》
- **PyAST**:
```
card 10122110 "统率的鲁米那斯骑士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    traits: [鲁米那斯]
    on_enter on(self:board<Follower> All where has trait 士兵):
        buff $self +1/+0 [dur=ThisTurn]
    evolve:
        summon 1 #90021110
```
- **真实效果**: 1费 1/1 皇家护卫随从（特性：鲁米那斯）。每当带有“士兵”特性的己方随从进场时，自身本回合获得+1/+0。进化时：召唤1个#90021110（骑士）。
- **原文描述**: (1费 1/1) 自己的士兵·随从进入战场时，回合结束前，本随从+1/+0。 / 【进化时】召唤1个『骑士』。
- **结论**: 通过

### 10122120 《卓越的鲁米那斯法师》
- **PyAST**:
```
card 10122120 "卓越的鲁米那斯法师" (Follower, clan=皇家护卫, cost=5, atk=1, life=3, rarity=2):
    traits: [鲁米那斯]
    fanfare:
        summon 3 #90021120
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword ward to $trigger
```
- **真实效果**: 5费 1/3 皇家护卫随从（特性：鲁米那斯）。入场曲：召唤3个#90021120（铁甲骑士）。每当带有“士兵”特性的己方随从进场时，使其获得守护。
- **原文描述**: (5费 1/3) 【入场曲】召唤3个『铁甲骑士』。 / 自己的士兵·随从进入战场时，使其获得【守护】。
- **结论**: 通过

### 10122130 《勇猛的鲁米那斯枪士》
- **PyAST**:
```
card 10122130 "勇猛的鲁米那斯枪士" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=2):
    traits: [鲁米那斯]
    fanfare:
        summon 1 #90021110
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword rush to $trigger
```
- **真实效果**: 2费 1/2 皇家护卫随从（特性：鲁米那斯）。入场曲：召唤1个#90021110（骑士）。每当带有“士兵”特性的己方随从进场时，使其获得突进。
- **原文描述**: (2费 1/2) 【入场曲】召唤1个『骑士』。 / 自己的士兵·随从进入战场时，使其获得【突进】。
- **结论**: 通过

### 10122140 《忍者鼯鼠》
- **PyAST**:
```
card 10122140 "忍者鼯鼠" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    keywords: [ambush]
    evolve:
        summon 1 #10122140
```
- **真实效果**: 2费 2/1 皇家护卫随从。潜行。进化时：召唤1个#10122140（忍者鼯鼠）。
- **原文描述**: (2费 2/1) 【潜行】 / 【进化时】召唤1个『忍者鼯鼠』。
- **结论**: 通过

### 10122310 《王断的威光》
- **PyAST**:
```
card 10122310 "王断的威光" (Spell, clan=皇家护卫, cost=3, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                summon 1 #90021120
                summon 1 #90021110
            option 2:
                buff self:board<Follower> All +1/+1
```
- **真实效果**: 3费 皇家护卫法术。使用效果：抉择1项：1）召唤1个#90021120（铁甲骑士）和1个#90021110（骑士）；2）使自己场上所有随从获得+1/+1。
- **原文描述**: (3费 法术) 【模式】选择1个能力发动。 / （1）召唤1个『铁甲骑士』和1个『骑士』。 / （2）使自己的战场上的所有随从+1/+1。
- **结论**: 通过

### 10123110 《雷维翁之斧·杰诺》
- **PyAST**:
```
card 10123110 "雷维翁之斧·杰诺" (Follower, clan=皇家护卫, cost=7, atk=7, life=6, rarity=3):
    traits: [雷维翁]
    keywords: [rush]
    aura:
        grant_keyword max_attacks_per_turn(2) to $self
    strike:
        grant_keyword barrier to $self
        summon 1 #90021110
```
- **真实效果**: 7费 7/6 皇家护卫随从（特性：雷维翁）。突进。常驻：每回合最多可攻击2次。攻击时：自身获得屏障，召唤1个#90021110（骑士）。
- **原文描述**: (7费 7/6) 【突进】 / 1回合可以攻击2次。 / 【攻击时】本随从获得【屏障】。召唤1个『骑士』。
- **结论**: 通过

### 10123120 《沉默的狙击手·瓦路兹》
- **PyAST**:
```
card 10123120 "沉默的狙击手·瓦路兹" (Follower, clan=皇家护卫, cost=3, atk=2, life=1, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
            buff $self +2/+2
            grant_keyword ambush to $self
        else:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
```
- **真实效果**: 3费 2/1 皇家护卫随从。入场曲[爆能强化6]：若>=6费打出，选择1个敌方场上随从造成5点伤害，自身获得+2/+2和潜行；否则选择1个敌方场上随从造成5点伤害。
- **原文描述**: (3费 2/1) 【入场曲】选择对手的战场上的1个随从，对其造成5点伤害。 / 【爆能强化_6】本随从+2/+2且获得【潜行】。
- **结论**: 通过

### 10123130 《王断的天宫·斯塔奇乌姆》
- **PyAST**:
```
card 10123130 "王断的天宫·斯塔奇乌姆" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    evolve:
        summon 2 #90021110
        buff self:board<Follower> other All +1/+1
```
- **真实效果**: 4费 4/4 皇家护卫随从。进化时：召唤2个#90021110（骑士），使自己场上其他所有随从获得+1/+1。
- **原文描述**: (4费 4/4) 【进化时】召唤2个『骑士』。使自己的战场上的其他所有随从+1/+1。
- **结论**: 通过

### 10123140 《煌刃勇者·阿玛利亚》
- **PyAST**:
```
card 10123140 "煌刃勇者·阿玛利亚" (Follower, clan=皇家护卫, cost=8, atk=6, life=6, rarity=3):
    fanfare:
        summon 4 #90021120
    on_enter on(self:board<Follower> other All):
        buff $trigger +1/+0
        grant_keyword rush to $trigger
        grant_keyword ward to $trigger
```
- **真实效果**: 8费 6/6 皇家护卫随从。入场曲：召唤4个#90021120（铁甲骑士）。每当其他己方随从进场时，使其获得+1/+0、突进和守护。
- **原文描述**: (8费 6/6) 【入场曲】召唤4个『铁甲骑士』。 / 自己的其他随从进入战场时，使其+1/+0且获得【突进】和【守护】。
- **结论**: 通过

### 10123310 《触手撕咬》
- **PyAST**:
```
card 10123310 "触手撕咬" (Spell, clan=皇家护卫, cost=7, rarity=3):
    traits: [雷维翁]
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 5 damage to $selected
        restore 5 life to self:leader
```
- **真实效果**: 7费 皇家护卫法术（特性：雷维翁）。使用效果：选择1个敌方场上随从或敌方主战者造成5点伤害，为自己主战者回复5点生命。
- **原文描述**: (7费 法术) 选择对手的战场上的1个随从或对手的主战者，对其造成5点伤害。回复自己的主战者5点生命值。
- **结论**: 通过

### 10124110 《雷维翁的迅雷·阿尔贝尔》
- **PyAST**:
```
card 10124110 "雷维翁的迅雷·阿尔贝尔" (Follower, clan=皇家护卫, cost=5, atk=3, life=5, rarity=4):
    traits: [雷维翁]
    keywords: [storm]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            deal 3 damage to opponent:board<Follower> All
            grant_keyword max_attacks_per_turn(2) to $self
```
- **真实效果**: 5费 3/5 皇家护卫随从（特性：雷维翁）。疾驰。入场曲[爆能强化9]：对敌方场上所有随从造成3点伤害，自身获得每回合最多可攻击2次。
- **原文描述**: (5费 3/5) 【爆能强化_9】对对手的战场上的所有随从造成3点伤害。本随从获得「1回合可以攻击2次」。 / 【疾驰】
- **结论**: 通过

### 10124120 《白银骑士团团长·艾蜜莉亚》
- **PyAST**:
```
card 10124120 "白银骑士团团长·艾蜜莉亚" (Follower, clan=皇家护卫, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        tutor self:deck<Follower> Random(2) where has clan 皇家护卫
        recover_pp 3
    super_evolve:
        grant_keyword barrier to self:board<Follower> other All where has clan 皇家护卫
```
- **真实效果**: 6费 4/4 皇家护卫随从。入场曲：从自己牌堆随机检索2张皇家护卫随从，回复3点PP。超进化时：使自己场上其他所有皇家护卫随从获得屏障。
- **原文描述**: (6费 4/4) 【入场曲】抽取2张皇家护卫·随从。回复自己3点能量点。 / 【超进化时】使自己的战场上的其他所有皇家护卫·随从获得【屏障】。
- **结论**: 通过

### 10124130 《常在战场·景光》
- **PyAST**:
```
card 10124130 "常在战场·景光" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=4):
    last_words:
        gain_crest #10124130
    super_evolve:
        grant_keyword storm to $self

    crest #10124130 (cost=0):
        countdown(2)
        last_words:
            summon 1 #10124130
```
- **真实效果**: 3费 2/2 皇家护卫随从。谢幕曲：获得纹章#10124130。超进化时：自身获得疾驰。纹章#10124130：倒数2，谢幕曲：召唤1个#10124130（常在战场·景光）。
- **原文描述**: (3费 2/2) 【谢幕曲】使自己获得『纹章：常在战场·景光』。 / 【超进化时】本随从获得【疾驰】。
- **结论**: 通过

### 10131110 《符文剑操控师》
- **PyAST**:
```
card 10131110 "符文剑操控师" (Follower, clan=巫师, cost=5, atk=1, life=1, rarity=1):
    on_spellboost:
        buff $self +1/+1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal prop:Attack damage to $selected
```
- **真实效果**: 5费 1/1 巫师随从。魔力增幅时：自身获得+1/+1。入场曲：选择1个敌方场上随从，对其造成等于自身攻击力的伤害。
- **原文描述**: (5费 1/1) 【魔力增幅时】本随从+1/+1。 / 【入场曲】选择对手的战场上的1个随从，对其造成X点伤害。X为本随从的攻击力。
- **结论**: 通过

### 10131120 《见习占星术师》
- **PyAST**:
```
card 10131120 "见习占星术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        draw 1
        gain_earth_sigil 1
```
- **真实效果**: 2费 2/2 巫师随从。入场曲：选择自己1张手牌放回牌堆，抽1张牌，获得1点土之印。
- **原文描述**: (2费 2/2) 【入场曲】选择自己的1张手牌，使其返回牌组。抽取1张卡牌。使自己的战场上的土之印+1。
- **结论**: 通过

### 10131130 《唤枭士》
- **PyAST**:
```
card 10131130 "唤枭士" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        gain_earth_sigil 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
- **真实效果**: 3费 3/3 巫师随从。入场曲：获得1点土之印。进化时：选择1个敌方场上随从造成5点伤害。
- **原文描述**: (3费 3/3) 【入场曲】使自己的战场上的土之印+1。 / 【进化时】选择对手的战场上的1个随从，对其造成5点伤害。
- **结论**: 通过

### 10131140 《追梦的企鹅魔法师》
- **PyAST**:
```
card 10131140 "追梦的企鹅魔法师" (Follower, clan=巫师, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        draw 2
    evolve:
        spellboost self:hand All by 2
```
- **真实效果**: 4费 2/2 巫师随从。入场曲：抽2张牌。进化时：使自己所有手牌魔力增幅2次。
- **原文描述**: (4费 2/2) 【入场曲】抽取2张卡牌。 / 【进化时】使自己的所有手牌发动2次魔力增幅。
- **结论**: 通过

### 10131310 《彩虹奇迹》
- **PyAST**:
```
card 10131310 "彩虹奇迹" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select self:hand Choose(1) where is HasOnSpellboost
        spellboost $selected by 1
        draw 1
```
- **真实效果**: 2费 巫师法术。使用效果：选择自己1张具有魔力增幅能力的手牌使其魔力增幅1次，抽1张牌。
- **原文描述**: (2费 法术) 选择自己的手牌中的1张拥有【魔力增幅时】的卡牌，使其发动1次魔力增幅。抽取1张卡牌。
- **结论**: 通过

### 10131320 《暴风破》
- **PyAST**:
```
card 10131320 "暴风破" (Spell, clan=巫师, cost=1, rarity=1):
    on_spellboost:
        counter X on $self by 1
    on_play:
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
    aura:
        counter X on $self = 2
```
- **真实效果**: 1费 巫师法术。魔力增幅时：自身计数器X+1（初始X=2）。使用效果：选择1个敌方场上随从，对其造成X点伤害。
- **原文描述**: (1费 法术) X起始为2。 / 【魔力增幅时】使本卡牌的X+1。 / 选择对手的战场上的1个随从，对其造成X点伤害。
- **结论**: 通过

### 10132110 《惹人怜爱的教师·米兰》
- **PyAST**:
```
card 10132110 "惹人怜爱的教师·米兰" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    traits: [玛纳利亚]
    fanfare:
        spellboost self:hand All by 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        spellboost self:hand All by 1
```
- **真实效果**: 2费 2/2 巫师随从（特性：玛纳利亚）。入场曲：使自己所有手牌魔力增幅1次。进化时：选择1个敌方场上随从造成3点伤害，使自己所有手牌魔力增幅1次。
- **原文描述**: (2费 2/2) 【入场曲】使自己的所有手牌发动1次魔力增幅。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。使自己的所有手牌发动1次魔力增幅。
- **结论**: 通过

### 10132120 《奇迹女巫·爱蜜儿》
- **PyAST**:
```
card 10132120 "奇迹女巫·爱蜜儿" (Follower, clan=巫师, cost=5, atk=2, life=2, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    evolve:
        summon 1 #90031110
        deal count(self:board<Follower> All where has trait 巨像) damage to opponent:board<Follower> All
```
- **真实效果**: 5费 2/2 巫师随从。魔力增幅时：自身费用-1。进化时：召唤1个#90031110（泥尘巨像），对敌方场上所有随从造成等于己方场上“巨像”特性随从数量的伤害。
- **原文描述**: (5费 2/2) 【魔力增幅时】使本卡牌的费用-1。 / 【进化时】召唤1个『泥尘巨像』。对对手的战场上的所有随从造成X点伤害。X为自己的战场上的巨像·随从的张数。
- **结论**: 通过

### 10132130 《玛纳利亚的学生·威廉》
- **PyAST**:
```
card 10132130 "玛纳利亚的学生·威廉" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=2):
    traits: [玛纳利亚]
    on_spellboost:
        counter X on $self by 1
    fanfare:
        deal ctr:X damage to opponent:board<Follower> All
    evolve:
        spellboost self:hand All by 2
    aura:
        counter X on $self = 0
```
- **真实效果**: 6费 5/5 巫师随从（特性：玛纳利亚）。魔力增幅时：自身计数器X+1（初始X=0）。入场曲：对敌方场上所有随从造成X点伤害。进化时：使自己所有手牌魔力增幅2次。
- **原文描述**: (6费 5/5) X起始为0。 / 【魔力增幅时】使本卡牌的X+1。 / 【入场曲】对对手的战场上的所有随从造成X点伤害。 / 【进化时】使自己的所有手牌发动2次魔力增幅。
- **结论**: 通过

### 10132310 《理光的证明》
- **PyAST**:
```
card 10132310 "理光的证明" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                gain_earth_sigil 4
            option 2:
                restore 4 life to self:leader
            option 3:
                pay earth_sigil(3):
                    deal 4 damage to opponent:board<Follower> All
```
- **真实效果**: 3费 巫师法术。使用效果：抉择1项：1）获得4点土之印；2）为自己主战者回复4点生命；3）消耗3点土之印，对敌方场上所有随从造成4点伤害。
- **原文描述**: (3费 法术) 【模式】选择1个能力发动。 / （1）使自己的战场上的土之印+4。 / （2）回复自己的主战者4点生命值。 / （3）【土之秘术_3】对对手的战场上的所有随从造成4点伤害。
- **结论**: 通过

### 10132320 《雪人觉醒》
- **PyAST**:
```
card 10132320 "雪人觉醒" (Spell, clan=巫师, cost=8, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
- **真实效果**: 8费 巫师法术。魔力增幅时：自身费用-1。使用效果：选择1个敌方场上随从，将其生命值设为1，并使其直到敌方回合结束前无法攻击。
- **原文描述**: (8费 法术) 【魔力增幅时】使本卡牌的费用-1。 / 选择对手的战场上的1个随从，使其生命值变为1。对手的回合结束前，使其获得「无法攻击随从或主战者」。
- **结论**: 通过

### 10133110 《黎明炼金术师·诺诺》
- **PyAST**:
```
card 10133110 "黎明炼金术师·诺诺" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal ctr:earth_sigil damage to $selected
    evolve:
        gain_crest #10133110

    crest #10133110 (cost=0):
        countdown(3)
        turn_end turn=Self [earth_rite(1)]:
            summon 1 #90031120
```
- **真实效果**: 5费 3/3 巫师随从。入场曲：选择1个敌方场上随从，对其造成等于当前土之印数量的伤害。进化时：获得纹章#10133110。纹章#10133110：倒数3，自己回合结束时[土之秘术1]：召唤1个#90031120。
- **原文描述**: (5费 3/3) 【入场曲】选择对手的战场上的1个随从，对其造成X点伤害。X为自己的战场上的土之印数。 / 【进化时】使自己获得『纹章：黎明炼金术师·诺诺』。
- **结论**: 通过

### 10133120 《魔法药剂师·佩内洛普》
- **PyAST**:
```
card 10133120 "魔法药剂师·佩内洛普" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        gain_earth_sigil 2
    super_evolve:
        draw 2
        restore 2 life to self:leader
        gain_earth_sigil 2
```
- **真实效果**: 2费 2/2 巫师随从。入场曲：获得2点土之印。超进化时：抽2张牌，为自己主战者回复2点生命，获得2点土之印。
- **原文描述**: (2费 2/2) 【入场曲】使自己的战场上的土之印+2。 / 【超进化时】抽取2张卡牌。回复自己的主战者2点生命值。使自己的战场上的土之印+2。
- **结论**: 通过

### 10133130 《理光的天宫·艾德薇诗》
- **PyAST**:
```
card 10133130 "理光的天宫·艾德薇诗" (Follower, clan=巫师, cost=4, atk=2, life=2, rarity=3):
    fanfare [earth_rite(2)]:
        evolve $self
    on_evolve on($self):
        deal 4 damage to opponent:board<Follower> Random(1)
        recover_pp 2
```
- **真实效果**: 4费 2/2 巫师随从。入场曲[土之秘术2]：使自身进化。自身进化时：对随机1个敌方场上随从造成4点伤害，回复2点PP。
- **原文描述**: (4费 2/2) 【入场曲】【土之秘术_2】本随从进化。 / 本随从进化时，对对手的战场上的随机1个随从造成4点伤害。回复自己2点能量点。
- **结论**: 通过

### 10133310 《做作业啦！》
- **PyAST**:
```
card 10133310 "做作业啦！" (Spell, clan=巫师, cost=3, rarity=3):
    traits: [玛纳利亚]
    on_spellboost:
        counter X on $self by 1
        if ctr:X >= 5:
            transform $self into #90033310
    on_play:
        draw 2
    aura:
        counter X on $self = 0
```
- **真实效果**: 3费 巫师法术（特性：玛纳利亚）。魔力增幅时：自身计数器X+1（初始X=0），若X>=5，将自身变形为#90033310（有所成长了！）。使用效果：抽2张牌。
- **原文描述**: (3费 法术) X起始为0。 / 【魔力增幅时】使本卡牌的X+1。之后，若X为5或以上，则本卡牌变身为『有所成长了！』。 / 抽取2张卡牌。
- **结论**: 通过

### 10133320 《唤鬼术》
- **PyAST**:
```
card 10133320 "唤鬼术" (Spell, clan=巫师, cost=7, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        summon 1 #90031140
```
- **真实效果**: 7费 巫师法术。魔力增幅时：自身费用-1。使用效果：召唤1个#90031140（式神·暴鬼）。
- **原文描述**: (7费 法术) 【魔力增幅时】使本卡牌的费用-1。 / 召唤1个『式神·暴鬼』。
- **结论**: 通过

### 10134110 《五行之巅·久苑》
- **PyAST**:
```
card 10134110 "五行之巅·久苑" (Follower, clan=巫师, cost=7, atk=3, life=3, rarity=4):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            summon 1 #90034110
            summon 1 #90031140
            summon 1 #90031130
            destroy self:board<Follower> All where has trait 式神
            summon 1 #90034120
        else:
            summon 1 #90034110
            summon 1 #90031140
            summon 1 #90031130
    super_evolve:
        select self:board<Follower> Choose(1) where has trait 式神
        grant_keyword storm to $selected
```
- **真实效果**: 7费 3/3 巫师随从。入场曲[爆能强化10]：若>=10费打出，召唤1个#90034110（式神·天后）、1个#90031140（式神·暴鬼）、1个#90031130（式神·小纸人），破坏自己场上所有“式神”特性随从，召唤1个#90034120（式神·贵人）；否则召唤1个#90034110、1个#90031140、1个#90031130。超进化时：选择1个己方场上“式神”特性随从，使其获得疾驰。
- **原文描述**: (7费 3/3) 【入场曲】召唤1个『式神·天后』和1个『式神·暴鬼』和1个『式神·小纸人』。 / 【爆能强化_10】破坏自己的战场上的所有式神·随从。召唤1个『式神·贵人』。 / 【超进化时】选择自己的战场上的1个式神·随从，使其获得【疾驰】。
- **结论**: 通过

### 10134120 《玛纳利亚密友·安&古蕾雅》
- **PyAST**:
```
card 10134120 "玛纳利亚密友·安&古蕾雅" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=4):
    traits: [玛纳利亚]
    fanfare:
        summon 1 #90034130
        spellboost self:hand All by 3
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
- **真实效果**: 5费 4/4 巫师随从（特性：玛纳利亚）。入场曲：召唤1个#90034130（安的巨大英灵），使自己所有手牌魔力增幅3次。进化时：选择1个敌方场上随从造成3点伤害。
- **原文描述**: (5费 4/4) 【入场曲】召唤1个『安的巨大英灵』。使自己的所有手牌发动3次魔力增幅。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
- **结论**: 通过

### 10134310 《超越次元》
- **PyAST**:
```
card 10134310 "超越次元" (Spell, clan=巫师, cost=18, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        return_to_deck self:hand All
        draw 5
        spellboost self:hand All by 5
        counter pp = ctr:max_pp
```
- **真实效果**: 18费 巫师法术。魔力增幅时：自身费用-1。使用效果：将自己所有手牌放回牌堆，抽5张牌，使自己所有手牌魔力增幅5次，将当前PP设为最大PP（回复全部PP）。
- **原文描述**: (18费 法术) 【魔力增幅时】使本卡牌的费用-1。 / 使自己的所有手牌返回牌组。抽取5张卡牌。使自己的所有手牌发动5次魔力增幅。回复自己的能量点至上限。
- **结论**: 通过

### 10141110 《云海龙骑兵》
- **PyAST**:
```
card 10141110 "云海龙骑兵" (Follower, clan=龙族, cost=8, atk=6, life=6, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #90041120
```
- **真实效果**: 8费 6/6 龙族随从。守护。谢幕曲：召唤1个#90041120（巨翼飞龙）。
- **原文描述**: (8费 6/6) 【守护】 / 【谢幕曲】召唤1个『巨翼飞龙』。
- **结论**: 通过

### 10141120 《海沟大剑龙》
- **PyAST**:
```
card 10141120 "海沟大剑龙" (Follower, clan=龙族, cost=5, atk=4, life=6, rarity=1):
    fanfare if overflow:
        grant_keyword storm to $self
```
- **真实效果**: 5费 4/6 龙族随从。入场曲：若处于觉醒状态，自身获得疾驰。
- **原文描述**: (5费 4/6) 【入场曲】若为【觉醒】，则本随从获得【疾驰】。
- **结论**: 通过

### 10141130 《初出茅庐的屠龙者》
- **PyAST**:
```
card 10141130 "初出茅庐的屠龙者" (Follower, clan=龙族, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
- **真实效果**: 4费 2/2 龙族随从。入场曲：选择1个敌方场上随从并破坏。
- **原文描述**: (4费 2/2) 【入场曲】选择对手的战场上的1个随从，破坏该随从。
- **结论**: 通过

### 10141140 《育龙少女》
- **PyAST**:
```
card 10141140 "育龙少女" (Follower, clan=龙族, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #90041110
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 2费 1/1 龙族随从。入场曲：召唤1个#90041110（炽炎幼龙）。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (2费 1/1) 【入场曲】召唤1个『炽炎幼龙』。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10141150 《白鳞的使者》
- **PyAST**:
```
card 10141150 "白鳞的使者" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
    fanfare if overflow:
        restore 4 life to self:leader
```
- **真实效果**: 4费 4/4 龙族随从。入场曲：若处于觉醒状态，为自己主战者回复4点生命。
- **原文描述**: (4费 4/4) 【入场曲】若为【觉醒】，则回复自己的主战者4点生命值。
- **结论**: 通过

### 10141310 《灾祸吐息》
- **PyAST**:
```
card 10141310 "灾祸吐息" (Spell, clan=龙族, cost=6, rarity=1):
    on_play:
        deal 5 damage to any:board<Follower> All
```
- **真实效果**: 6费 龙族法术。使用效果：对双方场上所有随从造成5点伤害。
- **原文描述**: (6费 法术) 对战场上的所有随从造成5点伤害。
- **结论**: 通过

### 10142110 《煌牙的义勇·基德》
- **PyAST**:
```
card 10142110 "煌牙的义勇·基德" (Follower, clan=龙族, cost=6, atk=8, life=7, rarity=2):
    keywords: [rush]
    on_discard on($self):
        buff self:board<Follower> Random(1) +1/+0
```
- **真实效果**: 6费 8/7 龙族随从。突进。自身被舍弃时：使随机1个己方场上随从获得+1/+0。
- **原文描述**: (6费 8/7) 本卡牌被舍弃时，使自己的战场上的随机1个随从+1/+0。 / 【突进】
- **结论**: 通过

### 10142120 《御风者·叶花》
- **PyAST**:
```
card 10142120 "御风者·叶花" (Follower, clan=龙族, cost=3, atk=2, life=1, rarity=2):
    keywords: [storm]
    fanfare if overflow:
        grant_keyword intimidate to $self
```
- **真实效果**: 3费 2/1 龙族随从。疾驰。入场曲：若处于觉醒状态，自身获得威慑。
- **原文描述**: (3费 2/1) 【入场曲】若为【觉醒】，则本随从获得【威慑】。 / 【疾驰】
- **结论**: 通过

### 10142130 《读风者·杰鲁》
- **PyAST**:
```
card 10142130 "读风者·杰鲁" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=2):
    super_evolve:
        select self:board<Follower> other Choose(1)
        grant_keyword storm to $selected
```
- **真实效果**: 3费 3/3 龙族随从。超进化时：选择1个其他己方场上随从使其获得疾驰。
- **原文描述**: (3费 3/3) 【超进化时】选择自己的战场上的1个其他随从，使其获得【疾驰】。
- **结论**: 通过

### 10142140 《艳丽龙人·玛利翁》
- **PyAST**:
```
card 10142140 "艳丽龙人·玛利翁" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        if overflow:
            buff $selected +3/+3
        else:
            buff $selected +2/+2
```
- **真实效果**: 4费 3/3 龙族随从。入场曲：选择1个其他己方场上随从，若处于觉醒状态使其获得+3/+3，否则使其获得+2/+2。
- **原文描述**: (4费 3/3) 【入场曲】选择自己的战场上的1个其他随从，使其+2/+2。若为【觉醒】，则改为+3/+3。
- **结论**: 通过

### 10142310 《荣弦的奏乐》
- **PyAST**:
```
card 10142310 "荣弦的奏乐" (Spell, clan=龙族, cost=3, rarity=2):
    on_play:
        draw 2
        if overflow:
            restore 2 life to self:leader
```
- **真实效果**: 3费 龙族法术。使用效果：抽2张牌；若处于觉醒状态，为自己主战者回复2点生命。
- **原文描述**: (3费 法术) 抽取2张卡牌。若为【觉醒】，则回复自己的主战者2点生命值。
- **结论**: 通过

### 10143110 《再临之创世龙》
- **PyAST**:
```
card 10143110 "再临之创世龙" (Follower, clan=龙族, cost=10, atk=9, life=10, rarity=3):
    keywords: [storm]
```
- **真实效果**: 10费 9/10 龙族随从。疾驰。
- **原文描述**: (10费 9/10) 【疾驰】
- **结论**: 通过

### 10143120 《荣弦的天宫·龙芙》
- **PyAST**:
```
card 10143120 "荣弦的天宫·龙芙" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=3):
    fanfare if overflow:
        evolve $self
    on_evolve on($self):
        gain_max_pp 1
```
- **真实效果**: 3费 3/3 龙族随从。入场曲：若处于觉醒状态，使自身进化。自身进化时：使自己的最大PP+1。
- **原文描述**: (3费 3/3) 【入场曲】若为【觉醒】，则本随从进化。 / 本随从进化时，使自己的能量点最大值+1。
- **结论**: 通过

### 10143130 《惊涛龙骑士·扎哈尔》
- **PyAST**:
```
card 10143130 "惊涛龙骑士·扎哈尔" (Follower, clan=龙族, cost=6, atk=3, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #90041120
```
- **真实效果**: 6费 3/3 龙族随从。守护。入场曲：召唤1个#90041120（巨翼飞龙）。
- **原文描述**: (6费 3/3) 【入场曲】召唤1个『巨翼飞龙』。 / 【守护】
- **结论**: 通过

### 10143140 《夜幕龙》
- **PyAST**:
```
card 10143140 "夜幕龙" (Follower, clan=龙族, cost=9, atk=9, life=9, rarity=3):
    fanfare:
        buff opponent:board<Follower> All -0/-9
    super_evolve:
        draw 3
```
- **真实效果**: 9费 9/9 龙族随从。入场曲：使敌方场上所有随从获得-0/-9。超进化时：抽3张牌。
- **原文描述**: (9费 9/9) 【入场曲】使对手的战场上的所有随从-0/-9。 / 【超进化时】抽取3张卡牌。
- **结论**: 通过

### 10143210 《乙姬的宝扇》
- **PyAST**:
```
card 10143210 "乙姬的宝扇" (Amulet, clan=龙族, cost=1, rarity=3):
    engage [engage(3)]:
        summon 1 #90043110
        select self:hand Choose(1)
        move $selected to Cemetery
```
- **真实效果**: 1费 龙族护符。起动[3]：召唤1个#90043110（乙姬近卫队），选择自己1张手牌舍弃（移入墓地）。
- **原文描述**: (1费 护符) 费用3【启动】召唤1个『乙姬近卫队』。选择自己的1张手牌，舍弃该手牌。
- **结论**: 通过

### 10144110 《灼热的安纳提玛·班德奈特》
- **PyAST**:
```
card 10144110 "灼热的安纳提玛·班德奈特" (Follower, clan=龙族, cost=7, atk=7, life=7, rarity=4):
    traits: [安纳提玛]
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        deal prop:Cost($selected) damage to opponent:board<Follower> All
    super_evolve:
        gain_crest #10144110 [owner=Opponent]

    crest #10144110 (cost=0):
        turn_start turn=Self:
            deal 1 damage to self:leader
        on_healed turn=Self max=1 on(self:leader):
            deal 1 damage to $trigger
```
- **真实效果**: 7费 7/7 龙族随从（特性：安纳提玛）。入场曲：选择自己1张手牌舍弃（移入墓地），对敌方场上所有随从造成等于该牌费用的伤害。超进化时：使对手获得纹章#10144110。纹章#10144110：自己回合开始时，对自己主战者造成1点伤害；自己回合中每当自己主战者回复生命时（每回合最多1次），对自己主战者造成1点伤害。
- **原文描述**: (7费 7/7) 【入场曲】选择自己的1张手牌，舍弃该手牌。对对手的战场上的所有随从造成X点伤害。X为选择的卡牌的费用。 / 【超进化时】使对手获得『纹章：灼热的安纳提玛·班德奈特』。
- **结论**: 通过

### 10144120 《霸道的龙翼·法露特》
- **PyAST**:
```
card 10144120 "霸道的龙翼·法露特" (Follower, clan=龙族, cost=6, atk=5, life=2, rarity=4):
    keywords: [storm, intimidate]
```
- **真实效果**: 6费 5/2 龙族随从。疾驰、威慑。
- **原文描述**: (6费 5/2) 【疾驰】 / 【威慑】
- **结论**: 通过

### 10144130 《龙人演义·卧龙》
- **PyAST**:
```
card 10144130 "龙人演义·卧龙" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        summon 1 #90044110
        summon 1 #90044120
    super_evolve:
        grant_keyword storm to card:#90044110@self:board All
        grant_keyword barrier to card:#90044120@self:board All
```
- **真实效果**: 8费 5/5 龙族随从。入场曲：召唤1个#90044110（霸道之金龙）和1个#90044120（霸道之银龙）。超进化时：使己方场上的所有#90044110获得疾驰，使己方场上的所有#90044120获得屏障。
- **原文描述**: (8费 5/5) 【入场曲】召唤1个『霸道之金龙』和1个『霸道之银龙』。 / 【超进化时】使自己的战场上的所有『霸道之金龙』获得【疾驰】。使自己的战场上的所有『霸道之银龙』获得【屏障】。
- **结论**: 通过

### 10151110 《午夜眷属·埃拉尔》
- **PyAST**:
```
card 10151110 "午夜眷属·埃拉尔" (Follower, clan=梦魇, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #90051120
    on_enter on(card:#90051120@self:board All):
        grant_keyword storm to $trigger
        deal 1 damage to self:leader
```
- **真实效果**: 3费 1/1 梦魇随从。入场曲：召唤1个#90051120（蝙蝠）。每当己方场上的#90051120进场时，使其获得疾驰，并对自己主战者造成1点伤害。
- **原文描述**: (3费 1/1) 【入场曲】召唤1个『蝙蝠』。 / 自己的『蝙蝠』进入战场时，使其获得【疾驰】。对自己的主战者造成1点伤害。
- **结论**: 通过

### 10151120 《无名恶魔》
- **PyAST**:
```
card 10151120 "无名恶魔" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    evolve:
        summon 2 #90051120
```
- **真实效果**: 2费 2/2 梦魇随从。进化时：召唤2个#90051120（蝙蝠）。
- **原文描述**: (2费 2/2) 【进化时】召唤2个『蝙蝠』。
- **结论**: 通过

### 10151130 《白骨少女》
- **PyAST**:
```
card 10151130 "白骨少女" (Follower, clan=梦魇, cost=3, atk=1, life=2, rarity=1):
    last_words:
        summon 2 #90051110
```
- **真实效果**: 3费 1/2 梦魇随从。谢幕曲：召唤2个#90051110（骸骨士兵）。
- **原文描述**: (3费 1/2) 【谢幕曲】召唤2个『骸骨士兵』。
- **结论**: 通过

### 10151140 《杂耍亡灵》
- **PyAST**:
```
card 10151140 "杂耍亡灵" (Follower, clan=梦魇, cost=6, atk=5, life=5, rarity=1):
    fanfare:
        reanimate(4) +departed
```
- **真实效果**: 6费 5/5 梦魇随从。入场曲：亡者召还4，并使其获得离场时消失（departed）。
- **原文描述**: (6费 5/5) 【入场曲】发动【亡者召还_4】。
- **结论**: 错误：PyAST 多出了 +departed（离场时消失），原文仅发动【亡者召还_4】

### 10151150 《禁约恶魔》
- **PyAST**:
```
card 10151150 "禁约恶魔" (Follower, clan=梦魇, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        draw 2
        deal 2 damage to self:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
- **真实效果**: 5费 4/4 梦魇随从。入场曲：抽2张牌，对自己主战者造成2点伤害。进化时：选择1个敌方场上随从造成6点伤害。
- **原文描述**: (5费 4/4) 【入场曲】抽取2张卡牌。对自己的主战者造成2点伤害。 / 【进化时】选择对手的战场上的1个随从，对其造成6点伤害。
- **结论**: 通过

### 10151310 《死神挥刀》
- **PyAST**:
```
card 10151310 "死神挥刀" (Spell, clan=梦魇, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        select opponent:board<Follower> Choose(1) +append
        destroy $selected
```
- **真实效果**: 1费 梦魇法术。使用效果：选择1个己方场上随从和1个敌方场上随从，破坏这些随从。
- **原文描述**: (1费 法术) 选择自己的战场上的1个随从和对手的战场上的1个随从。破坏这些随从。
- **结论**: 通过

### 10152110 《干练的死神·蜜诺》
- **PyAST**:
```
card 10152110 "干练的死神·蜜诺" (Follower, clan=梦魇, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            grant_keyword rush to $self
            grant_keyword bane to $self
    last_words:
        add_to_hand 1 #90051110
```
- **真实效果**: 2费 2/1 梦魇随从。入场曲[爆能强化4]：自身获得突进和必杀。谢幕曲：将1张#90051110（骸骨士兵）加入手牌。
- **原文描述**: (2费 2/1) 【爆能强化_4】本随从获得【突进】和【毁灭】。 / 【谢幕曲】将1张『骸骨士兵』加入手牌。
- **结论**: 通过

### 10152120 《梦魇·维莉》
- **PyAST**:
```
card 10152120 "梦魇·维莉" (Follower, clan=梦魇, cost=2, atk=3, life=3, rarity=2):
    fanfare:
        deal 3 damage to self:leader
    evolve:
        restore 5 life to self:leader
```
- **真实效果**: 2费 3/3 梦魇随从。入场曲：对自己主战者造成3点伤害。进化时：为自己主战者回复5点生命。
- **原文描述**: (2费 3/3) 【入场曲】对自己的主战者造成3点伤害。 / 【进化时】回复自己的主战者5点生命值。
- **结论**: 通过

### 10152130 《怪奇探索者·尤娜》
- **PyAST**:
```
card 10152130 "怪奇探索者·尤娜" (Follower, clan=梦魇, cost=4, atk=3, life=5, rarity=2):
    keywords: [ward]
    last_words:
        add_to_hand 1 #90051130
        add_to_hand 1 #90051120
```
- **真实效果**: 4费 3/5 梦魇随从。守护。谢幕曲：将1张#90051130（怨灵）和1张#90051120（蝙蝠）加入手牌。
- **原文描述**: (4费 3/5) 【守护】 / 【谢幕曲】将1张『怨灵』和1张『蝙蝠』加入手牌。
- **结论**: 通过

### 10152140 《穿刺公·弗拉德》
- **PyAST**:
```
card 10152140 "穿刺公·弗拉德" (Follower, clan=梦魇, cost=8, atk=5, life=8, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        restore 5 life to self:leader
```
- **真实效果**: 8费 5/8 梦魇随从。入场曲：选择1个敌方场上随从造成5点伤害，为自己主战者回复5点生命。
- **原文描述**: (8费 5/8) 【入场曲】选择对手的战场上的1个随从，对其造成5点伤害。回复自己的主战者5点生命值。
- **结论**: 通过

### 10152210 《瞑地的陵园》
- **PyAST**:
```
card 10152210 "瞑地的陵园" (Amulet, clan=梦魇, cost=3, rarity=2):
    fanfare:
        gain_shadows 2
    engage [engage(0)]:
        destroy $self
        summon 2 #90051130
```
- **真实效果**: 3费 梦魇护符。入场曲：获得2点墓场。起动[0]：破坏自身，召唤2个#90051130（怨灵）。
- **原文描述**: (3费 护符) 【入场曲】使自己的墓场+2。 / 【启动】破坏本卡牌。召唤2个『怨灵』。
- **结论**: 通过

### 10153110 《蓝蔷薇千金·赛蕾丝》
- **PyAST**:
```
card 10153110 "蓝蔷薇千金·赛蕾丝" (Follower, clan=梦魇, cost=4, atk=1, life=4, rarity=3):
    keywords: [bane]
    turn_end turn=Self:
        if is SuperEvolved:
            restore 4 life to self:leader
            grant_keyword barrier to $self
        else:
            restore 2 life to self:leader
```
- **真实效果**: 4费 1/4 梦魇随从。必杀。自己回合结束时：若处于超进化状态，为自己主战者回复4点生命，自身获得屏障；否则为自己主战者回复2点生命。
- **原文描述**: (4费 1/4) 【毁灭】 / 自己的回合结束时，回复自己的主战者2点生命值。若本随从为超进化后，则改为回复4点。本随从获得【屏障】。
- **结论**: 错误：grant_keyword barrier to $self 被放入 if is SuperEvolved 分支内，原文未进化/普通进化时回合结束也应获得【屏障】

### 10153120 《燃烧魔剑·欧特鲁斯》
- **PyAST**:
```
card 10153120 "燃烧魔剑·欧特鲁斯" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        gain_shadows 2
    evolve [necromancy(4)]:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: 2费 2/2 梦魇随从。守护。入场曲：获得2点墓场。进化时[死灵术4]：重复2次，每次对随机1个敌方场上随从造成2点伤害。
- **原文描述**: (2费 2/2) 【入场曲】使自己的墓场+2。 / 【守护】 / 【进化时】【唤灵_4】发动2次「对对手的战场上的随机1个随从造成2点伤害」。
- **结论**: 通过

### 10153130 《瞑地的天宫·穆甘》
- **PyAST**:
```
card 10153130 "瞑地的天宫·穆甘" (Follower, clan=梦魇, cost=4, atk=3, life=3, rarity=3):
    fanfare [necromancy(8)]:
        evolve $self
    on_enter on(self:board<Follower> All where has trait 亡者):
        grant_keyword bane to $trigger
    on_evolve on($self):
        summon 1 #90051130
```
- **真实效果**: 4费 3/3 梦魇随从。入场曲[死灵术8]：使自身进化。每当带有“亡者”特性的己方随从进场时，使其获得必杀。自身进化时：召唤1个#90051130（怨灵）。
- **原文描述**: (4费 3/3) 【入场曲】【唤灵_8】本随从进化。 / 自己的亡者·随从进入战场时，使其获得【毁灭】。 / 本随从进化时，召唤1个『怨灵』。
- **结论**: 通过

### 10153140 《地下赏金猎人·巴尔特》
- **PyAST**:
```
card 10153140 "地下赏金猎人·巴尔特" (Follower, clan=梦魇, cost=3, atk=3, life=1, rarity=3):
    fanfare:
        gain_crest #10153140

    crest #10153140 (cost=0):
        countdown(4)
        turn_end turn=Self:
            deal 1 damage to any:leader +leader All
```
- **真实效果**: 3费 3/1 梦魇随从。入场曲：获得纹章#10153140。纹章#10153140：倒数4，自己回合结束时，对双方所有主战者造成1点伤害。
- **原文描述**: (3费 3/1) 【入场曲】使自己获得『纹章：地下赏金猎人·巴尔特』。
- **结论**: 通过

### 10153310 《蛇神之怒》
- **PyAST**:
```
card 10153310 "蛇神之怒" (Spell, clan=梦魇, cost=2, rarity=3):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
        deal 2 damage to self:leader
```
- **真实效果**: 2费 梦魇法术。使用效果：选择1个敌方场上随从或敌方主战者造成3点伤害，对自己主战者造成2点伤害。
- **原文描述**: (2费 法术) 选择对手的战场上的1个随从或对手的主战者，对其造成3点伤害。对自己的主战者造成2点伤害。
- **结论**: 通过

### 10154110 《奔放的狱焰·凯尔贝洛斯》
- **PyAST**:
```
card 10154110 "奔放的狱焰·凯尔贝洛斯" (Follower, clan=梦魇, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        summon 1 #90054110
        summon 1 #90054120
        pay shadow(6):
            buff self:board<Follower> other All +2/+0
    super_evolve:
        repeat 2 times:
            reanimate(1) +departed
```
- **真实效果**: 8费 6/6 梦魇随从。入场曲：召唤1个#90054110（守卫犬的右腕·米米）和1个#90054120（守卫犬的左腕·可可）；消耗6点墓场，使自己场上其他所有随从获得+2/+0。超进化时：重复2次，每次亡者召还1并使其获得离场时消失（departed）。
- **原文描述**: (8费 6/6) 【入场曲】召唤1个『守卫犬的右腕·米米』和1个『守卫犬的左腕·可可』。【唤灵_6】使自己的战场上的其他所有随从+2/+0。 / 【超进化时】发动2次【亡者召还_1】。
- **结论**: 错误：PyAST 多出了 +departed（离场时消失），原文仅发动2次【亡者召还_1】

### 10154120 《剧毒公主·美杜莎》
- **PyAST**:
```
card 10154120 "剧毒公主·美杜莎" (Follower, clan=梦魇, cost=7, atk=3, life=7, rarity=4):
    keywords: [rush]
    aura:
        grant_keyword max_attacks_per_turn(3) to $self
    strike if not is CurrentAttackHitLeader:
        destroy $opposing
```
- **真实效果**: 7费 3/7 梦魇随从。突进。常驻：每回合最多可攻击3次。攻击时（若攻击目标不是主战者）：破坏交战中的敌方随从。
- **原文描述**: (7费 3/7) 【突进】 / 1回合可以攻击3次。 / 【攻击时】若攻击随从，则破坏交战对手。
- **结论**: 通过

### 10154130 《无极猎人·阿拉加维》
- **PyAST**:
```
card 10154130 "无极猎人·阿拉加维" (Follower, clan=梦魇, cost=5, atk=4, life=3, rarity=4):
    fanfare:
        deal 7 damage to opponent:board<Follower> All split
    evolve:
        deal 3 damage to any:leader +leader All
```
- **真实效果**: 5费 4/3 梦魇随从。入场曲：将7点伤害随机分配给敌方场上所有随从。进化时：对双方所有主战者造成3点伤害。
- **原文描述**: (5费 4/3) 【入场曲】对对手的战场上的所有随从分配7点伤害。 / 【进化时】对所有主战者造成3点伤害。
- **结论**: 通过

### 10161110 《圣心光棱牧师》
- **PyAST**:
```
card 10161110 "圣心光棱牧师" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(1)
    evolve:
        select self:hand<Amulet> Choose(1)
        modify_cost $selected by -1
```
- **真实效果**: 3费 2/2 主教随从。入场曲：从自己牌堆随机检索1张护符。进化时：选择自己1张手牌中的护符，使其费用-1。
- **原文描述**: (3费 2/2) 【入场曲】抽取1张护符。 / 【进化时】选择自己的手牌中的1张护符，使其费用-1。
- **结论**: 通过

### 10161120 《圣盾祭司》
- **PyAST**:
```
card 10161120 "圣盾祭司" (Follower, clan=主教, cost=3, atk=2, life=1, rarity=1):
    keywords: [ward, barrier]
```
- **真实效果**: 3费 2/1 主教随从。守护、屏障。
- **原文描述**: (3费 2/1) 【守护】 / 【屏障】
- **结论**: 通过

### 10161130 《指明目标的光辉天使》
- **PyAST**:
```
card 10161130 "指明目标的光辉天使" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=1):
    fanfare:
        draw 2
        restore 2 life to self:leader
```
- **真实效果**: 5费 2/3 主教随从。入场曲：抽2张牌，为自己主战者回复2点生命。
- **原文描述**: (5费 2/3) 【入场曲】抽取2张卡牌。回复自己的主战者2点生命值。
- **结论**: 通过

### 10161140 《潜伏的曼纽》
- **PyAST**:
```
card 10161140 "潜伏的曼纽" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [aura]
    engage on(any:board<Amulet> Choose(1)):
        buff $self +1/+0 [dur=ThisTurn]
```
- **真实效果**: 2费 2/2 主教随从。灵气。每当任意场上护符发动起动时，自身本回合获得+1/+0。
- **原文描述**: (2费 2/2) 【灵气】 / 自己【启动】护符时，回合结束前，本随从+1/+0。
- **结论**: 错误：触发范围为 any:board<Amulet>（双方护符启动均触发），原文为「自己【启动】护符时」

### 10161210 《祥和的教会》
- **PyAST**:
```
card 10161210 "祥和的教会" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(3)
    last_words:
        draw 2
    engage [engage(1)]:
        advance_countdown $self by 1
```
- **真实效果**: 1费 主教护符。倒数3。谢幕曲：抽2张牌。起动[1]：使自身倒数推进1。
- **原文描述**: (1费 护符) 【吟唱_3】 / 【谢幕曲】抽取2张卡牌。 / 费用1【启动】本护符的倒计数-1。
- **结论**: 通过

### 10161310 《翎雨》
- **PyAST**:
```
card 10161310 "翎雨" (Spell, clan=主教, cost=6, rarity=1):
    on_play:
        deal 3 damage to opponent:board<Follower> All
        summon 1 #90061110
```
- **真实效果**: 6费 主教法术。使用效果：对敌方场上所有随从造成3点伤害，召唤1个#90061110（神圣猎鹰）。
- **原文描述**: (6费 法术) 对对手的战场上的所有随从造成3点伤害。召唤1个『神圣猎鹰』。
- **结论**: 通过

### 10162110 《煌枪魔兔·萨莉沙》
- **PyAST**:
```
card 10162110 "煌枪魔兔·萨莉沙" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_destroy on(self:board<Follower> All where has ward):
        buff $self +1/+1
    evolve:
        grant_keyword barrier to $self
```
- **真实效果**: 2费 2/2 主教随从。每当己方场上具有守护的随从被破坏时，自身获得+1/+1。进化时：自身获得屏障。
- **原文描述**: (2费 2/2) 自己的拥有【守护】的随从被破坏时，本随从+1/+1。 / 【进化时】本随从获得【屏障】。
- **结论**: 通过

### 10162120 《煌翼羽人·莉诺》
- **PyAST**:
```
card 10162120 "煌翼羽人·莉诺" (Follower, clan=主教, cost=4, atk=3, life=5, rarity=2):
    clash:
        deal 1 damage to opponent:leader
    super_evolve:
        grant_keyword max_attacks_per_turn(2) to $self
```
- **真实效果**: 4费 3/5 主教随从。交战时：对敌方主战者造成1点伤害。超进化时：自身获得每回合最多可攻击2次。
- **原文描述**: (4费 3/5) 【交战时】对对手的主战者造成1点伤害。 / 【超进化时】本随从获得「1回合可以攻击2次」。
- **结论**: 通过

### 10162130 《大地守护神·米维》
- **PyAST**:
```
card 10162130 "大地守护神·米维" (Follower, clan=主教, cost=7, atk=5, life=7, rarity=2):
    keywords: [ward]
    last_words:
        spawn_copy 1 of self:cemetery<Amulet> history=DestroyedThisMatch sort=BaseCost-desc Random(1) to Board
```
- **真实效果**: 7费 5/7 主教随从。守护。谢幕曲：从自己墓地中本局已被破坏的护符里，随机召唤1个基础费用最高的护符的复制。
- **原文描述**: (7费 5/7) 【守护】 / 【谢幕曲】召唤随机1张与本次对战中被破坏的原始费用最大的自己的护符同名的护符。
- **结论**: 通过

### 10162210 《禁密的圣地》
- **PyAST**:
```
card 10162210 "禁密的圣地" (Amulet, clan=主教, cost=2, rarity=2):
    engage [engage(1)]:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        restore 1 life to self:leader
```
- **真实效果**: 2费 主教护符。起动[1]：选择1个己方场上随从使其获得+1/+1，为自己主战者回复1点生命。
- **原文描述**: (2费 护符) 费用1【启动】选择自己的战场上的1个随从，使其+1/+1。回复自己的主战者1点生命值。
- **结论**: 通过

### 10162220 《神圣注射》
- **PyAST**:
```
card 10162220 "神圣注射" (Amulet, clan=主教, cost=3, rarity=2):
    engage [engage(0)]:
        destroy $self
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        restore 1 life to self:leader
```
- **真实效果**: 3费 主教护符。起动[0]：破坏自身，选择1个敌方场上随从造成4点伤害，为自己主战者回复1点生命。
- **原文描述**: (3费 护符) 【启动】破坏本卡牌。选择对手的战场上的1个随从，对其造成4点伤害。回复自己的主战者1点生命值。
- **结论**: 通过

### 10163110 《终焉的白骨圣堂之主》
- **PyAST**:
```
card 10163110 "终焉的白骨圣堂之主" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        destroy self:board<Amulet> All
        deal ctr:cards_destroyed_by_ability damage to opponent:board<Follower> +leader All
```
- **真实效果**: 6费 4/4 主教随从。入场曲：破坏自己场上所有护符，对敌方场上所有随从和敌方主战者造成等于此次被破坏卡牌数量的伤害。
- **原文描述**: (6费 4/4) 【入场曲】破坏自己的战场上的所有护符。对对手的战场上的所有随从和对手的主战者造成X点伤害。X为因本能力破坏的张数。
- **结论**: 通过

### 10163120 《禁密的天宫·罗纳维罗》
- **PyAST**:
```
card 10163120 "禁密的天宫·罗纳维罗" (Follower, clan=主教, cost=4, atk=1, life=3, rarity=3):
    keywords: [ambush]
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
- **真实效果**: 4费 1/3 主教随从。潜行。进化时：选择1个敌方场上随从并破坏。
- **原文描述**: (4费 1/3) 【潜行】 / 【进化时】选择对手的战场上的1个随从，破坏该随从。
- **结论**: 通过

### 10163130 《伟大的炽天使·勒碧丝》
- **PyAST**:
```
card 10163130 "伟大的炽天使·勒碧丝" (Follower, clan=主教, cost=8, atk=7, life=6, rarity=3):
    last_words:
        gain_crest #10163130

    crest #10163130 (cost=0):
        countdown(2)
        last_words:
            summon 1 #10163130
            grant_keyword storm to $created
```
- **真实效果**: 8费 7/6 主教随从。谢幕曲：获得纹章#10163130。纹章#10163130：倒数2，谢幕曲：召唤1个#10163130（伟大的炽天使·勒碧丝）并使其获得疾驰。
- **原文描述**: (8费 7/6) 【谢幕曲】使自己获得『纹章：伟大的炽天使·勒碧丝』。
- **结论**: 通过

### 10163210 《野兽公主的誓约》
- **PyAST**:
```
card 10163210 "野兽公主的誓约" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(2)
    last_words:
        summon 1 #90061120
    engage [engage(1)]:
        advance_countdown $self by 1
```
- **真实效果**: 2费 主教护符。倒数2。谢幕曲：召唤1个#90061120（圣炎猛虎）。起动[1]：使自身倒数推进1。
- **原文描述**: (2费 护符) 【吟唱_2】 / 【谢幕曲】召唤1个『圣炎猛虎』。 / 费用1【启动】本护符的倒计数-1。
- **结论**: 通过

### 10163220 《邪教法器》
- **PyAST**:
```
card 10163220 "邪教法器" (Amulet, clan=主教, cost=6, rarity=3):
    engage [engage(0)]:
        destroy $self
        destroy any:board<Follower> All
```
- **真实效果**: 6费 主教护符。起动[0]：破坏自身，破坏双方场上所有随从。
- **原文描述**: (6费 护符) 【启动】破坏本卡牌。破坏战场上的所有随从。
- **结论**: 通过

### 10164110 《裁决的安纳提玛·罗德欧》
- **PyAST**:
```
card 10164110 "裁决的安纳提玛·罗德欧" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    traits: [安纳提玛]
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        move self:deck<Amulet> distinct Random(3) where prop:Cost <= 3 to Board
    super_evolve:
        destroy opponent:board<Follower> sort=Attack-desc Random(1)
        deal 1 damage to opponent:board<Follower> All
```
- **真实效果**: 7费 5/5 主教随从（特性：安纳提玛）。入场曲：选择自己1张手牌舍弃（移入墓地），从自己牌堆随机将最多3张不同名且费用<=3的护符直接置入战场。超进化时：随机破坏1个敌方场上攻击力最高的随从，对敌方场上所有随从造成1点伤害。
- **原文描述**: (7费 5/5) 【入场曲】选择自己的1张手牌，舍弃该手牌。召唤随机3种自己的牌组中费用为3或以下的护符。 / 【超进化时】破坏对手的战场上的随机1个攻击力最大的随从。对对手的战场上的所有随从造成1点伤害。
- **结论**: 通过

### 10164120 《纯白圣女·贞德》
- **PyAST**:
```
card 10164120 "纯白圣女·贞德" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        deal 6 damage to opponent:board<Follower> All
        buff self:board<Follower> other All +2/+4
```
- **真实效果**: 7费 6/6 主教随从。守护。入场曲：对敌方场上所有随从造成6点伤害，使自己场上其他所有随从获得+2/+4。
- **原文描述**: (7费 6/6) 【入场曲】对对手的战场上的所有随从造成6点伤害。使自己的战场上的其他所有随从+2/+4。 / 【守护】
- **结论**: 通过

### 10164130 《水之守护神·萨蕾法》
- **PyAST**:
```
card 10164130 "水之守护神·萨蕾法" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        restore 3 life to self:leader
    evolve:
        deal 3 damage to opponent:board<Follower> All
```
- **真实效果**: 5费 3/3 主教随从。守护。入场曲：为自己主战者回复3点生命。进化时：对敌方场上所有随从造成3点伤害。
- **原文描述**: (5费 3/3) 【入场曲】回复自己的主战者3点生命值。 / 【守护】 / 【进化时】对对手的战场上的所有随从造成3点伤害。
- **结论**: 通过

### 10171110 《耀眼的发明家·伊莉斯》
- **PyAST**:
```
card 10171110 "耀眼的发明家·伊莉斯" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #90071220
```
- **真实效果**: 1费 1/1 超越者随从。谢幕曲：将1张#90071220（过往核心）加入手牌。
- **原文描述**: (1费 1/1) 【谢幕曲】将1张『过往核心』加入手牌。
- **结论**: 通过

### 10171120 《钢铁佣兵·迪尔克》
- **PyAST**:
```
card 10171120 "钢铁佣兵·迪尔克" (Follower, clan=超越者, cost=5, atk=5, life=5, rarity=1):
    fanfare:
        summon 1 #90072120
```
- **真实效果**: 5费 5/5 超越者随从。入场曲：召唤1个#90072120（城堡创造物）。
- **原文描述**: (5费 5/5) 【入场曲】召唤1个『城堡创造物』。
- **结论**: 通过

### 10171130 《永不停火的枪手》
- **PyAST**:
```
card 10171130 "永不停火的枪手" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #90071210
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
- **真实效果**: 2费 2/2 超越者随从。入场曲：将1张#90071210（未来核心）加入手牌。进化时：选择1个敌方场上随从造成3点伤害。
- **原文描述**: (2费 2/2) 【入场曲】将1张『未来核心』加入手牌。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
- **结论**: 通过

### 10171140 《自动机械刺客》
- **PyAST**:
```
card 10171140 "自动机械刺客" (Follower, clan=超越者, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #90071120
    on_enter turn=Self max=1 on(self:board<Follower> All where has trait 人偶):
        grant_keyword bane to $trigger
```
- **真实效果**: 3费 2/2 超越者随从。入场曲：将1张#90071120（改良型·悬丝傀儡）加入手牌。自己回合中（每回合最多1次），每当带有“人偶”特性的己方随从进场时，使其获得必杀。
- **原文描述**: (3费 2/2) 【入场曲】将1张『改良型·悬丝傀儡』加入手牌。 / 自己的人偶·随从进入战场时，自己的每回合中可触发1次，使其获得【毁灭】。
- **结论**: 通过

### 10171310 《人偶替身》
- **PyAST**:
```
card 10171310 "人偶替身" (Spell, clan=超越者, cost=3, rarity=1):
    on_play:
        summon 2 #90071120
```
- **真实效果**: 3费 超越者法术。使用效果：召唤2个#90071120（改良型·悬丝傀儡）。
- **原文描述**: (3费 法术) 召唤2个『改良型·悬丝傀儡』。
- **结论**: 通过

### 10171320 《创造物充能》
- **PyAST**:
```
card 10171320 "创造物充能" (Spell, clan=超越者, cost=1, rarity=1):
    on_play:
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
```
- **真实效果**: 1费 超越者法术。使用效果：将1张#90071210（未来核心）和1张#90071220（过往核心）加入手牌。
- **原文描述**: (1费 法术) 将1张『未来核心』和1张『过往核心』加入手牌。
- **结论**: 通过

### 10172110 《抗争领袖·露琪娜》
- **PyAST**:
```
card 10172110 "抗争领袖·露琪娜" (Follower, clan=超越者, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
    evolve:
        summon 1 #90072110
```
- **真实效果**: 4费 3/3 超越者随从。入场曲：将1张#90071210（未来核心）和1张#90071220（过往核心）加入手牌。进化时：召唤1个#90072110（攻击创造物）。
- **原文描述**: (4费 3/3) 【入场曲】将1张『未来核心』和1张『过往核心』加入手牌。 / 【进化时】召唤1个『攻击创造物』。
- **结论**: 通过

### 10172120 《依恋的人偶师》
- **PyAST**:
```
card 10172120 "依恋的人偶师" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #90071110
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 2费 2/2 超越者随从。入场曲：将1张#90071110（悬丝傀儡）加入手牌。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (2费 2/2) 【入场曲】将1张『悬丝傀儡』加入手牌。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10172130 《杀意之丝·诺亚》
- **PyAST**:
```
card 10172130 "杀意之丝·诺亚" (Follower, clan=超越者, cost=6, atk=5, life=6, rarity=2):
    fanfare:
        add_to_hand 3 #90071110
        buff self:hand<Follower> All where has trait 人偶 +1/+0
```
- **真实效果**: 6费 5/6 超越者随从。入场曲：将3张#90071110（悬丝傀儡）加入手牌，使自己手牌中所有“人偶”特性随从获得+1/+0。
- **原文描述**: (6费 5/6) 【入场曲】将3张『悬丝傀儡』加入手牌。使自己的手牌中的所有人偶·随从+1/+0。
- **结论**: 通过

### 10172310 《生命的奔流》
- **PyAST**:
```
card 10172310 "生命的奔流" (Spell, clan=超越者, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        add_to_hand 1 #90071220
```
- **真实效果**: 2费 超越者法术。使用效果：选择1个敌方场上随从造成3点伤害，将1张#90071220（过往核心）加入手牌。
- **原文描述**: (2费 法术) 选择对手的战场上的1个随从，对其造成3点伤害。将1张『过往核心』加入手牌。
- **结论**: 通过

### 10172320 《改境的重启》
- **PyAST**:
```
card 10172320 "改境的重启" (Spell, clan=超越者, cost=5, rarity=2):
    on_play:
        select self:hand<Follower> Choose(2) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
        grant_ability to $created:
            turn_end turn=Opponent:
                destroy $self
```
- **真实效果**: 5费 超越者法术。使用效果：选择自己手牌中2张费用<=5的“创造物”特性随从，召唤它们的精确复制各1个到战场，并赋予这些随从“敌方回合结束时破坏自身”。
- **原文描述**: (5费 法术) 选择自己的手牌中的2张费用为5或以下的创造物·随从，召唤对应数量的复制随从，使其获得「对手的回合结束时，破坏本卡牌」。
- **结论**: 通过

### 10173110 《决心之誓·米莉亚姆》
- **PyAST**:
```
card 10173110 "决心之誓·米莉亚姆" (Follower, clan=超越者, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
    evolve:
        invoke_ability OnPlay on $self
```
- **真实效果**: 3费 2/3 超越者随从。入场曲：将1张#90071210（未来核心）和1张#90071220（过往核心）加入手牌。进化时：触发自身的入场曲(OnPlay)能力。
- **原文描述**: (3费 2/3) 【入场曲】将1张『未来核心』和1张『过往核心』加入手牌。 / 【进化时】发动与【入场曲】相同的能力。
- **结论**: 通过

### 10173120 《箱庭的断罪者·希尔薇娅》
- **PyAST**:
```
card 10173120 "箱庭的断罪者·希尔薇娅" (Follower, clan=超越者, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                draw 2
            option 2:
                restore 4 life to self:leader
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            select opponent:board<Follower> Choose(1)
            destroy $selected
    super_evolve:
        select opponent:board<Follower> Choose(2)
        destroy $selected
```
- **真实效果**: 6费 5/5 超越者随从。入场曲：抉择1项：1）抽2张牌；2）为自己主战者回复4点生命。进化时（若非超进化）：选择1个敌方场上随从并破坏。超进化时：选择2个敌方场上随从并破坏。
- **原文描述**: (6费 5/5) 【入场曲】【模式】选择1个能力发动。 / （1）抽取2张卡牌。 / （2）回复自己的主战者4点生命值。 / 【进化时】选择对手的战场上的1个随从，破坏该随从。 / 【超进化时】改为破坏2个。
- **结论**: 通过

### 10173130 《疯狂的创造者·历亚姆》
- **PyAST**:
```
card 10173130 "疯狂的创造者·历亚姆" (Follower, clan=超越者, cost=9, atk=7, life=7, rarity=3):
    fanfare:
        summon 3 #90071120
    evolve:
        grant_keyword ward to self:board<Follower> All where has trait 人偶
        grant_ability to self:board<Follower> All where has trait 人偶:
            last_words:
                deal 2 damage to opponent:leader
```
- **真实效果**: 9费 7/7 超越者随从。入场曲：召唤3个#90071120（改良型·悬丝傀儡）。进化时：使自己场上所有“人偶”特性随从获得守护和“谢幕曲：对敌方主战者造成2点伤害”。
- **原文描述**: (9费 7/7) 【入场曲】召唤3个『改良型·悬丝傀儡』。 / 【进化时】使自己的战场上的所有人偶·随从获得【守护】和「【谢幕曲】对对手的主战者造成2点伤害」。
- **结论**: 通过

### 10173140 《改境的天宫·阿洛艾特》
- **PyAST**:
```
card 10173140 "改境的天宫·阿洛艾特" (Follower, clan=超越者, cost=5, atk=2, life=4, rarity=3):
    fanfare:
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
    evolve:
        select self:hand<Follower> Choose(1) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
```
- **真实效果**: 5费 2/4 超越者随从。入场曲：将1张#90071210（未来核心）和1张#90071220（过往核心）加入手牌。进化时：选择自己手牌中1张费用<=5的“创造物”特性随从，召唤其1个精确复制到战场。
- **原文描述**: (5费 2/4) 【入场曲】将1张『未来核心』和1张『过往核心』加入手牌。 / 【进化时】选择自己的手牌中的1张费用为5或以下的创造物·随从，召唤对应数量的复制随从。
- **结论**: 通过

### 10173210 《遗产的炮击》
- **PyAST**:
```
card 10173210 "遗产的炮击" (Amulet, clan=超越者, cost=5, rarity=3):
    fanfare:
        add_to_hand 1 #90071210
    on_fuse:
        deal 2 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: 5费 超越者护符。入场曲：将1张#90071210（未来核心）加入手牌。融合时：对随机1个敌方场上随从造成2点伤害。
- **原文描述**: (5费 护符) 【入场曲】将1张『未来核心』加入手牌。 / 自己进行【融合】时，对对手的战场上的随机1个随从造成2点伤害。
- **结论**: 通过

### 10174110 《崭新的少女·欧丝》
- **PyAST**:
```
card 10174110 "崭新的少女·欧丝" (Follower, clan=超越者, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        draw 1
    evolve:
        gain_crest #10174110

    crest #10174110 (cost=0):
        countdown(3)
        turn_end turn=Self:
            if count(self:hand All) <= 5:
                draw 1
            if count(self:hand All) >= 6:
                restore 1 life to self:leader
```
- **真实效果**: 3费 3/3 超越者随从。入场曲：抽1张牌。进化时：获得纹章#10174110。纹章#10174110：倒数3，自己回合结束时，若自己手牌<=5张，抽1张牌；若自己手牌>=6张，为自己主战者回复1点生命。
- **原文描述**: (3费 3/3) 【入场曲】抽取1张卡牌。 / 【进化时】使自己获得『纹章：崭新的少女·欧丝』。
- **结论**: 通过

### 10174120 《迈进之心·奥契丝》
- **PyAST**:
```
card 10174120 "迈进之心·奥契丝" (Follower, clan=超越者, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        summon 1 #90074120
    on_enter on(self:board<Follower> All where has trait 人偶):
        grant_keyword storm to $trigger
        grant_keyword bane to $trigger
    super_evolve:
        summon 2 #90071120
```
- **真实效果**: 8费 5/5 超越者随从。入场曲：召唤1个#90074120（洛伊德）。每当带有“人偶”特性的己方随从进场时，使其获得疾驰和必杀。超进化时：召唤2个#90071120（改良型·悬丝傀儡）。
- **原文描述**: (8费 5/5) 【入场曲】召唤1个『洛伊德』。 / 自己的人偶·随从进入战场时，使其获得【疾驰】和【毁灭】。 / 【超进化时】召唤2个『改良型·悬丝傀儡』。
- **结论**: 通过

### 10174130 《增幅加速·洛拉米亚》
- **PyAST**:
```
card 10174130 "增幅加速·洛拉米亚" (Follower, clan=超越者, cost=8, atk=2, life=2, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(3) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
    super_evolve:
        buff self:board<Follower> All where has trait 创造物 +1/+1
```
- **真实效果**: 8费 2/2 超越者随从。入场曲：选择自己手牌中3张费用<=5的“创造物”特性随从，召唤它们的精确复制各1个到战场。超进化时：使自己场上所有“创造物”特性随从获得+1/+1。
- **原文描述**: (8费 2/2) 【入场曲】选择自己的手牌中的3张费用为5或以下的创造物·随从，召唤对应数量的复制随从。 / 【超进化时】使自己的战场上的所有创造物·随从+1/+1。
- **结论**: 通过
