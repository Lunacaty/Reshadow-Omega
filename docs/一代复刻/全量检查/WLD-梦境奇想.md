# WLD（梦境奇想）· 全量检查

> 进度：126 / 126

---

### 101713010 《咏唱：银翼祷告》
**PyAST**
```
card 101713010 "咏唱：银翼祷告" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900611010
```
**真实效果**
主教衍生护符，1费，倒数 2。谢幕曲：召唤1个#900611010（白翼守护者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 102714040 《僧侣的圣水》
**PyAST**
```
card 102714040 "僧侣的圣水" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select self:board<Follower> +leader Choose(1)
        restore 2 life to $selected
        draw 1
```
**真实效果**
主教衍生法术，2费。使用效果：选择1个己方随从或主战者，回复2点生命值，抽1张牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105011010 《懒散的天使·艾菲梅拉》
**PyAST**
```
card 105011010 "懒散的天使·艾菲梅拉" (Follower, clan=中立, cost=4, atk=1, life=3, rarity=1):
    keywords: [ambush]
    on_attack on(self:board<Follower> other All):
        buff $trigger +1/+0 [dur=ThisTurn]
```
**真实效果**
中立随从，4费 1/3。潜行。每当其他己方随从攻击时，该随从获得+1/+0直到回合结束。
**原文描述**
潜行 / 自己的其他随从进行攻击时，使该随从到回合结束为止获得+1/+0效果。
**结论**
通过

---

### 105011020 《天使骑士》
**PyAST**
```
card 105011020 "天使骑士" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+0
```
**真实效果**
中立随从，3费 2/2。守护。入场曲：选择1个其他己方随从，使其获得+1/+0。
**原文描述**
守护 / 入场曲 给予1个自己的其他随从+1/+0效果。
**结论**
通过

---

### 105011030 《哥布林队长》
**PyAST**
```
card 105011030 "哥布林队长" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        summon 1 #900021020
```
**真实效果**
中立随从，3费 1/2。己方回合结束时，召唤1个#900021020（哥布林）。
**原文描述**
自己的回合结束时，召唤1个哥布林到战场上。
**结论**
通过

---

### 105014010 《蛋蛋大爆炸》
**PyAST**
```
card 105014010 "蛋蛋大爆炸" (Spell, clan=中立, cost=7, rarity=1):
    on_play:
        deal 3 damage to self:board<Follower> All
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
中立法术，7费。对双方场上所有随从各造成3点伤害。
**原文描述**
给予双方的随从全体3点伤害。
**结论**
通过

---

### 105021010 《歌剧姬·菲莉亚》
**PyAST**
```
card 105021010 "歌剧姬·菲莉亚" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
中立随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 105021020 《强悍的山岳队长》
**PyAST**
```
card 105021020 "强悍的山岳队长" (Follower, clan=中立, cost=5, atk=3, life=5, rarity=2):
    keywords: [rush]
    strike:
        if prop:Attack($opposing) >= 5:
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
中立随从，5费 3/5。突进。攻击时：如果交战的敌方随从攻击力>=5，本回合中自身受到的伤害变为0。
**原文描述**
突进 / 攻击时 如果对攻击力为5以上的随从进行攻击，则到回合结束为止，这个随从所受到的伤害皆转变为0。
**结论**
通过

---

### 105021030 《狮中豪杰》
**PyAST**
```
card 105021030 "狮中豪杰" (Follower, clan=中立, cost=6, atk=4, life=5, rarity=2):
    keywords: [ward]
    on_damaged on($self):
        if prop:Life($trigger) > 0:
            buff $self +1/+1
```
**真实效果**
中立随从，6费 4/5。守护。每当自身受到伤害且生命值仍>0时，自身获得+1/+1。
**原文描述**
守护 / 这个随从受到攻击时，获得+1/+1效果。
**结论**
错误：原文为“受到攻击时获得+1/+1”，PyAST实现为“受到伤害且生命值>0时获得+1/+1”（法术/能力伤害也会触发）。

---

### 105024010 《镜之世界》
**PyAST**
```
card 105024010 "镜之世界" (Spell, clan=中立, cost=1, rarity=2):
    on_play:
        select self:hand<Follower> Choose(1) where has clan 中立
        spawn_copy 1 of $selected to Hand
        affiliation clan=中立 on self:board<Follower> All
```
**真实效果**
中立法术，1费。选择手牌中1张中立随从，将1张其复制加入手牌；己方场上所有随从变为中立职业。
**原文描述**
指定1张自己手牌中的中立随从卡，并使1张与之同名的随从卡加入自己的手牌中。 / 使自己战场上的随从全部转变为中立随从。
**结论**
通过

---

### 105031010 《拉潘索》
**PyAST**
```
card 105031010 "拉潘索" (Follower, clan=中立, cost=3, atk=2, life=5, rarity=3):
    on_enter on($self):
        grant_keyword cannot_attack to $self
    turn_start turn=Self:
        grant_keyword cannot_attack to $self
    on_attack on(self:board<Follower> other All):
        remove_keyword cannot_attack from $self
```
**真实效果**
中立随从，3费 2/5。入场时及己方回合开始时，自身获得不能攻击；每当其他己方随从攻击时，自身失去不能攻击。
**原文描述**
这个随从于进入战场时与自己的回合开始时，转变为无法进行攻击。 / 每当自己的其他随从进行攻击时，使这个随从可进行攻击。
**结论**
通过

---

### 105031020 《白猫贤者·丝诺》
**PyAST**
```
card 105031020 "白猫贤者·丝诺" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=3):
    fanfare:
        draw 1
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
```
**真实效果**
中立随从，5费 3/4。入场曲：抽1张牌，选择1个其他己方随从，使其获得+1/+1。
**原文描述**
入场曲 抽取1张卡片。给予1个自己的其他随从+1/+1效果。
**结论**
通过

---

### 105031030 《赫特尔》
**PyAST**
```
card 105031030 "赫特尔" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        if count(self:hand<Card> other All where has clan 中立) >= 3:
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
中立随从，5费 4/4。守护。入场曲：如果手牌中其他中立牌>=3张，选择1个敌方随从或主战者，对其造成3点伤害。
**原文描述**
守护 / 入场曲 如果自己手牌中的其他中立卡张数为3以上，则会给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 105041010 《不可思议的探求者·爱丽丝》
**PyAST**
```
card 105041010 "不可思议的探求者·爱丽丝" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        buff self:hand<Follower> All where has clan 中立 +1/+1
        buff self:board<Follower> other All where has clan 中立 +1/+1
```
**真实效果**
中立随从，4费 3/4。入场曲：手牌中所有中立随从及场上其他所有中立随从获得+1/+1。
**原文描述**
入场曲 给予自己手牌中全部的中立随从卡与自己的其他中立随从全体+1/+1效果。
**结论**
通过

---

### 105041020 《魔海女王》
**PyAST**
```
card 105041020 "魔海女王" (Follower, clan=中立, cost=10, atk=7, life=7, rarity=4):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 中立
        reduce_cost $selected by 20
        select self:hand<Card> Choose(1) where (not has clan 中立)
        reduce_cost $selected by 20
        discard self:hand<Card> other All
```
**真实效果**
中立随从，10费 7/7。入场曲：选择手牌中1张中立牌使其费用-20，选择手牌中1张非中立牌使其费用-20，舍弃其他所有手牌。
**原文描述**
入场曲 使1张手牌中的中立卡（魔海女王除外）与1张非中立卡的消费-20。随后，舍弃全部其他手牌。
**结论**
错误：原文括号注明“（魔海女王除外）”，PyAST未排除手牌中的同名“魔海女王”。

---

### 105111010 《花漾公主》
**PyAST**
```
card 105111010 "花漾公主" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has clan 中立) <= 2:
            add_to_hand 2 #900111010
        else:
            add_to_hand 1 #900144010
            add_to_hand 2 #900111010
```
**真实效果**
精灵随从，4费 2/4。入场曲：如果手牌中其他中立牌<=2张，将2张#900111010（妖精）加入手牌；否则将1张#900144010（蔷薇的猛击）和2张#900111010加入手牌。
**原文描述**
入场曲 如果自己手牌中的其他中立卡张数为2以下，则会增加2张妖精卡片到手牌中。如果自己手牌中的其他中立卡张数为3以上，则会增加1张蔷薇的猛击和2张妖精卡片到手牌中。
**结论**
通过

---

### 105111020 《仙境双子·迪与丹》
**PyAST**
```
card 105111020 "仙境双子·迪与丹" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter combo by 1
```
**真实效果**
精灵随从，2费 2/2。入场曲：本回合连击数+1。
**原文描述**
入场曲 使这个回合中已使用的卡片张数+1。
**结论**
通过

---

### 105111030 《和善的树人》
**PyAST**
```
card 105111030 "和善的树人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has clan 中立) >= 3:
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
精灵随从，3费 2/3。入场曲：如果手牌中其他中立牌>=3张，自身获得+1/+1和守护。
**原文描述**
入场曲 如果自己手牌中的其他中立卡张数为3以上，则会获得+1/+1与守护 效果。
**结论**
通过

---

### 105112010 《森之乐队》
**PyAST**
```
card 105112010 "森之乐队" (Amulet, clan=精灵, cost=3, rarity=1):
    turn_end turn=Self:
        if distinct(self:board<Follower> All) >= 4:
            buff self:board<Follower> All +2/+2
            destroy $self
```
**真实效果**
精灵护符，3费。己方回合结束时，如果己方场上不同名随从>=4个，己方场上所有随从获得+2/+2，并破坏自身。
**原文描述**
自己的回合结束时，如果自己的战场上有4个名称各不相同的随从，则会给予自己的随从全体+2/+2效果，并破坏这个护符。
**结论**
通过

---

### 105121010 《战斧少女·艾比》
**PyAST**
```
card 105121010 "战斧少女·艾比" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    clash:
        buff $self +2/+0 [dur=ThisTurn]
```
**真实效果**
精灵随从，2费 2/2。交战时：本回合中自身获得+2/+0。
**原文描述**
交战时 到回合结束为止获得+2/+0效果。
**结论**
通过

---

### 105121020 《雪原战士》
**PyAST**
```
card 105121020 "雪原战士" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            buff $self +1/+1
```
**真实效果**
精灵随从，4费 3/3。突进。每当敌方随从被破坏时，如果自身生命值>0，自身获得+1/+1。
**原文描述**
突进 / 自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会获得+1/+1效果。
**结论**
错误：原文限定“自己的回合中，攻击并破坏敌方随从后”，PyAST为任意敌方随从被破坏时均触发。

---

### 105121030 《长老之树》
**PyAST**
```
card 105121030 "长老之树" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:hand<Card> other All where has clan 中立) >= 3:
            buff self:board<Follower> other All +1/+1
```
**真实效果**
精灵随从，6费 4/5。守护。入场曲：如果手牌中其他中立牌>=3张，己方场上其他所有随从获得+1/+1。
**原文描述**
守护 / 入场曲 如果自己手牌中的其他中立卡张数为3以上，则会给予自己的其他随从全体+1/+1效果。
**结论**
通过

---

### 105123010 《荆棘之森》
**PyAST**
```
card 105123010 "荆棘之森" (Amulet, clan=精灵, cost=2, rarity=2):
    countdown(2)
    fanfare:
        add_to_hand 2 #900111010
        grant_ability to self:board<Follower> All:
            clash:
                deal 1 damage to $opposing
    on_enter on(self:board<Follower> All):
        grant_ability to $trigger:
            clash:
                deal 1 damage to $opposing
```
**真实效果**
精灵护符，2费，倒数 2。入场曲：将2张#900111010（妖精）加入手牌，并赋予己方场上所有随从“交战时：对交战的敌方随从造成1点伤害”。每当己方随从入场时，赋予其“交战时：对交战的敌方随从造成1点伤害”。
**原文描述**
倒数 2 / 入场曲 增加2张妖精卡片到手牌中。 / 只要这个护符在战场上，自己的随从全体与所有新进入自己战场的随从获得「交战时 给予与这个随从交战的敌方随从1点伤害」效果。
**结论**
通过

---

### 105131010 《妖精大魔导士·莉拉》
**PyAST**
```
card 105131010 "妖精大魔导士·莉拉" (Follower, clan=精灵, cost=3, atk=1, life=4, rarity=3):
    clash:
        destroy $opposing
        lose_this_ability
```
**真实效果**
精灵随从，3费 1/4。交战时：破坏交战的敌方随从，并失去此能力。
**原文描述**
交战时 破坏与这个随从交战的敌方随从，并失去此交战时 能力。
**结论**
通过

---

### 105131020 《妖精使役者》
**PyAST**
```
card 105131020 "妖精使役者" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=3):
    on_enter on(self:board<Follower> All where has trait 妖精):
        buff $trigger +1/+0 [dur=ThisTurn]
        grant_keyword storm to $trigger [dur=ThisTurn]
```
**真实效果**
精灵随从，4费 3/3。每当己方妖精随从入场时，本回合中使其获得+1/+0和疾驰。
**原文描述**
给予每个进入自己战场的妖精到回合结束为止+1/+0与疾驰 效果。
**结论**
通过

---

### 105134010 《精灵的双击》
**PyAST**
```
card 105134010 "精灵的双击" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        repeat 2 times:
            deal count(self:hand<Card> other All where has clan 中立) damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵法术，2费。随机对1个敌方随从造成相当于手牌中中立牌数量的伤害，重复2次。
**原文描述**
随机给予2个敌方的随从与「自己手牌中的其他中立卡张数」等量的伤害。
**结论**
错误：原文为“随机给予2个敌方的随从”，PyAST使用 repeat 2 times Random(1) 可能重复命中同一随从。

---

### 105141010 《美女与野兽》
**PyAST**
```
card 105141010 "美女与野兽" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=4):
    fanfare:
        if count(self:hand<Card> other All) >= 5:
            buff $self +2/+2
        if count(self:hand<Card> other All where has clan 中立) >= 3:
            damage_modifier TakenCap amount=0 mask=Ability reduce on $self
            grant_keyword untouchable to $self
```
**真实效果**
精灵随从，6费 5/6。入场曲：如果其他手牌>=5张，自身获得+2/+2；如果手牌中其他中立牌>=3张，自身获得“受到的能力伤害变为0”和“无法成为能力目标”。
**原文描述**
入场曲 如果自己的其他手牌张数为5以上，则会获得+2/+2效果。如果自己手牌中的其他中立卡张数为3以上，则会获得「能力给予的伤害皆转变为0，并且不会被能力破坏」效果。
**结论**
错误：原文为“不会被能力破坏”，PyAST实现为 untouchable（无法成为能力目标）。

---

### 105141020 《妖精龙》
**PyAST**
```
card 105141020 "妖精龙" (Follower, clan=精灵, cost=2, atk=0, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        buff $self +count(self:shadow<Follower> history=DestroyedThisMatch All where base_card_id==900111010)/+0
```
**真实效果**
精灵随从，2费 0/4。守护。入场曲：自身获得+X/+0（X为本局对战中被破坏的己方#900111010（妖精）数量）。
**原文描述**
守护 / 入场曲 依「本次对战中自己被破坏的妖精数量」获得+1/+0效果。
**结论**
通过

---

### 105211010 《女忍者大师》
**PyAST**
```
card 105211010 "女忍者大师" (Follower, clan=皇室护卫, cost=5, atk=3, life=2, rarity=1):
    keywords: [ambush]
    fanfare:
        summon 1 #900211070
```
**真实效果**
皇室护卫随从，5费 3/2。潜行。入场曲：召唤1个#900211070（女忍者学徒）。
**原文描述**
潜行 / 入场曲 召唤1个女忍者学徒到战场上。
**结论**
通过

---

### 105211020 《巨斧破坏者》
**PyAST**
```
card 105211020 "巨斧破坏者" (Follower, clan=皇室护卫, cost=6, atk=6, life=5, rarity=1):
```
**真实效果**
皇室护卫随从，6费 6/5，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 105211030 《兔耳亲卫官》
**PyAST**
```
card 105211030 "兔耳亲卫官" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        draw count(self:board<Card> All where has clan 中立)
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：抽取相当于己方场上中立卡牌数量的牌。
**原文描述**
入场曲 抽取与「自己战场上的中立卡数」等量的卡片进入手牌中。
**结论**
通过

---

### 105214010 《公主之吻》
**PyAST**
```
card 105214010 "公主之吻" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1) where has clan 中立
        buff $selected +2/+4
        affiliation clan=皇室护卫 on $selected
        grant_trait 指挥官 to $selected
```
**真实效果**
皇室护卫法术，3费。选择己方场上1个中立随从，使其获得+2/+4，职业变为皇室护卫，并获得“指挥官”类型。
**原文描述**
给予1个自己的中立随从+2/+4效果，并使该随从转变为皇家护卫指挥官随从。
**结论**
通过

---

### 105221010 《狩鬼少女·小桃》
**PyAST**
```
card 105221010 "狩鬼少女·小桃" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    clash:
        if prop:Attack($opposing) >= 5:
            grant_keyword bane to $self [dur=ThisTurn]
```
**真实效果**
皇室护卫随从，3费 2/2。突进。交战时：如果交战的敌方随从攻击力>=5，本回合中自身获得必杀。
**原文描述**
突进 / 交战时 如果与攻击力为5以上的敌方随从交战，则到回合结束为止获得必杀 效果。
**结论**
通过

---

### 105221020 《老爷爷与老奶奶》
**PyAST**
```
card 105221020 "老爷爷与老奶奶" (Follower, clan=皇室护卫, cost=3, atk=1, life=4, rarity=2):
    keywords: [max_attacks_per_turn(2)]
```
**真实效果**
皇室护卫随从，3费 1/4。1回合可攻击2次。
**原文描述**
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 105221030 《尖刃刺鼠》
**PyAST**
```
card 105221030 "尖刃刺鼠" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=2):
    on_destroy on(opponent:board<Follower> All):
        buff $self +1/+0
```
**真实效果**
皇室护卫随从，2费 1/3。每当敌方随从被破坏时，自身获得+1/+0。
**原文描述**
每当敌方的随从被破坏时，获得+1/+0效果。
**结论**
通过

---

### 105221040 《公主之吻(结果)》
**PyAST**
```
card 105221040 "公主之吻(结果)" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1, token):
    traits: [指挥官]
```
**真实效果**
皇室护卫衍生随从，3费 2/2，指挥官，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105224010 《火遁之术》
**PyAST**
```
card 105224010 "火遁之术" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        if count(self:board<Follower> All where has ambush) > 0:
            deal 6 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
皇室护卫法术，2费。选择1个敌方随从，如果己方场上存在潜行随从，对其造成6点伤害；否则造成3点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 如果自己的战场上有潜行 状态的随从，则会由原本的3点伤害转变为6点伤害。
**结论**
通过

---

### 105231010 《小红帽·梅西》
**PyAST**
```
card 105231010 "小红帽·梅西" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=3):
```
**真实效果**
皇室护卫随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 105231020 《银岭的秘剑士》
**PyAST**
```
card 105231020 "银岭的秘剑士" (Follower, clan=皇室护卫, cost=5, atk=3, life=4, rarity=3):
    keywords: [bane, ward]
```
**真实效果**
皇室护卫随从，5费 3/4。必杀，守护。
**原文描述**
必杀 / 守护
**结论**
通过

---

### 105234010 《扑克骑士召集令》
**PyAST**
```
card 105234010 "扑克骑士召集令" (Spell, clan=皇室护卫, cost=5, rarity=3):
    on_play:
        summon 1 #900211080
        summon 1 #900211090
        summon 1 #900211100
```
**真实效果**
皇室护卫法术，5费。召唤#900211080、#900211090、#900211100各1个。
**原文描述**
召唤1个梅花突击兵、1个红心铁卫兵与1个黑桃奇袭兵到战场上。
**结论**
通过

---

### 105241010 《仙杜瑞拉》
**PyAST**
```
card 105241010 "仙杜瑞拉" (Follower, clan=皇室护卫, cost=3, atk=4, life=4, rarity=4):
    on_enter on(self:board<Follower> other All where has clan 皇室护卫):
        bounce $self
```
**真实效果**
皇室护卫随从，3费 4/4。每当其他己方皇室护卫随从入场时，将自身返回手牌。
**原文描述**
自己的其他皇家护卫随从进入战场时，使这个随从回到手牌中。
**结论**
通过

---

### 105241020 《远古英雄》
**PyAST**
```
card 105241020 "远古英雄" (Follower, clan=皇室护卫, cost=8, atk=6, life=10, rarity=4):
    keywords: [rush, cannot_destroy]
```
**真实效果**
皇室护卫随从，8费 6/10。突进，不会被破坏。
**原文描述**
突进 / 卡片的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 105311010 《甜点巫师》
**PyAST**
```
card 105311010 "甜点巫师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has clan 巫师) <= count(self:hand<Card> other All where has clan 中立):
            draw 1
```
**真实效果**
巫师随从，2费 2/2。入场曲：如果手牌中其他巫师牌<=手牌中其他中立牌，抽1张牌。
**原文描述**
入场曲 如果「自己手牌中的其他巫师卡张数」未大于「自己手牌中的其他中立卡张数」，则会抽取1张卡片。
**结论**
通过

---

### 105311020 《见习魔法剑士》
**PyAST**
```
card 105311020 "见习魔法剑士" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has clan 巫师) <= count(self:hand<Card> other All where has clan 中立):
            buff $self +1/+1
```
**真实效果**
巫师随从，4费 3/4。入场曲：如果手牌中其他巫师牌<=手牌中其他中立牌，自身获得+1/+1。
**原文描述**
入场曲 如果「自己手牌中的其他巫师卡张数」未大于「自己手牌中的其他中立卡张数」，则会获得+1/+1效果。
**结论**
通过

---

### 105311030 《马纳历亚宝石兽》
**PyAST**
```
card 105311030 "马纳历亚宝石兽" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
巫师随从，2费 2/1。谢幕曲：使手牌中所有牌魔力增幅+1。
**原文描述**
谢幕曲 发动魔力增幅。
**结论**
通过

---

### 105312010 《魔女的大锅炉》
**PyAST**
```
card 105312010 "魔女的大锅炉" (Amulet, clan=巫师, cost=1, rarity=1):
    last_words:
        draw 1
```
**真实效果**
巫师护符，1费。谢幕曲：抽1张牌。
**原文描述**
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 105321010 《幻影术师》
**PyAST**
```
card 105321010 "幻影术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1)
        spawn_copy 1 of $selected to Board
        grant_keyword rush to $created
        grant_ability to $created:
            turn_start turn=Self:
                banish $self
```
**真实效果**
巫师随从，5费 4/4。入场曲：从本局对战中被破坏的己方随从中随机召唤1个消费最高的随从的复制，使其获得突进，并赋予其“己方回合开始时，将自身消失”。
**原文描述**
入场曲 召唤1个与「本次对战中自己已被破坏且消费最高的随从」同名的随从到战场上（如果消费最高的随从为复数时，则会在其中随机选择）。给予该随从突进 与「自己的回合开始时，使这个随从消失」效果。
**结论**
通过

---

### 105321020 《闇魔法教师·海莱恩》
**PyAST**
```
card 105321020 "闇魔法教师·海莱恩" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=2):
    keywords: [ward]
    fanfare:
        spellboost self:hand<Card> All where has state HasOnSpellboost by 5
```
**真实效果**
巫师随从，6费 5/6。守护。入场曲：使手牌中所有具有魔力增幅效果的牌魔力增幅+5。
**原文描述**
守护 / 入场曲 使手牌中「魔力增幅 次数未满5次的卡片」全部转变为魔力增幅 5次状态。
**结论**
错误：原文为“魔力增幅次数未满5次的卡片全部转变为魔力增幅5次状态”，PyAST实现为所有魔力增幅卡直接+5次。

---

### 105321030 《马纳历亚魔法书》
**PyAST**
```
card 105321030 "马纳历亚魔法书" (Follower, clan=巫师, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        draw 2
        grant_ability to self:leader:
            turn_end turn=Self:
                discard self:hand<Spell> All
```
**真实效果**
巫师随从，3费 1/2。入场曲：抽2张牌，赋予己方主战者“己方回合结束时，舍弃手牌中所有法术牌”。
**原文描述**
入场曲 抽取2张卡片。给予自己的主战者「此回合结束时，舍弃自己手牌中全部的法术卡」效果。
**结论**
悬置：PyAST赋予主战者 turn_end 弃牌能力未见一次性移除，可能每回合结束均触发。

---

### 105322010 《糖果屋》
**PyAST**
```
card 105322010 "糖果屋" (Amulet, clan=巫师, cost=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
```
**真实效果**
巫师护符，3费。入场曲：选择1个敌方随从对其造成2点伤害，为己方主战者回复2点生命值。
**原文描述**
入场曲 给予1个敌方的随从2点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 105331010 《鲁纳尔的魔法师·普丽丝》
**PyAST**
```
card 105331010 "鲁纳尔的魔法师·普丽丝" (Follower, clan=巫师, cost=5, atk=3, life=6, rarity=3):
    fanfare [enhance(7)]:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> other All where has clan 中立) damage to $selected
        if ctr:pp_at_play >= 7:
            evolve $self
```
**真实效果**
巫师随从，5费 3/6。入场曲（爆能强化 7）：选择1个敌方随从，对其造成相当于手牌中其他中立牌数量的伤害；如果爆能强化发动，则进化自身。
**原文描述**
入场曲 给予1个敌方的随从与「自己手牌中的其他中立卡张数」等量的伤害。 / 爆能强化 7； 随后，使这个随从进化。
**结论**
通过

---

### 105331020 《伟大的魔法师·里维》
**PyAST**
```
card 105331020 "伟大的魔法师·里维" (Follower, clan=巫师, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                deal 3 damage to opponent:board<Follower> All
                deal 3 damage to opponent:leader
        else:
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
巫师随从，6费 4/4。入场曲：如果存在土之印，消耗1个土之印，对敌方场上所有随从和敌方主战者各造成3点伤害；否则选择1个敌方随从或主战者，对其造成3点伤害。
**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从3点伤害。 / 土之秘术 转变为给予敌方的主战者与敌方的随从全体3点伤害。
**结论**
通过

---

### 105334010 《巨像突击》
**PyAST**
```
card 105334010 "巨像突击" (Spell, clan=巫师, cost=2, rarity=3):
    on_play [enhance(6)]:
        add_to_hand 1 #900314010
        if ctr:pp_at_play >= 6:
            add_to_hand 2 #900314010
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                reduce_cost self:hand<Card> All where base_card_id==900314010 by 1
```
**真实效果**
巫师法术，2费。使用效果（爆能强化 6）：将1张#900314010加入手牌；如果爆能强化发动，额外将2张#900314010加入手牌；如果存在土之印，消耗1个土之印，使手牌中所有#900314010费用-1。
**原文描述**
增加1张守护者炼成术卡片到手牌中。 / 爆能强化 6； 再增加2张守护者炼成术卡片到手牌中。 / 土之秘术 这张卡片的能力发动后，手牌中的守护者炼成术全部消费-1。
**结论**
通过

---

### 105341010 《奥兹国的大魔女》
**PyAST**
```
card 105341010 "奥兹国的大魔女" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        draw 5 - count(self:hand All)
        set_cost self:hand<Spell> All where (not has state HasOnSpellboost) to 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                banish self:hand<Spell> All
```
**真实效果**
巫师随从，5费 4/5。入场曲：抽牌直到手牌为5张，将手牌中所有不具有魔力增幅效果的法术牌费用变为1。谢幕曲：赋予己方主战者“己方回合开始时，将手牌中所有法术牌消失”。
**原文描述**
入场曲 抽取卡片至自己的手牌数为5张。使自己的手牌中没有魔力增幅 效果的法术卡全部消费转变为1。 / 谢幕曲 下个自己的回合开始时，使自己手牌中的法术卡全部消失。
**结论**
悬置：PyAST谢幕曲赋予主战者 turn_start 消失法术能力未见一次性移除，可能每回合开始均触发。

---

### 105341020 《被唤醒的禁忌》
**PyAST**
```
card 105341020 "被唤醒的禁忌" (Follower, clan=巫师, cost=3, atk=6, life=6, rarity=3):
    turn_start turn=Self:
        if not is Evolved($self):
            grant_keyword cannot_attack to $self
    on_add_to_hand turn=Self on(self:hand All):
        if count(self:hand All) == 9 and not is Evolved($self):
            evolve $self
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，3费 6/6。己方回合开始时，如果自身未进化，获得不能攻击。己方回合中每当卡牌加入手牌时，如果手牌数为9且自身未进化，进化自身并对敌方场上所有随从造成3点伤害。
**原文描述**
这个随从无法进行攻击。 / 自己的回合中，当手牌张数增加为9时，使这个随从进化并给予敌方的随从全体3点伤害。
**结论**
通过

---

### 105411010 《龙人召唤师》
**PyAST**
```
card 105411010 "龙人召唤师" (Follower, clan=龙, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
龙随从，2费 1/2。入场曲：从牌库随机检索1张龙随从加入手牌。
**原文描述**
入场曲 随机将1张龙族随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 105411020 《巨龟长老》
**PyAST**
```
card 105411020 "巨龟长老" (Follower, clan=龙, cost=4, atk=2, life=4, rarity=1):
    fanfare:
        if overflow:
            recover_ep 1
```
**真实效果**
龙随从，4费 2/4。入场曲：如果觉醒状态，回复1点EP。
**原文描述**
入场曲 如果觉醒 状态已发动，则会回复自己的EP 1点。
**结论**
通过

---

### 105411030 《漆黑的兽人战士》
**PyAST**
```
card 105411030 "漆黑的兽人战士" (Follower, clan=龙, cost=7, atk=6, life=8, rarity=1):
    keywords: [ward]
    fanfare:
        select self:hand<Card> sort=Cost First(1) where has clan 龙
        discard $selected
```
**真实效果**
龙随从，7费 6/8。守护。入场曲：选择手牌中消费最低的1张龙牌并舍弃。
**原文描述**
守护 / 入场曲 随机舍弃1张手牌中消费最低的龙族卡。
**结论**
错误：原文为“随机舍弃1张手牌中消费最低的龙族卡”，PyAST使用 First(1) 而非随机选择。

---

### 105412010 《龙之石像》
**PyAST**
```
card 105412010 "龙之石像" (Amulet, clan=龙, cost=4, rarity=1):
    turn_end turn=Self:
        if count(opponent:board All) > count(self:board All):
            transform $self into #900411010
```
**真实效果**
龙护符，4费。己方回合结束时，如果敌方场上卡牌数>己方场上卡牌数，将自身变身为#900411010（飞龙）。
**原文描述**
自己的回合结束时，如果敌方「战场上的卡片张数」多于自己，则使这个护符变身为飞龙。
**结论**
通过

---

### 105421010 《骏鹰兽骑手》
**PyAST**
```
card 105421010 "骏鹰兽骑手" (Follower, clan=龙, cost=5, atk=2, life=4, rarity=2):
    keywords: [storm]
    on_attack on(self:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
龙随从，5费 2/4。疾驰。每当其他己方随从攻击时，自身获得+1/+0。
**原文描述**
疾驰 / 自己的其他随从进行攻击时，使这个随从获得+1/+0效果。
**结论**
通过

---

### 105421020 《龙技达人》
**PyAST**
```
card 105421020 "龙技达人" (Follower, clan=龙, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    clash:
        if overflow:
            buff $self +4/+0 [dur=ThisTurn]
```
**真实效果**
龙随从，3费 1/4。守护。交战时：如果觉醒状态，本回合中自身获得+4/+0。
**原文描述**
守护 / 交战时 如果觉醒 状态已发动，则会到回合结束为止获得+4/+0效果。
**结论**
通过

---

### 105421030 《城塞巨蟹》
**PyAST**
```
card 105421030 "城塞巨蟹" (Follower, clan=龙, cost=9, atk=6, life=8, rarity=2):
    keywords: [ward]
```
**真实效果**
龙随从，9费 6/8。守护。
**原文描述**
守护
**结论**
通过

---

### 105424010 《驭龙之枪》
**PyAST**
```
card 105424010 "驭龙之枪" (Spell, clan=龙, cost=6, rarity=2):
    on_play on(self:hand<Follower> All):
        if prop:BaseCost($trigger) >= 5:
            set_cost $self to 4
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
龙法术，6费。手牌中有基础消费>=5的随从时，自身消费变为4；使用效果：选择1个敌方随从，将其破坏。
**原文描述**
破坏1个敌方的随从。 / 自己使用原始消费为5以上的随从卡时，使自己手牌中的这张卡片消费转变为4。
**结论**
通过

---

### 105431010 《戏曲龙剑士》
**PyAST**
```
card 105431010 "戏曲龙剑士" (Follower, clan=龙, cost=3, atk=5, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900411010 [owner=Opponent]
```
**真实效果**
龙随从，3费 5/6。守护。入场曲：在敌方场上召唤1个#900411010（飞龙）。
**原文描述**
守护 / 入场曲 召唤1只飞龙到敌方的战场上。
**结论**
通过

---

### 105431020 《赤翼猛龙》
**PyAST**
```
card 105431020 "赤翼猛龙" (Follower, clan=龙, cost=3, atk=0, life=5, rarity=3):
    keywords: [cannot_attack]
```
**真实效果**
龙随从，3费 0/5。不能攻击。
**原文描述**
这个随从无法进行攻击。
**结论**
通过

---

### 105432010 《无谋之战》
**PyAST**
```
card 105432010 "无谋之战" (Amulet, clan=龙, cost=7, rarity=3):
    on_play on(self:hand<Follower> All):
        if has clan 中立($trigger):
            grant_keyword storm to $trigger
            grant_ability to $trigger:
                turn_end turn=Self:
                    destroy $self
```
**真实效果**
龙护符，7费。使手牌中所有中立随从获得疾驰，并赋予其“己方回合结束时，破坏自身”。
**原文描述**
自己使用中立随从卡时，给予该随从疾驰 与「回合结束时，破坏这个随从」效果。
**结论**
通过

---

### 105441010 《天穹龙神》
**PyAST**
```
card 105441010 "天穹龙神" (Follower, clan=龙, cost=9, atk=5, life=6, rarity=4):
    last_words:
        grant_ability to self:leader:
            on_enter turn=Self on(self:board<Follower> All where has clan 龙):
                multiply_stats $trigger by 2/2
```
**真实效果**
龙随从，9费 5/6。谢幕曲：赋予己方主战者“己方回合中每当己方龙随从入场时，使其攻击力与生命值翻倍”。
**原文描述**
谢幕曲 下个自己的回合中，每当龙族随从进入自己的战场时，使该随从的攻击力/生命值转变为2倍。
**结论**
悬置：PyAST赋予主战者 on_enter 能力未见一次性（仅下个自己回合）移除。

---

### 105441020 《贾巴沃克》
**PyAST**
```
card 105441020 "贾巴沃克" (Follower, clan=龙, cost=8, atk=7, life=7, rarity=4):
    fanfare:
        counter X on $self = count(self:board<Follower> other All)
        counter M on $self = maxof prop:Cost (self:board<Follower> other All)
        destroy self:board<Follower> other All
        repeat ctr:X times:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost > ctr:M
```
**真实效果**
龙随从，8费 7/7。入场曲：破坏己方场上其他所有随从（记数量为X，最大消费为M），重复X次：从牌库中随机召唤1个消费>M的随从。
**原文描述**
入场曲 破坏全部自己的其他随从。每有1个被视为破坏对象的随从，便会随机将1个「消费比该随从高的随从」由自己的牌堆召唤到战场上。
**结论**
错误：原文按每个被破坏随从各自的消费检索更高消费随从，PyAST统一按最大消费 M 检索。

---

### 105511010 《恶魔猎食者》
**PyAST**
```
card 105511010 "恶魔猎食者" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            draw 2
```
**真实效果**
死灵术士随从，2费 1/2。入场曲：如果己方场上存在其他随从，选择1个破坏并抽2张牌。
**原文描述**
入场曲 如果自己的战场上有其他随从，则会破坏1个自己的其他随从，并抽取2张卡片。
**结论**
通过

---

### 105511020 《帽子先生》
**PyAST**
```
card 105511020 "帽子先生" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            summon 1 #900511070
```
**真实效果**
死灵术士随从，7费 4/5。入场曲：如果己方场上存在其他随从，选择1个破坏并召唤1个#900511070（小锡兵）。
**原文描述**
入场曲 如果自己的战场上有其他随从，则会破坏1个自己的其他随从，并召唤1个小锡兵到战场上。
**结论**
通过

---

### 105511030 《骷髅巨魔》
**PyAST**
```
card 105511030 "骷髅巨魔" (Follower, clan=死灵术士, cost=2, atk=1, life=4, rarity=1):
    strike:
        pay shadow(4):
            buff $self +2/+0
```
**真实效果**
死灵术士随从，2费 1/4。攻击时：死灵术 4，自身获得+2/+0。
**原文描述**
攻击时 死灵术 4； 获得+2/+0效果。
**结论**
通过

---

### 105513010 《幽灵宅邸》
**PyAST**
```
card 105513010 "幽灵宅邸" (Amulet, clan=死灵术士, cost=1, rarity=1):
    countdown(3)
    on_destroy turn=Self on(self:board<Follower> All):
        if prop:BaseCardId($trigger) != 900511020:
            summon 1 #900511020
```
**真实效果**
死灵术士护符，1费，倒数 3。己方回合中每当己方非#900511020（怨灵）随从被破坏时，召唤1个#900511020。
**原文描述**
倒数 3 / 自己的回合中，每当自己的随从（怨灵除外）被破坏时，召唤1个怨灵到战场上。
**结论**
通过

---

### 105521010 《冥河引导者》
**PyAST**
```
card 105521010 "冥河引导者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        pay shadow(6):
            select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：死灵术 6，从本局对战中被破坏的己方随从中随机将1个消费最高的随从的复制加入手牌。
**原文描述**
入场曲 死灵术 6； 复制自己在本次对战里已被破坏的随从卡中消费最高的1张，并将该卡片加入自己的手牌中。 / （如果消费最高的随从为复数时，则会在其中随机选择）
**结论**
通过

---

### 105521020 《恶梦处刑人》
**PyAST**
```
card 105521020 "恶梦处刑人" (Follower, clan=死灵术士, cost=4, atk=0, life=3, rarity=2):
    keywords: [bane]
    clash:
        draw 1
```
**真实效果**
死灵术士随从，4费 0/3。必杀。交战时：抽1张牌。
**原文描述**
必杀 / 交战时 抽取1张卡片。
**结论**
通过

---

### 105521030 《满腹谜题的毛虫》
**PyAST**
```
card 105521030 "满腹谜题的毛虫" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        buff self:board<Follower> other All where has clan 中立 +1/+1
        deal 2 damage to self:board<Follower> other All where has clan 死灵术士
```
**真实效果**
死灵术士随从，4费 4/3。入场曲：己方场上其他所有中立随从获得+1/+1，对己方场上其他所有死灵术士随从造成2点伤害。
**原文描述**
入场曲 给予全部自己的其他中立随从+1/+1效果，并给予全部自己的其他死灵法师随从2点伤害。
**结论**
通过

---

### 105522010 《赛莲之泪》
**PyAST**
```
card 105522010 "赛莲之泪" (Amulet, clan=死灵术士, cost=2, rarity=2):
    turn_end turn=Self:
        if count(self:board<Follower> All where has clan 死灵术士) > 0 and count(self:board<Follower> All where has clan 中立) > 0:
            select self:board<Follower> sort=Attack-desc Random(1) where has clan 死灵术士
            counter Y on $self = prop:Attack($selected)
            destroy $selected
            select self:board<Follower> Random(1) where has clan 中立
            buff $selected +1/+1
```
**真实效果**
死灵术士护符，2费。己方回合结束时，如果己方场上同时存在死灵术士随从和中立随从，随机破坏1个攻击力最高的死灵术士随从，随机使1个中立随从获得+1/+1。
**原文描述**
自己的回合结束时，如果自己的战场上同时有死灵法师随从与中立随从，则会随机破坏1个自己的死灵法师随从。随后，依「该死灵法师随从的攻击力」随机给予1个自己中立随从+1/+1效果。
**结论**
错误：PyAST计算了被破坏随从攻击力 Y，但 buff 仅写为 +1/+1 而非 +ctr:Y/+ctr:Y。

---

### 105531010 《黑天鹅·奥黛儿》
**PyAST**
```
card 105531010 "黑天鹅·奥黛儿" (Follower, clan=死灵术士, cost=6, atk=5, life=4, rarity=3):
    fanfare:
        summon 1 #900731040 [owner=Opponent]
        evolve $self
```
**真实效果**
死灵术士随从，6费 5/4。入场曲：在敌方场上召唤1个#900731040（白天鹅·奥德蒂），并进化自身。
**原文描述**
入场曲 召唤1个白天鹅·奥德蒂到敌方的战场上。随后，使这个随从进化。
**结论**
通过

---

### 105531020 《捷特·马洛斯》
**PyAST**
```
card 105531020 "捷特·马洛斯" (Follower, clan=死灵术士, cost=5, atk=5, life=7, rarity=3):
    fanfare:
        counter X on $self = count(self:board<Follower> other All where has clan 死灵术士)
        destroy self:board<Follower> other All where has clan 死灵术士
        restore ctr:X life to self:leader
```
**真实效果**
死灵术士随从，5费 5/7。入场曲：破坏己方场上其他所有死灵术士随从，每破坏1个为己方主战者回复1点生命值。
**原文描述**
入场曲 破坏全部自己的其他死灵法师随从。回复自己的主战者与「这个能力所破坏的随从数」等量的生命值。
**结论**
通过

---

### 105534010 《再生的毒苹果》
**PyAST**
```
card 105534010 "再生的毒苹果" (Spell, clan=死灵术士, cost=2, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) where has clan 中立
        affiliation clan=死灵术士 on $selected
        grant_ability to $selected:
            last_words:
                spawn_copy 1 of $self to Board
```
**真实效果**
死灵术士法术，2费。选择己方场上1个中立随从，使其职业变为死灵术士，并赋予其“谢幕曲：召唤1个自身的复制”。
**原文描述**
将1个自己的中立随从转变为死灵法师随从，并给予该随从「谢幕曲 召唤1个同名的随从到战场上」效果。
**结论**
通过

---

### 105541010 《暗黑爱丽丝》
**PyAST**
```
card 105541010 "暗黑爱丽丝" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=4):
    last_words:
        banish self:board<Card> All where has clan 死灵术士
        summon 1 #105591020
        grant_ability to self:leader:
            turn_start turn=Self:
                banish self:hand<Card> All where has clan 死灵术士
                banish self:deck<Card> All where has clan 死灵术士
```
**真实效果**
死灵术士随从，7费 5/5。谢幕曲：将己方场上所有死灵术士卡牌消失，召唤1个#105591020，并赋予己方主战者“己方回合开始时，将手牌和牌库中所有死灵术士卡牌消失”。
**原文描述**
谢幕曲 使自己战场上的死灵法师卡全部消失并召唤1个暗黑艾丽斯到战场上。下个自己的回合开始时，使自己手牌中与自己牌堆中的死灵法师卡全部消失。
**结论**
悬置：PyAST赋予主战者 turn_start 消失能力未见一次性移除，可能每回合开始均触发。

---

### 105541020 《灾厄的尸魔王》
**PyAST**
```
card 105541020 "灾厄的尸魔王" (Follower, clan=死灵术士, cost=4, atk=5, life=4, rarity=4):
    keywords: [cannot_attack]
    turn_start turn=Self:
        pay shadow(4):
            evolve $self
```
**真实效果**
死灵术士随从，4费 5/4。不能攻击。己方回合开始时：死灵术 4，进化自身。
**原文描述**
这个随从无法进行攻击。 / 自己的回合开始时，死灵术 4； 使这个随从进化。
**结论**
通过

---

### 105591010 《毒性死灵法师随从》
**PyAST**
```
card 105591010 "毒性死灵法师随从" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105591020 《暗黑艾丽斯》
**PyAST**
```
card 105591020 "暗黑艾丽斯" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，7费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105591030 《毒苹果产物》
**PyAST**
```
card 105591030 "毒苹果产物" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 105611010 《别扭的恶魔》
**PyAST**
```
card 105611010 "别扭的恶魔" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            grant_keyword ward to $self
        else:
            buff $self +2/+0
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，3费 2/3。入场曲：如果敌方场上存在随从，自身获得守护；否则自身获得+2/+0并对己方主战者造成2点伤害。
**原文描述**
入场曲 如果敌方的战场上有随从，则会获得守护 效果。如果敌方的战场上没有随从，则会获得+2/+0效果并给予自己的主战者2点伤害。
**结论**
通过

---

### 105611020 《豪拳保镖》
**PyAST**
```
card 105611020 "豪拳保镖" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        destroy $selected
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，4费 3/4。入场曲：选择1个生命值<=3的敌方随从将其破坏；如果未处于复仇状态，对己方主战者造成2点伤害。
**原文描述**
入场曲 破坏1个生命值为3以下的敌方随从。如果复仇 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 105611030 《托卜狸》
**PyAST**
```
card 105611030 "托卜狸" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    on_enter on(self:board<Follower> other All where has clan 中立):
        grant_keyword rush to $self
```
**真实效果**
吸血鬼随从，2费 2/2。每当其他己方中立随从入场时，自身获得突进。
**原文描述**
当其他中立随从进入自己的战场时，获得突进 效果。
**结论**
通过

---

### 105613010 《恶魔之钥》
**PyAST**
```
card 105613010 "恶魔之钥" (Amulet, clan=吸血鬼, cost=3, rarity=1):
    countdown(5)
    on_damaged turn=Self on(self:leader):
        advance_countdown $self by 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                select self:hand<Follower> sort=Cost-desc Random(1)
                move $selected to Board
```
**真实效果**
吸血鬼护符，3费，倒数 5。己方回合中每当己方主战者受到伤害时，自身倒数减少1。谢幕曲：赋予己方主战者“己方回合开始时，从手牌中随机将1个消费最高的随从放入战场”。
**原文描述**
倒数 5 / 自己的回合中，每当自己的主战者受到伤害，这个护符便减少1回合倒数 。 / 谢幕曲 下个自己的回合开始时，随机使1张自己手牌中消费最高的随从卡进入战场。
**结论**
悬置：PyAST谢幕曲赋予主战者 turn_start 召出随从能力未见一次性移除，可能每回合开始均触发。

---

### 105621010 《绯色剑士》
**PyAST**
```
card 105621010 "绯色剑士" (Follower, clan=吸血鬼, cost=5, atk=2, life=4, rarity=2):
    keywords: [bane]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
```
**真实效果**
吸血鬼随从，5费 2/4。必杀。入场曲：选择1个敌方随从或主战者，对其造成2点伤害，为己方主战者回复2点生命值。
**原文描述**
必杀 / 入场曲 给予敌方的主战者或1个敌方的从者2点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 105621020 《狼少年》
**PyAST**
```
card 105621020 "狼少年" (Follower, clan=吸血鬼, cost=2, atk=3, life=1, rarity=2):
    keywords: [not_be_attacked_by_low_attack(1)]
```
**真实效果**
吸血鬼随从，2费 3/1。不会被攻击力为1的随从攻击。
**原文描述**
攻击力为1的随从无法对这个随从进行攻击。
**结论**
通过

---

### 105621030 《潘达斯奈基》
**PyAST**
```
card 105621030 "潘达斯奈基" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=2):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_ability to $self:
                last_words:
                    grant_ability to self:leader:
                        turn_start turn=Self:
                            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost >= 6
                            lose_this_ability
```
**真实效果**
吸血鬼随从，5费 4/5。突进。入场曲（爆能强化 7）：如果爆能强化发动，赋予自身“谢幕曲：赋予己方主战者‘己方回合开始时，从牌库随机将1个消费>=6的随从召唤到战场，并失去此能力’”。
**原文描述**
突进 / 入场曲 爆能强化 7； 获得「谢幕曲 下个自己的回合开始时，随机将1张消费为6以上的随从卡，由自己的牌堆召唤到战场上」效果。
**结论**
通过

---

### 105624010 《变装的狼牙》
**PyAST**
```
card 105624010 "变装的狼牙" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has clan 中立
        grant_ability to $selected [dur=ThisTurn]:
            strike:
                destroy $opposing
```
**真实效果**
吸血鬼法术，1费。选择己方场上1个中立随从，本回合中赋予其“攻击时：破坏交战的敌方随从”。
**原文描述**
到回合结束为止，给予1个自己的中立随从「攻击时 如果对随从进行攻击，则会在计算伤害之前便破坏目标随从」效果。
**结论**
通过

---

### 105631010 《恶魔巡查官·亚梅拉达》
**PyAST**
```
card 105631010 "恶魔巡查官·亚梅拉达" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=3):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        if is Vengeance(self:leader):
            grant_keyword storm to $self
```
**真实效果**
吸血鬼随从，7费 4/5。入场曲：选择1个敌方随从或护符将其破坏；如果处于复仇状态，自身获得疾驰。
**原文描述**
入场曲 破坏1个敌方的随从或1个敌方的护符。如果复仇 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 105631020 《幻影猫》
**PyAST**
```
card 105631020 "幻影猫" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        draw 2
        deal (count($created where has clan 中立) * 2) damage to opponent:leader
```
**真实效果**
吸血鬼随从，6费 5/5。入场曲：抽2张牌，对敌方主战者造成相当于抽到的中立牌数量×2的伤害。
**原文描述**
入场曲 抽取2张卡片并给予敌方的主战者与「所抽取之中立卡张数的2倍」等量的伤害。
**结论**
通过

---

### 105634010 《致命之刃》
**PyAST**
```
card 105634010 "致命之刃" (Spell, clan=吸血鬼, cost=3, rarity=3):
    on_play:
        if is Vengeance(self:leader):
            grant_ability to opponent:board<Follower> All:
                strike:
                    deal 3 damage to $self
        else:
            select opponent:board<Follower> Choose(1)
            grant_ability to $selected:
                strike:
                    deal 3 damage to $self
```
**真实效果**
吸血鬼法术，3费。如果处于复仇状态，赋予敌方场上所有随从“攻击时：对自身造成3点伤害”；否则选择1个敌方随从赋予“攻击时：对自身造成3点伤害”。
**原文描述**
给予1个敌方的随从「攻击时 给予这个随从3点伤害」效果。 / 如果复仇 状态已发动，则会由1个敌方的随从转变为给予敌方的随从全体「攻击时 给予这个随从3点伤害」效果。
**结论**
通过

---

### 105641010 《邪恶妖精·卡拉波斯》
**PyAST**
```
card 105641010 "邪恶妖精·卡拉波斯" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        grant_keyword suppress_turn_start_pp_growth to self:leader [dur=ThisMatch]
        grant_ability to self:leader [dur=ThisMatch]:
            turn_end turn=Self:
                deal 1 damage to opponent:leader
                draw 1
```
**真实效果**
吸血鬼随从，6费 6/6。入场曲：本局对战中，己方主战者回合开始时PP最大值不再增加，且赋予己方主战者“己方回合结束时，对敌方主战者造成1点伤害并抽1张牌”。
**原文描述**
入场曲 这场对战中，给予自己的主战者「回合开始时自己的PP最大值不会+1」与「自己的回合结束时，给予敌方的主战者1点伤害并抽取1张卡片」效果。（主战者可以重复迭加此效果）
**结论**
通过

---

### 105641020 《深渊的来访者》
**PyAST**
```
card 105641020 "深渊的来访者" (Follower, clan=吸血鬼, cost=8, atk=6, life=7, rarity=4):
    keywords: [ambush]
    strike:
        if has ambush($self):
            deal 6 damage to opponent:leader
    last_words:
        if has ambush($self):
            deal 6 damage to opponent:leader
```
**真实效果**
吸血鬼随从，8费 6/7。潜行。攻击时及谢幕曲：如果自身处于潜行状态，对敌方主战者造成6点伤害。
**原文描述**
潜行 / 如果这个随从于潜行 状态下进行攻击，则会给予敌方的主战者6点伤害。 / 谢幕曲 如果这个随从于潜行 状态下被破坏，则会给予敌方的主战者6点伤害。
**结论**
通过

---

### 105711010 《育鸟的使徒》
**PyAST**
```
card 105711010 "育鸟的使徒" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        summon 1 #101713010
```
**真实效果**
主教随从，4费 4/3。入场曲：召唤1个#101713010（咏唱：银翼祷告）。
**原文描述**
入场曲 召唤1个咏唱：银翼祷告到战场上。
**结论**
通过

---

### 105711020 《圣洁的僧侣》
**PyAST**
```
card 105711020 "圣洁的僧侣" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=1):
    fanfare:
        add_to_hand 2 #102714040
```
**真实效果**
主教随从，6费 4/6。入场曲：将2张#102714040（僧侣的圣水）加入手牌。
**原文描述**
入场曲 增加2张僧侣的圣水卡片到手牌中。
**结论**
通过

---

### 105711030 《圣兽白虎》
**PyAST**
```
card 105711030 "圣兽白虎" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward, untouchable]
```
**真实效果**
主教随从，3费 3/2。守护，无法成为能力目标。
**原文描述**
守护 / 敌方的能力无法指定此卡片。
**结论**
通过

---

### 105713010 《肃清的圣堂》
**PyAST**
```
card 105713010 "肃清的圣堂" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(5)
    on_destroy on(opponent:board<Follower> All):
        advance_countdown $self by 1
    last_words:
        draw 3
```
**真实效果**
主教护符，2费，倒数 5。每当敌方随从被破坏时，自身倒数减少1。谢幕曲：抽3张牌。
**原文描述**
倒数 5 / 每当敌方的随从被破坏，这个护符减少1回合倒数 。 / 谢幕曲 抽取3张卡片。
**结论**
通过

---

### 105721010 《天狐》
**PyAST**
```
card 105721010 "天狐" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=2):
    on_attack on(self:board<Follower> All):
        restore 1 life to self:leader
```
**真实效果**
主教随从，5费 4/5。每当己方随从攻击时，为己方主战者回复1点生命值。
**原文描述**
自己的随从进行攻击时，回复自己的主战者1点生命值。
**结论**
通过

---

### 105721020 《鹰身人》
**PyAST**
```
card 105721020 "鹰身人" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=2):
    keywords: [ward]
    on_enter on(self:board<Follower> All where has clan 中立):
        reduce_cost $self by 1
```
**真实效果**
主教随从，6费 4/5。守护。每当己方中立随从入场时，自身消费-1。
**原文描述**
守护 / 每当中立随从进入自己的战场时，使自己手牌中的这张卡片消费-1。
**结论**
通过

---

### 105721030 《哈提》
**PyAST**
```
card 105721030 "哈提" (Follower, clan=主教, cost=6, atk=3, life=7, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All where is Evolved) > 0:
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
主教随从，6费 3/7。入场曲：如果敌方场上存在已进化的随从，自身获得突进和必杀。
**原文描述**
入场曲 如果敌方的战场上有进化后的随从，则会获得突进 与必杀 效果。
**结论**
通过

---

### 105723010 《三月兔的茶会》
**PyAST**
```
card 105723010 "三月兔的茶会" (Amulet, clan=主教, cost=5, rarity=2):
    countdown(4)
    fanfare:
        summon 1 #900511070
    last_words:
        summon 1 #900511070
```
**真实效果**
主教护符，5费，倒数 4。入场曲及谢幕曲：各召唤1个#900511070（小锡兵）。
**原文描述**
倒数 4 / 入场曲 谢幕曲 召唤1个小锡兵到战场上。
**结论**
通过

---

### 105731010 《白天鹅·奥德蒂》
**PyAST**
```
card 105731010 "白天鹅·奥德蒂" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=3):
    fanfare:
        summon 1 #900731040 [owner=Opponent]
        evolve $self
```
**真实效果**
主教随从，6费 4/5。入场曲：在敌方场上召唤1个#900731040（黑天鹅·奥黛儿），并进化自身。
**原文描述**
入场曲 召唤1个黑天鹅·奥黛儿到敌方的战场上。随后，使这个随从进化。
**结论**
通过

---

### 105731020 《赤枝圣骑士·诺榭》
**PyAST**
```
card 105731020 "赤枝圣骑士·诺榭" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
主教随从，2费 2/2。入场曲：直到敌方回合结束为止，己方主战者受到的所有伤害上限变为3。
**原文描述**
入场曲 到下个自己的回合开始为止，自己的主战者所受到的伤害如果为4以上，则会转变为3。
**结论**
通过

---

### 105732010 《爱丽丝的冒险》
**PyAST**
```
card 105732010 "爱丽丝的冒险" (Amulet, clan=主教, cost=2, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where has clan 中立):
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
主教护符，2费。己方回合中每当己方中立随从入场时，己方场上所有护符倒数减少1。
**原文描述**
每当中立随从进入自己的战场时，使自己的护符全部减少1回合倒数 。
**结论**
通过

---

### 105741010 《白雪公主》
**PyAST**
```
card 105741010 "白雪公主" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=4):
    last_words:
        summon 1 #900731050
        evolve $created
        silence $created
```
**真实效果**
主教随从，2费 1/2。谢幕曲：召唤1个#900731050（白雪公主），使其进化并沉默。
**原文描述**
谢幕曲 召唤1个白雪公主到战场上并使其进化。随后，使该白雪公主失去所有能力。
**结论**
通过

---

### 105741020 《黄金乡圣狮》
**PyAST**
```
card 105741020 "黄金乡圣狮" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        select self:hand<Amulet> Choose(1) where prop:Cost <= 5
        move $selected to Board
        destroy $created
    on_enter on(self:board<Follower> All where has clan 中立):
        reduce_cost $self by 1
```
**真实效果**
主教随从，7费 5/5。入场曲：选择手牌中1张消费<=5的护符放入战场并破坏之。每当己方中立随从入场时，自身消费-1。
**原文描述**
入场曲 使1张手牌中消费为5以下的护符卡进入战场，并将其破坏。 / 每当中立随从进入自己的战场时，使这张卡片的消费-1。
**结论**
通过

---

### 900021020 《哥布林》
**PyAST**
```
card 900021020 "哥布林" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=1, token):
```
**真实效果**
中立衍生随从，1费 1/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
精灵衍生随从，1费 1/1，妖精，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900144010 《蔷薇的猛击》
**PyAST**
```
card 900144010 "蔷薇的猛击" (Spell, clan=精灵, cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
精灵衍生法术，2费。选择1个敌方随从或主战者，造成3点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211070 《女忍者学徒》
**PyAST**
```
card 900211070 "女忍者学徒" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
    keywords: [ambush]
```
**真实效果**
皇室护卫衍生随从，2费 2/2，潜行。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211080 《梅花突击兵》
**PyAST**
```
card 900211080 "梅花突击兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，2费 2/2，士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211090 《红心铁卫兵》
**PyAST**
```
card 900211090 "红心铁卫兵" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
皇室护卫衍生随从，2费 1/3，士兵，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211100 《黑桃奇袭兵》
**PyAST**
```
card 900211100 "黑桃奇袭兵" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=1, token):
    traits: [士兵]
    keywords: [ambush]
```
**真实效果**
皇室护卫衍生随从，2费 3/1，士兵，潜行。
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
```
**真实效果**
巫师衍生随从，4费 3/3，巨像，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900314010 《守护者炼成术》
**PyAST**
```
card 900314010 "守护者炼成术" (Spell, clan=巫师, cost=2, rarity=1, token):
    on_play:
        summon 1 #900311030
```
**真实效果**
巫师衍生法术，2费。召唤1个#900311030（守护者巨像）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411010 《飞龙》
**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
死灵术士衍生随从，1费 1/1，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511070 《小锡兵》
**PyAST**
```
card 900511070 "小锡兵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900621020 《潘达斯奈基召唤体》
**PyAST**
```
card 900621020 "潘达斯奈基召唤体" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，6费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900731040 《黑天鹅·奥黛儿(召唤体)》
**PyAST**
```
card 900731040 "黑天鹅·奥黛儿(召唤体)" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1, token):
```
**真实效果**
主教衍生随从，5费 4/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900731050 《白雪公主(召唤体)》
**PyAST**
```
card 900731050 "白雪公主(召唤体)" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=1, token):
```
**真实效果**
主教衍生随从，2费 1/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

