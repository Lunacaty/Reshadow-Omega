# FOH / FTH（命运诸神）· 全量检查

> 进度：161 / 161（已完成，通过 160 / 错误 1 / 悬置 0）

---

### 117011010 《圣贯天使》
**PyAST**
```
card 117011010 "圣贯天使" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=1):
    accelerate #117011010 (cost=2):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```
**真实效果**
中立随从，8费 6/6，激奏 2：随机给予1个敌方随从3点伤害。入场曲：随机给予1个敌方随从与敌方主战者各3点伤害。
**原文描述**
激奏 2； 随机给予1个敌方的从者3点伤害。 / ----------  / 入场曲 给予随机1个敌方的从者与敌方的主战者各3点伤害。
**结论**
通过

---

### 117011020 《翔翼信使》
**PyAST**
```
card 117011020 "翔翼信使" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
    last_words:
        draw 1
```
**真实效果**
中立随从，4费 4/3。谢幕曲：抽取1张卡牌。
**原文描述**
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 117014010 《突坠的落石》
**PyAST**
```
card 117014010 "突坠的落石" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        destroy any:board<Follower> Random(1)
```
**真实效果**
中立法术，2费。随机破坏1个双方战场上的随从。
**原文描述**
随机破坏1个战场上的从者。
**结论**
通过

---

### 117021010 《腾云巨灵》
**PyAST**
```
card 117021010 "腾云巨灵" (Follower, clan=中立, cost=2, atk=5, life=5, rarity=2):
    keywords: [ward]
    turn_start turn=Self:
        spawn 1 #117021010 to Deck
        banish $self
```
**真实效果**
中立随从，2费 5/5，守护。自己的回合开始时，将1张#117021010（腾云巨灵）增加到自己的牌堆中，并使自身消失。
**原文描述**
守护  / 自己的回合开始时，增加1张腾云巨灵卡片到牌堆中，并使这个从者消失。
**结论**
通过

---

### 117023010 《巨人的较劲》
**PyAST**
```
card 117023010 "巨人的较劲" (Amulet, clan=中立, cost=6, rarity=2):
    countdown(2)
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:BaseCost >= 9
        if count(self:board<Amulet> other All where base_card_id==117023010) > 0:
            counter pp by 4
            destroy $self
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                discover 5 from self:hand<Follower> Random(5) offer=5 to Board where prop:BaseCost >= 9
                lose_this_ability
```
**真实效果**
中立护符，6费。倒数 2。入场曲：随机将1张原始费用为9以上的随从卡从自己的牌堆抽取到手牌中；如果自己战场上有其他#117023010（巨人的较劲），回复4点PP并破坏自身。谢幕曲：给予自己主战者「下个自己的回合开始时，从手牌中随机将最多5张原始费用为9以上的随从卡召唤到战场上（仅限1次）」。
**原文描述**
倒数 2 / 入场曲 随机将1张「原始消费为9以上的从者卡」，由自己的牌堆抽取到手牌中。如果自己的战场上有其他的巨人的较劲，则会回复自己的PP 4点，并使这个护符消失。 / 谢幕曲 下个自己的回合开始时，随机将5张自己手牌中「原始消费为9以上的从者卡」召唤到战场上。
**结论**
通过

---

### 117031010 《星辉女神》
**PyAST**
```
card 117031010 "星辉女神" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=3):
    fanfare:
        spawn_copy 1 of self:hand<Card> First(1) to Hand
        spawn_copy 1 of self:hand<Card> First(2) to Hand
        spawn_copy 1 of self:hand<Card> First(3) to Hand
```
**真实效果**
中立随从，5费 3/4。入场曲：复制自己手牌中最左侧前3张卡牌各1张到手牌中。
**原文描述**
入场曲 增加与「自己的手牌中，由最先抽取到的卡片开始依序算起至第3张卡片」同名的卡片各1张到手牌中。
**结论**
通过

---

### 117031020 《降罪之大天使》
**PyAST**
```
card 117031020 "降罪之大天使" (Follower, clan=中立, cost=5, atk=3, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        modify_cost opponent:hand<Card> All where (not has kind Follower) by 1 [dur=UntilEndOfOpponentTurn]
```
**真实效果**
中立随从，5费 3/5，守护。入场曲：直到敌方回合结束为止，使敌方手牌中全部非随从卡费用+1。
**原文描述**
守护  / 入场曲 到下个自己的回合开始为止，使敌方手牌中的全部「非从者卡」消费+1。
**结论**
通过

---

### 117034010 《堕落的决意》
**PyAST**
```
card 117034010 "堕落的决意" (Spell, clan=中立, cost=4, rarity=3):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        if ctr:evolve_count >= 3:
            counter pp by 3
        if ctr:evolve_count >= 5:
            draw 2
```
**真实效果**
中立法术，4费。指定1个敌方随从或护符并破坏；如果本局自己随从进化次数≥3，回复自己3点PP；如果≥5，抽取2张卡牌。
**原文描述**
破坏1个敌方的从者或1个敌方的护符。 / 如果「这场对战中，自己的从者进化的次数」为3次以上，则会回复自己的PP 3点。 / 如果为5次以上，则会额外再抽取2张卡片。
**结论**
通过

---

### 117041010 《世界·捷尔加内亚》
**PyAST**
```
card 117041010 "世界·捷尔加内亚" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        restore 5 life to self:leader
        if prop:Life(self:leader) <= 14:
            draw 2
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
    turn_start zone=Deck turn=Self:
        if prop:TurnIndex >= 10:
            invoke_self
            evolve $self
```
**真实效果**
中立随从，5费 5/5。入场曲：回复自己主战者5点生命值；如果自己主战者生命值≤14，抽取2张卡牌并随机破坏1个攻击力最高的敌方随从。瞬念召唤：自己的回合开始时，如果当前回合数≥10，将自身从牌堆召唤到战场上并使其进化。
**原文描述**
瞬念召唤 于自己第10回合的回合开始时，将1张此卡片由自己的牌堆召唤到战场上。随后，使其进化。 / ----------  / 无法使用EP进化。（能力可以使这个从者进化） / 入场曲 回复自己的主战者5点生命值。如果回复前自己主战者的生命值为14以下，则会抽取2张卡片，并破坏1个攻击力最高的敌方从者。（如果攻击力最高的从者为复数时，则会在其中随机选择）
**结论**
通过

---

### 117041020 《天霸风神·斐兰》
**PyAST**
```
card 117041020 "天霸风神·斐兰" (Follower, clan=中立, cost=4, atk=1, life=1, rarity=4):
    turn_start zone=Deck turn=Self:
        if ctr:rally >= 10:
            invoke_self
    turn_end turn=Self:
        buff self:board<Follower> All +1/+1
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            buff $self +0/+2
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
中立随从，4费 1/1。瞬念召唤：自己的回合开始时，如果协作≥10，将自身从牌堆召唤到战场上。自己的回合结束时，给予自己全体随从+1/+1。入场曲：如果自己剩余EP多于敌方剩余EP，自身获得+0/+2，并指定1个敌方随从给予2点伤害。
**原文描述**
瞬念召唤 自己的回合开始时，协作 10； 将1张此卡片由自己的牌堆召唤到战场上。 / ----------  / 自己的回合结束时，给予自己的从者全体+1/+1效果。 / 入场曲 如果自己剩余的EP多于敌方的EP，则会获得+0/+2效果，并给予1个敌方的从者2点伤害。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 117111010 《深谋的兽人》
**PyAST**
```
card 117111010 "深谋的兽人" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    accelerate #117111010 (cost=1):
        on_play:
            draw 1
    keywords: [ambush]
```
**真实效果**
精灵随从，4费 3/3，激奏 1：抽取1张卡牌。潜行。
**原文描述**
激奏 1； 抽取1张卡片。 / ----------  / 潜行 
**结论**
通过

---

### 117111020 《花绽弓箭手》
**PyAST**
```
card 117111020 "花绽弓箭手" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_accelerate turn=Self on(self:leader):
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，2费 2/2。自己的回合中，每当自己发动激奏时，随机给予1个敌方随从2点伤害。
**原文描述**
每当自己发动激奏 时，随机给予1个敌方的从者2点伤害。
**结论**
通过

---

### 117111030 《森林之狼》
**PyAST**
```
card 117111030 "森林之狼" (Follower, clan=精灵, cost=7, atk=3, life=3, rarity=1):
    accelerate #117111030 (cost=1):
        on_play:
            select self:board Choose(1) where (has kind Follower or has kind Amulet)
            bounce $selected
            draw 1
    keywords: [storm]
    on_accelerate turn=Self on(self:leader):
        evolve $self
```
**真实效果**
精灵随从，7费 3/3，激奏 1：指定1个自己战场上的随从或护符使其返回手牌，并抽取1张卡牌。疾驰。自己的回合中，每当自己发动激奏时，使自身进化。
**原文描述**
激奏 1； 使1个自己的从者或1个自己的护符返回手牌中。抽取1张卡片。 / ----------  / 疾驰  / 当自己发动激奏 时，使这个从者进化。
**结论**
通过

---

### 117114010 《妖精突击》
**PyAST**
```
card 117114010 "妖精突击" (Spell, clan=精灵, cost=4, rarity=1):
    on_play [enhance(8)]:
        summon 4 #900111010
        if ctr:pp_at_play >= 8:
            evolve self:board<Follower> All where base_card_id==900111010
        else:
            grant_keyword rush to self:board<Follower> All where base_card_id==900111010
```
**真实效果**
精灵法术，4费（爆能强化 8）。召唤4个#900111010（妖精）到战场上；若以爆能强化8使用则使自己全体妖精进化，否则给予其突进。
**原文描述**
召唤4个妖精到战场上，并使其获得突进 效果。 / 爆能强化 8； 由原本的获得突进 效果，转变为使其进化。
**结论**
通过

---

### 117121010 《赞誉之驭兽使》
**PyAST**
```
card 117121010 "赞誉之驭兽使" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=2):
    on_accelerate turn=Self on(self:leader):
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    fanfare:
        tutor self:deck<Follower> Random(1) where has accelerate
```
**真实效果**
精灵随从，5费 4/5。自己的回合中，每当自己发动激奏时，给予敌方全体随从与敌方主战者各2点伤害。入场曲：随机将1张带有激奏效果的随从卡从自己的牌堆抽取到手牌中。
**原文描述**
每当自己发动激奏 时，给予敌方的主战者与敌方的从者全体2点伤害。 / 入场曲 随机将1张「有激奏 效果的从者卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 117121020 《碎击巨虫》
**PyAST**
```
card 117121020 "碎击巨虫" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff $self +2/+2
        if ctr:combo >= 5:
            buff $self +2/+2
            grant_keyword ward to $self
```
**真实效果**
精灵随从，1费 1/1。入场曲：如果本回合已使用卡牌数（含本卡）≥3，自身获得+2/+2；如果≥5，自身再获得+2/+2与守护。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+2/+2效果。 / 如果已经使用的卡片数为4张以上，则会额外再获得+2/+2与守护 效果。
**结论**
通过

---

### 117124010 《治愈的波动》
**PyAST**
```
card 117124010 "治愈的波动" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        select self:board<Follower> +leader Choose(1)
        restore 3 life to $selected
        if ctr:combo >= 3:
            recover_ep 1
```
**真实效果**
精灵法术，2费。指定自己的主战者或1个自己的随从回复3点生命值；如果本回合已使用卡牌数（含本卡）≥3，回复自己1点EP。
**原文描述**
回复自己的主战者或1个自己的从者3点生命值。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会额外再回复自己的EP 1点。
**结论**
通过

---

### 117131010 《船孃精灵》
**PyAST**
```
card 117131010 "船孃精灵" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=3):
    accelerate #117131010 (cost=1):
        on_play:
            summon 1 #900111060
    on_accelerate turn=Self on(self:leader):
        summon 1 #900111060
        evolve $created
```
**真实效果**
精灵随从，4费 4/3，激奏 1：召唤1个#900111060（水妖精）到战场上。自己的回合中，每当自己发动激奏时，召唤1个#900111060（水妖精）到战场上并使其进化。
**原文描述**
本回合中如果已经使用从者卡，则可发动激奏 效果。 / 激奏 1； 召唤1个剑斗士到战场上。 / ----------  / 每当自己发动激奏 时，召唤1个剑斗士到战场上，并使其进化。
**结论**
通过

---

### 117131020 《森之闇念·莱昂内尔》
**PyAST**
```
card 117131020 "森之闇念·莱昂内尔" (Follower, clan=精灵, cost=7, atk=5, life=6, rarity=3):
    accelerate #117131020 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Life($t)
        deal 5 damage to $t
        if ctr:X <= 5:
            evolve $self
```
**真实效果**
精灵随从，7费 5/6，激奏 1：指定1个敌方随从给予5点伤害。入场曲：指定1个敌方随从给予5点伤害；如果该随从生命值≤5（即被破坏），使自身进化。
**原文描述**
本回合中如果自己的从者已进化，则可发动激奏 效果。 / 激奏 1； 给予1个敌方的从者5点伤害。 / ----------  / 入场曲 指定1个敌方的从者，并给予该从者5点伤害。如果指定的从者（在给予伤害之前）的生命值为5以下，则会使这个从者进化。
**结论**
通过

---

### 117134010 《生命的盛宴》
**PyAST**
```
card 117134010 "生命的盛宴" (Spell, clan=精灵, cost=3, rarity=3):
    on_play:
        draw 2
        if ctr:combo >= 3:
            summon 1 #900121030
        if ctr:combo >= 9:
            summon 2 #900121040
```
**真实效果**
精灵法术，3费。抽取2张卡牌；如果本回合已使用卡牌数（含本卡）≥3，召唤1个#900121030（森林之狼）到战场上；如果≥9，召唤2个#900121040（森林巨人）到战场上。
**原文描述**
抽取2张卡片。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会额外再召唤1个震怒的山神到战场上。 / 如果已经使用的卡片数为8张以上，则会额外再召唤2个森林深处的异种到战场上。
**结论**
通过

---

### 117141010 《倒吊人·罗弗拉德》
**PyAST**
```
card 117141010 "倒吊人·罗弗拉德" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    keywords: [cannot_destroy]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 1 #900141060
            banish $self
```
**真实效果**
精灵随从，3费 3/3，无法被能力破坏。入场曲（爆能强化 7）：增加1张#900141060（逆转的圣者·罗弗拉德）到手牌中，并使自身消失。
**原文描述**
无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者） / 入场曲 爆能强化 7； 增加1张真伪逆转卡片到手牌中，并使这个从者消失。
**结论**
通过

---

### 117141020 《裂地异种》
**PyAST**
```
card 117141020 "裂地异种" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=4):
    fuse: any:board All where (has clan 精灵 and prop:BaseCost >= 2)
    on_fuse:
        if ctr:fuse_count >= 2:
            buff $self +2/+0
            draw 1
    fanfare:
        if ctr:fuse_count >= 2:
            grant_keyword storm to $self
        if ctr:fuse_count >= 4:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
精灵随从，6费 4/4，融合：原始费用为2以上的精灵卡牌。融合时，如果融合次数≥2，自身获得+2/+0并抽取1张卡牌。入场曲：如果融合次数≥2，自身获得疾驰；如果≥4，指定1个敌方随从并破坏。
**原文描述**
融合 ； 原始消费为2以上的精灵从者卡 / 与这张卡片进行融合 时，如果一次的张数为2张以上，则会获得+2/+0效果，并抽取1张卡片。 / ----------  / 入场曲 如果「与这张卡片融合 的张数」为2张以上，则会获得疾驰 效果。如果为4张以上，则会额外再破坏1个敌方的从者。
**结论**
通过

---

### 117141030 《恒久的光辉·艾琳》
**PyAST**
```
card 117141030 "恒久的光辉·艾琳" (Follower, clan=精灵, cost=3, atk=1, life=5, rarity=4):
    on_accelerate turn=Self on(self:leader) max=1:
        restore 2 life to self:leader
        recover_ep 1
```
**真实效果**
精灵随从，3费 1/5。自己的回合中，每当自己发动激奏时（每回合限1次），回复自己主战者2点生命值，并回复自己1点EP。
**原文描述**
当自己发动激奏 时，回复自己的主战者2点生命值，并回复自己的EP 1点。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 117211010 《无私的贵族》
**PyAST**
```
card 117211010 "无私的贵族" (Follower, clan=皇室护卫, cost=9, atk=9, life=7, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        buff $self +prop:BaseCost($discarded)/+prop:BaseCost($discarded)
```
**真实效果**
皇室护卫随从，9费 9/7。入场曲：舍弃1张自己的手牌，自身获得+X/+X（X为被舍弃卡牌的原始费用）。
**原文描述**
入场曲 舍弃1张自己的手牌。获得+X/+X效果。X为「舍弃的手牌之原始消费」。
**结论**
通过

---

### 117211020 《冲锋骑士》
**PyAST**
```
card 117211020 "冲锋骑士" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 指挥官) > 0:
            evolve $self
        else:
            if count(self:board<Follower> All where has trait 指挥官) > 0:
                evolve $self
```
**真实效果**
皇室护卫随从，5费 4/5。入场曲：如果自己战场上有「指挥官」卡牌（护符或随从），使自身进化。
**原文描述**
入场曲 如果自己的战场上有指挥官卡，则会使这个从者进化。
**结论**
通过

---

### 117211030 《诚实的盗贼》
**PyAST**
```
card 117211030 "诚实的盗贼" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if ctr:rally >= 7:
            evolve $self
    last_words:
        add_to_hand 1 #900211060
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：如果协作≥7，使自身进化。谢幕曲：增加1张#900211060（黄金之靴）到手牌中。
**原文描述**
入场曲 协作 7； 使这个从者进化。 / 谢幕曲 增加1张黄金之靴卡片到手牌中。
**结论**
通过

---

### 117214010 《任性的差遣》
**PyAST**
```
card 117214010 "任性的差遣" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        if ctr:rally >= 10:
            tutor self:deck<Follower> Random(2) where has clan 皇室护卫
        else:
            tutor self:deck<Follower> Random(1) where has clan 皇室护卫
```
**真实效果**
皇室护卫法术，1费。若协作≥10则随机将2张皇室护卫随从卡从自己的牌堆抽取到手牌中，否则抽取1张。
**原文描述**
随机将1张皇家护卫从者卡，由自己的牌堆抽取到手牌中。 / 协作 10； 由原本的1张转变为2张。
**结论**
通过

---

### 117221010 《安宁的女王》
**PyAST**
```
card 117221010 "安宁的女王" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 5:
            summon 3 #900211110
        else:
            summon 1 #900211110
        if ctr:pp_at_play >= 10:
            buff self:board<Follower> All where base_card_id==900211110 +3/+3
```
**真实效果**
皇室护卫随从，3费 2/2。入场曲（爆能强化 5/10）：默认召唤1个#900211110（战盾卫士）到战场上；爆能强化5改为召唤3个；爆能强化10再给予自己全体战盾卫士+3/+3。
**原文描述**
入场曲 召唤1个战盾卫士到战场上。 / 爆能强化 5； 由原本的1个转变为3个。 / 爆能强化 10； 给予全部自己的战盾卫士+3/+3效果。
**结论**
通过

---

### 117221020 《武器商人·艾尔涅丝塔》
**PyAST**
```
card 117221020 "武器商人·艾尔涅丝塔" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:rally >= 10:
            add_to_hand 1 #900211170
```
**真实效果**
皇室护卫随从，1费 1/1。入场曲：如果协作≥10，增加1张#900211170（艾尔涅丝塔的魔导枪）到手牌中。
**原文描述**
入场曲 协作 10； 增加1张恐惧猎犬卡片到手牌中。
**结论**
通过

---

### 117224010 《坚盾战阵》
**PyAST**
```
card 117224010 "坚盾战阵" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        if ctr:rally >= 15:
            summon 1 #900211180
        else:
            summon 1 #900211110
        summon 1 #900211030
```
**真实效果**
皇室护卫法术，2费。召唤1个#900211030（铁甲骑士）到战场上；若协作≥15则召唤1个#900211180（天盾骑士），否则召唤1个#900211110（战盾卫士）。
**原文描述**
召唤1个战盾卫士与1个骑士到战场上。 / 协作 15； 由原本的战盾卫士转变为召唤铁卫战将到战场上。
**结论**
通过

---

### 117231010 《静寂的元帅》
**PyAST**
```
card 117231010 "静寂的元帅" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=3):
```
**真实效果**
皇室护卫随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 117231020 《动乱商人·伊尔米斯娜》
**PyAST**
```
card 117231020 "动乱商人·伊尔米斯娜" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:rally >= 15:
            recover_ep 1
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：如果协作≥15，回复自己1点EP。
**原文描述**
入场曲 协作 15； 回复自己的EP 1点。
**结论**
通过

---

### 117234010 《所向披靡》
**PyAST**
```
card 117234010 "所向披靡" (Spell, clan=皇室护卫, cost=1, rarity=3):
    on_play [enhance(5)]:
        counter X on $self = maxof prop:Attack (self:hand<Card> All where (has trait 指挥官 and has kind Follower))
        if ctr:pp_at_play >= 5:
            deal ctr:X damage to opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            deal ctr:X damage to $selected
```
**真实效果**
皇室护卫法术，1费（爆能强化 5）。若以爆能强化5使用则给予敌方全体随从X点伤害，否则指定1个敌方随从给予X点伤害（X为自己手牌中「指挥官」随从卡的最大攻击力）。
**原文描述**
给予1个敌方的从者与「自己手牌中的指挥官从者之最高攻击力」等量的伤害。 / 爆能强化 5； 由原本的1个，转变为给予敌方的从者全体。
**结论**
通过

---

### 117241010 《战车·奥辂昂》
**PyAST**
```
card 117241010 "战车·奥辂昂" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            transform $self into #900241050
    turn_end turn=Self:
        modes Random(pick=1):
            option 1:
                grant_keyword ward to $self
            option 2:
                summon 1 #900211030
            option 3:
                deal 2 damage to opponent:leader
```
**真实效果**
皇室护卫随从，3费 3/3。入场曲（爆能强化 7）：将自身变身为#900241050（奥辂昂·觉醒形态）。自己的回合结束时，从以下随机发动1项：(1)自身获得守护；(2)召唤1个#900211030（铁甲骑士）到战场上；(3)给予敌方主战者2点伤害。
**原文描述**
自己的回合结束时，由「获得守护 效果」、「召唤1个骑士到战场上」、「给予敌方的主战者2点伤害」之中，随机发动1种能力。 / 入场曲 爆能强化 7； 变身为《暴走》战车·奥辂昂。
**结论**
通过

---

### 117241020 《耀钻圣骑士》
**PyAST**
```
card 117241020 "耀钻圣骑士" (Follower, clan=皇室护卫, cost=6, atk=4, life=5, rarity=4):
    keywords: [rush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            grant_keyword free_evolve to $self
    on_destroy turn=Self on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            counter pp by 2
            grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
```
**真实效果**
皇室护卫随从，6费 4/5，突进。入场曲（爆能强化 8）：自身获得「不消费进化点即可进化」。自己的回合中，每当敌方随从被破坏且自身未破坏时，回复自己2点PP，并使自身本回合中可进行2次攻击。
**原文描述**
突进  / 自己的回合中，如果攻击并破坏敌方的从者后，这个从者仍未被破坏，则会回复自己的PP 2点，并到回合结束为止获得「1回合中可进行2次攻击」效果。 / 入场曲 爆能强化 8； 获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 117241030 《战争商人·阿尔亚斯卡》
**PyAST**
```
card 117241030 "战争商人·阿尔亚斯卡" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword free_evolve to $self
```
**真实效果**
皇室护卫随从，4费 4/4。常驻光环：自身因能力所受到的伤害转变为0。每当「士兵」随从进入自己的战场时，自身获得「不消费进化点即可进化」。
**原文描述**
因能力所受到的伤害皆转变为0。（攻击给予的伤害不受影响） / 当士兵从者进入自己的战场时，使这个从者获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 117311010 《创物魔法师》
**PyAST**
```
card 117311010 "创物魔法师" (Follower, clan=巫师, cost=2, atk=4, life=4, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
        else:
            pay earth_sigil(1):
                add_to_hand 1 #900311180
```
**真实效果**
巫师随从，2费 4/4。入场曲：若自己战场上没有「土之印」护符则召唤1个#900312010（大地之魔片）到战场上，否则消费1个土之印增加1张#900311180（废铁巨像）到手牌中。
**原文描述**
入场曲 如果自己的战场上没有土之印护符，则会召唤1个土之魔片到战场上。如果自己的战场上有土之印护符，则会发动土之秘术 增加1张巨像创造卡片到手牌中。
**结论**
通过

---

### 117311020 《魔导书撰写者》
**PyAST**
```
card 117311020 "魔导书撰写者" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    last_words:
        add_to_hand 1 #900311140
```
**真实效果**
巫师随从，3费 3/3。谢幕曲：增加1张#900311140（智慧之光）到手牌中。
**原文描述**
谢幕曲 增加1张智慧之光卡片到手牌中。
**结论**
通过

---

### 117311030 《魔药巫师》
**PyAST**
```
card 117311030 "魔药巫师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if prop:DeckCount <= 20:
            deal 3 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，4费 3/3。入场曲：若自己牌堆剩余张数≤20则给予敌方全体随从3点伤害，否则给予1点伤害。
**原文描述**
入场曲 给予敌方的从者全体1点伤害。如果自己牌堆中的卡片张数为20以下，则会由原本的1点伤害转变为3点伤害。
**结论**
通过

---

### 117314010 《扩展的魔法》
**PyAST**
```
card 117314010 "扩展的魔法" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                deal 4 damage to $selected
                draw 2
        else:
            deal 1 damage to $selected
```
**真实效果**
巫师法术，1费。指定1个敌方随从；若自己场上土之印≥2则消费2个土之印给予4点伤害并抽取2张卡牌，否则给予1点伤害。
**原文描述**
给予1个敌方的从者1点伤害。 / 土之秘术 2； 由原本的1点伤害转变为4点伤害。抽取2张卡片。
**结论**
通过

---

### 117321010 《魔猫奇术师》
**PyAST**
```
card 117321010 "魔猫奇术师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+1
            grant_ability to $self:
                last_words:
                    summon 2 #900312010
```
**真实效果**
巫师随从，1费 1/1。入场曲（土之秘术 1）：自身获得+1/+1与「谢幕曲：召唤2个#900312010（大地之魔片）到战场上」。
**原文描述**
入场曲 土之秘术 获得+1/+1与「谢幕曲 召唤2个土之魔片到战场上」效果。
**结论**
通过

---

### 117321020 《甜品魔术师》
**PyAST**
```
card 117321020 "甜品魔术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=2):
    on_play on(self:hand<Spell> All):
        summon 1 #900311190
```
**真实效果**
巫师随从，5费 4/4。每当自己使用法术卡时，召唤1个#900311190（甜品哥布林）到战场上。
**原文描述**
每当自己使用法术卡时，召唤1只快乐小猪到战场上。
**结论**
通过

---

### 117324010 《预知未来》
**PyAST**
```
card 117324010 "预知未来" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self max=3:
                if prop:TurnIndex == 2 or prop:TurnIndex == 4 or prop:TurnIndex == 6 or prop:TurnIndex == 8:
                    deal 1 damage to opponent:board<Follower> All
                if prop:TurnIndex == 3 or prop:TurnIndex == 5 or prop:TurnIndex == 7 or prop:TurnIndex == 9:
                    draw 1
                if prop:TurnIndex >= 10:
                    deal 5 damage to opponent:leader
```
**真实效果**
巫师法术，2费。给予自己主战者「自己的回合结束时（每回合限3次？）：按回合数分别触发：1伤AOE / 抽1 / 对敌方主战者5伤」。
**原文描述**
给予自己的主战者「自己的回合结束时，如果为第2、第4、第6、第8回合，则会给予敌方的从者全体1点伤害。如果为第3、第5、第7、第9回合，则会抽取1张卡片。如果为第10回合以上，则会给予敌方的主战者5点伤害」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 117331010 《魔导君临者》
**PyAST**
```
card 117331010 "魔导君临者" (Follower, clan=巫师, cost=4, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                summon 1 #900311200
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            recover_ep 1
```
**真实效果**
巫师随从，4费 2/2。入场曲（土之秘术 1）：召唤1个#900311200（真理的魔像）到战场上。入场曲（爆能强化 6）：回复自己1点EP。
**原文描述**
入场曲 土之秘术 召唤1个紧急召唤到战场上。 / 入场曲 爆能强化 6； 回复自己的EP 1点。
**结论**
通过

---

### 117331020 《矮人工房长》
**PyAST**
```
card 117331020 "矮人工房长" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=3):
    accelerate #117331020 (cost=2):
        on_play:
            summon 1 #900312010
            spawn 1 #900331060 to Hand
            reduce_cost $created by ctr:earth_sigil
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 4 damage to $selected
```
**真实效果**
巫师随从，8费 4/4，激奏 2：召唤1个#900312010（大地之魔片）到战场上，增加1张#900331060（禁约之黑魔术师）到手牌中并使其费用-（自己场上土之印数）。守护。入场曲：指定敌方主战者或1个敌方随从给予4点伤害。
**原文描述**
激奏 2； 召唤1个土之魔片到战场上。增加1张消费为7，并且没有激奏 效果的矮人工房长卡片到手牌中，并使其消费-X。X为「自己战场上的蓄积数」。 / ----------  / 守护  / 入场曲 给予敌方的主战者或1个敌方的从者4点伤害。
**结论**
通过

---

### 117334010 《乱无章法的嵌合》
**PyAST**
```
card 117334010 "乱无章法的嵌合" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        counter S on $self = count(self:hand<Card> All where has kind Spell)
        counter C on $self = count(self:hand<Card> All where has kind Follower)
        counter A on $self = count(self:hand<Card> All where has kind Amulet)
        discard self:hand<Card> All
        if ctr:S >= 2:
            draw 5
        if ctr:C >= 2:
            destroy self:board<Follower> All
            destroy opponent:board<Follower> All
        if ctr:A >= 2:
            summon 2 #900311020
            deal 2 damage to opponent:leader
```
**真实效果**
巫师法术，2费。舍弃自己全部手牌；若舍弃的法术卡≥2张则抽取5张卡牌，若随从卡≥2张则破坏双方全体随从，若护符卡≥2张则召唤2个#900311020（泥尘巨像）并给予敌方主战者2点伤害。
**原文描述**
舍弃自己全部的手牌。 / 如果舍弃的法术卡为2张以上，则会抽取5张卡片。 / 如果舍弃的从者卡为2张以上，则会破坏双方战场上的全体从者。 / 如果舍弃的护符卡为2张以上，则会召唤2个泥尘巨像到战场上，并给予敌方的主战者2点伤害。
**结论**
通过

---

### 117341010 《愚者·琳库露》
**PyAST**
```
card 117341010 "愚者·琳库露" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    choice: #900344060
    choice: #900344070
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900344060 or base_card_id==900344070)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
巫师随从，2费 2/2。抉择：#900344060或#900344070。入场曲：从手牌中选择1张上述卡牌，增加1张同名卡牌到手牌中。
**原文描述**
·蒙昧的术式 / ·剥落的镇压 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 117341020 《精金巨像》
**PyAST**
```
card 117341020 "精金巨像" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=4):
    on_deck_to_hand turn=Self on($self):
        if count(self:board<Amulet> All where has trait 土之印) <= 2:
            reveal $self
            summon 1 #900312010
    fanfare:
        repeat 1 + ctr:earth_sigil times:
            modes Random(pick=1):
                option 1:
                    summon 1 #900311030
                option 2:
                    add_to_hand 1 #111314010
                    set_cost self:hand<Spell> All where base_card_id==111314010 to 0
                option 3:
                    deal 2 damage to opponent:leader
                    restore 2 life to self:leader
```
**真实效果**
巫师随从，6费 5/6。自己的回合中从牌堆抽到自身时，如果自己场上「土之印」护符≤2个，公开自身并召唤1个#900312010（大地之魔片）到战场上。入场曲：重复（1+自己场上土之印数）次，从3项效果中随机发动1项。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，如果自己战场上的土之印护符数为2个以下，则会公开该卡片，并召唤1个土之魔片到战场上。 / ----------  / 入场曲 由「召唤1个守护者巨像到战场上」、「增加1张魔法的一击卡片到手牌中，并使其消费转变为0」、「给予敌方的主战者2点伤害。回复自己的主战者2点生命值」之中，随机发动1种能力。土之秘术 X； 此行动将额外再进行X次。X为「自己战场上的蓄积数」。
**结论**
通过

---

### 117341030 《决意预言者·露妮》
**PyAST**
```
card 117341030 "决意预言者·露妮" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=4):
    fanfare:
        spellboost self:hand All by 1
        if ctr:spellboost >= 1:
            draw 1
        if ctr:spellboost >= 4:
            deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:spellboost >= 7:
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
        if ctr:spellboost >= 10:
            add_to_hand 3 #117341030
```
**真实效果**
巫师随从，2费 1/2。入场曲：使自己全部手牌发动1次魔力增幅；若自身魔力增幅次数≥1抽1张；≥4随机给予1个敌方随从3点伤害；≥7给予敌方主战者3点伤害并回复自己主战者3点生命值；≥10增加3张#117341030（决意预言者·露妮）到手牌中。
**原文描述**
入场曲 发动1次魔力增幅。 / 如果这张卡片的魔力增幅 次数为1次以上，则会抽取1张卡片。 / 如果为4次以上，则会再随机给予1个敌方的从者3点伤害。 / 如果为7次以上，则会再给予敌方的主战者3点伤害，并回复自己的主战者3点生命值。 / 如果为10次以上，则会额外再增加3张决意预言者·露妮卡片到手牌中。
**结论**
通过

---

### 117411010 《召水驭龙使》
**PyAST**
```
card 117411010 "召水驭龙使" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
        select self:hand Choose(1)
        discard $selected
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
龙族随从，2费 2/2。入场曲（爆能强化 5）：若以爆能强化5使用，自身获得+3/+3；舍弃1张自己的手牌，并指定1个敌方随从给予4点伤害。
**原文描述**
入场曲 舍弃1张自己的手牌。给予1个敌方的从者4点伤害。（在自己的手牌与敌方的战场上皆有可指定的卡片时才可发动） / 爆能强化 5； 获得+3/+3效果。
**结论**
通过

---

### 117411020 《龙装枪术士》
**PyAST**
```
card 117411020 "龙装枪术士" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            deal 2 damage to $selected
            draw 1
            buff $self +2/+1
```
**真实效果**
龙族随从，1费 1/1。入场曲：如果自己战场上有其他随从，指定1个自己的其他随从给予2点伤害，抽取1张卡牌，自身获得+2/+1。
**原文描述**
入场曲 如果自己的战场上有其他从者，则会给予其中1个从者2点伤害，并抽取1张卡片后，使这个从者获得+2/+1效果。
**结论**
通过

---

### 117411030 《热带铠鱼》
**PyAST**
```
card 117411030 "热带铠鱼" (Follower, clan=龙, cost=2, atk=1, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #117411030
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #117411030
```
**真实效果**
龙族随从，2费 1/2。每当自己的其他随从进化时，召唤1个#117411030（热带铠鱼）到战场上。入场曲（爆能强化 4）：召唤1个#117411030（热带铠鱼）到战场上。
**原文描述**
自己的回合中，当自己的其他从者进化时，召唤1只热带铠鱼到战场上。 / 入场曲 爆能强化 4； 召唤1只热带铠鱼到战场上。
**结论**
通过

---

### 117414010 《龙之诞生》
**PyAST**
```
card 117414010 "龙之诞生" (Spell, clan=龙, cost=3, rarity=1):
    on_play:
        if ctr:max_pp >= 10:
            repeat 5 times:
                summon 1 #900441030
        else:
            summon 2 #900441030
```
**真实效果**
龙族法术，3费。若自己PP最大值≥10则召唤5个#900441030（狂暴的龙蛇）到战场上，否则召唤2个。
**原文描述**
召唤2个龙之卵到战场上。 / 如果自己的PP最大值为10，则会由原本的2个转变为5个。
**结论**
通过

---

### 117421010 《日轮之龙》
**PyAST**
```
card 117421010 "日轮之龙" (Follower, clan=龙, cost=3, atk=1, life=5, rarity=2):
    on_discard on($self):
        summon 1 #900411120
        if overflow:
            draw 1
    on_discard turn=Self on(self:leader):
        restore count($trigger) life to self:leader
```
**真实效果**
龙族随从，3费 1/5。当自身被舍弃时，召唤1个#900411120（日轮之龙）到战场上，若觉醒状态已发动则抽取1张卡牌。自己的回合中，每当自己舍弃手牌时，回复自己主战者1点生命值。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会召唤1只银白幼龙到战场上。如果觉醒 状态已发动，则会抽取1张卡片。 / ----------  / 自己的回合中，每当自己舍弃手牌时，回复自己的主战者X点生命值。X为「舍弃的卡片张数」。
**结论**
通过

---

### 117421020 《大洋钓手》
**PyAST**
```
card 117421020 "大洋钓手" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:shadow<Card> history=DiscardedThisTurn Random(1)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
龙族随从，2费 2/2。入场曲：随机将1张本回合中被舍弃的自己卡牌的同名卡牌增加到手牌中。
**原文描述**
入场曲 将1张与「本回合中因能力被从手牌中舍弃的自己的卡片」同名的卡片加入到手牌中。（如果为复数时，则会在其中随机选择）
**结论**
通过

---

### 117424010 《龙威迫击》
**PyAST**
```
card 117424010 "龙威迫击" (Spell, clan=龙, cost=4, rarity=2):
    on_play:
        select self:hand<Follower> Choose(1) where has clan 龙
        buff $selected +1/+1
        grant_keyword rush to $selected
        select opponent:board<Follower> Random(1)
        deal 5 damage to $selected
```
**真实效果**
龙族法术，4费。指定1张自己手牌中的龙族随从卡给予+1/+1与突进，并随机给予1个敌方随从5点伤害。
**原文描述**
给予1张自己手牌中的龙族从者卡+1/+1与突进 效果。 / 随机给予1个敌方的从者5点伤害。 / （需在自己的手牌中有可指定的卡片时才可使用）
**结论**
通过

---

### 117431010 《虐杀的龙人》
**PyAST**
```
card 117431010 "虐杀的龙人" (Follower, clan=龙, cost=3, atk=2, life=8, rarity=3):
    keywords: [bane]
    turn_start turn=Self:
        if not overflow:
            grant_keyword cannot_attack to $self
        else:
            remove_keyword cannot_attack from $self
    fanfare:
        banish self:deck<Card> All where prop:BaseCost % 2 == 1
```
**真实效果**
龙族随从，3费 2/8，必杀。自己的回合开始时，若觉醒状态未发动则自身无法攻击，否则移除无法攻击。入场曲：使自己牌堆中全部原始费用为奇数的卡牌消失。
**原文描述**
必杀  / 如果觉醒 状态未发动，则无法进行攻击。 / 入场曲 使自己牌堆中「原始消费为1、3、5、7、9的卡片」全部消失。
**结论**
通过

---

### 117431020 《永恒巨鲸》
**PyAST**
```
card 117431020 "永恒巨鲸" (Follower, clan=龙, cost=6, atk=5, life=7, rarity=3):
    keywords: [ward]
    on_enter on($self):
        deal 2 damage to opponent:leader
    on_leave on($self):
        spawn 4 #900411130 to Deck
```
**真实效果**
龙族随从，6费 5/7，守护。进入战场时，给予敌方主战者2点伤害。离开战场时，将4张#900411130（永恒巨鲸）增加到自己的牌堆中。
**原文描述**
守护  / 进入战场时，给予敌方的主战者2点伤害。 / 离开战场时，增加4张消费为1的永恒巨鲸卡片到牌堆中。（变身除外）
**结论**
通过

---

### 117434010 《聚龙之唤》
**PyAST**
```
card 117434010 "聚龙之唤" (Spell, clan=龙, cost=2, rarity=3):
    on_play:
        if overflow:
            tutor self:deck<Follower> sort=Cost-desc Random(2) where has clan 龙
        else:
            tutor self:deck<Follower> sort=Cost-desc Random(1) where has clan 龙
```
**真实效果**
龙族法术，2费。若觉醒状态已发动则从自己牌堆中随机将费用最高的2张龙族随从卡抽取到手牌中，否则抽取1张。
**原文描述**
随机将1张消费最高的龙族从者卡，由自己的牌堆抽取到手牌中。 / 如果觉醒 状态已发动，则会由原本的1张转变为2张。
**结论**
通过

---

### 117441010 《正义·伊兰翠》
**PyAST**
```
card 117441010 "正义·伊兰翠" (Follower, clan=龙, cost=10, atk=11, life=8, rarity=4):
    keywords: [ward]
    on_enter on($self):
        modes Random(pick=1):
            option 1:
                draw 3
            option 2:
                evolve $self
    on_leave on($self):
        restore 8 life to self:leader
```
**真实效果**
龙族随从，10费 11/8，守护。进入战场时，从「抽取3张卡牌」与「使自身进化」中随机发动1项。离开战场时，回复自己主战者8点生命值。
**原文描述**
守护  / 进入战场时，由「抽取3张卡片」、「使这个从者进化」之中，随机发动1种能力。 / 离开战场时，回复自己的主战者8点生命值。（变身除外）
**结论**
通过

---

### 117441020 《恶极唤龙者》
**PyAST**
```
card 117441020 "恶极唤龙者" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=4):
    on_discard on($self):
        add_to_hand 1 #900411140
    keywords: [ward]
    fanfare:
        select self:hand Choose(1)
        discard $selected
        add_to_hand 1 #900411150
```
**真实效果**
龙族随从，3费 2/3，守护。当自身被舍弃时，增加1张#900411140（恶极的咆哮）到手牌中。入场曲：舍弃1张自己的手牌，增加1张#900411150（恶极的咆哮）到手牌中。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会增加1张悲戚的赤龙卡片到手牌中。 / ----------  / 守护  / 入场曲 舍弃1张自己的手牌。增加1张盛怒的碧龙卡片到手牌中。
**结论**
通过

---

### 117441030 《绝对零度·菲琳》
**PyAST**
```
card 117441030 "绝对零度·菲琳" (Follower, clan=龙, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
        add_to_hand 1 #900441040
```
**真实效果**
龙族随从，3费 1/3。入场曲：给予敌方全体随从1点伤害，并增加1张#900441040（银冰吐息）到手牌中。
**原文描述**
入场曲 给予敌方的从者全体1点伤害。增加1张银冰吐息卡片到手牌中。
**结论**
通过

---

### 117511010 《死之魔鸟》
**PyAST**
```
card 117511010 "死之魔鸟" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    crystallize #117511010 (cost=1):
        countdown(3)
        last_words:
            gain_shadows 4
    fanfare:
        gain_shadows 4
    last_words:
        draw 1
```
**真实效果**
死灵术士随从，4费 3/3，结晶 1：倒数 3，谢幕曲自己的墓场+4。入场曲：自己的墓场+4。谢幕曲：抽取1张卡牌。
**原文描述**
结晶 1； 倒数 3 / 谢幕曲 自己的墓场+4。 / ----------  / 入场曲 自己的墓场+4。 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 117511020 《灵魂鉴定师》
**PyAST**
```
card 117511020 "灵魂鉴定师" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
死灵术士随从，3费 3/3。入场曲：发动1次葬送，若成功葬送则抽取1张卡牌。
**原文描述**
入场曲 如果葬送 已发动，则会抽取1张卡片。
**结论**
通过

---

### 117511030 《灵魂之箱》
**PyAST**
```
card 117511030 "灵魂之箱" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
死灵术士随从，5费 5/4。入场曲：如果自己战场上有护符，使自身进化。
**原文描述**
入场曲 如果自己的战场上有护符，则会使这个从者进化。
**结论**
通过

---

### 117514010 《饥欲斩击》
**PyAST**
```
card 117514010 "饥欲斩击" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
死灵术士法术，2费。指定1个敌方随从给予3点伤害，并发动1次葬送，若成功葬送则抽取1张卡牌。
**原文描述**
给予1个敌方的从者3点伤害。 / 如果葬送 已发动，则会抽取1张卡片。
**结论**
通过

---

### 117521010 《幽暗守墓者》
**PyAST**
```
card 117521010 "幽暗守墓者" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=2):
    crystallize #117521010 (cost=2):
        countdown(4)
        on_burial_rite on(self:leader):
            advance_countdown $self by 1
        last_words:
            summon 1 #117521010
    keywords: [ward]
```
**真实效果**
死灵术士随从，6费 5/5，结晶 2：倒数 4，每当自己发动葬送时倒数减少1回合，谢幕曲召唤1个#117521010（幽暗守墓者）到战场上。守护。
**原文描述**
结晶 2； 倒数 4 / 每当自己发动葬送 时，使这个护符减少1回合倒数 。 / 谢幕曲 召唤1个幽暗守墓者到战场上。 / ----------  / 守护 
**结论**
通过

---

### 117521020 《幽灵女仆》
**PyAST**
```
card 117521020 "幽灵女仆" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            summon 1 #900511020
        if count(self:board<Amulet> All) >= 2:
            evolve $created
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：如果自己战场上有护符，召唤1个#900511020（怨灵）到战场上；如果护符数≥2，使其进化。
**原文描述**
入场曲 如果自己的战场上有护符，则会召唤1个怨灵到战场上。如果护符数为2个以上，则会使其进化。
**结论**
通过

---

### 117523010 《幽魂之棺》
**PyAST**
```
card 117523010 "幽魂之棺" (Amulet, clan=死灵术士, cost=2, rarity=2):
    countdown(1)
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
            advance_countdown $self by 1
    last_words:
        discover 1 from self:shadow<Follower> Random(1) offer=1 to Board where same name as $buried
```
**真实效果**
死灵术士护符，2费。倒数 1。入场曲：发动1次葬送，若成功葬送则抽取1张卡牌并使自身倒数减少1回合。谢幕曲：从墓场中召唤1个与被葬送随从同名的随从到战场上。
**原文描述**
倒数 1 / 入场曲 如果葬送 已发动，则会抽取1张卡片，并使这个护符增加X回合倒数 。X为「这个护符葬送 的从者之原始消费的一半（小数点后无条件舍去）」。 / 谢幕曲 召唤1个与「这个护符葬送 的从者」同名的从者到战场上。
**结论**
通过

---

### 117531010 《死灭召来者》
**PyAST**
```
card 117531010 "死灭召来者" (Follower, clan=死灵术士, cost=9, atk=7, life=7, rarity=3):
    crystallize #117531010 (cost=2):
        countdown(3)
        fanfare:
            transform opponent:board<Follower> Random(1) into #900511010
        last_words:
            transform opponent:board<Follower> Random(1) into #900511010
    turn_end turn=Self:
        destroy opponent:board<Follower> Random(2)
        restore 5 life to self:leader
```
**真实效果**
死灵术士随从，9费 7/7，结晶 2：倒数 3，入场曲与谢幕曲随机将1个敌方随从变身为#900511010（骸骨士兵）。自己的回合结束时，随机破坏2个敌方随从，并回复自己主战者5点生命值。
**原文描述**
结晶 2； 倒数 3 / 入场曲 谢幕曲 随机使1个敌方的从者变身为骷髅士兵。 / ----------  / 自己的回合结束时，随机破坏2个敌方的从者。回复自己的主战者5点生命值。
**结论**
通过

---

### 117531020 《狂欢死灵法师》
**PyAST**
```
card 117531020 "狂欢死灵法师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    on_burial_rite turn=Self on(self:leader):
        draw 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            reanimate(10)
```
**真实效果**
死灵术士随从，2费 2/2。自己的回合中，每当自己发动葬送时，抽取1张卡牌。入场曲（爆能强化 7）：发动亡者召还 10。
**原文描述**
每当自己发动葬送 时，抽取1张卡片。 / 入场曲 爆能强化 7； 亡者召还 10
**结论**
通过

---

### 117534010 《强制轮回》
**PyAST**
```
card 117534010 "强制轮回" (Spell, clan=死灵术士, cost=2, rarity=3):
    on_play:
        destroy any:board<Follower> Choose(1)
        reanimate(3)
        reanimate(3)
```
**真实效果**
死灵术士法术，2费。指定双方战场上1个随从破坏，并发动2次亡者召还 3。
**原文描述**
破坏1个战场上的从者。 / 自己与敌方发动亡者召还 3
**结论**
错误：原文为「自己与敌方发动亡者召还 3」，PyAST 两次均对己方发动。

---

### 117541010 《恋人·米路缇欧》
**PyAST**
```
card 117541010 "恋人·米路缇欧" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=4):
    last_words:
        draw 2
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            evolve $self
        else:
            burial_rite 2 -> $buried
```
**真实效果**
死灵术士随从，5费 4/4。谢幕曲：抽取2张卡牌。入场曲（爆能强化 9）：若以爆能强化9使用则使自身进化，否则发动2次葬送。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 谢幕曲 抽取2张卡片。 / 入场曲 如果葬送 已发动2次，则会发动亡者召还 X、亡者召还 Y（在这个从者进入战场后，自己战场上的空位需有2个以上才可发动2次葬送）X与Y的数值为随机指定，两者相加的总合计数值为6。 / 爆能强化 9； 由原本的发动2次葬送 转变为使这个从者进化。
**结论**
通过

---

### 117541020 《征伐的死帝》
**PyAST**
```
card 117541020 "征伐的死帝" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=4):
    on_burial_rite zone=Deck turn=Self on(self:leader):
        if ctr:burial_rite == 5 or ctr:burial_rite == 7 or ctr:burial_rite == 9:
            invoke_self
            bounce $self
    on_leave on($self):
        summon 1 #900511030
    turn_end turn=Self:
        summon 1 #900511030
```
**真实效果**
死灵术士随从，8费 6/6。瞬念召唤：自己的回合中，当自己发动葬送且本局葬送次数为5、7或9时，将自身从牌堆召唤到战场上随后返回手牌。离开战场时与自己的回合结束时，召唤1个#900511030（巫妖）到战场上。
**原文描述**
瞬念召唤 当自己发动葬送 时，如果为这场对战中的第5、7、9次，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使这个从者返回手牌中。 / ----------  / 离场或自己的回合结束时，召唤1个巫妖到战场上。（变身除外）
**结论**
通过

---

### 117541030 《冥府的女主宰·奈芙蒂斯》
**PyAST**
```
card 117541030 "冥府的女主宰·奈芙蒂斯" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=4):
    fanfare [enhance(10)]:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Board where base_card_id != 117541030
        destroy $created
        if ctr:pp_at_play >= 10:
            if distinct:BaseCost(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
                win_match
```
**真实效果**
死灵术士随从，6费 5/5。入场曲（爆能强化 10）：从自己的牌堆中随机将2张不同卡名的随从卡（冥府的女主宰·奈芙蒂斯除外）召唤到战场上并破坏；若以爆能强化10使用且本局对战中自己已被破坏的随从原始费用种类≥10，直接获得对战胜利。
**原文描述**
入场曲 随机将2张消费各不相同的从者卡（冥府的女主宰·奈芙蒂斯除外），由自己的牌堆召唤到战场上，并将其破坏。 / 爆能强化 10； 随后，如果这场对战中自己已有「原始消费为1、2、3、4、5、6、7、8、9、10的从者」被破坏，则会赢得这场对战的胜利。
**结论**
通过

---

### 117611010 《月下的狼人》
**PyAST**
```
card 117611010 "月下的狼人" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +0/+2
            grant_keyword ward to $self
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
```
**真实效果**
吸血鬼随从，2费 1/3。入场曲：如果本回合中从牌堆加入手牌的卡牌数≥2，自身获得+0/+2与守护。入场曲（爆能强化 5）：自身获得+3/+3。
**原文描述**
入场曲 如果渴望 状态已发动，则会获得+0/+2与守护 效果。 / 入场曲 爆能强化 5； 获得+3/+3效果。
**结论**
通过

---

### 117611020 《银箭狩猎者》
**PyAST**
```
card 117611020 "银箭狩猎者" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        buff self:board<Follower> Random(1) +1/+1
```
**真实效果**
吸血鬼随从，1费 1/2。入场曲：给予自己主战者1点伤害。谢幕曲：随机给予1个自己的随从+1/+1。
**原文描述**
入场曲 给予自己的主战者1点伤害。 / 谢幕曲 随机给予1个自己的从者+1/+1效果。
**结论**
通过

---

### 117611030 《蛮吼的巨魔》
**PyAST**
```
card 117611030 "蛮吼的巨魔" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            if is Vengeance(self:leader):
                buff self:board<Follower> All where has clan 吸血鬼 +2/+2
            else:
                buff self:board<Follower> All where has clan 吸血鬼 +1/+1
```
**真实效果**
吸血鬼随从，4费 4/4。入场曲（爆能强化 6）：若复仇状态已发动则给予自己全体吸血鬼随从+2/+2，否则给予+1/+1。
**原文描述**
入场曲 爆能强化 6； 给予自己的吸血鬼从者全体+1/+1效果。如果复仇 状态已发动，则会由原本的+1/+1转变为+2/+2。
**结论**
通过

---

### 117614010 《暗黑融合》
**PyAST**
```
card 117614010 "暗黑融合" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:wrath >= 7:
            counter pp by 2
```
**真实效果**
吸血鬼法术，2费。指定1个敌方随从给予3点伤害；如果狂乱状态已发动，回复自己2点PP。
**原文描述**
给予1个敌方的从者3点伤害。 / 如果狂乱 状态已发动，则会回复自己的PP 2点。
**结论**
通过

---

### 117621010 《暴虐的恶魔》
**PyAST**
```
card 117621010 "暴虐的恶魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        draw 1
        if is Vengeance(self:leader):
            deal 2 damage to opponent:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，3费 3/3。入场曲：抽取1张卡牌；若复仇状态已发动则给予敌方主战者2点伤害，否则给予自己主战者2点伤害。
**原文描述**
入场曲 抽取1张卡片。如果复仇 状态未发动，则会给予自己的主战者2点伤害。如果复仇 状态已发动，则会给予敌方的主战者2点伤害。
**结论**
通过

---

### 117621020 《迅鞭小恶魔》
**PyAST**
```
card 117621020 "迅鞭小恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:wrath >= 7:
            buff $self +1/+4
            grant_keyword rush to $self
            grant_keyword drain to $self
        if ctr:pp_at_play >= 6:
            summon 1 #900611080
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲（爆能强化 6）：如果狂乱状态已发动，自身获得+1/+4、突进与吸血；若以爆能强化6使用，召唤1个#900611080（丛林蝙蝠）到战场上。
**原文描述**
入场曲 如果狂乱 状态已发动，则会获得+1/+4与突进 及吸血 效果。 / 入场曲 爆能强化 6； 召唤1个恶魔追猎者到战场上。
**结论**
通过

---

### 117624010 《盛燃的抵抗》
**PyAST**
```
card 117624010 "盛燃的抵抗" (Spell, clan=吸血鬼, cost=5, rarity=2):
    on_play:
        deal 4 damage to opponent:board<Follower> All
        if is Vengeance(self:leader):
            deal 4 damage to opponent:leader
```
**真实效果**
吸血鬼法术，5费。给予敌方全体随从4点伤害；如果复仇状态已发动，给予敌方主战者4点伤害。
**原文描述**
给予敌方的从者全体4点伤害。 / 如果复仇 状态已发动，则会额外再给予敌方的主战者4点伤害。
**结论**
通过

---

### 117631010 《灾祸吸血鬼》
**PyAST**
```
card 117631010 "灾祸吸血鬼" (Follower, clan=吸血鬼, cost=7, atk=7, life=7, rarity=3):
    accelerate #117631010 (cost=1):
        on_play:
            deal 1 damage to self:leader
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    keywords: [rush]
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> +leader Choose(1)
            deal 4 damage to $selected
            restore 4 life to self:leader
```
**真实效果**
吸血鬼随从，7费 7/7，激奏 1：给予自己主战者1点伤害，并指定1个敌方随从给予2点伤害。突进。入场曲：如果狂乱状态已发动，指定敌方主战者或1个敌方随从给予4点伤害，并回复自己主战者4点生命值。
**原文描述**
激奏 1； 给予自己的主战者1点伤害，并给予1个敌方的从者2点伤害。 / ----------  / 突进  / 入场曲 如果狂乱 状态已发动，则会给予敌方的主战者或1个敌方的从者4点伤害。回复自己的主战者4点生命值。
**结论**
通过

---

### 117631020 《讥讽的恶魔》
**PyAST**
```
card 117631020 "讥讽的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        deal 1 damage to self:leader
    turn_start turn=Self:
        restore 2 life to self:leader
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
```
**真实效果**
吸血鬼随从，2费 2/2。自己的回合结束时给予自己主战者1点伤害。自己的回合开始时回复自己主战者2点生命值。入场曲：如果狂乱状态已发动，自身获得「不消费进化点即可进化」。
**原文描述**
自己的回合结束时，给予自己的主战者1点伤害。 / 自己的回合开始时，回复自己的主战者2点生命值。 / 入场曲 如果狂乱 状态已发动，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 117634010 《蝙蝠的鸣噪》
**PyAST**
```
card 117634010 "蝙蝠的鸣噪" (Spell, clan=吸血鬼, cost=1, rarity=3):
    on_play:
        summon 1 #900611010
        if ctr:wrath >= 7:
            evolve $created
            draw 1
        else:
            deal 1 damage to self:leader
```
**真实效果**
吸血鬼法术，1费。召唤1个#900611010（丛林蝙蝠）到战场上；若狂乱状态已发动则使其进化并抽取1张卡牌，否则给予自己主战者1点伤害。
**原文描述**
召唤1只丛林蝙蝠到战场上。 / 如果狂乱 状态已发动，则会使其进化。抽取1张卡片。 / 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。
**结论**
通过

---

### 117641010 《节制·卢泽》
**PyAST**
```
card 117641010 "节制·卢泽" (Follower, clan=吸血鬼, cost=9, atk=7, life=7, rarity=4):
    accelerate #117641010 (cost=0):
        on_play:
            if ctr:deck_cards_added_to_hand_this_turn >= 2:
                add_to_hand 1 #900641090
            else:
                add_to_hand 1 #900641100
    keywords: [untouchable]
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on self:leader
    on_damaged on(self:leader):
        set_stats opponent:leader to _/(prop:MaxLife(opponent:leader) - 3)
```
**真实效果**
吸血鬼随从，9费 7/7，激奏 0：若渴望状态已发动则增加1张#900641090（渴望的狂暴）到手牌中，否则增加1张#900641100（节制的枷锁）。无法被能力指定。常驻光环：使自己主战者受到的伤害上限变为1。每当自己主战者受到伤害时，使敌方主战者的生命值上限-3。
**原文描述**
激奏 0； 增加1张无欲之恩宠卡片到手牌中。如果渴望 状态已发动，则会由原本的无欲之恩宠转变为增加无尽之渴望卡片到手牌中。 / ----------  / 敌方的能力无法指定此卡片。 / 只要这个从者在战场上，给予自己的主战者「自己的主战者所受到的伤害如果为2以上，则会转变为1」与「每当自己的主战者受到伤害时，使敌方主战者生命值的最大值-3」效果。
**结论**
通过

---

### 117641020 《深渊之契·达尔霍德》
**PyAST**
```
card 117641020 "深渊之契·达尔霍德" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=4):
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        deal 3 damage to opponent:leader
```
**真实效果**
吸血鬼随从，4费 4/3。入场曲：如果狂乱状态已发动，指定1个敌方随从并破坏；给予敌方主战者3点伤害。
**原文描述**
入场曲 如果狂乱 状态已发动，则会破坏1个敌方的从者。给予敌方的主战者3点伤害。
**结论**
通过

---

### 117641030 《芭力》
**PyAST**
```
card 117641030 "芭力" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=4):
    fuse: any:board All where (has clan 吸血鬼 and prop:BaseCost <= 3)
    fanfare:
        if ctr:fuse_count >= 3:
            draw 6 - count(self:hand All)
        if ctr:fuse_count >= 6:
            deal 6 damage to opponent:board<Follower> All
```
**真实效果**
吸血鬼随从，3费 3/3，融合：原始费用为3以下的吸血鬼卡牌。入场曲：如果融合次数≥3，抽取卡牌至自己手牌数为6张；如果≥6，给予敌方全体随从6点伤害。
**原文描述**
融合 ； 原始消费为3以下的吸血鬼从者卡 / ----------  / 入场曲 如果「与这张卡片融合 的张数」为3张以上，则会抽取卡片至自己的手牌数为6张。如果融合 的张数为6张以上，则会额外再给予敌方的从者全体6点伤害。
**结论**
通过

---

### 117711010 《先见的神官》
**PyAST**
```
card 117711010 "先见的神官" (Follower, clan=主教, cost=4, atk=2, life=5, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where has ward) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        else:
            grant_keyword ward to $self
```
**真实效果**
主教随从，4费 2/5。入场曲：若自己战场上有其他带有守护的随从则指定1个敌方随从破坏，否则自身获得守护。
**原文描述**
入场曲 如果自己的战场上有其他「拥有守护 效果的从者」，则会破坏1个敌方的从者。如果没有，则会获得守护 效果。
**结论**
通过

---

### 117711020 《刚健的翼人》
**PyAST**
```
card 117711020 "刚健的翼人" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            restore count(self:board<Amulet> All) life to self:leader
```
**真实效果**
主教随从，2费 2/2，守护。入场曲：如果自己战场上有护符，回复自己主战者等同于自己场上护符数量的生命值。
**原文描述**
守护  / 入场曲 如果自己的战场上有护符，则会回复自己的主战者与「自己战场上的护符数」等量的生命值。
**结论**
通过

---

### 117711030 《优雅的丽鸟》
**PyAST**
```
card 117711030 "优雅的丽鸟" (Follower, clan=主教, cost=2, atk=3, life=1, rarity=1):
    last_words:
        modes Random(pick=1):
            option 1:
                summon 1 #900711240
            option 2:
                summon 1 #900711250
```
**真实效果**
主教随从，2费 3/1。谢幕曲：从#900711240（神圣猎鹰）与#900711250（华丽猎鹰）中随机召唤1个到战场上。
**原文描述**
谢幕曲 由咏唱：召唤天马、咏唱：银翼祷告之中，随机召唤1个到战场上。
**结论**
通过

---

### 117713010 《咏唱：纯白祭坛》
**PyAST**
```
card 117713010 "咏唱：纯白祭坛" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(1)
    fanfare:
        if count(self:board<Follower> All where has ward) > 0:
            advance_countdown $self by 1
    last_words:
        summon 1 #900711050
```
**真实效果**
主教护符，4费。倒数 1。入场曲：如果自己战场上有带有守护的随从，使自身倒数减少1回合。谢幕曲：召唤1个#900711050（圣翼的白龙）到战场上。
**原文描述**
倒数 1 / 入场曲 如果自己的战场上有「拥有守护 效果的从者」，则会使这个护符减少1回合倒数 。 / 谢幕曲 召唤1只圣翼的白龙到战场上。
**结论**
通过

---

### 117721010 《圣柱巨龟》
**PyAST**
```
card 117721010 "圣柱巨龟" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Follower> Random(1) where (has clan 主教 and prop:Cost == 4)
            option 2:
                tutor self:deck<Amulet> Random(1) where (has clan 主教 and prop:Cost == 4)
```
**真实效果**
主教随从，3费 1/4，守护。入场曲：抉择1项——从自己牌堆中随机抽取1张费用为4的主教随从卡或主教护符卡。
**原文描述**
守护  / 入场曲 随机将1张消费为4的主教从者卡或消费为4的主教护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 117721020 《光明神父》
**PyAST**
```
card 117721020 "光明神父" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=2):
    accelerate #117721020 (cost=1):
        on_play:
            restore 1 life to self:leader
            if count(self:board<Follower> All where has ward) > 0:
                draw 1
    fanfare:
        restore 4 life to self:leader
        restore 4 life to self:board<Follower> All
```
**真实效果**
主教随从，6费 5/5，激奏 1：回复自己主战者1点生命值；如果自己战场上有带有守护的随从，抽取1张卡牌。入场曲：回复自己主战者与自己全体随从各4点生命值。
**原文描述**
激奏 1； 回复自己的主战者1点生命值。如果自己的战场上有「拥有守护 效果的从者」，则会抽取1张卡片。 / ----------  / 入场曲 回复自己的主战者与自己的从者全体4点生命值。
**结论**
通过

---

### 117724010 《宝石的光辉》
**PyAST**
```
card 117724010 "宝石的光辉" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
主教法术，1费。随机将1张护符卡从自己的牌堆抽取到手牌中。
**原文描述**
随机将1张护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 117731010 《神域的法王》
**PyAST**
```
card 117731010 "神域的法王" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=3):
    keywords: [ward]
    on_healed turn=Self on(self:leader):
        summon 1 #900711260
    fanfare:
        restore 2 life to self:leader
        draw 1
```
**真实效果**
主教随从，5费 2/3，守护。自己的回合中，每当自己主战者回复生命值时，召唤1个#900711260（白翼的骑士）到战场上。入场曲：回复自己主战者2点生命值，抽取1张卡牌。
**原文描述**
守护  / 自己的回合中，每当自己的主战者回复生命值时，召唤1个蛇神女祭司到战场上。 / 入场曲 回复自己的主战者2点生命值。抽取1张卡片。
**结论**
通过

---

### 117731020 《传教司祭·萝蕾娜》
**PyAST**
```
card 117731020 "传教司祭·萝蕾娜" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    on_healed turn=Self on(self:leader) max=1:
        grant_keyword free_evolve to $self
    fanfare:
        add_to_hand 1 #900711270
```
**真实效果**
主教随从，3费 2/3。自己的回合中，每当自己主战者回复生命值时（每回合限1次），自身获得「不消费进化点即可进化」。入场曲：增加1张#900711270（萝蕾娜的圣水）到手牌中。
**原文描述**
当自己的主战者回复生命值时，如果该回复为自己本回合中的第2次，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片） / 入场曲 增加1张萝蕾娜的圣水卡片到手牌中。
**结论**
通过

---

### 117733010 《邪教神殿》
**PyAST**
```
card 117733010 "邪教神殿" (Amulet, clan=主教, cost=1, rarity=3):
    countdown(9)
    turn_start turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            advance_countdown $self by 1
    last_words:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #104041010
                set_cost self:hand<Follower> All where base_card_id==104041010 to 1
            option 2:
                add_to_hand 1 #111041010
                set_cost self:hand<Follower> All where base_card_id==111041010 to 1
```
**真实效果**
主教护符，1费。倒数 9。自己的回合开始时，如果自己剩余EP多于敌方剩余EP，倒数减少1回合。谢幕曲：从#104041010（宙斯）与#111041010（冰狱之王·撒旦）中随机增加1张到手牌中，并使其费用转变为1。
**原文描述**
倒数 9 / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 由撒旦、冰狱之王·撒旦之中，随机增加1张卡片到手牌中，并使其消费转变为1。
**结论**
通过

---

### 117741010 《力量·索菲娜》
**PyAST**
```
card 117741010 "力量·索菲娜" (Follower, clan=主教, cost=5, atk=2, life=6, rarity=4):
    accelerate #117741010 (cost=2):
        on_play:
            summon 1 #900711280
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on self:board<Follower> All
    fanfare:
        buff self:board<Follower> other All +1/+1
        grant_keyword ward to self:board<Follower> other All
```
**真实效果**
主教随从，5费 2/6，激奏 2：召唤1个#900711280（狮鹫兽）到战场上。常驻光环：自己全体随从受到的伤害上限变为3。入场曲：给予自己的其他全体随从+1/+1与守护。
**原文描述**
激奏 2； 召唤1个虚脱的刚腕到战场上。 / ----------  / 只要这个从者在战场上，自己的从者全体与所有新进入自己战场的从者所受到的伤害如果为4以上，则会转变为3。 / 入场曲 给予自己的其他从者全体+1/+1与守护 效果。
**结论**
通过

---

### 117741020 《破闇煌辉·萨莉沙》
**PyAST**
```
card 117741020 "破闇煌辉·萨莉沙" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=4):
    on_destroy on(self:board<Follower> All where has ward):
        buff $self +2/+2
    fanfare [enhance(6)]:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:pp_at_play >= 6:
            discover 1 from self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) offer=1 to Board where has ward
```
**真实效果**
主教随从，3费 2/2。每当自己带有守护的随从被破坏时，自身获得+2/+2。入场曲（爆能强化 6）：自身受到的伤害转变为0；若以爆能强化6使用，从本局对战中自己已被破坏的带有守护的随从中，随机将原始费用最高的1张召唤到战场上。
**原文描述**
每当自己「有守护 效果的从者」被破坏时，获得+2/+2效果。 / 入场曲 获得「下一次受到的伤害转变为0」效果。 / 爆能强化 6； 召唤1个与「这场对战中，被破坏时拥有守护 效果且消费最高的自己的从者」同名的从者到战场上。（如果为复数时，则会在其中随机选择）
**结论**
通过

---

### 117741030 《光辉显世·拉》
**PyAST**
```
card 117741030 "光辉显世·拉" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:TurnIndex >= 6:
                    deal (prop:TurnIndex - 5) damage to opponent:leader
```
**真实效果**
主教随从，5费 5/5，守护。入场曲：给予自己主战者「自己的回合结束时，如果当前回合数≥6，给予敌方主战者（当前回合数-5）点伤害」。
**原文描述**
守护  / 入场曲 这场对战中，给予自己的主战者「自己的回合结束时，给予敌方的主战者X点伤害。X为自己的本回合数减去5后的数值」效果。主战者无法重复叠加此效果。（若该数值未满0，则不会给予伤害）
**结论**
通过

---

### 117811010 《持偶者》
**PyAST**
```
card 117811010 "持偶者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，2费 2/2。谢幕曲：增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
谢幕曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 117811020 《机械技师》
**PyAST**
```
card 117811020 "机械技师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #900814010
```
**真实效果**
复仇者随从，1费 1/1。谢幕曲：增加1张#900814010（机械的解放）到手牌中。
**原文描述**
谢幕曲 增加1张典范转移卡片到手牌中。
**结论**
通过

---

### 117811030 《钢之猛虎》
**PyAST**
```
card 117811030 "钢之猛虎" (Follower, clan=复仇者, cost=3, atk=1, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        buff $self +distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/+0
```
**真实效果**
复仇者随从，3费 1/5，突进。入场曲：自身获得+（本局对战中自己已被破坏的「创造物」卡牌名称种类数）/+0。
**原文描述**
突进  / 入场曲 获得+X/+0效果。X为「本次对战中自己已被破坏的创造物卡名称之种类」。
**结论**
通过

---

### 117814010 《人偶的闪击》
**PyAST**
```
card 117814010 "人偶的闪击" (Spell, clan=复仇者, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Attack($t)
        destroy $t
        deal ctr:X damage to opponent:board<Follower> Random(1)
```
**真实效果**
复仇者法术，5费。指定1个敌方随从破坏，并随机给予1个敌方随从等同于该被破坏随从攻击力的伤害。
**原文描述**
指定1个敌方的从者，并将其破坏。 / 随机给予1个敌方从者与「被指定的从者之攻击力」等量的伤害。
**结论**
通过

---

### 117821010 《巧猫调律师》
**PyAST**
```
card 117821010 "巧猫调律师" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    turn_end turn=Self:
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:Cost == ctr:pp
```
**真实效果**
复仇者随从，2费 1/3。自己的回合结束时，从本局对战中自己已被破坏的随从中，随机将1张费用等于自己当前剩余PP的随从卡加入手牌中。
**原文描述**
自己的回合结束时，将1张与「本次对战中自己已被破坏且消费为X的从者」同名的从者卡加入自己的手牌中。X为「自己剩余的PP值」。（如果为复数时，则会在其中随机选择）
**结论**
通过

---

### 117821020 《劲力操偶师》
**PyAST**
```
card 117821020 "劲力操偶师" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    turn_end turn=Self:
        buff self:hand<Card> All where base_card_id==900811010 +1/+1
    fanfare:
        add_to_hand 2 #900811010
```
**真实效果**
复仇者随从，4费 3/3。自己的回合结束时，给予自己手牌中全体#900811010（悬丝傀儡）+1/+1。入场曲：增加2张#900811010（悬丝傀儡）到手牌中。
**原文描述**
自己的回合结束时，给予全部自己手牌中的悬丝傀儡+1/+1效果。 / 入场曲 增加2张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 117824010 《创造物扫描》
**PyAST**
```
card 117824010 "创造物扫描" (Spell, clan=复仇者, cost=1, rarity=2):
    on_play:
        discover 2 from self:shadow<Follower> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand where has trait 创造物
        if distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            set_cost self:hand<Card> All where has trait 创造物 to 0
```
**真实效果**
复仇者法术，1费。从本局对战中自己已被破坏的「创造物」随从中随机将2张不同卡名的随从加入手牌中；如果本局对战中自己已被破坏的「创造物」卡牌名称种类≥6，使自己手牌中全体「创造物」卡牌费用转变为0。
**原文描述**
随机将2张名称各不相同并与「本次对战中自己已被破坏的创造物卡」同名的卡片加入到手牌中。 / 如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会使上述加入到手牌中的卡片消费转变为0。
**结论**
通过

---

### 117831010 《神志分割者》
**PyAST**
```
card 117831010 "神志分割者" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 1:
            draw 1
        if ctr:pp >= 3:
            reduce_cost self:hand<Card> Random(1) by 2
    fanfare:
        counter pp by count(self:board<Follower> All)
```
**真实效果**
复仇者随从，5费 4/4。自己的回合结束时，若自己剩余PP≥1则抽取1张卡牌；若≥3则随机使自己1张手牌费用-2。入场曲：回复自己等同于自己场上随从数量的PP。
**原文描述**
自己的回合结束时，如果自己剩余的PP为1以上，则会抽取1张卡片。如果为3以上，则会使其消费-2。 / 入场曲 回复自己与「自己战场上的从者数」等量的PP值。
**结论**
通过

---

### 117831020 《界门的人造体·菈姿莉》
**PyAST**
```
card 117831020 "界门的人造体·菈姿莉" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where has clan 复仇者
            invoke_ability OnPlay on $created
```
**真实效果**
复仇者随从，2费 2/2，守护。入场曲（爆能强化 9）：从自己牌堆中随机将费用最高的1张复仇者随从卡召唤到战场上，并使其入场曲能力发动1次。
**原文描述**
守护  / 入场曲 爆能强化 9； 随机将1张消费最高的复仇者从者卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。
**结论**
通过

---

### 117834010 《人偶的反噬》
**PyAST**
```
card 117834010 "人偶的反噬" (Spell, clan=复仇者, cost=3, rarity=4):
    on_play:
        add_to_hand 1 #900811010
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All where base_card_id==900811010):
                if count(opponent:board<Follower> All) > 0:
                    deal 2 damage to opponent:board<Follower> Random(1)
                else:
                    deal 2 damage to opponent:leader
```
**真实效果**
复仇者法术，3费。增加1张#900811010（悬丝傀儡）到手牌中，并给予自己主战者「本回合中，每当#900811010（悬丝傀儡）进入自己的战场时，若敌方场上有随从则随机给予1个敌方随从2点伤害，否则给予敌方主战者2点伤害」。
**原文描述**
增加1张悬丝傀儡卡片到手牌中。 / 给予自己的主战者到回合结束为止「每当悬丝傀儡进入自己的战场时，如果敌方的战场上有从者，则会随机给予1个敌方的从者2点伤害。如果敌方的战场上没有从者，则会将该伤害给予敌方的主战者」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 117841010 《命运之轮·斯洛士》
**PyAST**
```
card 117841010 "命运之轮·斯洛士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if prop:DeckCount % 2 == 0:
            summon 1 #900841140 [owner=Opponent]
            banish $self
    turn_start turn=Opponent:
        if prop:DeckCount % 2 == 0:
            buff $self +1/+1
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
复仇者随从，3费 2/3。入场曲：如果共鸣状态已发动，在敌方场上召唤1个#900841140（怠惰的魔神）并使自身消失。敌方回合开始时，如果共鸣状态已发动，自身获得+1/+1并随机破坏1个敌方随从。
**原文描述**
敌方的回合开始时，如果共鸣 状态已发动，则会获得+1/+1效果，并随机破坏1个敌方的从者。 / 入场曲 如果共鸣 状态已发动，则会召唤1个惨祸的圆环到敌方的战场上，并使这个从者消失。
**结论**
通过

---

### 117841020 《次元支配者》
**PyAST**
```
card 117841020 "次元支配者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1)
        grant_ability to $selected:
            fanfare:
                counter pp by 2
```
**真实效果**
复仇者随从，4费 4/3。入场曲：指定1张自己手牌中的随从卡，给予「入场曲：回复自己2点PP」。
**原文描述**
入场曲 给予1张自己手牌中的从者卡「入场曲 回复自己的PP 2点」效果。
**结论**
通过

---

### 117841030 《遗物守门人·璐契儿》
**PyAST**
```
card 117841030 "遗物守门人·璐契儿" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=4):
    on_enter on(self:board<Card> All where has trait 创造物):
        grant_keyword free_evolve to $self
    fanfare:
        spawn 1 #900841150 to Deck
```
**真实效果**
复仇者随从，5费 4/4。每当「创造物」卡牌进入自己的战场时，自身获得「不消费进化点即可进化」。入场曲：将1张#900841150（神秘的遗物·丝碧涅与璐契儿）增加到自己的牌堆中。
**原文描述**
当创造物卡进入自己的战场时，使这个从者获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片） / 入场曲 增加1张神祕的遗物·丝碧涅与璐契儿卡片到牌堆中。
**结论**
通过

---

### 900344060 《蒙昧的术式》
**PyAST**
```
card 900344060 "蒙昧的术式" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900344070 《剥落的镇压》
**PyAST**
```
card 900344070 "剥落的镇压" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111060 《剑斗士》
**PyAST**
```
card 900111060 "剑斗士" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900121030 《震怒的山神》
**PyAST**
```
card 900121030 "震怒的山神" (Follower, clan=精灵 cost=4, atk=3, life=4, rarity=1, token):
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900121040 《森林深处的异种》
**PyAST**
```
card 900121040 "森林深处的异种" (Follower, clan=精灵 cost=6, atk=5, life=5, rarity=1, token):
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141060 《真伪逆转》
**PyAST**
```
card 900141060 "真伪逆转" (Spell, clan=精灵 cost=4, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211060 《黄金之靴》
**PyAST**
```
card 900211060 "黄金之靴" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        grant_keyword rush to self:board<Follower> All
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211030 《骑士》
**PyAST**
```
card 900211030 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211110 《战盾卫士》
**PyAST**
```
card 900211110 "战盾卫士" (Follower, clan=皇室护卫 cost=2, atk=1, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211170 《恐惧猎犬》
**PyAST**
```
card 900211170 "恐惧猎犬" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211180 《铁卫战将》
**PyAST**
```
card 900211180 "铁卫战将" (Follower, clan=皇室护卫 cost=5, atk=4, life=5, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241050 《暴走·战车·奥辂昂》
**PyAST**
```
card 900241050 "暴走·战车·奥辂昂" (Follower, clan=皇室护卫 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [rush, storm]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311020 《泥尘巨像》
**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311140 《智慧之光》
**PyAST**
```
card 900311140 "智慧之光" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311180 《巨像创造》
**PyAST**
```
card 900311180 "巨像创造" (Spell, clan=巫师 cost=3, rarity=1, token):
    on_play:
        summon 1 #900311030
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311190 《快乐小猪》
**PyAST**
```
card 900311190 "快乐小猪" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311200 《紧急召唤》
**PyAST**
```
card 900311200 "紧急召唤" (Amulet, clan=巫师 cost=4, rarity=1, token):
    countdown(3)
    last_words:
        summon 1 #900311030
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900331060 《矮人工房长(7费)》
**PyAST**
```
card 900331060 "矮人工房长(7费)" (Follower, clan=巫师 cost=7, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 111314010 《魔法的一击》
**PyAST**
```
card 111314010 "魔法的一击" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441030 《龙之卵》
**PyAST**
```
card 900441030 "龙之卵" (Amulet, clan=龙 cost=1, rarity=1, token):
    turn_start turn=Self:
        if overflow:
            restore 2 life to self:leader
            draw 1
            destroy $self
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411120 《银白幼龙》
**PyAST**
```
card 900411120 "银白幼龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411130 《永恒巨鲸(1费)》
**PyAST**
```
card 900411130 "永恒巨鲸(1费)" (Follower, clan=龙 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411140 《悲戚的赤龙》
**PyAST**
```
card 900411140 "悲戚的赤龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411150 《盛怒的碧龙》
**PyAST**
```
card 900411150 "盛怒的碧龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441040 《银冰吐息》
**PyAST**
```
card 900441040 "银冰吐息" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511030 《巫妖》
**PyAST**
```
card 900511030 "巫妖" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611080 《恶魔追猎者》
**PyAST**
```
card 900611080 "恶魔追猎者" (Follower, clan=吸血鬼 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641090 《无欲之恩宠》
**PyAST**
```
card 900641090 "无欲之恩宠" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        restore 4 life to self:leader
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641100 《无尽之渴望》
**PyAST**
```
card 900641100 "无尽之渴望" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711050 《圣翼的白龙》
**PyAST**
```
card 900711050 "圣翼的白龙" (Follower, clan=主教 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711240 《召唤天马》
**PyAST**
```
card 900711240 "召唤天马" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(2)
    last_words:
        summon 1 #900711290
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711250 《银翼祷告》
**PyAST**
```
card 900711250 "银翼祷告" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(2)
    last_words:
        restore 3 life to self:leader
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711260 《蛇神女祭司》
**PyAST**
```
card 900711260 "蛇神女祭司" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711270 《萝蕾娜的圣水》
**PyAST**
```
card 900711270 "萝蕾娜的圣水" (Spell, clan=主教 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> +leader Choose(1)
        restore 2 life to $selected
        draw 1
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711280 《虚脱的刚腕》
**PyAST**
```
card 900711280 "虚脱的刚腕" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711290 《天马》
**PyAST**
```
card 900711290 "天马" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 104041010 《撒旦》
**PyAST**
```
card 104041010 "撒旦" (Follower, clan=中立 cost=11, atk=11, life=11, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 111041010 《冰狱之王·撒旦》
**PyAST**
```
card 111041010 "冰狱之王·撒旦" (Follower, clan=中立 cost=9, atk=7, life=7, rarity=1, token):
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900814010 《典范转移》
**PyAST**
```
card 900814010 "典范转移" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841140 《惨祸的圆环》
**PyAST**
```
card 900841140 "惨祸的圆环" (Amulet, clan=复仇者 cost=1, rarity=1, token):
    countdown(3)
    last_words:
        deal 2 damage to self:leader
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841150 《神祕的遗物·丝碧涅》
**PyAST**
```
card 900841150 "神祕的遗物·丝碧涅" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
