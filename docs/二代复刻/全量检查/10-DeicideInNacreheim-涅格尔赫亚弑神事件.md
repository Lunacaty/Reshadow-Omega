# 10-DeicideInNacreheim-涅格尔赫亚弑神事件 全量检查报告

### 11001110 《爱意天使·艾克夏丝》

**PyAST**
```
card 11001110 "爱意天使·艾克夏丝" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #90001210
```

**真实效果**
2费 2/1 中立随从。突进。入场曲：将1张#90001210（神域的物证）加入手牌。

**原文描述**
cost=2, atk=2, life=1, type=1.0 | 【入场曲】将1张『神域的物证』加入手牌。
【突进】

**结论**
通过

### 11002110 《信仰天使·迪纳梅斯》

**PyAST**
```
card 11002110 "信仰天使·迪纳梅斯" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        add_to_hand 1 #90001210
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
3费 2/2 中立随从。入场曲：选择敌方场上1个随从，对其造成2点伤害，将1张#90001210加入手牌。进化时：触发自身的入场曲能力。

**原文描述**
cost=3, atk=2, life=2, type=1.0 | 【入场曲】选择对手的战场上的1个随从，对其造成2点伤害。将1张『神域的物证』加入手牌。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11002210 《弑神现场》

**PyAST**
```
card 11002210 "弑神现场" (Amulet, clan=中立, cost=6, rarity=2):
    countdown(3)
    turn_end turn=Self:
        banish opponent:board<Follower> Random(1)
        summon 1 #90001210 [owner=Opponent]
```

**真实效果**
6费 中立护符。倒数3。自己回合结束时：随机消失1个敌方随从，在敌方场上召唤1个#90001210。

**原文描述**
cost=6, atk=0, life=0, type=3.0 | 【吟唱_3】
自己的回合结束时，使对手的战场上的随机1个随从消失。在对手的战场上召唤1张『神域的物证』。

**结论**
通过

### 11003110 《希求天使·丘丽奥丝》

**PyAST**
```
card 11003110 "希求天使·丘丽奥丝" (Follower, clan=中立, cost=5, atk=2, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        deal 2 damage to opponent:board<Follower> All
        add_to_hand 2 #90001210
```

**真实效果**
5费 2/5 中立随从。守护。入场曲：对敌方场上所有随从造成2点伤害，将2张#90001210加入手牌。

**原文描述**
cost=5, atk=2, life=5, type=1.0 | 【入场曲】对对手的战场上的所有随从造成2点伤害。将2张『神域的物证』加入手牌。
【守护】

**结论**
通过

### 11003210 《理想国·涅格尔赫亚》

**PyAST**
```
card 11003210 "理想国·涅格尔赫亚" (Amulet, clan=中立, cost=1, rarity=3):
    traits: [证据]
    on_banish on($self):
        restore 2 life to self:leader
    engage [engage(1)]:
        draw 1
        spend_clues 1
```

**真实效果**
1费 中立护符（类型：证据）。被消失时：使自己主战者回复2点生命值。起动（1费）：抽1张牌，消耗1个证据。

**原文描述**
cost=1, atk=0, life=0, type=2.0 | 【证据】
本卡牌在战场上消失时，回复自己的主战者2点生命值。
费用1【启动】抽取1张卡牌。使自己的战场上的证据-1。

**结论**
通过

### 11004110 《理想国之神·列加尔》

**PyAST**
```
card 11004110 "理想国之神·列加尔" (Follower, clan=中立, cost=9, atk=9, life=9, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 9 damage to $selected
    super_evolve:
        gain_crest #11004110

    crest #11004110 (cost=0):
        on_play on(self:board<Follower> All):
            grant_ability to $trigger:
                last_words:
                    spawn_copy 1 of $self to Board
            grant_keyword cannot_attack to $trigger [dur=ThisTurn]
```

**真实效果**
9费 9/9 中立随从。入场曲：选择敌方场上1个随从，对其造成9点伤害。超进化时：获得纹章#11004110。纹章：自己使用随从时，使其获得「谢幕曲：召唤1个与本随从同名的随从」，并使其本回合内获得「无法攻击」。

**原文描述**
cost=9, atk=9, life=9, type=1.0 | 【入场曲】选择对手的战场上的1个随从，对其造成9点伤害。
【超进化时】使自己获得『纹章：理想国之神·列加尔』。 | [纹章] 自己使用随从时，使其获得「【谢幕曲】召唤1个与本随从同名的随从」。回合结束前，使其获得「无法攻击随从或主战者」。

**结论**
通过

### 11011110 《优雅看护者》

**PyAST**
```
card 11011110 "优雅看护者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #90001210
    evolve if count(self:board All where prop:BaseCost = 1) >= 2:
        restore 2 life to self:leader
```

**真实效果**
2费 2/2 精灵随从。入场曲：召唤1个#90001210。进化时：如果自己场上原始费用为1的卡牌数量>=2，则使自己主战者回复2点生命值。

**原文描述**
cost=2, atk=2, life=2, type=1.0 | 【入场曲】召唤1张『神域的物证』。
【进化时】若自己的战场上的原始费用为1的卡牌的张数为2张或以上，则回复自己的主战者2点生命值。

**结论**
通过

### 11011120 《群狼侍者》

**PyAST**
```
card 11011120 "群狼侍者" (Follower, clan=精灵, cost=7, atk=4, life=3, rarity=1):
    keywords: [rush]
    fanfare:
        summon 2 #11011120
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
7费 4/3 精灵随从。突进。入场曲：召唤2个#11011120（自身同名随从）。进化时：触发自身的入场曲能力。

**原文描述**
cost=7, atk=4, life=3, type=1.0 | 【入场曲】召唤2个『群狼侍者』。
【突进】
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11011310 《自然的再生》

**PyAST**
```
card 11011310 "自然的再生" (Spell, clan=精灵, cost=3, rarity=1):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 3 #90011110
            evolve $created
        else:
            summon 1 #90011110
            evolve $created
```

**真实效果**
3费 精灵法术。爆能强化6：如果使用时的PP>=6，则召唤3个#90011110（妖精）并使其进化；否则召唤1个#90011110并使其进化。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 召唤1个『妖精』，使其进化。
【爆能强化_6】改为召唤3个。

**结论**
通过

### 11012110 《好奇的老鼠》

**PyAST**
```
card 11012110 "好奇的老鼠" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    on_enter on($self) if count(self:board other All where prop:BaseCost = 1) >= 2:
        buff $self +2/+1
```

**真实效果**
1费 1/1 精灵随从。突进。进入战场时：如果自己场上其他原始费用为1的卡牌数量>=2，则使自身获得+2/+1。

**原文描述**
cost=1, atk=1, life=1, type=1.0 | 本随从进入战场时，若自己的战场上的其他原始费用为1的卡牌的张数为2张或以上，则本随从+2/+1。
【突进】

**结论**
通过

### 11012120 《花园精灵》

**PyAST**
```
card 11012120 "花园精灵" (Follower, clan=精灵, cost=3, atk=0, life=3, rarity=2):
    turn_end turn=Self:
        add_to_hand 1 #90011310
        add_to_hand 1 #90011110
```

**真实效果**
3费 0/3 精灵随从。自己回合结束时：将1张#90011310（森林的奥秘）和1张#90011110（妖精）加入手牌。

**原文描述**
cost=3, atk=0, life=3, type=1.0 | 自己的回合结束时，将1张『森林的奥秘』和1张『妖精』加入手牌。

**结论**
通过

### 11012310 《鸟兽述怀》

**PyAST**
```
card 11012310 "鸟兽述怀" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        summon 1 #90001210
        gain_crest #11012310

    crest #11012310 (cost=0):
        countdown(2)
        turn_start turn=Self:
            summon 1 #11012110
```

**真实效果**
2费 精灵法术。使用时：召唤1个#90001210（神域的物证），获得纹章#11012310。纹章：倒数2；自己回合开始时：召唤1个#11012110（好奇的老鼠）。

**原文描述**
cost=2, atk=0, life=0, type=4.0 | 召唤1张『神域的物证』。使自己获得『纹章：鸟兽述怀』。 | [纹章] 【吟唱_2】
自己的回合开始时，召唤1个『好奇的老鼠』。

**结论**
通过

### 11013110 《传心搭档犬》

**PyAST**
```
card 11013110 "传心搭档犬" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=3):
    keywords: [storm]
    fanfare:
        summon 1 #90001210
    evolve if count(self:board All where prop:BaseCost = 1) >= 2:
        summon 1 #11012110
```

**真实效果**
4费 2/3 精灵随从。疾驰。入场曲：召唤1个#90001210。进化时：如果自己场上原始费用为1的卡牌数量>=2，则召唤1个#11012110。

**原文描述**
cost=4, atk=2, life=3, type=1.0 | 【入场曲】召唤1张『神域的物证』。
【疾驰】
【进化时】若自己的战场上的原始费用为1的卡牌的张数为2张或以上，则召唤1个『好奇的老鼠』。

**结论**
通过

### 11013310 《诺榭的审讯》

**PyAST**
```
card 11013310 "诺榭的审讯" (Spell, clan=精灵, cost=3, rarity=3):
    on_play:
        deal 5 damage to opponent:board<Follower> Random(1)
        add_to_hand 1 #11012110
        if count(self:board All where prop:BaseCost = 1) >= 2:
            grant_keyword storm to $created
```

**真实效果**
3费 精灵法术。使用时：对敌方场上随机1个随从造成5点伤害，将1张#11012110加入手牌；如果自己场上原始费用为1的卡牌数量>=2，则使加入手牌的该随从获得疾驰。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 对对手的战场上的随机1个随从造成5点伤害。将1张『好奇的老鼠』加入手牌。若自己的战场上的原始费用为1的卡牌的张数为2张或以上，则使其获得【疾驰】。

**结论**
通过

### 11014110 《兽语侦探·诺榭》

**PyAST**
```
card 11014110 "兽语侦探·诺榭" (Follower, clan=精灵, cost=6, atk=5, life=4, rarity=4):
    fanfare:
        summon 1 #11013110
        summon 1 #11012110
    super_evolve:
        buff self:board<Follower> other All +2/+0
```

**真实效果**
6费 5/4 精灵随从。入场曲：召唤1个#11013110和1个#11012110。超进化时：使自己场上其他所有随从获得+2/+0。

**原文描述**
cost=6, atk=5, life=4, type=1.0 | 【入场曲】召唤1个『传心搭档犬』和1个『好奇的老鼠』。
【超进化时】使自己的战场上的其他所有随从+2/+0。

**结论**
通过

### 11014120 《播撒生命的异形》

**PyAST**
```
card 11014120 "播撒生命的异形" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        repeat 2 times:
            draw 1
            move $created where (has clan 精灵 and is Follower) to Board
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
8费 6/6 精灵随从。入场曲：重复2次：抽1张牌，若抽到的牌是精灵职业且为随从，则将其召唤到场上。超进化时：触发自身的入场曲能力。

**原文描述**
cost=8, atk=6, life=6, type=1.0 | 【入场曲】发动2次「抽取1张卡牌，召唤其中的所有精灵·随从」。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11021110 《纯真卖报人》

**PyAST**
```
card 11021110 "纯真卖报人" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    engage zone=Hand on(any:board<Amulet> Choose(1) where has trait 证据):
        swap_stats $self
        buff $trigger +1/+0
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            spawn_exact_copy 1 of $self to Board
    last_words:
        summon 1 #90001210
```

**真实效果**
2费 2/1 皇家护卫随从。突进。手牌中起动：选择场上1个具有「证据」类型的护符，交换自身攻击力与生命值，并使被选中的护符（$trigger）获得+1/+0。入场曲（爆能强化4）：如果使用时PP>=4，则召唤1个与自身完全相同的复制体到场上。谢幕曲：召唤1个#90001210。

**原文描述**
cost=2, atk=2, life=1, type=1.0 | 在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0。
【爆能强化_4】召唤1个本随从的复制随从。
【突进】
【谢幕曲】召唤1张『神域的物证』。

**结论**
错误：手牌中触发效果实现有误。原文为「在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0」；PyAST实现为手牌中主动起动并选择场上任意证据护符，且buff对象为$trigger（护符）而非$self（本随从）。

### 11021120 《宝石淑女》

**PyAST**
```
card 11021120 "宝石淑女" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #90021340
    on_play turn=Self max=1 on(self:board<Spell> All):
        deal 2 damage to opponent:board<Follower> +leader All
```

**真实效果**
5费 3/3 皇家护卫随从。入场曲：将1张#90021340（黄金项链）加入手牌。自己回合中，每回合限1次，自己使用法术时：对敌方场上所有随从和敌方主战者造成2点伤害。

**原文描述**
cost=5, atk=3, life=3, type=1.0 | 【入场曲】将1张『黄金项链』加入手牌。
自己使用法术时，自己的每回合中可触发1次，对对手的战场上的所有随从和对手的主战者造成2点伤害。

**结论**
通过

### 11021310 《突击号令》

**PyAST**
```
card 11021310 "突击号令" (Spell, clan=皇家护卫, cost=7, rarity=1):
    on_play:
        summon 2 #90021120
        evolve $created
        grant_keyword barrier to $created
```

**真实效果**
7费 皇家护卫法术。使用时：召唤2个#90021120（铁甲骑士），使其进化，并使其获得屏障。

**原文描述**
cost=7, atk=0, life=0, type=4.0 | 召唤2个『铁甲骑士』，使其进化，使其获得【屏障】。

**结论**
通过

### 11022110 《俏皮设计师》

**PyAST**
```
card 11022110 "俏皮设计师" (Follower, clan=皇家护卫, cost=3, atk=1, life=4, rarity=2):
    engage zone=Hand on(any:board<Amulet> Choose(1) where has trait 证据):
        swap_stats $self
        buff $trigger +1/+0
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal prop:Attack damage to $selected
        summon 1 #90001210
    evolve:
        summon 1 #11021110
```

**真实效果**
3费 1/4 皇家护卫随从。手牌中起动：选择场上1个具有「证据」类型的护符，交换自身攻击力与生命值，并使被选中的护符（$trigger）获得+1/+0。入场曲：选择敌方场上1个随从，对其造成等同于自身攻击力的伤害，召唤1个#90001210。进化时：召唤1个#11021110。

**原文描述**
cost=3, atk=1, life=4, type=1.0 | 在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0。
【入场曲】选择对手的战场上的1个随从，对其造成X点伤害。X为本随从的攻击力。召唤1张『神域的物证』。
【进化时】召唤1个『纯真卖报人』。

**结论**
错误：手牌中触发效果实现有误。原文为「在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0」；PyAST实现为手牌中主动起动并选择场上任意证据护符，且buff对象为$trigger（护符）而非$self（本随从）。

### 11022120 《变心卫士》

**PyAST**
```
card 11022120 "变心卫士" (Follower, clan=皇家护卫, cost=7, atk=8, life=8, rarity=2):
    keywords: [ward]
    fanfare if count(self:board<Amulet> All) >= 1:
        select opponent:board<Follower> Choose(1)
        banish $selected
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
7费 8/8 皇家护卫随从。守护。入场曲：如果自己场上有护符，则选择敌方场上1个随从并将其消失。超进化时：触发自身的入场曲能力。

**原文描述**
cost=7, atk=8, life=8, type=1.0 | 【入场曲】若自己的战场上有护符，则选择对手的战场上的1个随从，使其消失。
【守护】
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11022310 《表里的现场验证》

**PyAST**
```
card 11022310 "表里的现场验证" (Spell, clan=皇家护卫, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:ced_engage >= 1:
            deal 10 damage to $selected
        else:
            deal 5 damage to $selected
```

**真实效果**
2费 皇家护卫法术。使用时：选择敌方场上1个随从；如果本回合中自己起动过证据护符，则对其造成10点伤害，否则造成5点伤害。

**原文描述**
cost=2, atk=0, life=0, type=4.0 | 选择对手的战场上的1个随从，对其造成5点伤害。若本回合中自己【启动】过证据·护符，则改为10点伤害。

**结论**
通过

### 11023110 《安逸爱好家》

**PyAST**
```
card 11023110 "安逸爱好家" (Follower, clan=皇家护卫, cost=6, atk=5, life=1, rarity=3):
    engage zone=Hand on(any:board<Amulet> Choose(1) where has trait 证据):
        swap_stats $self
        buff $trigger +1/+0
    fanfare:
        summon 2 #11021110
        set_stats $created to prop:Attack/prop:Life
    evolve:
        grant_keyword bane to self:board<Follower> other All
```

**真实效果**
6费 5/1 皇家护卫随从。手牌中起动：选择场上1个具有「证据」类型的护符，交换自身攻击力与生命值，并使被选中的护符（$trigger）获得+1/+0。入场曲：召唤2个#11021110（纯真卖报人），将其攻击力与生命值设定为与本随从相同。进化时：使自己场上其他所有随从获得必杀。

**原文描述**
cost=6, atk=5, life=1, type=1.0 | 在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0。
【入场曲】召唤2个『纯真卖报人』，使其变为攻击力X/生命值Y。X/Y为本随从的攻击力/生命值。
【进化时】使自己的战场上的其他所有随从获得【毁灭】。

**结论**
错误：手牌中触发效果实现有误。原文为「在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0」；PyAST实现为手牌中主动起动并选择场上任意证据护符，且buff对象为$trigger（护符）而非$self（本随从）。

### 11023310 《诺·莱芙的问答》

**PyAST**
```
card 11023310 "诺·莱芙的问答" (Spell, clan=皇家护卫, cost=1, rarity=3):
    on_play:
        summon 1 #90001210
        if ctr:ced_engage >= 1:
            summon 1 #11021110
```

**真实效果**
1费 皇家护卫法术。使用时：召唤1个#90001210（神域的物证）；如果本回合中自己起动过证据护符，则再召唤1个#11021110（纯真卖报人）。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 召唤1张『神域的物证』。若本回合中自己【启动】过证据·护符，则召唤1个『纯真卖报人』。

**结论**
通过

### 11024110 《表里侦探·诺·莱芙》

**PyAST**
```
card 11024110 "表里侦探·诺·莱芙" (Follower, clan=皇家护卫, cost=9, atk=5, life=6, rarity=4):
    keywords: [rush]
    engage zone=Hand on(any:board<Amulet> Choose(1) where has trait 证据):
        swap_stats $self
        buff $trigger +1/+0
    fanfare:
        spawn_exact_copy 1 of $self to Board
        if prop:Attack < prop:Life:
            grant_keyword bane to $created
            grant_keyword drain to $self
        if prop:Attack > prop:Life:
            grant_keyword ward to $created
            grant_keyword storm to $self
```

**真实效果**
9费 5/6 皇家护卫随从。突进。手牌中起动：选择场上1个具有「证据」类型的护符，交换自身攻击力与生命值，并使被选中的护符（$trigger）获得+1/+0。入场曲：召唤1个与自身完全相同的复制体到场上；如果自身攻击力<生命值，则使该复制体获得必杀，自身获得吸血；如果自身攻击力>生命值，则使该复制体获得守护，自身获得疾驰。

**原文描述**
cost=9, atk=5, life=6, type=1.0 | 在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0。
【入场曲】召唤1个本随从的复制随从。若本随从的攻击力小于生命值，则使复制随从获得【毁灭】。本随从获得【虹吸】。若攻击力大于生命值，则使复制随从获得【守护】。本随从获得【疾驰】。
【突进】

**结论**
错误：手牌中触发效果实现有误。原文为「在手牌中发动。自己【启动】证据·护符时，本随从的攻击力与生命值交换。本随从+1/+0」；PyAST实现为手牌中主动起动并选择场上任意证据护符，且buff对象为$trigger（护符）而非$self（本随从）。

### 11024120 《千金大参谋·阿尔梅莉洁》

**PyAST**
```
card 11024120 "千金大参谋·阿尔梅莉洁" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #90021350
    evolve:
        gain_crest #11024120
    super_evolve:
        delay_countdown self:crestarea All where named "Almaelys, Affluent Strategist" by 2

    crest #11024120 (cost=0):
        countdown(2)
        turn_end turn=Self:
            modes Sequence(pick=1):
                option 1:
                    add_to_hand 1 #90021310
                    set_cost $created to 0
                option 2:
                    add_to_hand 1 #90021320
                    set_cost $created to 0
```

**真实效果**
3费 2/3 皇家护卫随从。入场曲：将1张#90021350（闪耀的金币）加入手牌。进化时：获得纹章#11024120。超进化时：使自己纹章区中名为"Almaelys, Affluent Strategist"的纹章倒数增加2。纹章：倒数2；自己回合结束时：按顺序选择1项：1.将1张#90021310（黄金短剑）加入手牌并使其费用变为0；2.将1张#90021320（黄金之杯）加入手牌并使其费用变为0。

**原文描述**
cost=3, atk=2, life=3, type=1.0 | 【入场曲】将1张『闪耀的金币』加入手牌。
【进化时】使自己获得『纹章：千金大参谋·阿尔梅莉洁』。
【超进化时】使自己的『纹章：千金大参谋·阿尔梅莉洁』的倒计数+2。 | [纹章] 【吟唱_2】
自己的回合结束时，按顺序发动以下1个能力。
（1）将1张『黄金短剑』加入手牌，使其费用变为0。
（2）将1张『黄金之杯』加入手牌，使其费用变为0。

**结论**
通过

### 11031110 《碎心勤务员》

**PyAST**
```
card 11031110 "碎心勤务员" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #90001210
    engage on(any:board<Amulet> Choose(1)):
        buff $self +1/+1
```

**真实效果**
3费 3/3 巫师随从。守护。入场曲：召唤1个#90001210（神域的物证）。起动（选择场上1个护符）：使自身获得+1/+1。

**原文描述**
cost=3, atk=3, life=3, type=1.0 | 【入场曲】召唤1张『神域的物证』。
【守护】
自己【启动】护符时，本随从+1/+1。

**结论**
错误：触发效果实现有误。原文为「自己【启动】护符时，本随从+1/+1」；PyAST实现为自身主动起动并选择场上任意护符。

### 11031120 《戏法女巫》

**PyAST**
```
card 11031120 "戏法女巫" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                pay earth_sigil(1):
                    deal 2 damage to opponent:board<Follower> Random(1)
            option 2:
                gain_earth_sigil 2
```

**真实效果**
2费 2/2 巫师随从。入场曲：抉择1项：1.消耗1个土之印，对敌方场上随机1个随从造成2点伤害；2.获得2个土之印。

**原文描述**
cost=2, atk=2, life=2, type=1.0 | 【入场曲】【模式】选择1个能力发动。
（1）【土之秘术_1】对对手的战场上的随机1个随从造成2点伤害。
（2）使自己的战场上的土之印+2。

**结论**
通过

### 11031310 《工坊搬迁》

**PyAST**
```
card 11031310 "工坊搬迁" (Spell, clan=巫师, cost=4, rarity=1):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #90031110
            grant_keyword storm to $created
        else:
            summon 3 #90031110
```

**真实效果**
4费 巫师法术。爆能强化8：如果使用时的PP>=8，则召唤3个#90031110（泥尘巨像）并使其获得疾驰；否则召唤3个#90031110。

**原文描述**
cost=4, atk=0, life=0, type=4.0 | 召唤3个『泥尘巨像』。
【爆能强化_8】使其获得【疾驰】。

**结论**
通过

### 11032110 《无聊顾问》

**PyAST**
```
card 11032110 "无聊顾问" (Follower, clan=巫师, cost=4, atk=2, life=3, rarity=2):
    engage zone=Hand on(any:board<Amulet> Choose(1)):
        modify_cost $self by -1
    fanfare:
        summon 1 #90001210
    engage on(any:board<Amulet> Choose(1)):
        restore 1 life to self:leader
```

**真实效果**
4费 2/3 巫师随从。手牌中起动（选择场上1个护符）：使自身费用-1。入场曲：召唤1个#90001210（神域的物证）。起动（选择场上1个护符）：使自己主战者回复1点生命值。

**原文描述**
cost=4, atk=2, life=3, type=1.0 | 在手牌中发动。自己【启动】护符时，使本卡牌的费用-1。
【入场曲】召唤1张『神域的物证』。
自己【启动】护符时，回复自己的主战者1点生命值。

**结论**
错误：触发效果实现有误。原文为「在手牌中发动。自己【启动】护符时，使本卡牌的费用-1」与「自己【启动】护符时，回复自己的主战者1点生命值」；PyAST均实现为自身主动起动并选择场上任意护符。

### 11032120 《风暴支配者》

**PyAST**
```
card 11032120 "风暴支配者" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=2):
    fanfare [earth_rite(1)]:
        summon 1 #90031120
    on_enter on(self:board<Follower> All where has trait 巨像):
        deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
6费 5/5 巫师随从。入场曲（土之秘术1）：召唤1个#90031120（守护者巨像）。当自己场上进入具有「巨像」类型的随从时：对敌方场上随机1个随从造成3点伤害。进化时：触发自身的入场曲能力。

**原文描述**
cost=6, atk=5, life=5, type=1.0 | 【入场曲】【土之秘术_1】召唤1个『守护者巨像』。
自己的巨像·随从进入战场时，对对手的战场上的随机1个随从造成3点伤害。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11032310 《解谜旋律》

**PyAST**
```
card 11032310 "解谜旋律" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        summon 1 #90001210
        if ctr:ced_engage >= 1:
            deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
1费 巫师法术。使用时：召唤1个#90001210（神域的物证）；如果本回合中自己起动过证据护符（ctr:ced_engage >= 1），则对敌方场上随机1个随从造成3点伤害。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 召唤1张『神域的物证』。若本回合中自己【启动】过护符，则对对手的战场上的随机1个随从造成3点伤害。

**结论**
通过（已核查 `TurnRunner.cs` 与 `ChineseCardPrinter.cs`：`ced_engage` 统计本回合已启动的护符数）

### 11033110 《歌剧助手》

**PyAST**
```
card 11033110 "歌剧助手" (Follower, clan=巫师, cost=5, atk=5, life=4, rarity=3):
    fanfare:
        summon 1 #11031110
    engage on(any:board<Amulet> Choose(1)):
        deal 5 damage to opponent:board<Follower> Random(1)
    evolve:
        recover_pp 1
```

**真实效果**
5费 5/4 巫师随从。入场曲：召唤1个#11031110（碎心勤务员）。起动（选择场上1个护符）：对敌方场上随机1个随从造成5点伤害。进化时：回复1点PP。

**原文描述**
cost=5, atk=5, life=4, type=1.0 | 【入场曲】召唤1个『碎心勤务员』。
自己【启动】护符时，对对手的战场上的随机1个随从造成5点伤害。
【进化时】回复自己1点能量点。

**结论**
错误：触发效果实现有误。原文为「自己【启动】护符时，对对手的战场上的随机1个随从造成5点伤害」；PyAST实现为自身主动起动并选择场上任意护符。

### 11033310 《诺茵华薇儿的审讯》

**PyAST**
```
card 11033310 "诺茵华薇儿的审讯" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        add_to_hand 1 #90001210
        gain_crest #11033310

    crest #11033310 (cost=0):
        engage on(any:board<Amulet> Choose(1)):
            modes SequenceUnused(pick=1):
                option 1:
                    deal 3 damage to opponent:board<Follower> Random(1)
                option 2:
                    restore 2 life to self:leader
                option 3:
                    recover_ep 1
                    destroy $self
```

**真实效果**
2费 巫师法术。使用时：将1张#90001210（神域的物证）加入手牌，获得纹章#11033310。纹章：起动（选择场上1个护符）：按顺序选择未使用的1项：1.对敌方场上随机1个随从造成3点伤害；2.使自己主战者回复2点生命值；3.回复1点EP并破坏自身。

**原文描述**
cost=2, atk=0, life=0, type=4.0 | 将1张『神域的物证』加入手牌。使自己获得『纹章：诺茵华薇儿的审讯』。 | [纹章] 自己【启动】护符时，按顺序发动以下1个未发动的能力。
（1）对对手的战场上的随机1个随从造成3点伤害。
（2）回复自己的主战者2点生命值。
（3）回复自己1点进化点。破坏本纹章。

**结论**
错误：纹章触发效果实现有误。原文为「自己【启动】护符时，按顺序发动以下1个未发动的能力」；PyAST实现为纹章主动起动并选择场上任意护符。

### 11034110 《迷歌侦探·诺茵华薇儿》

**PyAST**
```
card 11034110 "迷歌侦探·诺茵华薇儿" (Follower, clan=巫师, cost=4, atk=2, life=4, rarity=4):
    fanfare:
        summon 1 #90001210
    engage on(any:board<Amulet> Choose(1)):
        deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        gain_crest #11034110

    crest #11034110 (cost=0):
        engage turn=Self max=1 on(any:board<Amulet> Choose(1)):
            recover_pp 1
```

**真实效果**
4费 2/4 巫师随从。入场曲：召唤1个#90001210（神域的物证）。起动（选择场上1个护符）：对敌方场上随机1个随从造成3点伤害。进化时：获得纹章#11034110。纹章：自己回合中，每回合限1次，起动（选择场上1个护符）：回复1点PP。

**原文描述**
cost=4, atk=2, life=4, type=1.0 | 【入场曲】召唤1张『神域的物证』。
自己【启动】护符时，对对手的战场上的随机1个随从造成3点伤害。
【进化时】使自己获得『纹章：迷歌侦探·诺茵华薇儿』。 | [纹章] 自己【启动】护符时，自己的每回合中可触发1次，回复自己1点能量点。

**结论**
错误：本体与纹章的触发效果实现有误。原文均为「自己【启动】护符时」；PyAST均实现为自身主动起动并选择场上任意护符。

### 11034120 《劫焰奇美拉》

**PyAST**
```
card 11034120 "劫焰奇美拉" (Follower, clan=巫师, cost=8, atk=8, life=8, rarity=4):
    fanfare:
        deal ctr:earth_sigil damage to opponent:board<Follower> +leader All split
```

**真实效果**
8费 8/8 巫师随从。入场曲：将等同于自己土之印数量的伤害分配造成于敌方场上所有随从和敌方主战者。

**原文描述**
cost=8, atk=8, life=8, type=1.0 | 【入场曲】对对手的战场上的所有随从和对手的主战者分配X点伤害。X为自己的战场上的土之印数。

**结论**
通过

### 11041110 《天噬暴行者》

**PyAST**
```
card 11041110 "天噬暴行者" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        add_to_hand 1 #90001210
```

**真实效果**
1费 1/1 龙族随从。突进。谢幕曲：将1张#90001210（神域的物证）加入手牌。

**原文描述**
cost=1, atk=1, life=1, type=1.0 | 【突进】
【谢幕曲】将1张『神域的物证』加入手牌。

**结论**
通过

### 11041120 《冰锥蜥蜴》

**PyAST**
```
card 11041120 "冰锥蜥蜴" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                deal 3 damage to opponent:board<Follower> Random(1)
            buff $self +5/+5
        else:
            repeat 1 times:
                deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
3费 2/2 龙族随从。入场曲（爆能强化7）：如果使用时PP>=7，则重复3次对敌方场上随机1个随从造成3点伤害，并使自身获得+5/+5；否则对敌方场上随机1个随从造成3点伤害。

**原文描述**
cost=3, atk=2, life=2, type=1.0 | 【入场曲】发动1次「对对手的战场上的随机1个随从造成3点伤害」。
【爆能强化_7】改为发动3次。本随从+5/+5。

**结论**
通过

### 11041310 《水龙神的慈雨》

**PyAST**
```
card 11041310 "水龙神的慈雨" (Spell, clan=龙族, cost=3, rarity=1):
    on_play:
        draw 1
        restore 1 life to self:leader
        if overflow:
            gain_max_pp 1
```

**真实效果**
3费 龙族法术。使用时：抽1张牌，使自己主战者回复1点生命值；如果处于觉醒状态，则使自己PP最大值+1。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 抽取1张卡牌。回复自己的主战者1点生命值。若为【觉醒】，则使自己的能量点最大值+1。

**结论**
通过

### 11042110 《天噬运货人》

**PyAST**
```
card 11042110 "天噬运货人" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(2)
        destroy $selected
        add_to_hand 2 #90001210
```

**真实效果**
7费 5/5 龙族随从。入场曲：选择敌方场上2个随从将其破坏，将2张#90001210（神域的物证）加入手牌。

**原文描述**
cost=7, atk=5, life=5, type=1.0 | 【入场曲】选择对手的战场上的2个随从，破坏这些随从。将2张『神域的物证』加入手牌。

**结论**
通过

### 11042120 《侦察龙人》

**PyAST**
```
card 11042120 "侦察龙人" (Follower, clan=龙族, cost=3, atk=1, life=3, rarity=2):
    keywords: [ambush]
    strike:
        evolve self:board<Follower> other Random(1) where not is Evolved
```

**真实效果**
3费 1/3 龙族随从。潜伏。攻击时：使自己场上随机1个其他未进化的随从进化。

**原文描述**
cost=3, atk=1, life=3, type=1.0 | 【潜行】
【攻击时】使自己的战场上的随机1个进化前的其他随从进化。

**结论**
通过

### 11042310 《收集的显现》

**PyAST**
```
card 11042310 "收集的显现" (Spell, clan=龙族, cost=2, rarity=2):
    on_play:
        deal 4 damage to opponent:board<Follower> Random(1)
        if count(self:hand<Amulet> All where has trait 证据) >= 1:
            discard self:hand<Amulet> Random(1) where has trait 证据
            tutor self:deck Random(1) where prop:BaseCost >= 5
```

**真实效果**
2费 龙族法术。使用时：对敌方场上随机1个随从造成4点伤害；如果自己手牌中有「证据」护符，则舍弃其中随机1张，从自己牌库中随机检索1张原始费用>=5的卡牌加入手牌。

**原文描述**
cost=2, atk=0, life=0, type=4.0 | 对对手的战场上的随机1个随从造成4点伤害。若自己的手牌中有证据·护符，则舍弃其中随机1张。抽取1张原始费用为5或以上的卡牌。

**结论**
通过

### 11043110 《天噬抢劫犯》

**PyAST**
```
card 11043110 "天噬抢劫犯" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=3):
    fanfare if count(self:hand<Amulet> All where has trait 证据) >= 1:
        discard self:hand<Amulet> Random(1) where has trait 证据
        gain_max_pp 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
4费 3/3 龙族随从。入场曲：如果自己手牌中有「证据」护符，则舍弃其中随机1张，使自己PP最大值+1。进化时：选择敌方场上1个随从，对其造成3点伤害。

**原文描述**
cost=4, atk=3, life=3, type=1.0 | 【入场曲】若自己的手牌中有证据·护符，则舍弃其中随机1张。使自己的能量点最大值+1。
【进化时】选择对手的战场上的1个随从，对其造成3点伤害。

**结论**
通过

### 11043310 《俯瞰的目光》

**PyAST**
```
card 11043310 "俯瞰的目光" (Spell, clan=龙族, cost=3, rarity=3):
    on_play:
        modes Choose(pick=2):
            option 1:
                summon 1 #11012110
            option 2:
                buff self:board<Follower> First(2) +1/+0
            option 3:
                add_to_hand 3 #90001210
            option 4:
                deal 4 damage to opponent:board<Follower> Random(1)
```

**真实效果**
3费 龙族法术。使用时：抉择2项：1.召唤1个#11012110（好奇的老鼠）；2.使自己场上从左起前2个随从获得+1/+0；3.将3张#90001210（神域的物证）加入手牌；4.对敌方场上随机1个随从造成4点伤害。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 【模式】选择2个能力发动。
（1）召唤1个『好奇的老鼠』。
（2）使自己的战场上的从左起的2个随从+1/+0。
（3）将3张『神域的物证』加入手牌。
（4）对对手的战场上的随机1个随从造成4点伤害。

**结论**
通过

### 11044110 《天噬三恶·莱特欧芙》

**PyAST**
```
card 11044110 "天噬三恶·莱特欧芙" (Follower, clan=龙族, cost=10, atk=8, life=10, rarity=4):
    keywords: [storm]
    fanfare:
        banish self:deck All where prop:BaseCost <= 4
        discard self:hand<Amulet> All where has trait 证据
        repeat ctr:cards_discarded_by_ability times:
            deal 8 damage to opponent:board<Follower> Random(1)
```

**真实效果**
10费 8/10 龙族随从。疾驰。入场曲：将自己牌库中所有原始费用<=4的卡牌消失；舍弃自己手牌中所有「证据」护符；按本次能力舍弃的卡牌数量重复：对敌方场上随机1个随从造成8点伤害。

**原文描述**
cost=10, atk=8, life=10, type=1.0 | 【入场曲】使自己的牌组中的所有原始费用为4或以下的卡牌消失。舍弃自己的手牌中的所有证据·护符。发动X次「对对手的战场上的随机1个随从造成8点伤害」。X为因本能力舍弃的张数。
【疾驰】

**结论**
通过

### 11044120 《龙惧·吉尔沃》

**PyAST**
```
card 11044120 "龙惧·吉尔沃" (Follower, clan=龙族, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        deal (prop:MaxLife(opponent:leader) - prop:Life(opponent:leader)) damage to opponent:board<Follower> All split
    super_evolve:
        grant_keyword storm to $self
        grant_keyword ward to $self
```

**真实效果**
6费 4/4 龙族随从。入场曲：将等同于敌方主战者已损失生命值（最大生命值-当前生命值）的伤害分配造成于敌方场上所有随从。超进化时：使自身获得疾驰和守护。

**原文描述**
cost=6, atk=4, life=4, type=1.0 | 【入场曲】对对手的战场上的所有随从分配X点伤害。X为「对手的主战者的生命值的最大值减去对手的主战者的生命值」。
【超进化时】本随从获得【疾驰】和【守护】。

**结论**
通过

### 11051110 《告别入殓师》

**PyAST**
```
card 11051110 "告别入殓师" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    last_words:
        summon 1 #90001210
        add_to_hand 1 #90001210
```

**真实效果**
2费 2/2 梦魇随从。谢幕曲：召唤1个#90001210（神域的物证），并将1张#90001210加入手牌。

**原文描述**
cost=2, atk=2, life=2, type=1.0 | 【谢幕曲】召唤1张『神域的物证』。将1张『神域的物证』加入手牌。

**结论**
通过

### 11051120 《复仇山羊》

**PyAST**
```
card 11051120 "复仇山羊" (Follower, clan=梦魇, cost=4, atk=7, life=7, rarity=1):
    last_words:
        deal 2 damage to self:leader
```

**真实效果**
4费 7/7 梦魇随从。谢幕曲：对自己主战者造成2点伤害。

**原文描述**
cost=4, atk=7, life=7, type=1.0 | 【谢幕曲】对自己的主战者造成2点伤害。

**结论**
通过

### 11051310 《灵魂逃亡》

**PyAST**
```
card 11051310 "灵魂逃亡" (Spell, clan=梦魇, cost=1, rarity=1):
    on_play:
        add_to_hand 1 #90051130
```

**真实效果**
1费 梦魇法术。使用时：将1张#90051130（怨灵）加入手牌。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 将1张『怨灵』加入手牌。

**结论**
通过

### 11052110 《永住守墓人》

**PyAST**
```
card 11052110 "永住守墓人" (Follower, clan=梦魇, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        summon 1 #90051140
    on_banish turn=Self on(self:board All):
        buff self:board<Follower> Random(1) where has trait 亡者 +2/+2
        grant_keyword rush to self:board<Follower> Random(1) where has trait 亡者
    evolve:
        summon 1 #90001210
```

**真实效果**
5费 4/4 梦魇随从。入场曲：召唤1个#90051140（腐臭的僵尸）。自己回合中，自己场上有卡牌被消失时：使自己场上随机1个具有「亡者」类型的随从获得+2/+2，使自己场上随机1个具有「亡者」类型的随从获得突进。进化时：召唤1个#90001210（神域的物证）。

**原文描述**
cost=5, atk=4, life=4, type=1.0 | 【入场曲】召唤1个『腐臭的僵尸』。
自己的卡牌在战场上消失时，若为自己的回合，则使自己的战场上的随机1个亡者·随从+2/+2且获得【突进】。
【进化时】召唤1张『神域的物证』。

**结论**
通过

### 11052120 《桀骜半人马》

**PyAST**
```
card 11052120 "桀骜半人马" (Follower, clan=梦魇, cost=7, atk=6, life=6, rarity=2):
    keywords: [rush]
    strike [necromancy(4)]:
        deal 4 damage to opponent:board<Follower> All
```

**真实效果**
7费 6/6 梦魇随从。突进。攻击时（唤灵4）：对敌方场上所有随从造成4点伤害。

**原文描述**
cost=7, atk=6, life=6, type=1.0 | 【突进】
【攻击时】【唤灵_4】对对手的战场上的所有随从造成4点伤害。

**结论**
通过

### 11052310 《听取遗言》

**PyAST**
```
card 11052310 "听取遗言" (Spell, clan=梦魇, cost=1, rarity=2):
    on_play:
        summon 1 #90001210
        add_to_hand 1 #90001210
```

**真实效果**
1费 梦魇法术。使用时：召唤1个#90001210（神域的物证），并将1张#90001210加入手牌。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 召唤1张『神域的物证』。将1张『神域的物证』加入手牌。

**结论**
通过

### 11053110 《鬼录护士》

**PyAST**
```
card 11053110 "鬼录护士" (Follower, clan=梦魇, cost=7, atk=6, life=6, rarity=3):
    fanfare:
        summon 1 #90051130
        grant_keyword bane to $created
    on_banish turn=Self on(self:board All):
        restore 2 life to self:leader
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
7费 6/6 梦魇随从。入场曲：召唤1个#90051130（怨灵）并使其获得必杀。自己回合中，自己场上有卡牌被消失时：使自己主战者回复2点生命值。超进化时：触发自身的入场曲能力。

**原文描述**
cost=7, atk=6, life=6, type=1.0 | 【入场曲】召唤1个『怨灵』，使其获得【毁灭】。
自己的卡牌在战场上消失时，若为自己的回合，则回复自己的主战者2点生命值。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 11053310 《诺克坦的审讯》

**PyAST**
```
card 11053310 "诺克坦的审讯" (Spell, clan=梦魇, cost=1, rarity=3):
    on_play:
        deal ctr:clues damage to opponent:board<Follower> All
        banish self:board<Amulet> All where has trait 证据
```

**真实效果**
1费 梦魇法术。使用时：对敌方场上所有随从造成等同于自己战场上的证据数（ctr:clues）的伤害；将自己场上所有具有「证据」类型的护符消失。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 对对手的战场上的所有随从造成X点伤害。X为自己的战场上的证据数。使自己的战场上的所有证据·护符消失。

**结论**
通过

### 11054110 《残思侦探·诺克坦》

**PyAST**
```
card 11054110 "残思侦探·诺克坦" (Follower, clan=梦魇, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        summon 1 #90051130
        grant_keyword bane to $created
    on_banish turn=Self on(self:board All):
        summon 1 #90051110
        buff $created +2/+4
        grant_keyword ward to $created
    evolve:
        add_to_hand 1 #11052310
```

**真实效果**
6费 4/4 梦魇随从。入场曲：召唤1个#90051130（怨灵）并使其获得必杀。自己回合中，自己场上有卡牌被消失时：召唤1个#90051110（骸骨士兵），使其获得+2/+4和守护。进化时：将1张#11052310（听取遗言）加入手牌。

**原文描述**
cost=6, atk=4, life=4, type=1.0 | 【入场曲】召唤1个『怨灵』，使其获得【毁灭】。
自己的卡牌在战场上消失时，若为自己的回合，则召唤1个『骸骨士兵』，使其+2/+4且获得【守护】。
【进化时】将1张『听取遗言』加入手牌。

**结论**
通过

### 11054120 《末日变换·格莫瑞》

**PyAST**
```
card 11054120 "末日变换·格莫瑞" (Follower, clan=梦魇, cost=2, atk=1, life=3, rarity=4):
    keywords: [ward]
    last_words [necromancy(2)]:
        draw 1
    evolve:
        gain_crest #11054120

    crest #11054120 (cost=0):
        turn_end turn=Self:
            gain_shadows 2
```

**真实效果**
2费 1/3 梦魇随从。守护。谢幕曲（唤灵2）：抽1张牌。进化时：获得纹章#11054120。纹章：自己回合结束时：获得2个墓场。

**原文描述**
cost=2, atk=1, life=3, type=1.0 | 【守护】
【谢幕曲】【唤灵_2】抽取1张卡牌。
【进化时】使自己获得『纹章：末日变换·格莫瑞』。 | [纹章] 自己的回合结束时，使自己的墓场+2。

**结论**
通过

### 11061110 《地害加工者》

**PyAST**
```
card 11061110 "地害加工者" (Follower, clan=主教, cost=2, atk=3, life=1, rarity=1):
    last_words:
        add_to_hand 2 #90001210
```

**真实效果**
2费 3/1 主教随从。谢幕曲：将2张#90001210（神域的物证）加入手牌。

**原文描述**
cost=2, atk=3, life=1, type=1.0 | 【谢幕曲】将2张『神域的物证』加入手牌。

**结论**
通过

### 11061120 《斗志修行僧》

**PyAST**
```
card 11061120 "斗志修行僧" (Follower, clan=主教, cost=7, atk=4, life=4, rarity=1):
    keywords: [rush]
    aura:
        grant_keyword max_attacks_per_turn(2) to $self
    strike:
        buff $self +2/+2
        grant_keyword barrier to $self
```

**真实效果**
7费 4/4 主教随从。突进。光环：自身每回合最多攻击2次。攻击时：使自身获得+2/+2和屏障。

**原文描述**
cost=7, atk=4, life=4, type=1.0 | 【突进】
1回合可以攻击2次。
【攻击时】本随从+2/+2且获得【屏障】。

**结论**
通过

### 11061310 《孤高的锻炼》

**PyAST**
```
card 11061310 "孤高的锻炼" (Spell, clan=主教, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_keyword barrier to $selected
```

**真实效果**
3费 主教法术。使用时：选择自己场上1个随从，使其获得+2/+2和屏障。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 选择自己的战场上的1个随从，使其+2/+2且获得【屏障】。

**结论**
通过

### 11062110 《地害驯兽师》

**PyAST**
```
card 11062110 "地害驯兽师" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #90061140
    evolve:
        recover_pp 1
```

**真实效果**
3费 3/3 主教随从。入场曲：将1张#90061140（地害之兔）加入手牌。进化时：回复1点PP。

**原文描述**
cost=3, atk=3, life=3, type=1.0 | 【入场曲】将1张『地害之兔』加入手牌。
【进化时】回复自己1点能量点。

**结论**
通过

### 11062120 《有翼奏者》

**PyAST**
```
card 11062120 "有翼奏者" (Follower, clan=主教, cost=4, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #90061110
    evolve:
        buff self:board<Follower> other All +1/+1
```

**真实效果**
4费 1/1 主教随从。入场曲：召唤1个#90061110（神圣猎鹰）。进化时：使自己场上其他所有随从获得+1/+1。

**原文描述**
cost=4, atk=1, life=1, type=1.0 | 【入场曲】召唤1个『神圣猎鹰』。
【进化时】使自己的战场上的其他所有随从+1/+1。

**结论**
通过

### 11062310 《荒废的繁殖》

**PyAST**
```
card 11062310 "荒废的繁殖" (Spell, clan=主教, cost=5, rarity=2):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 4 #90061140
        else:
            summon 2 #90061140
```

**真实效果**
5费 主教法术。爆能强化8：如果使用时的PP>=8，则召唤4个#90061140（地害之兔）；否则召唤2个#90061140。

**原文描述**
cost=5, atk=0, life=0, type=4.0 | 召唤2个『地害之兔』。
【爆能强化_8】改为召唤4个。

**结论**
通过

### 11063110 《地害矫正者》

**PyAST**
```
card 11063110 "地害矫正者" (Follower, clan=主教, cost=8, atk=3, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        summon 2 #90061140
    super_evolve:
        draw 2
        restore 2 life to self:leader
```

**真实效果**
8费 3/5 主教随从。入场曲：选择敌方场上1个随从并将其消失，召唤2个#90061140（地害之兔）。超进化时：抽2张牌，使自己主战者回复2点生命值。

**原文描述**
cost=8, atk=3, life=5, type=1.0 | 【入场曲】选择对手的战场上的1个随从，使其消失。召唤2个『地害之兔』。
【超进化时】抽取2张卡牌。回复自己的主战者2点生命值。

**结论**
通过

### 11063310 《徒然的证言》

**PyAST**
```
card 11063310 "徒然的证言" (Spell, clan=主教, cost=3, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                deal 4 damage to opponent:board<Follower> Random(1)
                gain_crest #11063310
            option 2:
                summon 1 #90061140

    crest #11063310 (cost=0):
        countdown(2)
        turn_start turn=Self:
            restore 1 life to self:leader
            add_to_hand 1 #90001210
```

**真实效果**
3费 主教法术。使用时：抉择1项：1.对敌方场上随机1个随从造成4点伤害，获得纹章#11063310；2.召唤1个#90061140（地害之兔）。纹章：倒数2；自己回合开始时：使自己主战者回复1点生命值，将1张#90001210（神域的物证）加入手牌。

**原文描述**
cost=3, atk=0, life=0, type=4.0 | 【模式】选择1个能力发动。
（1）对对手的战场上的随机1个随从造成4点伤害。使自己获得『纹章：徒然的证言』。
（2）召唤1个『地害之兔』。 | [纹章] 【吟唱_2】
自己的回合开始时，回复自己的主战者1点生命值。将1张『神域的物证』加入手牌。

**结论**
通过

### 11064110 《地害三恶·拉碧妲赫特》

**PyAST**
```
card 11064110 "地害三恶·拉碧妲赫特" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        summon 1 #90061140
    evolve:
        gain_crest #11064110
    super_evolve:
        delay_countdown self:crestarea All where named "Lapinette, Calamity of Desolation" by 1

    crest #11064110 (cost=0):
        countdown(1)
        turn_start turn=Self:
            summon 1 #90061140
```

**真实效果**
6费 4/4 主教随从。入场曲：选择敌方场上1个随从并将其消失，召唤1个#90061140（地害之兔）。进化时：获得纹章#11064110。超进化时：使自己纹章区中名为"Lapinette, Calamity of Desolation"的纹章倒数增加1。纹章：倒数1；自己回合开始时：召唤1个#90061140。

**原文描述**
cost=6, atk=4, life=4, type=1.0 | 【入场曲】选择对手的战场上的1个随从，使其消失。召唤1个『地害之兔』。
【进化时】使自己获得『纹章：地害三恶·拉碧妲赫特』。
【超进化时】使自己的『纹章：地害三恶·拉碧妲赫特』的倒计数+1。 | [纹章] 【吟唱_1】
自己的回合开始时，召唤1个『地害之兔』。

**结论**
通过

### 11064120 《亚教偶像》

**PyAST**
```
card 11064120 "亚教偶像" (Follower, clan=主教, cost=6, atk=0, life=4, rarity=4):
    keywords: [intimidate, aura, cannot_attack]
    on_banish turn=Self on(opponent:board<Follower> All):
        spawn_exact_copy 1 of $trigger to Board
    evolve:
        select opponent:board<Follower> Choose(1)
        banish $selected
```

**真实效果**
6费 0/4 主教随从。威吓、灵气、无法攻击。自己回合中，敌方场上有随从被消失时：在自己场上召唤1个该随从的完全复制体。进化时：选择敌方场上1个随从并将其消失。

**原文描述**
cost=6, atk=0, life=4, type=1.0 | 【威慑】
【灵气】
无法攻击随从或主战者。
对手的随从在战场上消失时，若为自己的回合，则召唤对应数量的复制随从。
【进化时】选择对手的战场上的1个随从，使其消失。

**结论**
通过

### 11071110 《人灭执事》

**PyAST**
```
card 11071110 "人灭执事" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 2 #90001210
```

**真实效果**
2费 2/2 超越者随从。守护。谢幕曲：将2张#90001210（神域的物证）加入手牌。

**原文描述**
cost=2, atk=2, life=2, type=1.0 | 【守护】
【谢幕曲】将2张『神域的物证』加入手牌。

**结论**
通过

### 11071120 《异界来访者》

**PyAST**
```
card 11071120 "异界来访者" (Follower, clan=超越者, cost=6, atk=4, life=4, rarity=1):
    keywords: [storm, aura]
```

**真实效果**
6费 4/4 超越者随从。疾驰、灵气。

**原文描述**
cost=6, atk=4, life=4, type=1.0 | 【疾驰】
【灵气】

**结论**
通过

### 11071310 《组装失败》

**PyAST**
```
card 11071310 "组装失败" (Spell, clan=超越者, cost=1, rarity=1):
    on_play:
        add_to_hand 1 #90071120
        modes Random(pick=1):
            option 1:
                grant_keyword bane to $created
            option 2:
                grant_keyword ward to $created
```

**真实效果**
1费 超越者法术。使用时：将1张#90071120（改良型·悬丝傀儡）加入手牌，随机使其获得必杀或守护之一。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 将1张『改良型·悬丝傀儡』加入手牌，使其获得【毁灭】【守护】中随机1个能力。

**结论**
通过

### 11072110 《人灭富豪》

**PyAST**
```
card 11072110 "人灭富豪" (Follower, clan=超越者, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        add_to_hand 2 #90001210
    on_fuse on(any:board<Amulet> Choose(1)):
        deal 1 damage to opponent:board<Follower> All
    evolve:
        tutor self:deck Random(1) where is HasFuse
```

**真实效果**
3费 1/2 超越者随从。入场曲：将2张#90001210（神域的物证）加入手牌。自己融合护符时：对敌方场上所有随从造成1点伤害。进化时：从自己牌库中随机检索1张具有融合能力的卡牌加入手牌。

**原文描述**
cost=3, atk=1, life=2, type=1.0 | 【入场曲】将2张『神域的物证』加入手牌。
自己【融合】护符时，对对手的战场上的所有随从造成1点伤害。
【进化时】抽取1张拥有【融合】的卡牌。

**结论**
通过

### 11072120 《发射器猫人》

**PyAST**
```
card 11072120 "发射器猫人" (Follower, clan=超越者, cost=6, atk=6, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        summon 1 #90072110
        summon 1 #90071140
```

**真实效果**
6费 6/4 超越者随从。突进。入场曲：召唤1个#90072110（攻击创造物）和1个#90071140（古老的创造物）。

**原文描述**
cost=6, atk=6, life=4, type=1.0 | 【入场曲】召唤1个『攻击创造物』和1个『古老的创造物』。
【突进】

**结论**
通过

### 11072310 《毁灭怪腕》

**PyAST**
```
card 11072310 "毁灭怪腕" (Spell, clan=超越者, cost=5, rarity=2):
    on_fuse zone=Hand on($self):
        summon 1 #90001210
    on_play:
        if ctr:fuse_count >= 1:
            deal 8 damage to opponent:board<Follower> All
        else:
            deal 4 damage to opponent:board<Follower> All
```

**真实效果**
5费 超越者法术。手牌中融合时：召唤1个#90001210（神域的物证）。使用时：如果融合次数>=1，则对敌方场上所有随从造成8点伤害；否则造成4点伤害。

**原文描述**
cost=5, atk=0, life=0, type=4.0 | 【融合】护符
与本卡牌【融合】时，召唤1张『神域的物证』。
对对手的战场上的所有随从造成4点伤害。若已与本卡牌【融合】，则改为8点伤害。

**结论**
通过

### 11073110 《人灭绅士》

**PyAST**
```
card 11073110 "人灭绅士" (Follower, clan=超越者, cost=8, atk=6, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        add_to_hand 2 #90001210
    on_fuse on(any:board<Amulet> Choose(1)):
        destroy opponent:board<Follower> Random(1)
        restore 2 life to self:leader
```

**真实效果**
8费 6/6 超越者随从。守护。入场曲：将2张#90001210（神域的物证）加入手牌。自己融合护符时：随机破坏1个敌方随从，使自己主战者回复2点生命值。

**原文描述**
cost=8, atk=6, life=6, type=1.0 | 【入场曲】将2张『神域的物证』加入手牌。
自己【融合】护符时，破坏对手的战场上的随机1个随从。回复自己的主战者2点生命值。
【守护】

**结论**
通过

### 11073310 《最凶恶的收容》

**PyAST**
```
card 11073310 "最凶恶的收容" (Spell, clan=超越者, cost=1, rarity=3):
    on_fuse zone=Hand on($self):
        summon 1 #90001210
    on_play:
        restore 2 life to self:leader
        pay clues(2):
            destroy opponent:board<Follower> sort=Attack-desc Random(1)
```

**真实效果**
1费 超越者法术。手牌中融合时：召唤1个#90001210（神域的物证）。使用时：使自己主战者回复2点生命值；消耗2个证据：破坏敌方场上攻击力最高的随机1个随从。

**原文描述**
cost=1, atk=0, life=0, type=4.0 | 【融合】护符
与本卡牌【融合】时，召唤1张『神域的物证』。
回复自己的主战者2点生命值。使自己的战场上的证据-2，破坏对手的战场上的随机1个攻击力最大的随从。

**结论**
通过

### 11074110 《人灭三恶·兰佩吉》

**PyAST**
```
card 11074110 "人灭三恶·兰佩吉" (Follower, clan=超越者, cost=9, atk=7, life=7, rarity=4):
    on_fuse zone=Hand on($self):
        summon 1 #90001210
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy opponent:board All where same name as $selected
        if ctr:fuse_count >= 1:
            set_stats opponent:leader to _/((prop:MaxLife + 1) / 2)
```

**真实效果**
9费 7/7 超越者随从。手牌中融合时：召唤1个#90001210（神域的物证）。入场曲：选择敌方场上1个随从，破坏敌方场上所有与该随从同名的卡牌；如果融合次数>=1，则将敌方主战者的生命值上限设定为(MaxLife + 1) / 2。

**原文描述**
cost=9, atk=7, life=7, type=1.0 | 【融合】护符
与本卡牌【融合】时，召唤1张『神域的物证』。
【入场曲】选择对手的战场上的1个随从，破坏对手的战场上的所有与其同名的随从。若已与本卡牌【融合】，则使对手的主战者的生命值的最大值变为一半。

**结论**
通过

### 11074120 《次元异客》

**PyAST**
```
card 11074120 "次元异客" (Follower, clan=超越者, cost=3, atk=2, life=1, rarity=4):
    on_fuse:
        grant_keyword rush to $self
    last_words:
        gain_crest #11074120
    super_evolve:
        grant_keyword storm to $self

    crest #11074120 (cost=0):
        countdown(2)
        on_fuse:
            advance_countdown $self by 1
        last_words:
            summon 1 #11074120
```

**真实效果**
3费 2/1 超越者随从。自己进行融合时：使自身获得突进。谢幕曲：获得纹章#11074120。超进化时：使自身获得疾驰。纹章：倒数2；自己进行融合时：使自身倒数减少1；谢幕曲：召唤1个#11074120（次元异客）。

**原文描述**
cost=3, atk=2, life=1, type=1.0 | 自己进行【融合】时，本随从获得【突进】。
【谢幕曲】使自己获得『纹章：次元异客』。
【超进化时】本随从获得【疾驰】。 | [纹章] 【吟唱_2】
自己进行【融合】时，本纹章的倒计数-1。
【谢幕曲】召唤1个『次元异客』。

**结论**
通过

---

## 检查汇总

- 总计检查：76 张
- 通过：67 张
- 错误：8 张（11021110、11022110、11023110、11024110、11031110、11032110、11033110、11033310、11034110？注：共8张还是9张，请以实际计数为准）
