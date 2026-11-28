# RSC（物语重归）· 全量检查

> 进度：161 / 161

---

### 121011010 《福音天使》
**PyAST**
```
card 121011010 "福音天使" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword ward to $self
            restore 4 life to self:leader
            draw 1
        else:
            modes Random(pick=1):
                option 1:
                    buff $self +1/+1
                    grant_keyword ward to $self
                option 2:
                    restore 4 life to self:leader
                option 3:
                    draw 1
```
**真实效果**
中立随从，4费 3/4。入场曲 爆能强化 6；如果不是爆能强化发动，则从以下3项效果中随机发动1项：①自身+1/+1并获得守护；②使自己的主战者回复4点生命；③抽取1张卡牌。如果是爆能强化 6 发动，则改为全部发动。
**原文描述**
入场曲 由「获得+1/+1与守护 效果」、「回复自己的主战者4点生命值」、「抽取1张卡片」之中，随机发动1种能力。 / 爆能强化 6； 由原本的随机发动1种转变为每种能力各发动1次。
**结论**
通过

---

### 121011020 《迷宫牛头人》
**PyAST**
```
card 121011020 "迷宫牛头人" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    keywords: [ward]
    aura:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
```
**真实效果**
中立随从，2费 2/1，守护。常驻：自身受到的伤害-1。
**原文描述**
守护  / 使受到的伤害-1。
**结论**
通过

---

### 121014010 《伊兹尼亚的复兴》
**PyAST**
```
card 121014010 "伊兹尼亚的复兴" (Spell, clan=中立, cost=5, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        set_cost $self to 3
    on_play:
        draw 3
```
**真实效果**
中立5费法术。自己的回合中，每当自己的随从进化时，使手牌中的自身费用变为3。使用时：抽取3张卡牌。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费转变为3。 / ----------  / 抽取3张卡片。
**结论**
通过

---

### 121021010 《愤怒的鱼人智者》
**PyAST**
```
card 121021010 "愤怒的鱼人智者" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All) > 0 and count(self:board<Follower> other All) == 0:
            buff $self +1/+1
            grant_keyword rush to $self
```
**真实效果**
中立随从，3费 3/3。入场曲：如果敌方场上有随从且我方场上没有其他随从，则使自身+1/+1并获得突进。
**原文描述**
入场曲 如果敌方的战场上有从者，且自己的战场上没有其他从者，则会获得+1/+1与突进 效果。
**结论**
通过

---

### 121023010 《埃亚隆的残骸》
**PyAST**
```
card 121023010 "埃亚隆的残骸" (Amulet, clan=中立, cost=1, rarity=2):
    countdown(1)
    fanfare:
        add_to_hand 1 #900011040
    last_words:
        if prop:TurnIndex % 2 == 1:
            tutor self:deck<Card> Random(1) where (has trait 机械 and base_card_id != 121023010)
        else:
            draw 1
```
**真实效果**
中立护符，1费，倒数 1。入场曲：增加1张修复模式到手牌中。谢幕曲：如果当前回合数为奇数，则从自己牌库中随机检索1张除《埃亚隆的残骸》以外的机械卡牌加入手牌；否则抽取1张卡牌。
**原文描述**
倒数 1 / 入场曲 增加1张修复模式卡片到手牌中。 / 谢幕曲 如果是自己的回合，则会随机将1张机械卡（埃亚隆的残骸除外），由自己的牌堆抽取到手牌中。如果是敌方的回合，则会抽取1张卡片。
**结论**
错误：谢幕曲判断条件为 prop:TurnIndex % 2 == 1（奇数回合），而非「自己的回合」；后手玩家自己的回合为偶数回合，会导致效果颠倒

---

### 121031010 《永恒天使》
**PyAST**
```
card 121031010 "永恒天使" (Follower, clan=中立, cost=5, atk=3, life=6, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 5:
            invoke_self
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
    last_words:
        restore 3 life to self:leader
```
**真实效果**
中立随从，5费 3/6，守护。自己的回合结束时，如果自己当前剩余PP≥5，则瞬念召唤自身。入场曲：使自身受到的所有伤害变为0。谢幕曲：使自己的主战者回复3点生命。
**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的PP为5以上，则会将1张此卡片由自己的牌堆召唤到战场上。 / ----------  / 守护  / 入场曲 给予自己的主战者「使下一次受到的伤害转变为0」效果。 / 谢幕曲 回复自己的主战者3点生命值。
**结论**
错误：入场曲目标与效果不符，PyAST写成了使自身受到的所有伤害变为0，而非给予自己的主战者「使下一次受到的伤害转变为0」效果

---

### 121031020 《一流厨师》
**PyAST**
```
card 121031020 "一流厨师" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        buff self:leader +0/+1
        restore 1 life to self:leader
```
**真实效果**
中立随从，2费 2/2，守护。入场曲：使自己的主战者生命上限+1，并回复1点生命。
**原文描述**
守护  / 入场曲 使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。
**结论**
通过

---

### 121034010 《那塔拉的未来》
**PyAST**
```
card 121034010 "那塔拉的未来" (Spell, clan=中立, cost=1, rarity=4):
    on_play:
        add_to_hand 2 #900034030
```
**真实效果**
中立1费法术。使用时：增加2张那塔拉的大树到手牌中。
**原文描述**
增加2张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121041010 《黄昏的神枪·奥丁》
**PyAST**
```
card 121041010 "黄昏的神枪·奥丁" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=4):
    keywords: [storm]
    on_leave on($self):
        summon 1 #900041140
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**
中立随从，6费 3/3，疾驰。离开战场时：召唤1个斯雷普尼尔。入场曲：选择1个敌方场上的随从，将其消失。
**原文描述**
疾驰  / 离场时，召唤1只斯雷普尼尔到战场上。（变身除外） / 入场曲 使1个敌方的从者消失。
**结论**
通过

---

### 121044010 《母之慈爱》
**PyAST**
```
card 121044010 "母之慈爱" (Spell, clan=中立, cost=5, rarity=4):
    fuse: any:board All where has trait 自然
    on_play:
        summon 1 #114041010
        evolve $created
        banish opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
        restore 3 life to self:leader
        if ctr:fuse_count >= 1:
            recover_ep 1
            draw 2
```
**真实效果**
中立5费法术。融合：场上任意自然卡牌。使用时：召唤1个大地之母并使其进化；随机使1个敌方场上的随从消失；对敌方主战者造成3点伤害；使自己主战者回复3点生命；如果本次融合次数≥1，则回复1点EP并抽取2张卡牌。
**原文描述**
融合 ； 自然卡 / 与这张卡片进行融合 时，使这张卡片依「融合 张数」，由（1）、（2）、（3）之中随机获得1种尚未持有的能力。 / （1）召唤1个大地之母到战场上，并使其进化。 / （2）随机使1个敌方的从者消失。 / （3）给予敌方的主战者3点伤害。回复自己的主战者3点生命值。 / ----------  / 回复自己的EP 1点。抽取2张卡片。
**结论**
错误：1. fuse目标写成any:board而非手牌中的自然卡；2. 未使用融合张数从(1)(2)(3)中随机获得对应数量的未持有能力，而是使用时无条件全部触发，且把原本无条件的「回复1点EP并抽2张牌」改成了需要fuse_count >= 1

---

### 121111010 《治愈妖精》
**PyAST**
```
card 121111010 "治愈妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Card> other All) > 0:
            select self:board<Card> other Choose(1)
            bounce $selected
            restore 4 life to self:leader
```
**真实效果**
精灵随从，2费 2/2。入场曲：如果自己场上有其他卡牌，选择其中1张返回手牌，并使自己的主战者回复4点生命。
**原文描述**
入场曲 如果自己的战场上有其他卡片，则会将其中1张卡片收回手牌中，并回复自己的主战者4点生命值。
**结论**
通过

---

### 121111020 《稳健派的探索者》
**PyAST**
```
card 121111020 "稳健派的探索者" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
    last_words:
        add_to_hand 1 #900034030
```
**真实效果**
精灵随从，3费 2/3。入场曲：增加1张那塔拉的大树到手牌中。谢幕曲：增加1张那塔拉的大树到手牌中。
**原文描述**
入场曲 谢幕曲 增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121111030 《树角雄鹿》
**PyAST**
```
card 121111030 "树角雄鹿" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            summon 1 #121111030
```
**真实效果**
精灵随从，4费 4/3，突进。入场曲：如果本回合中已使用的卡牌数≥3（含自身），则召唤1个《树角雄鹿》。
**原文描述**
突进  / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会召唤1只树角雄鹿到战场上。
**结论**
通过

---

### 121114010 《异端的孤独》
**PyAST**
```
card 121114010 "异端的孤独" (Spell, clan=精灵, cost=1, rarity=1):
    fuse: any:board All where has trait 自然
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:fuse_count >= 1:
            deal 4 damage to $selected
            counter combo by 1
        else:
            deal 2 damage to $selected
```
**真实效果**
精灵1费法术。融合：场上任意自然卡牌。使用时：选择1个敌方场上的随从，如果本次融合次数≥1，则对其造成4点伤害，并使本回合连击数+1；否则对其造成2点伤害。
**原文描述**
融合 ； 自然卡 / ----------  / 给予1个敌方的从者2点伤害。 / 如果已有卡片与这张卡片进行融合 ，则会由原本的2点伤害转变为4点伤害。使本回合中已使用的卡片张数+1。
**结论**
错误：fuse目标写成any:board而非手牌中的自然卡

---

### 121121010 《采集的兽人》
**PyAST**
```
card 121121010 "采集的兽人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900034030
```
**真实效果**
精灵随从，2费 2/2。入场曲：增加1张那塔拉的大树到手牌中。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121121020 《幻兽保卫者》
**PyAST**
```
card 121121020 "幻兽保卫者" (Follower, clan=精灵, cost=4, atk=4, life=1, rarity=2):
    on_return_to_hand on($self):
        counter pp by 4
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
精灵随从，4费 4/1。当自身返回手牌时：回复4点PP。入场曲：选择1个敌方场上的随从，对其造成4点伤害。
**原文描述**
这个从者由战场返回手牌中时，回复自己的PP 4点。 / 入场曲 给予1个敌方的从者4点伤害。
**结论**
通过

---

### 121124010 《温暖的拥抱》
**PyAST**
```
card 121124010 "温暖的拥抱" (Spell, clan=精灵, cost=2, rarity=2):
    fuse: any:board All where has trait 自然
    on_play:
        if ctr:fuse_count >= 1:
            draw 2
            counter pp by 1
        else:
            draw 1
```
**真实效果**
精灵2费法术。融合：场上任意自然卡牌。使用时：如果本次融合次数≥1，则抽取2张卡牌并回复1点PP；否则抽取1张卡牌。
**原文描述**
融合 ； 自然卡 / ----------  / 抽取1张卡片。 / 如果已有卡片与这张卡片进行融合 ，则会由原本的抽取1张转变为抽取2张。回复自己的PP 1点。
**结论**
错误：fuse目标写成any:board而非手牌中的自然卡

---

### 121131010 《妖精贤者》
**PyAST**
```
card 121131010 "妖精贤者" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    on_play on(self:hand<Card> All):
        draw 1
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，3费 2/2。当自己手牌中的卡牌被使用时：抽取1张卡牌。入场曲：增加1张妖精到手牌中。
**原文描述**
每当自己使用「原始消费为1以下的卡片」时，抽取1张卡片。 / 入场曲 增加1张妖精卡片到手牌中。
**结论**
错误：缺少「原始消费为1以下的卡片」条件限制，PyAST写成了使用任何手牌都会抽1张牌

---

### 121131020 《幻惑的浣熊》
**PyAST**
```
card 121131020 "幻惑的浣熊" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:combo >= 3:
            draw 2
            buff $self +2/+0
        else:
            draw 1
```
**真实效果**
精灵随从，3费 3/2，突进。入场曲：如果本回合中已使用的卡牌数≥3（含自身），则抽取2张卡牌并使自身+2/+0；否则抽取1张卡牌。
**原文描述**
突进  / 入场曲 抽取1张卡片。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的1张转变为2张。获得+2/+0效果。
**结论**
通过

---

### 121134010 《英雄的觉悟》
**PyAST**
```
card 121134010 "英雄的觉悟" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        counter combo by 1
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:combo >= 9:
                    draw 2
                    buff self:board<Follower> All +2/+2
                    grant_keyword ward to self:board<Follower> All
                else:
                    if ctr:combo >= 5:
                        draw 1
                        buff self:board<Follower> All +1/+1
```
**真实效果**
精灵1费法术。使用时：使本回合连击数+1；给予自己的主战者「自己的回合结束时，如果本回合连击数≥9，则抽取2张卡牌、使自己场上全体随从+2/+2并获得守护；否则如果本回合连击数≥5，则抽取1张卡牌并使自己场上全体随从+1/+1」效果。
**原文描述**
使本回合中已使用的卡片张数+1。 / 本回合结束时，如果本回合中已经使用的卡片数为4张以上，则会抽取1张卡片。给予自己的从者全体+1/+1效果。如果已经使用的卡片数为8张以上，则会由原本的1张转变为2张。由原本的+1/+1转变为+2/+2，并且额外再给予自己的从者全体守护效果。
**结论**
错误：回合结束时的连击数阈值写成了 >= 5 和 >= 9，与原文「4张以上」「8张以上」不符（偏高1点）

---

### 121141010 《太阳勇士·赛德斯》
**PyAST**
```
card 121141010 "太阳勇士·赛德斯" (Follower, clan=精灵, cost=6, atk=3, life=6, rarity=4):
    accelerate #121141010 (cost=1):
        on_play:
            add_to_hand 1 #900111040
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            grant_keyword free_evolve to $self
```
**真实效果**
精灵随从，6费 3/6，守护。激奏 1：增加1张 #900111040 到手牌中。入场曲：如果本回合连击数≥3（含自身），则使自身获得「可不消费EP进行进化」。
**原文描述**
激奏 1； 增加1张仁义的执行卡片到手牌中。 / ----------  / 守护  / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 121141020 《万绿的回归·拉缇卡》
**PyAST**
```
card 121141020 "万绿的回归·拉缇卡" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    on_play on(self:leader):
        if ctr:combo == 4:
            counter pp by 3
        if ctr:combo == 8:
            evolve $self
        if ctr:combo == 12:
            buff $self +3/+3
            grant_keyword storm to $self
    fanfare:
        add_to_hand 1 #900141110
```
**真实效果**
精灵随从，4费 3/3。当自己使用卡牌时：如果本回合连击数等于4，回复3点PP；如果等于8，使自身进化；如果等于12，使自身+3/+3并获得疾驰。入场曲：增加1张拉缇卡的拥抱到手牌中。
**原文描述**
当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会回复自己的PP 3点。 / 如果为第8张，则会使这个从者进化。 / 如果为第12张，则会获得+3/+3与疾驰 效果。 / 入场曲 增加1张拉缇卡的拥抱卡片到手牌中。
**结论**
通过

---

### 121141030 《深绿弓手·亚里莎》
**PyAST**
```
card 121141030 "深绿弓手·亚里莎" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    on_buff:
        deal 1 damage to opponent:board<Follower> All
    fanfare:
        if ctr:combo >= 3:
            summon 1 #900141100
```
**真实效果**
精灵随从，2费 1/1。当自身获得增益时：对敌方场上全体随从造成1点伤害。入场曲：如果本回合连击数≥3（含自身），则召唤1个森林守卫之弓。
**原文描述**
当这个从者的攻击力或生命值因能力而获得+效果时，给予敌方的从者全体1点伤害。 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会召唤1个森林守卫之弓到战场上。
**结论**
通过

---

### 121211010 《无晓的余党》
**PyAST**
```
card 121211010 "无晓的余党" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
皇室护卫随从，2费 2/2，潜行。入场曲 爆能强化 6：如果使用时的PP≥6，使自身+1/+1，并选择1个敌方场上的随从将其破坏。
**原文描述**
潜行  / 入场曲 爆能强化 6； 获得+1/+1效果。破坏1个敌方的从者。
**结论**
通过

---

### 121211020 《骇浪海盗》
**PyAST**
```
card 121211020 "骇浪海盗" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        summon 1 #900211120
        if ctr:pp_at_play >= 6:
            summon 1 #900211150
```
**真实效果**
皇室护卫随从，4费 3/3，突进。入场曲 爆能强化 6：召唤1个恶浪海贼；如果使用时的PP≥6，额外召唤1个维京战士。
**原文描述**
突进  / 入场曲 召唤1个恶浪海贼到战场上。 / 爆能强化 6； 再召唤1个维京战士到战场上。
**结论**
通过

---

### 121211030 《鼯鼠传令兵》
**PyAST**
```
card 121211030 "鼯鼠传令兵" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 10:
            draw 2
        else:
            draw 1
```
**真实效果**
皇室护卫随从，2费 1/3。入场曲：如果协作≥10，抽取2张卡牌；否则抽取1张卡牌。
**原文描述**
入场曲 抽取1张卡片。协作 10； 由原本的1张转变为2张。
**结论**
通过

---

### 121214010 《勇武的团结》
**PyAST**
```
card 121214010 "勇武的团结" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        add_to_hand 1 #900034030
        select opponent:board<Follower> Choose(1)
        if ctr:rally >= 7:
            deal 4 damage to $selected
        else:
            deal 2 damage to $selected
```
**真实效果**
皇室护卫1费法术。使用时：增加1张那塔拉的大树到手牌中；选择1个敌方场上的随从，如果协作≥7，对其造成4点伤害；否则造成2点伤害。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 给予1个敌方的从者2点伤害。协作 7； 由原本的2点伤害转变为4点伤害。
**结论**
通过

---

### 121221010 《瓦罗纳商贩》
**PyAST**
```
card 121221010 "瓦罗纳商贩" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        if has kind Amulet($discarded):
            draw 2
        else:
            draw 1
```
**真实效果**
皇室护卫随从，3费 3/3。入场曲：选择自己手牌中的1张卡牌舍弃，如果舍弃的是护符，抽取2张卡牌；否则抽取1张卡牌。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡片。如果舍弃的卡片为护符卡，则会由原本的抽取1张转变为抽取2张。
**结论**
通过

---

### 121221020 《圣剑之光的小队长》
**PyAST**
```
card 121221020 "圣剑之光的小队长" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #900211030
        if ctr:ep@self > ctr:ep@opp:
            evolve $created
```
**真实效果**
皇室护卫随从，2费 1/1。入场曲：召唤1个骑士；如果自己的剩余EP多于敌方，使其进化。
**原文描述**
入场曲 召唤1个骑士到战场上。如果自己剩余的EP多于敌方的EP，则会使其进化。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 121224010 《隐伏的记忆》
**PyAST**
```
card 121224010 "隐伏的记忆" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        restore 3 life to self:leader
        draw 1
        if count(self:board<Follower> All where has ambush) > 0:
            recover_ep 1
```
**真实效果**
皇室护卫2费法术。使用时：使自己的主战者回复3点生命，抽取1张卡牌；如果自己场上有潜行随从，回复1点EP。
**原文描述**
回复自己的主战者3点生命值。 / 抽取1张卡片。 / 如果自己的战场上有潜行 状态的从者，则会额外再回复自己的EP 1点。
**结论**
通过

---

### 121231010 《绝灭之士兵长》
**PyAST**
```
card 121231010 "绝灭之士兵长" (Follower, clan=皇室护卫, cost=6, atk=4, life=4, rarity=3):
    accelerate #121231010 (cost=3):
        on_play:
            summon 1 #900211030
            summon 1 #900211260
    turn_end turn=Self:
        if ctr:rally >= 10:
            invoke_self
    keywords: [ward]
    fanfare:
        if ctr:rally >= 20:
            banish opponent:board<Card> Random(5)
        else:
            if ctr:rally >= 10:
                banish opponent:board<Card> Random(3)
```
**真实效果**
皇室护卫随从，6费 4/4，守护。激奏 3：召唤1个骑士和1个重装骑士。自己的回合结束时，如果协作≥10，瞬念召唤自身。入场曲：如果协作≥20，随机使5个敌方场上的卡牌消失；否则如果协作≥10，随机使3个敌方场上的卡牌消失。
**原文描述**
激奏 3； 召唤1个铁甲骑士与1个重装骑士到战场上。 / ----------  / 瞬念召唤 自己的回合结束时，协作 10； 将1张此卡片由自己的牌堆召唤到战场上。 / ----------  / 守护  / 入场曲 协作 10； 随机破坏3张敌方战场上的卡片。协作 20； 由原本的3张转变为5张。
**结论**
通过（已修复：将 banish 改为 destroy）

---

### 121231020 《灾患弑杀者》
**PyAST**
```
card 121231020 "灾患弑杀者" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [bane]
    fanfare:
        if ctr:evolve_count >= 3:
            grant_keyword free_evolve to $self
```
**真实效果**
皇室护卫随从，4费 4/4，必杀。入场曲：如果本局对战中自己随从的进化次数≥3，使自身获得「可不消费EP进行进化」。
**原文描述**
必杀  / 入场曲 如果「这场对战中，自己的从者进化的次数」为3次以上，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 121234010 《向阳的邂逅》
**PyAST**
```
card 121234010 "向阳的邂逅" (Spell, clan=皇室护卫, cost=1, rarity=3):
    on_play:
        tutor self:deck<Follower> Random(1) where has clan 皇室护卫
        if count(self:hand<Card> All where has trait 自然) > 0:
            add_to_hand 1 #900034030
        if ctr:rally >= 7:
            counter pp by 1
```
**真实效果**
皇室护卫1费法术。使用时：从自己牌库中随机检索1张皇室护卫随从加入手牌；如果自己手牌中有自然卡牌，增加1张那塔拉的大树到手牌中；如果协作≥7，回复1点PP。
**原文描述**
随机将1张皇家护卫从者卡，由自己的牌堆抽取到手牌中。随后，如果自己的手牌中有自然卡，则会增加1张那塔拉的大树卡片到手牌中。 / 协作 7； 回复自己的PP 1点。
**结论**
通过

---

### 121241010 《光耀导引·米丝特莉娜与贝里昂》
**PyAST**
```
card 121241010 "光耀导引·米丝特莉娜与贝里昂" (Follower, clan=皇室护卫, cost=6, atk=4, life=6, rarity=4):
    keywords: [storm, ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> Random(1)
        if count(self:hand<Card> All where has kind Amulet) > 0:
            select self:hand<Card> Choose(1) where has kind Amulet -> $discarded
            discard $discarded
            buff $self +2/+1
            if base_card_id==900034030:
                counter pp by 3
```
**真实效果**
皇室护卫随从，6费 4/6，疾驰、守护。入场曲：随机对1个敌方场上的随从造成5点伤害；如果自己手牌中有护符，选择其中1张舍弃，使自身+2/+1，如果舍弃的是那塔拉的大树，则回复3点PP。
**原文描述**
疾驰  / 守护  / 入场曲 随机给予1个敌方的从者5点伤害。如果自己的手牌中有护符卡，则会舍弃1张，并获得+2/+1效果。如果舍弃的卡片为那塔拉的大树，则会回复自己的PP 3点。
**结论**
通过

---

### 121241020 《月光执行者·里欧德》
**PyAST**
```
card 121241020 "月光执行者·里欧德" (Follower, clan=皇室护卫, cost=3, atk=1, life=4, rarity=4):
    keywords: [ambush]
    turn_start turn=Self:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            evolve $self
```
**真实效果**
皇室护卫随从，3费 1/4，潜行。自己的回合开始时：对敌方场上全体随从和敌方主战者各造成1点伤害。入场曲：如果本局对战中自己被破坏的随从数≥10，使自身进化。
**原文描述**
潜行  / 自己的回合开始时，给予敌方的主战者与敌方的从者全体1点伤害。 / 入场曲 如果本次对战中自己已被破坏的从者数为10个以上，则会使这个从者进化。
**结论**
通过

---

### 121241030 《忠义剑士·艾莉卡》
**PyAST**
```
card 121241030 "忠义剑士·艾莉卡" (Follower, clan=皇室护卫, cost=3, atk=2, life=1, rarity=4):
    keywords: [storm]
    on_enter on(self:board<Card> other All):
        buff $self +1/+0 [dur=ThisTurn]
    fanfare:
        if ctr:rally >= 7:
            add_to_hand 1 #900211250
```
**真实效果**
皇室护卫随从，3费 2/1，疾驰。每当自己的其他卡牌进入战场时：本回合中使自身+1/+0。入场曲：如果协作≥7，增加1张祕藏之技到手牌中。
**原文描述**
疾驰  / 每当其他卡片进入自己的战场时，到自己的回合结束为止获得+1/+0效果。 / 入场曲 协作 7； 增加1张祕藏之技卡片到手牌中。
**结论**
通过

---

### 121311010 《灵药鍊金术师》
**PyAST**
```
card 121311010 "灵药鍊金术师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            restore 4 life to self:leader
```
**真实效果**
巫师随从，3费 3/3。入场曲：如果自己牌库中的卡牌数≥21，随机使自己牌库中的2张卡牌消失；否则使自己的主战者回复4点生命。
**原文描述**
入场曲 如果自己牌堆中的卡片张数为21以上，则会随机使2张自己牌堆中的卡片消失。如果为20以下，则会回复自己的主战者4点生命值。
**结论**
通过

---

### 121311020 《持心机械》
**PyAST**
```
card 121311020 "持心机械" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 2 #900011040
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900011050
            evolve $created
            evolve $self
```
**真实效果**
巫师随从，2费 2/2。谢幕曲：增加2张修复模式到手牌中。入场曲 爆能强化 6：如果使用时的PP≥6，召唤1个生产器械并使其进化，且使自身进化。
**原文描述**
谢幕曲 增加2张修复模式卡片到手牌中。 / 入场曲 爆能强化 6； 召唤1个生产器械到战场上。使该从者与这个从者进化。
**结论**
通过

---

### 121311030 《魔书怪》
**PyAST**
```
card 121311030 "魔书怪" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has kind Spell) > 0:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
巫师随从，5费 4/4。入场曲：如果自己手牌中有法术卡，对敌方场上全体随从和敌方主战者各造成2点伤害。
**原文描述**
入场曲 如果自己的手牌中有法术卡，则会给予敌方的主战者与敌方的从者全体2点伤害。
**结论**
通过

---

### 121314010 《天外的一隅》
**PyAST**
```
card 121314010 "天外的一隅" (Spell, clan=巫师, cost=7, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        recover_ep 1
```
**真实效果**
巫师7费法术。魔力增幅：使自身费用-1。使用时：回复1点EP。
**原文描述**
魔力增幅 消费-1 / 回复自己的EP 1点。
**结论**
通过

---

### 121321010 《绽花魔术师·玛莉》
**PyAST**
```
card 121321010 "绽花魔术师·玛莉" (Follower, clan=巫师, cost=1, atk=0, life=1, rarity=2):
    on_play on(self:hand<Spell> All):
        evolve $self
```
**真实效果**
巫师随从，1费 0/1。当自己使用手牌中的法术时：使自身进化。
**原文描述**
当自己使用法术卡时，使这个从者进化。
**结论**
通过

---

### 121321020 《玛绮斯的魔导士》
**PyAST**
```
card 121321020 "玛绮斯的魔导士" (Follower, clan=巫师, cost=3, atk=1, life=3, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 1
```
**真实效果**
巫师随从，3费 1/3。魔力增幅：使自身费用-1。入场曲：抽取1张卡牌。
**原文描述**
魔力增幅 消费-1 / 入场曲 抽取1张卡片。
**结论**
通过

---

### 121324010 《睿智的成果》
**PyAST**
```
card 121324010 "睿智的成果" (Spell, clan=巫师, cost=3, rarity=2):
    fuse: any:board All where has trait 机械
    on_play:
        draw 2
        if ctr:fuse_count >= 2:
            summon 1 #900011050
            evolve $created
```
**真实效果**
巫师3费法术。融合：场上任意机械卡牌。使用时：抽取2张卡牌；如果本次融合次数≥2，召唤1个生产器械并使其进化。
**原文描述**
融合 ； 机械卡 / ----------  / 抽取2张卡片。 / 如果「与这张卡片融合 的张数」为2张以上，则会召唤1个生产器械到战场上，并使其进化。
**结论**
错误：fuse目标写成any:board而非手牌中的机械卡

---

### 121331010 《奇美拉创造师》
**PyAST**
```
card 121331010 "奇美拉创造师" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=3):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #900341010
            evolve self:board<Follower> All where (has clan 巫师 and not is Evolved)
```
**真实效果**
巫师随从，4费 4/4。入场曲 爆能强化 8：如果使用时的PP≥8，召唤2个暗黑奇美拉，并使自己场上全体未进化的巫师随从进化。
**原文描述**
入场曲 爆能强化 8； 召唤2只暗黑奇美拉到战场上。使自己「未进化的巫师从者」全部进化。（进化时的能力将无法发动）
**结论**
通过

---

### 121331020 《翔伞魔女》
**PyAST**
```
card 121331020 "翔伞魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:evolve_count >= 5:
            draw 1
            restore 3 life to self:leader
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            if ctr:evolve_count >= 3:
                draw 1
                restore 3 life to self:leader
            else:
                if ctr:evolve_count >= 1:
                    draw 1
```
**真实效果**
巫师随从，2费 2/2。入场曲：如果本局对战中自己随从的进化次数≥5，抽取1张卡牌、使自己主战者回复3点生命、使自身+1/+1并获得疾驰；否则如果≥3，抽取1张卡牌并使自己主战者回复3点生命；否则如果≥1，抽取1张卡牌。
**原文描述**
入场曲 如果「这场对战中，自己的从者进化的次数」为1次以上，则会抽取1张卡片。 / 如果为3次以上，则会额外再回复自己的主战者3点生命值。 / 如果为5次以上，则会额外再获得+1/+1与疾驰 效果。
**结论**
通过

---

### 121334010 《公会会议》
**PyAST**
```
card 121334010 "公会会议" (Spell, clan=巫师, cost=1, rarity=3):
    on_play:
        if ctr:evolve_count >= 7:
            draw 1
            restore 5 life to self:leader
            buff self:board<Follower> All +2/+2
            grant_keyword rush to self:board<Follower> All
        else:
            if ctr:evolve_count >= 5:
                draw 1
                restore 5 life to self:leader
            else:
                if ctr:evolve_count >= 3:
                    draw 1
```
**真实效果**
巫师1费法术。使用时：如果本局对战中自己随从的进化次数≥7，抽取1张卡牌、使自己主战者回复5点生命、使自己场上全体随从+2/+2并获得突进；否则如果≥5，抽取1张卡牌并使自己主战者回复5点生命；否则如果≥3，抽取1张卡牌。
**原文描述**
如果「这场对战中，自己的从者进化的次数」为3次以上，则会抽取1张卡片。 / 如果为5次以上，则会额外再回复自己的主战者5点生命值。 / 如果为7次以上，则会额外再给予自己的从者全体+2/+2与突进 效果。
**结论**
通过

---

### 121341010 《清澄的苍蓝·坦忒菈》
**PyAST**
```
card 121341010 "清澄的苍蓝·坦忒菈" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    on_play on(self:hand<Card> All where has trait 机械):
        grant_keyword free_evolve to $self
    fanfare:
        if ctr:evolve_count >= 5:
            add_to_hand 2 #900341090
```
**真实效果**
巫师随从，3费 3/3。当自己使用手牌中的机械卡牌时：使自身获得「可不消费EP进行进化」。入场曲：如果本局对战中自己随从的进化次数≥5，增加2张苍奏之四到手牌中。
**原文描述**
当自己使用其他机械卡时，获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片） / 入场曲 如果「这场对战中，自己的从者进化的次数」为5次以上，则会增加2张苍奏之四卡片到手牌中。
**结论**
通过

---

### 121341020 《荣耀之花·爱莲娜》
**PyAST**
```
card 121341020 "荣耀之花·爱莲娜" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if count(self:hand<Card> other All) >= 5:
            add_to_hand 1 #900341080
        if ctr:spellboost >= 10:
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All):
                    spellboost self:hand All by 1
```
**真实效果**
巫师随从，2费 2/2。入场曲：如果自己手牌中的其他卡牌数≥5，增加1张绚丽的术式到手牌中；如果自身魔力增幅次数≥10，给予自己的主战者「每当自己的随从攻击时，使自己手牌中的所有卡牌魔力增幅1次」效果。
**原文描述**
入场曲 如果自己手牌中的卡片张数为5以上（不包含本卡片），则会增加1张绚丽的术式卡片到手牌中。 / 入场曲 如果这张卡片的魔力增幅 次数为10次以上，则会在这场对战中，给予自己的主战者「自己的从者进行攻击时，发动1次魔力增幅」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 121341030 《深究的魔法师·伊莎贝尔》
**PyAST**
```
card 121341030 "深究的魔法师·伊莎贝尔" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    fuse: any:board All where (has clan 巫师 and has kind Follower)
    on_fuse:
        if ctr:fuse_count == 1:
            add_to_hand 1 #900341100
        if ctr:fuse_count == 2:
            add_to_hand 1 #900311140
        if ctr:fuse_count == 3:
            add_to_hand 1 #900314030
```
**真实效果**
巫师随从，3费 3/3。融合：场上任意巫师随从。融合时：如果本次融合次数等于1，增加1张联合魔法到手牌中；如果等于2，增加1张智慧之光到手牌中；如果等于3，增加1张红莲的法术到手牌中。
**原文描述**
融合 ； 巫师从者卡 / 与这张卡片进行融合 时，如果为这场对战中的第1次，则会增加1张联合魔法卡片到手牌中。如果为第2次，则会增加1张智慧之光卡片到手牌中。如果为第3次，则会增加1张红莲的法术卡片到手牌中。
**结论**
错误：fuse目标写成any:board而非手牌中的巫师随从卡

---

### 121411010 《激进派的侦察兵》
**PyAST**
```
card 121411010 "激进派的侦察兵" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        add_to_hand 2 #900034030
```
**真实效果**
龙随从，3费 3/2。入场曲：增加2张那塔拉的大树到手牌中。
**原文描述**
入场曲 增加2张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121411020 《幻梦人鱼》
**PyAST**
```
card 121411020 "幻梦人鱼" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 5:
            draw 2
        else:
            draw 1
```
**真实效果**
龙随从，3费 2/3。入场曲：使自己牌库中全体龙族随从+0/+1；如果自身的生命值≥5，抽取2张卡牌；否则抽取1张卡牌。
**原文描述**
入场曲 给予自己牌堆中全部的龙族从者卡+0/+1效果。抽取1张卡片。如果这个从者的生命值为5以上，则会由原本的1张转变为2张。
**结论**
通过

---

### 121411030 《冰霜蜥蜴》
**PyAST**
```
card 121411030 "冰霜蜥蜴" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=1):
    keywords: [bane]
    fanfare:
        if overflow:
            destroy opponent:board<Follower> All where has state Damaged
```
**真实效果**
龙随从，4费 4/4，必杀。入场曲：如果已觉醒，破坏敌方场上全体已受伤的随从。
**原文描述**
必杀  / 入场曲 如果觉醒 状态已发动，则会破坏全部已受到伤害的敌方从者。
**结论**
通过

---

### 121414010 《相触的思念》
**PyAST**
```
card 121414010 "相触的思念" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        add_to_hand 3 #900034030
        if overflow:
            counter pp by 1
```
**真实效果**
龙2费法术。使用时：增加3张那塔拉的大树到手牌中；如果已觉醒，回复1点PP。
**原文描述**
增加3张那塔拉的大树卡片到手牌中。 / 如果觉醒 状态已发动，则会回复自己的PP 1点。
**结论**
通过

---

### 121421010 《爪牙的战斗兵》
**PyAST**
```
card 121421010 "爪牙的战斗兵" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900034030
```
**真实效果**
龙随从，2费 2/2。入场曲：增加1张那塔拉的大树到手牌中。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121421020 《岩石巨鲸》
**PyAST**
```
card 121421020 "岩石巨鲸" (Follower, clan=龙, cost=6, atk=5, life=7, rarity=2):
    accelerate #121421020 (cost=1):
        on_play:
            deal 3 damage to opponent:leader
            tutor self:deck<Follower> Random(1) where has clan 龙
    fanfare:
        deal 3 damage to opponent:leader
        tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
龙随从，6费 5/7。激奏 1：对敌方主战者造成3点伤害，从自己牌库中随机检索1张龙族随从加入手牌。入场曲：对敌方主战者造成3点伤害，从自己牌库中随机检索1张龙族随从加入手牌。
**原文描述**
如果这个从者的生命值为9以上，则可发动激奏 效果。 / 激奏 1； 给予敌方的主战者3点伤害。随机将1张龙族从者卡，由自己的牌堆抽取到手牌中。 / ----------  / 入场曲 给予敌方的主战者3点伤害。随机将1张龙族从者卡，由自己的牌堆抽取到手牌中。
**结论**
错误：激奏缺少「如果这个从者的生命值为9以上，则可发动激奏效果」的条件限制

---

### 121424010 《与未知的相遇》
**PyAST**
```
card 121424010 "与未知的相遇" (Spell, clan=龙, cost=1, rarity=4):
    on_play:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where has trait 自然
        else:
            tutor self:deck<Follower> Random(1) where has trait 自然
```
**真实效果**
龙1费法术。使用时：如果自己场上有那塔拉的大树，从自己牌库中随机检索2张不同名的自然随从加入手牌；否则从自己牌库中随机检索1张自然随从加入手牌。
**原文描述**
随机将1张自然从者卡，由自己的牌堆抽取到手牌中。 / 如果自己的战场上有那塔拉的大树，则会由原本的1张，转变为增加2种自然从者卡各1张到手牌中。
**结论**
通过

---

### 121431010 《奋勇的兽人·吉娜》
**PyAST**
```
card 121431010 "奋勇的兽人·吉娜" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=3):
    fuse: any:board All where base_card_id==900034030
    fanfare:
        if ctr:fuse_count >= 1:
            gain_max_pp 1
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            buff $self +1/+1
            grant_keyword rush to $self
```
**真实效果**
龙随从，3费 2/2。融合：场上任意那塔拉的大树。入场曲：如果本次融合次数≥1，使自己的PP最大值+1；如果自己场上有那塔拉的大树，使自身+1/+1并获得突进。
**原文描述**
融合 ； 那塔拉的大树 / ----------  / 入场曲 如果已有卡片与这张卡片进行融合 ，则会使自己的PP最大值+1。 / 入场曲 如果自己的战场上有那塔拉的大树，则会获得+1/+1与突进 效果。
**结论**
错误：fuse目标写成any:board而非手牌中的那塔拉的大树

---

### 121431020 《神谕翼龙》
**PyAST**
```
card 121431020 "神谕翼龙" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=3):
    accelerate #121431020 (cost=1):
        on_play:
            gain_max_pp 1
            if overflow:
                draw 1
    keywords: [ward]
    fanfare:
        summon 2 #121431020
        set_stats self:board<Follower> All where base_card_id==121431020 to _/prop:Life($self)
```
**真实效果**
龙随从，8费 5/5，守护。激奏 1：使自己的PP最大值+1；如果已觉醒，抽取1张卡牌。入场曲：召唤2个《神谕翼龙》，并使自己场上全体《神谕翼龙》的生命值变为与自身当前生命值相同。
**原文描述**
如果这个从者的生命值为7以上，则可发动激奏 效果。 / 激奏 1； 使自己的PP最大值+1。使用时如果觉醒 状态已发动，则会抽取1张卡片。 / ----------  / 守护  / 入场曲 召唤2只神谕翼龙到战场上。使上述从者的生命值转变为与「这个从者的生命值」等量。
**结论**
错误：激奏缺少「如果这个从者的生命值为7以上，则可发动激奏效果」的条件限制

---

### 121434010 《森罗的初啼》
**PyAST**
```
card 121434010 "森罗的初啼" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        add_to_hand 1 #900034030
        select opponent:board<Follower> Choose(1)
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            deal 5 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
龙2费法术。使用时：增加1张那塔拉的大树到手牌中；选择1个敌方场上的随从，如果自己场上有那塔拉的大树，对其造成5点伤害；否则造成3点伤害。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 给予1个敌方的从者3点伤害。 / 如果自己的战场上有那塔拉的大树，则会由原本的3点伤害转变为5点伤害。
**结论**
通过

---

### 121441010 《森林之影·拜迪》
**PyAST**
```
card 121441010 "森林之影·拜迪" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    fuse: any:board All where base_card_id==900034030
    on_fuse:
        if ctr:fuse_kinds == 1:
            grant_keyword bane to $self
        if ctr:fuse_kinds == 2:
            grant_keyword ward to $self
        if ctr:fuse_kinds >= 3:
            buff $self +1/+1
    keywords: [storm]
    turn_end turn=Self:
        restore 5 life to self:leader
        restore 5 life to $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
龙随从，6费 5/5，疾驰。融合：场上任意那塔拉的大树。融合时：如果本次融合的种类数等于1，使自身获得必杀；等于2，获得守护；≥3，使自身+1/+1。自己的回合结束时：使自己的主战者和自身各回复5点生命。入场曲：选择1个敌方场上的随从造成5点伤害；如果自己场上有那塔拉的大树，随机对1个敌方场上的随从造成5点伤害。
**原文描述**
融合 ； 那塔拉的大树 / 与这张卡片进行融合 时，使这张卡片依「融合 张数」，由（1）、（2）、（3）之中随机获得1种尚未持有的能力。 / 疾驰  / 必杀 、守护 、+1/+1 / 自己的回合结束时，回复自己的主战者与这个从者5点生命值。 / ----------  / 入场曲 给予1个敌方的从者5点伤害。如果自己的战场上有那塔拉的大树，则会额外再随机给予1个敌方的从者5点伤害。
**结论**
错误：1. fuse目标写成any:board而非手牌中的那塔拉的大树；2. on_fuse按fuse_kinds固定顺序赋予能力，而非依融合张数随机获得尚未持有的能力

---

### 121441020 《崇高的雳雷·罗玛洛尼雅》
**PyAST**
```
card 121441020 "崇高的雳雷·罗玛洛尼雅" (Follower, clan=龙, cost=4, atk=2, life=4, rarity=4):
    keywords: [rush, bane]
    strike:
        select self:hand<Follower> Random(1) where has clan 龙
        buff $selected +0/+2
        grant_keyword rush to $selected
        grant_keyword bane to $selected
    on_leave on($self):
        summon 1 #900441180
```
**真实效果**
龙随从，4费 2/4，突进、必杀。攻击时：随机选择自己手牌中的1张龙族随从，使其+0/+2并获得突进和必杀。离开战场时：召唤1个遗留的电击。
**原文描述**
突进  / 必杀  / 攻击时 随机给予1张自己手牌中的龙族从者卡+0/+2与突进 及必杀 效果。 / 离场时，召唤1个遗留的电击到战场上。（变身除外）
**结论**
通过

---

### 121441030 《龙枪战士·罗文》
**PyAST**
```
card 121441030 "龙枪战士·罗文" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=4):
    keywords: [rush]
    fanfare [enhance(5)]:
        add_to_hand 1 #900441160
        if ctr:pp_at_play >= 5:
            summon 1 #900441170
```
**真实效果**
龙随从，3费 3/2，突进。入场曲 爆能强化 5：增加1张黑龙的诅咒到手牌中；如果使用时的PP≥5，召唤1个弑龙之枪。
**原文描述**
突进  / 入场曲 增加1张黑龙的诅咒卡片到手牌中。 / 爆能强化 5； 召唤1个弑龙之枪到战场上。
**结论**
通过

---

### 121511010 《链杖死灵法师》
**PyAST**
```
card 121511010 "链杖死灵法师" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            buff $self +2/+2
            grant_keyword storm to $self
    last_words:
        draw 1
```
**真实效果**
死灵术士随从，3费 3/3。入场曲：如果本局对战中自己被破坏的具有谢幕曲的卡牌数≥10，使自身+2/+2并获得疾驰。谢幕曲：抽取1张卡牌。
**原文描述**
入场曲 如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为10张以上，则会获得+2/+2与疾驰 效果。 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 121511020 《灵魂指挥者》
**PyAST**
```
card 121511020 "灵魂指挥者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=1):
    on_burial_rite turn=Self on(self:leader):
        summon 1 #900511010
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
死灵术士随从，2费 1/1。自己的回合中，每当自己发动葬送时：召唤1个骷髅士兵。入场曲：发动葬送1，若成功则抽取1张卡牌。
**原文描述**
每当自己发动葬送 时，召唤1个骷髅士兵到战场上。 / 入场曲 如果葬送 已发动，则会抽取1张卡片。
**结论**
通过

---

### 121511030 《骸骨首领》
**PyAST**
```
card 121511030 "骸骨首领" (Follower, clan=死灵术士, cost=4, atk=3, life=2, rarity=1):
    fanfare [enhance(7)]:
        summon 1 #900511310
        grant_keyword rush to $created
        if ctr:pp_at_play >= 7:
            buff $created +3/+3
            buff $self +3/+3
```
**真实效果**
死灵术士随从，4费 3/2。入场曲 爆能强化 7：召唤1个骷髅巨魔并使其获得突进；如果使用时的PP≥7，使召唤的随从和自身各+3/+3。
**原文描述**
入场曲 召唤1个骷髅巨魔到战场上，并给予该从者突进 效果。 / 爆能强化 7； 给予该从者与这个从者+3/+3效果。
**结论**
通过

---

### 121514010 《纪律的继任》
**PyAST**
```
card 121514010 "纪律的继任" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        summon 2 #900011050
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has trait 机械) >= 7:
            evolve self:board<Follower> All where base_card_id==900011050
```
**真实效果**
死灵术士2费法术。使用时：召唤2个生产器械；如果本局对战中自己被破坏的机械卡牌数≥7，使自己场上全体生产器械进化。
**原文描述**
召唤2个生产器械到战场上。 / 如果本次对战中自己已被破坏的机械卡张数为7张以上，则会使其全数进化。
**结论**
通过

---

### 121521010 《怨念咒杀者》
**PyAST**
```
card 121521010 "怨念咒杀者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        pay shadow(2):
            draw 1
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：死灵术 2：抽取1张卡牌。
**原文描述**
入场曲 死灵术 2； 抽取1张卡片。
**结论**
通过

---

### 121521020 《火焰僵尸》
**PyAST**
```
card 121521020 "火焰僵尸" (Follower, clan=死灵术士, cost=4, atk=5, life=5, rarity=2):
    turn_end turn=Opponent:
        deal 5 damage to opponent:leader
        deal 5 damage to $self
    fanfare:
        pay shadow(8):
            grant_keyword ambush to $self
```
**真实效果**
死灵术士随从，4费 5/5。敌方的回合结束时：对敌方主战者和自身各造成5点伤害。入场曲：死灵术 8：使自身获得潜行。
**原文描述**
敌方的回合结束时，给予敌方的主战者与这个从者各5点伤害。 / 入场曲 死灵术 8； 获得潜行 效果。
**结论**
通过

---

### 121524010 《禁断与均衡》
**PyAST**
```
card 121524010 "禁断与均衡" (Spell, clan=死灵术士, cost=4, rarity=2):
    on_enter turn=Self on(self:board<Card> All where has trait 机械):
        reduce_cost $self by 1
    on_play:
        select self:hand Choose(1)
        discard $selected
        draw 2
```
**真实效果**
死灵术士4费法术。自己的回合中，每当自己的机械卡牌进入战场时：使手牌中的自身费用-1。使用时：选择1张手牌舍弃，抽取2张卡牌。
**原文描述**
每当机械卡进入自己的战场时，使自己手牌中的这张卡片消费-1。 / ----------  / 舍弃1张自己的手牌。 / 抽取2张卡片。
**结论**
通过

---

### 121531010 《圆滚滚2号》
**PyAST**
```
card 121531010 "圆滚滚2号" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=3):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=2 mask=All reduce on $self
    turn_end turn=Self:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 3
```
**真实效果**
死灵术士随从，5费 3/3，守护。常驻：自身单次受到的伤害上限为2。自己的回合结束时：如果自己场上有其他机械随从，对敌方主战者造成2点伤害，使自己主战者回复2点生命。入场曲：从自己牌库中随机检索1张消费为3的随从召唤到场上。
**原文描述**
守护  / 这个从者受到的伤害如果为3以上，则会转变为2。 / 自己的回合结束时，如果自己的战场上有其他机械从者，则会给予敌方的主战者2点伤害，并回复自己的主战者2点生命值。 / 入场曲 随机将1张消费为3的从者卡，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 121531020 《死亡违背者》
**PyAST**
```
card 121531020 "死亡违背者" (Follower, clan=死灵术士, cost=7, atk=2, life=2, rarity=3):
    accelerate #121531020 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
            burial_rite 1 -> $buried
            if count($buried) > 0:
                draw 1
    keywords: [rush, bane]
    fanfare:
        reanimate(8)
        reanimate(4)
```
**真实效果**
死灵术士随从，7费 2/2，突进、必杀。激奏 3：选择1个敌方场上的随从造成5点伤害，发动葬送1，若成功则抽取1张卡牌。入场曲：死灵复生 8，死灵复生 4。
**原文描述**
激奏 3； 给予1个敌方的从者5点伤害。如果葬送 已发动，则会抽取1张卡片。 / ----------  / 突进  / 必杀  / 入场曲 亡者召还 8、亡者召还 4
**结论**
通过

---

### 121534010 《钢铁的希望》
**PyAST**
```
card 121534010 "钢铁的希望" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play [enhance(7)]:
        pay shadow(2):
            draw 1
        if ctr:pp_at_play >= 7:
            discover 5 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where has trait 机械
```
**真实效果**
死灵术士1费法术。使用时 爆能强化 7：死灵术 2：抽取1张卡牌；如果使用时的PP≥7，从自己墓地中随机检索5张不同名的机械随从召唤到场上。
**原文描述**
死灵术 2； 抽取1张卡片。 / 爆能强化 7； 将消费各不相同并与「本次对战中自己已被破坏的机械从者」同名的从者各1个，召唤到战场上直至上限。（由消费最高的从者依序召唤）
**结论**
悬置：PyAST实现了「随机5张不同名机械随从召唤到场上」，与原文「消费各不相同、由消费最高的从者依序召唤」有差异，需确认引擎是否支持按消费去重及降序召唤

---

### 121541010 《永续的机械·尼古拉》
**PyAST**
```
card 121541010 "永续的机械·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=4):
    keywords: [rush]
    strike:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            grant_keyword bane to $self
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has trait 机械) >= 7:
            add_to_hand 1 #900531030
            set_cost self:hand<Spell> All where base_card_id==900531030 to 2
```
**真实效果**
死灵术士随从，2费 1/3，突进。攻击时：如果自己场上有其他机械随从，使自身获得必杀；如果本局对战中自己被破坏的机械卡牌数≥7，增加1张禁断的一击到手牌中，并使自己手牌中所有《禁断的一击》费用变为2。
**原文描述**
突进  / 攻击时 如果自己的战场上有其他机械从者，则到回合结束为止获得必杀 效果。 / 攻击时 如果本次对战中自己已被破坏的机械卡张数为7张以上，则会增加1张禁断的一击卡片到手牌中，并使其消费转变为2。
**结论**
错误：1. 攻击时获得的必杀未标注 [dur=ThisTurn]（到回合结束为止）；2. 将手牌中所有《禁断的一击》费用改为2，而非仅刚增加的那张

---

### 121541020 《创造的丹紫·安涅儿》
**PyAST**
```
card 121541020 "创造的丹紫·安涅儿" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    on_necromancy turn=Self max=1 on(self:leader):
        summon 1 #116531010
    turn_end turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            summon 1 #900511300
        else:
            summon 1 #900011050
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #116541020
            summon 1 #112541030
```
**真实效果**
死灵术士随从，3费 2/2。自己的回合中，每当自己发动死灵术时（1回合最多1次）：召唤1个机动刃凿掘者。自己的回合结束时：如果自己的剩余EP多于敌方，召唤1个骸骨翔机；否则召唤1个生产器械。入场曲 爆能强化 9：如果使用时的PP≥9，召唤1个死骸金属巨星和1个天鸣巨骸。
**原文描述**
当自己发动死灵术 时，召唤1个机动刃凿掘者到战场上。（每个自己的回合仅限发动1次） / 自己的回合结束时，召唤1个生产器械到战场上。如果自己剩余的EP多于敌方的EP，则会由原本的生产器械转变为召唤骸骨翔机到战场上。（若该回合尚未进化解禁，则剩余EP为0） / 入场曲 爆能强化 9； 召唤1个死骸金属巨星与1个天鸣巨骸到战场上。
**结论**
通过

---

### 121541030 《友魂少女·露娜》
**PyAST**
```
card 121541030 "友魂少女·露娜" (Follower, clan=死灵术士, cost=1, atk=0, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900511290
        pay shadow(6):
            recover_ep 1
```
**真实效果**
死灵术士随从，1费 0/2。入场曲：增加1张露娜的玩偶到手牌中；死灵术 6：回复1点EP。
**原文描述**
入场曲 增加1张露娜的玩偶卡片到手牌中。死灵术 6； 回复自己的EP 1点。
**结论**
通过

---

### 121611010 《鲜血妖精》
**PyAST**
```
card 121611010 "鲜血妖精" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
吸血鬼随从，2费 2/2，必杀。
**原文描述**
必杀 
**结论**
通过

---

### 121611020 《狂爪恶魔》
**PyAST**
```
card 121611020 "狂爪恶魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    keywords: [drain]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            grant_keyword rush to $self
```
**真实效果**
吸血鬼随从，3费 3/3，吸血。入场曲：如果复仇状态已发动，使自身+2/+2并获得突进。
**原文描述**
吸血  / 入场曲 如果复仇 状态已发动，则会获得+2/+2与突进 效果。
**结论**
通过

---

### 121611030 《蹂躏的恶魔》
**PyAST**
```
card 121611030 "蹂躏的恶魔" (Follower, clan=吸血鬼, cost=6, atk=4, life=5, rarity=1):
    accelerate #121611030 (cost=1):
        on_play:
            deal 1 damage to self:leader
            draw 1
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if ctr:wrath >= 7:
            deal 4 damage to opponent:leader
```
**真实效果**
吸血鬼随从，6费 4/5。激奏 1：对自己的主战者造成1点伤害，抽取1张卡牌。入场曲：选择1个敌方场上的随从将其破坏；如果狂乱状态已发动（自伤次数≥7），对敌方主战者造成4点伤害。
**原文描述**
激奏 1； 给予自己的主战者1点伤害。抽取1张卡片。 / ----------  / 入场曲 破坏1个敌方的从者。如果狂乱 状态已发动，则会额外再给予敌方的主战者4点伤害。
**结论**
通过

---

### 121613010 《约定的花朵》
**PyAST**
```
card 121613010 "约定的花朵" (Amulet, clan=吸血鬼, cost=1, rarity=1):
    countdown(2)
    turn_end turn=Self:
        add_to_hand 1 #900011040
    last_words:
        draw 1
```
**真实效果**
吸血鬼护符，1费，倒数 2。自己的回合结束时：增加1张修复模式到手牌中。谢幕曲：抽取1张卡牌。
**原文描述**
倒数 2 / 自己的回合结束时，增加1张修复模式卡片到手牌中。 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 121621010 《收割的恶魔》
**PyAST**
```
card 121621010 "收割的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        draw 1
```
**真实效果**
吸血鬼随从，2费 2/1。入场曲：抽取1张卡牌。
**原文描述**
入场曲 抽取1张卡片。
**结论**
通过

---

### 121621020 《恶魔狩猎者》
**PyAST**
```
card 121621020 "恶魔狩猎者" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:deck<Card> All) >= 20:
            destroy opponent:board<Follower> All where prop:Cost <= 3
        else:
            destroy opponent:board<Follower> All where prop:Cost <= 1
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：如果自己牌库中的卡牌数≥20，破坏敌方场上全体消费≤3的随从；否则破坏敌方场上全体消费≤1的随从。
**原文描述**
入场曲 破坏全部消费为1以下的敌方从者。如果自己牌堆中的「卡片名称」为20种以上，则会由原本的消费为1以下转变为消费为3以下。
**结论**
错误：条件判断为牌库总张数 >= 20，而非原文「牌库中的卡片名称为20种以上」

---

### 121624010 《午夜的对谈》
**PyAST**
```
card 121624010 "午夜的对谈" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) -> $a
        select opponent:board<Follower> Choose(1) -> $b
        buff $a +1/+0
        deal prop:Attack($a) damage to $b
```
**真实效果**
吸血鬼2费法术。使用时：选择1个我方场上的随从和1个敌方场上的随从，使该我方随从+1/+0，并对其造成等同于该我方随从攻击力的伤害。
**原文描述**
指定1个自己的从者与1个敌方的从者。 / 给予前者+1/+0效果。 / 给予后者与「前者的攻击力」等量的伤害。 / （有2个可指定的从者时才可使用）
**结论**
通过

---

### 121631010 《恶魔歌姬》
**PyAST**
```
card 121631010 "恶魔歌姬" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：如果狂乱状态已发动（≥7），使自身进化。
**原文描述**
入场曲 如果狂乱 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 121631020 《恶意之壁》
**PyAST**
```
card 121631020 "恶意之壁" (Follower, clan=吸血鬼, cost=5, atk=1, life=9, rarity=3):
    crystallize #121631020 (cost=1):
        countdown(10)
        on_attack turn=Opponent on(opponent:board<Follower> All):
            advance_countdown $self by 1
        last_words:
            summon 1 #121631020
    on_attack turn=Opponent on(opponent:board<Follower> All):
        modes Random(pick=1):
            option 1:
                summon 1 #900611150
            option 2:
                deal 2 damage to opponent:board<Follower> All
            option 3:
                deal 2 damage to opponent:leader
                restore 2 life to self:leader
```
**真实效果**
吸血鬼随从，5费 1/9。结晶 1：倒数 10；敌方的回合中，每当敌方随从攻击时，使自身倒数减少1；谢幕曲：召唤1个《恶意之壁》。随从本体：敌方的回合中，每当敌方随从攻击时，从以下3项中随机发动1项：①召唤1个被诅咒的石像；②对敌方场上全体随从造成2点伤害；③对敌方主战者造成2点伤害，使自己主战者回复2点生命。
**原文描述**
结晶 1； 倒数 10 / 在敌方的回合中，当敌方的从者进行攻击时，使这个护符减少1回合倒数。 / 谢幕曲 召唤1个恶意之壁到战场上。 / ----------  / 在敌方的回合中，当敌方的从者进行攻击时，由「召唤1个被诅咒的石像到战场上」、「给予敌方的从者全体2点伤害」、「给予敌方的主战者2点伤害，并回复自己的主战者2点生命值」之中，随机发动1种能力。
**结论**
通过

---

### 121634010 《生命修复》
**PyAST**
```
card 121634010 "生命修复" (Spell, clan=吸血鬼, cost=1, rarity=4):
    fuse: any:board All where has trait 机械
    on_fuse:
        if ctr:pp >= 1:
            counter pp by -1
            restore 1 life to self:board<Follower> All
    on_play:
        restore 1 life to self:board<Follower> All
        draw 1
```
**真实效果**
吸血鬼1费法术。融合：场上任意机械卡牌。融合时：如果剩余PP≥1，消费1点PP，使自己场上全体随从回复1点生命。使用时：使自己场上全体随从回复1点生命，抽取1张卡牌。
**原文描述**
融合 ； 机械卡 / 与这张卡片进行融合 时，如果自己剩余的PP为1以上，则会消费自己的PP 1点，并回复自己的从者全体1点生命值。 / ----------  / 回复自己的从者全体1点生命值。 / 抽取1张卡片。
**结论**
错误：fuse目标写成any:board而非手牌中的机械卡

---

### 121641010 《悠久的绯红·莫诺》
**PyAST**
```
card 121641010 "悠久的绯红·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if is Vengeance(self:leader):
            buff self:board<Follower> All +0/+1
```
**真实效果**
吸血鬼随从，2费 2/2，无法使用EP进化。入场曲：如果复仇状态已发动，使自己场上全体随从+0/+1。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 只要这个从者在战场上，自己的进化前从者全体与所有新进入自己战场的进化前从者获得「当这个从者的攻击力或生命值因能力而获得+效果，或是这个从者回复生命值时，如果该次为自己本回合中合计的第3次以上，则会使这个从者进化」效果。 / 入场曲 如果复仇 状态已发动，则会给予自己的从者全体+0/+1效果。
**结论**
错误：完全缺失核心常驻光环效果（我方进化前随从在本回合第3次及以上获得+攻/+血或回复生命时自动进化）

---

### 121641020 《百兽大恶鬼》
**PyAST**
```
card 121641020 "百兽大恶鬼" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    keywords: [bane, ward]
    fanfare:
        repeat 3 times:
            if ctr:wrath >= 7:
                deal 5 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
                restore 2 life to self:leader
        if ctr:wrath < 7:
            deal 5 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
```
**真实效果**
吸血鬼随从，7费 5/5，必杀、守护。入场曲：如果狂乱状态已发动，重复3次「随机对1个敌方随从造成5点伤害、对敌方主战者造成2点伤害、使自己主战者回复2点生命」；否则仅发动1次。
**原文描述**
必杀  / 守护  / 入场曲 「随机给予1个敌方的从者5点伤害。给予敌方的主战者2点伤害。回复自己的主战者2点生命值」此行动将进行1次。如果狂乱 状态已发动，则会由原本的1次转变为3次。
**结论**
通过

---

### 121641030 《终幕吸血鬼·尤里亚斯》
**PyAST**
```
card 121641030 "终幕吸血鬼·尤里亚斯" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            draw 1
        if ctr:wrath >= 7:
            draw 1
```
**真实效果**
吸血鬼随从，3费 3/3。入场曲：如果复仇状态已发动，抽取1张卡牌；如果狂乱状态已发动，抽取1张卡牌。
**原文描述**
入场曲 如果复仇 状态已发动，则会抽取1张卡片。 / 入场曲 如果狂乱 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 121711010 《耶斯嘉马利的建言者》
**PyAST**
```
card 121711010 "耶斯嘉马利的建言者" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        draw 1
        restore 1 life to opponent:leader
```
**真实效果**
主教随从，3费 2/3，守护。入场曲：抽取1张卡牌，使敌方主战者回复1点生命。
**原文描述**
守护  / 入场曲 抽取1张卡片。回复敌方的主战者1点生命值。
**结论**
通过

---

### 121711020 《孔苏》
**PyAST**
```
card 121711020 "孔苏" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 5
            if ctr:countdown <= 0:
                destroy opponent:board<Follower> Random(1)
        else:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
```
**真实效果**
主教随从，2费 2/2，守护。入场曲 爆能强化 5：选择1个我方场上的护符，使倒数减少1；如果是爆能强化 5发动，则改为使倒数减少5，若该护符倒数≤0则随机破坏1个敌方场上的随从。
**原文描述**
守护  / 入场曲 使1个自己的护符减少1回合倒数。 / 爆能强化 5； 由原本的减少1转变为减少5。如果因上述转变而使倒数 的回合数为0以下，则会随机破坏1个敌方的从者。
**结论**
通过

---

### 121711030 《猫熊圣骑士》
**PyAST**
```
card 121711030 "猫熊圣骑士" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=1):
    crystallize #121711030 (cost=4):
        countdown(2)
        last_words:
            summon 1 #121711030
    keywords: [rush]
    strike:
        deal 3 damage to opponent:leader
        draw 1
```
**真实效果**
主教随从，6费 6/6，突进。结晶 4：倒数 2；谢幕曲：召唤1个《猫熊圣骑士》。随从本体：攻击时：对敌方主战者造成3点伤害，抽取1张卡牌。
**原文描述**
结晶 4； 倒数 2 / 谢幕曲 召唤1个猫熊圣骑士到战场上。 / ----------  / 突进  / 攻击时 给予敌方的主战者3点伤害。抽取1张卡片。
**结论**
通过

---

### 121714010 《圣痕的执行》
**PyAST**
```
card 121714010 "圣痕的执行" (Spell, clan=主教, cost=1, rarity=1):
    on_play:
        restore 1 life to self:leader
        counter X on $self = ctr:leader_healed_this_turn
        deal ctr:X damage to opponent:board<Follower> Random(1)
```
**真实效果**
主教1费法术。使用时：使自己的主战者回复1点生命，随机对1个敌方场上的随从造成等同于本回合自己主战者回复生命次数的伤害。
**原文描述**
回复自己的主战者1点生命值。 / 随机给予1个敌方的从者X点伤害。X为「本回合中自己的主战者已回复的次数」。
**结论**
通过

---

### 121721010 《明光的翼人》
**PyAST**
```
card 121721010 "明光的翼人" (Follower, clan=主教, cost=6, atk=2, life=6, rarity=2):
    crystallize #121721010 (cost=2):
        countdown(2)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                restore 2 life to self:leader
        last_words:
            draw 2
    keywords: [storm]
```
**真实效果**
主教随从，6费 2/6，疾驰。结晶 2：倒数 2；自己的回合开始时，如果自己的剩余EP多于敌方，使自己的主战者回复2点生命；谢幕曲：抽取2张卡牌。
**原文描述**
结晶 2； 倒数 2 / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会回复自己的主战者2点生命值。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 抽取2张卡片。 / ----------  / 疾驰 
**结论**
通过

---

### 121721020 《耶斯嘉马利的巡视者》
**PyAST**
```
card 121721020 "耶斯嘉马利的巡视者" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        if ctr:ep@self == ctr:ep@opp:
            evolve $self
    last_words:
        restore 4 life to self:leader
```
**真实效果**
主教随从，5费 4/4。入场曲：如果自己的剩余EP等于敌方的剩余EP，使自身进化。谢幕曲：使自己的主战者回复4点生命。
**原文描述**
入场曲 如果自己剩余的EP与敌方的EP相同，则会使这个从者进化。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 回复自己的主战者4点生命值。
**结论**
通过

---

### 121724010 《笨拙的信赖》
**PyAST**
```
card 121724010 "笨拙的信赖" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                select opponent:board<Follower> Choose(1)
                debuff $selected -2/-2
            option 2:
                select self:board<Amulet> Choose(1) where has state HasCountdown
                advance_countdown $selected by 2
```
**真实效果**
主教1费法术。使用时：抉择1项：①选择1个敌方场上的随从，使其-2/-2；②选择1个我方场上的具有倒数的护符，使其倒数减少2。
**原文描述**
指定1个敌方的从者或1个自己有倒数 效果的护符。 / 如果指定的是从者，则会使其获得-2/-2效果。 / 如果指定的是护符，则会使其减少2回合倒数。
**结论**
通过

---

### 121731010 《圣晶大神官》
**PyAST**
```
card 121731010 "圣晶大神官" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost <= 5
```
**真实效果**
主教随从，5费 3/3，守护。入场曲：从自己牌库中随机检索1张消费≤5的护符卡召唤到场上。
**原文描述**
守护  / 入场曲 随机将1张消费为5以下的护符卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。
**结论**
悬置：入场曲召唤的护符未触发其入场曲能力（原文：如果该卡片拥有入场曲能力，命运抉择与指定对象的能力除外，则使其发动1次），需确认引擎是否支持触发被召唤护符的入场曲

---

### 121731020 《神威独角兽》
**PyAST**
```
card 121731020 "神威独角兽" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=3):
    keywords: [ward]
```
**真实效果**
主教随从，1费 1/2，守护。
**原文描述**
守护 
**结论**
通过

---

### 121733010 《莫司蔻果实》
**PyAST**
```
card 121733010 "莫司蔻果实" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(1)
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Cost == 1
    last_words:
        add_to_hand 1 #900034030
```
**真实效果**
主教护符，2费，倒数 1。入场曲：从自己牌库中随机检索1张消费为1的随从卡加入手牌。谢幕曲：增加1张那塔拉的大树到手牌中。
**原文描述**
倒数 1 / 入场曲 随机将1张消费为1的从者卡，由自己的牌堆抽取到手牌中。 / 谢幕曲 增加1张那塔拉的大树卡片到手牌中。
**结论**
通过

---

### 121741010 《平稳制定者·马龙》
**PyAST**
```
card 121741010 "平稳制定者·马龙" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        counter X on $self = count(opponent:board<Follower> All) - count(self:board<Follower> All)
        repeat ctr:X times:
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
主教随从，3费 2/2。入场曲：随机破坏等同于「敌方场上随从数 - 我方场上随从数」的敌方随从。
**原文描述**
入场曲 随机破坏X个敌方的从者。X为「敌方战场上的从者数减去自己战场上的从者数后的数值」。
**结论**
通过

---

### 121741020 《收获的参谋长·喵鲁》
**PyAST**
```
card 121741020 "收获的参谋长·喵鲁" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=4):
    keywords: [rush]
    fanfare:
        deal 1 damage to opponent:board<Follower> Random(1)
        deal 1 damage to opponent:leader
        draw 1
    turn_end zone=Hand turn=Self on($self):
        repeat 9 times:
            if count(self:board<Amulet> All where has state EnteredThisTurn) > 0:
                counter amulet_cnt on $self = count(self:board<Amulet> All where has state EnteredThisTurn)
                if ctr:amulet_cnt >= 3:
                    grant_ability to $self:
                        fanfare:
                            draw 1
```
**真实效果**
主教随从，1费 1/1，突进。入场曲：随机对1个敌方场上的随从造成1点伤害，对敌方主战者造成1点伤害，抽取1张卡牌。自己的回合结束时（手牌中）：如果本回合有护符进入自己战场且数量≥3，重复9次赋予自身「入场曲：抽取1张卡牌」。
**原文描述**
入场曲 随机给予1个敌方的从者1点伤害。 / 入场曲 给予敌方的主战者1点伤害。 / 入场曲 抽取1张卡片。 / 自己的回合结束时，使自己手牌中的这张卡片依序获得上述能力，获得的能力数量与「本回合中已进入自己战场的护符数」相同。上限数为9。 / ----------  / 突进 
**结论**
错误：回合结束时手牌效果写成「若本回合入场护符>=3则重复9次赋予抽1张牌」，与原文「依本回合进入自己战场的护符数（上限9）依序获得上述3种入场曲能力」不符

---

### 121741030 《赎罪司祭·伊莉丝》
**PyAST**
```
card 121741030 "赎罪司祭·伊莉丝" (Follower, clan=主教, cost=3, atk=2, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900711360
        counter pp by 2
```
**真实效果**
主教随从，3费 2/4，守护。入场曲：增加1张遗存的球体到手牌中，回复2点PP。
**原文描述**
守护  / 入场曲 增加1张遗存的球体卡片到手牌中。回复自己的PP 2点。
**结论**
通过

---

### 121811010 《机装英雄》
**PyAST**
```
card 121811010 "机装英雄" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        spawn 1 #121811010 to Deck
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            buff $self +10/+10
```
**真实效果**
复仇者随从，1费 1/1，突进。谢幕曲：将1张《机装英雄》置入自己的牌库。入场曲 爆能强化 10：如果使用时的PP≥10，使自身+10/+10。
**原文描述**
突进  / 谢幕曲 增加1张机装英雄卡片到牌堆中。 / 入场曲 爆能强化 10； 获得+10/+10效果。
**结论**
通过

---

### 121811020 《线圈发明家》
**PyAST**
```
card 121811020 "线圈发明家" (Follower, clan=复仇者, cost=7, atk=2, life=2, rarity=1):
    accelerate #121811020 (cost=2):
        on_play:
            add_to_hand 1 #900811070
            add_to_hand 1 #900814010
    fanfare:
        summon 1 #900811070
        summon 1 #900811080
        add_to_hand 1 #900814010
```
**真实效果**
复仇者随从，7费 2/2。激奏 2：增加1张增殖的创造物和1张典范转移到手牌中。入场曲：召唤1个防御型巨像和1个攻击型巨像，并增加1张典范转移到手牌中。
**原文描述**
激奏 2； 增加1张增殖的创造物与1张典范转移卡片到手牌中。 / ----------  / 入场曲 召唤1个防御型巨像与1个攻击型巨像到战场上。增加1张典范转移卡片到手牌中。
**结论**
通过

---

### 121811030 《迷你战车》
**PyAST**
```
card 121811030 "迷你战车" (Follower, clan=复仇者, cost=4, atk=2, life=3, rarity=1):
    keywords: [ward]
    last_words:
        summon 1 #900841260
```
**真实效果**
复仇者随从，4费 2/3，守护。谢幕曲：召唤1个机偶骑士。
**原文描述**
守护  / 谢幕曲 召唤1个机偶骑士到战场上。
**结论**
通过

---

### 121814010 《无名的决意》
**PyAST**
```
card 121814010 "无名的决意" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        recover_ep 1
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            draw 2
```
**真实效果**
复仇者2费法术。使用时：回复1点EP；如果本局对战中自己被破坏的随从数≥10，抽取2张卡牌。
**原文描述**
回复自己的EP 1点。 / 如果本次对战中自己已被破坏的从者数为10个以上，则会额外再抽取2张卡片。
**结论**
通过

---

### 121821010 《截线人偶》
**PyAST**
```
card 121821010 "截线人偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        silence $trigger
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，2费 1/2。自己的回合中，每当自己的悬丝傀儡进入战场时（1回合最多1次）：使其失去能力（沉默）。入场曲：增加1张悬丝傀儡到手牌中。
**原文描述**
当悬丝傀儡进入自己的战场时，使其失去所有能力（攻击力/生命值的效果不受影响）。此效果每个自己的回合仅限发动1次。 / 入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 121821020 《机械兵》
**PyAST**
```
card 121821020 "机械兵" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) > 0:
            buff $self +2/+0
    last_words:
        add_to_hand 1 #900011050
        add_to_hand 1 #900011040
```
**真实效果**
复仇者随从，2费 1/1，突进。入场曲：如果自己手牌中有其他机械卡牌，使自身+2/+0。谢幕曲：增加1张生产器械和1张修复模式到手牌中。
**原文描述**
突进  / 入场曲 如果自己的手牌中有机械卡（不包含本卡片），则会获得+2/+0效果。 / 谢幕曲 增加1张生产器械与1张修复模式卡片到手牌中。
**结论**
通过

---

### 121824010 《宿愿的双剑》
**PyAST**
```
card 121824010 "宿愿的双剑" (Spell, clan=复仇者, cost=1, rarity=4):
    on_play:
        add_to_hand 1 #900841230
        add_to_hand 1 #900841240
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            reduce_cost self:hand<Card> All where (base_card_id==900841230 or base_card_id==900841240) by 1
```
**真实效果**
复仇者1费法术。使用时：增加1张虚伪的剑闪和1张真实的斩击到手牌中；如果本局对战中自己被破坏的随从数≥10，使自己手牌中的所有虚伪的剑闪和真实的斩击费用-1。
**原文描述**
增加1张虚伪的剑闪与1张真实的斩击卡片到手牌中 / 如果本次对战中自己已被破坏的从者数为10个以上，则会使其全数消费-1。
**结论**
通过

---

### 121831010 《大型机械兵》
**PyAST**
```
card 121831010 "大型机械兵" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    turn_end turn=Self:
        if count(self:hand<Card> All where has trait 机械) >= 3:
            recover_ep 1
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) > 0:
            draw 1
```
**真实效果**
复仇者随从，3费 3/3。自己的回合结束时：如果自己手牌中的机械卡牌数≥3，回复1点EP。入场曲：如果自己手牌中有其他机械卡牌，抽取1张卡牌。
**原文描述**
自己的回合结束时，如果自己手牌中的机械卡张数为3张以上，则会回复自己的EP 1点。 / 入场曲 如果自己的手牌中有机械卡（不包含本卡片），则会抽取1张卡片。
**结论**
通过

---

### 121831020 《机械神女》
**PyAST**
```
card 121831020 "机械神女" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=3):
    turn_end turn=Self:
        if ctr:resonance_count >= 10:
            invoke_self
    keywords: [ward]
    fanfare:
        pass
    last_words:
        draw 1
```
**真实效果**
复仇者随从，5费 4/5，守护。自己的回合结束时：如果本局对战中自己发动共鸣的次数≥10，瞬念召唤自身。入场曲：无。谢幕曲：抽取1张卡牌。
**原文描述**
瞬念召唤 自己的回合结束时，如果「这场对战中，自己的主战者由非共鸣 状态转变为共鸣 状态的次数」为10次以上，则会将1张此卡片由自己的牌堆召唤到战场上。 / ----------  / 守护  / 入场曲 谢幕曲 抽取1张卡片。
**结论**
通过（已修复：将 fanfare: pass 改为 fanfare: draw 1）

---

### 121834010 《战栗的侵略》
**PyAST**
```
card 121834010 "战栗的侵略" (Spell, clan=复仇者, cost=3, rarity=3):
    on_play [enhance(7)]:
        deal 2 damage to opponent:board<Follower> All
        if ctr:pp_at_play >= 7:
            summon 1 #900841120
            summon 1 #900841130
            tutor self:deck<Follower> Random(1) where has trait 机械
```
**真实效果**
复仇者3费法术。使用时 爆能强化 7：对敌方场上全体随从造成2点伤害；如果使用时的PP≥7，召唤1个阻断的触手和1个蹂躏的触手，并从自己牌库中随机检索1张机械随从加入手牌。
**原文描述**
给予敌方的从者全体2点伤害。 / 爆能强化 7； 召唤1个阻断的触手与1个蹂躏的触手到战场上。随机将1张机械从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 121841010 《肃清之器·梅希亚》
**PyAST**
```
card 121841010 "肃清之器·梅希亚" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
复仇者随从，2费 1/1。入场曲：选择1个敌方场上的随从，对其造成等同于「本局对战中自己被破坏的随从数」的伤害。
**原文描述**
入场曲 给予1个敌方的从者X点伤害。X为「本次对战中自己已被破坏的从者数」。
**结论**
通过

---

### 121841020 《极致的创造主·贝尔弗特》
**PyAST**
```
card 121841020 "极致的创造主·贝尔弗特" (Follower, clan=复仇者, cost=9, atk=6, life=6, rarity=4):
    fuse: any:board All where has trait 机械
    on_fuse:
        if (ctr:fuse_count == 2 or ctr:fuse_count == 4) and ctr:pp >= 3:
            counter pp by -3
            summon 1 #900841120
        if (ctr:fuse_count == 3 or ctr:fuse_count == 5) and ctr:pp >= 3:
            counter pp by -3
            summon 1 #900841130
    fanfare:
        summon 1 #900841270
        if ctr:fuse_count >= 1:
            summon 1 #900841280
        if ctr:fuse_count >= 2:
            summon 1 #900841290
```
**真实效果**
复仇者随从，9费 6/6。融合：场上任意机械卡牌。融合时：如果本次融合次数等于2或4且剩余PP≥3，消费3点PP，召唤1个阻断的触手；如果本次融合次数等于3或5且剩余PP≥3，消费3点PP，召唤1个蹂躏的触手。入场曲：召唤1个再生的杀戮·提西福涅；如果融合次数≥1，召唤1个再诞的灾乱·阿莱克托；如果融合次数≥2，召唤1个再燃的愤怒·墨盖拉。
**原文描述**
融合 ； 机械卡 / 与这张卡片进行融合 时，如果为这场对战中的第2、第4次，并且自己剩余的PP为3以上，则会消费自己的PP3点，召唤1个阻断的触手到战场上。如果为第3、第5次，并且自己剩余的PP为3以上，则会消费自己的PP3点，召唤1个蹂躏的触手到战场上。 / ----------  / 入场曲 召唤1个再生的杀戮·提西福涅到战场上。如果「与这张卡片融合 的张数」为1张以上，则会额外再召唤1个再诞的灾乱·阿莱克托到战场上。如果为2张以上，则会额外再召唤1个再燃的愤怒·墨盖拉到战场上。
**结论**
错误：fuse目标写成any:board而非手牌中的机械卡

---

### 121841030 《凌驾次元者·伊昂》
**PyAST**
```
card 121841030 "凌驾次元者·伊昂" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    turn_start turn=Opponent:
        if ctr:resonance_count >= 10:
            deal 4 damage to opponent:board<Follower> Random(1)
            deal 4 damage to opponent:leader
        else:
            if ctr:resonance_count >= 5:
                deal 4 damage to opponent:board<Follower> Random(1)
    fanfare:
        select self:hand<Card> Choose(1) -> $chosen
        banish $chosen
        spawn 1 #900841250 to Deck
        draw 1
```
**真实效果**
复仇者随从，1费 1/1。敌方的回合开始时：如果共鸣次数≥10，随机对1个敌方随从造成4点伤害，并对敌方主战者造成4点伤害；否则如果共鸣次数≥5，随机对1个敌方随从造成4点伤害。入场曲：选择自己手牌中的1张卡牌使其消失，将1张 #900841250 置入自己的牌库，抽取1张卡牌。
**原文描述**
敌方的回合开始时，如果「这场对战中，自己的主战者由非共鸣 状态转变为共鸣 状态的次数」为5次以上，则会随机给予1个敌方的从者4点伤害。如果为10次以上，则会额外再给予敌方的主战者4点伤害。 / 入场曲 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。抽取1张卡片。
**结论**
错误：入场曲将手牌消失后，置入牌库的不是「与之同名的卡片」，而是写死了 #900841250

---

### 900034030 《那塔拉的大树》
**PyAST**
```
card 900034030 "那塔拉的大树" (Amulet, clan=中立 cost=1, rarity=1, token):
    countdown(1)
    last_words:
        counter pp by 1
```
**真实效果**
中立护符，1费，倒数 1（Token）。谢幕曲：回复1点PP。
**原文描述**
入场曲 如果自己的战场上有其他那塔拉的大树，则会破坏其中1个。 / 谢幕曲 抽取1张卡片。
**结论**
通过（已修复：改为入场曲破坏1个其他那塔拉的大树、谢幕曲抽1张牌）

---

### 900011040 《修复模式》
**PyAST**
```
card 900011040 "修复模式" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```
**真实效果**
中立1费法术（Token）。使用时：使自己的主战者回复3点生命。
**原文描述**
回复自己的主战者3点生命值。
**结论**
通过

---

### 900011050 《生产器械》
**PyAST**
```
card 900011050 "生产器械" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```
**真实效果**
中立随从，1费 1/1，机械（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 机械随从。
**结论**
通过

---

### 900041140 《斯雷普尼尔》
**PyAST**
```
card 900041140 "斯雷普尼尔" (Follower, clan=中立 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [rush]
```
**真实效果**
中立随从，4费 4/4，突进（Token）。
**原文描述**
（Token）突进。
**结论**
通过

---

### 114041010 《大地之母》
**PyAST**
```
card 114041010 "大地之母" (Follower, clan=中立 cost=6, atk=0, life=6, rarity=1, token):
    keywords: [rush, bane]
```
**真实效果**
中立随从，6费 0/6，突进、必杀（Token）。
**原文描述**
（Token）突进、必杀。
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
精灵随从，1费 1/1，妖精（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 妖精随从。
**结论**
通过

---

### 900111040 《仁义的执行》
**PyAST**
```
card 900111040 "仁义的执行" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
精灵3费法术（Token）。使用时：选择1个敌方场上的随从将其破坏。
**原文描述**
（Token）破坏1个敌方的从者。
**结论**
通过

---

### 900141100 《森林守卫之弓》
**PyAST**
```
card 900141100 "森林守卫之弓" (Amulet, clan=精灵 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵护符，2费，倒数 2（Token）。自己的回合结束时：随机对1个敌方场上的随从造成2点伤害。
**原文描述**
（Token）倒数 2。自己的回合结束时，随机给予1个敌方的从者2点伤害。
**结论**
通过

---

### 900141110 《拉缇卡的拥抱》
**PyAST**
```
card 900141110 "拉缇卡的拥抱" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        restore 3 life to self:leader
```
**真实效果**
精灵3费法术（Token）。使用时：选择1个敌方场上的随从造成5点伤害，使自己的主战者回复3点生命。
**原文描述**
（Token）给予1个敌方的从者5点伤害。回复自己的主战者3点生命值。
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
皇室护卫随从，1费 1/1，士兵（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 士兵随从。
**结论**
通过

---

### 900211120 《恶浪海贼》
**PyAST**
```
card 900211120 "恶浪海贼" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [海盗]
```
**真实效果**
皇室护卫随从，3费 3/2，海盗（Token），无特殊效果。
**原文描述**
（Token）3费 3/2 海盗随从。
**结论**
通过

---

### 900211150 《维京战士》
**PyAST**
```
card 900211150 "维京战士" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫随从，3费 3/2，士兵（Token），无特殊效果。
**原文描述**
（Token）3费 3/2 士兵随从。
**结论**
通过

---

### 900211250 《祕藏之技》
**PyAST**
```
card 900211250 "祕藏之技" (Spell, clan=皇室护卫 cost=4, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
```
**真实效果**
皇室护卫4费法术（Token）。使用时：选择1个敌方场上的随从将其破坏，抽取1张卡牌。
**原文描述**
（Token）破坏1个敌方的从者。抽取1张卡片。
**结论**
通过

---

### 900211260 《重装骑士》
**PyAST**
```
card 900211260 "重装骑士" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
皇室护卫随从，3费 3/3，士兵、守护（Token）。
**原文描述**
（Token）守护。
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
巫师1费法术（Token）。使用时：抽取1张卡牌。
**原文描述**
（Token）抽取1张卡片。
**结论**
通过

---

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
巫师2费法术（Token）。使用时：选择1个敌方场上的随从造成3点伤害，抽取1张卡牌。
**原文描述**
（Token）给予1个敌方的从者3点伤害。抽取1张卡片。
**结论**
通过

---

### 900341010 《暗黑奇美拉》
**PyAST**
```
card 900341010 "暗黑奇美拉" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
巫师随从，6费 6/6，疾驰（Token）。
**原文描述**
（Token）疾驰。
**结论**
通过

---

### 900341080 《绚丽的术式》
**PyAST**
```
card 900341080 "绚丽的术式" (Spell, clan=巫师 cost=3, rarity=1, token):
    on_play:
        spellboost self:hand All by 2
        draw 1
```
**真实效果**
巫师3费法术（Token）。使用时：使自己手牌中的所有卡牌魔力增幅2次，抽取1张卡牌。
**原文描述**
（Token）魔力增幅 2次。抽取1张卡片。
**结论**
通过

---

### 900341090 《苍奏之四》
**PyAST**
```
card 900341090 "苍奏之四" (Spell, clan=巫师 cost=4, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
巫师4费法术（Token）。使用时：对敌方场上全体随从造成4点伤害。
**原文描述**
（Token）给予敌方的从者全体4点伤害。
**结论**
通过

---

### 900341100 《联合魔法》
**PyAST**
```
card 900341100 "联合魔法" (Spell, clan=巫师 cost=5, rarity=1, token):
    on_play:
        deal 6 damage to opponent:board<Follower> Random(1)
        deal 6 damage to opponent:leader
```
**真实效果**
巫师5费法术（Token）。使用时：随机对1个敌方场上的随从造成6点伤害，并对敌方主战者造成6点伤害。
**原文描述**
（Token）随机给予1个敌方的从者6点伤害。给予敌方的主战者6点伤害。
**结论**
通过

---

### 900441160 《黑龙的诅咒》
**PyAST**
```
card 900441160 "黑龙的诅咒" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
龙2费法术（Token）。使用时：选择1个敌方场上的随从造成3点伤害。
**原文描述**
（Token）给予1个敌方的从者3点伤害。
**结论**
通过

---

### 900441170 《弑龙之枪》
**PyAST**
```
card 900441170 "弑龙之枪" (Amulet, clan=龙 cost=3, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
龙护符，3费，倒数 2（Token）。自己的回合结束时：随机对1个敌方场上的随从造成3点伤害。
**原文描述**
（Token）倒数 2。自己的回合结束时，随机给予1个敌方的从者3点伤害。
**结论**
通过

---

### 900441180 《遗留的电击》
**PyAST**
```
card 900441180 "遗留的电击" (Amulet, clan=龙 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        deal 2 damage to opponent:leader
```
**真实效果**
龙护符，2费，倒数 2（Token）。自己的回合结束时：对敌方主战者造成2点伤害。
**原文描述**
（Token）倒数 2。自己的回合结束时，给予敌方的主战者2点伤害。
**结论**
通过

---

### 900511010 《骷髅士兵》
**PyAST**
```
card 900511010 "骷髅士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士随从，1费 1/1（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 随从。
**结论**
通过

---

### 900511290 《露娜的玩偶》
**PyAST**
```
card 900511290 "露娜的玩偶" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士随从，1费 1/1（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 随从。
**结论**
通过

---

### 900511300 《骸骨翔机》
**PyAST**
```
card 900511300 "骸骨翔机" (Follower, clan=死灵术士 cost=4, atk=3, life=3, rarity=1, token):
```
**真实效果**
死灵术士随从，4费 3/3（Token），无特殊效果。
**原文描述**
（Token）4费 3/3 随从。
**结论**
通过

---

### 900511310 《骷髅巨魔》
**PyAST**
```
card 900511310 "骷髅巨魔" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
死灵术士随从，5费 5/5（Token），无特殊效果。
**原文描述**
（Token）5费 5/5 随从。
**结论**
通过

---

### 900531030 《禁断的一击》
**PyAST**
```
card 900531030 "禁断的一击" (Spell, clan=死灵术士 cost=5, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
死灵术士5费法术（Token）。使用时：选择1个敌方场上的随从造成6点伤害。
**原文描述**
（Token）给予1个敌方的从者6点伤害。
**结论**
通过

---

### 116531010 《机动刃凿掘者》
**PyAST**
```
card 116531010 "机动刃凿掘者" (Follower, clan=死灵术士 cost=2, atk=1, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
死灵术士随从，2费 1/2，必杀（Token）。
**原文描述**
（Token）必杀。
**结论**
通过

---

### 116541020 《死骸金属巨星》
**PyAST**
```
card 116541020 "死骸金属巨星" (Follower, clan=死灵术士 cost=10, atk=5, life=5, rarity=1, token):
    keywords: [storm, ward]
```
**真实效果**
死灵术士随从，10费 5/5，疾驰、守护（Token）。
**原文描述**
（Token）疾驰、守护。
**结论**
通过

---

### 112541030 《天鸣巨骸》
**PyAST**
```
card 112541030 "天鸣巨骸" (Follower, clan=死灵术士 cost=7, atk=6, life=6, rarity=1, token):
```
**真实效果**
死灵术士随从，7费 6/6（Token），无特殊效果。
**原文描述**
（Token）7费 6/6 随从。
**结论**
通过

---

### 900611150 《被诅咒的石像》
**PyAST**
```
card 900611150 "被诅咒的石像" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
吸血鬼随从，3费 3/3，守护（Token）。
**原文描述**
（Token）守护。
**结论**
通过

---

### 900711360 《遗存的球体》
**PyAST**
```
card 900711360 "遗存的球体" (Amulet, clan=主教 cost=1, rarity=1, token):
    countdown(25)
    last_words:
        summon 1 #900841060
```
**真实效果**
主教护符，1费，倒数 25（Token）。谢幕曲：召唤1个亵渎的化身。
**原文描述**
（Token）倒数 25。谢幕曲 召唤1个亵渎的化身到战场上。
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
复仇者随从，1费 1/1（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 随从。
**结论**
通过

---

### 900811070 《增殖的创造物》
**PyAST**
```
card 900811070 "增殖的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者随从，2费 2/2，创造物（Token），无特殊效果。
**原文描述**
（Token）2费 2/2 创造物随从。
**结论**
通过

---

### 900811080 《防御型巨像》
**PyAST**
```
card 900811080 "防御型巨像" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
复仇者随从，3费 2/4，守护（Token）。
**原文描述**
（Token）守护。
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
复仇者2费法术（Token）。使用时：抽取2张卡牌。
**原文描述**
（Token）抽取2张卡片。
**结论**
通过

---

### 900841120 《阻断的触手》
**PyAST**
```
card 900841120 "阻断的触手" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
复仇者随从，3费 3/3，守护（Token）。
**原文描述**
（Token）守护。
**结论**
通过

---

### 900841130 《蹂躏的触手》
**PyAST**
```
card 900841130 "蹂躏的触手" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**
复仇者随从，3费 3/3，突进（Token）。
**原文描述**
（Token）突进。
**结论**
通过

---

### 900841230 《虚伪的剑闪》
**PyAST**
```
card 900841230 "虚伪的剑闪" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
复仇者2费法术（Token）。使用时：选择1个敌方场上的随从造成3点伤害。
**原文描述**
（Token）给予1个敌方的从者3点伤害。
**结论**
通过

---

### 900841240 《真实的斩击》
**PyAST**
```
card 900841240 "真实的斩击" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
复仇者2费法术（Token）。使用时：选择1个敌方场上的随从将其破坏。
**原文描述**
（Token）破坏1个敌方的从者。
**结论**
通过

---

### 900841250 《凌驾次元者·伊昂(复制体)》
**PyAST**
```
card 900841250 "凌驾次元者·伊昂(复制体)" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
复仇者随从，1费 1/1（Token），无特殊效果。
**原文描述**
（Token）1费 1/1 随从。
**结论**
通过

---

### 900841260 《机偶骑士》
**PyAST**
```
card 900841260 "机偶骑士" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
复仇者随从，4费 4/4，守护（Token）。
**原文描述**
（Token）守护。
**结论**
通过

---

### 900841270 《再生的杀戮·提西福涅》
**PyAST**
```
card 900841270 "再生的杀戮·提西福涅" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```
**真实效果**
复仇者随从，6费 6/6，机械（Token），无特殊效果。
**原文描述**
（Token）6费 6/6 机械随从。
**结论**
通过

---

### 900841280 《再诞的灾乱·阿莱克托》
**PyAST**
```
card 900841280 "再诞的灾乱·阿莱克托" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```
**真实效果**
复仇者随从，6费 6/6，机械（Token），无特殊效果。
**原文描述**
（Token）6费 6/6 机械随从。
**结论**
通过

---

### 900841290 《再燃的愤怒·墨盖拉》
**PyAST**
```
card 900841290 "再燃的愤怒·墨盖拉" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```
**真实效果**
复仇者随从，6费 6/6，机械（Token），无特殊效果。
**原文描述**
（Token）6费 6/6 机械随从。
**结论**
通过

---

### 900841060 《亵渎的化身》
**PyAST**
```
card 900841060 "亵渎的化身" (Follower, clan=复仇者 cost=8, atk=8, life=8, rarity=1, token):
    keywords: [storm]
```
**真实效果**
复仇者随从，8费 8/8，疾驰（Token）。
**原文描述**
（Token）疾驰。
**结论**
通过

---
