# sv2-05 《花醉游戏》(Blossoming Fate) 全量检查报告

### 10501110 《挥毫的怪物》
**PyAST**
```
card 10501110 "挥毫的怪物" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare if count(any:board other All where prop:BaseCost = 1) >= 1:
        buff $self +1/+1
```
**真实效果**
1费 1/1 中立 随从。【入场曲】若战场上存在其他原始费用为1的卡牌，则自身+1/+1。

**原文描述**
1费 未知。【入场曲】若战场上有其他原始费用为1的卡牌，则本随从+1/+1。

**结论**
通过

### 10502110 《星辉女神》
**PyAST**
```
card 10502110 "星辉女神" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=2):
    evolve:
        select self:hand Choose(3)
        move $selected to Cemetery
        spawn_exact_copy 1 of self:hand First(3) to Hand
```
**真实效果**
5费 5/5 中立 随从。【进化时】选择自己3张手牌送入墓地；将自己手牌中最左侧3张卡牌各1张完全复制加入手牌。

**原文描述**
5费 未知。【进化时】选择自己的3张手牌，舍弃这些手牌。将自己的手牌中从左起的3张卡牌的复制卡牌各1张以非公开形式加入手牌。

**结论**
通过

### 10502120 《手持军配团扇的伟丈夫》
**PyAST**
```
card 10502120 "手持军配团扇的伟丈夫" (Follower, clan=中立, cost=4, atk=4, life=5, rarity=2):
    evolve if sum:BaseCost(self:hand sort=BaseCost-desc topN=3 All) > sum:BaseCost(opponent:hand sort=BaseCost-desc topN=3 All):
        destroy opponent:board<Follower> All
```
**真实效果**
4费 4/5 中立 随从。【进化时】若自己手牌中原始费用最高的3张卡牌费用之和大于对手手牌中原始费用最高的3张卡牌费用之和，则破坏对手场上所有随从。

**原文描述**
4费 未知。【进化时】若自己的手牌中原始费用最大的3张卡牌的费用合计大于对手的手牌中原始费用最大的3张卡牌的费用合计，则破坏对手的战场上的所有随从。

**结论**
通过

### 10503210 《大游戏世界》
**PyAST**
```
card 10503210 "大游戏世界" (Amulet, clan=中立, cost=1, rarity=3):
    countdown(5)
    on_play on(self:board other All) if count(any:board other All where prop:BaseCost = prop:BaseCost($trigger)) >= 1:
        advance_countdown $self by 1
    last_words:
        draw 2
```
**真实效果**
1费 中立 护符。倒计数5。自己使用其他卡牌时，若战场上存在其他原始费用等于所使用卡牌原始费用的卡牌，则自身倒计数推进1。【谢幕曲】抽2张牌。

**原文描述**
1费 未知。【吟唱_5】
自己使用其他卡牌时，若战场上有原始费用为X的其他卡牌，则本护符的倒计数-1。X为使用的卡牌的原始费用。
【谢幕曲】抽取2张卡牌。

**结论**
通过

### 10503310 《《世界》的呈现》
**PyAST**
```
card 10503310 "《世界》的呈现" (Spell, clan=中立, cost=5, rarity=3):
    on_play [enhance(10)]:
        if ctr:pp_at_play >= 10:
            draw 2
            destroy opponent:board<Follower> sort=Attack-desc Random(1)
            deal 4 damage to opponent:board<Follower> +leader All
        else:
            draw 2
            destroy opponent:board<Follower> sort=Attack-desc Random(1)
```
**真实效果**
5费 中立 法术。【爆能强化10】若使用时的PP>=10，则抽2张牌，破坏对手场上攻击力最高的随机1个随从，并对对手场上所有随从和主战者造成4点伤害；否则抽2张牌，破坏对手场上攻击力最高的随机1个随从。

**原文描述**
5费 未知。抽取2张卡牌。破坏对手的战场上的随机1个攻击力最大的随从。
【爆能强化_10】对对手的战场上的所有随从和对手的主战者造成4点伤害。

**结论**
通过

### 10504110 《八界花·下天央》
**PyAST**
```
card 10504110 "八界花·下天央" (Follower, clan=中立, cost=8, atk=8, life=8, rarity=4):
    fanfare:
        discard self:hand All
        modes Choose(pick=1):
            option 1:
                draw 8
            option 2:
                draw 2
                modify_cost $created by -8
```
**真实效果**
8费 8/8 中立 随从。【入场曲】舍弃自己所有手牌。抉择1项：（1）抽8张牌；（2）抽2张牌，使抽到的牌费用-8。

**原文描述**
8费 未知。【入场曲】舍弃自己的所有手牌。【模式】选择1个能力发动。
（1）抽取8张卡牌。
（2）抽取2张卡牌，使其费用-8。

**结论**
通过

### 10511110 《熟虑的狸猫》
**PyAST**
```
card 10511110 "熟虑的狸猫" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=1):
    keywords: [ambush]
    evolve:
        draw 1
```
**真实效果**
2费 1/3 精灵 随从。【潜行】。【进化时】抽1张牌。

**原文描述**
2费 未知。【潜行】
【进化时】抽取1张卡牌。

**结论**
通过

### 10511120 《森林羽子板工匠》
**PyAST**
```
card 10511120 "森林羽子板工匠" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        summon 1 #90011110
    on_enter on(self:board<Follower> All where has trait 妖精):
        deal 1 damage to opponent:leader
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
5费 4/4 精灵 随从。【入场曲】召唤1个『妖精』（90011110）。自己的妖精随从进入战场时，对对手主战者造成1点伤害。【进化时】发动与入场曲相同的能力。

**原文描述**
5费 未知。【入场曲】召唤1个『妖精』。
自己的妖精·随从进入战场时，对对手的主战者造成1点伤害。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10511310 《虫风花的飞翔》
**PyAST**
```
card 10511310 "虫风花的飞翔" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        deal 3 damage to opponent:board<Follower> All split
        add_to_hand 1 #90011110
```
**真实效果**
2费 精灵 法术。对对手场上所有随从分配3点伤害，将1张『妖精』（90011110）加入手牌。

**原文描述**
2费 未知。对对手的战场上的所有随从分配3点伤害。将1张『妖精』加入手牌。

**结论**
通过

### 10512110 《新晋搭档》
**PyAST**
```
card 10512110 "新晋搭档" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare [combo(5)]:
        summon 1 #10512110
        evolve $created
        evolve $self
```
**真实效果**
2费 2/2 精灵 随从。【入场曲】【连击5】召唤1个『新晋搭档』（10512110），使该随从与自身进化。

**原文描述**
2费 未知。【入场曲】【连击_5】召唤1个『新晋搭档』。该随从和本随从进化。

**结论**
通过

### 10512120 《和气蔼蔼的妖精》
**PyAST**
```
card 10512120 "和气蔼蔼的妖精" (Follower, clan=精灵, cost=5, atk=2, life=6, rarity=2):
    keywords: [rush, bane, drain]
```
**真实效果**
5费 2/6 精灵 随从。【突进】【必杀】【吸血】。

**原文描述**
5费 未知。【突进】
【毁灭】
【虹吸】

**结论**
通过

### 10512310 《寂静的助力》
**PyAST**
```
card 10512310 "寂静的助力" (Spell, clan=精灵, cost=3, rarity=2):
    on_play:
        if ctr:combo >= 3:
            deal 2 damage to opponent:board<Follower> +leader All
        else:
            deal 1 damage to opponent:board<Follower> +leader All
```
**真实效果**
3费 精灵 法术。若连击>=3，对对手场上所有随从和主战者造成2点伤害；否则造成1点伤害。

**原文描述**
3费 未知。对对手的战场上的所有随从和对手的主战者造成1点伤害。【连击_3】改为2点伤害。

**结论**
通过

### 10513110 《引路船工》
**PyAST**
```
card 10513110 "引路船工" (Follower, clan=精灵, cost=5, atk=4, life=3, rarity=3):
    fanfare:
        summon 3 #90011110
    evolve:
        invoke_ability OnPlay on $self
    super_evolve:
        grant_keyword bane to self:board<Follower> All where has trait 妖精
```
**真实效果**
5费 4/3 精灵 随从。【入场曲】召唤3个『妖精』（90011110）。【进化时】发动与入场曲相同的能力。【超进化时】使自己场上所有妖精随从获得【必杀】。

**原文描述**
5费 未知。【入场曲】召唤3个『妖精』。
【进化时】发动与【入场曲】相同的能力。
【超进化时】使自己的战场上的所有妖精·随从获得【毁灭】。

**结论**
通过

### 10513310 《优雅的虫风花》
**PyAST**
```
card 10513310 "优雅的虫风花" (Spell, clan=精灵, cost=3, rarity=3):
    on_play:
        draw ctr:combo
```
**真实效果**
3费 精灵 法术。抽取等同于当前连击数的卡牌。

**原文描述**
3费 未知。抽取X张卡牌。X为自己的【连击】。

**结论**
通过

### 10514110 《脚踩天穹的《倒吊人》·罗弗拉德》
**PyAST**
```
card 10514110 "脚踩天穹的《倒吊人》·罗弗拉德" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        buff $self +ctr:combo/+ctr:combo
    evolve:
        discard self:hand All
        spawn_exact_copy 1 of opponent:deck Random(5) to Hand
```
**真实效果**
2费 1/1 精灵 随从。【入场曲】自身+X/+X（X为当前连击数）。【进化时】舍弃自己所有手牌，将对手牌组中随机5张卡牌各1张完全复制加入自己手牌。

**原文描述**
2费 未知。【入场曲】本随从+X/+X。X为自己的【连击】。
【进化时】舍弃自己的所有手牌。将对手的牌组中的随机5张卡牌的复制卡牌各1张以非公开形式加入自己的手牌。

**结论**
通过

### 10514120 《虫风花·魅禄》
**PyAST**
```
card 10514120 "虫风花·魅禄" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 2 #90011110
            option 2:
                recover_pp 2
            option 3:
                deal 3 damage to opponent:board<Follower> All split
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
3费 2/2 精灵 随从。【入场曲】抉择1项：（1）将2张『妖精』（90011110）加入手牌；（2）回复2点PP；（3）对对手场上所有随从分配3点伤害。【进化时】发动与入场曲相同的能力。

**原文描述**
3费 未知。【入场曲】【模式】选择1个能力发动。
（1）将2张『妖精』加入手牌。
（2）回复自己2点能量点。
（3）对对手的战场上的所有随从分配3点伤害。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10521110 《好施的名人》
**PyAST**
```
card 10521110 "好施的名人" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=1):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        if exists($selected where is Spell):
            restore 6 life to self:leader
        else:
            restore 3 life to self:leader
```
**真实效果**
6费 4/6 皇家护卫 随从。【入场曲】选择自己1张手牌送入墓地；若所选为法术，回复自己主战者6点生命值，否则回复3点生命值。

**原文描述**
6费 未知。【入场曲】选择自己的1张手牌，舍弃该手牌。回复自己的主战者3点生命值。若选择了法术，则改为回复6点。

**结论**
通过

### 10521120 《烟管美玉》
**PyAST**
```
card 10521120 "烟管美玉" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=1):
    fanfare if count(self:hand<Spell> All) >= 2:
        buff $self +1/+1
        grant_keyword ward to $self
    evolve:
        add_to_hand 1 #90021350
```
**真实效果**
3费 3/3 皇家护卫 随从。【入场曲】若自己手牌中法术张数>=2，自身+1/+1并获得【守护】。【进化时】将1张『闪耀的金币』（90021350）加入手牌。

**原文描述**
3费 未知。【入场曲】若自己的手牌中的法术的张数为2张或以上，则本随从+1/+1且获得【守护】。
【进化时】将1张『闪耀的金币』加入手牌。

**结论**
通过

### 10521310 《丽金花的挥霍》
**PyAST**
```
card 10521310 "丽金花的挥霍" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play:
        select self:hand<Spell> Choose(1)
        move $selected to Cemetery
        repeat 2 times:
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
2费 皇家护卫 法术。选择自己手牌中1张法术送入墓地；重复2次：对对手场上随机1个随从造成3点伤害。

**原文描述**
2费 未知。选择自己的手牌中的1张法术，舍弃该手牌。发动2次「对对手的战场上的随机1个随从造成3点伤害」。

**结论**
通过

### 10522110 《迅猛的武术家》
**PyAST**
```
card 10522110 "迅猛的武术家" (Follower, clan=皇家护卫, cost=6, atk=3, life=3, rarity=2):
    keywords: [rush]
    on_draw on($self):
        set_cost $self to 3
    fanfare:
        draw 1
        restore 3 life to self:leader
```
**真实效果**
6费 3/3 皇家护卫 随从。【突进】。抽到自身时，将自身费用变为3（无回合结束限制）。【入场曲】抽1张牌，回复自己主战者3点生命值。

**原文描述**
6费 未知。抽到本卡牌时，回合结束前，使本卡牌的费用变为3。
【入场曲】抽取1张卡牌。回复自己的主战者3点生命值。
【突进】

**结论**
错误：抽到自身时（on_draw）缺少“回合结束前”的持续时间限制，PyAST 永久将费用变为3。

### 10522120 《吉祥蛙》
**PyAST**
```
card 10522120 "吉祥蛙" (Follower, clan=皇家护卫, cost=7, atk=5, life=5, rarity=2):
    turn_end turn=Self if count(self:hand<Spell> All) >= 2:
        deal 5 damage to opponent:board<Follower> All
    evolve:
        add_to_hand 2 #90021350
```
**真实效果**
7费 5/5 皇家护卫 随从。自己回合结束时，若自己手牌中法术张数>=2，对对手场上所有随从造成5点伤害。【进化时】将2张『闪耀的金币』（90021350）加入手牌。

**原文描述**
7费 未知。自己的回合结束时，若自己的手牌中的法术的张数为2张或以上，则对对手的战场上的所有随从造成5点伤害。
【进化时】将2张『闪耀的金币』加入手牌。

**结论**
通过

### 10522310 《温柔援军》
**PyAST**
```
card 10522310 "温柔援军" (Spell, clan=皇家护卫, cost=2, rarity=2):
    on_play [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 4 #90021110
        else:
            summon 2 #90021110
```
**真实效果**
2费 皇家护卫 法术。【爆能强化4】若使用时的PP>=4，召唤4个『骑士』（90021110）；否则召唤2个『骑士』。

**原文描述**
2费 未知。召唤2个『骑士』。
【爆能强化_4】改为召唤4个。

**结论**
通过

### 10523110 《不动如山的将校》
**PyAST**
```
card 10523110 "不动如山的将校" (Follower, clan=皇家护卫, cost=4, atk=5, life=6, rarity=3):
    keywords: [cannot_attack]
    turn_end turn=Self:
        summon 1 #90021120
    super_evolve:
        buff self:board<Follower> other All +3/+3
```
**真实效果**
4费 5/6 皇家护卫 随从。【无法攻击】。自己回合结束时，召唤1个『铁甲骑士』（90021120）。【超进化时】使自己场上其他所有随从+3/+3。

**原文描述**
4费 未知。无法攻击随从或主战者。
自己的回合结束时，召唤1个『铁甲骑士』。
【超进化时】使自己的战场上的其他所有随从+3/+3。

**结论**
通过

### 10523310 《荣耀的丽金花》
**PyAST**
```
card 10523310 "荣耀的丽金花" (Spell, clan=皇家护卫, cost=3, rarity=3):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            add_to_hand 4 #90021350
        else:
            add_to_hand 2 #90021350
```
**真实效果**
3费 皇家护卫 法术。【爆能强化5】若使用时的PP>=5，将4张『闪耀的金币』（90021350）加入手牌；否则将2张加入手牌。

**原文描述**
3费 未知。将2张『闪耀的金币』加入手牌。
【爆能强化_5】改为4张。

**结论**
通过

### 10524110 《威猛的《战车》·奥辂昂》
**PyAST**
```
card 10524110 "威猛的《战车》·奥辂昂" (Follower, clan=皇家护卫, cost=9, atk=7, life=7, rarity=4):
    turn_end turn=Self:
        if not is Evolved:
            deal 7 damage to opponent:board<Follower> All
        if is Evolved:
            repeat 3 times:
                deal 7 damage to any:board other +leader Random(1)
```
**真实效果**
9费 7/7 皇家护卫 随从。自己回合结束时，若未进化，对对手场上所有随从造成7点伤害；若已进化，重复3次：对战场上其他随机1个随从或任意主战者造成7点伤害。

**原文描述**
9费 未知。自己的回合结束时，若本随从为进化前，则对对手的战场上的所有随从造成7点伤害。若为进化后，则发动3次「随机对战场上的1个其他随从或自己的主战者或对手的主战者造成7点伤害」。

**结论**
通过

### 10524120 《丽金花·云庆》
**PyAST**
```
card 10524120 "丽金花·云庆" (Follower, clan=皇家护卫, cost=5, atk=2, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        add_to_hand 1 #90021350
    super_evolve:
        gain_crest #10524120

    crest #10524120 (cost=0):
        countdown(4)
        turn_end turn=Self:
            add_to_hand 1 #90021350
```
**真实效果**
5费 2/4 皇家护卫 随从。【入场曲】选择对手场上1个随从使其消失，将1张『闪耀的金币』（90021350）加入手牌。【超进化时】获得纹章#10524120（倒计数4；自己回合结束时，将1张『闪耀的金币』加入手牌）。

**原文描述**
5费 未知。【入场曲】选择对手的战场上的1个随从，使其消失。将1张『闪耀的金币』加入自己的手牌。
【超进化时】使自己获得『纹章：丽金花·云庆』。

**结论**
通过

### 10531110 《创造魔法师》
**PyAST**
```
card 10531110 "创造魔法师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        gain_earth_sigil 2
    super_evolve:
        summon 2 #90031120
```
**真实效果**
3费 3/3 巫师 随从。【入场曲】土之印+2。【超进化时】召唤2个『守护者巨像』（90031120）。

**原文描述**
3费 未知。【入场曲】使自己的战场上的土之印+2。
【超进化时】召唤2个『守护者巨像』。

**结论**
通过

### 10531120 《流动控符师》
**PyAST**
```
card 10531120 "流动控符师" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=1):
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(3)
        spellboost self:hand All by 3
```
**真实效果**
6费 3/3 巫师 随从。【入场曲】对对手场上随机3个随从造成3点伤害，使自己所有手牌魔力增幅3次。

**原文描述**
6费 未知。【入场曲】对对手的战场上的随机3个随从造成3点伤害。使自己的所有手牌发动3次魔力增幅。

**结论**
通过

### 10531310 《明越花的转变》
**PyAST**
```
card 10531310 "明越花的转变" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select self:hand Choose(1)
        move $selected to Cemetery
        draw 2
```
**真实效果**
2费 巫师 法术。选择自己1张手牌送入墓地，抽2张牌。

**原文描述**
2费 未知。选择自己的1张手牌，舍弃该手牌。抽取2张卡牌。

**结论**
通过

### 10532110 《失眠女巫》
**PyAST**
```
card 10532110 "失眠女巫" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        gain_crest #10532110
    evolve:
        destroy self:crestarea All where named "Insomniac Witch"

    crest #10532110 (cost=0):
        countdown(2)
        last_words:
            deal 3 damage to any:board<Follower> All
```
**真实效果**
4费 3/3 巫师 随从。【入场曲】获得纹章#10532110（倒计数2；【谢幕曲】对双方场上所有随从造成3点伤害）。【进化时】破坏自己纹章区所有名为 "Insomniac Witch" 的纹章。

**原文描述**
4费 未知。【入场曲】使自己获得『纹章：失眠女巫』。
【进化时】破坏自己的『纹章：失眠女巫』。

**结论**
错误：进化时破坏纹章使用了英文名 `named "Insomniac Witch"`（游戏不存储英文卡名，应改用 `base_card_id==10532110` 或中文名）。

### 10532120 《余韵俳谐师》
**PyAST**
```
card 10532120 "余韵俳谐师" (Follower, clan=巫师, cost=6, atk=2, life=1, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 1
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
6费 2/1 巫师 随从。【魔力增幅时】自身费用-1。【入场曲】抽1张牌。【谢幕曲】使自己所有手牌魔力增幅1次。

**原文描述**
6费 未知。【魔力增幅时】使本卡牌的费用-1。
【入场曲】抽取1张卡牌。
【谢幕曲】使自己的所有手牌发动1次魔力增幅。

**结论**
通过

### 10532310 《魔猫戏法》
**PyAST**
```
card 10532310 "魔猫戏法" (Spell, clan=巫师, cost=1, rarity=2):
    on_play [earth_rite(2)]:
        modes Random(pick=2):
            option 1:
                summon 1 #90031110
            option 2:
                restore 2 life to self:leader
            option 3:
                gain_earth_sigil 3
```
**真实效果**
1费 巫师 法术。【土之秘术2】从以下3项中随机发动2项：（1）召唤1个『泥尘巨像』（90031110）；（2）回复自己主战者2点生命值；（3）土之印+3。

**原文描述**
1费 未知。【土之秘术_2】从以下能力中随机发动2个能力。
（1）召唤1个『泥尘巨像』。
（2）回复自己的主战者2点生命值。
（3）使自己的战场上的土之印+3。

**结论**
通过

### 10533110 《元素支配者》
**PyAST**
```
card 10533110 "元素支配者" (Follower, clan=巫师, cost=7, atk=4, life=4, rarity=3):
    fanfare:
        summon 2 #90031120
    on_enter on(self:board<Follower> All where has trait 巨像) [earth_rite(1)]:
        evolve $trigger
```
**真实效果**
7费 4/4 巫师 随从。【入场曲】召唤2个『守护者巨像』（90031120）。自己的巨像随从进入战场时，【土之秘术1】使其进化。

**原文描述**
7费 未知。【入场曲】召唤2个『守护者巨像』。
自己的巨像·随从进入战场时，【土之秘术_1】使其进化。

**结论**
通过

### 10533310 《壮美的明越花》
**PyAST**
```
card 10533310 "壮美的明越花" (Spell, clan=巫师, cost=7, rarity=3):
    on_play:
        transform self:board<Follower> All into copy of self:deck<Follower> Random(1)
```
**真实效果**
7费 巫师 法术。将自己场上所有随从分别变身为自己牌组中随机1张随从的复制。

**原文描述**
7费 未知。使自己的战场上的所有随从分别变身为自己的牌组中的随机1张随从的复制随从。

**结论**
通过

### 10534110 《漫步的《愚者》·琳库露》
**PyAST**
```
card 10534110 "漫步的《愚者》·琳库露" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=4):
    keywords: [rush]
    fanfare:
        gain_crest #10534110
    super_evolve:
        spawn 10 #10534110 to Deck

    crest #10534110 (cost=0):
        on_enter on(card:#10534110@self:board All):
            buff opponent:leader _/-2
```
**真实效果**
1费 1/1 巫师 随从。【突进】。【入场曲】获得纹章#10534110（自己的『漫步的《愚者》·琳库露』进入战场时，使对手主战者生命值上限-2）。【超进化时】将10张『漫步的《愚者》·琳库露』加入牌组。

**原文描述**
1费 未知。【入场曲】使自己获得『纹章：漫步的《愚者》·琳库露』。
【突进】
【超进化时】将10张『漫步的《愚者》·琳库露』加入牌组。

**结论**
通过

### 10534120 《明越花·阿罗》
**PyAST**
```
card 10534120 "明越花·阿罗" (Follower, clan=巫师, cost=10, atk=4, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 10 damage to $selected
    evolve:
        select any:board<Follower> other Choose(1)
        transform $selected into #90061130
```
**真实效果**
10费 4/4 巫师 随从。【魔力增幅时】自身费用-1。【入场曲】选择对手场上1个随从，对其造成10点伤害。【进化时】选择战场上其他1个随从，使其变身为『壮丽大神隼』（90061130）。

**原文描述**
10费 未知。【魔力增幅时】使本卡牌的费用-1。
【入场曲】选择对手的战场上的1个随从，对其造成10点伤害。
【进化时】选择战场上的1个其他随从，使其变身为『壮丽大神隼』。

**结论**
通过

### 10541110 《涌泉打水人》
**PyAST**
```
card 10541110 "涌泉打水人" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
    super_evolve:
        select opponent:board<Follower> Choose(2)
        deal 5 damage to $selected
```
**真实效果**
2费 2/2 龙族 随从。【进化时】（非超进化）选择对手场上1个随从造成5点伤害。【超进化时】选择对手场上2个随从造成5点伤害。

**原文描述**
2费 未知。【进化时】选择对手的战场上的1个随从，对其造成5点伤害。
【超进化时】改为选择2个随从。

**结论**
通过

### 10541120 《水滴打拍者》
**PyAST**
```
card 10541120 "水滴打拍者" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=1):
    fanfare:
        summon 1 #90041130
    on_enter on(self:board<Follower> All where has trait 海洋):
        restore 2 life to self:leader
```
**真实效果**
6费 5/5 龙族 随从。【入场曲】召唤1个『大海虎鲸』（90041130）。自己的海洋随从进入战场时，回复自己主战者2点生命值。

**原文描述**
6费 未知。【入场曲】召唤1个『大海虎鲸』。
自己的海洋·随从进入战场时，回复自己的主战者2点生命值。

**结论**
通过

### 10541310 《波摇花的裁决》
**PyAST**
```
card 10541310 "波摇花的裁决" (Spell, clan=龙族, cost=3, rarity=1):
    on_play:
        tutor self:deck<Follower> Random(1)
        deal prop:Cost($created) damage to opponent:board<Follower> Random(1)
```
**真实效果**
3费 龙族 法术。从自己牌组随机检索1张随从，对对手场上随机1个随从造成等同于该随从费用的伤害。

**原文描述**
3费 未知。抽取1张随从。对对手的战场上的随机1个随从造成X点伤害。X为因本能力抽取的卡牌的费用。

**结论**
通过

### 10542110 《铁锤龙骑士》
**PyAST**
```
card 10542110 "铁锤龙骑士" (Follower, clan=龙族, cost=8, atk=7, life=7, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 7 damage to $selected
        summon 1 #90041120
```
**真实效果**
8费 7/7 龙族 随从。【入场曲】选择对手场上1个随从造成7点伤害，召唤1个『巨翼飞龙』（90041120）。

**原文描述**
8费 未知。【入场曲】选择对手的战场上的1个随从，对其造成7点伤害。召唤1个『巨翼飞龙』。

**结论**
通过

### 10542120 《水母舞姬》
**PyAST**
```
card 10542120 "水母舞姬" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        add_to_hand 1 #90041130
    on_enter on(self:board<Follower> All where has trait 海洋):
        grant_keyword rush to $self
        grant_keyword bane to $self
```
**真实效果**
2费 2/1 龙族 随从。【入场曲】将1张『大海虎鲸』（90041130）加入手牌。自己的海洋随从进入战场时，自身获得【突进】和【必杀】。

**原文描述**
2费 未知。【入场曲】将1张『大海虎鲸』加入手牌。
自己的海洋·随从进入战场时，本随从获得【突进】和【毁灭】。

**结论**
通过

### 10542310 《日珥咆哮》
**PyAST**
```
card 10542310 "日珥咆哮" (Spell, clan=龙族, cost=4, rarity=2):
    on_play:
        deal count(any:board<Follower> All) damage to any:board<Follower> All
```
**真实效果**
4费 龙族 法术。对双方场上所有随从造成等同于双方场上随从总数的伤害。

**原文描述**
4费 未知。对战场上的所有随从造成X点伤害。X为战场上的随从的张数。

**结论**
通过

### 10543110 《破灭屠戮者》
**PyAST**
```
card 10543110 "破灭屠戮者" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=3):
    super_evolve:
        banish self:deck All where (prop:Cost = 1 or prop:Cost = 3 or prop:Cost = 5 or prop:Cost = 7 or prop:Cost = 9)
        deal ctr:cards_banished_by_ability damage to opponent:board<Follower> All split
```
**真实效果**
7费 5/5 龙族 随从。【超进化时】将自己牌组中所有费用为1、3、5、7、9的卡牌消失，对对手场上所有随从分配等同于因本能力消失张数的伤害。

**原文描述**
7费 未知。【超进化时】使自己的牌组中的所有费用为1、3、5、7、9的卡牌消失。对对手的战场上的所有随从分配X点伤害。X为因本能力消失的卡牌的张数。

**结论**
通过

### 10543310 《懒惰的波摇花》
**PyAST**
```
card 10543310 "懒惰的波摇花" (Spell, clan=龙族, cost=2, rarity=3):
    on_play:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
        if overflow:
            deal 2 damage to opponent:leader
```
**真实效果**
2费 龙族 法术。重复2次：对对手场上随机1个随从造成2点伤害。若处于【觉醒】状态，对对手主战者造成2点伤害。

**原文描述**
2费 未知。发动2次「对对手的战场上的随机1个随从造成2点伤害」。若为【觉醒】，则对对手的主战者造成2点伤害。

**结论**
通过

### 10544110 《约束的《正义》·伊兰翠》
**PyAST**
```
card 10544110 "约束的《正义》·伊兰翠" (Follower, clan=龙族, cost=10, atk=8, life=8, rarity=4):
    keywords: [ward]
    turn_end turn=Self:
        if not is Evolved:
            deal 8 damage to opponent:board<Follower> Random(2)
            restore 8 life to self:leader
        if is Evolved:
            deal 8 damage to opponent:leader
    evolve:
        remove_keyword ward from $self
        grant_keyword intimidate to $self
```
**真实效果**
10费 8/8 龙族 随从。【守护】。自己回合结束时，若未进化，对对手场上随机2个随从造成8点伤害并回复自己主战者8点生命值；若已进化，对对手主战者造成8点伤害。【进化时】自身失去【守护】，获得【威慑】。

**原文描述**
10费 未知。【守护】
自己的回合结束时，若本随从为进化前，则对对手的战场上的随机2个随从造成8点伤害。回复自己的主战者8点生命值。若为进化后，则对对手的主战者造成8点伤害。
【进化时】本随从失去【守护】。本随从获得【威慑】。

**结论**
通过

### 10544120 《波摇花·夕夜》
**PyAST**
```
card 10544120 "波摇花·夕夜" (Follower, clan=龙族, cost=3, atk=1, life=2, rarity=4):
    fanfare:
        summon 1 #90041130
    evolve:
        select self:hand Choose(1)
        move $selected to Cemetery
        gain_crest #10544120

    crest #10544120 (cost=0):
        strike on(self:board<Follower> All where has trait 海洋):
            buff $trigger +1/+0 [dur=ThisTurn]
        strike turn=Self max=1 on(self:board<Follower> All where has trait 海洋):
            add_to_hand 1 #90041130
```
**真实效果**
3费 1/2 龙族 随从。【入场曲】召唤1个『大海虎鲸』（90041130）。【进化时】选择自己1张手牌送入墓地，获得纹章#10544120（自己的海洋随从攻击时，本回合中使其+1/+0；自己每回合限1次，将1张『大海虎鲸』加入手牌）。

**原文描述**
3费 未知。【入场曲】召唤1个『大海虎鲸』。
【进化时】选择自己的1张手牌，舍弃该手牌。使自己获得『纹章：波摇花·夕夜』。

**结论**
通过

### 10551110 《鼓舞之狼》
**PyAST**
```
card 10551110 "鼓舞之狼" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +0/+6
            grant_keyword bane to $self
            grant_keyword barrier to $self
```
**真实效果**
2费 2/2 梦魇 随从。【突进】。【入场曲】【爆能强化6】若使用时的PP>=6，自身+0/+6并获得【必杀】和【屏障】。

**原文描述**
2费 未知。【爆能强化_6】本随从+0/+6且获得【毁灭】和【屏障】。
【突进】

**结论**
通过

### 10551120 《红符的魂魄道士》
**PyAST**
```
card 10551120 "红符的魂魄道士" (Follower, clan=梦魇, cost=4, atk=3, life=2, rarity=1):
    fanfare:
        reanimate(2) +departed
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
4费 3/2 梦魇 随从。【入场曲】发动【亡者召还2】。【进化时】发动与入场曲相同的能力。

**原文描述**
4费 未知。【入场曲】发动【亡者召还_2】。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10551310 《奥夜花的开战》
**PyAST**
```
card 10551310 "奥夜花的开战" (Spell, clan=梦魇, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        spawn 1 #10551310 to Deck
```
**真实效果**
2费 梦魇 法术。选择对手场上1个随从造成5点伤害，将1张『奥夜花的开战』（10551310）加入牌组。

**原文描述**
2费 未知。选择对手的战场上的1个随从，对其造成5点伤害。将1张『奥夜花的开战』加入牌组。

**结论**
通过

### 10552110 《制造麻烦的唤灵师》
**PyAST**
```
card 10552110 "制造麻烦的唤灵师" (Follower, clan=梦魇, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #90051130
        summon 1 #90051110
    evolve:
        summon 1 #90051140
```
**真实效果**
3费 1/1 梦魇 随从。【入场曲】召唤1个『怨灵』（90051130）和1个『骸骨士兵』（90051110）。【进化时】召唤1个『腐臭的僵尸』（90051140）。

**原文描述**
3费 未知。【入场曲】召唤1个『怨灵』和1个『骸骨士兵』。
【进化时】召唤1个『腐臭的僵尸』。

**结论**
通过

### 10552120 《牵线搭桥的青鬼》
**PyAST**
```
card 10552120 "牵线搭桥的青鬼" (Follower, clan=梦魇, cost=5, atk=3, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        draw 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
5费 3/5 梦魇 随从。【入场曲】选择对手场上1个随从使其直到对手回合结束前获得【无法攻击】，抽1张牌。【进化时】发动与入场曲相同的能力。

**原文描述**
5费 未知。【入场曲】选择对手的战场上的1个随从，对手的回合结束前，使其获得「无法攻击随从或主战者」。抽取1张卡牌。
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10552310 《残虐的炸裂》
**PyAST**
```
card 10552310 "残虐的炸裂" (Spell, clan=梦魇, cost=2, rarity=2):
    on_play:
        deal 3 damage to any:leader +leader sort=Life All
```
**真实效果**
2费 梦魇 法术。对按生命排序的所有主战者造成3点伤害（未筛选最小值）。

**原文描述**
2费 未知。对生命值最小的所有主战者造成3点伤害。

**结论**
错误：PyAST 中 `deal 3 damage to any:leader +leader sort=Life All` 仅按生命排序但未筛选最小值，会导致对双方主战者均造成3点伤害，而非“生命值最小的所有主战者”。

### 10553110 《致命掠夺者》
**PyAST**
```
card 10553110 "致命掠夺者" (Follower, clan=梦魇, cost=9, atk=7, life=7, rarity=3):
    fanfare:
        transform any:board<Follower> other All into #90051110
    on_destroy on(card:#90051110@any:board All):
        restore 1 life to self:leader
    evolve:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
9费 7/7 梦魇 随从。【入场曲】将战场上其他所有随从变身为『骸骨士兵』（90051110）。双方场上『骸骨士兵』被破坏时，回复自己主战者1点生命值。【进化时】对战场上其他所有随从造成1点伤害。

**原文描述**
9费 未知。【入场曲】使战场上的其他所有随从变身为『骸骨士兵』。
『骸骨士兵』被破坏时，回复自己的主战者1点生命值。
【进化时】对战场上的其他所有随从造成1点伤害。

**结论**
通过

### 10553310 《严酷的奥夜花》
**PyAST**
```
card 10553310 "严酷的奥夜花" (Spell, clan=梦魇, cost=2, rarity=3):
    on_play:
        gain_crest #10553310

    crest #10553310 (cost=0):
        countdown(2)
        turn_end turn=Self:
            draw 1
            if maxgroup(self:hand All) >= 4:
                summon 1 #90051110
                grant_keyword ward to $created
```
**真实效果**
2费 梦魇 法术。获得纹章#10553310（倒计数2；自己回合结束时，抽1张牌，若自己手牌中同费用卡牌最大张数>=4，召唤1个『骸骨士兵』并使其获得【守护】）。

**原文描述**
2费 未知。使自己获得『纹章：严酷的奥夜花』。

**结论**
通过

### 10554110 《充实的《恋人与节制》·米路缇欧&卢泽》
**PyAST**
```
card 10554110 "充实的《恋人与节制》·米路缇欧&卢泽" (Follower, clan=梦魇, cost=7, atk=3, life=3, rarity=4):
    fanfare:
        reanimate(4) +departed
        reanimate(2) +departed
    on_evolve on($self):
        destroy any:board<Follower> other Random(6)
    on_super_evolve on($self):
        gain_crest #10554110

    crest #10554110 (cost=0):
        aura:
            grant_keyword suppress_fanfare to self:board<Follower> All
            grant_keyword suppress_enhance to self:board<Follower> All
        on_play on(self:board<Follower> All):
            evolve $trigger
```
**真实效果**
7费 3/3 梦魇 随从。【入场曲】发动【亡者召还4】和【亡者召还2】。自身进化时，破坏战场上其他随机6个随从。自身超进化时，获得纹章#10554110（光环：自己场上所有随从获得【压制入场曲】【压制爆能强化】；自己使用随从时使其进化）。

**原文描述**
7费 未知。【入场曲】发动【亡者召还_4】和【亡者召还_2】。
本随从进化时，破坏战场上的随机6个其他随从。
本随从超进化时，使自己获得『纹章：充实的《恋人与节制》·米路缇欧&卢泽』。

**结论**
通过

### 10554120 《奥夜花·释藤》
**PyAST**
```
card 10554120 "奥夜花·释藤" (Follower, clan=梦魇, cost=10, atk=4, life=4, rarity=4):
    fanfare:
        repeat 2 times:
            return_to_deck self:hand All
            draw ctr:cards_returned_to_hand
            if maxgroup(self:hand All) >= 4:
                deal 4 damage to opponent:board<Follower> +leader All
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
10费 4/4 梦魇 随从。【入场曲】重复2次：将自己所有手牌返回牌组，抽取等同于返回张数的牌，若自己手牌中同费用卡牌最大张数>=4，对对手场上所有随从和主战者造成4点伤害。【超进化时】发动与入场曲相同的能力。

**原文描述**
10费 未知。【入场曲】发动2次「使自己的所有手牌返回牌组。抽取X张卡牌。X为因本能力返回牌组的张数。之后，若自己的手牌中有4张或以上费用相同的卡牌，则对对手的战场上的所有随从和对手的主战者造成4点伤害」。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10561110 《先见的神官》
**PyAST**
```
card 10561110 "先见的神官" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
3费 2/2 主教 随从。【守护】。【入场曲】选择对手场上1个随从造成2点伤害。【进化时】发动与入场曲相同的能力。

**原文描述**
3费 未知。【入场曲】选择对手的战场上的1个随从，对其造成2点伤害。
【守护】
【进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10561120 《连结的使徒》
**PyAST**
```
card 10561120 "连结的使徒" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            draw 1
            grant_keyword bane to $self
    on_draw turn=Self on(any:board Choose(1)):
        grant_keyword rush to $self
```
**真实效果**
1费 1/1 主教 随从。【入场曲】【爆能强化4】若使用时的PP>=4，抽1张牌，自身获得【必杀】。自己回合抽牌时（触发器写了 any:board Choose(1)），自身获得【突进】。

**原文描述**
1费 未知。【爆能强化_4】抽取1张卡牌。本随从获得【毁灭】。
自己抽取卡牌时，若为自己的回合，则本随从获得【突进】。

**结论**
错误：`on_draw` 触发器写成了 `on(any:board Choose(1))`，与原文“自己抽取卡牌时，若为自己的回合，则本随从获得【突进】”不符。

### 10561310 《雾卷花的激愤》
**PyAST**
```
card 10561310 "雾卷花的激愤" (Spell, clan=主教, cost=3, rarity=1):
    on_play:
        return_to_deck self:hand Random(1)
        draw 3
```
**真实效果**
3费 主教 法术。将自己手牌中随机1张牌返回牌组，抽3张牌。

**原文描述**
3费 未知。使自己的随机1张手牌返回牌组。抽取3张卡牌。

**结论**
通过

### 10562110 《毫不动摇的圣骑士》
**PyAST**
```
card 10562110 "毫不动摇的圣骑士" (Follower, clan=主教, cost=8, atk=4, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        summon 3 #10562110
```
**真实效果**
8费 4/4 主教 随从。【守护】。【入场曲】召唤3个『毫不动摇的圣骑士』（10562110）。

**原文描述**
8费 未知。【入场曲】召唤3个『毫不动摇的圣骑士』。
【守护】

**结论**
通过

### 10562120 《穷途末路的巫女》
**PyAST**
```
card 10562120 "穷途末路的巫女" (Follower, clan=主教, cost=5, atk=1, life=3, rarity=2):
    fanfare:
        draw 1
    on_draw turn=Self on(any:board Choose(1)):
        deal 1 damage to opponent:board<Follower> All
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
5费 1/3 主教 随从。【入场曲】抽1张牌。自己回合抽牌时（触发器写了 any:board Choose(1)），对对手场上所有随从造成1点伤害。【进化时】发动与入场曲相同的能力。

**原文描述**
5费 未知。【入场曲】抽取1张卡牌。
自己抽取卡牌时，若为自己的回合，则对对手的战场上的所有随从造成1点伤害。
【进化时】发动与【入场曲】相同的能力。

**结论**
错误：`on_draw` 触发器写成了 `on(any:board Choose(1))`，与原文“自己抽取卡牌时，若为自己的回合，则对对手的战场上的所有随从造成1点伤害”不符。

### 10562210 《穹顶护甲》
**PyAST**
```
card 10562210 "穹顶护甲" (Amulet, clan=主教, cost=2, rarity=2):
    engage [engage(0)]:
        destroy $self
        draw count(self:board<Follower> All where has ward)
```
**真实效果**
2费 主教 护符。【启动】(0) 破坏自身，抽取等同于自己场上拥有【守护】的随从数量的牌。

**原文描述**
2费 未知。【启动】破坏本卡牌。抽取X张卡牌。X为自己的战场上的拥有【守护】的随从的张数。

**结论**
通过

### 10563110 《至圣威仪》
**PyAST**
```
card 10563110 "至圣威仪" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        restore 1 life to self:leader
    on_healed turn=Self on(self:leader):
        summon 1 #10061120
    evolve:
        invoke_ability OnPlay on $self
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
5费 2/3 主教 随从。【守护】。【入场曲】回复自己主战者1点生命值。自己回合自己主战者回复生命值时，召唤1个『纯洁白狐』（10061120）。【进化时】【超进化时】发动与入场曲相同的能力。

**原文描述**
5费 未知。【入场曲】回复自己的主战者1点生命值。
【守护】
自己的主战者回复时，若为自己的回合，则召唤1个『纯洁白狐』。
【进化时】发动与【入场曲】相同的能力。
【超进化时】发动与【入场曲】相同的能力。

**结论**
通过

### 10563210 《坚固的雾卷花》
**PyAST**
```
card 10563210 "坚固的雾卷花" (Amulet, clan=主教, cost=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
    engage [engage(0)]:
        destroy $self
        return_to_deck self:hand Random(2)
        draw 2
```
**真实效果**
3费 主教 护符。【入场曲】选择对手场上1个随从造成5点伤害。【启动】(0) 破坏自身，将自己手牌中随机2张牌返回牌组，抽2张牌。

**原文描述**
3费 未知。【入场曲】选择对手的战场上的1个随从，对其造成5点伤害。
【启动】破坏本卡牌。使自己的随机2张手牌返回牌组。抽取2张卡牌。

**结论**
通过

### 10564110 《思念的《力量》·索菲娜》
**PyAST**
```
card 10564110 "思念的《力量》·索菲娜" (Follower, clan=主教, cost=4, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        modes Choose(pick=1):
            option 1:
                evolve $self
            option 2:
                evolve self:board<Follower> other Random(1) where (not is Evolved and has ward)
                buff $selected +1/+1
    turn_end turn=Self if is Evolved:
        buff any:board<Follower> other All -1/-1
```
**真实效果**
4费 2/2 主教 随从。【守护】。【入场曲】抉择1项：（1）使自身进化；（2）使自己场上其他随机1个未进化且拥有【守护】的随从进化并+1/+1。自己回合结束时，若自身已进化，使战场上其他所有随从-1/-1。

**原文描述**
4费 未知。【入场曲】【模式】选择1个能力发动。
（1）本随从进化。
（2）使自己的战场上的随机1个「拥有【守护】的进化前的其他随从」进化，使其+1/+1。
【守护】
自己的回合结束时，若本随从为进化后，则使战场上的其他所有随从-1/-1。

**结论**
通过

### 10564120 《雾卷花·茎白》
**PyAST**
```
card 10564120 "雾卷花·茎白" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    keywords: [rush]
    fanfare:
        gain_crest #10564120
        return_to_deck self:hand Random(2)
        draw 2

    crest #10564120 (cost=0):
        on_draw turn=Self on(any:board Choose(1) where (prop:Cost = 1 or prop:Cost = 3 or prop:Cost = 5)):
            modes Random(pick=1):
                option 1:
                    summon 1 #10061120
                option 2:
                    summon 1 #90061110
        on_draw turn=Self on(any:board Choose(1) where (prop:Cost = 2 or prop:Cost = 4 or prop:Cost = 6)):
            modes Random(pick=1):
                option 1:
                    summon 1 #10061120 [owner=Opponent]
                option 2:
                    summon 1 #90061110 [owner=Opponent]
```
**真实效果**
7费 5/5 主教 随从。【突进】。【入场曲】获得纹章#10564120，将自己手牌中随机2张牌返回牌组，抽2张牌。纹章：自己回合抽到1/3/5费牌时（触发器写了 any:board Choose(1)），在自己场上随机召唤『纯洁白狐』或『神圣猎鹰』；抽到2/4/6费牌时（触发器写了 any:board Choose(1)），在对手场上随机召唤『纯洁白狐』或『神圣猎鹰』。

**原文描述**
7费 未知。【入场曲】使自己获得『纹章：雾卷花·茎白』。使自己的随机2张手牌返回牌组。抽取2张卡牌。
【突进】

**结论**
错误：纹章的两个 `on_draw` 触发器均写成了 `on(any:board Choose(1) where ...)`，与原文“自己抽到费用为1、3、5/2、4、6的卡牌时”不符。

### 10571110 《舞台缔造者》
**PyAST**
```
card 10571110 "舞台缔造者" (Follower, clan=超越者, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #90071120
            summon 1 #90071110
            grant_keyword storm to $created
        else:
            summon 1 #90071120
            summon 1 #90071110
```
**真实效果**
4费 3/3 超越者 随从。【入场曲】【爆能强化7】若使用时的PP>=7，召唤1个『改良型·悬丝傀儡』（90071120）和1个『悬丝傀儡』（90071110），使后者（$created）获得【疾驰】；否则召唤这2个随从。

**原文描述**
4费 未知。【入场曲】召唤1个『改良型·悬丝傀儡』和1个『悬丝傀儡』。
【爆能强化_7】使其获得【疾驰】。

**结论**
错误：爆能强化7中 `grant_keyword storm to $created` 仅作用于最后一个召唤的『悬丝傀儡』，未作用于同时召唤的『改良型·悬丝傀儡』。

### 10571120 《繁花技师》
**PyAST**
```
card 10571120 "繁花技师" (Follower, clan=超越者, cost=5, atk=3, life=3, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1)
    on_play on(self:board<Spell> All):
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
5费 3/3 超越者 随从。【入场曲】从自己牌组随机检索1张法术。自己使用法术时，对对手场上所有随从造成3点伤害。

**原文描述**
5费 未知。【入场曲】抽取1张法术。
自己使用法术时，对对手的战场上的所有随从造成3点伤害。

**结论**
通过

### 10571310 《尽小花的临照》
**PyAST**
```
card 10571310 "尽小花的临照" (Spell, clan=超越者, cost=1, rarity=1):
    on_play:
        draw 1
```
**真实效果**
1费 超越者 法术。抽1张牌。

**原文描述**
1费 未知。抽取1张卡牌。

**结论**
通过

### 10572110 《新时代地理学者》
**PyAST**
```
card 10572110 "新时代地理学者" (Follower, clan=超越者, cost=4, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #90073120
    super_evolve:
        select self:hand<Follower> Choose(1) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
```
**真实效果**
4费 2/2 超越者 随从。【入场曲】将1张『毁灭创造物β』（90073120）加入手牌。【超进化时】选择自己手牌中1张费用<=5的创造物随从，召唤1个其完全复制。

**原文描述**
4费 未知。【入场曲】将1张『毁灭创造物β』加入手牌。
【超进化时】选择自己的手牌中的1张费用为5或以下的创造物·随从，召唤对应数量的复制随从。

**结论**
通过

### 10572120 《清宵玉兔》
**PyAST**
```
card 10572120 "清宵玉兔" (Follower, clan=超越者, cost=2, atk=1, life=1, rarity=2):
    keywords: [ward]
    on_play on(self:board<Spell> All):
        evolve $self
```
**真实效果**
2费 1/1 超越者 随从。【守护】。自己使用法术时，使自身进化。

**原文描述**
2费 未知。【守护】
自己使用法术时，本随从进化。

**结论**
通过

### 10572310 《苏生调律》
**PyAST**
```
card 10572310 "苏生调律" (Spell, clan=超越者, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        move $selected to Cemetery
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch distinct Random(2) to Hand
```
**真实效果**
1费 超越者 法术。选择自己1张手牌送入墓地，将本局对战中被破坏的自己墓地中随机2种不同名随从各1张复制加入手牌。

**原文描述**
1费 未知。选择自己的1张手牌，舍弃该手牌。将随机2种与本次对战中被破坏的自己的随从同名的卡牌各1张以非公开形式加入手牌。

**结论**
通过

### 10573110 《神经遮蔽者》
**PyAST**
```
card 10573110 "神经遮蔽者" (Follower, clan=超越者, cost=5, atk=4, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        counter pp by count(self:board<Follower> other All)
    last_words:
        draw 2
```
**真实效果**
5费 4/2 超越者 随从。【突进】。【入场曲】回复等同于自己场上其他随从数量的PP。【谢幕曲】抽2张牌。

**原文描述**
5费 未知。【入场曲】回复自己X点能量点。X为自己的战场上的其他随从的张数。
【突进】
【谢幕曲】抽取2张卡牌。

**结论**
通过

### 10573310 《诚心的尽小花》
**PyAST**
```
card 10573310 "诚心的尽小花" (Spell, clan=超越者, cost=1, rarity=3):
    on_play:
        select any:board Choose(1)
        transform $selected into #90074140
```
**真实效果**
1费 超越者 法术。选择战场上1张卡牌，使其变身为『伊鞠的小鬼』（90074140）。

**原文描述**
1费 未知。选择战场上的1张卡牌，使其变身为『伊鞠的小鬼』。

**结论**
通过

### 10574110 《转动的《命运之轮》·斯洛士》
**PyAST**
```
card 10574110 "转动的《命运之轮》·斯洛士" (Follower, clan=超越者, cost=3, atk=0, life=2, rarity=4):
    keywords: [ambush]
    turn_end turn=Self if is Evolved:
        gain_crest #10574110 [owner=Opponent]
        banish $self
    turn_start turn=Self:
        modes RandomUnused(pick=1):
            option 1:
                modify_cost self:hand All by -1 [dur=ThisTurn]
            option 2:
                buff self:board<Follower> All +2/+2
            option 3:
                restore 3 life to self:leader

    crest #10574110 (cost=0):
        countdown(3)
        turn_start turn=Self:
            modes RandomUnused(pick=1):
                option 1:
                    modify_cost self:hand All by 1 [dur=ThisTurn]
                option 2:
                    buff self:board<Follower> All -2/-2
                option 3:
                    deal 3 damage to self:leader
```
**真实效果**
3费 0/2 超越者 随从。【潜行】。自己回合结束时，若自身已进化，使对手获得纹章#10574110并使自身消失。自己回合开始时，从以下未发动的能力中随机发动1项：（1）本回合手牌全部费用-1；（2）自己场上所有随从+2/+2；（3）回复自己主战者3点生命值。纹章：倒计数3；自己回合开始时，从未发动的能力中随机发动1项：（1）本回合手牌全部费用+1；（2）自己场上所有随从-2/-2；（3）对自己主战者造成3点伤害。

**原文描述**
3费 未知。【潜行】
自己的回合结束时，若本随从为进化后，则使对手获得『纹章：转动的《命运之轮》·斯洛士』。使本随从消失。
自己的回合开始时，从以下未发动的能力中随机发动1个能力。
（1）回合结束前，使自己的所有手牌的费用-1。
（2）使自己的战场上的所有随从+2/+2。
（3）回复自己的主战者3点生命值。

**结论**
通过

### 10574120 《尽小花·伊鞠》
**PyAST**
```
card 10574120 "尽小花·伊鞠" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        tutor self:deck<Spell> Random(1)
    on_play on(self:board<Spell> All) if is Evolved:
        summon 1 #90074140
    super_evolve:
        tutor self:deck<Spell> distinct Random(2) where prop:Cost = 1
```
**真实效果**
2费 2/2 超越者 随从。【入场曲】选择自己1张手牌送入墓地，从自己牌组随机检索1张法术。自己使用法术时，若自身已进化，召唤1个『伊鞠的小鬼』（90074140）。【超进化时】从自己牌组随机检索2种不同名费用为1的法术。

**原文描述**
2费 未知。【入场曲】选择自己的1张手牌，舍弃该手牌。抽取1张法术。
自己使用法术时，若本随从为进化后，则召唤1个『伊鞠的小鬼』。
【超进化时】抽取2种费用为1的法术。

**结论**
通过

