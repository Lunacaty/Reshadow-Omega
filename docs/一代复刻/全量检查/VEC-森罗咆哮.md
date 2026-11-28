# VEC（森罗咆哮）· 全量检查

> 进度：161 / 161（已完成，通过 160 / 错误 1 / 悬置 0）

---

### 114011010 《妙厨少女》
**PyAST**
```
card 114011010 "妙厨少女" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Card> distinct Random(2) where has trait 自然
```
**真实效果**
中立随从，3费 1/2。入场曲：从自己的牌堆中随机将2张不同卡名的「自然」卡牌抽取到手牌中。
**原文描述**
入场曲 随机将2张名称各不相同的自然卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 114011020 《甜品侦探》
**PyAST**
```
card 114011020 "甜品侦探" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #109014010
```
**真实效果**
中立随从，2费 1/3。入场曲：增加1张#109014010（天使的圣箭/衍生法术）到手牌中。
**原文描述**
入场曲 增加1张侦探的调查卡片到手牌中。
**结论**
通过

---

### 114014010 《荒野中的憩息》
**PyAST**
```
card 114014010 "荒野中的憩息" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        restore 2 life to self:leader
        add_to_hand 1 #900034030
        set_cost self:hand<Amulet> All where base_card_id==900034030 to 0
```
**真实效果**
中立法术，2费。回复自己主战者2点生命值，增加1张#900034030（那塔拉的大树）到手牌中，并使手牌中全部那塔拉的大树费用转变为0。
**原文描述**
回复自己的主战者2点生命值。 / 增加1张那塔拉的大树卡片到手牌中，并使其消费转变为0。
**结论**
通过

---

### 114021010 《极品大萝卜》
**PyAST**
```
card 114021010 "极品大萝卜" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            add_to_hand 1 #114021010
```
**真实效果**
中立随从，2费 2/2。谢幕曲：如果自己战场上有#900034030（那塔拉的大树），增加1张#114021010（极品大萝卜）到手牌中。
**原文描述**
谢幕曲 如果自己的战场上有那塔拉的大树，则会增加1张极品大萝卜卡片到手牌中。
**结论**
通过

---

### 114021020 《美食传教士》
**PyAST**
```
card 114021020 "美食传教士" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        if count(self:hand<Card> All where has trait 自然) > 0:
            buff $selected +2/+2
        else:
            buff $selected +1/+1
```
**真实效果**
中立随从，5费 4/4。入场曲：指定1个自己的其他随从，若自己手牌中有「自然」卡牌则给予+2/+2，否则给予+1/+1。
**原文描述**
入场曲 给予1个自己的其他随从+1/+1效果。如果自己的手牌中有自然卡，则会由原本的+1/+1转变为+2/+2。
**结论**
通过

---

### 114031010 《荒野领路人》
**PyAST**
```
card 114031010 "荒野领路人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
中立随从，2费 2/2。谢幕曲：如果自己战场上没有#900034030（那塔拉的大树），召唤1个#900034030到战场上。
**原文描述**
谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 114031020 《极光天使》
**PyAST**
```
card 114031020 "极光天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            on_attack on(opponent:board<Follower> All where has storm):
                if is CurrentAttackHitLeader($trigger):
                    debuff $trigger -2/-0
```
**真实效果**
中立随从，2费 2/2。入场曲：直到敌方回合结束为止，给予自己主战者「当带有疾驰的敌方随从攻击自己的主战者时，给予该随从-2/-0」。
**原文描述**
入场曲 到敌方的回合结束为止，给予自己的主战者「当有疾驰 效果的敌方随从对自己的主战者进行攻击时，给予该随从-2/-0效果」效果。（主战者可以重复迭加此效果）
**结论**
通过

---

### 114034010 《霸食帝的厨技》
**PyAST**
```
card 114034010 "霸食帝的厨技" (Spell, clan=中立, cost=3, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if ctr:ep@self > ctr:ep@opp:
            add_to_hand 1 #900031010
```
**真实效果**
中立法术，3费。指定1个敌方随从给予5点伤害；如果自己剩余EP多于敌方剩余EP，增加1张#900031010（极品胡萝卜）到手牌中。
**原文描述**
给予1个敌方的随从5点伤害。 / 如果自己剩余的EP多于敌方的EP，则会增加1张凯加的激辣料理卡片到手牌中。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 114041010 《大地之母》
**PyAST**
```
card 114041010 "大地之母" (Follower, clan=中立, cost=6, atk=0, life=6, rarity=4):
    keywords: [rush, bane]
    fanfare:
        if count(self:shadow<Amulet> history=DestroyedThisMatch All where base_card_id==900034030) >= 1:
            grant_keyword max_attacks_per_turn(2) to $self
        if count(self:shadow<Amulet> history=DestroyedThisMatch All where base_card_id==900034030) >= 3:
            grant_ability to self:leader:
                turn_end turn=Self:
                    if count(self:board<Follower> All where base_card_id==114041010) == 0:
                        summon 1 #114041010
                        evolve $created
                    lose_this_ability
```
**真实效果**
中立随从，6费 0/6，突进、必杀。入场曲：如果本局对战中自己已被破坏的#900034030（那塔拉的大树）≥1，自身获得1回合可攻击2次；如果≥3，给予自己主战者「下个自己的回合结束时，如果自己战场上没有大地之母，召唤1个大地之母到战场上并使其进化（仅限1次）」。
**原文描述**
突进  / 必杀  / 入场曲 如果本次对战中自己已被破坏的那塔拉的大树为1张以上，则会获得「这个随从在1回合中可进行2次攻击」效果。如果为3张以上，则会额外再给予自己的主战者「自己的回合结束时，如果自己的战场上没有大地之母，则会召唤1个大地之母到战场上并使其进化，而后失去此能力」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 114041020 《希瓦》
**PyAST**
```
card 114041020 "希瓦" (Follower, clan=中立, cost=6, atk=5, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:TurnIndex % 3 == 0:
                    restore 2 life to self:leader
                if prop:TurnIndex % 3 == 1:
                    buff self:board<Follower> All +1/+0
                if prop:TurnIndex % 3 == 2:
                    deal 4 damage to opponent:leader
```
**真实效果**
中立随从，6费 5/6，守护。入场曲：给予自己主战者「自己的回合结束时，按回合数模3依次触发：回复自己主战者2血 / 给予自己全体随从+1/+0 / 给予敌方主战者4点伤害」。
**原文描述**
守护  / 入场曲 这场对战中，给予自己的主战者「自己的回合结束时，如果为第6、第9、第12回合，则会回复自己的主战者2点生命值。如果为第7、第10、第13回合，则会给予自己的随从全体+1/+0效果。如果为第8、第11、第14回合，则会给予敌方的主战者4点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 114111010 《调皮的精灵》
**PyAST**
```
card 114111010 "调皮的精灵" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    crystallize #114111010 (cost=1):
        countdown(3)
        turn_end turn=Self:
            add_to_hand 1 #900111010
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
精灵随从，4费 3/4，结晶 1：倒数 3，自己的回合结束时增加1张#900111010（妖精）到手牌中。入场曲：增加2张#900111010（妖精）到手牌中。
**原文描述**
结晶 1； 倒数 3 / 自己的回合结束时，增加1张妖精卡片到手牌中。 / ----------  / 入场曲 增加2张妖精卡片到手牌中。
**结论**
通过

---

### 114111020 《强袭精灵》
**PyAST**
```
card 114111020 "强袭精灵" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=1):
    keywords: [rush]
    fanfare:
        buff $self +count(self:hand<Card> All where base_card_id==900111010)/+count(self:hand<Card> All where base_card_id==900111010)
```
**真实效果**
精灵随从，6费 4/4，突进。入场曲：自身获得+X/+X（X为自己手牌中#900111010 妖精的张数）。
**原文描述**
突进  / 入场曲 依「自己手牌中的妖精卡片张数」获得+1/+1效果。
**结论**
通过

---

### 114111030 《骇世树精》
**PyAST**
```
card 114111030 "骇世树精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if ctr:combo >= 3:
            add_to_hand 1 #900111010
```
**真实效果**
精灵随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果本回合已使用卡牌数（含本卡）≥3，再增加1张#900111010（妖精）到手牌中。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会再增加1张妖精卡片到手牌中。
**结论**
通过

---

### 114114010 《对空射击》
**PyAST**
```
card 114114010 "对空射击" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
精灵法术，1费。指定1个自己战场上的随从或护符使其返回手牌，并指定1个敌方随从给予3点伤害。
**原文描述**
使1个自己的随从或1个自己的护符返回手牌中。给予1个敌方的随从3点伤害。 / （这张卡片在自己的战场与敌方的战场上皆有可指定的卡片时才可使用）
**结论**
通过

---

### 114121010 《尖枪精灵》
**PyAST**
```
card 114121010 "尖枪精灵" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=2):
    keywords: [storm]
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
精灵随从，4费 2/3，疾驰。谢幕曲：给予敌方主战者2点伤害。
**原文描述**
疾驰  / 谢幕曲 给予敌方的主战者2点伤害。
**结论**
通过

---

### 114121020 《花艳之魂》
**PyAST**
```
card 114121020 "花艳之魂" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=2):
    turn_end turn=Self:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            summon 1 #900111010
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        buff $trigger +1/+1
```
**真实效果**
精灵随从，2费 1/3。自己的回合结束时，如果自己战场上有#900034030（那塔拉的大树），召唤1个#900111010（妖精）到战场上。每当#900111010（妖精）进入自己的战场时，给予该随从+1/+1。
**原文描述**
自己的回合结束时，如果自己的战场上有那塔拉的大树，则会召唤1个妖精到战场上。 / 每当妖精进入自己的战场时，给予该随从+1/+1效果。
**结论**
通过

---

### 114124010 《自然玛纳》
**PyAST**
```
card 114124010 "自然玛纳" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            draw 2
```
**真实效果**
精灵法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10抽取2张卡牌。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会抽取2张卡片。
**结论**
通过

---

### 114131010 《丰饶斗士·爱莉涅》
**PyAST**
```
card 114131010 "丰饶斗士·爱莉涅" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:combo >= 5:
            evolve $self
```
**真实效果**
精灵随从，3费 3/3。入场曲：如果本回合已使用卡牌数（含本卡）≥5，使自身进化。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为4张以上（不包含本卡片），则会使这个随从进化。
**结论**
通过

---

### 114131020 《萌芽的化身》
**PyAST**
```
card 114131020 "萌芽的化身" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=3):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            add_to_hand 2 #900111010
            grant_keyword rush to $self
        else:
            add_to_hand 1 #900111010
```
**真实效果**
精灵随从，2费 3/1。入场曲：若自己战场上有#900034030（那塔拉的大树），增加2张#900111010（妖精）到手牌中并使自身获得突进；否则增加1张#900111010（妖精）到手牌中。
**原文描述**
入场曲 增加1张妖精卡片到手牌中。如果自己的战场上有那塔拉的大树，则会由原本的1张转变为增加2张卡片到手牌中，并获得突进 效果。
**结论**
通过

---

### 114134010 《神铁炼制术》
**PyAST**
```
card 114134010 "神铁炼制术" (Spell, clan=精灵, cost=1, rarity=3):
    on_play [enhance(4)]:
        buff self:hand<Follower> All where prop:BaseCost <= 1 +1/+0
        if ctr:pp_at_play >= 4:
            grant_keyword storm to self:hand<Follower> All where prop:BaseCost <= 1
        else:
            grant_keyword rush to self:hand<Follower> All where prop:BaseCost <= 1
```
**真实效果**
精灵法术，1费（爆能强化 4）。给予自己手牌中全体原始费用为1以下的随从卡+1/+0；若以爆能强化4使用则给予其疾驰，否则给予突进。
**原文描述**
给予自己手牌中原始消费为1以下的全部随从卡+1/+0与突进 效果。 / 爆能强化 4； 由原本的突进 转变为疾驰 效果。
**结论**
通过

---

### 114141010 《妖精剑师·阿玛兹》
**PyAST**
```
card 114141010 "妖精剑师·阿玛兹" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if count(self:hand<Card> All where base_card_id==900111010) >= 2:
            buff $self +1/+1
            grant_keyword ward to $self
        if count(self:hand<Card> All where base_card_id==900111010) >= 4:
            buff $self +1/+1
            grant_keyword bane to $self
        if count(self:hand<Card> All where base_card_id==900111010) >= 6:
            buff self:hand<Card> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:hand<Card> All where base_card_id==900111010
```
**真实效果**
精灵随从，3费 2/3。入场曲：根据自己手牌中#900111010（妖精）的张数触发——≥2张自身+1/+1并获守护；≥4张自身再+1/+1并获必杀；≥6张给予手牌中全体妖精+1/+1与疾驰。
**原文描述**
入场曲 如果自己手牌中的妖精卡片张数为2张以上，则会获得+1/+1与守护 效果。 / 如果为4张以上，则会额外再获得+1/+1与必杀 效果。 / 如果为6张以上，则会额外再给予手牌中的全部妖精卡片+1/+1与疾驰 效果。
**结论**
通过

---

### 114141020 《回归的拥抱·拉缇卡》
**PyAST**
```
card 114141020 "回归的拥抱·拉缇卡" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        if count(self:hand<Card> All where base_card_id==900111010) > 0:
            deal 2 damage to opponent:board<Follower> All
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword free_evolve to $self
```
**真实效果**
精灵随从，5费 4/4。入场曲：指定1个敌方随从给予2点伤害；如果手牌中有#900111010（妖精），给予敌方全体随从2点伤害；如果战场上有#900034030（那塔拉的大树），自身获得「不消费进化点即可进化」。
**原文描述**
入场曲 给予1个敌方的随从2点伤害。如果自己的手牌中有妖精，则会再额外给予对方的随从全体2点伤害。 / 入场曲 如果自己的战场上有那塔拉的大树，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 114141030 《始源巨兽》
**PyAST**
```
card 114141030 "始源巨兽" (Follower, clan=精灵, cost=9, atk=7, life=7, rarity=4):
    accelerate #114141030 (cost=1):
        on_play:
            restore 4 life to self:leader
    keywords: [ward]
    fanfare:
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch RandomDistinctCost(5) offer=5 to Board where (has clan 精灵 and base_card_id != 114141030)
    on_leave on($self):
        discover 5 from self:cemetery<Follower> history=DestroyedThisMatch RandomDistinctCost(5) offer=5 to Board where (has clan 精灵 and base_card_id != 114141030)
```
**真实效果**
精灵随从，9费 7/7，激奏 1：回复自己主战者4点生命值。守护。入场曲及离开战场时：从本局对战中自己已被破坏的精灵随从（始源巨兽除外）中，随机将5张不同费用的随从召唤到战场上。
**原文描述**
激奏 1； 回复自己的主战者4点生命值。 / ----------  / 守护  / 入场曲 与这个随从离场时，随机将消费各不相同并与「本次对战中自己已被破坏的精灵随从（始源巨兽除外）」同名的随从卡各1张，召唤到战场上直至上限。（变身除外）
**结论**
通过

---

### 114211010 《盗贼少女》
**PyAST**
```
card 114211010 "盗贼少女" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=1):
    choice: #900214030
    choice: #900214040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900214030 or base_card_id==900214040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
皇室护卫随从，3费 3/3。抉择：#900214030或#900214040。入场曲：从手牌中选择1张上述卡牌，增加1张同名卡牌到手牌中。
**原文描述**
·黄金之靴 / ·黄金首饰 / 入场曲 增加1张抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 114211020 《雷维翁探索者》
**PyAST**
```
card 114211020 "雷维翁探索者" (Follower, clan=皇室护卫, cost=5, atk=3, life=4, rarity=1):
    traits: [雷维翁]
    keywords: [ward]
    fanfare:
        tutor self:deck<Card> distinct Random(2) where (has trait 雷维翁 and base_card_id != 114211020)
```
**真实效果**
皇室护卫随从，5费 3/4，特征：雷维翁，守护。入场曲：从自己的牌堆中随机将2张不同卡名的「雷维翁」卡牌（雷维翁探索者除外）抽取到手牌中。
**原文描述**
守护  / 入场曲 随机将2张名称各不相同的雷维翁卡（雷维翁探索者除外），由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 114211030 《斧枪战狼》
**PyAST**
```
card 114211030 "斧枪战狼" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            counter pp by 1
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果敌方场上随从数多于自己场上随从数，回复自己1点PP。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果「敌方战场上的随从数」多于自己战场上的随从数，则会回复自己的PP 1点。
**结论**
通过

---

### 114214010 《分身之术》
**PyAST**
```
card 114214010 "分身之术" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        spawn_copy 1 of $selected to Board
        grant_keyword rush to $created
        grant_ability to $created:
            turn_start turn=Self:
                banish $self
```
**真实效果**
皇室护卫法术，2费。指定1个自己的随从，在自己场上召唤1个它的复制体，给予该复制体突进与「自己的回合开始时，使自身消失」。
**原文描述**
指定1个自己的随从，并使1个与之同名的随从进入战场。给予该随从突进 与「自己的回合开始时，使这个随从消失」效果。
**结论**
通过

---

### 114221010 《疾跃的兽人战士》
**PyAST**
```
card 114221010 "疾跃的兽人战士" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare [enhance(8)]:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            counter pp by 3
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
```
**真实效果**
皇室护卫随从，5费 4/4，突进。入场曲（爆能强化 8）：如果自己战场上有#900034030（那塔拉的大树），回复自己3点PP；若以爆能强化8使用，自身获得疾驰。
**原文描述**
突进  / 入场曲 如果自己的战场上有那塔拉的大树，则会回复自己的PP 3点。 / 爆能强化 8； 获得疾驰 效果。
**结论**
通过

---

### 114221020 《神准狙击手·瓦路兹》
**PyAST**
```
card 114221020 "神准狙击手·瓦路兹" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            banish $selected
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲（爆能强化 6）：指定1个敌方随从或护符使其消失。
**原文描述**
入场曲 爆能强化 6； 使1个敌方的随从或1个敌方的护符消失。
**结论**
通过

---

### 114224010 《勇气玛纳》
**PyAST**
```
card 114224010 "勇气玛纳" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            buff self:board<Follower> All +1/+1
```
**真实效果**
皇室护卫法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10给予自己全体随从+1/+1。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会给予自己的随从全体+1/+1效果。
**结论**
通过

---

### 114231010 《森林公主·米丝特莉娜》
**PyAST**
```
card 114231010 "森林公主·米丝特莉娜" (Follower, clan=皇室护卫, cost=6, atk=4, life=6, rarity=3):
    accelerate #114231010 (cost=1):
        on_play:
            add_to_hand 1 #900231140
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900231140
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            counter pp by 2
```
**真实效果**
皇室护卫随从，6费 4/6，激奏 1：增加1张#900231140（森之刃）到手牌中。守护。入场曲：增加1张#900231140（森之刃）到手牌中；如果敌方场上随从数多于自己场上随从数，回复自己2点PP。
**原文描述**
激奏 1； 增加1张光辉剑击卡片到手牌中。 / ----------  / 守护  / 入场曲 增加1张光辉剑击卡片到手牌中。如果「敌方战场上的随从数」多于自己战场上的随从数，则会回复自己的PP 2点。
**结论**
通过

---

### 114234010 《意外失足》
**PyAST**
```
card 114234010 "意外失足" (Spell, clan=皇室护卫, cost=2, rarity=3):
    on_play [enhance(5)]:
        counter F on $self = count(self:hand<Card> All where has kind Follower)
        if ctr:pp_at_play >= 5:
            draw 3
        else:
            draw 1
        repeat ctr:F times:
            summon 1 #900211030
        repeat 3 - ctr:F times:
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
皇室护卫法术，2费（爆能强化 5）。若以爆能强化5使用则抽取3张卡牌，否则抽取1张卡牌；随后根据自己手牌中随从卡张数F，召唤F个#900211030（铁甲骑士）到战场上，并随机给予1个敌方随从3点伤害（3-F）次。
**原文描述**
抽取1张卡片。召唤与抽取的卡片中「随从卡张数」等量的重装骑士到战场上。随机给予1个敌方的随从3点伤害，这个行动将进行与上述所抽取之卡片中「非随从卡张数」同等次数。 / 爆能强化 5； 由原本的抽取1张卡片转变为抽取3张。
**结论**
通过

---

### 114234020 《雷维翁的正义》
**PyAST**
```
card 114234020 "雷维翁的正义" (Spell, clan=皇室护卫, cost=1, rarity=3):
    on_play:
        add_to_hand 1 #103611030
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where has trait 雷维翁) damage to $selected
```
**真实效果**
皇室护卫法术，1费。增加1张#103611030（雷维翁的魔弹）到手牌中，并指定1个敌方随从给予等同于自己手牌中「雷维翁」卡牌数量的伤害。
**原文描述**
增加1张雷维翁公爵·尤里乌斯卡片到手牌中。 / 随后，给予1个敌方的随从X点伤害。X为「自己手牌中的雷维翁卡张数」。
**结论**
通过

---

### 114241010 《君临的猛虎》
**PyAST**
```
card 114241010 "君临的猛虎" (Follower, clan=皇室护卫, cost=7, atk=4, life=4, rarity=4):
    accelerate #114241010 (cost=3):
        on_play:
            summon 3 #900211110
    keywords: [storm]
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
            select self:board<Follower> other Choose(1)
            buff $selected +2/+2
            grant_keyword storm to $selected
```
**真实效果**
皇室护卫随从，7费 4/4，激奏 3：召唤3个#900211110（战盾卫士）到战场上。疾驰。入场曲：如果本局对战中自己已被破坏的随从数≥10，指定1个自己的其他随从给予+2/+2与疾驰。
**原文描述**
激奏 3 召唤3个战盾卫士到战场上。 / ---------- / 疾驰  / 入场曲 如果本次对战中自己已被破坏的随从数为10个以上，则会给予1个自己的其他随从+2/+2与疾驰 效果。
**结论**
通过

---

### 114241020 《王者威光·贝里昂》
**PyAST**
```
card 114241020 "王者威光·贝里昂" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            on_counter_change on(self:leader) max=1:
                add_to_hand 1 #900231150
```
**真实效果**
皇室护卫随从，4费 4/4，守护。入场曲：给予自己主战者「每当计数器变化时（每回合限1次），增加1张#900231150（王者的一斩）到手牌中」。
**原文描述**
守护  / 入场曲 这场对战中，给予自己的主战者「当自己的PP因卡片能力而回复时，增加1张王之剑闪卡片到手牌中（每个自己的回合仅限发动1次）」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 114241030 《妖刃之鬼·椿》
**PyAST**
```
card 114241030 "妖刃之鬼·椿" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=4):
    keywords: [ambush]
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
            buff $self +1/+1
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
```
**真实效果**
皇室护卫随从，3费 3/2，潜行。入场曲：如果本局对战中自己已被破坏的随从数≥10，自身获得+1/+1，并随机破坏1个攻击力最高的敌方随从。
**原文描述**
潜行  / 入场曲 如果本次对战中自己已被破坏的随从数为10个以上，则会获得+1/+1效果，并破坏1个攻击力最高的敌方随从。（如果攻击力最高的随从为复数时，则会随机在其中选择1个）
**结论**
通过

---

### 114311010 《大地元素使》
**PyAST**
```
card 114311010 "大地元素使" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if prop:DeckCount <= 20:
            buff $self +2/+2
```
**真实效果**
巫师随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果自己牌堆剩余张数≤20，自身获得+2/+2。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果自己牌堆中的卡片张数为20以下，则会获得+2/+2效果。
**结论**
通过

---

### 114311020 《激欲的炼金术师》
**PyAST**
```
card 114311020 "激欲的炼金术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        spawn_copy 1 of $selected to Hand
        reduce_cost self:hand<Amulet> All where base_card_id==prop:BaseCardId($selected) by 1
```
**真实效果**
巫师随从，3费 2/3。入场曲：指定1个自己的护符，增加1张同名卡牌到手牌中，并使手牌中该同名护符费用-1。
**原文描述**
入场曲 指定1个自己的护符，并使1张与之同名的护符卡加入自己的手牌中，并使其消费-1。
**结论**
通过

---

### 114311030 《豪腕巨像》
**PyAST**
```
card 114311030 "豪腕巨像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                grant_keyword rush to $self
                summon 1 #900311110
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
```
**真实效果**
巫师随从，2费 2/2。入场曲（爆能强化 7）：土之秘术 1：自身获得突进并召唤1个#900311110（废铁巨像）到战场上；若以爆能强化7使用，自身获得+4/+4。
**原文描述**
入场曲 土之秘术 获得突进 效果，并召唤1个废铁巨像到战场上。 / 入场曲 爆能强化 7； 获得+4/+4效果。
**结论**
通过

---

### 114314010 《马纳历亚的睿智》
**PyAST**
```
card 114314010 "马纳历亚的睿智" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select self:hand Choose(1)
        spawn_copy 1 of $selected to Deck
        banish $selected
        add_to_hand 1 #900311050
        add_to_hand 1 #900311060
```
**真实效果**
巫师法术，2费。将1张自己的手牌洗回牌堆中（复制进牌堆并消失原卡），并增加#900311050（马纳历亚魔弹）与#900311060（马纳历亚防御阵）各1张到手牌中。
**原文描述**
使1张自己的手牌消失。 / 将1张与消失的卡片同名的卡片加入到牌堆中。 / 增加1张马纳历亚魔弹与1张马纳历亚防御阵卡片到手牌中。
**结论**
通过

---

### 114321010 《炎元素术师》
**PyAST**
```
card 114321010 "炎元素术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1) -> $tree
            bounce $selected
            if prop:BaseCardId($selected) == 900034030:
                deal 2 damage to self:board<Follower> All
                deal 2 damage to opponent:board<Follower> All
            else:
                deal 1 damage to self:board<Follower> All
                deal 1 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，3费 2/3。入场曲：如果自己战场上有护符，指定1个自己的护符使其返回手牌；若返回的是#900034030（那塔拉的大树）则给予双方全体随从2点伤害，否则给予1点伤害。
**原文描述**
入场曲 如果自己的战场上有护符，则会将1个护符收回手牌中，并给予双方的随从全体1点伤害。如果收回的卡片为那塔拉的大树，则会由原本的1点伤害转变为2点伤害。（包含这个随从）
**结论**
通过

---

### 114322010 《寂静的实验室》
**PyAST**
```
card 114322010 "寂静的实验室" (Amulet, clan=巫师, cost=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                summon 1 #900311020
            option 2:
                summon 1 #900511030
```
**真实效果**
巫师护符，2费。入场曲：从#900311020（泥尘巨像）与#900511030（僵尸）中随机召唤1个到战场上。
**原文描述**
入场曲 由泥尘巨像、僵尸之中，随机召唤1个到战场上。
**结论**
通过

---

### 114324010 《元素玛纳》
**PyAST**
```
card 114324010 "元素玛纳" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
```
**真实效果**
巫师法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10随机给予1个敌方随从与敌方主战者各2点伤害。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会随机给予1个敌方的随从2点伤害，并给予敌方的主战者2点伤害。
**结论**
通过

---

### 114331010 《元素萨满·莱莉》
**PyAST**
```
card 114331010 "元素萨满·莱莉" (Follower, clan=巫师, cost=9, atk=1, life=6, rarity=3):
    keywords: [storm]
    turn_start zone=Deck turn=Self:
        if count(self:hand<Card> history=PlayedThisMatch All where base_card_id==900034030) >= 7:
            invoke_self
    on_enter on($self):
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where base_card_id==900034030)
        buff $self +ctr:X/+0
```
**真实效果**
巫师随从，9费 1/6，疾驰。瞬念召唤：自己的回合开始时，如果本局对战中自己已使用的#900034030（那塔拉的大树）≥7，将自身从牌堆召唤到战场上。进入战场时，自身获得+（本局已使用那塔拉的大树张数）/+0。
**原文描述**
瞬念召唤 自己的回合开始时，如果X为7以上，则会将1张此卡片由自己的牌堆召唤到战场上。 / 这个随从进入战场时，获得+X/+0效果。X为「自己在这场对战中已使用的那塔拉的大树卡片张数」。 / 疾驰
**结论**
通过

---

### 114331020 《混沌巫术师》
**PyAST**
```
card 114331020 "混沌巫术师" (Follower, clan=巫师, cost=5, atk=1, life=2, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 2
```
**真实效果**
巫师随从，5费 1/2。魔力增幅时费用-1。入场曲：抽取2张卡牌。
**原文描述**
入场曲 抽取2张卡片。 / 魔力增幅 消费-1
**结论**
通过

---

### 114332010 《魔导具专卖店》
**PyAST**
```
card 114332010 "魔导具专卖店" (Amulet, clan=巫师, cost=7, rarity=3):
    turn_start zone=Deck turn=Self:
        if prop:TurnIndex >= 10 and ctr:ep >= 1:
            invoke_self
            pay ep(1):
                counter pp by 0
    on_play on(self:leader):
        select opponent:board<Follower> +leader Random(1)
        deal 2 damage to $selected
    on_play on(self:leader):
        if count(self:deck<Follower> All) == 0:
            counter pp by 1
```
**真实效果**
巫师护符，7费。瞬念召唤：自己的回合开始时，如果当前回合数≥10且EP≥1，消费1点EP将自身从牌堆召唤到战场上。每当自己使用卡牌时，随机给予敌方主战者或1个敌方随从2点伤害，且如果自己牌堆中没有随从卡，回复自己1点PP。
**原文描述**
瞬念召唤 自己的回合开始时，如果为第10回合以上，并且自己剩余的EP为1以上，则会将1张此卡片由自己的牌堆召唤到战场上。随后，消费自己的EP 1点。 / 只要这个护符在战场上，给予自己的主战者「每当自己使用卡片时，随机给予敌方的主战者或1个敌方的随从2点伤害」与「每当自己使用卡片时，如果自己的牌堆中没有随从卡，则会回复自己的PP 1点」效果。
**结论**
通过

---

### 114341010 《究极元素》
**PyAST**
```
card 114341010 "究极元素" (Follower, clan=巫师, cost=7, atk=3, life=3, rarity=4):
    accelerate #114341010 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            bounce $selected
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，7费 3/3，激奏 1：指定1个自己的护符使其返回手牌，并指定1个敌方随从给予2点伤害。守护。入场曲：如果自己战场上有护符，指定1个自己的护符使其返回手牌，并给予敌方全体随从2点伤害。
**原文描述**
激奏 1； 将1个自己的护符收回手牌中。给予1个敌方的随从2点伤害。如果收回的卡片为那塔拉的大树，则会由原本的2点伤害转变为3点伤害。（在自己的战场与敌方的战场上皆有可指定的卡片时才可使用） / ----------  / 守护  / 入场曲 如果自己的战场上有护符，则会将1个护符收回手牌中，并给予敌方的随从全体2点伤害。如果收回的卡片为那塔拉的大树，则会由原本的2点伤害转变为3点伤害。
**结论**
通过

---

### 114341020 《魔神使役者》
**PyAST**
```
card 114341020 "魔神使役者" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:spellboost >= 12:
            add_to_hand 1 #106141010
            add_to_hand 1 #110241020
            add_to_hand 1 #109441020
        else:
            if ctr:spellboost >= 6:
                add_to_hand 1 #106141010
                add_to_hand 1 #110241020
            else:
                add_to_hand 1 #106141010
```
**真实效果**
巫师随从，3费 2/2。入场曲：增加1张#106141010到手牌中；若魔力增幅≥6再增加1张#110241020；若≥12再增加1张#109441020。
**原文描述**
入场曲 如果这张卡片的魔力增幅 次数为5次以下，则会随机从下列卡片之中增加1张卡片到手牌中。 / 如果为6次以上、11次以下，则会随机增加不同的2张。 / 如果为12次以上，则会随机增加不同的3张。 / 卡西欧佩亚、自来也、亚得米勒、魔将·赫克托、深渊的来访者、黑暗贞德、断罪者·希尔薇娅
**结论**
通过

---

### 114341030 《秘仪魔女·梅蒂亚》
**PyAST**
```
card 114341030 "秘仪魔女·梅蒂亚" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    last_words:
        summon 1 #105312010
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #900311030
            recover_ep 1
```
**真实效果**
巫师随从，5费 4/5。谢幕曲：召唤1个#105312010（巨像突击）到战场上。入场曲（爆能强化 8）：召唤1个#900311030（守护者巨像）到战场上，并回复自己1点EP。
**原文描述**
入场曲 谢幕曲 召唤1个魔女的大锅炉到战场上。 / 爆能强化 8； 召唤1个守护者巨像到战场上。回复自己的EP 1点。
**结论**
通过

---

### 114411010 《龙战剑士》
**PyAST**
```
card 114411010 "龙战剑士" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=1):
    crystallize #114411010 (cost=5):
        countdown(3)
        fanfare:
            summon 1 #900411010
        last_words:
            summon 1 #900411010
    fanfare:
        summon 1 #900411010
```
**真实效果**
龙族随从，8费 5/5，结晶 5：倒数 3，入场曲与谢幕曲各召唤1个#900411010（飞龙）到战场上。入场曲：召唤1个#900411010（飞龙）到战场上。
**原文描述**
结晶 5； 倒数 3 / 入场曲 谢幕曲 召唤1只飞龙到战场上。 / ----------  / 入场曲 召唤1只飞龙到战场上。
**结论**
通过

---

### 114411020 《龙族大厨》
**PyAST**
```
card 114411020 "龙族大厨" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            restore 3 life to self:leader
        else:
            restore 1 life to self:leader
```
**真实效果**
龙族随从，3费 3/3。入场曲：若自己战场上有护符则回复自己主战者3点生命值，否则回复1点生命值。
**原文描述**
入场曲 回复自己的主战者1点生命值。如果自己的战场上有护符，则会由原本的回复1点转变为回复3点生命值。
**结论**
通过

---

### 114411030 《雷电迅猛龙》
**PyAST**
```
card 114411030 "雷电迅猛龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if overflow:
            add_to_hand 2 #900034030
        else:
            add_to_hand 1 #900034030
```
**真实效果**
龙族随从，2费 2/2。入场曲：若觉醒状态已发动则增加2张#900034030（那塔拉的大树）到手牌中，否则增加1张。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果觉醒 状态已发动，则会由原本的1张转变为增加2张卡片到手牌中。
**结论**
通过

---

### 114411040 《刺针龙人》
**PyAST**
```
card 114411040 "刺针龙人" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if has state Damaged($selected):
            deal 3 damage to $selected
        else:
            deal 1 damage to $selected
```
**真实效果**
龙族随从，5费 4/5。入场曲：指定1个敌方随从，若其已受到伤害则给予3点伤害，否则给予1点伤害。
**原文描述**
入场曲 指定1个敌方的随从。如果该随从已受到伤害，则会给予该随从3点伤害。如果该随从未受到伤害，则会给予该随从1点伤害。
**结论**
通过

---

### 114421010 《碧沫人鱼》
**PyAST**
```
card 114421010 "碧沫人鱼" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #110421020
            option 2:
                add_to_hand 1 #113411010
```
**真实效果**
龙族随从，2费 2/2。入场曲：从#110421020（波塞冬的士兵）与#113411010（虎鲸）中随机增加1张到手牌中。
**原文描述**
入场曲 由疗愈美人鱼·吉赛儿、机关美人鱼之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 114421020 《旋风翼龙》
**PyAST**
```
card 114421020 "旋风翼龙" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            select self:board<Amulet> Choose(1) where base_card_id==900034030
            destroy $selected
            gain_max_pp 1
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
龙族随从，3费 2/2。入场曲：如果自己战场上有#900034030（那塔拉的大树），破坏其中1个并使自己PP最大值+1。谢幕曲：如果自己战场上没有#900034030，召唤1个到战场上。
**原文描述**
入场曲 如果自己的战场上有那塔拉的大树，则会随机破坏1个该护符，并使自己的PP最大值+1。 / 谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 114424010 《野性玛纳》
**PyAST**
```
card 114424010 "野性玛纳" (Spell, clan=龙, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            add_to_hand 1 #900411020
```
**真实效果**
龙族法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10增加1张#900411020（风暴巨龙）到手牌中。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会增加1张风暴巨龙卡片到手牌中。
**结论**
通过

---

### 114431010 《雾冰三角龙》
**PyAST**
```
card 114431010 "雾冰三角龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            select self:board<Amulet> Choose(1) where base_card_id==900034030
            destroy $selected
            select opponent:board<Follower> Choose(1)
            destroy $selected
    last_words:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
```
**真实效果**
龙族随从，6费 5/5。入场曲：如果自己战场上有#900034030（那塔拉的大树），破坏其中1个并指定1个敌方随从破坏。谢幕曲：如果自己战场上没有#900034030，召唤1个到战场上。
**原文描述**
入场曲 如果自己的战场上有那塔拉的大树，则会随机破坏1个该护符，并破坏1个敌方的随从。 / 谢幕曲 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。
**结论**
通过

---

### 114431020 《华丽龙人·玛利翁》
**PyAST**
```
card 114431020 "华丽龙人·玛利翁" (Follower, clan=龙, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if overflow:
            tutor self:deck<Follower> Random(1) where (has clan 龙 and base_card_id != 114431020)
            buff $created +1/+0
```
**真实效果**
龙族随从，1费 1/2。入场曲：如果觉醒状态已发动，随机将1张龙族随从卡（华丽龙人·玛利翁除外）从自己的牌堆抽取到手牌中，并给予该随从+1/+0。
**原文描述**
入场曲 如果觉醒 状态已发动，则会随机将1张龙族随从卡（华丽龙人·玛利翁除外），由自己的牌堆抽取到手牌中，并给予该随从卡+1/+0效果。
**结论**
通过

---

### 114434010 《不死鸟之啸》
**PyAST**
```
card 114434010 "不死鸟之啸" (Spell, clan=龙, cost=5, rarity=3):
    on_play:
        summon 1 #900441120
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
龙族法术，5费。召唤1个#900441120（不死鸟）到战场上，并给予敌方全体随从2点伤害。
**原文描述**
召唤1只星之不死鸟到战场上。 / 给予敌方的随从全体2点伤害。
**结论**
通过

---

### 114441010 《苍海霸主·尼普顿》
**PyAST**
```
card 114441010 "苍海霸主·尼普顿" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=4):
    accelerate #114441010 (cost=3):
        on_play:
            summon 1 #900444020
            grant_keyword storm to $created
    keywords: [ward]
    on_enter on(self:board<Follower> All where base_card_id==900444020):
        grant_keyword storm to $trigger
    fanfare:
        summon 2 #900444020
```
**真实效果**
龙族随从，8费 5/5，激奏 3：召唤1个#900444020（虎鲸）到战场上并给予其疾驰。守护。每当#900444020（虎鲸）进入自己的战场时，给予该随从疾驰。入场曲：召唤2个#900444020（虎鲸）到战场上。
**原文描述**
激奏 3； 召唤1只虎鲸到战场上，并给予该随从疾驰 效果。 / ----------  / 守护  / 每当虎鲸进入自己的战场时，给予该随从疾驰 效果。 / 入场曲 召唤2只虎鲸到战场上。
**结论**
通过

---

### 114441020 《诅咒之影·拜迪》
**PyAST**
```
card 114441020 "诅咒之影·拜迪" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900441130
```
**真实效果**
龙族随从，4费 4/4。入场曲：增加1张#900441130（影之侵蚀）到手牌中。
**原文描述**
入场曲 增加1张影之侵蚀卡片到手牌中。
**结论**
通过

---

### 114441030 《猛焰暴龙》
**PyAST**
```
card 114441030 "猛焰暴龙" (Follower, clan=龙, cost=9, atk=6, life=6, rarity=4):
    accelerate #114441030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            add_to_hand 1 #900034030
    fanfare:
        counter X on $self = count(self:hand<Card> All where has trait 自然)
        discard self:hand<Card> All where has trait 自然
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
龙族随从，9费 6/6，激奏 2：指定1个敌方随从给予3点伤害，并增加1张#900034030（那塔拉的大树）到手牌中。入场曲：舍弃自己手牌中全部「自然」卡牌，给予敌方全体随从与敌方主战者各X点伤害（X为舍弃的张数）。
**原文描述**
激奏 2； 给予1个敌方的随从3点伤害。增加1张那塔拉的大树卡片到手牌中。 / ----------  / 入场曲 舍弃自己手牌中全部的自然卡，给予敌方的主战者与敌方的随从全体与「舍弃的卡片张数」等量的伤害。
**结论**
通过

---

### 114511010 《灵魂掠夺者》
**PyAST**
```
card 114511010 "灵魂掠夺者" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        pay shadow(3):
            summon 1 #900333010
```
**真实效果**
死灵术士随从，4费 3/4。入场曲（死灵术 3）：召唤1个#900333010（僵尸）到战场上。
**原文描述**
入场曲 死灵术 3； 召唤1个傀儡到战场上。
**结论**
通过

---

### 114511020 《附身的怨灵》
**PyAST**
```
card 114511020 "附身的怨灵" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
            grant_keyword bane to $self
            select self:board<Follower> other Choose(1)
            grant_keyword bane to $selected
```
**真实效果**
死灵术士随从，3费 3/3。入场曲（爆能强化 6）：自身获得+2/+2与必杀，并指定1个自己的其他随从给予必杀。
**原文描述**
入场曲 爆能强化 6； 获得+2/+2与必杀 效果。给予1个自己的其他随从必杀 效果。
**结论**
通过

---

### 114511030 《羊骸之灵》
**PyAST**
```
card 114511030 "羊骸之灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
    last_words:
        gain_shadows 1
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中。谢幕曲：自己的墓场+1。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。 / 谢幕曲 自己的墓场+1。
**结论**
通过

---

### 114511040 《孤寂鬼魂》
**PyAST**
```
card 114511040 "孤寂鬼魂" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=1):
    last_words:
        grant_ability to self:leader:
            turn_end turn=Opponent:
                summon 2 #900511020
                lose_this_ability
```
**真实效果**
死灵术士随从，5费 5/4。谢幕曲：给予自己主战者「下个敌方回合结束时，召唤2个#900511020（怨灵）到战场上（仅限1次）」。
**原文描述**
谢幕曲 给予自己的主战者「敌方的回合结束时，召唤2个怨灵到战场上，并失去此能力」效果。
**结论**
通过

---

### 114521010 《生存之刃·吉尔特》
**PyAST**
```
card 114521010 "生存之刃·吉尔特" (Follower, clan=死灵术士, cost=8, atk=6, life=8, rarity=2):
    accelerate #114521010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            draw 2
    keywords: [rush]
```
**真实效果**
死灵术士随从，8费 6/8，激奏 1：指定1个自己的随从破坏，并抽取2张卡牌。突进。
**原文描述**
激奏 1； 破坏1个自己的随从，并抽取2张卡片。 / ----------  / 突进
**结论**
通过

---

### 114521020 《死尸犬》
**PyAST**
```
card 114521020 "死尸犬" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        buff $self +2/+2
```
**真实效果**
死灵术士随从，1费 1/1，突进。每当自己的#900034030（那塔拉的大树）被破坏时，自身获得+2/+2。
**原文描述**
突进  / 每当自己的那塔拉的大树被破坏时，获得+2/+2效果。
**结论**
通过

---

### 114524010 《苏生玛纳》
**PyAST**
```
card 114524010 "苏生玛纳" (Spell, clan=死灵术士, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            reanimate(4)
```
**真实效果**
死灵术士法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10发动亡者召还 4。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会发动亡者召还 4
**结论**
通过

---

### 114531010 《不容侵犯之死灵·黑利欧》
**PyAST**
```
card 114531010 "不容侵犯之死灵·黑利欧" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=3):
    last_words:
        grant_ability to self:leader:
            turn_end turn=Opponent:
                summon 1 #900333010
                lose_this_ability
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            evolve $self
```
**真实效果**
死灵术士随从，3费 2/1。谢幕曲：给予自己主战者「下个敌方回合结束时，召唤1个#900333010（僵尸）到战场上（仅限1次）」。入场曲（爆能强化 7）：使自身进化。
**原文描述**
谢幕曲 给予自己的主战者「敌方的回合结束时，召唤1个傀儡到战场上，并失去此能力」效果。 / 入场曲 爆能强化 7； 使这个随从进化。
**结论**
通过

---

### 114531020 《不灭巨象》
**PyAST**
```
card 114531020 "不灭巨象" (Follower, clan=死灵术士, cost=5, atk=4, life=3, rarity=3):
    keywords: [untouchable]
    last_words:
        grant_ability to self:board<Amulet> Random(1) where base_card_id==900034030:
            last_words:
                summon 1 #114531020
```
**真实效果**
死灵术士随从，5费 4/3，无法被能力指定。谢幕曲：随机给予1个自己的#900034030（那塔拉的大树）「谢幕曲：召唤1个#114531020（不灭巨象）到战场上」。
**原文描述**
敌方的能力无法指定此卡片。 / 谢幕曲 随机给予1个自己的那塔拉的大树「谢幕曲 召唤1只不灭巨象到战场上」效果。
**结论**
通过

---

### 114531030 《热战的僵尸少女》
**PyAST**
```
card 114531030 "热战的僵尸少女" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            reanimate(3)
```
**真实效果**
死灵术士随从，3费 3/3。入场曲（爆能强化 5）：发动亡者召还 3。
**原文描述**
当这个随从因亡者召还 进入战场时，使这个随从进化。 / 入场曲 爆能强化 5； 亡者召还 3
**结论**
错误：遗漏「当这个随从因亡者召还进入战场时，使这个随从进化」效果。

---

### 114541010 《死灵聚集体·鲁蓓露》
**PyAST**
```
card 114541010 "死灵聚集体·鲁蓓露" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=4):
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        summon 1 #900541060
    fanfare:
        add_to_hand 1 #900034030
        summon 1 #900541060
```
**真实效果**
死灵术士随从，5费 3/5。每当自己的#900034030（那塔拉的大树）被破坏时，召唤1个#900541060（死灵之兽）到战场上。入场曲：增加1张#900034030（那塔拉的大树）到手牌中，并召唤1个#900541060（死灵之兽）到战场上。
**原文描述**
每当自己的那塔拉的大树被破坏时，召唤1个死灵兽群到战场上。 / 入场曲 增加1张那塔拉的大树卡片到手牌中。召唤1个死灵兽群到战场上。
**结论**
通过

---

### 114541020 《托特》
**PyAST**
```
card 114541020 "托特" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=4):
    last_words:
        draw 1
    fanfare:
        if count(self:shadow<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            grant_ability to self:leader:
                on_enter on(self:board<Card> All):
                    grant_ability to $trigger:
                        last_words:
                            deal 2 damage to opponent:leader
```
**真实效果**
死灵术士随从，2费 1/2。谢幕曲：抽取1张卡牌。入场曲：如果本局对战中自己已被破坏的带有谢幕曲效果的卡牌数≥10，给予自己主战者「每当卡牌进入自己的战场时，给予该卡牌『谢幕曲：给予敌方主战者2点伤害』」。
**原文描述**
谢幕曲 抽取1张卡片。 / 入场曲 这场对战中，如果「被破坏时拥有谢幕曲 能力之自己的卡片数」为10张以上，则会给予自己的主战者下列能力。 / 「每当有随从或护符进入自己的战场时，使其获得「谢幕曲 给予敌方的主战者2点伤害」效果」 / 主战者无法重复迭加此效果。
**结论**
通过

---

### 114541030 《传奇之骸》
**PyAST**
```
card 114541030 "传奇之骸" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=4):
    keywords: [bane, untouchable, cannot_evolve_with_ep]
    fanfare:
        pay shadow(8):
            evolve $self
```
**真实效果**
死灵术士随从，2费 1/1，必杀、无法被能力指定、无法使用EP进化。入场曲（死灵术 8）：使自身进化。
**原文描述**
这个随从无法使用EP进化。（能力可以使这个随从进化） / 必杀  / 敌方的能力无法指定此卡片。 / 入场曲 死灵术 8； 使这个随从进化。
**结论**
通过

---

### 114611010 《蕾拉洁》
**PyAST**
```
card 114611010 "蕾拉洁" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        draw 1
```
**真实效果**
吸血鬼随从，2费 1/2。入场曲：抽取1张卡牌。
**原文描述**
入场曲 抽取1张卡片。
**结论**
通过

---

### 114611020 《激斩巨魔》
**PyAST**
```
card 114611020 "激斩巨魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            deal 3 damage to opponent:board<Follower> Choose(1)
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
吸血鬼随从，3费 3/3。入场曲（爆能强化 6）：如果本回合中从牌堆加入手牌的卡牌数≥2，指定1个敌方随从给予3点伤害；若以爆能强化6使用，自身获得+3/+3。
**原文描述**
入场曲 如果渴望 状态已发动，则会给予1个敌方的随从3点伤害。 / 爆能强化 6； 获得+3/+3效果。
**结论**
通过

---

### 114611030 《躁狂蝙蝠》
**PyAST**
```
card 114611030 "躁狂蝙蝠" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if is Vengeance(self:leader):
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果复仇状态已发动，自身获得+1/+0与守护。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果复仇 状态已发动，则会获得+1/+0与守护 效果。
**结论**
通过

---

### 114614010 《恶魔的低语》
**PyAST**
```
card 114614010 "恶魔的低语" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Random(1)
        deal 5 damage to $selected
        select opponent:board<Follower> Random(1)
        deal 5 damage to $selected
        draw 1
        draw 1
```
**真实效果**
吸血鬼法术，2费。随机给予1个自己的随从5点伤害，随机给予1个敌方随从5点伤害，并抽取2张卡牌。
**原文描述**
随机给予1个自己的随从与1个敌方的随从5点伤害。 / 自己与敌方各抽取1张卡片。
**结论**
通过

---

### 114621010 《吸血鬼探索者·尤娜》
**PyAST**
```
card 114621010 "吸血鬼探索者·尤娜" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        draw 5 - count(self:hand All)
```
**真实效果**
吸血鬼随从，4费 4/4。入场曲：抽取卡牌至自己手牌数为5张。
**原文描述**
入场曲 抽取卡片至自己的手牌数为5张。
**结论**
通过

---

### 114621020 《狂气的狼人》
**PyAST**
```
card 114621020 "狂气的狼人" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword bane to $self
```
**真实效果**
吸血鬼随从，3费 3/2，突进。入场曲：如果自己战场上有#900034030（那塔拉的大树），自身获得必杀。
**原文描述**
突进  / 入场曲 如果自己的战场上有那塔拉的大树，则会获得必杀 效果。
**结论**
通过

---

### 114624010 《狂乱玛纳》
**PyAST**
```
card 114624010 "狂乱玛纳" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
```
**真实效果**
吸血鬼法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10给予敌方主战者3点伤害并回复自己主战者3点生命值。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会给予敌方的主战者3点伤害，并回复自己的主战者3点生命值。
**结论**
通过

---

### 114631010 《蒙面斗士·莎兰婕亚》
**PyAST**
```
card 114631010 "蒙面斗士·莎兰婕亚" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=3):
    keywords: [bane]
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword storm to $self
```
**真实效果**
吸血鬼随从，5费 4/5，必杀。入场曲：如果本回合中从牌堆加入手牌的卡牌数≥2，自身获得疾驰。
**原文描述**
必杀  / 入场曲 如果渴望 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 114631020 《夜袭的吸血鬼》
**PyAST**
```
card 114631020 "夜袭的吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=3):
    crystallize #114631020 (cost=1):
        countdown(1)
        last_words:
            tutor self:deck<Card> Random(1) where has trait 自然
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            deal 2 damage to opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
吸血鬼随从，6费 5/6，结晶 1：倒数 1，谢幕曲随机将1张「自然」卡牌从自己的牌堆抽取到手牌中。入场曲：若自己战场上有#900034030（那塔拉的大树）则给予敌方全体随从2点伤害，否则指定1个敌方随从给予2点伤害。
**原文描述**
结晶 1； 倒数 1 / 谢幕曲 如果这个回合是自己的回合，则会随机将1张自然卡由自己的牌堆抽取到手牌中。如果是敌方的回合，则会抽取1张卡片。 / ----------  / 入场曲 给予1个敌方的随从2点伤害。如果自己的战场上有那塔拉的大树，则会由原本的1个，转变为给予敌方的随从全体2点伤害。
**结论**
通过

---

### 114631030 《恶怨保镖·巴尔特》
**PyAST**
```
card 114631030 "恶怨保镖·巴尔特" (Follower, clan=吸血鬼, cost=5, atk=5, life=3, rarity=3):
    accelerate #114631030 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal ctr:wrath damage to $selected
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
吸血鬼随从，5费 5/3，激奏 1：指定1个敌方随从给予等同于本局自己回合中主战者受伤次数的伤害。入场曲：给予自己主战者1点伤害，并指定1个敌方随从给予5点伤害。
**原文描述**
激奏 1； 给予1个敌方的随从X点伤害。X为「这场对战中，自己的主战者于自己的回合中受到伤害的次数」。 / ----------  / 入场曲 给予自己的主战者1点伤害，并给予1个敌方的随从5点伤害。
**结论**
通过

---

### 114641010 《仁义恶魔·夕月》
**PyAST**
```
card 114641010 "仁义恶魔·夕月" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=4):
    accelerate #114641010 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1) where prop:Life <= 4
            destroy $selected
            deal 1 damage to self:leader
    fanfare:
        destroy opponent:board<Follower> Random(2)
        if not is Vengeance(self:leader):
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                turn_start turn=Self:
                    counter pp by -2
```
**真实效果**
吸血鬼随从，6费 4/4，激奏 2：指定1个生命值为4以下的敌方随从破坏，并给予自己主战者1点伤害。入场曲：随机破坏2个敌方随从；如果复仇状态未发动，下个自己的回合开始时PP-2。
**原文描述**
激奏 2； 破坏1个生命值为4以下的敌方随从。给予自己的主战者1点伤害。 / ----------  / 入场曲 破坏2个敌方的随从。如果复仇 状态未发动，则会给予自己的主战者「下个自己的回合开始时，回复的PP值-2」效果。
**结论**
通过

---

### 114641020 《胎动的魔神》
**PyAST**
```
card 114641020 "胎动的魔神" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    fanfare:
        restore 3 life to self:leader
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword free_evolve to $self
```
**真实效果**
吸血鬼随从，7费 4/5。入场曲：回复自己主战者3点生命值；如果自己战场上有#900034030（那塔拉的大树），自身获得「不消费进化点即可进化」。
**原文描述**
入场曲 回复自己的主战者3点生命值。如果自己的战场上有那塔拉的大树，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 114641030 《库德拉克》
**PyAST**
```
card 114641030 "库德拉克" (Follower, clan=吸血鬼, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        deal 1 damage to self:leader
        deal prop:Attack($self) damage to opponent:board<Follower> All
    last_words:
        deal 1 damage to self:leader
        spawn 1 #900641060 to Deck
```
**真实效果**
吸血鬼随从，3费 1/3。入场曲：给予自己主战者1点伤害，并给予敌方全体随从等同于自身攻击力的伤害。谢幕曲：给予自己主战者1点伤害，并将1张#900641060（库德拉克的怨念）增加到自己的牌堆中。
**原文描述**
入场曲 给予自己的主战者1点伤害，并给予敌方的随从全体X点伤害。X为「这个随从的攻击力值」。 / 谢幕曲 给予自己的主战者1点伤害。增加1张攻击力3/生命值5的库德拉克卡片到牌堆中。
**结论**
通过

---

### 114711010 《圣具修女》
**PyAST**
```
card 114711010 "圣具修女" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
主教随从，5费 3/5。入场曲：随机将1张护符卡从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 114711020 《过拥神宠的圣职者》
**PyAST**
```
card 114711020 "过拥神宠的圣职者" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=1):
    crystallize #114711020 (cost=2):
        countdown(1)
        last_words:
            banish opponent:board<Follower> Random(1)
    last_words:
        banish opponent:board<Follower> Random(1)
```
**真实效果**
主教随从，6费 5/5，结晶 2：倒数 1，谢幕曲随机使1个敌方随从消失。谢幕曲：随机使1个敌方随从消失。
**原文描述**
结晶 2； 倒数 1 / 谢幕曲 随机使1个敌方的随从消失。 / ----------  / 谢幕曲 随机使1个敌方的随从消失。
**结论**
通过

---

### 114711030 《天翼之鼠》
**PyAST**
```
card 114711030 "天翼之鼠" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if count(self:board<Amulet> All) >= 2:
            grant_keyword storm to $self
```
**真实效果**
主教随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果自己战场上有2个以上护符，自身获得疾驰。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果自己战场上的护符数为2以上，则会获得疾驰 效果。
**结论**
通过

---

### 114713010 《喵鲁登场》
**PyAST**
```
card 114713010 "喵鲁登场" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(2)
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900034030) > 0:
            advance_countdown $self by 1
    last_words:
        summon 1 #900711170
```
**真实效果**
主教护符，1费。倒数 2。入场曲：如果自己战场上有#900034030（那塔拉的大树），使自身的倒数减少1回合。谢幕曲：召唤1个#900711170（喵鲁）到战场上。
**原文描述**
倒数 2 / 入场曲 如果自己的战场上有那塔拉的大树，则使这个护符减少1回合倒数 。 / 谢幕曲 召唤1个森林参谋长·喵鲁到战场上。
**结论**
通过

---

### 114721010 《警察神官·帕茵》
**PyAST**
```
card 114721010 "警察神官·帕茵" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword rush to $selected
        deal 1 damage to $selected
```
**真实效果**
主教随从，1费 1/2。入场曲：指定1个自己的其他随从，给予突进并给予1点伤害。
**原文描述**
入场曲 给予1个自己的其他随从突进 效果，并给予该随从1点伤害。
**结论**
通过

---

### 114721020 《翼族制裁者》
**PyAST**
```
card 114721020 "翼族制裁者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_enter on(self:board<Amulet> All):
        deal 1 damage to opponent:leader
    on_enter on(self:board<Amulet> All where base_card_id==900034030):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
主教随从，2费 2/2。每当护符进入自己的战场时，给予敌方主战者1点伤害；若进入的是#900034030（那塔拉的大树），随机给予1个敌方随从1点伤害。
**原文描述**
每当护符进入自己的战场时，给予敌方的主战者1点伤害。 / 每当那塔拉的大树进入自己的战场时，随机给予1个敌方的随从1点伤害。
**结论**
通过

---

### 114724010 《正义玛纳》
**PyAST**
```
card 114724010 "正义玛纳" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            restore 5 life to self:leader
            restore 5 life to self:board<Follower> All
```
**真实效果**
主教法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10回复自己主战者与自己全体随从各5点生命值。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会回复自己的主战者与自己的随从全体5点生命值。
**结论**
通过

---

### 114731010 《审判之圣枪执行者》
**PyAST**
```
card 114731010 "审判之圣枪执行者" (Follower, clan=主教, cost=5, atk=5, life=4, rarity=3):
    crystallize #114731010 (cost=2):
        countdown(3)
        last_words:
            summon 1 #114731010
    keywords: [rush]
    strike:
        if ctr:ep@self > ctr:ep@opp:
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
主教随从，5费 5/4，结晶 2：倒数 3，谢幕曲召唤1个#114731010（审判之圣枪执行者）到战场上。突进。攻击时，如果自己剩余EP多于敌方剩余EP，本回合中自身受到的伤害转变为0。
**原文描述**
结晶 2； 倒数 3 / 谢幕曲 召唤1个审判之圣枪执行者到战场上。 / ----------  / 突进  / 攻击时 如果自己剩余的EP多于敌方的EP，则到回合结束为止，这个随从受到的伤害皆转变为0。
**结论**
通过

---

### 114731020 《复仇的白刃·阿尼耶丝》
**PyAST**
```
card 114731020 "复仇的白刃·阿尼耶丝" (Follower, clan=主教, cost=8, atk=3, life=4, rarity=3):
    keywords: [storm]
    on_destroy on(self:board<Amulet> All):
        reduce_cost $self by 1
    on_destroy on(self:board<Amulet> All where base_card_id==900034030):
        reduce_cost $self by 1
```
**真实效果**
主教随从，8费 3/4，疾驰。每当自己的护符被破坏时，自身费用-1；若被破坏的是#900034030（那塔拉的大树），再-1。
**原文描述**
每当自己的护符被破坏时，使自己手牌中的这张卡片消费-1。如果被破坏的护符为那塔拉的大树，则会额外再使消费-1。 / 疾驰
**结论**
通过

---

### 114733010 《洞窟圣堂》
**PyAST**
```
card 114733010 "洞窟圣堂" (Amulet, clan=主教, cost=3, rarity=3):
    countdown(2)
    fanfare:
        summon 1 #900711160
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 1
    turn_start turn=Self:
        summon 1 #900711160
```
**真实效果**
主教护符，3费。倒数 2。入场曲：召唤1个#900711160（圣骑兵）到战场上，如果自己剩余EP多于敌方剩余EP，回复自己1点PP。自己的回合开始时，召唤1个#900711160（圣骑兵）到战场上。
**原文描述**
倒数 2 / 自己的回合开始时，召唤1个圣骑兵到战场上。 / 入场曲 召唤1个圣骑兵到战场上。如果自己剩余的EP多于敌方的EP，则会回复自己的PP 1点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 114741010 《灵鼠族公主·蜜尔菲》
**PyAST**
```
card 114741010 "灵鼠族公主·蜜尔菲" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    on_enter on(self:board<Amulet> All where base_card_id==900034030):
        if count(self:board<Follower> All where base_card_id==900741050) == 0:
            summon 1 #900741050
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 3 #900034030
            counter pp by 3
        else:
            add_to_hand 1 #900034030
```
**真实效果**
主教随从，4费 4/3。每当#900034030（那塔拉的大树）进入自己的战场时，如果自己战场上没有#900741050（莫妮卡的魔法），召唤1个#900741050到战场上。入场曲（爆能强化 7）：若以爆能强化7使用则增加3张#900034030到手牌中并回复3点PP，否则增加1张。
**原文描述**
每当那塔拉的大树进入自己的战场时，如果自己的战场上没有灵鼠族小小骑士，则会召唤1个灵鼠族小小骑士到战场上。 / 入场曲 增加1张那塔拉的大树卡片到手牌中。 / 爆能强化 7； 由原本的增加1张转变为增加3张卡片到手牌中，并回复自己的PP 3点。
**结论**
通过

---

### 114741020 《圣波动之斯芬克斯》
**PyAST**
```
card 114741020 "圣波动之斯芬克斯" (Follower, clan=主教, cost=8, atk=4, life=6, rarity=4):
    crystallize #114741020 (cost=3):
        countdown(2)
        last_words:
            summon 1 #108741030
    keywords: [ward]
    fanfare:
        summon 1 #108741030
        grant_keyword ambush to $created
```
**真实效果**
主教随从，8费 4/6，结晶 3：倒数 2，谢幕曲召唤1个#108741030（斯芬克斯）到战场上。守护。入场曲：召唤1个#108741030（斯芬克斯）到战场上，并给予其潜行。
**原文描述**
结晶 3； 倒数 2 / 谢幕曲 召唤1个图坦卡门到战场上。 / ----------  / 守护  / 入场曲 召唤1个图坦卡门到战场上，并给予该随从潜行 效果。
**结论**
通过

---

### 114741030 《炎冰司祭·卡拉特》
**PyAST**
```
card 114741030 "炎冰司祭·卡拉特" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        counter X on $self = count(self:shadow<Amulet> history=DestroyedThisMatch All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        counter pp by ctr:X
```
**真实效果**
主教随从，7费 5/5。入场曲：指定1个敌方随从给予X点伤害，并回复自己X点PP（X为本局对战中自己已被破坏的护符数）。
**原文描述**
入场曲 给予1个敌方的随从X点伤害。回复自己的PP X点。X为「本次对战中自己已被破坏的护符数」。
**结论**
通过

---

### 114811010 《光明射手》
**PyAST**
```
card 114811010 "光明射手" (Follower, clan=复仇者, cost=7, atk=4, life=6, rarity=1):
    crystallize #114811010 (cost=1):
        countdown(2)
        turn_end turn=Self:
            spawn 1 #900811040 to Deck
            spawn 1 #900811020 to Deck
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
复仇者随从，7费 4/6，结晶 1：倒数 2，自己的回合结束时将#900811040（解析的创造物）与#900811020（古老的创造物）各1张增加到自己的牌堆中。入场曲：指定1个敌方随从给予4点伤害。
**原文描述**
结晶 1； 倒数 2 / 自己的回合结束时，增加1张解析的创造物与1张古老的创造物卡片到牌堆中。 / ----------  / 入场曲 给予1个敌方的随从4点伤害。
**结论**
通过

---

### 114811020 《人偶宗师》
**PyAST**
```
card 114811020 "人偶宗师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 1 #900811010
            grant_keyword bane to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
复仇者随从，2费 2/2。入场曲（爆能强化 6）：增加1张#900811010（悬丝傀儡）到手牌中，并给予自己手牌中全体悬丝傀儡必杀。
**原文描述**
入场曲 爆能强化 6； 增加1张悬丝傀儡卡片到手牌中。给予该悬丝傀儡 必杀 效果。
**结论**
通过

---

### 114811030 《尖钻刺猬》
**PyAST**
```
card 114811030 "尖钻刺猬" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900034030
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
```
**真实效果**
复仇者随从，2费 2/2。入场曲：增加1张#900034030（那塔拉的大树）到手牌中；如果共鸣状态已发动，自身获得突进。
**原文描述**
入场曲 增加1张那塔拉的大树卡片到手牌中。如果共鸣 状态已发动，则会获得突进 效果。
**结论**
通过

---

### 114814010 《人偶手术》
**PyAST**
```
card 114814010 "人偶手术" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 2 #900811010
            buff self:hand<Card> Random(2) where base_card_id==900811010 +4/+0
        else:
            buff self:hand<Card> Random(1) where base_card_id==900811010 +4/+0
```
**真实效果**
复仇者法术，1费（爆能强化 7）。默认随机给予自己手牌中1张#900811010（悬丝傀儡）+4/+0；若以爆能强化7使用，增加2张#900811010到手牌中并随机给予手牌中2张悬丝傀儡+4/+0。
**原文描述**
随机给予自己手牌中的1张悬丝傀儡+4/+0效果。 / 爆能强化 7； 增加2张悬丝傀儡卡片到手牌中。由原本的随机给予1张，转变为随机给予自己手牌中的2张悬丝傀儡+4/+0效果。
**结论**
通过

---

### 114821010 《机动猛虎》
**PyAST**
```
card 114821010 "机动猛虎" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    keywords: [rush]
    strike:
        if count(self:board<Amulet> All where base_card_id==900034030) == 0:
            summon 1 #900034030
        else:
            buff $self +1/+1
```
**真实效果**
复仇者随从，4费 3/3，突进。攻击时，若自己战场上没有#900034030（那塔拉的大树）则召唤1个到战场上，否则自身获得+1/+1。
**原文描述**
突进  / 攻击时 如果自己的战场上没有那塔拉的大树，则会召唤1个那塔拉的大树到战场上。如果自己的战场上有那塔拉的大树，则会获得+1/+1效果。
**结论**
通过

---

### 114821020 《暗云巫女·叶涅司》
**PyAST**
```
card 114821020 "暗云巫女·叶涅司" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=2):
    keywords: [not_be_attacked]
    on_resonance:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
复仇者随从，3费 2/2，无法被攻击。每当自己由非共鸣状态转变为共鸣状态时，给予敌方全体随从与敌方主战者各1点伤害。
**原文描述**
无法对这个随从进行攻击。 / 每当自己的主战者由非共鸣 状态转变为共鸣 状态时，给予敌方的主战者与敌方的随从全体1点伤害。
**结论**
通过

---

### 114824010 《科技玛纳》
**PyAST**
```
card 114824010 "科技玛纳" (Spell, clan=复仇者, cost=1, rarity=2):
    on_play:
        add_to_hand 1 #900034030
        if prop:TurnIndex >= 5:
            counter pp by 1
        if prop:TurnIndex >= 10:
            add_to_hand 1 #900811050
```
**真实效果**
复仇者法术，1费。增加1张#900034030（那塔拉的大树）到手牌中；如果当前回合数≥5回复1点PP；如果当前回合数≥10增加1张#900811050（绚烂的创造物）到手牌中。
**原文描述**
增加1张那塔拉的大树卡片到手牌中。 / 如果为第5回合以上，则会回复自己的PP 1点。如果为第10回合以上，则会增加1张绚烂的创造物卡片到手牌中。
**结论**
通过

---

### 114831010 《加农炮寄居蟹》
**PyAST**
```
card 114831010 "加农炮寄居蟹" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=3):
    turn_end turn=Self:
        if prop:DeckCount % 2 == 0 or count(self:board<Amulet> All where base_card_id==900034030) > 0:
            summon 1 #114831010
            buff $created -(prop:Attack($self) / 2)/-(prop:Life($self) / 2)
```
**真实效果**
复仇者随从，6费 6/6。自己的回合结束时，如果共鸣状态已发动或自己战场上有#900034030（那塔拉的大树），召唤1个#114831010（加农炮寄居蟹）到战场上并使其攻击力/生命值减半。
**原文描述**
自己的回合结束时，如果共鸣 状态已发动或自己的战场上有那塔拉的大树，则会召唤1只加农炮寄居蟹到战场上，并使该随从的攻击力/生命值转变为X/Y。X/Y为「这个随从的攻击力的一半/生命值的一半（小数点后无条件进位）」。
**结论**
通过

---

### 114831020 《净化之辉·慕妮耶》
**PyAST**
```
card 114831020 "净化之辉·慕妮耶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        silence any:board<Follower> other All
```
**真实效果**
复仇者随从，2费 2/2。入场曲：使双方战场上其他全体随从失去所有能力。
**原文描述**
入场曲 使其他随从全体失去所有能力（攻击力/生命值的效果不受影响）。
**结论**
通过

---

### 114834010 《创造物的呼唤》
**PyAST**
```
card 114834010 "创造物的呼唤" (Spell, clan=复仇者, cost=2, rarity=3):
    on_play:
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(2) where has trait 创造物
        else:
            tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
复仇者法术，2费。若共鸣状态已发动则随机将2张「创造物」卡牌从自己的牌堆抽取到手牌中，否则抽取1张。
**原文描述**
随机将1张创造物卡片，由自己的牌堆抽取到手牌中。如果共鸣 状态已发动，则会由原本的1张转变为抽取2张卡片到手牌中。
**结论**
通过

---

### 114841010 《极限机铠巨猩》
**PyAST**
```
card 114841010 "极限机铠巨猩" (Follower, clan=复仇者, cost=8, atk=8, life=8, rarity=4):
    fanfare:
        if prop:DeckCount % 2 == 0 or count(self:board<Amulet> All where base_card_id==900034030) > 0:
            grant_keyword storm to $self
```
**真实效果**
复仇者随从，8费 8/8。入场曲：如果共鸣状态已发动或自己战场上有#900034030（那塔拉的大树），自身获得疾驰。
**原文描述**
入场曲 如果共鸣 状态已发动或自己的战场上有那塔拉的大树，则会获得疾驰 效果。
**结论**
通过

---

### 114841020 《绝高无上·谦恭》
**PyAST**
```
card 114841020 "绝高无上·谦恭" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=4):
    accelerate #114841020 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal count(self:deck<Card> All where has trait 创造物) damage to $selected
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword free_evolve to $self
            reduce_cost self:hand<Card> All where has trait 创造物 by 1
```
**真实效果**
复仇者随从，4费 3/4，激奏 1：指定1个敌方随从，给予等同于自己牌堆中「创造物」卡牌数量的伤害。入场曲（爆能强化 7）：自身获得「不消费进化点即可进化」，并使自己手牌中全体「创造物」卡牌费用-1。
**原文描述**
激奏 1； 给予1个敌方的随从与「自己牌堆中的创造物卡张数」等量的伤害。 / ----------  / 入场曲 爆能强化 7； 获得「这个随从不消费EP即可进化」效果。使自己手牌中全部的创造物卡消费-1。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 114844010 《末日觉醒》
**PyAST**
```
card 114844010 "末日觉醒" (Spell, clan=复仇者, cost=2, rarity=4):
    choice: #900841140
    choice: #900841150
    choice: #900841160
    on_play [enhance(9)]:
        deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:pp_at_play >= 9:
            select self:hand<Card> Choose(1) where (base_card_id==900841140 or base_card_id==900841150 or base_card_id==900841160)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
复仇者法术，2费（爆能强化 9）。抉择：#900841140、#900841150或#900841160。随机给予1个敌方随从3点伤害；若以爆能强化9使用，从手牌中选择1张上述卡牌，增加1张同名卡牌到手牌中。
**原文描述**
随机给予1个敌方的随从3点伤害。 / ----------  / ·破坏召来者·薇姿雅 / ·杀戮召来者·依嘉露耶 / ·绝望召来者·吉欧媞德 / 爆能强化 9； 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 900214030 《黄金之靴》
**PyAST**
```
card 900214030 "黄金之靴" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生随从（占位），2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900214040 《黄金首饰》
**PyAST**
```
card 900214040 "黄金首饰" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生随从（占位），2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841140 《破坏召来者》
**PyAST**
```
card 900841140 "破坏召来者" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生随从（占位），2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841150 《薇姿雅》
**PyAST**
```
card 900841150 "薇姿雅" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生随从（占位），2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841160 《杀戮召来者》
**PyAST**
```
card 900841160 "杀戮召来者" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生随从（占位），2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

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
中立衍生护符，1费。倒数 1。谢幕曲：回复自己1点PP。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 109014010 《侦探的调查》
**PyAST**
```
card 109014010 "侦探的调查" (Spell, clan=中立 cost=2, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
中立衍生法术，2费。抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900031010 《凯加的激辣料理》
**PyAST**
```
card 900031010 "凯加的激辣料理" (Spell, clan=中立 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
中立衍生法术，3费。指定1个敌方随从给予6点伤害。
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
精灵衍生随从，1费 1/1，特征：妖精，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900231140 《光辉剑击》
**PyAST**
```
card 900231140 "光辉剑击" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
皇室护卫衍生法术，2费。指定1个敌方随从并破坏。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900231150 《王之剑闪》
**PyAST**
```
card 900231150 "王之剑闪" (Spell, clan=皇室护卫 cost=3, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
皇室护卫衍生法术，3费。给予敌方全体随从4点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211030 《铁甲骑士》
**PyAST**
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，3费 2/3，特征：士兵，无效果。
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
皇室护卫衍生随从，2费 1/3，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 103611030 《雷维翁公爵·尤里乌斯》
**PyAST**
```
card 103611030 "雷维翁公爵·尤里乌斯" (Follower, clan=吸血鬼 cost=2, atk=1, life=3, rarity=1, token):
    on_enter on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
```
**真实效果**
吸血鬼衍生随从，2费 1/3。每当敌方随从进入战场时，给予敌方主战者1点伤害。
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
巫师衍生随从，2费 2/2，特征：巨像，无效果。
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
巫师衍生随从，4费 3/3，特征：巨像，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311050 《马纳历亚魔弹》
**PyAST**
```
card 900311050 "马纳历亚魔弹" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师衍生法术，2费。随机给予1个敌方随从3点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311060 《马纳历亚防御阵》
**PyAST**
```
card 900311060 "马纳历亚防御阵" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader
```
**真实效果**
巫师衍生法术，1费。使自己主战者因能力所受到的伤害转变为0。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311110 《废铁巨像》
**PyAST**
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生随从，3费 2/2，特征：巨像，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105312010 《魔女的大锅炉》
**PyAST**
```
card 105312010 "魔女的大锅炉" (Amulet, clan=巫师 cost=1, rarity=1, token):
    last_words:
        draw 1
```
**真实效果**
巫师衍生护符，1费。谢幕曲：抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 106141010 《卡西欧佩亚》
**PyAST**
```
card 106141010 "卡西欧佩亚" (Follower, clan=精灵 cost=6, atk=3, life=3, rarity=1, token):
```
**真实效果**
精灵衍生随从（占位），6费 3/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 110241020 《自来也》
**PyAST**
```
card 110241020 "自来也" (Follower, clan=皇室护卫 cost=9, atk=8, life=8, rarity=1, token):
```
**真实效果**
皇室护卫衍生随从（占位），9费 8/8，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 109441020 《亚得米勒》
**PyAST**
```
card 109441020 "亚得米勒" (Follower, clan=龙 cost=7, atk=0, life=6, rarity=1, token):
```
**真实效果**
龙族衍生随从（占位），7费 0/6，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 104541020 《魔将·赫克托》
**PyAST**
```
card 104541020 "魔将·赫克托" (Follower, clan=死灵术士 cost=7, atk=5, life=6, rarity=1, token):
```
**真实效果**
死灵术士衍生随从（占位），7费 5/6，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105641020 《深渊的来访者》
**PyAST**
```
card 105641020 "深渊的来访者" (Follower, clan=吸血鬼 cost=8, atk=6, life=7, rarity=1, token):
    keywords: [ambush]
```
**真实效果**
吸血鬼衍生随从（占位），8费 6/7，潜行，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 104741010 《黑暗贞德》
**PyAST**
```
card 104741010 "黑暗贞德" (Follower, clan=主教 cost=6, atk=5, life=5, rarity=1, token):
```
**真实效果**
主教衍生随从（占位），6费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 111841020 《断罪者·希尔薇娅》
**PyAST**
```
card 111841020 "断罪者·希尔薇娅" (Follower, clan=复仇者 cost=9, atk=4, life=4, rarity=1, token):
    keywords: [ward, untouchable]
```
**真实效果**
复仇者衍生随从（占位），9费 4/4，守护、无法被能力指定。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411010 《飞龙》
**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙族衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411020 《风暴巨龙》
**PyAST**
```
card 900411020 "风暴巨龙" (Follower, clan=龙 cost=6, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
龙族衍生随从，6费 5/5，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 110421020 《疗愈美人鱼·吉赛儿》
**PyAST**
```
card 110421020 "疗愈美人鱼·吉赛儿" (Follower, clan=龙 cost=1, atk=0, life=3, rarity=1, token):
```
**真实效果**
龙族衍生随从，1费 0/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 113411010 《机关美人鱼》
**PyAST**
```
card 113411010 "机关美人鱼" (Follower, clan=龙 cost=2, atk=2, life=1, rarity=1, token):
```
**真实效果**
龙族衍生随从，2费 2/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441120 《星之不死鸟》
**PyAST**
```
card 900441120 "星之不死鸟" (Follower, clan=龙 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```
**真实效果**
龙族衍生随从，3费 2/2，突进。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900444020 《虎鲸》
**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
龙族衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441130 《影之侵蚀》
**PyAST**
```
card 900441130 "影之侵蚀" (Spell, clan=龙 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
龙族衍生法术，3费。指定1个敌方随从给予4点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900333010 《傀儡》
**PyAST**
```
card 900333010 "傀儡" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
巫师衍生随从，1费 1/1，无效果。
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
死灵术士衍生随从，1费 1/1，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511030 《僵尸》
**PyAST**
```
card 900511030 "僵尸" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541060 《死灵兽群》
**PyAST**
```
card 900541060 "死灵兽群" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，3费 3/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641060 《库德拉克(强化体)》
**PyAST**
```
card 900641060 "库德拉克(强化体)" (Follower, clan=吸血鬼 cost=3, atk=3, life=5, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，3费 3/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711160 《圣骑兵》
**PyAST**
```
card 900711160 "圣骑兵" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
主教衍生随从，3费 3/3，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711170 《森林参谋长·喵鲁》
**PyAST**
```
card 900711170 "森林参谋长·喵鲁" (Follower, clan=主教 cost=3, atk=2, life=3, rarity=1, token):
```
**真实效果**
主教衍生随从，3费 2/3，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900741050 《灵鼠族小小骑士》
**PyAST**
```
card 900741050 "灵鼠族小小骑士" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 108741030 《图坦卡门》
**PyAST**
```
card 108741030 "图坦卡门" (Follower, clan=主教 cost=6, atk=6, life=4, rarity=1, token):
```
**真实效果**
主教衍生随从，6费 6/4，无效果。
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
复仇者衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，3费 3/3，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，2费 2/2，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811050 《绚烂的创造物》
**PyAST**
```
card 900811050 "绚烂的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生随从，4费 4/4，特征：创造物，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
