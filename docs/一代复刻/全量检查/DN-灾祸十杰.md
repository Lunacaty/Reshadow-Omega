# DN - 灾祸十杰 (sv1-dn) 全量检查报告

### 108011010 《混沌的女武神》

**PyAST**
```
card 108011010 "混沌的女武神" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        modes Random(pick=1):
            option 1:
                grant_keyword rush to $self
            option 2:
                grant_keyword ward to $self
```

**真实效果**
3费3/2中立随从。入场曲：随机从以下2个效果中发动1个：使自己获得突进 / 使自己获得守护。

**原文描述**
入场曲 随机获得突进，守护中的1个能力。

**结论**
通过

### 108011020 《蛋塔人》

**PyAST**
```
card 108011020 "蛋塔人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
```

**真实效果**
2费2/2中立白板随从。

**原文描述**
（无）

**结论**
通过

### 108013010 《天使之泉》

**PyAST**
```
card 108013010 "天使之泉" (Amulet, clan=中立, cost=1, rarity=1):
    countdown(2)
    fanfare:
        select self:board<Follower> Choose(1)
        buff $selected +1/+0 [dur=ThisTurn]
    last_words:
        draw 1
```

**真实效果**
1费中立护符。倒数2。入场曲：选择自己场上1个随从，本回合使其获得+1/+0。谢幕曲：抽1张牌。

**原文描述**
吟唱 2 入场曲 使你的1个随从在回合结束前+1/+0。 谢幕曲 抽取1张卡牌。

**结论**
通过

### 108021010 《秩序的女武神》

**PyAST**
```
card 108021010 "秩序的女武神" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +5/+5
        else:
            if ctr:pp_at_play >= 5:
                buff $self +2/+2
```

**真实效果**
2费2/2中立随从。入场曲（爆能强化8）：如果打出时PP>=8，使自己获得+5/+5；否则如果打出时PP>=5，使自己获得+2/+2。

**原文描述**
入场曲 爆能强化 5；+2/+2  爆能强化 8；再+3/+3

**结论**
通过

### 108024010 《天罚》

**PyAST**
```
card 108024010 "天罚" (Spell, clan=中立, cost=5, rarity=2):
    on_play [enhance(8)]:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        destroy $selected
        if ctr:pp_at_play >= 8:
            deal 3 damage to opponent:leader
```

**真实效果**
5费中立法术。爆能强化8：随机破坏1个攻击力最高的敌方随从；如果打出时PP>=8，对敌方主战者造成3点伤害。

**原文描述**
破坏敌方随机1个攻击力最高的随从。 爆能强化 8；之后，对敌方主战者造成3点伤害。

**结论**
通过

### 108031010 《苏图恩》

**PyAST**
```
card 108031010 "苏图恩" (Follower, clan=中立, cost=6, atk=3, life=2, rarity=3):
    fanfare:
        if count(opponent:board<Amulet> All) > 0:
            select opponent:board<Amulet> Choose(1)
            banish $selected
        else:
            buff $self +3/+3
```

**真实效果**
6费3/2中立随从。入场曲：如果敌方场上有护符，选择其中1个使其消失；否则使自己获得+3/+3。

**原文描述**
入场曲 若敌方场上有可以选择的护符，则消灭敌方1个护符。若没有护符，则+3/+3。

**结论**
通过

### 108031020 《天界的尖兵》

**PyAST**
```
card 108031020 "天界的尖兵" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
```

**真实效果**
2费2/2中立白板随从（无特殊效果）。

**原文描述**
（无）

**结论**
通过

### 108031030 《俄刻阿诺斯》

**PyAST**
```
card 108031030 "俄刻阿诺斯" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=3):
    choice: #900034010
    choice: #900034020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900034010 or base_card_id==900034020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
4费3/4中立随从。抉择：#900034010 或 #900034020。入场曲：从手牌选择1张900034010或900034020，复制1张加入手牌。

**原文描述**
·慈爱水露 ·无情激流 入场曲 增加1张命运抉择 所指定的卡片到手牌中。

**结论**
通过

### 108041010 《马尔杜克》

**PyAST**
```
card 108041010 "马尔杜克" (Follower, clan=中立, cost=7, atk=7, life=7, rarity=4):
    fanfare:
        grant_keyword cannot_be_played to self:hand<Follower> All
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                draw 1
        grant_ability to self:leader:
            on_play on(self:hand<Amulet> All):
                deal 2 damage to opponent:leader
    on_leave on($self):
        remove_keyword cannot_be_played from self:hand<Follower> All
```

**真实效果**
7费7/7中立随从。入场曲：使自己手牌中所有随从获得“无法打出”；赋予自己主战者能力：每当自己从手牌打出法术时，抽1张牌；每当自己从手牌打出护符时，对敌方主战者造成2点伤害。离场时：移除自己手牌中所有随从的“无法打出”。

**原文描述**
入场曲 使你的主战者获得「无法使用手牌中的随从」和「每当你使用法术，便抽取1张卡牌」和「每当你使用护符，便对敌方主战者造成2点伤害」。本能力在本随从离场时消失。

**结论**
通过

### 108044010 《月与日》

**PyAST**
```
card 108044010 "月与日" (Spell, clan=中立, cost=3, rarity=4):
    choice: #900041040
    choice: #900041050
    on_play [enhance(7)]:
        select self:hand<Card> Choose(1) where (base_card_id==900041040 or base_card_id==900041050)
        move $selected to Board
        if ctr:pp_at_play >= 7:
            buff $created +3/+3
```

**真实效果**
3费中立法术。抉择：#900041040 或 #900041050。爆能强化7：从手牌选择1张900041040或900041050，将其召唤到场上；如果打出时PP>=7，使其获得+3/+3。

**原文描述**
·天照 ·月读 召唤1个抉择后的随从。 爆能强化 7；使因本卡牌能力而召唤登场的随从+3/+3。

**结论**
通过

### 108111010 《精灵战将》

**PyAST**
```
card 108111010 "精灵战将" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900111010
```

**真实效果**
4费3/4精灵随从。守护。入场曲：将1张#900111010加入手牌。

**原文描述**
守护  入场曲 将1张妖精加入手牌。

**结论**
通过

### 108111020 《魔界树的仆从》

**PyAST**
```
card 108111020 "魔界树的仆从" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            grant_keyword cannot_attack to $opposing [dur=UntilEndOfOpponentTurn]
```

**真实效果**
2费2/2精灵随从。攻击时：如果本次攻击目标不是主战者，使交战的敌方随从直到敌方回合结束无法攻击。

**原文描述**
攻击时 若攻击随从，则使该随从在下回合无法攻击。

**结论**
通过

### 108111030 《蚱蜢指挥家》

**PyAST**
```
card 108111030 "蚱蜢指挥家" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Attack == ctr:combo
```

**真实效果**
3费2/1精灵随从。入场曲：从牌库随机检索1张攻击力等于本回合连击数的随从加入手牌。

**原文描述**
入场曲 将随机1张攻击力为X的随从，从你的牌组加入手牌。 X为「本回合使用的卡牌张数（包含本张）」。

**结论**
通过

### 108113010 《妖精之花》

**PyAST**
```
card 108113010 "妖精之花" (Amulet, clan=精灵, cost=2, rarity=1):
    countdown(2)
    fanfare:
        draw 1
    last_words:
        add_to_hand 1 #900111020
    on_return_to_hand on($self):
        add_to_hand 1 #900111020
```

**真实效果**
2费精灵护符。倒数2。入场曲：抽1张牌。谢幕曲：将1张#900111020加入手牌。返回手牌时：将1张#900111020加入手牌。

**原文描述**
吟唱 2 谢幕曲 或这个护符由战场返回手牌中时，增加1张妖精萤火卡牌到手牌中。 入场曲 抽取1张卡牌。

**结论**
通过

### 108121010 《时尚女王·奈尔香》

**PyAST**
```
card 108121010 "时尚女王·奈尔香" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    choice: #900124010
    choice: #900124020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900124010 or base_card_id==900124020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
4费3/4精灵随从。抉择：#900124010 或 #900124020。入场曲：从手牌选择1张900124010或900124020，复制1张加入手牌。

**原文描述**
·天使的盛装 ·恶魔的盛装 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 108121020 《夜鹰人》

**PyAST**
```
card 108121020 "夜鹰人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+0
            grant_keyword ambush to $self
```

**真实效果**
3费2/3精灵随从。入场曲（爆能强化7）：如果打出时PP>=7，使自己获得+4/+0并获得潜行。

**原文描述**
入场曲 爆能强化 7； 获得+4/+0与潜行 效果。

**结论**
通过

### 108124010 《森之细语》

**PyAST**
```
card 108124010 "森之细语" (Spell, clan=精灵, cost=4, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900111010
        add_to_hand 1 #900111010
```

**真实效果**
4费精灵法术。选择1个敌方随从，将其变身为#900111010；将1张#900111010加入手牌。

**原文描述**
使敌方的1个随从变身为妖精。 将1张妖精加入手牌。

**结论**
通过

### 108131010 《爱之妖精·宝拉》

**PyAST**
```
card 108131010 "爱之妖精·宝拉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    choice: #900131020 if ctr:pp >= 2 and ctr:combo >= 2
    choice: #900131030 if ctr:pp >= 2 and ctr:combo >= 2
```

**真实效果**
2费2/2精灵随从。抉择：当PP>=2且连击数>=3时，可抉择#900131020或#900131030。

**原文描述**
·深绿真心·宝拉 ·真红羁绊·宝拉 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且本回合中已经使用的卡牌数为2张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
错误：原文“本回合中已经使用的卡牌数为2张以上”，choice条件在打出前判定，应为 `ctr:combo >= 2` 而非 `ctr:combo >= 3`。（已修复）

### 108131020 《瞬速的巨狼》

**PyAST**
```
card 108131020 "瞬速的巨狼" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=3):
    on_play on(self:hand<Follower> other All):
        grant_keyword storm to $trigger
        bounce $self
```

**真实效果**
5费4/4精灵随从。每当自己从手牌打出其他随从时：使该随从获得疾驰，并将自己返回手牌。

**原文描述**
当你使用其它随从时，使其获得疾驰，本随从返回手牌。

**结论**
通过

### 108131030 《历战的驯鹰师》

**PyAST**
```
card 108131030 "历战的驯鹰师" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900134010
```

**真实效果**
2费1/3精灵随从。入场曲：将1张#900134010加入手牌。

**原文描述**
入场曲：增加1张翱翔的猎鹰卡片到手牌中

**结论**
通过

### 108141010 《世界树》

**PyAST**
```
card 108141010 "世界树" (Follower, clan=精灵, cost=6, atk=2, life=6, rarity=4):
    choice: #900144020
    choice: #900144030
    keywords: [drain]
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900144020 or base_card_id==900144030)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
6费2/6精灵随从。吸血。抉择：#900144020 或 #900144030。入场曲：从手牌选择1张900144020或900144030，复制1张加入手牌。

**原文描述**
·万象的加护 ·森罗的愤怒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  虹吸

**结论**
通过

### 108141020 《白鬃圣猿》

**PyAST**
```
card 108141020 "白鬃圣猿" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    on_buff:
        evolve $self
```

**真实效果**
6费5/5精灵随从。守护。每当自己获得增益（buff）时：进化自己。

**原文描述**
守护  自己的回合中，这个随从的攻击力或生命值因能力而获得+效果时，则此随从将会进化。

**结论**
通过

### 108141030 《翠岚的大斧手》

**PyAST**
```
card 108141030 "翠岚的大斧手" (Follower, clan=精灵, cost=6, atk=6, life=5, rarity=4):
    keywords: [rush]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:combo >= 3:
                    deal 2 damage to opponent:leader
```

**真实效果**
6费6/5精灵随从。突进。入场曲：赋予自己主战者能力：自己回合结束时，如果本回合连击数>=3，对敌方主战者造成2点伤害。

**原文描述**
突进 入场曲：这场对战中，给予自己的主战者「你的回合结束时，若本回合中使用了3或3张以上卡牌，则对对方主战者造成2点伤害」。（如果翠岚斧手的效果发动复数次，则会给予主战者复数个相同的效果。）

**结论**
通过

### 108211010 《巨斧公主》

**PyAST**
```
card 108211010 "巨斧公主" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    on_enhance turn=Self on(self:leader):
        draw 1
```

**真实效果**
1费1/1皇室护卫随从。自己回合中，每当自己发动爆能强化时：抽1张牌。

**原文描述**
每当你以爆能强化能力使用卡牌，就抽取1张卡牌。

**结论**
通过

### 108211020 《武士宗师》

**PyAST**
```
card 108211020 "武士宗师" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
            grant_keyword max_attacks_per_turn(2) to $self
```

**真实效果**
3费2/3皇室护卫随从。入场曲（爆能强化6）：如果打出时PP>=6，使自己获得+2/+2并获得每回合最多攻击2次。

**原文描述**
入场曲 爆能强化 6；+2/+2且获得「本随从1回合可以攻击2次」。

**结论**
通过

### 108211030 《白熊圣骑士》

**PyAST**
```
card 108211030 "白熊圣骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
```

**真实效果**
2费2/2皇室护卫随从。守护。入场曲（爆能强化5）：如果打出时PP>=5，使自己获得+2/+2。

**原文描述**
守护  入场曲 爆能强化 5；+2/+2

**结论**
通过

### 108213010 《战线城壁》

**PyAST**
```
card 108213010 "战线城壁" (Amulet, clan=皇室护卫, cost=4, rarity=1):
    countdown(3)
    fanfare:
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            summon 1 #900211020
    turn_end turn=Opponent:
        summon 1 #900211020
```

**真实效果**
4费皇室护卫护符。倒数3。入场曲：如果敌方场上随从数大于我方场上随从数，召唤1个#900211020。敌方回合结束时：召唤1个#900211020。

**原文描述**
吟唱 3 敌方回合结束时，召唤1个重装骑士。 入场曲 若敌方场上的随从比你的多，则召唤1个重装骑士。

**结论**
通过

### 108221010 《沉默的女仆·诺嘉》

**PyAST**
```
card 108221010 "沉默的女仆·诺嘉" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_keyword bane to $self
```

**真实效果**
3费2/3皇室护卫随从。守护。入场曲：如果自己场上有指挥官随从，使自己获得必杀。

**原文描述**
守护  入场曲 若你的场上有指挥官，则获得毁灭。

**结论**
通过

### 108221020 《粗暴的豪剑士》

**PyAST**
```
card 108221020 "粗暴的豪剑士" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
            grant_keyword rush to $self
```

**真实效果**
2费3/1皇室护卫随从。入场曲（爆能强化8）：如果打出时PP>=8，使自己获得+4/+4并获得突进。

**原文描述**
入场曲 爆能强化 8；+4/+4且获得突进。

**结论**
通过

### 108221030 《魔导狙击手·瓦路兹》

**PyAST**
```
card 108221030 "魔导狙击手·瓦路兹" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    choice: #900224010
    choice: #900224020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900224010 or base_card_id==900224020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
3费2/2皇室护卫随从。抉择：#900224010 或 #900224020。入场曲：从手牌选择1张900224010或900224020，复制1张加入手牌。

**原文描述**
·净化之圣弹 ·毁灭之魔弹 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 108231010 《无邪公主·普莉姆》

**PyAST**
```
card 108231010 "无邪公主·普莉姆" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=3):
    keywords: [ambush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +3/+3
            add_to_hand 1 #108221010
            set_cost self:hand<Follower> All where base_card_id==108221010 to 0
```

**真实效果**
2费1/3皇室护卫随从。潜行。入场曲（爆能强化8）：如果打出时PP>=8，使自己获得+3/+3，将1张#108221010加入手牌，并使自己手牌中所有#108221010的费用变为0。

**原文描述**
潜行  入场曲 爆能强化 8； 获得+3/+3效果。增加1张沉默的女仆·诺嘉卡牌到手牌中，并使其消费转变为0。

**结论**
通过

### 108231020 《恶魔伯爵·达利欧》

**PyAST**
```
card 108231020 "恶魔伯爵·达利欧" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=3):
    keywords: [taunt_only_me, cannot_destroy]
```

**真实效果**
2费2/1皇室护卫随从。只能攻击自己（taunt_only_me），不会被破坏（cannot_destroy）。

**原文描述**
当敌方发动的能力可指定恶魔伯爵·达里奥时，则只能指定恶魔伯爵·达里奥。 卡片的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）

**结论**
通过

### 108234010 《白与黑的激斗》

**PyAST**
```
card 108234010 "白与黑的激斗" (Spell, clan=皇室护卫, cost=1, rarity=3):
    choice: #900231010
    choice: #900231020
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 1 #900231010
            add_to_hand 1 #900231020
            counter pp by 6
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900231010 or base_card_id==900231020)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
1费皇室护卫法术。抉择：#900231010 或 #900231020。爆能强化6：如果打出时PP>=6，将#900231010和#900231020各1张加入手牌，并回复6点PP；否则从手牌选择1张#900231010或#900231020，复制1张加入手牌。

**原文描述**
·净白之王·伊梅拉 ·漆黑女王·玛格娜丝 增加1张抉择 所指定的卡牌到手牌中。 爆能强化 6； 由原本的抉择 转变为增加1张净白之王·伊梅拉与1张漆黑女王·玛格娜丝卡牌到手牌中，并回复自己的能量点 6点。

**结论**
通过

### 108241010 《天空指挥官·榭莉亚》

**PyAST**
```
card 108241010 "天空指挥官·榭莉亚" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=4):
    choice: #900241020 if ctr:pp >= 5
    choice: #900241030 if ctr:pp >= 5
```

**真实效果**
2费2/2皇室护卫随从。抉择：当PP>=5时，可抉择#900241020或#900241030。

**原文描述**
·希望谋士·榭莉亚 ·绝望使者·榭莉亚 如果这张卡牌在手牌中，并且自己剩余的能量点为5点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108241020 《空天城塞》

**PyAST**
```
card 108241020 "空天城塞" (Follower, clan=皇室护卫, cost=8, atk=5, life=6, rarity=4):
    keywords: [rush]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +3/+4
        if has trait 士兵($selected):
            grant_keyword ward to $selected
        if has trait 指挥官($selected):
            grant_ability to $selected:
                clash:
                    draw 1
```

**真实效果**
8费5/6皇室护卫随从。突进。入场曲：选择自己场上1个其他随从，使其获得+3/+4；如果该随从是士兵，使其获得守护；如果该随从是指挥官，赋予其能力：交战时，抽1张牌。

**原文描述**
突进  入场曲 使你的1个其它随从+3/+4。若该随从为士兵随从，则获得守护。若该随从为指挥官随从，则获得「交战时 抽取1张卡牌」。

**结论**
通过

### 108241030 《斯巴达克斯》

**PyAST**
```
card 108241030 "斯巴达克斯" (Follower, clan=皇室护卫, cost=6, atk=4, life=5, rarity=4):
    fanfare:
        mark_victory_card
    turn_end turn=Self:
        tutor self:deck<Follower> Random(2) where has trait 士兵
```

**真实效果**
6费4/5皇室护卫随从。入场曲：标记胜利卡牌（牌库抽干时获胜）。自己回合结束时：从牌库随机检索2张士兵随从加入手牌。

**原文描述**
入场曲：把己方牌库底的死神卡转化为胜利卡。 回合结束，随机将2张士兵随从，由自己的牌堆抽取到手牌中。

**结论**
通过

### 108311010 《预知魔女》

**PyAST**
```
card 108311010 "预知魔女" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1)
```

**真实效果**
2费1/2巫师随从。入场曲：从牌库随机检索1张法术加入手牌。

**原文描述**
入场曲 将随机1张法术卡牌从你的牌组加入手牌。

**结论**
通过

### 108311020 《月影魔法师》

**PyAST**
```
card 108311020 "月影魔法师" (Follower, clan=巫师, cost=4, atk=1, life=4, rarity=1):
    fanfare:
        buff $self +(1 + ctr:spellboost)/+0
```

**真实效果**
4费1/4巫师随从。入场曲：使自己获得+(1+魔力增幅)/+0。

**原文描述**
入场曲 +1/+0 魔力增幅 +1/+0

**结论**
通过

### 108311030 《兽面魔法师》

**PyAST**
```
card 108311030 "兽面魔法师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    clash:
        add_to_hand 1 #900312010
```

**真实效果**
2费2/2巫师随从。交战时：将1张#900312010加入手牌。

**原文描述**
交战时 将1张土之魔片加入手牌。

**结论**
通过

### 108314010 《风怒之术》

**PyAST**
```
card 108314010 "风怒之术" (Spell, clan=巫师, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```

**真实效果**
5费巫师法术。选择1个敌方随从，对其造成3点伤害；对所有敌方随从造成1点伤害，对敌方主战者造成1点伤害。

**原文描述**
对敌方1个随从造成3点伤害。 对敌方主战者和敌方所有随从造成1点伤害。

**结论**
通过

### 108321010 《天才魔法师·艾尔莎》

**PyAST**
```
card 108321010 "天才魔法师·艾尔莎" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
```

**真实效果**
3费2/3巫师白板随从（无特殊效果）。

**原文描述**
（无）

**结论**
通过

### 108321020 《马纳历亚龙术师》

**PyAST**
```
card 108321020 "马纳历亚龙术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    choice: #900321010 if ctr:pp >= 6
    choice: #900321020 if ctr:pp >= 6
```

**真实效果**
2费2/2巫师随从。抉择：当PP>=6时，可抉择#900321010或#900321020。

**原文描述**
·马纳历亚白龙 ·马纳历亚黑龙 如果这张卡牌在手牌中，并且自己剩余的能量点为6点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108323010 《召唤之环》

**PyAST**
```
card 108323010 "召唤之环" (Amulet, clan=巫师, cost=4, rarity=2):
    countdown(3)
    fanfare:
        summon 1 #900311030
    last_words:
        summon 1 #900311110
```

**真实效果**
4费巫师护符。倒数3。入场曲：召唤1个#900311030。谢幕曲：召唤1个#900311110。

**原文描述**
吟唱 3 入场曲 召唤1个守护者巨像到战场上。 谢幕曲 召唤1个废铁巨像到战场上。

**结论**
通过

### 108331010 《雪人大王》

**PyAST**
```
card 108331010 "雪人大王" (Follower, clan=巫师, cost=7, atk=2, life=3, rarity=3):
    choice: #900331010
    choice: #900331020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900331010 or base_card_id==900331020)
        move $selected to Board
        repeat ctr:spellboost times:
            move self:hand<Card> Random(1) where (base_card_id==900331010 or base_card_id==900331020) to Board
```

**真实效果**
7费2/3巫师随从。抉择：#900331010 或 #900331020。入场曲：从手牌选择1张#900331010或#900331020召唤到场上，并重复魔力增幅次：从手牌随机将1张#900331010或#900331020召唤到场上。

**原文描述**
·雪人骑士 ·雪人狂战士 入场曲 使1张抉择 所指定的卡牌到战场上。 魔力增幅 +1张

**结论**
通过

### 108331020 《洋葱军团长·芭赛特》

**PyAST**
```
card 108331020 "洋葱军团长·芭赛特" (Follower, clan=巫师, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        summon 1 #900331030
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                summon 1 #900331030
```

**真实效果**
7费5/5巫师随从。入场曲：召唤1个#900331030；赋予自己主战者能力：每当自己从手牌打出法术时，召唤1个#900331030。

**原文描述**
入场曲 召唤1个洋葱军团兵到战场上。这场对战中，给予自己的主战者「每当自己使用法术卡时，召唤1个洋葱军团兵到战场上」效果。主战者无法重复叠加此效果。

**结论**
通过

### 108334010 《冰刺枪击》

**PyAST**
```
card 108334010 "冰刺枪击" (Spell, clan=巫师, cost=3, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 2 + ctr:spellboost
        destroy $selected
        if count(self:board<Follower> All where is Evolved) > 0:
            draw 1
```

**真实效果**
3费巫师法术。选择1个生命值<=2+魔力增幅的敌方随从将其破坏；如果自己场上有进化后的随从，抽1张牌。

**原文描述**
破坏1个生命值为2 以下的敌方随从。 如果自己的战场上有进化后的随从，则会抽取1张卡牌。 魔力增幅 能指定的敌方随从生命值+1

**结论**
通过

### 108341010 《宿命宣读者·露妮》

**PyAST**
```
card 108341010 "宿命宣读者·露妮" (Follower, clan=巫师, cost=4, atk=2, life=3, rarity=4):
    choice: #900344010
    choice: #900344020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900344010 or base_card_id==900344020)
        spawn_copy 1 of $selected to Hand
    strike:
        spellboost self:hand All by 1
```

**真实效果**
4费2/3巫师随从。抉择：#900344010 或 #900344020。入场曲：从手牌选择1张#900344010或#900344020，复制1张加入手牌。攻击时：使自己所有手牌魔力增幅1次。

**原文描述**
·引世箴言 ·覆灭预言 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 发动魔力增幅。

**结论**
通过

### 108341020 《无面魔女》

**PyAST**
```
card 108341020 "无面魔女" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=4):
    keywords: [ward]
    turn_start turn=Self:
        evolve $self
    fanfare:
        select self:hand<Card> Choose(1)
        repeat 8 times:
            if count(self:hand All) < 9:
                spawn_copy 1 of $selected to Hand
```

**真实效果**
9费4/4巫师随从。守护。自己回合开始时：进化自己。入场曲：选择自己手牌中1张牌，重复8次：如果手牌数<9，复制1张该牌加入手牌。

**原文描述**
守护 你的回合开始时，进化。 入场曲 选择1张手牌，将同名卡牌加入手牌，直到你的手牌达到上限。（上限为9张）

**结论**
通过

### 108341030 《真实考究者·浮士德》

**PyAST**
```
card 108341030 "真实考究者·浮士德" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:board<Follower> All) > 0:
                    pay earth_sigil(1):
                        buff self:board<Follower> Random(1) +2/+1
```

**真实效果**
5费4/5巫师随从。入场曲：赋予自己主战者能力：自己回合结束时，如果自己场上有随从，消耗1个土之印，随机使自己场上1个随从获得+2/+1。

**原文描述**
入场曲 这场对战中，给予自己的主战者「自己的回合结束时，如果自己的战场上有随从，则会发动土之秘术 随机给予1个自己的随从+2/+1效果」效果。（如果真实考究者·浮士德的能力发动复数次，则会给予主战者复数个相同的效果。）

**结论**
通过

### 108411010 《暗影龙骑士·克妲》

**PyAST**
```
card 108411010 "暗影龙骑士·克妲" (Follower, clan=龙, cost=6, atk=5, life=2, rarity=1):
    keywords: [intimidate]
```

**真实效果**
6费5/2龙族随从。威慑（intimidate）。

**原文描述**
本随从不会被攻击。

**结论**
通过

### 108411020 《龙翼偷袭者》

**PyAST**
```
card 108411020 "龙翼偷袭者" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=1):
    keywords: [rush]
    on_play on(self:hand<Spell> All):
        buff $self +1/+0
    on_play on(self:hand<Amulet> All):
        buff $self +1/+0
```

**真实效果**
5费4/4龙族随从。突进。每当自己从手牌打出法术或护符时，使自己获得+1/+0。

**原文描述**
突进  每当你使用非随从卡牌时，就+1/+0。

**结论**
通过

### 108411030 《龙甲大剑师》

**PyAST**
```
card 108411030 "龙甲大剑师" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword bane to $self
```

**真实效果**
3费2/3龙族随从。入场曲：如果处于觉醒状态，使自己获得+1/+1并获得必杀。

**原文描述**
入场曲 若为觉醒，则+1/+1且获得毁灭。

**结论**
通过

### 108411040 《昼梦白龙》

**PyAST**
```
card 108411040 "昼梦白龙" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=1):
    last_words:
        add_to_hand 1 #104412010
```

**真实效果**
2费2/1龙族随从。谢幕曲：将1张#104412010加入手牌。

**原文描述**
谢幕曲 增加1张龙之卵卡牌到手牌中。

**结论**
通过

### 108421010 《屠龙勇士》

**PyAST**
```
card 108421010 "屠龙勇士" (Follower, clan=龙, cost=2, atk=3, life=1, rarity=2):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 龙
        transform $selected into #900441030
```

**真实效果**
2费3/1龙族随从。入场曲：选择自己手牌中1张龙族卡牌，使其变身为#900441030。

**原文描述**
入场曲 使手牌中的1张龙族卡牌变身为龙之爪击。

**结论**
通过

### 108421020 《异相之息·迦鲁亚》

**PyAST**
```
card 108421020 "异相之息·迦鲁亚" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=2):
    choice: #900424020
    choice: #900424030
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900424020 or base_card_id==900424030)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
5费4/4龙族随从。抉择：#900424020 或 #900424030。入场曲：从手牌选择1张#900424020或#900424030，复制1张加入手牌。

**原文描述**
·圣白龙息 ·暗黑龙息 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 108424010 《虎鲸巨涡》

**PyAST**
```
card 108424010 "虎鲸巨涡" (Spell, clan=龙, cost=2, rarity=2):
    on_play [enhance(10)]:
        summon 1 #900444020
        if ctr:pp_at_play >= 4:
            summon 1 #900444020
        if ctr:pp_at_play >= 6:
            summon 1 #900444020
        if ctr:pp_at_play >= 8:
            summon 1 #900444020
        if ctr:pp_at_play >= 10:
            summon 1 #900444020
```

**真实效果**
2费龙族法术。爆能强化10：召唤1个#900444020；如果打出时PP>=4/6/8/10，各额外召唤1个#900444020。

**原文描述**
召唤1只虎鲸到战场上。 爆能强化 4； 额外再召唤1只到战场上。 爆能强化 6； 额外再召唤1只到战场上。 爆能强化 8； 额外再召唤1只到战场上。 爆能强化 10； 额外再召唤1只到战场上。

**结论**
通过

### 108431010 《斩龙剑士·罗伊》

**PyAST**
```
card 108431010 "斩龙剑士·罗伊" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=3):
    choice: #900434010
    choice: #900434020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900434010 or base_card_id==900434020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
3费2/2龙族随从。抉择：#900434010 或 #900434020。入场曲：从手牌选择1张#900434010或#900434020，复制1张加入手牌。

**原文描述**
·活龙剑 ·屠龙剑 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 108431020 《龙铠战士》

**PyAST**
```
card 108431020 "龙铠战士" (Follower, clan=龙, cost=8, atk=7, life=7, rarity=3):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                deal 1 damage to opponent:leader
            on_play on(self:hand<Amulet> All):
                deal 1 damage to opponent:leader
```

**真实效果**
8费7/7龙族随从。守护。每当自己从手牌打出法术或护符时，对敌方主战者造成1点伤害。

**原文描述**
守护 入场曲：本次对战中，给予自己的主战者「使用非随从牌时，给予敌方的主战者1点伤害」效果。（如果龙铠战士的能力发动复数次，则会给予主战者复数个相同的效果。）

**结论**
错误：原文是“入场曲：本次对战中，给予自己的主战者「使用非随从牌时，给予敌方的主战者1点伤害」效果”，原PyAST写成了随从在场光环而非主战者能力。（已修复）

### 108434010 《龙人的威慑》

**PyAST**
```
card 108434010 "龙人的威慑" (Spell, clan=龙, cost=3, rarity=3):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
        else:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
```

**真实效果**
3费龙族法术。爆能强化5：如果打出时PP>=5，对所有敌方随从和敌方主战者造成2点伤害；否则对所有敌方随从和敌方主战者造成1点伤害。

**原文描述**
对敌方主战者和敌方所有随从造成1点伤害。 爆能强化 5：改为2点伤害。

**结论**
通过

### 108441010 《龙魂战将·吉尔沃》

**PyAST**
```
card 108441010 "龙魂战将·吉尔沃" (Follower, clan=龙, cost=9, atk=5, life=5, rarity=4):
    fanfare:
        set_stats self:leader to _/10
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(opponent:board<Follower> All) > 0:
                    deal 5 damage to opponent:board<Follower> Random(1)
                else:
                    deal 5 damage to opponent:leader
```

**真实效果**
9费5/5龙族随从。入场曲：将自己主战者的生命值上限变为10；赋予自己主战者能力：自己回合结束时，如果敌方场上有随从，随机对1个敌方随从造成5点伤害，否则对敌方主战者造成5点伤害。

**原文描述**
入场曲 使自己主战者生命值的最大值转变为10（剩余生命值如果为10以下，则不会随最大值而变动）。这场对战中，给予自己的主战者「自己的回合结束时，如果敌方的战场上有随从，则会随机给予1个敌方的随从5点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者」效果。主战者无法重复迭加此效果。

**结论**
通过

### 108441020 《林德沃姆》

**PyAST**
```
card 108441020 "林德沃姆" (Follower, clan=龙, cost=10, atk=10, life=10, rarity=4):
    choice: #900441010 if ctr:pp >= 10 and count(self:hand<Card> history=PlayedThisMatch All where not has kind Follower) >= 10
    choice: #900441020 if ctr:pp >= 10 and count(self:hand<Card> history=PlayedThisMatch All where not has kind Follower) >= 10
```

**真实效果**
10费10/10龙族随从。抉择：当PP>=10且本局对战中已打出的非随从牌>=10张时，可抉择#900441010或#900441020。

**原文描述**
·圣龙·林德沃姆 ·邪龙·林德沃姆 如果这张卡牌在手牌中，自己的剩余能量点值为10，并且自己在这场对战中已使用的非随从卡为10张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108441030 《银冰龙人·菲琳》

**PyAST**
```
card 108441030 "银冰龙人·菲琳" (Follower, clan=龙, cost=2, atk=1, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900441040
```

**真实效果**
2费1/3龙族随从。入场曲：将1张#900441040加入手牌。

**原文描述**
入场曲 增加1张 银冰吐息 卡片到手牌中。

**结论**
通过

### 108511010 《骸骨的代言者》

**PyAST**
```
card 108511010 "骸骨的代言者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=1):
    last_words:
        summon 1 #900511010
```

**真实效果**
2费1/1死灵术士随从。谢幕曲：召唤1个#900511010。

**原文描述**
谢幕曲 召唤1个骸骨士兵到战场上。

**结论**
通过

### 108511020 《厄夜亡者之王》

**PyAST**
```
card 108511020 "厄夜亡者之王" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=1):
    keywords: [bane]
    last_words:
        gain_shadows 1
```

**真实效果**
5费4/4死灵术士随从。必杀。谢幕曲：获得1点墓地。

**原文描述**
毁灭  谢幕曲 自己的墓场+1。

**结论**
通过

### 108511030 《恶趣之灵》

**PyAST**
```
card 108511030 "恶趣之灵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        pay shadow(3):
            summon 1 #900511020
```

**真实效果**
1费1/1死灵术士随从。入场曲：死灵术3：召唤1个#900511020。

**原文描述**
入场曲 死灵术 3； 召唤1个怨灵到战场上。

**结论**
通过

### 108514010 《灵魂再生》

**PyAST**
```
card 108514010 "灵魂再生" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play [enhance(8)]:
        reanimate(3)
        if ctr:pp_at_play >= 8:
            reanimate(5)
```

**真实效果**
2费死灵术士法术。爆能强化8：亡者召还(3)；如果打出时PP>=8，再亡者召还(5)。

**原文描述**
亡者召还 3 爆能强化 8； 额外发动亡者召还 5

**结论**
通过

### 108521010 《巨魂猎手》

**PyAST**
```
card 108521010 "巨魂猎手" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All where prop:Attack >= 5) > 0:
            pay shadow(6):
                select opponent:board<Follower> Random(1) where prop:Attack >= 5
                destroy $selected
```

**真实效果**
3费2/3死灵术士随从。入场曲：如果敌方场上有攻击力>=5的随从，死灵术6：随机破坏1个攻击力>=5的敌方随从。

**原文描述**
入场曲 若敌方场上有攻击力为5或5以上的随从，则发动死灵术（6）破坏敌方随机1个攻击力为5或5以上的随从。

**结论**
通过

### 108521020 《巨腕骸骨》

**PyAST**
```
card 108521020 "巨腕骸骨" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    choice: #900521010 if ctr:pp >= 8
    choice: #900521020 if ctr:pp >= 8
```

**真实效果**
4费4/3死灵术士随从。抉择：当PP>=8时，可抉择#900521010或#900521020。

**原文描述**
·骸骨巨人 ·深渊骸骨领主 本卡牌在手牌中时，若你的剩余能量点为8或8以上，则作为抉择后的卡牌使用。

**结论**
通过

### 108524010 《骚灵现象》

**PyAST**
```
card 108524010 "骚灵现象" (Spell, clan=死灵术士, cost=3, rarity=2):
    on_play [enhance(4)]:
        summon 2 #900511020
        if ctr:pp_at_play >= 4:
            grant_keyword destroy_instead_of_banish to self:board<Follower> All
```

**真实效果**
3费死灵术士法术。爆能强化4：召唤2个#900511020；如果打出时PP>=4，使自己场上所有随从获得“不会被消失（被消失时改为破坏）”。

**原文描述**
召唤2个怨灵到战场上。 爆能强化 4； 给予自己的随从全体「这个随从消失时，转变为被破坏」效果。

**结论**
通过

### 108531010 《反复无常的复活师》

**PyAST**
```
card 108531010 "反复无常的复活师" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=3):
    choice: #900531010 if ctr:shadow >= 6
    choice: #900531020 if ctr:shadow >= 6
    fanfare:
        if ctr:shadow >= 6:
            pay shadow(6):
                select self:hand<Card> Choose(1) where (base_card_id==900531010 or base_card_id==900531020)
                move $selected to Board
```

**真实效果**
7费5/5死灵术士随从。抉择：当墓地>=6时，可抉择#900531010或#900531020。入场曲：如果墓地>=6，消耗6点墓地，从手牌选择1张#900531010或#900531020召唤到场上。

**原文描述**
·魔铠骑兵 ·骸骨骑兵 如果这张卡牌在手牌中，并且自己的墓场内卡牌张数为6以上，则会发动入场曲 死灵术 6； 使1张抉择 所指定的卡牌到战场上。

**结论**
通过

### 108531020 《恒暗之枭》

**PyAST**
```
card 108531020 "恒暗之枭" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=3):
    on_burial_rite turn=Self on(self:leader):
        restore 1 life to self:leader
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            tutor self:deck<Follower> Random(1) where has clan 死灵术士
```

**真实效果**
3费3/2死灵术士随从。自己回合中，每当自己发动葬送时，为自己主战者回复1点生命值。入场曲：葬送1张随从，若成功葬送，从牌库随机检索1张死灵术士随从加入手牌。

**原文描述**
每当自己发动葬送 时，回复自己的主战者1点生命值。 入场曲 如果葬送 已发动，则会随机将1张死灵术师随从卡，由自己的牌堆抽取到手牌中。

**结论**
通过

### 108531030 《亡骸勋爵》

**PyAST**
```
card 108531030 "亡骸勋爵" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=3):
    last_words:
        grant_ability to self:board<Follower> Random(1):
            last_words:
                summon 1 #900511010
```

**真实效果**
2费1/3死灵术士随从。谢幕曲：随机赋予自己场上1个随从“谢幕曲：召唤1个#900511010”。

**原文描述**
谢幕曲 随机给予1个自己的随从「谢幕曲 召唤1个骸骨士兵到战场上」效果。

**结论**
通过

### 108541010 《永劫欲求者·关德温》

**PyAST**
```
card 108541010 "永劫欲求者·关德温" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=4):
    choice: #900544030
    choice: #900544040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900544030 or base_card_id==900544040)
        spawn_copy 1 of $selected to Hand
    strike:
        counter pp by 1
```

**真实效果**
6费4/5死灵术士随从。抉择：#900544030 或 #900544040。入场曲：从手牌选择1张#900544030或#900544040，复制1张加入手牌。攻击时：回复1点PP。

**原文描述**
·永恒的秘药 ·刹那的剧毒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 回复自己的能量点 1点。

**结论**
通过

### 108541020 《终末之骸》

**PyAST**
```
card 108541020 "终末之骸" (Follower, clan=死灵术士, cost=7, atk=6, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:shadow >= 30:
            deal 6 damage to opponent:board<Follower> All
            deal 6 damage to opponent:leader
    fanfare:
        add_to_hand 10 #900511010
```

**真实效果**
7费6/5死灵术士随从。自己回合结束时：如果墓地>=30，对所有敌方随从和敌方主战者造成6点伤害。入场曲：将10张#900511010加入手牌。

**原文描述**
自己的回合结束时，如果自己的墓场卡牌数为30张以上，则会给予敌方的主战者与敌方的随从全体6点伤害。 入场曲 增加10张骸骨士兵卡牌到手牌中。

**结论**
通过

### 108541030 《幽灵支配者·阿卡斯》

**PyAST**
```
card 108541030 "幽灵支配者·阿卡斯" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Follower> All where prop:BaseCost <= 3):
                counter X on $self = prop:BaseCost($trigger)
                destroy $trigger
                repeat ctr:X times:
                    summon 1 #900511020
```

**真实效果**
7费6/6死灵术士随从。入场曲：赋予自己主战者能力：每当自己从手牌打出基础费用<=3的随从时，破坏该随从，并召唤等同于其基础费用数量的#900511020。

**原文描述**
入场曲：本次对战中，给予自己的主战者「每当自己使用原始费用为3以下的随从时，破坏那个随从。在这之后，召唤X个怨灵。X等于那个随从原本的费用值」效果。主战者无法重复迭加此效果。

**结论**
通过

### 108611010 《梦魇恶魔》

**PyAST**
```
card 108611010 "梦魇恶魔" (Follower, clan=吸血鬼, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900611010
    last_words:
        summon 1 #900611010
```

**真实效果**
3费1/1吸血鬼随从。入场曲：召唤1个#900611010。谢幕曲：召唤1个#900611010。

**原文描述**
入场曲 谢幕曲 召唤1只丛林蝙蝠到战场上。

**结论**
通过

### 108611020 《灾厄的魔神》

**PyAST**
```
card 108611020 "灾厄的魔神" (Follower, clan=吸血鬼, cost=9, atk=7, life=7, rarity=1):
    fanfare:
        deal 4 damage to self:leader
        deal 4 damage to opponent:leader
```

**真实效果**
9费7/7吸血鬼随从。入场曲：对双方主战者各造成4点伤害。

**原文描述**
入场曲 对双方主战者造成4点伤害。

**结论**
通过

### 108611030 《激愤的恶魔》

**PyAST**
```
card 108611030 "激愤的恶魔" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=1):
    strike:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to self:leader
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +0/+1
            grant_ability to $self:
                strike:
                    deal 1 damage to opponent:board<Follower> All
                    deal 1 damage to self:leader
```

**真实效果**
5费4/5吸血鬼随从。攻击时：对所有敌方随从造成1点伤害，对自己主战者造成1点伤害。入场曲（爆能强化7）：如果打出时PP>=7，使自己获得+0/+1并额外赋予自己“攻击时：对所有敌方随从造成1点伤害，对自己主战者造成1点伤害”。

**原文描述**
攻击时 对敌方所有随从和你的主战者造成1点伤害。 入场曲 爆能强化 7；+0/+1且再次获得以上攻击时能力。

**结论**
通过

### 108614010 《从魔召唤》

**PyAST**
```
card 108614010 "从魔召唤" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        summon 2 #900611010
```

**真实效果**
2费吸血鬼法术。召唤2个#900611010。

**原文描述**
召唤2个林地蝙蝠。

**结论**
通过

### 108621010 《血罪少女·布拉》

**PyAST**
```
card 108621010 "血罪少女·布拉" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=2):
    choice: #900621010 if ctr:pp >= 5
    choice: #900621020 if ctr:pp >= 5
```

**真实效果**
1费1/1吸血鬼随从。抉择：当PP>=5时，可抉择#900621010或#900621020。

**原文描述**
·圣洁少女·布拉 ·暗黑少女·布拉 如果这张卡牌在手牌中，并且自己剩余的能量点为5点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108621020 《银锁的使徒》

**PyAST**
```
card 108621020 "银锁的使徒" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            deal 1 damage to self:leader
            deal 1 damage to opponent:leader
        deal 2 damage to opponent:board<Follower> Random(1)
```

**真实效果**
2费2/2吸血鬼随从。入场曲：如果处于复仇状态，对双方主战者各造成1点伤害；随机对1个敌方随从造成2点伤害。

**原文描述**
入场曲 若为复仇状态，则对双方主战者造成1点伤害。对敌方随机1个随从造成2点伤害。

**结论**
通过

### 108624010 《血源探索》

**PyAST**
```
card 108624010 "血源探索" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+0 [dur=ThisTurn]
        if has clan 吸血鬼($selected):
            summon 1 #900611010
```

**真实效果**
1费吸血鬼法术。选择自己场上1个随从，本回合使其获得+1/+0；如果该随从是吸血鬼随从，召唤1个#900611010。

**原文描述**
给予1个自己的随从到回合结束为止+1/+0效果。 如果该随从为暗夜伯爵随从，则会召唤1只丛林蝙蝠到战场上。

**结论**
通过

### 108631010 《血脉之王》

**PyAST**
```
card 108631010 "血脉之王" (Follower, clan=吸血鬼, cost=5, atk=1, life=4, rarity=3):
    keywords: [ambush]
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611010):
        buff $trigger +1/+0 [dur=ThisTurn]
        grant_keyword storm to $trigger [dur=ThisTurn]
```

**真实效果**
5费1/4吸血鬼随从。潜行。自己回合中，每当#900611010进入自己战场时，本回合使其获得+1/+0和疾驰。

**原文描述**
潜行  每当有丛林蝙蝠进入自己的战场时，到回合结束为止给予该丛林蝙蝠+1/+0与疾驰 效果。

**结论**
通过

### 108631020 《宵之暗夜眷属·瓦妮亚》

**PyAST**
```
card 108631020 "宵之暗夜眷属·瓦妮亚" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=3):
    choice: #900631010 if ctr:pp >= 2 and is Vengeance(self:leader)
    choice: #900631020 if ctr:pp >= 2 and is Vengeance(self:leader)
    fanfare:
        summon 1 #900611010
```

**真实效果**
2费1/1吸血鬼随从。抉择：当PP>=2且处于复仇状态时，可抉择#900631010或#900631020。入场曲：召唤1个#900611010。

**原文描述**
·白夜暗夜眷属·瓦妮亚·午夜暗夜眷属·瓦妮亚如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且复仇 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108634010 《给仆从的礼物》

**PyAST**
```
card 108634010 "给仆从的礼物" (Spell, clan=吸血鬼, cost=0, rarity=3):
    on_play:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
        summon 1 #900611010
        summon 1 #900611010 [owner=Opponent]
```

**真实效果**
0费吸血鬼法术。对双方主战者各造成1点伤害；为双方各召唤1个#900611010。

**原文描述**
给予双方的主战者各1点伤害。于双方的战场上各召唤1只丛林蝙蝠。

**结论**
通过

### 108641010 《暗夜公主·斑比》

**PyAST**
```
card 108641010 "暗夜公主·斑比" (Follower, clan=吸血鬼, cost=6, atk=3, life=6, rarity=4):
    choice: #900641020 if ctr:pp >= 6 and is Vengeance(self:leader)
    choice: #900641030 if ctr:pp >= 6 and is Vengeance(self:leader)
    fanfare:
        deal 2 damage to self:leader
        deal 2 damage to opponent:leader
        summon 1 #900611010
```

**真实效果**
6费3/6吸血鬼随从。抉择：当PP>=6且处于复仇状态时，可抉择#900641020或#900641030。入场曲：对双方主战者各造成2点伤害，召唤1个#900611010。

**原文描述**
·仁慈女王·斑比 ·血色女王·斑比 如果这张卡牌在手牌中，自己剩余的能量点为6以上，并且复仇 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 ———————— 入场曲 给予双方的主战者各2点伤害。召唤1隻丛林蝙蝠到战场上。

**结论**
通过

### 108641020 《噬暗巨蝠》

**PyAST**
```
card 108641020 "噬暗巨蝠" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal ctr:wrath damage to $selected
```

**真实效果**
7费5/5吸血鬼随从。入场曲：选择1个敌方随从或敌方主战者，对其造成等同于本局对战中自己回合内自伤次数（wrath）的伤害。

**原文描述**
入场曲 对敌方主战者或敌方1个随从造成与「本次对战中，你的回合中你的主战者受到的伤害的次数」相同的伤害。

**结论**
通过

### 108641030 《狼人之王·华兹》

**PyAST**
```
card 108641030 "狼人之王·华兹" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #104633010
    on_enter turn=Self on(self:board<Amulet> All where base_card_id==104633010):
        evolve $self
```

**真实效果**
3费3/2吸血鬼随从。入场曲：将1张#104633010加入手牌。自己回合中，每当#104633010进入自己战场时，进化自己。

**原文描述**
入场曲 将一张血红之月 卡片加入手牌。 每当自己的血红之月进入战场时，使这个随从进化。

**结论**
通过

### 108711020 《巨镰修女》

**PyAST**
```
card 108711020 "巨镰修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    turn_start turn=Opponent:
        grant_keyword bane to $self
    turn_start turn=Self:
        remove_keyword bane from $self
```

**真实效果**
2费2/2主教随从。敌方回合开始时：使自己获得必杀。自己回合开始时：移除自己的必杀。

**原文描述**
敌方回合中，获得毁灭。

**结论**
通过

### 108711030 《莱卡翁》

**PyAST**
```
card 108711030 "莱卡翁" (Follower, clan=主教, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if count(self:hand<Amulet> All) >= 2:
            select opponent:board<Follower> +leader Choose(1)
            deal 2 damage to $selected
```

**真实效果**
5费5/4主教随从。入场曲：如果自己手牌中的护符>=2张，选择1个敌方随从或敌方主战者，对其造成2点伤害。

**原文描述**
入场曲 若你的手牌中的护符为2或2张以上，则对敌方主战者或敌方1个随从造成2点伤害。

**结论**
通过

### 108713010 《愚神礼赞》

**PyAST**
```
card 108713010 "愚神礼赞" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    fanfare:
        draw 1
    last_words:
        destroy opponent:board<Follower> Random(1)
```

**真实效果**
2费主教护符。倒数2。入场曲：抽1张牌。谢幕曲：随机破坏1个敌方随从。

**原文描述**
吟唱 2 入场曲 抽取1张卡牌。 谢幕曲 破坏敌方随机1个随从。

**结论**
通过

### 108714010 《圣狮结晶》

**PyAST**
```
card 108714010 "圣狮结晶" (Spell, clan=主教, cost=2, rarity=1):
    on_play [enhance(5)]:
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 108714010) >= 6:
            summon 1 #900711160
        else:
            if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 108714010) >= 3:
                summon 1 #900711150
            else:
                summon 1 #900711140
        if ctr:pp_at_play >= 5:
            add_to_hand 1 #108714010
```

**真实效果**
2费主教法术。爆能强化5：如果本局对战中已打出的#108714010>=6张，召唤1个#900711160；否则如果>=3张，召唤1个#900711150；否则召唤1个#900711140。如果打出时PP>=5，将1张#108714010加入手牌。

**原文描述**
召唤1只圣盾天狮到战场上。 如果自己在这场对战中已使用的圣狮结晶卡牌张数（不包含这张卡牌）为3张以上5张以下，则会由原本的圣盾天狮转变为召唤1只圣铠天狮到战场上。 如果为6张以上，则会由原本的圣盾天狮转变为召唤1只圣王天狮到战场上。 爆能强化 5； 增加1张圣狮结晶卡牌到手牌中。

**结论**
通过

### 108721010 《和平的推动者》

**PyAST**
```
card 108721010 "和平的推动者" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #108714010
```

**真实效果**
3费3/2主教随从。守护。入场曲：将1张#108714010加入手牌。

**原文描述**
守护  入场曲 将1张圣狮结晶加入手牌。

**结论**
通过

### 108722010 《圣狮神殿》

**PyAST**
```
card 108722010 "圣狮神殿" (Amulet, clan=主教, cost=2, rarity=2):
    on_play on(self:hand<Card> All where base_card_id==108714010):
        counter pp by 1
    fanfare:
        add_to_hand 1 #108714010
```

**真实效果**
2费主教护符。每当自己从手牌打出#108714010时，回复1点PP。入场曲：将1张#108714010加入手牌。

**原文描述**
每当你使用圣狮结晶，就回复你1点能量点。 入场曲 将1张圣狮结晶加入手牌。

**结论**
通过

### 108723010 《相克的双翼像》

**PyAST**
```
card 108723010 "相克的双翼像" (Amulet, clan=主教, cost=4, rarity=2):
    choice: #900721010
    choice: #900721020
    countdown(2)
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900721010 or base_card_id==900721020)
        move $selected to Board
    last_words:
        if count(self:hand All) <= 3:
            add_to_hand 1 #108723010
```

**真实效果**
4费主教护符。倒数2。抉择：#900721010 或 #900721020。入场曲：从手牌选择1张#900721010或#900721020召唤到场上。谢幕曲：如果自己手牌数<=3，将1张#108723010加入手牌。

**原文描述**
·纯白圣鸟 ·漆黑魔鸟 入场曲 使1张抉择 所指定的卡牌到战场上。 ----------  吟唱 2 谢幕曲 如果自己的手牌张数为3以下，则会增加1张相克的双翼像卡牌到手牌中。

**结论**
通过

### 108731010 《宝石巫女》

**PyAST**
```
card 108731010 "宝石巫女" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=3):
    choice: #900733020
    choice: #900733030
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900733020 or base_card_id==900733030)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
2费1/2主教随从。抉择：#900733020 或 #900733030。入场曲：从手牌选择1张#900733020或#900733030，复制1张加入手牌。

**原文描述**
·白璨钻石 ·黑耀钻石 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
通过

### 108732010 《天狐之社》

**PyAST**
```
card 108732010 "天狐之社" (Amulet, clan=主教, cost=4, rarity=3):
    on_healed turn=Self on(self:leader):
        if count(opponent:board<Follower> All) > 0:
            deal 2 damage to opponent:board<Follower> Random(1)
        else:
            deal 2 damage to opponent:leader
```

**真实效果**
4费主教护符。自己回合中，每当自己主战者回复生命值时，如果敌方场上有随从，随机对1个敌方随从造成2点伤害，否则对敌方主战者造成2点伤害。

**原文描述**
每当发动「回复自己的主战者或自己的随从（或是两者同时）」能力时，如果敌方的战场上有随从，则会随机给予1个敌方的随从2点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。

**结论**
通过

### 108733010 《吟唱：白牙神殿》

**PyAST**
```
card 108733010 "吟唱：白牙神殿" (Amulet, clan=主教, cost=3, rarity=3):
    countdown(8)
    turn_end turn=Self:
        restore 1 life to self:leader
    on_healed turn=Self on(self:leader):
        advance_countdown $self by 1
    last_words:
        summon 1 #900711050
```

**真实效果**
3费主教护符。倒数8。自己回合结束时：为自己主战者回复1点生命值。自己回合中，每当自己主战者回复生命值时，使自己的倒数减少1。谢幕曲：召唤1个#900711050。

**原文描述**
吟唱 8 己方回合结束时，使己方主战者回复1点生命值。 每当发动「回复自己的主战者或自己的随从（或是两者同时）」能力时，这个护符减少1回合吟唱。 谢幕曲：召唤1个圣翼的白龙。 ※圣翼的白龙，6费6/6。

**结论**
通过

### 108741010 《神之盾·布罗蒂雅》

**PyAST**
```
card 108741010 "神之盾·布罗蒂雅" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            aura:
                damage_modifier TakenCap amount=4 mask=All reduce on $self
```

**真实效果**
7费5/5主教随从。守护。入场曲：赋予自己主战者能力：自己受到的每次伤害最多为4点（减伤光环）。

**原文描述**
守护  入场曲 本次对战中，使你的主战者获得「若你的场上有护符，则使你的主战者最多受到4点伤害」。主战者不会重复获得本能力。

**结论**
错误：原文要求“若你的场上有护符”才使主战者最多受到4点伤害，PyAST的aura中缺少场上有护符的条件判断。

### 108741020 《刻律涅》

**PyAST**
```
card 108741020 "刻律涅" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=4):
    choice: #900741010 if ctr:pp >= 5 and count(self:board<Amulet> All) >= 2
    choice: #900741020 if ctr:pp >= 5 and count(self:board<Amulet> All) >= 2
```

**真实效果**
5费3/5主教随从。抉择：当PP>=5且自己场上护符>=2个时，可抉择#900741010或#900741020。

**原文描述**
·黎明神鹿·刻律涅 ·夜幕神鹿·刻律涅 如果这张卡牌在手牌中，自己剩余的能量点为5以上，并且自己战场上的护符数为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108741030 《图坦卡门》

**PyAST**
```
card 108741030 "图坦卡门" (Follower, clan=主教, cost=6, atk=6, life=4, rarity=4):
    last_words:
        if prop:LastLife($self) >= 2:
            summon 1 #108741030
            set_stats $created to _/1
```

**真实效果**
6费6/4主教随从。谢幕曲：如果离场前最后生命值>=2，召唤1个#108741030，并将其生命值变为1。

**原文描述**
谢幕曲 如果被破坏当前的生命值为2以上，则会召唤1个 图坦卡门 到战场上，并使其生命值转为1。

**结论**
通过

### 108811010 《博识的史学家》

**PyAST**
```
card 108811010 "博识的史学家" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spawn 1 #900811040 to Deck
```

**真实效果**
2费2/2复仇者随从。入场曲：将1张#900811040加入牌库。

**原文描述**
入场曲 增加1张精奥的创造物卡牌到牌堆中。

**结论**
通过

### 108811020 《冷酷的人偶师》

**PyAST**
```
card 108811020 "冷酷的人偶师" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=1):
    clash:
        add_to_hand 1 #900811010
```

**真实效果**
4费3/3复仇者随从。交战时：将1张#900811010加入手牌。

**原文描述**
交战时 增加1张悬丝傀儡卡牌到手牌中。

**结论**
通过

### 108811030 《废弃物》

**PyAST**
```
card 108811030 "废弃物" (Follower, clan=复仇者, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811010
    last_words:
        add_to_hand 1 #900811010
```

**真实效果**
3费1/2复仇者随从。入场曲：将1张#900811010加入手牌。谢幕曲：将1张#900811010加入手牌。

**原文描述**
入场曲 谢幕曲 增加1张悬丝傀儡卡牌到手牌中。

**结论**
通过

### 108814010 《火箭喷射拳》

**PyAST**
```
card 108814010 "火箭喷射拳" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $target
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            deal 6 damage to $target
        else:
            deal 3 damage to $target
```

**真实效果**
2费复仇者法术。选择1个敌方随从；如果手牌中有创造物牌，随机舍弃1张创造物牌并对其造成6点伤害，否则对其造成3点伤害。

**原文描述**
对敌方1个随从造成3点伤害。 若你的手牌中有创造物卡牌，则舍弃随机1张，改为6点伤害。

**结论**
通过

### 108821010 《被赋生者·米莉亚姆》

**PyAST**
```
card 108821010 "被赋生者·米莉亚姆" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=2):
    choice: #900821010 if ctr:pp >= 2 and prop:DeckCount % 2 == 0
    choice: #900821020 if ctr:pp >= 2 and prop:DeckCount % 2 == 0
```

**真实效果**
2费2/1复仇者随从。抉择：当PP>=2且牌库剩余张数为偶数（共鸣）时，可抉择#900821010或#900821020。

**原文描述**
·文静少女·米莉亚姆 ·淘气少女·米莉亚姆 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且共鸣 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
通过

### 108821020 《豪腕斗士·迪尔克》

**PyAST**
```
card 108821020 "豪腕斗士·迪尔克" (Follower, clan=复仇者, cost=5, atk=5, life=3, rarity=2):
    keywords: [rush]
    fanfare:
        tutor self:deck<Card> Random(1) where (has trait 创造物 and prop:Cost >= 3)
```

**真实效果**
5费5/3复仇者随从。突进。入场曲：从牌库随机检索1张费用>=3的创造物牌加入手牌。

**原文描述**
突进  入场曲 将随机1张消费为3或3以上的造物卡牌从你的牌组加入手牌。

**结论**
通过

### 108822010 《魔晶加农炮》

**PyAST**
```
card 108822010 "魔晶加农炮" (Amulet, clan=复仇者, cost=4, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where (has trait 创造物 and prop:BaseCost >= 3)):
        if count(opponent:board<Follower> All) > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            deal 3 damage to opponent:leader
```

**真实效果**
4费复仇者护符。自己回合中，每当原始费用>=3的创造物随从进入自己战场时，如果敌方场上有随从，随机对1个敌方随从造成3点伤害，否则对敌方主战者造成3点伤害。

**原文描述**
每当你的场上有初始消费为3或3以上的造物随从登场，若敌方场上有随从，则对敌方随机1个随从，若没有随从，则对敌方主战者造成3点伤害。

**结论**
通过

### 108831010 《屠戮人偶·枷薇》

**PyAST**
```
card 108831010 "屠戮人偶·枷薇" (Follower, clan=复仇者, cost=7, atk=4, life=4, rarity=3):
    fanfare:
        summon 1 #900841040
```

**真实效果**
7费4/4复仇者随从。入场曲：召唤1个#900841040。

**原文描述**
入场曲 召唤1个维多利亚。

**结论**
通过

### 108831020 《境界线的恶魔》

**PyAST**
```
card 108831020 "境界线的恶魔" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=3):
    choice: #900834010
    choice: #900834020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900834010 or base_card_id==900834020)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
3费3/2复仇者随从。抉择：#900834010 或 #900834020。入场曲：从手牌选择1张#900834010或#900834020，复制1张加入手牌。

**原文描述**
·光之剑 ·暗之剑 入场曲 将1张抉择后的卡牌加入手牌。

**结论**
通过

### 108834010 《无心之斗》

**PyAST**
```
card 108834010 "无心之斗" (Spell, clan=复仇者, cost=5, rarity=3):
    choice: #900841040
    choice: #900831010
    on_play [enhance(7)]:
        select self:hand<Card> Choose(1) where (base_card_id==900841040 or base_card_id==900831010)
        move $selected to Board
        if ctr:pp_at_play >= 7:
            buff $created +0/+3
            grant_keyword bane to $created
        add_to_hand 1 #900811010
```

**真实效果**
5费复仇者法术。抉择：#900841040 或 #900831010。爆能强化7：从手牌选择1张#900841040或#900831010召唤到场上；如果打出时PP>=7，使其获得+0/+3和必杀；将1张#900811010加入手牌。

**原文描述**
·维多利亚 ·罗伊德 使1张命运抉择 所指定的卡片进入战场。增加1张悬丝傀儡卡片到手牌中。 爆能强化 7； 给予命运抉择 所指定的卡片+0/+3效果和 必杀 效果。

**结论**
通过

### 108841010 《人偶少女·奥契丝》

**PyAST**
```
card 108841010 "人偶少女·奥契丝" (Follower, clan=复仇者, cost=8, atk=5, life=5, rarity=4):
    choice: #900841020 if ctr:pp >= 8 and count(self:hand<Card> All where base_card_id==900811010) >= 2
    choice: #900841030 if ctr:pp >= 8 and count(self:hand<Card> All where base_card_id==900811010) >= 2
    fanfare:
        add_to_hand 3 #900811010
```

**真实效果**
8费5/5复仇者随从。抉择：当PP>=8且手牌中#900811010>=2张时，可抉择#900841020或#900841030。入场曲：将3张#900811010加入手牌。

**原文描述**
·坚毅的人偶·奥契丝 ·复仇的人偶·奥契丝 如果这张卡牌在手牌中，自己剩余的能量点为8以上，并且自己的手牌中悬丝傀儡卡牌张数为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 ———————— 入场曲 增加3张悬丝傀儡卡片到手牌中。 

**结论**
通过

### 108841020 《抹灭之物》

**PyAST**
```
card 108841020 "抹灭之物" (Follower, clan=复仇者, cost=7, atk=6, life=4, rarity=4):
    on_add_to_deck on(self:deck<Card> All):
        banish opponent:board<Card> Random(1)
```

**真实效果**
7费6/4复仇者随从。每当有牌加入自己牌库时，随机使1个敌方场上的牌消失。

**原文描述**
每当发动「将卡牌加入你的牌组」能力时，就随机消灭敌方1个随从或敌方1个护符。

**结论**
通过

### 108841030 《魔导电磁巨犀》

**PyAST**
```
card 108841030 "魔导电磁巨犀" (Follower, clan=复仇者, cost=7, atk=0, life=7, rarity=4):
    keywords: [rush]
    fanfare:
        buff $self +count(self:deck<Card> All where has trait 创造物)/+0
    strike:
        spawn 3 #900841050 to Deck
```

**真实效果**
7费0/7复仇者随从。突进。入场曲：使自己获得+X/+0（X为自己牌库中创造物牌的数量）。攻击时：将3张#900841050加入牌库。

**原文描述**
突进 入场曲 依「卡组中剩余造物数量」获得+1/+0效果。 攻击时 增加3张 创造物电磁巨犀 卡片到牌堆中。

**结论**
通过

### 900111010 《妖精》

**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```

**真实效果**
1费1/1精灵衍生物随从（妖精）。

**原文描述**
谢幕曲 增加1张妖精卡片到手牌中。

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
0费精灵衍生物法术。将1张#900111010加入手牌。

**原文描述**
回复自己的主战者2点生命值。 本回合结束时，如果本回合中已经使用的卡牌数为3张以上，则会增加1张妖精萤火卡牌到手牌中。

**结论**
通过

### 900134010 《翱翔的猎鹰》

**PyAST**
```
card 900134010 "翱翔的猎鹰" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```

**真实效果**
2费2/2精灵衍生物随从。疾驰。

**原文描述**
入场曲：增加1张翱翔的猎鹰卡片到手牌中

**结论**
通过

### 900211020 《重装骑士》

**PyAST**
```
card 900211020 "重装骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=2, rarity=1, token):
    traits: [士兵]
```

**真实效果**
1费1/2皇室护卫衍生物随从（士兵）。

**原文描述**
（无）

**结论**
通过

### 900312010 《土之魔片》

**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```

**真实效果**
1费巫师衍生物护符（土之印）。

**原文描述**
召唤1个土之魔片到战场上。

**结论**
通过

### 900311030 《守护者巨像》

**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
```

**真实效果**
4费3/3巫师衍生物随从（巨像）。

**原文描述**
谢幕曲 如果自己牌堆中的卡片张数为20以下，则会召唤1个守护者巨像到战场上。

**结论**
通过

### 900311110 《废铁巨像》

**PyAST**
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```

**真实效果**
3费2/2巫师衍生物随从（巨像）。

**原文描述**
入场曲 召唤1个废铁巨像到战场上。

**结论**
通过

### 900441030 《龙之爪击》

**PyAST**
```
card 900441030 "龙之爪击" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```

**真实效果**
2费龙族衍生物法术。选择1个敌方随从，对其造成4点伤害。

**原文描述**
给予敌方的主战者或1个敌方的从者1点伤害。 增加1张龙之爪击卡片到手牌中。如果觉醒 状态已发动，则会由原本的1张转变为2张。

**结论**
通过

### 900444020 《虎鲸》

**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
4费4/4龙族衍生物随从。

**原文描述**
（无）

**结论**
通过

### 900441040 《银冰吐息》

**PyAST**
```
card 900441040 "银冰吐息" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
2费龙族衍生物法术。选择1个敌方随从，对其造成3点伤害。

**原文描述**
入场曲 增加1张 银冰吐息 卡片到手牌中。

**结论**
通过

### 900511010 《骸骨士兵》

**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1死灵术士衍生物随从。

**原文描述**
0

**结论**
通过

### 900511020 《怨灵》

**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```

**真实效果**
1费1/1死灵术士衍生物随从。疾驰。

**原文描述**
与进化前能力相同。

**结论**
通过

### 900611010 《丛林蝙蝠》

**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1吸血鬼衍生物随从。

**原文描述**
（无）

**结论**
通过

### 900711050 《圣翼的白龙》

**PyAST**
```
card 900711050 "圣翼的白龙" (Follower, clan=主教 cost=6, atk=6, life=6, rarity=1, token):
```

**真实效果**
6费6/6主教衍生物随从。

**原文描述**
倒数 5 谢幕曲 召唤1只圣翼的白龙到战场上，并给予敌方的随从全体1点伤害。

**结论**
通过

### 900811010 《悬丝傀儡》

**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1复仇者衍生物随从。

**原文描述**
与进化前能力相同。

**结论**
通过

### 900811040 《精奥的创造物》

**PyAST**
```
card 900811040 "精奥的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```

**真实效果**
2费2/2复仇者衍生物随从（创造物）。

**原文描述**
·创造物兵团召集令 ·创造物的光辉 如果这张卡牌在手牌中，自己剩余的能量为1以上，并且共鸣 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 ———————— 吟唱 2 自己的回合结束时，由神秘的创造物、绚烂的创造物、精奥的创造物之中，随机增加不同的2张卡片到牌堆中。

**结论**
通过

### 900841050 《创造物电磁巨犀》

**PyAST**
```
card 900841050 "创造物电磁巨犀" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    traits: [创造物]
```

**真实效果**
5费5/5复仇者衍生物随从（创造物）。

**原文描述**
突进 入场曲 依「卡组中剩余造物数量」获得+1/+0效果。 攻击时 增加3张 创造物电磁巨犀 卡片到牌堆中。

**结论**
通过

### 104412010 《龙之卵》

**PyAST**
```
card 104412010 "龙之卵" (Amulet, clan=龙 cost=1, rarity=1, token):
    turn_start turn=Self:
        if overflow:
            restore 2 life to self:leader
            draw 1
            destroy $self
```

**真实效果**
1费龙族衍生物护符。自己回合开始时：如果处于觉醒状态，为自己主战者回复2点生命值，抽1张牌，破坏自己。

**原文描述**
如果觉醒 状态已发动，自己的回合开始时，回复自己的主战者2点生命值，抽取1张卡片，并破坏这个护符。

**结论**
通过

### 104633010 《血红之月》

**PyAST**
```
card 104633010 "血红之月" (Amulet, clan=吸血鬼 cost=3, rarity=1, token):
    countdown(4)
    fanfare:
        grant_keyword enable_vengeance to self:leader
```

**真实效果**
3费吸血鬼衍生物护符。倒数4。入场曲：使自己主战者获得“复仇状态已发动”。

**原文描述**
吟唱 4 入场曲 即使自己主战者的生命值为11以上，也会发动复仇状态。 此能力在这个护符离场时失效。

**结论**
通过

### 900034010 《慈爱水露》

**PyAST**
```
card 900034010 "慈爱水露" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·慈爱水露 ·无情激流 入场曲 增加1张命运抉择 所指定的卡片到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900034020 《无情激流》

**PyAST**
```
card 900034020 "无情激流" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·慈爱水露 ·无情激流 入场曲 增加1张命运抉择 所指定的卡片到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900041040 《天照》

**PyAST**
```
card 900041040 "天照" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·晴空天照 ·荒天月读 如果自己的战场上没有晴空天照或荒天月读，则会使1个抉择 所指定的随从进入战场。 ----------  如果自己的战场上有晴空天照或荒天月读，则会回复自己的主战者2点生命值。回复自己的进化点 1点。回复自己的能量点 1点。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900041050 《月读》

**PyAST**
```
card 900041050 "月读" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·晴空天照 ·荒天月读 如果自己的战场上没有晴空天照或荒天月读，则会使1个抉择 所指定的随从进入战场。 ----------  如果自己的战场上有晴空天照或荒天月读，则会回复自己的主战者2点生命值。回复自己的进化点 1点。回复自己的能量点 1点。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900124010 《天使的盛装》

**PyAST**
```
card 900124010 "天使的盛装" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·天使的盛装 ·恶魔的盛装 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900124020 《恶魔的盛装》

**PyAST**
```
card 900124020 "恶魔的盛装" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·天使的盛装 ·恶魔的盛装 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900131020 《深绿真心》

**PyAST**
```
card 900131020 "深绿真心" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·深绿真心·宝拉 ·真红羁绊·宝拉 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且本回合中已经使用的卡牌数为2张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900131030 《宝拉》

**PyAST**
```
card 900131030 "宝拉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·深绿真心·宝拉 ·真红羁绊·宝拉 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且本回合中已经使用的卡牌数为2张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900144020 《万象的加护》

**PyAST**
```
card 900144020 "万象的加护" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·万象的加护 ·森罗的愤怒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  虹吸

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900144030 《森罗的愤怒》

**PyAST**
```
card 900144030 "森罗的愤怒" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·万象的加护 ·森罗的愤怒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  虹吸

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900224010 《净化之圣弹》

**PyAST**
```
card 900224010 "净化之圣弹" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·净化之圣弹 ·毁灭之魔弹 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900224020 《毁灭之魔弹》

**PyAST**
```
card 900224020 "毁灭之魔弹" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·净化之圣弹 ·毁灭之魔弹 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900231010 《净白之王》

**PyAST**
```
card 900231010 "净白之王" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·净白之王·伊梅拉 ·漆黑女王·玛格娜丝 增加1张抉择 所指定的卡牌到手牌中。 爆能强化 6； 由原本的抉择 转变为增加1张净白之王·伊梅拉与1张漆黑女王·玛格娜丝卡牌到手牌中，并回复自己的能量点 6点。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900231020 《伊梅拉》

**PyAST**
```
card 900231020 "伊梅拉" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·净白之王·伊梅拉 ·漆黑女王·玛格娜丝 增加1张抉择 所指定的卡牌到手牌中。 爆能强化 6； 由原本的抉择 转变为增加1张净白之王·伊梅拉与1张漆黑女王·玛格娜丝卡牌到手牌中，并回复自己的能量点 6点。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900241020 《希望谋士》

**PyAST**
```
card 900241020 "希望谋士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·希望谋士·榭莉亚 ·绝望使者·榭莉亚 如果这张卡牌在手牌中，并且自己剩余的能量点为5点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900241030 《榭莉亚》

**PyAST**
```
card 900241030 "榭莉亚" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·希望谋士·榭莉亚 ·绝望使者·榭莉亚 如果这张卡牌在手牌中，并且自己剩余的能量点为5点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900321010 《马纳历亚白龙》

**PyAST**
```
card 900321010 "马纳历亚白龙" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·马纳历亚白龙 ·马纳历亚黑龙 如果这张卡牌在手牌中，并且自己剩余的能量点为6点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900321020 《马纳历亚黑龙》

**PyAST**
```
card 900321020 "马纳历亚黑龙" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·马纳历亚白龙 ·马纳历亚黑龙 如果这张卡牌在手牌中，并且自己剩余的能量点为6点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900331010 《雪人骑士》

**PyAST**
```
card 900331010 "雪人骑士" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·雪人骑士 ·雪人狂战士 入场曲 使1张抉择 所指定的卡牌到战场上。 魔力增幅 +1张

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900331020 《雪人狂战士》

**PyAST**
```
card 900331020 "雪人狂战士" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·雪人骑士 ·雪人狂战士 入场曲 使1张抉择 所指定的卡牌到战场上。 魔力增幅 +1张

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900344010 《引世箴言》

**PyAST**
```
card 900344010 "引世箴言" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·引世箴言 ·覆灭预言 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 发动魔力增幅。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900344020 《覆灭预言》

**PyAST**
```
card 900344020 "覆灭预言" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·引世箴言 ·覆灭预言 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 发动魔力增幅。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900424020 《圣白龙息》

**PyAST**
```
card 900424020 "圣白龙息" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·圣白龙息 ·暗黑龙息 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：抉择衍生物占位（2费2/2白板），需补全实际效果。

### 900424030 《暗黑龙息》

**PyAST**
```
card 900424030 "暗黑龙息" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·圣白龙息 ·暗黑龙息 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900434010 《活龙剑》

**PyAST**
```
card 900434010 "活龙剑" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·活龙剑 ·屠龙剑 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900434020 《屠龙剑》

**PyAST**
```
card 900434020 "屠龙剑" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·活龙剑 ·屠龙剑 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900441010 《圣龙》

**PyAST**
```
card 900441010 "圣龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
倒数 5 谢幕曲 召唤1只圣翼的白龙到战场上，并给予敌方的随从全体1点伤害。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900441020 《林德沃姆》

**PyAST**
```
card 900441020 "林德沃姆" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·圣龙·林德沃姆 ·邪龙·林德沃姆 如果这张卡牌在手牌中，自己的剩余能量点值为10，并且自己在这场对战中已使用的非随从卡为10张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900521010 《骸骨巨人》

**PyAST**
```
card 900521010 "骸骨巨人" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·骸骨巨人 ·深渊骸骨领主 本卡牌在手牌中时，若你的剩余能量点为8或8以上，则作为抉择后的卡牌使用。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900521020 《深渊骸骨领主》

**PyAST**
```
card 900521020 "深渊骸骨领主" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·骸骨巨人 ·深渊骸骨领主 本卡牌在手牌中时，若你的剩余能量点为8或8以上，则作为抉择后的卡牌使用。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900531010 《魔铠骑兵》

**PyAST**
```
card 900531010 "魔铠骑兵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·魔铠骑兵 ·骸骨骑兵 如果这张卡牌在手牌中，并且自己剩余的能量为6以上，则会发动入场曲 爆能强化 6； 使1张抉择 所指定的卡牌进入战场。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900531020 《骸骨骑兵》

**PyAST**
```
card 900531020 "骸骨骑兵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·魔铠骑兵 ·骸骨骑兵 如果这张卡牌在手牌中，并且自己剩余的能量为6以上，则会发动入场曲 爆能强化 6； 使1张抉择 所指定的卡牌进入战场。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900544030 《永恒的秘药》

**PyAST**
```
card 900544030 "永恒的秘药" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·永恒的秘药 ·刹那的剧毒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 回复自己的能量点 1点。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900544040 《刹那的剧毒》

**PyAST**
```
card 900544040 "刹那的剧毒" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·永恒的秘药 ·刹那的剧毒 入场曲 增加1张抉择 所指定的卡牌到手牌中。 ----------  攻击时 回复自己的能量点 1点。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900621010 《圣洁少女》

**PyAST**
```
card 900621010 "圣洁少女" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·圣洁少女·布拉 ·暗黑少女·布拉 如果这张卡牌在手牌中，并且自己剩余的能量点为5点以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900621020 《布拉》

**PyAST**
```
card 900621020 "布拉" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
与进化前能力相同。（入场曲 能力除外）

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900631010 《白夜吸血鬼》

**PyAST**
```
card 900631010 "白夜吸血鬼" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·白夜吸血鬼·瓦妮亚 ·午夜吸血鬼·瓦妮亚 如果这张卡片在手牌中，自己剩余的PP为2以上，并且 复仇 状态已发动，则会在使用这张卡片时将其转变为 命运抉择 所指定的卡片。 入场曲 召唤1只 丛林蝙蝠 到战场上。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900631020 《瓦妮亚》

**PyAST**
```
card 900631020 "瓦妮亚" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·白夜暗夜眷属·瓦妮亚·午夜暗夜眷属·瓦妮亚如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且复仇 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900641020 《仁慈女王》

**PyAST**
```
card 900641020 "仁慈女王" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·仁慈女王·斑比 ·血色女王·斑比 如果这张卡牌在手牌中，自己剩余的能量点为6以上，并且复仇 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 ———————— 入场曲 给予双方的主战者各2点伤害。召唤1隻丛林蝙蝠到战场上。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900641030 《斑比》

**PyAST**
```
card 900641030 "斑比" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·魔眼蛇神·美杜莎 ·暗夜公主·斑比 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900721010 《纯白圣鸟》

**PyAST**
```
card 900721010 "纯白圣鸟" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·纯白圣鸟 ·漆黑魔鸟 入场曲 使1张抉择 所指定的卡牌到战场上。 ----------  吟唱 2 谢幕曲 如果自己的手牌张数为3以下，则会增加1张相克的双翼像卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900721020 《漆黑魔鸟》

**PyAST**
```
card 900721020 "漆黑魔鸟" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·纯白圣鸟 ·漆黑魔鸟 入场曲 使1张抉择 所指定的卡牌到战场上。 ----------  吟唱 2 谢幕曲 如果自己的手牌张数为3以下，则会增加1张相克的双翼像卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900733020 《白璨钻石》

**PyAST**
```
card 900733020 "白璨钻石" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·白璨钻石 ·黑耀钻石 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900733030 《黑耀钻石》

**PyAST**
```
card 900733030 "黑耀钻石" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·白璨钻石 ·黑耀钻石 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900741010 《黎明神鹿》

**PyAST**
```
card 900741010 "黎明神鹿" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·黎明神鹿·刻律涅 ·夜幕神鹿·刻律涅 如果这张卡牌在手牌中，自己剩余的能量点为5以上，并且自己战场上的护符数为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900741020 《刻律涅》

**PyAST**
```
card 900741020 "刻律涅" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·黎明神鹿·刻律涅 ·夜幕神鹿·刻律涅 如果这张卡牌在手牌中，自己剩余的能量点为5以上，并且自己战场上的护符数为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900821010 《文静少女》

**PyAST**
```
card 900821010 "文静少女" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·文静少女·米莉亚姆 ·淘气少女·米莉亚姆 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且共鸣 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900821020 《米莉亚姆》

**PyAST**
```
card 900821020 "米莉亚姆" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·文静少女·米莉亚姆 ·淘气少女·米莉亚姆 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且共鸣 状态已发动，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900834010 《光之剑》

**PyAST**
```
card 900834010 "光之剑" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·闪光之剑 ·恒暗之剑 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900834020 《暗之剑》

**PyAST**
```
card 900834020 "暗之剑" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·闪光之剑 ·恒暗之剑 入场曲 增加1张抉择 所指定的卡牌到手牌中。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900841040 《维多利亚》

**PyAST**
```
card 900841040 "维多利亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·维多利亚 ·罗伊德 使1张命运抉择 所指定的卡片进入战场。增加1张悬丝傀儡卡片到手牌中。 爆能强化 7； 给予命运抉择 所指定的卡片+0/+3效果和 必杀 效果。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900831010 《罗伊德》

**PyAST**
```
card 900831010 "罗伊德" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·维多利亚 ·罗伊德 使1张命运抉择 所指定的卡片进入战场。增加1张悬丝傀儡卡片到手牌中。 爆能强化 7； 给予命运抉择 所指定的卡片+0/+3效果和 必杀 效果。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900841020 《坚毅的人偶》

**PyAST**
```
card 900841020 "坚毅的人偶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·坚毅的人偶·奥契丝 ·复仇的人偶·奥契丝 如果这张卡牌在手牌中，自己剩余的能量点为8以上，并且自己的手牌中悬丝傀儡卡牌张数为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 ———————— 入场曲 增加3张悬丝傀儡卡片到手牌中。 

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900841030 《奥契丝》

**PyAST**
```
card 900841030 "奥契丝" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2白板衍生物随从（抉择衍生物占位）。

**原文描述**
·洛伊德 ·提线傀儡·舞诺 入场曲 使1张抉择 所指定的卡片到战场上。 ----------  每当洛伊德进入自己的战场时，给予该随从+2/+2效果。 每当提线傀儡·舞诺进入自己的战场时，召唤1个提线傀儡·朵叶到战场上。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900331030 《洋葱军团兵》

**PyAST**
```
card 900331030 "洋葱军团兵" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
```

**真实效果**
2费2/2巫师白板衍生物随从（占位）。

**原文描述**
入场曲 召唤1个洋葱军团兵到战场上。这场对战中，给予自己的主战者「每当自己使用法术卡时，召唤1个洋葱军团兵到战场上」效果。主战者无法重复叠加此效果。

**结论**
悬置：衍生物占位（2费2/2白板），需补全实际效果。

### 900331040 《无面复制体》

**PyAST**
```
card 900331040 "无面复制体" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
1费1/1巫师白板衍生物随从。

**原文描述**
（未找到）

**结论**
通过

### 900711140 《圣盾天狮》

**PyAST**
```
card 900711140 "圣盾天狮" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```

**真实效果**
4费3/4主教衍生物随从。守护。

**原文描述**
召唤1只圣盾天狮到战场上。 如果自己在这场对战中已使用的圣狮结晶卡牌张数（不包含这张卡牌）为3张以上5张以下，则会由原本的圣盾天狮转变为召唤1只圣铠天狮到战场上。 如果为6张以上，则会由原本的圣盾天狮转变为召唤1只圣王天狮到战场上。 爆能强化 5； 增加1张圣狮结晶卡牌到手牌中。

**结论**
通过

### 900711150 《圣铠天狮》

**PyAST**
```
card 900711150 "圣铠天狮" (Follower, clan=主教, cost=6, atk=5, life=6, rarity=1, token):
    keywords: [ward]
```

**真实效果**
6费5/6主教衍生物随从。守护。

**原文描述**
召唤1只圣盾天狮到战场上。 如果自己在这场对战中已使用的圣狮结晶卡牌张数（不包含这张卡牌）为3张以上5张以下，则会由原本的圣盾天狮转变为召唤1只圣铠天狮到战场上。 如果为6张以上，则会由原本的圣盾天狮转变为召唤1只圣王天狮到战场上。 爆能强化 5； 增加1张圣狮结晶卡牌到手牌中。

**结论**
通过

### 900711160 《圣王天狮》

**PyAST**
```
card 900711160 "圣王天狮" (Follower, clan=主教, cost=8, atk=7, life=8, rarity=1, token):
    keywords: [ward, storm]
```

**真实效果**
8费7/8主教衍生物随从。守护、疾驰。

**原文描述**
疾驰 入场曲 如果本次对战中自己已消耗的蓄积 为7以上，则会召唤1只圣王天狮到战场上。 谢幕曲 召唤1个大地之魔片到战场上。

**结论**
通过

