# Chronicle of Destiny（命运编年史）· 全量检查

> 进度：78 / 78（已完成，通过 72 / 错误 6 / 悬置 0）

---

### 10801110 《自律的圣鸟·汉萨》
**PyAST**
```
card 10801110 "自律的圣鸟·汉萨" (Follower, clan=中立, cost=2, atk=1, life=1, rarity=1):
    evolve:
        buff $self +5/+5
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 1/1 | 【进化时】本随从+5/+5。
**结论**
通过

---

### 10801120 《无尽旅途·蕾娜》
**PyAST**
```
card 10801120 "无尽旅途·蕾娜" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（中立 5费）。
**原文描述**
5费 4/4 | 【入场曲】回复自己1点进化点。
**结论**
通过

---

### 10802110 《激动的欢喜·阿尔菲德》
**PyAST**
```
card 10802110 "激动的欢喜·阿尔菲德" (Follower, clan=中立, cost=4, atk=1, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
    evolve:
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
4费 1/3 | 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。 / 【进化时】本随从获得【疾驰】。
**结论**
通过

---

### 10802310 《救世的英姿》
**PyAST**
```
card 10802310 "救世的英姿" (Spell, clan=中立, cost=3, rarity=2):
    on_play:
        spawn_exact_copy 1 of opponent:hand Random(1) to Hand
        modify_cost $created by -1
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
3费 0/0 | 将对手的手牌中的随机1张卡牌的复制卡牌以非公开形式加入自己的手牌，使其费用-1。抽取1张卡牌。
**结论**
通过

---

### 10803110 《遗忘的纯真·爱卡》
**PyAST**
```
card 10803110 "遗忘的纯真·爱卡" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch Random(1) to Hand
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 2/1 | 【入场曲】将随机1张与本次对战中被破坏的自己的随从同名的卡牌以非公开形式加入手牌。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10803310 《传承的意志》
**PyAST**
```
card 10803310 "传承的意志" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                deal 3 damage to opponent:board<Follower> Random(1)
            option 2:
                reanimate(2) +departed
            option 3:
                buff self:board<Follower> All +1/+0
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 0/0 | 【模式】选择1个能力发动。 / （1）对对手的战场上的随机1个随从造成3点伤害。 / （2）发动【亡者召还_2】。 / （3）使自己的战场上的所有随从+1/+0。
**结论**
通过

---

### 10804110 《阿尔比昂巴哈姆特》
**PyAST**
```
card 10804110 "阿尔比昂巴哈姆特" (Follower, clan=中立, cost=9, atk=13, life=13, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                banish any:board<Follower> other All
            option 2:
                banish any:board<Amulet> All
            option 3:
                banish any:crestarea All
```
**真实效果**
已逐卡阅读 PyAST（中立 9费）。
**原文描述**
9费 13/13 | 【入场曲】【模式】选择1个能力发动。 / （1）使战场上的其他所有随从消失。 / （2）使战场上的所有护符消失。 / （3）使所有纹章消失。
**结论**
通过

---

### 10804120 《高洁的黑翼·奥莉薇》
**PyAST**
```
card 10804120 "高洁的黑翼·奥莉薇" (Follower, clan=中立, cost=9, atk=7, life=7, rarity=4):
    keywords: [ward]
    fanfare:
        recover_sep 2
```
**真实效果**
已逐卡阅读 PyAST（中立 9费）。
**原文描述**
9费 7/7 | 【入场曲】回复自己2点超进化点。 / 【守护】
**结论**
通过

---

### 10811110 《昔日的天秤·马龙》
**PyAST**
```
card 10811110 "昔日的天秤·马龙" (Follower, clan=精灵, cost=7, atk=6, life=6, rarity=1):
    fanfare:
        destroy opponent:board<Follower> Random((count(opponent:board<Follower> All) - count(self:board<Follower> All)))
```
**真实效果**
已逐卡阅读 PyAST（精灵 7费）。
**原文描述**
7费 6/6 | 【入场曲】破坏对手的战场上的随机X个随从。X为「对手的战场上的随从数减去自己的战场上的随从数」。
**结论**
通过

---

### 10811120 《异端隐士·西特拉斯》
**PyAST**
```
card 10811120 "异端隐士·西特拉斯" (Follower, clan=精灵, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 2 #90011110
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 1/1 | 【入场曲】召唤2个『妖精』。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10811130 《忧郁少女·莫埃尔》
**PyAST**
```
card 10811130 "忧郁少女·莫埃尔" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 1/1 | 【入场曲】选择自己的1张手牌，使其返回牌组。抽取1张卡牌。 / 【守护】
**结论**
通过

---

### 10812110 《太古的妖精·露芙蕾》
**PyAST**
```
card 10812110 "太古的妖精·露芙蕾" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    on_statsmodified turn=Self max=1 on($self):
        summon 1 #90011110
    last_words:
        add_to_hand 1 #90011110
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 2/2 | 本随从在战场上获得攻击力或生命值增加时，自己的每回合中可触发1次，召唤1个『妖精』。 / 【谢幕曲】将1张『妖精』加入手牌。
**结论**
错误：`on_statsmodified` 在属性减少时也会触发，原文限定为获得攻击力或生命值增加时。

---

### 10812120 《情念的毒荆·莉柯瑞丝》
**PyAST**
```
card 10812120 "情念的毒荆·莉柯瑞丝" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    keywords: [rush, bane]
    fanfare:
        summon 1 #10813110
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
4费 3/4 | 【入场曲】召唤1个『温柔读心者·米榭儿』。 / 【突进】 / 【毁灭】
**结论**
通过

---

### 10812310 《宁静的孤独》
**PyAST**
```
card 10812310 "宁静的孤独" (Spell, clan=精灵, cost=4, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
4费 0/0 | 选择对手的战场上的1个随从，破坏该随从。回复自己的主战者2点生命值。
**结论**
通过

---

### 10813110 《温柔读心者·米榭儿》
**PyAST**
```
card 10813110 "温柔读心者·米榭儿" (Follower, clan=精灵, cost=6, atk=1, life=1, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #10812120
        grant_keyword barrier to self:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
6费 1/1 | 【入场曲】召唤1个『情念的毒荆·莉柯瑞丝』。使自己的战场上的所有随从获得【屏障】。 / 【守护】
**结论**
通过

---

### 10813310 《水镜的信赖》
**PyAST**
```
card 10813310 "水镜的信赖" (Spell, clan=精灵, cost=5, rarity=3):
    on_play:
        move self:deck<Follower> distinct Random(2) where prop:Cost <= 2 to Board
        buff self:board<Follower> All +1/+1
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
5费 0/0 | 召唤随机2种自己的牌组中费用为2或以下的随从。使自己的战场上的所有随从+1/+1。
**结论**
通过

---

### 10814110 《离合有终·赛德斯&梅希亚》
**PyAST**
```
card 10814110 "离合有终·赛德斯&梅希亚" (Follower, clan=精灵, cost=7, atk=4, life=6, rarity=4):
    keywords: [storm, ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        buff self:board<Follower> other All +1/+1
```
**真实效果**
已逐卡阅读 PyAST（精灵 7费）。
**原文描述**
7费 4/6 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。使自己的战场上的其他所有随从+1/+1。 / 【疾驰】 / 【守护】
**结论**
通过

---

### 10814120 《永恒冰晶·蒂亚》
**PyAST**
```
card 10814120 "永恒冰晶·蒂亚" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [rush]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff self:board<Follower> All +1/+1
    on_statsmodified turn=Self max=1 on($self):
        add_to_hand 1 #90014110
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 2/2 | 【爆能强化_4】使自己的战场上的所有随从+1/+1。 / 【突进】 / 本随从在战场上获得攻击力或生命值增加时，自己的每回合中可触发1次，将1张『冰晶剑士·伊芙』加入手牌。
**结论**
错误：`on_statsmodified` 在属性减少时也会触发，原文限定为获得攻击力或生命值增加时。

---

### 10821110 《武力与治安·娜哈特·娜哈特&宾森特》
**PyAST**
```
card 10821110 "武力与治安·娜哈特·娜哈特&宾森特" (Follower, clan=皇家护卫, cost=7, atk=5, life=4, rarity=1):
    fanfare:
        summon 1 #90021130
        deal 3 damage to opponent:board<Follower> All
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 7费）。
**原文描述**
7费 5/4 | 【入场曲】召唤1个『娜哈特的私兵』。对对手的战场上的所有随从造成3点伤害。 / 【超进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10821120 《寡言的刺客·夏伊莉》
**PyAST**
```
card 10821120 "寡言的刺客·夏伊莉" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [ambush]
    evolve:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 2/1 | 【潜行】 / 【进化时】选择对手的战场上的1个随从，对手的回合结束前，使其获得「无法攻击随从或主战者」。
**结论**
通过

---

### 10821130 《悠久的骑士·莎夏》
**PyAST**
```
card 10821130 "悠久的骑士·莎夏" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #90021120
        grant_keyword rush to $created
    evolve:
        summon 1 #90021120
        grant_keyword ward to $created
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 3/3 | 【入场曲】召唤1个『铁甲骑士』，使其获得【突进】。 / 【进化时】召唤1个『铁甲骑士』，使其获得【守护】。
**结论**
通过

---

### 10822110 《越狱者·卡婕》
**PyAST**
```
card 10822110 "越狱者·卡婕" (Follower, clan=皇家护卫, cost=3, atk=1, life=4, rarity=2):
    on_play turn=Self max=1 on(self:board<Spell> All):
        deal 2 damage to opponent:board<Follower> Random(1)
    evolve:
        add_to_hand 1 #90021350
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 1/4 | 自己使用法术时，自己的每回合中可触发1次，对对手的战场上的随机1个随从造成2点伤害。 / 【进化时】将1张『闪耀的金币』加入手牌。
**结论**
通过

---

### 10822120 《织田信长》
**PyAST**
```
card 10822120 "织田信长" (Follower, clan=皇家护卫, cost=10, atk=10, life=10, rarity=2):
    keywords: [intimidate]
    fanfare:
        deal 6 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 10费）。
**原文描述**
10费 10/10 | 【入场曲】对对手的战场上的所有随从造成6点伤害。 / 【威慑】
**结论**
通过

---

### 10822310 《重历新生》
**PyAST**
```
card 10822310 "重历新生" (Spell, clan=皇家护卫, cost=4, rarity=2):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff opponent:board<Follower> sort=Attack-desc Random(1) -10/-10
            summon 3 #90022110
        else:
            buff opponent:board<Follower> sort=Attack-desc Random(1) -10/-10
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 0/0 | 使对手的战场上的随机1个攻击力最大的随从-10/-10。 / 【爆能强化_6】召唤3个『异形』。
**结论**
通过

---

### 10823110 《冲田总司》
**PyAST**
```
card 10823110 "冲田总司" (Follower, clan=皇家护卫, cost=3, atk=2, life=1, rarity=3):
    keywords: [rush]
    fanfare if ctr:sep >= 1:
        evolve $self
    strike if not is CurrentAttackHitLeader:
        if is Evolved:
            repeat 3 times:
                deal 3 damage to $opposing
        else:
            repeat 1 times:
                deal 3 damage to $opposing
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 2/1 | 【入场曲】若为超进化已解禁的回合，则本随从进化。 / 【突进】 / 【攻击时】若攻击随从，则发动1次「对交战对手造成3点伤害」。若本随从为进化后，则改为发动3次。
**结论**
错误：PyAST 使用 `ctr:sep >= 1`，原文为「若为超进化已解禁的回合」。

---

### 10823310 《相伴相随的日常》
**PyAST**
```
card 10823310 "相伴相随的日常" (Spell, clan=皇家护卫, cost=2, rarity=3):
    on_play:
        if count(self:board All) >= 2:
            modes Sequence(pick=2):
                option 1:
                    deal 4 damage to opponent:board<Follower> Random(1)
                option 2:
                    restore 2 life to self:leader
        else:
            modes Choose(pick=1):
                option 1:
                    deal 4 damage to opponent:board<Follower> Random(1)
                option 2:
                    restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 0/0 | 【模式】选择1个能力发动。若自己的战场上的卡牌的张数为2张或以上，则改为发动所有能力。 / （1）对对手的战场上的随机1个随从造成4点伤害。 / （2）回复自己的主战者2点生命值。
**结论**
通过

---

### 10824110 《天命的子弹·巴妮&巴隆》
**PyAST**
```
card 10824110 "天命的子弹·巴妮&巴隆" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=4):
    keywords: [rush]
    fanfare:
        summon 1 #10824110
        if ctr:match_play >= 20:
            deal 4 damage to opponent:leader
    evolve:
        add_to_hand 1 #90024330
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 4/4 | 【入场曲】召唤1个『天命的子弹·巴妮&巴隆』。【协作_20】对对手的主战者造成4点伤害。 / 【突进】 / 【进化时】将1张『亡命者的枪击』加入手牌。
**结论**
错误：原文为「协作 20」（`ctr:rally >= 20`），PyAST 误写为 `ctr:match_play >= 20`。

---

### 10824120 《焦灼炎将·玛尔斯》
**PyAST**
```
card 10824120 "焦灼炎将·玛尔斯" (Follower, clan=皇家护卫, cost=8, atk=1, life=5, rarity=4):
    keywords: [storm, bane]
    fanfare:
        summon 3 #90021110
    on_enter on(self:board<Follower> All where has trait 士兵):
        buff $trigger +2/+0
        grant_keyword rush to $trigger
        buff $self +1/+0
    super_evolve:
        summon 1 #90021110
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 8费）。
**原文描述**
8费 1/5 | 【入场曲】召唤3个『骑士』。 / 【疾驰】 / 【毁灭】 / 自己的士兵·随从进入战场时，使其+2/+0且获得【突进】。本随从+1/+0。 / 【超进化时】召唤1个『骑士』。
**结论**
通过

---

### 10831110 《森绿的恩惠·喵鲁&圆滚滚2号&吉娜》
**PyAST**
```
card 10831110 "森绿的恩惠·喵鲁&圆滚滚2号&吉娜" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        spellboost self:hand All by 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 2/2 | 【入场曲】选择对手的战场上的1个随从，对其造成1点伤害。使自己的所有手牌发动1次魔力增幅。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10831120 《玛纳利亚书记官·波比》
**PyAST**
```
card 10831120 "玛纳利亚书记官·波比" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    traits: [玛纳利亚]
    fanfare:
        add_to_hand 1 #90031310
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 2/2 | 【入场曲】将1张『玛纳利亚魔弹』加入手牌。
**结论**
通过

---

### 10831310 《暴风破》
**PyAST**
```
card 10831310 "暴风破" (Spell, clan=巫师, cost=1, rarity=1):
    on_spellboost:
        counter X on $self by 1
    on_play:
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
    aura:
        counter X on $self = 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
1费 0/0 | X起始为2。 / 【魔力增幅时】使本卡牌的X+1。 / 选择对手的战场上的1个随从，对其造成X点伤害。
**结论**
通过

---

### 10832110 《快乐绽花·萨米&玛莉》
**PyAST**
```
card 10832110 "快乐绽花·萨米&玛莉" (Follower, clan=巫师, cost=5, atk=1, life=2, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 2
        draw 1 [owner=Opponent]
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 1/2 | 【魔力增幅时】使本卡牌的费用-1。 / 【入场曲】抽取2张卡牌。对手抽取1张卡牌。
**结论**
通过

---

### 10832310 《其乐融融的团聚》
**PyAST**
```
card 10832310 "其乐融融的团聚" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        restore 2 life to self:leader
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 0/0 | 回复自己的主战者2点生命值。使自己的所有手牌发动1次魔力增幅。
**结论**
通过

---

### 10832320 《伏地雷击》
**PyAST**
```
card 10832320 "伏地雷击" (Spell, clan=巫师, cost=5, rarity=2):
    on_play:
        deal 8 damage to opponent:board<Follower> sort=Attack-desc Random(1)
        deal 2 damage to opponent:leader
        pay earth_sigil(2):
            add_to_hand 1 #10832320
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 0/0 | 对对手的战场上的随机1个攻击力最大的随从造成8点伤害。对对手的主战者造成2点伤害。【土之秘术_2】将1张『伏地雷击』加入手牌。
**结论**
通过

---

### 10833110 《玛纳利亚文书官·琪可》
**PyAST**
```
card 10833110 "玛纳利亚文书官·琪可" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=3):
    traits: [玛纳利亚]
    fanfare:
        add_to_hand 2 #90031310
    evolve:
        modify_cost self:hand<Spell> All where has trait 玛纳利亚 by -1
    super_evolve:
        gain_crest #10833110

    crest #10833110 (cost=0):
        on_play on(self:board<Spell> All where has trait 玛纳利亚):
            deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 3/2 | 【入场曲】将2张『玛纳利亚魔弹』加入手牌。 / 【进化时】使自己的手牌中的所有玛纳利亚·法术的费用-1。 / 【超进化时】使自己获得『纹章：玛纳利亚文书官·琪可』。
**结论**
通过

---

### 10833310 《钢铁的小憩》
**PyAST**
```
card 10833310 "钢铁的小憩" (Spell, clan=巫师, cost=3, rarity=3):
    on_spellboost:
        counter X on $self by 1
    on_play:
        draw 2
        if ctr:X >= 5:
            restore 2 life to self:leader
            recover_pp 2
    aura:
        counter X on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 0/0 | X起始为0。 / 【魔力增幅时】使本卡牌的X+1。 / 抽取2张卡牌。若X为5或以上，则回复自己的主战者2点生命值。回复自己2点能量点。
**结论**
通过

---

### 10834110 《恩爱的大地·坦忒拉&拉缇卡》
**PyAST**
```
card 10834110 "恩爱的大地·坦忒拉&拉缇卡" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=4):
    keywords: [storm]
    on_spellboost:
        counter X on $self by 1
    fanfare:
        if ctr:X >= 10:
            add_to_hand 1 #90034340
        if ctr:X >= 20:
            add_to_hand 1 #90034350
    aura:
        counter X on $self = 0
```
**真实效果**
已逐卡阅读 PyAST（巫师 6费）。
**原文描述**
6费 5/5 | X起始为0。 / 【魔力增幅时】使本卡牌的X+1。 / 【入场曲】若X为10或以上，则将1张『苍奏之四』加入手牌。若为20或以上，则将1张『宏大的回归』加入手牌。 / 【疾驰】
**结论**
通过

---

### 10834120 《灾难言灵·洋荷》
**PyAST**
```
card 10834120 "灾难言灵·洋荷" (Follower, clan=巫师, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        summon 2 #90031120
    on_enter on(self:board<Follower> other All):
        grant_keyword rush to $trigger
        spellboost self:hand All by 1
    evolve:
        summon 1 #90031120
```
**真实效果**
已逐卡阅读 PyAST（巫师 7费）。
**原文描述**
7费 5/5 | 【入场曲】召唤2个『守护者巨像』。 / 自己的其他随从进入战场时，使其获得【突进】。使自己的所有手牌发动1次魔力增幅。 / 【进化时】召唤1个『守护者巨像』。
**结论**
通过

---

### 10841110 《狼人族首领·契特》
**PyAST**
```
card 10841110 "狼人族首领·契特" (Follower, clan=龙族, cost=4, atk=1, life=7, rarity=1):
    keywords: [bane, ward]
    fanfare if prop:Life(self:leader) <= 10:
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 1/7 | 【入场曲】若自己的主战者的生命值为10或以下，则本随从进化。 / 【毁灭】 / 【守护】
**结论**
通过

---

### 10841120 《沙尘守宝龙》
**PyAST**
```
card 10841120 "沙尘守宝龙" (Follower, clan=龙族, cost=7, atk=7, life=11, rarity=1):
    keywords: [ward]
    last_words:
        draw 3
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 7/11 | 【守护】 / 【谢幕曲】抽取3张卡牌。
**结论**
通过

---

### 10841130 《沧海之精》
**PyAST**
```
card 10841130 "沧海之精" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #90041130
    evolve:
        gain_crest #10841130

    crest #10841130 (cost=0):
        on_enter on(self:board<Follower> All where has trait 海洋):
            buff $trigger +1/+1
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 1/2 | 【入场曲】将1张『大海虎鲸』加入手牌。 / 【进化时】使自己获得『纹章：沧海之精』。
**结论**
通过

---

### 10842110 《闪耀旋律·莉芙&萝萝》
**PyAST**
```
card 10842110 "闪耀旋律·莉芙&萝萝" (Follower, clan=龙族, cost=5, atk=3, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        summon 1 #10842110
    turn_end turn=Self:
        add_to_hand 1 #90041130
```
**真实效果**
已逐卡阅读 PyAST（龙族 5费）。
**原文描述**
5费 3/4 | 【入场曲】召唤1个『闪耀旋律·莉芙&萝萝』。 / 【突进】 / 自己的回合结束时，将1张『大海虎鲸』加入手牌。
**结论**
通过

---

### 10842120 《满面笑容的烹饪·琪米卡》
**PyAST**
```
card 10842120 "满面笑容的烹饪·琪米卡" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        draw 1
        restore 1 life to self:leader
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 2/1 | 【入场曲】选择自己的1张手牌，舍弃该手牌。抽取1张卡牌。回复自己的主战者1点生命值。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10842310 《末世死化妆》
**PyAST**
```
card 10842310 "末世死化妆" (Spell, clan=龙族, cost=6, rarity=2):
    on_play:
        deal 4 damage to opponent:board<Follower> Random(1)
        deal 4 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 6费）。
**原文描述**
6费 0/0 | 对对手的战场上的随机1个随从造成4点伤害。对对手的主战者造成4点伤害。
**结论**
通过

---

### 10843110 《穹顶的战火·杰亚达》
**PyAST**
```
card 10843110 "穹顶的战火·杰亚达" (Follower, clan=龙族, cost=6, atk=6, life=2, rarity=3):
    keywords: [rush, intimidate]
    strike:
        grant_keyword barrier to $self
        if not is CurrentAttackHitLeader($trigger):
            grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（龙族 6费）。
**原文描述**
6费 6/2 | 【突进】 / 【威慑】 / 【攻击时】本随从获得【屏障】。若攻击随从，则回合结束前，本随从获得「1回合可以攻击2次」。
**结论**
通过

---

### 10843310 《狐火蜃景》
**PyAST**
```
card 10843310 "狐火蜃景" (Spell, clan=龙族, cost=1, rarity=3):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
        spawn 1 #10843310 to Deck
        if overflow:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（龙族 1费）。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从或对手的主战者，对其造成1点伤害。将1张『狐火蜃景』加入牌组。若为【觉醒】，则抽取1张卡牌。
**结论**
通过

---

### 10844110 《反照的赤红·德莱克&亚瑞札特》
**PyAST**
```
card 10844110 "反照的赤红·德莱克&亚瑞札特" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        buff $self +count(card:#10844110@self:board other history=EnteredThisMatch All)/+count(card:#10844110@self:board other history=EnteredThisMatch All)
        if count(card:#10844110@self:board other history=EnteredThisMatch All) >= 2:
            evolve $self
    last_words:
        gain_crest #10844110

    crest #10844110 (cost=0):
        countdown(2)
        last_words:
            add_to_hand 1 #10844110
            set_cost $created to 2
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 4/4 | 【入场曲】本随从+X/+X。若X为2或以上，则本随从进化。X为本次对战中进入战场的自己的其他『反照的赤红·德莱克&亚瑞札特』的张数。 / 【守护】 / 【谢幕曲】使自己获得『纹章：反照的赤红·德莱克&亚瑞札特』。
**结论**
通过

---

### 10844120 《金银绚烂·璐米欧儿&雅尔贞特》
**PyAST**
```
card 10844120 "金银绚烂·璐米欧儿&雅尔贞特" (Follower, clan=龙族, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        select self:hand Choose(2)
        move $selected to Cemetery
        deal 4 damage to opponent:board<Follower> +leader All
    super_evolve:
        draw 3

    accelerate #10844120 (cost=3):
        on_play:
            gain_max_pp 1
```
**真实效果**
已逐卡阅读 PyAST（龙族 8费）。
**原文描述**
8费 6/6 | 【入场曲】选择自己的2张手牌，舍弃这些手牌。对对手的战场上的所有随从和对手的主战者造成4点伤害。 / 【超进化时】抽取3张卡牌。
**结论**
通过

---

### 10851110 《通透的信念·安瑟珠》
**PyAST**
```
card 10851110 "通透的信念·安瑟珠" (Follower, clan=梦魇, cost=4, atk=2, life=3, rarity=1):
    keywords: [storm, ignores ward]
```
**真实效果**
已逐卡阅读 PyAST（梦魇 4费）。
**原文描述**
4费 2/3 | 【疾驰】 / 可以无视【守护】进行攻击。
**结论**
通过

---

### 10851120 《可爱恶魔·莉莉姆》
**PyAST**
```
card 10851120 "可爱恶魔·莉莉姆" (Follower, clan=梦魇, cost=1, atk=1, life=1, rarity=1):
    strike:
        deal 1 damage to any:leader +leader All
    last_words:
        add_to_hand 1 #90051120
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费）。
**原文描述**
1费 1/1 | 【攻击时】对所有主战者造成1点伤害。 / 【谢幕曲】将1张『蝙蝠』加入手牌。
**结论**
通过

---

### 10851130 《兔耳恶魔·莉蜜儿》
**PyAST**
```
card 10851130 "兔耳恶魔·莉蜜儿" (Follower, clan=梦魇, cost=2, atk=1, life=1, rarity=1):
    fanfare if prop:Life(self:leader) > prop:Life(opponent:leader):
        summon 2 #90051120
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 1/1 | 【入场曲】若自己的主战者的生命值大于对手的主战者的生命值，则召唤2个『蝙蝠』。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10852110 《母爱恶魔·菲欧蕾》
**PyAST**
```
card 10852110 "母爱恶魔·菲欧蕾" (Follower, clan=梦魇, cost=6, atk=3, life=5, rarity=2):
    fanfare:
        summon 3 #90051120
    on_enter on(card:#90051120@self:board All):
        grant_keyword rush to $trigger
```
**真实效果**
已逐卡阅读 PyAST（梦魇 6费）。
**原文描述**
6费 3/5 | 【入场曲】召唤3个『蝙蝠』。 / 自己的『蝙蝠』进入战场时，使其获得【突进】。
**结论**
通过

---

### 10852120 《黑暗骑士·玛莎》
**PyAST**
```
card 10852120 "黑暗骑士·玛莎" (Follower, clan=梦魇, cost=5, atk=5, life=4, rarity=2):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to any:leader +leader All
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（梦魇 5费）。
**原文描述**
5费 5/4 | 【入场曲】对对手的战场上的所有随从和所有主战者造成1点伤害。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10852310 《启程的退场》
**PyAST**
```
card 10852310 "启程的退场" (Spell, clan=梦魇, cost=3, rarity=2):
    on_play:
        modes Choose(pick=2):
            option 1:
                deal 1 damage to opponent:leader
            option 2:
                restore 2 life to self:leader
            option 3:
                deal 3 damage to opponent:board<Follower> Random(1)
            option 4:
                gain_shadows 4
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 0/0 | 【模式】选择2个能力发动。 / （1）对对手的主战者造成1点伤害。 / （2）回复自己的主战者2点生命值。 / （3）对对手的战场上的随机1个随从造成3点伤害。 / （4）使自己的墓场+4。
**结论**
通过

---

### 10853110 《诚实的诅咒师·丝姬》
**PyAST**
```
card 10853110 "诚实的诅咒师·丝姬" (Follower, clan=梦魇, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $selected -0/-3
    evolve:
        select self:hand<Follower> Choose(1)
        buff $selected +3/+0
```
**真实效果**
已逐卡阅读 PyAST（梦魇 4费）。
**原文描述**
4费 3/3 | 【入场曲】选择对手的战场上的1个随从，使其-0/-3。 / 【进化时】选择自己的手牌中的1张随从，使其+3/+0。
**结论**
通过

---

### 10853310 《改变的流向》
**PyAST**
```
card 10853310 "改变的流向" (Spell, clan=梦魇, cost=2, rarity=3):
    on_play:
        select self:hand Choose(1)
        return_to_deck $selected
        draw 2
        if ctr:sep >= 1:
            modify_cost $created by -1
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 0/0 | 选择自己的1张手牌，使其返回牌组。抽取2张卡牌。若为超进化已解禁的回合，则使其费用-1。
**结论**
错误：PyAST 使用 `ctr:sep >= 1`，原文为「若为超进化已解禁的回合」。

---

### 10854110 《出发的憧憬·苇剑&武津御》
**PyAST**
```
card 10854110 "出发的憧憬·苇剑&武津御" (Follower, clan=梦魇, cost=8, atk=6, life=5, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                deal 4 damage to opponent:leader
                restore 4 life to self:leader
            option 2:
                deal 5 damage to opponent:board<Follower> All
                recover_ep 1
    evolve:
        modes Choose(pick=1):
            option 1:
                draw 2
            option 2:
                recover_pp 2
```
**真实效果**
已逐卡阅读 PyAST（梦魇 8费）。
**原文描述**
8费 6/5 | 【入场曲】【模式】选择1个能力发动。 / （1）对对手的主战者造成4点伤害。回复自己的主战者4点生命值。 / （2）对对手的战场上的所有随从造成5点伤害。回复自己1点进化点。 / 【进化时】【模式】选择1个能力发动。 / （1）抽取2张卡牌。 / （2）回复自己2点能量点。
**结论**
通过

---

### 10854120 《日月的蔷薇·赛蕾丝》
**PyAST**
```
card 10854120 "日月的蔷薇·赛蕾丝" (Follower, clan=梦魇, cost=5, atk=1, life=4, rarity=4):
    fanfare [necromancy(20)]:
        modify_cost self:hand All where has clan 梦魇 by -2
    clash:
        deal 4 damage to $opposing
    turn_end turn=Self:
        restore 4 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 5费）。
**原文描述**
5费 1/4 | 【入场曲】【唤灵_20】使自己的手牌中的所有梦魇·卡牌的费用-2。 / 【交战时】对交战对手造成4点伤害。 / 自己的回合结束时，回复自己的主战者4点生命值。
**结论**
通过

---

### 10861110 《图书室的魔女·莉莉尤姆》
**PyAST**
```
card 10861110 "图书室的魔女·莉莉尤姆" (Follower, clan=主教, cost=2, atk=2, life=1, rarity=1):
    last_words:
        draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        silence $selected
        deal 2 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 2/1 | 【谢幕曲】抽取1张卡牌。 / 【进化时】选择对手的战场上的1个随从，使其失去所有能力，对其造成2点伤害。
**结论**
通过

---

### 10861120 《勤劳的女祭司·泰瑞莎》
**PyAST**
```
card 10861120 "勤劳的女祭司·泰瑞莎" (Follower, clan=主教, cost=7, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #10061110
        buff $created +2/-2
        grant_keyword storm to $created
```
**真实效果**
已逐卡阅读 PyAST（主教 7费）。
**原文描述**
7费 3/3 | 【入场曲】召唤1个『治愈的修女』，使其+2/-2且获得【疾驰】。
**结论**
通过

---

### 10861130 《亡灵猎人·格兰特》
**PyAST**
```
card 10861130 "亡灵猎人·格兰特" (Follower, clan=主教, cost=5, atk=3, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
5费 3/2 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10862110 《天阳的使徒·艾迪特》
**PyAST**
```
card 10862110 "天阳的使徒·艾迪特" (Follower, clan=主教, cost=8, atk=6, life=7, rarity=2):
    keywords: [ward, aura]
    last_words:
        summon 1 #10862110
        remove_keyword last words from $created
    super_evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
8费 6/7 | 【守护】 / 【灵气】 / 【谢幕曲】召唤1个『天阳的使徒·艾迪特』，使其失去【谢幕曲】。 / 【超进化时】选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10862120 《深渊探究者·维切》
**PyAST**
```
card 10862120 "深渊探究者·维切" (Follower, clan=主教, cost=6, atk=3, life=4, rarity=2):
    keywords: [rush, bane]
    on_super_evolve zone=Hand on(self:board<Follower> All):
        modify_cost $self by -3
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 3/4 | 在手牌中发动。自己的随从超进化时，使本卡牌的费用-3。 / 【突进】 / 【毁灭】
**结论**
通过

---

### 10862310 《威胁的残渣》
**PyAST**
```
card 10862310 "威胁的残渣" (Spell, clan=主教, cost=2, rarity=2):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            banish opponent:board<Follower> All where prop:Life <= 3
        else:
            select opponent:board<Follower> Choose(1) where prop:Life <= 3
            banish $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 选择对手的战场上的1个生命值为3或以下的随从，使其消失。 / 【爆能强化_5】改为使对手的战场上的所有生命值为3或以下的随从消失。
**结论**
通过

---

### 10863110 《圣洁驱魔人·珂蕾特》
**PyAST**
```
card 10863110 "圣洁驱魔人·珂蕾特" (Follower, clan=主教, cost=3, atk=2, life=4, rarity=3):
    keywords: [ward]
    fanfare if count(self:board<Follower> All where is Evolved) >= 1:
        evolve $self
    on_evolve on($self):
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
3费 2/4 | 【入场曲】若自己的战场上有进化后的随从，则本随从进化。 / 【守护】 / 本随从进化时，发动2次「对对手的战场上的随机1个随从造成1点伤害」。
**结论**
通过

---

### 10863210 《同窗好友》
**PyAST**
```
card 10863210 "同窗好友" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(2)
    turn_end turn=Self:
        draw 1
        if count(self:board<Follower> All where is SuperEvolved) >= 1:
            restore 2 life to self:leader
        elif count(self:board<Follower> All where is Evolved) >= 1:
            restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 【吟唱_2】 / 自己的回合结束时，抽取1张卡牌。若自己的战场上有进化后的随从，则回复自己的主战者1点生命值。若自己的战场上有超进化后的随从，则改为回复2点。
**结论**
通过

---

### 10864110 《飞跃的姐妹·贝尔迪俪亚&卡诗黛儿》
**PyAST**
```
card 10864110 "飞跃的姐妹·贝尔迪俪亚&卡诗黛儿" (Follower, clan=主教, cost=7, atk=4, life=4, rarity=4):
    fanfare:
        move self:deck<Follower> Random(1) where prop:Cost <= 2 to Board
        super_evolve $created
    super_evolve:
        gain_crest #10864110

    crest #10864110 (cost=0):
        strike on(self:board<Follower> All where is SuperEvolved) if not is CurrentAttackHitLeader($trigger):
            grant_keyword max_attacks_per_turn(2) to self:board<Follower> All [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（主教 7费）。
**原文描述**
7费 4/4 | 【入场曲】召唤随机1个自己的牌组中费用为2或以下的随从，使其超进化。 / 【超进化时】使自己获得『纹章：飞跃的姐妹·贝尔迪俪亚&卡诗黛儿』。
**结论**
通过

---

### 10864120 《希望的光彩·莉迪耶尔》
**PyAST**
```
card 10864120 "希望的光彩·莉迪耶尔" (Follower, clan=主教, cost=5, atk=2, life=4, rarity=4):
    on_play:
        deal 3 damage to $self
    fanfare:
        modes Choose(pick=1):
            option 1:
                deal 3 damage to opponent:board<Follower> All
            option 2:
                deal 3 damage to opponent:leader
            option 3:
                restore 3 life to self:leader
    evolve:
        gain_crest #10864120

    crest #10864120 (cost=0):
        countdown(1)
        last_words:
            summon 1 #10864120
            evolve $created
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
5费 2/4 | 【入场曲】【模式】选择1个能力发动。对本随从造成3点伤害。 / （1）对对手的战场上的所有随从造成3点伤害。 / （2）对对手的主战者造成3点伤害。 / （3）回复自己的主战者3点生命值。 / 【进化时】使自己获得『纹章：希望的光彩·莉迪耶尔』。
**结论**
通过

---

### 10871110 《满溢的幸福·库伦特司》
**PyAST**
```
card 10871110 "满溢的幸福·库伦特司" (Follower, clan=超越者, cost=7, atk=7, life=7, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #10871110
        remove_keyword last words from $created
```
**真实效果**
已逐卡阅读 PyAST（超越者 7费）。
**原文描述**
7费 7/7 | 【守护】 / 【谢幕曲】召唤1个『满溢的幸福·库伦特司』，使其失去【谢幕曲】。
**结论**
通过

---

### 10871120 《过度守护者·莉欧娜》
**PyAST**
```
card 10871120 "过度守护者·莉欧娜" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    super_evolve:
        select self:board<Follower> other Choose(1)
        grant_keyword ambush to $selected
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 2/2 | 【守护】 / 【超进化时】选择自己的战场上的1个其他随从，使其获得【潜行】。
**结论**
通过

---

### 10871130 《器械操纵者·吉尔克》
**PyAST**
```
card 10871130 "器械操纵者·吉尔克" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch Random(1) where has trait 创造物 to Hand
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费）。
**原文描述**
1费 1/1 | 【入场曲】将随机1张与本次对战中被破坏的自己的创造物·随从同名的卡牌以非公开形式加入手牌。
**结论**
通过

---

### 10872110 《人造的馈赠·蕾拉》
**PyAST**
```
card 10872110 "人造的馈赠·蕾拉" (Follower, clan=超越者, cost=4, atk=6, life=4, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #90071140
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 6/4 | 【突进】 / 【谢幕曲】将1张『古老的创造物』加入手牌。
**结论**
通过

---

### 10872120 《门扉接续者·拉姿莉》
**PyAST**
```
card 10872120 "门扉接续者·拉姿莉" (Follower, clan=超越者, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #90071160
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 3/3 | 【入场曲】将1张『绚烂的创造物』加入手牌。
**结论**
通过

---

### 10872310 《纯净无垢的日常》
**PyAST**
```
card 10872310 "纯净无垢的日常" (Spell, clan=超越者, cost=3, rarity=2):
    on_play:
        draw 2
        if ctr:sep >= 1:
            restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 0/0 | 抽取2张卡牌。若为超进化已解禁的回合，则回复自己的主战者2点生命值。
**结论**
错误：PyAST 使用 `ctr:sep >= 1`，原文为「若为超进化已解禁的回合」。

---

### 10873110 《知恩图报·米莉亚姆》
**PyAST**
```
card 10873110 "知恩图报·米莉亚姆" (Follower, clan=超越者, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        summon 1 #90071160
```
**真实效果**
已逐卡阅读 PyAST（超越者 7费）。
**原文描述**
7费 5/5 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。召唤1个『绚烂的创造物』。
**结论**
通过

---

### 10873310 《开辟未来》
**PyAST**
```
card 10873310 "开辟未来" (Spell, clan=超越者, cost=3, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
        if count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) >= 3:
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 0/0 | 选择对手的战场上的1个随从，对其造成6点伤害。若本次对战中进入战场的自己的创造物·随从的种类为3种或以上，则回复自己1点进化点。
**结论**
通过

---

### 10874110 《决断的交错·亚修雷&莉缇雅》
**PyAST**
```
card 10874110 "决断的交错·亚修雷&莉缇雅" (Follower, clan=超越者, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            select opponent:board<Follower> Choose(1)
            grant_keyword ward to $selected
            evolve $self
            grant_keyword storm to $self
        else:
            select opponent:board<Follower> Choose(1)
            grant_keyword ward to $selected
    on_evolve on($self):
        destroy opponent:board<Follower> Random(2) where has ward
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费）。
**原文描述**
5费 5/5 | 【入场曲】选择对手的战场上的1个随从，使其获得【守护】。 / 【爆能强化_9】本随从进化。本随从获得【疾驰】。 / 本随从进化时，破坏对手的战场上的随机2个拥有【守护】的随从。
**结论**
通过

---

### 10874120 《你的前辈·欧丝》
**PyAST**
```
card 10874120 "你的前辈·欧丝" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #90071130
    evolve:
        select self:board<Follower> other Choose(1) where not is Evolved
        evolve $selected
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 2/2 | 【入场曲】将1张『解析的创造物』加入手牌。 / 【进化时】选择自己的战场上的1个进化前的其他随从，使其进化。
**结论**
通过
