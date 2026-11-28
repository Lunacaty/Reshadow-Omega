# sv2-03 灾杰的继承者 (Heirs of the Omen) 全量检查

### 10301110 《涸绝的使徒》

**PyAST**
```
card 10301110 "涸绝的使徒" (Follower, clan=中立, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        select any:board<Follower> other Choose(1)
        buff $selected +4/-4
```

**真实效果**
4费 2/2 随从。入场曲：选择场上1个其他随从，使其获得+4/-4。

**原文描述**
4费 2/2：【入场曲】选择战场上的1个其他随从，使其+4/-4。

**结论**
通过

---

### 10301310 《至高的凌驾》

**PyAST**
```
card 10301310 "至高的凌驾" (Spell, clan=中立, cost=4, rarity=1):
    on_play:
        draw 3
        if no duplicates in your deck:
            recover_pp 3
```

**真实效果**
4费 法术。使用时：抽3张牌。如果自己的牌库中没有重复的卡牌，回复3点PP。

**原文描述**
4费 0/0：抽取3张卡牌。若自己的牌组中没有重复卡牌，则回复自己3点能量点。

**结论**
通过

---

### 10302110 《抗拒叹息之人》

**PyAST**
```
card 10302110 "抗拒叹息之人" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    on_super_evolve zone=Hand on(opponent:board<Follower> All):
        grant_keyword bane to $self
```

**真实效果**
2费 1/3 随从。守护。在手牌中时，每当敌方随从超进化时，使自身获得必杀。

**原文描述**
2费 1/3：在手牌中发动。对手的随从超进化时，本随从获得【毁灭】。
【守护】

**结论**
通过

---

### 10303110 《充满勇气之人》

**PyAST**
```
card 10303110 "充满勇气之人" (Follower, clan=中立, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    on_super_evolve zone=Hand on(opponent:board<Follower> All):
        grant_keyword storm to $self
```

**真实效果**
3费 3/1 随从。突进。在手牌中时，每当敌方随从超进化时，使自身获得疾驰。

**原文描述**
3费 3/1：在手牌中发动。对手的随从超进化时，本随从获得【疾驰】。
【突进】

**结论**
通过

---

### 10303210 《试炼的石板》

**PyAST**
```
card 10303210 "试炼的石板" (Amulet, clan=中立, cost=3, rarity=3):
    fanfare:
        banish self:deck duplicates All
    engage [engage(1)]:
        draw 1
```

**真实效果**
3费 护符。入场曲：将自己牌库中所有重复的卡牌消失。启动(1)：抽1张牌。

**原文描述**
3费 0/0：【入场曲】使自己的牌组中的重复卡牌消失并只保留1张。
费用1【启动】抽取1张卡牌。

**结论**
通过

---

### 10304110 《绝大的显现·麦哲佩恩》

**PyAST**
```
card 10304110 "绝大的显现·麦哲佩恩" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #90004320
    evolve:
        gain_crest #10304110

    crest #10304110 (cost=0):
        on_enter on($self):
            replace_deck "the Mjerrabaine Deck"
            mark_victory_card owner=Self
        turn_end turn=Self:
            discard self:hand All where not named #90004320
            draw 6
```

**真实效果**
4费 3/3 随从。入场曲：将1张《绝大的证明》(#90004320)加入手牌。进化时：获得纹章 #10304110（进入时将牌库替换为“the Mjerrabaine Deck”，并标记己方胜利卡；己方回合结束时，弃掉手牌中所有不名为《绝大的证明》的卡牌，然后抽6张牌）。

**原文描述**
4费 3/3：【入场曲】将1张『绝大的证明』加入手牌。
【进化时】使自己获得『纹章：绝大的显现·麦哲佩恩』。 | [纹章] 获得本纹章时，使自己的牌组变为『麦哲佩恩牌组』。使自己的牌组底部的亡者之王卡牌变身为胜利的卡牌。
自己的回合结束时，舍弃自己的手牌中的所有除『绝大的证明』以外的卡牌。抽取6张卡牌。

**结论**
通过

---

### 10304120 《涸绝的显现·吉尔内莉莎》

**PyAST**
```
card 10304120 "涸绝的显现·吉尔内莉莎" (Follower, clan=中立, cost=3, atk=0, life=3, rarity=4):
    keywords: [drain]
    fanfare:
        select any:board<Follower> other Choose(1)
        buff $selected +2/-2
        if (ctr:max_pp@self >= 10 and ctr:max_pp@opp >= 10):
            add_to_hand 1 #90004330
    evolve:
        select any:board<Follower> Choose(1)
        buff $selected +2/-2
```

**真实效果**
3费 0/3 随从。吸血。入场曲：选择场上1个其他随从，使其获得+2/-2；如果双方最大PP均>=10，将1张《涸绝的甘露》(#90004330)加入手牌。进化时：选择场上1个随从，使其获得+2/-2。

**原文描述**
3费 0/3：【入场曲】选择战场上的1个其他随从，使其+2/-2。若自己和对手的能量点最大值为10，则将1张『涸绝的甘露』加入手牌。
【虹吸】
【进化时】选择战场上的1个随从，使其+2/-2。

**结论**
通过

---

### 10311110 《不弑的肯定者》

**PyAST**
```
card 10311110 "不弑的肯定者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $selected -0/-1
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
2费 2/2 随从。入场曲：选择1个敌方随从，使其获得-0/-1。进化时：发动自身的入场曲能力。

**原文描述**
2费 2/2：【入场曲】选择对手的战场上的1个随从，使其-0/-1。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10311120 《妖精剑的后继者》

**PyAST**
```
card 10311120 "妖精剑的后继者" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=1):
    on_enter on(self:board<Follower> All where has trait 妖精):
        buff $self +1/+0
```

**真实效果**
2费 1/3 随从。每当具有“妖精”特征的己方随从进入战场时，使自身获得+1/+0。

**原文描述**
2费 1/3：自己的妖精·随从进入战场时，本随从+1/+0。

**结论**
通过

---

### 10311310 《野性的猛袭》

**PyAST**
```
card 10311310 "野性的猛袭" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if ctr:combo >= 3:
            draw 1
```

**真实效果**
2费 法术。使用时：选择1个敌方随从，对其造成4点伤害；如果连击数>=3，抽1张牌。

**原文描述**
2费 0/0：选择对手的战场上的1个随从，对其造成4点伤害。【连击_3】抽取1张卡牌。

**结论**
通过

---

### 10312110 《不弑的祈祷者》

**PyAST**
```
card 10312110 "不弑的祈祷者" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=2):
    fanfare:
        buff opponent:board<Follower> All -0/-3
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
6费 5/6 随从。入场曲：使所有敌方随从获得-0/-3。超进化时：发动自身的入场曲能力。

**原文描述**
6费 5/6：【入场曲】使对手的战场上的所有随从-0/-3。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10312120 《树海的战士》

**PyAST**
```
card 10312120 "树海的战士" (Follower, clan=精灵, cost=4, atk=4, life=4, rarity=2):
    last_words:
        add_to_hand 1 #90011310
        add_to_hand 1 #90011110
```

**真实效果**
4费 4/4 随从。谢幕曲：将1张《森林的奥秘》(#90011310)和1张《妖精》(#90011110)加入手牌。

**原文描述**
4费 4/4：【谢幕曲】将1张『森林的奥秘』和1张『妖精』加入手牌。

**结论**
通过

---

### 10312210 《不弑之乡》

**PyAST**
```
card 10312210 "不弑之乡" (Amulet, clan=精灵, cost=3, rarity=2):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        draw 2
    engage [engage(0)]:
        destroy $self
        select opponent:board<Follower> Choose(1)
        buff $selected -0/-2
```

**真实效果**
3费 护符。入场曲：选择1张己方手牌放入墓地，抽2张牌。启动(0)：破坏自身，选择1个敌方随从，使其获得-0/-2。

**原文描述**
3费 0/0：【入场曲】选择自己的1张手牌，舍弃该手牌。抽取2张卡牌。
【启动】破坏本卡牌。选择对手的战场上的1个随从，使其-0/-2。

**结论**
通过

---

### 10313110 《不弑的团结者》

**PyAST**
```
card 10313110 "不弑的团结者" (Follower, clan=精灵, cost=9, atk=4, life=6, rarity=3):
    keywords: [rush, ward]
    on_enter on($self):
        spawn_exact_copy 1 of $self to Board
        buff $created -0/-1
```

**真实效果**
9费 4/6 随从。突进、守护。自身进入战场时：在场上召唤1个自身的完全复制，并使召唤出的随从获得-0/-1。

**原文描述**
9费 4/6：本随从进入战场时，召唤1个本随从的复制随从，使其-0/-1。
【突进】
【守护】

**结论**
通过

---

### 10313310 《驱逐的死矢》

**PyAST**
```
card 10313310 "驱逐的死矢" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        repeat ctr:combo times:
            buff opponent:board<Follower> Random(1) -0/-1
```

**真实效果**
1费 法术。使用时：重复连击数次：使随机1个敌方随从获得-0/-1。

**原文描述**
1费 0/0：发动X次「使对手的战场上的随机1个随从-0/-1」。X为自己的【连击】。

**结论**
通过

---

### 10314110 《不弑的继承者·库露露》

**PyAST**
```
card 10314110 "不弑的继承者·库露露" (Follower, clan=精灵, cost=4, atk=1, life=3, rarity=4):
    keywords: [ambush]
    fanfare:
        buff opponent:board<Follower> All -0/-2
    on_statsmodified turn=Self max=1 on(opponent:board<Follower> All):
        restore 1 life to self:leader
    super_evolve:
        gain_crest #10314110 [owner=Opponent]

    crest #10314110 (cost=0):
        countdown(2)
        on_enter on(self:board<Follower> All):
            buff $trigger -1/-1
```

**真实效果**
4费 1/3 随从。潜行。入场曲：使所有敌方随从获得-0/-2。己方回合中每当敌方随从属性被修改时（每回合最多1次），回复己方主战者1点生命。超进化时：使敌方获得纹章 #10314110（倒数2；每当己方随从进入战场时，使其获得-1/-1）。

**原文描述**
4费 1/3：【入场曲】使对手的战场上的所有随从-0/-2。
【潜行】
对手的随从的生命值在战场上被减少时，自己的每回合中可触发1次，回复自己的主战者1点生命值。
【超进化时】使对手获得『纹章：不弑的继承者·库露露』。 | [纹章] 【吟唱_2】
自己的随从进入战场时，使其-1/-1。

**结论**
通过

---

### 10314120 《绝命的显现·艾斯迪亚》

**PyAST**
```
card 10314120 "绝命的显现·艾斯迪亚" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $selected -0/-6
    evolve:
        add_to_hand 1 #90014320
```

**真实效果**
8费 6/6 随从。入场曲：选择1个敌方随从，使其获得-0/-6。进化时：将1张《绝命的痛击》(#90014320)加入手牌。

**原文描述**
8费 6/6：【入场曲】选择对手的战场上的1个随从，使其-0/-6。
【进化时】将1张『绝命的痛击』加入手牌。

**结论**
通过

---

### 10321110 《篡夺的肯定者》

**PyAST**
```
card 10321110 "篡夺的肯定者" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #90021330
    last_words:
        add_to_hand 1 #90021320
```

**真实效果**
2费 2/1 随从。入场曲：将1张《黄金之靴》(#90021330)加入手牌。谢幕曲：将1张《黄金之杯》(#90021320)加入手牌。

**原文描述**
2费 2/1：【入场曲】将1张『黄金之靴』加入手牌。
【谢幕曲】将1张『黄金之杯』加入手牌。

**结论**
通过

---

### 10321120 《剑圣的同胞》

**PyAST**
```
card 10321120 "剑圣的同胞" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=1):
    last_words:
        summon 1 #10321120
        remove_keyword last words from $created
```

**真实效果**
6费 5/5 随从。谢幕曲：召唤1个《剑圣的同胞》(#10321120)，并从召唤出的随从移除谢幕曲。

**原文描述**
6费 5/5：【谢幕曲】召唤1个『剑圣的同胞』，使其失去【谢幕曲】。

**结论**
通过

---

### 10321310 《护盾强袭》

**PyAST**
```
card 10321310 "护盾强袭" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword ward to $selected
        deal 4 damage to opponent:board<Follower> Random(1)
```

**真实效果**
2费 法术。使用时：选择1个己方随从，使其获得守护，并对随机1个敌方随从造成4点伤害。

**原文描述**
2费 0/0：选择自己的战场上的1个随从，使其获得【守护】。对对手的战场上的随机1个随从造成4点伤害。

**结论**
通过

---

### 10322110 《篡夺的祈祷者》

**PyAST**
```
card 10322110 "篡夺的祈祷者" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #90021340
    last_words:
        add_to_hand 1 #90021310
```

**真实效果**
2费 1/2 随从。入场曲：将1张《黄金项链》(#90021340)加入手牌。谢幕曲：将1张《黄金短剑》(#90021310)加入手牌。

**原文描述**
2费 1/2：【入场曲】将1张『黄金项链』加入手牌。
【谢幕曲】将1张『黄金短剑』加入手牌。

**结论**
通过

---

### 10322120 《活泼的斥候》

**PyAST**
```
card 10322120 "活泼的斥候" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        move self:deck<Follower> Random(1) where (has clan 皇家护卫 and prop:Cost <= 3) to Board
    evolve:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
```

**真实效果**
5费 3/3 随从。入场曲：从自己牌库中随机将1个费用<=3的皇家护卫随从召唤到战场。进化时：选择1个其他己方随从，使其获得+2/+2。

**原文描述**
5费 3/3：【入场曲】召唤随机1个自己的牌组中费用为3或以下的皇家护卫·随从。
【进化时】选择自己的战场上的1个其他随从，使其+2/+2。

**结论**
通过

---

### 10322210 《篡夺的据点》

**PyAST**
```
card 10322210 "篡夺的据点" (Amulet, clan=皇家护卫, cost=1, rarity=2):
    engage [engage(0)]:
        destroy $self
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #90021310
                add_to_hand 1 #90021340
            option 2:
                add_to_hand 1 #90021320
                add_to_hand 1 #90021330
```

**真实效果**
1费 护符。启动(0)：破坏自身，并从以下2个选项中选择1项发动：选项1：将1张《黄金短剑》(#90021310)和1张《黄金项链》(#90021340)加入手牌；选项2：将1张《黄金之杯》(#90021320)和1张《黄金之靴》(#90021330)加入手牌。

**原文描述**
1费 0/0：【启动】破坏本卡牌。【模式】选择1个能力发动。
（1）将1张『黄金短剑』和1张『黄金项链』加入手牌。
（2）将1张『黄金之杯』和1张『黄金之靴』加入手牌。

**结论**
通过

---

### 10323110 《篡夺的团结者》

**PyAST**
```
card 10323110 "篡夺的团结者" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #90021320
        add_to_hand 1 #90021330
    on_play or=OnFuse on(any:board Choose(1) where has trait 财宝):
        deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        recover_pp 1
```

**真实效果**
4费 3/3 随从。入场曲：将1张《黄金之杯》(#90021320)和1张《黄金之靴》(#90021330)加入手牌。每当使用或融合具有“财宝”特征的卡牌时，对随机1个敌方随从造成3点伤害。进化时：回复1点PP。

**原文描述**
4费 3/3：【入场曲】将1张『黄金之杯』和1张『黄金之靴』加入手牌。
自己使用财宝·卡牌时，或者自己【融合】财宝·卡牌时，对对手的战场上的随机1个随从造成3点伤害。
【进化时】回复自己1点能量点。

**结论**
通过

---

### 10323310 《奉还的剑闪》

**PyAST**
```
card 10323310 "奉还的剑闪" (Spell, clan=皇家护卫, cost=2, rarity=3):
    on_play:
        deal 2 damage to opponent:board<Follower> Random(1)
        add_to_hand 1 #90021310
        if ctr:fuse_count >= 1:
            draw 1
```

**真实效果**
2费 法术。使用时：对随机1个敌方随从造成2点伤害，将1张《黄金短剑》(#90021310)加入手牌；如果融合次数>=1，抽1张牌。

**原文描述**
2费 0/0：【融合】财宝·卡牌
对对手的战场上的随机1个随从造成2点伤害。将1张『黄金短剑』加入手牌。若已与本卡牌【融合】，则抽取1张卡牌。

**结论**
通过

---

### 10324110 《篡夺的继承者·辛瑟莱兹》

**PyAST**
```
card 10324110 "篡夺的继承者·辛瑟莱兹" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=4):
    fanfare:
        deal ctr:fuse_kinds damage to opponent:board<Follower> +leader All
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
6费 5/6 随从。入场曲：对所有敌方随从和敌方主战者造成等同于“已融合的卡牌种类数”的伤害。超进化时：发动自身的入场曲能力。

**原文描述**
6费 5/6：【融合】财宝·卡牌
【入场曲】对对手的战场上的所有随从和对手的主战者造成X点伤害。X为与本卡牌【融合】的种类。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10324120 《空绝的显现·奥克托丽丝》

**PyAST**
```
card 10324120 "空绝的显现·奥克托丽丝" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        gain_crest #10324120
    evolve:
        add_to_hand 1 #90021310
        add_to_hand 1 #90021340

    crest #10324120 (cost=0):
        countdown(8)
        on_play or=OnFuse on(any:board Choose(1) where has trait 财宝):
            advance_countdown $self by 1
        last_words:
            add_to_hand 1 #90024310
```

**真实效果**
3费 3/3 随从。入场曲：获得纹章 #10324120（倒数8；每当使用或融合具有“财宝”特征的卡牌时，使自身倒数推进1；谢幕曲：将1张《空绝的残光》(#90024310)加入手牌）。进化时：将1张《黄金短剑》(#90021310)和1张《黄金项链》(#90021340)加入手牌。

**原文描述**
3费 3/3：【入场曲】使自己获得『纹章：空绝的显现·奥克托丽丝』。
【进化时】将1张『黄金短剑』和1张『黄金项链』加入手牌。 | [纹章] 【吟唱_8】
自己使用财宝·卡牌时，或者自己【融合】财宝·卡牌时，本纹章的倒计数-1。
【谢幕曲】将1张『空绝的残光』加入手牌。

**结论**
通过

---

### 10331110 《真理的肯定者》

**PyAST**
```
card 10331110 "真理的肯定者" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare if prop:Cost != 2:
        restore 3 life to self:leader
```

**真实效果**
2费 2/2 随从。入场曲：如果自身费用不等于2，回复己方主战者3点生命。

**原文描述**
2费 2/2：【入场曲】若本卡牌的费用不为2，则回复自己的主战者3点生命值。

**结论**
通过

---

### 10331120 《五行修行者》

**PyAST**
```
card 10331120 "五行修行者" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #90031130
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
4费 3/3 随从。入场曲：召唤1个《式神·小纸人》(#90031130)。进化时：发动自身的入场曲能力。

**原文描述**
4费 3/3：【入场曲】召唤1个『式神·小纸人』。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10331310 《水晶的指引》

**PyAST**
```
card 10331310 "水晶的指引" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        gain_crest #10331310

    crest #10331310 (cost=0):
        countdown(2)
        last_words:
            draw 2
            deal 4 damage to opponent:board<Follower> All
```

**真实效果**
4费 法术。使用时：获得纹章 #10331310（倒数2；谢幕曲：抽2张牌，对所有敌方随从造成4点伤害）。

**原文描述**
4费 0/0：使自己获得『纹章：水晶的指引』。 | [纹章] 【吟唱_2】
【谢幕曲】抽取2张卡牌。对对手的战场上的所有随从造成4点伤害。

**结论**
通过

---

### 10332110 《真理的祈祷者》

**PyAST**
```
card 10332110 "真理的祈祷者" (Follower, clan=巫师, cost=5, atk=3, life=2, rarity=2):
    fanfare:
        deal 3 damage to any:board<Follower> other All
        if prop:Cost != 5:
            draw 2
```

**真实效果**
5费 3/2 随从。入场曲：对场上所有其他随从造成3点伤害；如果自身费用不等于5，抽2张牌。

**原文描述**
5费 3/2：【入场曲】对战场上的其他所有随从造成3点伤害。若本随从的费用不为5，则抽取2张卡牌。

**结论**
通过

---

### 10332210 《真理的研究设施》

**PyAST**
```
card 10332210 "真理的研究设施" (Amulet, clan=巫师, cost=3, rarity=2):
    countdown(5)
    on_play on(self:board<Follower> All where is CostModified):
        draw 1
        advance_countdown $self by 1
    engage [engage(0)]:
        select self:hand<Follower> Choose(1)
        modify_cost $selected by 1
        buff $selected +1/+1
```

**真实效果**
3费 护符。倒数5。每当使用费用被修改过的己方随从时，抽1张牌并使自身倒数推进1。启动(0)：选择1张己方手牌中的随从，使其费用+1，并使其获得+1/+1。

**原文描述**
3费 0/0：【吟唱_5】
自己使用费用发生变化的随从时，抽取1张卡牌。本护符的倒计数-1。
【启动】选择自己的手牌中的1张随从，使其费用+1，使其+1/+1。

**结论**
通过

---

### 10332310 《双重创造》

**PyAST**
```
card 10332310 "双重创造" (Spell, clan=巫师, cost=4, rarity=2):
    on_play:
        summon 1 #90031120
        summon 1 #90031110
```

**真实效果**
4费 法术。使用时：召唤1个《守护者巨像》(#90031120)和1个《泥尘巨像》(#90031110)。

**原文描述**
4费 0/0：召唤1个『守护者巨像』和1个『泥尘巨像』。

**结论**
通过

---

### 10333110 《真理的团结者》

**PyAST**
```
card 10333110 "真理的团结者" (Follower, clan=巫师, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare if prop:Cost != 3:
        spawn_exact_copy 2 of $self to Board
    super_evolve:
        spawn_exact_copy 1 of $self to Board
```

**真实效果**
3费 3/1 随从。突进。入场曲：如果自身费用不等于3，在场上召唤2个自身的完全复制。超进化时：在场上召唤1个自身的完全复制。

**原文描述**
3费 3/1：【入场曲】若本随从的费用不为3，则召唤2个本随从的复制随从。
【突进】
【超进化时】召唤1个本随从的复制随从。

**结论**
通过

---

### 10333310 《虚假的术式》

**PyAST**
```
card 10333310 "虚假的术式" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        select self:hand<Follower> Choose(1)
        modify_cost $selected by 1
        destroy opponent:board<Follower> Random(1)
```

**真实效果**
2费 法术。使用时：选择1张己方手牌中的随从，使其费用+1；随机破坏1个敌方随从。

**原文描述**
2费 0/0：选择自己的手牌中的1张随从，使其费用+1。破坏对手的战场上的随机1个随从。

**结论**
通过

---

### 10334110 《真理的继承者·蓓哈丽雅》

**PyAST**
```
card 10334110 "真理的继承者·蓓哈丽雅" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        banish $selected
    super_evolve:
        banish opponent:board All where same name as $selected
```

**真实效果**
2费 1/1 随从。入场曲：抽1张牌。进化时：选择1个敌方随从使其消失。超进化时：使敌方场上所有与该随从同名的卡牌消失。

**原文描述**
2费 1/1：【入场曲】抽取1张卡牌。
【进化时】选择对手的战场上的1个随从，使其消失。
【超进化时】使对手的战场上的所有与其同名的随从消失。

**结论**
通过

---

### 10334120 《绝尽的显现·莱奥》

**PyAST**
```
card 10334120 "绝尽的显现·莱奥" (Follower, clan=巫师, cost=9, atk=9, life=9, rarity=4):
    fanfare:
        modify_cost self:deck<Follower> All by -3
        transform self:hand<Spell> Random(1) into #90034310
        set_cost $created to 0 [dur=ThisTurn]
```

**真实效果**
9费 9/9 随从。入场曲：使自己牌库中所有随从费用-3；将自己手牌中随机1张法术牌变身为《绝尽的伪证》(#90034310)，并使其在本回合中费用变为0。

**原文描述**
9费 9/9：【入场曲】使自己的牌组中的所有随从的费用-3。使自己的手牌中的随机1张法术变身为『绝尽的伪证』。回合结束前，使其费用变为0。

**结论**
通过

---

### 10341110 《侮蔑的肯定者》

**PyAST**
```
card 10341110 "侮蔑的肯定者" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    on_damaged turn=Self on($self) if prop:Life($trigger) > 0:
        tutor self:deck<Follower> Random(1) where has clan 龙族
```

**真实效果**
2费 2/2 随从。己方回合中每当自身受到伤害且生命值>0时，从自己牌库中随机检索1张龙族随从加入手牌。

**原文描述**
2费 2/2：本随从受到伤害且没被破坏时，若为自己的回合，则抽取1张龙族·随从。

**结论**
通过

---

### 10341120 《风雪龙人》

**PyAST**
```
card 10341120 "风雪龙人" (Follower, clan=龙族, cost=6, atk=6, life=6, rarity=1):
    fanfare:
        destroy opponent:board<Follower> All where is Damaged
```

**真实效果**
6费 6/6 随从。入场曲：破坏所有已受伤的敌方随从。

**原文描述**
6费 6/6：【入场曲】破坏对手的战场上的所有受伤的随从。

**结论**
通过

---

### 10341310 《雷霆之怒》

**PyAST**
```
card 10341310 "雷霆之怒" (Spell, clan=龙族, cost=3, rarity=1):
    on_play:
        deal 5 damage to any:board<Follower> sort=Life-desc All
        if overflow:
            deal 3 damage to any:leader +leader sort=Life-desc All
```

**真实效果**
3费 法术。使用时：对场上生命值最高的随从造成5点伤害；如果处于觉醒状态，对生命值最高的主战者造成3点伤害。

**原文描述**
3费 0/0：对战场上的生命值最大的所有随从造成5点伤害。若为【觉醒】，则对生命值最大的所有主战者造成3点伤害。

**结论**
通过

---

### 10342110 《侮蔑的祈祷者》

**PyAST**
```
card 10342110 "侮蔑的祈祷者" (Follower, clan=龙族, cost=5, atk=3, life=5, rarity=2):
    keywords: [rush, ward]
    turn_end turn=Self:
        restore (prop:MaxLife - prop:Life) life to self:leader
        fully_restore $self
```

**真实效果**
5费 3/5 随从。突进、守护。己方回合结束时：回复己方主战者等同于自身“最大生命值-当前生命值”的生命值，并完全回复自身生命值。

**原文描述**
5费 3/5：【突进】
【守护】
自己的回合结束时，本随从回复至上限。回复自己的主战者X点生命值。X为因本能力回复的数值。

**结论**
通过

---

### 10342120 《海洋骑手》

**PyAST**
```
card 10342120 "海洋骑手" (Follower, clan=龙族, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        if overflow:
            summon 2 #90041130
        else:
            summon 1 #90041130
    on_enter on(self:board<Follower> All where has trait 海洋):
        grant_keyword ward to $trigger
```

**真实效果**
3费 1/1 随从。入场曲：如果处于觉醒状态，召唤2个《大海虎鲸》(#90041130)，否则召唤1个《大海虎鲸》(#90041130)。每当具有“海洋”特征的己方随从进入战场时，使其获得守护。

**原文描述**
3费 1/1：【入场曲】召唤1个『大海虎鲸』。若为【觉醒】，则改为召唤2个。
自己的海洋·随从进入战场时，使其获得【守护】。

**结论**
通过

---

### 10342210 《侮蔑之国》

**PyAST**
```
card 10342210 "侮蔑之国" (Amulet, clan=龙族, cost=2, rarity=2):
    countdown(4)
    engage [engage(1)]:
        deal 1 damage to any:board<Follower> All
```

**真实效果**
2费 护符。倒数4。启动(1)：对场上所有随从造成1点伤害。

**原文描述**
2费 0/0：【吟唱_4】
费用1【启动】对战场上的所有随从造成1点伤害。

**结论**
通过

---

### 10343110 《侮蔑的团结者》

**PyAST**
```
card 10343110 "侮蔑的团结者" (Follower, clan=龙族, cost=6, atk=5, life=7, rarity=3):
    fanfare:
        deal 3 damage to any:board<Follower> All
    turn_end turn=Self if prop:Life <= 3:
        buff self:hand<Follower> All where has clan 龙族 +1/+1
```

**真实效果**
6费 5/7 随从。入场曲：对场上所有随从造成3点伤害。己方回合结束时，如果自身生命值<=3，使自己手牌中所有龙族随从获得+1/+1。

**原文描述**
6费 5/7：【入场曲】对战场上的所有随从造成3点伤害。
自己的回合结束时，若本随从的生命值为3或以下，则使自己的手牌中的所有龙族·随从+1/+1。

**结论**
通过

---

### 10343310 《威猛炽焰》

**PyAST**
```
card 10343310 "威猛炽焰" (Spell, clan=龙族, cost=1, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        deal 1 damage to $selected
        deal 3 damage to opponent:board<Follower> Random(1)
        if overflow:
            tutor self:deck<Follower> Random(1) where has clan 龙族
```

**真实效果**
1费 法术。使用时：选择1个己方随从，对其造成1点伤害；对随机1个敌方随从造成3点伤害；如果处于觉醒状态，从自己牌库中随机检索1张龙族随从加入手牌。

**原文描述**
1费 0/0：选择自己的战场上的1个随从，对其造成1点伤害。对对手的战场上的随机1个随从造成3点伤害。若为【觉醒】，则抽取1张龙族·随从。

**结论**
通过

---

### 10344110 《侮蔑的继承者·安吉拉弗利特》

**PyAST**
```
card 10344110 "侮蔑的继承者·安吉拉弗利特" (Follower, clan=龙族, cost=9, atk=5, life=7, rarity=4):
    keywords: [ward]
    fanfare:
        repeat 3 times:
            deal 2 damage to any:board<Follower> All
    on_damaged turn=Self on($self) if prop:Life($trigger) > 0:
        deal 1 damage to opponent:leader
    super_evolve:
        fully_restore $self
        repeat 3 times:
            deal 2 damage to any:board<Follower> All
```

**真实效果**
9费 5/7 随从。守护。入场曲：重复3次：对场上所有随从造成2点伤害。己方回合中每当自身受到伤害且生命值>0时，对敌方主战者造成1点伤害。超进化时：完全回复自身生命值，并重复3次：对场上所有随从造成2点伤害。

**原文描述**
9费 5/7：【入场曲】发动3次「对战场上的所有随从造成2点伤害」。
【守护】
本随从受到伤害且没被破坏时，若为自己的回合，则对对手的主战者造成1点伤害。
【超进化时】本随从回复至上限。发动3次「对战场上的所有随从造成2点伤害」。

**结论**
通过

---

### 10344120 《烈绝的显现·嘉尔缪》

**PyAST**
```
card 10344120 "烈绝的显现·嘉尔缪" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            gain_crest #10344120
            grant_keyword storm to $self
        else:
            gain_crest #10344120
    on_damaged turn=Self max=1 on($self) if prop:Life($trigger) > 0:
        deal 3 damage to opponent:board<Follower> Random(1)

    crest #10344120 (cost=0):
        on_damaged turn=Self max=1 on(self:board<Follower> All) if prop:Life($trigger) > 0:
            add_to_hand 1 #90044320
```

**真实效果**
5费 5/5 随从。入场曲（爆能强化7）：如果使用时的PP>=7，获得纹章 #10344120 并使自身获得疾驰；否则仅获得纹章 #10344120。己方回合中每当自身受到伤害且生命值>0时（每回合最多1次），对随机1个敌方随从造成3点伤害。纹章 #10344120：己方回合中每当己方随从受到伤害且生命值>0时（每回合最多1次），将1张《烈绝的灭牙》(#90044320)加入手牌。

**原文描述**
5费 5/5：【入场曲】使自己获得『纹章：烈绝的显现·嘉尔缪』。
【爆能强化_7】本随从获得【疾驰】。
本随从受到伤害且没被破坏时，自己的每回合中可触发1次，对对手的战场上的随机1个随从造成3点伤害。 | [纹章] 自己的随从受到伤害且没被破坏时，自己的每回合中可触发1次，将1张『烈绝的灭牙』加入手牌。

**结论**
通过

---

### 10351110 《混融的肯定者》

**PyAST**
```
card 10351110 "混融的肯定者" (Follower, clan=梦魇, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                deal 1 damage to opponent:board<Follower> All
            option 2:
                buff $self +2/+2
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
3费 1/1 随从。入场曲：从以下2个选项中选择1项发动：选项1：对所有敌方随从造成1点伤害；选项2：使自身获得+2/+2。进化时：发动自身的入场曲能力。

**原文描述**
3费 1/1：【入场曲】【模式】选择1个能力发动。
（1）对对手的战场上的所有随从造成1点伤害。
（2）本随从+2/+2。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10351120 《泡沫鬼姬》

**PyAST**
```
card 10351120 "泡沫鬼姬" (Follower, clan=梦魇, cost=8, atk=4, life=6, rarity=1):
    keywords: [storm]
    fanfare:
        select opponent:board<Follower> Choose(2)
        destroy $selected
        deal 4 damage to self:leader
```

**真实效果**
8费 4/6 随从。疾驰。入场曲：选择2个敌方随从将其破坏，并对己方主战者造成4点伤害。

**原文描述**
8费 4/6：【入场曲】选择对手的战场上的2个随从，破坏这些随从。对自己的主战者造成4点伤害。
【疾驰】

**结论**
通过

---

### 10351310 《前进的暴虐》

**PyAST**
```
card 10351310 "前进的暴虐" (Spell, clan=梦魇, cost=4, rarity=1):
    on_play:
        deal 2 damage to opponent:board<Follower> Random(2)
        deal 2 damage to opponent:leader
```

**真实效果**
4费 法术。使用时：对随机2个敌方随从造成2点伤害，并对敌方主战者造成2点伤害。

**原文描述**
4费 0/0：对对手的战场上的随机2个随从和对手的主战者造成2点伤害。

**结论**
通过

---

### 10352110 《混融的祈祷者》

**PyAST**
```
card 10352110 "混融的祈祷者" (Follower, clan=梦魇, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                deal 3 damage to opponent:board<Follower> Random(1)
            option 2:
                restore 2 life to self:leader
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
4费 4/4 随从。入场曲：从以下2个选项中选择1项发动：选项1：对随机1个敌方随从造成3点伤害；选项2：回复己方主战者2点生命。进化时：发动自身的入场曲能力。

**原文描述**
4费 4/4：【入场曲】【模式】选择1个能力发动。
（1）对对手的战场上的随机1个随从造成3点伤害。
（2）回复自己的主战者2点生命值。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10352120 《新来的守墓人》

**PyAST**
```
card 10352120 "新来的守墓人" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            reanimate(5) +departed
            reanimate(3) +departed
```

**真实效果**
2费 2/2 随从。入场曲（爆能强化7）：如果使用时的PP>=7，亡者召还5并亡者召还3。

**原文描述**
2费 2/2：【爆能强化_7】发动【亡者召还_5】和【亡者召还_3】。

**结论**
通过

---

### 10352210 《混融之城》

**PyAST**
```
card 10352210 "混融之城" (Amulet, clan=梦魇, cost=2, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                draw 1
            option 2:
                buff self:board<Follower> Random(1) +1/+1
    engage [engage(1)]:
        destroy $self
        invoke_ability OnPlay on $self
```

**真实效果**
2费 护符。入场曲：从以下2个选项中选择1项发动：选项1：抽1张牌；选项2：使随机1个己方随从获得+1/+1。启动(1)：破坏自身，并发动自身的入场曲能力。

**原文描述**
2费 0/0：【入场曲】【模式】选择1个能力发动。
（1）抽取1张卡牌。
（2）使自己的战场上的随机1个随从+1/+1。
费用1【启动】破坏本卡牌。发动与【入场曲】相同的能力。

**结论**
通过

---

### 10353110 《混融的团结者》

**PyAST**
```
card 10353110 "混融的团结者" (Follower, clan=梦魇, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                summon 1 #10353110
                grant_keyword rush to $created
                grant_keyword rush to $self
            option 2:
                summon 1 #10353110
                grant_keyword ward to $created
                grant_keyword ward to $self
            option 3:
                buff card:#10353110@self:board All +2/+2
    super_evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
5费 4/4 随从。入场曲：从以下3个选项中选择1项发动：选项1：召唤1个《混融的团结者》(#10353110)，并使召唤出的随从和自身获得突进；选项2：召唤1个《混融的团结者》(#10353110)，并使召唤出的随从和自身获得守护；选项3：使己方场上所有《混融的团结者》(#10353110)获得+2/+2。超进化时：发动自身的入场曲能力。

**原文描述**
5费 4/4：【入场曲】【模式】选择1个能力发动。
（1）召唤1个『混融的团结者』，使该随从和本随从获得【突进】。
（2）召唤1个『混融的团结者』，使该随从和本随从获得【守护】。
（3）使自己的战场上的所有『混融的团结者』+2/+2。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10353310 《叫唤与憎恶》

**PyAST**
```
card 10353310 "叫唤与憎恶" (Spell, clan=梦魇, cost=3, rarity=3):
    on_play:
        modes Choose(pick=2):
            option 1:
                recover_pp 1
            option 2:
                tutor self:deck<Follower> Random(1)
            option 3:
                tutor self:deck<Spell> Random(1) where prop:Cost = 3
            option 4:
                deal 4 damage to opponent:board<Follower> Random(1)
```

**真实效果**
3费 法术。使用时：从以下4个选项中选择2项发动：选项1：回复1点PP；选项2：从自己牌库中随机检索1张随从牌；选项3：从自己牌库中随机检索1张费用为3的法术牌；选项4：对随机1个敌方随从造成4点伤害。

**原文描述**
3费 0/0：【模式】选择2个能力发动。
（1）回复自己1点能量点。
（2）抽取1张随从。
（3）抽取1张费用为3的法术。
（4）对对手的战场上的随机1个随从造成4点伤害。

**结论**
通过

---

### 10354110 《混融的继承者·莎木·纳克雅》

**PyAST**
```
card 10354110 "混融的继承者·莎木·纳克雅" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=4):
    traits: [侵蚀者]
    fanfare:
        pay faith(10):
            grant_counter_ability to faith:
                aura:
                    counter mode_count by 1
    super_evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        spawn_copy 1 of $selected to Hand

    faith #10354110 (cost=0):
        on_select_mode:
            gain_faith 1
        aura:
            counter faith on $self = 0
```

**真实效果**
2费 2/2 随从，特征：侵蚀者。入场曲：支付10点信仰，使信仰获得光环效果：mode_count+1。超进化时：选择1个敌方随从将其破坏，并将1张该随从的复制加入手牌。信仰 #10354110：每当选择模式时，获得1点信仰；光环：自身信仰计数=0。

**原文描述**
2费 2/2：【入场曲】信仰值-10，使自己的信仰获得「自己选择的【模式】数+1」。
【超进化时】选择对手的战场上的1个随从，破坏该随从，将1张同名的卡牌加入自己的手牌。 | [信仰] 信仰值起始为0。
自己选择【模式】时，信仰值+1。

**结论**
通过

---

### 10354120 《绝叫与爱绝的显现·鲁鲁纳伊&巴娜蕾卡》

**PyAST**
```
card 10354120 "绝叫与爱绝的显现·鲁鲁纳伊&巴娜蕾卡" (Follower, clan=梦魇, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #90054310
            option 2:
                add_to_hand 1 #90054320
```

**真实效果**
7费 5/5 随从。入场曲：从以下2个选项中选择1项发动：选项1：将1张《绝叫的扩散》(#90054310)加入手牌；选项2：将1张《爱绝的飞翔》(#90054320)加入手牌。

**原文描述**
7费 5/5：【入场曲】【模式】选择1个能力发动。
（1）将1张『绝叫的扩散』加入手牌。
（2）将1张『爱绝的飞翔』加入手牌。

**结论**
通过

---

### 10361110 《安息的肯定者》

**PyAST**
```
card 10361110 "安息的肯定者" (Follower, clan=主教, cost=2, atk=0, life=4, rarity=1):
    fanfare:
        gain_crest #10361110

    crest #10361110 (cost=0):
        countdown(4)
        turn_end turn=Self if ctr:turn_ally_attacks = 0:
            buff self:board<Follower> Random(1) -2/-0
            grant_keyword ward to self:board<Follower> Random(1)
```

**真实效果**
2费 0/4 随从。入场曲：获得纹章 #10361110（倒数4；己方回合结束时，若本回合己方随从攻击次数为0，使随机1个己方随从获得-2/-0，并使随机1个己方随从获得守护）。

**原文描述**
2费 0/4：【入场曲】使自己获得『纹章：安息的肯定者』。 | [纹章] 【吟唱_4】
自己的回合结束时，若本回合中自己的随从没有进行过攻击，则使自己的战场上的随机1个随从-2/-0且获得【守护】。

**结论**
错误：纹章回合结束时对随机己方随从-2/-0和赋予守护使用了两次独立的 Random(1)，可能落到不同随从上，而原文为同一个随机随从。

---

### 10361120 《圣骑士团员》

**PyAST**
```
card 10361120 "圣骑士团员" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    on_statsmodified on($self):
        restore 1 life to self:leader
```

**真实效果**
2费 2/2 随从。守护。每当自身属性被修改时，回复己方主战者1点生命。

**原文描述**
2费 2/2：【守护】
本随从在战场上获得攻击力或生命值增加时，回复自己的主战者1点生命值。

**结论**
错误：on_statsmodified 在属性减少时也会触发，而原文限定为“获得攻击力或生命值增加时”。

---

### 10361310 《圣辉闪烁》

**PyAST**
```
card 10361310 "圣辉闪烁" (Spell, clan=主教, cost=4, rarity=1):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            deal 3 damage to opponent:board<Follower> All
            draw 3
            restore 3 life to self:leader
        else:
            deal 3 damage to opponent:board<Follower> All
```

**真实效果**
4费 法术。使用时（爆能强化8）：如果使用时的PP>=8，对所有敌方随从造成3点伤害，抽3张牌，回复己方主战者3点生命；否则仅对所有敌方随从造成3点伤害。

**原文描述**
4费 0/0：对对手的战场上的所有随从造成3点伤害。
【爆能强化_8】抽取3张卡牌。回复自己的主战者3点生命值。

**结论**
通过

---

### 10362110 《安息的祈祷者》

**PyAST**
```
card 10362110 "安息的祈祷者" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        gain_crest #10362110

    crest #10362110 (cost=0):
        countdown(4)
        turn_end turn=Self if ctr:turn_ally_attacks = 0:
            restore 1 life to self:leader
```

**真实效果**
3费 1/4 随从。守护。入场曲：获得纹章 #10362110（倒数4；己方回合结束时，若本回合己方随从攻击次数为0，回复己方主战者1点生命）。

**原文描述**
3费 1/4：【入场曲】使自己获得『纹章：安息的祈祷者』。
【守护】 | [纹章] 【吟唱_4】
自己的回合结束时，若本回合中自己的随从没有进行过攻击，则回复自己的主战者1点生命值。

**结论**
通过

---

### 10362210 《安息的神殿》

**PyAST**
```
card 10362210 "安息的神殿" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(4)
    last_words:
        restore 2 life to self:leader
        grant_keyword barrier to self:leader
    engage [engage(0)]:
        advance_countdown $self by ctr:crest
```

**真实效果**
3费 护符。倒数4。谢幕曲：回复己方主战者2点生命，并使己方主战者获得屏障。启动(0)：使自身倒数推进等同于己方纹章数。

**原文描述**
3费 0/0：【吟唱_4】
【谢幕曲】回复自己的主战者2点生命值。使自己的主战者获得【屏障】。
【启动】本护符的倒计数-X。X为自己的纹章数。

**结论**
通过

---

### 10362220 《羽翼狮子像》

**PyAST**
```
card 10362220 "羽翼狮子像" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(3)
    last_words:
        summon 1 #90061110
        summon 1 #90061120
    engage [engage(1)]:
        advance_countdown $self by 1
```

**真实效果**
3费 护符。倒数3。谢幕曲：召唤1个《神圣猎鹰》(#90061110)和1个《圣炎猛虎》(#90061120)。启动(1)：使自身倒数推进1。

**原文描述**
3费 0/0：【吟唱_3】
【谢幕曲】召唤1个『神圣猎鹰』和1个『圣炎猛虎』。
费用1【启动】本护符的倒计数-1。

**结论**
通过

---

### 10363110 《安息的团结者》

**PyAST**
```
card 10363110 "安息的团结者" (Follower, clan=主教, cost=5, atk=2, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
    evolve:
        gain_crest #10363110

    crest #10363110 (cost=0):
        countdown(4)
        turn_end turn=Self if ctr:turn_ally_attacks = 0:
            tutor self:deck<Follower> Random(1) where prop:Life = 4
```

**真实效果**
5费 2/4 随从。入场曲：选择1个敌方随从将其破坏。进化时：获得纹章 #10363110（倒数4；己方回合结束时，若本回合己方随从攻击次数为0，从自己牌库中随机检索1张生命值为4的随从加入手牌）。

**原文描述**
5费 2/4：【入场曲】选择对手的战场上的1个随从，破坏该随从。
【进化时】使自己获得『纹章：安息的团结者』。 | [纹章] 【吟唱_4】
自己的回合结束时，若本回合中自己的随从没有进行过攻击，则抽取1张生命值为4的随从。

**结论**
通过

---

### 10363210 《闪耀的失意》

**PyAST**
```
card 10363210 "闪耀的失意" (Amulet, clan=主教, cost=4, rarity=3):
    countdown(4)
    last_words:
        deal 4 damage to opponent:board<Follower> +leader All split
        restore 4 life to self:leader
    engage [engage(0)]:
        advance_countdown $self by ctr:crest
```

**真实效果**
4费 护符。倒数4。谢幕曲：对所有敌方随从和敌方主战者分配造成4点伤害，回复己方主战者4点生命。启动(0)：使自身倒数推进等同于己方纹章数。

**原文描述**
4费 0/0：【吟唱_4】
【谢幕曲】对对手的战场上的所有随从和对手的主战者分配4点伤害。回复自己的主战者4点生命值。
【启动】本护符的倒计数-X。X为自己的纹章数。

**结论**
通过

---

### 10364110 《安息的继承者·妃花》

**PyAST**
```
card 10364110 "安息的继承者·妃花" (Follower, clan=主教, cost=6, atk=0, life=4, rarity=4):
    fanfare:
        gain_crest #10364110
    super_evolve:
        set_stats opponent:board<Follower> All to 4/_

    crest #10364110 (cost=0):
        countdown(4)
        turn_end turn=Self if count(card:#10364110@self:board All) >= 1:
            grant_keyword cannot_attack to opponent:board<Follower> Random(ctr:crest) where prop:Attack <= 4
            grant_ability to opponent:board<Follower> Random(ctr:crest) where prop:Attack <= 4:
                turn_end turn=Self:
                    banish $self
```

**真实效果**
6费 0/4 随从。入场曲：获得纹章 #10364110。超进化时：将所有敌方随从的攻击力设为4。纹章 #10364110：倒数4；己方回合结束时，如果己方场上至少有1个《安息的继承者·妃花》，使随机“己方纹章数”个攻击力<=4的敌方随从获得“不能攻击”，并使随机“己方纹章数”个攻击力<=4的敌方随从获得“己方回合结束时：使自身消失”。

**原文描述**
6费 0/4：【入场曲】使自己获得『纹章：安息的继承者·妃花』。
【超进化时】使对手的战场上的所有随从的攻击力变为4。 | [纹章] 【吟唱_4】
自己的回合结束时，若自己的战场上有『安息的继承者·妃花』，则使对手的战场上的随机X个攻击力为4或以下的随从获得「无法攻击随从或主战者」和「自己的回合结束时，使本随从消失」。X为自己的纹章数。

**结论**
错误：纹章回合结束时使用了两次独立的 Random(ctr:crest)，可能导致“无法攻击”和“回合结束时消失”落到不同的敌方随从上。

---

### 10364120 《绝望的显现·玛温》

**PyAST**
```
card 10364120 "绝望的显现·玛温" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #90064310
    evolve:
        gain_crest #10364120

    crest #10364120 (cost=0):
        turn_end turn=Self if ctr:turn_ally_attacks = 0:
            deal ctr:crest damage to opponent:board<Follower> +leader All split
```

**真实效果**
4费 4/4 随从。入场曲：将1张《绝望的奔流》(#90064310)加入手牌。进化时：获得纹章 #10364120（己方回合结束时，若本回合己方随从攻击次数为0，对所有敌方随从和敌方主战者分配造成等同于己方纹章数的伤害）。

**原文描述**
4费 4/4：【入场曲】将1张『绝望的奔流』加入手牌。
【进化时】使自己获得『纹章：绝望的显现·玛温』。 | [纹章] 自己的回合结束时，若本回合中自己的随从没有进行过攻击，则对对手的战场上的所有随从和对手的主战者分配X点伤害。X为自己的纹章数。

**结论**
通过

---

### 10371110 《破坏的肯定者》

**PyAST**
```
card 10371110 "破坏的肯定者" (Follower, clan=超越者, cost=4, atk=4, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        buff $self +count(self:board other All)/+count(self:board other All)
        destroy self:board other All
```

**真实效果**
4费 4/4 随从。守护。入场曲：使自身获得+X/+X（X为己方场上其他卡牌的数量），并破坏己方场上所有其他卡牌。

**原文描述**
4费 4/4：【入场曲】本随从+X/+X。X为自己的战场上的其他卡牌张数。破坏自己的战场上的其他所有卡牌。
【守护】

**结论**
通过

---

### 10371120 《音速飞行兵》

**PyAST**
```
card 10371120 "音速飞行兵" (Follower, clan=超越者, cost=7, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #90073130
    evolve:
        select self:board<Follower> Choose(1) where has trait 创造物
        buff $selected +3/+3
```

**真实效果**
7费 3/3 随从。入场曲：召唤1个《毁灭创造物γ》(#90073130)。进化时：选择1个具有“创造物”特征的己方随从，使其获得+3/+3。

**原文描述**
7费 3/3：【入场曲】召唤1个『毁灭创造物γ』。
【进化时】选择自己的战场上的1个创造物·随从，使其+3/+3。

**结论**
通过

---

### 10371310 《丝线突袭》

**PyAST**
```
card 10371310 "丝线突袭" (Spell, clan=超越者, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        add_to_hand 2 #90071110
```

**真实效果**
4费 法术。使用时：选择1个敌方随从将其破坏，将2张《悬丝傀儡》(#90071110)加入手牌。

**原文描述**
4费 0/0：选择对手的战场上的1个随从，破坏该随从。将2张『悬丝傀儡』加入手牌。

**结论**
通过

---

### 10372110 《破坏的祈祷者》

**PyAST**
```
card 10372110 "破坏的祈祷者" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:board other Choose(1)
        if is selected:
            destroy $selected
            deal 2 damage to opponent:board<Follower> Random(1)
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**
2费 2/2 随从。入场曲：选择1个己方场上其他卡牌；如果选择了，将其破坏，并对随机1个敌方随从造成2点伤害。进化时：发动自身的入场曲能力。

**原文描述**
2费 2/2：【入场曲】选择自己的战场上的1张其他卡牌，若成功选择，则破坏该卡牌。对对手的战场上的随机1个随从造成2点伤害。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

---

### 10372120 《现场工程师》

**PyAST**
```
card 10372120 "现场工程师" (Follower, clan=超越者, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        draw 3
```

**真实效果**
5费 3/4 随从。入场曲：选择1张己方手牌放入墓地，抽3张牌。

**原文描述**
5费 3/4：【入场曲】选择自己的1张手牌，舍弃该手牌。抽取3张卡牌。

**结论**
通过

---

### 10372210 《破坏的荒野》

**PyAST**
```
card 10372210 "破坏的荒野" (Amulet, clan=超越者, cost=2, rarity=2):
    fanfare:
        select self:board other Choose(1)
        if is selected:
            destroy $selected
            draw 2
    last_words:
        draw 1
```

**真实效果**
2费 护符。入场曲：选择1个己方场上其他卡牌；如果选择了，将其破坏，并抽2张牌。谢幕曲：抽1张牌。

**原文描述**
2费 0/0：【入场曲】选择自己的战场上的1张其他卡牌，若成功选择，则破坏该卡牌。抽取2张卡牌。
【谢幕曲】抽取1张卡牌。

**结论**
通过

---

### 10373110 《破坏的团结者》

**PyAST**
```
card 10373110 "破坏的团结者" (Follower, clan=超越者, cost=6, atk=3, life=3, rarity=3):
    fanfare:
        destroy opponent:board<Follower> Random(count(self:board other All))
        destroy self:board other All
```

**真实效果**
6费 3/3 随从。入场曲：随机破坏“己方场上其他卡牌数量”个敌方随从，并破坏己方场上所有其他卡牌。

**原文描述**
6费 3/3：【入场曲】破坏对手的战场上的随机X个随从。X为自己的战场上的其他卡牌张数。破坏自己的战场上的其他所有卡牌。

**结论**
通过

---

### 10373310 《歼灭的歌声》

**PyAST**
```
card 10373310 "歼灭的歌声" (Spell, clan=超越者, cost=2, rarity=3):
    on_play:
        select self:board Choose(1)
        destroy $selected
        summon 1 #90074210
```

**真实效果**
2费 法术。使用时：选择1个己方场上卡牌将其破坏，召唤1个《新约·白之章》(#90074210)。

**原文描述**
2费 0/0：选择自己的战场上的1张卡牌，破坏该卡牌。召唤1张『新约·白之章』。

**结论**
通过

---

### 10374110 《破坏的继承者·阿克西娅》

**PyAST**
```
card 10374110 "破坏的继承者·阿克西娅" (Follower, clan=超越者, cost=3, atk=2, life=4, rarity=4):
    keywords: [ward, cannot_destroy]
    super_evolve:
        deal count(self:board other All) damage to opponent:leader
        destroy self:board other All
```

**真实效果**
3费 2/4 随从。守护、不能被破坏。超进化时：对敌方主战者造成等同于“己方场上其他卡牌数量”的伤害，并破坏己方场上所有其他卡牌。

**原文描述**
3费 2/4：【守护】
不会被能力破坏。
【超进化时】对对手的主战者造成X点伤害。X为自己的战场上的其他卡牌张数。破坏自己的战场上的其他所有卡牌。

**结论**
通过

---

### 10374120 《奏绝的显现·莉洁纳》

**PyAST**
```
card 10374120 "奏绝的显现·莉洁纳" (Follower, clan=超越者, cost=4, atk=2, life=4, rarity=4):
    keywords: [cannot_destroy]
    fanfare:
        add_to_hand 1 #90074310
    evolve:
        summon 1 #90074210
```

**真实效果**
4费 2/4 随从。不能被破坏。入场曲：将1张《奏绝的独唱》(#90074310)加入手牌。进化时：召唤1个《新约·白之章》(#90074210)。

**原文描述**
4费 2/4：【入场曲】将1张『奏绝的独唱』加入手牌。
不会被能力破坏。
【进化时】召唤1张『新约·白之章』。

**结论**
通过

---

## 汇总

- 总计检查：77 张
- 通过：74 张
- 错误：3 张
- 悬置：0 张
