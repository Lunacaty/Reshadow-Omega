# Apocalypse Pact（天启契约）· 全量检查

> 进度：76 / 76（已完成，通过 72 / 错误 4 / 悬置 0）

---

### 10601110 《浑浊之民》
**PyAST**
```
card 10601110 "浑浊之民" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    last_words:
        deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 2/1 | 【谢幕曲】对对手的主战者造成1点伤害。
**结论**
通过

---

### 10601120 《匍匐的异类》
**PyAST**
```
card 10601120 "匍匐的异类" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=1):
    keywords: [bane]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（中立 5费）。
**原文描述**
5费 4/4 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。 / 【毁灭】
**结论**
通过

---

### 10602210 《被侵略的世界》
**PyAST**
```
card 10602210 "被侵略的世界" (Amulet, clan=中立, cost=3, rarity=2):
    engage [engage(0)]:
        select self:hand Choose(1)
        transform $selected into copy of opponent:deck Random(1)
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
3费 0/0 | 【启动】选择自己的1张手牌，使其变身为对手的牌组中的随机1张卡牌的复制卡牌。
**结论**
通过

---

### 10603110 《彷徨于黑暗之兽》
**PyAST**
```
card 10603110 "彷徨于黑暗之兽" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=3):
    fanfare:
        modes Random(pick=3) grant_to=$self:
            option 1:
                grant_keyword storm to $self
            option 2:
                grant_keyword bane to $self
            option 3:
                grant_keyword intimidate to $self
            option 4:
                grant_keyword drain to $self
            option 5:
                grant_keyword aura to $self
            option 6:
                grant_keyword barrier to $self
```
**真实效果**
已逐卡阅读 PyAST（中立 6费）。
**原文描述**
6费 3/3 | 【入场曲】本随从获得【疾驰】【毁灭】【威慑】【虹吸】【灵气】【屏障】中随机3个能力。
**结论**
通过

---

### 10603210 《黑暗次元》
**PyAST**
```
card 10603210 "黑暗次元" (Amulet, clan=中立, cost=4, rarity=3):
    countdown(2)
    turn_end turn=Self:
        deal 2 damage to any:board<Follower> All where not has trait 侵蚀者
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
4费 0/0 | 【吟唱_2】 / 自己的回合结束时，对战场上的所有非侵蚀者随从造成2点伤害。
**结论**
通过

---

### 10604110 《恐惧的象征·欧米伽奥提普》
**PyAST**
```
card 10604110 "恐惧的象征·欧米伽奥提普" (Follower, clan=中立, cost=9, atk=4, life=4, rarity=4):
    traits: [侵蚀者]
    fanfare:
        modes Random(pick=2):
            option 1:
                destroy opponent:board<Follower> Random(1)
            option 2:
                deal 2 damage to opponent:leader
            option 3:
                recover_pp 2
            option 4:
                buff $self +4/+4
                invoke_ability OnPlay on $self
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（中立 9费）。
**原文描述**
9费 4/4 | 【入场曲】从以下能力中随机发动2个能力。 / （1）破坏对手的战场上的随机1个随从。 / （2）对对手的主战者造成2点伤害。 / （3）回复自己2点能量点。 / （4）本随从+4/+4。发动本随从的【入场曲】。 / 【超进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10611110 《慈育的森民》
**PyAST**
```
card 10611110 "慈育的森民" (Follower, clan=精灵, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        add_to_hand 1 #90011120
    evolve:
        summon 1 #90011120
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
4费 4/4 | 【入场曲】将1张『新绿的妖精』加入手牌。 / 【进化时】召唤1个『新绿的妖精』。
**结论**
通过

---

### 10611120 《伊甸之猴》
**PyAST**
```
card 10611120 "伊甸之猴" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    fanfare [combo(3)]:
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 3/3 | 【入场曲】【连击_3】本随从进化。
**结论**
通过

---

### 10611310 《天枪授予》
**PyAST**
```
card 10611310 "天枪授予" (Spell, clan=精灵, cost=7, rarity=1):
    traits: [侵蚀者]
    on_play:
        deal 4 damage to opponent:board<Follower> All
        summon 2 #90011120
```
**真实效果**
已逐卡阅读 PyAST（精灵 7费）。
**原文描述**
7费 0/0 | 对对手的战场上的所有随从造成4点伤害。召唤2个『新绿的妖精』。
**结论**
通过

---

### 10612110 《慈颜的拥趸》
**PyAST**
```
card 10612110 "慈颜的拥趸" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #90011120
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 1/2 | 【入场曲】将1张『新绿的妖精』加入手牌。
**结论**
通过

---

### 10612120 《咆哮狼人》
**PyAST**
```
card 10612120 "咆哮狼人" (Follower, clan=精灵, cost=6, atk=5, life=3, rarity=2):
    keywords: [storm]
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
6费 5/3 | 【疾驰】
**结论**
通过

---

### 10612310 《向女王献花》
**PyAST**
```
card 10612310 "向女王献花" (Spell, clan=精灵, cost=5, rarity=2):
    on_evolve zone=Hand on(self:board<Follower> All):
        modify_cost $self by -1
    on_play:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
5费 0/0 | 在手牌中发动。自己的随从进化时，使本卡牌的费用-1。 / 抽取2张卡牌。
**结论**
通过

---

### 10613110 《慈惠的心腹》
**PyAST**
```
card 10613110 "慈惠的心腹" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        summon 1 #90011120
    on_evolve on(self:board<Follower> All):
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
5费 5/5 | 【入场曲】召唤1个『新绿的妖精』。 / 自己的随从进化时，回复自己的主战者1点生命值。
**结论**
通过

---

### 10613310 《慈爱的天枪》
**PyAST**
```
card 10613310 "慈爱的天枪" (Spell, clan=精灵, cost=3, rarity=3):
    traits: [侵蚀者]
    on_play:
        modes Choose(pick=1):
            option 1:
                destroy opponent:board<Follower> sort=Attack-desc Random(1)
            option 2:
                summon 1 #90011120
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 0/0 | 【模式】选择1个能力发动。 / （1）破坏对手的战场上的随机1个攻击力最大的随从。 / （2）召唤1个『新绿的妖精』。
**结论**
通过

---

### 10614110 《慈爱的凛华·奥尔提雅》
**PyAST**
```
card 10614110 "慈爱的凛华·奥尔提雅" (Follower, clan=精灵, cost=8, atk=7, life=7, rarity=4):
    fanfare:
        summon 3 #90011120
    aura:
        grant_keyword max_attacks_per_turn(2) to $self
    super_evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（精灵 8费）。
**原文描述**
8费 7/7 | 【入场曲】召唤3个『新绿的妖精』。 / 1回合可以攻击2次。 / 【超进化时】选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10614120 《古旧天枪·萨莎妮德》
**PyAST**
```
card 10614120 "古旧天枪·萨莎妮德" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    traits: [侵蚀者]
    keywords: [drain]
    fanfare:
        pay faith(10):
            add_to_hand 1 #90014330
            grant_counter_ability to faith:
                on_evolve on(self:board<Follower> All):
                    deal 1 damage to opponent:leader

    faith #10614120 (cost=0):
        on_evolve on(self:board<Follower> All):
            gain_faith 1
        aura:
            counter faith on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 1/1 | 【入场曲】信仰值-10，将1张『天枪深渊』加入手牌。使自己的信仰获得「自己的随从进化时，对对手的主战者造成1点伤害」。 / 【虹吸】
**结论**
通过

---

### 10621110 《勇烈的士兵》
**PyAST**
```
card 10621110 "勇烈的士兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            buff $self +1/+1
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 2/2 | 【爆能强化_3】本随从+1/+1。 / 【突进】
**结论**
通过

---

### 10621120 《懒惰女仆》
**PyAST**
```
card 10621120 "懒惰女仆" (Follower, clan=皇家护卫, cost=4, atk=3, life=5, rarity=1):
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        tutor self:deck<Follower> Random(2) where has clan 皇家护卫
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 3/5 | 【入场曲】选择自己的1张手牌，使其返回牌组。抽取2张皇家护卫·随从。
**结论**
通过

---

### 10621310 《天剑授予》
**PyAST**
```
card 10621310 "天剑授予" (Spell, clan=皇家护卫, cost=5, rarity=1):
    traits: [侵蚀者]
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 3 #10621110
            buff $created +2/+2
        else:
            summon 3 #10621110
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 0/0 | 召唤3个『勇烈的士兵』。 / 【爆能强化_7】使其+2/+2。
**结论**
通过

---

### 10622110 《忠烈的近卫兵》
**PyAST**
```
card 10622110 "忠烈的近卫兵" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +2/+2
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 3/3 | 【爆能强化_4】本随从+2/+2。 / 【守护】 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10622120 《猫人水手》
**PyAST**
```
card 10622120 "猫人水手" (Follower, clan=皇家护卫, cost=8, atk=6, life=6, rarity=2):
    keywords: [storm]
    fanfare:
        destroy opponent:board<Follower> All where prop:Life = 1
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 8费）。
**原文描述**
8费 6/6 | 【入场曲】破坏对手的战场上的所有生命值为1的随从。 / 【疾驰】
**结论**
通过

---

### 10622310 《威风的行军》
**PyAST**
```
card 10622310 "威风的行军" (Spell, clan=皇家护卫, cost=1, rarity=2):
    on_play [enhance(3)]:
        if ctr:pp_at_play >= 3:
            gain_crest #10622310
            delay_countdown self:crestarea All where named "Majestic Conquest" by 2
        else:
            gain_crest #10622310

    crest #10622310 (cost=0):
        countdown(2)
        on_play on(self:board All where is Enhanced):
            summon 1 #10621110
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费）。
**原文描述**
1费 0/0 | 使自己获得『纹章：威风的行军』。 / 【爆能强化_3】使自己的『纹章：威风的行军』的倒计数+2。
**结论**
错误：`named "Majestic Conquest"` 使用了英文名而非中文纹章名「威风的行军」（或 `base_card_id==10622310`）。

---

### 10623110 《暴烈的参谋》
**PyAST**
```
card 10623110 "暴烈的参谋" (Follower, clan=皇家护卫, cost=4, atk=2, life=1, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            recover_pp 3
            add_to_hand 1 #10621110
        else:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 2/1 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。 / 【爆能强化_6】回复自己3点能量点。将1张『勇烈的士兵』加入手牌。
**结论**
通过

---

### 10623310 《惨烈的天剑》
**PyAST**
```
card 10623310 "惨烈的天剑" (Spell, clan=皇家护卫, cost=1, rarity=3):
    traits: [侵蚀者]
    on_play [enhance(3)]:
        if ctr:pp_at_play >= 3:
            modes Sequence(pick=2):
                option 1:
                    draw 1
                option 2:
                    deal 3 damage to opponent:board<Follower> Random(1)
        else:
            modes Choose(pick=1):
                option 1:
                    draw 1
                option 2:
                    deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费）。
**原文描述**
1费 0/0 | 【模式】选择1个能力发动。 / （1）抽取1张卡牌。 / （2）对对手的战场上的随机1个随从造成3点伤害。 / 【爆能强化_3】改为发动所有能力。
**结论**
通过

---

### 10624110 《惨烈的剑王·罗德诺艾尔四世》
**PyAST**
```
card 10624110 "惨烈的剑王·罗德诺艾尔四世" (Follower, clan=皇家护卫, cost=6, atk=4, life=5, rarity=4):
    fanfare [enhance(7), enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #10621110
            grant_keyword bane to $created
            summon 1 #10621110
            grant_keyword drain to $created
            summon 1 #10621110
            grant_keyword storm to $created
        elif ctr:pp_at_play >= 7:
            summon 1 #10621110
            grant_keyword bane to $created
            summon 1 #10621110
            grant_keyword drain to $created
        else:
            summon 1 #10621110
            grant_keyword bane to $created
    super_evolve:
        buff self:board<Follower> other All +1/+1
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 6费）。
**原文描述**
6费 4/5 | 【入场曲】召唤1个『勇烈的士兵』，使其获得【毁灭】。 / 【爆能强化_7】召唤1个『勇烈的士兵』，使其获得【虹吸】。 / 【爆能强化_8】召唤1个『勇烈的士兵』，使其获得【疾驰】。 / 【超进化时】使自己的战场上的其他所有随从+1/+1。
**结论**
通过

---

### 10624120 《古旧天剑·伊德梅塔》
**PyAST**
```
card 10624120 "古旧天剑·伊德梅塔" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=4):
    traits: [侵蚀者]
    fanfare:
        add_to_hand 1 #90024320
    evolve:
        pay faith(5):
            grant_counter_ability to faith:
                on_play on(self:board All where is Enhanced):
                    buff self:board<Follower> All +1/+1

    faith #10624120 (cost=0):
        on_play on(self:board All where is Enhanced):
            gain_faith 1
        aura:
            counter faith on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 1/2 | 【入场曲】将1张『天剑深渊』加入手牌。 / 【进化时】信仰值-5，使自己的信仰获得「自己通过【爆能强化】使用卡牌时，使自己的战场上的所有随从+1/+1」。
**结论**
通过

---

### 10631110 《天晶魔手》
**PyAST**
```
card 10631110 "天晶魔手" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1):
    traits: [侵蚀者]
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
1费 1/1 | 【突进】
**结论**
通过

---

### 10631120 《空想的图书管理员》
**PyAST**
```
card 10631120 "空想的图书管理员" (Follower, clan=巫师, cost=6, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #10002120
    super_evolve:
        grant_keyword rush to self:board<Follower> other All
```
**真实效果**
已逐卡阅读 PyAST（巫师 6费）。
**原文描述**
6费 2/2 | 【入场曲】召唤1个『商队猛犸象』。 / 【超进化时】使自己的战场上的其他所有随从获得【突进】。
**结论**
通过

---

### 10631310 《天晶授予》
**PyAST**
```
card 10631310 "天晶授予" (Spell, clan=巫师, cost=2, rarity=1):
    traits: [侵蚀者]
    on_play:
        summon 2 #10631110
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 0/0 | 召唤2个『天晶魔手』。
**结论**
通过

---

### 10632110 《魔境的学生》
**PyAST**
```
card 10632110 "魔境的学生" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        summon 2 #10631110
    on_enter on(card:#10631110@self:board All):
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 3/4 | 【入场曲】召唤2个『天晶魔手』。 / 自己的『天晶魔手』进入战场时，回复自己的主战者1点生命值。
**结论**
通过

---

### 10632120 《冒险魔导书》
**PyAST**
```
card 10632120 "冒险魔导书" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #10632120
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 3/3 | 【爆能强化_6】召唤2个『冒险魔导书』。 / 【突进】 / 【谢幕曲】使自己的所有手牌发动1次魔力增幅。
**结论**
通过

---

### 10632310 《正常的侵蚀》
**PyAST**
```
card 10632310 "正常的侵蚀" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        select card:#10631110@self:board Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
1费 0/0 | 选择自己的战场上的1个『天晶魔手』，破坏该随从。抽取2张卡牌。
**结论**
通过

---

### 10633110 《魔醉的教师》
**PyAST**
```
card 10633110 "魔醉的教师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        summon 2 #10631110
    evolve:
        buff card:#10631110@self:board All +1/+0
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 3/4 | 【入场曲】召唤2个『天晶魔手』。 / 【进化时】使自己的战场上的所有『天晶魔手』+1/+0。
**结论**
通过

---

### 10633310 《魔恋的天晶》
**PyAST**
```
card 10633310 "魔恋的天晶" (Spell, clan=巫师, cost=4, rarity=3):
    traits: [侵蚀者]
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            modes Sequence(pick=2):
                option 1:
                    summon 1 #10631110
                    buff $created +1/+0
                    grant_keyword storm to $created
                option 2:
                    summon 2 #10631110
                    buff $created +1/+0
        else:
            modes Choose(pick=1):
                option 1:
                    summon 1 #10631110
                    buff $created +1/+0
                    grant_keyword storm to $created
                option 2:
                    summon 2 #10631110
                    buff $created +1/+0
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 0/0 | 【模式】选择1个能力发动。 / （1）召唤1个『天晶魔手』，使其+1/+0且获得【疾驰】。 / （2）召唤2个『天晶魔手』，使其+1/+0。 / 【爆能强化_6】改为发动所有能力。
**结论**
通过

---

### 10634110 《魔恋的爱慕·希姆》
**PyAST**
```
card 10634110 "魔恋的爱慕·希姆" (Follower, clan=巫师, cost=3, atk=1, life=2, rarity=4):
    keywords: [drain]
    fanfare:
        summon 2 #10631110
    super_evolve:
        gain_crest #10634110

    crest #10634110 (cost=0):
        strike on(card:#10631110@self:board All):
            buff $trigger +1/+0
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 1/2 | 【入场曲】召唤2个『天晶魔手』。 / 【虹吸】 / 【超进化时】使自己获得『纹章：魔恋的爱慕·希姆』。
**结论**
通过

---

### 10634120 《古旧天晶·卡卢基典瑟拉》
**PyAST**
```
card 10634120 "古旧天晶·卡卢基典瑟拉" (Follower, clan=巫师, cost=10, atk=5, life=5, rarity=4):
    traits: [侵蚀者]
    on_enter zone=Hand on(card:#10631110@self:board All):
        modify_cost $self by -1
    fanfare:
        summon 2 #10631110
        grant_keyword storm to $created
    evolve:
        add_to_hand 1 #90034330

    faith #10634120 (cost=0):
        on_enter on(card:#10631110@self:board All):
            gain_faith 1
        aura:
            counter faith on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（巫师 10费）。
**原文描述**
10费 5/5 | 在手牌中发动。自己的『天晶魔手』进入战场时，使本卡牌的费用-1。 / 【入场曲】召唤2个『天晶魔手』，使其获得【疾驰】。 / 【进化时】将1张『天晶深渊』加入手牌。
**结论**
通过

---

### 10641110 《决断的龙人》
**PyAST**
```
card 10641110 "决断的龙人" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
    last_words:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（龙族 3费）。
**原文描述**
3费 2/3 | 【入场曲】选择自己的1张手牌，舍弃该手牌。 / 【谢幕曲】抽取2张卡牌。
**结论**
通过

---

### 10641120 《熟透的海鱼》
**PyAST**
```
card 10641120 "熟透的海鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #10641120
    last_words:
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 2/2 | 【爆能强化_6】召唤2个『熟透的海鱼』。 / 【谢幕曲】回复自己的主战者1点生命值。
**结论**
通过

---

### 10641310 《天刀授予》
**PyAST**
```
card 10641310 "天刀授予" (Spell, clan=龙族, cost=4, rarity=1):
    traits: [侵蚀者]
    on_discard on($self) if prop:Cost = 4:
        add_to_hand 1 #10641310
        set_cost $created to 2
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 0/0 | 本卡牌被舍弃时，若本卡牌的费用为4，则将1张『天刀授予』加入手牌，使其费用变为2。 / 选择自己的战场上的1个随从，使其+2/+2。
**结论**
通过

---

### 10642110 《果断的剑圣》
**PyAST**
```
card 10642110 "果断的剑圣" (Follower, clan=龙族, cost=4, atk=4, life=5, rarity=2):
    keywords: [rush, barrier]
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 4/5 | 【入场曲】选择自己的1张手牌，舍弃该手牌。 / 【突进】 / 【屏障】
**结论**
通过

---

### 10642120 《尖刺龙》
**PyAST**
```
card 10642120 "尖刺龙" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=2):
    turn_end turn=Self:
        evolve $self
    on_evolve on($self):
        deal 3 damage to opponent:board<Follower> +leader All
```
**真实效果**
已逐卡阅读 PyAST（龙族 8费）。
**原文描述**
8费 5/5 | 自己的回合结束时，本随从进化。 / 本随从进化时，对对手的战场上的所有随从和对手的主战者造成3点伤害。
**结论**
通过

---

### 10642310 《赤流》
**PyAST**
```
card 10642310 "赤流" (Spell, clan=龙族, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        move $selected to Cemetery
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（龙族 1费）。
**原文描述**
1费 0/0 | 选择自己的1张手牌，舍弃该手牌。选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10643110 《隔断的龙斗士》
**PyAST**
```
card 10643110 "隔断的龙斗士" (Follower, clan=龙族, cost=6, atk=6, life=9, rarity=3):
    keywords: [ward, barrier]
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        deal 6 damage to opponent:board<Follower> Random(1)
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 6费）。
**原文描述**
6费 6/9 | 【入场曲】选择自己的1张手牌，舍弃该手牌。对对手的战场上的随机1个随从造成6点伤害。 / 【守护】 / 【屏障】 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10643310 《断头的天刀》
**PyAST**
```
card 10643310 "断头的天刀" (Spell, clan=龙族, cost=7, rarity=3):
    traits: [侵蚀者]
    on_discard on($self):
        if prop:Cost = 7:
            add_to_hand 1 #10643310
            set_cost $created to 5
        if prop:Cost = 5:
            add_to_hand 1 #10643310
            set_cost $created to 3
    on_play:
        deal prop:Cost damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 0/0 | 本卡牌被舍弃时，若本卡牌的费用为7，则将1张『断头的天刀』加入手牌，使其费用变为5。若为5，则将1张『断头的天刀』加入手牌，使其费用变为3。 / 对对手的战场上的所有随从造成X点伤害，X为本卡牌的费用。
**结论**
通过

---

### 10644110 《断头的斩姬·相枛津》
**PyAST**
```
card 10644110 "断头的斩姬·相枛津" (Follower, clan=龙族, cost=7, atk=5, life=4, rarity=4):
    keywords: [storm, bane, aura]
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        add_to_hand 2 #10642310
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 5/4 | 【入场曲】选择自己的1张手牌，舍弃该手牌。将2张『赤流』加入手牌。 / 【疾驰】 / 【毁灭】 / 【灵气】
**结论**
通过

---

### 10644120 《古旧天刀·波菈莱》
**PyAST**
```
card 10644120 "古旧天刀·波菈莱" (Follower, clan=龙族, cost=2, atk=0, life=2, rarity=4):
    traits: [侵蚀者]
    keywords: [bane]
    on_discard on($self):
        summon 1 #10644120
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            add_to_hand 1 #90044330
    super_evolve:
        add_to_hand 3 #90044330
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 0/2 | 本卡牌被舍弃时，召唤1个『古旧天刀·波菈莱』。 / 【毁灭】 / 【进化时】将1张『天刀深渊』加入手牌。 / 【超进化时】改为3张。
**结论**
通过

---

### 10651110 《渴望的恶魔》
**PyAST**
```
card 10651110 "渴望的恶魔" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    last_words:
        draw 1
        deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 2/2 | 【谢幕曲】抽取1张卡牌。对自己的主战者造成1点伤害。
**结论**
通过

---

### 10651120 《逃避幽灵者》
**PyAST**
```
card 10651120 "逃避幽灵者" (Follower, clan=梦魇, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    last_words:
        add_to_hand 1 #90051130
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 3/2 | 【突进】 / 【谢幕曲】将1张『怨灵』加入手牌。
**结论**
通过

---

### 10651310 《天眼授予》
**PyAST**
```
card 10651310 "天眼授予" (Spell, clan=梦魇, cost=3, rarity=1):
    traits: [侵蚀者]
    on_play:
        draw 2
        pay shadow(4):
            restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 0/0 | 抽取2张卡牌。【唤灵_4】回复自己的主战者2点生命值。
**结论**
通过

---

### 10652110 《渴欲的唤灵师》
**PyAST**
```
card 10652110 "渴欲的唤灵师" (Follower, clan=梦魇, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            reanimate(9) +departed
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 3/3 | 【爆能强化_8】发动【亡者召还_9】。 / 【守护】
**结论**
通过

---

### 10652120 《失恋恶魔》
**PyAST**
```
card 10652120 "失恋恶魔" (Follower, clan=梦魇, cost=4, atk=4, life=5, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（梦魇 4费）。
**原文描述**
4费 4/5 | 【爆能强化_7】本随从获得【疾驰】。 / 【进化时】选择对手的战场上的1个随从，对其造成4点伤害。
**结论**
通过

---

### 10652310 《“最强”的诱惑》
**PyAST**
```
card 10652310 "“最强”的诱惑" (Spell, clan=梦魇, cost=7, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        spawn_exact_copy 1 of $selected to Board
```
**真实效果**
已逐卡阅读 PyAST（梦魇 7费）。
**原文描述**
7费 0/0 | 选择对手的战场上的1个随从，使其消失，召唤对应数量的复制随从。
**结论**
通过

---

### 10653110 《渴命的破坏者》
**PyAST**
```
card 10653110 "渴命的破坏者" (Follower, clan=梦魇, cost=5, atk=3, life=3, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        if is selected:
            destroy $selected
            evolve $self
    on_evolve on($self):
        summon 1 #90051120
        evolve $created
```
**真实效果**
已逐卡阅读 PyAST（梦魇 5费）。
**原文描述**
5费 3/3 | 【入场曲】选择自己的战场上的1个其他随从，若成功选择，则破坏该随从。本随从进化。 / 本随从进化时，召唤1个『蝙蝠』，使其进化。
**结论**
通过

---

### 10653310 《枯渴的天眼》
**PyAST**
```
card 10653310 "枯渴的天眼" (Spell, clan=梦魇, cost=3, rarity=3):
    traits: [侵蚀者]
    on_play:
        modes Choose(pick=1):
            option 1:
                recover_ep 1
            option 2:
                deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 0/0 | 【模式】选择1个能力发动。 / （1）回复自己1点进化点。 / （2）对对手的战场上的所有随从造成2点伤害。
**结论**
通过

---

### 10654110 《枯渴的魔神·阿尔弭斯》
**PyAST**
```
card 10654110 "枯渴的魔神·阿尔弭斯" (Follower, clan=梦魇, cost=9, atk=10, life=10, rarity=4):
    keywords: [aura, cannot_destroy]
    clash:
        destroy $opposing
    super_evolve:
        grant_keyword max_attacks_per_turn(3) to $self
```
**真实效果**
已逐卡阅读 PyAST（梦魇 9费）。
**原文描述**
9费 10/10 | 【灵气】 / 不会被能力破坏。 / 【交战时】破坏交战对手。 / 【超进化时】本随从获得「1回合可以攻击3次」。
**结论**
通过

---

### 10654120 《古旧天眼·比芭提》
**PyAST**
```
card 10654120 "古旧天眼·比芭提" (Follower, clan=梦魇, cost=4, atk=3, life=3, rarity=4):
    traits: [侵蚀者]
    fanfare [necromancy(4)]:
        evolve $self
    on_evolve on($self):
        add_to_hand 1 #90054330
```
**真实效果**
已逐卡阅读 PyAST（梦魇 4费）。
**原文描述**
4费 3/3 | 【入场曲】【唤灵_4】本随从进化。 / 本随从进化时，将1张『天眼深渊』加入手牌。
**结论**
通过

---

### 10661110 《崇奉的懦者》
**PyAST**
```
card 10661110 "崇奉的懦者" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    keywords: [bane, ward]
    on_enter on($self):
        restore 2 life to self:leader

    crystallize #10661110 (cost=2):
        countdown(3)
        last_words:
            summon 1 #10661110
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
5费 4/5 | 本随从进入战场时，回复自己的主战者2点生命值。 / 【毁灭】 / 【守护】
**结论**
通过

---

### 10661210 《污浊的圣水》
**PyAST**
```
card 10661210 "污浊的圣水" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(3)
    last_words:
        draw 1
        destroy opponent:board<Follower> Random(1)
    engage [engage(1)]:
        advance_countdown $self by 1
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 【吟唱_3】 / 【谢幕曲】抽取1张卡牌。破坏对手的战场上的随机1个随从。 / 费用1【启动】本护符的倒计数-1。
**结论**
通过

---

### 10661310 《天书授予》
**PyAST**
```
card 10661310 "天书授予" (Spell, clan=主教, cost=3, rarity=1):
    traits: [侵蚀者]
    on_play:
        tutor self:deck<Amulet> Random(2)
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
3费 0/0 | 抽取2张护符。
**结论**
通过

---

### 10662110 《崇敬的涂描者》
**PyAST**
```
card 10662110 "崇敬的涂描者" (Follower, clan=主教, cost=4, atk=5, life=3, rarity=2):
    keywords: [rush, bane]

    crystallize #10662110 (cost=1):
        countdown(3)
        last_words:
            summon 1 #10662110
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
4费 5/3 | 【突进】 / 【毁灭】
**结论**
通过

---

### 10662120 《飞马骑手》
**PyAST**
```
card 10662120 "飞马骑手" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        summon 1 #90061110
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 5/5 | 【入场曲】召唤1个『神圣猎鹰』。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10662210 《救赎的圣典》
**PyAST**
```
card 10662210 "救赎的圣典" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(4)
    last_words:
        draw 2
        deal 2 damage to opponent:board<Follower> All
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 【吟唱_4】 / 【谢幕曲】抽取2张卡牌。对对手的战场上的所有随从造成2点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 10663110 《崇拜的圣骑士》
**PyAST**
```
card 10663110 "崇拜的圣骑士" (Follower, clan=主教, cost=6, atk=2, life=4, rarity=3):
    keywords: [bane, aura]
    fanfare:
        summon 1 #10663110
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected

    crystallize #10663110 (cost=1):
        countdown(3)
        last_words:
            summon 1 #10663110
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 2/4 | 【入场曲】召唤1个『崇拜的圣骑士』。 / 【毁灭】 / 【灵气】 / 【进化时】选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10663210 《崇高的天书》
**PyAST**
```
card 10663210 "崇高的天书" (Amulet, clan=主教, cost=4, rarity=3):
    traits: [侵蚀者]
    fanfare:
        select any:board other Choose(1)
        destroy $selected
        if exists($selected where is Amulet):
            recover_pp 2
    countdown(2)
    last_words:
        spawn_copy 1 of self:cemetery<Amulet> history=DestroyedThisMatch Random(1) where (is HasLastWords and prop:BaseCost <= 2) to Board
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
4费 0/0 | 【入场曲】选择战场上的1张其他卡牌，破坏该卡牌。若选择了自己的护符，则回复自己2点能量点。 / 【吟唱_2】 / 【谢幕曲】召唤随机1张与本次对战中被破坏的「原始费用为2或以下的拥有【谢幕曲】的自己的护符」同名的护符。
**结论**
错误：原文限定「若选择了自己的护符」，PyAST 仅判断 `is Amulet`（破坏敌方护符也会回费）。

---

### 10664110 《崇高的憎恶·康蒂玛》
**PyAST**
```
card 10664110 "崇高的憎恶·康蒂玛" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        spawn_copy 1 of self:cemetery<Amulet> history=DestroyedThisMatch distinct Random(2) where (is HasLastWords and prop:BaseCost <= 2) to Board
    super_evolve:
        select any:board other Choose(1)
        destroy $selected
        if exists($selected where is Amulet):
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
4费 3/3 | 【入场曲】召唤随机2种与本次对战中被破坏的「原始费用为2或以下的拥有【谢幕曲】的自己的护符」同名的护符各1张。 / 【超进化时】选择战场上的1张其他卡牌，破坏该卡牌。若选择了自己的护符，则对对手的战场上的所有随从造成3点伤害。
**结论**
错误：原文限定「若选择了自己的护符」，PyAST 仅判断 `is Amulet`（破坏敌方护符也会触发 AOE）。

---

### 10664120 《古旧天书·莲妥丝》
**PyAST**
```
card 10664120 "古旧天书·莲妥丝" (Follower, clan=主教, cost=9, atk=9, life=9, rarity=4):
    traits: [侵蚀者]
    keywords: [ward]
    fanfare:
        select any:board other Choose(3)
        destroy $selected
    turn_end turn=Self:
        pay faith(10):
            add_to_hand 1 #90064320

    faith #10664120 (cost=0):
        on_destroy on(self:board<Amulet> All):
            gain_faith 1
        aura:
            counter faith on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（主教 9费）。
**原文描述**
9费 9/9 | 【入场曲】选择战场上的3张其他卡牌，破坏这些卡牌。 / 【守护】 / 自己的回合结束时，信仰值-10，将1张『天书深渊』加入手牌。
**结论**
通过

---

### 10671110 《低劣的玩具》
**PyAST**
```
card 10671110 "低劣的玩具" (Follower, clan=超越者, cost=6, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        draw 3

    accelerate #10671110 (cost=2):
        on_play:
            summon 1 #10671110
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 1/3 | 【入场曲】抽取3张卡牌。 / 【守护】
**结论**
通过

---

### 10671120 《聪明的创造者》
**PyAST**
```
card 10671120 "聪明的创造者" (Follower, clan=超越者, cost=6, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #90073110
        grant_keyword bane to $created
        grant_keyword ward to $created
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 1/1 | 【入场曲】召唤1个『毁灭创造物α』，使其获得【毁灭】和【守护】。
**结论**
通过

---

### 10671310 《天斧授予》
**PyAST**
```
card 10671310 "天斧授予" (Spell, clan=超越者, cost=2, rarity=1):
    traits: [侵蚀者]
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if count(self:board<Follower> All where prop:BaseCost >= 5) >= 1:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 0/0 | 选择对手的战场上的1个随从，对其造成4点伤害。若自己的战场上有原始费用为5或以上的随从，则抽取1张卡牌。
**结论**
通过

---

### 10672110 《拙劣的人偶》
**PyAST**
```
card 10672110 "拙劣的人偶" (Follower, clan=超越者, cost=5, atk=2, life=1, rarity=2):
    fanfare:
        summon 1 #10672110
        evolve $created
        evolve $self

    accelerate #10672110 (cost=3):
        on_play:
            summon 2 #10672110
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费）。
**原文描述**
5费 2/1 | 【入场曲】召唤1个『拙劣的人偶』，该随从和本随从进化。
**结论**
通过

---

### 10672120 《胆小鬼先锋》
**PyAST**
```
card 10672120 "胆小鬼先锋" (Follower, clan=超越者, cost=4, atk=1, life=1, rarity=2):
    keywords: [ambush]
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 1/1 | 【入场曲】选择对手的战场上的1个生命值为3或以下的随从，使其消失。 / 【潜行】
**结论**
通过

---

### 10672310 《平庸的制图》
**PyAST**
```
card 10672310 "平庸的制图" (Spell, clan=超越者, cost=6, rarity=2):
    on_play:
        summon 1 #10673110
        summon 1 #10671110
        summon 1 #10672110
        buff $created +0/+1
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 0/0 | 召唤1个『愚劣的兵器』和1个『低劣的玩具』和1个『拙劣的人偶』，使其+0/+1。
**结论**
错误：原文为使召唤的 3 个随从全部 +0/+1，PyAST 仅 `buff $created +0/+1`（只 buff 最后一个）。

---

### 10673110 《愚劣的兵器》
**PyAST**
```
card 10673110 "愚劣的兵器" (Follower, clan=超越者, cost=8, atk=3, life=4, rarity=3):
    fanfare:
        summon 2 #10673110
    turn_end turn=Self:
        deal 3 damage to opponent:board<Follower> All split
    evolve:
        deal 3 damage to opponent:board<Follower> All split

    accelerate #10673110 (cost=4):
        on_play:
            summon 1 #10673110
```
**真实效果**
已逐卡阅读 PyAST（超越者 8费）。
**原文描述**
8费 3/4 | 【入场曲】召唤2个『愚劣的兵器』。 / 自己的回合结束时，对对手的战场上的所有随从分配3点伤害。 / 【进化时】对对手的战场上的所有随从分配3点伤害。
**结论**
通过

---

### 10673310 《恶劣的天斧》
**PyAST**
```
card 10673310 "恶劣的天斧" (Spell, clan=超越者, cost=3, rarity=3):
    traits: [侵蚀者]
    on_enter zone=Hand on(self:board<Follower> All where prop:BaseCost >= 5):
        modify_cost $self by -1 [dur=ThisTurn]
    on_play:
        evolve self:board<Follower> Random(1) where (not is Evolved and prop:BaseCost >= 5)
        deal 6 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 0/0 | 在手牌中发动。自己的原始费用为5或以上的随从进入战场时，回合结束前，使本卡牌的费用-1。 / 使自己的战场上的随机1个「原始费用为5或以上的进化前的随从」进化。对对手的战场上的随机1个随从造成6点伤害。
**结论**
通过

---

### 10674110 《恶劣的纯心·卡密希拉》
**PyAST**
```
card 10674110 "恶劣的纯心·卡密希拉" (Follower, clan=超越者, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        summon 1 #10671110
        summon 1 #10672110
    on_enter on(self:board<Follower> other All where prop:BaseCost >= 5):
        evolve $trigger
    super_evolve:
        deal count(self:board<Follower> All where prop:BaseCost >= 5) damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 7费）。
**原文描述**
7费 6/6 | 【入场曲】召唤1个『低劣的玩具』和1个『拙劣的人偶』。 / 自己的原始费用为5或以上的其他随从进入战场时，使其进化。 / 【超进化时】对对手的主战者造成X点伤害。X为自己的战场上的原始费用为5或以上的随从的张数。
**结论**
通过

---

### 10674120 《古旧天斧·尤泽塔》
**PyAST**
```
card 10674120 "古旧天斧·尤泽塔" (Follower, clan=超越者, cost=2, atk=2, life=1, rarity=4):
    traits: [侵蚀者]
    keywords: [rush]
    fanfare if count(self:board<Follower> All where prop:BaseCost >= 5) >= 1:
        add_to_hand 1 #90074320
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 2/1 | 【入场曲】若自己的战场上有原始费用为5或以上的随从，则将1张『天斧深渊』加入手牌。 / 【突进】
**结论**
通过
