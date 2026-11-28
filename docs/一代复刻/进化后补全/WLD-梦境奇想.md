# WLD 梦境奇想 · 进化后效果补全与审阅

> 进度：80 / 80（通过 80 / 错误 0 / 悬置 0）

---

### 105021010 《歌剧姬·菲莉亚》
**PyAST**
```
card 105021010 "歌剧姬·菲莉亚" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    evolve:
        buff self:board<Follower> other All where has clan 中立 +1/+1
```
**真实效果**
进化后 4/4。进化时，使自己的其他中立随从全体获得+1/+1。
**原文描述**
进化后 4/4：进化时 给予全部自己的其他中立随从+1/+1效果。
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
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后 4/4。交战时，到回合结束为止获得+2/+0。
**原文描述**
进化后 4/4：交战时 到回合结束为止获得+2/+0效果。
**结论**
通过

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
进化后 2/6。拥有【守护】。
**原文描述**
进化后 2/6：守护
**结论**
通过

---

### 105221030 《尖刃刺鼠》
**PyAST**
```
card 105221030 "尖刃刺鼠" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=2):
    on_destroy on(opponent:board<Follower> All):
        buff $self +1/+0
```
**真实效果**
进化后 3/5。每当敌方随从被破坏时，自身获得+1/+0。
**原文描述**
进化后 3/5：每当敌方的随从被破坏时，获得+1/+0效果。
**结论**
通过

---

### 105231010 《小红帽·梅西》
**PyAST**
```
card 105231010 "小红帽·梅西" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    evolve:
        if count(self:board<Follower> All where has clan 中立) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 4/4。进化时，若自己战场上有中立随从，则选择1个敌方随从并将其破坏。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有中立随从，则会破坏1个敌方的随从。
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
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后 4/3。谢幕曲：使自己手牌中全部卡片魔力增幅+1。
**原文描述**
进化后 4/3：谢幕曲 发动魔力增幅。
**结论**
通过

---

### 105411010 《龙人召唤师》
**PyAST**
```
card 105411010 "龙人召唤师" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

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
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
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
进化后 3/6。攻击时，消费4点墓地（死灵术 4），自身获得+2/+0。
**原文描述**
进化后 3/6：攻击时 死灵术 4； 获得+2/+0效果。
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
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后 4/4。每当其他中立随从进入自己战场时，自身获得【突进】。
**原文描述**
进化后 4/4：当其他中立随从进入自己的战场时，获得突进 效果。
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
进化后 5/3。攻击力为1的随从无法对这个随从进行攻击。
**原文描述**
进化后 5/3：攻击力为1的随从无法对这个随从进行攻击。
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
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 105741010 《白雪公主》
**PyAST**
```
card 105741010 "白雪公主" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=4, evolved_attack=2, evolved_life=3):
    last_words:
        summon 1 #105741010
        evolve $created
        silence $created
```
**真实效果**
进化后 2/3（非标准身材）。谢幕曲：召唤1个白雪公主到战场上并使其进化，随后使其失去所有能力。
**原文描述**
进化后 2/3：谢幕曲 召唤1个白雪公主（进化前）到战场上并使其进化。随后，使该白雪公主失去所有能力。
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
进化后 4/4。拥有【守护】。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 105011030 《哥布林队长》
**PyAST**
```
card 105011030 "哥布林队长" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        summon 1 #100011010
```
**真实效果**
进化后 3/4。自己的回合结束时，召唤1个哥布林到战场上。
**原文描述**
进化后 3/4：自己的回合结束时，召唤1个哥布林到战场上。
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
进化后 4/7。进入战场时与自己回合开始时获得【无法攻击】；每当自己的其他随从进行攻击时，移除自身的【无法攻击】。
**原文描述**
进化后 4/7：这个随从于进入战场时与自己的回合开始时，转变为无法进行攻击。 
每当自己的其他随从进行攻击时，使这个随从可进行攻击。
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
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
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
进化后 3/6。交战时，破坏与这个随从交战的敌方随从，并失去此能力。
**原文描述**
进化后 3/6：交战时 破坏与这个随从交战的敌方随从，并失去此交战时 能力。
**结论**
通过

---

### 105211030 《兔耳亲卫官》
**PyAST**
```
card 105211030 "兔耳亲卫官" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        draw count(self:board<Card> All where has clan 中立)
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 105221010 《狩鬼少女·小桃》
**PyAST**
```
card 105221010 "狩鬼少女·小桃" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    clash:
        if prop:Attack($opposing) >= 5:
            grant_keyword bane to $self [dur=ThisTurn]
```
**真实效果**
进化后 4/4。拥有【突进】；交战时，若敌方随从攻击力为5以上，则到回合结束为止获得【必杀】。
**原文描述**
进化后 4/4：突进 
交战时 如果与攻击力为5以上的敌方随从交战，则到回合结束为止获得必杀 效果。
**结论**
通过

---

### 105221020 《老爷爷与老奶奶》
**PyAST**
```
card 105221020 "老爷爷与老奶奶" (Follower, clan=皇家护卫, cost=3, atk=1, life=4, rarity=2, evolved_attack=2, evolved_life=5):
    keywords: [max_attacks_per_turn(2)]
    on_evolve:
        grant_keyword bane to $self
```
**真实效果**
进化后 2/5（非标准身材）。1回合可进行2次攻击；进化时获得【必杀】。
**原文描述**
进化后 2/5：必杀 
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 105241010 《仙杜瑞拉》
**PyAST**
```
card 105241010 "仙杜瑞拉" (Follower, clan=皇家护卫, cost=3, atk=4, life=4, rarity=4):
    on_enter on(self:board<Follower> other All where has clan 皇室护卫):
        bounce $self
```
**真实效果**
进化后 6/6。每当自己的其他皇家护卫随从进入战场时，使自身回到手牌中。
**原文描述**
进化后 6/6：自己的其他皇家护卫随从进入战场时，使这个随从回到手牌中。
**结论**
通过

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
                lose_this_ability
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 105341020 《被唤醒的禁忌》
**PyAST**
```
card 105341020 "被唤醒的禁忌" (Follower, clan=巫师, cost=3, atk=6, life=6, rarity=3, evolved_attack=6, evolved_life=6):
    aura if not is Evolved:
        grant_keyword cannot_attack to $self
    on_add_to_hand turn=Self on(self:hand All):
        if count(self:hand All) == 9 and not is Evolved($self):
            evolve $self
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
进化后 6/6（非标准身材）。未进化时拥有【无法攻击】，进化后解除限制可以进行攻击。
**原文描述**
进化后 6/6：（可以进行攻击）
**结论**
通过

---

### 105421020 《龙技达人》
**PyAST**
```
card 105421020 "龙技达人" (Follower, clan=龙族, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    clash:
        if overflow:
            buff $self +4/+0 [dur=ThisTurn]
```
**真实效果**
进化后 3/6。拥有【守护】；交战时，若已觉醒，则到回合结束为止获得+4/+0。
**原文描述**
进化后 3/6：守护 
交战时 如果觉醒 状态已发动，则会到回合结束为止获得+4/+0效果。
**结论**
通过

---

### 105431010 《戏曲龙剑士》
**PyAST**
```
card 105431010 "戏曲龙剑士" (Follower, clan=龙族, cost=3, atk=5, life=6, rarity=3, evolved_attack=5, evolved_life=6):
    keywords: [ward]
    fanfare:
        summon 1 #900411010 [owner=Opponent]
    evolve:
        select opponent:board<Follower> Choose(1) where base_card_id==900411010
        banish $selected
```
**真实效果**
进化后 5/6（非标准身材）。拥有【守护】；进化时，选择1只敌方战场上的飞龙并使其消失。
**原文描述**
进化后 5/6：守护 
进化时 使1只敌方战场上的飞龙消失。
**结论**
通过

---

### 105431020 《赤翼猛龙》
**PyAST**
```
card 105431020 "赤翼猛龙" (Follower, clan=龙族, cost=3, atk=0, life=5, rarity=3, evolved_attack=10, evolved_life=10):
    aura if not is Evolved:
        grant_keyword cannot_attack to $self
    turn_end turn=Self if is Evolved:
        destroy $self
```
**真实效果**
进化后 10/10（非标准身材）。进化后解除【无法攻击】限制可以进行攻击；自己回合结束时，若已进化则破坏这个随从。
**原文描述**
进化后 10/10：（可以进行攻击） 
自己的回合结束时，破坏这个随从。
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
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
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
进化后 5/4。拥有【守护】与【不可被指定】。
**原文描述**
进化后 5/4：守护 
敌方的能力无法指定此卡片。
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
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后 3/5。拥有【潜行】；自己的其他随从进行攻击时，使该随从到回合结束为止获得+1/+0。
**原文描述**
进化后 3/5：潜行 
自己的其他随从进行攻击时，使该随从到回合结束为止获得+1/+0效果。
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
    evolve:
        buff self:hand<Follower> All where has clan 中立 +0/+1
        buff self:board<Follower> other All where has clan 中立 +0/+1
```
**真实效果**
进化后 5/6。进化时，给予自己手牌中全部的中立随从卡与自己的其他中立随从全体+0/+1。
**原文描述**
进化后 5/6：进化时 给予自己手牌中全部的中立随从卡与自己的其他中立随从全体+0/+1效果。
**结论**
通过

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
进化后 4/6，无进化后效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 105121020 《雪原战士》
**PyAST**
```
card 105121020 "雪原战士" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    keywords: [rush]
    on_attack_destroy turn=Self:
        buff $self +1/+1
```
**真实效果**
进化后 5/5（注：原卡面基准身材在 pack 中为 3/4）。拥有【突进】；自己的回合中，攻击并破坏敌方随从后若自身仍在场，则获得+1/+1。
**原文描述**
进化后 5/5：突进 
自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会获得+1/+1效果。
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
进化后 5/5。每当妖精进入自己战场时，使其到回合结束为止获得+1/+0与【疾驰】。
**原文描述**
进化后 5/5：给予每个进入自己战场的妖精到回合结束为止+1/+0与疾驰 效果。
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
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 105411020 《巨龟长老》
**PyAST**
```
card 105411020 "巨龟长老" (Follower, clan=龙族, cost=4, atk=2, life=4, rarity=1):
    fanfare:
        if overflow:
            recover_ep 1
```
**真实效果**
进化后 4/6，无进化后效果。
**原文描述**
进化后 4/6：(无效果)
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
进化后 2/5。拥有【必杀】；交战时抽取1张卡片。
**原文描述**
进化后 2/5：必杀 
交战时 抽取1张卡片。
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
进化后 6/5，无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 105541020 《灾厄的尸魔王》
**PyAST**
```
card 105541020 "灾厄的尸魔王" (Follower, clan=死灵术士, cost=4, atk=5, life=4, rarity=4, evolved_attack=5, evolved_life=4):
    aura if not is Evolved:
        grant_keyword cannot_attack to $self
    turn_start turn=Self:
        pay shadow(4):
            evolve $self
    last_words if is Evolved:
        summon 1 #105541020
```
**真实效果**
进化后 5/4（非标准身材）。进化后解除【无法攻击】限制可以进行攻击；谢幕曲（已进化时）召唤1个灾厄的尸魔王（进化前）到战场上。
**原文描述**
进化后 5/4：（可以进行攻击）
谢幕曲 召唤1个灾厄的尸魔王（进化前）到战场上。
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
进化后 6/5，无进化后效果。
**原文描述**
进化后 6/5：(无效果)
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
进化后 5/7。拥有【突进】；攻击时，若对攻击力为5以上的随从进行攻击，则到回合结束为止自身受到的所有伤害转变为0。
**原文描述**
进化后 5/7：突进 
攻击时 如果对攻击力为5以上的随从进行攻击，则到回合结束为止，这个随从所受到的伤害皆转变为0。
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
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后 6/6。拥有【守护】。
**原文描述**
进化后 6/6：守护
**结论**
通过

---

### 105211010 《女忍者大师》
**PyAST**
```
card 105211010 "女忍者大师" (Follower, clan=皇家护卫, cost=5, atk=3, life=2, rarity=1):
    keywords: [ambush]
    fanfare:
        summon 1 #100211060
```
**真实效果**
进化后 5/4。拥有【潜行】。
**原文描述**
进化后 5/4：潜行
**结论**
通过

---

### 105231020 《银岭的秘剑士》
**PyAST**
```
card 105231020 "银岭的秘剑士" (Follower, clan=皇家护卫, cost=5, atk=3, life=4, rarity=3, evolved_attack=4, evolved_life=5):
    keywords: [bane, ward]
    strike if is Evolved:
        if not is CurrentAttackHitLeader:
            destroy $opposing
```
**真实效果**
进化后 4/5（非标准身材）。拥有【必杀】与【守护】；攻击时（已进化时），若对随从进行攻击，则在计算伤害之前破坏目标随从。
**原文描述**
进化后 4/5：必杀 
守护 
攻击时 如果对随从进行攻击，则会在计算伤害之前便破坏目标随从。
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
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 105331010 《鲁纳尔的魔法师·普丽丝》
**PyAST**
```
card 105331010 "鲁纳尔的魔法师·普丽丝" (Follower, clan=巫师, cost=5, atk=3, life=6, rarity=3, evolved_attack=4, evolved_life=7):
    fanfare [enhance(7)]:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> other All where has clan 中立) damage to $selected
        if ctr:pp_at_play >= 7:
            evolve $self
    on_evolve:
        grant_keyword storm to $self
```
**真实效果**
进化后 4/7（非标准身材）。进化时获得【疾驰】。
**原文描述**
进化后 4/7：疾驰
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
                lose_this_ability
```
**真实效果**
进化后 6/7。谢幕曲：下个自己的回合开始时，使自己手牌中的法术卡全部消失。
**原文描述**
进化后 6/7：谢幕曲 下个自己的回合开始时，使自己手牌中的法术卡全部消失。
**结论**
通过

---

### 105421010 《骏鹰兽骑手》
**PyAST**
```
card 105421010 "骏鹰兽骑手" (Follower, clan=龙族, cost=5, atk=2, life=4, rarity=2):
    keywords: [storm]
    on_attack on(self:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
进化后 4/6。拥有【疾驰】；每当自己的其他随从进行攻击时，自身获得+1/+0。
**原文描述**
进化后 4/6：疾驰 
自己的其他随从进行攻击时，使这个随从获得+1/+0效果。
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
进化后 7/9，无进化后效果。
**原文描述**
进化后 7/9：(无效果)
**结论**
通过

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
进化后 4/6。拥有【必杀】。
**原文描述**
进化后 4/6：必杀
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
进化后 6/7。拥有【突进】。
**原文描述**
进化后 6/7：突进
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
进化后 6/7。每当自己的随从进行攻击时，回复自己主战者1点生命值。
**原文描述**
进化后 6/7：自己的随从进行攻击时，回复自己的主战者1点生命值。
**结论**
通过

---

### 105021030 《狮中豪杰》
**PyAST**
```
card 105021030 "狮中豪杰" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
    on_attacked:
        buff $self +1/+1
```
**真实效果**
进化后 6/7（注：pack 中基础费/身材为 3费 2/3）。拥有【守护】；受到攻击时自身获得+1/+1。
**原文描述**
进化后 6/7：守护 
这个随从受到攻击时，获得+1/+1效果。
**结论**
通过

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
进化后 6/7。拥有【守护】。
**原文描述**
进化后 6/7：守护
**结论**
通过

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
            grant_keyword cannot_destroy to $self
```
**真实效果**
进化后 7/8，无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 105211020 《巨斧破坏者》
**PyAST**
```
card 105211020 "巨斧破坏者" (Follower, clan=皇家护卫, cost=6, atk=6, life=5, rarity=1, evolved_attack=7, evolved_life=6):
    evolve:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后 7/6（非标准身材）。进化时，选择1个敌方随从或敌方护符并将其破坏。
**原文描述**
进化后 7/6：进化时 破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 105321020 《闇魔法教师·海莱恩》
**PyAST**
```
card 105321020 "闇魔法教师·海莱恩" (Follower, clan=巫师, cost=6, atk=4, life=5, rarity=2):
    keywords: [ward]
    fanfare:
        counter spellboost on self:hand<Card> All fill 5
```
**真实效果**
进化后 7/8（注：pack 中基础身材为 4/5）。拥有【守护】。
**原文描述**
进化后 7/8：守护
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
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 105531010 《黑天鹅·奥黛儿》
**PyAST**
```
card 105531010 "黑天鹅·奥黛儿" (Follower, clan=死灵术士, cost=6, atk=5, life=4, rarity=3, evolved_attack=6, evolved_life=5):
    fanfare:
        summon 1 #105531010 [owner=Opponent]
        evolve $self
    turn_end turn=Self if is Evolved:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后 6/5（非标准身材）。自己回合结束时（已进化时），给予敌方随从全体与敌方主战者2点伤害。
**原文描述**
进化后 6/5：自己的回合结束时，给予敌方的主战者与敌方的随从全体2点伤害。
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
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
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
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后 6/8，无进化后效果。
**原文描述**
进化后 6/8：(无效果)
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
进化后 6/7。拥有【守护】。
**原文描述**
进化后 6/7：守护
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
进化后 5/9，无进化后效果。
**原文描述**
进化后 5/9：(无效果)
**结论**
通过

---

### 105731010 《白天鹅·奥德蒂》
**PyAST**
```
card 105731010 "白天鹅·奥德蒂" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=3, evolved_attack=5, evolved_life=6):
    fanfare:
        summon 1 #105531010 [owner=Opponent]
        evolve $self
    turn_end turn=Self if is Evolved:
        restore 2 life to self:board<Follower> All
        restore 2 life to self:leader
```
**真实效果**
进化后 5/6（非标准身材）。自己回合结束时（已进化时），回复自己随从全体与自己主战者2点生命值。
**原文描述**
进化后 5/6：自己的回合结束时，回复自己的主战者与自己的随从全体2点生命值。
**结论**
通过

---

### 105411030 《漆黑的兽人战士》
**PyAST**
```
card 105411030 "漆黑的兽人战士" (Follower, clan=龙族, cost=7, atk=6, life=8, rarity=1):
    keywords: [ward]
    fanfare:
        select self:hand<Card> sort=Cost Random(1) where has clan 龙
        discard $selected
```
**真实效果**
进化后 8/10。拥有【守护】。
**原文描述**
进化后 8/10：守护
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
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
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
                lose_this_ability
```
**真实效果**
进化后 7/7。谢幕曲：使自己战场上的死灵术士卡全部消失并召唤1个暗黑爱丽丝到战场上；下个自己回合开始时，使自己手牌与牌堆中的死灵术士卡全部消失。
**原文描述**
进化后 7/7：谢幕曲 使自己战场上的死灵法师卡全部消失并召唤1个暗黑艾丽斯（进化前）到战场上。下个自己的回合开始时，使自己手牌中与自己牌堆中的死灵法师卡全部消失。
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
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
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
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 105241020 《远古英雄》
**PyAST**
```
card 105241020 "远古英雄" (Follower, clan=皇家护卫, cost=8, atk=6, life=10, rarity=4):
    keywords: [rush, cannot_destroy]
```
**真实效果**
进化后 8/12。拥有【突进】与【不会被能力破坏】。
**原文描述**
进化后 8/12：突进 
卡片的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 105441020 《贾巴沃克》
**PyAST**
```
card 105441020 "贾巴沃克" (Follower, clan=龙族, cost=8, atk=7, life=7, rarity=4):
    fanfare:
        destroy self:board<Follower> other All -> $destroyed
        for_each in $destroyed:
            counter C on $self = prop:Cost($item)
            move self:deck<Follower> Random(1) where prop:Cost > ctr:C to Board
```
**真实效果**
进化后 9/9，无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 105421030 《城塞巨蟹》
**PyAST**
```
card 105421030 "城塞巨蟹" (Follower, clan=龙族, cost=9, atk=6, life=8, rarity=2, evolved_attack=6, evolved_life=8):
    keywords: [ward]
    last_words if is Evolved:
        add_to_hand 1 #105421030
```
**真实效果**
进化后 6/8（非标准身材）。拥有【守护】；谢幕曲（已进化时）增加1张城塞巨蟹到手牌中。
**原文描述**
进化后 6/8：守护 
谢幕曲 增加1张城塞巨蟹卡片到手牌中。
**结论**
通过

---

### 105441010 《天穹龙神》
**PyAST**
```
card 105441010 "天穹龙神" (Follower, clan=龙族, cost=9, atk=5, life=6, rarity=4):
    last_words:
        grant_ability to self:leader [dur=NextOwnTurnOnly]:
            on_enter turn=Self on(self:board<Follower> All where has clan 龙):
                multiply_stats $trigger by 2/2
```
**真实效果**
进化后 7/8。谢幕曲：下个自己的回合中，每当龙族随从进入自己战场时，使其攻击力与生命值变为2倍。
**原文描述**
进化后 7/8：谢幕曲 下个自己的回合中，每当龙族随从进入自己的战场时，使该随从的攻击力/生命值转变为2倍。
**结论**
通过

---

### 105041020 《魔海女王》
**PyAST**
```
card 105041020 "魔海女王" (Follower, clan=中立, cost=10, atk=7, life=7, rarity=4):
    fanfare:
        select self:hand<Card> Choose(1) where (has clan 中立 and base_card_id != 105041020)
        reduce_cost $selected by 20
        select self:hand<Card> Choose(1) where (not has clan 中立)
        reduce_cost $selected by 20
        discard self:hand<Card> other All
```
**真实效果**
进化后 9/9，无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过
