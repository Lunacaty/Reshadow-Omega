# DOC 超越灾祸者（sv1-doc）全量检查报告

---
### 122011010 《净火的天使》
**PyAST**
```
card 122011010 "净火的天使" (Follower, clan=中立, cost=4, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
守护。入场曲：选择1个敌方从者或敌方主战者，对其造成2点伤害。
**原文描述**
守护
入场曲 给予敌方的主战者或1个敌方的从者2点伤害。
**结论**
通过

### 122011020 《青蛙演奏家》
**PyAST**
```
card 122011020 "青蛙演奏家" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=1):
    fanfare [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
            grant_keyword ward to $self
```
**真实效果**
入场曲：选择1个敌方从者，使其获得「无法攻击」直到敌方回合结束。爆能强化 5：自身获得+3/+3与守护。
**原文描述**
入场曲 使1个敌方的从者到敌方的回合结束为止无法进行攻击。
爆能强化 5； 获得+3/+3与守护 效果。
**结论**
通过

### 122014010 《天使的加护》
**PyAST**
```
card 122014010 "天使的加护" (Spell, clan=中立, cost=1, rarity=1):
    on_play [enhance(4)]:
        select self:board<Follower> Choose(1)
        grant_keyword ignore_guard to $selected
        if ctr:pp_at_play >= 4:
            buff $selected +3/+3
```
**真实效果**
选择1个己方从者，使其获得「无视守护」。爆能强化 4：使其获得+3/+3。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122021010 《新锐烟火师·玛薇菈》
**PyAST**
```
card 122021010 "新锐烟火师·玛薇菈" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=2):
    fanfare [enhance(6)]:
        deal 1 damage to opponent:board<Follower> All
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
```
**真实效果**
入场曲：对所有敌方从者造成1点伤害。爆能强化 6：自身获得「不消费EP即可进化」。
**原文描述**
入场曲 给予敌方的从者全体1点伤害。
爆能强化 6； 获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

### 122023010 《传说的古书》
**PyAST**
```
card 122023010 "传说的古书" (Amulet, clan=中立, cost=1, rarity=2):
    countdown(1)
    fanfare:
        advance_countdown $self by count(self:board<Follower> All)
    turn_end turn=Self:
        counter step on $self = 0
        restore 1 life to self:leader
        deal 2 damage to opponent:board<Follower> Random(1)
        buff self:board<Follower> Random(1) +3/+3
        deal 4 damage to opponent:leader
```
**真实效果**
倒数1。入场曲：使自身倒数减少己方场上从者数量。己方回合结束时：步骤计数归0，回复己方主战者1点生命，随机对1个敌方从者造成2点伤害，随机使1个己方从者+3/+3，对敌方主战者造成4点伤害。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对（PyAST中 turn_end 的 counter step on $self = 0 未见条件分支，疑似未完整实现阶梯效果）。

### 122031010 《传统烟火师·弗德》
**PyAST**
```
card 122031010 "传统烟火师·弗德" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if count(self:hand<Card> All where (has kind Spell or has kind Amulet)) > 0:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
```
**真实效果**
入场曲：对随机1个敌方从者与敌方主战者各造成2点伤害（进行1次；若己方手牌中有法术或护符，则进行2次）。
**原文描述**
入场曲 给予随机1个敌方的从者与敌方的主战者各2点伤害。此行动将进行1次。如果自己的手牌中有法术卡或护符卡，则会由原本的1次转变为2次。
**结论**
通过

### 122031020 《导引之钟·叮当天使》
**PyAST**
```
card 122031020 "导引之钟·叮当天使" (Follower, clan=中立, cost=2, atk=0, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
    last_words:
        draw 1
```
**真实效果**
守护。入场曲：自身获得「受到的所有伤害上限为0（减免至0）」效果（未限次数）。谢幕曲：抽1张牌。
**原文描述**
守护
入场曲 获得「使下一次受到的伤害转变为0」效果。
谢幕曲 抽取1张卡片。
**结论**
错误：PyAST 中 `damage_modifier TakenCap amount=0` 未限制为仅生效1次（下一次），导致变为永久免伤。

### 122033010 《灾祸的刻印》
**PyAST**
```
card 122033010 "灾祸的刻印" (Amulet, clan=中立, cost=1, rarity=3):
    countdown(3)
    on_destroy turn=Self max=1 on(self:board<Follower> All):
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 15:
            summon 1 #900041150
        else:
            summon 1 #900041160
```
**真实效果**
倒数3。己方回合中每回合限1次，当己方场上从者被破坏时：若本局己方被破坏的从者数>=15，召唤1个#900041150，否则召唤1个#900041160。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122041010 《朱庇特》
**PyAST**
```
card 122041010 "朱庇特" (Follower, clan=中立, cost=6, atk=4, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        draw 1
        if ctr:evolve_count >= 5:
            counter pp by 4
        else:
            counter pp by 2
        restore 4 life to self:leader
```
**真实效果**
守护。入场曲：选择1个敌方从者使其消失，抽1张牌，回复己方2点PP（若本局己方进化次数>=5，则改为回复4点PP），回复己方主战者4点生命。
**原文描述**
守护
入场曲 使1个敌方的从者消失。抽取1张卡片。回复自己的PP 2点。如果「这场对战中，自己的从者进化的次数」为5次以上，则会由原本的回复2点转变为回复4点。回复自己的主战者4点生命值。
**结论**
通过

### 122044010 《安稳的降临》
**PyAST**
```
card 122044010 "安稳的降临" (Spell, clan=中立, cost=3, rarity=4):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            summon 1 #900041170
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 20:
            summon 1 #900041180
            recover_ep 1
```
**真实效果**
选择1个敌方从者或护符并破坏。若本局己方被破坏的从者数>=10，召唤1个#900041170；若>=20，召唤1个#900041180并回复1点EP。
**原文描述**
破坏1个敌方的从者或1个敌方的护符。
如果本次对战中自己已被破坏的从者数为10个以上，则会召唤1个暗影突击者到战场上。如果为20个以上，则会额外再召唤1个暗影上将到战场上。回复自己的EP 1点。
**结论**
通过

### 122111010 《妖精的引领者》
**PyAST**
```
card 122111010 "妖精的引领者" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    crystallize #122111010 (cost=1):
        countdown(2)
        turn_end turn=Self:
            add_to_hand 1 #900111010
    fanfare:
        draw 1
        add_to_hand 1 #900111010
```
**真实效果**
结晶1：倒数2，己方回合结束时增加1张妖精(#900111010)到手牌。入场曲：抽1张牌，增加1张妖精(#900111010)到手牌。
**原文描述**
结晶 1； 倒数 2
自己的回合结束时，增加1张妖精卡片到手牌中。
----------
入场曲 抽取1张卡片。增加1张妖精卡片到手牌中。
**结论**
通过

### 122111020 《旋风枪士》
**PyAST**
```
card 122111020 "旋风枪士" (Follower, clan=精灵, cost=6, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare [enhance(8)]:
        buff $self +count(self:hand<Card> other All)/+count(self:hand<Card> other All)
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
```
**真实效果**
突进。入场曲：依己方其他手牌张数使自身获得+1/+1。爆能强化 8：自身获得疾驰。
**原文描述**
突进
入场曲 依「自己的手牌张数（不包含本卡片）」获得+1/+1效果。
爆能强化 8； 获得疾驰 效果。
**结论**
通过

### 122111030 《怠惰的树懒》
**PyAST**
```
card 122111030 "怠惰的树懒" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        restore 2 life to self:leader
        if ctr:pp_at_play >= 5:
            evolve $self
```
**真实效果**
入场曲：回复己方主战者2点生命。爆能强化 5：使自身进化。
**原文描述**
入场曲 回复自己的主战者2点生命值。
爆能强化 5； 使这个从者进化。
**结论**
通过

### 122114010 《妖精的芳香》
**PyAST**
```
card 122114010 "妖精的芳香" (Spell, clan=精灵, cost=5, rarity=1):
    on_play:
        counter before on $self = 0
        draw 4
        deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
抽4张牌，对随机1个敌方从者造成4点伤害（仅1次，未根据爆牌数重复）。
**原文描述**
抽取4张卡片。
随机给予1个敌方的从者4点伤害。此行动将进行X次。X为「因这张卡片的能力而未增加至手牌中，并弃置于墓场的卡片张数」。
**结论**
错误：PyAST 只执行了1次4点伤害，未实现「进行X次（X为因抽牌爆牌而弃置于墓场的卡片张数）」。

### 122121010 《保卫领域的狐耳战士》
**PyAST**
```
card 122121010 "保卫领域的狐耳战士" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            summon 2 #900141120
            evolve self:board<Follower> All where base_card_id==900141120
        else:
            summon 1 #900141120
            evolve $created
```
**真实效果**
入场曲：召唤1个#900141120并使其进化；若连击数>=3（含本卡），则改为召唤2个并使己方场上所有#900141120进化。
**原文描述**
入场曲 召唤1只守护仙狐到战场上。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的1只转变为2只。使上述从者进化。
**结论**
通过

### 122121020 《微风精灵》
**PyAST**
```
card 122121020 "微风精灵" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900111010
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            fanfare:
                evolve $self
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
突进。入场曲：增加1张妖精(#900111010)到手牌中；给予手牌中所有妖精(#900111010)「入场曲：使自身进化」与「己方回合结束时返回手牌」效果。
**原文描述**
突进
入场曲 增加1张妖精卡片到手牌中。给予该卡片「入场曲 使这个从者进化」与「自己的回合结束时返回手牌中」效果。
**结论**
错误：PyAST 对手牌中所有妖精赋予了能力，原文仅给予本次增加的那1张妖精。

### 122121030 《妖花捕食者》
**PyAST**
```
card 122121030 "妖花捕食者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where prop:Cost <= 1) > 0:
            select self:board<Follower> Choose(1) where prop:Cost <= 1
            bounce $selected
            buff $self +1/+0
            grant_keyword storm to $self
```
**真实效果**
入场曲：若己方场上有费用<=1的从者，选择其中1个返回手牌，自身获得+1/+0与疾驰。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122131010 《花叶之狐》
**PyAST**
```
card 122131010 "花叶之狐" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    aura:
        duplicate_hand_additions #900111010
```
**真实效果**
光环：每当增加妖精(#900111010)到手牌时，额外复制增加（翻倍）。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122131020 《疾风妖精》
**PyAST**
```
card 122131020 "疾风妖精" (Follower, clan=精灵, cost=1, atk=0, life=1, rarity=3):
    fanfare:
        add_to_hand 1 #900111010
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where base_card_id==900111010) damage to $selected
```
**真实效果**
入场曲：增加1张妖精(#900111010)到手牌中，选择1个敌方从者，对其造成等于己方手牌中妖精(#900111010)张数的伤害。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122134010 《奇迹的结实》
**PyAST**
```
card 122134010 "奇迹的结实" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        summon 1 #900111010
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 10:
            evolve $created
            restore 2 life to self:leader
            draw 1
        else:
            if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 5:
                evolve $created
```
**真实效果**
召唤1个妖精(#900111010)到场上。若本局己方被破坏的精灵从者数>=10，使其进化、回复己方主战者2点生命并抽1张牌；否则若>=5，使其进化。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122141010 《璀璨妖精》
**PyAST**
```
card 122141010 "璀璨妖精" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        if ctr:combo >= 3:
            buff self:board<Follower> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:board<Follower> All where base_card_id==900111010
```
**真实效果**
入场曲：选择1个其他己方从者使其获得+1/+1。若连击数>=3（含本卡），使己方场上所有妖精(#900111010)获得+1/+1与疾驰。
**原文描述**
入场曲 给予1个自己的其他从者+1/+1效果。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予自己的妖精全体+1/+1与疾驰 效果。
**结论**
通过

### 122141020 《死噬精灵》
**PyAST**
```
card 122141020 "死噬精灵" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    fuse: any:board All where base_card_id==900111010
    on_fuse:
        if ctr:fuse_count == 3:
            draw 3
        if ctr:fuse_count == 6:
            deal 6 damage to opponent:board<Follower> All
        if ctr:fuse_count == 9:
            restore 9 life to self:leader
    keywords: [bane]
    fanfare:
        if ctr:fuse_count >= 10:
            spawn 10 #900111010 to Deck [owner=Opponent]
```
**真实效果**
融合：场上任意妖精(#900111010)。融合时：若融合数==3则抽3张牌，==6则对所有敌方从者造成6点伤害，==9则回复己方主战者9点生命。必杀。入场曲：若融合数>=10，将10张妖精(#900111010)加入敌方牌堆。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对（另：PyAST 中 fuse 目标为 any:board，常规融合应为手牌）。

### 122141030 《藤蔓之王》
**PyAST**
```
card 122141030 "藤蔓之王" (Follower, clan=精灵, cost=8, atk=5, life=5, rarity=4):
    accelerate #122141030 (cost=1):
        on_play:
            draw 1
            spawn 1 #122141030 to Deck
    turn_start turn=Self:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 15:
            invoke_self
    keywords: [rush]
    fanfare:
        buff $self +3/+3
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
激奏1：抽1张牌，将1张#122141030加入己方牌堆。己方回合开始时：若本局己方被破坏的精灵从者数>=15，瞬念召唤自身。突进。入场曲：自身+3/+3，选择1个敌方从者破坏。
**原文描述**
激奏 1； 抽取1张卡片。增加1张藤蔓之王卡片到牌堆中。
----------
瞬念召唤 自己的回合开始时，如果本次对战中自己已离场的精灵从者数为15个以上，则会将1张此卡片由自己的牌堆召唤到战场上。
----------
突进
入场曲 获得+3/+3效果。破坏1个敌方的从者。
**结论**
错误：PyAST 瞬念召唤条件使用了 `DestroyedThisMatch`（已破坏），而原文为「已离场的精灵从者数为15个以上」。

### 122211010 《流水长枪手》
**PyAST**
```
card 122211010 "流水长枪手" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #122211010
```
**真实效果**
突进。攻击时：对所有敌方从者造成1点伤害。入场曲 爆能强化 7：召唤2个流水长枪手(#122211010)到场上。
**原文描述**
突进
攻击时 给予敌方的从者全体1点伤害。
入场曲 爆能强化 7； 召唤2个流水长枪手到战场上。
**结论**
通过

### 122211020 《齐力的骑兵》
**PyAST**
```
card 122211020 "齐力的骑兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 10:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            deal 1 damage to opponent:leader
```
**真实效果**
守护。入场曲：若协作>=10，选择1个敌方从者造成3点伤害，并对敌方主战者造成1点伤害。
**原文描述**
守护
入场曲 协作 10； 给予1个敌方的从者3点伤害，并给予敌方的主战者1点伤害。
**结论**
通过

### 122211030 《战术军犬》
**PyAST**
```
card 122211030 "战术军犬" (Follower, clan=皇室护卫, cost=6, atk=5, life=6, rarity=2):
    accelerate #122211030 (cost=2):
        on_play:
            add_to_hand 2 #900211270
    keywords: [rush, bane]
    fanfare:
        add_to_hand 2 #900211270
```
**真实效果**
激奏2：增加2张战犬(#900211270)到手牌。突进、必杀。入场曲：增加2张战犬(#900211270)到手牌。
**原文描述**
激奏 2； 增加2张战犬卡片到手牌中。
----------
突进
必杀
入场曲 增加2张战犬卡片到手牌中。
**结论**
通过

### 122214010 《战地传唤》
**PyAST**
```
card 122214010 "战地传唤" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        if ctr:rally >= 10:
            discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has clan 皇室护卫 and prop:Cost == 2)
            reduce_cost self:hand<Card> All where (has clan 皇室护卫 and prop:Cost == 2) by 1
        else:
            tutor self:deck<Follower> Random(1) where (has clan 皇室护卫 and prop:Cost == 2)
```
**真实效果**
若协作>=10，从牌堆中随机检索2张不同的2费皇室护卫从者加入手牌，并使手牌中所有2费皇室护卫卡牌费用-1；否则随机检索1张2费皇室护卫从者加入手牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122221010 《降星公主》
**PyAST**
```
card 122221010 "降星公主" (Follower, clan=皇室护卫, cost=4, atk=2, life=2, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            draw 2
```
**真实效果**
疾驰。攻击时：若本次攻击命中敌方主战者，抽2张牌。
**原文描述**
疾驰
自己的回合中，攻击并给予敌方的主战者伤害后，抽取2张卡片。
**结论**
通过

### 122221020 《刺剑贵族》
**PyAST**
```
card 122221020 "刺剑贵族" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
            draw 2
```
**真实效果**
入场曲 爆能强化 5：对随机1个敌方从者造成2点伤害（重复2次），并抽2张牌。
**原文描述**
入场曲 爆能强化 5； 给予2个敌方的从者各2点伤害。抽取2张卡片。
**结论**
错误：PyAST 为随机1个敌方从者造成2点伤害重复2次，原文为（选择）2个敌方从者各2点伤害。

### 122221030 《双剑骑士》
**PyAST**
```
card 122221030 "双剑骑士" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=1):
    strike:
        restore 2 life to self:leader
        counter pp by 2
    fanfare:
        if ctr:rally >= 7:
            evolve $self
```
**真实效果**
攻击时：回复己方主战者2点生命，回复2点PP。入场曲：若协作>=7，使自身进化。
**原文描述**
攻击时 回复自己的主战者2点生命值。回复自己的PP 2点。
入场曲 协作 7； 使这个从者进化。
**结论**
通过

### 122231010 《突击骑士》
**PyAST**
```
card 122231010 "突击骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_keyword rush to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
```
**真实效果**
入场曲：若己方场上有指挥官从者，自身获得突进与受到伤害上限为0（减免至0）；若己方场上有其他已进化从者，使自身进化。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122231020 《巨斧海盗》
**PyAST**
```
card 122231020 "巨斧海盗" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900211140
```
**真实效果**
入场曲：增加1张#900211140到手牌中。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122234010 《加冕仪式》
**PyAST**
```
card 122234010 "加冕仪式" (Spell, clan=皇室护卫, cost=7, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +7/+7
        grant_keyword ward to $selected
        grant_keyword untouchable to $selected
```
**真实效果**
选择1个己方从者，使其获得+7/+7、守护与「敌方的能力无法指定此卡片」。
**原文描述**
给予1个自己的从者+7/+7与守护 与「敌方的能力无法指定此卡片」效果。
**结论**
通过

### 122241010 《荣胜剑士》
**PyAST**
```
card 122241010 "荣胜剑士" (Follower, clan=皇室护卫, cost=7, atk=5, life=8, rarity=4):
    accelerate #122241010 (cost=2):
        on_play:
            summon 1 #900211260
            summon 1 #900211030
    keywords: [rush, max_attacks_per_turn(2)]
    aura:
        damage_modifier TakenDelta amount=3 mask=All reduce on self:leader
        damage_modifier TakenDelta amount=3 mask=All reduce on self:board<Follower> All
```
**真实效果**
激奏2：召唤1个#900211260与1个#900211030到场上。突进、1回合可攻击2次。光环：己方主战者与己方场上所有从者受到的所有伤害-3。
**原文描述**
激奏 2； 召唤1个重装骑士与1个骑士到战场上。
----------
突进
1回合中可进行2次攻击。
只要这个从者在战场上，给予自己的主战者与自己的从者全体及所有新进入自己战场的从者「受到的伤害-3」效果。
**结论**
通过

### 122241020 《灿金勇士》
**PyAST**
```
card 122241020 "灿金勇士" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        tutor self:deck<Spell> Random(1)
```
**真实效果**
入场曲：从己方牌堆随机检索1张法术卡加入手牌。
**原文描述**
入场曲 随机将1张法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

### 122244010 《黑白残局》
**PyAST**
```
card 122244010 "黑白残局" (Spell, clan=皇室护卫, cost=3, rarity=4):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900241060
            summon 1 #900241070
            evolve self:board<Follower> All where (base_card_id==900241060 or base_card_id==900241070)
        else:
            modes Choose(pick=1):
                option 1:
                    summon 1 #900241060
                option 2:
                    summon 1 #900241070
```
**真实效果**
抉择：召唤1个#900241060或1个#900241070。爆能强化 6：改为各召唤1个，并使己方场上所有#900241060与#900241070进化。
**原文描述**
·英勇之王·伊梅拉
·高雅女王·玛格娜丝
使1个命运抉择 所指定的从者进入战场。
爆能强化 6； 由原本的命运抉择 转变为各召唤1个到战场上。使上述从者进化。
**结论**
通过

### 122311010 《禁书库守卫》
**PyAST**
```
card 122311010 "禁书库守卫" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    crystallize #122311010 (cost=1):
        countdown(1)
    keywords: [cannot_destroy, untouchable]
    on_leave on($self):
        draw 1
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
结晶1：倒数1。无法被破坏、敌方能力无法指定。离场时：抽1张牌。入场曲：消耗1点土之印，选择1个敌方从者或敌方主战者造成3点伤害。
**原文描述**
结晶 1； 土之印； 蓄积 1
无法被能力破坏，并且敌方的能力无法指定此卡片。（蓄积 效果可以破坏这个护符）
离场时，抽取1张卡片。（变身除外）
----------
入场曲 土之秘术 给予敌方的主战者或1个敌方的从者3点伤害。
**结论**
错误：结晶1 原文为「土之印；蓄积 1」，PyAST 写成了 countdown(1)。

### 122311020 《黏土术师》
**PyAST**
```
card 122311020 "黏土术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #900311120
```
**真实效果**
守护。入场曲：召唤1个#900311120到场上。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122311030 《马纳历亚吊灯怪》
**PyAST**
```
card 122311030 "马纳历亚吊灯怪" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            select self:board<Follower> other Choose(1) where not is Evolved
            grant_keyword free_evolve to $selected
```
**真实效果**
入场曲：若己方牌堆张数>=21，随机使牌堆中2张卡消失；否则选择1个其他己方未进化从者，使其获得「不消费EP即可进化」。
**原文描述**
入场曲 如果自己牌堆中的卡片张数为21以上，则会随机使2张自己牌堆中的卡片消失。如果为20以下，则会使1个自己的其他「未进化从者」获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

### 122314010 《碎石魔弹》
**PyAST**
```
card 122314010 "碎石魔弹" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:earth_sigil >= 3:
            deal 5 damage to $selected
        else:
            deal 2 damage to $selected
        summon 1 #900311120
```
**真实效果**
选择1个敌方从者，若己方土之印>=3则造成5点伤害，否则造成2点伤害；召唤1个#900311120到场上。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122321010 《炸裂魔女》
**PyAST**
```
card 122321010 "炸裂魔女" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            deal 2 damage to opponent:leader
    fanfare:
        summon 1 #900311120
```
**真实效果**
敌方回合开始时：若己方土之印>=3，对敌方主战者造成2点伤害。入场曲：召唤1个#900311120到场上。
**原文描述**
敌方的回合开始时，如果自己战场上的蓄积 为3以上，则会给予敌方的主战者2点伤害。
入场曲 召唤1个大地之魔片到战场上。
**结论**
通过

### 122321020 《冰砖巨像》
**PyAST**
```
card 122321020 "冰砖巨像" (Follower, clan=巫师, cost=10, atk=6, life=6, rarity=2):
    accelerate #122321020 (cost=2):
        on_play:
            if ctr:earth_sigil > 0:
                pay earth_sigil(1):
                    draw 2
            else:
                draw 1
    keywords: [ward, untouchable]
    fanfare:
        summon 2 #122321020
```
**真实效果**
激奏2：若有土之印则消耗1点抽2张牌，否则抽1张牌。守护、敌方能力无法指定。入场曲：召唤2个冰砖巨像(#122321020)到场上。
**原文描述**
激奏 2； 抽取1张卡片。土之秘术 由原本的1张转变为2张。
----------
守护
敌方的能力无法指定此卡片。
入场曲 召唤2个冰砖巨像到战场上。
**结论**
通过

### 122324010 《反制魔法》
**PyAST**
```
card 122324010 "反制魔法" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
对随机1个敌方从者造成3点伤害。己方主战者获得「受到的所有伤害上限为0（减免至0）」效果（未限次数）。
**原文描述**
随机给予1个敌方的从者3点伤害。
给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
错误：PyAST 中 `damage_modifier TakenCap amount=0` 未限制为仅生效1次（下一次），导致变为永久免伤。

### 122331010 《魔幻奇猫》
**PyAST**
```
card 122331010 "魔幻奇猫" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=3):
    keywords: [rush]
    on_spellboost:
        if ctr:spellboost % 2 == 1:
            reduce_cost $self by 1
    aura:
        if ctr:spellboost % 2 == 0:
            buff $self +1/+0
    strike:
        draw 2
```
**真实效果**
突进。魔力增幅时：若增幅次数为奇数则费用-1。光环：若增幅次数为偶数则自身+1/+0。攻击时：抽2张牌。
**原文描述**
如果为奇数次的魔力增幅，则消费-1
如果为偶数次的魔力增幅，则+1/+0
突进
攻击时 抽取2张卡片。
**结论**
错误：PyAST 将偶数次魔力增幅的 +1/+0 写成了 `aura` 条件，而非 `on_spellboost` 永久累加。

### 122331020 《杰出的魔术师》
**PyAST**
```
card 122331020 "杰出的魔术师" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=3):
    fanfare:
        if ctr:earth_sigil >= 3:
            recover_ep 1
```
**真实效果**
入场曲：若己方土之印>=3，回复1点EP。
**原文描述**
入场曲 如果自己战场上的蓄积 为3以上，则会回复自己的EP 1点。
**结论**
通过

### 122334010 《想像的具现化》
**PyAST**
```
card 122334010 "想像的具现化" (Spell, clan=巫师, cost=7, rarity=3):
    on_play:
        draw 3
        set_cost self:hand<Card> Random(3) to 0 [dur=ThisTurn]
```
**真实效果**
抽3张牌，随机使己方手牌中3张卡到本回合结束为止费用变为0。
**原文描述**
抽取3张卡片。到回合结束为止，使其全数消费转变为0。
**结论**
错误：PyAST 写成了随机使3张手牌费用变为0，原文为使「抽到的这3张卡片」到回合结束为止消费转变为0。

### 122341010 《驭时巫师》
**PyAST**
```
card 122341010 "驭时巫师" (Follower, clan=巫师, cost=13, atk=4, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        if ctr:spellboost >= 13:
            recover_ep 1
```
**真实效果**
魔力增幅：自身费用-1。入场曲：若自身魔力增幅次数>=13，回复1点EP。
**原文描述**
魔力增幅 消费-1
入场曲 如果这张卡片的魔力增幅 次数为13次以上，则会回复自己的EP 1点。
**结论**
通过

### 122341020 《掠食巨像》
**PyAST**
```
card 122341020 "掠食巨像" (Follower, clan=巫师, cost=9, atk=7, life=7, rarity=4):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            reduce_cost $self by 3
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
敌方回合开始时：若己方土之印>=3，自身费用-3。入场曲：选择1个敌方从者破坏。
**原文描述**
敌方的回合开始时，如果自己战场上的蓄积 为3以上，则会使自己手牌中的这张卡片消费-3。
----------
（1）土之秘术 获得突进 效果。
（2）土之秘术 获得守护 效果。这个从者的生命值会回复至上限。
（3）土之秘术 给予敌方的主战者3点伤害。回复自己的主战者3点生命值。
自己的回合中，每当敌方的从者被破坏时，依序发动上述1种能力。上限数为3。
入场曲 破坏1个敌方的从者。
**结论**
错误：PyAST 漏掉了「自己的回合中，每当敌方的从者被破坏时，依序发动3种土之秘术能力（上限3次）」。

### 122341030 《卓绝的契约者》
**PyAST**
```
card 122341030 "卓绝的契约者" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=4):
    keywords: [storm]
    fanfare:
        if ctr:earth_sigil >= 7:
            summon 1 #900711160
    last_words:
        summon 1 #900311120
```
**真实效果**
疾驰。入场曲：若己方土之印>=7，召唤1个#900711160。谢幕曲：召唤1个#900311120。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122411010 《火炎龙斗士》
**PyAST**
```
card 122411010 "火炎龙斗士" (Follower, clan=龙, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
入场曲：使己方牌堆中所有龙族从者+0/+1。选择1张手牌舍弃，抽1张牌。
**原文描述**
入场曲 给予自己牌堆中全部的龙族从者卡+0/+1效果。舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

### 122411020 《崇敬的龙骑士》
**PyAST**
```
card 122411020 "崇敬的龙骑士" (Follower, clan=龙, cost=2, atk=2, life=3, rarity=1):
    keywords: [cannot_attack_leaders]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```
**真实效果**
无法攻击敌方主战者。入场曲 爆能强化 5：使自身进化。
**原文描述**
无法攻击敌方的主战者。
入场曲 爆能强化 5； 使这个从者进化。
**结论**
通过

### 122411030 《魔石巨蟹》
**PyAST**
```
card 122411030 "魔石巨蟹" (Follower, clan=龙, cost=10, atk=6, life=8, rarity=1):
    accelerate #122411030 (cost=2):
        on_play:
            select self:hand Choose(1)
            discard $selected
            draw 2
    keywords: [rush]
    fanfare:
        summon 1 #900441190
```
**真实效果**
激奏2：选择1张手牌舍弃，抽2张牌。突进。入场曲：召唤1个#900441190到场上。
**原文描述**
激奏 2； 舍弃1张自己的手牌。抽取2张卡片。
----------
突进
入场曲 召唤1只城塞巨蟹到战场上。
**结论**
通过

### 122414010 《龙之苏醒》
**PyAST**
```
card 122414010 "龙之苏醒" (Spell, clan=龙, cost=1, rarity=1):
    on_play [enhance(3)]:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if ctr:pp_at_play >= 3:
            draw 2
```
**真实效果**
使己方牌堆中所有龙族从者+0/+1。爆能强化 3：抽2张牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122421010 《海洋之灵》
**PyAST**
```
card 122421010 "海洋之灵" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=2):
    keywords: [ward]
    fanfare:
        counter X on $self = prop:Life($self)
        select opponent:board<Follower> Choose(1) where prop:Life <= ctr:X
        banish $selected
        if ctr:X <= 4:
            banish $self
```
**真实效果**
守护。入场曲：令X为自身生命值，选择1个生命值<=X的敌方从者使其消失；若X<=4，使自身消失。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122421020 《冰翼贤龙》
**PyAST**
```
card 122421020 "冰翼贤龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=2):
    fanfare:
        repeat 3 times:
            if overflow:
                modes Random(pick=1):
                    option 1:
                        buff $self +1/+1
                        grant_keyword ward to $self
                    option 2:
                        restore 3 life to self:leader
                    option 3:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    option 4:
                        draw 1
        if not overflow:
            repeat 2 times:
                modes Random(pick=1):
                    option 1:
                        buff $self +1/+1
                        grant_keyword ward to $self
                    option 2:
                        restore 3 life to self:leader
                    option 3:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    option 4:
                        draw 1
```
**真实效果**
入场曲：若觉醒则重复3次（否则2次）从4项能力中随机发动1项（+1/+1与守护 / 回3血 / 随机打敌方从者5伤 / 抽1牌）。
**原文描述**
入场曲 由「获得+1/+1与守护 效果」、「回复自己的主战者3点生命值」、「随机给予1个敌方的从者5点伤害」、「抽取1张卡片」之中，随机发动2种能力。如果觉醒 状态已发动，则会由原本的随机发动2种转变为3种。
**结论**
错误：PyAST 使用 repeat + Random(pick=1) 可能重复发动同一种能力，原文为随机发动2种（觉醒3种）不同能力。

### 122424010 《龙骑士的炎息》
**PyAST**
```
card 122424010 "龙骑士的炎息" (Spell, clan=龙, cost=7, rarity=4):
    on_play:
        counter X on $self = count(opponent:board<Follower> All where prop:Life <= 7)
        destroy opponent:board<Follower> All where prop:Life <= 7
        deal ctr:X damage to opponent:leader
```
**真实效果**
破坏所有生命值<=7的敌方从者，对敌方主战者造成等于破坏数量的伤害。
**原文描述**
破坏全部生命值为7以下的敌方从者。
给予敌方的主战者X点伤害。X为「这张卡片所破坏的敌方从者数」。
**结论**
通过

### 122431010 《辉饰幼龙》
**PyAST**
```
card 122431010 "辉饰幼龙" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if overflow:
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost >= 7
            grant_keyword rush to $created
```
**真实效果**
入场曲：若觉醒，从本局己方被破坏的原始费用>=7的从者中随机检索1张加入手牌，并使其获得突进。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122431020 《双牙龙人》
**PyAST**
```
card 122431020 "双牙龙人" (Follower, clan=龙, cost=7, atk=6, life=6, rarity=3):
    accelerate #122431020 (cost=2):
        on_play:
            select self:hand<Follower> Choose(1) where has clan 龙
            buff $selected +0/+2
            draw 1
    keywords: [rush]
    fanfare:
        reduce_cost self:hand<Follower> All where (has clan 龙 and has state Buffed) by 2
```
**真实效果**
激奏2：选择1张手牌中龙族从者使其+0/+2，抽1张牌。突进。入场曲：使手牌中所有受过增益的龙族从者费用-2。
**原文描述**
激奏 2； 给予1张自己手牌中的龙族从者卡+0/+2效果。抽取1张卡片。（手牌中有可指定的卡片时才可使用）
----------
突进
入场曲 使自己手牌中「生命值获得+效果的龙族从者卡」全部消费-2。
**结论**
通过

### 122434010 《贯穿的咆哮》
**PyAST**
```
card 122434010 "贯穿的咆哮" (Spell, clan=龙, cost=2, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) -> $t
        grant_keyword rush to $t
        grant_ability to $t:
            strike:
                if not is CurrentAttackHitLeader($trigger):
                    deal ((prop:Attack($self) + 1) / 2) damage to opponent:leader
        if prop:Cost($t) >= 7:
            damage_modifier TakenCap amount=0 mask=All reduce on $t
```
**真实效果**
选择1个己方从者使其获得突进与「攻击从者时，对敌方主战者造成(自身攻击力+1)/2点伤害」；若目标费用>=7，使其受到的所有伤害上限变为0。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122441010 《烈焰之龙》
**PyAST**
```
card 122441010 "烈焰之龙" (Follower, clan=龙, cost=7, atk=3, life=5, rarity=4):
    accelerate #122441010 (cost=3):
        on_play:
            gain_max_pp 1
    strike:
        deal 5 damage to opponent:board<Follower> All
        buff $self +5/+0 [dur=ThisTurn]
    fanfare:
        if count(self:hand<Card> other All) <= 3:
            evolve $self
        draw 2
```
**真实效果**
激奏3：己方PP最大值+1。攻击时：对所有敌方从者造成5点伤害，自身本回合+5/+0。入场曲：若己方其他手牌<=3张，使自身进化；抽2张牌。
**原文描述**
激奏 3； 使自己的PP最大值+1。
----------
攻击时 给予敌方的从者全体5点伤害。到回合结束为止获得+5/+0效果。
入场曲 如果自己手牌中的卡片张数为3以下（不包含本卡片），则会使这个从者进化。抽取2张卡片。
**结论**
通过

### 122441020 《天威的龙巫女》
**PyAST**
```
card 122441020 "天威的龙巫女" (Follower, clan=龙, cost=2, atk=1, life=1, rarity=4):
    keywords: [ward]
    fanfare:
        if prop:Life($self) >= 3:
            grant_keyword free_evolve to $self
```
**真实效果**
守护。入场曲：若自身生命值>=3，自身获得「不消费EP即可进化」。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122441030 《暴戾龙人》
**PyAST**
```
card 122441030 "暴戾龙人" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if overflow:
            counter pp by 2
```
**真实效果**
疾驰。入场曲：若觉醒，回复2点PP。
**原文描述**
疾驰
入场曲 如果觉醒 状态已发动，则会回复自己的PP 2点。
**结论**
通过

### 122511010 《白骨赞美者》
**PyAST**
```
card 122511010 "白骨赞美者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                summon 1 #900511010
            buff self:board<Follower> All where base_card_id==900511010 +1/+1
            evolve self:board<Follower> All where (base_card_id==900511010 and not is Evolved)
        else:
            summon 1 #900511010
            buff self:board<Follower> All where base_card_id==900511010 +1/+1
```
**真实效果**
入场曲：召唤1个骷髅士兵(#900511010)并使己方场上所有骷髅士兵+1/+1。爆能强化 7：改为召唤3个，并使己方未进化的骷髅士兵全部进化。
**原文描述**
入场曲 召唤1个骷髅士兵到战场上。给予全部自己的骷髅士兵+1/+1效果。
爆能强化 7； 由原本的1个转变为3个。使自己未进化的骷髅士兵全部进化。
**结论**
通过

### 122511020 《恶灵剑士》
**PyAST**
```
card 122511020 "恶灵剑士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        summon 1 #900511020
        grant_keyword free_evolve to $created
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
入场曲：召唤1个怨灵(#900511020)到场上，使其获得「不消费EP即可进化」。爆能强化 6：自身+1/+1并获得疾驰。
**原文描述**
入场曲 召唤1个怨灵到战场上。给予该从者「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
爆能强化 6； 获得+1/+1与疾驰 效果。
**结论**
通过

### 122511030 《骷髅盗贼》
**PyAST**
```
card 122511030 "骷髅盗贼" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    clash:
        summon 1 #900511010
    fanfare:
        pay shadow(4):
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
交战时：召唤1个骷髅士兵(#900511010)到场上。入场曲：死灵术 4：自身获得突进与必杀。
**原文描述**
交战时 召唤1个骷髅士兵到战场上。
入场曲 死灵术 4； 获得突进 与必杀 效果。
**结论**
通过

### 122514010 《亡骨奔腾》
**PyAST**
```
card 122514010 "亡骨奔腾" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play:
        pay shadow(6):
            summon 2 #900511030
            grant_keyword storm to self:board<Follower> All where base_card_id==900511030
        if ctr:shadow < 6:
            summon 1 #900511030
            grant_keyword storm to $created
```
**真实效果**
召唤1个僵尸(#900511030)到场上并使其获得疾驰；死灵术 6：改为召唤2个并使己方场上所有僵尸获得疾驰。
**原文描述**
召唤1个僵尸到战场上。给予该从者疾驰 效果。
死灵术 6； 由原本的1个转变为2个。
**结论**
通过

### 122521010 《怨恨收集者》
**PyAST**
```
card 122521010 "怨恨收集者" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        select self:hand<Spell> Choose(1) where prop:BaseCost <= 6
        set_cost $selected to 0 [dur=ThisTurn]
```
**真实效果**
入场曲：选择1张手牌中原始费用<=6的法术卡，使其到本回合结束为止费用变为0。
**原文描述**
入场曲 到回合结束为止，使1张自己手牌中「原始消费为6以下的法术卡」消费转变为0。
**结论**
通过

### 122521020 《静谧的守墓者》
**PyAST**
```
card 122521020 "静谧的守墓者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    on_necromancy turn=Self max=1 on(self:leader):
        gain_shadows 4
    fanfare:
        gain_shadows 1
```
**真实效果**
己方回合中每回合限1次，当自己发动死灵术时，墓场+4。入场曲：墓场+1。
**原文描述**
当自己发动死灵术 时，使自己的墓场+4。（每个自己的回合仅限发动1次）
入场曲 自己的墓场+1。
**结论**
通过

### 122524010 《活尸的来访》
**PyAST**
```
card 122524010 "活尸的来访" (Spell, clan=死灵术士, cost=5, rarity=2):
    on_play:
        reanimate(6)
        draw 3
        gain_shadows 3
```
**真实效果**
亡者召还 6，抽3张牌，墓场+3。
**原文描述**
亡者召还 6
抽取3张卡片。自己的墓场+3。
**结论**
通过

### 122531010 《丧尸犬》
**PyAST**
```
card 122531010 "丧尸犬" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 122531010) >= 3:
            evolve $self
    last_words:
        add_to_hand 1 #122531010
```
**真实效果**
入场曲：若本局己方使用过的丧尸犬(#122531010)数量>=3，使自身进化。谢幕曲：增加1张丧尸犬(#122531010)到手牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122531020 《诅咒制造家·丝姞》
**PyAST**
```
card 122531020 "诅咒制造家·丝姞" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=3):
    turn_start zone=Deck turn=Self if ctr:necromancy_total >= 10:
        invoke_self
    on_enter on($self):
        evolve $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -0/-6
```
**真实效果**
己方回合开始时：若本局己方发动的死灵术合计>=10，从牌堆瞬念召唤自身。进入战场时：使自身进化。入场曲：选择1个敌方从者使其-0/-6。
**原文描述**
瞬念召唤 自己的回合开始时，如果「这场对战中，自己已发动的死灵术 合计数值」为10以上，则会将1张此卡片由自己的牌堆召唤到战场上。
----------
因能力进入战场时，使这个从者进化。
入场曲 给予1个敌方的从者-0/-6效果。（生命值最大值为0以下的从者将会被破坏）
**结论**
通过

### 122534010 《不死者溃击》
**PyAST**
```
card 122534010 "不死者溃击" (Spell, clan=死灵术士, cost=5, rarity=3):
    on_play:
        deal 4 damage to opponent:board<Follower> All
        if ctr:shadow >= 6:
            pay shadow(6):
                summon 2 #900511030
```
**真实效果**
对所有敌方从者造成4点伤害。死灵术 6：召唤2个巫妖(#900511030)到场上。
**原文描述**
给予敌方的从者全体4点伤害。
死灵术 6； 召唤2个巫妖到战场上。
**结论**
通过

### 122541010 《死骸突袭者》
**PyAST**
```
card 122541010 "死骸突袭者" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [storm]
    on_destroy turn=Self max=10 on(opponent:board<Follower> All):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
己方回合中每当己方从者进化时，自身费用-1。疾驰。己方回合中每当敌方从者被破坏时（每回合上限10次），对所有敌方从者与敌方主战者各造成1点伤害。入场曲：选择1个敌方从者破坏。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费-1。
----------
疾驰
自己的回合中，每当敌方的从者被破坏时，给予敌方的主战者与敌方的从者全体1点伤害。1回合内的上限为10次。
入场曲 破坏1个敌方的从者。
**结论**
通过

### 122541020 《狂气收割者》
**PyAST**
```
card 122541020 "狂气收割者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=4):
    keywords: [bane]
    last_words:
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare:
        pay shadow(6):
            grant_keyword free_evolve to $self
```
**真实效果**
必杀。谢幕曲：直到敌方回合结束为止，己方主战者获得「受到的伤害上限为3」。入场曲 死灵术 6：自身获得「不消费EP即可进化」。
**原文描述**
必杀
谢幕曲 到下个自己的回合开始为止，给予自己的主战者「受到的伤害如果为4以上，则会转变为3」效果。
入场曲 死灵术 6； 获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

### 122541030 《科尔努诺丝》
**PyAST**
```
card 122541030 "科尔努诺丝" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
入场曲：葬送1张牌；若葬送成功，抽1张牌。
**原文描述**
入场曲 如果葬送 已发动，则会抽取1张卡片。
入场曲 如果「这场对战中，自己已发动的死灵术 合计数值」为20以上，则会发动亡者召还 10
**结论**
错误：PyAST 漏掉了「本局已发动死灵术合计>=20时，发动亡者召还 10」的入场曲效果。

### 122611010 《强欲的恶魔使者》
**PyAST**
```
card 122611010 "强欲的恶魔使者" (Follower, clan=吸血鬼, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900611160
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword bane to $created
```
**真实效果**
入场曲：召唤1个恶魔(#900611160)到场上；若渴望状态已发动（本回合从牌堆加入手牌>=2），使其获得必杀。
**原文描述**
入场曲 召唤1个恶魔到战场上。如果渴望 状态已发动，则会给予该从者必杀 效果。
**结论**
通过

### 122611020 《恶魔士兵》
**PyAST**
```
card 122611020 "恶魔士兵" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
入场曲：若复仇状态已发动，自身+2/+2并选择1个敌方从者破坏。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+2/+2效果，并破坏1个敌方的从者。
**结论**
通过

### 122611030 《铁球巨魔》
**PyAST**
```
card 122611030 "铁球巨魔" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=1):
    accelerate #122611030 (cost=1):
        on_play:
            deal 1 damage to self:leader
            deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        deal 4 damage to opponent:leader
        repeat 2 times:
            deal 6 damage to opponent:board<Follower> Random(1)
```
**真实效果**
激奏1：对己方主战者造成1点伤害，随机对1个敌方从者造成3点伤害。入场曲：对敌方主战者造成4点伤害，对随机1个敌方从者造成6点伤害（重复2次）。
**原文描述**
激奏 1； 给予自己的主战者1点伤害。随机给予1个敌方的从者3点伤害。
----------
入场曲 给予敌方的主战者4点伤害。随机给予2个敌方的从者6点伤害。
**结论**
通过

### 122613010 《鲜血项链》
**PyAST**
```
card 122613010 "鲜血项链" (Amulet, clan=吸血鬼, cost=1, rarity=1):
    countdown(1)
    fanfare:
        deal 1 damage to self:leader
    last_words:
        draw 1
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            restore 3 life to self:leader
```
**真实效果**
倒数1。入场曲：对己方主战者造成1点伤害。谢幕曲：抽1张牌；若处于复仇或狂乱状态，回复己方主战者3点生命。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122621010 《恶魔千金》
**PyAST**
```
card 122621010 "恶魔千金" (Follower, clan=吸血鬼, cost=5, atk=3, life=3, rarity=2):
    accelerate #122621010 (cost=2):
        on_play:
            deal 1 damage to self:leader
            summon 1 #900611160
    on_enter on(self:board<Follower> All where base_card_id==900611160):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        if ctr:wrath >= 7:
            repeat 3 times:
                summon 1 #900611160
        else:
            summon 1 #900611160
```
**真实效果**
激奏2：对己方主战者造成1点伤害，召唤1个恶魔(#900611160)。每当恶魔进入己方战场时，对敌方主战者造成1点伤害并回复己方主战者1点生命。入场曲：召唤1个恶魔（若狂乱则改为3个）。
**原文描述**
激奏 2； 给予自己的主战者1点伤害。召唤1个恶魔到战场上。
----------
每当恶魔进入自己的战场时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。
入场曲 召唤1个恶魔到战场上。如果狂乱 状态已发动，则会由原本的1个转变为3个。
**结论**
通过

### 122621020 《蛊惑之魔狼》
**PyAST**
```
card 122621020 "蛊惑之魔狼" (Follower, clan=吸血鬼, cost=7, atk=1, life=1, rarity=2):
    accelerate #122621020 (cost=1):
        on_play:
            deal 1 damage to self:leader
            summon 1 #122621020
    keywords: [rush, bane]
    fanfare:
        restore 5 life to self:leader
        summon 2 #122621020
```
**真实效果**
激奏1：对己方主战者造成1点伤害，召唤1个蛊惑之魔狼(#122621020)。突进、必杀。入场曲：回复己方主战者5点生命，召唤2个蛊惑之魔狼(#122621020)。
**原文描述**
自己的本回合中，如果自己的主战者已受到伤害，则可发动激奏 效果。
激奏 1； 给予自己的主战者1点伤害。召唤1只蛊惑之魔狼到战场上。
----------
突进
必杀
入场曲 回复自己的主战者5点生命值。召唤2只蛊惑之魔狼到战场上。
**结论**
错误：PyAST 漏掉了激奏1的前置条件「本回合中自己的主战者已受到伤害」。

### 122621030 《狂舞的兽人》
**PyAST**
```
card 122621030 "狂舞的兽人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
入场曲：下个己方回合开始时，抽1张牌。
**原文描述**
入场曲 下个自己的回合开始时，抽取1张卡片。
**结论**
通过

### 122631010 《猩红吸血鬼》
**PyAST**
```
card 122631010 "猩红吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=4, life=5, rarity=3):
    fanfare:
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
入场曲：对所有敌方从者与敌方主战者造成4点伤害；直到敌方回合结束为止，己方主战者发动复仇状态。
**原文描述**
入场曲 给予敌方的主战者与敌方的从者全体4点伤害。到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。
**结论**
错误：PyAST 复仇状态持续时间为 `UntilEndOfOpponentTurn`（到敌方回合结束），原文为「到下个自己的回合结束为止」。

### 122631020 《幽暗蝙蝠》
**PyAST**
```
card 122631020 "幽暗蝙蝠" (Follower, clan=吸血鬼, cost=4, atk=1, life=5, rarity=3):
    keywords: [bane, ward]
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            draw 1
            counter pp by 1
        if ctr:wrath >= 7:
            draw 1
            counter pp by 1
        if is Vengeance(self:leader):
            draw 1
            counter pp by 1
```
**真实效果**
必杀、守护。入场曲：若渴望则抽1牌回1PP；若狂乱则抽1牌回1PP；若复仇则抽1牌回1PP。
**原文描述**
必杀
守护
入场曲 如果渴望 状态已发动，则会抽取1张卡片。回复自己的PP 1点。如果狂乱 状态已发动，则会抽取1张卡片。回复自己的PP 1点。如果复仇 状态已发动，则会抽取1张卡片。回复自己的PP 1点。
**结论**
通过

### 122634010 《暗黑指令》
**PyAST**
```
card 122634010 "暗黑指令" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        draw 2
        if not is Vengeance(self:leader):
            deal 1 damage to self:leader
        if ctr:wrath < 7:
            deal 1 damage to self:leader
```
**真实效果**
抽2张牌；若未处于复仇状态，对己方主战者造成1点伤害；若未处于狂乱状态，对己方主战者造成1点伤害。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122641010 《暗黑帝王》
**PyAST**
```
card 122641010 "暗黑帝王" (Follower, clan=吸血鬼, cost=7, atk=5, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    keywords: [cannot_destroy]
    clash:
        deal 3 damage to $opposing
    fanfare:
        destroy opponent:board<Follower> Random(2)
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            evolve $self
            restore 5 life to self:leader
    last_words:
        deal 5 damage to self:leader
        deal 5 damage to opponent:leader
```
**真实效果**
因能力受到的伤害上限为0。无法被破坏。交战时：对交战的敌方从者造成3点伤害。入场曲：随机破坏2个敌方从者；若复仇或狂乱状态已发动，使自身进化并回复己方主战者5点生命。谢幕曲：对双方主战者各造成5点伤害。
**原文描述**
使因能力所受到的伤害转变为0。无法被能力破坏。（攻击所给予的伤害可以破坏这个从者）
交战时 给予与这个从者交战的敌方从者3点伤害。
入场曲 破坏2个敌方的从者。如果复仇 状态或狂乱 状态已发动，则会使这个从者进化。回复自己的主战者5点生命值。
谢幕曲 给予双方的主战者各5点伤害。
**结论**
通过

### 122641020 《夜空吸血鬼》
**PyAST**
```
card 122641020 "夜空吸血鬼" (Follower, clan=吸血鬼, cost=3, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900611010):
        grant_keyword storm to $trigger
        if ctr:wrath >= 7:
            grant_keyword bane to $trigger
            grant_keyword drain to $trigger
        else:
            deal 1 damage to self:leader
    fanfare:
        summon 2 #900611010
        if ctr:pp >= 7:
            add_to_hand 1 #120641020
```
**真实效果**
每当丛林蝙蝠(#900611010)进入己方战场时，使其获得疾驰；若狂乱状态已发动，使其获得必杀与吸血，否则对己方主战者造成1点伤害。入场曲：召唤2个丛林蝙蝠；若剩余PP>=7，增加1张#120641020到手牌。
**原文描述**
每当丛林蝙蝠进入自己的战场时，给予该从者疾驰 效果。如果狂乱 状态已发动，则会额外再给予必杀 与吸血 效果。如果狂乱 状态未发动，则会给予自己的主战者1点伤害。
入场曲 召唤2只丛林蝙蝠到战场上。如果自己剩余的PP为7以上，则会增加1张噬闇巨蝠卡片到手牌中。
**结论**
通过

### 122641030 《嗜血邪魔》
**PyAST**
```
card 122641030 "嗜血邪魔" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    turn_start turn=Self:
        if ctr:evolve_count >= 6:
            invoke_self
    keywords: [storm, drain]
    strike:
        if is Vengeance(self:leader):
            deal 8 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
己方回合开始时：若本局己方进化次数>=6，瞬念召唤自身。疾驰、吸血。攻击时：对所有敌方从者造成2点伤害（若复仇状态已发动，改为8点）。
**原文描述**
瞬念召唤 自己的回合开始时，如果「这场对战中，自己的从者进化的次数」为6次以上，则会将1张此卡片由自己的牌堆召唤到战场上。
----------
疾驰
吸血
攻击时 给予敌方的从者全体2点伤害。如果复仇 状态已发动，则会由原本的2点伤害转变为8点伤害。
**结论**
通过

### 122711010 《闪耀的修女》
**PyAST**
```
card 122711010 "闪耀的修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
入场曲：若己方场上有>=2个护符，选择1个敌方从者造成4点伤害。
**原文描述**
入场曲 如果自己战场上的护符数为2以上，则会给予1个敌方的从者4点伤害。
**结论**
通过

### 122711020 《唤风翼人》
**PyAST**
```
card 122711020 "唤风翼人" (Follower, clan=主教, cost=7, atk=4, life=5, rarity=2):
    crystallize #122711020 (cost=1):
        countdown(4)
        last_words:
            summon 1 #122711020
    keywords: [ward]
    on_enter turn=Self max=1 on(self:board<Amulet> All):
        restore 3 life to self:leader
    fanfare:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost <= 5
```
**真实效果**
结晶1：倒数4，谢幕曲：召唤1个唤风翼人(#122711020)。守护。己方回合中每回合限1次，当护符进入己方战场时，回复己方主战者3点生命。入场曲：从牌堆随机召唤1张费用<=5的护符到场上。
**原文描述**
结晶 1； 倒数 4
谢幕曲 召唤1个唤风翼人到战场上。
----------
守护
当护符进入自己的战场时，回复自己的主战者3点生命值，此效果每个自己的回合仅限发动1次。
入场曲 随机将1张消费为5以下的护符卡，由自己的牌堆召唤到战场上。
**结论**
通过

### 122711030 《圣洁红鹤》
**PyAST**
```
card 122711030 "圣洁红鹤" (Follower, clan=主教, cost=5, atk=1, life=5, rarity=1):
    keywords: [storm]
    clash:
        deal 3 damage to $opposing
```
**真实效果**
疾驰。交战时：对交战的敌方从者造成3点伤害。
**原文描述**
疾驰
交战时 给予与这个从者交战的敌方从者3点伤害。
**结论**
通过

### 122714010 《不屈的祷告》
**PyAST**
```
card 122714010 "不屈的祷告" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
        if count(self:board<Amulet> All) >= 2:
            draw 2
        else:
            draw 1
```
**真实效果**
回复己方主战者与己方所有从者1点生命。若己方场上有>=2个护符，抽2张牌，否则抽1张牌。
**原文描述**
回复自己的主战者与自己的从者全体1点生命值。
抽取1张卡片。如果自己战场上的护符数为2以上，则会由原本的1张转变为2张。
**结论**
通过

### 122721010 《隐秘的代行者》
**PyAST**
```
card 122721010 "隐秘的代行者" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=2):
    crystallize #122721010 (cost=2):
        countdown(2)
        fanfare:
            draw 1
        last_words:
            destroy opponent:board<Follower> Random(1)
    fanfare:
        pass
    last_words:
        destroy opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
结晶2：倒数2，入场曲：抽1张牌，谢幕曲：随机破坏1个敌方从者。本体入场曲：无。谢幕曲：随机破坏1个敌方从者，抽1张牌。
**原文描述**
结晶 2； 倒数 2
入场曲 抽取1张卡片。
谢幕曲 随机破坏1个敌方的从者。
----------
入场曲 谢幕曲 随机破坏1个敌方的从者。抽取1张卡片。
**结论**
错误：PyAST 中本体 `fanfare: pass`，未实现入场曲效果。

### 122721020 《虹蛇》
**PyAST**
```
card 122721020 "虹蛇" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:board<Follower> other All where has ward) > 0:
            evolve $self
```
**真实效果**
守护。己方回合结束时：若己方场上有其他守护从者，使自身进化。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122723010 《咏唱：天降援助》
**PyAST**
```
card 122723010 "咏唱：天降援助" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(4)
    turn_start turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            advance_countdown $self by 1
    last_words:
        summon 1 #900711060
        summon 1 #900711020
```
**真实效果**
倒数4。己方回合开始时：若己方EP>敌方EP，使自身倒数减少1。谢幕曲：召唤1个#900711060与1个#900711020。
**原文描述**
倒数 4
自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。（若该回合尚未进化解禁，则剩余EP为0）
谢幕曲 召唤1只壮丽大神隼与1只圣炎猛虎到战场上。
**结论**
通过

### 122731010 《祸殃之女》
**PyAST**
```
card 122731010 "祸殃之女" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=3):
    on_destroy turn=Self max=1 on(self:board<Amulet> All):
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Follower> Random(1) where has accelerate
            option 2:
                tutor self:deck<Amulet> Random(1) where has state HasCountdown
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
己方回合中每回合限1次，当己方场上护符被破坏时，抉择：从牌堆随机检索1张具有激奏的从者 / 从牌堆随机检索1张具有倒数的护符。入场曲：选择1个己方护符使其倒数减少1。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122731020 《奇迹的笑声·加尔蜜亚》
**PyAST**
```
card 122731020 "奇迹的笑声·加尔蜜亚" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        if count(self:board<Card> All) == 5:
            evolve $self
        else:
            if count(self:board<Card> All) >= 3:
                draw 1
```
**真实效果**
守护。入场曲：若己方场上卡牌数==5，使自身进化；否则若>=3，抽1张牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122733010 《狮子的圣域》
**PyAST**
```
card 122733010 "狮子的圣域" (Amulet, clan=主教, cost=1, rarity=3):
    countdown(2)
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            draw 1
            counter pp by 1
    last_words:
        grant_ability to opponent:board<Follower> Random(1):
            last_words:
                deal prop:BaseAttack($self) damage to self:leader
```
**真实效果**
倒数2。入场曲：若己方EP>敌方EP，抽1张牌并回复1点PP。谢幕曲：给予随机1个敌方从者「谢幕曲：对己方主战者造成等于自身原始攻击力的伤害」。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122741010 《灾祸之神》
**PyAST**
```
card 122741010 "灾祸之神" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=4):
    crystallize #122741010 (cost=1):
        countdown(10)
        on_play on(self:hand<Amulet> All):
            advance_countdown $self by 1
        last_words:
            summon 1 #122741010
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #122741010
                evolve $created
                lose_this_ability
```
**真实效果**
结晶1：倒数10，每当使用己方护符时使自身倒数减少1，谢幕曲：召唤1个灾祸之神(#122741010)。本体谢幕曲：给予己方主战者「下个己方回合开始时召唤1个灾祸之神并使其进化，而后失去此能力」（未限叠加）。
**原文描述**
结晶 1； 倒数 10
每当自己使用护符时，使这个护符减少1回合倒数。
谢幕曲 召唤1个灾祸之神到战场上。
----------
谢幕曲 给予自己的主战者「下个自己的回合开始时，召唤1个灾祸之神到战场上，并使其进化。而后失去此能力」效果。主战者无法重复叠加此效果。
**结论**
错误：PyAST 未限制主战者能力「无法重复叠加此效果」。

### 122741020 《圣辉女剑士》
**PyAST**
```
card 122741020 "圣辉女剑士" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    keywords: [cannot_evolve_with_ep, ward]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            add_to_hand 1 #900711370
            if ctr:evolve_count >= 5:
                counter pp by 5
```
**真实效果**
无法使用EP进化、守护。入场曲 爆能强化 8：增加1张#900711370到手牌；若本局己方进化次数>=5，回复5点PP。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化）
守护
入场曲 爆能强化 8； 增加1张圣女的号令卡片到手牌中。如果「这场对战中，自己的从者进化的次数」为5次以上，则会回复自己的PP 5点。
**结论**
通过

### 122741030 《光耀圣狮》
**PyAST**
```
card 122741030 "光耀圣狮" (Follower, clan=主教, cost=6, atk=0, life=6, rarity=4):
    keywords: [bane]
    aura:
        damage_modifier TakenDelta amount=999 mask=Attack reduce on $self
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            destroy $selected
            evolve $self
```
**真实效果**
必杀。光环：自身因攻击受到的伤害-999。入场曲：若己方场上有护符，选择1个破坏并使自身进化。
**原文描述**
必杀
使因攻击所受到的伤害转变为0。（能力给予的伤害不受影响）
入场曲 如果自己的战场上有护符，则会破坏其中1个护符，并使这个从者进化。
**结论**
通过

### 122811010 《智慧人造体》
**PyAST**
```
card 122811010 "智慧人造体" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        spawn_copy 1 of self:hand<Card> First(1) to Hand
```
**真实效果**
入场曲：将1张己方手牌中最先持有的卡片的复制加入手牌。
**原文描述**
入场曲 增加1张与「自己的手牌中最先持有的卡片」同名的卡片到手牌中。
**结论**
通过

### 122811020 《年幼的操线手》
**PyAST**
```
card 122811020 "年幼的操线手" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
入场曲：增加1张悬丝傀儡(#900811010)到手牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122811030 《魔铜守卫》
**PyAST**
```
card 122811030 "魔铜守卫" (Follower, clan=复仇者, cost=9, atk=6, life=6, rarity=1):
    fanfare:
        destroy any:board<Follower> other Random(3)
```
**真实效果**
入场曲：随机破坏场上其他3个从者。
**原文描述**
入场曲 随机破坏3个其他的从者。
**结论**
通过

### 122814010 《改良实验》
**PyAST**
```
card 122814010 "改良实验" (Spell, clan=复仇者, cost=0, rarity=1):
    on_play:
        add_to_hand 1 #900811280
```
**真实效果**
增加1张#900811280到手牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122821010 《伪相操偶师》
**PyAST**
```
card 122821010 "伪相操偶师" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811280
```
**真实效果**
入场曲：增加1张改良型·悬丝傀儡(#900811280)到手牌。
**原文描述**
入场曲 增加1张改良型·悬丝傀儡卡片到手牌中。
**结论**
通过

### 122821020 《铁翼探险家》
**PyAST**
```
card 122821020 "铁翼探险家" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811040
```
**真实效果**
入场曲：增加1张解析的创造物(#900811040)到手牌。
**原文描述**
入场曲 增加1张解析的创造物卡片到手牌中。
**结论**
通过

### 122821030 《多臂的创造物》
**PyAST**
```
card 122821030 "多臂的创造物" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            buff $self +4/+4
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
入场曲：若本局己方被破坏的创造物卡名称数>=6，自身+4/+4，选择1个敌方从者造成4点伤害。
**原文描述**
入场曲 如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会获得+4/+4效果，并给予1个敌方的从者4点伤害。
**结论**
通过

### 122831010 《齿轮魔法师·里希特》
**PyAST**
```
card 122831010 "齿轮魔法师·里希特" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900811010
        add_to_hand 1 #900811280
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 20:
            select self:hand<Card> All where base_card_id==900811010 or base_card_id==900811280
            buff $selected +1/+0
            grant_keyword storm to $selected
```
**真实效果**
入场曲：增加1张悬丝傀儡(#900811010)与1张改良型·悬丝傀儡(#900811280)到手牌；若本局己方被破坏的从者数>=20，使手牌中所有悬丝傀儡与改良型·悬丝傀儡+1/+0并获得疾驰。
**原文描述**
入场曲 增加1张悬丝傀儡与1张改良型·悬丝傀儡卡片到手牌中。如果本次对战中自己已被破坏的从者数为20个以上，则会给予全部自己手牌中的悬丝傀儡+1/+0与疾驰 效果。
**结论**
通过

### 122831020 《盘外指标·可萝儿》
**PyAST**
```
card 122831020 "盘外指标·可萝儿" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900231010
            option 2:
                add_to_hand 1 #900231020
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            reduce_cost self:hand<Card> All where (base_card_id==900231010 or base_card_id==900231020) by 2
```
**真实效果**
入场曲：抉择增加1张#900231010或#900231020到手牌；若本局己方被破坏的从者数>=10，使手牌中所有该两张衍生卡费用-2。
**原文描述**
·净白之王·伊梅拉
·漆黑女王·玛格娜丝
入场曲 增加1张命运抉择 所指定的卡片到手牌中。如果本次对战中自己已被破坏的从者数为10个以上，则会使其消费-2。
**结论**
通过

### 122834010 《创造物冲击》
**PyAST**
```
card 122834010 "创造物冲击" (Spell, clan=复仇者, cost=2, rarity=3):
    on_play:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            select opponent:board<Follower> +leader Random(1)
            deal 6 damage to $selected
        else:
            summon 1 #900811020
```
**真实效果**
若本局己方被破坏的创造物卡名称数>=6，对随机1个敌方从者或敌方主战者造成6点伤害；否则召唤1个#900811020到场上。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 122841010 《创世的创造物》
**PyAST**
```
card 122841010 "创世的创造物" (Follower, clan=复仇者, cost=4, atk=2, life=5, rarity=4):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            add_to_hand 1 #900811290
```
**真实效果**
入场曲：若本局己方被破坏的创造物卡名称数>=6，增加1张加农炮的创造物(#900811290)到手牌。
**原文描述**
入场曲 如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会增加1张加农炮的创造物卡片到手牌中。
**结论**
通过

### 122841020 《睿智之板创造者》
**PyAST**
```
card 122841020 "睿智之板创造者" (Follower, clan=复仇者, cost=5, atk=3, life=3, rarity=4):
    keywords: [rush]
    strike:
        debuff opponent:board<Follower> All -2/-2
        lose_this_ability
    fanfare:
        if ctr:sep > 0:
            summon 1 #122841020
            grant_keyword storm to $created
```
**真实效果**
突进。攻击时：使所有敌方从者-2/-2，而后失去此能力。入场曲：若己方已消费EP>0，召唤1个睿智之板创造者(#122841020)到场上并使其获得疾驰。
**原文描述**
突进
攻击时 给予敌方的从者全体-2/-2效果。而后失去此能力。（生命值最大值为0以下的从者将会被破坏）
入场曲 如果「本次对战中自己已消费的EP」为3以上，则会召唤1个睿智之板创造者到战场上。给予该从者疾驰 效果。
**结论**
错误：PyAST 条件为 `ctr:sep > 0`，原文为「本次对战中自己已消费的EP为3以上」（`>= 3`）。

### 122844010 《灾祸模式》
**PyAST**
```
card 122844010 "灾祸模式" (Spell, clan=复仇者, cost=1, rarity=4):
    on_play:
        spawn 2 #900841300 to Deck
    turn_end turn=Self:
        tutor self:deck<Follower> Random(1) where prop:Cost >= 5
```
**真实效果**
将2张#900841300加入己方牌堆。己方回合结束时：从己方牌堆随机检索1张费用>=5的从者加入手牌。
**原文描述**
（iyingdi API series=34 未检索到该卡）
**结论**
悬置：iyingdi API 未检索到原文描述，待人工核对。

### 900041150 《暗影指挥官》
**PyAST**
```
card 900041150 "暗影指挥官" (Follower, clan=中立 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
3/3/3 中立士兵衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900041160 《暗影士兵》
**PyAST**
```
card 900041160 "暗影士兵" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1/1/1 中立衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900041170 《暗影突击者》
**PyAST**
```
card 900041170 "暗影突击者" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```
**真实效果**
2/2/2 中立衍生物，突进。
**原文描述**
（衍生物）
**结论**
通过

### 900041180 《暗影上将》
**PyAST**
```
card 900041180 "暗影上将" (Follower, clan=中立 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
4/4/4 中立衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
1/1/1 精灵妖精衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900141120 《守护仙狐》
**PyAST**
```
card 900141120 "守护仙狐" (Follower, clan=精灵 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
3/3/3 精灵衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900211030 《骑士》
**PyAST**
```
card 900211030 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
1/1/1 皇室护卫士兵衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900211140 《海盗》
**PyAST**
```
card 900211140 "海盗" (Follower, clan=皇室护卫 cost=2, atk=2, life=1, rarity=1, token):
    traits: [海盗]
```
**真实效果**
2/2/1 皇室护卫海盗衍生物，无效果。
**原文描述**
（衍生物）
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
3/3/3 皇室护卫士兵衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900211270 《战犬》
**PyAST**
```
card 900211270 "战犬" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
3/3/3 皇室护卫士兵衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900241060 《英勇之王·伊梅拉》
**PyAST**
```
card 900241060 "英勇之王·伊梅拉" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
5/5/5 皇室护卫衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900241070 《高雅女王·玛格娜丝》
**PyAST**
```
card 900241070 "高雅女王·玛格娜丝" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
5/5/5 皇室护卫衍生物，疾驰。
**原文描述**
（衍生物）
**结论**
通过

### 900311120 《大地之魔片》
**PyAST**
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
1费 巫师土之印护符衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900711020 《圣炎猛虎》
**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
4/4/4 主教衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900711060 《壮丽大神隼》
**PyAST**
```
card 900711060 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
5/3/4 主教衍生物，疾驰。
**原文描述**
（衍生物）
**结论**
通过

### 900711160 《圣王天狮》
**PyAST**
```
card 900711160 "圣王天狮" (Follower, clan=主教 cost=8, atk=7, life=8, rarity=1, token):
    keywords: [ward, storm]
```
**真实效果**
8/7/8 主教衍生物，守护、疾驰。
**原文描述**
（衍生物）
**结论**
通过

### 900711370 《圣女的号令》
**PyAST**
```
card 900711370 "圣女的号令" (Spell, clan=主教 cost=5, rarity=1, token):
    on_play:
        restore 3 life to self:leader
        restore 3 life to self:board<Follower> All
        draw 2
```
**真实效果**
5费 主教法术衍生物：回复己方主战者与己方所有从者3点生命，抽2张牌。
**原文描述**
（衍生物）
**结论**
通过

### 900441190 《城塞巨蟹》
**PyAST**
```
card 900441190 "城塞巨蟹" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [ward]
```
**真实效果**
6/6/6 龙族衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900511010 《骷髅士兵》
**PyAST**
```
card 900511010 "骷髅士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1/1/1 死灵术士衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
1/1/1 死灵术士衍生物，疾驰。
**原文描述**
（衍生物）
**结论**
通过

### 900511030 《巫妖》
**PyAST**
```
card 900511030 "巫妖" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
3/3/3 死灵术士衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1/1/1 吸血鬼衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900611160 《恶魔》
**PyAST**
```
card 900611160 "恶魔" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2/2/2 吸血鬼衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
1/1/1 复仇者衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
3/3/3 复仇者创造物衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
2/2/2 复仇者创造物衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900811280 《改良型·悬丝傀儡》
**PyAST**
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
2/2/2 复仇者衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900811290 《加农炮的创造物》
**PyAST**
```
card 900811290 "加农炮的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
4/4/4 复仇者创造物衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900841300 《正义暴君》
**PyAST**
```
card 900841300 "正义暴君" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    traits: [机械]
```
**真实效果**
5/5/5 复仇者机械衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

### 900231010 《净白之王·伊梅拉》
**PyAST**
```
card 900231010 "净白之王·伊梅拉" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
5/5/5 皇室护卫衍生物，守护。
**原文描述**
（衍生物）
**结论**
通过

### 900231020 《漆黑女王·玛格娜丝》
**PyAST**
```
card 900231020 "漆黑女王·玛格娜丝" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
5/5/5 皇室护卫衍生物，疾驰。
**原文描述**
（衍生物）
**结论**
通过

### 120641020 《噬闇巨蝠》
**PyAST**
```
card 120641020 "噬闇巨蝠" (Follower, clan=吸血鬼 cost=7, atk=5, life=5, rarity=1, token):
```
**真实效果**
7/5/5 吸血鬼衍生物，无效果。
**原文描述**
（衍生物）
**结论**
通过

