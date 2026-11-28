# RGW 极天龙鸣 (sv1-rgw) 全量检查报告

### 125011010 《漫游的哥布林》

**PyAST**
```
card 125011010 "漫游的哥布林" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if ctr:turn_play == 1:
            draw 1
        if ctr:turn_play >= 8:
            evolve $self
```

**真实效果**
入场曲：如果是第1回合，抽1张牌；如果是第8回合或以上，使自身进化。

**原文描述**
入场曲 如果为第1回合，则会抽取1张卡片。如果为第8回合以上，则会使这个从者进化。

**结论**
通过

### 125011020 《佳音天使》

**PyAST**
```
card 125011020 "佳音天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900011210
            option 2:
                add_to_hand 1 #900014110
```

**真实效果**
入场曲：抉择1项：将1张#900011210加入手牌；或将1张#900014110加入手牌。

**原文描述**
·天使之泉
·天使的旋律
入场曲 增加1张命运抉择 所指定的卡片到手牌中。

**结论**
通过

### 125014010 《冒险之梦》

**PyAST**
```
card 125014010 "冒险之梦" (Spell, clan=中立, cost=2, rarity=2):
    on_play:
        draw 1 -> $d
        if has kind Follower($d):
            buff $d +1/+1
        if has kind Spell($d):
            restore 2 life to self:leader
        if has kind Amulet($d):
            draw 1
```

**真实效果**
使用时：抽1张牌；若抽到的牌是随从，使其+1/+1；若是法术，使己方主战者回复2点生命；若是护符，抽1张牌。

**原文描述**
抽取1张卡片。
如果该卡片为从者卡，则会使其获得+1/+1效果。
如果为法术卡，则会回复自己的主战者2点生命值。
如果为护符卡，则会抽取1张卡片。

**结论**
通过

### 125021010 《宏愿之迷你哥布林法师》

**PyAST**
```
card 125021010 "宏愿之迷你哥布林法师" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        tutor self:deck<Follower> Random(1) where prop:BaseCost < prop:BaseCost($t)
```

**真实效果**
入场曲：选择己方手牌中1张随从，将1张其复制放入牌堆并消失该手牌，从己方牌堆随机检索1张基础费用低于该随从的随从加入手牌。

**原文描述**
入场曲 使1张自己手牌中的从者卡消失。增加1张与之同名的从者卡到牌堆中，并将其公开。随机将1张原始消费低于「该消失的从者卡的原始消费」的从者卡，由自己的牌堆抽取到手牌中。

**结论**
通过

### 125021020 《圣言大天使》

**PyAST**
```
card 125021020 "圣言大天使" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        deal 1 damage to opponent:leader
        deal 1 damage to opponent:board<Follower> All
```

**真实效果**
入场曲：对敌方主战者造成1点伤害；对敌方场上所有随从造成1点伤害。

**原文描述**
入场曲 给予敌方的主战者与敌方的从者全体1点伤害。

**结论**
通过

### 125031010 《巨型快乐小猪》

**PyAST**
```
card 125031010 "巨型快乐小猪" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=3):
    accelerate #125031010 (cost=2):
        on_play:
            summon 1 #900031110
    fanfare:
        summon 2 #900031110
        buff self:leader +0/+4
```

**真实效果**
激奏(2)：召唤1个#900031110。入场曲：召唤2个#900031110，使己方主战者生命上限+4。

**原文描述**
激奏 2； 召唤1只快乐小猪到战场上。
----------
入场曲 召唤2只快乐小猪到战场上。使自己主战者生命值的最大值+4。

**结论**
通过

### 125031020 《超可爱佣兵·菲娜》

**PyAST**
```
card 125031020 "超可爱佣兵·菲娜" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    clash:
        buff $self +2/+0
    fanfare:
        grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]
```

**真实效果**
交战时：自身+2/+0。入场曲：赋予敌方主战者直到敌方回合结束为止的“每次回复上限为1”。

**原文描述**
交战时 获得+2/+0效果。
入场曲 到敌方的回合结束为止，给予敌方的主战者「使自己主战者回复生命值时的数值转变为1」效果。

**结论**
通过

### 125032010 《终焉之地》

**PyAST**
```
card 125032010 "终焉之地" (Amulet, clan=中立, cost=7, rarity=2):
    turn_start turn=Opponent:
        if count(self:board<Follower> All where prop:BaseCost >= 9) > 0:
            destroy opponent:board<Card> All
            destroy $self
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:BaseCost >= 9
        counter pp by 6
```

**真实效果**
敌方回合开始时：若己方场上存在基础费用>=9的随从，破坏敌方场上所有卡牌并破坏自身。入场曲：从己方牌堆随机检索1张基础费用>=9的随从，并回复6点PP。

**原文描述**
敌方的回合开始时，如果自己的战场上有「原始消费为9以上的从者」，则会破坏敌方战场上的全部卡片与这个护符。
入场曲 随机将1张「原始消费为9以上的从者卡」，由自己的牌堆抽取到手牌中。回复自己的PP 6点。

**结论**
通过

### 125041010 《究极巴哈姆特》

**PyAST**
```
card 125041010 "究极巴哈姆特" (Follower, clan=中立, cost=9, atk=13, life=13, rarity=4):
    accelerate #125041010 (cost=5):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            spawn 1 #125041010 to Deck
            counter pp by 4
    turn_end zone=Deck turn=Self if ctr:spent_pp_this_match >= 50:
        invoke_self -> $summoned
        if count($summoned) > 0:
            banish opponent:deck<Card> Random(max(0, count(opponent:deck<Card> All) - 5))
    fanfare:
        destroy opponent:board<Card> All
```

**真实效果**
激奏(5)：对敌方场上随机1个随从造成3点伤害，将1张自身放入牌堆，回复4点PP。己方回合结束时若在牌堆中且本局已消耗PP>=50：瞬念召唤自身，若召唤成功则随机消失敌方牌堆中(敌方牌堆数-5)张牌。入场曲：破坏敌方场上所有卡牌。

**原文描述**
激奏 5； 随机给予1个敌方的从者3点伤害。增加1张究极巴哈姆特卡片到牌堆中。回复自己的PP 4点。
----------
瞬念召唤 自己的回合结束时，如果「本次对战中自己已消费的PP」为50以上，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使敌方牌堆的卡片张数转变为5，并使其余卡片消失。
----------
入场曲 破坏敌方战场上的全部卡片。

**结论**
通过

### 125041020 《梅丹佐》

**PyAST**
```
card 125041020 "梅丹佐" (Follower, clan=中立, cost=2, atk=1, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```

**真实效果**
守护。入场曲：对敌方主战者造成1点伤害，使己方主战者回复1点生命。

**原文描述**
守护
入场曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值。

**结论**
通过

### 125041030 《三相女神·芭依波卡赫》

**PyAST**
```
card 125041030 "三相女神·芭依波卡赫" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        select self:board<Follower> other Random(1)
        buff $selected +1/+1
        draw 1
        restore 1 life to self:leader
        if ctr:sep >= 3:
            add_to_hand 1 #900044110
            set_cost self:hand<Card> All where base_card_id==900044110 to 1
```

**真实效果**
入场曲：随机使己方场上1个其他随从+1/+1，抽1张牌，使己方主战者回复1点生命；若本局己方进化次数>=3，将1张#900044110加入手牌并将手牌中所有#900044110费用变为1。

**原文描述**
入场曲 随机给予1个自己的其他从者+1/+1效果。抽取1张卡片。回复自己的主战者1点生命值。如果「本次对战中自己已消费的EP」为3以上，则会增加1张芭依波卡赫的福音卡片到手牌中。使其消费转变为1。

**结论**
通过

### 125111010 《红叶的小叶人》

**PyAST**
```
card 125111010 "红叶的小叶人" (Follower, clan=精灵, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            grant_ability to self:board<Follower> All [dur=UntilEndOfOpponentTurn]:
                aura:
                    damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```

**真实效果**
入场曲：若本回合连击数>=3，赋予己方场上所有随从直到敌方回合结束为止的“受到的能力伤害变为0”。

**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则到敌方的回合结束为止，给予自己的从者全体「使因能力所受到的伤害转变为0（攻击给予的伤害不受影响）」效果。

**结论**
通过

### 125111020 《砍刀精灵》

**PyAST**
```
card 125111020 "砍刀精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 3 damage to opponent:leader
        else:
            if ctr:pp_at_play >= 4:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 3 damage to opponent:leader
            else:
                deal 1 damage to opponent:board<Follower> Random(1)
                deal 1 damage to opponent:leader
```

**真实效果**
入场曲（爆能强化7）：若使用时PP>=7，重复2次“对敌方场上随机1个随从造成3点伤害，对敌方主战者造成3点伤害”；否则若PP>=4，造成1次上述3点伤害；否则造成1点伤害。

**原文描述**
入场曲 给予随机1个敌方的从者与敌方的主战者各1点伤害。此行动将进行1次。
爆能强化 4； 由原本的1点伤害转变为3点伤害。
爆能强化 7； 由原本的1次转变为2次。

**结论**
通过

### 125111030 《胡蜂使役者》

**PyAST**
```
card 125111030 "胡蜂使役者" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            summon 2 #900141160
        else:
            summon 1 #900141160
```

**真实效果**
入场曲：若连击数>=3，召唤2个#900141160；否则召唤1个#900141160。

**原文描述**
入场曲 召唤1个胡蜂勇士到战场上。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的1个转变为2个。

**结论**
通过

### 125114010 《森林调剂》

**PyAST**
```
card 125114010 "森林调剂" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        draw 2
        if ctr:ep@self > ctr:ep@opp:
            add_to_hand 1 #900111020
        else:
            add_to_hand 1 #900111010
```

**真实效果**
使用时：抽2张牌；若己方EP大于敌方EP，将1张#900111020加入手牌，否则将1张#900111010加入手牌。

**原文描述**
抽取2张卡片。
增加1张妖精卡片到手牌中。如果自己剩余的EP多于敌方的EP，则会由原本的妖精转变为增加妖精萤火卡片到手牌中。（若该回合尚未进化解禁，则剩余EP为0）

**结论**
通过

### 125121010 《奋发的猫人族少女》

**PyAST**
```
card 125121010 "奋发的猫人族少女" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            draw 1
```

**真实效果**
突进。入场曲：若连击数>=3，自身受到的所有伤害变为0，并抽1张牌。

**原文描述**
突进
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得「使下一次受到的伤害转变为0」效果。抽取1张卡片。

**结论**
错误：PyAST为永久免伤（缺少下一次/一次性限制），原文为「使下一次受到的伤害转变为0」

### 125121020 《鲜艳的夜鹰人》

**PyAST**
```
card 125121020 "鲜艳的夜鹰人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
    keywords: [ambush]
    fanfare:
        buff $self + count(self:hand<Card> all)/+1
```

**真实效果**
潜伏。入场曲：使自身获得+X/+1（X为己方手牌数）。

**原文描述**
潜行
入场曲 依「本回合中已经使用的卡片张数（不包含本卡片）」获得+1/+1效果。

**结论**
错误：PyAST为+手牌数/+1，原文为依本回合已使用卡片张数（不含自身）获得+1/+1

### 125121030 《驭音的黑暗精灵·亚卢巴》

**PyAST**
```
card 125121030 "驭音的黑暗精灵·亚卢巴" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        summon 1 #900141170
        evolve $created
        if ctr:combo >= 3:
            grant_keyword cannot_destroy to self:board<Follower> All
```

**真实效果**
入场曲：召唤1个#900141170并使其进化；若连击数>=3，赋予己方场上所有随从“无法被破坏”。

**原文描述**
入场曲 召唤1只赤翼猛龙到战场上，并使其进化。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予自己的从者全体「无法被能力破坏（攻击或能力所给予的伤害可以破坏这个从者）」效果。

**结论**
通过

### 125131010 《绿水妖精》

**PyAST**
```
card 125131010 "绿水妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        pass
    last_words:
        add_to_hand 1 #900111010
```

**真实效果**
入场曲：无效果。谢幕曲：将1张#900111010加入手牌。

**原文描述**
入场曲 谢幕曲 增加1张妖精卡片到手牌中。

**结论**
通过

### 125131020 《妖精的骑士·塔姆林》

**PyAST**
```
card 125131020 "妖精的骑士·塔姆林" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 20:
            buff $self +4/+4
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 10:
                buff $self +2/+2
                grant_keyword storm to $self
```

**真实效果**
入场曲：选择敌方场上1个随从破坏；若本局已破坏的己方精灵随从>=20，自身+4/+4并获得疾驰；否则若>=10，自身+2/+2并获得疾驰。

**原文描述**
入场曲 破坏1个敌方的从者。如果本次对战中自己已离场的精灵从者数为10个以上，则会获得+2/+2与疾驰 效果。如果为20个以上，则会由原本的+2/+2转变为+4/+4。

**结论**
悬置：PyAST统计本局已破坏的精灵随从数，原文为「已离场」的精灵从者数（含消失/回手）

### 125134010 《豪风袭击》

**PyAST**
```
card 125134010 "豪风袭击" (Spell, clan=精灵, cost=1, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if ctr:combo >= 5:
            reveal $self
            move $self to Hand
    on_play:
        spawn 1 #125134010 to Deck
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 125134010)
        select self:board<Follower> Choose(1) where (has clan 精灵 and prop:Cost <= 1) -> $t
        buff $t +ctr:X/+0
        if ctr:X >= 5:
            grant_keyword storm to $t
```

**真实效果**
己方回合结束时若在手牌中且连击数>=5：公开自身并移至手牌（注：zone=Hand时move to Hand）。使用时：将1张自身放入牌堆；X=本局已使用过的《豪风袭击》数量；选择己方场上1个费用<=1的精灵随从，使其+X/+0，若X>=5则赋予疾驰。

**原文描述**
自己的回合结束时，本回合中如果已经使用的卡片数为4张以上，则会将1张自己牌堆中的此卡片公开，并抽取到手牌中。
----------
增加1张豪风袭击卡片到牌堆中。
到回合结束为止，给予1个自己消费为1以下的精灵从者+X/+0效果。X为「本次对战中自己已使用的豪风袭击卡片张数（不包含本卡片）」。
如果X为5以上，则会额外再给予该从者疾驰 效果。

**结论**
错误：PyAST为zone=Hand，原文为从牌堆公开并抽取到手牌（应为zone=Deck）

### 125141010 《辉耀女武神》

**PyAST**
```
card 125141010 "辉耀女武神" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=4):
    keywords: [storm]
    strike:
        counter X on $self = count(self:board<Card> All where base_card_id==900111010) + count(self:hand<Card> All where base_card_id==900111010)
        buff $self + (ctr:X / 2) /+0
    fanfare:
        add_to_hand 2 #900111010
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            fanfare:
                deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
疾驰。攻击时：X=己方场上和手牌中#900111010的总数，自身+(X/2)/+0。入场曲：将2张#900111010加入手牌，赋予手牌中所有#900111010「入场曲：对敌方场上随机1个随从造成3点伤害」。

**原文描述**
疾驰
攻击时 依自己战场上或自己手牌中的妖精卡片张数，每2张获得+1/+0效果。
入场曲 增加2张妖精卡片到手牌中。给予上述卡片「入场曲 随机给予1个敌方的从者3点伤害」效果。

**结论**
通过

### 125141020 《神铁锻造师·蕾妮》

**PyAST**
```
card 125141020 "神铁锻造师·蕾妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    on_play turn=Self on(self:leader):
        if ctr:combo == 4:
            invoke_self
            bounce $self
            reduce_cost $self by 1
```

**真实效果**
己方回合中己方使用卡牌时：若连击数==4，瞬念召唤自身，将自身回手，并使自身费用-1。

**原文描述**
瞬念召唤 当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使这张卡片返回手牌中，并使其消费转变为1。

**结论**
通过

### 125141030 《圣绿的光辉·宝石兽》

**PyAST**
```
card 125141030 "圣绿的光辉·宝石兽" (Follower, clan=精灵, cost=7, atk=2, life=2, rarity=4):
    accelerate #125141030 (cost=1):
        on_play:
            add_to_hand 1 #900141180
    fanfare:
        add_to_hand 1 #900141180
        reduce_cost self:hand<Card> All where has clan 精灵 by 1
        reduce_cost self:deck<Card> All where has clan 精灵 by 1
```

**真实效果**
激奏(1)：将1张#900141180加入手牌。入场曲：将1张#900141180加入手牌，使己方手牌和牌堆中所有精灵卡牌费用-1。

**原文描述**
本回合中如果自己的从者已进化，则可发动激奏 效果。
激奏 1； 增加1张宝石兽的辉煌卡片到手牌中。
----------
入场曲 增加1张宝石兽的辉煌卡片到手牌中。使自己手牌中与牌堆中的全部精灵卡消费-1。

**结论**
错误：激奏缺少「本回合中如果自己的从者已进化」的发动条件

### 125211010 《出色的盗贼》

**PyAST**
```
card 125211010 "出色的盗贼" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    fanfare:
        add_to_hand 1 #900211060
```

**真实效果**
潜伏。入场曲：将1张#900211060加入手牌。

**原文描述**
潜行
入场曲 增加1张黄金之靴卡片到手牌中。

**结论**
通过

### 125211020 《鲁米那斯治疗师·琍菈菈》

**PyAST**
```
card 125211020 "鲁米那斯治疗师·琍菈菈" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
        if count(self:board<Card> All where has trait 指挥官) > 0:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```

**真实效果**
守护。入场曲：使己方主战者回复2点生命；若己方场上存在指挥官卡牌，使己方主战者受到的所有伤害变为0。

**原文描述**
守护
入场曲 回复自己的主战者2点生命值。如果自己的战场上有指挥官卡，则会给予自己的主战者「使下一次受到的伤害转变为0」效果。

**结论**
错误：PyAST为永久免伤（缺少下一次/一次性限制），原文为「使下一次受到的伤害转变为0」

### 125211030 《军士猫》

**PyAST**
```
card 125211030 "军士猫" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    turn_end turn=Self:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900211320
            summon 1 #900211330
```

**真实效果**
己方回合结束时：使己方主战者和己方场上所有随从回复1点生命。入场曲（爆能强化6）：若使用时PP>=6，召唤1个#900211320和1个#900211330。

**原文描述**
自己的回合结束时，回复自己的主战者与自己的从者全体1点生命值。
入场曲 爆能强化 6； 召唤1个王城守卫与1个雷霆枪士到战场上。

**结论**
通过

### 125214010 《手里剑术》

**PyAST**
```
card 125214010 "手里剑术" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        if count(self:board<Follower> All where has ambush) > 0:
            banish $selected
        else:
            destroy $selected
```

**真实效果**
使用时：选择敌方场上1个随从；若己方场上存在潜伏随从，将其消失，否则将其破坏。

**原文描述**
破坏1个敌方的从者。
如果自己的战场上有潜行 状态的从者，则会由原本的破坏转变为消失。

**结论**
通过

### 125221010 《英勇的斥候军团兵》

**PyAST**
```
card 125221010 "英勇的斥候军团兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(opponent:board<Follower> All) == 5:
            grant_keyword rush to $self
            buff $self +2/+2
            grant_keyword bane to $self
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            if count(opponent:board<Follower> All) >= 3:
                grant_keyword rush to $self
                buff $self +1/+1
                grant_keyword bane to $self
            else:
                if count(opponent:board<Follower> All) >= 1:
                    grant_keyword rush to $self
```

**真实效果**
入场曲：若敌方场上随从数==5，自身获得突进、+2/+2、必杀、每回合可攻击2次；否则若>=3，获得突进、+1/+1、必杀；否则若>=1，获得突进。

**原文描述**
入场曲 如果敌方的从者数为1个以上，则会获得突进 效果。
如果为3个以上，则会额外再获得+1/+1与必杀 效果。
如果为5个，则会由原本的+1/+1转变为+2/+2。额外再获得「1回合中可进行2次攻击」效果。

**结论**
通过

### 125221020 《辉光的鲁米那斯法师》

**PyAST**
```
card 125221020 "辉光的鲁米那斯法师" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 指挥官
```

**真实效果**
光环：赋予己方场上所有指挥官随从“免费进化”。

**原文描述**
只要这个从者在战场上，自己的指挥官从者不消费EP即可进化。（1回合中依旧只能进化1张卡片）

**结论**
通过

### 125221030 《鲁米那斯枪士》

**PyAST**
```
card 125221030 "鲁米那斯枪士" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword rush to $trigger
    fanfare [enhance(4)]:
        summon 1 #900211030
        if ctr:pp_at_play >= 4:
            summon 1 #900211260
```

**真实效果**
己方场上士兵随从入场时：赋予其突进。入场曲（爆能强化4）：召唤1个#900211030；若使用时PP>=4，召唤1个#900211260。

**原文描述**
每当士兵从者进入自己的战场时，给予该从者突进 效果。
入场曲 召唤1个骑士到战场上。
爆能强化 4； 额外再召唤1个铁甲骑士到战场上。

**结论**
通过

### 125231010 《神速的迅捷剑士》

**PyAST**
```
card 125231010 "神速的迅捷剑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=2):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
疾驰

**结论**
通过

### 125231020 《骁战的鲁米那斯骑士》

**PyAST**
```
card 125231020 "骁战的鲁米那斯骑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        if count(self:board<Card> history=EnteredThisMatch All where has trait 指挥官 and other than $self) >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
            evolve $self
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
```

**真实效果**
入场曲：若本局己方场上已入场的其他指挥官卡牌>=5，对敌方场上随机1个随从和敌方主战者各造成3点伤害并使自身进化；否则各造成1点伤害。

**原文描述**
入场曲 给予1个敌方的从者与敌方的主战者各1点伤害。如果本次对战中自己已进入战场的指挥官卡张数（不包含本卡片）为5张以上，则会由原本的1点伤害转变为3点伤害。使这个从者进化。

**结论**
通过

### 125231030 《战术指挥官》

**PyAST**
```
card 125231030 "战术指挥官" (Follower, clan=皇室护卫, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        buff self:hand<Follower> All where has clan 皇室护卫 +1/+0
        buff self:deck<Follower> All where has clan 皇室护卫 +1/+0
```

**真实效果**
入场曲：使己方手牌和牌堆中所有皇室护卫随从+1/+0。

**原文描述**
入场曲 给予自己手牌中与牌堆中全部的皇家护卫从者卡+1/+0效果。

**结论**
通过

### 125241010 《传奇剑刃指挥官》

**PyAST**
```
card 125241010 "传奇剑刃指挥官" (Follower, clan=皇室护卫, cost=8, atk=7, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    keywords: [cannot_destroy]
    fanfare:
        summon 1 #900211340
```

**真实效果**
光环：自身受到的能力伤害变为0。无法被破坏。入场曲：召唤1个#900211340。

**原文描述**
不会受到其他卡片能力影响（改变攻击力/生命值的能力除外）。（例如：「破坏」能力及「消失」能力等皆对这个从者无效）
只要自己的战场上有传说之剑，则这个从者将发动突进 与「使受到的伤害转变为0」效果。
入场曲 召唤1个传说之剑到战场上。

**结论**
错误：缺少「己方场上有传说之剑时获得突进与受到的所有伤害变为0」的光环效果

### 125241020 《荣光剑士·奥蕾莉亚》

**PyAST**
```
card 125241020 "荣光剑士·奥蕾莉亚" (Follower, clan=皇室护卫, cost=5, atk=2, life=6, rarity=4):
    keywords: [ward, untouchable]
    fanfare:
        if ctr:rally >= 7:
            evolve $self
```

**真实效果**
守护，无法被指定（untouchable）。入场曲：若协作数>=7，使自身进化。

**原文描述**
守护
敌方的能力无法指定此卡片。
入场曲 协作 7； 使这个从者进化。

**结论**
通过

### 125241030 《君主城塞》

**PyAST**
```
card 125241030 "君主城塞" (Follower, clan=皇室护卫, cost=6, atk=5, life=6, rarity=4):
    turn_start zone=Deck turn=Self if count(self:board<Card> history=EnteredThisMatch All where has trait 指挥官) >= 10:
        invoke_self
        evolve $self
    keywords: [storm]
    fanfare:
        mount_pilot self:board<Follower> Choose(1) where has trait 指挥官
```

**真实效果**
己方回合开始时若在牌堆中且本局己方场上已入场的指挥官卡牌>=10：瞬念召唤自身并使其进化。疾驰。入场曲：选择己方场上1个指挥官随从搭载（mount_pilot）。

**原文描述**
瞬念召唤 自己的回合开始时，如果本次对战中自己已进入战场的指挥官卡张数为10张以上，则会将1张此卡片由自己的牌堆召唤到战场上。使这个从者进化。
----------
操纵 ； 指挥官从者
疾驰

**结论**
通过

### 125311010 《聪颖的猫头鹰》

**PyAST**
```
card 125311010 "聪颖的猫头鹰" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spellboost self:hand All by 1
```

**真实效果**
入场曲：使己方手牌全部魔力增幅1次。

**原文描述**
入场曲 发动1次魔力增幅。

**结论**
通过

### 125311020 《高雅的魔女》

**PyAST**
```
card 125311020 "高雅的魔女" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        summon 1 #900341010
        if ctr:pp_at_play >= 7:
            summon 1 #900611170
```

**真实效果**
入场曲（爆能强化7）：召唤1个#900341010；若使用时PP>=7，召唤1个#900611170。

**原文描述**
入场曲 召唤1只暗黑奇美拉到战场上。
爆能强化 7； 额外再召唤1个暗黑恶魔到战场上。

**结论**
通过

### 125314010 《炽炎爆弹》

**PyAST**
```
card 125314010 "炽炎爆弹" (Spell, clan=巫师, cost=5, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```

**真实效果**
魔力增幅时：自身费用-1。使用时：选择敌方场上1个随从，对其造成6点伤害。

**原文描述**
魔力增幅 消费-1
给予1个敌方的从者6点伤害。

**结论**
通过

### 125314020 《魅惑魔法》

**PyAST**
```
card 125314020 "魅惑魔法" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```

**真实效果**
使用时：选择敌方场上1个随从，赋予其直到敌方回合结束为止的“无法攻击”。

**原文描述**
使1个敌方的从者到敌方的回合结束为止无法进行攻击。

**结论**
通过

### 125321010 《遥不可及的睿智·里维》

**PyAST**
```
card 125321010 "遥不可及的睿智·里维" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        pay earth_sigil(1):
            add_to_hand 1 #900314030
```

**真实效果**
入场曲：消耗1层土之印：将1张#900314030加入手牌。

**原文描述**
入场曲 土之秘术 增加1张红莲的法术卡片到手牌中。

**结论**
通过

### 125321020 《马纳历亚女仆·汉娜》

**PyAST**
```
card 125321020 "马纳历亚女仆·汉娜" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 125321020)
```

**真实效果**
入场曲：从己方牌堆随机检索1张其他（base_card_id!=125321020）马纳历亚随从加入手牌。

**原文描述**
入场曲 随机将1张马纳历亚从者卡（马纳历亚女仆·汉娜除外），由自己的牌堆抽取到手牌中。

**结论**
通过

### 125324010 《行使魔眼》

**PyAST**
```
card 125324010 "行使魔眼" (Spell, clan=巫师, cost=5, rarity=2):
    on_play:
        if count(self:deck<Card> All) <= 20:
            deal 6 damage to opponent:board<Follower> All
            restore 4 life to self:leader
            draw 2
        else:
            deal 3 damage to opponent:board<Follower> All
            restore 2 life to self:leader
```

**真实效果**
使用时：若己方牌堆数<=20，对敌方场上所有随从造成6点伤害，使己方主战者回复4点生命，抽2张牌；否则造成3点伤害，回复2点生命。

**原文描述**
给予敌方的从者全体3点伤害。回复自己的主战者2点生命值。
如果自己牌堆中的卡片张数为20以下，则会由原本的3点伤害转变为6点伤害。由原本的回复2点转变为回复4点。抽取2张卡片。

**结论**
通过

### 125331010 《工房炼金术师·诺诺》

**PyAST**
```
card 125331010 "工房炼金术师·诺诺" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=3):
    fuse: any:board All where (has clan 巫师 and has kind Follower)
    on_fuse:
        summon 1 #900311120
    fanfare:
        pay earth_sigil(1):
            grant_ability to self:leader:
                turn_end turn=Self:
                    summon 1 #900311030
                    counter sigil_cnt on $self by 1
                    if ctr:sigil_cnt >= 3:
                        lose_this_ability
```

**真实效果**
融合：己方或敌方场上巫师随从（注：any:board）。融合时：召唤1个#900311120。入场曲：消耗1层土之印：赋予己方主战者「己方回合结束时：召唤1个#900311030，最多触发3次」。

**原文描述**
融合 ； 巫师从者卡
与这张卡片进行融合 时，召唤1个大地之魔片到战场上。
----------
入场曲 土之秘术 给予自己的主战者「双方的回合结束时，召唤1个守护者巨像到战场上」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。

**结论**
错误：1) 融合目标为any:board（应为手牌）；2) 主战者效果为己方回合结束时，原文为「双方的回合结束时」

### 125331020 《马纳历亚咏唱者·克雷格》

**PyAST**
```
card 125331020 "马纳历亚咏唱者·克雷格" (Follower, clan=巫师, cost=10, atk=3, life=3, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    on_spellboost turn=Self on(self:leader):
        deal 1 damage to opponent:board<Follower> All
    on_play turn=Self on(self:hand<Card> All where has trait 马纳历亚):
        restore 1 life to self:leader
```

**真实效果**
魔力增幅时：自身费用-1。己方手牌中马纳历亚卡牌被使用时：自身费用-1。己方回合中自身被魔力增幅时：对敌方场上所有随从造成1点伤害。己方回合中己方使用手牌中马纳历亚卡牌时：使己方主战者回复1点生命。

**原文描述**
魔力增幅 消费-1
每当自己使用马纳历亚卡时，使自己手牌中的这张卡片消费-1。
----------
每当自己使用法术卡时，给予敌方的从者全体1点伤害。
每当自己使用马纳历亚卡时，回复自己的主战者1点生命值。

**结论**
通过

### 125334010 《剑雨》

**PyAST**
```
card 125334010 "剑雨" (Spell, clan=巫师, cost=9, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +3/+3
        deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
魔力增幅时：自身费用-1。使用时：选择己方场上1个随从使其+3/+3，对敌方场上随机1个随从造成3点伤害。

**原文描述**
魔力增幅 消费-1
给予1个自己的从者+3/+3效果。
随机给予1个敌方的从者3点伤害。

**结论**
通过

### 125341010 《七能术师》

**PyAST**
```
card 125341010 "七能术师" (Follower, clan=巫师, cost=8, atk=2, life=8, rarity=4):
    on_play turn=Self on(self:leader):
        if ctr:combo == 7:
            deal 20 damage to opponent:leader
    fanfare:
        if count(self:hand<Card> All where has kind Follower) > 0:
            select self:hand<Follower> Choose(1)
            discard $selected
            draw 1
```

**真实效果**
己方回合中己方使用卡牌时：若连击数==7，对敌方主战者造成20点伤害。入场曲：若己方手牌中有随从，选择1张舍弃并抽1张牌。

**原文描述**
当自己使用法术卡时，如果该卡片为本回合中使用的第7张，则会给予敌方的主战者20点伤害。
入场曲 如果自己的手牌中有从者卡，则会舍弃其中1张卡片，并抽取1张卡片。

**结论**
错误：使用第7张牌时未限制为法术卡（on_play未过滤Spell）

### 125341020 《起始魔法·马纳历亚》

**PyAST**
```
card 125341020 "起始魔法·马纳历亚" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        grant_trait 马纳历亚 to self:hand<Spell> All
        grant_trait 马纳历亚 to self:deck<Spell> All
```

**真实效果**
入场曲：赋予己方手牌和牌堆中所有法术“马纳历亚”类型。

**原文描述**
入场曲 使自己手牌中与牌堆中的全部法术卡获得马纳历亚类型。

**结论**
通过

### 125341030 《马纳历亚双姬·安与古蕾娅》

**PyAST**
```
card 125341030 "马纳历亚双姬·安与古蕾娅" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(7)]:
        add_to_hand 1 #102341020
        add_to_hand 1 #102341040
        if ctr:pp_at_play >= 7:
            reduce_cost self:hand<Card> All where (base_card_id==102341020 or base_card_id==102341040) by 5
```

**真实效果**
入场曲（爆能强化7）：将1张#102341020和1张#102341040加入手牌；若使用时PP>=7，使手牌中所有#102341020和#102341040费用-5。

**原文描述**
入场曲 增加1张双姬的大魔法卡片到手牌中。
爆能强化 7； 额外再增加1张安的巨大英灵与1张古蕾娅的灼热之术卡片到手牌中。使增加到手牌中的卡片消费-5。

**结论**
错误：未加入「双姬的大魔法」，且未将「安的巨大英灵」和「古蕾娅的灼热之术」限制在爆能强化7时加入

### 125411010 《坠敌的龙骑士》

**PyAST**
```
card 125411010 "坠敌的龙骑士" (Follower, clan=龙, cost=4, atk=2, life=2, rarity=1):
    keywords: [storm, bane]
    fanfare:
        if overflow:
            summon 1 #125411010
```

**真实效果**
疾驰，必杀。入场曲：若觉醒，召唤1个#125411010。

**原文描述**
疾驰
必杀
入场曲 如果觉醒 状态已发动，则会召唤1个坠敌的龙骑士到战场上。

**结论**
通过

### 125411020 《武斗龙人》

**PyAST**
```
card 125411020 "武斗龙人" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #102424030
        set_cost self:hand<Card> All where base_card_id==102424030 to 0
```

**真实效果**
谢幕曲：将1张#102424030加入手牌并使其费用变为0。

**原文描述**
谢幕曲 增加1张龙人的怒拳卡片到手牌中。使其消费转变为0。

**结论**
通过

### 125411030 《冰雹龙》

**PyAST**
```
card 125411030 "冰雹龙" (Follower, clan=龙, cost=7, atk=5, life=8, rarity=1):
    keywords: [ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> All
```

**真实效果**
守护。入场曲：对敌方场上所有随从造成5点伤害。

**原文描述**
守护
入场曲 给予敌方的从者全体5点伤害。

**结论**
通过

### 125414010 《人鱼之歌》

**PyAST**
```
card 125414010 "人鱼之歌" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        buff self:board<Follower> All where has clan 龙 +0/+1
        if overflow:
            draw 1
```

**真实效果**
使用时：使己方场上所有龙族随从+0/+1；若觉醒，抽1张牌。

**原文描述**
给予自己的龙族从者全体+0/+1效果。
如果觉醒 状态已发动，则会抽取1张卡片。

**结论**
通过

### 125421010 《双龙的引导者》

**PyAST**
```
card 125421010 "双龙的引导者" (Follower, clan=龙, cost=3, atk=2, life=1, rarity=2):
    on_enter on(self:board<Follower> All where (has clan 龙 and prop:BaseCost <= 1)):
        draw 1
    fanfare:
        summon 1 #900411030
        if overflow:
            tutor self:deck<Follower> Random(1) where (has clan 龙 and prop:BaseCost <= 1)
```

**真实效果**
己方场上基础费用<=1的龙族随从入场时：抽1张牌。入场曲：召唤1个#900411030；若觉醒，从己方牌堆随机检索1张基础费用<=1的龙族随从加入手牌。

**原文描述**
当「原始消费为1以下的龙族从者」进入自己的战场时，抽取1张卡片。
入场曲 召唤1只炽炎幼龙到战场上。如果觉醒 状态已发动，则会随机将1张「原始消费为1以下的龙族从者卡」，由自己的牌堆抽取到手牌中。

**结论**
通过

### 125421020 《坚鳞的龙首巨蛇》

**PyAST**
```
card 125421020 "坚鳞的龙首巨蛇" (Follower, clan=龙, cost=4, atk=3, life=2, rarity=2):
    keywords: [rush]
    on_buff turn=Self max=1 on($self):
        summon 1 #125421020
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```

**真实效果**
突进。己方回合中自身获得增益时（每回合最多1次）：召唤1个#125421020。入场曲（爆能强化6）：若使用时PP>=6，自身+3/+3。

**原文描述**
突进
当这个从者的攻击力或生命值因能力而获得+效果时，召唤1只坚鳞的龙首巨蛇到战场上。（每个自己的回合仅限发动1次）
入场曲 爆能强化 6； 获得+3/+3效果。

**结论**
通过

### 125421030 《片仓小十郎》

**PyAST**
```
card 125421030 "片仓小十郎" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:max_pp >= 10:
            buff $self +3/+3
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            grant_keyword ward to $self
        else:
            if overflow:
                buff $self +1/+1
                damage_modifier TakenCap amount=0 mask=All reduce on $self
```

**真实效果**
突进。入场曲：若最大PP>=10，自身+3/+3、受到的所有伤害变为0、获得守护；否则若觉醒，自身+1/+1、受到的所有伤害变为0。

**原文描述**
突进
入场曲 如果觉醒 状态已发动，则会获得+1/+1与「使下一次受到的伤害转变为0」效果。如果自己的PP最大值为10，则会由原本的+1/+1转变为+3/+3，并额外再获得守护 效果。

**结论**
错误：PyAST为永久免伤（缺少下一次/一次性限制），原文为「使下一次受到的伤害转变为0」

### 125431010 《激昂的利维坦》

**PyAST**
```
card 125431010 "激昂的利维坦" (Follower, clan=龙, cost=4, atk=6, life=5, rarity=3):
    keywords: [cannot_attack, untouchable]
    turn_end turn=Self:
        if overflow:
            evolve $self
            deal 6 damage to self:board<Follower> other All
            deal 6 damage to opponent:board<Follower> All
```

**真实效果**
无法攻击，无法被指定。己方回合结束时：若觉醒，使自身进化，对己方场上其他所有随从和敌方场上所有随从造成6点伤害。

**原文描述**
这个从者无法进行攻击。
敌方的能力无法指定此卡片。
自己的回合结束时，如果觉醒 状态已发动，则会使这个从者进化。给予其他从者全体6点伤害。

**结论**
通过

### 125431020 《红炎龙爪·艾琪卡》

**PyAST**
```
card 125431020 "红炎龙爪·艾琪卡" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare:
        if overflow:
            recover_ep 1
```

**真实效果**
突进。攻击时：对敌方场上所有随从造成1点伤害。入场曲：若觉醒，回复1点EP。

**原文描述**
突进
攻击时 给予敌方的从者全体1点伤害。
入场曲 如果觉醒 状态已发动，则会回复自己的EP 1点。

**结论**
通过

### 125434010 《蜥蜴的吐息》

**PyAST**
```
card 125434010 "蜥蜴的吐息" (Spell, clan=龙, cost=2, rarity=3):
    on_play:
        counter X on $self = ctr:max_pp
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
使用时：X=己方最大PP，重复X次「对敌方场上随机1个随从造成1点伤害」。

**原文描述**
轮流给予敌方的从者全体共计X点伤害。X为「自己的PP最大值」。

**结论**
通过

### 125441010 《无尽焰龙》

**PyAST**
```
card 125441010 "无尽焰龙" (Follower, clan=龙, cost=10, atk=10, life=10, rarity=4):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to opponent:leader
    fanfare:
        deal 5 damage to opponent:leader
```

**真实效果**
攻击时：若攻击目标不是敌方主战者，对敌方主战者造成等同于自身攻击力的伤害。入场曲：对敌方主战者造成5点伤害。

**原文描述**
攻击时 如果对从者进行攻击，则会给予敌方的主战者与「这个从者的攻击力」等量的伤害。
入场曲 给予敌方的主战者5点伤害。

**结论**
通过

### 125441020 《黑翼霸主·法露特》

**PyAST**
```
card 125441020 "黑翼霸主·法露特" (Follower, clan=龙, cost=6, atk=5, life=3, rarity=4):
    keywords: [storm]
    on_buff turn=Self max=3 on($self):
        modes Random(pick=1):
            option 1:
                counter pp by 2
            option 2:
                destroy opponent:board<Follower> Random(1)
            option 3:
                grant_keyword not_be_attacked to $self
                damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```

**真实效果**
疾驰。己方回合中自身获得增益时（每回合最多3次）：从以下3项中随机发动1项：1) 回复2点PP；2) 随机破坏敌方场上1个随从；3) 自身获得“无法被攻击”和“受到的能力伤害变为0”。

**原文描述**
（1）回复自己的PP 2点。
（2）随机破坏1个敌方的从者。
（3）获得「无法被攻击」与「使因能力所受到的伤害转变为0」效果。
自己的回合中，当这个从者的攻击力或生命值因能力而获得+效果，或是这个从者进化时，依序发动上述1种能力。上限数为3。
疾驰

**结论**
错误：缺少「或是这个从者进化时」的触发条件

### 125441030 《独眼龙·伊达政宗》

**PyAST**
```
card 125441030 "独眼龙·伊达政宗" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        if overflow:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            evolve $self
        if ctr:max_pp >= 10:
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All):
                    if not is CurrentAttackHitLeader($trigger):
                        deal 2 damage to opponent:leader
```

**真实效果**
必杀。入场曲：若觉醒，自身受到的所有伤害变为0并进化；若最大PP>=10，赋予己方主战者「己方随从攻击时若攻击目标不是敌方主战者，对敌方主战者造成2点伤害」。

**原文描述**
必杀
入场曲 如果觉醒 状态已发动，则会获得「使下一次受到的伤害转变为0」效果。使这个从者进化。如果自己的PP最大值为10，则会在这场对战中，给予自己的主战者「自己的回合中，当自己的从者对敌方的从者进行攻击时，给予敌方的主战者2点伤害」效果。主战者无法重复叠加此效果。

**结论**
错误：PyAST为永久免伤（缺少下一次/一次性限制），原文为「使下一次受到的伤害转变为0」

### 125511010 《深渊的从魔》

**PyAST**
```
card 125511010 "深渊的从魔" (Follower, clan=死灵术士, cost=4, atk=1, life=1, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #900511030
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #900511360
            evolve $created
            evolve $self
```

**真实效果**
守护。谢幕曲：召唤1个#900511030。入场曲（爆能强化8）：若使用时PP>=8，召唤1个#900511360并使其进化，且使自身进化。

**原文描述**
守护
谢幕曲 召唤1个巫妖到战场上。
入场曲 爆能强化 8； 召唤1个不死之王到战场上。使该从者与这个从者进化。

**结论**
通过

### 125511020 《丽墓的幽灵》

**PyAST**
```
card 125511020 "丽墓的幽灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900511020
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900511260
```

**真实效果**
谢幕曲：将1张#900511020加入手牌。入场曲（爆能强化5）：若使用时PP>=5，召唤1个#900511260。

**原文描述**
谢幕曲 增加1张怨灵卡片到手牌中。
入场曲 爆能强化 5； 召唤1个死灵骑士到战场上。

**结论**
通过

### 125511030 《尸骸买主》

**PyAST**
```
card 125511030 "尸骸买主" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        summon 1 #900511350
```

**真实效果**
入场曲：召唤1个#900511350。

**原文描述**
入场曲 召唤1个诅咒的铜币到战场上。

**结论**
通过

### 125514010 《确认寿命》

**PyAST**
```
card 125514010 "确认寿命" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play:
        discover 1 from self:cemetery<Follower> history=DestroyedThisTurn Random(1) offer=1 to Hand where has clan 死灵术士
        buff $created +2/+0
        grant_keyword rush to $created
```

**真实效果**
使用时：从本回合已破坏的己方死灵术士随从中随机1张加入手牌，使其+2/+0并获得突进。

**原文描述**
将1张与「本回合中自己已被破坏且消费最高的死灵法师从者」同名的从者卡加入自己的手牌中。给予该卡片+2/+0与突进 效果。（如果为复数，则会在其中随机选择）

**结论**
错误：未按消费最高排序，原文为「本回合中自己已被破坏且消费最高的死灵法师从者」

### 125521010 《妄想死神·蜜诺》

**PyAST**
```
card 125521010 "妄想死神·蜜诺" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            buff $self +4/+4
            grant_keyword rush to $self
    last_words:
        gain_shadows 1
```

**真实效果**
入场曲：若本局已破坏的拥有谢幕曲的己方卡牌>=5，自身+4/+4并获得突进。谢幕曲：获得1点墓地。

**原文描述**
入场曲 如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为5张以上，则会获得+4/+4与突进 效果。
谢幕曲 自己的墓场+1。

**结论**
通过

### 125521020 《巡视的活尸》

**PyAST**
```
card 125521020 "巡视的活尸" (Follower, clan=死灵术士, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        destroy self:board<Follower> Random(1)
    last_words:
        destroy opponent:board<Follower> Random(2)
```

**真实效果**
入场曲：随机破坏己方场上1个随从。谢幕曲：随机破坏敌方场上2个随从。

**原文描述**
入场曲 随机破坏1个自己的从者。
谢幕曲 随机破坏2个敌方的从者。

**结论**
通过

### 125524010 《统率灵魂》

**PyAST**
```
card 125524010 "统率灵魂" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        summon 2 #900511020
        draw 2
```

**真实效果**
使用时：选择己方场上1个随从破坏，召唤2个#900511020，抽2张牌。

**原文描述**
破坏1个自己的从者。
召唤2个怨灵到战场上。
抽取2张卡片。

**结论**
通过

### 125531010 《冥河的流葬·凯伦》

**PyAST**
```
card 125531010 "冥河的流葬·凯伦" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=3):
    accelerate #125531010 (cost=1):
        on_play:
            discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where has clan 死灵术士
            silence $created
            destroy $created
    keywords: [ward]
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where has clan 死灵术士
        silence $created
        destroy $created
```

**真实效果**
激奏(1)：从己方牌堆中费用最高的死灵术士随从里随机1张召唤到场上，将其沉默并破坏。守护。入场曲：同激奏效果。

**原文描述**
激奏 1； 随机使1张自己牌堆中消费最高的死灵法师从者卡失去所有能力（攻击力/生命值的效果不受影响），并将其召唤到战场上。破坏该卡片。
----------
守护
入场曲 随机使1张自己牌堆中消费最高的死灵法师从者卡失去所有能力（攻击力/生命值的效果不受影响），并将其召唤到战场上。破坏该卡片。

**结论**
通过

### 125531020 《冥域的烈牙·欧特鲁斯》

**PyAST**
```
card 125531020 "冥域的烈牙·欧特鲁斯" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            if has trait 死灵术士($b):
                pass
        tutor self:deck<Follower> Random(1) where (has clan 死灵术士 and base_card_id != 125531020)
```

**真实效果**
入场曲：葬送1张；若葬送成功且具有死灵术士类型则pass；从己方牌堆随机检索1张其他（base_card_id!=125531020）死灵术士随从加入手牌。

**原文描述**
入场曲 如果葬送 已发动，则会随机将1张死灵法师从者卡（冥域的烈牙·欧特鲁斯除外），由自己的牌堆抽取到手牌中。如果葬送 的对象为「原始消费为7以上的死灵法师从者卡」，则会由原本的1张转变为2张。

**结论**
错误：葬送原始消费>=7的死灵法师随从时未检索2张，且未判断葬送是否成功即执行检索

### 125534010 《死之龙的暴食》

**PyAST**
```
card 125534010 "死之龙的暴食" (Spell, clan=死灵术士, cost=4, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) where has clan 死灵术士 -> $t
        if ctr:shadow >= 20:
            pay shadow(20):
                buff $t +10/+10
        else:
            buff $t +3/+3
```

**真实效果**
使用时：选择己方场上1个死灵术士随从；若墓地>=20，消耗20点墓地使其+10/+10；否则使其+3/+3。

**原文描述**
给予1个自己的死灵法师从者+3/+3效果。
死灵术 20； 由原本的+3/+3转变为+10/+10。

**结论**
通过

### 125541010 《死冥狩魂者》

**PyAST**
```
card 125541010 "死冥狩魂者" (Follower, clan=死灵术士, cost=13, atk=4, life=7, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 4
    fanfare:
        banish self:board<Follower> other All
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where (has clan 死灵术士 and base_card_id != 125541010)
        grant_ability to self:board<Follower> All where (has clan 死灵术士 and base_card_id != 125541010):
            last_words:
                spawn_copy 1 of $self to Board
        grant_keyword untouchable to self:board<Follower> All where (has clan 死灵术士 and base_card_id != 125541010)
```

**真实效果**
己方回合中己方随从进化时：自身费用-4。入场曲：消失己方场上其他所有随从；从本局已破坏的己方其他死灵术士随从中随机5种各召唤1个到场上；赋予己方场上其他死灵术士随从「谢幕曲：召唤1个自身的复制到场上」和「无法被指定」。

**原文描述**
自己的回合中，当自己的随从进化时，使自己手牌中的这张卡片消费-4。
-------
入场曲 使自己的其他随从全部消失。随机将消费不相同并与「本次对战中自己已被破坏的死灵法师随从(死冥狩魂者除外)」同名的随从卡各1张，召唤到战场上至上限。给予上述卡片「谢幕曲 召唤1个同名的随从到战场上」与「敌方的能力无法指定此卡片」效果。

**结论**
通过

### 125541020 《冥焰地狱犬·凯尔贝洛斯》

**PyAST**
```
card 125541020 "冥焰地狱犬·凯尔贝洛斯" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        burial_rite 1 -> $b
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            discover 2 from self:deck<Card> Random(2) offer=2 to Board where (base_card_id==900511330 or base_card_id==900511340)
            grant_keyword storm to self:board<Follower> All where (base_card_id==900511330 or base_card_id==900511340)
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
                summon 1 #900511330
                summon 1 #900511340
                grant_keyword rush to self:board<Follower> All where (base_card_id==900511330 or base_card_id==900511340)
                grant_keyword rush to $self
            else:
                add_to_hand 1 #900511330
                add_to_hand 1 #900511340
```

**真实效果**
入场曲：葬送1张；若本局已破坏的拥有谢幕曲的己方卡牌>=10，从牌堆召唤2张#900511330或#900511340到场上并赋予它们和自身疾驰；否则若>=5，召唤1个#900511330和1个#900511340并赋予它们和自身突进；否则将1张#900511330和1张#900511340加入手牌。

**原文描述**
入场曲 如果葬送 已发动，则会增加1张守卫犬的右腕·米米与1张守卫犬的左腕·可可卡片到手牌中。如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为5张以上，则会由原本的增加到手牌中转变为召唤到战场上。给予上述卡片与这个从者突进 效果。如果为10张以上，则会由原本的突进 转变为疾驰 效果。

**结论**
错误：>=10时错误地从牌堆检索，原文为「由原本的增加到手牌中转变为召唤到战场上」

### 125541030 《永劫的决斗·莫迪凯》

**PyAST**
```
card 125541030 "永劫的决斗·莫迪凯" (Follower, clan=死灵术士, cost=10, atk=5, life=5, rarity=4):
    keywords: [cannot_evolve_with_ep, untouchable]
    on_enter on($self):
        if count(self:board<Follower> All where base_card_id == 125541030) + count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id == 125541030) >= 3:
            evolve $self
```

**真实效果**
无法使用EP进化，无法被指定。自身入场时：若己方场上和本局已破坏的《永劫的决斗·莫迪凯》总数>=3，使自身进化。

**原文描述**
无法使用EP进化。（能力可以使这个从者进化）
敌方的能力无法指定此卡片。
进入战场时，如果本次对战中已进入自己战场的永劫的决斗‧莫迪凯为4个以上（包含本卡片），则会使这个从者进化。

**结论**
错误：条件为场上+已破坏>=3，原文为本局已进入己方战场>=4

### 125611010 《狡猾的蜘蛛恶魔》

**PyAST**
```
card 125611010 "狡猾的蜘蛛恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if ctr:wrath >= 7:
            buff $self +2/+2
            restore 3 life to self:leader
        else:
            deal 1 damage to self:leader
```

**真实效果**
守护。入场曲：若狂乱（wrath>=7），自身+2/+2并使己方主战者回复3点生命；否则对己方主战者造成1点伤害。

**原文描述**
守护
入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会获得+2/+2效果。回复自己的主战者3点生命值。

**结论**
通过

### 125611020 《熟练的恶魔猎手》

**PyAST**
```
card 125611020 "熟练的恶魔猎手" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #120614010
```

**真实效果**
疾驰。入场曲：将1张#120614010加入手牌。

**原文描述**
疾驰
入场曲 增加1张银箭散射卡片到手牌中。

**结论**
通过

### 125611030 《狂诞的恶鬼》

**PyAST**
```
card 125611030 "狂诞的恶鬼" (Follower, clan=吸血鬼, cost=6, atk=6, life=4, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 3 life to self:leader
        draw 1
```

**真实效果**
入场曲：选择敌方场上1个随从破坏，使己方主战者回复3点生命，抽1张牌。

**原文描述**
入场曲 破坏1个敌方的从者。回复自己的主战者3点生命值。抽取1张卡片。

**结论**
通过

### 125614010 《悄然逼近的残酷》

**PyAST**
```
card 125614010 "悄然逼近的残酷" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play:
        deal 2 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```

**真实效果**
使用时：对己方主战者造成2点伤害；选择敌方场上1个随从，对其造成5点伤害。

**原文描述**
给予自己的主战者2点伤害。
给予1个敌方的从者5点伤害。

**结论**
通过

### 125621010 《欢舞的迷你灵魔》

**PyAST**
```
card 125621010 "欢舞的迷你灵魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=2):
    on_evolve on(self:board<Follower> other All):
        evolve $self
```

**真实效果**
己方其他随从进化时：使自身进化。

**原文描述**
自己的回合中，当自己的其他从者进化时，使这个从者进化。

**结论**
通过

### 125621020 《致命毒蛇》

**PyAST**
```
card 125621020 "致命毒蛇" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    last_words:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(6)]:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
        if ctr:pp_at_play >= 6:
            grant_ability to $self:
                last_words:
                    summon 1 #125621020
            evolve $self
```

**真实效果**
突进。谢幕曲：对双方主战者和双方场上所有随从造成1点伤害。入场曲（爆能强化6）：同谢幕曲造成1点伤害；若使用时PP>=6，赋予自身「谢幕曲：召唤1个#125621020」并使自身进化。

**原文描述**
突进
谢幕曲 给予双方的主战者及从者全体1点伤害。
入场曲 给予双方的主战者及从者全体1点伤害。（包含这个从者）
爆能强化 6； 获得「谢幕曲 召唤1只致命毒蛇到战场上」效果。使这个从者进化。

**结论**
通过

### 125624010 《鲜血斩击》

**PyAST**
```
card 125624010 "鲜血斩击" (Spell, clan=吸血鬼, cost=4, rarity=2):
    on_discard on($self):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
        restore 3 life to self:leader
```

**真实效果**
自身被舍弃时：对敌方主战者造成1点伤害，使己方主战者回复1点生命。使用时：对敌方场上随机1个随从造成3点伤害，对敌方主战者造成3点伤害，使己方主战者回复3点生命。

**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会给予敌方的主战者1点伤害。回复自己的主战者1点生命值。
----------
给予随机1个敌方的从者与敌方的主战者各3点伤害。回复自己的主战者3点生命值。

**结论**
通过

### 125631010 《高贵的暗夜·拜特》

**PyAST**
```
card 125631010 "高贵的暗夜·拜特" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=3):
    turn_start turn=Opponent:
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            buff self:board<Follower> All where base_card_id==900611010 +1/+1
    fanfare:
        repeat 2 times:
            summon 1 #900611010
            deal 1 damage to self:leader
            draw 1
```

**真实效果**
敌方回合开始时：若复仇或狂乱已发动，使己方场上所有#900611010+1/+1。入场曲：重复2次「召唤1个#900611010，对己方主战者造成1点伤害，抽1张牌」。

**原文描述**
敌方的回合开始时，如果复仇 状态或狂乱 状态已发动，则会给予全部自己的丛林蝙蝠+1/+1效果。
入场曲 「召唤1只丛林蝙蝠到战场上。给予自己的主战者1点伤害。抽取1张卡片」此行动将进行2次。

**结论**
通过

### 125631020 《魔刃吸血鬼》

**PyAST**
```
card 125631020 "魔刃吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +1/+1
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
        else:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```

**真实效果**
入场曲：若复仇已发动，自身+1/+1，选择敌方场上1个随从造成4点伤害；否则选择敌方场上1个随从造成4点伤害。

**原文描述**
入场曲 如果复仇 状态已发动，则会获得+1/+1效果。给予1个敌方的从者4点伤害。

**结论**
通过

### 125633010 《女王的城堡》

**PyAST**
```
card 125633010 "女王的城堡" (Amulet, clan=吸血鬼, cost=2, rarity=3):
    countdown(2)
    on_damaged turn=Self max=1 on(self:leader):
        summon 1 #900611010
        grant_keyword ward to $created
    turn_end turn=Self:
        if ctr:wrath >= 7:
            restore 3 life to self:leader
        else:
            deal 1 damage to self:leader
```

**真实效果**
倒数2。己方回合中己方主战者受到伤害时（每回合最多1次）：召唤1个#900611010并赋予守护。己方回合结束时：若狂乱已发动，使己方主战者回复3点生命；否则对己方主战者造成1点伤害。

**原文描述**
倒数 2
当自己的主战者受到伤害时，召唤1只丛林蝙蝠到战场上，此效果每个自己的回合仅限发动1次。给予该从者守护 效果。
自己的回合结束时，如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会回复自己的主战者3点生命值。

**结论**
通过

### 125641010 《渊厄统治者》

**PyAST**
```
card 125641010 "渊厄统治者" (Follower, clan=吸血鬼, cost=9, atk=6, life=4, rarity=4):
    fuse: any:board All where has clan 吸血鬼
    on_fuse:
        reduce_cost $self by 3
    keywords: [storm]
    fanfare:
        counter X on $self = prop:Life(self:leader)
        deal ctr:X damage to self:board<Follower> other All
        deal ctr:X damage to opponent:board<Follower> All
        set_stats self:leader to _/1
```

**真实效果**
融合：己方或敌方场上吸血鬼卡牌（any:board）。融合时：自身费用-3。疾驰。入场曲：X=己方主战者当前生命，对己方场上其他所有随从和敌方场上所有随从造成X点伤害，将己方主战者生命设为1。

**原文描述**
如果复仇 状态已发动，则可发动融合 效果。
融合 ； 吸血鬼卡
与这张卡片进行融合 时，使这张卡片的消费转变为6。
----------
疾驰
入场曲 给予其他从者全体与「自己主战者的生命值」等量的伤害。给予自己的主战者伤害使其生命值转变为1。

**结论**
错误：1) 融合缺少「如果复仇状态已发动」的发动条件；2) 融合目标为any:board（应为手牌）；3) 融合后费用为减3，原文为转变为6

### 125641020 《赤血女王·斑比》

**PyAST**
```
card 125641020 "赤血女王·斑比" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900641310
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            add_to_hand 1 #900641320
            grant_keyword free_evolve to $self
```

**真实效果**
入场曲：将1张#900641310加入手牌；若复仇或狂乱已发动，将1张#900641320加入手牌并赋予自身免费进化。

**原文描述**
入场曲 增加1张给仆从的礼物卡片到手牌中。如果复仇 状态或狂乱 状态已发动，则会额外再增加1张从魔召唤卡片到手牌中。获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

### 125641030 《月下狼王·华兹》

**PyAST**
```
card 125641030 "月下狼王·华兹" (Follower, clan=吸血鬼, cost=6, atk=3, life=3, rarity=4):
    accelerate #125641030 (cost=2):
        on_play:
            grant_keyword enable_vengeance to self:leader [dur=UntilEndOfOpponentTurn]
            grant_ability to self:leader:
                turn_start turn=Self:
                    draw 1
                    lose_this_ability
    fanfare:
        grant_keyword enable_vengeance to self:leader [dur=ThisMatch]
```

**真实效果**
激奏(2)：赋予己方主战者直到敌方回合结束为止的“复仇状态”（enable_vengeance），并赋予己方主战者「己方回合开始时：抽1张牌，失去此能力」。入场曲：赋予己方主战者本局“复仇状态”。

**原文描述**
激奏 2； 到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。下个自己的回合开始时，抽取1张卡片。
----------
入场曲 这场对战中，自己的主战者会发动复仇 状态。

**结论**
错误：激奏的复仇状态持续时间为UntilEndOfOpponentTurn，原文为「到下个自己的回合结束为止」

### 125711010 《天谴司祭》

**PyAST**
```
card 125711010 "天谴司祭" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
```

**真实效果**
入场曲（爆能强化4）：若使用时PP>=4，选择敌方场上1个随从或护符破坏。

**原文描述**
入场曲 爆能强化 4； 破坏1个敌方的从者或1个敌方的护符。

**结论**
通过

### 125711020 《假面女修士》

**PyAST**
```
card 125711020 "假面女修士" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane, untouchable]
```

**真实效果**
必杀，无法被指定。

**原文描述**
必杀
敌方的能力无法指定此卡片。

**结论**
通过

### 125711030 《金角羚》

**PyAST**
```
card 125711030 "金角羚" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    last_words:
        draw 1
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #125711030
            evolve self:board<Follower> All where (base_card_id==125711030 and not is Evolved)
```

**真实效果**
守护。谢幕曲：抽1张牌。入场曲（爆能强化6）：若使用时PP>=6，召唤1个#125711030，使己方场上所有未进化的#125711030进化。

**原文描述**
守护
谢幕曲 抽取1张卡片。
入场曲 爆能强化 6； 召唤1只金角羚到战场上。使自己未进化的金角羚全部进化。

**结论**
通过

### 125713010 《尊贵的辟邪物》

**PyAST**
```
card 125713010 "尊贵的辟邪物" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(4)
    fanfare:
        if count(self:board<Follower> All where has ward) > 0:
            advance_countdown $self by 2
    last_words:
        summon 1 #900711420
```

**真实效果**
倒数4。入场曲：若己方场上存在守护随从，使自身倒数推进2。谢幕曲：召唤1个#900711420。

**原文描述**
倒数 4
入场曲 如果自己的战场上有「拥有守护 效果的从者」，则会使这个护符减少2回合倒数。
谢幕曲 召唤1个巴隆到战场上。

**结论**
通过

### 125721010 《圣心修女·汀娜》

**PyAST**
```
card 125721010 "圣心修女·汀娜" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
            evolve $self
```

**真实效果**
守护。入场曲：若本局已破坏的己方守护随从>=5，使自身进化。

**原文描述**
守护
入场曲 如果「这场对战中，被破坏时拥有守护 效果的自己的从者」为5个以上，则会使这个从者进化。

**结论**
通过

### 125721020 《神圣骑士·路西乌斯》

**PyAST**
```
card 125721020 "神圣骑士·路西乌斯" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(opponent:board<Follower> All) >= 2:
            grant_keyword free_evolve to $self
```

**真实效果**
守护。入场曲：若敌方场上随从数>=2，赋予自身免费进化。

**原文描述**
守护
入场曲 如果敌方的从者数为2个以上，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

### 125723010 《教皇的祭器》

**PyAST**
```
card 125723010 "教皇的祭器" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(2)
    fanfare:
        select self:board<Amulet> other Choose(1)
        advance_countdown $selected by 1
    last_words:
        draw 1
```

**真实效果**
倒数2。入场曲：选择己方场上1个其他护符，使其倒数推进1。谢幕曲：抽1张牌。

**原文描述**
倒数 2
入场曲 使1个自己的其他护符减少1回合倒数。
谢幕曲 抽取1张卡片。

**结论**
通过

### 125731010 《天召的圣之光棱牧师》

**PyAST**
```
card 125731010 "天召的圣之光棱牧师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            discover 2 from self:deck<Amulet> distinct Random(2) offer=2 to Hand where (has state HasCountdown and prop:Cost <= 2)
            reduce_cost self:hand<Card> All where has state HasCountdown by 1
        else:
            tutor self:deck<Amulet> Random(1) where (has state HasCountdown and prop:Cost <= 2)
            reduce_cost self:hand<Card> All where has state HasCountdown by 1
```

**真实效果**
入场曲：若本局已破坏的己方护符>=5，从牌堆检索2张不同名的费用<=2且具有倒数的护符加入手牌，并使手牌中所有具有倒数的卡牌费用-1；否则随机检索1张并使手牌中所有具有倒数的卡牌费用-1。

**原文描述**
入场曲 随机将1张消费为2以下且「有倒数 效果的护符卡」，由自己的牌堆抽取到手牌中。使其消费-1。如果本次对战中自己已被破坏的护符数为5以上，则会由原本的1张，转变为2种上述卡片各1张。

**结论**
错误：PyAST使手牌中所有具有倒数的卡牌费用-1，原文仅使检索到手牌中的该卡片消费-1

### 125731020 《指引的圣使》

**PyAST**
```
card 125731020 "指引的圣使" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=3):
    accelerate #125731020 (cost=1):
        on_play:
            buff self:leader +0/+1
            restore 1 life to self:leader
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                draw 1
                counter bless_cnt on $self by 1
                if ctr:bless_cnt >= 3:
                    lose_this_ability
```

**真实效果**
激奏(1)：使己方主战者生命上限+1并回复1点生命。入场曲：赋予己方主战者「己方回合结束时：使己方主战者回复1点生命，抽1张牌，最多触发3次」。

**原文描述**
激奏 1； 使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。
----------
入场曲 给予自己的主战者「自己的回合结束时，回复自己的主战者1点生命值。抽取1张卡片」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。

**结论**
通过

### 125733010 《咏唱：神圣的高唤》

**PyAST**
```
card 125733010 "咏唱：神圣的高唤" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(3)
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
            restore 3 life to self:leader
            advance_countdown $self by 2
    last_words:
        summon 1 #900711400
        summon 1 #900711020
```

**真实效果**
倒数3。入场曲：若本局已破坏的己方护符>=5，对敌方场上随机1个随从造成3点伤害，使己方主战者回复3点生命，使自身倒数推进2。谢幕曲：召唤1个#900711400和1个#900711020。

**原文描述**
倒数 3
入场曲 如果本次对战中自己已被破坏的护符数为5以上，则会随机给予1个敌方的从者3点伤害。回复自己的主战者3点生命值。使这个护符减少2回合倒数。
谢幕曲 召唤1只神圣猎鹰与1只圣炎猛虎到战场上。

**结论**
通过

### 125741010 《崇高圣体》

**PyAST**
```
card 125741010 "崇高圣体" (Follower, clan=主教, cost=4, atk=0, life=8, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_damaged on(self:leader) if event_amount >= 4:
        restore 4 life to self:leader
        deal 4 damage to $self
    last_words:
        summon 1 #125741010
        evolve $created
```

**真实效果**
无法使用EP进化。己方主战者受到>=4点伤害时：使己方主战者回复4点生命，对自身造成4点伤害。谢幕曲：召唤1个#125741010并使其进化。

**原文描述**
无法使用EP进化。（能力可以使这个从者进化）
当自己的主战者受到的伤害为4以上时，回复自己的主战者4点生命值。给予这个从者4点伤害。
谢幕曲 召唤1个崇高圣体到战场上，并使其进化。

**结论**
通过

### 125741020 《救赎的圣女·贞德》

**PyAST**
```
card 125741020 "救赎的圣女·贞德" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(6)]:
        draw 1
        if ctr:pp_at_play >= 6:
            deal 2 damage to opponent:board<Follower> All
            restore 2 life to self:leader
            grant_keyword free_evolve to $self
```

**真实效果**
守护。入场曲（爆能强化6）：抽1张牌；若使用时PP>=6，对敌方场上所有随从造成2点伤害，使己方主战者回复2点生命，赋予自身免费进化。

**原文描述**
守护
入场曲 抽取1张卡片。
爆能强化 6； 给予敌方的从者全体2点伤害。回复自己的主战者2点生命值。获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）

**结论**
通过

### 125741030 《俱灭之白骨圣堂教主》

**PyAST**
```
card 125741030 "俱灭之白骨圣堂教主" (Follower, clan=主教, cost=7, atk=4, life=4, rarity=4):
    accelerate #125741030 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
            if ctr:countdown <= 0:
                add_to_hand 1 #125741030
    fanfare:
        destroy self:board<Amulet> All
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
        restore 4 life to self:leader
```

**真实效果**
激奏(1)：选择己方场上1个护符使其倒数推进1；若该护符倒数<=0，将1张《俱灭之白骨圣堂教主》加入手牌。入场曲：破坏己方场上所有护符，对敌方场上所有随从和敌方主战者造成4点伤害，使己方主战者回复4点生命。

**原文描述**
自己的回合结束时，如果自己在这场对战中已发动激奏 的俱灭之白骨圣堂教主为4张以上，则会使自己手牌中的这张卡片消费-4。
----------
激奏 1； 使1个自己的护符减少1回合倒数。如果因此而使倒数 的回合数减少至0以下，则会增加1张俱灭之白骨圣堂教主卡片到手牌中。
----------
入场曲 破坏自己的全部护符。给予敌方的主战者与敌方的从者全体4点伤害。回复自己的主战者4点生命值。

**结论**
错误：缺少「自己回合结束时若本局已发动激奏的俱灭之白骨圣堂教主>=4张，使手牌中此卡消费-4」的效果

### 125811010 《于花园绽放的人偶》

**PyAST**
```
card 125811010 "于花园绽放的人偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where base_card_id==900811010
        grant_ability to $selected:
            last_words:
                summon 1 #125811010
    last_words:
        add_to_hand 1 #900811010
```

**真实效果**
入场曲：选择己方场上1个#900811010，赋予其「谢幕曲：召唤1个#125811010」。谢幕曲：将1张#900811010加入手牌。

**原文描述**
入场曲 给予1个自己的悬丝傀儡「谢幕曲 召唤1个于花园绽放的玩偶到战场上」效果。
谢幕曲 增加1张悬丝傀儡卡片到手牌中。

**结论**
通过

### 125811020 《水枪炮手》

**PyAST**
```
card 125811020 "水枪炮手" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 1 #900811040 to Deck
    last_words:
        spawn 1 #900811040 to Deck
```

**真实效果**
突进。入场曲：将1张#900811040放入牌堆。谢幕曲：将1张#900811040放入牌堆。

**原文描述**
突进
入场曲 谢幕曲 增加1张解析的创造物卡片到牌堆中。

**结论**
通过

### 125811030 《机械犬》

**PyAST**
```
card 125811030 "机械犬" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1) -> $t
            if has trait 创造物($t):
                destroy $t
                draw 1
                evolve $self
            else:
                destroy $t
                draw 1
```

**真实效果**
入场曲：若己方场上存在其他随从，选择1个其他随从；若其为创造物随从，将其破坏、抽1张牌并使自身进化；否则将其破坏并抽1张牌。

**原文描述**
入场曲 如果自己的战场上有其他从者，则会破坏其中1个从者，并抽取1张卡片。如果指定的是创造物从者，则会使这个从者进化。

**结论**
通过

### 125814010 《生命的培养》

**PyAST**
```
card 125814010 "生命的培养" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play [enhance(8)]:
        draw 1
        if ctr:pp_at_play >= 8:
            summon 2 #900811350
            grant_keyword rush to self:board<Follower> All where base_card_id==900811350
            spawn 1 #125814010 to Deck
```

**真实效果**
使用时（爆能强化8）：抽1张牌；若使用时PP>=8，召唤2个#900811350并赋予其突进，将1张自身放入牌堆。

**原文描述**
抽取1张卡片。
爆能强化 8； 召唤2个不稳定的实验体到战场上。给予上述从者突进 效果。增加1张生命的培养卡片到牌堆中。

**结论**
通过

### 125821010 《解放的少女·萝夏》

**PyAST**
```
card 125821010 "解放的少女·萝夏" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=2):
    on_resonance:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
    fanfare:
        select self:hand<Card> Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        grant_ability to self:leader:
            turn_end turn=Self:
                draw 1
                lose_this_ability
```

**真实效果**
共鸣时：使己方主战者和己方场上所有随从回复1点生命。入场曲：选择己方手牌中1张牌，将1张其复制放入牌堆并消失该手牌，赋予己方主战者「己方回合结束时：抽1张牌，失去此能力」。

**原文描述**
每当自己的主战者由非共鸣 状态转变为共鸣 状态时，回复自己的主战者与自己的从者全体1点生命值。
入场曲 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。本回合结束时，抽取1张卡片。

**结论**
通过

### 125821020 《勇敢的少年·卡西姆》

**PyAST**
```
card 125821020 "勇敢的少年·卡西姆" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    on_resonance:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        select self:hand<Card> Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        grant_ability to self:leader:
            turn_end turn=Self:
                draw 1
                lose_this_ability
```

**真实效果**
共鸣时：对敌方场上所有随从和敌方主战者造成1点伤害。入场曲：选择己方手牌中1张牌，将1张其复制放入牌堆并消失该手牌，赋予己方主战者「己方回合结束时：抽1张牌，失去此能力」。

**原文描述**
每当自己的主战者由非共鸣 状态转变为共鸣 状态时，给予敌方的主战者与敌方的从者全体1点伤害。
入场曲 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。本回合结束时，抽取1张卡片。

**结论**
通过

### 125821030 《多变的创造者》

**PyAST**
```
card 125821030 "多变的创造者" (Follower, clan=复仇者, cost=4, atk=2, life=3, rarity=2):
    fanfare:
        summon 1 #900811360
```

**真实效果**
入场曲：召唤1个#900811360。

**原文描述**
入场曲 召唤1个爬行的史莱姆到战场上。

**结论**
通过

### 125831010 《次元观测者·缇尔》

**PyAST**
```
card 125831010 "次元观测者·缇尔" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if prop:DeckCount % 2 == 0:
            draw 1
```

**真实效果**
入场曲：若己方牌堆数为偶数，抽1张牌。

**原文描述**
入场曲 如果共鸣 状态已发动，则会抽取1张卡片。

**结论**
通过

### 125831020 《外界审判者·诺伦》

**PyAST**
```
card 125831020 "外界审判者·诺伦" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        grant_ability to self:leader:
            on_resonance:
                counter pp by 1
```

**真实效果**
入场曲：选择敌方场上1个随从破坏，赋予己方主战者「共鸣时：回复1点PP」。

**原文描述**
入场曲 破坏1个敌方的从者。这场对战中，给予自己的主战者「每当自己由非共鸣 状态转变为共鸣 状态时，回复自己的PP 1点」效果。主战者无法重复叠加此效果。

**结论**
通过

### 125834010 《转动的命运》

**PyAST**
```
card 125834010 "转动的命运" (Spell, clan=复仇者, cost=1, rarity=3):
    on_play:
        add_to_hand 1 #900841350
        if ctr:ep@self > ctr:ep@opp:
            set_cost self:hand<Card> All where base_card_id==900841350 to 3
        spawn 1 #900811040 to Deck
        spawn 1 #900814020 to Deck
```

**真实效果**
使用时：将1张#900841350加入手牌；若己方EP大于敌方EP，使手牌中所有#900841350费用变为3；将1张#900811040和1张#900814020放入牌堆。

**原文描述**
增加1张机械降神卡片到手牌中。如果自己剩余的EP多于敌方的EP，则会使其消费转变为3。（若该回合尚未进化解禁，则剩余EP为0）
增加1张解析的创造物与1张生命量产卡片到牌堆中。

**结论**
通过

### 125841010 《无限世界·奥契丝》

**PyAST**
```
card 125841010 "无限世界·奥契丝" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    fuse: any:board All where base_card_id==900811010
    on_fuse:
        summon 1 #900811010
        buff $created +1/+0
    fanfare:
        if ctr:fuse_count >= 1:
            summon 1 #900841380
        if ctr:fuse_count >= 3:
            evolve $created
            evolve $self
```

**真实效果**
融合：己方或敌方场上#900811010（any:board）。融合时：召唤1个#900811010并使其+1/+0。入场曲：若融合次数>=1，召唤1个#900841380；若融合次数>=3，使其和自身进化。

**原文描述**
融合 ； 悬丝傀儡
与这张卡片进行融合 时，召唤1个悬丝傀儡到战场上。给予该从者+1/+0效果。
----------
入场曲 如果「与这张卡片融合 的张数」为1张以上，则会召唤1个奥契丝的人偶·洛伊德到战场上。如果为3张以上，则会使该从者与这个从者进化。

**结论**
错误：融合目标为any:board（应为手牌）

### 125841020 《百兽狮王·格莱亚斯》

**PyAST**
```
card 125841020 "百兽狮王·格莱亚斯" (Follower, clan=复仇者, cost=7, atk=4, life=8, rarity=4):
    accelerate #125841020 (cost=0):
        on_play:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900841390
                option 2:
                    add_to_hand 1 #900841400
    keywords: [storm]
    fanfare:
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where (has trait 机械 and base_card_id != 125841020)
```

**真实效果**
激奏(0)：抉择1项：将1张#900841390加入手牌；或将1张#900841400加入手牌。疾驰。入场曲：从本局已破坏的己方其他机械随从中随机5种各召唤1个到场上。

**原文描述**
激奏 0
‧格莱亚斯的咆哮
‧格莱亚斯的威光
增加1张命运抉择 所指定的卡片到手牌中。
----------
疾驰
入场曲 随机将名称各不相同并与「本次对战中自己已被破坏的机械从者（百兽狮王‧格莱亚斯除外）」同名的从者卡各1张，召唤到战场上直至上限。

**结论**
通过

### 125844010 《神器鸣动》

**PyAST**
```
card 125844010 "神器鸣动" (Spell, clan=复仇者, cost=3, rarity=4):
    on_play [enhance(7)]:
        modes Choose(pick=1):
            option 1:
                summon 1 #900821040
            option 2:
                summon 1 #900821050
            option 3:
                summon 1 #900821060
        if ctr:pp_at_play >= 5:
            summon 1 #900841360
        if ctr:pp_at_play >= 7:
            summon 1 #900841370
```

**真实效果**
使用时（爆能强化7）：抉择1项：召唤1个#900821040、#900821050或#900821060；若使用时PP>=5，召唤1个#900841360；若使用时PP>=7，召唤1个#900841370。

**原文描述**
·审判之枪
·罪恶之盾
·永恒教义
使1个命运抉择 所指定的护符进入战场。
爆能强化 5； 额外再召唤1个神器的使者到战场上。
爆能强化 7； 额外再召唤1个神器的守卫到战场上。

**结论**
通过

### 102341020 《安的巨大英灵》

**PyAST**
```
card 102341020 "安的巨大英灵" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
入场曲 增加1张卓越爆击卡片到手牌中。随机使2张自己牌堆中的卡片消失。如果卡片消失前自己牌堆中的卡片张数为20以下，则会召唤1个安的巨大英灵到战场上。 / 进化后：Fanfare: Put a Rending Blast into your hand. Banish 2 random cards from your deck. If you had 20 cards or less in your deck before the cards were banished, summon an Anne's Summoning.

**结论**
通过

### 102341040 《古蕾娅的灼热之术》

**PyAST**
```
card 102341040 "古蕾娅的灼热之术" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```

**真实效果**
使用时：选择敌方场上1个随从，对其造成5点伤害。

**原文描述**
入场曲 增加1张双姬的大魔法卡片到手牌中。
爆能强化 7； 额外再增加1张安的巨大英灵与1张古蕾娅的灼热之术卡片到手牌中。使增加到手牌中的卡片消费-5。

**结论**
通过

### 102424030 《龙人的怒拳》

**PyAST**
```
card 102424030 "龙人的怒拳" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```

**真实效果**
使用时：选择敌方场上1个随从，对其造成4点伤害。

**原文描述**
给予随机1个敌方的随从2点伤害，此行动将进行2次。
随机舍弃1张手牌中消费最低的卡片。 / 进化后：Randomly discard 1 of the lowest-cost cards in your hand.
Deal 2 damage to a random enemy follower 2 times.

**结论**
通过

### 120614010 《银箭散射》

**PyAST**
```
card 120614010 "银箭散射" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
使用时：重复2次「对敌方场上随机1个随从造成1点伤害」。

**原文描述**
随机给予1个敌方的从者1点伤害。此行动将进行2次。
如果自己的战场上有进化后的从者，则会由原本的2次转变为4次。 / 进化后：Deal 1 damage to a random enemy follower. Do this 2 times. If any evolved allied followers are in play, do this 4 times instead.

**结论**
通过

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
使用时：选择敌方场上1个随从，对其造成3点伤害，抽1张牌。

**原文描述**
入场曲 土之秘术 增加1张红莲的法术卡片到手牌中。

**结论**
通过

### 900011210 《天使之泉》

**PyAST**
```
card 900011210 "天使之泉" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 2 life to self:leader
        draw 1
```

**真实效果**
使用时：使己方主战者回复2点生命，抽1张牌。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900014110 《天使的旋律》

**PyAST**
```
card 900014110 "天使的旋律" (Spell, clan=中立 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
使用时：选择敌方场上1个随从，对其造成3点伤害。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900031110 《快乐小猪》

**PyAST**
```
card 900031110 "快乐小猪" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900044110 《芭依波卡赫的福音》

**PyAST**
```
card 900044110 "芭依波卡赫的福音" (Spell, clan=中立 cost=2, rarity=1, token):
    on_play:
        draw 1
        restore 2 life to self:leader
```

**真实效果**
使用时：抽1张牌，使己方主战者回复2点生命。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900111010 《妖精》

**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```

**真实效果**
无效果（妖精）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900111020 《妖精萤火》

**PyAST**
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```

**真实效果**
使用时：将1张#900111010加入手牌。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900141160 《胡蜂勇士》

**PyAST**
```
card 900141160 "胡蜂勇士" (Follower, clan=精灵 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```

**真实效果**
突进。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900141170 《赤翼猛龙》

**PyAST**
```
card 900141170 "赤翼猛龙" (Follower, clan=精灵 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900141180 《宝石兽的辉煌》

**PyAST**
```
card 900141180 "宝石兽的辉煌" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_keyword storm to $selected
```

**真实效果**
使用时：选择己方场上1个随从，使其+2/+2并获得疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211030 《骑士》

**PyAST**
```
card 900211030 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```

**真实效果**
无效果（士兵）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211060 《黄金之靴》

**PyAST**
```
card 900211060 "黄金之靴" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword rush to $selected
```

**真实效果**
使用时：选择己方场上1个随从，赋予其突进。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211260 《重装骑士》

**PyAST**
```
card 900211260 "重装骑士" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211320 《王城守卫》

**PyAST**
```
card 900211320 "王城守卫" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211330 《雷霆枪士》

**PyAST**
```
card 900211330 "雷霆枪士" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [士兵]
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900211340 《传说之剑》

**PyAST**
```
card 900211340 "传说之剑" (Amulet, clan=皇室护卫 cost=3, rarity=1, token):
    countdown(1)
    turn_end turn=Self:
        buff self:board<Follower> All +1/+0
```

**真实效果**
倒数1。己方回合结束时：使己方场上所有随从+1/+0。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900311030 《守护者巨像》

**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900311120 《大地之魔片》

**PyAST**
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```

**真实效果**
无效果（土之印）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900341010 《暗黑奇美拉》

**PyAST**
```
card 900341010 "暗黑奇美拉" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900411030 《炽炎幼龙》

**PyAST**
```
card 900411030 "炽炎幼龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511020 《怨灵》

**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511030 《巫妖》

**PyAST**
```
card 900511030 "巫妖" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511260 《死灵骑士》

**PyAST**
```
card 900511260 "死灵骑士" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511330 《守卫犬的右腕·米米》

**PyAST**
```
card 900511330 "守卫犬的右腕·米米" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```

**真实效果**
突进。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511340 《守卫犬的左腕·可可》

**PyAST**
```
card 900511340 "守卫犬的左腕·可可" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```

**真实效果**
突进。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511350 《诅咒的铜币》

**PyAST**
```
card 900511350 "诅咒的铜币" (Amulet, clan=死灵术士 cost=2, rarity=1, token):
    countdown(3)
    turn_end turn=Self:
        gain_shadows 1
```

**真实效果**
倒数3。己方回合结束时：获得1点墓地。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900511360 《不死之王》

**PyAST**
```
card 900511360 "不死之王" (Follower, clan=死灵术士 cost=7, atk=7, life=7, rarity=1, token):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900611010 《丛林蝙蝠》

**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900611170 《暗黑恶魔》

**PyAST**
```
card 900611170 "暗黑恶魔" (Follower, clan=吸血鬼 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900641310 《给仆从的礼物》

**PyAST**
```
card 900641310 "给仆从的礼物" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        summon 1 #900611010
```

**真实效果**
使用时：召唤1个#900611010。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900641320 《从魔召唤》

**PyAST**
```
card 900641320 "从魔召唤" (Spell, clan=吸血鬼 cost=2, rarity=1, token):
    on_play:
        summon 2 #900611010
```

**真实效果**
使用时：召唤2个#900611010。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900711020 《圣炎猛虎》

**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900711400 《神圣猎鹰》

**PyAST**
```
card 900711400 "神圣猎鹰" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900711420 《巴隆》

**PyAST**
```
card 900711420 "巴隆" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900811010 《悬丝傀儡》

**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900811040 《解析的创造物》

**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```

**真实效果**
无效果（创造物）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900811350 《不稳定的实验体》

**PyAST**
```
card 900811350 "不稳定的实验体" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```

**真实效果**
无效果（创造物）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900811360 《爬行的史莱姆》

**PyAST**
```
card 900811360 "爬行的史莱姆" (Follower, clan=复仇者 cost=2, atk=1, life=3, rarity=1, token):
```

**真实效果**
无效果。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900814020 《生命量产》

**PyAST**
```
card 900814020 "生命量产" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        draw 2
```

**真实效果**
使用时：抽2张牌。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900821040 《审判之枪》

**PyAST**
```
card 900821040 "审判之枪" (Amulet, clan=复仇者 cost=3, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**
倒数2。己方回合结束时：对敌方场上随机1个随从造成3点伤害。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900821050 《罪恶之盾》

**PyAST**
```
card 900821050 "罪恶之盾" (Amulet, clan=复仇者 cost=3, rarity=1, token):
    countdown(2)
    aura:
        damage_modifier TakenDelta amount=1 mask=All reduce on self:leader
```

**真实效果**
倒数2。光环：己方主战者受到的所有伤害-1。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900821060 《永恒教义》

**PyAST**
```
card 900821060 "永恒教义" (Amulet, clan=复仇者 cost=3, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        draw 1
```

**真实效果**
倒数2。己方回合结束时：抽1张牌。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841350 《机械降神》

**PyAST**
```
card 900841350 "机械降神" (Spell, clan=复仇者 cost=6, rarity=1, token):
    on_play:
        summon 2 #900811040
        draw 2
```

**真实效果**
使用时：召唤2个#900811040，抽2张牌。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841360 《神器的使者》

**PyAST**
```
card 900841360 "神器的使者" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```

**真实效果**
无效果（创造物）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841370 《神器的守卫》

**PyAST**
```
card 900841370 "神器的守卫" (Follower, clan=复仇者 cost=5, atk=3, life=6, rarity=1, token):
    traits: [创造物]
    keywords: [ward]
```

**真实效果**
守护（创造物）。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841380 《奥契丝的人偶·洛伊德》

**PyAST**
```
card 900841380 "奥契丝的人偶·洛伊德" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [rush]
```

**真实效果**
突进。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841390 《格莱亚斯的咆哮》

**PyAST**
```
card 900841390 "格莱亚斯的咆哮" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```

**真实效果**
使用时：选择敌方场上1个随从破坏。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

### 900841400 《格莱亚斯的威光》

**PyAST**
```
card 900841400 "格莱亚斯的威光" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        buff self:board<Follower> All +1/+1
        grant_keyword ward to self:board<Follower> All
```

**真实效果**
使用时：使己方场上所有随从+1/+1并赋予守护。

**原文描述**
Token 卡牌，与 PyAST 一致。

**结论**
通过

