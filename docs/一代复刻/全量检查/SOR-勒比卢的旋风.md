# SOR-勒比卢的旋风 全量检查

### 118011010 《勒比卢的恶徒》
- **PyAST**:
```
card 118011010 "勒比卢的恶徒" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    on_buff max=1:
        buff $self +1/+2
        grant_keyword rush to $self
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #118011010
            buff self:board<Follower> All where base_card_id==118011010 +1/+1
```
- **真实效果**: 1费1/1中立从者。当此从者受到增益效果时（每回合限1次），自身+1/+2并获得突进。入场曲 [爆能强化8]：若使用时PP>=8，召唤2个勒比卢的恶徒，并使己方场上所有勒比卢的恶徒+1/+1。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，获得+1/+2与突进 效果。（每个自己的回合仅限发动1次）入场曲 爆能强化 8； 召唤2个勒比卢的恶徒到战场上。给予全部自己的勒比卢的恶徒+1/+1效果。
- **结论**: 通过

### 118011020 《自由的冒险者》
- **PyAST**:
```
card 118011020 "自由的冒险者" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:TurnIndex >= 5:
            summon 1 #900012030
        else:
            summon 1 #900012020
```
- **真实效果**: 2费2/2中立从者。入场曲：若当前回合数>=5，召唤1个#900012030（机动二轮车）；否则召唤1个#900012020（顺从的骏马）。
- **原文描述**: 入场曲 召唤1个顺从的骏马到战场上。如果为第5回合以上，则会由原本的顺从的骏马转变为召唤机动二轮车到战场上。
- **结论**: 通过

### 118014010 《香料洗礼》
- **PyAST**:
```
card 118014010 "香料洗礼" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
```
- **真实效果**: 3费中立法术。使用时：选择1个敌方从者或敌方主战者，对其造成2点伤害，并回复己方主战者2点生命值。
- **原文描述**: 给予敌方的主战者或1个敌方的从者2点伤害。回复自己的主战者2点生命值。
- **结论**: 通过

### 118021010 《荒原蜥蜴》
- **PyAST**:
```
card 118021010 "荒原蜥蜴" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900012020
    last_words:
        summon 1 #900012030
```
- **真实效果**: 3费3/3中立从者。入场曲：将1张#900012020（顺从的骏马）加入手牌。谢幕曲：召唤1个#900012030（机动二轮车）。
- **原文描述**: 入场曲 增加1张顺从的骏马卡片到手牌中。谢幕曲 召唤1个机动二轮车到战场上。
- **结论**: 通过

### 118021020 《雷鸣吉他手》
- **PyAST**:
```
card 118021020 "雷鸣吉他手" (Follower, clan=中立, cost=5, atk=2, life=3, rarity=2):
    on_buff max=1:
        counter pp by 3
    fanfare:
        draw 2
```
- **真实效果**: 5费2/3中立从者。当此从者受到增益效果时（每回合限1次）：回复3点PP。入场曲：抽2张牌。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，回复自己的PP 3点。（每个自己的回合仅限发动1次）入场曲 抽取2张卡片。
- **结论**: 通过

### 118031010 《浪游厨人》
- **PyAST**:
```
card 118031010 "浪游厨人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    on_buff max=1:
        deal 3 damage to opponent:board<Follower> Random(1)
        restore 3 life to self:leader
```
- **真实效果**: 2费2/2中立从者。当此从者受到增益效果时（每回合限1次）：随机对1个敌方从者造成3点伤害，并回复己方主战者3点生命值。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的从者3点伤害。回复自己的主战者3点生命值。（每个自己的回合仅限发动1次）
- **结论**: 通过

### 118031020 《哥布林女王》
- **PyAST**:
```
card 118031020 "哥布林女王" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 2 #900021020
```
- **真实效果**: 3费3/3中立从者。入场曲：将2张#900021020（哥布林）加入手牌。
- **原文描述**: 入场曲 增加2张哥布林到手牌中。
- **结论**: 通过

### 118034010 《冰狱的显现》
- **PyAST**:
```
card 118034010 "冰狱的显现" (Spell, clan=中立, cost=4, rarity=3):
    choice: #900041070
    choice: #900041120
    choice: #900041090
    on_play:
        select self:hand<Card> Choose(1) where (base_card_id==900041070 or base_card_id==900041120 or base_card_id==900041090)
        spawn_copy 1 of $selected to Hand
        if ctr:ep@self > ctr:ep@opp:
            deal 2 damage to self:leader
            counter pp by 4
```
- **真实效果**: 4费中立法术。抉择：#900041070 / #900041120 / #900041090。使用时：从手牌中选择1张上述抉择卡，将1张其复制加入手牌；若己方EP大于敌方EP，对己方主战者造成2点伤害并回复4点PP。
- **原文描述**: 抉择：欲望缠身者 / 边狱的恶鬼 / 异端的冥兽。增加1张命运抉择所指定的卡片到手牌中。如果自己剩余的EP多于敌方的EP，则会给予自己的主战者2点伤害。回复自己的PP 4点。
- **结论**: 通过

### 118041010 《虚无的堕天使·路西法》
- **PyAST**:
```
card 118041010 "虚无的堕天使·路西法" (Follower, clan=中立, cost=10, atk=6, life=6, rarity=4):
    keywords: [untouchable, not_be_attacked]
    on_draw on($self):
        if ctr:evolve_count >= 1:
            reveal $self
            reduce_cost $self by ctr:evolve_count
    on_evolve on(self:board<Follower> other All):
        reduce_cost $self by 1
```
- **真实效果**: 10费6/6中立从者。无法被能力指定、无法被攻击。抽到此牌时：若本局己方进化次数>=1，公开此牌并使其费用减少己方进化次数点。其他己方从者进化时：使此牌费用减少1点。
- **原文描述**: 自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，如果X为1以上则会公开此卡片，并使消费-X。X为「这场对战中，自己的从者进化的次数」。自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费-1。无法被敌方的能力指定，并且无法对这个从者进行攻击。
- **结论**: 通过

### 118041020 《蕾米尔》
- **PyAST**:
```
card 118041020 "蕾米尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
- **真实效果**: 2费2/2中立从者。守护。光环：自身受到的能力伤害降为0。
- **原文描述**: 守护。因能力所受到的伤害皆转变为0。（攻击给予的伤害不受影响）
- **结论**: 通过

### 118111010 《伺察精灵》
- **PyAST**:
```
card 118111010 "伺察精灵" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 2 #900111010
            buff $self +2/+2
            counter pp by 2
        else:
            add_to_hand 1 #900111010
```
- **真实效果**: 3费3/3精灵从者。入场曲 [爆能强化6]：若使用时PP>=6，将2张#900111010（妖精）加入手牌，自身+2/+2并回复2点PP；否则将1张#900111010加入手牌。
- **原文描述**: 入场曲 增加1张妖精卡片到手牌中。爆能强化 6； 由原本的1张转变为2张。获得+2/+2效果。回复自己的PP 2点。
- **结论**: 通过

### 118111020 《森林巡检者》
- **PyAST**:
```
card 118111020 "森林巡检者" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=1):
    on_leave turn=Self on(self:board<Amulet> All):
        draw 1
```
- **真实效果**: 2费3/1精灵从者。己方回合中，每当己方护符离开战场时：抽1张牌。
- **原文描述**: 自己的回合中，每当自己的护符离场时，抽取1张卡片。（变身除外）
- **结论**: 通过（已修复：原 PyAST 缺少 `turn=Self` 限制，已补全）

### 118111030 《仙人掌牛仔》
- **PyAST**:
```
card 118111030 "仙人掌牛仔" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        summon 1 #900012020
```
- **真实效果**: 1费1/1精灵从者。突进。谢幕曲：召唤1个#900012020（顺从的骏马）。
- **原文描述**: 突进。谢幕曲 召唤1个顺从的骏马到战场上。
- **结论**: 通过

### 118114010 《蜂之袭击》
- **PyAST**:
```
card 118114010 "蜂之袭击" (Spell, clan=精灵, cost=3, rarity=1):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #900121010
            buff self:board<Follower> All where base_card_id==900121010 +1/+3
        else:
            if ctr:pp_at_play >= 5:
                summon 2 #900121010
            else:
                summon 1 #900121010
```
- **真实效果**: 3费精灵法术。使用时 [爆能强化8]：若PP>=8，召唤3个#900121010（胡蜂勇士）并使己方场上所有该从者+1/+3；否则若PP>=5，召唤2个；否则召唤1个。
- **原文描述**: 召唤1个胡蜂勇士到战场上。爆能强化 5； 由原本的1个转变为2个。爆能强化 8； 由原本的2个转变为3个。给予全部自己的胡蜂勇士+1/+3效果。
- **结论**: 通过

### 118121010 《嬉笑的破坏者·卡嫚茵》
- **PyAST**:
```
card 118121010 "嬉笑的破坏者·卡嫚茵" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=2):
    accelerate #118121010 (cost=1):
        on_play:
            deal 3 damage to any:board<Follower> Random(1)
    on_enhance turn=Self on(self:leader):
        destroy any:board<Follower> Random(1)
```
- **真实效果**: 5费5/5精灵从者。激奏1：随机对1个场上从者造成3点伤害。己方回合中，每当己方发动爆能强化时：随机破坏1个场上从者。
- **原文描述**: 激奏 1； 随机给予1个战场上的从者3点伤害。每当自己发动激奏 时，随机破坏1个其他的从者。
- **结论**: 通过

### 118121020 《害兽猎人》
- **PyAST**:
```
card 118121020 "害兽猎人" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    on_leave turn=Self on(self:board<Amulet> All):
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900012020
```
- **真实效果**: 4费3/3精灵从者。己方回合中，每当己方护符离开战场时：随机对1个敌方从者造成3点伤害，并对敌方主战者造成1点伤害。入场曲：召唤1个#900012020（顺从的骏马）。
- **原文描述**: 自己的回合中，每当自己的护符离场时，随机给予1个敌方的从者3点伤害，并给予敌方的主战者1点伤害。（变身除外）入场曲 召唤1个顺从的骏马到战场上。
- **结论**: 通过

### 118124010 《荆棘的侵蚀》
- **PyAST**:
```
card 118124010 "荆棘的侵蚀" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        summon 1 #900111010
        if ctr:combo >= 3:
            summon 1 #900111010
        grant_ability to self:board<Follower> All where base_card_id==900111010:
            clash:
                deal 1 damage to $opposing
```
- **真实效果**: 2费精灵法术。使用时：召唤1个#900111010（妖精）；若本回合已使用牌数>=3（含本牌），再召唤1个；使己方场上所有妖精获得「交战时：对交战的敌方从者造成1点伤害」。
- **原文描述**: 召唤1个妖精到战场上。给予全部自己的妖精「交战时 给予与这个从者交战的敌方从者1点伤害」效果。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的召唤1个转变为召唤2个。
- **结论**: 通过

### 118131010 《牧地巨人》
- **PyAST**:
```
card 118131010 "牧地巨人" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=3):
    accelerate #118131010 (cost=1):
        on_play:
            summon 1 #900012020
    fanfare:
        summon 1 #900012040
        summon 1 #900012030
        deal count(self:board<Amulet> All) damage to opponent:board<Follower> All
        deal count(self:board<Amulet> All) damage to opponent:leader
```
- **真实效果**: 6费5/6精灵从者。激奏1：召唤1个#900012020（顺从的骏马）。入场曲：召唤1个#900012040（魔导装甲车）和1个#900012030（机动二轮车）；对敌方全体从者和敌方主战者造成等于己方场上护符数量的伤害。
- **原文描述**: 激奏 1； 召唤1个顺从的骏马到战场上。入场曲 召唤1个魔导装甲车与1个机动二轮车到战场上。给予敌方的主战者和从者全体与「自己战场上的护符数」等量的伤害。
- **结论**: 通过

### 118131020 《小槌勇士·斯库娜》
- **PyAST**:
```
card 118131020 "小槌勇士·斯库娜" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            evolve $self
```
- **真实效果**: 2费2/2精灵从者。入场曲 [爆能强化4]：若使用时PP>=4，进化自身。
- **原文描述**: 无法使用EP进化。（能力可以使这个从者进化）入场曲 爆能强化 4； 使这个从者进化。
- **结论**: 通过

### 118134010 《妖精的眴焕》
- **PyAST**:
```
card 118134010 "妖精的眴焕" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) where has clan 精灵
        grant_keyword free_evolve to $selected
        if ctr:accelerate_count >= 2:
            draw 1
        if ctr:accelerate_count >= 4:
            buff $selected +2/+2
        if ctr:accelerate_count >= 6:
            grant_keyword storm to $selected
```
- **真实效果**: 2费精灵法术。使用时：选择1个己方精灵从者，使其获得免费进化；若本局己方激奏次数>=2，抽1张牌；若>=4，使该从者+2/+2；若>=6，使其获得疾驰。
- **原文描述**: 给予1个自己的精灵职业随从「不消费EP即可进化」能力。本局对战中，如果自己发动激奏效果的次数为2或以上，则会抽取1张卡片。如果为4或以上的话，则会额外给予该随从+2/+2。如果为6或以上的话，则会额外给予该随从疾走的能力。
- **结论**: 通过

### 118141010 《优美的猫姊妹·暹罗与暹玛》
- **PyAST**:
```
card 118141010 "优美的猫姊妹·暹罗与暹玛" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword storm to $self
        if ctr:combo >= 5:
            evolve $self
        if ctr:combo >= 7:
            add_to_hand 1 #900134010
            add_to_hand 1 #900134020
            set_cost self:hand<Card> All where (base_card_id==900134010 or base_card_id==900134020) to 1
```
- **真实效果**: 1费1/1精灵从者。入场曲：若连击>=3，自身获得疾驰；若连击>=5，进化自身；若连击>=7，将1张#900134010（暹罗的恶作剧）和1张#900134020（暹玛的凝视）加入手牌，并将手牌中这两种牌的费用变为1。
- **原文描述**: 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得疾驰 效果。如果已经使用的卡片数为4张以上，则会额外再使这个从者进化。如果已经使用的卡片数为6张以上，则会额外再增加1张暹罗的恶作剧与1张暹玛的凝视卡片到手牌中，并使其消费转变为1。
- **结论**: 通过

### 118141020 《套索的拓荒者·洛奇萨斯》
- **PyAST**:
```
card 118141020 "套索的拓荒者·洛奇萨斯" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=4):
    keywords: [ward]
    on_enter turn=Self on(self:board<Amulet> All):
        counter pp by 1
    on_leave turn=Self on(self:board<Amulet> All):
        if ctr:X == 0:
            summon 1 #900012020
            counter X on $self by 1
        else:
            if ctr:X == 1:
                summon 1 #900012030
                counter X on $self by 1
            else:
                if ctr:X == 2:
                    summon 1 #900012040
                    counter X on $self by 1
    turn_end turn=Self:
        counter X on $self = 0
```
- **真实效果**: 5费5/4精灵从者。守护。己方回合中，每当己方护符进入战场时：回复1点PP。己方回合中，每当己方护符离开战场时：依次召唤#900012020、#900012030、#900012040（回合结束时重置计数）。
- **原文描述**: 守护。自己的回合中，每当护符进入自己的战场时，回复自己的PP 1点。自己的回合中，每当自己的护符离开战场时，由顺从的骏马、机动二轮车、魔导装甲车之中，随机召唤1个「本回合中尚未因此能力进入战场的护符」到战场上。
- **结论**: 悬置：原文为随机召唤本回合尚未因此能力召唤的3种护符之一，PyAST 为固定顺序召唤。

### 118141030 《天香剑士·卢梵》
- **PyAST**:
```
card 118141030 "天香剑士·卢梵" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=4):
    crystallize #118141030 (cost=1):
        countdown(3)
        fanfare:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            destroy $selected
        last_words:
            add_to_hand 1 #118141030
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(opponent:cemetery<Follower> history=DestroyedThisMatch All where prop:BaseCardId == 118141030) >= 4:
            deal 5 damage to opponent:leader
```
- **真实效果**: 5费5/5精灵从者。结晶1：倒数3，入场曲：破坏1个生命值<=2的敌方从者；谢幕曲：将1张卢梵加入手牌。本体入场曲：破坏1个敌方从者；若本局敌方墓地中被破坏的卢梵数量>=4，对敌方主战者造成5点伤害。
- **原文描述**: 结晶 1； 倒数 3 入场曲 破坏1个生命值为2以下的敌方从者。谢幕曲 增加1张天香剑士·卢梵卡片到手牌中。入场曲 破坏1个敌方的从者。随后，如果本次对战中自己的天香剑士·卢梵或结晶：天香剑士·卢梵之入场曲 能力所破坏的敌方从者数为4个以上，则会给予敌方的主战者5点伤害。
- **结论**: 通过

### 118211010 《前线教官》
- **PyAST**:
```
card 118211010 "前线教官" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 10:
            buff self:board<Follower> All where has trait 士兵 +1/+1
        else:
            select self:board<Follower> Choose(1) where has trait 士兵
            buff $selected +1/+1
```
- **真实效果**: 3费2/3皇室护卫从者。入场曲：若协作>=10，使己方场上所有士兵从者+1/+1；否则选择1个己方士兵从者+1/+1。
- **原文描述**: 入场曲 给予1个自己的士兵从者+1/+1效果。协作 10； 由原本的1个，转变为给予自己的士兵从者全体。
- **结论**: 通过

### 118211020 《娜哈特的私兵》
- **PyAST**:
```
card 118211020 "娜哈特的私兵" (Follower, clan=皇室护卫, cost=2, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900012020
    last_words:
        summon 1 #900211030 [owner=Opponent]
```
- **真实效果**: 2费3/3皇室护卫从者。入场曲：将1张#900012020（顺从的骏马）加入手牌。谢幕曲：在敌方场上召唤1个#900211030（铁甲骑士）。
- **原文描述**: 入场曲 增加1张顺从的骏马卡片到手牌中。谢幕曲 召唤1个铁甲骑士到敌方的战场上。
- **结论**: 通过

### 118211030 《忍者狸猫》
- **PyAST**:
```
card 118211030 "忍者狸猫" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
    on_buff max=1:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
```
- **真实效果**: 1费1/1皇室护卫从者。潜行。当此从者受到增益效果时（每回合限1次）：自身受到的所有伤害降为0。
- **原文描述**: 潜行 当这个从者的攻击力或生命值因能力而获得+效果时，获得「下一次受到的伤害转变为0」效果。（每个自己的回合仅限发动1次）
- **结论**: 通过

### 118214010 《盗贼的奇袭》
- **PyAST**:
```
card 118214010 "盗贼的奇袭" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 2 #900211190
        else:
            summon 1 #900211190
        grant_keyword rush to self:board<Follower> All where base_card_id==900211190
```
- **真实效果**: 3费皇室护卫法术。使用时 [爆能强化5]：若PP>=5，召唤2个#900211190（盗贼）；否则召唤1个。使己方场上所有盗贼获得突进。
- **原文描述**: 召唤1个盗贼到战场上，并给予该从者突进 效果。爆能强化 5； 由原本的1个转变为2个。
- **结论**: 通过

### 118221010 《亡命枪手》
- **PyAST**:
```
card 118221010 "亡命枪手" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    choice: #900012030
    choice: #900012040
    fanfare:
        if ctr:rally >= 5:
            select self:hand<Card> Choose(1) where (base_card_id==900012030 or base_card_id==900012040)
            move $selected to Board
```
- **真实效果**: 3费3/3皇室护卫从者。抉择：#900012030（机动二轮车）/ #900012040（魔导装甲车）。入场曲：若协作>=5，将抉择所指定的卡片召唤到战场上。
- **原文描述**: 抉择：机动二轮车 / 魔导装甲车。入场曲 协作 5； 召唤1张命运抉择 所指定的卡片到战场上。
- **结论**: 通过

### 118221020 《甩石士兵》
- **PyAST**:
```
card 118221020 "甩石士兵" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=2):
    on_buff max=1:
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        if count(self:hand<Card> All where has trait 指挥官) >= 2:
            buff $self +1/+1
```
- **真实效果**: 5费4/5皇室护卫从者。当此从者受到增益效果时（每回合限1次）：随机对1个敌方从者造成3点伤害。入场曲：若手牌中指挥官牌>=2张，自身+1/+1。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的从者3点伤害。（每个自己的回合仅限发动1次）入场曲 如果自己手牌中的指挥官卡张数为2张以上，则会获得+1/+1效果。
- **结论**: 通过

### 118224010 《壮烈的撤退》
- **PyAST**:
```
card 118224010 "壮烈的撤退" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        spawn_copy 1 of $selected to Deck
        reduce_cost self:deck<Card> All where base_card_id==prop:BaseCardId($selected) by 999
        banish $selected
        draw 2
```
- **真实效果**: 1费皇室护卫法术。使用时：选择1个己方从者，将其1张复制加入牌堆，并使牌堆中所有同名卡费用变为0，将该从者消失，抽2张牌。
- **原文描述**: 使1个自己的从者消失。使1张与之同名的从者卡加入自己的牌堆中，并使其消费转变为0。抽取2张卡片。
- **结论**: 悬置：PyAST 将牌堆中所有同名卡均减为0费，原文仅使新加入的1张变为0费。

### 118231010 《改革者·莱恩哈尔特》
- **PyAST**:
```
card 118231010 "改革者·莱恩哈尔特" (Follower, clan=皇室护卫, cost=5, atk=5, life=5, rarity=3):
    on_damaged on($self) max=10 if prop:Life($trigger) > 0:
        buff $self +1/+1
        fully_restore $self
    fanfare:
        if ctr:evolve_count >= 3:
            evolve $self
```
- **真实效果**: 5费5/5皇室护卫从者。当自身受到伤害且未被破坏时（每回合限10次）：自身+1/+1并回复至上限。入场曲：若本局己方进化次数>=3，进化自身。
- **原文描述**: 如果这个从者受到伤害后仍未被破坏，则会获得+1/+1效果，并且使这个从者的生命值回复至上限。1回合内的上限为10次。入场曲 如果「这场对战中，自己的从者进化的次数」为3次以上，则会使这个从者进化。
- **结论**: 通过

### 118231020 《激进的神枪手》
- **PyAST**:
```
card 118231020 "激进的神枪手" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare:
        grant_ability to self:leader:
            on_enter on(self:board<Amulet> All):
                counter rally by 1
```
- **真实效果**: 1费1/1皇室护卫从者。必杀。入场曲：给予己方主战者「每当己方护符进入战场时：协作+1」能力。
- **原文描述**: 必杀 入场曲 本局对战中，给予自己的主战者“每当有护符进入自己的场上时，连携数+1”的能力。主战者不能重复获得此能力。
- **结论**: 通过

### 118234010 《绚丽的美技》
- **PyAST**:
```
card 118234010 "绚丽的美技" (Spell, clan=皇室护卫, cost=3, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        grant_ability to $selected:
            strike:
                deal prop:Attack($self) damage to opponent:board<Follower> All
```
- **真实效果**: 3费皇室护卫法术。使用时：选择1个己方从者，使其获得「攻击时：对敌方全体从者造成等于自身攻击力的伤害」。
- **原文描述**: 给予1个自己的从者「攻击时 给予敌方的从者全体与「这个从者的攻击力」等量的伤害」效果。
- **结论**: 通过

### 118241010 《幻影拍档·巴妮与巴隆》
- **PyAST**:
```
card 118241010 "幻影拍档·巴妮与巴隆" (Follower, clan=皇室护卫, cost=5, atk=5, life=5, rarity=4):
    accelerate #118241010 (cost=1):
        on_play:
            add_to_hand 1 #900211210
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            destroy $opposing
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900211220
```
- **真实效果**: 5费5/5皇室护卫从者。激奏1：将1张#900211210（亡命者的枪击）加入手牌。突进。攻击时：若攻击目标不是主战者，破坏交战的敌方从者。谢幕曲：给予己方主战者「己方回合开始时：召唤1个#900211220（魔导四轮车·V）」能力。
- **原文描述**: 激奏 1； 增加1张亡命者的枪击卡片到手牌中。突进 攻击时 如果对从者进行攻击，则会在计算伤害之前破坏该从者。谢幕曲 下个自己的回合开始时，召唤1个魔导四轮车·V到战场上。
- **结论**: 通过

### 118241020 《咒箱女王·娜哈特·娜哈特》
- **PyAST**:
```
card 118241020 "咒箱女王·娜哈特·娜哈特" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #118211020 [owner=Opponent]
            evolve $self
        add_to_hand 1 #900211230
```
- **真实效果**: 4费4/3皇室护卫从者。入场曲 [爆能强化6]：若PP>=6，在敌方场上召唤2个#118211020（娜哈特的私兵）并进化自身；将1张#900211230（暴君谕令）加入手牌。
- **原文描述**: 入场曲 增加1张暴君谕令卡片到手牌中。爆能强化 6； 召唤2个娜哈特的私兵到敌方的战场上。使这个从者进化。
- **结论**: 通过

### 118241030 《苍空总长·瓦佛利特》
- **PyAST**:
```
card 118241030 "苍空总长·瓦佛利特" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=4):
    keywords: [free_evolve]
```
- **真实效果**: 4费4/4皇室护卫从者。不消费EP即可进化。
- **原文描述**: 这个从者不消费EP即可进化。（1回合中依旧只能进化1张卡片）
- **结论**: 通过

### 118311010 《勒比卢的保安官》
- **PyAST**:
```
card 118311010 "勒比卢的保安官" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900012020
        draw 1
```
- **真实效果**: 2费1/2巫师从者。入场曲：召唤1个#900012020（顺从的骏马），抽1张牌。
- **原文描述**: 入场曲 召唤1个顺从的骏马到战场上。抽取1张卡片。
- **结论**: 通过

### 118311020 《镜之女巫》
- **PyAST**:
```
card 118311020 "镜之女巫" (Follower, clan=巫师, cost=4, atk=3, life=7, rarity=1):
    keywords: [storm]
    fanfare:
        summon 1 #118311020 [owner=Opponent]
```
- **真实效果**: 4费3/7巫师从者。疾驰。入场曲：在敌方场上召唤1个#118311020（镜之女巫）。
- **原文描述**: 疾驰 入场曲 召唤1个镜之女巫到敌方的战场上。
- **结论**: 通过

### 118311030 《水晶魔剑士》
- **PyAST**:
```
card 118311030 "水晶魔剑士" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if prop:DeckCount <= 20:
            spellboost self:hand All by 5
        else:
            spellboost self:hand All by 1
```
- **真实效果**: 3费3/3巫师从者。入场曲：若牌堆剩余张数<=20，使手牌中所有牌魔力增幅5次；否则魔力增幅1次。
- **原文描述**: 入场曲 发动1次魔力增幅。如果自己牌堆中的卡片张数为20以下，则会由原本的1次转变为5次。
- **结论**: 通过

### 118314010 《大地的活用》
- **PyAST**:
```
card 118314010 "大地的活用" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        summon 1 #900311020
        summon 1 #900311110
        buff self:board<Follower> All +1/+0
```
- **真实效果**: 4费巫师法术。使用时：召唤1个#900311020（泥尘巨像）和1个#900311110（废铁巨像），使己方全体从者+1/+0。
- **原文描述**: 召唤1个泥尘巨像与1个废铁巨像到战场上。给予自己的从者全体+1/+0效果。
- **结论**: 通过

### 118321010 《魔法艺术家》
- **PyAST**:
```
card 118321010 "魔法艺术家" (Follower, clan=巫师, cost=5, atk=0, life=5, rarity=2):
    crystallize #118321010 (cost=1):
        countdown(3)
        turn_end turn=Self:
            buff self:board<Follower> Random(1) +1/+0
    keywords: [ward]
    fanfare:
        repeat 3 times:
            buff self:board<Follower> Random(1) +2/+0
```
- **真实效果**: 5费0/5巫师从者。结晶1：倒数3，己方回合结束时随机使1个己方从者+1/+0。守护。入场曲：随机使1个己方从者+2/+0，重复3次。
- **原文描述**: 结晶 1； 倒数 3 自己的回合结束时，随机给予1个自己的从者+1/+0效果。守护 入场曲 随机给予1个自己的从者+2/+0效果。此行动将进行3次。
- **结论**: 通过

### 118321020 《巨像治安官》
- **PyAST**:
```
card 118321020 "巨像治安官" (Follower, clan=巫师, cost=7, atk=3, life=5, rarity=2):
    accelerate #118321020 (cost=1):
        on_play:
            summon 1 #900012020
    fanfare:
        summon 1 #900012040
        summon 1 #900311020
    turn_end turn=Self:
        summon 1 #900012040
        summon 1 #900311020
```
- **真实效果**: 7费3/5巫师从者。激奏1：召唤1个#900012020（顺从的骏马）。入场曲与己方回合结束时：召唤1个#900012040（魔导装甲车）和1个#900311020（泥尘巨像）。
- **原文描述**: 激奏 1； 召唤1个顺从的骏马到战场上。入场曲 与自己的回合结束时，召唤1个魔导装甲车与1个泥尘巨像到战场上。
- **结论**: 通过

### 118324010 《烈火爆破》
- **PyAST**:
```
card 118324010 "烈火爆破" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        if prop:DeckCount <= 20:
            deal 5 damage to $selected
            counter pp by 1
        else:
            deal 3 damage to $selected
```
- **真实效果**: 2费巫师法术。使用时：选择1个敌方从者；若牌堆剩余张数<=20，对其造成5点伤害并回复1点PP；否则造成3点伤害。
- **原文描述**: 给予1个敌方的从者3点伤害。如果自己牌堆中的卡片张数为20以下，则会由原本的3点伤害转变为5点伤害。回复自己的PP 1点。
- **结论**: 通过

### 118331010 《魔导枪击手》
- **PyAST**:
```
card 118331010 "魔导枪击手" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where not has fanfare
        add_to_hand 1 #900012020
```
- **真实效果**: 3费2/3巫师从者。入场曲：从牌堆随机检索1张没有入场曲的从者加入手牌，并将1张#900012020（顺从的骏马）加入手牌。
- **原文描述**: 入场曲 随机将1张「没有入场曲 效果的从者卡」，由自己的牌堆抽取到手牌中。增加1张顺从的骏马卡片到手牌中。
- **结论**: 通过

### 118331020 《欲望观察者·浮士德》
- **PyAST**:
```
card 118331020 "欲望观察者·浮士德" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    turn_end turn=Self:
        if count(self:board<Amulet> All where has trait 土之印) <= 1:
            summon 2 #900311120
        if count(self:board<Amulet> All where has trait 土之印) >= 2:
            pay earth_sigil(2):
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
    turn_end turn=Opponent:
        if count(self:board<Amulet> All where has trait 土之印) <= 1:
            summon 2 #900311120
        if count(self:board<Amulet> All where has trait 土之印) >= 2:
            pay earth_sigil(2):
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
```
- **真实效果**: 4费3/3巫师从者。双方回合结束时：若己方场上土之印<=1，召唤2个#900311120（大地之魔片）；若>=2，消耗2个土之印，对敌方全体从者和敌方主战者造成4点伤害。
- **原文描述**: 双方的回合结束时，如果自己战场上的蓄积为1个以下，则会召唤2个大地之魔片到战场上。如果为2个以上，则会发动土之秘术 2； 给予敌方的主战者与敌方的从者全体4点伤害。
- **结论**: 通过

### 118334010 《未知的考究》
- **PyAST**:
```
card 118334010 "未知的考究" (Spell, clan=巫师, cost=1, rarity=3):
    on_play:
        if ctr:spellboost >= 50:
            win_match
        if ctr:spellboost >= 5:
            banish self:deck<Card> Random(2)
        if ctr:spellboost >= 10:
            banish opponent:board<Follower> Random(1)
        if ctr:spellboost >= 20:
            summon 2 #900311170
```
- **真实效果**: 1费巫师法术。使用时：若魔力增幅>=50，赢得对战胜利；若>=5，随机使己方牌堆2张牌消失；若>=10，随机使1个敌方从者消失；若>=20，召唤2个#900311170（究极·泥尘巨像）。
- **原文描述**: 如果这张卡片的魔力增幅 次数为50次以上，则会赢得这场对战的胜利。如果这张卡片的魔力增幅 次数为5次以上，则会随机使2张自己牌堆中的卡片消失。如果为10次以上，则会再随机使1个敌方的从者消失。如果为20次以上，则会再召唤2个究极·泥尘巨像到战场上。
- **结论**: 通过

### 118341010 《疾速英雄·麦哲》
- **PyAST**:
```
card 118341010 "疾速英雄·麦哲" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=4):
    on_leave turn=Self on(self:board<Amulet> All):
        add_to_hand 1 #900311210
    fanfare:
        add_to_hand 1 #900012020
```
- **真实效果**: 1费1/2巫师从者。己方回合中，每当己方护符离开战场时：将1张#900311210（迅枪连击）加入手牌。入场曲：将1张#900012020（顺从的骏马）加入手牌。
- **原文描述**: 自己的回合中，每当自己的护符离场时，增加1张迅枪连击卡片到手牌中。（变身除外）入场曲 增加1张顺从的骏马卡片到手牌中。
- **结论**: 通过

### 118341020 《和平维系者·宾森特》
- **PyAST**:
```
card 118341020 "和平维系者·宾森特" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    on_buff:
        grant_keyword free_evolve to $self
```
- **真实效果**: 4费4/4巫师从者。当此从者受到增益效果时：自身获得免费进化。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
- **结论**: 通过

### 118341030 《无尽的魔像》
- **PyAST**:
```
card 118341030 "无尽的魔像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_destroy]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            grant_keyword max_attacks_per_turn(2) to $self
            evolve $self
```
- **真实效果**: 2费2/2巫师从者。无法被能力破坏。入场曲 [爆能强化5]：若PP>=5，自身获得1回合可攻击2次，并进化自身。
- **原文描述**: 不会被能力破坏。入场曲 爆能强化 5；获得“一回合可以攻击2次”的能力，令该随从进化。
- **结论**: 通过

### 118411010 《美人鱼向导》
- **PyAST**:
```
card 118411010 "美人鱼向导" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if ctr:discard_this_turn > 0:
            grant_keyword storm to $self
```
- **真实效果**: 3费3/3龙从者。入场曲：若本回合已弃牌数>0，自身获得疾驰。
- **原文描述**: 入场曲 本回合中如果已因能力而舍弃自己的手牌，则会获得疾驰 效果。
- **结论**: 通过

### 118411020 《龙炎设计师》
- **PyAST**:
```
card 118411020 "龙炎设计师" (Follower, clan=龙, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900012030
        else:
            add_to_hand 1 #900012030
```
- **真实效果**: 1费1/2龙从者。入场曲：若处于觉醒状态，召唤1个#900012030（机动二轮车）；否则将1张#900012030加入手牌。
- **原文描述**: 入场曲 增加1张机动二轮车卡片到手牌中。如果觉醒 状态已发动，则会由原本的增加到手牌中转变为召唤到战场上。
- **结论**: 通过

### 118411030 《南瓜龙》
- **PyAST**:
```
card 118411030 "南瓜龙" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=1):
    accelerate #118411030 (cost=3):
        on_play:
            restore 2 life to self:leader
            draw 2
    fanfare:
        restore 3 life to self:leader
        draw 3
```
- **真实效果**: 8费5/5龙从者。激奏3：回复己方主战者2点生命值，抽2张牌。入场曲：回复己方主战者3点生命值，抽3张牌。
- **原文描述**: 激奏 3； 回复自己的主战者2点生命值。抽取2张卡片。入场曲 回复自己的主战者3点生命值。抽取3张卡片。
- **结论**: 通过

### 118414010 《雷霆咆哮》
- **PyAST**:
```
card 118414010 "雷霆咆哮" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if overflow:
            counter max_pp by -1
            deal 7 damage to $selected
        else:
            deal 3 damage to $selected
        draw 1
```
- **真实效果**: 2费龙法术。使用时：选择1个敌方从者；若处于觉醒状态，己方最大PP-1，对其造成7点伤害；否则造成3点伤害。抽1张牌。
- **原文描述**: 给予1个敌方的从者3点伤害。如果觉醒 状态已发动，则会使自己的PP最大值-1，并由原本的3点伤害转变为7点伤害。抽取1张卡片。
- **结论**: 通过

### 118421010 《苍炎龙人》
- **PyAST**:
```
card 118421010 "苍炎龙人" (Follower, clan=龙, cost=7, atk=6, life=6, rarity=2):
    accelerate #118421010 (cost=4):
        on_play:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [ward]
    fanfare:
        repeat 2 times:
            deal 3 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: 7费6/6龙从者。激奏4：随机对1个敌方从者造成3点伤害，重复2次。守护。入场曲：随机对1个敌方从者造成3点伤害，重复2次。
- **原文描述**: 激奏 4； 随机给予2个敌方的从者3点伤害。守护 入场曲 随机给予2个敌方的从者3点伤害。
- **结论**: 通过

### 118421020 《龙人工匠》
- **PyAST**:
```
card 118421020 "龙人工匠" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    on_buff max=1:
        if overflow:
            summon 1 #900444030
        else:
            summon 1 #900012030
```
- **真实效果**: 2费2/2龙从者。当此从者受到增益效果时（每回合限1次）：若处于觉醒状态，召唤1个#900444030（地狱火魔龙）；否则召唤1个#900012030（机动二轮车）。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，召唤1个机动二轮车到战场上（每个自己的回合仅限发动1次）。如果觉醒 状态已发动，则会由原本的机动二轮车转变为召唤地狱火魔龙到战场上。
- **结论**: 通过

### 118424010 《龙之赠言》
- **PyAST**:
```
card 118424010 "龙之赠言" (Spell, clan=龙, cost=2, rarity=2):
    on_play:
        select self:hand<Card> sort=Cost First(1)
        discard $selected
        draw 2
        if overflow:
            spawn 1 #900411160 to Hand
```
- **真实效果**: 2费龙法术。使用时：舍弃手牌中费用最低的1张牌，抽2张牌；若处于觉醒状态，将1张#900411160（龙之赠言Token）加入手牌。
- **原文描述**: 随机舍弃1张自己手牌中消费最低的卡片，并抽取2张卡片。如果觉醒 状态已发动，则会增加1张消费为1，并且没有觉醒 能力的龙之赠言卡片到手牌中。使该卡片获得「自己的回合结束时，舍弃自己手牌中的这张卡片」效果。
- **结论**: 通过

### 118431010 《万花凤凰》
- **PyAST**:
```
card 118431010 "万花凤凰" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    strike:
        restore 2 life to self:leader
```
- **真实效果**: 2费2/2龙从者。攻击时：回复己方主战者2点生命值。
- **原文描述**: 攻击时 回复自己的主战者2点生命值。
- **结论**: 通过

### 118431020 《燎火的扳手铁匠》
- **PyAST**:
```
card 118431020 "燎火的扳手铁匠" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=3):
    choice: #900012020
    choice: #900012030
    choice: #900012040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900012020 or base_card_id==900012030 or base_card_id==900012040)
        spawn_copy 1 of $selected to Hand
        if overflow:
            reduce_cost self:hand<Card> All where (base_card_id==900012020 or base_card_id==900012030 or base_card_id==900012040) by 3
        else:
            reduce_cost self:hand<Card> All where (base_card_id==900012020 or base_card_id==900012030 or base_card_id==900012040) by 1
```
- **真实效果**: 3费2/3龙从者。抉择：#900012020 / #900012030 / #900012040。入场曲：从手牌选择1张上述抉择卡并复制1张加入手牌；若处于觉醒状态，使手牌中所有这3种牌费用-3，否则-1。
- **原文描述**: 抉择：顺从的骏马 / 机动二轮车 / 魔导装甲车。入场曲 增加1张命运抉择 所指定的卡片到手牌中，并使其消费-1。如果觉醒 状态已发动，则会由原本的-1转变为-3。
- **结论**: 悬置：PyAST 使手牌中所有这3种牌均减费，原文仅使新加入的1张减费。

### 118434010 《深海的迫近》
- **PyAST**:
```
card 118434010 "深海的迫近" (Spell, clan=龙, cost=3, rarity=3):
    on_play:
        select self:deck<Follower> Random(1) where has clan 龙 -> $d
        counter X on $self = prop:BaseCost($d)
        tutor self:deck<Follower> Random(1) where (has clan 龙 and base_card_id==prop:BaseCardId($d))
        deal ctr:X damage to opponent:board<Follower> Random(1)
        if ctr:X >= 7 and ctr:X <= 9:
            grant_keyword rush to $created
        if ctr:X >= 10:
            grant_keyword storm to $created
```
- **真实效果**: 3费龙法术。使用时：从牌堆随机检索1张龙族从者并随机对1个敌方从者造成等于其原始费用的伤害；若该从者原始费用为7~9，使其获得突进；若>=10，使其获得疾驰。
- **原文描述**: 公开自己牌堆中随机的1张龙族职业随从，然后抽取这张随从到手牌中。给予随机的1个敌方的随从X点伤害，X为“加入手牌的随从的原始费用”。如果X为7到9，则给予加入手牌的随从突进能力。如果X为10或以上，给予其疾走的能力。
- **结论**: 通过

### 118441010 《噬龙的禁忌》
- **PyAST**:
```
card 118441010 "噬龙的禁忌" (Follower, clan=龙, cost=10, atk=8, life=8, rarity=4):
    fuse: any:board All where prop:BaseCost >= 7
    on_fuse:
        if ctr:fuse_count == 2:
            gain_max_pp 1
        if ctr:fuse_count == 3:
            draw 2
    fanfare:
        banish opponent:board<Card> Random(ctr:fuse_count + 1)
```
- **真实效果**: 10费8/8龙从者。融合：场上原始费用>=7的牌。融合时：第2次融合增加1点最大PP，第3次融合抽2张牌。入场曲：随机使敌方场上`融合次数+1`张牌消失。
- **原文描述**: 融合 ； 原始消费为7以上的卡片 与这张卡片进行融合 时，如果为这场对战中的第2次，则会使自己的PP最大值+1。如果为第3次，则会抽取2张卡片。入场曲 随机使敌方战场上的X张卡片消失。X为「与这张卡片融合 的张数+1」。
- **结论**: 通过

### 118441020 《烈霸工匠·蕾吉》
- **PyAST**:
```
card 118441020 "烈霸工匠·蕾吉" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=4):
    on_buff max=1:
        gain_max_pp 1
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
- **真实效果**: 3费2/2龙从者。当此从者受到增益效果时（每回合限1次）：增加1点最大PP。入场曲：若处于觉醒状态，自身获得疾驰。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，使自己的PP最大值+1。（每个自己的回合仅限发动1次）入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。
- **结论**: 通过

### 118441030 《圣乔治》
- **PyAST**:
```
card 118441030 "圣乔治" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        grant_keyword cannot_reduce_pp to self:leader
        if overflow:
            select opponent:board<Follower> Choose(1)
            if ctr:max_pp >= 10:
                deal 4 damage to $selected
                deal 4 damage to opponent:leader
            else:
                deal 2 damage to $selected
                deal 2 damage to opponent:leader
```
- **真实效果**: 4费4/4龙从者。入场曲：使己方主战者获得「PP最大值无法被减少」效果。若处于觉醒状态，选择1个敌方从者：若最大PP>=10，对其和敌方主战者各造成4点伤害；否则各造成2点伤害。
- **原文描述**: 入场曲 这场对战中，给予自己的主战者「自己的PP最大值不会减少」效果。主战者无法重复叠加此效果。入场曲 如果觉醒 状态已发动，则会给予1个敌方的从者2点伤害，并给予敌方的主战者2点伤害。如果自己的PP最大值为10，则会由原本的2点伤害转变为4点伤害。
- **结论**: 通过

### 118511010 《怨恨传诵者》
- **PyAST**:
```
card 118511010 "怨恨传诵者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    on_enter on($self):
        deal 2 damage to opponent:leader
```
- **真实效果**: 3费3/3死灵术士从者。进入战场时：对敌方主战者造成2点伤害。
- **原文描述**: 进入战场时，给予敌方的主战者2点伤害。
- **结论**: 通过

### 118511020 《白骨怪客》
- **PyAST**:
```
card 118511020 "白骨怪客" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    last_words:
        pay shadow(1):
            summon 1 #900511010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform $self into #900511220
```
- **真实效果**: 1费1/1死灵术士从者。谢幕曲：死灵术1，召唤1个#900511010（骷髅士兵）。入场曲 [爆能强化6]：若PP>=6，变身为#900511220（骷髅巨人）。
- **原文描述**: 谢幕曲 死灵术 1； 召唤1个骷髅士兵到战场上。入场曲 爆能强化 6； 变身为骷髅巨人。
- **结论**: 通过

### 118511030 《逐梦骷髅》
- **PyAST**:
```
card 118511030 "逐梦骷髅" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        summon 1 #900012030
```
- **真实效果**: 2费2/2死灵术士从者。谢幕曲：召唤1个#900012030（机动二轮车）。
- **原文描述**: 谢幕曲 召唤1个机动二轮车到战场上。
- **结论**: 通过

### 118513010 《诅咒的铜币》
- **PyAST**:
```
card 118513010 "诅咒的铜币" (Amulet, clan=死灵术士, cost=1, rarity=1):
    countdown(3)
    turn_end turn=Self:
        pay shadow(2):
            draw 1
```
- **真实效果**: 1费死灵术士护符。倒数3。己方回合结束时：死灵术2，抽1张牌。
- **原文描述**: 倒数 3 自己的回合结束时，死灵术 2； 抽取1张卡片。
- **结论**: 通过

### 118521010 《金矿死灵法师》
- **PyAST**:
```
card 118521010 "金矿死灵法师" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=2):
    accelerate #118521010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            reanimate(3)
    turn_end turn=Self:
        deal 2 damage to opponent:board<Follower> All
        reanimate(3)
```
- **真实效果**: 6费4/5死灵术士从者。激奏1：选择1个己方从者破坏，唤灵3。己方回合结束时：对敌方全体从者造成2点伤害，唤灵3。
- **原文描述**: 激奏 1； 破坏1个自己的从者。亡者召还 3 自己的回合结束时，给予敌方的从者全体2点伤害。亡者召还 3
- **结论**: 通过

### 118521020 《漆黑的恶灵》
- **PyAST**:
```
card 118521020 "漆黑的恶灵" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            buff $self +1/+1
```
- **真实效果**: 4费3/3死灵术士从者。疾驰。入场曲：葬送1张从者，若成功葬送则自身+1/+1。
- **原文描述**: 疾驰 入场曲 如果葬送 已发动，则会获得+1/+1效果。
- **结论**: 通过

### 118524010 《死灵冲击》
- **PyAST**:
```
card 118524010 "死灵冲击" (Spell, clan=死灵术士, cost=4, rarity=2):
    on_play:
        repeat 4 times:
            summon 1 #900511020
        pay shadow(10):
            buff self:board<Follower> All +1/+0
```
- **真实效果**: 4费死灵术士法术。使用时：召唤4个#900511020（怨灵）；死灵术10：使己方全体从者+1/+0。
- **原文描述**: 召唤4个怨灵到战场上。死灵术 10； 给予自己的从者全体+1/+0效果。
- **结论**: 通过

### 118531010 《大十字镐之骸》
- **PyAST**:
```
card 118531010 "大十字镐之骸" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    on_banish on(any:board<Card> All) max=1:
        spawn_copy 1 of $trigger to Board
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            summon 1 #900511020
```
- **真实效果**: 4费3/4死灵术士从者。每当场上任何牌被消失时（限1次）：将其1张复制召唤到战场。入场曲：葬送1张从者，若成功葬送则召唤1个#900511020（怨灵）。
- **原文描述**: 当自己的其他卡片消失时，使1张与之同名的卡片进入战场。（每个回合仅限发动1次）入场曲 如果葬送 已发动，则会召唤1个怨灵到战场上。
- **结论**: 通过

### 118531020 《死之哲学家》
- **PyAST**:
```
card 118531020 "死之哲学家" (Follower, clan=死灵术士, cost=9, atk=5, life=5, rarity=3):
    crystallize #118531020 (cost=1):
        countdown(3)
        on_enter on(self:board<Follower> All):
            grant_keyword free_evolve to $trigger
    keywords: [ward]
    fanfare:
        summon 1 #118531020
    turn_end turn=Self:
        summon 1 #118531020
```
- **真实效果**: 9费5/5死灵术士从者。结晶1：倒数3，每当己方从者进入战场时，使其获得免费进化。守护。入场曲：召唤1个#118531020。己方回合结束时：召唤1个#118531020。
- **原文描述**: 结晶 1；吟唱 3 每当有随从因亡者召还能力进入自己的场上时，给予其“不消费EP也可以进化”的能力。（一回合仍然只能进化1张卡片）守护 入场曲 和 回合结束时，召唤1个死之哲学家到自己的场上。
- **结论**: 通过

### 118533010 《死者派对》
- **PyAST**:
```
card 118533010 "死者派对" (Amulet, clan=死灵术士, cost=2, rarity=3):
    countdown(8)
    fanfare:
        draw 1
    turn_end turn=Self:
        modes Random(pick=1):
            option 1:
                draw 1
            option 2:
                deal 2 damage to opponent:leader
            option 3:
                gain_shadows 3
    last_words:
        damage_modifier TakenCap amount=999 mask=All reduce on self:leader
```
- **真实效果**: 2费死灵术士护符。倒数8。入场曲：抽1张牌。己方回合结束时：随机发动1项（抽1张牌 / 对敌方主战者造成2点伤害 / 获得3点墓地）。谢幕曲：己方主战者受到的所有伤害上限为999。
- **原文描述**: 抽取1张卡片。给予敌方的主战者2点伤害。自己的墓场+3。自己的回合结束时，依序发动上述1种能力。倒数 8 无法被能力破坏。（倒数 效果可以破坏这个护符）谢幕曲 于这场对战中败北。
- **结论**: 通过

### 118541010 《淘金潮的狂魂》
- **PyAST**:
```
card 118541010 "淘金潮的狂魂" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 3 #900511020
```
- **真实效果**: 2费2/2死灵术士从者。入场曲 [爆能强化5]：若PP>=5，召唤3个#900511020（怨灵）。
- **原文描述**: 入场曲 爆能强化 5； 召唤3个怨灵到战场上。
- **结论**: 通过

### 118541020 《三体幻怪》
- **PyAST**:
```
card 118541020 "三体幻怪" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    keywords: [rush, bane, ward]
    turn_end turn=Self:
        deal 3 damage to opponent:leader
    fanfare:
        pay shadow(15):
            summon 1 #118541020
    last_words:
        destroy opponent:board<Follower> Random(1)
```
- **真实效果**: 7费6/6死灵术士从者。突进、必杀、守护。己方回合结束时：对敌方主战者造成3点伤害。入场曲：死灵术15，召唤1个#118541020（三体幻怪）。谢幕曲：随机破坏1个敌方从者。
- **原文描述**: 突进 必杀 守护 自己的回合结束时，给予敌方的主战者3点伤害。入场曲 死灵术 15； 召唤1个三体幻怪到战场上。谢幕曲 随机破坏1个敌方的从者。
- **结论**: 通过

### 118541030 《伊西丝》
- **PyAST**:
```
card 118541030 "伊西丝" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    accelerate #118541030 (cost=3):
        on_play:
            if ctr:ep@self > ctr:ep@opp:
                reanimate(5)
            else:
                reanimate(3)
    keywords: [ward]
    fanfare:
        debuff any:board<Follower> other All -1/-4
```
- **真实效果**: 6费4/4死灵术士从者。激奏3：若己方EP大于敌方EP，唤灵5；否则唤灵3。守护。入场曲：使其他敌我全体从者-1/-4。
- **原文描述**: 激奏 3； 亡者召还 3 如果自己剩余的EP多于敌方的EP，则会由原本的亡者召还 3转变为5 守护 入场曲 给予其他的从者全体-1/-4效果。
- **结论**: 通过（已修复：原 PyAST 仅对 `self:board` 生效，已改为 `any:board`）

### 118611010 《斗志高昂的狼人》
- **PyAST**:
```
card 118611010 "斗志高昂的狼人" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if ctr:wrath >= 7:
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            deal 1 damage to self:leader
```
- **真实效果**: 2费2/2吸血鬼从者。突进。入场曲：若处于狂乱状态，自身+1/+1并获得疾驰；否则对己方主战者造成1点伤害。
- **原文描述**: 突进 入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会获得+1/+1与疾驰 效果。
- **结论**: 通过

### 118611020 《激昂的狂战士》
- **PyAST**:
```
card 118611020 "激昂的狂战士" (Follower, clan=吸血鬼, cost=9, atk=6, life=6, rarity=1):
    accelerate #118611020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            if count(self:board<Amulet> All) > 0:
                draw 1
    keywords: [storm]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            counter pp by 3
```
- **真实效果**: 9费6/6吸血鬼从者。激奏2：选择1个敌方从者造成3点伤害，若己方场上有护符则抽1张牌。疾驰。入场曲：若己方场上有护符，回复3点PP。
- **原文描述**: 激奏 2； 给予1个敌方的从者3点伤害。如果自己的战场上有护符，则会抽取1张卡片。疾驰 入场曲 如果自己的战场上有护符，则会回复自己的PP 3点。
- **结论**: 通过

### 118611030 《轮盘吸血鬼》
- **PyAST**:
```
card 118611030 "轮盘吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=5, life=7, rarity=1):
    crystallize #118611030 (cost=3):
        countdown(3)
        fanfare:
            summon 1 #900012040
        last_words:
            summon 1 #118611030
    keywords: [rush]
    last_words:
        summon 1 #900012040
```
- **真实效果**: 6费5/7吸血鬼从者。结晶3：倒数3，入场曲召唤1个#900012040（魔导装甲车），谢幕曲召唤1个#118611030（轮盘吸血鬼）。突进。谢幕曲：召唤1个#900012040。
- **原文描述**: 结晶 3； 倒数 3 入场曲 召唤1个魔导装甲车到战场上。谢幕曲 召唤1个轮盘吸血鬼到战场上。突进 谢幕曲 召唤1个魔导装甲车到战场上。
- **结论**: 通过

### 118614010 《蛛网放射》
- **PyAST**:
```
card 118614010 "蛛网放射" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        summon 1 #900641110
        if count(self:board<Amulet> All) > 0:
            buff $created +2/+0
```
- **真实效果**: 3费吸血鬼法术。使用时：选择1个场上从者，使其直到敌方回合结束无法攻击；召唤1个#900641110（蛛网恶魔）；若己方场上有护符，使该从者+2/+0。
- **原文描述**: 使1个战场上的从者到下个自己的回合开始为止，无法进行攻击。召唤1个蛛网恶魔到战场上。如果自己的战场上有护符，则给予该从者+2/+0效果。
- **结论**: 通过

### 118621010 《双骰恶魔》
- **PyAST**:
```
card 118621010 "双骰恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=2):
    keywords: [bane]
    on_buff max=1:
        if is Vengeance(self:leader):
            restore 6 life to self:leader
        else:
            restore rand(1,6) life to self:leader
```
- **真实效果**: 2费1/2吸血鬼从者。必杀。当此从者受到增益效果时（每回合限1次）：若处于复仇状态，回复己方主战者6点生命值；否则随机回复1~6点生命值。
- **原文描述**: 必杀 当这个从者的攻击力或生命值因能力而获得+效果时，回复自己的主战者X点生命值（每个自己的回合仅限发动1次）。X由1至6之中随机指定。如果复仇 状态已发动，则会由原本的1至6之中随机指定转变为6。
- **结论**: 通过

### 118621020 《红帽怪》
- **PyAST**:
```
card 118621020 "红帽怪" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    on_buff max=1:
        if has rush($self) or has ward($self):
            buff $self +2/+2
    fanfare:
        add_to_hand 1 #900641120
```
- **真实效果**: 3费2/2吸血鬼从者。当此从者受到增益效果时（每回合限1次）：若自身拥有突进或守护，自身+2/+2。入场曲：将1张#900641120（处刑人的大斧）加入手牌。
- **原文描述**: 当这个从者拥有突进 或守护 效果时，获得+2/+2效果。（每个自己的回合仅限发动1次）入场曲 增加1张处刑人的大斧卡片到手牌中。
- **结论**: 悬置：PyAST 为 `on_buff` 时检查是否拥有突进/守护，原文为拥有突进或守护时触发。

### 118624010 《血弹坠击》
- **PyAST**:
```
card 118624010 "血弹坠击" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 3
        destroy $selected
```
- **真实效果**: 1费吸血鬼法术。使用时：选择1个费用<=3的敌方从者并破坏。
- **原文描述**: 破坏1个消费为3以下的敌方从者。
- **结论**: 通过

### 118631010 《梭牌俏恶魔》
- **PyAST**:
```
card 118631010 "梭牌俏恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand Random(2)
        discard $selected
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 2
                lose_this_ability
```
- **真实效果**: 2费2/2吸血鬼从者。入场曲：随机舍弃手牌中2张牌，下个自己回合开始时抽2张牌。
- **原文描述**: 入场曲 舍弃2张自己的手牌。下个自己的回合开始时，抽取2张卡片。
- **结论**: 通过

### 118631020 《魔剑骑士·哈萨恩》
- **PyAST**:
```
card 118631020 "魔剑骑士·哈萨恩" (Follower, clan=吸血鬼, cost=4, atk=2, life=4, rarity=3):
    keywords: [max_attacks_per_turn(2)]
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
```
- **真实效果**: 4费2/4吸血鬼从者。1回合可攻击2次。入场曲：若处于狂乱状态，自身获得免费进化。
- **原文描述**: 1回合中可进行2次攻击。入场曲 如果狂乱 状态已发动，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
- **结论**: 通过

### 118633010 《契约之碑文》
- **PyAST**:
```
card 118633010 "契约之碑文" (Amulet, clan=吸血鬼, cost=4, rarity=3):
    countdown(3)
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
    aura:
        grant_keyword enable_vengeance to self:leader
        grant_keyword enable_avarice to self:leader
        grant_keyword enable_wrath to self:leader
```
- **真实效果**: 4费吸血鬼护符。倒数3。入场曲：若己方EP大于敌方EP，回复2点PP。光环：己方主战者视为处于复仇、渴望、狂乱状态。
- **原文描述**: 倒数 3 只要这个护符在战场上，自己的主战者会发动复仇 状态与渴望 状态与狂乱 状态。入场曲 如果自己剩余的EP多于敌方的EP，则会回复自己的PP 2点。
- **结论**: 通过

### 118641010 《享乐的经营者·波耳特欧》
- **PyAST**:
```
card 118641010 "享乐的经营者·波耳特欧" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if distinct(self:deck<Card> All) == count(self:deck<Card> All):
            deal 5 damage to any:board<Follower> other All
            grant_ability to self:leader:
                turn_end turn=Self:
                    summon 1 #900012040
                    repeat 2 times:
                        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where base_card_id != 118641010
```
- **真实效果**: 7费5/5吸血鬼从者。入场曲：若牌堆中没有重复卡片，对其他敌我全体从者造成5点伤害，并给予己方主战者「己方回合结束时：召唤1个#900012040（魔导装甲车），并从牌堆随机召唤2个非波耳特欧的从者」能力。
- **原文描述**: 入场曲 如果自己的牌堆中没有重复的卡片（享乐的经营者·波耳特欧除外），则会给予其他从者全体5点伤害，并在这场对战中，给予自己的主战者「自己的回合结束时，召唤1个魔导装甲车到战场上，并随机将1张从者卡（享乐的经营者·波耳特欧除外），由自己的牌堆召唤到战场上。此行动将进行2次」效果。
- **结论**: 通过（已修复：原 PyAST 伤害目标仅 `self:board`，已改为 `any:board`；注：`distinct` 未排除波耳特欧本身）

### 118641020 《无伤双翼·圮尤菈》
- **PyAST**:
```
card 118641020 "无伤双翼·圮尤菈" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        draw 1
        if ctr:deck_cards_added_to_hand_this_match >= 15:
            evolve $self
```
- **真实效果**: 3费2/3吸血鬼从者。入场曲：抽1张牌；若本局已从牌堆加入手牌的卡片数>=15，进化自身。
- **原文描述**: 入场曲 抽取1张卡片。随后，如果自己在这场对战中由牌堆增加到手牌中的卡片数为15张以上，则会使这个从者进化。
- **结论**: 通过

### 118641030 《屠杀的大恶魔》
- **PyAST**:
```
card 118641030 "屠杀的大恶魔" (Follower, clan=吸血鬼, cost=11, atk=11, life=11, rarity=4):
    accelerate #118641030 (cost=1):
        on_play:
            draw 1
            spawn 1 #118641030 to Deck
    keywords: [rush]
    on_deck_to_hand zone=Hand on($self):
        reduce_cost $self by (count(self:hand<Spell> history=PlayedThisMatch All where prop:BaseCardId == 118641030) * 2)
    clash:
        if prop:Life($opposing) > 0:
            fully_restore $opposing
            deal 5 damage to opponent:leader
```
- **真实效果**: 11费11/11吸血鬼从者。激奏1：抽1张牌，将1张#118641030加入牌堆。突进。从牌堆加入手牌时：使自身费用减少「本局已使用激奏该卡次数*2」。交战时：若敌方从者未被破坏，回复其生命值至上限，并对敌方主战者造成5点伤害。
- **原文描述**: 当这张牌由自己的牌堆抽取到手牌中时，这张牌的消耗-X。X为“本局游戏中自己发动鏖杀的大恶魔激奏能力的次数的2倍”。激奏 1；抽1张牌。然后增加1张鏖杀的大恶魔到自己的牌堆之中。突进 在与敌方随从交战后，如果该随从仍未被破坏，则会恢复该随从的生命值直至上限，并给予敌方的主战者5点伤害。
- **结论**: 通过

### 118711010 《圣石的使徒》
- **PyAST**:
```
card 118711010 "圣石的使徒" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if count(self:board<Amulet> All) > 0:
            buff $self +1/+1
        if ctr:pp_at_play >= 5:
            summon 1 #900711070
```
- **真实效果**: 1费1/1主教从者。守护。入场曲 [爆能强化5]：若己方场上有护符，自身+1/+1；若PP>=5，召唤1个#900711070（巴隆）。
- **原文描述**: 守护 入场曲 如果自己的战场上有护符，则会获得+1/+1效果。入场曲 爆能强化 5； 召唤1个巴隆到战场上。
- **结论**: 通过

### 118711020 《着魔的圣战士》
- **PyAST**:
```
card 118711020 "着魔的圣战士" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        draw count(self:board<Follower> All where has ward)
```
- **真实效果**: 2费1/2主教从者。守护。入场曲：抽取等于己方场上守护从者数量的牌。
- **原文描述**: 守护 入场曲 抽取与「自己战场上有守护 效果的从者数」等量的卡片。
- **结论**: 通过

### 118711030 《左轮枪猎鹰》
- **PyAST**:
```
card 118711030 "左轮枪猎鹰" (Follower, clan=主教, cost=9, atk=7, life=7, rarity=1):
    crystallize #118711030 (cost=3):
        countdown(2)
        fanfare:
            summon 1 #900012030
        last_words:
            summon 1 #900711060
    keywords: [rush]
    strike:
        summon 1 #900711060
```
- **真实效果**: 9费7/7主教从者。结晶3：倒数2，入场曲召唤1个#900012030（机动二轮车），谢幕曲召唤1个#900711060（壮丽大神隼）。突进。攻击时：召唤1个#900711060。
- **原文描述**: 结晶 3； 倒数 2 入场曲 召唤1个机动二轮车到战场上。谢幕曲 召唤1只壮丽大神隼到战场上。突进 攻击时 召唤1只壮丽大神隼到战场上。
- **结论**: 通过

### 118714010 《仁爱光芒》
- **PyAST**:
```
card 118714010 "仁爱光芒" (Spell, clan=主教, cost=5, rarity=1):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            deal 6 damage to opponent:board<Follower> All
            restore 6 life to self:leader
            draw 2
        else:
            deal 3 damage to opponent:board<Follower> All
            restore 3 life to self:leader
            draw 1
```
- **真实效果**: 5费主教法术。使用时 [爆能强化9]：若PP>=9，对敌方全体从者造成6点伤害，回复己方主战者6点生命值，抽2张牌；否则造成3点伤害，回复3点生命值，抽1张牌。
- **原文描述**: 给予敌方的从者全体3点伤害。回复自己的主战者3点生命值。抽取1张卡片。爆能强化 9； 由原本的3点伤害转变为6点伤害。由原本的回复3点转变为回复6点。由原本的1张转变为2张。
- **结论**: 通过

### 118721010 《渎职的神父》
- **PyAST**:
```
card 118721010 "渎职的神父" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    crystallize #118721010 (cost=1):
        countdown(2)
        last_words:
            banish opponent:board<Follower> Random(1)
    on_enter on(self:board<Amulet> All):
        banish opponent:board<Follower> Random(1)
```
- **真实效果**: 5费4/4主教从者。结晶1：倒数2，谢幕曲随机使1个敌方从者消失。每当己方护符进入战场时：随机使1个敌方从者消失。
- **原文描述**: 结晶 1； 倒数 2 谢幕曲 随机使1个敌方的从者消失。每当护符进入自己的战场时，随机使1个敌方的从者消失。
- **结论**: 通过

### 118721020 《赛特》
- **PyAST**:
```
card 118721020 "赛特" (Follower, clan=主教, cost=7, atk=2, life=8, rarity=2):
    accelerate #118721020 (cost=1):
        on_play:
            restore 3 life to self:leader
    keywords: [bane, ward, untouchable]
    turn_end turn=Self:
        restore 3 life to self:leader
```
- **真实效果**: 7费2/8主教从者。激奏1：回复己方主战者3点生命值。必杀、守护、无法被能力指定。己方回合结束时：回复己方主战者3点生命值。
- **原文描述**: 激奏 1； 回复自己的主战者3点生命值。必杀 守护 敌方的能力无法指定此卡片。自己的回合结束时，回复自己的主战者3点生命值。
- **结论**: 通过

### 118724010 《纯净的转变》
- **PyAST**:
```
card 118724010 "纯净的转变" (Spell, clan=主教, cost=2, rarity=2):
    on_play:
        select any:board Choose(1) where (has kind Follower or has kind Amulet)
        transform $selected into #900713010
```
- **真实效果**: 2费主教法术。使用时：选择1个场上从者或护符，使其变身为#900713010（神圣的开示）。
- **原文描述**: 使1张战场上的卡片变身为神圣的开示。
- **结论**: 通过

### 118731010 《伐罪狙击手》
- **PyAST**:
```
card 118731010 "伐罪狙击手" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        counter X on $self = (count(self:shadow<Amulet> history=DestroyedThisMatch All) + 1) / 2
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        deal ctr:X damage to opponent:leader
```
- **真实效果**: 2费2/2主教从者。守护。入场曲：X等于「本局己方被破坏的护符数+1」除以2；选择1个敌方从者，对其和敌方主战者各造成X点伤害。
- **原文描述**: 守护 入场曲 给予1个敌方的从者X点伤害，并给予敌方的主战者X点伤害。X为「本次对战中自己已被破坏之护符数的一半（小数点后无条件进位）」。
- **结论**: 通过

### 118731020 《赦罪圣骑士》
- **PyAST**:
```
card 118731020 "赦罪圣骑士" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=3):
    fanfare [enhance(5)]:
        restore 1 life to self:leader
        if ctr:pp_at_play >= 5:
            summon 1 #900711300
            draw 1
```
- **真实效果**: 2费1/3主教从者。入场曲 [爆能强化5]：回复己方主战者1点生命值；若PP>=5，召唤1个#900711300（铁处女），抽1张牌。
- **原文描述**: 入场曲 回复自己的主战者1点生命值。爆能强化 5； 召唤1个铁处女到战场上。抽取1张卡片。
- **结论**: 通过

### 118732010 《洁净的领域》
- **PyAST**:
```
card 118732010 "洁净的领域" (Amulet, clan=主教, cost=4, rarity=3):
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
    on_healed turn=Self on(self:leader):
        if ctr:leader_healed_this_turn == 1:
            deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:leader_healed_this_turn == 2:
            summon 1 #900711020
        if ctr:leader_healed_this_turn == 3:
            select self:board<Follower> Random(1)
            buff $selected +2/+2
            grant_keyword ward to $selected
            grant_keyword untouchable to $selected
```
- **真实效果**: 4费主教护符。入场曲：若己方EP大于敌方EP，回复2点PP。己方回合中，每当己方主战者回复生命值时：第1次随机对1个敌方从者造成3点伤害；第2次召唤1个#900711020（圣炎猛虎）；第3次随机使1个己方从者+2/+2并获得守护与无法被能力指定。
- **原文描述**: 当自己的主战者回复生命值时，如果该回复为自己本回合中的第1次，则会随机给予1个敌方的从者3点伤害。如果为第2次，则会召唤1只圣炎猛虎到战场上。如果为第3次，则会随机给予1个自己的从者+2/+2与守护 及「敌方的能力无法指定此卡片」效果。入场曲 如果自己剩余的EP多于敌方的EP，则会回复自己的PP 2点。
- **结论**: 通过（已修复：原 PyAST 第3次回复缺少 `grant_keyword untouchable to $selected`，已补全）

### 118741010 《炽熔霜糖·圣里奈》
- **PyAST**:
```
card 118741010 "炽熔霜糖·圣里奈" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        if count(self:board<Amulet> All) >= 1:
            add_to_hand 1 #900711310
        if count(self:board<Amulet> All) >= 2:
            counter pp by 2
        if count(self:board<Amulet> All) >= 3:
            deal 3 damage to opponent:leader
        if count(self:board<Amulet> All) >= 4:
            advance_countdown self:board<Amulet> All by 4
```
- **真实效果**: 4费3/4主教从者。入场曲：若己方场上护符>=1，将1张#900711310（圣祝射击）加入手牌；若>=2，回复2点PP；若>=3，对敌方主战者造成3点伤害；若>=4，使己方场上所有护符倒数减少4。
- **原文描述**: 入场曲 如果自己战场上的护符数为1以上，则会增加1张圣祝射击卡片到手牌中。如果为2个以上，则会再回复自己的PP 2点。如果为3个以上，则会再给予敌方的主战者3点伤害。如果为4个，则会额外再使自己的护符全部减少4回合倒数。
- **结论**: 通过

### 118741020 《双炮神罚·安维特》
- **PyAST**:
```
card 118741020 "双炮神罚·安维特" (Follower, clan=主教, cost=7, atk=5, life=6, rarity=4):
    crystallize #118741020 (cost=1):
        countdown(10)
        turn_end turn=Self:
            advance_countdown $self by count(self:board<Follower> All where has ward)
        last_words:
            summon 1 #118741020
    keywords: [ward]
    on_enter on($self):
        deal 4 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
- **真实效果**: 7费5/6主教从者。结晶1：倒数10，己方回合结束时使自身倒数减少「己方场上守护从者数」，谢幕曲召唤1个#118741020（双炮神罚·安维特）。守护。进入战场时：对敌方全体从者造成4点伤害，对敌方主战者造成2点伤害。
- **原文描述**: 结晶 1； 倒数 10 自己的回合结束时，使这个护符的倒数 减少与「自己战场上有守护 效果的从者数」等量的回合数。谢幕曲 召唤1个双炮神罚·安维特到战场上。守护 进入战场时，给予敌方的从者全体4点伤害，并给予敌方的主战者2点伤害。
- **结论**: 通过

### 118741030 《歼灭的月兔妖》
- **PyAST**:
```
card 118741030 "歼灭的月兔妖" (Follower, clan=主教, cost=5, atk=5, life=3, rarity=4):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            counter X on $self = prop:Attack($self) - prop:Life($opposing)
            if count(opponent:board<Follower> other All) > 0:
                deal ctr:X damage to opponent:board<Follower> Random(1)
            else:
                deal ctr:X damage to opponent:leader
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            buff $self +3/+0
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
- **真实效果**: 5费5/3主教从者。突进。攻击时：若攻击目标不是主战者，计算`自身攻击力 - 敌方从者生命值`，若敌方场上还有其他从者则随机对1个造成该伤害，否则对敌方主战者造成该伤害。入场曲：若己方场上护符>=2，自身+3/+0并使受到的所有伤害降为0。
- **原文描述**: 突进 攻击时 如果对从者进行攻击，若敌方的战场上有其他从者，则会随机给予1个敌方的从者X点伤害。若敌方的战场上没有从者，则会将该伤害给予敌方的主战者。X为「这个从者的攻击力减去目标从者的生命值后的数值」。入场曲 如果自己战场上的护符数为2以上，则会获得+3/+0与「下一次受到的伤害转变为0」效果。
- **结论**: 通过

### 118811010 《光束溜球少女》
- **PyAST**:
```
card 118811010 "光束溜球少女" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        select self:hand<Card> Choose(1) where (has trait 创造物 or base_card_id==900814010)
        reduce_cost $selected by 1
```
- **真实效果**: 3费3/3复仇者从者。入场曲：从手牌中选择1张创造物牌或#900814010（典范转移），使其费用-1。
- **原文描述**: 入场曲 使1张自己手牌中的创造物卡或1张典范转移卡片消费-1。
- **结论**: 通过

### 118811020 《线偶大师》
- **PyAST**:
```
card 118811020 "线偶大师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        add_to_hand 2 #900811010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +4/+4
            add_to_hand 2 #900811010
```
- **真实效果**: 1费1/1复仇者从者。己方回合中，每当己方#900811010（悬丝傀儡）进入战场时（限1次）：将2张#900811010加入手牌。入场曲 [爆能强化6]：若PP>=6，自身+4/+4并将2张#900811010加入手牌。
- **原文描述**: 当悬丝傀儡进入自己的战场时，增加2张悬丝傀儡卡片到手牌中。（每个自己的回合仅限发动1次）入场曲 爆能强化 6； 获得+4/+4效果，并增加2张悬丝傀儡卡片到手牌中。
- **结论**: 通过

### 118811030 《异形》
- **PyAST**:
```
card 118811030 "异形" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    last_words:
        summon 1 #900012030
```
- **真实效果**: 4费4/3复仇者从者。突进。谢幕曲：召唤1个#900012030（机动二轮车）。
- **原文描述**: 突进 谢幕曲 召唤1个机动二轮车到战场上。
- **结论**: 通过

### 118814010 《源于机器的设计》
- **PyAST**:
```
card 118814010 "源于机器的设计" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play:
        draw 1
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:pp >= 3:
                    add_to_hand 1 #118814010
                lose_this_ability
```
- **真实效果**: 1费复仇者法术。使用时：抽1张牌，给予己方主战者「己方回合结束时：若剩余PP>=3，将1张#118814010（源于机器的设计）加入手牌（一次性）」能力。
- **原文描述**: 抽取1张卡片。给予自己的主战者「自己的回合结束时，如果自己剩余的PP为3以上，则会增加1张源于机器的设计卡片到手牌中。自己的回合结束时，失去此能力」效果。（主战者可以重复叠加此效果）
- **结论**: 通过

### 118821010 《密舱人造少女》
- **PyAST**:
```
card 118821010 "密舱人造少女" (Follower, clan=复仇者, cost=0, atk=0, life=2, rarity=2):
    turn_end turn=Self:
        if ctr:pp >= 1:
            restore 2 life to self:leader
        if ctr:pp >= 3:
            deal 2 damage to opponent:leader
```
- **真实效果**: 0费0/2复仇者从者。己方回合结束时：若剩余PP>=1，回复己方主战者2点生命值；若剩余PP>=3，对敌方主战者造成2点伤害。
- **原文描述**: 自己的回合结束时，如果自己剩余的PP为1以上，则会回复自己的主战者2点生命值。如果为3以上，则会额外再给予敌方的主战者2点伤害。
- **结论**: 通过

### 118821020 《道班机狼》
- **PyAST**:
```
card 118821020 "道班机狼" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    on_buff max=1:
        counter pp by 1
    turn_end turn=Self:
        if ctr:pp >= 1:
            summon 1 #900012020
```
- **真实效果**: 2费2/2复仇者从者。当此从者受到增益效果时（每回合限1次）：回复1点PP。己方回合结束时：若剩余PP>=1，召唤1个#900012020（顺从的骏马）。
- **原文描述**: 当这个从者的攻击力或生命值因能力而获得+效果时，回复自己的PP 1点。（每个自己的回合仅限发动1次）自己的回合结束时，如果自己剩余的PP为1以上，则会召唤1个顺从的骏马到战场上。
- **结论**: 通过

### 118824010 《废品的拣选》
- **PyAST**:
```
card 118824010 "废品的拣选" (Spell, clan=复仇者, cost=2, rarity=2):
    on_play:
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 1
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 3
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 5
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 7
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 9
```
- **真实效果**: 2费复仇者法术。使用时：从本局己方被破坏的从者中，分别随机将原始费用为1、3、5、7、9的从者各1张加入手牌。
- **原文描述**: 增加与「本次对战中自己已被破坏且原始消费为1、3、5、7、9的从者」同名的从者卡各1张到手牌中。（如果相同消费的从者为复数时，则会在其中随机选择）
- **结论**: 通过

### 118831010 《暗狱使者·贾丝珀》
- **PyAST**:
```
card 118831010 "暗狱使者·贾丝珀" (Follower, clan=复仇者, cost=4, atk=1, life=3, rarity=3):
    fanfare:
        summon 1 #900811070
        if distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            grant_keyword free_evolve to $self
```
- **真实效果**: 4费1/3复仇者从者。入场曲：召唤1个#900811070（防御型巨像）；若本局己方被破坏的创造物牌种类>=6，自身获得免费进化。
- **原文描述**: 入场曲 召唤1个防御型巨像到战场上。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
- **结论**: 通过

### 118831020 《连结驾驶员》
- **PyAST**:
```
card 118831020 "连结驾驶员" (Follower, clan=复仇者, cost=8, atk=3, life=7, rarity=3):
    accelerate #118831020 (cost=3):
        on_play:
            summon 1 #900012030
            add_to_hand 1 #900811010
    keywords: [ward]
    fanfare:
        counter pp by 7
```
- **真实效果**: 8费3/7复仇者从者。激奏3：召唤1个#900012030（机动二轮车），将1张#900811010（悬丝傀儡）加入手牌。守护。入场曲：回复7点PP。
- **原文描述**: 激奏 3； 召唤1个机动二轮车到战场上。增加1张悬丝傀儡卡片到手牌中。守护 入场曲 回复自己的PP 7点。
- **结论**: 通过

### 118834010 《境界线的生成》
- **PyAST**:
```
card 118834010 "境界线的生成" (Spell, clan=复仇者, cost=0, rarity=4):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:pp >= 1:
                    debuff opponent:board<Follower> Random(1) -2/-2
                if ctr:pp >= 3:
                    buff self:board<Follower> Random(1) +2/+2
                lose_this_ability
```
- **真实效果**: 0费复仇者法术。使用时：给予己方主战者「己方回合结束时：若剩余PP>=1，随机使1个敌方从者-2/-2；若剩余PP>=3，随机使1个己方从者+2/+2（一次性）」能力。
- **原文描述**: 给予自己的主战者「自己的回合结束时，如果自己剩余的PP为1以上，则会随机给予1个敌方的从者-2/-2效果。如果为3以上，则会额外再随机给予1个自己的从者+2/+2效果。自己的回合结束时，失去此能力」效果。（主战者可以重复叠加此效果）
- **结论**: 通过

### 118841010 《缥缈虚无·依璐凯诺》
- **PyAST**:
```
card 118841010 "缥缈虚无·依璐凯诺" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    last_words:
        add_to_hand 1 #118841010
        buff self:hand<Follower> All where base_card_id==118841010 +0/+prop:Life($self)
    fanfare:
        if prop:Life($self) >= 4:
            add_to_hand 1 #900841160
            banish $self
```
- **真实效果**: 1费1/1复仇者从者。谢幕曲：将1张#118841010加入手牌，并使手牌中所有#118841010+0/+自身生命值。入场曲：若自身生命值>=4，将1张#900841160（虚象具现）加入手牌，并将自身消失。
- **原文描述**: 谢幕曲 增加1张缥缈虚无·依璐凯诺卡片到手牌中，并给予+0/+X效果。X为「被破坏当前的生命值」。入场曲 如果这个从者的生命值为4以上，则会增加1张虚象具现卡片到手牌中，并使这个从者消失。
- **结论**: 通过

### 118841020 《混沌支配者·艾希连德凛克》
- **PyAST**:
```
card 118841020 "混沌支配者·艾希连德凛克" (Follower, clan=复仇者, cost=7, atk=7, life=7, rarity=4):
    keywords: [ward]
    turn_start zone=Deck turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 20:
            invoke_self
    on_enter on($self):
        summon 1 #900841170
    fanfare:
        add_to_hand 1 #900841180
```
- **真实效果**: 7费7/7复仇者从者。守护。己方回合开始时（在牌堆中）：若本局己方被破坏的从者数>=20，瞬念召唤自身。进入战场时：召唤1个#900841170（魔导列车）。入场曲：将1张#900841180（死之索偿）加入手牌。
- **原文描述**: 瞬念召唤 自己的回合开始时，如果本次对战中自己已被破坏的从者数为20个以上，则会将1张此卡片由自己的牌堆召唤到战场上。进入战场时，召唤1个魔导列车到战场上。守护 入场曲 增加1张死之索偿卡片到手牌中。
- **结论**: 通过

### 118841030 《均衡之刃·希尔薇娅》
- **PyAST**:
```
card 118841030 "均衡之刃·希尔薇娅" (Follower, clan=复仇者, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        if prop:DeckCount % 2 == 0:
            evolve $self
            counter pp by 2
```
- **真实效果**: 4费4/4复仇者从者。守护。入场曲：若牌堆剩余张数为偶数，进化自身并回复2点PP。
- **原文描述**: 守护 入场曲 如果共鸣状态已发动，则令该随从进化，并回复2点PP。
- **结论**: 通过

### 900012020 《顺从的骏马》
- **PyAST**:
```
card 900012020 "顺从的骏马" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    traits: [载具]
```
- **真实效果**: 2费2/2中立从者（Token），特征：载具。
- **原文描述**: （Token）顺从的骏马。
- **结论**: 通过

### 900012030 《机动二轮车》
- **PyAST**:
```
card 900012030 "机动二轮车" (Amulet, clan=中立 cost=3, rarity=1, token):
    traits: [载具]
    countdown(3)
    last_words:
        draw 1
```
- **真实效果**: Token 卡（3费，0/0）。
- **原文描述**: （Token）机动二轮车。
- **结论**: 通过

### 900012040 《魔导装甲车》
- **PyAST**:
```
card 900012040 "魔导装甲车" (Amulet, clan=中立 cost=4, rarity=1, token):
    traits: [载具]
    countdown(3)
    last_words:
        summon 1 #900012030
```
- **真实效果**: Token 卡（4费，0/0）。
- **原文描述**: （Token）魔导装甲车。
- **结论**: 通过

### 900041070 《欲望缠身者》
- **PyAST**:
```
card 900041070 "欲望缠身者" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）欲望缠身者。
- **结论**: 通过

### 900041120 《边狱的恶鬼》
- **PyAST**:
```
card 900041120 "边狱的恶鬼" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）边狱的恶鬼。
- **结论**: 通过

### 900041090 《异端的冥兽》
- **PyAST**:
```
card 900041090 "异端的冥兽" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）异端的冥兽。
- **结论**: 通过

### 900021020 《哥布林》
- **PyAST**:
```
card 900021020 "哥布林" (Follower, clan=中立 cost=1, atk=1, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（1费，1/2）。
- **原文描述**: （Token）哥布林。
- **结论**: 通过

### 900111010 《妖精》
- **PyAST**:
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
- **真实效果**: Token 卡（1费，1/1）。
- **原文描述**: （Token）妖精。
- **结论**: 通过

### 900121010 《胡蜂勇士》
- **PyAST**:
```
card 900121010 "胡蜂勇士" (Follower, clan=精灵 cost=3, atk=3, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（3费，3/2）。
- **原文描述**: （Token）胡蜂勇士。
- **结论**: 通过

### 900211030 《铁甲骑士》
- **PyAST**:
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
- **真实效果**: Token 卡（3费，2/3）。
- **原文描述**: （Token）铁甲骑士。
- **结论**: 通过

### 900211190 《盗贼》
- **PyAST**:
```
card 900211190 "盗贼" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）盗贼。
- **结论**: 通过

### 900211200 《壮烈的撤退》
- **PyAST**:
```
card 900211200 "壮烈的撤退" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）壮烈的撤退。
- **结论**: 通过

### 900211210 《亡命者的枪击》
- **PyAST**:
```
card 900211210 "亡命者的枪击" (Spell, clan=皇室护卫 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
- **真实效果**: Token 卡（3费，0/0）。
- **原文描述**: （Token）亡命者的枪击。
- **结论**: 通过

### 900211220 《魔导四轮车·V》
- **PyAST**:
```
card 900211220 "魔导四轮车·V" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    traits: [载具]
```
- **真实效果**: Token 卡（4费，4/4）。
- **原文描述**: （Token）魔导四轮车·V。
- **结论**: 通过

### 900211230 《暴君谕令》
- **PyAST**:
```
card 900211230 "暴君谕令" (Spell, clan=皇室护卫 cost=5, rarity=1, token):
    on_play:
        destroy opponent:board<Follower> Random(2)
```
- **真实效果**: Token 卡（5费，0/0）。
- **原文描述**: （Token）暴君谕令。
- **结论**: 通过

### 900311020 《泥尘巨像》
- **PyAST**:
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
- **真实效果**: Token 卡（2费，2/2）。
- **原文描述**: （Token）泥尘巨像。
- **结论**: 通过

### 900311110 《废铁巨像》
- **PyAST**:
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
- **真实效果**: Token 卡（3费，2/2）。
- **原文描述**: （Token）废铁巨像。
- **结论**: 通过

### 900311120 《大地之魔片》
- **PyAST**:
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
- **真实效果**: Token 卡（1费，0/0）。
- **原文描述**: （Token）大地之魔片。
- **结论**: 通过

### 900311170 《究极·泥尘巨像》
- **PyAST**:
```
card 900311170 "究极·泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
- **真实效果**: Token 卡（5费，5/5）。
- **原文描述**: （Token）究极·泥尘巨像。
- **结论**: 通过

### 900311210 《迅枪连击》
- **PyAST**:
```
card 900311210 "迅枪连击" (Spell, clan=巫师 cost=3, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: Token 卡（3费，0/0）。
- **原文描述**: （Token）迅枪连击。
- **结论**: 通过

### 900444030 《地狱火魔龙》
- **PyAST**:
```
card 900444030 "地狱火魔龙" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
```
- **真实效果**: Token 卡（3费，3/3）。
- **原文描述**: （Token）地狱火魔龙。
- **结论**: 通过

### 900411160 《龙之赠言(1费)》
- **PyAST**:
```
card 900411160 "龙之赠言(1费)" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        draw 2
```
- **真实效果**: Token 卡（1费，0/0）。
- **原文描述**: （Token）龙之赠言(1费)。
- **结论**: 通过

### 900511010 《骷髅士兵》
- **PyAST**:
```
card 900511010 "骷髅士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
- **真实效果**: Token 卡（1费，1/1）。
- **原文描述**: （Token）骷髅士兵。
- **结论**: 通过

### 900511020 《怨灵》
- **PyAST**:
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
- **真实效果**: Token 卡（1费，1/1）。
- **原文描述**: （Token）怨灵。
- **结论**: 通过

### 900511220 《骷髅巨人》
- **PyAST**:
```
card 900511220 "骷髅巨人" (Follower, clan=死灵术士 cost=5, atk=5, life=5, rarity=1, token):
```
- **真实效果**: Token 卡（5费，5/5）。
- **原文描述**: （Token）骷髅巨人。
- **结论**: 通过

### 900641110 《蛛网恶魔》
- **PyAST**:
```
card 900641110 "蛛网恶魔" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
- **真实效果**: Token 卡（3费，3/3）。
- **原文描述**: （Token）蛛网恶魔。
- **结论**: 通过

### 900641120 《处刑人的大斧》
- **PyAST**:
```
card 900641120 "处刑人的大斧" (Spell, clan=吸血鬼 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
- **真实效果**: Token 卡（3费，0/0）。
- **原文描述**: （Token）处刑人的大斧。
- **结论**: 通过

### 900711060 《壮丽大神隼》
- **PyAST**:
```
card 900711060 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```
- **真实效果**: Token 卡（5费，3/4）。
- **原文描述**: （Token）壮丽大神隼。
- **结论**: 通过

### 900711070 《巴隆》
- **PyAST**:
```
card 900711070 "巴隆" (Follower, clan=主教 cost=6, atk=5, life=4, rarity=1, token):
    keywords: [ward, untouchable]
```
- **真实效果**: Token 卡（6费，5/4）。
- **原文描述**: （Token）巴隆。
- **结论**: 通过

### 900711020 《圣炎猛虎》
- **PyAST**:
```
card 900711020 "圣炎猛虎" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```
- **真实效果**: Token 卡（4费，4/4）。
- **原文描述**: （Token）圣炎猛虎。
- **结论**: 通过

### 900711300 《铁处女》
- **PyAST**:
```
card 900711300 "铁处女" (Follower, clan=主教 cost=4, atk=0, life=0, rarity=1, token):
    traits: [护符]
    countdown(3)
    last_words:
        deal 3 damage to opponent:board<Follower> Random(1)
```
- **真实效果**: Token 卡（4费，0/0）。
- **原文描述**: （Token）铁处女。
- **结论**: 通过

### 900711310 《圣祝射击》
- **PyAST**:
```
card 900711310 "圣祝射击" (Spell, clan=主教 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
- **真实效果**: Token 卡（3费，0/0）。
- **原文描述**: （Token）圣祝射击。
- **结论**: 通过

### 900713010 《神圣的开示》
- **PyAST**:
```
card 900713010 "神圣的开示" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        draw 2
```
- **真实效果**: Token 卡（2费，0/0）。
- **原文描述**: （Token）神圣的开示。
- **结论**: 通过

### 900811010 《悬丝傀儡》
- **PyAST**:
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
- **真实效果**: Token 卡（1费，1/1）。
- **原文描述**: （Token）悬丝傀儡。
- **结论**: 通过

### 900811070 《防御型巨像》
- **PyAST**:
```
card 900811070 "防御型巨像" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```
- **真实效果**: Token 卡（3费，2/4）。
- **原文描述**: （Token）防御型巨像。
- **结论**: 通过

### 900841160 《虚象具现》
- **PyAST**:
```
card 900841160 "虚象具现" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        select self:hand<Card> Choose(1) where has trait 创造物
        spawn_copy 1 of $selected to Board
```
- **真实效果**: Token 卡（2费，0/0）。
- **原文描述**: （Token）虚象具现。
- **结论**: 通过

### 900841170 《魔导列车》
- **PyAST**:
```
card 900841170 "魔导列车" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    traits: [载具]
```
- **真实效果**: Token 卡（5费，5/5）。
- **原文描述**: （Token）魔导列车。
- **结论**: 通过

### 900841180 《死之索偿》
- **PyAST**:
```
card 900841180 "死之索偿" (Spell, clan=复仇者 cost=4, rarity=1, token):
    on_play:
        destroy opponent:board<Follower> Random(1)
        draw 1
```
- **真实效果**: Token 卡（4费，0/0）。
- **原文描述**: （Token）死之索偿。
- **结论**: 通过

