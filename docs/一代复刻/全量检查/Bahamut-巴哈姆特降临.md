# Bahamut-巴哈姆特降临 全量检查报告

### 100211050 《忍者大师》
**PyAST**
```
card 100211050 "忍者大师" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=1):
    keywords: [ambush]
```
**真实效果**
潜行（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡，潜行效果与原版一致）。

### 100414020 《炽热吐息》
**PyAST**
```
card 100414020 "炽热吐息" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
选择1个敌方场上的随从，对其造成2点伤害（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 100713010 《咏唱：圣兽之誓》
**PyAST**
```
card 100713010 "咏唱：圣兽之誓" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900711020
```
**真实效果**
倒数2；谢幕曲：召唤1个 #900711020（神圣猎鹰）（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 101341030 《大召唤师·伊拉斯莫斯》
**PyAST**
```
card 101341030 "大召唤师·伊拉斯莫斯" (Follower, clan=巫师, cost=8, atk=5, life=6, rarity=4):
    turn_end turn=Self:
        deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
自己的回合结束时，随机对1个敌方场上的随从造成5点伤害（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 101541030 《普鲁托》
**PyAST**
```
card 101541030 "普鲁托" (Follower, clan=死灵术士, cost=8, atk=1, life=1, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $self +prop:Attack($selected)/+prop:Life($selected)
        destroy $selected
```
**真实效果**
入场曲：选择1个敌方场上的随从，使自身获得等同于该随从攻击力与生命值的增益，并破坏该随从（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 101641030 《魔兽支配者》
**PyAST**
```
card 101641030 "魔兽支配者" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=4):
    turn_start turn=Self:
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
            buff $self -2/-0
```
**真实效果**
自己的回合开始时，如果自己主战者未处于复仇状态，则对自己主战者造成2点伤害，并使自身获得-2/-0（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 102131020 《神箭手·塞尔文》
**PyAST**
```
card 102131020 "神箭手·塞尔文" (Follower, clan=精灵, cost=6, atk=4, life=6, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if prop:Attack($selected) <= 3:
            bounce $selected
        else:
            grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
入场曲：选择1个敌方场上的随从，如果其攻击力<=3，则将其回手；否则使其获得“无法攻击”直到敌方回合结束（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 103011030 《迷你哥布林法师》
**PyAST**
```
card 103011030 "迷你哥布林法师" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Cost == 2
```
**真实效果**
入场曲：从自己牌库中随机检索1张费用为2的随从卡加入手牌。
**原文描述**
入场曲 随机将1张费用为2的随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

### 103011040 《赛克杜尔》
**PyAST**
```
card 103011040 "赛克杜尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where (prop:Cost >= 5 and has clan 中立)) > 0:
            buff $self +2/+2
```
**真实效果**
入场曲：如果自己场上有费用>=5的中立随从，则使自身获得+2/+2。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103011050 《圣言天使》
**PyAST**
```
card 103011050 "圣言天使" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
入场曲：选择1个敌方场上的随从或敌方主战者，对其造成1点伤害。
**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从1点伤害。
**结论**
通过

### 103011060 《汉萨》
**PyAST**
```
card 103011060 "汉萨" (Follower, clan=中立, cost=2, atk=0, life=2, rarity=1):
    fanfare:
        buff $self +maxof prop:Attack (opponent:board<Follower> All)/+0
```
**真实效果**
入场曲：使自身获得+X/+0，X为敌方场上随从的最大攻击力。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103012020 《战乙女之枪》
**PyAST**
```
card 103012020 "战乙女之枪" (Amulet, clan=中立, cost=2, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has clan 中立):
        buff $trigger +1/+0
```
**真实效果**
自己回合中，每当自己的中立随从进入战场时，使其获得+1/+0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103021020 《历战佣兵·菲娜》
**PyAST**
```
card 103021020 "历战佣兵·菲娜" (Follower, clan=中立, cost=5, atk=4, life=5, rarity=2):
```
**真实效果**
无效果（白板）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述（且 PyAST 为空，疑似缺失进化时效果）。

### 103021030 《圣弓天使·莉莉耶尔》
**PyAST**
```
card 103021030 "圣弓天使·莉莉耶尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
无效果（白板）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述（且 PyAST 为空，疑似缺失进化时效果）。

### 103021040 《霸食帝·凯加》
**PyAST**
```
card 103021040 "霸食帝·凯加" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900021010
```
**真实效果**
入场曲：将1张 #900021010（绝世大萝卜）加入手牌。
**原文描述**
入场曲 增加1张绝世大萝卜卡片到手牌中。
**结论**
通过

### 103024010 《冰狱的呼唤》
**PyAST**
```
card 103024010 "冰狱的呼唤" (Spell, clan=中立, cost=5, rarity=1):
    on_play [enhance(8)]:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if ctr:pp_at_play >= 8:
            add_to_hand 1 #900041010
```
**真实效果**
爆能强化8：破坏1个敌方随从；如果使用时PP>=8，则将1张 #900041010（撒旦的仆从）加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103031010 《乌列尔》
**PyAST**
```
card 103031010 "乌列尔" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
入场曲：从自己牌库中随机检索1张护符卡加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103031020 《哥布林狩猎者·汀娜》
**PyAST**
```
card 103031020 "哥布林狩猎者·汀娜" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=3):
```
**真实效果**
无效果（白板）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述（且 PyAST 为空，疑似缺失进化时效果）。

### 103031030 《哥布林狩猎者·路西乌斯》
**PyAST**
```
card 103031030 "哥布林狩猎者·路西乌斯" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=3):
    fanfare:
        deal 1 damage to self:board<Follower> other All where prop:Cost >= 2
        deal 2 damage to self:board<Follower> other All where prop:Cost == 1
```
**真实效果**
入场曲：对其他所有费用>=2的己方随从造成1点伤害，对其他所有费用==1的己方随从造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103041010 《巴哈姆特》
**PyAST**
```
card 103041010 "巴哈姆特" (Follower, clan=中立, cost=10, atk=13, life=13, rarity=4):
    fanfare:
        destroy self:board<Follower> other All
        destroy opponent:board<Follower> All
        destroy self:board<Amulet> other All
        destroy opponent:board<Amulet> All
    turn_start turn=Self:
        if count(opponent:board<Follower> All) >= 2:
            grant_keyword cannot_attack_leaders to $self
        else:
            remove_keyword cannot_attack_leaders from $self
```
**真实效果**
入场曲：破坏双方场上所有其他随从和所有护符。自己回合开始时，如果敌方场上随从数>=2，则自身获得“无法攻击主战者”；否则移除“无法攻击主战者”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103041020 《撒哈利尔》
**PyAST**
```
card 103041020 "撒哈利尔" (Follower, clan=中立, cost=7, atk=4, life=4, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 中立
        move $selected to Board
        grant_keyword rush to $selected
        grant_ability to $selected:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
入场曲：选择手牌中1张中立随从卡将其置入战场，使其获得突进，并赋予其“自己回合结束时，返回手牌”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103111030 《妖精骑士》
**PyAST**
```
card 103111030 "妖精骑士" (Follower, clan=精灵, cost=4, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
突进；入场曲：将1张 #900111010（妖精）加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103111040 《森林之魂》
**PyAST**
```
card 103111040 "森林之魂" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900114020
```
**真实效果**
谢幕曲：将1张 #900114020（精灵的诅咒）加入手牌。
**原文描述**
谢幕曲 增加1张精灵的诅咒卡片到手牌中。
**结论**
通过

### 103111050 《猫人族少女》
**PyAST**
```
card 103111050 "猫人族少女" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
```
**真实效果**
入场曲：如果本回合已使用卡片数>=2（含本卡>=3），则使自身获得+1/+1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103111060 《森之巨灵》
**PyAST**
```
card 103111060 "森之巨灵" (Follower, clan=精灵, cost=7, atk=1, life=7, rarity=1):
    keywords: [ward]
    fanfare:
        buff $self +(count(self:hand All) - 1)/+0
```
**真实效果**
守护；入场曲：使自身获得+(自己手牌数-1)/+0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103114020 《缠绕树藤》
**PyAST**
```
card 103114020 "缠绕树藤" (Spell, clan=精灵, cost=1, rarity=1):
    on_play [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        if ctr:pp_at_play >= 5:
            destroy $selected
        else:
            debuff $selected -10/-0 [dur=ThisTurn]
```
**真实效果**
爆能强化5：选择1个敌方随从，如果使用时PP>=5，则破坏该随从；否则使其在本回合获得-10/-0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103121020 《天马精灵》
**PyAST**
```
card 103121020 "天马精灵" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
```
**真实效果**
入场曲：选择1个敌方随从，将其生命值变为1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103121030 《冰晶光芒·莉莉》
**PyAST**
```
card 103121030 "冰晶光芒·莉莉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900311010
```
**真实效果**
爆能强化6：入场曲，如果使用时PP>=6，选择1个敌方随从，将其变身为 #900311010（雪人）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103121040 《精灵王子·莱昂内尔》
**PyAST**
```
card 103121040 "精灵王子·莱昂内尔" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand Choose(1) where (has clan 精灵 and prop:Cost <= 4)
        set_cost $selected to 0
```
**真实效果**
入场曲：选择手牌中1张费用<=4的精灵卡，使其费用变为0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103124010 《竖剑成树》
**PyAST**
```
card 103124010 "竖剑成树" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        if ctr:combo >= 3:
            select opponent:board Choose(1) where ((has kind Follower and prop:Cost <= 5) or has kind Amulet)
            destroy $selected
        else:
            select opponent:board<Follower> Choose(1) where prop:Cost <= 2
            destroy $selected
```
**真实效果**
如果本回合已使用卡片数>=2（含本卡>=3），则破坏1个费用<=5的敌方随从或1个敌方护符；否则破坏1个费用<=2的敌方随从。
**原文描述**
破坏1个费用为2以下的敌方随从。
本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本破坏1个费用2以下的随从转变为破坏1个费用5以下的敌方随从或1个敌方的护符。
**结论**
通过

### 103131020 《宝石精灵》
**PyAST**
```
card 103131020 "宝石精灵" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=3):
    on_enter on(self:board<Follower> other All):
        grant_keyword rush to $trigger
```
**真实效果**
每当其他己方随从进入战场时，使其获得突进。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103131030 《马赫斯》
**PyAST**
```
card 103131030 "马赫斯" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
守护；入场曲：如果本回合已使用卡片数>=2（含本卡>=3），则对所有敌方随从和敌方主战者造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103134010 《塞尔文的号令》
**PyAST**
```
card 103134010 "塞尔文的号令" (Spell, clan=精灵, cost=3, rarity=3):
    on_play [enhance(8)]:
        summon 1 #900134010
        if ctr:pp_at_play >= 8:
            add_to_hand 1 #102131020
            set_cost self:hand<Follower> All where base_card_id==102131020 to 0
```
**真实效果**
召唤1个 #900134010（翱翔的猎鹰）；爆能强化8：如果使用时PP>=8，将1张 #102131020（神箭手·塞尔文）加入手牌，并使其费用变为0。
**原文描述**
召唤1只翱翔的猎鹰到战场上。
爆能强化 8； 随后，增加1张神箭手·塞尔文卡片到手牌中，并使该卡片的费用转变为0。
**结论**
通过

### 103141010 《远古之森的白狼》
**PyAST**
```
card 103141010 "远古之森的白狼" (Follower, clan=精灵, cost=8, atk=4, life=4, rarity=4):
    keywords: [rush]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                discover 1 from self:deck<Follower> sort=BaseCost-desc Random(1) offer=1 to Hand where (has clan 精灵 and base_card_id != 103141010)
                set_cost $created to 0
                lose_this_ability
```
**真实效果**
突进；谢幕曲：赋予自己主战者“下个自己回合开始时，从自己牌库中随机检索1张除远古之森的白狼以外基础费用最高的精灵随从卡加入手牌，使其费用变为0，然后失去此能力”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103211030 《雷霆枪士》
**PyAST**
```
card 103211030 "雷霆枪士" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
```
**真实效果**
突进。
**原文描述**
突进
**结论**
通过

### 103211040 《蛇腹剑女仆》
**PyAST**
```
card 103211040 "蛇腹剑女仆" (Follower, clan=皇室护卫, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
入场曲：如果自己场上有指挥官随从，则对所有敌方随从造成1点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103211050 《武士》
**PyAST**
```
card 103211050 "武士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) >= 3:
            buff $self +1/+1
            grant_keyword bane to $self
```
**真实效果**
入场曲：如果敌方场上随从数>=3，则使自身获得+1/+1与必杀。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103211060 《侠客》
**PyAST**
```
card 103211060 "侠客" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1):
    clash:
        draw 1
```
**真实效果**
交战时：抽1张牌。
**原文描述**
交战时 抽取1张卡片。
**结论**
通过

### 103214020 《忍者艺术》
**PyAST**
```
card 103214020 "忍者艺术" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play [enhance(8)]:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if ctr:pp_at_play >= 8:
            summon 1 #100211050
```
**真实效果**
选择1个敌方随从，对其造成4点伤害；爆能强化8：如果使用时PP>=8，则召唤1个 #100211050（忍者大师）。
**原文描述**
给予1个敌方的随从4点伤害。
爆能强化 8； 随后，召唤1个忍者大师到战场上。
**结论**
通过

### 103221020 《苍穹提督·莫妮卡》
**PyAST**
```
card 103221020 "苍穹提督·莫妮卡" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        summon 1 #900211010
```
**真实效果**
入场曲：召唤1个 #900211010（骑士）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103221030 《骑士团副队长·格尔德》
**PyAST**
```
card 103221030 "骑士团副队长·格尔德" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
入场曲：如果自己场上有指挥官随从，则使自身获得+1/+0与守护。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103221040 《雷维翁斥侯·杰诺》
**PyAST**
```
card 103221040 "雷维翁斥侯·杰诺" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=2):
    traits: [雷维翁]
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_ability to $self:
                last_words:
                    summon 2 #900211010
```
**真实效果**
突进；爆能强化6：入场曲，如果使用时PP>=6，赋予自身“谢幕曲：召唤2个 #900211010（骑士）”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103224010 《旋风刃》
**PyAST**
```
card 103224010 "旋风刃" (Spell, clan=皇室护卫, cost=5, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        deal prop:Attack($selected) damage to self:board<Follower> other All
        deal prop:Attack($selected) damage to opponent:board<Follower> All
```
**真实效果**
选择1个己方随从，对其他所有己方随从和所有敌方随从造成等同于该随从攻击力的伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103231020 《白银骑士·艾蜜莉亚》
**PyAST**
```
card 103231020 "白银骑士·艾蜜莉亚" (Follower, clan=皇室护卫, cost=4, atk=3, life=5, rarity=3):
    fanfare:
        add_to_hand 1 #103221030
        if count(opponent:board<Follower> All) >= 3:
            set_cost self:hand<Follower> All where base_card_id==103221030 to 0
```
**真实效果**
入场曲：将1张 #103221030（骑士团副队长·格尔德）加入手牌；如果敌方场上随从数>=3，则使手牌中所有骑士团副队长·格尔德费用变为0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103231030 《猎龙者》
**PyAST**
```
card 103231030 "猎龙者" (Follower, clan=皇室护卫, cost=8, atk=3, life=8, rarity=3):
    keywords: [rush, bane]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
突进、必杀；攻击时：如果本次攻击目标不是主战者，则对敌方主战者造成等同于自身攻击力的伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103233010 《天空城》
**PyAST**
```
card 103233010 "天空城" (Amulet, clan=皇室护卫, cost=3, rarity=3):
    countdown(15)
    on_enter turn=Self on(self:board<Follower> All):
        advance_countdown $self by 1
    last_words:
        buff self:board<Follower> All where has clan 皇室护卫 +1/+1
        grant_keyword storm to self:board<Follower> All where has clan 皇室护卫
```
**真实效果**
倒数15；自己回合中，每当己方随从进入战场时，使自身倒数减少1；谢幕曲：使所有己方皇室护卫随从获得+1/+1与疾驰。
**原文描述**
吟唱 15
每当有随从进入自己的战场时，这个护符减少1回合吟唱。
谢幕曲 给予自己的皇家护卫随从全体+1/+1与疾驰 效果。
**结论**
通过

### 103241010 《雷维翁剑士·阿尔贝尔》
**PyAST**
```
card 103241010 "雷维翁剑士·阿尔贝尔" (Follower, clan=皇室护卫, cost=5, atk=3, life=5, rarity=4):
    traits: [雷维翁]
    keywords: [storm]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            grant_keyword max_attacks_per_turn(2) to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
疾驰；爆能强化9：入场曲，如果使用时PP>=9，使自身获得每回合可攻击2次，且本回合内受到的所有伤害变为0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103311030 《马纳历亚巫术师·克雷格》
**PyAST**
```
card 103311030 "马纳历亚巫术师·克雷格" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand<Follower> Choose(1) where has state HasOnSpellboost
        spellboost $selected by 2
```
**真实效果**
入场曲：选择手牌中1张具有魔力增幅的随从卡，使其魔力增幅2次。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103311040 《时光巫女》
**PyAST**
```
card 103311040 "时光巫女" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        grant_ability to $self:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
入场曲：赋予自身光环“自己主战者受到的所有伤害变为0”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103311050 《巨眼观察者》
**PyAST**
```
card 103311050 "巨眼观察者" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=1):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
魔力增幅时：使自身费用-1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103311060 《剑刃魔法师》
**PyAST**
```
card 103311060 "剑刃魔法师" (Follower, clan=巫师, cost=6, atk=2, life=2, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
疾驰；魔力增幅时：使自身费用-1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103314010 《破魔的术式》
**PyAST**
```
card 103314010 "破魔的术式" (Spell, clan=巫师, cost=3, rarity=1):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
        else:
            select opponent:board<Follower> Choose(1) where prop:Cost <= 3
            destroy $selected
```
**真实效果**
破坏1个费用<=3的敌方随从；爆能强化5：如果使用时PP>=5，改为破坏1个敌方随从或1个敌方护符。
**原文描述**
破坏1个费用为3以下的敌方随从。
爆能强化 5； 由原本破坏费用为3以下的随从，转变为破坏任何1个敌方的随从或1个敌方的护符。
**结论**
通过

### 103321020 《灾祸巫女》
**PyAST**
```
card 103321020 "灾祸巫女" (Follower, clan=巫师, cost=6, atk=5, life=4, rarity=2):
    fanfare:
        add_to_hand 1 #900314030
```
**真实效果**
入场曲：将1张 #900314030（crimson_sorcery / 绯红术式）加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103321030 《矮人炼金术师》
**PyAST**
```
card 103321030 "矮人炼金术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900312010
```
**真实效果**
入场曲：将1张 #900312010（大地之魔片）加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103321040 《神秘探求者·克拉克》
**PyAST**
```
card 103321040 "神秘探求者·克拉克" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        spellboost self:hand<Follower> All by 2
```
**真实效果**
入场曲：使自己手牌中所有随从卡魔力增幅2次。
**原文描述**
入场曲 使手牌中全部有魔力增幅 效果的随从，发动2次魔力增幅 。
**结论**
通过

### 103324010 《符文魔贯炮》
**PyAST**
```
card 103324010 "符文魔贯炮" (Spell, clan=巫师, cost=4, rarity=2):
    on_evolve on(self:hand):
        set_cost $self to 1
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        deal 2 damage to opponent:leader
```
**真实效果**
手牌中时，每当自己随从进化时，使自身费用变为1；使用时，对1个敌方随从和敌方主战者造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103331020 《马纳历亚公主·安》
**PyAST**
```
card 103331020 "马纳历亚公主·安" (Follower, clan=巫师, cost=8, atk=3, life=3, rarity=3):
    fanfare:
        summon 1 #900334030
        evolve $created
```
**真实效果**
入场曲：召唤1个 #900334030（安的大英灵）并使其进化。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103331030 《禁忌的研究者》
**PyAST**
```
card 103331030 "禁忌的研究者" (Follower, clan=巫师, cost=6, atk=3, life=5, rarity=3):
    on_destroy turn=Self on(opponent:board<Follower> All):
        summon 1 #900333010
    turn_end turn=Self:
        if count(self:board<Amulet> All where has trait 土之印) > 0:
            pay earth_sigil(1):
                destroy opponent:board<Follower> Random(1)
```
**真实效果**
自己回合中，每当敌方随从被破坏时，召唤1个 #900333010（僵尸）。自己回合结束时，如果自己场上有土之印护符，消耗1个土之印，随机破坏1个敌方随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103334010 《伊拉斯莫斯的秘密仪式》
**PyAST**
```
card 103334010 "伊拉斯莫斯的秘密仪式" (Spell, clan=巫师, cost=3, rarity=3):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #101341030
        else:
            deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
随机对1个敌方随从造成5点伤害；爆能强化9：如果使用时PP>=9，改为召唤1个 #101341030（大召唤师·伊拉斯莫斯）。
**原文描述**
给予随机1个敌方的随从5点伤害。
爆能强化 9； 不会给予伤害，转变为召唤1个大召唤师·伊拉斯莫斯到战场上。
**结论**
通过

### 103341010 《次元魔女·桃乐丝》
**PyAST**
```
card 103341010 "次元魔女·桃乐丝" (Follower, clan=巫师, cost=9, atk=5, life=5, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        banish self:hand All
        draw 5
        spellboost self:hand All by 5
```
**真实效果**
魔力增幅时：使自身费用-1。入场曲：消灭自己所有手牌，抽5张牌，并使手牌中所有牌魔力增幅5次。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103411030 《阴险的翼龙》
**PyAST**
```
card 103411030 "阴险的翼龙" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=1):
    last_words:
        add_to_hand 1 #100414020
```
**真实效果**
谢幕曲：将1张 #100414020（炽热吐息）加入手牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103411040 《狮鹫兽骑士》
**PyAST**
```
card 103411040 "狮鹫兽骑士" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        select self:hand sort=Cost First(1)
        discard $selected
```
**真实效果**
入场曲：选择1个敌方随从，对其造成2点伤害，并舍弃手牌中费用最低的1张牌。
**原文描述**
入场曲 给予1个敌方的随从2点伤害，并随机舍弃1张手牌中费用最低的卡片。
**结论**
通过

### 103411050 《驯龙师》
**PyAST**
```
card 103411050 "驯龙师" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if overflow:
            select self:board<Follower> other Choose(1)
            buff $selected +1/+1
```
**真实效果**
入场曲：如果处于觉醒状态，选择1个其他己方随从，使其获得+1/+1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103411060 《煌牙战士·基德》
**PyAST**
```
card 103411060 "煌牙战士·基德" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=1):
    on_discard on($self):
        summon 1 #103411060
```
**真实效果**
当自身被舍弃时，召唤1个 #103411060（煌牙战士·基德）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103412020 《龙爪项链》
**PyAST**
```
card 103412020 "龙爪项链" (Amulet, clan=龙, cost=5, rarity=1):
    aura:
        damage_modifier DealtDelta amount=1 mask=All increase on self:board<Follower> All
        damage_modifier DealtDelta amount=1 mask=All increase on self:leader
        damage_modifier DealtDelta amount=1 mask=All increase on self:board<Amulet> All
```
**真实效果**
光环：自己的随从、主战者和护符造成的所有伤害+1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103421020 《翼龙骑士·叶花》
**PyAST**
```
card 103421020 "翼龙骑士·叶花" (Follower, clan=龙, cost=3, atk=2, life=1, rarity=2):
    keywords: [not_be_attacked]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword storm to $self
```
**真实效果**
无法被攻击；爆能强化7：入场曲，如果使用时PP>=7，使自身获得+2/+2与疾驰。
**原文描述**
无法对这个随从进行攻击。
入场曲 爆能强化 7； 获得+2/+2与疾驰 效果。
**结论**
通过

### 103421030 《辉石龙》
**PyAST**
```
card 103421030 "辉石龙" (Follower, clan=龙, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        select self:hand sort=Cost First(1)
        discard $selected
        select self:hand sort=Cost First(1)
        discard $selected
    last_words:
        draw 3
```
**真实效果**
入场曲：依次舍弃手牌中费用最低的2张牌；谢幕曲：抽3张牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103421040 《夜枭卫士》
**PyAST**
```
card 103421040 "夜枭卫士" (Follower, clan=龙, cost=6, atk=4, life=6, rarity=2):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103424010 《龙之斗气》
**PyAST**
```
card 103424010 "龙之斗气" (Spell, clan=龙, cost=5, rarity=2):
    on_play:
        gain_max_pp 1
        draw 2
        restore 3 life to self:leader
```
**真实效果**
使自己PP最大值+1，抽2张牌，并为自己主战者回复3点生命值。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103431020 《马纳历亚龙人·古蕾娅》
**PyAST**
```
card 103431020 "马纳历亚龙人·古蕾娅" (Follower, clan=龙, cost=8, atk=3, life=3, rarity=3):
    fanfare:
        summon 1 #900434030
        evolve $created
```
**真实效果**
入场曲：召唤1个 #900434030（古蕾娅的炽热）并使其进化。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103431030 《伊达政宗》
**PyAST**
```
card 103431030 "伊达政宗" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
爆能强化7：入场曲，如果使用时PP>=7，使自身获得+3/+3、突进与必杀。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103434010 《沙拉曼达的吐息》
**PyAST**
```
card 103434010 "沙拉曼达的吐息" (Spell, clan=龙, cost=2, rarity=3):
    on_play [enhance(6)]:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:pp_at_play >= 6:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
选择1个敌方随从，对其造成3点伤害；爆能强化6：如果使用时PP>=6，对所有敌方随从造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103441010 《帝国龙骑士》
**PyAST**
```
card 103441010 "帝国龙骑士" (Follower, clan=龙, cost=9, atk=5, life=5, rarity=4):
    fanfare:
        counter X on $self = count(self:hand All)
        discard self:hand All
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
入场曲：记录手牌数X，舍弃所有手牌，对所有敌方随从和敌方主战者造成X点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103511030 《怪犬的守墓人》
**PyAST**
```
card 103511030 "怪犬的守墓人" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        grant_keyword destroy_instead_of_banish to self:board<Follower> other All
    on_enter on(self:board<Follower> All):
        grant_keyword destroy_instead_of_banish to $trigger
```
**真实效果**
入场曲：使其他所有己方随从获得“被消灭时改为破坏”。每当己方随从进入战场时，使其获得“被消灭时改为破坏”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103511040 《双翼警备员》
**PyAST**
```
card 103511040 "双翼警备员" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        pay shadow(4):
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
守护；入场曲：死灵术4，选择1个敌方随从，对其造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103511050 《暗之从魔》
**PyAST**
```
card 103511050 "暗之从魔" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    keywords: [cannot_attack_followers_without_ward]
    last_words:
        summon 1 #900511040
```
**真实效果**
无法攻击没有守护的随从；谢幕曲：召唤1个 #900511040（巫妖）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103511060 《傀儡航海家》
**PyAST**
```
card 103511060 "傀儡航海家" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        pay shadow(2):
            grant_ability to $self:
                last_words:
                    summon 1 #900511030
```
**真实效果**
入场曲：死灵术2，赋予自身“谢幕曲：召唤1个 #900511030（骷髅）”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103514020 《怨叹之声》
**PyAST**
```
card 103514020 "怨叹之声" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play [enhance(8)]:
        summon 2 #900511020
        if ctr:pp_at_play >= 8:
            grant_keyword bane to $created
```
**真实效果**
召唤2个 #900511020（怨灵）；爆能强化8：如果使用时PP>=8，使其获得必杀。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103521020 《死灵暗杀者》
**PyAST**
```
card 103521020 "死灵暗杀者" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
入场曲：如果自己场上有其他随从，选择1个其他己方随从将其破坏，并随机破坏1个敌方随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103521030 《蹒跚的活尸》
**PyAST**
```
card 103521030 "蹒跚的活尸" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=2):
    keywords: [cannot_attack_followers_without_ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
无法攻击没有守护的随从；谢幕曲：随机破坏1个敌方随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103521040 《冥守战士·卡穆拉》
**PyAST**
```
card 103521040 "冥守战士·卡穆拉" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=2):
    keywords: [ward]
    last_words:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        restore prop:Attack($selected) life to self:leader
        destroy $selected
```
**真实效果**
守护；谢幕曲：随机选择1个攻击力最高的敌方随从，为自己主战者回复等同于其攻击力的生命值，并破坏该随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103524010 《死灵术之手》
**PyAST**
```
card 103524010 "死灵术之手" (Spell, clan=死灵术士, cost=1, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 1
        destroy $selected
        if ctr:shadow >= 8:
            pay shadow(8):
                select opponent:board<Follower> Choose(1) where prop:Life >= 2
                destroy $selected
```
**真实效果**
破坏1个生命值<=1的敌方随从；如果墓地>=8，消耗8墓地，改为（或额外）破坏1个生命值>=2的敌方随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103531020 《巴罗尔》
**PyAST**
```
card 103531020 "巴罗尔" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=3):
    keywords: [bane]
    last_words:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
必杀；谢幕曲：对所有敌方随从造成3点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103531030 《暗影收割者》
**PyAST**
```
card 103531030 "暗影收割者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    on_destroy on(self:board<Follower> other All):
        buff $self +1/+1
```
**真实效果**
入场曲：使自身获得潜行直到敌方回合结束。每当其他己方随从被破坏时，使自身获得+1/+1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103534010 《冥府神的契约》
**PyAST**
```
card 103534010 "冥府神的契约" (Spell, clan=死灵术士, cost=3, rarity=3):
    on_play [enhance(7)]:
        select opponent:board<Follower> Choose(1) where prop:Life <= 4
        counter X on $self = prop:Attack($selected)
        counter Y on $self = prop:Life($selected)
        destroy $selected
        if ctr:pp_at_play >= 7:
            summon 1 #101541030
            buff $created +ctr:X/+ctr:Y
```
**真实效果**
破坏1个生命值<=4的敌方随从；爆能强化7：如果使用时PP>=7，召唤1个 #101541030（普鲁托）并使其获得+X/+Y（X、Y为被破坏随从的攻击力、生命值）。
**原文描述**
破坏1个生命值为4以下的敌方随从。
爆能强化 7； 随后，召唤1个普鲁托到战场上，并使其基础攻击力/生命值，附加上与被破坏随从等量的攻击力/生命值。
**结论**
通过

### 103541010 《奈芙蒂斯》
**PyAST**
```
card 103541010 "奈芙蒂斯" (Follower, clan=死灵术士, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        move self:deck<Follower> RandomDistinctCost(prop:BoardSpace(self:leader)) where prop:BaseCardId != 103541010 to Board
        destroy $created
```
**真实效果**
入场曲：从自己牌库中随机将不同费用的随从（除奈芙蒂斯外）置入战场直到战场满，然后破坏这些随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103611030 《雷维翁公爵·尤里乌斯》
**PyAST**
```
card 103611030 "雷维翁公爵·尤里乌斯" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    on_enter on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
```
**真实效果**
每当敌方随从进入战场时，对敌方主战者造成1点伤害。
**原文描述**
每当有随从进入敌方的战场时，给予敌方的主战者1点伤害。
**结论**
通过

### 103611040 《宝光恶魔·摩里亚娜》
**PyAST**
```
card 103611040 "宝光恶魔·摩里亚娜" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            recover_ep 1
```
**真实效果**
入场曲：如果处于复仇状态，回复1点EP。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103611050 《狼人族长》
**PyAST**
```
card 103611050 "狼人族长" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [bane]
    fanfare:
        if is Vengeance(self:leader):
            summon 1 #103611050
```
**真实效果**
必杀；入场曲：如果处于复仇状态，召唤1个 #103611050（狼人族长）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103611060 《傲慢的恶魔》
**PyAST**
```
card 103611060 "傲慢的恶魔" (Follower, clan=吸血鬼, cost=6, atk=3, life=7, rarity=1):
    turn_end turn=Self:
        deal 2 damage to self:leader
        buff $self +2/+0
```
**真实效果**
自己回合结束时，对自己主战者造成2点伤害，并使自身获得+2/+0。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103614010 《处刑者之斧》
**PyAST**
```
card 103614010 "处刑者之斧" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play [enhance(4)]:
        select self:board<Follower> Choose(1)
        grant_keyword rush to $selected
        if ctr:pp_at_play >= 4:
            buff $selected +2/+2
```
**真实效果**
使1个己方随从获得突进；爆能强化4：如果使用时PP>=4，使其获得+2/+2。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103621020 《暗夜贵公子·拜特》
**PyAST**
```
card 103621020 "暗夜贵公子·拜特" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    keywords: [ward]
    clash:
        summon 1 #900611010
```
**真实效果**
守护；交战时：召唤1个 #900611010（丛林蝙蝠）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103621030 《千雨长枪手》
**PyAST**
```
card 103621030 "千雨长枪手" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
入场曲：如果处于复仇状态，选择1个敌方随从，对其造成2点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103621040 《水源魔兽》
**PyAST**
```
card 103621040 "水源魔兽" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=2):
    clash:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
交战时：对所有敌方随从造成1点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103624010 《亡者的群袭》
**PyAST**
```
card 103624010 "亡者的群袭" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to opponent:board<Follower> All where same name as $selected
```
**真实效果**
选择1个敌方随从，对所有与该随从同名的敌方随从造成3点伤害。
**原文描述**
指定1个敌方的随从，并给予该随从及全部与该随从同名的敌方随从3点伤害。
**结论**
通过

### 103631020 《冰剑的战魔》
**PyAST**
```
card 103631020 "冰剑的战魔" (Follower, clan=吸血鬼, cost=7, atk=5, life=7, rarity=3):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            draw 1
```
**真实效果**
突进；每当敌方随从被破坏时，如果自身生命值>0，则抽1张牌。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103631030 《莫斯提马》
**PyAST**
```
card 103631030 "莫斯提马" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=3):
    keywords: [bane, cannot_attack_followers_without_ward]
```
**真实效果**
必杀；无法攻击没有守护的随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103634010 《嗜虐之夜》
**PyAST**
```
card 103634010 "嗜虐之夜" (Spell, clan=吸血鬼, cost=3, rarity=3):
    on_play [enhance(7)]:
        deal 2 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
        if ctr:pp_at_play >= 7:
            summon 1 #101641030
```
**真实效果**
对自己主战者造成2点伤害，对1个敌方随从造成6点伤害；爆能强化7：如果使用时PP>=7，召唤1个 #101641030（魔兽支配者）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103641010 《鲜血女帝》
**PyAST**
```
card 103641010 "鲜血女帝" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    fanfare:
        deal 2 damage to opponent:board<Follower> All
    on_destroy on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
```
**真实效果**
入场曲：对所有敌方随从造成2点伤害；每当敌方随从被破坏时，对敌方主战者造成1点伤害。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103711030 《圣女智者》
**PyAST**
```
card 103711030 "圣女智者" (Follower, clan=主教, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
自己回合结束时，使自己场上所有护符的倒数减少1。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103711040 《集魂师》
**PyAST**
```
card 103711040 "集魂师" (Follower, clan=主教, cost=7, atk=4, life=3, rarity=1):
    fanfare:
        summon 1 #900714030
```
**真实效果**
入场曲：召唤1个 #900714030（圣焰老虎）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103711050 《圣人蛙》
**PyAST**
```
card 103711050 "圣人蛙" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            select self:board<Follower> +leader Choose(1)
            restore 3 life to $selected
```
**真实效果**
爆能强化4：入场曲，如果使用时PP>=4，为1个己方随从或自己主战者回复3点生命值。
**原文描述**
入场曲 爆能强化 4； 回复自己的主战者或1个自己的随从3点生命值。
**结论**
通过

### 103711060 《熟练的驯兽师》
**PyAST**
```
card 103711060 "熟练的驯兽师" (Follower, clan=主教, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        summon 1 #100713010
```
**真实效果**
入场曲：召唤1个 #100713010（咏唱：圣兽之誓）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103714010 《信仰的具现化》
**PyAST**
```
card 103714010 "信仰的具现化" (Spell, clan=主教, cost=7, rarity=1):
    on_play:
        discover 3 from self:deck<Amulet> distinct Random(3) offer=3 to Board where (prop:Cost <= 2 and has state HasCountdown)
```
**真实效果**
从自己牌库中随机将3张不同名、费用<=2且具有倒数的护符卡置入战场。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103721020 《远古圣狮之魂》
**PyAST**
```
card 103721020 "远古圣狮之魂" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=2):
```
**真实效果**
无效果（白板）。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述（且 PyAST 为空，疑似缺失进化时效果）。

### 103721030 《煌翼战士·莉诺》
**PyAST**
```
card 103721030 "煌翼战士·莉诺" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    clash:
        deal 1 damage to opponent:leader
```
**真实效果**
交战时：对敌方主战者造成1点伤害。
**原文描述**
交战时 给予敌方的主战者1点伤害。
**结论**
通过

### 103721040 《邪恶预言者·达姆斯》
**PyAST**
```
card 103721040 "邪恶预言者·达姆斯" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    on_attack turn=Opponent on(opponent:board<Follower> All):
        grant_ability to $trigger:
            turn_end turn=Self:
                destroy $self
```
**真实效果**
敌方回合中，每当敌方随从攻击时，赋予该随从“自己回合结束时，破坏自身”。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103723010 《贝卡萨斯的结晶像》
**PyAST**
```
card 103723010 "贝卡萨斯的结晶像" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(4)
    turn_end turn=Self:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
```
**真实效果**
倒数4；自己回合结束时，为自己主战者和所有己方随从回复1点生命值。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103731020 《煌角战士·萨莉沙》
**PyAST**
```
card 103731020 "煌角战士·萨莉沙" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=3):
    keywords: [rush]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
突进；光环：自身受到的所有伤害最多为3。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103731030 《英灵神殿上将》
**PyAST**
```
card 103731030 "英灵神殿上将" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +3/+3
        grant_keyword rush to $selected
```
**真实效果**
入场曲：选择1个其他己方随从，使其获得+3/+3与突进。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103733010 《神魔审判所》
**PyAST**
```
card 103733010 "神魔审判所" (Amulet, clan=主教, cost=4, rarity=3):
    countdown(3)
    fanfare:
        destroy opponent:board<Follower> Random(1)
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
倒数3；入场曲：随机破坏1个敌方随从；谢幕曲：随机破坏1个敌方随从。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 103741010 《疯狂的魔神像》
**PyAST**
```
card 103741010 "疯狂的魔神像" (Follower, clan=主教, cost=5, atk=0, life=5, rarity=4):
    keywords: [cannot_attack, not_be_attacked]
    turn_start turn=Self:
        evolve $self
```
**真实效果**
无法攻击、无法被攻击；自己回合开始时，使自身进化。
**原文描述**
未在 iyingdi API 检索到。
**结论**
悬置：iyingdi API 未检索到原文描述。

### 900021010 《绝世大萝卜》
**PyAST**
```
card 900021010 "绝世大萝卜" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, token):
    last_words:
        add_to_hand 1 #900021010
```
**真实效果**
谢幕曲：将1张 #900021010（绝世大萝卜）加入手牌（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900041010 《撒旦的从魔》
**PyAST**
```
card 900041010 "撒旦的从魔" (Follower, clan=中立, cost=5, atk=13, life=13, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
无效果（白板 Token，特征：妖精）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900114020 《精灵的诅咒》
**PyAST**
```
card 900114020 "精灵的诅咒" (Spell, clan=精灵, cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
```
**真实效果**
选择1个敌方随从，将其生命值变为1（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900134010 《翱翔的猎鹰》
**PyAST**
```
card 900134010 "翱翔的猎鹰" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900211010 《骑士》
**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
无效果（白板 Token，特征：士兵）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900311010 《雪人》
**PyAST**
```
card 900311010 "雪人" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师, cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
无效果（白板 Token，特征：土之印）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900314030 《红莲的法术》
**PyAST**
```
card 900314030 "红莲的法术" (Spell, clan=巫师, cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        draw 1
```
**真实效果**
选择1个敌方随从，对其造成3点伤害，抽1张牌（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900333010 《傀儡》
**PyAST**
```
card 900333010 "傀儡" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900334030 《马纳历亚龙人·古蕾娅(召唤体)》
**PyAST**
```
card 900334030 "马纳历亚龙人·古蕾娅(召唤体)" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900434030 《马纳历亚公主·安(召唤体)》
**PyAST**
```
card 900434030 "马纳历亚公主·安(召唤体)" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900511030 《僵尸》
**PyAST**
```
card 900511030 "僵尸" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900511040 《巫妖》
**PyAST**
```
card 900511040 "巫妖" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（白板 Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。

### 900714030 《咏唱：灭亡宣告》
**PyAST**
```
card 900714030 "咏唱：灭亡宣告" (Amulet, clan=主教, cost=4, rarity=1, token):
    countdown(1)
    last_words:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
倒数1；谢幕曲：随机破坏2个敌方随从（Token）。
**原文描述**
未在 iyingdi API 检索到（Token 卡）。
**结论**
悬置：iyingdi API 未检索到原文描述（Token 卡）。
