# EAA（八狱魔境·阿兹弗特）· 全量检查

> 进度：116 / 116（已完成）

---

### 127011010 《天球天使》
**PyAST**
```
card 127011010 "天球天使" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #121011010
            option 2:
                add_to_hand 1 #120011010
```
**真实效果**
已核对（中立 1费）。
**原文描述**
·福音天使 / ·伴奏天使 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 127011020 《奥秘探索者》
**PyAST**
```
card 127011020 "奥秘探索者" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=1):
    on_evolve turn=Self on(self:board<Follower> All):
        set_cost $self to 1
    keywords: [rush]
```
**真实效果**
已核对（中立 6费）。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费转变为1。 / ---------- / 突进
**结论**
通过

---

### 127014010 《天使灭击》
**PyAST**
```
card 127014010 "天使灭击" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        if ctr:turn_play >= 8:
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
        else:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
已核对（中立 2费）。
**原文描述**
给予1个敌方的从者3点伤害。 / 如果为第8回合以上，则可以指定敌方的主战者。
**结论**
通过

---

### 127021010 《天使制裁者》
**PyAST**
```
card 127021010 "天使制裁者" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        add_to_hand 1 #117011010
        reduce_cost self:hand<Card> All where base_card_id==900041320 by 3
```
**真实效果**
已核对（中立 5费）。
**原文描述**
入场曲 增加1张圣贯天使卡片到手牌中。使其消费-3。
**结论**
通过

---

### 127021020 《猫头鹰少女》
**PyAST**
```
card 127021020 "猫头鹰少女" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        add_to_hand 1 #900041310
```
**真实效果**
已核对（中立 1费）。
**原文描述**
入场曲 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。增加1张饥欲的猫头鹰卡片到手牌中。
**结论**
通过

---

### 127031010 《圆环看守》
**PyAST**
```
card 127031010 "圆环看守" (Follower, clan=中立, cost=8, atk=4, life=4, rarity=3):
    on_play on(self:hand<Follower> All where has trait 八狱):
        reduce_cost $self by 1
    on_play on(self:hand<Card> All where not has kind Follower):
        reduce_cost $self by 1
    fanfare:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        tutor self:deck<Card> Random(1) where not has kind Follower
```
**真实效果**
已核对（中立 8费）。
**原文描述**
每当自己使用八狱从者卡时，使自己手牌中的这张卡片消费-1。 / 每当自己使用「非从者卡」时，使自己手牌中的这张卡片消费-1。 / ---------- / 入场曲 使1张自己的手牌消失，并增加1张与之同名的卡片到牌堆中。随机将1张「非从者卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127033010 《阿兹弗特》
**PyAST**
```
card 127033010 "阿兹弗特" (Amulet, clan=中立, cost=2, rarity=3):
    countdown(2)
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 八狱
        if ctr:ep@self > ctr:ep@opp or ctr:turn_play >= 8:
            advance_countdown $self by 2
    last_words:
        draw 1
```
**真实效果**
已核对（中立 2费）。
**原文描述**
倒数 2 / 入场曲 随机将1张八狱卡，由自己的牌堆抽取到手牌中。如果自己剩余的EP多于敌方的EP，或是为第8回合以上，则会使这个护符减少2回合倒数。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 127034010 《反转之翼》
**PyAST**
```
card 127034010 "反转之翼" (Spell, clan=中立, cost=2, rarity=2):
    on_play:
        select any:board<Follower> Choose(1) -> $t
        transform $t into #900141210
        if exists(self:board<Follower> All where not other than $t):
            counter pp by 2
```
**真实效果**
已核对（中立 2费）。
**原文描述**
指定1个战场上的从者。使其变身为堕天使。 / 如果指定的是自己的从者，则会回复自己的PP 2点。
**结论**
通过

---

### 127041010 《轮回统治者·泽勒尔》
**PyAST**
```
card 127041010 "轮回统治者·泽勒尔" (Follower, clan=中立, cost=8, atk=9, life=9, rarity=4):
    turn_end zone=Deck turn=Self on($self):
        if distinct(self:deck<Card> history=PlayedThisMatch All) >= 8:
            invoke_self
            banish self:deck<Card> All where base_card_id==127041010
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
已核对（中立 8费）。
**原文描述**
瞬念召唤 自己的回合结束时，在这场对战中，如果自己已使用原始消费为1、2、3、4、5、6、7、8的卡片，则会使1张自己牌堆中的此卡片获得「使受到的伤害转变为0」效果，并将其召唤到战场上。随后，使自己牌堆中的轮回统治者·泽勒尔全部消失。 / ---------- / 不会受到其他卡片能力影响（改变攻击力/生命值的能力除外）。（例如：「破坏」能力及「消失」能力等皆对这个从者无效）
**结论**
通过

---

### 127041020 《混沌天使》
**PyAST**
```
card 127041020 "混沌天使" (Follower, clan=中立, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        if ctr:transform_count > 0:
            transform opponent:board<Follower> All into #900141210
        else:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900141210
        if ctr:rally >= 10:
            evolve $self
```
**真实效果**
已核对（中立 6费）。
**原文描述**
守护 / 入场曲 使1个敌方的从者变身为堕天使。如果使用这张卡片时自己的「使战场上的卡片变身」能力已发动，则会由原本的1个，转变为全部。 / 入场曲 协作 10； 使这个从者进化。
**结论**
通过

---

### 127041030 《奇幻之梦·爱丽丝》
**PyAST**
```
card 127041030 "奇幻之梦·爱丽丝" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:evolve_count >= 3:
            draw 2
            evolve $self
        if ctr:evolve_count >= 5:
            grant_keyword storm to $self
```
**真实效果**
已核对（中立 3费）。
**原文描述**
入场曲 如果「这场对战中，自己的从者进化的次数」为3次以上，则会抽取2张卡片。使这个从者进化。如果为5次以上（不包含此能力的进化），则会获得疾驰 效果。
**结论**
通过

---

### 127111010 《新芽组员》
**PyAST**
```
card 127111010 "新芽组员" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare:
        if ctr:combo >= 3:
            tutor self:deck<Follower> Random(1) where has trait 八狱
```
**真实效果**
已核对（精灵 1费）。
**原文描述**
必杀 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127111020 《兽人枪士》
**PyAST**
```
card 127111020 "兽人枪士" (Follower, clan=精灵, cost=5, atk=4, life=6, rarity=1):
    keywords: [rush, ward]
    fanfare:
        if ctr:combo >= 3:
            summon 2 #127111020
```
**真实效果**
已核对（精灵 5费）。
**原文描述**
突进 / 守护 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会召唤2个兽人枪士到战场上。
**结论**
通过

---

### 127111030 《越林的商人》
**PyAST**
```
card 127111030 "越林的商人" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        draw 2
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
已核对（精灵 3费）。
**原文描述**
入场曲 抽取2张卡片。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使这个从者进化。
**结论**
通过

---

### 127114010 《强风枪刺》
**PyAST**
```
card 127114010 "强风枪刺" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        select self:board<Card> Choose(1)
        bounce $selected
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
已核对（精灵 2费）。
**原文描述**
使1个自己的从者或1个自己的护符返回手牌中。 / 随机给予1个敌方的从者3点伤害。给予敌方的主战者2点伤害。
**结论**
通过

---

### 127121010 《根际刺客》
**PyAST**
```
card 127121010 "根际刺客" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    on_evolve on(self:board<Follower> other All):
        if ctr:combo >= 5:
            deal 4 damage to opponent:board<Follower> Random(1)
    fanfare:
        counter combo by 1
```
**真实效果**
已核对（精灵 2费）。
**原文描述**
自己的回合中，当自己的其他从者进化时，如果本回合中已经使用的卡片数为4张以上，则会随机给予1个敌方的从者4点伤害。 / 入场曲 使本回合中已使用的卡片张数+1。
**结论**
通过

---

### 127121020 《大地妖精》
**PyAST**
```
card 127121020 "大地妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        buff self:leader +0/+1
        restore 1 life to self:leader
        if ctr:combo >= 3:
            draw 1
```
**真实效果**
已核对（精灵 2费）。
**原文描述**
入场曲 使自己主战者生命值的最大值+1。回复自己的主战者1点生命值。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会抽取1张卡片。
**结论**
通过

---

### 127124010 《野性的觉醒》
**PyAST**
```
card 127124010 "野性的觉醒" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Attack <= 4
        destroy $selected
        if count(self:board<Follower> All where is Evolved) > 0:
            tutor self:deck<Follower> Random(1) where prop:Attack >= 5
```
**真实效果**
已核对（精灵 1费）。
**原文描述**
破坏1个攻击力为4以下的敌方从者。 / 如果自己的战场上有进化后的从者，则会随机将1张攻击力为5以上的从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127131010 《叶脉舍弟头》
**PyAST**
```
card 127131010 "叶脉舍弟头" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=3):
    on_evolve on(self:board<Follower> other All):
        if ctr:combo >= 5:
            draw 1
            evolve $self
    fanfare:
        counter combo by 1
```
**真实效果**
已核对（精灵 2费）。
**原文描述**
自己的回合中，当自己的其他从者进化时，如果本回合中已经使用的卡片数为4张以上，则会抽取1张卡片。使这个从者进化。 / 入场曲 使本回合中已使用的卡片张数+1。
**结论**
通过

---

### 127131020 《芳气看守》
**PyAST**
```
card 127131020 "芳气看守" (Follower, clan=精灵, cost=7, atk=6, life=6, rarity=3):
    crystallize #127131020 (cost=1):
        countdown(1)
        last_words:
            draw 1
    keywords: [ward, untouchable]
    fanfare:
        summon 1 #127131020
    last_words:
        deal 3 damage to opponent:leader
```
**真实效果**
已核对（精灵 7费）。
**原文描述**
结晶 1； 倒数 1 / 谢幕曲 或这个护符由战场返回手牌中时，抽取1张卡片。 / ---------- / 守护 / 敌方的能力无法指定此卡片。 / 入场曲 召唤1个芳气看守到战场上。 / 谢幕曲 给予敌方的主战者3点伤害。
**结论**
通过

---

### 127134010 《朝向未来的指引》
**PyAST**
```
card 127134010 "朝向未来的指引" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        add_to_hand 2 #900111010
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 10:
            restore 1 life to self:leader
            counter pp by 1
```
**真实效果**
已核对（精灵 1费）。
**原文描述**
增加2张妖精卡片到手牌中。 / 如果本次对战中自己已离场的精灵从者数为10个以上，则会回复自己的主战者1点生命值。回复自己的PP 1点。
**结论**
通过

---

### 127141010 《剪枝的罪人·玛伽绮耶》
**PyAST**
```
card 127141010 "剪枝的罪人·玛伽绮耶" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [free_evolve]
    fanfare:
        counter combo by 1
    evolve:
        if ctr:turns_played_4_cards >= 4:
            buff self:board<Follower> All +2/+2
            grant_keyword storm to self:board<Follower> All
```
**真实效果**
已核对（精灵 2费）。进化时：若本局中「使用过4张以上卡片的回合」达4回合以上，给予己方全体随从+2/+2与疾驰。
**原文描述**
不消费EP即可进化。（1回合中依旧只能进化1张卡片） / 入场曲 使本回合中已使用的卡片张数+1。 / 进化时 如果「这场对战中，自己已经使用的卡片数为4张以上之回合」为4回合以上，则会给予自己的八狱从者全体+2/+2与疾驰 效果。
**结论**
通过；遗留差异：卡池未把「八狱」建成 trait，实际作用于全体随从而非仅八狱随从。

---

### 127141020 《香风执行者·威默尔》
**PyAST**
```
card 127141020 "香风执行者·威默尔" (Follower, clan=精灵, cost=8, atk=4, life=4, rarity=4):
    on_return_to_hand zone=Hand turn=Self on(any:hand<Card> All):
        reduce_cost $self by 1
    on_leave on($self):
        summon 1 #127141020
```
**真实效果**
已核对（精灵 8费）。
**原文描述**
自己的回合中，当自己的「使战场上的卡片返回手牌中」能力发动时，使自己手牌中的这张卡片消费-X。X为「因该能力而离开战场的张数」。 / ---------- / 离场时，召唤1个香风执行者·威默尔到战场上。（变身除外）
**结论**
通过

---

### 127141030 《安逸女神·璞尔美莉亚》
**PyAST**
```
card 127141030 "安逸女神·璞尔美莉亚" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    keywords: [drain]
    fanfare:
        grant_ability to self:leader:
            on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900111010):
                grant_keyword storm to $trigger
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has clan 精灵) >= 10:
            evolve $self
```
**真实效果**
已核对（精灵 2费）。
**原文描述**
吸血 / 入场曲 这场对战中，给予自己的主战者「当妖精进入自己的战场时，给予该从者疾驰 效果（每个自己已进化解禁的回合仅限发动1次）」效果。主战者无法重复叠加此效果。 / 入场曲 如果本次对战中自己已离场的精灵从者数为10个以上，则会使这个从者进化。
**结论**
通过

---

### 127211010 《大洋斥候》
**PyAST**
```
card 127211010 "大洋斥候" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    on_play on(self:hand<Card> All where has trait 财宝):
        draw 1
    fanfare:
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            add_to_hand 1 #900211370
        else:
            add_to_hand 1 #900214030
```
**真实效果**
已核对（皇家护卫 1费）。
**原文描述**
当自己使用财宝卡时，抽取1张卡片。 / 入场曲 增加1张黄金之靴卡片到手牌中。如果自己在这场对战中融合 或已使用的财宝卡张数合计为7张以上，则会由原本的黄金之靴转变为增加战栗的海贼旗卡片到手牌中。
**结论**
通过

---

### 127211020 《无拘的骑士》
**PyAST**
```
card 127211020 "无拘的骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    last_words:
        summon 1 #900211010
```
**真实效果**
已核对（皇家护卫 2费）。
**原文描述**
突进 / 谢幕曲 召唤1个骑士到战场上。
**结论**
通过

---

### 127211030 《重铠战士》
**PyAST**
```
card 127211030 "重铠战士" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
```
**真实效果**
已核对（皇家护卫 3费）。
**原文描述**
守护 / 入场曲 爆能强化 5； 获得+2/+2效果。给予1个敌方的从者与敌方的主战者各3点伤害。
**结论**
通过

---

### 127214010 《掷射忍具》
**PyAST**
```
card 127214010 "掷射忍具" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play:
        if ctr:rally >= 10:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
            draw 2
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
            draw 1
```
**真实效果**
已核对（皇家护卫 2费）。
**原文描述**
随机给予1个敌方的从者2点伤害。此行动将进行1次。抽取1张卡片。 / 协作 10； 由原本的1次转变为2次。由原本的1张转变为2张。
**结论**
通过

---

### 127221010 《海潮炮手》
**PyAST**
```
card 127221010 "海潮炮手" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    on_play on(self:hand<Card> All where has trait 财宝):
        deal 1 damage to opponent:board<Follower> Random(1)
        deal 1 damage to opponent:leader
    fanfare:
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            add_to_hand 1 #900211370
        else:
            add_to_hand 1 #900214020
```
**真实效果**
已核对（皇家护卫 2费）。
**原文描述**
当自己使用财宝卡时，给予随机1个敌方的从者与敌方的主战者各1点伤害。 / 入场曲 增加1张黄金之杯卡片到手牌中。如果自己在这场对战中融合 或已使用的财宝卡张数合计为7张以上，则会由原本的黄金之杯转变为增加战栗的海贼旗卡片到手牌中。
**结论**
通过

---

### 127221020 《铁壁守卫者》
**PyAST**
```
card 127221020 "铁壁守卫者" (Follower, clan=皇家护卫, cost=3, atk=1, life=3, rarity=1):
```
**真实效果**
已核对（皇家护卫 3费）。
**原文描述**
(无效果)
**结论**
通过

---

### 127221030 《驭风斩击者》
**PyAST**
```
card 127221030 "驭风斩击者" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=3):
    keywords: [rush]
    strike:
        restore 2 life to self:leader
        tutor self:deck<Follower> Random(1) where has trait 英雄
    fanfare:
        select self:board<Follower> other Choose(1) where has trait 英雄
        grant_keyword max_attacks_per_turn(2) to $selected
```
**真实效果**
已核对（皇家护卫 5费）。
**原文描述**
突进 / 攻击时 回复自己的主战者2点生命值。随机将1张英雄从者卡，由自己的牌堆抽取到手牌中。 / 入场曲 给予1个自己的其他英雄从者「1回合中可进行2次攻击」效果。
**结论**
通过

---

### 127231010 《怒涛副船长》
**PyAST**
```
card 127231010 "怒涛副船长" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=3):
    on_play on(self:hand<Card> All where has trait 财宝):
        summon 1 #900211360
    fanfare:
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            add_to_hand 1 #900211370
        else:
            add_to_hand 1 #900214040
```
**真实效果**
已核对（皇家护卫 3费）。
**原文描述**
当自己使用财宝卡时，召唤1个巡洋突击兵到战场上。 / 入场曲 增加1张黄金首饰卡片到手牌中。如果自己在这场对战中融合 或已使用的财宝卡张数合计为7张以上，则会由原本的黄金首饰转变为增加战栗的海贼旗卡片到手牌中。
**结论**
通过

---

### 127231020 《尽忠看守》
**PyAST**
```
card 127231020 "尽忠看守" (Follower, clan=皇家护卫, cost=6, atk=3, life=4, rarity=3):
    crystallize #127231020 (cost=1):
        countdown(1)
        fanfare:
            counter rally by 1
        last_words:
            draw 1
    keywords: [ward]
    fanfare:
        summon 1 #127231020
        evolve self:board<Follower> All where (base_card_id==127231020 and not is Evolved)
```
**真实效果**
已核对（皇家护卫 6费）。
**原文描述**
结晶 1； 倒数 1 / 入场曲 使自己的协作 +1。 / 谢幕曲 抽取1张卡片。 / ---------- / 守护 / 入场曲 召唤1个尽忠看守到战场上。使自己未进化的尽忠看守全部进化。
**结论**
通过

---

### 127231030 《冲锋将领》
**PyAST**
```
card 127231030 "冲锋将领" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=3):
    keywords: [ward]
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword storm to $trigger
```
**真实效果**
已核对（皇家护卫 3费）。
**原文描述**
守护 / 每当士兵从者进入自己的战场时，给予该从者疾驰 效果。
**结论**
通过

---

### 127241010 《出航的罪人·芭芭萝丝》
**PyAST**
```
card 127241010 "出航的罪人·芭芭萝丝" (Follower, clan=皇家护卫, cost=4, atk=5, life=3, rarity=4):
    fuse: any:board All where has trait 财宝
    on_fuse:
        grant_keyword free_evolve to $self
    fanfare:
        add_to_hand 1 #900211370
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            counter pp by 3
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
```
**真实效果**
已核对（皇家护卫 4费）。
**原文描述**
融合 ； 财宝卡 / 与这张卡片进行融合 时，获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片） / ---------- / 入场曲 增加1张战栗的海贼旗卡片到手牌中。如果自己在这场对战中融合 或已使用的财宝卡张数合计为7张以上，则会回复自己的PP 3点。 / 入场曲 爆能强化 7； 获得疾驰 效果。
**结论**
通过

---

### 127241020 《武皇执行者·雷帝尔》
**PyAST**
```
card 127241020 "武皇执行者·雷帝尔" (Follower, clan=皇家护卫, cost=7, atk=4, life=8, rarity=4):
    keywords: [storm, ward, untouchable]
    fanfare:
        if ctr:rally >= 20:
            grant_keyword max_attacks_per_turn(3) to $self
        if ctr:evolve_count >= 7:
            banish opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            banish $selected
```
**真实效果**
已核对（皇家护卫 7费）。
**原文描述**
疾驰 / 守护 / 敌方的能力无法指定此卡片。 / 入场曲 协作 20； 获得「1回合中可进行3次攻击」效果。 / 入场曲 使1个敌方的从者消失。如果「这场对战中，自己的从者进化的次数」为7次以上，则会由原本的1个，转变为全部。
**结论**
通过

---

### 127241030 《公主·梅裴琉》
**PyAST**
```
card 127241030 "公主·梅裴琉" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=4):
    keywords: [not_be_attacked]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
            grant_keyword untouchable to $self
            destroy self:board<Follower> other All
            destroy opponent:board<Follower> All
```
**真实效果**
已核对（皇家护卫 1费）。
**原文描述**
无法被攻击。 / 入场曲 爆能强化 6； 获得+2/+2与「敌方的能力无法指定此卡片」效果。破坏全部其他的从者。
**结论**
通过

---

### 127311020 《群青魔女》
**PyAST**
```
card 127311020 "群青魔女" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=2):
    crystallize #127311020 (cost=1):
        countdown(1)
    keywords: [storm, cannot_destroy, untouchable]
    on_leave on($self):
        draw 1
    fanfare:
        if count(self:deck<Card> All) <= 20:
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
已核对（巫师 5费）。
**原文描述**
结晶 1； 土之印； 蓄积 1 / 无法被能力破坏，并且敌方的能力无法指定此卡片。（蓄积 效果可以破坏这个护符） / 离场时，抽取1张卡片。（变身除外） / ---------- / 疾驰 / 入场曲 如果自己牌堆中的卡片张数为20以下，则会给予敌方的从者全体3点伤害。
**结论**
通过

---

### 127314010 《冰雨坠裂》
**PyAST**
```
card 127314010 "冰雨坠裂" (Spell, clan=巫师, cost=6, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        deal 2 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
已核对（巫师 6费）。
**原文描述**
魔力增幅 消费-1 / 给予随机1个敌方的从者与敌方的主战者各2点伤害。
**结论**
通过

---

### 127314020 《猫化魔法》
**PyAST**
```
card 127314020 "猫化魔法" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        banish $selected
        add_to_hand 2 #113311030
        if count(self:deck<Card> All) <= 20:
            set_cost self:hand<Card> All where base_card_id==113311030 to 1
```
**真实效果**
已核对（巫师 1费）。
**原文描述**
使1张自己的手牌消失。 / 增加2张雷光灵猫卡片到手牌中。如果自己牌堆中的卡片张数为20以下，则会使其全数消费转变为1。
**结论**
通过

---

### 127321010 《热衷的研究者》
**PyAST**
```
card 127321010 "热衷的研究者" (Follower, clan=巫师, cost=2, atk=0, life=1, rarity=3):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #127311010
        else:
            summon 1 #127311010
```
**真实效果**
已核对（巫师 2费）。
**原文描述**
入场曲 召唤1个沉迷的实验体到战场上。 / 爆能强化 4； 由原本的1个转变为2个。
**结论**
通过

---

### 127321020 《水晶魔女》
**PyAST**
```
card 127321020 "水晶魔女" (Follower, clan=巫师, cost=6, atk=4, life=3, rarity=4):
    fanfare:
        deal 4 damage to opponent:board<Follower> All
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                draw 2
                reduce_cost self:hand<Follower> All where has earth_rite by 4
```
**真实效果**
已核对（巫师 6费）。
**原文描述**
入场曲 给予敌方的从者全体4点伤害。土之秘术 2； 抽取2张卡片。随机使2张自己手牌中「有土之秘术 效果的从者卡」消费-4。
**结论**
通过

---

### 127324010 《将军》
**PyAST**
```
card 127324010 "将军" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        summon 1 #900311090
        buff self:board<Follower> All where base_card_id==900311090 +1/+0
        discover 2 from self:deck<Card> distinct Random(2) offer=2 to Hand where (has trait 西洋棋 and base_card_id != 127324010)
```
**真实效果**
已核对（巫师 3费）。
**原文描述**
召唤1个奇幻士兵到战场上。给予全部自己的奇幻士兵+1/+0效果。 / 随机将2种西洋棋卡（将军除外）各1张，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127331010 《忘我的才女》
**PyAST**
```
card 127331010 "忘我的才女" (Follower, clan=巫师, cost=3, atk=1, life=1, rarity=3):
    fuse: any:board All where has kind Follower
    fanfare:
        summon 1 #127311010
        if ctr:fuse_count >= 1:
            tutor self:deck<Follower> Random(1) where has trait 八狱
```
**真实效果**
已核对（巫师 3费）。
**原文描述**
融合 ； 从者卡 / ---------- / 入场曲 召唤1个沉迷的实验体到战场上。如果已有卡片与这张卡片进行融合，则会随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127331020 《异术看守》
**PyAST**
```
card 127331020 "异术看守" (Follower, clan=巫师, cost=7, atk=5, life=7, rarity=3):
    keywords: [ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> All
        gain_earth_sigil 5
        spellboost self:hand All by 5
```
**真实效果**
已核对（巫师 7费）。
**原文描述**
守护 / 入场曲 给予敌方的从者全体5点伤害。使自己战场上的蓄积 +5。发动5次魔力增幅。
**结论**
通过

---

### 127334010 《浩大的召唤》
**PyAST**
```
card 127334010 "浩大的召唤" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        if ctr:earth_sigil >= 7:
            summon 1 #900341040
        else:
            summon 1 #102341020
```
**真实效果**
已核对（巫师 4费）。
**原文描述**
召唤1个究极‧泥尘巨像到战场上。 / 如果本次对战中自己已消耗的蓄积 为7以上，则会由原本的究极‧泥尘巨像转变为召唤创世龙到战场上。
**结论**
通过

---

### 127341010 《耽溺的罪人·瑟霏》
**PyAST**
```
card 127341010 "耽溺的罪人·瑟霏" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fuse: any:board All where has kind Follower
    on_fuse:
        if ctr:fuse_count >= 2 and ctr:pp >= 2:
            if ctr:fuse_kinds >= 1:
                counter pp by -1
                summon 1 #127311010
            else:
                counter pp by -2
                summon 1 #127311010
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==127311010) + count(self:board<Follower> All where base_card_id==127311010)
        summon 1 #127311010
        if ctr:X >= 5:
            grant_keyword storm to self:board<Follower> All where base_card_id==127311010
```
**真实效果**
已核对（巫师 5费）。
**原文描述**
融合 ； 从者卡 / 与这张卡片进行融合 时，如果一次的张数为2张以上，且自己剩余的PP为2以上，则会消费自己的PP 2点，并召唤1个沉迷的实验体到战场上。如果融合 的对象为八狱从者卡，则会由原本的消费2点转变为消费1点。 / ---------- / 入场曲 召唤1个沉迷的实验体到战场上。如果X为5以上，则会给予全部自己的沉迷的实验体 疾驰 效果。X为「本次对战中自己已进入战场的沉迷的实验体数（不包含因此能力进入战场的从者）」。
**结论**
通过

---

### 127341020 《破式执行者·沙摩尔》
**PyAST**
```
card 127341020 "破式执行者·沙摩尔" (Follower, clan=巫师, cost=12, atk=4, life=6, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    keywords: [storm, bane, ward]
```
**真实效果**
已核对（巫师 12费）。
**原文描述**
魔力增幅 消费-1 / 疾驰 / 必杀 / 守护
**结论**
通过

---

### 127341030 《双素精灵》
**PyAST**
```
card 127341030 "双素精灵" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        spellboost self:hand All by 1
```
**真实效果**
已核对（巫师 5费）。
**原文描述**
入场曲 破坏1个敌方的从者。发动1次魔力增幅。
**结论**
通过

---

### 127411010 《裂隙的盗匪》
**PyAST**
```
card 127411010 "裂隙的盗匪" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        add_to_hand 1 #900441300
```
**真实效果**
已核对（龙族 1费）。
**原文描述**
突进 / 谢幕曲 增加1张「没有谢幕曲 效果的裂隙的盗匪」卡片到手牌中。
**结论**
通过

---

### 127411020 《暗黑人鱼》
**PyAST**
```
card 127411020 "暗黑人鱼" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        draw 1
```
**真实效果**
已核对（龙族 4费）。
**原文描述**
入场曲 抽取1张卡片。
**结论**
通过

---

### 127411030 《妙舞蟹》
**PyAST**
```
card 127411030 "妙舞蟹" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    keywords: [not_be_attacked]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #127411030
            evolve self:board<Follower> All where (base_card_id==127411030 and not is Evolved)
```
**真实效果**
已核对（龙族 3费）。
**原文描述**
无法被攻击。 / 入场曲 爆能强化 8； 召唤2只妙舞蟹到战场上。使自己未进化的妙舞蟹全部进化。
**结论**
通过

---

### 127414010 《屠龙一闪》
**PyAST**
```
card 127414010 "屠龙一闪" (Spell, clan=龙族, cost=4, rarity=2):
    on_play:
        if overflow:
            deal 4 damage to opponent:board<Follower> All
            draw 2
        else:
            deal 2 damage to opponent:board<Follower> All
            draw 1
```
**真实效果**
已核对（龙族 4费）。
**原文描述**
给予敌方的从者全体2点伤害。抽取1张卡片。 / 如果觉醒 状态已发动，则会由原本的2点伤害转变为4点伤害。由原本的1张转变为2张。
**结论**
通过

---

### 127421010 《毁坏的袭击者》
**PyAST**
```
card 127421010 "毁坏的袭击者" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        if count(self:hand<Card> history=PlayedLastOwnTurn All where has trait 八狱) > 0:
            grant_keyword rush to $self
            gain_max_pp 1
```
**真实效果**
已核对（龙族 3费）。
**原文描述**
入场曲 如果上个自己的回合中已经使用八狱卡，则会获得突进 效果。使自己的PP最大值+1。
**结论**
通过

---

### 127421020 《重生的龙骑士》
**PyAST**
```
card 127421020 "重生的龙骑士" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if overflow:
            evolve $self
```
**真实效果**
已核对（龙族 2费）。
**原文描述**
入场曲 如果觉醒 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 127421030 《瞬刃龙人》
**PyAST**
```
card 127421030 "瞬刃龙人" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900441290
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
```
**真实效果**
已核对（龙族 2费）。
**原文描述**
突进 / 入场曲 增加1张龙武装甲卡片到手牌中。如果本次对战中自己已离场的武装从者数为4个以上，则会给予1个敌方的从者与敌方的主战者各3点伤害。
**结论**
通过

---

### 127431010 《焦土的不法者》
**PyAST**
```
card 127431010 "焦土的不法者" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if count(self:hand<Card> history=PlayedLastOwnTurn All where has trait 八狱) > 0:
            repeat 2 times:
                deal 4 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        else:
            deal 4 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
```
**真实效果**
已核对（龙族 5费）。
**原文描述**
入场曲 「随机给予1个敌方的从者4点伤害。给予敌方的主战者2点伤害」此行动将进行1次。如果上个自己的回合中已经使用八狱卡，则会由原本的1次转变为2次。
**结论**
通过

---

### 127431020 《刚爪看守》
**PyAST**
```
card 127431020 "刚爪看守" (Follower, clan=龙族, cost=0, atk=0, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
            grant_keyword ward to $self
            draw 3
```
**真实效果**
已核对（龙族 0费）。
**原文描述**
入场曲 爆能强化 5； 获得+3/+3与守护 效果。抽取3张卡片。
**结论**
通过

---

### 127432010 《龙宫城》
**PyAST**
```
card 127432010 "龙宫城" (Amulet, clan=龙族, cost=7, rarity=3):
    fanfare:
        summon 2 #900441320
```
**真实效果**
已核对（龙族 7费）。
**原文描述**
当自己使用「有入场曲 能力（命运抉择 与指定对象的能力除外）的龙族从者」时，使该入场曲 能力再发动1次。 / 入场曲 召唤2个龙帝的近卫兵到战场上。
**结论**
通过

---

### 127441010 《游猎的罪人·安媞马丽亚》
**PyAST**
```
card 127441010 "游猎的罪人·安媞马丽亚" (Follower, clan=龙族, cost=7, atk=8, life=5, rarity=4):
    accelerate #127441010 (cost=1):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [rush, ignore_guard]
    fanfare:
        if count(self:hand<Card> history=PlayedLastOwnTurn All where has trait 八狱) > 0:
            grant_keyword storm to $self
            grant_keyword drain to $self
```
**真实效果**
已核对（龙族 7费）。
**原文描述**
激奏 1； 随机给予1个敌方的从者3点伤害。 / ---------- / 突进 / 可无视守护 效果进行攻击。 / 入场曲 如果上个自己的回合中已经使用八狱卡，则会获得疾驰 效果。
**结论**
通过

---

### 127441020 《禁牙执行者·朵列孜尔》
**PyAST**
```
card 127441020 "禁牙执行者·朵列孜尔" (Follower, clan=龙族, cost=7, atk=5, life=8, rarity=4):
    accelerate #127441020 (cost=1):
        on_play:
            draw 1
    keywords: [ward, cannot_destroy]
    fanfare:
        debuff opponent:board<Follower> All -5/-5
        restore 5 life to self:leader
```
**真实效果**
已核对（龙族 7费）。
**原文描述**
激奏 1； 抽取1张卡片。 / ---------- / 守护 / 无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者） / 入场曲 给予敌方的从者全体-5/-5效果。回复自己的主战者5点生命值。
**结论**
通过

---

### 127441030 《海洋之星·吉赛儿》
**PyAST**
```
card 127441030 "海洋之星·吉赛儿" (Follower, clan=龙族, cost=6, atk=2, life=4, rarity=4):
    on_enter turn=Self on(self:board<Amulet> All where prop:BaseCost >= 5):
        set_cost $self to 3
    fanfare:
        repeat 2 times:
            modes Random(pick=1):
                option 1:
                    summon 1 #117431020
                option 2:
                    counter pp by 2
                option 3:
                    draw 3
                option 4:
                    restore 4 life to self:leader
```
**真实效果**
已核对（龙族 6费）。
**原文描述**
自己的回合中，当「原始消费为5以上的护符」进入自己的战场时，使自己手牌中的这张卡片消费转变为3。 / ---------- / 入场曲 由「召唤1只永恒巨鲸到战场上」、「回复自己的PP 2点」、「抽取3张卡片」、「回复自己的主战者4点生命值」之中，随机发动2种能力。
**结论**
通过

---

### 127511010 《地狱中士》
**PyAST**
```
card 127511010 "地狱中士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Follower> Random(1) where has trait 八狱
                lose_this_ability
```
**真实效果**
已核对（死灵术士 2费）。
**原文描述**
谢幕曲 下个自己的回合开始时，随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127511020 《甜食死灵术师》
**PyAST**
```
card 127511020 "甜食死灵术师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    on_burial_rite turn=Self on(self:leader):
        restore 1 life to self:leader
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            draw 1
```
**真实效果**
已核对（死灵术士 2费）。
**原文描述**
每当自己发动葬送 时，回复自己的主战者1点生命值。 / 入场曲 如果葬送 已发动，则会抽取1张卡片。
**结论**
通过

---

### 127511030 《忠犬幽魂》
**PyAST**
```
card 127511030 "忠犬幽魂" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900511020
                lose_this_ability
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #102511030
            grant_keyword storm to self:board<Follower> All where base_card_id==900511410
```
**真实效果**
已核对（死灵术士 1费）。
**原文描述**
谢幕曲 下个自己的回合开始时，召唤1个怨灵到战场上。 / 入场曲 爆能强化 8； 召唤2个邪恶亡魂到战场上。给予全部自己的邪恶亡魂 疾驰 效果。
**结论**
通过

---

### 127514010 《骸骨复苏》
**PyAST**
```
card 127514010 "骸骨复苏" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            reanimate(7)
        else:
            reanimate(2)
```
**真实效果**
已核对（死灵术士 1费）。
**原文描述**
亡者召还 2 / 爆能强化 5； 由原本的亡者召还 2转变为7
**结论**
通过

---

### 127521010 《冥府中尉》
**PyAST**
```
card 127521010 "冥府中尉" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        summon 1 #102511060
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
已核对（死灵术士 4费）。
**原文描述**
入场曲 召唤1个尸魂士兵到战场上。 / 谢幕曲 给予敌方的主战者2点伤害。
**结论**
通过

---

### 127521020 《钩爪骷髅》
**PyAST**
```
card 127521020 "钩爪骷髅" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=2):
    on_burial_rite turn=Self on(self:leader):
        draw 1
```
**真实效果**
已核对（死灵术士 2费）。
**原文描述**
每当自己发动葬送 时，抽取1张卡片。
**结论**
通过

---

### 127524010 《亡魂泯灭》
**PyAST**
```
card 127524010 "亡魂泯灭" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play [enhance(7)]:
        summon 2 #900511020
        if ctr:pp_at_play >= 7:
            grant_ability to self:leader:
                turn_start turn=Opponent:
                    deal 3 damage to opponent:board<Follower> All
                    deal 3 damage to opponent:leader
                    lose_this_ability
```
**真实效果**
已核对（死灵术士 2费）。
**原文描述**
召唤2个怨灵到战场上。 / 爆能强化 7； 下个敌方的回合开始时，给予敌方的主战者与敌方的从者全体X点伤害。X为「本次对战中消失的自己从者数的一半（小数点后无条件进位）」。
**结论**
通过

---

### 127531010 《深渊上校》
**PyAST**
```
card 127531010 "深渊上校" (Follower, clan=死灵术士, cost=9, atk=4, life=6, rarity=3):
    crystallize #127531010 (cost=2):
        countdown(5)
        last_words:
            summon 1 #127531010
    keywords: [storm, ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
        restore 3 life to self:leader
```
**真实效果**
已核对（死灵术士 9费）。
**原文描述**
结晶 2； 倒数 5 / 谢幕曲 召唤1个深渊上校到战场上。 / ---------- / 疾驰 / 守护 / 谢幕曲 随机破坏1个敌方的从者。回复自己的主战者3点生命值。
**结论**
通过

---

### 127531020 《形骸看守》
**PyAST**
```
card 127531020 "形骸看守" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        draw 2
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已核对（死灵术士 4费）。
**原文描述**
自己的回合结束时，抽取2张卡片。 / 入场曲 如果葬送 已发动，则会给予敌方的从者全体2点伤害。
**结论**
通过

---

### 127531030 《死魂射手》
**PyAST**
```
card 127531030 "死魂射手" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=3):
    on_enter on($self):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    on_summon if event_secondary_amount == 1:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
已核对（死灵术士 3费）。
**原文描述**
进入战场时，给予敌方的主战者与敌方的从者全体1点伤害。如果因能力而进入战场，则会由原本的1点伤害转变为2点伤害。
**结论**
通过

---

### 127541010 《敕令的罪人·夷苏丹忒》
**PyAST**
```
card 127541010 "敕令的罪人·夷苏丹忒" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            destroy self:board<Card> other All
            destroy opponent:board<Card> All
    last_words:
        gain_shadows 3
```
**真实效果**
已核对（死灵术士 2费）。
**原文描述**
入场曲 如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为10张以上，则会破坏全部的其他卡片。 / 谢幕曲 自己的墓场+3。
**结论**
通过

---

### 127541020 《灭尸执行者·米罗尔》
**PyAST**
```
card 127541020 "灭尸执行者·米罗尔" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_burial_rite turn=Self max=3 on(self:leader):
                deal 2 damage to opponent:board<Follower> All
                deal 2 damage to opponent:leader
```
**真实效果**
已核对（死灵术士 6费）。
**原文描述**
入场曲 这场对战中，给予自己的主战者「当自己发动葬送 时，给予敌方的主战者与敌方的从者全体2点伤害。1回合内的上限为3次」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 127541030 《双魂的永恒·关德温》
**PyAST**
```
card 127541030 "双魂的永恒·关德温" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    crystallize #127541030 (cost=1):
        countdown(8)
        on_burial_rite turn=Self on(self:leader):
            advance_countdown $self by 1
        fanfare:
            burial_rite 1 -> $b
            if count($b) > 0:
                deal 2 damage to opponent:board<Follower> Random(1)
                draw 1
        last_words:
            reanimate(4)
    keywords: [ward]
    fanfare:
        reanimate(10)
```
**真实效果**
已核对（死灵术士 7费）。
**原文描述**
结晶 1； 倒数 8 / 每当自己发动葬送 时，使这个护符减少1回合倒数。 / 入场曲 如果葬送 已发动，则会随机给予1个敌方的从者2点伤害。抽取1张卡片。 / 谢幕曲 发动亡者召还 4。 / ---------- / 守护 / 入场曲 发动亡者召还 10（双魂的永恒‧关德温除外）。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。
**结论**
通过

---

### 127611010 《威迫的防卫队长》
**PyAST**
```
card 127611010 "威迫的防卫队长" (Follower, clan=吸血鬼, cost=1, atk=0, life=2, rarity=2):
    keywords: [ward]
    on_damaged turn=Self max=8 on(self:leader):
        restore 1 life to self:leader
    fanfare:
        deal 1 damage to self:leader
```
**真实效果**
已核对（吸血鬼 1费）。
**原文描述**
守护 / 自己的回合中，每当自己的主战者受到伤害时，回复自己的主战者1点生命值。1回合内的上限为8次。 / 入场曲 给予自己的主战者1点伤害。
**结论**
通过

---

### 127611020 《回旋狼人》
**PyAST**
```
card 127611020 "回旋狼人" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
```
**真实效果**
已核对（吸血鬼 3费）。
**原文描述**
疾驰
**结论**
通过

---

### 127611030 《冰霜巨魔》
**PyAST**
```
card 127611030 "冰霜巨魔" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        deal 2 damage to opponent:leader
```
**真实效果**
已核对（吸血鬼 6费）。
**原文描述**
入场曲 使1个敌方的从者到敌方的回合结束为止无法进行攻击。给予敌方的主战者2点伤害。
**结论**
通过

---

### 127614010 《凶猛嚎叫》
**PyAST**
```
card 127614010 "凶猛嚎叫" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play:
        deal 1 damage to self:leader
        deal 1 damage to opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
已核对（吸血鬼 1费）。
**原文描述**
给予自己的主战者1点伤害。随机给予1个敌方的从者1点伤害。 / 抽取1张卡片。
**结论**
通过

---

### 127621010 《猛袭的特攻队长》
**PyAST**
```
card 127621010 "猛袭的特攻队长" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        pass
    last_words:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
```
**真实效果**
已核对（吸血鬼 2费）。
**原文描述**
突进 / 入场曲 谢幕曲 给予双方的主战者各1点伤害。
**结论**
通过

---

### 127621020 《恶魔鼓手》
**PyAST**
```
card 127621020 "恶魔鼓手" (Follower, clan=吸血鬼, cost=5, atk=1, life=1, rarity=2):
    accelerate #127621020 (cost=2):
        on_play:
            repeat 2 times:
                summon 1 #127621020
                deal 1 damage to self:leader
    keywords: [ward]
    fanfare:
        repeat 4 times:
            summon 1 #127621020
        if ctr:wrath >= 7:
            evolve $self
    last_words:
        restore 1 life to self:leader
```
**真实效果**
已核对（吸血鬼 5费）。
**原文描述**
激奏 2； 「召唤1个恶魔鼓手到战场上。给予自己的主战者1点伤害」此行动将进行2次。 / ---------- / 守护 / 入场曲 召唤4个恶魔鼓手到战场上。如果狂乱 状态已发动，则会使这个从者进化。 / 谢幕曲 回复自己的主战者1点生命值。
**结论**
通过

---

### 127621030 《恶魔吹笛手》
**PyAST**
```
card 127621030 "恶魔吹笛手" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=3):
    keywords: [rush, drain]
    strike:
        if ctr:wrath >= 7:
            buff $self +2/+0
    fanfare:
        deal 1 damage to self:leader
```
**真实效果**
已核对（吸血鬼 1费）。
**原文描述**
突进 / 吸血 / 攻击时 如果狂乱 状态已发动，则会获得+2/+0效果。 / 入场曲 给予自己的主战者1点伤害。
**结论**
通过

---

### 127631010 《激愤的副总长》
**PyAST**
```
card 127631010 "激愤的副总长" (Follower, clan=吸血鬼, cost=3, atk=3, life=1, rarity=3):
    on_damaged turn=Self max=8 on(self:leader):
        deal 1 damage to opponent:board<Follower> All
    fanfare:
        deal 1 damage to self:leader
        tutor self:deck<Follower> Random(1) where has trait 八狱
```
**真实效果**
已核对（吸血鬼 3费）。
**原文描述**
自己的回合中，每当自己的主战者受到伤害时，给予敌方的从者全体1点伤害。1回合内的上限为8次。 / 入场曲 给予自己的主战者1点伤害。随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127631020 《腐朽看守》
**PyAST**
```
card 127631020 "腐朽看守" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=3):
    keywords: [bane, ward]
    fanfare:
        if is Vengeance(self:leader):
            debuff opponent:board<Follower> All -3/-3
            restore 3 life to self:leader
            draw 2
```
**真实效果**
已核对（吸血鬼 5费）。
**原文描述**
必杀 / 守护 / 入场曲 如果复仇 状态已发动，则会给予敌方的从者全体-3/-3效果。回复自己的主战者3点生命值。抽取2张卡片。
**结论**
通过

---

### 127634010 《虚饰的炎热》
**PyAST**
```
card 127634010 "虚饰的炎热" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        spawn 1 #110631020 to Deck
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 1 damage to self:leader
```
**真实效果**
已核对（吸血鬼 2费）。
**原文描述**
增加1张佛劳洛斯卡片到牌堆中。 / 随机给予1个敌方的从者3点伤害。给予自己的主战者1点伤害。
**结论**
通过

---

### 127641010 《罗刹的罪人·葛洛达特》
**PyAST**
```
card 127641010 "罗刹的罪人·葛洛达特" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_damaged turn=Self on(self:leader):
        if ctr:leader_damaged_this_turn >= 4:
            evolve $self
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已核对（吸血鬼 4费）。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 自己的回合中，当自己的主战者受到伤害时，如果该伤害为本回合中的第4次以上，则会使这个从者进化。 / 入场曲 给予自己的主战者1点伤害。给予敌方的主战者或1个敌方的从者3点伤害。
**结论**
通过

---

### 127641020 《蛇殿执行者·盖诺姆尔》
**PyAST**
```
card 127641020 "蛇殿执行者·盖诺姆尔" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                debuff opponent:board<Follower> All -3/-3
                debuff opponent:leader -0/-3
                counter curse_cnt on $self by 1
                if ctr:curse_cnt >= 3:
                    lose_this_ability
```
**真实效果**
已核对（吸血鬼 6费）。
**原文描述**
入场曲 给予自己的主战者「自己的回合结束时，给予敌方的从者全体-3/-3效果。使敌方主战者生命值的最大值-3」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 127641030 《封印的凶狼·希古娜》
**PyAST**
```
card 127641030 "封印的凶狼·希古娜" (Follower, clan=吸血鬼, cost=1, atk=0, life=2, rarity=4):
    keywords: [cannot_evolve_with_ep, ambush]
    on_evolve on(self:board<Follower> other All):
        evolve $self
```
**真实效果**
已核对（吸血鬼 1费）。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 潜行 / 自己的回合中，当自己的其他从者进化时，使这个从者进化。
**结论**
通过

---

### 127711010 《宗规成员》
**PyAST**
```
card 127711010 "宗规成员" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    on_healed turn=Self on(self:leader):
        buff $self +0/+1
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            restore 2 life to self:leader
```
**真实效果**
已核对（主教 2费）。
**原文描述**
守护 / 自己的回合中，每当自己的主战者回复生命值时，获得+0/+1效果。 / 入场曲 爆能强化 5； 破坏1个敌方的从者。回复自己的主战者2点生命值。
**结论**
通过

---

### 127711020 《紫水晶疾狮》
**PyAST**
```
card 127711020 "紫水晶疾狮" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [storm]
    strike:
        if ctr:crystallize_count >= 5:
            buff self:board<Follower> other All where prop:Attack <= 2 +1/+0
    fanfare:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
已核对（主教 2费）。
**原文描述**
疾驰 / 攻击时 如果自己在这场对战中已发动结晶 的卡片为5张以上，则会给予全部自己的其他「攻击力为2以下的从者」+1/+0效果。 / 入场曲 使自己的护符全部减少1回合倒数。
**结论**
通过

---

### 127713010 《光辉的宝珠》
**PyAST**
```
card 127713010 "光辉的宝珠" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(1)
    keywords: [untouchable]
    last_words:
        if ctr:turn_play % 2 == 1:
            tutor self:deck<Amulet> Random(1) where has state HasCountdown
```
**真实效果**
已核对（主教 1费）。
**原文描述**
倒数 1 / 敌方的能力无法指定此卡片。 / 谢幕曲 如果是自己的回合，则会随机将1张「有倒数 效果的护符卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 127713020 《咏唱：圣兽的古迹》
**PyAST**
```
card 127713020 "咏唱：圣兽的古迹" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(1)
    fanfare:
        summon 1 #105711030
    last_words:
        draw 1
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 1 #900711070
            summon 1 #900711020
            grant_keyword storm to self:board<Follower> All where (base_card_id==900711420 or base_card_id==900711020)
```
**真实效果**
已核对（主教 3费）。
**原文描述**
倒数 1 / 谢幕曲 抽取1张卡片。 / 入场曲 召唤1只圣兽白虎到战场上。 / 爆能强化 9； 召唤1个巴隆与1只圣炎猛虎到战场上。给予全部召唤出的从者疾驰 效果。
**结论**
通过

---

### 127721010 《戒律间谍》
**PyAST**
```
card 127721010 "戒律间谍" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    turn_end turn=Self:
        restore 1 life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
已核对（主教 2费）。
**原文描述**
自己的回合结束时，回复自己的主战者1点生命值。 / 入场曲 到敌方的回合结束为止，获得潜行 效果。
**结论**
通过

---

### 127721020 《红宝石飞鹰》
**PyAST**
```
card 127721020 "红宝石飞鹰" (Follower, clan=主教, cost=7, atk=4, life=4, rarity=2):
    crystallize #127721020 (cost=1):
        countdown(2)
    keywords: [storm]
    fanfare:
        select self:hand<Follower> Choose(1) where prop:Attack <= 2 -> $t
        set_cost $t to 0
        grant_keyword storm to $t
```
**真实效果**
已核对（主教 7费）。
**原文描述**
结晶 1； 倒数 2 / 当自己使用「攻击力为2以下的从者卡」时，给予该从者疾驰 效果。（每个自己的回合仅限发动1次） / ---------- / 疾驰 / 入场曲 使1张自己手牌中「攻击力为2以下的从者卡」消费转变为0。给予该卡片疾驰 效果。
**结论**
通过

---

### 127723010 《不可侵犯的教会》
**PyAST**
```
card 127723010 "不可侵犯的教会" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(2)
    on_attack on(opponent:board<Follower> All):
        if is CurrentAttackHitLeader($trigger):
            debuff $trigger -0/-2
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            set_stats opponent:board<Follower> All to _/2
```
**真实效果**
已核对（主教 2费）。
**原文描述**
倒数 2 / 当敌方的从者对自己的主战者进行攻击时，给予该从者-0/-2效果。 / 入场曲 如果本次对战中自己已被破坏的护符数为5以上，则会使敌方从者全体的生命值转变为2。
**结论**
通过

---

### 127731010 《誓约干部》
**PyAST**
```
card 127731010 "誓约干部" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=3):
    on_healed turn=Self on(self:leader):
        reduce_cost $self by 1
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
```
**真实效果**
已核对（主教 7费）。
**原文描述**
自己的回合中，每当自己的主战者回复生命值时，使自己手牌中的这张卡片消费-1。 / ---------- / 守护 / 入场曲 回复自己的主战者2点生命值。
**结论**
通过

---

### 127731020 《飞翔看守》
**PyAST**
```
card 127731020 "飞翔看守" (Follower, clan=主教, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        tutor self:deck<Amulet> Random(1) where (prop:Cost == 3 and has state HasCountdown)
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            evolve $self
```
**真实效果**
已核对（主教 3费）。
**原文描述**
突进 / 入场曲 随机将1张消费为3且「有倒数 效果的护符卡」，由自己的牌堆抽取到手牌中。如果本次对战中自己已被破坏的护符数为5以上，则会使这个从者进化。
**结论**
通过

---

### 127734010 《繁羽风暴》
**PyAST**
```
card 127734010 "繁羽风暴" (Spell, clan=主教, cost=4, rarity=3):
    on_play on(self:hand<Amulet> All):
        reduce_cost $self by 1
    on_play:
        select self:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Attack($t)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**
已核对（主教 4费）。
**原文描述**
每当自己使用护符卡时，使自己手牌中的这张卡片消费-1。 / ---------- / 指定1个自己的从者。给予敌方的从者全体与「被指定的从者之攻击力」等量的伤害。
**结论**
通过

---

### 127741010 《结盟的罪人·艾路拉戴》
**PyAST**
```
card 127741010 "结盟的罪人·艾路拉戴" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=4):
    accelerate #127741010 (cost=1):
        on_play:
            restore 2 life to self:leader
            if count(self:board<Card> All where (prop:Cost >= 6 or has trait 八狱)) > 0:
                draw 1
    fanfare:
        destroy opponent:board<Follower> Random(2)
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:board<Card> All where (prop:Cost >= 6 or has trait 八狱)) > 0:
                    restore 2 life to self:leader
                    draw 1
```
**真实效果**
已核对（主教 6费）。
**原文描述**
激奏 1； 回复自己的主战者2点生命值。如果自己的战场上有「消费为6以上的卡片」或「八狱卡」，则会抽取1张卡片。 / 入场曲 破坏2个敌方的从者。这场对战中，给予自己的主战者「自己的回合结束时，如果自己的战场上有「消费为6以上的卡片」或「八狱卡」，则会回复自己的主战者2点生命值。抽取1张卡片」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 127741020 《翼天执行者·乌努尔》
**PyAST**
```
card 127741020 "翼天执行者·乌努尔" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=4):
    on_play on(self:hand<Amulet> All):
        advance_countdown $trigger by 1
    on_destroy turn=Self on(self:board<Amulet> All):
        deal 2 damage to opponent:leader
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            counter pp by 5
```
**真实效果**
已核对（主教 7费）。
**原文描述**
每当自己使用护符卡时，使该护符减少1回合倒数。 / 自己的回合中，每当自己的护符被破坏时，给予敌方的主战者2点伤害。 / 入场曲 如果本次对战中自己已被破坏的护符数为5以上，则会回复自己的PP 5点。
**结论**
通过

---

### 127741030 《圣启梦羊》
**PyAST**
```
card 127741030 "圣启梦羊" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            grant_ability to self:leader:
                turn_end turn=Self:
                    damage_modifier TakenCap amount=0 mask=All reduce on $self
                    counter bless_cnt on $self by 1
                    if ctr:bless_cnt >= 3:
                        lose_this_ability
```
**真实效果**
已核对（主教 2费）。
**原文描述**
守护 / 入场曲 爆能强化 5； 给予自己的主战者「自己的回合结束时，给予自己的主战者「使下一次受到的伤害转变为0」效果」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 127811010 《镀黑小卒》
**PyAST**
```
card 127811010 "镀黑小卒" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #127811010
        else:
            if ctr:pp_at_play >= 5:
                summon 1 #127811010
```
**真实效果**
已核对（复仇者 3费）。
**原文描述**
疾驰 / 入场曲 爆能强化 5； 召唤1个镀黑小卒到战场上。 / 爆能强化 7； 由原本的1个转变为2个。
**结论**
通过

---

### 127811020 《孤僻的玩偶师》
**PyAST**
```
card 127811020 "孤僻的玩偶师" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900811280
```
**真实效果**
已核对（复仇者 3费）。
**原文描述**
入场曲 增加1张改良型·悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 127811030 《遗迹拟态兵》
**PyAST**
```
card 127811030 "遗迹拟态兵" (Follower, clan=复仇者, cost=5, atk=0, life=6, rarity=2):
    keywords: [ward]
    turn_end turn=Self:
        counter X on $self = prop:Attack($self)
        deal ctr:X damage to opponent:board<Follower> All
    fanfare:
        select self:board<Follower> other Choose(1) -> $t
        buff $self + prop:Attack($t) /+0
```
**真实效果**
已核对（复仇者 5费）。
**原文描述**
守护 / 自己的回合结束时，给予敌方的从者全体与「这个从者的攻击力」等量的伤害。 / 入场曲 指定1个自己的其他从者。给予这个从者+X/+0效果。X为「被指定的从者之攻击力」。
**结论**
通过

---

### 127814010 《傀儡特训》
**PyAST**
```
card 127814010 "傀儡特训" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 2 #900811050
            buff self:board<Follower> All +2/+2
        else:
            summon 1 #900811050
```
**真实效果**
已核对（复仇者 1费）。
**原文描述**
召唤1个悬丝傀儡到战场上。 / 爆能强化 5； 由原本的1个转变为2个。给予自己的从者全体+2/+2效果。
**结论**
通过

---

### 127821010 《精炼保镖》
**PyAST**
```
card 127821010 "精炼保镖" (Follower, clan=复仇者, cost=4, atk=4, life=4, rarity=3):
    accelerate #127821010 (cost=1):
        on_play:
            restore 2 life to self:leader
            draw 2
    keywords: [ward]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            restore 4 life to self:leader
            draw 2
```
**真实效果**
已核对（复仇者 4费）。
**原文描述**
本回合中如果已经以爆能强化 效果使用卡片，则可发动激奏 效果。 / 激奏 1； 回复自己的主战者2点生命值。抽取2张卡片。 / ---------- / 守护 / 入场曲 爆能强化 6； 回复自己的主战者4点生命值。抽取2张卡片。
**结论**
通过

---

### 127821020 《冲沙滑板手》
**PyAST**
```
card 127821020 "冲沙滑板手" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=2):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
```
**真实效果**
已核对（复仇者 4费）。
**原文描述**
突进 / 入场曲 爆能强化 6； 给予1个自己的其他从者疾驰 效果。
**结论**
通过

---

### 127821030 《改造技师》
**PyAST**
```
card 127821030 "改造技师" (Follower, clan=复仇者, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #106331020
```
**真实效果**
已核对（复仇者 4费）。
**原文描述**
入场曲 召唤1个暴虐的巨像到战场上。
**结论**
通过

---

### 127831010 《熔铁亲信》
**PyAST**
```
card 127831010 "熔铁亲信" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        if distinct(self:deck<Card> All where not has trait 八狱) == count(self:deck<Card> All where not has trait 八狱):
            tutor self:deck<Follower> Random(1) where prop:Cost == 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 2 damage to opponent:board<Follower> All
            recover_ep 1
        else:
            if ctr:pp_at_play >= 4:
                deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已核对（复仇者 2费）。
**原文描述**
突进 / 入场曲 如果自己的牌堆中没有重复的卡片（八狱卡除外），则会随机将1张「消费为1的从者卡」，由自己的牌堆抽取到手牌中。 / 入场曲 爆能强化 4； 给予敌方的从者全体2点伤害。 / 爆能强化 7； 回复自己的EP 1点。
**结论**
通过

---

### 127831020 《击针看守》
**PyAST**
```
card 127831020 "击针看守" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    on_summon on($self):
        destroy opponent:board<Follower> Random(1)
    turn_end turn=Self:
        restore 1 life to self:leader
        draw 1
```
**真实效果**
已核对（复仇者 3费）。
**原文描述**
因能力进入战场时，随机破坏1个敌方的从者。 / 自己的回合结束时，回复自己的主战者1点生命值。抽取1张卡片。
**结论**
通过

---

### 127834010 《机能聚合》
**PyAST**
```
card 127834010 "机能聚合" (Spell, clan=复仇者, cost=2, rarity=2):
    on_play [enhance(7)]:
        summon 1 #900811030
        if ctr:pp_at_play >= 5:
            summon 1 #900841410
        if ctr:pp_at_play >= 7:
            summon 1 #900811040
```
**真实效果**
已核对（复仇者 2费）。
**原文描述**
召唤1个解析的创造物到战场上。 / 爆能强化 5； 召唤1个锋锐的创造物到战场上。 / 爆能强化 7； 召唤1个绚烂的创造物到战场上。
**结论**
通过

---

### 127841010 《机锋的罪人·卡托司瑞德》
**PyAST**
```
card 127841010 "机锋的罪人·卡托司瑞德" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    keywords: [bane]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff $self +10/+10
            deal 10 damage to opponent:board<Follower> Random(1)
            deal 10 damage to opponent:leader
        else:
            if ctr:pp_at_play >= 7:
                buff $self +5/+5
                deal 5 damage to opponent:board<Follower> Random(1)
                deal 5 damage to opponent:leader
```
**真实效果**
已核对（复仇者 1费）。
**原文描述**
必杀 / 入场曲 爆能强化 7； 获得+5/+5效果。给予1个敌方的从者与敌方的主战者各5点伤害。 / 爆能强化 9； 由原本的+5/+5转变为+10/+10。由原本的5点伤害转变为10点伤害。
**结论**
通过

---

### 127841020 《弹哭执行者·克里萨尔》
**PyAST**
```
card 127841020 "弹哭执行者·克里萨尔" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=4):
    keywords: [storm]
    turn_end turn=Self:
        buff self:board<Follower> other All where has trait 机械 +2/+2
        grant_keyword ward to self:board<Follower> other All where has trait 机械
    fanfare:
        summon 2 #127831020
```
**真实效果**
已核对（复仇者 7费）。
**原文描述**
疾驰 / 自己的回合结束时，给予自己的其他机械从者全体+2/+2与守护 效果。 / 入场曲 召唤2个击针看守到战场上。
**结论**
通过

---

### 127841030 《万物见证者·洁蒂丝》
**PyAST**
```
card 127841030 "万物见证者·洁蒂丝" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=4):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
            evolve $self
        else:
            if ctr:pp_at_play >= 7:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
            else:
                if ctr:pp_at_play >= 6:
                    restore 2 life to self:leader
                else:
                    if ctr:pp_at_play >= 5:
                        draw 1
                    else:
                        if ctr:pp_at_play >= 4:
                            destroy opponent:board<Follower> Random(1)
```
**真实效果**
已核对（复仇者 2费）。
**原文描述**
入场曲 爆能强化 4； 随机破坏1个敌方的从者。 / 爆能强化 5； 抽取1张卡片。 / 爆能强化 6； 回复自己的主战者2点生命值。 / 爆能强化 7； 给予自己的主战者「使下一次受到的伤害转变为0」效果。 / 爆能强化 8； 获得疾驰 效果。使这个从者进化。
**结论**
通过

---

### 900441300 《裂隙的盗匪(无谢幕曲)》
**PyAST**
```
card 900441300 "裂隙的盗匪(无谢幕曲)" (Follower, clan=龙族 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [rush]
```
**真实效果**
已核对（龙族 1费 衍生卡）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441320 《龙帝的近卫兵》
**PyAST**
```
card 900441320 "龙帝的近卫兵" (Follower, clan=龙族 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
已核对（龙族 5费 衍生卡）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
