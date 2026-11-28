# 钢铁的反叛者（SRN） · 进化后效果补全与审阅

> 进度：58 / 58（通过 58 / 错误 0 / 悬置 0）

---

### 112111030 《机械蓑衣虫》
**PyAST**
```
card 112111030 "机械蓑衣虫" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:hand<Card> Choose(1) where (has trait 机械 and base_card_id != 112111030)
        reduce_cost $selected by 1 [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 112821010 《机巧枪手》
**PyAST**
```
card 112821010 "机巧枪手" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            tutor self:deck<Card> Random(2) where has trait 创造物
            counter pp by 7
        else:
            tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 112431010 《翱翔的龙人》
**PyAST**
```
card 112431010 "翱翔的龙人" (Follower, clan=龙族, cost=1, atk=0, life=1, evolved_attack=1, evolved_life=2, rarity=3):
    keywords: [not_be_attacked]
    on_play on(self:hand<Spell> All):
        evolve $self
    strike if $self is Evolved:
        discard self:hand<Card> sort=Cost-asc Random(1)
        draw 1
```
**真实效果**
进化后身材为非标准 1/2；保留无法被攻击；进化后攻击时随机舍弃自己手牌中费用最低的 1 张卡牌，并抽取 1 张卡牌。
**原文描述**
进化后 1/2：无法对这个随从进行攻击。
攻击时 随机舍弃1张手牌中费用最低的卡牌，并抽取1张卡牌。
**结论**
通过

---

### 112011030 《哥布林机兵》
**PyAST**
```
card 112011030 "哥布林机兵" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 4/4；保留谢幕曲：增加 1 张修复模式（#900011040）到手牌中。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 112641020 《绯红抗战者·莫诺》
**PyAST**
```
card 112641020 "绯红抗战者·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, evolved_attack=6, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) >= 7:
            add_to_hand 1 #900641040
    on_evolve on($self):
        grant_keyword storm to $self
        grant_keyword ward to $self
        grant_ability to $self:
            turn_start turn=Self:
                deal 1 damage to self:leader
                deal 1 damage to $self
```
**真实效果**
进化后身材为非标准 6/6；进化时获得疾驰、守护，并获得「自己的回合开始时，给予自己的主战者与自身各 1 点伤害」能力。
**原文描述**
进化后 6/6：疾驰 
守护 
自己的回合开始时，给予自己的主战者与这个随从1点伤害。
**结论**
通过

---

### 112211010 《加农炮破坏者》
**PyAST**
```
card 112211010 "加农炮破坏者" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #900011050
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112311030 《马纳历亚富家子·希勒迪》
**PyAST**
```
card 112311030 "马纳历亚富家子·希勒迪" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #106312010
```
**真实效果**
进化后身材为标准 4/3；无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 112411030 《爆弹河豚》
**PyAST**
```
card 112411030 "爆弹河豚" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        if overflow:
            if $self is Evolved:
                deal 3 damage to self:board<Follower> All
                deal 3 damage to opponent:board<Follower> All
            else:
                deal 1 damage to self:board<Follower> All
                deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 4/4；自己的回合结束时，若觉醒已发动且自身已进化，则给予双方场上全体随从 3 点伤害（未进化时为 1 点）。
**原文描述**
进化后 4/4：自己的回合结束时，如果觉醒 状态已发动，则会给予双方的随从全体3点伤害。（包含这个随从）
**结论**
通过

---

### 112721020 《机翼飞鹰》
**PyAST**
```
card 112721020 "机翼飞鹰" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where has trait 机械
        buff $selected +1/+1
        grant_keyword rush to $selected
```
**真实效果**
进化后身材为标准 3/5；无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 112831010 《秩序之光·辛恩》
**PyAST**
```
card 112831010 "秩序之光·辛恩" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    evolve:
        add_to_hand 1 #900834040
```
**真实效果**
进化后身材为标准 4/4；保留守护；进化时增加 1 张混沌的觉醒（#900834040）到手牌中。
**原文描述**
进化后 4/4：守护 
进化时 增加1张混沌的觉醒卡牌到手牌中。
**结论**
通过

---

### 112111010 《白花弓手》
**PyAST**
```
card 112111010 "白花弓手" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 4/4；保留自己的其他随从进化时随机给予 1 个敌方随从 2 点伤害的效果。
**原文描述**
进化后 4/4：自己的回合中，当自己的其他随从进化时，随机给予1个敌方的随从2点伤害。
**结论**
通过

---

### 112811030 《试作型机械兵》
**PyAST**
```
card 112811030 "试作型机械兵" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spawn 2 #900811090 to Deck
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112511010 《幽魂作家》
**PyAST**
```
card 112511010 "幽魂作家" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #900511020
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            summon 3 #900511020
```
**真实效果**
进化后身材为标准 4/4；保留自己的其他随从进化时召唤 1 个怨灵（#900511020）到战场上的效果。
**原文描述**
进化后 4/4：自己的回合中，当自己的其他随从进化时，召唤1个怨灵到战场上。
**结论**
通过

---

### 112511020 《食尸鬼》
**PyAST**
```
card 112511020 "食尸鬼" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            if count($selected where has trait 机械) > 0:
                buff $self +1/+1
            destroy $selected
            draw 2
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 112721010 《异端女修士·梅鲁柯特》
**PyAST**
```
card 112721010 "异端女修士·梅鲁柯特" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 中立
```
**真实效果**
进化后身材为标准 3/4；无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 112521010 《死梦少女》
**PyAST**
```
card 112521010 "死梦少女" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    last_words:
        add_to_hand 1 #900523010
```
**真实效果**
进化后身材为标准 4/4；保留谢幕曲：增加 1 张深渊之梦（#900523010）到手牌中。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 112621010 《狱炎恶魔》
**PyAST**
```
card 112621010 "狱炎恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +count(self:board<Follower> other All)/+0
```
**真实效果**
进化后身材为标准 4/4；保留守护。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 112421010 《突击龙骑士》
**PyAST**
```
card 112421010 "突击龙骑士" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where has trait 机械) > 0:
            buff $self +1/+0
            grant_keyword rush to $self
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112211020 《不屈的司令官》
**PyAST**
```
card 112211020 "不屈的司令官" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=1):
    on_evolve on(self:board<Follower> other All):
        buff $trigger +0/+2
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            buff self:board<Follower> other All +0/+2
```
**真实效果**
进化后身材为标准 3/5；保留自己的其他随从进化时给予该随从 +0/+2 的效果。
**原文描述**
进化后 3/5：自己的回合中，当自己的其他随从进化时，给予该随从+0/+2效果。
**结论**
通过

---

### 112411010 《慈爱的龙战士》
**PyAST**
```
card 112411010 "慈爱的龙战士" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #900411030
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            summon 1 #900411030
```
**真实效果**
进化后身材为标准 3/5；保留自己的其他随从进化时召唤 1 只炽炎幼龙（#900411030）到战场上的效果。
**原文描述**
进化后 3/5：自己的回合中，当自己的其他随从进化时，召唤1只炽炎幼龙到战场上。
**结论**
通过

---

### 112011020 《雷鸣军神·福尼加尔》
**PyAST**
```
card 112011020 "雷鸣军神·福尼加尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    last_words if $self is Evolved:
        deal ctr:evolve_count damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 4/4；进化后获得谢幕曲：随机给予 1 个敌方随从与「本局对战中自己随从进化次数」等量的伤害。
**原文描述**
进化后 4/4：谢幕曲 随机给予1个敌方的随从X点伤害。X为「这场对战中，自己的随从进化的次数」。
**结论**
通过

---

### 112441020 《钢甲龙骑士·拜伦》
**PyAST**
```
card 112441020 "钢甲龙骑士·拜伦" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    on_enter on(self:board<Follower> other All):
        buff $trigger +1/+0
    on_enter on(self:board<Follower> other All where has trait 机械) if $self is Evolved:
        buff $trigger +0/+1
    evolve:
        summon 1 #900011050
```
**真实效果**
进化后身材为标准 4/4；保留其他随从进场时给予 +1/+0；进化后额外获得「其他机械随从进场时给予 +0/+1」；进化时召唤 1 个生产器械（#900011050）到战场上。
**原文描述**
进化后 4/4：每当其他随从进入自己的战场时，给予该随从+1/+0效果。
每当其他机械随从进入自己的战场时，给予该随从+0/+1效果。
进化时 召唤1个生产器械到战场上。
**结论**
通过

---

### 112141020 《双剑斗士·克里夫特》
**PyAST**
```
card 112141020 "双剑斗士·克里夫特" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:combo >= 2:
            select opponent:board<Follower> Choose(1)
            deal count(self:hand<Card> other All where has trait 机械) damage to $selected
    evolve:
        if ctr:combo >= 3:
            select opponent:board<Follower> +leader Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 4/4；进化时若本回合连击数（已使用卡牌数）为 3 以上，则选择敌方主战者或 1 个敌方随从，给予其 2 点伤害。
**原文描述**
进化后 4/4：进化时 如果本回合中已经使用的卡牌数为3张以上，则会给予敌方的主战者或1个敌方的随从2点伤害。
**结论**
通过

---

### 112811010 《人偶天使·蜜亚》
**PyAST**
```
card 112811010 "人偶天使·蜜亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        add_to_hand 1 #900811050
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            add_to_hand 2 #900811050
```
**真实效果**
进化后身材为标准 4/4；保留自己的其他随从进化时增加 1 张悬丝傀儡（#900811050）到手牌中的效果。
**原文描述**
进化后 4/4：自己的回合中，当自己的其他随从进化时，增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 112321020 《机械生命体》
**PyAST**
```
card 112321020 "机械生命体" (Follower, clan=巫师, cost=2, atk=3, life=1, rarity=2):
    on_play on(self:hand<Card> All where has trait 机械):
        draw 1
```
**真实效果**
进化后身材为标准 5/3；保留每当自己使用其他机械卡牌时抽取 1 张卡牌的效果。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 112711030 《灵白驯鹿》
**PyAST**
```
card 112711030 "灵白驯鹿" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $trigger [dur=ThisTurn]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 4/4；保留自己的其他随从进化时，到回合结束为止给予该随从伤害减免效果。
**原文描述**
进化后 4/4：自己的回合中，当自己的其他随从进化时，到回合结束为止，给予该随从「受到的伤害皆转变为0」效果。
**结论**
通过

---

### 112611010 《娇幼狼人·莉贝尔缇》
**PyAST**
```
card 112611010 "娇幼狼人·莉贝尔缇" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        deal 1 damage to opponent:leader
        restore 2 life to self:leader
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            deal 2 damage to opponent:leader
            restore 4 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；保留自己的其他随从进化时给予敌方主战者 1 点伤害并回复自己主战者 2 点生命值的效果。
**原文描述**
进化后 4/4：自己的回合中，当自己的其他随从进化时，给予敌方的主战者1点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 112341030 《魔法之王·所罗门》
**PyAST**
```
card 112341030 "魔法之王·所罗门" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900311150
        reduce_cost self:hand<Card> All where base_card_id==900311150 by ctr:spellboost
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112631020 《芭伦·双生之念》
**PyAST**
```
card 112631020 "芭伦·双生之念" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    choice: #900631040 if is Vengeance(self:leader)
    choice: #900631050 if is Vengeance(self:leader)
    fanfare:
        if is Vengeance(self:leader):
            select self:hand<Card> Choose(1) where (base_card_id==900631040 or base_card_id==900631050)
            spawn_copy 1 of $selected to Hand
    evolve:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900631040
            option 2:
                add_to_hand 1 #900631050
```
**真实效果**
进化后身材为标准 4/4；进化时从饥欲的猫头鹰（#900631040）与豹狮魔兽（#900631050）之中选择 1 张增加到手牌中。
**原文描述**
进化后 4/4：·饥欲的猫头鹰
·豹狮魔兽
进化时 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 112111020 《森之隐者》
**PyAST**
```
card 112111020 "森之隐者" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 机械
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112741010 《希望女王·莉迪耶尔》
**PyAST**
```
card 112741010 "希望女王·莉迪耶尔" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=4):
    on_healed on(self:leader):
        draw 1
    on_healed on(self:board<Follower> All):
        draw 1
    evolve:
        restore 2 life to self:leader
        restore 2 life to self:board<Follower> All
```
**真实效果**
进化后身材为标准 5/5；保留回复己方主战者或随从时抽 1 张牌的效果；进化时回复自己主战者与己方全体随从 2 点生命值。
**原文描述**
进化后 5/5：每当发动「回复自己的主战者或自己的随从（或是两者同时）」能力时，抽取1张卡牌。
进化时 回复自己的主战者与自己的随从全体2点生命值。
**结论**
通过

---

### 112231020 《哈古贝尔格之雷锤·特洛依雅》
**PyAST**
```
card 112231020 "哈古贝尔格之雷锤·特洛依雅" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 士兵) >= 2:
            grant_keyword rush to $self
        if count(self:hand<Card> other All where has trait 指挥官) >= 2:
            buff $self +1/+1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where has trait 指挥官) damage to $selected
```
**真实效果**
进化后身材为标准 4/4；进化时选择 1 个敌方随从，给予其与「自己手牌中的指挥官卡张数」等量的伤害。
**原文描述**
进化后 4/4：进化时 给予1个敌方的随从与「自己手牌中的指挥官卡张数」等量的伤害。
**结论**
通过

---

### 112211030 《鬼影暗杀者》
**PyAST**
```
card 112211030 "鬼影暗杀者" (Follower, clan=皇家护卫, cost=3, atk=4, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
进化后身材为标准 6/4；保留必杀（毁灭）。
**原文描述**
进化后 6/4：与进化前能力相同。
**结论**
通过

---

### 112611030 《钢翼夜蝠》
**PyAST**
```
card 112611030 "钢翼夜蝠" (Follower, clan=吸血鬼, cost=3, atk=1, life=1, rarity=1):
    last_words:
        summon 2 #900011050
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +4/+4
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：召唤 2 个生产器械（#900011050）到战场上。
**原文描述**
进化后 3/3：谢幕曲 召唤2个生产器械到战场上。
**结论**
通过

---

### 112711010 《铁腕女修士》
**PyAST**
```
card 112711010 "铁腕女修士" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 4/5；保留守护。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 112021020 《火焰军神·亚文哈尔》
**PyAST**
```
card 112021020 "火焰军神·亚文哈尔" (Follower, clan=中立, cost=3, atk=3, life=2, evolved_attack=3, evolved_life=2, rarity=2):
    on_evolve on(self:board<Follower> other All):
        evolve $self
    clash if $self is Evolved:
        deal 2 damage to $opposing
```
**真实效果**
进化后身材为非标准 3/2；进化后获得交战时给予交战的敌方随从 2 点伤害的效果。
**原文描述**
进化后 3/2：交战时 给予与这个随从交战的敌方随从2点伤害。
**结论**
通过

---

### 112331010 《机械魔导巨像》
**PyAST**
```
card 112331010 "机械魔导巨像" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=3):
    on_play on(self:hand<Card> All where has trait 机械):
        deal 2 damage to opponent:board<Follower> Random(1)
    evolve:
        add_to_hand 1 #900011040
```
**真实效果**
进化后身材为标准 5/4；保留使用其他机械卡时随机打 2 的效果；进化时增加 1 张修复模式（#900011040）到手牌中。
**原文描述**
进化后 5/4：每当自己使用其他的机械卡牌时，随机给予1个敌方的随从2点伤害。
进化时 增加1张修复模式卡牌到手牌中。
**结论**
通过

---

### 112811020 《爬行的史莱姆》
**PyAST**
```
card 112811020 "爬行的史莱姆" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=1):
    keywords: [not_be_attacked]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve $self
```
**真实效果**
进化后身材为标准 4/4；保留无法被攻击。
**原文描述**
进化后 4/4：无法对这个随从进行攻击。
**结论**
通过

---

### 112341010 《灭拳魔女·玛姬纱》
**PyAST**
```
card 112341010 "灭拳魔女·玛姬纱" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=4):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                summon 1 #900311020
        if ctr:earth_sigil > 1:
            pay earth_sigil(2):
                deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:earth_sigil > 2:
            pay earth_sigil(3):
                grant_keyword storm to $self
        if ctr:earth_sigil > 3:
            pay earth_sigil(4):
                buff $self +3/+3
```
**真实效果**
进化后身材为标准 5/4；无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 112831020 《无尽的人偶师》
**PyAST**
```
card 112831020 "无尽的人偶师" (Follower, clan=复仇者, cost=3, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900811050
    evolve:
        spawn 30 #900811050 to Deck
        grant_ability to self:leader unique="112831020_leader":
            turn_end turn=Self:
                draw 1
```
**真实效果**
进化后身材为非标准 3/3；进化时将 30 张悬丝傀儡（#900811050）置入牌堆中，并给予己方主战者「自己的回合结束时抽 1 张牌」的不可叠加能力。
**原文描述**
进化后 3/3：进化时 增加30张悬丝傀儡卡片到牌堆中。这场对战中，给予自己的主战者「自己的回合结束时，抽取1张卡片」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 112131020 《山岳少女·米萝洛》
**PyAST**
```
card 112131020 "山岳少女·米萝洛" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    on_play on(self:hand<Spell> All):
        evolve $self
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 112031020 《飓风军神·格里姆尼尔》
**PyAST**
```
card 112031020 "飓风军神·格里姆尼尔" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal ctr:evolve_count damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 4/5；保留守护。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 112511030 《骸骨翔机》
**PyAST**
```
card 112511030 "骸骨翔机" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #900011050
    last_words:
        summon 1 #900011050
```
**真实效果**
进化后身材为标准 5/5；保留谢幕曲：召唤 1 个生产器械（#900011050）到战场上。
**原文描述**
进化后 5/5：谢幕曲 召唤1个生产器械到战场上。
**结论**
通过

---

### 112341020 《苍蓝反叛者·坦忒拉》
**PyAST**
```
card 112341020 "苍蓝反叛者·坦忒拉" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=4):
    strike:
        counter pp by 1
    fanfare:
        add_to_hand 1 #900011040
    evolve:
        add_to_hand 1 #900344030
```
**真实效果**
进化后身材为标准 5/6；保留攻击时回复 1 点能量点；进化时增加 1 张苍奏之四（#900344030）到手牌中。
**原文描述**
进化后 5/6：攻击时 回复自己的能量点 1点。
进化时 增加1张苍奏之四卡牌到手牌中。
**结论**
通过

---

### 112541020 《丹紫抵御者·安涅儿》
**PyAST**
```
card 112541020 "丹紫抵御者·安涅儿" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=4):
    fanfare:
        if count(self:board<Follower> All where base_card_id==900541030) == 0:
            summon 1 #900541030
        else:
            add_to_hand 1 #900541040
    turn_end turn=Self:
        if count(self:board<Follower> All where base_card_id==900541030) == 0:
            summon 1 #900541030
        else:
            add_to_hand 1 #900541040
```
**真实效果**
进化后身材为标准 4/4；保留自己的回合结束时检查圆滚滚 1 号（#900541030）并召唤或增加瞬逝的幸福（#900541040）到手牌的效果。
**原文描述**
进化后 4/4：自己的回合结束时，如果自己的战场上没有圆滚滚1号，则会召唤1个圆滚滚1号到战场上。如果自己的战场上有圆滚滚1号，则会增加1张瞬逝的幸福卡牌到手牌中。
**结论**
通过

---

### 112411020 《机装潜将》
**PyAST**
```
card 112411020 "机装潜将" (Follower, clan=龙族, cost=4, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900444020
        summon 1 #900011050
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 112121010 《铁弓射手》
**PyAST**
```
card 112121010 "铁弓射手" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal (count(self:board<Follower> All where has trait 机械) * 2) damage to $selected
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 112741020 《残缺的圣女·莉莫涅姆》
**PyAST**
```
card 112741020 "残缺的圣女·莉莫涅姆" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
    evolve:
        grant_ability to self:leader unique="112741020_leader":
            on_destroy on(self:board<Follower> All where has trait 机械):
                add_to_hand 1 #900744010
```
**真实效果**
进化后身材为标准 6/5；进化时给予己方主战者「每当自己的机械随从被破坏时，增加 1 张莉莫涅姆的救赎（#900744010）到手牌中」的不可叠加能力。
**原文描述**
进化后 6/5：进化时 这场对战中，给予自己的主战者「每当自己的机械随从被破坏时，增加1张莉莫涅姆的救赎卡牌到手牌中」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 112231010 《虐袭城塞》
**PyAST**
```
card 112231010 "虐袭城塞" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=3):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff $self +3/+3
            grant_keyword free_evolve to $self
    evolve:
        if count(self:hand<Card> All where has trait 机械) >= 2:
            summon 3 #900011050
```
**真实效果**
进化后身材为标准 6/5；进化时若自己手牌中的机械卡牌为 2 张以上，则召唤 3 个生产器械（#900011050）到战场上。
**原文描述**
进化后 6/5：进化时 如果自己的手牌中机械卡牌张数为2张以上，则会召唤3个生产器械到战场上。
**结论**
通过

---

### 112011010 《辣妹天使·阿尔蒂丝》
**PyAST**
```
card 112011010 "辣妹天使·阿尔蒂丝" (Follower, clan=中立, cost=4, atk=3, life=4, evolved_attack=6, evolved_life=5, rarity=1):
    last_words:
        if $self is Evolved:
            deal 2 damage to opponent:leader
        else:
            restore 2 life to self:leader
```
**真实效果**
进化后身材为非标准 6/5；进化后的谢幕曲改为给予敌方主战者 2 点伤害（未进化时为回复自己主战者 2 点生命值）。
**原文描述**
进化后 6/5：谢幕曲 给予敌方的主战者2点伤害。
**结论**
通过

---

### 112241010 《苍空剑士·莉夏》
**PyAST**
```
card 112241010 "苍空剑士·莉夏" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where has trait 士兵):
        evolve $self
    strike if $self is Evolved:
        if count(self:board<Follower> All where base_card_id==900241050) == 0:
            summon 1 #900241050
        if prop:TurnIndex >= 10:
            add_to_hand 1 #900244010
```
**真实效果**
进化后身材为标准 5/5；进化后攻击时，若自己战场上没有黄昏之刃·奈诺（#900241050）则召唤 1 个到战场上，且若当前为自己的第 10 回合以上，则增加 1 张暮光之刃（#900244010）到手牌中。
**原文描述**
进化后 5/5：攻击时 如果自己的战场上没有黄昏之刃·奈诺，则会召唤1个黄昏之刃·奈诺到战场上。
攻击时 如果本回合为自己的第10回合以上，则会增加1张暮光之刃卡牌到手牌中。
**结论**
通过

---

### 112611020 《战狂恶魔》
**PyAST**
```
card 112611020 "战狂恶魔" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword ignore_guard to $self
        if prop:Attack($self) >= 6:
            grant_keyword rush to $self
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 112821020 《疾速机兵》
**PyAST**
```
card 112821020 "疾速机兵" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        add_to_hand 1 #107813030
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 5/6；无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 112221020 《机刃士兵》
**PyAST**
```
card 112221020 "机刃士兵" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=2):
    strike:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            deal 2 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 6/6；保留攻击时对敌方全体随从造成 1 点（场上有其他机械随从时改为 2 点）伤害的效果。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 112311020 《机装术师》
**PyAST**
```
card 112311020 "机装术师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 2:
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 112731020 《希望守护者·索妮亚》
**PyAST**
```
card 112731020 "希望守护者·索妮亚" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=3):
    keywords: [ward, untouchable]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            grant_keyword cannot_destroy to $self
```
**真实效果**
进化后身材为标准 6/6；保留守护与敌方能力无法指定。
**原文描述**
进化后 6/6：守护 
敌方的能力无法指定此卡片。
**结论**
通过

---

### 112531020 《业火魔犬》
**PyAST**
```
card 112531020 "业火魔犬" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword free_evolve to $self
    evolve:
        pay shadow(6):
            grant_ability to $self:
                turn_end turn=Self:
                    repeat 4 times:
                        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 6/6；进化时死灵术 6：获得「自己的回合结束时，随机给予 1 个敌方随从 1 点伤害，进行 4 次」的能力。
**原文描述**
进化后 6/6：进化时 死灵术 6； 获得「自己的回合结束时，随机给予1个敌方的随从1点伤害。此行动将进行4次」效果。
**结论**
通过

---

### 112521020 《机甲傀儡》
**PyAST**
```
card 112521020 "机甲傀儡" (Follower, clan=死灵术士, cost=5, atk=2, life=5, rarity=2):
    keywords: [rush, bane]
```
**真实效果**
进化后身材为标准 4/7；保留突进与必杀（毁灭）。
**原文描述**
进化后 4/7：与进化前能力相同。
**结论**
通过

---

### 112321010 《马纳历亚领导者·汉纳》
**PyAST**
```
card 112321010 "马纳历亚领导者·汉纳" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        add_to_hand 1 #107324010
```
**真实效果**
进化后身材为标准 6/7；无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 112641010 《魔眼蛇神·美杜莎》
**PyAST**
```
card 112641010 "魔眼蛇神·美杜莎" (Follower, clan=吸血鬼, cost=5, atk=2, life=4, rarity=4):
    turn_end turn=Self:
        grant_keyword bane to self:board<Follower> Random(1) where base_card_id==900611020
    turn_end turn=Self:
        grant_keyword ward to self:board<Follower> Random(1) where base_card_id==900611020
    fanfare:
        summon 3 #900611020
    evolve:
        add_to_hand 1 #900641010
```
**真实效果**
进化后身材为标准 4/6；保留回合结束时赋予己方毒蛇必杀与守护的效果；进化时增加 1 张梅杜希亚娜（#900641010）到手牌中。
**原文描述**
进化后 4/6：自己的回合结束时，随机给予1只自己的毒蛇 毁灭 效果。
自己的回合结束时，随机给予1只自己的毒蛇 守护 效果。
进化时 增加1张梅杜希亚娜卡牌到手牌中。
**结论**
通过

---

### 112121020 《大自然守护者》
**PyAST**
```
card 112121020 "大自然守护者" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=2):
    keywords: [ward]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #112121020
            grant_keyword cannot_attack to opponent:board<Follower> Choose(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 6/7；保留守护。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 112711020 《花之翼族》
**PyAST**
```
card 112711020 "花之翼族" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=1):
    on_destroy turn=Self on(self:board<Amulet> All):
        evolve $self
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
进化后身材为标准 5/7；无进化后效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 112541010 《永恒新娘·赛蕾丝》
**PyAST**
```
card 112541010 "永恒新娘·赛蕾丝" (Follower, clan=死灵术士, cost=5, atk=1, life=4, rarity=4):
    turn_end turn=Self:
        restore 3 life to self:leader
    clash:
        deal 3 damage to $opposing
    fanfare:
        add_to_hand 1 #900511170
```
**真实效果**
进化后身材为标准 3/6；保留回合结束回复主战者 3 生命与交战时对敌方随从造成 3 点伤害的效果。
**原文描述**
进化后 3/6：自己的回合结束时，回复自己的主战者3点生命值。
交战时 给予与这个随从交战的敌方随从3点伤害。
**结论**
通过

---

### 112621020 《铁刃之恶鬼》
**PyAST**
```
card 112621020 "铁刃之恶鬼" (Follower, clan=吸血鬼, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        draw count(self:board<Follower> All where has trait 机械)
    evolve:
        if count(self:hand<Card> All where has trait 机械) >= 2:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 6/5；进化时若自己手牌中的机械卡牌为 2 张以上，则选择 1 个敌方随从并给予其 2 点伤害。
**原文描述**
进化后 6/5：进化时 如果自己的手牌中机械卡牌张数为2张以上，则会给予1个敌方的随从2点伤害。
**结论**
通过

---

### 112431020 《灾厄之龙》
**PyAST**
```
card 112431020 "灾厄之龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        add_to_hand 1 #104424010
        if overflow:
            reduce_cost self:hand<Spell> All where base_card_id==104424010 by 1
```
**真实效果**
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 112741030 《欺瞒之伪神》
**PyAST**
```
card 112741030 "欺瞒之伪神" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        counter X on $self = 4
        move self:deck<Amulet> Random(1) where (has clan 主教 and prop:Cost == split:X(2)#0) to Board -> $s1
        invoke_ability on_play on $s1
        move self:deck<Amulet> Random(1) where (has clan 主教 and prop:Cost == split:X(2)#1) to Board -> $s2
        invoke_ability on_play on $s2
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 112241030 《紫电之黑豹》
**PyAST**
```
card 112241030 "紫电之黑豹" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=4):
    on_draw on($self):
        reveal $self
        buff self:board<Follower> Random(1) +1/+0
    fanfare:
        select self:board<Follower> other Choose(1) where (not is Evolved and has state Buffed)
        evolve $selected
```
**真实效果**
进化后身材为标准 6/7；无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 112021010 《美食天使·叶卡莉奴》
**PyAST**
```
card 112021010 "美食天使·叶卡莉奴" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=2):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            restore 10 life to self:leader
        else:
            restore 6 life to self:leader
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 112141010 《女王之剑·辛西亚》
**PyAST**
```
card 112141010 "女王之剑·辛西亚" (Follower, clan=精灵, cost=6, atk=5, life=7, rarity=4):
    on_evolve on(self:board<Follower> other All):
        summon 2 #900111020
    fanfare:
        select self:board<Follower> other Choose(1) where (not is Evolved and has clan 精灵)
        grant_keyword free_evolve to $selected
    evolve:
        summon 2 #900111010
```
**真实效果**
进化后身材为标准 7/9；保留其他随从进化时召唤 2 个妖精萤火（#900111020）；进化时召唤 2 个妖精（#900111010）到战场上。
**原文描述**
进化后 7/9：自己的回合中，当自己的其他随从进化时，召唤2个妖精萤火到战场上。
进化时 召唤2个妖精到战场上。
**结论**
通过

---

### 112641030 《钢之暗夜眷属·诗雷》
**PyAST**
```
card 112641030 "钢之暗夜眷属·诗雷" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        if count(self:hand<Card> other All) >= 7:
            grant_keyword drain to $self
        if count(self:hand<Card> other All where has trait 机械) >= 3 and count(self:hand<Card> other All where has trait 机械) <= 5:
            grant_keyword rush to $self
        if count(self:hand<Card> other All where has trait 机械) >= 6:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 112841030 《埃亚隆支配者·贝尔弗特》
**PyAST**
```
card 112841030 "埃亚隆支配者·贝尔弗特" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        banish self:deck<Card> All where has trait 机械 -> $b
        counter X on $self = count($b)
        repeat split:X(3)#0 times:
            spawn 1 #900841090 to Deck
        repeat split:X(3)#1 times:
            spawn 1 #900841100 to Deck
        repeat split:X(3)#2 times:
            spawn 1 #900841110 to Deck
    evolve:
        tutor self:deck<Card> Random(1) where has trait 机械
```
**真实效果**
进化后身材为标准 8/8；进化时从自己的牌堆中随机检索 1 张机械卡牌到手牌中。
**原文描述**
进化后 8/8：进化时 随机将1张机械卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 112241020 《纯铁英雄·约翰》
**PyAST**
```
card 112241020 "纯铁英雄·约翰" (Follower, clan=皇家护卫, cost=7, atk=5, life=6, rarity=4):
    keywords: [rush]
    on_destroy on(self:board<Follower> All where has trait 机械):
        reduce_cost $self by 1
    on_enter on(self:board<Follower> other All where has trait 机械):
        grant_keyword rush to $trigger
```
**真实效果**
进化后身材为标准 7/8；保留突进及其他机械随从进场时赋予突进的效果。
**原文描述**
进化后 7/8：突进 
每当其他的机械随从进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 112731010 《机装神父》
**PyAST**
```
card 112731010 "机装神父" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=3):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare:
        add_to_hand 1 #900011040
        set_cost self:hand<Card> All where base_card_id==900011040 to 0
```
**真实效果**
进化后身材为标准 7/7；保留守护与受到伤害上限为 3 的光环效果。
**原文描述**
进化后 7/7：守护 
这个随从受到的伤害如果为4以上，则会转变为3。
**结论**
通过

---

### 112131010 《机攻枪精灵》
**PyAST**
```
card 112131010 "机攻枪精灵" (Follower, clan=精灵, cost=7, atk=6, life=3, rarity=3):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
            deal (prop:Attack($self) - prop:Life($opposing)) damage to opponent:leader
```
**真实效果**
进化后身材为标准 8/5；保留突进及攻击随从时减伤与贯通伤害主战者的效果。
**原文描述**
进化后 8/5：与进化前能力相同。
**结论**
通过

---

### 112421020 《灭炮龙人》
**PyAST**
```
card 112421020 "灭炮龙人" (Follower, clan=龙族, cost=7, atk=6, life=6, rarity=2):
    turn_end turn=Self:
        deal count(self:board<Follower> All where has trait 机械) damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 8/8；保留自己回合结束时对敌方全体随从造成与自己场上机械随从数等量伤害的效果。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 112441010 《天空的霸主·法露特》
**PyAST**
```
card 112441010 "天空的霸主·法露特" (Follower, clan=龙族, cost=7, atk=5, life=4, rarity=4):
    keywords: [storm]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                select self:hand<Follower> Random(1) where has clan 龙
                buff $selected +3/+1
```
**真实效果**
进化后身材为标准 7/6；保留疾驰与谢幕曲效果。
**原文描述**
进化后 7/6：与进化前能力相同。
**结论**
通过

---

### 112041020 《至高战神·奥丁》
**PyAST**
```
card 112041020 "至高战神·奥丁" (Follower, clan=中立, cost=7, atk=4, life=3, rarity=4):
    keywords: [storm]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to $opposing
    turn_start zone=Deck turn=Self:
        if prop:TurnIndex >= 10 and ctr:evolve_count >= 6:
            invoke_self
```
**真实效果**
进化后身材为标准 6/5；保留疾驰与攻击随从时的先制伤害效果。
**原文描述**
进化后 6/5：疾驰 
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 112841010 《百机之王·格莱亚斯》
**PyAST**
```
card 112841010 "百机之王·格莱亚斯" (Follower, clan=复仇者, cost=7, atk=4, life=7, rarity=4):
    keywords: [rush]
    on_damaged on($self) if prop:Life($trigger) > 0:
        summon 1 #900011050
    fanfare:
        add_to_hand 1 #900841070
        add_to_hand 1 #900841080
```
**真实效果**
进化后身材为标准 6/9；保留突进与受伤存活时召唤生产器械（#900011050）的效果。
**原文描述**
进化后 6/9：突进 
如果这个随从受到伤害后仍未被破坏，则会召唤1个生产器械到战场上。
**结论**
通过

---

### 112231030 《魔雾公爵·亚卓德》
**PyAST**
```
card 112231030 "魔雾公爵·亚卓德" (Follower, clan=皇家护卫, cost=7, atk=3, life=4, rarity=3):
    accelerate #112231030 (cost=2):
        on_play:
            modes Random(pick=1):
                option 1:
                    summon 1 #900211090
                option 2:
                    summon 1 #900211100
    fanfare:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 5/6；无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 112041010 《机械神》
**PyAST**
```
card 112041010 "机械神" (Follower, clan=中立, cost=8, atk=5, life=5, rarity=4):
    accelerate #112041010 (cost=3):
        on_play:
            repeat count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) times:
                deal 1 damage to opponent:board<Follower> Random(1)
    fanfare:
        select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) where (has trait 机械 and base_card_id != 112041010)
        spawn_copy 1 of $selected to Board
```
**真实效果**
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 112311010 《魔刃少女》
**PyAST**
```
card 112311010 "魔刃少女" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=1):
    accelerate #112311010 (cost=1):
        on_play:
            summon 1 #900312010
    fanfare:
        repeat 2 times:
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 112531010 《浩劫死灵法师》
**PyAST**
```
card 112531010 "浩劫死灵法师" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=3):
    fanfare:
        pay shadow(12):
            counter X on $self = 12
            reanimate(split:X(3)#0)
            reanimate(split:X(3)#1)
            reanimate(split:X(3)#2)
```
**真实效果**
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 112031010 《机甲天使》
**PyAST**
```
card 112031010 "机甲天使" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=3):
    accelerate #112031010 (cost=2):
        on_play:
            summon 2 #900011050
    keywords: [ward]
    fanfare:
        summon 2 #900011050
```
**真实效果**
进化后身材为标准 8/8；保留守护。
**原文描述**
进化后 8/8：守护
**结论**
通过

---

### 112841020 《水银圣盾·席翁》
**PyAST**
```
card 112841020 "水银圣盾·席翁" (Follower, clan=复仇者, cost=8, atk=7, life=7, rarity=4):
    accelerate #112841020 (cost=3):
        on_play:
            buff self:board<Follower> All where not has trait 创造物 +1/+1
            buff self:board<Follower> All where has trait 创造物 +2/+2
    keywords: [cannot_destroy]
    fanfare:
        grant_ability to $self:
            aura:
                damage_modifier TakenCap amount=1 mask=All reduce on self:leader
```
**真实效果**
进化后身材为标准 9/9；保留无法被卡牌能力破坏。
**原文描述**
进化后 9/9：卡牌的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 112141030 《伏贾诺沼泽之主》
**PyAST**
```
card 112141030 "伏贾诺沼泽之主" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=4):
    keywords: [ambush]
    fanfare:
        grant_ability to self:leader unique="112141030_leader":
            on_return_to_hand turn=Self on(self:board<Card> All):
                deal 2 damage to opponent:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        bounce $selected
```
**真实效果**
进化后身材为标准 8/8；保留潜行；进化时选择 1 个敌方随从使其返回敌方手牌中。
**原文描述**
进化后 8/8：潜行 
进化时 使1个敌方的随从回到敌方的手牌中。
**结论**
通过

---

### 112631010 《破灭的魅魔》
**PyAST**
```
card 112631010 "破灭的魅魔" (Follower, clan=吸血鬼, cost=10, atk=6, life=6, rarity=3):
    on_evolve on(self:board<Follower> other All):
        reduce_cost $self by 1
    fanfare:
        deal 3 damage to opponent:leader
        deal 3 damage to opponent:board<Follower> All
        if is Vengeance(self:leader):
            summon 2 #900611020
            grant_keyword ward to self:board<Follower> All where base_card_id==900611020
```
**真实效果**
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 112331020 《未知探求者·克拉克》
**PyAST**
```
card 112331020 "未知探求者·克拉克" (Follower, clan=巫师, cost=10, atk=2, life=3, rarity=3):
    accelerate #112331020 (cost=2):
        on_play:
            summon 1 #900312010
            add_to_hand 1 #900311080
    fanfare:
        counter pp by 10
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                banish self:hand All
                draw 9
```
**真实效果**
进化后身材为标准 4/5；无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 112441030 《深海霸王·达贡》
**PyAST**
```
card 112441030 "深海霸王·达贡" (Follower, clan=龙族, cost=10, atk=10, life=10, rarity=4):
    keywords: [max_attacks_per_turn(3)]
    aura:
        damage_modifier TakenCap amount=4 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 12/12；保留每回合可攻击 3 次与受到伤害上限为 4 的光环效果。
**原文描述**
进化后 12/12：与进化前能力相同。
**结论**
通过
