# BOS 苍空骑翔 · 进化后效果补全与审阅

> 进度：88 / 88（通过 83 / 错误 5 / 悬置 0）

---

### 109221020 《冷酷佣兵·路西乌斯》
**PyAST**
```
card 109221020 "冷酷佣兵·路西乌斯" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 3/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 109721010 《天谴神父》
**PyAST**
```
card 109721010 "天谴神父" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=2, evolved_attack=1, evolved_life=1):
    evolve:
        select opponent:board<Card> Choose(1)
        destroy $selected
```
**真实效果**
进化后 1/1（非标准身材，`evolved_attack=1, evolved_life=1`）。进化时，选择并破坏1个敌方场上的随从或护符。
**原文描述**
进化后 1/1：进化时 破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 109731020 《天象之风·佩德拉》
**PyAST**
```
card 109731020 "天象之风·佩德拉" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword not_be_attacked to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 3/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 109541030 《格莫瑞》
**PyAST**
```
card 109541030 "格莫瑞" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve self:board<Follower> other All where (not is Evolved)
    turn_end turn=Self:
        grant_ability to self:board<Follower> All where is Evolved:
            last_words:
                draw 1
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留进化前的回合结束时常驻效果：自己的回合结束时，给予自己场上全体已进化的随从「谢幕曲：抽取1张卡牌」效果。
**原文描述**
进化后 3/3：自己的回合结束时，给予全部自己进化后的随从「谢幕曲 抽取1张卡牌」效果。
**结论**
通过

---

### 109031010 《苍蓝少女·露莉亚》
**PyAST**
```
card 109031010 "苍蓝少女·露莉亚" (Follower, clan=中立, cost=2, atk=1, life=1, rarity=3):
    fanfare [enhance(8)]:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if ctr:pp_at_play >= 8:
            tutor self:deck<Follower> Random(1) where (has clan 中立 and prop:Cost >= 7)
            counter pp by 7
```
**真实效果**
进化后 3/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 109211030 《大商人》
**PyAST**
```
card 109211030 "大商人" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            draw 5 - count(self:hand All)
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109311010 《黑魔女·安娜》
**PyAST**
```
card 109311010 "黑魔女·安娜" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    last_words:
        if $self is Evolved:
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/3（标准 +2/+2）。进化后谢幕曲变为：随机给予1个敌方随从3点伤害。
**原文描述**
进化后 4/3：谢幕曲 随机给予1个敌方的随从3点伤害。
**结论**
通过

---

### 109521020 《心眼的双葬女·灰淑女》
**PyAST**
```
card 109521020 "心眼的双葬女·灰淑女" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=2):
    keywords: [drain]
    evolve:
        reanimate(2)
```
**真实效果**
进化后 3/5（标准 +2/+2）。保留【虹吸】；进化时发动亡者召还 2。
**原文描述**
进化后 3/5：虹吸 进化时 亡者召还 2
**结论**
通过

---

### 109711020 《风之僧侣·海森》
**PyAST**
```
card 109711020 "风之僧侣·海森" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1, evolved_attack=5, evolved_life=4):
    keywords: [ward]
    on_evolve:
        remove_keyword ward from $self
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。这个随从进化时，移除自身的【守护】关键词（进化后没有守护效果）。
**原文描述**
进化后 5/4：（没有守护效果）
**结论**
通过

---

### 109511020 《禁咒的恋人·萨鲁南》
**PyAST**
```
card 109511020 "禁咒的恋人·萨鲁南" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        pay shadow(6):
            select opponent:board<Follower> Choose(1)
            silence $selected
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109111020 《香格里拉妖精》
**PyAST**
```
card 109111020 "香格里拉妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select self:board<Follower> other Choose(1)
            buff $selected +1/+2
            restore 3 life to self:leader
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109621010 《双石恶魔》
**PyAST**
```
card 109621010 "双石恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    choice: #900623030
    choice: #900623040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900623030 or base_card_id==900623040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 109411010 《屠龙少女》
**PyAST**
```
card 109411010 "屠龙少女" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    strike:
        if prop:Attack($opposing) >= 5:
            grant_keyword bane to $self
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前能力：攻击时，如果对攻击力为5以上的随从进行攻击，则获得【毁灭】效果。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 109731010 《圣光牧师·萝蕾娜》
**PyAST**
```
card 109731010 "圣光牧师·萝蕾娜" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
进化后 4/4（标准 +2/+2），尚未补全进化时抉择效果。
**原文描述**
进化后 4/4：·萝蕾娜的圣水 ·萝蕾娜的铁拳 进化时 增加1张抉择 所指定的卡牌到手牌中。
**结论**
错误（卡池缺口）：进化时抉择的“萝蕾娜的铁拳”未收录于 pack.json（仅“萝蕾娜的圣水”#900711270 在 sv1-fth 中）。

---

### 109841020 《小小布偶师·洛可可》
**PyAST**
```
card 109841020 "小小布偶师·洛可可" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900841040
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109811020 《古代机械兵》
**PyAST**
```
card 109811020 "古代机械兵" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=1):
    on_enter on(self:board<Follower> All where has trait 创造物):
        grant_keyword ward to $self
```
**真实效果**
进化后 3/6（标准 +2/+2）。保留进化前能力：当创造物随从进入自己的战场时，自身获得【守护】。
**原文描述**
进化后 3/6：与进化前能力相同。
**结论**
通过

---

### 109611010 《艳丽的魅魔》
**PyAST**
```
card 109611010 "艳丽的魅魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #900611010
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109541010 《幽想的少女·菲莉》
**PyAST**
```
card 109541010 "幽想的少女·菲莉" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if prop:TurnIndex >= 10:
            burial_rite 2 -> $buried
        if count($buried) >= 2:
            grant_keyword max_attacks_per_turn(3) to self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109421020 《小小幼龙》
**PyAST**
```
card 109421020 "小小幼龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    choice: #900421010 if ctr:pp >= 7
    choice: #900421020 if ctr:pp >= 7
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109641010 《狂恋的华铠·薇拉》
**PyAST**
```
card 109641010 "狂恋的华铠·薇拉" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    evolve:
        grant_ability to $self [dur=UntilStartOfOwnTurn]:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
        damage_modifier TakenDelta amount=2 mask=All reduce on $self [dur=UntilStartOfOwnTurn]
```
**真实效果**
进化后 4/4（标准 +2/+2）。进化时，到下个自己的回合开始为止给予自身光环「自己的主战者受到的伤害皆转变为0」（随自身离场而失效），并到下个自己的回合开始为止给予自身「受到的伤害-2」效果。
**原文描述**
进化后 4/4：进化时 到下个自己的回合开始为止，给予自己的主战者「自己的主战者受到的伤害皆转变为0」效果。此能力在这个随从离场时失效。到下个自己的回合开始为止，给予这个随从「受到的伤害-2」效果。
**结论**
通过

---

### 109041020 《传奇剑斗士》
**PyAST**
```
card 109041020 "传奇剑斗士" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    on_evolve on(self:board<Follower> other All):
        grant_keyword max_attacks_per_turn(2) to $self
    on_play on(self:hand<Spell> All):
        grant_keyword bane to $self
    on_play on(self:hand<Amulet> All):
        grant_keyword rush to $self
    turn_start turn=Self:
        if has max_attacks_per_turn($self) and has bane($self) and has rush($self):
            buff $self +8/+8
```
**真实效果**
进化后 4/4（标准 +2/+2）。保留进化前全部能力（其他友方随从进化获得1回合2次攻击、己方使用法术获得毁灭、己方使用护符获得突进、己方回合开始若同时拥有三者则获得+8/+8）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 109111010 《恶魔之花》
**PyAST**
```
card 109111010 "恶魔之花" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
进化后 4/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 109831010 《帕拉塞尔苏斯》
**PyAST**
```
card 109831010 "帕拉塞尔苏斯" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
进化后 4/4（标准 +2/+2），尚未补全进化时抉择效果。
**原文描述**
进化后 4/4：·防御型巨像 ·攻击型巨像 进化时 增加1张抉择 所指定的卡牌到手牌中。
**结论**
错误（卡池缺口）：进化时抉择的“防御型巨像”未收录于 pack.json（仅“攻击型巨像”#900811090 在 sv1-basic 中）。

---

### 109531020 《降魔制御者·妲涅雅》
**PyAST**
```
card 109531020 "降魔制御者·妲涅雅" (Follower, clan=死灵术士, cost=2, atk=3, life=1, rarity=3):
    clash:
        deal 1 damage to $opposing
    evolve:
        grant_ability to self:board<Follower> other All:
            clash:
                deal 1 damage to $opposing
```
**真实效果**
进化后 5/3（标准 +2/+2）。保留「交战时给予交战的敌方随从1点伤害」；进化时，给予自己的其他随从全体「交战时给予交战的敌方随从1点伤害」效果。
**原文描述**
进化后 5/3：交战时 给予与这个随从交战的敌方随从1点伤害。 进化时 给予自己的其他随从全体「交战时 给予与这个随从交战的敌方随从1点伤害」效果。
**结论**
通过

---

### 109521010 《怪物少女·芙兰》
**PyAST**
```
card 109521010 "怪物少女·芙兰" (Follower, clan=死灵术士, cost=3, atk=0, life=1, rarity=2):
    choice: #900521030
    choice: #900524010
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 1 #900521030
            add_to_hand 1 #900524010
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900521030 or base_card_id==900524010)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 2/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 2/3：(无效果)
**结论**
通过

---

### 109721020 《星迹的朝圣者·苏菲雅》
**PyAST**
```
card 109721020 "星迹的朝圣者·苏菲雅" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2, evolved_attack=2, evolved_life=3):
    evolve:
        if count(self:cemetery<Follower> history=DestroyedThisTurn All) > 0:
            spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisTurn Random(1) to Board
```
**真实效果**
进化后 2/3（非标准身材，`evolved_attack=2, evolved_life=3`）。进化时，如果本回合中已有自己的随从被破坏，则随机选择其中1个并召唤1个同名随从到战场上。
**原文描述**
进化后 2/3：进化时 如果本回合中已有自己的随从被破坏，则会召唤1个与之同名的随从到战场上。 （如果本回合中已被破坏的随从为复数时，则会随机在其中选择1个）
**结论**
通过

---

### 109221010 《娇小的圣骑士·夏绿蒂》
**PyAST**
```
card 109221010 "娇小的圣骑士·夏绿蒂" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
    evolve:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留【守护】；进化时，到敌方回合结束为止，使自己的随从全体受到来自随从、法术、护符及主战者能力的伤害转变为0。
**原文描述**
进化后 4/5：守护 进化时 到敌方的回合结束为止，给予自己的随从全体「随从、法术、护符，及主战者的能力给予的伤害皆转变为0」效果。
**结论**
通过

---

### 109131010 《高贵的猫姊妹·暹罗与暹玛》
**PyAST**
```
card 109131010 "高贵的猫姊妹·暹罗与暹玛" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=3):
    choice: #900134010
    choice: #900134020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900134010 or base_card_id==900134020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 109811010 《清新的铳士·洁西卡》
**PyAST**
```
card 109811010 "清新的铳士·洁西卡" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 复仇者
        buff $selected +1/+0
        grant_keyword taunt_only_me to $selected
```
**真实效果**
进化后 5/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 109211010 《暗影执法者·塔妮亚》
**PyAST**
```
card 109211010 "暗影执法者·塔妮亚" (Follower, clan=皇家护卫, cost=3, atk=3, life=1, rarity=1):
    keywords: [ambush, bane]
```
**真实效果**
进化后 5/3（标准 +2/+2）。保留【潜行】与【毁灭】。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 109631030 《基塔布利鲁》
**PyAST**
```
card 109631030 "基塔布利鲁" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=3):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9 and prop:Life(self:leader) <= 19:
            set_stats $self to (20 - prop:Life(self:leader))/(20 - prop:Life(self:leader))
    evolve:
        if prop:Life(self:leader) <= 2:
            grant_keyword storm to $self
```
**真实效果**
进化后 4/5（标准 +2/+2）。进化时，如果自己的主战者生命值为2以下，则自身获得【疾驰】。
**原文描述**
进化后 4/5：进化时 如果自己的主战者生命值为2以下，则会获得疾驰 效果。
**结论**
通过

---

### 109711010 《内向的月兔妖》
**PyAST**
```
card 109711010 "内向的月兔妖" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+0
            grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    turn_end turn=Self:
        restore 2 life to $self
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留回合结束效果：自己的回合结束时，回复自身2点生命值。
**原文描述**
进化后 4/5：自己的回合结束时，回复这个随从2点生命值。
**结论**
通过

---

### 109321020 《未完的炼金术师·克拉莉丝》
**PyAST**
```
card 109321020 "未完的炼金术师·克拉莉丝" (Follower, clan=巫师, cost=3, atk=3, life=1, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        silence $selected
```
**真实效果**
进化后 5/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 109111030 《真菌人》
**PyAST**
```
card 109111030 "真菌人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    keywords: [ambush]
```
**真实效果**
进化后 4/5（标准 +2/+2）。保留【潜行】。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 109011020 《时髦三人组·罗艾因》
**PyAST**
```
card 109011020 "时髦三人组·罗艾因" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900011010
```
**真实效果**
进化后 4/4（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 109611020 《试验品·泽赫克》
**PyAST**
```
card 109611020 "试验品·泽赫克" (Follower, clan=吸血鬼, cost=3, atk=4, life=2, rarity=1):
    evolve:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
        else:
            select opponent:board<Follower> Choose(1)
            deal 1 damage to $selected
```
**真实效果**
进化后 6/4（标准 +2/+2）。进化时，如果处于反击状态，则给予敌方随从全体与敌方主战者1点伤害；否则，给予1个敌方随从1点伤害。
**原文描述**
进化后 6/4：进化时 如果反击 状态未发动，则会给予1个敌方的随从1点伤害。如果反击 状态已发动，则会给予敌方的主战者与敌方的随从全体1点伤害。
**结论**
通过

---

### 109411030 《毒尾巨龙》
**PyAST**
```
card 109411030 "毒尾巨龙" (Follower, clan=龙族, cost=3, atk=1, life=3, rarity=1):
    keywords: [bane, ward]
    turn_start turn=Self:
        if overflow:
            remove_keyword cannot_attack from $self
        else:
            grant_keyword cannot_attack to $self
```
**真实效果**
进化后 3/5（标准 +2/+2）。保留【毁灭】【守护】与未觉醒无法攻击的约束。
**原文描述**
进化后 3/5：与进化前能力相同。
**结论**
通过

---

### 109531010 《复苏的狂战士》
**PyAST**
```
card 109531010 "复苏的狂战士" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=3):
    fanfare [enhance(5)]:
        grant_ability to $self:
            last_words:
                summon 1 #109531010
        if ctr:pp_at_play >= 5:
            grant_ability to $self:
                last_words:
                    deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/3（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 109421010 《炎足的丽姬·艾莉纱》
**PyAST**
```
card 109421010 "炎足的丽姬·艾莉纱" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        if overflow:
            grant_ability to $self:
                clash:
                    buff $self +1/+1
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留【突进】。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 109031020 《究极霸食帝·凯加》
**PyAST**
```
card 109031020 "究极霸食帝·凯加" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=3, evolved_attack=3, evolved_life=4):
```
**真实效果**
进化后 3/4（非标准身材，`evolved_attack=3, evolved_life=4`），尚未补全进化时抉择效果。
**原文描述**
进化后 3/4：·凯加的药膳料理 ·凯加的激辣料理 进化时 将1张抉择后的卡牌加入手牌。
**结论**
错误（卡池缺口）：进化时抉择的“凯加的药膳料理”未收录于 pack.json（仅“凯加的激辣料理”#900031010 在 sv1-vdc 中），已补全非标准进化身材 3/4。

---

### 109831020 《清新的枪械设计师·库库璐》
**PyAST**
```
card 109831020 "清新的枪械设计师·库库璐" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900831040
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal 2 damage to $opposing
```
**真实效果**
进化后 5/4（标准 +2/+2）。保留攻击时能力：对随从进行攻击时，在计算伤害前给予目标随从2点伤害。
**原文描述**
进化后 5/4：攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从2点伤害。
**结论**
通过

---

### 109841030 《邪恶之眼》
**PyAST**
```
card 109841030 "邪恶之眼" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=4, evolved_attack=6, evolved_life=2):
    on_resonance:
        buff $self +2/+2
    strike:
        if prop:Attack($self) >= 10:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
进化后 6/2（非标准身材，`evolved_attack=6, evolved_life=2`）。保留进化前全部能力（共鸣变化时+2/+2、攻击力10以上攻击时对敌方主战者与全体随从造成2点伤害）。
**原文描述**
进化后 6/2：与进化前能力相同。
**结论**
通过

---

### 109011010 《苍穹领路人·拉卡姆》
**PyAST**
```
card 109011010 "苍穹领路人·拉卡姆" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=1):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal 3 damage to $opposing
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留进化前能力：对随从进行攻击时，在计算伤害前给予目标随从3点伤害。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 109121010 《神箭的射手·苏提拉》
**PyAST**
```
card 109121010 "神箭的射手·苏提拉" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=2, evolved_attack=5, evolved_life=4):
    fanfare:
        draw 1
    strike if $self is Evolved:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。进化后攻击时，给予敌方随从全体1点伤害。
**原文描述**
进化后 5/4：攻击时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 109631020 《幻形的斩姬·娜鲁梅亚》
**PyAST**
```
card 109631020 "幻形的斩姬·娜鲁梅亚" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=3):
    keywords: [bane]
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if not is Vengeance(self:leader) and prop:Life(self:leader) > 10:
            deal (prop:Life(self:leader) - 10) damage to self:leader
```
**真实效果**
进化后 6/5（标准 +2/+2）。保留【毁灭】；进化时，破坏1个敌方随从，若未处于反击状态（且主战者生命大于10），则给予自己主战者伤害使其生命值转变为10。
**原文描述**
进化后 6/5：毁灭 进化时 破坏1个敌方的随从。如果反击 状态未发动，则会给予自己的主战者伤害使其生命值转变为10。
**结论**
通过

---

### 109231010 《神秘特务·蒂伊》
**PyAST**
```
card 109231010 "神秘特务·蒂伊" (Follower, clan=皇家护卫, cost=4, atk=1, life=1, rarity=3):
    choice: #900231030
    choice: #900234010
    keywords: [ambush]
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900231030 or base_card_id==900234010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/3（标准 +2/+2）。保留【潜行】。
**原文描述**
进化后 3/3：潜行
**结论**
通过

---

### 109431020 《炎龙使役者》
**PyAST**
```
card 109431020 "炎龙使役者" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #100414020
    evolve:
        add_to_hand 1 #104424010
```
**真实效果**
进化后 5/5（标准 +2/+2）。进化时，增加1张「闪光冲击」（#104424010）到手牌中。
**原文描述**
进化后 5/5：进化时 增加1张闪光冲击卡牌到手牌中。
**结论**
通过

---

### 109211020 《华美公主·汀娜》
**PyAST**
```
card 109211020 "华美公主·汀娜" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    turn_end turn=Self:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留进化前能力：自己的回合结束时，随机将1张费用为1的皇家护卫随从卡由自己的牌堆召唤到战场上。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 109821020 《坚立的钢之战士·四郎》
**PyAST**
```
card 109821020 "坚立的钢之战士·四郎" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=2):
    fanfare [enhance(8)]:
        summon 1 #100214020
        if ctr:pp_at_play >= 8:
            advance_countdown self:board<Amulet> All where base_card_id==900821030 by 3
```
**真实效果**
进化后 6/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 109611030 《恶魔之手》
**PyAST**
```
card 109611030 "恶魔之手" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 2 damage to opponent:board<Follower> Random(1)
            buff self:board<Follower> other Random(1) +2/+2
```
**真实效果**
进化后 5/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 109331020 《开辟的炼金术师·卡莉欧斯托萝》
**PyAST**
```
card 109331020 "开辟的炼金术师·卡莉欧斯托萝" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=3, evolved_attack=5, evolved_life=4):
    fanfare [enhance(8)]:
        summon 1 #900312010
        if ctr:pp_at_play >= 8:
            recover_ep 1
    evolve:
        pay earth_sigil(1):
            counter pp by 2
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。进化时消耗1层土之秘术回复自己的能量2点，缺少加入手牌的「魔创炼金」。
**原文描述**
进化后 5/4：进化时 土之秘术 增加1张魔创炼金卡牌到手牌中，并回复自己的能量 2点。
**结论**
错误（卡池缺口）：进化时土之秘术缺少衍生物卡牌“魔创炼金”（未收录于 pack.json），已补全非标准进化身材 5/4 及回复 2 点能量。

---

### 109131020 《天赋的射手·梅提拉》
**PyAST**
```
card 109131020 "天赋的射手·梅提拉" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=3, evolved_attack=5, evolved_life=4):
    clash:
        draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand All) damage to $selected
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。保留交战时抽1张牌；进化时，给予1个敌方随从与自己手牌张数等量的伤害。
**原文描述**
进化后 5/4：交战时 抽取1张卡牌。 进化时 给予1个敌方的随从与「自己的手牌张数」等量的伤害。
**结论**
通过

---

### 109521030 《冥河引路人》
**PyAST**
```
card 109521030 "冥河引路人" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=2):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/5（标准 +2/+2），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 109341030 《屠戮魔女·薇丝帕》
**PyAST**
```
card 109341030 "屠戮魔女·薇丝帕" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=4):
    accelerate #109341030 (cost=2):
        on_play:
            select opponent:board<Follower> +leader Choose(1)
            deal 1 damage to $selected
            summon 1 #113312010
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            deal 1 damage to opponent:leader
    evolve:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            buff $self +2/+2
```
**真实效果**
进化后 5/5（标准 +2/+2）。进化时，如果自己的战场上有其他随从，则破坏1个自己的其他随从，并使自身获得+2/+2。
**原文描述**
进化后 5/5：进化时 如果自己的战场上有其他随从，则会破坏1个自己的其他随从，并获得+2/+2效果。
**结论**
通过

---

### 109311020 《爱好和平的召唤师》
**PyAST**
```
card 109311020 "爱好和平的召唤师" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=1):
    accelerate #109311020 (cost=2):
        on_play:
            draw 1
    keywords: [ward]
```
**真实效果**
进化后 6/7（标准 +2/+2）。保留【守护】。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 109431010 《护国真龙·斯卡塔赫》
**PyAST**
```
card 109431010 "护国真龙·斯卡塔赫" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        if overflow:
            damage_modifier TakenDelta amount=2 mask=All reduce on self:leader
        else:
            deal 2 damage to $self
            gain_max_pp 1
```
**真实效果**
进化后 7/7（标准 +2/+2），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 109141010 《绚丽的纺织者·歌露瓦》
**PyAST**
```
card 109141010 "绚丽的纺织者·歌露瓦" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    fanfare [enhance(8)]:
        grant_ability to self:leader:
            turn_start turn=Self:
                if ctr:leader_damaged_last_turn >= 4:
                    add_to_hand 2 #900144040
                else:
                    add_to_hand 1 #900144040
        if ctr:pp_at_play >= 8:
            add_to_hand 3 #900144040
            counter pp by 3
```
**真实效果**
进化后 6/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 109511010 《忧郁的灵媒师》
**PyAST**
```
card 109511010 "忧郁的灵媒师" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=1):
    accelerate #109511010 (cost=1):
        on_play:
            summon 1 #900511020
    fanfare:
        summon 1 #900511020
```
**真实效果**
进化后 6/6（标准 +2/+2），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 109141020 《弑神猎人·塞尔文》
**PyAST**
```
card 109141020 "弑神猎人·塞尔文" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=4):
    accelerate #109141020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
        if ctr:combo >= 5:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 5/7（标准 +2/+2）。保留【守护】。
**原文描述**
进化后 5/7：守护
**结论**
通过

---

### 109811030 《恩奇杜》
**PyAST**
```
card 109811030 "恩奇杜" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if prop:DeckCount % 2 == 0:
            add_to_hand 1 #101021030
```
**真实效果**
进化后 6/6（标准 +2/+2）。保留【守护】。
**原文描述**
进化后 6/6：守护
**结论**
通过

---

### 109121020 《枯木守卫》
**PyAST**
```
card 109121020 "枯木守卫" (Follower, clan=精灵, cost=5, atk=3, life=6, rarity=2):
    keywords: [ward]
    on_buff:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 5/8（标准 +2/+2）。保留【守护】与被增益时随机对1个敌方随从造成1点伤害的能力。
**原文描述**
进化后 5/8：与进化前能力相同。
**结论**
通过

---

### 109711030 《信仰的天使像》
**PyAST**
```
card 109711030 "信仰的天使像" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=1, evolved_attack=6, evolved_life=6):
    keywords: [ward, cannot_attack]
    on_destroy turn=Self on(self:board<Amulet> All):
        evolve $self
    on_evolve:
        remove_keyword cannot_attack from $self
```
**真实效果**
进化后 6/6（非标准身材，`evolved_attack=6, evolved_life=6`）。保留【守护】；进化时移除【无法进行攻击】，因此进化后可以进行攻击。
**原文描述**
进化后 6/6：守护 （可以进行攻击）
**结论**
通过

---

### 109641030 《轰雷的贝西摩斯》
**PyAST**
```
card 109641030 "轰雷的贝西摩斯" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
        grant_ability to self:leader:
            turn_start turn=Self:
                counter pp by -3
                lose_this_ability
```
**真实效果**
进化后 8/8（标准 +2/+2），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 109231020 《翱翔的剑士》
**PyAST**
```
card 109231020 "翱翔的剑士" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=3):
    keywords: [not_be_attacked]
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        grant_keyword not_be_attacked to $trigger
```
**真实效果**
进化后 5/5（标准 +2/+2）。保留「无法对这个随从进行攻击」及每当士兵随从进入自己战场时给予其该效果的能力。
**原文描述**
进化后 5/5：能力与进化前相同。
**结论**
通过

---

### 109631010 《邪眼恶魔》
**PyAST**
```
card 109631010 "邪眼恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=4, rarity=3, evolved_attack=5, evolved_life=4):
    accelerate #109631010 (cost=2):
        on_play:
            deal 1 damage to self:leader
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    evolve:
        deal ctr:wrath damage to opponent:board<Follower> All
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。进化时，给予敌方随从全体与「本局中自己主战者于自己回合中受到伤害的次数（`ctr:wrath`）」等量的伤害。
**原文描述**
进化后 5/4：进化时 给予敌方的随从全体与「这场对战中，自己的主战者于自己的回合中受到伤害的次数」等量的伤害。
**结论**
通过

---

### 109021010 《苍天守护骑士·卡塔莉娜》
**PyAST**
```
card 109021010 "苍天守护骑士·卡塔莉娜" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=2):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
进化后 6/6（标准 +2/+2）。保留【守护】与受到4以上伤害转变为3的效果。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 109621020 《魔晶上尉·伯梅伦》
**PyAST**
```
card 109621020 "魔晶上尉·伯梅伦" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=2, evolved_attack=8, evolved_life=10):
    keywords: [ward]
    turn_start turn=Self if $self is Evolved:
        deal 3 damage to $self
```
**真实效果**
进化后 8/10（非标准身材，`evolved_attack=8, evolved_life=10`）。保留【守护】；进化后在自己的回合开始时给予自身3点伤害。
**原文描述**
进化后 8/10：守护 自己的回合开始时，给予这个随从3点伤害。
**结论**
通过

---

### 109341020 《绝望奇美拉》
**PyAST**
```
card 109341020 "绝望奇美拉" (Follower, clan=巫师, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        if ctr:spellboost >= 6:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
        if ctr:spellboost >= 9:
            counter pp by 3
        if ctr:spellboost >= 12:
            grant_keyword storm to $self
```
**真实效果**
进化后 8/8（标准 +2/+2），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 109741010 《七宝石公主·蕾菲尔》
**PyAST**
```
card 109741010 "七宝石公主·蕾菲尔" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                restore 1 life to self:board<Follower> All
```
**真实效果**
进化后 6/7（标准 +2/+2）。保留【守护】。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 109821010 《异界入侵者·巴吉里斯》
**PyAST**
```
card 109821010 "异界入侵者·巴吉里斯" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=2, evolved_attack=5, evolved_life=6):
    evolve:
        banish opponent:board<Follower> All where prop:Life <= 3
```
**真实效果**
进化后 5/6（非标准身材，`evolved_attack=5, evolved_life=6`）。进化时，使生命值为3以下的敌方随从全部消失。
**原文描述**
进化后 5/6：进化时 使生命值为3以下的敌方随从全部消失。
**结论**
通过

---

### 109341010 《神托的妖童·阿鲁鲁麦雅》
**PyAST**
```
card 109341010 "神托的妖童·阿鲁鲁麦雅" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:hand All) >= 6:
                    spellboost self:hand All by 1
                else:
                    draw 6 - count(self:hand All)
    evolve:
        if count(self:hand All) >= 6:
            spellboost self:hand All by 1
        else:
            draw 6 - count(self:hand All)
```
**真实效果**
进化后 7/7（标准 +2/+2）。进化时，如果自己手牌数为6张以上则发动魔力增幅，如果为5张以下则抽取卡牌至手牌数为6张。
**原文描述**
进化后 7/7：进化时 如果自己手牌中的卡牌张数为6以上，则会发动魔力增幅 。如果自己手牌中的卡牌张数为5以下，则会抽取卡牌至自己的手牌数为6张。
**结论**
通过

---

### 109241010 《鲜红的穿光·瑟塔》
**PyAST**
```
card 109241010 "鲜红的穿光·瑟塔" (Follower, clan=皇家护卫, cost=6, atk=6, life=5, rarity=4):
    keywords: [rush]
    strike:
        if count(self:hand<Card> All where base_card_id==900241040) == 0 and count(self:board<Follower> All where base_card_id==900241040) == 0:
            add_to_hand 1 #900241040
```
**真实效果**
进化后 8/7（标准 +2/+2）。保留【突进】与攻击时若己方战场及手牌没有不灭的群青·贝雅特丽丝则将其加入手牌的能力。
**原文描述**
进化后 8/7：与进化前能力相同。
**结论**
通过

---

### 109241030 《铁拳兽人战士》
**PyAST**
```
card 109241030 "铁拳兽人战士" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=4):
    fanfare [enhance(9)]:
        tutor self:deck<Follower> Random(1) where (has clan 皇室护卫 and base_card_id != 109241030)
        if ctr:pp_at_play >= 9:
            reduce_cost $created by 9
        else:
            reduce_cost $created by 2
    evolve:
        grant_keyword rush to self:board<Follower> other All where has clan 皇家护卫
```
**真实效果**
进化后 6/8（标准 +2/+2）。进化时，给予自己的其他皇家护卫随从全体【突进】效果。
**原文描述**
进化后 6/8：进化时 给予自己的其他皇家护卫随从全体突进 效果。
**结论**
通过

---

### 109331010 《光魔法教师·米兰》
**PyAST**
```
card 109331010 "光魔法教师·米兰" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=3):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900311050
            option 2:
                add_to_hand 1 #900311060
    evolve:
        add_to_hand 1 #900311070
```
**真实效果**
进化后 5/5（标准 +2/+2）。进化时，增加1张「马纳历亚秘术」（#900311070）到手牌中。
**原文描述**
进化后 5/5：进化时 增加1张马纳历亚秘术卡牌到手牌中。
**结论**
通过

---

### 109441030 《终战龙骑士》
**PyAST**
```
card 109441030 "终战龙骑士" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    keywords: [rush]
    strike:
        select self:hand<Card> Random(2) where (has clan 龙 and has kind Follower)
        reduce_cost $selected by 1
        buff $selected +1/+0
```
**真实效果**
进化后 7/7（标准 +2/+2）。保留【突进】与攻击时随机使手牌中2张龙族随从费用-1、攻击力+1的能力。
**原文描述**
进化后 7/7：与进化前能力相同。
**结论**
通过

---

### 109411020 《巨大长鳍鲔鱼》
**PyAST**
```
card 109411020 "巨大长鳍鲔鱼" (Follower, clan=龙族, cost=7, atk=7, life=5, rarity=1):
    last_words:
        restore 3 life to self:leader
```
**真实效果**
进化后 9/7（标准 +2/+2）。保留谢幕曲：回复自己的主战者3点生命值。
**原文描述**
进化后 9/7：与进化前能力相同。
**结论**
通过

---

### 109841010 《奋勉的俊秀·席尔瓦》
**PyAST**
```
card 109841010 "奋勉的俊秀·席尔瓦" (Follower, clan=复仇者, cost=7, atk=6, life=5, rarity=4):
    accelerate #109841010 (cost=3):
        on_play:
            select self:hand<Follower> Choose(1) where prop:BaseCost <= 3
            counter X on $self = 1
            move $selected to Board
            grant_keyword rush to $created
            grant_ability to self:leader:
                on_attack on(self:board<Follower> All) max=1:
                    deal 1 damage to opponent:leader
    keywords: [ambush]
```
**真实效果**
进化后 8/7（标准 +2/+2）。保留【潜行】。
**原文描述**
进化后 8/7：潜行
**结论**
通过

---

### 109321010 《暗黑召唤师》
**PyAST**
```
card 109321010 "暗黑召唤师" (Follower, clan=巫师, cost=7, atk=6, life=6, rarity=2):
    choice: #900321030 if prop:DeckCount <= 20
    choice: #900321040 if prop:DeckCount <= 20
    fanfare:
        if prop:DeckCount <= 20:
            select self:hand<Card> Choose(1) where (base_card_id==900321030 or base_card_id==900321040)
            move $selected to Board
```
**真实效果**
进化后 8/8（标准 +2/+2），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 109241020 《高洁的骑士·雷瑟姆》
**PyAST**
```
card 109241020 "高洁的骑士·雷瑟姆" (Follower, clan=皇家护卫, cost=8, atk=8, life=7, rarity=4):
    accelerate #109241020 (cost=2):
        on_play:
            summon 2 #900211010
    fanfare:
        grant_ability to self:leader:
            on_attack on(self:board<Follower> All):
                if count(self:board<Follower> All where prop:BaseCost == 1) == 0:
                    summon 1 #900211010
        grant_ability to self:leader:
            on_enter on(self:board<Follower> All where base_card_id==900211010):
                grant_keyword storm to $trigger
```
**真实效果**
进化后 10/9（标准 +2/+2），无进化后效果。
**原文描述**
进化后 10/9：(无效果)
**结论**
通过

---

### 109121030 《枭面巨熊》
**PyAST**
```
card 109121030 "枭面巨熊" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=2):
    keywords: [ambush]
    strike:
        if has ambush($self):
            debuff opponent:board<Follower> All -1/-0
```
**真实效果**
进化后 8/8（标准 +2/+2）。保留【潜行】及在潜行状态下攻击时给予敌方随从全体-1/-0的能力。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 109431030 《波塞冬》
**PyAST**
```
card 109431030 "波塞冬" (Follower, clan=龙族, cost=8, atk=5, life=7, rarity=3):
    accelerate #109431030 (cost=2):
        on_play:
            summon 1 #900441050
    fanfare:
        summon 2 #900441050
```
**真实效果**
进化后 7/9（标准 +2/+2），无进化后效果。
**原文描述**
进化后 7/9：(无效果)
**结论**
通过

---

### 109041010 《原初的巴哈姆特》
**PyAST**
```
card 109041010 "原初的巴哈姆特" (Follower, clan=中立, cost=9, atk=8, life=8, rarity=4):
    accelerate #109041010 (cost=7):
        on_play:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
    turn_end turn=Self:
        deal 3 damage to self:board<Follower> other All
        deal 3 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 10/10（标准 +2/+2）。保留回合结束能力：自己的回合结束时，给予其他随从全体3点伤害并给予敌方主战者1点伤害。
**原文描述**
进化后 10/10：自己的回合结束时，给予其他随从全体3点伤害，并给予敌方的主战者1点伤害。
**结论**
通过

---

### 109741020 《烈风翼神·迦楼罗》
**PyAST**
```
card 109741020 "烈风翼神·迦楼罗" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=4):
    accelerate #109741020 (cost=1):
        on_play:
            select self:board<Amulet> Choose(1)
            advance_countdown $selected by 1
    on_destroy on(self:board<Amulet> All):
        deal 3 damage to opponent:leader
    fanfare:
        advance_countdown self:board<Amulet> All by 3
```
**真实效果**
进化后 8/8（标准 +2/+2）。保留常驻触发：每当自己的护符被破坏时，给予敌方主战者3点伤害。
**原文描述**
进化后 8/8：每当自己的护符被破坏时，给予敌方的主战者3点伤害。
**结论**
通过

---

### 109141030 《噬天异种》
**PyAST**
```
card 109141030 "噬天异种" (Follower, clan=精灵, cost=9, atk=6, life=4, rarity=4):
    keywords: [storm]
    turn_end turn=Self:
        if ctr:combo >= 7:
            buff self:hand<Follower> All where base_card_id==109141030 +7/+7
```
**真实效果**
进化后 8/6（标准 +2/+2）。保留【疾驰】。
**原文描述**
进化后 8/6：疾驰
**结论**
通过

---

### 109741030 《破灭之神·切契巴瓦》
**PyAST**
```
card 109741030 "破灭之神·切契巴瓦" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=4):
    fanfare:
        discover 5 from self:deck<Amulet> distinct Random(5) offer=5 to Board where has state HasCountdown
        destroy $created
```
**真实效果**
进化后 8/8（标准 +2/+2），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 109541020 《永远的决斗者·莫迪凯》
**PyAST**
```
card 109541020 "永远的决斗者·莫迪凯" (Follower, clan=死灵术士, cost=10, atk=7, life=7, rarity=4, evolved_attack=7, evolved_life=7):
    fanfare:
        pay shadow(6):
            evolve $self
    on_reanimate:
        evolve $self
    last_words if $self is Evolved:
        summon 1 #109541020
```
**真实效果**
进化后 7/7（非标准身材，`evolved_attack=7, evolved_life=7`）。进化后谢幕曲：召唤1个永远的决斗者·莫迪凯（进化前）到战场上。
**原文描述**
进化后 7/7：谢幕曲 召唤1个永远的决斗者·莫迪凯（进化前）到战场上。
**结论**
通过

---

### 109641020 《普尔森》
**PyAST**
```
card 109641020 "普尔森" (Follower, clan=吸血鬼, cost=8, atk=6, life=7, rarity=4):
    accelerate #109641020 (cost=8):
        on_play:
            destroy self:board<Card> All -> $destroyed
            for_each in $destroyed:
                counter C on $self = prop:Cost($item)
                move self:deck<Follower> Random(1) where prop:Cost > ctr:C to Board
    keywords: [storm, bane]
```
**真实效果**
进化后 8/8（标准 +2/+2）。保留【疾驰】与【毁灭】。
**原文描述**
进化后 8/8：疾驰 毁灭
**结论**
错误：已补全进化后保留的【毁灭】关键词（keywords: [storm, bane]），但原 PyAST 卡牌头 cost=8, atk=6, life=7 与原卡(10费 6/6 -> 8/8)不符。

---

### 109441010 《伟大的调停者·佐伊》
**PyAST**
```
card 109441010 "伟大的调停者·佐伊" (Follower, clan=龙族, cost=11, atk=7, life=6, rarity=4):
    accelerate #109441010 (cost=1):
        on_play:
            draw 1
            spawn 1 #109441010 to Deck
            set_cost $created to 10
    keywords: [storm]
    fanfare:
        deal (prop:Life(self:leader) - 1) damage to self:leader
        grant_ability to self:leader [dur=UntilStartOfOwnTurn]:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
进化后 9/8（标准 +2/+2）。保留【疾驰】。
**原文描述**
进化后 9/8：疾驰
**结论**
通过
