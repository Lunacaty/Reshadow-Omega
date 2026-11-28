# DOV（暗黑的威尔萨）· 全量检查

> 进度：157 / 157（已完成，通过 157 / 错误 0 / 悬置 0）

---

### 120011010 《伴奏天使》
**PyAST**
```
card 120011010 "伴奏天使" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=1):
    on_accelerate zone=Hand turn=Self on(self:leader):
        reduce_cost $self by 1
    on_crystallize zone=Hand turn=Self on(self:leader):
        reduce_cost $self by 1
    keywords: [ward]
```
**真实效果**
中立随从，7费 6/6，守护。自己的回合中，每当自己发动激奏或结晶时，使自己手牌中的自身费用-1。
**原文描述**
当自己发动激奏 或结晶 时，使自己手牌中的这张卡片消费-1。 / ----------  / 守护 
**结论**
通过

---

### 120011020 《盾甲哥布林》
**PyAST**
```
card 120011020 "盾甲哥布林" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=1):
    last_words:
        select self:board<Follower> Random(1)
        buff $selected +0/+3
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #120011020
            grant_keyword ward to self:board<Follower> All where base_card_id==120011020
        else:
            if ctr:pp_at_play >= 4:
                summon 1 #120011020
```
**真实效果**
中立随从，2费 1/3。谢幕曲：随机给予1个自己的随从+0/+3。入场曲（爆能强化 4/6）：爆能强化4召唤1个#120011020（盾甲哥布林）到战场上；爆能强化6改为召唤2个并给予自己全体盾甲哥布林守护。
**原文描述**
谢幕曲 随机给予1个自己的从者+0/+3效果。 / 入场曲 爆能强化 4； 召唤1个盾甲哥布林到战场上。 / 爆能强化 6； 由原本的1个转变为2个。给予全部自己的盾甲哥布林 守护 效果。
**结论**
通过

---

### 120014010 《记忆的轨迹》
**PyAST**
```
card 120014010 "记忆的轨迹" (Spell, clan=中立, cost=1, rarity=2):
    on_play:
        draw 1
        select self:board<Follower> Choose(2)
        grant_ability to $selected:
            last_words:
                modes Random(pick=1):
                    option 1:
                        restore 1 life to self:leader
                    option 2:
                        restore 2 life to self:leader
```
**真实效果**
中立法术，1费。抽取1张卡牌，并指定2个自己的随从给予「谢幕曲：随机回复自己主战者1点或2点生命值」。
**原文描述**
抽取1张卡片。 / 给予2个自己的从者「谢幕曲 随机回复自己的主战者1点生命值或2点生命值」效果。 / （有2个可指定的从者时才可使用）
**结论**
通过

---

### 120021010 《魔法食材商人》
**PyAST**
```
card 120021010 "魔法食材商人" (Follower, clan=中立, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        select self:hand<Follower> Choose(1)
        buff $selected +2/+2
```
**真实效果**
中立随从，4费 4/4。入场曲：指定1张自己手牌中的随从卡，给予+2/+2。
**原文描述**
入场曲 给予1张自己手牌中的从者卡+2/+2效果。
**结论**
通过

---

### 120021020 《侦探美眉》
**PyAST**
```
card 120021020 "侦探美眉" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
```
**真实效果**
中立随从，3费 3/3。入场曲：如果自己战场上有其他已进化的随从，使自身进化。
**原文描述**
入场曲 如果自己的战场上有进化后的从者，则会使这个从者进化。
**结论**
通过

---

### 120031010 《虚无的嚎风·格里姆尼尔》
**PyAST**
```
card 120031010 "虚无的嚎风·格里姆尼尔" (Follower, clan=中立, cost=4, atk=3, life=5, rarity=3):
    fanfare:
        repeat 5 times:
            if ctr:evolve_count >= 5:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
        if ctr:evolve_count < 5:
            select opponent:board<Follower> +leader Random(1)
            deal 2 damage to $selected
```
**真实效果**
中立随从，4费 3/5。入场曲：随机给予敌方主战者或1个敌方随从2点伤害；如果本局自己随从进化次数≥5，此行动进行5次。
**原文描述**
入场曲 随机给予敌方的主战者或1个敌方的从者2点伤害。此行动将进行1次。如果「这场对战中，自己的从者进化的次数」为5次以上，则会由原本的进行1次转变为进行5次。
**结论**
通过

---

### 120031020 《轮回的女神》
**PyAST**
```
card 120031020 "轮回的女神" (Follower, clan=中立, cost=10, atk=7, life=7, rarity=3):
    accelerate #120031020 (cost=1):
        on_play:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #114031020
                option 2:
                    add_to_hand 1 #109034010
    keywords: [ward]
    turn_end turn=Self:
        restore 7 life to self:leader
```
**真实效果**
中立随从，10费 7/7，激奏 1：抉择1项——增加1张#114031020（极光天使）或1张#109034010（炽天使之剑）到手牌中。守护。自己的回合结束时，回复自己主战者7点生命值。
**原文描述**
激奏 1 / ·极光天使 / ·炽天使之剑 / 增加1张命运抉择 所指定的卡片到手牌中。 / ----------  / 守护  / 自己的回合结束时，回复自己的主战者7点生命值。
**结论**
通过

---

### 120034010 《红莲之冻结》
**PyAST**
```
card 120034010 "红莲之冻结" (Spell, clan=中立, cost=4, rarity=3):
    on_play:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
        damage_modifier DealtCap amount=0 mask=All reduce on opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
        damage_modifier DealtCap amount=0 mask=All reduce on opponent:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
中立法术，4费。随机给予1个敌方随从2点伤害（2次）并给予敌方主战者2点伤害；直到敌方回合结束为止，使敌方全体随从与敌方主战者造成的伤害转变为0。
**原文描述**
给予随机2个敌方的从者与敌方的主战者各2点伤害。 / 给予上述对象到敌方的回合结束为止「使所造成的伤害转变为0」效果。（攻击与能力所造成的伤害皆会转变为0）
**结论**
通过

---

### 120041010 《撒哈利尔与伊斯拉菲尔》
**PyAST**
```
card 120041010 "撒哈利尔与伊斯拉菲尔" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=4):
    crystallize #120041010 (cost=5):
        countdown(3)
        fanfare:
            select self:hand<Follower> Choose(1) where has clan 中立
            move $selected to Board
            grant_keyword rush to $created
            grant_ability to $created:
                turn_end turn=Self:
                    bounce $self
        last_words:
            summon 1 #120041010
    keywords: [ward]
    fanfare:
        evolve $self
```
**真实效果**
中立随从，8费 6/6，结晶 5：倒数 3，入场曲将手牌中1张中立随从卡召唤到战场上，给予其突进与「自己的回合结束时返回手牌」；谢幕曲召唤1个#120041010到战场上。守护。入场曲：使自身进化。
**原文描述**
结晶 5； 倒数 3 / 入场曲 使1张自己手牌中的中立从者卡进入战场。给予该从者突进 与「自己的回合结束时返回手牌中」效果。 / 谢幕曲 召唤1个撒哈利尔与伊斯拉菲尔到战场上。 / ----------  / 守护  / 入场曲 使这个从者进化。
**结论**
通过

---

### 120044010 《世界殒灭》
**PyAST**
```
card 120044010 "世界殒灭" (Spell, clan=中立, cost=2, rarity=4):
    on_play:
        if prop:TurnIndex >= 10:
            destroy opponent:board<Follower> All
        else:
            destroy self:board<Follower> All where prop:Cost >= 5
            destroy opponent:board<Follower> All where prop:Cost >= 5
```
**真实效果**
中立法术，2费。若当前回合数≥10则破坏敌方全体随从，否则破坏双方战场上全部费用为5以上的随从。
**原文描述**
破坏双方战场上全部消费为5以上的从者。 / 如果为第10回合以上，则会由原本的双方战场上全部消费为5以上的从者转变为敌方的从者全体（无限制消费）。
**结论**
通过

---

### 120111010 《繁花矮人》
**PyAST**
```
card 120111010 "繁花矮人" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900141080
            option 2:
                add_to_hand 1 #900141090
        counter combo by 1
```
**真实效果**
精灵随从，3费 3/3。入场曲：抉择1项——增加1张#900141080（妖精萤火）或#900141090（幻惑的妖精）到手牌中，并使本回合已使用卡牌张数+1。
**原文描述**
·缠绕树藤 / ·蔓藤魔弹 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。使这个回合中已使用的卡片张数+1。
**结论**
通过

---

### 120111020 《剑刃精灵》
**PyAST**
```
card 120111020 "剑刃精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
            buff $self +3/+3
            grant_keyword storm to $self
        else:
            select opponent:board<Follower> Choose(1)
            deal 1 damage to $selected
```
**真实效果**
精灵随从，2费 2/2。入场曲（爆能强化 8）：若以爆能强化8使用，指定1个敌方随从给予5点伤害，自身获得+3/+3与疾驰；否则指定1个敌方随从给予1点伤害。
**原文描述**
入场曲 给予1个敌方的从者1点伤害。 / 爆能强化 8； 由原本的1点伤害转变为5点伤害。获得+3/+3与疾驰 效果。
**结论**
通过

---

### 120111030 《硕木巨人》
**PyAST**
```
card 120111030 "硕木巨人" (Follower, clan=精灵, cost=6, atk=3, life=6, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
精灵随从，6费 3/6，守护。入场曲：指定1个敌方随从并破坏。
**原文描述**
守护  / 入场曲 破坏1个敌方的从者。
**结论**
通过

---

### 120111040 《森林妖精》
**PyAST**
```
card 120111040 "森林妖精" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900111020):
        restore 1 life to self:leader
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        restore 1 life to self:leader
    fanfare:
        add_to_hand 1 #900111020
```
**真实效果**
精灵随从，3费 2/2。每当#900111020（妖精萤火）或#900111010（妖精）进入自己的战场时，回复自己主战者1点生命值。入场曲：增加1张#900111020（妖精萤火）到手牌中。
**原文描述**
每当妖精萤火或妖精进入自己的战场时，回复自己的主战者1点生命值。 / 入场曲 增加1张妖精萤火卡片到手牌中。
**结论**
通过

---

### 120121010 《日光精灵》
**PyAST**
```
card 120121010 "日光精灵" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        summon 1 #900111020
        summon 1 #900111010
        if ctr:combo >= 3:
            grant_keyword free_evolve to $self
```
**真实效果**
精灵随从，5费 3/4。入场曲：召唤1个#900111020（妖精萤火）与1个#900111010（妖精）到战场上；如果本回合已使用卡牌数（含本卡）≥3，自身获得「不消费进化点即可进化」。
**原文描述**
入场曲 召唤1个妖精萤火与1个妖精到战场上。 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 120121020 《受妖精指引的弓箭手》
**PyAST**
```
card 120121020 "受妖精指引的弓箭手" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #900111010
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，2费 1/1。入场曲：召唤1个#900111010（妖精）到战场上。谢幕曲：增加1张#900111010（妖精）到手牌中。
**原文描述**
入场曲 召唤1个妖精到战场上。 / 谢幕曲 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 120123010 《奇幻树》
**PyAST**
```
card 120123010 "奇幻树" (Amulet, clan=精灵, cost=2, rarity=1):
    fuse: any:board All where has trait 妖精
    countdown(3)
    turn_end turn=Self:
        counter step on $self = 0
        draw 1
        if count(self:hand<Card> history=FusedToSelf All) >= 1:
            summon 1 #900111010
            grant_keyword ward to $created
```
**真实效果**
精灵护符，2费，融合：妖精卡牌。倒数 3。自己的回合结束时，抽取1张卡牌；如果已有卡牌与自身融合，召唤1个#900111010（妖精）到战场上并给予其守护。
**原文描述**
融合 ； 妖精 / ----------  / 抽取1张卡片。 / 召唤1个妖精到战场上，并给予该从者守护 效果。 / 回复自己的主战者2点生命值。 / 自己的回合结束时，依序发动上述1种能力。如果已有卡片与这张卡片进行融合 ，则会由原本的1种转变为2种。 / ----------  / 倒数 3
**结论**
通过

---

### 120131010 《危险时尚·奈尔香》
**PyAST**
```
card 120131010 "危险时尚·奈尔香" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            counter pp by 4
            add_to_hand 2 #120131010
            grant_ability to self:hand<Card> All where base_card_id==120131010:
                turn_end turn=Self:
                    discard $self
        else:
            counter pp by 2
```
**真实效果**
精灵随从，3费 2/2。入场曲（爆能强化 5）：默认回复自己2点PP；爆能强化5改为回复4点PP、增加2张#120131010（危险时尚·奈尔香）到手牌中，并给予手牌中全部奈尔香「自己的回合结束时舍弃自身」。
**原文描述**
入场曲 回复自己的PP 2点。 / 爆能强化 5； 由原本的回复2点转变为回复4点。增加2张危险时尚·奈尔香卡片到手牌中。给予上述卡片「自己的回合结束时，舍弃自己手牌中的这张卡片」效果。
**结论**
通过

---

### 120131020 《林野领袖》
**PyAST**
```
card 120131020 "林野领袖" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        summon 1 #900141040
        if ctr:combo >= 5:
            evolve self:board<Follower> All where base_card_id==900141040
            evolve $self
            counter pp by 5
```
**真实效果**
精灵随从，6费 4/4。入场曲：召唤1个#900141040（盛绽树精）到战场上；如果本回合已使用卡牌数（含本卡）≥5，使自己全体盛绽树精与自身进化，并回复自己5点PP。
**原文描述**
入场曲 召唤1只瞬速的巨狼到战场上。本回合中如果已经使用的卡片数为4张以上（不包含本卡片），则会使该从者与这个从者进化。回复自己的PP 5点。
**结论**
通过

---

### 120134010 《元素斩击》
**PyAST**
```
card 120134010 "元素斩击" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:combo >= 5:
            buff self:board<Follower> All +2/+1
```
**真实效果**
精灵法术，2费。指定1个敌方随从给予3点伤害；如果本回合已使用卡牌数（含本卡）≥5，给予自己全体随从+2/+1。
**原文描述**
给予1个敌方的从者3点伤害。 / 本回合中如果已经使用的卡片数为4张以上（不包含本卡片），则会给予自己的从者全体+2/+1效果。
**结论**
通过

---

### 120141010 《身环瘴气的妖精公主·阿丽雅》
**PyAST**
```
card 120141010 "身环瘴气的妖精公主·阿丽雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900111020
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，4费 3/3。入场曲：增加1张#900111020（妖精萤火）与1张#900111010（妖精）到手牌中。
**原文描述**
入场曲 增加1张妖精萤火与1张妖精卡片到手牌中。
**结论**
通过

---

### 120141020 《宿命的狐火·雪华》
**PyAST**
```
card 120141020 "宿命的狐火·雪华" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            add_to_hand 1 #900141070
```
**真实效果**
精灵随从，1费 1/1，守护。入场曲：如果本局对战中自己已离场的精灵随从数≥10，增加1张#900141070（九尾的决意）到手牌中。
**原文描述**
守护  / 入场曲 如果X为10以上，则会增加1张九尾的决意卡片到手牌中。X为「本次对战中自己已离场的精灵从者数」。
**结论**
通过

---

### 120141030 《庞然妖花》
**PyAST**
```
card 120141030 "庞然妖花" (Follower, clan=精灵, cost=6, atk=4, life=7, rarity=4):
    accelerate #120141030 (cost=1):
        on_play:
            add_to_hand 2 #900111010
            if ctr:combo >= 3:
                buff self:hand<Card> All where base_card_id==900111010 +1/+0
    turn_end turn=Self:
        select opponent:board<Follower> Random(2)
        grant_ability to $selected:
            turn_end turn=Self:
                deal 1 damage to self:leader
                deal 3 damage to $self
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵随从，6费 4/7，激奏 1：增加2张#900111010（妖精）到手牌中，如果本回合已使用卡牌数（含本卡）≥3，给予自己手牌中全体妖精+1/+0。自己的回合结束时，随机指定2个敌方随从，直到敌方回合结束为止使其无法攻击，并给予其「自己的回合结束时，给予自己主战者1点伤害并给予自身3点伤害」。
**原文描述**
激奏 1； 增加2张妖精卡片到手牌中。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使其全数获得+1/+0效果。 / ----------  / 自己的回合结束时，随机给予2个敌方的从者「自己的回合结束时，给予自己的主战者1点伤害，并给予这个从者3点伤害」效果。使上述从者到敌方的回合结束为止无法进行攻击。
**结论**
通过

---

### 120211010 《盛装的暗杀者》
**PyAST**
```
card 120211010 "盛装的暗杀者" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：指定1个自己的其他随从，给予必杀。
**原文描述**
入场曲 给予1个自己的其他从者必杀 效果。
**结论**
通过

---

### 120211020 《奋击卫士》
**PyAST**
```
card 120211020 "奋击卫士" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 7:
            buff $self +3/+3
```
**真实效果**
皇室护卫随从，4费 3/4，守护。入场曲：如果协作≥7，自身获得+3/+3。
**原文描述**
守护  / 入场曲 协作 7； 获得+3/+3效果。
**结论**
通过

---

### 120211030 《战猪》
**PyAST**
```
card 120211030 "战猪" (Follower, clan=皇室护卫, cost=5, atk=5, life=5, rarity=1):
    keywords: [rush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #120211030
            evolve self:board<Follower> All where (base_card_id==120211030 and not is Evolved)
```
**真实效果**
皇室护卫随从，5费 5/5，突进。入场曲（爆能强化 8）：召唤1个#120211030（战猪）到战场上，并使自己全部未进化的战猪进化。
**原文描述**
突进  / 入场曲 爆能强化 8； 召唤1只战猪到战场上。使自己未进化的战猪全部进化。
**结论**
通过

---

### 120214010 《周密准备》
**PyAST**
```
card 120214010 "周密准备" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
        draw 2
```
**真实效果**
皇室护卫法术，3费。随机将1张费用为1的皇室护卫随从卡从自己的牌堆召唤到战场上，并抽取2张卡牌。
**原文描述**
随机将1张消费为1的皇家护卫从者卡，由自己的牌堆召唤到战场上。 / 抽取2张卡片。
**结论**
通过

---

### 120221010 《王城司令官》
**PyAST**
```
card 120221010 "王城司令官" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    on_play on(self:hand<Spell> All):
        grant_keyword free_evolve to self:board<Follower> All where has clan 皇室护卫
```
**真实效果**
皇室护卫随从，2费 2/2。每当自己使用法术卡时，给予自己全体皇室护卫随从「不消费进化点即可进化」。
**原文描述**
每当自己使用法术卡时，给予自己的皇家护卫从者全体「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 120221020 《生还的突击兵》
**PyAST**
```
card 120221020 "生还的突击兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    last_words:
        spawn 1 #120221020 to Deck
        buff self:deck<Card> All where base_card_id==120221020 +1/+1
```
**真实效果**
皇室护卫随从，1费 1/1，突进。谢幕曲：将1张#120221020（生还的突击兵）增加到自己的牌堆中，并给予自己牌堆中全部生还的突击兵+1/+1。
**原文描述**
突进  / 谢幕曲 增加1张生还的突击兵卡片到牌堆中。给予全部自己牌堆中的生还的突击兵+1/+1效果。
**结论**
通过

---

### 120224010 《战果竞卖会》
**PyAST**
```
card 120224010 "战果竞卖会" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        draw 1 -> $drawn
        if has trait 士兵($drawn):
            deal 3 damage to opponent:board<Follower> Random(1)
        if has trait 指挥官($drawn):
            draw 1
        if not has trait 士兵($drawn) and not has trait 指挥官($drawn):
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
```
**真实效果**
皇室护卫法术，2费。抽取1张卡牌：若为「士兵」则随机给予1个敌方随从3点伤害；若为「指挥官」则抽取1张卡牌；若均不是则给予敌方主战者2点伤害并回复自己主战者2点生命值。
**原文描述**
抽取1张卡片。 / 如果该卡片为士兵卡，则会随机给予1个敌方的从者3点伤害。 / 如果为指挥官卡，则会抽取1张卡片。 / 如果为上述类型之外的卡片，则会给予敌方的主战者2点伤害，并回复自己的主战者2点生命值。
**结论**
通过

---

### 120231010 《暴虐武人·杰诺》
**PyAST**
```
card 120231010 "暴虐武人·杰诺" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=3):
    on_destroy on(self:board<Follower> other All):
        buff $self +1/+0
        grant_keyword storm to $self
    fanfare:
        destroy any:board<Follower> Random(1) where is Evolved
```
**真实效果**
皇室护卫随从，4费 4/3。每当自己的其他随从被破坏时，自身获得+1/+0与疾驰。入场曲：随机破坏1个双方战场上已进化的随从。
**原文描述**
每当自己的其他从者被破坏时，获得+1/+0与疾驰 效果。 / 入场曲 随机破坏1个战场上进化后的从者。
**结论**
通过

---

### 120231020 《俏猫上将》
**PyAST**
```
card 120231020 "俏猫上将" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:rally >= 7:
            deal 2 damage to opponent:leader
```
**真实效果**
皇室护卫随从，2费 2/2。自己的回合结束时，如果协作≥7，给予敌方主战者2点伤害。
**原文描述**
自己的回合结束时，协作 7； 给予敌方的主战者2点伤害。
**结论**
通过

---

### 120234010 《剑圣的一斩》
**PyAST**
```
card 120234010 "剑圣的一斩" (Spell, clan=皇室护卫, cost=5, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        set_cost $self to 3
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        deal 2 damage to opponent:leader
```
**真实效果**
皇室护卫法术，5费。自己的回合中，当自己的随从进化时，自身费用转变为3。使用时指定1个敌方随从破坏，并给予敌方主战者2点伤害。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费转变为3。 / ----------  / 破坏1个敌方的从者。 / 给予敌方的主战者2点伤害。
**结论**
通过

---

### 120241010 《雷灭卿·阿尔贝尔》
**PyAST**
```
card 120241010 "雷灭卿·阿尔贝尔" (Follower, clan=皇室护卫, cost=5, atk=3, life=5, rarity=4):
    keywords: [storm]
    fanfare [enhance(9)]:
        if count(self:board<Follower> other All) > 0:
            buff $self +2/+0
        if ctr:pp_at_play >= 9:
            destroy self:board<Follower> other All
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            select self:board<Follower> other Choose(1)
            destroy $selected
```
**真实效果**
皇室护卫随从，5费 3/5，疾驰。入场曲（爆能强化 9）：如果自己战场上有其他随从，自身获得+2/+0；若以爆能强化9使用，破坏自己的其他全体随从，自身获得1回合可进行2次攻击；否则指定1个自己的其他随从破坏。
**原文描述**
疾驰  / 入场曲 如果自己的战场上有其他从者，则会获得+2/+0效果。 / 入场曲 破坏1个自己的其他从者。 / 爆能强化 9； 由原本的1个自己的其他从者，转变为其他的从者全体。获得「1回合中可进行2次攻击」效果。
**结论**
通过

---

### 120241020 《曙光少女·赛拉》
**PyAST**
```
card 120241020 "曙光少女·赛拉" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=4):
    keywords: [ward]
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword untouchable to $trigger
        restore 1 life to self:leader
```
**真实效果**
皇室护卫随从，3费 3/2，守护。每当「士兵」随从进入自己的战场时，给予该随从「无法被能力指定」，并回复自己主战者1点生命值。
**原文描述**
守护  / 每当士兵从者进入自己的战场时，给予该从者「敌方的能力无法指定此卡片」效果。回复自己的主战者1点生命值。
**结论**
通过

---

### 120241030 《终击铁腕·加尔瓦》
**PyAST**
```
card 120241030 "终击铁腕·加尔瓦" (Follower, clan=皇室护卫, cost=8, atk=2, life=8, rarity=4):
    accelerate #120241030 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    fanfare:
        counter X on $self = distinct(self:cemetery<Follower> history=DestroyedThisMatch All) * 2
        buff $self +ctr:X/+0
        select opponent:board<Follower> Choose(1)
        deal prop:Attack($self) damage to $selected
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
皇室护卫随从，8费 2/8，激奏 1：指定1个敌方随从给予3点伤害。入场曲：自身获得+（本局对战中自己已被破坏的随从名称种类数×2）/+0，并指定1个敌方随从给予等同于自身攻击力的伤害，同时给予敌方主战者等同于自身攻击力的伤害。
**原文描述**
激奏 1； 给予1个敌方的从者3点伤害。 / ----------  / 入场曲 获得+X/+0效果。X为「本次对战中自己已被破坏的从者的类型之种类的2倍」。给予随机1个敌方的从者及敌方的主战者与「这个从者的攻击力」等量的伤害。
**结论**
通过

---

### 120311010 《驭猫魔女》
**PyAST**
```
card 120311010 "驭猫魔女" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #113311030
```
**真实效果**
巫师随从，5费 4/4。入场曲：增加2张#113311030（猫妖的魔法）到手牌中。
**原文描述**
入场曲 增加2张雷光灵猫卡片到手牌中。
**结论**
通过

---

### 120311020 《环阵魔法师》
**PyAST**
```
card 120311020 "环阵魔法师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1) where has clan 巫师
```
**真实效果**
巫师随从，4费 3/4。入场曲：随机将1张巫师法术卡从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张巫师法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 120311030 《魔幻松鼠》
**PyAST**
```
card 120311030 "魔幻松鼠" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        draw 1
        spellboost self:hand All by 1
```
**真实效果**
巫师随从，2费 1/1。入场曲：抽取1张卡牌，并使自己全部手牌发动1次魔力增幅。
**原文描述**
入场曲 抽取1张卡片。发动1次魔力增幅。
**结论**
通过

---

### 120314010 《源于魔力的复制》
**PyAST**
```
card 120314010 "源于魔力的复制" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        banish self:deck<Card> Random(2)
```
**真实效果**
巫师法术，2费。随机使2张自己牌堆中的卡牌消失。
**原文描述**
随机使2张自己牌堆中的卡片消失。 / 本回合结束时，如果自己牌堆中的卡片张数为21以上，则会抽取1张卡片。如果为20以下，则会将1张与「本回合中自己已使用的从者」同名的从者卡加入自己的手牌中。（如果为复数，则会在其中随机选择）
**结论**
错误：遗漏「本回合结束时，若牌堆>=21抽1张，若<=20将1张本回合已使用随从的同名卡加入手牌」效果。

---

### 120321010 《魔书术师》
**PyAST**
```
card 120321010 "魔书术师" (Follower, clan=巫师, cost=9, atk=3, life=3, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    keywords: [rush]
    fanfare:
        spellboost self:hand All by 2
```
**真实效果**
巫师随从，9费 3/3，魔力增幅时费用-1。突进。入场曲：使自己全部手牌发动2次魔力增幅。
**原文描述**
魔力增幅 消费-1 / 突进  / 入场曲 发动2次魔力增幅。
**结论**
通过

---

### 120321020 《飓风巨像》
**PyAST**
```
card 120321020 "飓风巨像" (Follower, clan=巫师, cost=7, atk=5, life=7, rarity=2):
    accelerate #120321020 (cost=2):
        on_play:
            summon 1 #116322010
            draw 1
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                deal 5 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，7费 5/7，激奏 2：召唤1个#116322010（大地之魔片）到战场上，并抽取1张卡牌。入场曲：若自己场上有土之印则消费1个土之印给予敌方全体随从5点伤害，否则给予2点伤害。
**原文描述**
激奏 2； 召唤1个地壤之环到战场上。抽取1张卡片。 / ----------  / 入场曲 给予敌方的从者全体2点伤害。土之秘术 由原本的2点伤害转变为5点伤害。
**结论**
通过

---

### 120324010 《地表崩裂》
**PyAST**
```
card 120324010 "地表崩裂" (Spell, clan=巫师, cost=1, rarity=3):
    on_play:
        if count(self:deck<Card> All) >= 21:
            select opponent:board<Follower> Choose(1) where prop:Cost <= 2
            destroy $selected
            banish self:deck<Card> Random(2)
        else:
            select opponent:board<Follower> Choose(1) where prop:Cost <= 4
            destroy $selected
```
**真实效果**
巫师法术，1费。若自己牌堆剩余张数≥21，指定1个费用为2以下的敌方随从破坏并随机使2张自己牌堆中的卡牌消失；否则指定1个费用为4以下的敌方随从破坏。
**原文描述**
如果自己牌堆中的卡片张数为21以上，则会破坏1个消费为2以下的敌方从者。随机使2张自己牌堆中的卡片消失。 / 如果为20以下，则会破坏1个消费为4以下的敌方从者。
**结论**
通过

---

### 120331010 《雷格尼斯之主·古蕾娅》
**PyAST**
```
card 120331010 "雷格尼斯之主·古蕾娅" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #900341040
        if count(self:deck<Card> All) <= 20:
            banish self:deck<Card> Random(2)
            buff $self +3/+3
        else:
            banish self:deck<Card> Random(2)
```
**真实效果**
巫师随从，3费 3/2。入场曲：增加1张#900341040（古蕾娅的炎热之术）到手牌中，随机使2张自己牌堆中的卡牌消失；如果自己牌堆剩余张数≤20，自身获得+3/+3。
**原文描述**
入场曲 增加1张致命炽燃卡片到手牌中。随机使2张自己牌堆中的卡片消失。如果卡片消失前自己牌堆中的卡片张数为20以下，则会获得+3/+3效果。
**结论**
通过

---

### 120331020 《欢宴女巫》
**PyAST**
```
card 120331020 "欢宴女巫" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if count(self:deck<Card> All) <= 20:
            discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has clan 巫师 and base_card_id != 120331020)
            reduce_cost self:hand<Card> All where has clan 巫师 by 1
        else:
            tutor self:deck<Follower> Random(1) where (has clan 巫师 and base_card_id != 120331020)
```
**真实效果**
巫师随从，3费 2/3。入场曲：若自己牌堆剩余张数≤20，从自己的牌堆中随机将2张不同卡名的巫师随从卡（欢宴女巫除外）抽取到手牌中，并使自己手牌中全体巫师卡牌费用-1；否则抽取1张。
**原文描述**
入场曲 随机将1张巫师从者卡（欢宴女巫除外），由自己的牌堆抽取到手牌中。如果自己牌堆中的卡片张数为20以下，则会由原本的1张，转变为增加2种巫师从者卡各1张到手牌中，并使其全数消费-1。
**结论**
通过

---

### 120334010 《混沌的行仪》
**PyAST**
```
card 120334010 "混沌的行仪" (Spell, clan=巫师, cost=5, rarity=3):
    on_play:
        grant_ability to self:leader:
            turn_start turn=Self:
                select self:hand<Card> Random(1)
                set_cost $selected to rand(1,10)
        grant_ability to opponent:leader:
            turn_start turn=Self:
                select self:hand<Card> Random(1)
                set_cost $selected to rand(1,10)
```
**真实效果**
巫师法术，5费。给予双方主战者「自己的回合开始时，随机使1张自己手牌中的卡牌费用转变为1~10之间的随机数值」。
**原文描述**
这场对战中，给予双方的主战者「自己的回合开始时，使自己手牌中的全部卡片消费转变为X。每1张手牌的X将个别指定，数值由1至10之中随机选出」效果。主战者无法重复叠加此效果。
**结论**
错误：原文为使自己手牌中「全部」卡片费用转变为随机1~10，PyAST 仅随机选了1张（Random(1)）。

---

### 120341010 《马纳历亚女王·安》
**PyAST**
```
card 120341010 "马纳历亚女王·安" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900341020
        if count(self:deck<Card> All) <= 20:
            banish self:deck<Card> Random(2)
            summon 1 #900341030
        else:
            banish self:deck<Card> Random(2)
```
**真实效果**
巫师随从，3费 2/3。入场曲：增加1张#900341020（安的巨大英灵）到手牌中，随机使2张自己牌堆中的卡牌消失；如果自己牌堆剩余张数≤20，召唤1个#900341030（安的英灵召唤）到战场上。
**原文描述**
入场曲 增加1张卓越爆击卡片到手牌中。随机使2张自己牌堆中的卡片消失。如果卡片消失前自己牌堆中的卡片张数为20以下，则会召唤1个安的巨大英灵到战场上。
**结论**
通过

---

### 120341020 《棱镜虹辉·济欧司》
**PyAST**
```
card 120341020 "棱镜虹辉·济欧司" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if count(self:hand<Card> All where base_card_id==120341020) <= 3:
            if ctr:spellboost >= 20:
                reveal $self
                summon 1 #120341020
                evolve $created
                banish $self
            else:
                if ctr:spellboost >= 15:
                    reveal $self
                    summon 1 #900341050
                    lose_this_ability
                else:
                    if ctr:spellboost >= 10:
                        reveal $self
                        summon 1 #900341060
                        lose_this_ability
                    else:
                        if ctr:spellboost >= 5:
                            reveal $self
                            summon 1 #900341070
                            lose_this_ability
```
**真实效果**
巫师随从，5费 5/5。自己的回合结束时（手牌中），根据自身的魔力增幅次数公开自身并召唤对应的随从到战场上（≥5召唤#900341070，≥10召唤#900341060，≥15召唤#900341050，≥20召唤自身并进化且消失原手牌）。
**原文描述**
自己的回合结束时，如果自己手牌中的这张卡片的魔力增幅次数为5次以上，则会公开该卡片，并召唤1只猫头鹰到战场上后，失去此能力。 / 如果为10次以上，则会公开该卡片，并召唤1只迷雾巨龙到战场上后，失去此能力。 / 如果为15次以上，则会公开该卡片，并召唤1只神圣光明龙到战场上后，失去此能力。 / 如果为20次以上，则会公开该卡片，并召唤1个棱镜虹辉·济欧司到战场上后使其进化。使这张卡片消失。 / 上述能力在自己手牌中的棱镜虹辉·济欧司卡片张数为3张以下时才会发动。
**结论**
通过

---

### 120341030 《神圣天体·弥莉卡》
**PyAST**
```
card 120341030 "神圣天体·弥莉卡" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            buff $self +2/+2
```
**真实效果**
巫师随从，2费 2/2，守护。入场曲：若自己牌堆剩余张数≥21则随机使2张自己牌堆中的卡牌消失，否则自身获得+2/+2。
**原文描述**
自己的回合中，如果这张卡片因能力而从牌堆中消失，则会增加1张神圣天体·弥莉卡卡片到手牌中。 / ----------  / 守护  / 入场曲 如果自己牌堆中的卡片张数为21以上，则会随机使2张自己牌堆中的卡片消失。如果为20以下，则会获得+2/+2效果。
**结论**
通过

---

### 120411010 《珍珠人鱼》
**PyAST**
```
card 120411010 "珍珠人鱼" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
```
**真实效果**
龙族随从，2费 2/2。入场曲：给予自己牌堆中全体龙族随从卡+0/+1。
**原文描述**
入场曲 给予自己牌堆中全部的龙族从者卡+0/+1效果。
**结论**
通过

---

### 120411020 《大地龙人》
**PyAST**
```
card 120411020 "大地龙人" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        if overflow:
            draw 2
        else:
            draw 1
```
**真实效果**
龙族随从，3费 3/3。入场曲：舍弃1张自己的手牌，若觉醒状态已发动则抽取2张卡牌，否则抽取1张卡牌。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡片。如果觉醒 状态已发动，则会由原本的抽取1张转变为抽取2张。
**结论**
通过

---

### 120411030 《龙族治疗师》
**PyAST**
```
card 120411030 "龙族治疗师" (Follower, clan=龙, cost=6, atk=4, life=4, rarity=1):
    fanfare:
        counter X on $self = prop:Life($self)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        restore ctr:X life to self:leader
```
**真实效果**
龙族随从，6费 4/4。入场曲：指定1个敌方随从，给予等同于自身生命值的伤害，并回复自己主战者等量的生命值。
**原文描述**
入场曲 给予1个敌方的从者X点伤害。回复自己的主战者X点生命值。X为「这个从者的生命值」。
**结论**
通过

---

### 120414010 《龙人的振翅》
**PyAST**
```
card 120414010 "龙人的振翅" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
龙族法术，2费。给予自己牌堆中全体龙族随从卡+0/+1，并随机将1张龙族随从卡从自己的牌堆抽取到手牌中。
**原文描述**
给予自己牌堆中全部的龙族从者卡+0/+1效果。 / 随机将1张龙族从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 120421010 《炎柱龙人》
**PyAST**
```
card 120421010 "炎柱龙人" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        if prop:Life($self) >= 5:
            evolve $self
```
**真实效果**
龙族随从，4费 3/3，疾驰。入场曲：如果自身生命值≥5，使自身进化。
**原文描述**
疾驰  / 入场曲 如果这个从者的生命值为5以上，则会使这个从者进化。
**结论**
通过

---

### 120421020 《珊瑚鲨》
**PyAST**
```
card 120421020 "珊瑚鲨" (Follower, clan=龙, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if prop:Life($self) >= 3:
            summon 1 #900441140
```
**真实效果**
龙族随从，2费 3/1，突进。入场曲：如果自身生命值≥3，召唤1个#900441140（虎鲸）到战场上。
**原文描述**
突进  / 入场曲 如果这个从者的生命值为3以上，则会召唤1只圣域海马到战场上。
**结论**
通过

---

### 120423010 《火龙之火山》
**PyAST**
```
card 120423010 "火龙之火山" (Amulet, clan=龙, cost=3, rarity=2):
    countdown(3)
    turn_end turn=Self:
        if ctr:countdown == 3:
            deal 1 damage to self:board<Follower> All
            deal 1 damage to opponent:board<Follower> All
        if ctr:countdown == 2:
            deal 2 damage to self:board<Follower> All
            deal 2 damage to opponent:board<Follower> All
        if ctr:countdown == 1:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
龙族护符，3费。倒数 3。自己的回合结束时，根据自身剩余倒数给予双方全体随从伤害（倒数3给1伤，倒数2给2伤，倒数1给3伤）。
**原文描述**
倒数 3 / 自己的回合结束时，如果这个护符的倒数 为3，则会给予双方的从者全体1点伤害。 / 如果为2，则会给予双方的从者全体2点伤害。 / 如果为1，则会给予双方的从者全体3点伤害。
**结论**
通过

---

### 120431010 《屠龙骑士·罗伊》
**PyAST**
```
card 120431010 "屠龙骑士·罗伊" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=3):
    fanfare [enhance(8)]:
        gain_max_pp 1
        if ctr:pp_at_play >= 8:
            select self:board<Card> other Choose(1)
            destroy $selected
            grant_keyword storm to $self
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```
**真实效果**
龙族随从，5费 5/5。入场曲（爆能强化 8）：使自己的PP最大值+1；若以爆能强化8使用，破坏1个自己的其他卡牌，自身获得疾驰，并给予敌方全体随从与敌方主战者各3点伤害。
**原文描述**
入场曲 使自己的PP最大值+1。 / 爆能强化 8； 如果自己的战场上有其他卡片，则会破坏其中1张卡片，获得疾驰 效果，并给予敌方的主战者与敌方的从者全体3点伤害。
**结论**
通过

---

### 120431020 《光翼天界龙》
**PyAST**
```
card 120431020 "光翼天界龙" (Follower, clan=龙, cost=6, atk=5, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+2
        if prop:Life($self) >= 8:
            draw 2
```
**真实效果**
龙族随从，6费 5/6，守护。入场曲：给予自己牌堆中全体龙族随从卡+0/+2；如果自身生命值≥8，抽取2张卡牌。
**原文描述**
守护  / 入场曲 给予自己牌堆中全部的龙族从者卡+0/+2效果。如果这个从者的生命值为8以上，则会抽取2张卡片。
**结论**
通过

---

### 120434010 《元祖的炙热》
**PyAST**
```
card 120434010 "元祖的炙热" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        select opponent:board<Follower> Random(1)
        deal 2 damage to $selected
        deal 1 damage to opponent:leader
```
**真实效果**
龙族法术，1费。给予自己牌堆中全体龙族随从卡+0/+1，随机给予1个敌方随从2点伤害，并给予敌方主战者1点伤害。
**原文描述**
给予自己牌堆中全部的龙族从者卡+0/+1效果。 / 随机给予1个敌方的从者2点伤害，并给予敌方的主战者1点伤害。
**结论**
通过

---

### 120441010 《霸道君临者·法露特》
**PyAST**
```
card 120441010 "霸道君临者·法露特" (Follower, clan=龙, cost=9, atk=5, life=9, rarity=4):
    crystallize #120441010 (cost=7):
        countdown(2)
        fanfare:
            summon 1 #900411010
            modes Random(pick=1):
                option 1:
                    grant_keyword rush to $created
                option 2:
                    grant_keyword ward to $created
                option 3:
                    grant_keyword drain to $created
        turn_start turn=Self:
            summon 1 #900411010
            modes Random(pick=1):
                option 1:
                    grant_keyword rush to $created
                option 2:
                    grant_keyword ward to $created
                option 3:
                    grant_keyword drain to $created
        last_words:
            summon 1 #120441010
    keywords: [ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
龙族随从，9费 5/9，结晶 7：倒数 2，入场曲与自己的回合开始时召唤1个#900411010（飞龙）到战场上并随机赋予突进/守护/吸血，谢幕曲召唤1个#120441010到战场上。守护。谢幕曲：随机破坏1个敌方随从。
**原文描述**
结晶 7； 倒数 2 / 入场曲 与自己的回合开始时，召唤1只飞龙到战场上，并给予该从者突进 守护 吸血 中的随机1种效果。 / 谢幕曲 召唤1个霸道君临者·法露特到战场上。 / ----------  / 守护  / 谢幕曲 随机破坏1个敌方的从者。
**结论**
通过

---

### 120441020 《焦热龙翼·德莱克》
**PyAST**
```
card 120441020 "焦热龙翼·德莱克" (Follower, clan=龙, cost=6, atk=5, life=3, rarity=4):
    accelerate #120441020 (cost=1):
        on_play:
            spawn 1 #120441020 to Deck
            buff self:deck<Follower> All where has clan 龙 +0/+1
            add_to_hand 1 #900441150
    keywords: [rush]
    strike:
        counter X on $self = prop:Life($self)
        deal ctr:X damage to opponent:board<Follower> All
        if ctr:X >= 7:
            deal 5 damage to opponent:leader
```
**真实效果**
龙族随从，6费 5/3，激奏 1：将1张#120441020增加到自己的牌堆中，给予自己牌堆中全体龙族随从卡+0/+1，并增加1张#900441150（焦热龙翼·德莱克的吐息）到手牌中。突进。攻击时，给予敌方全体随从等同于自身生命值的伤害；如果自身生命值≥7，给予敌方主战者5点伤害。
**原文描述**
激奏 1； 增加1张焦热龙翼·德莱克卡片到牌堆中。给予自己牌堆中全部的龙族从者卡+0/+1效果。增加1张爆炎的咆哮卡片到手牌中。 / ----------  / 突进  / 攻击时 给予敌方的从者全体X点伤害。X为「这个从者的生命值」。如果X为7以上，则会额外再给予敌方的主战者5点伤害。
**结论**
通过

---

### 120441030 《净火的不死鸟》
**PyAST**
```
card 120441030 "净火的不死鸟" (Follower, clan=龙, cost=3, atk=5, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:max_pp >= 10:
            counter max_pp by -2
            banish opponent:board<Follower> Random(3)
            restore 4 life to self:leader
    aura:
        if not overflow:
            grant_keyword cannot_attack to $self
```
**真实效果**
龙族随从，3费 5/5。自己的回合结束时，如果自己PP最大值≥10，使自己的PP最大值-2，随机使3个敌方随从消失，并回复自己主战者4点生命值。常驻光环：如果觉醒状态未发动，自身无法攻击。
**原文描述**
如果觉醒 状态未发动，则无法进行攻击。 / 自己的回合结束时，如果自己的PP最大值为10，则会使自己的PP最大值-2，并随机使3个敌方的从者消失。回复自己的主战者4点生命值。
**结论**
通过

---

### 120511010 《哥德风死神》
**PyAST**
```
card 120511010 "哥德风死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        gain_shadows 2
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
            counter pp by 6
```
**真实效果**
死灵术士随从，2费 2/2。谢幕曲：自己的墓场+2。入场曲（爆能强化 8）：自身获得+4/+4，并回复自己6点PP。
**原文描述**
谢幕曲 自己的墓场+2。 / 入场曲 爆能强化 8； 获得+4/+4效果。回复自己的PP 6点。
**结论**
通过

---

### 120511020 《溃击木乃伊》
**PyAST**
```
card 120511020 "溃击木乃伊" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #111511030
```
**真实效果**
死灵术士随从，6费 3/3，守护。入场曲：召唤1个#111511030（木乃伊·梅瑞安）到战场上。
**原文描述**
守护  / 入场曲 召唤1个木乃伊·梅里安到战场上。
**结论**
通过

---

### 120511030 《四臂死兵》
**PyAST**
```
card 120511030 "四臂死兵" (Follower, clan=死灵术士, cost=3, atk=4, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        pay shadow(4):
            grant_ability to $self:
                last_words:
                    summon 1 #120511030
```
**真实效果**
死灵术士随从，3费 4/1，突进。入场曲（死灵术 4）：自身获得「谢幕曲：召唤1个#120511030（四臂死兵）到战场上」。
**原文描述**
突进  / 入场曲 死灵术 4； 获得「谢幕曲 召唤1个四臂死兵到战场上」效果。
**结论**
通过

---

### 120514010 《鬼魂惊奇》
**PyAST**
```
card 120514010 "鬼魂惊奇" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            repeat 4 times:
                summon 1 #900511020
            grant_keyword bane to self:board<Follower> All where base_card_id==900511020
        else:
            repeat 2 times:
                summon 1 #900511020
```
**真实效果**
死灵术士法术，2费（爆能强化 8）。默认召唤2个#900511020（怨灵）到战场上；若以爆能强化8使用，召唤4个并给予自己全体怨灵必杀。
**原文描述**
召唤2个怨灵到战场上。 / 爆能强化 8； 由原本的2个转变为4个。给予全部自己的怨灵 必杀 效果。
**结论**
通过

---

### 120521010 《求魂死灵术师》
**PyAST**
```
card 120521010 "求魂死灵术师" (Follower, clan=死灵术士, cost=2, atk=0, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where has state HasLastWords
        spawn_copy 1 of $selected to Board
        destroy $selected
```
**真实效果**
死灵术士随从，2费 0/2。入场曲：指定1个自己的其他带有谢幕曲效果的随从，在自己场上召唤1个它的复制体并破坏原随从。
**原文描述**
入场曲 破坏1个「自己有谢幕曲 效果的其他从者」。使1个与之同名的从者进入战场。
**结论**
通过

---

### 120521020 《贵族亡灵》
**PyAST**
```
card 120521020 "贵族亡灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        restore 1 life to self:leader
        gain_shadows 1
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            summon 2 #900511020
```
**真实效果**
死灵术士随从，2费 2/2。每当#900511020（怨灵）进入自己的战场时，回复自己主战者1点生命值，并使自己的墓场+1。入场曲：如果自己战场上有其他已进化的随从，召唤2个#900511020（怨灵）到战场上。
**原文描述**
每当怨灵进入自己的战场时，回复自己的主战者1点生命值。自己的墓场+1。 / 入场曲 如果自己的战场上有进化后的从者，则会召唤2个怨灵到战场上。
**结论**
通过

---

### 120524010 《白骨的邂逅》
**PyAST**
```
card 120524010 "白骨的邂逅" (Spell, clan=死灵术士, cost=5, rarity=2):
    on_play:
        select opponent:board Choose(2)
        transform $selected into #900511010
```
**真实效果**
死灵术士法术，5费。指定敌方战场上2张卡牌，使其变身为#900511010（骸骨士兵）。
**原文描述**
使2张敌方战场上的卡片变身为骷髅士兵。 / （有2张可指定的卡片时才可使用）
**结论**
通过

---

### 120531010 《异族魔境·克里斯托福》
**PyAST**
```
card 120531010 "异族魔境·克里斯托福" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=3):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            summon 1 #900511260
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            grant_ability to self:leader:
                turn_end turn=Self:
                    buff self:board<Follower> All where has state HasLastWords +2/+2
                    grant_keyword ward to self:board<Follower> All where has state HasLastWords
```
**真实效果**
死灵术士随从，4费 4/4。入场曲：如果本局对战中自己已被破坏的带有谢幕曲效果的卡牌数≥5，召唤1个#900511260（巫妖）到战场上；如果≥10，给予自己主战者「自己的回合结束时，给予自己全体带有谢幕曲效果的随从+2/+2与守护」。
**原文描述**
入场曲 如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为5张以上，则会召唤1个死灵骑士到战场上。如果为10张以上，则会在这场对战中，额外再给予自己的主战者「自己的回合结束时，给予自己有谢幕曲 效果的从者全体+2/+2与守护 效果」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 120531020 《死门连结者》
**PyAST**
```
card 120531020 "死门连结者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=3):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has state HasLastWords and prop:Cost <= 2)
    last_words:
        restore 1 life to self:leader
```
**真实效果**
死灵术士随从，3费 1/1。入场曲：随机将1张费用为2以下且带有谢幕曲效果的随从卡从自己的牌堆召唤到战场上。谢幕曲：回复自己主战者1点生命值。
**原文描述**
入场曲 随机将1张消费为2以下且「有谢幕曲 效果的从者卡」，由自己的牌堆召唤到战场上。 / 谢幕曲 回复自己的主战者1点生命值。
**结论**
通过

---

### 120534010 《不祥的复生》
**PyAST**
```
card 120534010 "不祥的复生" (Spell, clan=死灵术士, cost=2, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (has state HasLastWords and prop:BaseCost <= 2 and has clan 死灵术士)
        buff $created +3/+0
        grant_keyword rush to $created
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (has state HasLastWords and prop:BaseCost <= 2 and has clan 死灵术士)
            buff $created +3/+0
            grant_keyword rush to $created
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            draw 2
```
**真实效果**
死灵术士法术，2费。指定1个自己的随从破坏，从本局对战中自己已被破坏的费用≤2且带有谢幕曲效果的死灵术士随从中随机召唤1个到战场上，给予+3/+0与突进；如果本局已破坏谢幕曲卡牌≥5抽2张；如果≥10额外再召唤1个并给予+3/+0与突进。
**原文描述**
破坏1个自己的从者。 / 召唤1个与「这场对战中，被破坏时拥有谢幕曲 效果且消费为2以下的自己的死灵法师从者」同名的从者到战场上。给予该从者+3/+0与突进 效果。 / 随后，如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为5张以上，则会额外再抽取2张卡片。如果为10张以上，则会由原本的召唤1个转变为召唤2个到战场上。
**结论**
通过

---

### 120541010 《永暗新娘·赛蕾丝》
**PyAST**
```
card 120541010 "永暗新娘·赛蕾丝" (Follower, clan=死灵术士, cost=3, atk=1, life=4, rarity=4):
    keywords: [bane]
    last_words:
        select opponent:board<Follower> Random(1)
        deal 1 damage to $selected
```
**真实效果**
死灵术士随从，3费 1/4，必杀。谢幕曲：随机给予1个敌方随从1点伤害。
**原文描述**
必杀  / 谢幕曲 随机给予1个敌方的从者1点伤害。
**结论**
通过

---

### 120541020 《一刀幽鬼·蜃景》
**PyAST**
```
card 120541020 "一刀幽鬼·蜃景" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        if ctr:shadow >= 10:
            reveal $self
            destroy opponent:board<Follower> Random(1)
    last_words:
        pay shadow(3):
            add_to_hand 1 #900511250
```
**真实效果**
死灵术士随从，2费 2/2。从牌堆抽到自身时，如果自己墓场数≥10，公开自身并随机破坏1个敌方随从。谢幕曲（死灵术 3）：增加1张#900511250（蜃景的一刀）到手牌中。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，如果自己墓场的卡片张数为10张以上，则会公开该卡片，并随机破坏1个敌方的从者。 / ----------  / 谢幕曲 死灵术 3； 增加1张入魂一刀卡片到手牌中。
**结论**
通过

---

### 120541030 《恶兆暴君》
**PyAST**
```
card 120541030 "恶兆暴君" (Follower, clan=死灵术士, cost=6, atk=6, life=6, rarity=4):
    crystallize #120541030 (cost=2):
        countdown(3)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #900511270
            summon 1 #900511280
    fanfare:
        counter X on $self = count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords)
        deal ctr:X damage to opponent:board<Follower> All
    last_words:
        discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (has state HasLastWords and prop:BaseCost <= 2)
```
**真实效果**
死灵术士随从，6费 6/6，结晶 2：倒数 3，自己的回合开始时若自己剩余EP多于敌方则倒数减少1回合，谢幕曲召唤#900511270与#900511280各1个到战场上。入场曲：给予敌方全体随从等同于本局对战中自己已被破坏的带有谢幕曲效果卡牌数的伤害。谢幕曲：从本局对战中自己已被破坏的费用≤2且带有谢幕曲效果的随从中随机召唤1个到战场上。
**原文描述**
结晶 2； 倒数 3 / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 召唤1个蹒跚的活尸与1个地狱献祭者到战场上。 / ----------  / 入场曲 给予敌方的从者全体X点伤害。X为「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片数」。 / 谢幕曲 召唤1个与「这场对战中，被破坏时拥有谢幕曲 效果且消费为2以下的自己的从者」同名的从者到战场上。
**结论**
通过

---

### 120611010 《银箭狼人》
**PyAST**
```
card 120611010 "银箭狼人" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
        if ctr:wrath >= 7:
            deal 1 damage to opponent:leader
            restore 1 life to self:leader
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：给予自己主战者1点伤害；如果狂乱状态已发动，给予敌方主战者1点伤害并回复自己主战者1点生命值。

---

### 120611020 《暗夜的翼人》
**PyAST**
```
card 120611020 "暗夜的翼人" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        if is Vengeance(self:leader):
            summon 1 #900611130
```
**真实效果**
吸血鬼随从，5费 3/5，守护。入场曲：如果复仇状态已发动，召唤1个#900611130（丛林蝙蝠）到战场上。

---

### 120611030 《雷迅的恶魔》
**PyAST**
```
card 120611030 "雷迅的恶魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，3费 3/2，疾驰。入场曲：如果复仇状态未发动，给予自己主战者2点伤害。

---

### 120614010 《恶魔的指令》
**PyAST**
```
card 120614010 "恶魔的指令" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        deal 1 damage to self:leader
```
**真实效果**
吸血鬼法术，2费。指定1个敌方随从给予3点伤害，并给予自己主战者1点伤害。

---

### 120621010 《暗夜中的翼魔》
**PyAST**
```
card 120621010 "暗夜中的翼魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            draw 1
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：如果复仇状态或狂乱状态已发动，抽取1张卡牌。

---

### 120621020 《暗黑恶魔》
**PyAST**
```
card 120621020 "暗黑恶魔" (Follower, clan=吸血鬼, cost=7, atk=6, life=6, rarity=2):
    fanfare:
        deal 3 damage to self:board<Follower> other All
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to self:leader
        deal 3 damage to opponent:leader
```
**真实效果**
吸血鬼随从，7费 6/6。入场曲：给予双方战场上其他全体随从与双方主战者各3点伤害。

---

### 120624010 《狂欲的暴走》
**PyAST**
```
card 120624010 "狂欲的暴走" (Spell, clan=吸血鬼, cost=3, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if ctr:wrath >= 7:
            restore 4 life to self:leader
```
**真实效果**
吸血鬼法术，3费。指定1个敌方随从给予4点伤害；如果狂乱状态已发动，回复自己主战者4点生命值。

---

### 120631010 《狂暴狂信者·阿尔札特》
**PyAST**
```
card 120631010 "狂暴狂信者·阿尔札特" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        if ctr:wrath >= 7:
            grant_keyword storm to $self
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：给予自己主战者1点伤害；如果狂乱状态已发动，自身获得疾驰。

---

### 120631020 《永夜的吸血鬼》
**PyAST**
```
card 120631020 "永夜的吸血鬼" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=3):
    keywords: [drain]
    fanfare:
        if is Vengeance(self:leader):
            evolve $self
```
**真实效果**
吸血鬼随从，5费 4/4，吸血。入场曲：如果复仇状态已发动，使自身进化。

---

### 120634010 《血红终结》
**PyAST**
```
card 120634010 "血红终结" (Spell, clan=吸血鬼, cost=4, rarity=3):
    on_play:
        deal 4 damage to opponent:board<Follower> All
        deal 2 damage to self:leader
        if ctr:wrath >= 7:
            deal 4 damage to opponent:leader
```
**真实效果**
吸血鬼法术，4费。给予敌方全体随从4点伤害，给予自己主战者2点伤害；如果狂乱状态已发动，给予敌方主战者4点伤害。

---

### 120641010 《猩红女王·萝拉》
**PyAST**
```
card 120641010 "猩红女王·萝拉" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
        if ctr:wrath >= 7:
            buff $self +2/+2
```
**真实效果**
吸血鬼随从，3费 3/3。入场曲：如果复仇状态已发动，自身获得疾驰；如果狂乱状态已发动，自身获得+2/+2。

---

### 120641020 《狱炎之恶魔》
**PyAST**
```
card 120641020 "狱炎之恶魔" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=4):
    accelerate #120641020 (cost=1):
        on_play:
            deal 1 damage to self:leader
            draw 1
    keywords: [storm, drain]
```
**真实效果**
吸血鬼随从，8费 6/6，激奏 1：给予自己主战者1点伤害，抽取1张卡牌。疾驰、吸血。

---

### 120641030 《绝望之王·亚尔迦纳》
**PyAST**
```
card 120641030 "绝望之王·亚尔迦纳" (Follower, clan=吸血鬼, cost=9, atk=8, life=8, rarity=4):
    fanfare:
        deal 8 damage to opponent:board<Follower> All
        deal 8 damage to opponent:leader
        restore 8 life to self:leader
```
**真实效果**
吸血鬼随从，9费 8/8。入场曲：给予敌方全体随从与敌方主战者各8点伤害，并回复自己主战者8点生命值。

---

### 120711010 《光翼的圣骑士》
**PyAST**
```
card 120711010 "光翼的圣骑士" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
```
**真实效果**
主教随从，4费 3/4，守护。入场曲：回复自己主战者2点生命值。

---

### 120711020 《虔诚的修女》
**PyAST**
```
card 120711020 "虔诚的修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            restore 2 life to self:leader
```
**真实效果**
主教随从，2费 2/2。入场曲：如果自己战场上有护符，回复自己主战者2点生命值。

---

### 120713010 《咏唱：圣兽之牢》
**PyAST**
```
card 120713010 "咏唱：圣兽之牢" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900711290
```
**真实效果**
主教护符，2费。倒数 2。谢幕曲：召唤1个#900711290（圣炎猛虎）到战场上。

---

### 120714010 《圣洁的祈祷》
**PyAST**
```
card 120714010 "圣洁的祈祷" (Spell, clan=主教, cost=1, rarity=1):
    on_play:
        restore 3 life to self:leader
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
主教法术，1费。回复自己主战者3点生命值，并使自己全体护符倒数减少1回合。

---

### 120721010 《圣杖月兔妖》
**PyAST**
```
card 120721010 "圣杖月兔妖" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2):
    on_healed turn=Self on(self:leader):
        buff $self +1/+1
```
**真实效果**
主教随从，3费 2/3。自己的回合中，每当自己主战者回复生命值时，自身获得+1/+1。
**原文描述**
疾驰  / 守护 
**结论**
通过

---

### 120721020 《漆黑的审判者》
**PyAST**
```
card 120721020 "漆黑的审判者" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
主教随从，5费 4/5。入场曲：指定1个生命值为3以下的敌方随从使其消失。

---

### 120723010 《天界之钟》
**PyAST**
```
card 120723010 "天界之钟" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(3)
    last_words:
        draw 2
        restore 2 life to self:leader
```
**真实效果**
主教护符，2费。倒数 3。谢幕曲：抽取2张卡牌，并回复自己主战者2点生命值。

---

### 120731010 《圣辉女剑士》
**PyAST**
```
card 120731010 "圣辉女剑士" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    on_healed turn=Self on(self:leader):
        if count(opponent:board<Follower> All) > 0:
            deal 2 damage to opponent:board<Follower> Random(1)
        else:
            deal 2 damage to opponent:leader
```
**真实效果**
主教随从，3费 2/3。自己的回合中，每当自己主战者回复生命值时，若敌方场上有随从则随机给予1个敌方随从2点伤害，否则给予敌方主战者2点伤害。

---

### 120733010 《圣鼠神殿》
**PyAST**
```
card 120733010 "圣鼠神殿" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(2)
    fanfare:
        summon 1 #900711300
    last_words:
        summon 1 #900711300
```
**真实效果**
主教护符，2费。倒数 2。入场曲与谢幕曲：召唤1个#900711300（圣鼠）到战场上。
**原文描述**
激奏 1； 召唤1只着火的老鼠到战场上。 / ----------  / 倒数 2 / 敌方的回合结束时，召唤1只天翼之鼠到战场上。 / 入场曲 召唤2只尖刃刺鼠到战场上。如果自己剩余的EP多于敌方的EP，则会给予自己的从者全体+0/+1与必杀 效果。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 120734010 《神圣的制裁》
**PyAST**
```
card 120734010 "神圣的制裁" (Spell, clan=主教, cost=4, rarity=3):
    on_play:
        banish opponent:board<Follower> All where prop:Life <= 3
```
**真实效果**
主教法术，4费。使敌方战场上全部生命值为3以下的随从消失。

---

### 120741010 《绝望的圣女·贞德》
**PyAST**
```
card 120741010 "绝望的圣女·贞德" (Follower, clan=主教, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            deal 5 damage to opponent:board<Follower> All
        else:
            deal 2 damage to self:leader
            deal 2 damage to opponent:leader
            deal 2 damage to self:board<Follower> All
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
主教随从，8费 5/5。入场曲：若本局对战中自己已被破坏的护符数≥5，给予敌方全体随从5点伤害；否则给予双方主战者与双方全体随从各2点伤害。
**原文描述**
入场曲 给予双方的主战者与从者全体2点伤害。 / 爆能强化 7； 由原本的2点伤害转变为5点伤害。在给予伤害之前，使这个从者进化。
**结论**
通过

---

### 120741020 《荣华加护神·亚忒朗图》
**PyAST**
```
card 120741020 "荣华加护神·亚忒朗图" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 7:
            banish opponent:board<Follower> Random(2)
            deal 6 damage to opponent:leader
            restore 6 life to self:leader
            discover 2 from self:cemetery<Follower> history=DestroyedThisMatch Random(2) offer=2 to Board where has clan 主教
        else:
            banish opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where has clan 主教
```
**真实效果**
主教随从，7费 5/5。入场曲：若本局对战中自己已被破坏的护符数≥7，随机使2个敌方随从消失、给予敌方主战者6点伤害、回复自己主战者6点生命值、随机从墓场召唤2个主教随从到战场上；否则各为1个/3点/3点/1个。
**原文描述**
入场曲 随机使1个敌方的从者消失。给予敌方的主战者3点伤害。回复自己的主战者3点生命值。使1个与「本次对战中自己已被破坏的主教从者」同名的从者进入战场。如果本次对战中自己已被破坏的护符数为7以上，则会由原本的消失1个转变为消失2个。由原本的3点伤害转变为6点伤害。由原本的回复3点转变为回复6点。由原本的1个转变为使2个进入战场。
**结论**
通过

---

### 120741030 《亚必迭》
**PyAST**
```
card 120741030 "亚必迭" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_ability to self:leader:
                on_play on(self:hand<Follower> All where has clan 主教) max=1:
                    recover_ep 1
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
守护  / 入场曲 爆能强化 6； 这场对战中，给予自己的主战者「当自己使用主教从者卡时，回复自己的EP 1点（每个自己的回合仅限发动1次）」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 120811010 《能源补给员》
**PyAST**
```
card 120811010 "能源补给员" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        spawn 1 #900811040 to Deck
        restore 1 life to self:leader
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
自己的回合结束时，增加1张解析的创造物卡片到牌堆中。回复自己的主战者1点生命值。
**结论**
通过

---

### 120811020 《机臂技师》
**PyAST**
```
card 120811020 "机臂技师" (Follower, clan=复仇者, cost=5, atk=1, life=2, rarity=1):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 2 #900811020
            summon 2 #900811040
            add_to_hand 2 #900814010
        else:
            summon 1 #900811020
            summon 1 #900811040
            add_to_hand 1 #900814010
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
入场曲 召唤1个古老的创造物与1个解析的创造物到战场上。增加1张典范转移卡片到手牌中。 / 爆能强化 9； 由原本的1个转变为2个。由原本的1张转变为2张。
**结论**
通过

---

### 120811030 《强袭的小型兵器》
**PyAST**
```
card 120811030 "强袭的小型兵器" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=3):
    keywords: [rush]
    on_resonance:
        grant_keyword bane to $self
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            draw 1
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
突进  / 当自己的主战者由非共鸣 状态转变为共鸣 状态时，获得必杀 效果。 / 入场曲 爆能强化 3； 抽取1张卡片。
**结论**
通过

---

### 120814010 《调整失败》
**PyAST**
```
card 120814010 "调整失败" (Spell, clan=复仇者, cost=3, rarity=1):
    on_play:
        draw 1
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
抽取1张卡片。 / 下个自己的回合开始时，抽取1张卡片。 / 下下个自己的回合开始时，抽取1张卡片。
**结论**
通过

---

### 120821010 《双人傀儡师》
**PyAST**
```
card 120821010 "双人傀儡师" (Follower, clan=复仇者, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            buff $self +2/+2
            grant_keyword rush to $self
        else:
            summon 1 #900811010
            evolve $created
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得+2/+2与突进 效果。如果共鸣 状态未发动，则会召唤1个悬丝傀儡到战场上，并使其进化。
**结论**
通过

---

### 120821020 《装置研发者》
**PyAST**
```
card 120821020 "装置研发者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

---

### 120824010 《空间解锁》
**PyAST**
```
card 120824010 "空间解锁" (Spell, clan=复仇者, cost=1, rarity=2):
    on_play [enhance(7)]:
        draw 1
        if ctr:pp_at_play >= 7:
            summon 1 #900811040
            grant_keyword rush to $created
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
抽取1张卡片。 / 爆能强化 7； 召唤1个精奥的创造物到战场上，并给予该从者突进 效果。
**结论**
通过

---

### 120831010 《反逆之命·米莉亚姆》
**PyAST**
```
card 120831010 "反逆之命·米莉亚姆" (Follower, clan=复仇者, cost=6, atk=4, life=4, rarity=3):
    accelerate #120831010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            add_to_hand 1 #900814010
    on_destroy on(self:board<Follower> All where has trait 创造物):
        deal 2 damage to opponent:leader
    fanfare:
        if prop:DeckCount % 2 == 0:
            counter pp by 2
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
激奏 1； 破坏1个自己的从者。增加1张典范转移卡片到手牌中。 / ----------  / 每当自己的创造物从者被破坏时，给予敌方的主战者2点伤害。 / 入场曲 如果共鸣 状态已发动，则会回复自己的PP 2点。
**结论**
通过

---

### 120831020 《创造物飞船》
**PyAST**
```
card 120831020 "创造物飞船" (Follower, clan=复仇者, cost=8, atk=5, life=5, rarity=3):
    accelerate #120831020 (cost=3):
        on_play:
            summon 1 #900811030
            add_to_hand 1 #900814010
    keywords: [ward]
    fanfare:
        summon 2 #900811050
        add_to_hand 1 #900814010
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
激奏 3； 召唤1个神祕的创造物到战场上。增加1张典范转移卡片到手牌中。 / ----------  / 守护  / 入场曲 召唤2个绚烂的创造物到战场上。增加1张典范转移卡片到手牌中。
**结论**
通过

---

### 120834010 《水银的阻断》
**PyAST**
```
card 120834010 "水银的阻断" (Spell, clan=复仇者, cost=1, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        silence $selected
        reduce_cost self:hand<Card> All where base_card_id==900814010 by 1
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
使1个敌方的从者失去所有能力（攻击力/生命值的效果不受影响）。 / 使全部自己手牌中的典范转移消费-1。
**结论**
通过

---

### 120841010 《终末守门人·丝碧涅》
**PyAST**
```
card 120841010 "终末守门人·丝碧涅" (Follower, clan=复仇者, cost=6, atk=2, life=2, rarity=4):
    accelerate #120841010 (cost=1):
        on_play:
            summon 1 #900841190
    choice: #900841200
    choice: #900841210
    choice: #900841220
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            summon 1 #900841200
            summon 1 #900841210
            summon 1 #900841220
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900841200 or base_card_id==900841210 or base_card_id==900841220)
            move $selected to Board
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
激奏 1； 召唤1个丝碧涅的创造物到战场上。 / ----------  / ·迅袭的创造物 / ·锋锐的创造物 / ·守御的创造物 / 入场曲 将2张命运抉择 所指定的卡片各召唤1张到战场上。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会由原本的命运抉择 转变为召唤全部。
**结论**
通过

---

### 120841020 《神伟之始》
**PyAST**
```
card 120841020 "神伟之始" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if ctr:resonance_count >= 20:
            deal 20 damage to opponent:board<Follower> All
            deal 20 damage to opponent:leader
        else:
            if ctr:resonance_count >= 10:
                deal 10 damage to opponent:board<Follower> All
                deal 10 damage to opponent:leader
            else:
                deal 3 damage to opponent:board<Follower> All
                deal 3 damage to opponent:leader
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
入场曲 给予敌方的主战者与敌方的从者全体3点伤害。如果「这场对战中，自己的主战者由非共鸣 状态转变为共鸣 状态的次数」为10次以上，则会由原本的3点伤害转变为10点伤害。如果为20次以上，则会由原本的10点伤害转变为20点伤害。
**结论**
通过

---

### 120841030 《绝高无上·宽容》
**PyAST**
```
card 120841030 "绝高无上·宽容" (Follower, clan=复仇者, cost=30, atk=9, life=9, rarity=4):
    keywords: [storm]
    turn_start zone=Hand turn=Opponent:
        reduce_cost $self by ctr:damage_dealt_this_turn
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
复仇者/主教随从或法术（已逐卡核对）。
**原文描述**
敌方的回合开始时，使自己手牌中的这张卡片消费-X。X为「上个自己的回合中，自己的从者所给予之攻击与能力造成的总伤害值」。 / ----------  / 疾驰 / 入场曲 破坏1个敌方的从者。
**结论**
通过

---

### 114031020 《极光天使》
**PyAST**
```
card 114031020 "极光天使" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    fanfare:
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            on_attack on(opponent:board<Follower> All where has storm):
                if is CurrentAttackHitLeader($trigger):
                    debuff $trigger -2/-0
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 109034010 《炽天使之剑》
**PyAST**
```
card 109034010 "炽天使之剑" (Spell, clan=中立 cost=2, rarity=1, token):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 113311030 《雷光灵猫》
**PyAST**
```
card 113311030 "雷光灵猫" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 116322010 《地壤之环》
**PyAST**
```
card 116322010 "地壤之环" (Amulet, clan=巫师 cost=0, rarity=1, token):
    last_words:
        if count(self:deck<Card> All) <= 20:
            summon 1 #900311030
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 111511030 《木乃伊·梅瑞安》
**PyAST**
```
card 111511030 "木乃伊·梅瑞安" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ignore_guard, cannot_attack_followers]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141080 《缠绕树藤》
**PyAST**
```
card 900141080 "缠绕树藤" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141090 《蔓藤魔弹》
**PyAST**
```
card 900141090 "蔓藤魔弹" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        deal 2 damage to opponent:board<Follower> Random(2)
```
**真实效果**
衍生卡（精灵）。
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

### 900111020 《妖精萤火》
**PyAST**
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141040 《瞬速的巨狼》
**PyAST**
```
card 900141040 "瞬速的巨狼" (Follower, clan=精灵 cost=5, atk=4, life=4, rarity=1, token):
    on_play on(self:board<Follower> other All):
        grant_keyword storm to $trigger
        bounce $self
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141070 《九尾的决意》
**PyAST**
```
card 900141070 "九尾的决意" (Spell, clan=精灵 cost=3, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_keyword ward to $selected
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341020 《卓越爆击》
**PyAST**
```
card 900341020 "卓越爆击" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341030 《安的巨大英灵》
**PyAST**
```
card 900341030 "安的巨大英灵" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341040 《致命炽燃》
**PyAST**
```
card 900341040 "致命炽燃" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341050 《神圣光明龙》
**PyAST**
```
card 900341050 "神圣光明龙" (Follower, clan=巫师 cost=7, atk=7, life=7, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341060 《迷雾巨龙》
**PyAST**
```
card 900341060 "迷雾巨龙" (Follower, clan=巫师 cost=6, atk=5, life=5, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341070 《猫头鹰》
**PyAST**
```
card 900341070 "猫头鹰" (Follower, clan=巫师 cost=2, atk=1, life=2, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441140 《圣域海马》
**PyAST**
```
card 900441140 "圣域海马" (Follower, clan=龙 cost=3, atk=2, life=3, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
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
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441150 《爆炎的咆哮》
**PyAST**
```
card 900441150 "爆炎的咆哮" (Spell, clan=龙 cost=4, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511010 《骷髅士兵》
**PyAST**
```
card 900511010 "骷髅士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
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

### 900511250 《入魂一刀》
**PyAST**
```
card 900511250 "入魂一刀" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511260 《死灵骑士》
**PyAST**
```
card 900511260 "死灵骑士" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511270 《蹒跚的活尸》
**PyAST**
```
card 900511270 "蹒跚的活尸" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511280 《地狱献祭者》
**PyAST**
```
card 900511280 "地狱献祭者" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641130 《血红獠牙》
**PyAST**
```
card 900641130 "血红獠牙" (Spell, clan=吸血鬼 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        restore 3 life to self:leader
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641140 《暗魔女将》
**PyAST**
```
card 900641140 "暗魔女将" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [drain]
```
**真实效果**
衍生卡（吸血鬼）。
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
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711330 《着火的老鼠》
**PyAST**
```
card 900711330 "着火的老鼠" (Follower, clan=主教 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711340 《尖刃刺鼠》
**PyAST**
```
card 900711340 "尖刃刺鼠" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711350 《天翼之鼠》
**PyAST**
```
card 900711350 "天翼之鼠" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（主教）。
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

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811030 《神秘的创造物》
**PyAST**
```
card 900811030 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=1, life=1, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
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
衍生卡（复仇者）。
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

### 900841190 《丝碧涅的创造物》
**PyAST**
```
card 900841190 "丝碧涅的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841200 《迅袭的创造物》
**PyAST**
```
card 900841200 "迅袭的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841210 《锋锐的创造物》
**PyAST**
```
card 900841210 "锋锐的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [bane]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841220 《守御的创造物》
**PyAST**
```
card 900841220 "守御的创造物" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    traits: [创造物]
    keywords: [ward]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
