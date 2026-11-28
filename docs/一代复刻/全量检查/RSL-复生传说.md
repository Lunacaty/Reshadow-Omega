# RSL 复生传说 全量检查

### 131011010 《战火天使》
**PyAST**：
```
card 131011010 "战火天使" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #900011210
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #131011010
```
**真实效果**：突进。谢幕曲：将1张#900011210加入手牌。入场曲 爆能强化4：如果使用本牌时的PP>=4，召唤1个#131011010（战火天使）到场上。
**原文描述**：突进 / 谢幕曲 增加1张天使之泉卡牌到手牌中。 / 入场曲 爆能强化 4； 召唤1个战火天使到战场上。
**结论**：通过

### 131011020 《圣洁辣妹·阿尔蒂丝》
**PyAST**：
```
card 131011020 "圣洁辣妹·阿尔蒂丝" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=4):
    last_words:
        counter X on $self = prop:Attack($self)
        deal ctr:X damage to opponent:board<Follower> Random(1)
        restore ctr:X life to self:leader
```
**真实效果**：谢幕曲：X为自身攻击力，对随机1个敌方随从造成X点伤害，为己方主战者回复X点生命值。
**原文描述**：谢幕曲 随机给予1个敌方的随从与「这个随从的攻击」等量的伤害。回复自己的主战者与「被破坏当前的生命值」等量的生命值。
**结论**：错误：谢幕曲回复主战者生命值使用了 prop:Attack($self)（攻击力），原文为「被破坏当前的生命值」。

### 131012010 《女武神之枪》
**PyAST**：
```
card 131012010 "女武神之枪" (Amulet, clan=中立, cost=1, rarity=4):
    on_enter on(self:board<Follower> All where has clan 中立):
        buff $trigger +1/+0
        grant_keyword rush to $trigger
        destroy $self
    last_words:
        draw 1
```
**真实效果**：己方中立随从进场时，使其获得+1/+0和突进，然后破坏自身。谢幕曲：抽1张牌。
**原文描述**：自己的回合中，当中立随从进入自己的战场时，给予1个该随从+1/+0与突进 效果。破坏这个护符。 / 谢幕曲 抽取1张卡牌。
**结论**：错误：缺少「自己的回合中」条件限制，敌方回合中立随从进场也会触发。

### 131021010 《遗迹猎人》
**PyAST**：
```
card 131021010 "遗迹猎人" (Follower, clan=中立, cost=5, atk=5, life=3, rarity=2):
    crystallize #131021010 (cost=2):
        countdown(2)
        fanfare:
            pass
        last_words:
            draw 1
    keywords: [rush]
    fanfare:
        pass
    last_words:
        draw 1
```
**真实效果**：结晶2：倒数2，谢幕曲抽1张牌。本体：突进。谢幕曲：抽1张牌。
**原文描述**：结晶 2； 吟唱 2 / 入场曲 谢幕曲 抽取1张卡牌。 / ---------- / 突进 / 入场曲 谢幕曲 抽取1张卡牌。
**结论**：通过

### 131021020 《拣选的天使·阿尔缇雅》
**PyAST**：
```
card 131021020 "拣选的天使·阿尔缇雅" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        select any:board<Follower> Choose(1) where not has clan 中立
        transform $selected into #900041500
```
**真实效果**：入场曲：选择场上1个非中立随从，将其变身为#900041500。
**原文描述**：入场曲 使1个战场上的「非中立随从」转变为中立随从。
**结论**：通过

### 131031010 《纯心贤者·丝诺》
**PyAST**：
```
card 131031010 "纯心贤者·丝诺" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 中立
```
**真实效果**：入场曲：从己方牌库随机检索1张中立随从加入手牌。
**原文描述**：入场曲 随机将1张中立随从卡，由自己的牌堆抽取到手牌中。
**结论**：通过

### 131031020 《不定光辉·俄刻阿诺斯》
**PyAST**：
```
card 131031020 "不定光辉·俄刻阿诺斯" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900041510
            option 2:
                add_to_hand 1 #900041520
        if ctr:evolve_count >= 3:
            evolve $self
```
**真实效果**：入场曲：抉择（2选1）：将1张#900041510加入手牌，或将1张#900041520加入手牌。如果本局进化次数>=3，使自身进化。
**原文描述**：·博爱水露 / ·流淌的慈悲 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。如果「这场对战中，自己的随从进化的次数」为3次以上，则会使这个随从进化。
**结论**：通过

### 131041010 《时刻调律·克洛诺斯》
**PyAST**：
```
card 131041010 "时刻调律·克洛诺斯" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:turn_play >= 10:
            counter pp by 10
            recover_ep 3
```
**真实效果**：入场曲：如果使用本牌的回合数>=10，回复10点PP，回复3点EP。
**原文描述**：入场曲 如果为第10回合以上，则会使自己的能量点与进化点回复至上限。
**结论**：通过

### 131044010 《双天恩宠》
**PyAST**：
```
card 131044010 "双天恩宠" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        if count(self:board<Follower> All where (base_card_id==900041530 or base_card_id==900041540)) == 0:
            modes Choose(pick=1):
                option 1:
                    summon 1 #900041530
                option 2:
                    summon 1 #900041540
        else:
            restore 2 life to self:leader
            recover_ep 1
            counter pp by 1
```
**真实效果**：使用时：如果己方场上没有#900041530或#900041540，抉择（2选1）：召唤1个#900041530或召唤1个#900041540；否则，为己方主战者回复2点生命值，回复1点EP，回复1点PP。
**原文描述**：·晴空天照 / ·荒天月读 / 如果自己的战场上没有晴空天照或荒天月读，则会使1个抉择 所指定的随从进入战场。 / ---------- / 如果自己的战场上有晴空天照或荒天月读，则会回复自己的主战者2点生命值。回复自己的进化点 1点。回复自己的能量点 1点。
**结论**：通过

### 131111010 《森树妖精》
**PyAST**：
```
card 131111010 "森树妖精" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900111020
        restore 2 life to self:leader
```
**真实效果**：入场曲：将1张#900111020加入手牌，为己方主战者回复2点生命值。
**原文描述**：入场曲 增加1张妖精萤火卡牌到手牌中。回复自己的主战者2点生命值。
**结论**：通过

### 131111020 《棱彩耀蝶》
**PyAST**：
```
card 131111020 "棱彩耀蝶" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [bane]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #131111020
            evolve self:board<Follower> All where (base_card_id==131111020 and not is Evolved)
```
**真实效果**：必杀。入场曲 爆能强化5：如果使用本牌时PP>=5，召唤1个#131111020（棱彩耀蝶），并进化己方场上所有未进化的#131111020。
**原文描述**：毁灭 / 入场曲 爆能强化 5； 召唤1只棱彩耀蝶到战场上。使自己未进化的棱彩耀蝶全部进化。
**结论**：通过

### 131111030 《勇猛的妖精骑士》
**PyAST**：
```
card 131111030 "勇猛的妖精骑士" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #900111010
            buff self:board<Follower> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:board<Follower> All where base_card_id==900111010
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            add_to_hand 2 #900111010
```
**真实效果**：突进。入场曲 爆能强化7：如果使用本牌时PP>=7，召唤2个#900111010，使己方场上所有#900111010获得+1/+1和疾驰，使自身获得+1/+1和疾驰；否则，将2张#900111010加入手牌。
**原文描述**：突进 / 入场曲 增加2张妖精卡牌到手牌中。 / 爆能强化 7； 由原本的增加到手牌中转变为召唤到战场上。使上述随从与这个随从获得+1/+1与疾驰 效果。
**结论**：通过

### 131114010 《蔓藤缠绕》
**PyAST**：
```
card 131114010 "蔓藤缠绕" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        deal 3 damage to $t
        if ctr:combo >= 3:
            grant_keyword cannot_attack to $t [dur=UntilEndOfOpponentTurn]
```
**真实效果**：使用时：选择1个敌方随从，对其造成3点伤害。如果连击>=3，使其获得“不能攻击”直到敌方回合结束。
**原文描述**：给予1个敌方的随从3点伤害。 / 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则到敌方的回合结束为止，使该随从无法进行攻击。
**结论**：通过

### 131121010 《食森兽》
**PyAST**：
```
card 131121010 "食森兽" (Follower, clan=精灵, cost=7, atk=5, life=5, rarity=1):
    accelerate #131121010 (cost=1):
        on_play:
            draw 1
    keywords: [ward]
    fanfare:
        summon 1 #131121010
        deal 5 damage to opponent:board<Follower> All
```
**真实效果**：激奏1：抽1张牌。本体：守护。入场曲：召唤1个#131121010（食森兽），对所有敌方随从造成5点伤害。
**原文描述**：激奏 1； 抽取1张卡牌。 / ---------- / 守护 / 入场曲 召唤1个食森兽到战场上。给予敌方的随从全体5点伤害。
**结论**：通过

### 131121020 《巨型胡蜂》
**PyAST**：
```
card 131121020 "巨型胡蜂" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=2):
    keywords: [storm, bane]
    fanfare:
        if ctr:turn_play >= 8:
            summon 1 #900141310
```
**真实效果**：疾驰，必杀。入场曲：如果回合数>=8，召唤1个#900141310。
**原文描述**：疾驰 / 毁灭 / 入场曲 如果为第8回合以上，则会召唤1只强袭胡蜂到战场上。
**结论**：通过

### 131121030 《孤独共振·米榭儿》
**PyAST**：
```
card 131121030 "孤独共振·米榭儿" (Follower, clan=精灵, cost=2, atk=0, life=2, rarity=2):
    fanfare:
        draw 1
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/prop:Life($selected)
```
**真实效果**：入场曲：抽1张牌。选择1个敌方随从，将其攻击力/生命值设为「_/自身当前生命值」。
**原文描述**：入场曲 抽取1张卡牌。到敌方的回合结束为止，使1个敌方随从的攻击转变为0。
**结论**：错误：PyAST将攻击力设为「_」（不变）且缺少持续时间「到敌方的回合结束为止」，应为将攻击力设为0直到敌方回合结束。

### 131131010 《雪地战士》
**PyAST**：
```
card 131131010 "雪地战士" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        counter combo by 2
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 20:
            buff $self +2/+2
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            evolve $self
        else:
            if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
                buff $self +2/+2
                damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**：突进。入场曲：连击+2。如果本局进入己方墓地的精灵随从数>=20，使自身获得+2/+2、受到的伤害减为0、并进化自身；否则若>=10，使自身获得+2/+2、受到的伤害减为0。
**原文描述**：突进 / 入场曲 使本回合中已使用的卡牌张数+2。如果本次对战中自己已离场的精灵随从数为10个以上，则会获得+2/+2与「使下一次受到的伤害转变为0」效果。如果为20个以上，则会使这个随从进化。
**结论**：通过

### 131131020 《虫毒公主·莉柯瑞丝》
**PyAST**：
```
card 131131020 "虫毒公主·莉柯瑞丝" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=3):
    keywords: [bane, free_evolve]
    on_play turn=Self max=1 on(self:hand<Follower> other All):
        select opponent:board<Follower> Random(1)
        debuff $selected -5/-5
        draw 1
```
**真实效果**：必杀，免费进化。己方回合中每回合限1次，当其他己方手牌中的随从使用时，随机选择1个敌方随从使其获得-5/-5，并抽1张牌。
**原文描述**：毁灭 / 当自己使用其他随从卡时，给予该随从-5/-5效果。（每个自己的回合仅限发动1次）使这个随从获得「不消费进化点即可进化」效果。抽取1张卡牌。（1回合中依旧只能进化1张卡牌）
**结论**：错误：PyAST为随机选择1个敌方随从获得-5/-5，原文为「给予该随从-5/-5效果」。

### 131134010 《妖精的涌流》
**PyAST**：
```
card 131134010 "妖精的涌流" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        counter X on $self = 0
        if ctr:combo >= 7:
            select self:board<Card> All
            bounce $selected
        else:
            select self:board<Card> Choose(1)
            bounce $selected
        counter X on $self = 1
        restore ctr:X life to self:leader
```
**真实效果**：使用时：X初始为0；如果连击>=7，将己方场上所有卡牌回手；否则选择己方场上1张卡牌回手。然后X设为1，为己方主战者回复1点生命值。
**原文描述**：使1张自己战场上的卡牌返回手牌中。回复自己的主战者与「返回的张数」等量的生命值。 / 本回合中如果已经使用的卡牌数为6张以上（不包含本卡牌），则会由原本的1张，转变为全部。
**结论**：错误：连击>=7回手全部己方卡牌时，PyAST硬编码回复1点生命值，原文为与「返回的张数」等量的生命值。

### 131141010 《大王花公主》
**PyAST**：
```
card 131141010 "大王花公主" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                debuff opponent:board<Follower> All -1/-1
                if ctr:ep@self > ctr:ep@opp:
                    buff self:leader +0/+1
                    restore 1 life to self:leader
                draw 1
                counter flower_cnt on $self by 1
                if ctr:flower_cnt >= 2:
                    lose_this_ability
```
**真实效果**：入场曲：给予己方主战者能力「己方回合结束时，使所有敌方随从获得-1/-1；如果己方EP>敌方EP，使己方主战者生命上限+1并回复1点生命值；抽1张牌；计数flower_cnt+1，若>=2则失去此能力」。
**原文描述**：入场曲 给予自己的主战者「自己的回合结束时，给予敌方的随从全体-1/-1效果。如果自己剩余的进化点多于敌方的进化点，则会使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。抽取1张卡牌」效果。主战者无法重复迭加此效果，并且此效果会在发动2次后失效。
**结论**：通过

### 131141020 《统率的女王·芭比》
**PyAST**：
```
card 131141020 "统率的女王·芭比" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        summon 2 #900141310
        add_to_hand 1 #900141320
```
**真实效果**：守护。入场曲：召唤2个#900141310，将1张#900141320加入手牌。
**原文描述**：守护 / 入场曲 召唤2只强袭胡蜂到战场上。增加1张危险的猛毒针卡牌到手牌中。
**结论**：通过

### 131141030 《神秘妖精龙》
**PyAST**：
```
card 131141030 "神秘妖精龙" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    fuse: any:board All where (has clan 精灵 and prop:BaseCost >= 2)
    on_fuse:
        summon 1 #900111010
        add_to_hand 1 #900111010
    keywords: [ward]
    fanfare:
        counter TOT on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵)
        counter X on $self = rand(0, ctr:TOT)
        counter Y on $self = ctr:TOT - ctr:X
        buff $self +ctr:X/+ctr:Y
```
**真实效果**：融合（基础费用>=2的精灵卡牌）。融合时：召唤1个#900111010，将1张#900111010加入手牌。本体：守护。入场曲：TOT为本局进入己方墓地的精灵随从数，X为0..TOT的随机数，Y为TOT-X，使自身获得+X/+Y。
**原文描述**：融合 ； 原始费用为2以上的精灵卡 / 与这张卡牌进行融合 时，召唤1个妖精到战场上。增加1张妖精卡牌到手牌中。 / ---------- / 守护 / 入场曲 获得+X/+Y效果。X与Y的数值为随机指定，两者相加的总合计数值为「本次对战中自己已离场的精灵随从数」。
**结论**：通过

### 131211010 《全力的大剑手》
**PyAST**：
```
card 131211010 "全力的大剑手" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            destroy opponent:board<Follower> Random(3)
            evolve $self
        else:
            destroy opponent:board<Follower> Random(1)
```
**真实效果**：入场曲 爆能强化7：如果使用本牌时PP>=7，随机破坏3个敌方随从并进化自身；否则随机破坏1个敌方随从。
**原文描述**：入场曲 随机破坏1个敌方的随从。 / 爆能强化 7； 由原本的1个转变为3个。使这个随从进化。
**结论**：通过

### 131211020 《予以回报的公主》
**PyAST**：
```
card 131211020 "予以回报的公主" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    last_words:
        draw 1
```
**真实效果**：谢幕曲：抽1张牌。
**原文描述**：谢幕曲 抽取1张卡牌。
**结论**：通过

### 131211030 《奏功武士·崔斯坦》
**PyAST**：
```
card 131211030 "奏功武士·崔斯坦" (Follower, clan=皇室护卫, cost=5, atk=5, life=2, rarity=1):
    keywords: [rush]
    strike:
        draw 1
    fanfare:
        evolve $self
```
**真实效果**：突进。攻击时：抽1张牌。入场曲：进化自身。
**原文描述**：突进 / 攻击时 抽取1张卡牌。 / 入场曲 使这个随从进化。
**结论**：通过

### 131214010 《腾跃强夺》
**PyAST**：
```
card 131214010 "腾跃强夺" (Spell, clan=皇室护卫, cost=6, rarity=2):
    on_play:
        summon 1 #900211120
        summon 1 #900211350
        summon 1 #900211360
        buff self:board<Follower> All +2/+2
```
**真实效果**：使用时：召唤1个#900211120、1个#900211350、1个#900211360，使己方场上所有随从获得+2/+2。
**原文描述**：召唤1个恶浪海贼、1个加农炮水手与1个巡洋突击兵到战场上。 / 给予自己的随从全体+2/+2效果。
**结论**：通过

### 131221010 《透刃剑士》
**PyAST**：
```
card 131221010 "透刃剑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=3):
    keywords: [rush, ignore_guard]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #131221010
            buff self:board<Follower> All where base_card_id==131221010 +1/+3
            grant_keyword storm to self:board<Follower> All where base_card_id==131221010
        else:
            if ctr:pp_at_play >= 4:
                summon 3 #131221010
            else:
                summon 1 #131221010
```
**真实效果**：突进，无视守护。入场曲 爆能强化8：如果使用本牌时PP>=8，召唤3个#131221010，使己方场上所有#131221010获得+1/+3和疾驰；否则若PP>=4，召唤3个#131221010；否则召唤1个#131221010。
**原文描述**：突进 / 可无视守护 效果进行攻击。 / 入场曲 召唤1个透刃剑士到战场上。 / 爆能强化 4； 由原本的1个转变为3个。 / 爆能强化 8； 给予自己的透刃剑士全体+1/+3与疾驰 效果。
**结论**：通过

### 131221020 《激猛的海贼》
**PyAST**：
```
card 131221020 "激猛的海贼" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [rush]
    clash:
        add_to_hand 1 #900211070
    on_buff on($self):
        evolve $self
```
**真实效果**：突进。交战时：将1张#900211070加入手牌。自身被buff时：进化自身。
**原文描述**：突进 / 交战时 增加1张黄金首饰卡牌到手牌中。 / 自己的回合中，当这个随从的攻击或生命值因能力而获得+效果时，使这个随从进化。
**结论**：错误：on_buff缺少「自己的回合中」条件限制。

### 131224010 《忠诚的成果》
**PyAST**：
```
card 131224010 "忠诚的成果" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        tutor self:deck<Follower> Random(1)
        select self:board<Follower> Choose(1) -> $t
        if has clan 皇室护卫($t):
            buff $t +0/+1
            grant_keyword ward to $t
        if has clan 中立($t):
            buff $t +1/+0
            grant_keyword rush to $t
```
**真实效果**：使用时：从己方牌库随机检索1张随从加入手牌。选择己方场上1个随从：若是皇家护卫，使其获得+0/+1和守护；若是中立，使其获得+1/+0和突进。
**原文描述**：随机将1张随从卡，由自己的牌堆抽取到手牌中。 / 指定1个自己的随从。如果该随从为皇家护卫随从，则会给予该随从+0/+1与守护 效果。如果为中立随从，则会给予该随从+1/+0与突进 效果。
**结论**：通过

### 131231010 《导善骑士》
**PyAST**：
```
card 131231010 "导善骑士" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=2):
    keywords: [rush]
    strike:
        if count(self:board<Card> All where has clan 中立) >= 2:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    fanfare:
        select self:board<Follower> Choose(1) where has clan 中立
        buff $selected +1/+1
        restore 2 life to self:leader
```
**真实效果**：突进。攻击时：如果己方场上中立卡牌>=2，使己方主战者受到的伤害减为0。入场曲：选择己方场上1个中立随从，使其获得+1/+1，为己方主战者回复2点生命值。
**原文描述**：突进 / 攻击时 如果自己战场上的中立卡张数为2张以上，则会给予自己的主战者「使下一次受到的伤害转变为0」效果。 / 入场曲 给予1个自己的中立随从+1/+1效果。回复自己的主战者2点生命值。
**结论**：通过

### 131231020 《暗夜斥候·特洛依雅》
**PyAST**：
```
card 131231020 "暗夜斥候·特洛依雅" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has clan 皇室护卫) >= 2:
            tutor self:deck<Follower> Random(1) where has trait 指挥官
        if count(self:hand<Card> All where has clan 中立) >= 2:
            evolve $self
```
**真实效果**：入场曲：如果其他己方手牌中的皇家护卫卡牌>=2，从己方牌库随机检索1张指挥官随从加入手牌；如果己方手牌中的中立卡牌>=2，使自身进化。
**原文描述**：入场曲 如果自己手牌中的皇家护卫卡张数为2张以上（不包含本卡牌），则会随机将1张指挥官卡，由自己的牌堆抽取到手牌中。 / 入场曲 如果自己手牌中的中立卡张数为2张以上，则会使这个随从进化。
**结论**：通过

### 131231030 《首席特务·蒂伊》
**PyAST**：
```
card 131231030 "首席特务·蒂伊" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=3):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900214020
```
**真实效果**：疾驰。入场曲：将1张#900214020加入手牌。
**原文描述**：疾驰 / 入场曲 增加1张特命搜查卡牌到手牌中。
**结论**：通过

### 131241010 《镇乱之王·查理曼》
**PyAST**：
```
card 131241010 "镇乱之王·查理曼" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward, free_evolve]
```
**真实效果**：守护，免费进化。
**原文描述**：守护 / 不消费进化点即可进化。（1回合中依旧只能进化1张卡牌）
**结论**：通过

### 131241020 《海贼女帝·亚尔丽妲》
**PyAST**：
```
card 131241020 "海贼女帝·亚尔丽妲" (Follower, clan=皇室护卫, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900211150
        summon 1 #900211460
```
**真实效果**：入场曲：召唤1个#900211150和1个#900211460。
**原文描述**：入场曲 召唤1个维京战士与1个航海家到战场上。
**结论**：通过

### 131241030 《完美英杰·罗兰》
**PyAST**：
```
card 131241030 "完美英杰·罗兰" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        if ctr:evolve_count >= 5:
            destroy opponent:board<Follower> Random(1)
            restore 3 life to self:leader
            draw 2
            counter pp by 4
        else:
            if ctr:evolve_count >= 3:
                destroy opponent:board<Follower> Random(1)
                restore 3 life to self:leader
```
**真实效果**：守护。入场曲：如果本局进化次数>=5，随机破坏1个敌方随从，为己方主战者回复3点生命值，抽2张牌，回复4点PP；否则若>=3，随机破坏1个敌方随从，为己方主战者回复3点生命值。
**原文描述**：守护 / 入场曲 如果「这场对战中，自己的随从进化的次数」为3次以上，则会破坏1个敌方的随从。回复自己的主战者3点生命值。如果为5次以上，则会抽取2张卡牌。回复自己的能量点 4点。
**结论**：通过

### 131311010 《奋勇的召唤师·贝莉鲁》
**PyAST**：
```
card 131311010 "奋勇的召唤师·贝莉鲁" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900341550
```
**真实效果**：守护。入场曲：将1张#900341550加入手牌。
**原文描述**：守护 / 入场曲 增加1张马纳历亚使魔·尼克卡牌到手牌中。
**结论**：通过

### 131311020 《熟练的教师·吉尔》
**PyAST**：
```
card 131311020 "熟练的教师·吉尔" (Follower, clan=巫师, cost=6, atk=3, life=5, rarity=2):
    accelerate #131311020 (cost=1):
        on_play:
            add_to_hand 1 #900341220
            set_cost self:hand<Card> All where base_card_id==900341220 to 1
    keywords: [ward]
    fanfare:
        discover 2 from self:deck<Card> distinct Random(2) offer=2 to Hand where (has trait 马纳历亚 and base_card_id != 131311020)
        counter X on $self = count(self:hand<Card> All where has trait 马纳历亚)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**：激奏1：将1张#900341220加入手牌，并将己方手牌中所有#900341220的费用设为1。本体：守护。入场曲：从己方牌库中发现2张不同的、非#131311020的马纳历亚卡牌加入手牌；X为己方手牌中马纳历亚卡牌数，对所有敌方随从造成X点伤害。
**原文描述**：激奏 1； 增加1张马纳历亚防御阵卡牌到手牌中。使其费用转变为1。 / ---------- / 守护 / 入场曲 随机将2种马纳历亚卡（熟练的教师·吉尔除外）各1张，由自己的牌堆抽取到手牌中。随后，给予敌方的随从全体与「自己手牌中的马纳历亚卡张数」等量的伤害。
**结论**：通过

### 131314010 《魔导失控》
**PyAST**：
```
card 131314010 "魔导失控" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        deal 3 damage to opponent:board<Follower> All
        draw 1
```
**真实效果**：使用时：对所有敌方随从造成3点伤害，抽1张牌。
**原文描述**：魔力增幅 +1点伤害 / 给予敌方的随从全体3点伤害。抽取1张卡牌。
**结论**：错误：缺少魔力增幅+1点伤害效果。

### 131314020 《最糟的召唤》
**PyAST**：
```
card 131314020 "最糟的召唤" (Spell, clan=巫师, cost=2, rarity=1):
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #900611170
        else:
            if ctr:pp_at_play >= 4:
                summon 1 #900341010
            else:
                summon 1 #900341030
        if ctr:pp_at_play < 7:
            summon 1 #900311120
```
**真实效果**：使用时 爆能强化7：如果使用本牌时PP>=7，召唤1个#900611170；否则若PP>=4，召唤1个#900341010；否则召唤1个#900341030。如果使用本牌时PP<7，再召唤1个#900311120。
**原文描述**：召唤1个泥尘巨像与1个大地之魔片到战场上。 / 爆能强化 4； 由原本的泥尘巨像转变为召唤暗黑奇美拉到战场上。 / 爆能强化 7； 由原本的大地之魔片转变为召唤暗黑恶魔到战场上。
**结论**：错误：爆能强化7时只召唤了暗黑恶魔，漏掉了暗黑奇美拉。

### 131321010 《马纳历亚的智慧》
**PyAST**：
```
card 131321010 "马纳历亚的智慧" (Follower, clan=巫师, cost=5, atk=2, life=2, rarity=2):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 131321010)
```
**真实效果**：每当己方手牌中的马纳历亚卡牌使用时，自身费用-1。入场曲：从己方牌库随机检索1张非#131321010的马纳历亚随从加入手牌。
**原文描述**：每当自己使用马纳历亚卡时，使自己手牌中的这张卡牌费用-1。 / ---------- / 入场曲 随机将1张马纳历亚随从卡（马纳历亚的智慧除外），由自己的牌堆抽取到手牌中。
**结论**：通过

### 131321020 《学园龙术师》
**PyAST**：
```
card 131321020 "学园龙术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            add_to_hand 1 #900341560
            add_to_hand 1 #900341570
        else:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900341560
                option 2:
                    add_to_hand 1 #900341570
```
**真实效果**：入场曲：如果本局己方使用过的马纳历亚卡牌数>=10，将1张#900341560和1张#900341570加入手牌；否则抉择（2选1）：将1张#900341560或1张#900341570加入手牌。
**原文描述**：·马纳历亚纯白龙 / ·马纳历亚漆黑龙 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。本次对战中如果自己已使用的马纳历亚卡张数为10张以上（不包含本卡牌），则会由原本的抉择 转变为各增加1张卡牌到手牌中。
**结论**：通过

### 131324010 《怠惰的役使》
**PyAST**：
```
card 131324010 "怠惰的役使" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        draw 1
```
**真实效果**：使用时：选择场上1个随从，使其获得“不能攻击”直到敌方回合结束，抽1张牌。
**原文描述**：使1个战场上的随从到敌方的回合结束为止无法进行攻击。 / 抽取1张卡牌。
**结论**：通过

### 131331010 《封魔术师》
**PyAST**：
```
card 131331010 "封魔术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
        spellboost self:hand All by 3
```
**真实效果**：入场曲：选择1个敌方随从将其破坏，抽1张牌，使己方手牌魔力增幅3次。
**原文描述**：入场曲 破坏1个敌方的随从。抽取1张卡牌。发动3次魔力增幅。
**结论**：通过

### 131331020 《模范学生会长·汉娜》
**PyAST**：
```
card 131331020 "模范学生会长·汉娜" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Spell> Random(1) where has trait 马纳历亚
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            grant_ability to self:hand<Spell> All where has trait 马纳历亚:
                on_play:
                    deal 1 damage to opponent:leader
            reduce_cost self:hand<Spell> All where has trait 马纳历亚 by 1
```
**真实效果**：入场曲：从己方牌库随机检索1张马纳历亚法术加入手牌。如果本局己方使用过的马纳历亚卡牌数>=10，给予己方手牌中所有马纳历亚法术「使用时对敌方主战者造成1点伤害」的能力，并使其费用-1。
**原文描述**：入场曲 随机将1张马纳历亚法术卡，由自己的牌堆抽取到手牌中。 / 入场曲 本次对战中如果自己已使用的马纳历亚卡张数为10张以上（不包含本卡牌），则会给予自己手牌中全部的马纳历亚法术卡「给予敌方的主战者1点伤害」效果。使自己手牌中全部的马纳历亚法术卡费用-1。
**结论**：通过

### 131331030 《本能探求者·浮士德》
**PyAST**：
```
card 131331030 "本能探求者·浮士德" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    keywords: [drain]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform opponent:board<Follower> All into #900341030
```
**真实效果**：吸血。入场曲 爆能强化6：如果使用本牌时PP>=6，将所有敌方随从变身为#900341030。
**原文描述**：虹吸 / 入场曲 爆能强化 6； 使敌方的随从全体变身为泥尘巨像。
**结论**：通过

### 131341010 《憎恶的驯兽师》
**PyAST**：
```
card 131341010 "憎恶的驯兽师" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare [enhance(9)]:
        if count(self:hand<Card> history=FusedThisMatch All) >= 5:
            select self:hand<Follower> Choose(1) where prop:BaseCost <= 7
            set_cost $selected to 0 [dur=ThisTurn]
            grant_ability to $selected:
                turn_end turn=Self:
                    destroy $self
        if ctr:pp_at_play >= 9:
            grant_keyword storm to $self
            grant_keyword storm to self:hand<Follower> All where has clan 中立
```
**真实效果**：守护。入场曲 爆能强化9：如果本局融合过的卡牌数>=5，选择己方手牌中1张基础费用<=7的随从，本回合使其费用变为0，并给予其「己方回合结束时破坏自身」的能力。如果使用本牌时PP>=9，使自身获得疾驰，并使己方手牌中所有中立随从获得疾驰。
**原文描述**：守护 / 入场曲 如果本次对战中自己已被融合 的卡牌为5种以上，则到回合结束为止，使1张自己手牌中「原始费用为7以下的中立随从卡」费用转变为0，并给予该卡牌「自己的回合结束时，破坏自己战场上的这个随从」效果。 / 爆能强化 9； 给予这张卡牌与自己手牌中全部的中立随从卡疾驰 效果。
**结论**：错误：选择手牌中基础费用<=7的随从时，缺少「中立」职业限制。

### 131341020 《威狂咒言·洋荷》
**PyAST**：
```
card 131341020 "威狂咒言·洋荷" (Follower, clan=巫师, cost=9, atk=3, life=3, rarity=4):
    on_play turn=Self on(self:hand<Card> All):
        reduce_cost $self by 1
    fanfare:
        add_to_hand 1 #900341580
```
**真实效果**：己方回合中，每当己方手牌中的卡牌使用时，自身费用-1。入场曲：将1张#900341580加入手牌。
**原文描述**：每当自己使用「拥有兵种的卡牌」时，使自己手牌中的这张卡牌费用-1。 / ---------- / 入场曲 增加1张炽烈的言灵之术卡牌到手牌中。
**结论**：错误：on_play缺少「拥有兵种的卡牌」条件限制，任何卡牌都能减费。

### 131341030 《悲恋魔女·梅蒂亚》
**PyAST**：
```
card 131341030 "悲恋魔女·梅蒂亚" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=4):
    fanfare:
        if ctr:spellboost >= 10:
            counter pp by 4
            recover_ep 1
        else:
            if ctr:spellboost >= 5:
                counter pp by 4
```
**真实效果**：入场曲：如果自身魔力增幅>=10，回复4点PP并回复1点EP；否则若>=5，回复4点PP。
**原文描述**：入场曲 如果这张卡牌的魔力增幅 次数为5次以上，则会回复自己的能量点 4点。如果为10次以上，则会回复自己的进化点 1点。
**结论**：通过

### 131411010 《静滞之龙》
**PyAST**：
```
card 131411010 "静滞之龙" (Follower, clan=龙, cost=7, atk=4, life=4, rarity=2):
    crystallize #131411010 (cost=2):
        countdown(1)
        on_enter on(self:board<Follower> All where (has clan 龙 and prop:BaseCost >= 7)):
            destroy $self
        last_words:
            summon 1 #131411010
    on_enter on($self):
        restore 2 life to self:leader
        draw 2
        if ctr:max_pp >= 10:
            evolve $self
    keywords: [ward, untouchable]
```
**真实效果**：结晶2：倒数1；当基础费用>=7的己方龙族随从进场时破坏自身；谢幕曲：召唤1个#131411010（静滞之龙）。本体：守护，不可被指定。进场时：为己方主战者回复2点生命值，抽2张牌，如果己方PP上限>=10，使自身进化。
**原文描述**：结晶 2 / 自己的回合中，当「原始费用为7以上的龙族随从」进入自己的战场时，破坏这个护符。 / 谢幕曲 召唤1个静滞之龙到战场上。 / ---------- / 进入战场时，回复自己的主战者2点生命值。抽取2张卡牌。如果自己的能量点最大值为10，则会使这个随从进化。 / 守护 / 敌方的能力无法指定此卡牌。
**结论**：错误：结晶多了countdown(1)（原文无吟唱），且on_enter缺少「自己的回合中」限制。

### 131411020 《翅翼圣鱼》
**PyAST**：
```
card 131411020 "翅翼圣鱼" (Follower, clan=龙, cost=3, atk=4, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**：突进。入场曲：如果处于觉醒状态，使自身获得疾驰。
**原文描述**：突进 / 入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。
**结论**：通过

### 131411030 《幸运人鱼》
**PyAST**：
```
card 131411030 "幸运人鱼" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
```
**真实效果**：入场曲：使己方牌库中所有龙族随从获得+0/+1。
**原文描述**：入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。
**结论**：通过

### 131414010 《猛龙时代》
**PyAST**：
```
card 131414010 "猛龙时代" (Spell, clan=龙, cost=4, rarity=2):
    on_play:
        summon 1 #900441340
        if overflow:
            summon 1 #900441500
```
**真实效果**：使用时：召唤1个#900441340；如果处于觉醒状态，召唤1个#900441500。
**原文描述**：召唤1只深渊炎龙到战场上。 / 如果觉醒 状态已发动，则会召唤1只冥炎龙到战场上。
**结论**：通过

### 131421010 《卑劣飞龙》
**PyAST**：
```
card 131421010 "卑劣飞龙" (Follower, clan=龙, cost=10, atk=7, life=7, rarity=1):
    accelerate #131421010 (cost=2):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    fanfare:
        deal 7 damage to opponent:board<Follower> All
        deal 7 damage to opponent:leader
        draw 1
```
**真实效果**：激奏2：对随机1个敌方随从造成3点伤害，抽1张牌。本体：入场曲：对所有敌方随从造成7点伤害，对敌方主战者造成7点伤害，抽1张牌。
**原文描述**：激奏 2； 给予1个敌方的随从3点伤害。抽取1张卡牌。 / ---------- / 入场曲 给予敌方的主战者与敌方的随从全体7点伤害。抽取1张卡牌。
**结论**：通过

### 131421020 《狂气咒剑·贝奥武夫》
**PyAST**：
```
card 131421020 "狂气咒剑·贝奥武夫" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    keywords: [bane]
    turn_end turn=Self:
        destroy opponent:board<Follower> Random(1) where prop:Life >= 5
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +1/+1
            grant_keyword drain to $self
            evolve $self
```
**真实效果**：必杀。己方回合结束时：随机破坏1个生命值>=5的敌方随从。入场曲 爆能强化5：如果使用本牌时PP>=5，使自身获得+1/+1和吸血，并进化自身。
**原文描述**：毁灭 / 自己的回合结束时，随机破坏1个生命值为5以上的敌方随从。 / 入场曲 爆能强化 5； 获得+1/+1与虹吸 效果。使这个随从进化。
**结论**：通过

### 131423010 《龙之殿堂》
**PyAST**：
```
card 131423010 "龙之殿堂" (Amulet, clan=龙, cost=2, rarity=3):
    countdown(4)
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900444020
            option 2:
                add_to_hand 1 #900444030
        advance_countdown $self by count(self:hand<Follower> All where (has clan 龙 and prop:BaseCost >= 7))
    last_words:
        gain_max_pp 1
```
**真实效果**：倒数4。入场曲：抉择（2选1）：将1张#900444020或1张#900444030加入手牌；使自身倒数减少（己方手牌中基础费用>=7的龙族随从数）。谢幕曲：己方PP上限+1。
**原文描述**：·猛爪摧残 / ·狂风驱逐 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。使这个护符的吟唱 减少与「自己手牌中「原始费用为7以上的龙族随从卡」张数」等量的回合数。 / ---------- / 吟唱 4 / 谢幕曲 使自己的能量点最大值+1。
**结论**：通过

### 131431010 《人鱼指挥官》
**PyAST**：
```
card 131431010 "人鱼指挥官" (Follower, clan=龙, cost=8, atk=6, life=6, rarity=3):
    accelerate #131431010 (cost=2):
        on_play:
            summon 2 #900411040
            grant_keyword rush to self:board<Follower> All where base_card_id==900411040
            spawn 1 #900411040 to Board [owner=Opponent]
    on_attack turn=Opponent on(opponent:board<Follower> All):
        deal 2 damage to $trigger
        deal 2 damage to opponent:leader
        restore 2 life to self:leader
    fanfare:
        summon 2 #900411040
        grant_keyword ward to self:board<Follower> All where base_card_id==900411040
        evolve self:board<Follower> All where base_card_id==900411040
        spawn 2 #900411040 to Board [owner=Opponent]
```
**真实效果**：激奏2：召唤2个#900411040，使己方场上所有#900411040获得突进，在敌方场上召唤1个#900411040。本体：敌方回合中，每当敌方随从攻击时，对其造成2点伤害，对敌方主战者造成2点伤害，为己方主战者回复2点生命值。入场曲：召唤2个#900411040，使己方场上所有#900411040获得守护并进化，在敌方场上召唤2个#900411040。
**原文描述**：激奏 2； 召唤2只虎鲸到战场上。给予上述随从突进 效果。召唤1只虎鲸到敌方的战场上。 / ---------- / 敌方的回合中，当敌方的随从进行攻击时，给予该随从与敌方的主战者各2点伤害。回复自己的主战者2点生命值。 / 入场曲 召唤2只虎鲸到战场上。给予上述随从守护 效果，并使其进化。召唤2只虎鲸到敌方的战场上。
**结论**：通过

### 131431020 《翱天圣龙》
**PyAST**：
```
card 131431020 "翱天圣龙" (Follower, clan=龙, cost=5, atk=5, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        counter X on $self = prop:Life($self)
        debuff opponent:board<Follower> All -ctr:X/-ctr:X
        if ctr:X >= 5:
            draw 2
```
**真实效果**：守护。入场曲：X为自身生命值，使所有敌方随从获得-X/-X；如果X>=5，抽2张牌。
**原文描述**：守护 / 入场曲 给予敌方的随从全体-X/-X效果。X为「这个随从的生命值」。如果X为5以上，则会抽取2张卡牌。
**结论**：通过

### 131434010 《弑龙的悲剧》
**PyAST**：
```
card 131434010 "弑龙的悲剧" (Spell, clan=龙, cost=9, rarity=4):
    on_play:
        banish opponent:board<Card> All
```
**真实效果**：使用时：消失敌方场上所有卡牌。
**原文描述**：使敌方战场上的卡牌全部消失。
**结论**：通过

### 131441010 《汲取的威龙》
**PyAST**：
```
card 131441010 "汲取的威龙" (Follower, clan=龙, cost=7, atk=4, life=5, rarity=4):
    keywords: [storm]
    fanfare:
        select self:hand Choose(1) -> $d
        spawn_copy 1 of $d to Deck
        banish $d
        draw 1 -> $drawn
        if has clan 龙($drawn) and prop:BaseCost($drawn) >= 7:
            set_cost $drawn to 0 [dur=ThisTurn]
    last_words:
        restore 3 life to self:leader
        spawn 1 #131441010 to Deck
```
**真实效果**：疾驰。入场曲：选择己方手牌中1张牌，将其复制置入牌库并消失原手牌，抽1张牌，若抽到的牌是基础费用>=7的龙族牌，本回合使其费用变为0。谢幕曲：为己方主战者回复3点生命值，将1张#131441010置入牌库。
**原文描述**：与进化前能力相同。（入场曲 能力除外）
**结论**：通过

### 131441020 《无垠龙神》
**PyAST**：
```
card 131441020 "无垠龙神" (Follower, clan=龙, cost=7, atk=5, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 5 life to self:leader
        banish self:deck<Card> All where prop:BaseCost <= 6
        if ctr:max_pp >= 10:
            counter half_cost on $self = 0
            reduce_cost self:hand<Follower> All where (has clan 龙 and prop:BaseCost >= 7) by 4
```
**真实效果**：守护。入场曲：选择1个敌方随从将其破坏，为己方主战者回复5点生命值，消失己方牌库中所有基础费用<=6的卡牌；如果PP上限>=10，使己方手牌中所有基础费用>=7的龙族随从费用-4。
**原文描述**：守护 / 入场曲 破坏1个敌方的随从。回复自己的主战者5点生命值。使自己牌堆中「原始费用为6以下的卡牌」全部消失。如果自己的能量点最大值为10，则会使自己手牌中「原始费用为7以上的龙族随从卡」全部费用减半（小数点后无条件进位）。
**结论**：错误：PP上限>=10时，PyAST近似为固定费用-4，原文为「费用减半（小数点后无条件进位）」。

### 131441030 《终幕龙骑士》
**PyAST**：
```
card 131441030 "终幕龙骑士" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=4):
    keywords: [rush, bane]
    fanfare:
        select self:hand<Follower> Random(2) where has clan 龙
        reduce_cost $selected by 1
        if overflow:
            grant_keyword storm to $self
```
**真实效果**：突进，必杀。入场曲：随机选择己方手牌中2张龙族随从使其费用-1；如果处于觉醒状态，使自身获得疾驰。
**原文描述**：突进 / 毁灭 / 入场曲 随机使2张自己手牌中的龙族随从卡费用-1。如果觉醒 状态已发动，则会使这个随从获得疾驰 效果。
**结论**：通过

### 131511010 《怨灵使役者》
**PyAST**：
```
card 131511010 "怨灵使役者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 3 #900511020
            grant_keyword bane to self:hand<Card> All where base_card_id==900511020
            set_cost self:hand<Card> All where base_card_id==900511020 to 0
        else:
            add_to_hand 1 #900511020
            grant_keyword bane to self:hand<Card> All where base_card_id==900511020
```
**真实效果**：入场曲 爆能强化6：如果使用本牌时PP>=6，将3张#900511020加入手牌，使己方手牌中所有#900511020获得必杀且费用变为0；否则将1张#900511020加入手牌，使己方手牌中所有#900511020获得必杀。
**原文描述**：入场曲 增加1张怨灵卡牌到手牌中。给予自己手牌中全部的怨灵卡牌毁灭 效果。 / 爆能强化 6； 由原本的1张转变为3张。使自己手牌中全部的怨灵卡牌费用转变为0。
**结论**：通过

### 131511020 《镜面魔兽》
**PyAST**：
```
card 131511020 "镜面魔兽" (Follower, clan=死灵术士, cost=2, atk=3, life=3, rarity=2):
    last_words:
        deal 3 damage to self:leader
        deal 3 damage to self:board<Follower> All
        deal 3 damage to opponent:board<Follower> All
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
            spawn 1 #131511020 to Board [owner=Opponent]
```
**真实效果**：谢幕曲：对己方主战者、己方场上所有随从、敌方场上所有随从各造成3点伤害。入场曲 爆能强化5：如果使用本牌时PP>=5，进化自身，并在敌方场上召唤1个#131511020。
**原文描述**：谢幕曲 给予自己的主战者与自己的随从全体3点伤害。 / 入场曲 爆能强化 5； 使这个随从进化。召唤1个镜面魔兽到敌方的战场上。
**结论**：错误：谢幕曲多出了对敌方场上所有随从造成3点伤害。

### 131511030 《高洁木乃伊·梅瑞安》
**PyAST**：
```
card 131511030 "高洁木乃伊·梅瑞安" (Follower, clan=死灵术士, cost=5, atk=5, life=5, rarity=1):
    crystallize #131511030 (cost=2):
        countdown(3)
        last_words:
            summon 1 #131511030
    on_enter on($self):
        pay shadow(4):
            evolve $self
```
**真实效果**：结晶2：倒数3，谢幕曲：召唤1个#131511030。本体：进场时：消耗4点墓地，进化自身。
**原文描述**：结晶 2； 吟唱 3 / 谢幕曲 召唤1个高洁木乃伊·梅瑞安到战场上。 / ---------- / 进入战场时，唤灵 4； 使这个随从进化。
**结论**：通过

### 131513010 《幽魂宅邸》
**PyAST**：
```
card 131513010 "幽魂宅邸" (Amulet, clan=死灵术士, cost=1, rarity=2):
    countdown(3)
    on_banish on(self:board<Follower> All):
        gain_shadows 1
    turn_end turn=Self:
        add_to_hand 1 #900511020
```
**真实效果**：倒数3。当己方场上随从被消失时，墓地+1。己方回合结束时：将1张#900511020加入手牌。
**原文描述**：吟唱 3 / 当自己的随从消失时，自己的墓场+1。 / 自己的回合结束时，增加1张怨灵卡牌到手牌中。
**结论**：通过

### 131521010 《邪恶揭发者》
**PyAST**：
```
card 131521010 "邪恶揭发者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 中立 and prop:BaseCost <= 2)
    last_words:
        restore 1 life to self:leader
```
**真实效果**：入场曲：从己方牌库中发现1张基础费用<=2的中立随从召唤到场上。谢幕曲：为己方主战者回复1点生命值。
**原文描述**：入场曲 随机将1张「原始费用为2以下的中立随从卡」，由自己的牌堆召唤到战场上。 / 谢幕曲 回复自己的主战者1点生命值。
**结论**：通过

### 131521020 《死者之都支配者》
**PyAST**：
```
card 131521020 "死者之都支配者" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=3):
    accelerate #131521020 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (prop:BaseCost <= 2 and has clan 中立)
            grant_ability to $created:
                last_words:
                    draw 1
    on_enter on(self:board<Follower> other All):
        grant_ability to $trigger:
            last_words:
                draw 1
```
**真实效果**：激奏1：选择己方场上1个随从将其破坏，从本局被破坏的己方墓地随从中发现1张基础费用<=2的中立随从召唤到场上，并给予其「谢幕曲：抽1张牌」。本体：当其他己方随从进场时，给予其「谢幕曲：抽1张牌」。
**原文描述**：激奏 1； 破坏1个自己的随从。发动亡者召还 2（仅限中立随从）。给予该随从「谢幕曲 抽取1张卡牌」效果。 / ---------- / 每当其他随从进入自己的战场时，给予该随从「谢幕曲 抽取1张卡牌」效果。
**结论**：通过

### 131521030 《怨念的唤灵师·琉特》
**PyAST**：
```
card 131521030 "怨念的唤灵师·琉特" (Follower, clan=死灵术士, cost=7, atk=3, life=3, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        evolve $trigger
    fanfare:
        summon 2 #900511020
        pay shadow(6):
            buff $self +3/+3
            grant_keyword ward to $self
            select opponent:board<Follower> Choose(1)
            deal 6 damage to $selected
```
**真实效果**：当己方场上#900511020进场时，使其进化。入场曲：召唤2个#900511020；消耗6点墓地，使自身获得+3/+3和守护，选择1个敌方随从对其造成6点伤害。
**原文描述**：当怨灵进入自己的战场时，使该随从进化。 / 入场曲 召唤2个怨灵到战场上。唤灵 6； 使这个随从获得+3/+3与守护 效果。给予1个敌方的随从6点伤害。
**结论**：通过

### 131531010 《死镰哥布林》
**PyAST**：
```
card 131531010 "死镰哥布林" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=3):
    keywords: [bane]
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare [enhance(7)]:
        summon 1 #900541060
        summon 1 #900541070
        grant_keyword bane to self:board<Follower> All where (base_card_id==900541060 or base_card_id==900541070)
        if ctr:pp_at_play >= 7:
            evolve self:board<Follower> All where (base_card_id==900541060 or base_card_id==900541070)
            evolve $self
```
**真实效果**：必杀。谢幕曲：对敌方主战者造成1点伤害，为己方主战者回复1点生命值。入场曲 爆能强化7：召唤1个#900541060和1个#900541070，使己方场上所有#900541060和#900541070获得必杀；如果使用本牌时PP>=7，使己方场上所有#900541060和#900541070进化，并使自身进化。
**原文描述**：毁灭 / 谢幕曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值。 / 入场曲 召唤1个哥布林王与1个哥布林到战场上。给予上述随从毁灭 与「谢幕曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值」效果。 / 爆能强化 7； 使上述随从与这个随从进化。
**结论**：错误：入场曲漏掉了给予召唤的哥布林王与哥布林「谢幕曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值」效果。

### 131531020 《黑暗舞蹈·奥黛儿》
**PyAST**：
```
card 131531020 "黑暗舞蹈·奥黛儿" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=3):
    crystallize #131531020 (cost=2):
        countdown(2)
        last_words:
            summon 1 #131531020
    fanfare:
        summon 1 #900541080
    last_words:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**：结晶2：倒数2，谢幕曲：召唤1个#131531020。本体：入场曲：召唤1个#900541080。谢幕曲：对所有敌方随从造成2点伤害，对敌方主战者造成2点伤害。
**原文描述**：结晶 2； 吟唱 2 / 谢幕曲 召唤1个黑暗舞蹈·奥黛儿到战场上。 / ---------- / 入场曲 召唤1个纯白舞蹈·奥德蒂到战场上。 / 谢幕曲 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**：通过

### 131534010 《转生的毒苹果》
**PyAST**：
```
card 131534010 "转生的毒苹果" (Spell, clan=死灵术士, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) -> $t
        if has clan 死灵术士($t):
            grant_ability to $t:
                last_words:
                    spawn_copy 1 of $self to Board
        if has clan 中立($t):
            grant_ability to $t:
                last_words:
                    draw 2
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            grant_keyword rush to $t
            grant_keyword bane to $t
```
**真实效果**：使用时：选择己方场上1个随从：若是死灵术士随从，给予其「谢幕曲：召唤1个自身的复制到场上」；若是中立随从，给予其「谢幕曲：抽2张牌」。如果本局被破坏的己方具有谢幕曲的卡牌数>=5，使其获得突进和必杀。
**原文描述**：指定1个自己的随从。如果该随从为唤灵师随从，则会使其获得「谢幕曲 召唤1个同名的随从到战场上」效果。如果为中立随从，则会使其获得「谢幕曲 抽取2张卡牌」效果。 / 如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡牌」为5张以上，则会使所指定的随从获得突进 与毁灭 效果。
**结论**：通过

### 131541010 《卓异巫妖·黑利欧》
**PyAST**：
```
card 131541010 "卓异巫妖·黑利欧" (Follower, clan=死灵术士, cost=4, atk=2, life=1, rarity=4):
    fuse: any:board All
    on_fuse:
        gain_shadows 1
    keywords: [rush, bane]
    last_words:
        reanimate(ctr:fuse_count)
```
**真实效果**：融合（任意场上卡牌）。融合时：墓地+1。本体：突进，必杀。谢幕曲：唤灵（融合次数）。
**原文描述**：当这张卡牌被其他卡牌融合 时，自己的墓场+1。 / ---------- / 突进 / 毁灭 / 谢幕曲 发动亡者召还 X（卓异巫妖·黑利欧除外）。X为「自己在这场对战中融合 的张数」。
**结论**：错误：原文为被其他卡牌融合时墓地+1（而非自身具有融合能力），且谢幕曲亡者召还X应除外自身、X为本局融合张数。

### 131541020 《暗色童话·暗黑爱丽丝》
**PyAST**：
```
card 131541020 "暗色童话·暗黑爱丽丝" (Follower, clan=死灵术士, cost=7, atk=3, life=3, rarity=4):
    crystallize #131541020 (cost=2):
        countdown(3)
        on_enter on(self:board<Card> All where has clan 中立):
            advance_countdown $self by 1
        last_words:
            summon 1 #131541020
    keywords: [cannot_evolve_with_ep, rush]
    on_enter on($self):
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            evolve $self
    last_words:
        add_to_hand 1 #131541020
```
**真实效果**：结晶2：倒数3；当己方场上中立卡牌进场时，使自身倒数减少1；谢幕曲：召唤1个#131541020。本体：无法使用EP进化，突进。进场时：如果本局被破坏的己方具有谢幕曲的卡牌数>=10，使自身进化。谢幕曲：将1张#131541020加入手牌。
**原文描述**：结晶 2； 吟唱 3 / 当中立卡进入自己的战场时，使这个护符减少1回合吟唱。 / 谢幕曲 召唤1个暗色童话·暗黑爱丽丝到战场上。 / ---------- / 无法使用进化点进化。（能力可以使这个随从进化） / 进入战场时，如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡牌」为10张以上，则会使这个随从进化。 / 突进 / 谢幕曲 增加1张暗色童话·暗黑爱丽丝卡牌到手牌中。
**结论**：通过

### 131541030 《蔓延君主·婕贝特》
**PyAST**：
```
card 131541030 "蔓延君主·婕贝特" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    fanfare [enhance(8)]:
        modes Choose(pick=2):
            option 1:
                summon 1 #900541090
            option 2:
                summon 1 #900541100
            option 3:
                summon 1 #900541110
        if ctr:pp_at_play >= 8:
            grant_keyword ward to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            recover_ep 2
```
**真实效果**：入场曲 爆能强化8：抉择（3选2）：召唤1个#900541090 / 召唤1个#900541100 / 召唤1个#900541110。如果使用本牌时PP>=8，使自身获得守护，受到的伤害减为0，回复2点EP。
**原文描述**：·邪恶吞食的甲虫 / ·邪恶割裂的螳螂 / ·邪恶回翔的怪蝶 / 入场曲 使2个抉择 所指定的随从进入战场。 / 爆能强化 8； 使这个随从获得守护 与「使下一次受到的伤害转变为0」效果。回复自己的进化点 2点。
**结论**：通过

### 131611010 《碎恋恶魔》
**PyAST**：
```
card 131611010 "碎恋恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=1, rarity=3):
    on_deck_to_hand zone=Hand on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            buff $self +2/+2
            grant_keyword storm to $self
    keywords: [rush]
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**：当从牌库加入手牌时，如果己方牌库剩余卡牌<=10，公开自身，使自身获得+2/+2和疾驰。本体：突进。入场曲：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽1张牌。
**原文描述**：自己的回合中，当这张卡牌由自己的牌堆抽取到手牌中时，如果抽取完后自己牌堆中的卡牌张数为10以下，则会公开该卡牌，并使其获得+2/+2与疾驰 效果。 / ---------- / 突进 / 入场曲 随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。
**结论**：错误：on_deck_to_hand缺少「自己的回合中」条件限制。

### 131611020 《雷光恶魔》
**PyAST**：
```
card 131611020 "雷光恶魔" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=1):
    turn_end turn=Self:
        deal 6 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
    fanfare:
        summon 2 #131611020
```
**真实效果**：己方回合结束时：对随机1个敌方随从造成6点伤害，对敌方主战者造成2点伤害。入场曲：召唤2个#131611020（雷光恶魔）。
**原文描述**：自己的回合结束时，随机给予1个敌方的随从6点伤害。给予敌方的主战者2点伤害。 / 入场曲 召唤2个雷光恶魔到战场上。
**结论**：通过

### 131611030 《恶梦使徒》
**PyAST**：
```
card 131611030 "恶梦使徒" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        summon 1 #900611010
```
**真实效果**：入场曲：对己方主战者造成1点伤害。谢幕曲：召唤1个#900611010。
**原文描述**：入场曲 给予自己的主战者1点伤害。 / 谢幕曲 召唤1只丛林蝙蝠到战场上。
**结论**：通过

### 131614010 《堕落融合》
**PyAST**：
```
card 131614010 "堕落融合" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        banish self:deck<Card> Random(2)
        deal 2 damage to self:board<Follower> All
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**：使用时：消失己方牌库随机2张牌，对己方场上所有随从造成2点伤害，对敌方场上所有随从造成2点伤害。
**原文描述**：随机使2张自己牌堆中的卡牌消失。 / 给予双方的随从全体2点伤害。
**结论**：通过

### 131621010 《水翼恶魔》
**PyAST**：
```
card 131621010 "水翼恶魔" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=2):
    keywords: [storm]
    strike:
        if count(self:deck<Card> All) <= 20:
            deal 2 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
        draw 1
    fanfare:
        banish self:deck<Card> Random(2)
```
**真实效果**：疾驰。攻击时：如果己方牌库剩余卡牌<=20，对所有敌方随从造成2点伤害；否则对所有敌方随从造成1点伤害；抽1张牌。入场曲：消失己方牌库随机2张牌。
**原文描述**：疾驰 / 攻击时 给予敌方的随从全体1点伤害。如果自己牌堆中的卡牌张数为20以下，则会由原本的1点伤害转变为2点伤害。抽取1张卡牌。 / 入场曲 随机使2张自己牌堆中的卡牌消失。
**结论**：通过

### 131621020 《罪业少女·布拉》
**PyAST**：
```
card 131621020 "罪业少女·布拉" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**：入场曲：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽1张牌。
**原文描述**：·祝圣少女·布拉 / ·堕落少女·布拉 / 如果这张卡牌在手牌中，自己剩余的能量点为2以上，并且自己牌堆中的卡牌张数为10以下，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ---------- / 入场曲 随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。
**结论**：错误：缺少「剩余EP>=2且牌堆<=10时使用时抉择变身为祝圣少女·布拉或堕落少女·布拉」的效果。

### 131624010 《腥红锐爪》
**PyAST**：
```
card 131624010 "腥红锐爪" (Spell, clan=吸血鬼, cost=3, rarity=2):
    on_play:
        summon 2 #900611010
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where has clan 吸血鬼
        if count(self:deck<Card> All) <= 10:
            evolve self:hand<Card> All where has clan 吸血鬼
```
**真实效果**：使用时：召唤2个#900611010，从己方牌库中发现2张不同的吸血鬼随从加入手牌；如果己方牌库剩余卡牌<=10，进化己方手牌中所有吸血鬼卡牌。
**原文描述**：召唤2只丛林蝙蝠到战场上。随机将2种暗夜眷属随从卡各1张，由自己的牌堆抽取到手牌中。随后，如果自己牌堆中的卡牌张数为10以下，则会使其全数进化。
**结论**：通过

### 131631010 《契约管理者》
**PyAST**：
```
card 131631010 "契约管理者" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:deck<Card> All) <= 10:
            buff $self +3/+3
            damage_modifier TakenDelta amount=1 mask=All reduce on self:leader
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**：守护。己方回合结束时：如果己方牌库剩余卡牌<=10，使自身获得+3/+3，使己方主战者受到的伤害-1。入场曲：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽1张牌。
**原文描述**：守护 / 自己的回合结束时，如果自己牌堆中的卡牌张数为10以下，则会获得+3/+3效果。到敌方的回合结束为止，给予自己的主战者「受到的伤害-1」效果。 / 入场曲 随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。
**结论**：错误：给予己方主战者「受到的伤害-1」效果缺少持续时间「到敌方的回合结束为止」。

### 131631020 《沉沦的诱惑·莫斯提马》
**PyAST**：
```
card 131631020 "沉沦的诱惑·莫斯提马" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
        else:
            deal 1 damage to self:leader
            deal 1 damage to self:leader
```
**真实效果**：入场曲：如果处于狂乱状态（self_damage>=7），进化自身；否则对己方主战者造成1点伤害2次。
**原文描述**：入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。此行动将进行2次。如果狂乱 状态已发动，则会使这个随从进化。
**结论**：通过

### 131634010 《鲜血之夜》
**PyAST**：
```
card 131634010 "鲜血之夜" (Spell, clan=吸血鬼, cost=2, rarity=3):
    on_play:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 2
        if ctr:ep@self > ctr:ep@opp:
            restore 1 life to self:leader
            counter pp by 1
```
**真实效果**：使用时：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽2张牌；如果己方EP>敌方EP，为己方主战者回复1点生命值，回复1点PP。
**原文描述**：随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取2张卡牌。 / 如果自己剩余的进化点多于敌方的进化点，则会回复自己的主战者1点生命值。回复自己的能量点 1点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**：通过

### 131641010 《解脱束缚的暗夜眷属》
**PyAST**：
```
card 131641010 "解脱束缚的暗夜眷属" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            buff $self +4/+4
            recover_ep 1
    keywords: [ward]
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**：当从牌库加入手牌时，如果己方牌库剩余卡牌<=10，公开自身，使自身获得+4/+4，回复1点EP。本体：守护。入场曲：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽1张牌。
**原文描述**：自己的回合中，当这张卡牌由自己的牌堆抽取到手牌中时，如果抽取完后自己牌堆中的卡牌张数为10以下，则会公开该卡牌，并使其获得+4/+4效果。回复自己的进化点 1点。 / ---------- / 守护 / 入场曲 随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。
**结论**：错误：on_deck_to_hand缺少「自己的回合中」条件限制。

### 131641020 《酷虐恶魔·米尔兰特》
**PyAST**：
```
card 131641020 "酷虐恶魔·米尔兰特" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    on_banish on($self):
        summon 1 #131641020
    on_deck_to_hand zone=Hand on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            set_cost $self to 2
            buff $self +3/+1
    keywords: [storm, drain]
```
**真实效果**：当自身被消失时：召唤1个#131641020（酷虐恶魔·米尔兰特）。当从牌库加入手牌时，如果己方牌库剩余卡牌<=10，公开自身，使自身费用变为2，使自身获得+3/+1。本体：疾驰，吸血。
**原文描述**：自己的回合中，如果这张卡牌因能力而从牌堆中消失，则会召唤1个酷虐恶魔·米尔兰特到战场上。随后，使该卡牌返回手牌中。 / ---------- / 自己的回合中，当这张卡牌由自己的牌堆抽取到手牌中，或由战场返回手牌中时，如果随后自己牌堆中的卡牌张数为10以下，则会使其费用转变为2，并获得+3/+1效果。（若是由牌堆抽取到手牌中，则将其公开） / ---------- / 疾驰 / 虹吸
**结论**：错误：on_banish缺少「自己的回合中」限制且未随后返回手牌；on_deck_to_hand缺少「自己的回合中」限制。

### 131641030 《血色飨宴·沃普尔吉斯》
**PyAST**：
```
card 131641030 "血色飨宴·沃普尔吉斯" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=4):
    keywords: [ward]
    clash:
        if count(self:deck<Card> All) <= 20:
            grant_keyword bane to $self
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**：守护。交战时：如果己方牌库剩余卡牌<=20，使自身获得必杀。入场曲：消失己方牌库随机2张牌，选择己方手牌中1张牌将其复制置入牌库并消失原手牌，抽1张牌。
**原文描述**：守护 / 交战时 如果自己牌堆中的卡牌张数为20以下，则会获得毁灭 效果。 / 入场曲 随机使2张自己牌堆中的卡牌消失。使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。
**结论**：通过

### 131711010 《暴力治疗师》
**PyAST**：
```
card 131711010 "暴力治疗师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Follower> All where prop:BaseCost >= 5) >= 2:
            buff self:leader +0/+1
            restore 1 life to self:leader
            draw 1
```
**真实效果**：入场曲：如果己方手牌中基础费用>=5的随从>=2，使己方主战者生命上限+1并回复1点生命值，抽1张牌。
**原文描述**：入场曲 如果自己手牌中「原始费用为5以上的随从卡」为2张以上，则会使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。抽取1张卡牌。
**结论**：通过

### 131711020 《矿石晶虎》
**PyAST**：
```
card 131711020 "矿石晶虎" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=2):
    keywords: [rush, ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #131711020
```
**真实效果**：突进，守护。入场曲 爆能强化7：如果使用本牌时PP>=7，召唤2个#131711020（矿石晶虎）。
**原文描述**：突进 / 守护 / 入场曲 爆能强化 7； 召唤2只矿石晶虎到战场上。
**结论**：通过

### 131711030 《浓雾祈祷师》
**PyAST**：
```
card 131711030 "浓雾祈祷师" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=3):
    keywords: [untouchable]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
```
**真实效果**：不可被指定。入场曲：选择其他己方场上1个随从，使其获得不可被指定。
**原文描述**：敌方的能力无法指定此卡牌。 / 入场曲 给予1个自己的其他随从「敌方的能力无法指定此卡牌」效果。
**结论**：通过

### 131713010 《裁决的圣堂》
**PyAST**：
```
card 131713010 "裁决的圣堂" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    fanfare:
        if count(opponent:board<Follower> All) >= 3:
            counter pp by 1
            advance_countdown $self by 1
    last_words:
        destroy opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**：倒数2。入场曲：如果敌方场上随从>=3，回复1点PP，使自身倒数减少1。谢幕曲：随机破坏1个敌方随从，抽1张牌。
**原文描述**：吟唱 2 / 入场曲 如果敌方战场上的随从数为3个以上，则会回复自己的能量点 1点。使这个护符减少1回合吟唱。 / 谢幕曲 随机破坏1个敌方的随从。抽取1张卡牌。
**结论**：通过

### 131721010 《圣域大主教·嘉德丽雅》
**PyAST**：
```
card 131721010 "圣域大主教·嘉德丽雅" (Follower, clan=主教, cost=6, atk=5, life=7, rarity=2):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                counter bless_cnt on $self by 1
                if ctr:bless_cnt >= 3:
                    lose_this_ability
```
**真实效果**：守护。入场曲：选择1个敌方随从将其消失，给予己方主战者能力「己方回合结束时，为己方主战者回复1点生命值；计数bless_cnt+1，若>=3则失去此能力」。
**原文描述**：守护 / 入场曲 使1个敌方的随从消失。给予自己的主战者「自己的回合结束时，回复自己的主战者1点生命值」效果。主战者无法重复迭加此效果，并且此效果会在发动3次后失效。
**结论**：通过

### 131723010 《友爱之翼》
**PyAST**：
```
card 131723010 "友爱之翼" (Amulet, clan=主教, cost=1, rarity=2):
    countdown(1)
    turn_end turn=Self:
        restore 1 life to self:leader
        draw 1
    fanfare:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        if has kind Follower($t) and prop:BaseCost($t) >= 5:
            delay_countdown $self by 1
```
**真实效果**：倒数1。己方回合结束时：为己方主战者回复1点生命值，抽1张牌。入场曲：选择己方手牌中1张牌将其复制置入牌库并消失原手牌；若该牌是基础费用>=5的随从，使自身倒数增加1。
**原文描述**：吟唱 1 / 自己的回合结束时，回复自己的主战者1点生命值。抽取1张卡牌。 / 入场曲 舍弃1张自己的手牌，并增加1张与之同名的卡牌到牌堆中。如果舍弃的卡牌为「原始费用为5以上的随从卡」，则会使这个护符增加1回合吟唱。
**结论**：通过

### 131723020 《对立的双鸟像》
**PyAST**：
```
card 131723020 "对立的双鸟像" (Amulet, clan=主教, cost=5, rarity=3):
    countdown(2)
    fanfare:
        summon 1 #900711540
    last_words:
        summon 1 #900711550
```
**真实效果**：倒数2。入场曲：召唤1个#900711540。谢幕曲：召唤1个#900711550。
**原文描述**：吟唱 2 / 入场曲 召唤1只光辉圣鸟到战场上。 / 谢幕曲 召唤1只暗黑魔鸟到战场上。
**结论**：通过

### 131731010 《灵摆月兔妖》
**PyAST**：
```
card 131731010 "灵摆月兔妖" (Follower, clan=主教, cost=5, atk=4, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        select self:hand<Follower> Choose(1) -> $t
        move $t to Board
        grant_ability to $created:
            turn_end turn=Self:
                bounce $self
```
**真实效果**：突进。入场曲：选择己方手牌中1张随从移至场上，并给予其「己方回合结束时回到手牌」。
**原文描述**：突进 / 入场曲 使1张自己手牌中的随从卡进入战场。给予该卡牌「自己的回合结束时返回手牌中」效果。
**结论**：通过

### 131731020 《疫病女神·赛克美特》
**PyAST**：
```
card 131731020 "疫病女神·赛克美特" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    turn_end turn=Self:
        debuff self:board<Follower> other All -1/-1
        debuff opponent:board<Follower> All -1/-1
        restore 1 life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**：己方回合结束时：使其他己方场上所有随从和所有敌方随从获得-1/-1，为己方主战者回复1点生命值。入场曲：使自身获得潜行直到敌方回合结束。
**原文描述**：自己的回合结束时，给予其他随从全体-1/-1效果。回复自己的主战者1点生命值。 / 入场曲 到敌方的回合结束为止，获得潜行 效果。
**结论**：通过

### 131731030 《纯白舞蹈·奥德蒂》
**PyAST**：
```
card 131731030 "纯白舞蹈·奥德蒂" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    crystallize #131731030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #131731030
    fanfare:
        summon 1 #900541080
    last_words:
        restore 2 life to self:leader
        restore 2 life to self:board<Follower> All
```
**真实效果**：结晶2：倒数2，谢幕曲：召唤1个#131731030。本体：入场曲：召唤1个#900541080。谢幕曲：为己方主战者和己方场上所有随从回复2点生命值。
**原文描述**：（同黑暗舞蹈·奥黛儿对称卡）结晶 2； 吟唱 2 / 谢幕曲 召唤1个纯白舞蹈·奥德蒂到战场上。 / ---------- / 入场曲 召唤1个纯白舞蹈·奥德蒂（注：应为黑暗舞蹈·奥黛儿）到战场上。 / 谢幕曲 回复自己的主战者与自己的随从全体2点生命值。
**结论**：通过

### 131741010 《天命执行者》
**PyAST**：
```
card 131741010 "天命执行者" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=4):
    keywords: [ward]
    on_enter on($self):
        restore 2 life to self:leader
    on_leave on($self):
        banish opponent:board<Follower> Random(1)
    fanfare:
        summon 1 #131741010
```
**真实效果**：守护。进场时：为己方主战者回复2点生命值。离场时：随机消失1个敌方随从。入场曲：召唤1个#131741010（天命执行者）。
**原文描述**：守护 / 进入战场时，回复自己的主战者2点生命值。 / 离开战场时，随机使1个敌方的随从消失。（变身除外） / 入场曲 召唤1个天命执行者到战场上。
**结论**：通过

### 131741020 《神谕裁定者·莱娜》
**PyAST**：
```
card 131741020 "神谕裁定者·莱娜" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=4):
```
**真实效果**：无任何效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 131741030 《不动神盾·布罗蒂雅》
**PyAST**：
```
card 131741030 "不动神盾·布罗蒂雅" (Follower, clan=主教, cost=6, atk=6, life=8, rarity=4):
    keywords: [storm, ward]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            grant_keyword cannot_destroy to $self
            evolve $self
```
**真实效果**：疾驰，守护。光环：自身受到的所有伤害最多为3。入场曲：如果己方EP>敌方EP，使自身获得不可被破坏，并进化自身。
**原文描述**：疾驰 / 守护 / 这个随从受到的伤害如果为4以上，则会转变为3。 / 入场曲 如果自己剩余的进化点多于敌方的进化点，则会获得「无法被能力破坏」效果。使这个随从进化。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**：通过

### 131811010 《疯狂人偶》
**PyAST**：
```
card 131811010 "疯狂人偶" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    keywords: [bane]
    last_words:
        add_to_hand 1 #900811010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #131811010
            grant_keyword rush to self:board<Follower> All where base_card_id==131811010
```
**真实效果**：必杀。谢幕曲：将1张#900811010加入手牌。入场曲 爆能强化6：如果使用本牌时PP>=6，召唤2个#131811010（疯狂人偶），使己方场上所有#131811010获得突进。
**原文描述**：毁灭 / 谢幕曲 增加1张悬丝傀儡卡牌到手牌中。 / 入场曲 爆能强化 6； 召唤2个疯狂人偶到战场上。给予全部自己的疯狂人偶 突进 效果。
**结论**：通过

### 131811020 《拥翼人偶·蜜亚》
**PyAST**：
```
card 131811020 "拥翼人偶·蜜亚" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900811010
        add_to_hand 1 #900811280
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            evolve $self
```
**真实效果**：入场曲：将1张#900811010和1张#900811280加入手牌；如果本局被破坏的己方随从数>=10，使自身进化。
**原文描述**：入场曲 增加1张悬丝傀儡与1张改良型·悬丝傀儡卡牌到手牌中。如果本次对战中自己已被破坏的随从数为10个以上，则会使这个随从进化。
**结论**：通过

### 131813010 《再起的象征》
**PyAST**：
```
card 131813010 "再起的象征" (Amulet, clan=复仇者, cost=1, rarity=3):
    countdown(1)
    fanfare:
        spawn 2 #900811020 to Deck
    last_words:
        draw 1
```
**真实效果**：倒数1。入场曲：将2张#900811020置入牌库。谢幕曲：抽1张牌。
**原文描述**：·机兵召集令 / ·机械的光耀 / 如果这张卡牌在手牌中，自己剩余的能量点为1以上，并且「自己在这场对战中增加到牌堆中的创造物随从卡」为6张以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ---------- / 吟唱 1 / 入场曲 增加2张古老的创造物卡牌到牌堆中。 / 谢幕曲 抽取1张卡牌。
**结论**：错误：缺少「剩余EP>=1且本局增加到牌堆中的创造物随从卡>=6时使用时抉择变身为机兵召集令或机械的光耀」的效果。

### 131814010 《巨岩秘洞》
**PyAST**：
```
card 131814010 "巨岩秘洞" (Spell, clan=复仇者, cost=4, rarity=1):
    on_play:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Board where (has clan 复仇者 and prop:Cost <= 2)
        grant_keyword rush to self:board<Follower> All
```
**真实效果**：使用时：从己方牌库中发现2张不同的、费用<=2的复仇者随从召唤到场上，使己方场上所有随从获得突进。
**原文描述**：随机将2种费用为2以下的超越者随从卡各1张，由自己的牌堆召唤到战场上。 / 给予自己的随从全体突进 效果。
**结论**：通过

### 131821010 《秘药创造者》
**PyAST**：
```
card 131821010 "秘药创造者" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 创造物
```
**真实效果**：入场曲：从己方牌库随机检索1张创造物随从加入手牌。
**原文描述**：入场曲 随机将1张创造物随从卡，由自己的牌堆抽取到手牌中。
**结论**：通过

### 131821020 《天界车手》
**PyAST**：
```
card 131821020 "天界车手" (Follower, clan=复仇者, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        modes Choose(pick=1):
            option 1:
                spawn 2 #900811040 to Deck
            option 2:
                spawn 2 #900811020 to Deck
    last_words:
        draw 1
```
**真实效果**：突进。入场曲：抉择（2选1）：将2张#900811040置入牌库，或将2张#900811020置入牌库。谢幕曲：抽1张牌。
**原文描述**：·解析的创造物 / ·古老的创造物 / 入场曲 将1种抉择 所指定的卡牌增加2张到牌堆中。 / ---------- / 突进 / 谢幕曲 抽取1张卡牌。
**结论**：通过

### 131831010 《处刑枪手》
**PyAST**：
```
card 131831010 "处刑枪手" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
            evolve $self
        else:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
```
**真实效果**：入场曲 爆能强化6：如果使用本牌时PP>=6，重复2次「对随机1个敌方随从造成3点伤害」，抽1张牌，进化自身；否则对随机1个敌方随从造成3点伤害，抽1张牌。
**原文描述**：入场曲 随机给予1个敌方的随从3点伤害。抽取1张卡牌。 / 爆能强化 6； 由原本的1个转变为2个。使这个随从进化。
**结论**：通过

### 131831020 《境界网罗者》
**PyAST**：
```
card 131831020 "境界网罗者" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900844010
            option 2:
                add_to_hand 1 #900844020
```
**真实效果**：入场曲：抉择（2选1）：将1张#900844010或1张#900844020加入手牌。
**原文描述**：·闪光之剑 / ·恒暗之剑 / 入场曲 增加1张抉择 所指定的卡牌到手牌中。
**结论**：通过

### 131834010 《光束的镇压》
**PyAST**：
```
card 131834010 "光束的镇压" (Spell, clan=复仇者, cost=1, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                spawn 2 #900811040 to Deck
            option 2:
                spawn 2 #900811020 to Deck
            option 3:
                spawn 2 #131834010 to Deck
        deal 2 damage to opponent:board<Follower> Random(1)
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) >= 6:
                    deal 2 damage to opponent:leader
                lose_this_ability
```
**真实效果**：使用时：抉择（3选1）：将2张#900811040置入牌库 / 将2张#900811020置入牌库 / 将2张#131834010置入牌库；对随机1个敌方随从造成2点伤害；给予己方主战者能力「己方回合结束时，如果己方牌库中创造物随从>=6，对敌方主战者造成2点伤害，然后失去此能力」。
**原文描述**：·解析的创造物 / ·古老的创造物 / ·光束的镇压 / 将1种抉择 所指定的卡牌增加2张到牌堆中。 / ---------- / 随机给予1个敌方的随从2点伤害。 / 本回合结束时，如果「自己在这场对战中增加到牌堆中的创造物随从卡」为6张以上，则会给予敌方的主战者2点伤害。
**结论**：错误：回合结束条件检查的是当前牌库中的创造物随从数量，原文为「自己在这场对战中增加到牌堆中的创造物随从卡」为6张以上。

### 131841010 《命运圣人·伊奥》
**PyAST**：
```
card 131841010 "命运圣人·伊奥" (Follower, clan=复仇者, cost=5, atk=1, life=1, rarity=4):
    keywords: [bane, ward]
    turn_end turn=Self:
        if prop:Attack($self) >= 5:
            draw 3
            destroy opponent:board<Follower> Random(2)
            recover_ep 1
    fanfare:
        counter X on $self = count(self:board<Follower> other All)
        destroy self:board<Follower> other All
        buff $self +ctr:X/+ctr:X
        counter pp by ctr:X
```
**真实效果**：必杀，守护。己方回合结束时：如果自身攻击力>=5，抽3张牌，随机破坏2个敌方随从，回复1点EP。入场曲：X为其他己方随从数，破坏所有其他己方随从，使自身获得+X/+X，回复X点PP。
**原文描述**：毁灭 / 守护 / 自己的回合结束时，如果这个随从的攻击为5以上，则会抽取3张卡牌。随机破坏2个敌方的随从。回复自己的进化点 1点。 / 入场曲 破坏全部自己的其他随从。获得+X/+X效果。回复自己的能量点 X点。X为「这张卡牌所破坏的随从数」。
**结论**：通过

### 131841020 《电导巨犀》
**PyAST**：
```
card 131841020 "电导巨犀" (Follower, clan=复仇者, cost=7, atk=4, life=2, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        counter X on $self = count(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
        if ctr:X >= 1:
            reduce_cost $self by ctr:X
            reveal $self
    on_destroy turn=Self on(self:board<Card> All where has trait 创造物):
        reduce_cost $self by 1
    keywords: [rush]
    fanfare:
        spawn 3 #900844030 to Deck
```
**真实效果**：当从牌库加入手牌时：X为本局被破坏的己方创造物卡牌数，若X>=1，使自身费用-X并公开自身。己方回合中每当己方场上创造物被破坏时，自身费用-1。本体：突进。入场曲：将3张#900844030置入牌库。
**原文描述**：自己的回合中，当这张卡牌由自己的牌堆抽取到手牌中时，如果X为1以上，则会使这张卡牌的费用-X，并公开此卡牌。X为「本次对战中自己已被破坏的创造物卡张数」。 / 当自己的创造物卡被破坏时，使自己手牌中的这张卡牌费用-1。 / ---------- / 突进 / 入场曲 增加3张创造物巨犀卡牌到牌堆中。
**结论**：错误：on_deck_to_hand缺少「自己的回合中」限制；on_destroy多了「自己的回合中」限制。

### 131841030 《天咆剑·戴恩》
**PyAST**：
```
card 131841030 "天咆剑·戴恩" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    accelerate #131841030 (cost=1):
        on_play:
            counter X on $self = count(self:board<Follower> All where has trait 创造物)
            destroy self:board<Follower> All where has trait 创造物
            if ctr:X >= 2:
                destroy opponent:board<Follower> Random(2)
    keywords: [ward]
    fanfare:
        if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) >= 20:
            deal 10 damage to opponent:board<Follower> All
            deal 10 damage to opponent:leader
        else:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
```
**真实效果**：激奏1：X为己方场上创造物随从数，破坏己方场上所有创造物随从，若X>=2则随机破坏2个敌方随从。本体：守护。入场曲：如果己方牌库中创造物随从>=20，对所有敌方随从和敌方主战者造成10点伤害；否则造成5点伤害。
**原文描述**：激奏 1； 破坏全部自己的创造物随从。如果这张卡牌所破坏的随从为2个以上，则会随机破坏2个敌方的随从。 / ---------- / 守护 / 入场曲 给予敌方的主战者与敌方的随从全体5点伤害。如果「自己在这场对战中增加到牌堆中的创造物随从卡」为20张以上，则会由原本的5点伤害转变为10点伤害。
**结论**：错误：入场曲条件检查的是当前牌库中的创造物随从数量，原文为「自己在这场对战中增加到牌堆中的创造物随从卡」为20张以上。

### 720541010 《暗色童话·暗黑爱丽丝》
**PyAST**：
```
card 720541010 "暗色童话·暗黑爱丽丝" (Follower, clan=死灵术士, cost=7, atk=3, life=3, rarity=4):
    crystallize #720541010 (cost=2):
        countdown(3)
        on_enter on(self:board<Card> All where has clan 中立):
            advance_countdown $self by 1
        last_words:
            summon 1 #720541010
    keywords: [cannot_evolve_with_ep, rush]
    on_enter on($self):
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            evolve $self
    last_words:
        add_to_hand 1 #720541010
```
**真实效果**：同131541020（异画版）。
**原文描述**：结晶 2； 吟唱 3 / 当中立卡进入自己的战场时，使这个护符减少1回合吟唱。 / 谢幕曲 召唤1个暗色童话·暗黑爱丽丝到战场上。 / ---------- / 无法使用进化点进化。（能力可以使这个随从进化） / 进入战场时，如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡牌」为10张以上，则会使这个随从进化。 / 突进 / 谢幕曲 增加1张暗色童话·暗黑爱丽丝卡牌到手牌中。
**结论**：通过

### 720821010 《暗影巫女·叶涅司》
**PyAST**：
```
card 720821010 "暗影巫女·叶涅司" (Follower, clan=复仇者, cost=1, atk=0, life=2, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(1) where has fuse
        else:
            tutor self:deck<Follower> Random(1) where has crystallize
```
**真实效果**：入场曲：如果己方牌库剩余卡牌数为偶数，从己方牌库随机检索1张具有融合的卡牌加入手牌；否则从己方牌库随机检索1张具有结晶的随从加入手牌。
**原文描述**：入场曲 如果共鸣 状态已发动，则会随机将1张「有融合 效果的卡牌」，由自己的牌堆抽取到手牌中。如果共鸣 状态未发动，则会随机将1张「有结晶 效果的随从卡」，由自己的牌堆抽取到手牌中。
**结论**：通过

### 721341010 《沉溺的罪人·赛菲》
**PyAST**：
```
card 721341010 "沉溺的罪人·赛菲" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fuse: any:board All where has kind Follower
    on_fuse:
        if ctr:fuse_count >= 2 and ctr:pp >= 2:
            counter pp by -2
            summon 1 #127311010
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where base_card_id==127311010)
        summon 1 #127311010
        if ctr:X >= 5:
            grant_keyword storm to self:board<Follower> All where base_card_id==127311010
```
**真实效果**：融合（随从）。融合时：如果本卡融合次数>=2且PP>=2，消耗2点PP召唤1个#127311010。本体：入场曲：X为本局进入己方墓地的#127311010数，召唤1个#127311010，若X>=5，使己方场上所有#127311010获得疾驰。
**原文描述**：融合 ； 随从卡 / 与这张卡牌进行融合 时，如果一次的张数为2张以上，且自己剩余的能量点为2以上，则会消费自己的能量点 2点，并召唤1个沉迷的实验体到战场上。如果融合 的对象为八狱随从卡，则会由原本的费用2点转变为费用1点。 / ---------- / 入场曲 召唤1个沉迷的实验体到战场上。如果X为5以上，则会给予全部自己的沉迷的实验体 疾驰 效果。X为「本次对战中自己已进入战场的沉迷的实验体数（不包含因此能力进入战场的随从）」。
**结论**：错误：缺少「融合对象为八狱随从卡时消费PP由2点变为1点」的效果。

### 721441010 《金色威信·璐米欧儿》
**PyAST**：
```
card 721441010 "金色威信·璐米欧儿" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=4):
    on_discard on(self:leader):
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    fanfare:
        counter pp by 3
        if ctr:discard_this_turn >= 4:
            select self:hand Choose(2)
            discard $selected
            draw 3
```
**真实效果**：己方弃牌时：对所有敌方随从造成2点伤害，对敌方主战者造成2点伤害。入场曲：回复3点PP；如果本回合己方弃牌数>=4，选择己方手牌中2张牌舍弃，抽3张牌。
**原文描述**：自己的回合中，每当自己舍弃手牌时，给予敌方的主战者与敌方的随从全体X点伤害。X为「舍弃的张数的2倍」。 / 入场曲 回复自己的能量点 3点。这场对战中，如果自己的「舍弃自己的手牌」能力发动的次数为4次以上，则会舍弃2张自己的手牌。抽取3张卡牌。
**结论**：错误：on_discard缺少「自己的回合中」限制；入场曲条件检查的是本回合弃牌数>=4，原文为本局发动「舍弃自己的手牌」能力次数>=4。

### 721741010 《华丽淑女·耶伦毕拉》
**PyAST**：
```
card 721741010 "华丽淑女·耶伦毕拉" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=4):
    keywords: [ward]
    turn_end turn=Self:
        restore 1 life to self:leader
```
**真实效果**：守护。己方回合结束时：为己方主战者回复1点生命值。
**原文描述**：守护 / 自己的回合结束时，回复自己的主战者1点生命值。
**结论**：通过

### 127311010 《沉迷的实验体》
**PyAST**：
```
card 127311010 "沉迷的实验体" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    last_words:
        draw 1
```
**真实效果**：谢幕曲：抽1张牌。
**原文描述**：谢幕曲 抽取1张卡牌。
**结论**：通过

### 900011210 《天使之泉》
**PyAST**：
```
card 900011210 "天使之泉" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 2 life to self:leader
        draw 1
```
**真实效果**：使用时：为己方主战者回复2点生命值，抽1张牌。
**原文描述**：回复自己的主战者2点生命值。抽取1张卡牌。
**结论**：通过

### 900041500 《中立随从》
**PyAST**：
```
card 900041500 "中立随从" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900041510 《博爱水露》
**PyAST**：
```
card 900041510 "博爱水露" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```
**真实效果**：使用时：为己方主战者回复3点生命值。
**原文描述**：回复自己的主战者3点生命值。
**结论**：通过

### 900041520 《流淌的慈悲》
**PyAST**：
```
card 900041520 "流淌的慈悲" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**：使用时：抽2张牌。
**原文描述**：抽取2张卡牌。
**结论**：通过

### 900041530 《晴空天照》
**PyAST**：
```
card 900041530 "晴空天照" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900041540 《荒天月读》
**PyAST**：
```
card 900041540 "荒天月读" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900111010 《妖精》
**PyAST**：
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900111020 《妖精萤火》
**PyAST**：
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**：使用时：将1张#900111010加入手牌。
**原文描述**：增加1张妖精卡牌到手牌中。
**结论**：通过

### 900141310 《强袭胡蜂》
**PyAST**：
```
card 900141310 "强袭胡蜂" (Follower, clan=精灵 cost=4, atk=3, life=3, rarity=1, token):
    keywords: [storm, bane]
```
**真实效果**：疾驰，必杀。
**原文描述**：疾驰 / 毁灭
**结论**：通过

### 900141320 《危险的猛毒针》
**PyAST**：
```
card 900141320 "危险的猛毒针" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**：使用时：选择1个敌方随从将其破坏。
**原文描述**：破坏1个敌方的随从。
**结论**：通过

### 900211070 《黄金首饰》
**PyAST**：
```
card 900211070 "黄金首饰" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        restore 2 life to self:leader
```
**真实效果**：使用时：为己方主战者回复2点生命值。
**原文描述**：回复自己的主战者2点生命值。
**结论**：通过

### 900211120 《恶浪海贼》
**PyAST**：
```
card 900211120 "恶浪海贼" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [海盗]
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900211150 《维京战士》
**PyAST**：
```
card 900211150 "维京战士" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900211350 《加农炮水手》
**PyAST**：
```
card 900211350 "加农炮水手" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900211360 《巡洋突击兵》
**PyAST**：
```
card 900211360 "巡洋突击兵" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [rush]
```
**真实效果**：突进。
**原文描述**：突进
**结论**：通过

### 900211460 《航海家》
**PyAST**：
```
card 900211460 "航海家" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900214020 《特命搜查》
**PyAST**：
```
card 900214020 "特命搜查" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
```
**真实效果**：使用时：选择1个敌方随从将其破坏，抽1张牌。
**原文描述**：破坏1个敌方的随从。抽取1张卡牌。
**结论**：通过

### 900311120 《大地之魔片》
**PyAST**：
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**：无效果（土之印护符）。
**原文描述**：（土之印护符）
**结论**：通过

### 900341010 《暗黑奇美拉》
**PyAST**：
```
card 900341010 "暗黑奇美拉" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900341030 《泥尘巨像》
**PyAST**：
```
card 900341030 "泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900341220 《马纳历亚防御阵》
**PyAST**：
```
card 900341220 "马纳历亚防御阵" (Spell, clan=巫师 cost=3, rarity=1, token):
    traits: [马纳历亚]
    on_play:
        grant_keyword ward to self:board<Follower> All
        restore 3 life to self:leader
```
**真实效果**：使用时：使己方场上所有随从获得守护，为己方主战者回复3点生命值。
**原文描述**：给予自己的随从全体守护 效果。回复自己的主战者3点生命值。
**结论**：通过

### 900341550 《马纳历亚使魔·尼克》
**PyAST**：
```
card 900341550 "马纳历亚使魔·尼克" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
    traits: [马纳历亚]
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900341560 《马纳历亚纯白龙》
**PyAST**：
```
card 900341560 "马纳历亚纯白龙" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    traits: [马纳历亚]
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900341570 《马纳历亚漆黑龙》
**PyAST**：
```
card 900341570 "马纳历亚漆黑龙" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    traits: [马纳历亚]
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900341580 《炽烈的言灵之术》
**PyAST**：
```
card 900341580 "炽烈的言灵之术" (Spell, clan=巫师 cost=3, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**：使用时：对所有敌方随从造成3点伤害。
**原文描述**：给予敌方的随从全体3点伤害。
**结论**：通过

### 900411040 《虎鲸》
**PyAST**：
```
card 900411040 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [rush]
```
**真实效果**：突进。
**原文描述**：突进
**结论**：通过

### 900441340 《深渊炎龙》
**PyAST**：
```
card 900441340 "深渊炎龙" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900441500 《冥炎龙》
**PyAST**：
```
card 900441500 "冥炎龙" (Follower, clan=龙 cost=7, atk=7, life=7, rarity=1, token):
    keywords: [storm, bane]
```
**真实效果**：疾驰，必杀。
**原文描述**：疾驰 / 毁灭
**结论**：通过

### 900444020 《猛爪摧残》
**PyAST**：
```
card 900444020 "猛爪摧残" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**：使用时：选择1个敌方随从，对其造成4点伤害。
**原文描述**：给予1个敌方的随从4点伤害。
**结论**：通过

### 900444030 《狂风驱逐》
**PyAST**：
```
card 900444030 "狂风驱逐" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**：使用时：对所有敌方随从造成2点伤害。
**原文描述**：给予敌方的随从全体2点伤害。
**结论**：通过

### 900511020 《怨灵》
**PyAST**：
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900541060 《哥布林王》
**PyAST**：
```
card 900541060 "哥布林王" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900541070 《哥布林》
**PyAST**：
```
card 900541070 "哥布林" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900541080 《黑暗舞蹈·奥黛儿》
**PyAST**：
```
card 900541080 "黑暗舞蹈·奥黛儿" (Follower, clan=死灵术士 cost=5, atk=4, life=4, rarity=1, token):
    keywords: [bane]
```
**真实效果**：必杀。
**原文描述**：毁灭
**结论**：通过

### 900541090 《邪恶吞食的甲虫》
**PyAST**：
```
card 900541090 "邪恶吞食的甲虫" (Follower, clan=死灵术士 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**：守护。
**原文描述**：守护
**结论**：通过

### 900541100 《邪恶割裂的螳螂》
**PyAST**：
```
card 900541100 "邪恶割裂的螳螂" (Follower, clan=死灵术士 cost=4, atk=4, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**：突进。
**原文描述**：突进
**结论**：通过

### 900541110 《邪恶回翔的怪蝶》
**PyAST**：
```
card 900541110 "邪恶回翔的怪蝶" (Follower, clan=死灵术士 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900611010 《丛林蝙蝠》
**PyAST**：
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900611170 《暗黑恶魔》
**PyAST**：
```
card 900611170 "暗黑恶魔" (Follower, clan=吸血鬼 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900711540 《光辉圣鸟》
**PyAST**：
```
card 900711540 "光辉圣鸟" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**：疾驰。
**原文描述**：疾驰
**结论**：通过

### 900711550 《暗黑魔鸟》
**PyAST**：
```
card 900711550 "暗黑魔鸟" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [bane, ward]
```
**真实效果**：必杀，守护。
**原文描述**：毁灭 / 守护
**结论**：通过

### 900811010 《悬丝傀儡》
**PyAST**：
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900811020 《古老的创造物》
**PyAST**：
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**：无效果（创造物白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900811040 《解析的创造物》
**PyAST**：
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**：无效果（创造物白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900811280 《改良型·悬丝傀儡》
**PyAST**：
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**：无效果（白板）。
**原文描述**：（无效果描述）
**结论**：通过

### 900844010 《闪光之剑》
**PyAST**：
```
card 900844010 "闪光之剑" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**：使用时：选择1个敌方随从将其破坏。
**原文描述**：破坏1个敌方的随从。
**结论**：通过

### 900844020 《恒暗之剑》
**PyAST**：
```
card 900844020 "恒暗之剑" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**：使用时：对所有敌方随从造成3点伤害。
**原文描述**：给予敌方的随从全体3点伤害。
**结论**：通过

### 900844030 《创造物巨犀》
**PyAST**：
```
card 900844030 "创造物巨犀" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    traits: [创造物]
    keywords: [rush]
```
**真实效果**：突进。
**原文描述**：突进
**结论**：通过
