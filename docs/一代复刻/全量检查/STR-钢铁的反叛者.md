# STR（钢铁的反叛者）· 全量检查

> 进度：155 / 155

---

### 112011010 《辣妹天使·阿尔蒂丝》
**PyAST**
```
card 112011010 "辣妹天使·阿尔蒂丝" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    last_words:
        restore 2 life to self:leader
```
**真实效果**
中立随从，4费 3/4。谢幕曲：回复自己主战者2点生命值。
**原文描述**
谢幕曲 回复自己的主战者2点生命值。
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
```
**真实效果**
中立随从，2费 2/2。入场曲 爆能强化 5：使自己进化。
**原文描述**
入场曲 爆能强化 5； 使这个随从进化。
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
中立随从，2费 2/2。谢幕曲：增加1张#900011040（修复模式）到手牌中。
**原文描述**
谢幕曲 增加1张修复模式卡牌到手牌中。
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
中立随从，6费 4/4。入场曲 爆能强化 10：回复自己主战者10点生命值；否则回复自己主战者6点生命值。
**原文描述**
入场曲 回复自己的主战者6点生命值。
爆能强化 10； 由原本的回复6点转变为回复10点生命值。
**结论**
通过

---

### 112021020 《火焰军神·亚文哈尔》
**PyAST**
```
card 112021020 "火焰军神·亚文哈尔" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=2):
    on_evolve on(self:board<Follower> other All):
        evolve $self
```
**真实效果**
中立随从，3费 3/2。自己的其他随从进化时，使自己进化。
**原文描述**
自己的回合中，当自己的其他随从进化时，使这个随从进化。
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
中立随从，8费 6/6。激奏 2：召唤2个#900011050（生产器械）到战场上。守护。入场曲：召唤2个#900011050（生产器械）到战场上。
**原文描述**
激奏 2； 召唤2个生产器械到战场上。
---------- 
守护 
入场曲 召唤2个生产器械到战场上。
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
中立随从，3费 2/3。守护。入场曲 爆能强化 7：给予敌方全体随从X点伤害（X为本局对战中自己随从进化的次数）。
**原文描述**
守护 
入场曲 爆能强化 7； 给予敌方的随从全体X点伤害。X为「这场对战中，自己的随从进化的次数」。
**结论**
通过

---

### 112032010 《天界之门》
**PyAST**
```
card 112032010 "天界之门" (Amulet, clan=中立, cost=5, rarity=3):
    turn_end zone=Deck turn=Self:
        if ctr:pp >= 5 and count(self:board<Amulet> All where base_card_id==112032010) == 0:
            invoke_self
    aura:
        grant_ability to self:leader:
            turn_start turn=Self:
                select self:hand<Card> Random(1)
                reduce_cost $selected by 3
        grant_ability to opponent:leader:
            turn_start turn=Self:
                select opponent:hand<Card> Random(1)
                reduce_cost $selected by 3
```
**真实效果**
中立护符，5费。自己回合结束时，若自己剩余能量点为5以上且自己场上没有天界之门，则从牌堆瞬念召唤自身。光环：给予双方主战者「自己回合开始时，随机使1张自己手牌费用-3」的能力。
**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的能量点为5以上，并且自己的战场上没有天界之门，则会将1张此卡牌由自己的牌堆召唤到战场上。
只要这个护符在战场上，给予双方的主战者「自己的回合开始时，随机使1张自己手牌中的卡牌费用-3。如果自己的牌堆中没有重复的卡牌，则会由原本的费用-3转变为费用-10」效果。
**结论**
悬置：天界之门缺少「如果自己的牌堆中没有重复的卡牌，则费用-10」的判断（目前仅减3费）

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
中立随从，8费 5/5。激奏 3：随机给予1个敌方随从1点伤害，重复执行X次（X为本局对战中自己被破坏的机械随从数）。入场曲：从本局对战中自己被破坏的机械随从（机械神除外）中随机选择1个基础费用最高的随从，召唤其复制到战场上。
**原文描述**
激奏 3； 随机给予1个敌方的随从1点伤害。这个行动将进行与「本次对战中自己已被破坏的机械随从数」同等次数。
----------
入场曲 召唤1个与「本次对战中自己已被破坏且消费最高的机械从者（机械神除外）」同名的从者到战场上。（如果消费最高的从者为複数时，则会在其中随机选择）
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
中立随从，7费 4/3。疾驰。攻击时：若攻击目标不是主战者，则给予交战敌方随从等同于自身攻击力的伤害。自己回合开始时，若为第10回合以上且本局进化次数大于等于6，则从牌堆瞬念召唤自身。
**原文描述**
瞬念召唤 自己的回合开始时，如果本回合为自己的第10回合以上，并且这场对战中已进化过的我方随从数为6个以上，则会将1张此卡牌由自己的牌堆召唤到战场上。
疾驰 
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。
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
精灵随从，2费 2/2。自己的其他随从进化时，随机给予1个敌方随从2点伤害。入场曲 爆能强化 7：自身获得+3/+3，并随机给予1个敌方随从2点伤害，重复2次。
**原文描述**
自己的回合中，当自己的其他随从进化时，随机给予1个敌方的随从2点伤害。
入场曲 爆能强化 7； 获得+3/+3效果，并随机给予2个敌方的随从各2点伤害。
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
精灵随从，3费 2/2。入场曲：随机从自己牌堆中检索1张机械牌加入手牌。
**原文描述**
入场曲 随机将1张机械卡，由自己的牌堆抽取到手牌中。
**结论**
通过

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
精灵随从，1费 1/1。入场曲：选择1张手牌中的机械牌（机械蓑衣虫除外），本回合内其费用-1。
**原文描述**
入场曲 到回合结束为止，使1张手牌中的机械卡（机械蓑衣虫除外）费用-1。
**结论**
通过

---

### 112114010 《大自然的导引》
**PyAST**
```
card 112114010 "大自然的导引" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        draw 1
```
**真实效果**
精灵法术，1费。选择1个自己场上的随从或护符返回手牌，抽1张牌。
**原文描述**
将1个自己的随从或1个自己的护符收回手牌中。
抽取1张卡牌。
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
精灵随从，4费 3/3。入场曲：选择1个敌方随从，给予其等同于「自己场上机械随从数×2」的伤害。
**原文描述**
入场曲 给予1个敌方的随从与「自己战场上的机械随从数的2倍」等量的伤害。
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
精灵随从，5费 4/5。守护。入场曲 爆能强化 9：召唤1个大自然守护者到战场上，并选择1个敌方随从使其下回合无法攻击。
**原文描述**
守护 
入场曲 爆能强化 9； 召唤1个大自然守护者到战场上。使1个敌方的随从于下个回合无法进行攻击。
**结论**
错误：爆能强化9使1个敌方随从下回合无法攻击，原文为指定1个（Choose(1)），PyAST写成了Random(1)（已修复）

---

### 112122010 《森林之核》
**PyAST**
```
card 112122010 "森林之核" (Amulet, clan=精灵, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        add_to_hand 2 #900111020
        banish $self
```
**真实效果**
精灵护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，增加2张#900111020（妖精萤火）到手牌中，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，增加2张妖精萤火卡牌到手牌中，并使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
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
精灵随从，7费 6/3。突进。攻击时：若攻击目标不是主战者，本回合内自身受到的伤害变为0，并给予敌方主战者等同于「自身攻击力减去目标随从生命值」的伤害。
**原文描述**
突进 
攻击时 如果对随从进行攻击，到回合结束为止，这个随从受到的伤害皆转变为0，并给予敌方的主战者X点伤害。X为「这个随从的攻击力减去目标随从的生命值后的数值」。（若该数值未满0，则不会给予伤害）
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
精灵随从，3费 2/2。自己使用法术牌时，使自身进化。
**原文描述**
当自己使用法术卡时，使这个随从进化。
**结论**
通过

---

### 112134010 《阿丽雅的旋风》
**PyAST**
```
card 112134010 "阿丽雅的旋风" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        deal ctr:combo damage to self:board<Follower> All where (base_card_id != 900111010 and base_card_id != 900111020)
        deal ctr:combo damage to opponent:board<Follower> All where (base_card_id != 900111010 and base_card_id != 900111020)
```
**真实效果**
精灵法术，2费。给予双方全体随从（#900111010妖精与#900111020妖精萤火除外）等同于本回合已使用卡牌数（不含本牌）的伤害。
**原文描述**
给予双方的随从全体（妖精与妖精萤火除外）X点伤害。X为「本回合中已使用的卡牌张数（不包含本卡牌）」。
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
```
**真实效果**
精灵随从，6费 5/7。自己的其他随从进化时，召唤2个#900111020（妖精萤火）到战场上。入场曲：选择1个自己未进化的其他精灵随从，使其获得「不消费进化点即可进化」效果。
**原文描述**
自己的回合中，当自己的其他随从进化时，召唤2个妖精萤火到战场上。
入场曲 给予1个自己未进化的其他精灵随从「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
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
```
**真实效果**
精灵随从，2费 2/2。入场曲：如果本回合中已使用的卡牌数为2张以上（不含本牌），选择1个敌方随从，给予其等同于自己手牌中其他机械牌张数的伤害。
**原文描述**
入场曲 如果本回合中已经使用的卡牌数为2张以上（不包含本卡牌），则会给予1个敌方的随从X点伤害。X为「自己手牌中的其他机械卡牌张数」。
**结论**
错误：入场曲连击条件原文为「2张以上（不包含本卡牌）」，PyAST写成了ctr:combo >= 3（应为2）（已修复）

---

### 112141030 《伏贾诺沼泽之主》
**PyAST**
```
card 112141030 "伏贾诺沼泽之主" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=4):
    keywords: [ambush]
    fanfare:
        grant_ability to self:leader:
            on_return_to_hand turn=Self on(self:board<Card> All):
                deal 2 damage to opponent:leader
```
**真实效果**
精灵随从，8费 6/6。潜行。入场曲：给予自己主战者「自己回合中，自己场上的卡牌返回手牌时，给予敌方主战者2点伤害」的能力。
**原文描述**
潜行 
入场曲 这场对战中，给予自己的主战者「自己的回合中，每当发动使战场上的卡片返回手牌中能力时，给予敌方的主战者与「因该能力而离开战场之卡片张数的2倍」等量的伤害」效果。主战者无法重复迭加此效果。
**结论**
悬置：主战者能力「无法重复叠加」未在PyAST中体现

---

### 112211010 《加农炮破坏者》
**PyAST**
```
card 112211010 "加农炮破坏者" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #900011050
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲 爆能强化 4：召唤2个#900011050（生产器械）到战场上。
**原文描述**
入场曲 爆能强化 4； 召唤2个生产器械到战场上。
**结论**
通过

---

### 112211020 《不屈的司令官》
**PyAST**
```
card 112211020 "不屈的司令官" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=1):
    on_evolve on(self:board<Follower> other All):
        buff $trigger +0/+2
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            buff self:board<Follower> other All +0/+2
```
**真实效果**
皇室护卫随从，2费 1/3。自己的其他随从进化时，使其获得+0/+2。入场曲 爆能强化 7：自身获得+4/+4，并使自己的其他全体随从获得+0/+2。
**原文描述**
自己的回合中，当自己的其他随从进化时，给予该随从+0/+2效果。
入场曲 爆能强化 7； 获得+4/+4效果，并给予自己的其他随从全体+0/+2效果。
**结论**
通过

---

### 112211030 《鬼影暗杀者》
**PyAST**
```
card 112211030 "鬼影暗杀者" (Follower, clan=皇室护卫, cost=3, atk=4, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
皇室护卫随从，3费 4/2。必杀。
**原文描述**
毁灭
**结论**
通过

---

### 112214010 《双剑之技》
**PyAST**
```
card 112214010 "双剑之技" (Spell, clan=皇室护卫, cost=5, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword rush to $selected
        grant_keyword max_attacks_per_turn(2) to $selected
```
**真实效果**
皇室护卫法术，5费。选择1个自己的随从，使其获得突进与1回合可攻击2次效果。
**原文描述**
给予1个自己的随从突进 与「1回合中可进行2次攻击」效果。
**结论**
通过

---

### 112221020 《机刃士兵》
**PyAST**
```
card 112221020 "机刃士兵" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=2):
    strike:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            deal 2 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
皇室护卫随从，4费 4/4。攻击时：如果自己场上有其他机械随从，给予敌方全体随从2点伤害；否则给予敌方全体随从1点伤害。
**原文描述**
攻击时 给予敌方的随从全体1点伤害。如果自己的战场上有其他机械随从，则会由原本的1点伤害转变为2点伤害。
**结论**
通过

---

### 112222010 《荣耀之核》
**PyAST**
```
card 112222010 "荣耀之核" (Amulet, clan=皇室护卫, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        buff self:board<Follower> All +1/+1
        banish $self
```
**真实效果**
皇室护卫护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，使自己的全体随从获得+1/+1，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，给予自己的随从全体+1/+1效果，并使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
**结论**
通过

---

### 112224010 《白刃剑舞》
**PyAST**
```
card 112224010 "白刃剑舞" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play [enhance(5)]:
        if ctr:pp_at_play >= 5:
            select self:board<Follower> Choose(1)
            buff $selected +2/+2
        repeat maxof prop:Attack (self:board<Follower> All) times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
皇室护卫法术，2费。爆能强化 5：选择1个自己的随从使其获得+2/+2。随机给予1个敌方随从1点伤害，重复执行等同于「自己场上随从最高攻击力」的次数。
**原文描述**
随机给予1个敌方的随从1点伤害。这个行动将进行与「自己战场上的随从中最高攻击力值」同等次数（上限为10次）。
爆能强化 5； 在给予伤害之前，给予1个自己的随从+2/+2效果。
**结论**
悬置：白刃剑舞缺少「上限为10次」的限制

---

### 112231010 《虐袭城塞》
**PyAST**
```
card 112231010 "虐袭城塞" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=3):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff $self +3/+3
            grant_keyword free_evolve to $self
```
**真实效果**
皇室护卫随从，4费 4/3。入场曲 爆能强化 9：自身获得+3/+3与「不消费进化点即可进化」效果。
**原文描述**
入场曲 爆能强化 9； 获得+3/+3与「这个随从不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 112231020 《哈古贝尔格之雷锤·特洛依雅》
**PyAST**
```
card 112231020 "哈古贝尔格之雷锤·特洛依雅" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 士兵) >= 2:
            grant_keyword rush to $self
        if count(self:hand<Card> other All where has trait 指挥官) >= 2:
            buff $self +1/+1
```
**真实效果**
皇室护卫随从，3费 2/2。入场曲：如果自己手牌中其他士兵牌为2张以上，自身获得突进；如果自己手牌中其他指挥官牌为2张以上，自身获得+1/+1。
**原文描述**
入场曲 如果自己的其他手牌中士兵卡张数为2张以上，则会获得突进 效果。
入场曲 如果自己的其他手牌中指挥官卡张数为2张以上，则会获得+1/+1效果。
**结论**
通过

---

### 112231030 《魔雾公爵·亚卓德》
**PyAST**
```
card 112231030 "魔雾公爵·亚卓德" (Follower, clan=皇室护卫, cost=7, atk=3, life=4, rarity=3):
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
皇室护卫随从，7费 3/4。激奏 2：从#900211090（魔雾管家·利路耶）与#900211100（魔雾女仆·席娜）中随机召唤1个到战场上。入场曲：给予敌方全体随从2点伤害。
**原文描述**
激奏 2； 由魔雾管家·利路耶、魔雾女仆·席娜之中，随机召唤1个到战场上。
---------- 
入场曲 给予敌方的随从全体2点伤害。
**结论**
通过

---

### 112241010 《苍空剑士·莉夏》
**PyAST**
```
card 112241010 "苍空剑士·莉夏" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where has trait 士兵):
        evolve $self
```
**真实效果**
皇室护卫随从，4费 3/3。士兵随从进入自己战场时，使自身进化。
**原文描述**
自己的回合中，当士兵随从进入自己的战场时，使这个随从进化。
**结论**
通过

---

### 112241020 《纯铁英雄·约翰》
**PyAST**
```
card 112241020 "纯铁英雄·约翰" (Follower, clan=皇室护卫, cost=7, atk=5, life=6, rarity=4):
    keywords: [rush]
    on_destroy on(self:board<Follower> All where has trait 机械):
        reduce_cost $self by 1
    on_enter on(self:board<Follower> other All where has trait 机械):
        grant_keyword rush to $trigger
```
**真实效果**
皇室护卫随从，7费 5/6。突进。自己的机械随从被破坏时，自身费用-1。其他机械随从进入自己战场时，使其获得突进。
**原文描述**
每当自己的机械随从被破坏时，使自己手牌中的这张卡牌费用-1。
突进 
每当其他的机械随从进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 112241030 《紫电之黑豹》
**PyAST**
```
card 112241030 "紫电之黑豹" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=4):
    on_draw on($self):
        reveal $self
        buff self:board<Follower> Random(1) +1/+0
    fanfare:
        select self:board<Follower> other Choose(1) where (not is Evolved and has state Buffed)
        evolve $selected
```
**真实效果**
皇室护卫随从，5费 4/5。抽到自身时：公开自身，随机使1个自己的随从获得+1/+0。入场曲：选择1个自己未进化且已获得增益的其他随从，使其进化。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，则会公开该卡片，并随机给予1个自己的随从+1/+0效果。
入场曲 使1个自己「攻击力或生命值因能力而获得+效果，并且未进化的其他随从」进化。（进化时的能力将无法发动）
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
巫师随从，8费 4/4。激奏 1：召唤1个#900312010（土之魔片）到战场上。入场曲：随机给予1个敌方随从3点伤害，重复2次。
**原文描述**
激奏 1； 召唤1个土之魔片到战场上。
---------- 
入场曲 随机给予2个敌方的随从各3点伤害。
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
巫师随从，4费 3/3。入场曲：如果自己手牌中其他机械牌为2张以上，选择1个敌方随从或敌方主战者，给予其3点伤害。
**原文描述**
入场曲 如果自己的其他手牌中机械卡牌张数为2张以上，则会给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 112311030 《马纳历亚富家子·希勒迪》
**PyAST**
```
card 112311030 "马纳历亚富家子·希勒迪" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900311130
```
**真实效果**
巫师随从，2费 2/1。入场曲：增加1张#900311130（马纳历亚执事·凯曼）到手牌中。
**原文描述**
入场曲 增加1张马纳历亚执事·凯曼卡牌到手牌中。
**结论**
通过

---

### 112314010 《巨像的暴走》
**PyAST**
```
card 112314010 "巨像的暴走" (Spell, clan=巫师, cost=5, rarity=1):
    on_play:
        summon 2 #900311020
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All where base_card_id==900311020) damage to $selected
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                buff self:board<Follower> All where base_card_id==900311020 +1/+1
```
**真实效果**
巫师法术，5费。召唤2个#900311020（泥尘巨像）到战场上。选择1个敌方随从，给予其等同于自己场上#900311020（泥尘巨像）数量的伤害。土之秘术：使自己场上的全体#900311020（泥尘巨像）获得+1/+1。
**原文描述**
召唤2个泥尘巨像到战场上。
给予1个敌方的随从与「自己战场上的泥尘巨像数量」等量的伤害。
土之秘术 给予全部自己的泥尘巨像+1/+1效果。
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
巫师随从，5费 4/5。入场曲：增加1张#107324010（马纳历亚的知识）到手牌中。
**原文描述**
入场曲 增加1张马纳历亚的知识卡牌到手牌中。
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
巫师随从，2费 3/1。自己使用其他机械牌时，抽1张牌。
**原文描述**
每当自己使用其他的机械卡牌时，抽取1张卡牌。
**结论**
通过

---

### 112322010 《睿智之核》
**PyAST**
```
card 112322010 "睿智之核" (Amulet, clan=巫师, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        add_to_hand 2 #900311140
        counter pp by 2
        banish $self
```
**真实效果**
巫师护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，增加2张#900311140（智慧之光）到手牌中，回复2点能量点，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，增加2张智慧之光卡牌到手牌中，并回复自己的能量点 2点后，使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
**结论**
通过

---

### 112331010 《机械魔导巨像》
**PyAST**
```
card 112331010 "机械魔导巨像" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=3):
    on_play on(self:hand<Card> All where has trait 机械):
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师随从，3费 3/2。自己使用其他机械牌时，随机给予1个敌方随从2点伤害。
**原文描述**
每当自己使用其他的机械卡牌时，随机给予1个敌方的随从2点伤害。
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
巫师随从，10费 2/3。激奏 2：召唤1个#900312010（土之魔片）到战场上，并增加1张#900311080（真理的术式）到手牌中。入场曲：回复10点能量点；土之秘术：使自己的手牌全部消失，并抽9张牌。
**原文描述**
激奏 2； 召唤1个土之魔片到战场上。增加1张真理的术式卡片到手牌中。
---------- 
入场曲 回复自己的PP 10点。土之秘术 使自己的手牌全部消失，并抽取9张卡片。
**结论**
通过

---

### 112334010 《1、2、Magic！》
**PyAST**
```
card 112334010 "1、2、Magic！" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        transform $selected into #103321010
```
**真实效果**
巫师法术，2费。选择1个敌方随从或护符，使其变身为#103321010（笑眯眯的奇术师·萨米）。
**原文描述**
使1个敌方的随从或1个敌方的护符变身为笑眯眯的奇术师·萨米。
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
巫师随从，3费 3/2。入场曲：土之秘术：召唤1个#900311020（泥尘巨像）到战场上；土之秘术 2：随机给予1个敌方随从3点伤害；土之秘术 3：自身获得疾驰；土之秘术 4：自身获得+3/+3。
**原文描述**
入场曲 土之秘术 召唤1个泥尘巨像到战场上。
土之秘术 2； 再随机给予1个敌方的随从3点伤害。
土之秘术 3； 额外获得疾驰 效果。
土之秘术 4； 额外获得+3/+3效果。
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
```
**真实效果**
巫师随从，4费 3/4。攻击时：回复1点能量点。入场曲：增加1张#900011040（修复模式）到手牌中。
**原文描述**
攻击时 回复自己的能量点 1点。
入场曲 增加1张修复模式卡牌到手牌中。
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
巫师随从，2费 2/2。入场曲：增加1张#900311150（所罗门的戒指）到手牌中，并使其费用减少等同于自身魔力增幅次数的数值。
**原文描述**
入场曲 增加1张所罗门的戒指卡片到手牌中，并使其消费-X。X为「这张卡片发动的魔力增幅 次数」。
**结论**
通过

---

### 112411010 《慈爱的龙战士》
**PyAST**
```
card 112411010 "慈爱的龙战士" (Follower, clan=龙, cost=2, atk=1, life=3, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #900441020
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            summon 1 #900441020
```
**真实效果**
龙族随从，2费 1/3。自己的其他随从进化时，召唤1个#900441020（炽炎幼龙）到战场上。入场曲 爆能强化 7：自身获得+4/+4，并召唤1个#900441020（炽炎幼龙）到战场上。
**原文描述**
自己的回合中，当自己的其他随从进化时，召唤1只炽炎幼龙到战场上。
入场曲 爆能强化 7； 获得+4/+4效果，并召唤1只炽炎幼龙到战场上。
**结论**
通过

---

### 112411020 《机装潜将》
**PyAST**
```
card 112411020 "机装潜将" (Follower, clan=龙, cost=4, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900444020
        summon 1 #900011050
```
**真实效果**
龙族随从，4费 1/1。入场曲：召唤1个#900444020（虎鲸）与1个#900011050（生产器械）到战场上。
**原文描述**
入场曲 召唤1只虎鲸与1个生产器械到战场上。
**结论**
通过

---

### 112411030 《爆弹河豚》
**PyAST**
```
card 112411030 "爆弹河豚" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        if overflow:
            deal 1 damage to self:board<Follower> All
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
龙族随从，2费 2/2。自己回合结束时，如果已觉醒，给予双方全体随从1点伤害。
**原文描述**
自己的回合结束时，如果觉醒 状态已发动，则会给予双方的随从全体1点伤害。（包含这个随从）
**结论**
通过

---

### 112414010 《威压猛击》
**PyAST**
```
card 112414010 "威压猛击" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if overflow:
            tutor self:deck<Follower> Random(1) where has clan 龙
```
**真实效果**
龙族法术，4费。选择1个敌方随从并破坏。如果已觉醒，随机从自己牌堆中检索1张龙族随从牌加入手牌。
**原文描述**
破坏1个敌方的随从。
如果觉醒 状态已发动，则会随机将1张龙族随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 112421010 《突击龙骑士》
**PyAST**
```
card 112421010 "突击龙骑士" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where has trait 机械) > 0:
            buff $self +1/+0
            grant_keyword rush to $self
```
**真实效果**
龙族随从，2费 2/2。入场曲：如果自己场上有机械随从，自身获得+1/+0与突进。
**原文描述**
入场曲 如果自己的战场上有机械随从，则会获得+1/+0与突进 效果。
**结论**
通过

---

### 112421020 《灭炮龙人》
**PyAST**
```
card 112421020 "灭炮龙人" (Follower, clan=龙, cost=7, atk=6, life=6, rarity=2):
    turn_end turn=Self:
        deal count(self:board<Follower> All where has trait 机械) damage to opponent:board<Follower> All
```
**真实效果**
龙族随从，7费 6/6。自己回合结束时，给予敌方全体随从等同于自己场上机械随从数的伤害。
**原文描述**
自己的回合结束时，给予敌方的随从全体与「自己战场上的机械随从数」等量的伤害。
**结论**
通过

---

### 112422010 《龙威之核》
**PyAST**
```
card 112422010 "龙威之核" (Amulet, clan=龙, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        gain_max_pp 1
        counter pp by 2
        banish $self
```
**真实效果**
龙族护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，使自己的能量点最大值+1，回复2点能量点，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，使自己的能量点最大值+1，再回复自己的能量点 2点，并使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
**结论**
通过

---

### 112431010 《翱翔的龙人》
**PyAST**
```
card 112431010 "翱翔的龙人" (Follower, clan=龙, cost=1, atk=0, life=1, rarity=3):
    keywords: [not_be_attacked]
    on_play on(self:hand<Spell> All):
        evolve $self
```
**真实效果**
龙族随从，1费 0/1。不能被攻击。自己使用法术牌时，使自身进化。
**原文描述**
无法对这个随从进行攻击。
当自己使用法术卡时，使这个随从进化。
**结论**
通过

---

### 112431020 《灾厄之龙》
**PyAST**
```
card 112431020 "灾厄之龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        add_to_hand 1 #104424010
        if overflow:
            reduce_cost self:hand<Spell> All where base_card_id==104424010 by 1
```
**真实效果**
龙族随从，5费 5/5。入场曲：增加1张#104424010（闪光冲击）到手牌中；如果已觉醒，使手牌中所有#104424010费用-1。
**原文描述**
入场曲 增加1张闪光冲击卡片到手牌中。如果觉醒 状态已发动，则使其消费-1。
**结论**
通过

---

### 112433010 《育龙牧场》
**PyAST**
```
card 112433010 "育龙牧场" (Amulet, clan=龙, cost=8, rarity=3):
    countdown(2)
    fanfare:
        modes Random(pick=1):
            option 1:
                summon 1 #900441090
            option 2:
                summon 1 #900411010
            option 3:
                summon 1 #900411020
    turn_start turn=Self:
        modes Random(pick=1):
            option 1:
                summon 1 #900441090
            option 2:
                summon 1 #900411010
            option 3:
                summon 1 #900411020
```
**真实效果**
龙族护符，8费。倒数 2。入场曲与自己回合开始时：从#900441090（深渊炎龙）、#900411010（飞龙）、#900411020（风暴巨龙）中随机召唤1个到战场上。
**原文描述**
吟唱 2
入场曲 与自己的回合开始时，由深渊炎龙、飞龙、风暴巨龙之中，随机召唤1个「尚未因此卡牌的能力进入战场的随从」到战场上。
**结论**
悬置：育龙牧场缺少「尚未因此卡牌的能力进入战场的随从」的不重复随机召唤限制

---

### 112441010 《天空的霸主·法露特》
**PyAST**
```
card 112441010 "天空的霸主·法露特" (Follower, clan=龙, cost=7, atk=5, life=4, rarity=4):
    keywords: [storm]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                select self:hand<Follower> Random(1) where has clan 龙
                buff $selected +3/+1
```
**真实效果**
龙族随从，7费 5/4。疾驰。谢幕曲：给予自己主战者「自己回合开始时，随机使1张手牌中的龙族随从牌获得+3/+1」的能力。
**原文描述**
疾驰 
谢幕曲 下个自己的回合开始时，随机给予1张手牌中的龙族随从卡+3/+1效果。
**结论**
悬置：天空的霸主·法露特的谢幕曲「下个自己的回合开始时」在PyAST中为永久主战者光环，未体现仅触发一次

---

### 112441020 《钢甲龙骑士·拜伦》
**PyAST**
```
card 112441020 "钢甲龙骑士·拜伦" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    on_enter on(self:board<Follower> other All):
        buff $trigger +1/+0
```
**真实效果**
龙族随从，2费 2/2。其他随从进入自己战场时，使其获得+1/+0。
**原文描述**
每当其他随从进入自己的战场时，给予该随从+1/+0效果。
**结论**
通过

---

### 112441030 《深海霸王·达贡》
**PyAST**
```
card 112441030 "深海霸王·达贡" (Follower, clan=龙, cost=10, atk=10, life=10, rarity=4):
    keywords: [max_attacks_per_turn(3)]
    aura:
        damage_modifier TakenCap amount=4 mask=All reduce on $self
```
**真实效果**
龙族随从，10费 10/10。1回合可攻击3次。光环：自身受到的伤害超过4时变为4。
**原文描述**
这个随从受到的伤害如果为5以上，则会转变为4。
这个随从在1回合中可进行3次攻击。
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
死灵术士随从，2费 2/2。自己的其他随从进化时，召唤1个#900511020（怨灵）到战场上。入场曲 爆能强化 7：自身获得+3/+3，并召唤3个#900511020（怨灵）到战场上。
**原文描述**
自己的回合中，当自己的其他随从进化时，召唤1个怨灵到战场上。
入场曲 爆能强化 7； 获得+3/+3效果，并召唤3个怨灵到战场上。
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
死灵术士随从，2费 1/1。入场曲：如果自己场上有其他随从，选择1个自己的其他随从，如果该随从为机械随从则使自身获得+1/+1，破坏该随从并抽2张牌。
**原文描述**
入场曲 如果自己的战场上有其他随从，则会破坏1个自己的其他随从，并抽取2张卡牌。如果该随从为机械随从，则会使这个随从获得+1/+1效果。
**结论**
错误：食尸鬼缺少「如果破坏的随从为机械随从，则使这个随从获得+1/+1」的效果（已修复）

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
死灵术士随从，4费 3/3。入场曲：召唤1个#900011050（生产器械）到战场上。谢幕曲：召唤1个#900011050（生产器械）到战场上。
**原文描述**
入场曲 谢幕曲 召唤1个生产器械到战场上。
**结论**
通过

---

### 112514010 《灵魂强夺》
**PyAST**
```
card 112514010 "灵魂强夺" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
死灵术士法术，3费。选择1个敌方随从给予4点伤害。葬送 1：若葬送成功，抽1张牌。
**原文描述**
给予1个敌方的随从4点伤害。
如果葬送 已发动，则会抽取1张卡牌。
**结论**
通过

---

### 112521010 《死梦少女》
**PyAST**
```
card 112521010 "死梦少女" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    last_words:
        add_to_hand 1 #900511160
```
**真实效果**
死灵术士随从，2费 2/2。谢幕曲：增加1张#900511160（深渊之梦）到手牌中。
**原文描述**
谢幕曲 增加1张深渊之梦卡牌到手牌中。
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
死灵术士随从，5费 2/5。突进、必杀。
**原文描述**
突进 
毁灭
**结论**
通过

---

### 112522010 《灵魂之核》
**PyAST**
```
card 112522010 "灵魂之核" (Amulet, clan=死灵术士, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        gain_shadows 10
        banish $self
```
**真实效果**
死灵术士护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，获得10点墓地，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，使自己的墓场+10，并使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
**结论**
通过

---

### 112531010 《浩劫死灵法师》
**PyAST**
```
card 112531010 "浩劫死灵法师" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=3):
    fanfare:
        pay shadow(12):
            reanimate(4)
            reanimate(4)
            reanimate(4)
```
**真实效果**
死灵术士随从，8费 6/6。入场曲 死灵术 12：执行3次亡者召还 4。
**原文描述**
入场曲 死灵术 12； 亡者召还 X、亡者召还 Y、亡者召还 Z
X、Y、Z的数值为随机指定，三者相加的总合计数值为12。
**结论**
悬置：浩劫死灵法师的亡者召还X/Y/Z在PyAST中固定为4/4/4，而非「随机指定且总和为12」

---

### 112531020 《业火魔犬》
**PyAST**
```
card 112531020 "业火魔犬" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword free_evolve to $self
```
**真实效果**
死灵术士随从，4费 4/4。入场曲 爆能强化 7：自身获得「不消费进化点即可进化」效果。
**原文描述**
入场曲 爆能强化 7； 获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 112534010 《驭尸之道》
**PyAST**
```
card 112534010 "驭尸之道" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play [enhance(4)]:
        if ctr:pp_at_play >= 4:
            damage_modifier TakenCap amount=0 mask=All reduce on self:board<Follower> All
        else:
            select self:board<Follower> Choose(1)
            damage_modifier TakenCap amount=0 mask=All reduce on $selected
```
**真实效果**
死灵术士法术，1费。爆能强化 4：使自己的全体随从受到的伤害变为0；否则选择1个自己的随从使其受到的伤害变为0。
**原文描述**
给予1个自己的随从「下一次受到的伤害转变为0」效果。
爆能强化 4； 由原本的1个转变为给予自己的随从全体「下一次受到的伤害转变为0」效果。
**结论**
悬置：驭尸之道「下一次受到的伤害转变为0」未在PyAST中体现仅限1次（uses=1）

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
死灵术士随从，5费 1/4。自己回合结束时：回复自己主战者3点生命值。交战时：给予交战敌方随从3点伤害。入场曲：增加1张#900511170（永恒的誓言）到手牌中。
**原文描述**
自己的回合结束时，回复自己的主战者3点生命值。
交战时 给予与这个随从交战的敌方随从3点伤害。
入场曲 增加1张永恒的誓言卡牌到手牌中。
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
死灵术士随从，4费 2/2。入场曲与自己回合结束时：如果自己场上没有#900541030（圆滚滚1号），则召唤1个#900541030到战场上；否则增加1张#900541040（瞬逝的幸福）到手牌中。
**原文描述**
入场曲 与自己的回合结束时，如果自己的战场上没有圆滚滚1号，则会召唤1个圆滚滚1号到战场上。如果自己的战场上有圆滚滚1号，则会增加1张瞬逝的幸福卡牌到手牌中。
**结论**
通过

---

### 112541030 《天鸣巨骸》
**PyAST**
```
card 112541030 "天鸣巨骸" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    turn_end turn=Self:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 4 damage to self:board<Follower> other All
            deal 4 damage to opponent:board<Follower> All
```
**真实效果**
死灵术士随从，7费 6/6。自己回合结束时：如果自己场上有其他机械随从，给予敌方全体随从4点伤害；否则给予其他全体随从（含敌方）4点伤害。
**原文描述**
自己的回合结束时，如果自己的战场上有其他机械随从，则会给予敌方的随从全体4点伤害。如果自己的战场上没有其他机械随从，则会给予其他随从全体4点伤害。
**结论**
错误：天鸣巨骸没有其他机械随从时，原文为给予其他随从全体（含敌方）4点伤害，PyAST漏掉了敌方随从（已修复）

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
吸血鬼随从，2费 2/2。自己的其他随从进化时，给予敌方主战者1点伤害，回复自己主战者2点生命值。入场曲 爆能强化 7：自身获得+3/+3，给予敌方主战者2点伤害，回复自己主战者4点生命值。
**原文描述**
自己的回合中，当自己的其他随从进化时，给予敌方的主战者1点伤害。回复自己的主战者2点生命值。
入场曲 爆能强化 7； 获得+3/+3效果。给予敌方的主战者2点伤害。回复自己的主战者4点生命值。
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
吸血鬼随从，4费 4/4。入场曲：如果已复仇，自身获得无视守护效果；如果自身攻击力为6以上，自身获得突进。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得「这个随从可无视守护 效果进行攻击」效果。
入场曲 如果这个随从的攻击力为6以上，则会获得突进 效果。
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
吸血鬼随从，3费 1/1。谢幕曲：召唤2个#900011050（生产器械）到战场上。入场曲 爆能强化 6：自身获得+4/+4与守护。
**原文描述**
谢幕曲 召唤2个生产器械到战场上。
入场曲 爆能强化 6； 获得+4/+4与守护 效果。
**结论**
通过

---

### 112614010 《猛毒之牙》
**PyAST**
```
card 112614010 "猛毒之牙" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play [enhance(6)]:
        deal 4 damage to opponent:board<Follower> Random(1)
        if ctr:pp_at_play >= 6:
            summon 4 #900611020
        else:
            summon 1 #900611020
```
**真实效果**
吸血鬼法术，3费。随机给予1个敌方随从4点伤害。爆能强化 6：召唤4个#900611020（毒蛇）到战场上；否则召唤1个#900611020（毒蛇）到战场上。
**原文描述**
随机给予1个敌方的随从4点伤害。召唤1只毒蛇到战场上。
爆能强化 6； 由原本的召唤1只毒蛇转变为召唤4只到战场上。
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
吸血鬼随从，2费 2/2。守护。入场曲：选择1张手牌中的吸血鬼随从牌，使其获得+X/+0（X为自己场上的其他随从数）。
**原文描述**
守护 
入场曲 使1张手牌中的暗夜伯爵随从卡依「自己战场上的其他随从数」获得+1/+0效果。
**结论**
通过

---

### 112621020 《铁刃之恶鬼》
**PyAST**
```
card 112621020 "铁刃之恶鬼" (Follower, clan=吸血鬼, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        draw count(self:board<Follower> All where has trait 机械)
```
**真实效果**
吸血鬼随从，5费 4/3。入场曲：抽取等同于自己场上机械随从数的卡牌。
**原文描述**
入场曲 抽取与「自己战场上的机械随从数」等量的卡牌。
**结论**
通过

---

### 112622010 《血红之核》
**PyAST**
```
card 112622010 "血红之核" (Amulet, clan=吸血鬼, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        restore 10 life to self:leader
        banish $self
```
**真实效果**
吸血鬼护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，回复自己主战者10点生命值，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，回复自己的主战者10点生命值，并使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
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
吸血鬼随从，10费 6/6。自己的其他随从进化时，自身费用-1。入场曲：给予敌方主战者与敌方全体随从3点伤害；如果已复仇，召唤2个#900611020（毒蛇）到战场上，并使自己场上的全体#900611020获得守护。
**原文描述**
自己的回合中，当自己的随从进化时，使自己手牌中的这张卡牌费用-1。
入场曲 给予敌方的主战者与敌方的随从全体3点伤害。如果复仇 状态已发动，则会召唤2只毒蛇到战场上，并给予全部自己的毒蛇 守护 效果。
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
```
**真实效果**
吸血鬼随从，2费 2/2。命运抉择（已复仇时）：#900631040（饥欲的猫头鹰）或#900631050（豹狮魔兽）。入场曲：如果已复仇，选择手牌中1张#900631040或#900631050，将其复制加入手牌。
**原文描述**
·饥欲的猫头鹰
·豹狮魔兽
如果这张卡片在手牌中，并且复仇 状态已发动，则会发动入场曲 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 112634010 《恶梦之始》
**PyAST**
```
card 112634010 "恶梦之始" (Spell, clan=吸血鬼, cost=3, rarity=3):
    on_play:
        tutor self:deck<Follower> Random(2)
        counter X on $self = count(self:hand<Card> All where has trait 机械)
        repeat 2 - ctr:X times:
            summon 1 #900611010
        repeat ctr:X times:
            summon 1 #900011050
```
**真实效果**
吸血鬼法术，3费。从自己牌堆中随机检索2张随从牌加入手牌。统计自己手牌中机械牌张数X，召唤(2-X)个#900611010（丛林蝙蝠）与X个#900011050（生产器械）到战场上。
**原文描述**
随机将2张随从卡，由自己的牌堆抽取到手牌中。
召唤与抽取到手牌中的「非机械随从卡张数」等量的丛林蝙蝠到战场上。召唤与「机械随从卡张数」等量的生产器械到战场上。
**结论**
悬置：恶梦之始的「机械随从卡张数」应为本次检索抽到的2张随从中的机械数，PyAST统计了手牌中所有机械牌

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
```
**真实效果**
吸血鬼随从，5费 2/4。自己回合结束时：随机使1个自己场上的#900611020（毒蛇）获得必杀，随机使1个自己场上的#900611020（毒蛇）获得守护。入场曲：召唤3个#900611020（毒蛇）到战场上。
**原文描述**
自己的回合结束时，随机给予1只自己的毒蛇 毁灭 效果。
自己的回合结束时，随机给予1只自己的毒蛇 守护 效果。
入场曲 召唤3只毒蛇到战场上。
**结论**
通过

---

### 112641020 《绯红抗战者·莫诺》
**PyAST**
```
card 112641020 "绯红抗战者·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) >= 7:
            add_to_hand 1 #900641040
```
**真实效果**
吸血鬼随从，2费 2/2。入场曲：如果本局对战中自己被破坏的机械随从数为7个以上，增加1张#900641040（原初之一）到手牌中。
**原文描述**
这个随从无法使用进化点进化。（卡牌的能力可以使这个随从进化）
入场曲 如果本次对战中自己已被破坏的机械随从数为7个以上，则会增加1张原初之一卡牌到手牌中。
**结论**
悬置：绯红抗战者·莫诺缺少「无法使用进化点进化」的限制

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
吸血鬼随从，6费 6/6。入场曲：如果自己其他手牌数为7张以上，自身获得吸血；如果自己手牌中其他机械牌为3~5张，自身获得突进；如果为6张以上，自身获得疾驰。
**原文描述**
入场曲 如果自己的其他手牌张数为7以上，则会获得吸血 效果。
入场曲 如果自己手牌中的其他机械卡片张数为3以上、5以下，则会获得突进 效果。如果为6以上，则会获得疾驰 效果。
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
主教随从，3费 2/3。守护。入场曲：增加1张#900011040（修复模式）到手牌中。
**原文描述**
守护 
入场曲 增加1张修复模式卡牌到手牌中。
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
主教随从，5费 3/5。自己回合中，自己的护符被破坏时，使自身进化。入场曲：选择1个自己的护符使其倒数减少1。
**原文描述**
自己的回合中，当自己的护符被破坏时，使这个随从进化。
入场曲 使1个自己的护符减少1回合吟唱 。
**结论**
通过

---

### 112711030 《灵白驯鹿》
**PyAST**
```
card 112711030 "灵白驯鹿" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        damage_modifier TakenCap amount=0 mask=All reduce on $trigger [dur=ThisTurn]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
主教随从，2费 2/2。自己的其他随从进化时，本回合内使其受到的伤害变为0。入场曲 爆能强化 7：自身获得+4/+4，且受到的伤害变为0。
**原文描述**
自己的回合中，当自己的其他随从进化时，到回合结束为止，给予该随从「受到的伤害皆转变为0」效果。
入场曲 爆能强化 7； 获得+4/+4与「下一次受到的伤害转变为0」效果。
**结论**
悬置：灵白驯鹿爆能强化7「下一次受到的伤害转变为0」未在PyAST中体现仅限1次

---

### 112713010 《咏唱：誓言之炎》
**PyAST**
```
card 112713010 "咏唱：誓言之炎" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(2)
    fanfare:
        summon 1 #900711020
    last_words:
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
主教护符，4费。倒数 2。入场曲：召唤1个#900711020（圣炎猛虎）到战场上。谢幕曲：随机给予1个敌方随从2点伤害。
**原文描述**
吟唱 2
入场曲 召唤1只圣炎猛虎到战场上。
谢幕曲 随机给予1个敌方的随从2点伤害。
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
主教随从，2费 1/2。入场曲：随机从自己牌堆中检索1张中立随从牌加入手牌。
**原文描述**
入场曲 随机将1张中立随从卡，由自己的牌堆抽取到手牌中。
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
主教随从，2费 1/3。入场曲：选择1个自己的其他机械随从，使其获得+1/+1与突进。
**原文描述**
入场曲 给予1个自己的其他机械随从+1/+1与突进 效果。
**结论**
通过

---

### 112722010 《圣洁之核》
**PyAST**
```
card 112722010 "圣洁之核" (Amulet, clan=主教, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        select opponent:board<Follower> sort=Attack-desc Random(1)
        banish $selected
        banish $self
```
**真实效果**
主教护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，随机使1个攻击力最高的敌方随从消失，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，使1个攻击力最高的敌方随从消失，并使这个护符消失。（如果攻击力最高的随从为复数时，则会随机在其中选择1个）
入场曲 爆能强化 7； 回复自己的进化点 1点。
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
主教随从，7费 5/5。守护。光环：自身受到的伤害超过3时变为3。入场曲：增加1张#900011040（修复模式）到手牌中，并使手牌中全部#900011040的费用变为0。
**原文描述**
守护 
这个随从受到的伤害如果为4以上，则会转变为3。
入场曲 增加1张修复模式卡牌到手牌中。使自己手牌中全部的修复模式卡牌费用转变为0。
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
主教随从，4费 4/4。守护、不能被敌方能力指定。入场曲 爆能强化 7：自身获得+3/+3与不能被能力破坏效果。
**原文描述**
守护 
敌方的能力无法指定此卡片。
入场曲 爆能强化 7； 获得+3/+3与「卡片的能力无法破坏这个随从」效果。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 112734010 《肃清的光辉》
**PyAST**
```
card 112734010 "肃清的光辉" (Spell, clan=主教, cost=6, rarity=3):
    on_play:
        banish opponent:board<Follower> Random(1) where prop:Life == 5
        banish opponent:board<Follower> Random(1) where prop:Life == 4
        banish opponent:board<Follower> Random(1) where prop:Life == 3
        banish opponent:board<Follower> Random(1) where prop:Life == 2
        banish opponent:board<Follower> Random(1) where prop:Life == 1
```
**真实效果**
主教法术，6费。随机使生命值为5、4、3、2、1的敌方随从各1个消失。
**原文描述**
随机使各1个生命值5、生命值4、生命值3、生命值2、生命值1的敌方随从消失。
**结论**
通过

---

### 112741010 《希望女王·莉迪耶尔》
**PyAST**
```
card 112741010 "希望女王·莉迪耶尔" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=4):
    on_healed turn=Self on(self:leader):
        draw 1
```
**真实效果**
主教随从，3费 3/3。自己回合中，自己主战者回复生命值时，抽1张牌。
**原文描述**
每当发动「回复自己的主战者或自己的随从（或是两者同时）」能力时，抽取1张卡牌。
**结论**
错误：希望女王·莉迪耶尔的on_healed仅监听了self:leader且限制了turn=Self，原文为回复自己主战者或自己随从时（不限自己回合）均抽1张牌

---

### 112741020 《残缺的圣女·莉莫涅姆》
**PyAST**
```
card 112741020 "残缺的圣女·莉莫涅姆" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
```
**真实效果**
主教随从，4费 4/3。入场曲 爆能强化 6：自身获得「不消费进化点即可进化」效果。
**原文描述**
入场曲 爆能强化 6； 获得「这个随从不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 112741030 《欺瞒之伪神》
**PyAST**
```
card 112741030 "欺瞒之伪神" (Follower, clan=主教, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where (has clan 主教 and prop:Cost == 1)
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where (has clan 主教 and prop:Cost == 3)
```
**真实效果**
主教随从，5费 3/3。入场曲：从自己牌堆中随机将1张1费主教护符和1张3费主教护符召唤到战场上。
**原文描述**
入场曲 随机将1张消费为X的主教护符卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。随机将1张消费为Y的主教护符卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（同上），则使其发动1次。
X与Y的数值为随机指定，两者相加的总合计数值为4。
**结论**
悬置：欺瞒之伪神的X/Y在PyAST中固定为1和3，且未触发召唤护符的入场曲

---

### 112811010 《人偶天使·蜜亚》
**PyAST**
```
card 112811010 "人偶天使·蜜亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        add_to_hand 1 #900811010
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            add_to_hand 2 #900811010
```
**真实效果**
复仇者随从，2费 2/2。自己的其他随从进化时，增加1张#900811010（悬丝傀儡）到手牌中。入场曲 爆能强化 7：自身获得+3/+3，并增加2张#900811010（悬丝傀儡）到手牌中。
**原文描述**
自己的回合中，当自己的其他随从进化时，增加1张悬丝傀儡卡牌到手牌中。
入场曲 爆能强化 7； 获得+3/+3效果，并增加2张悬丝傀儡卡牌到手牌中。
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
复仇者随从，3费 2/2。不能被攻击。入场曲 爆能强化 6：使自身进化。
**原文描述**
无法对这个随从进行攻击。
入场曲 爆能强化 6； 使这个随从进化。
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
复仇者随从，2费 2/2。入场曲：将2张#900811090（增殖的创造物）加入牌堆中。
**原文描述**
入场曲 增加2张增殖的创造物卡牌到牌堆中。
**结论**
通过

---

### 112814010 《支配之线》
**PyAST**
```
card 112814010 "支配之线" (Spell, clan=复仇者, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 2
        spawn_copy 1 of $selected to Board
        banish $selected
        if prop:DeckCount % 2 == 0:
            add_to_hand 1 #900811010
```
**真实效果**
复仇者法术，4费。选择1个费用为2以下的敌方随从，召唤其复制到自己战场上并使其消失。如果处于共鸣状态，增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
使1个费用为2以下的敌方随从消失，并使与该随从同名的随从进入自己的战场。
如果共鸣 状态已发动，则会增加1张悬丝傀儡卡牌到手牌中。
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
复仇者随从，1费 1/1。入场曲 爆能强化 8：从自己牌堆中随机检索2张创造物牌加入手牌，并回复7点能量点；否则从自己牌堆中随机检索1张创造物牌加入手牌。
**原文描述**
入场曲 随机将1张创造物卡牌，由自己的牌堆抽取到手牌中。
爆能强化 8； 由原本的1张转变为抽取2张卡牌到手牌中，并回复自己的能量点 7点。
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
复仇者随从，4费 3/4。入场曲：增加1张#107813030（加速装置）到手牌中，并从自己牌堆中随机检索1张创造物牌加入手牌。
**原文描述**
入场曲 增加1张加速装置卡牌到手牌中。随机将1张创造物卡牌，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 112822010 《起源之核》
**PyAST**
```
card 112822010 "起源之核" (Amulet, clan=复仇者, cost=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            recover_ep 1
    on_evolve on(self:board<Follower> All):
        spawn 2 #900811040 to Deck
        spawn 2 #900811020 to Deck
        spawn 2 #900811090 to Deck
        counter pp by 2
        banish $self
```
**真实效果**
复仇者护符，3费。入场曲 爆能强化 7：回复1点进化点。自己的随从进化时，将2张#900811040（解析的创造物）、2张#900811020（古老的创造物）与2张#900811090（增殖的创造物）加入牌堆中，回复2点能量点，并消失自身。
**原文描述**
自己的回合中，当自己的随从进化时，增加2张解析的创造物、2张古老的创造物与2张增殖的创造物卡牌到牌堆中，并回复自己的能量点 2点后，使这个护符消失。
入场曲 爆能强化 7； 回复自己的进化点 1点。
**结论**
通过

---

### 112831010 《秩序之光·辛恩》
**PyAST**
```
card 112831010 "秩序之光·辛恩" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
```
**真实效果**
复仇者随从，2费 2/2。守护。
**原文描述**
守护
**结论**
通过

---

### 112831020 《无尽的人偶师》
**PyAST**
```
card 112831020 "无尽的人偶师" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，3费 2/2。入场曲：增加1张#900811010（悬丝傀儡）到手牌中。
**原文描述**
入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 112834010 《机械的解放》
**PyAST**
```
card 112834010 "机械的解放" (Spell, clan=复仇者, cost=1, rarity=3):
    on_play:
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All where has trait 创造物):
                counter pp by 1
                draw 1
```
**真实效果**
复仇者法术，1费。本回合内给予自己主战者「创造物随从进入自己战场时，回复1点能量点并抽1张牌」的能力。
**原文描述**
给予自己的主战者到回合结束为止「每当创造物卡牌进入自己的战场时，回复自己的能量点 1点，并抽取1张卡牌」效果。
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
复仇者随从，7费 4/7。突进。自身受到伤害后若生命值大于0，召唤1个#900011050（生产器械）到战场上。入场曲：增加1张#900841070（格莱亚斯的威光）与1张#900841080（格莱亚斯的咆哮）到手牌中。
**原文描述**
突进 
如果这个随从受到伤害后仍未被破坏，则会召唤1个生产器械到战场上。
入场曲 增加1张格莱亚斯的威光与1张格莱亚斯的咆哮卡牌到手牌中。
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
复仇者随从，8费 7/7。激奏 3：使自己场上的非创造物随从获得+1/+1，创造物随从获得+2/+2。不能被能力破坏。入场曲：给予自身「光环：自己主战者受到的伤害超过1时变为1」的能力。
**原文描述**
激奏 3； 给予自己的「非创造物随从」全体+1/+1效果。给予自己的创造物随从全体+2/+2效果。
---------- 
卡牌的能力无法破坏这个随从。
入场曲 给予自己的主战者「自己的主战者所受到的伤害如果为2以上，则会转变为1」效果。此能力在这个随从离场时失效。
**结论**
通过

---

### 112841030 《埃亚隆支配者·贝尔弗特》
**PyAST**
```
card 112841030 "埃亚隆支配者·贝尔弗特" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        counter X on $self = count(self:deck<Card> All where has trait 机械)
        banish self:deck<Card> All where has trait 机械
        repeat ctr:X times:
            spawn 1 #900841090 to Deck
```
**真实效果**
复仇者随从，6费 6/6。入场曲：统计自己牌堆中机械牌张数X，使自己牌堆中所有机械牌消失，并将X张#900841090（杀戮女神·提西福涅）加入牌堆中。
**原文描述**
入场曲 使自己牌堆中的机械卡全部消失。增加X张杀戮女神·提西福涅、Y张灾乱女神·阿莱克托与Z张愤怒女神·墨盖拉卡片到牌堆中。X、Y、Z的数值为随机指定，三者相加的总合计数值为「消失的机械卡张数」。
**结论**
悬置：埃亚隆支配者·贝尔弗特仅洗入杀戮女神·提西福涅，未随机分配至提西福涅/阿莱克托/墨盖拉三者

---

### 900631040 《饥欲的猫头鹰》
**PyAST**
```
card 900631040 "饥欲的猫头鹰" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
吸血鬼随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2
**结论**
通过

---

### 900631050 《豹狮魔兽》
**PyAST**
```
card 900631050 "豹狮魔兽" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
吸血鬼随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2
**结论**
通过

---

### 900011040 《修复模式》
**PyAST**
```
card 900011040 "修复模式" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```
**真实效果**
中立法术（衍生物），1费。回复自己主战者3点生命值。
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
中立机械随从（衍生物），1费 1/1。无效果。
**原文描述**
（衍生物）1费 1/1 机械随从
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
精灵法术（衍生物），0费。增加1张#900111010（妖精）到手牌中。
**原文描述**
增加1张妖精卡牌到手牌中。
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
精灵随从（衍生物），1费 1/1。无效果。
**原文描述**
（衍生物）1费 1/1 妖精随从
**结论**
通过

---

### 900211090 《魔雾管家·利路耶》
**PyAST**
```
card 900211090 "魔雾管家·利路耶" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
```
**真实效果**
皇室护卫随从（衍生物），4费 3/4。无效果。
**原文描述**
（衍生物）4费 3/4
**结论**
通过

---

### 900211100 《魔雾女仆·席娜》
**PyAST**
```
card 900211100 "魔雾女仆·席娜" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
```
**真实效果**
皇室护卫随从（衍生物），4费 3/4。无效果。
**原文描述**
（衍生物）4费 3/4
**结论**
通过

---

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
巫师土之印护符（衍生物），1费。无效果。
**原文描述**
（衍生物）1费 土之印护符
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
巫师巨像随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2 巨像随从
**结论**
通过

---

### 900311080 《真理的术式》
**PyAST**
```
card 900311080 "真理的术式" (Amulet, clan=巫师 cost=3, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        draw 1
```
**真实效果**
巫师护符（衍生物），3费。倒数 2。自己回合结束时：抽1张牌。
**原文描述**
吟唱 2 自己的回合结束时，抽取1张卡牌。
**结论**
通过

---

### 900311130 《马纳历亚执事·凯曼》
**PyAST**
```
card 900311130 "马纳历亚执事·凯曼" (Follower, clan=巫师 cost=3, atk=2, life=3, rarity=1, token):
```
**真实效果**
巫师随从（衍生物），3费 2/3。无效果。
**原文描述**
（衍生物）3费 2/3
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
巫师法术（衍生物），1费。抽1张牌。
**原文描述**
抽取1张卡牌。
**结论**
通过

---

### 900311150 《所罗门的戒指》
**PyAST**
```
card 900311150 "所罗门的戒指" (Spell, clan=巫师 cost=4, rarity=1, token):
    on_play:
        draw 2
        spellboost self:hand All by 1
```
**真实效果**
巫师法术（衍生物），4费。抽2张牌，使自己手牌全部魔力增幅+1。
**原文描述**
抽取2张卡牌。使自己手牌中的卡片全部发动1次魔力增幅。
**结论**
通过

---

### 103321010 《笑眯眯的奇术师·萨米》
**PyAST**
```
card 103321010 "笑眯眯的奇术师·萨米" (Follower, clan=巫师 cost=4, atk=3, life=4, rarity=1, token):
```
**真实效果**
巫师随从（衍生物），4费 3/4。无效果。
**原文描述**
（衍生物）4费 3/4
**结论**
通过

---

### 107324010 《马纳历亚的知识》
**PyAST**
```
card 107324010 "马纳历亚的知识" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900311050
            option 2:
                add_to_hand 1 #900311060
```
**真实效果**
巫师法术（衍生物），1费。随机增加1张#900311050（马纳历亚魔弹）或#900311060（马纳历亚防御阵）到手牌中。
**原文描述**
随机增加1张马纳历亚魔弹或马纳历亚防御阵到手牌中。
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
巫师法术（衍生物），2费。随机给予1个敌方随从3点伤害。
**原文描述**
随机给予1个敌方的随从3点伤害。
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
巫师法术（衍生物），1费。使自己主战者受到的技能伤害变为0。
**原文描述**
给予自己的主战者「受到的能力伤害转变为0」效果。
**结论**
通过

---

### 900441020 《炽炎幼龙》
**PyAST**
```
card 900441020 "炽炎幼龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
龙族随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2
**结论**
通过

---

### 900444020 《虎鲸》
**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
龙族随从（衍生物），4费 4/4。无效果。
**原文描述**
（衍生物）4费 4/4
**结论**
通过

---

### 900441090 《深渊炎龙》
**PyAST**
```
card 900441090 "深渊炎龙" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
龙族随从（衍生物），6费 6/6。无效果。
**原文描述**
（衍生物）6费 6/6
**结论**
通过

---

### 900411010 《飞龙》
**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙族随从（衍生物），5费 5/5。无效果。
**原文描述**
（衍生物）5费 5/5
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
龙族随从（衍生物），6费 5/5。疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 104424010 《闪光冲击》
**PyAST**
```
card 104424010 "闪光冲击" (Spell, clan=龙 cost=6, rarity=1, token):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        banish $selected
```
**真实效果**
龙族法术（衍生物），6费。选择1个敌方随从或护符使其消失。
**原文描述**
使1个敌方的随从或1个敌方的护符消失。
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
死灵术士随从（衍生物），1费 1/1。疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 900511160 《深渊之梦》
**PyAST**
```
card 900511160 "深渊之梦" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        draw 1
        gain_shadows 2
```
**真实效果**
死灵术士法术（衍生物），2费。抽1张牌，获得2点墓地。
**原文描述**
抽取1张卡牌。使自己的墓场+2。
**结论**
通过

---

### 900511170 《永恒的誓言》
**PyAST**
```
card 900511170 "永恒的誓言" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        restore 2 life to self:leader
```
**真实效果**
死灵术士法术（衍生物），2费。回复自己主战者2点生命值。
**原文描述**
回复自己的主战者2点生命值。
**结论**
通过

---

### 900541030 《圆滚滚1号》
**PyAST**
```
card 900541030 "圆滚滚1号" (Follower, clan=死灵术士 cost=3, atk=2, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
死灵术士随从（衍生物），3费 2/3。守护。
**原文描述**
守护
**结论**
通过

---

### 900541040 《瞬逝的幸福》
**PyAST**
```
card 900541040 "瞬逝的幸福" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
死灵术士法术（衍生物），1费。抽1张牌。
**原文描述**
抽取1张卡牌。
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼随从（衍生物），1费 1/1。无效果。
**原文描述**
（衍生物）1费 1/1
**结论**
通过

---

### 900611020 《毒蛇》
**PyAST**
```
card 900611020 "毒蛇" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼随从（衍生物），1费 1/1。无效果。
**原文描述**
（衍生物）1费 1/1
**结论**
通过

---

### 900641040 《原初之一》
**PyAST**
```
card 900641040 "原初之一" (Spell, clan=吸血鬼 cost=5, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
吸血鬼法术（衍生物），5费。选择1个敌方随从给予6点伤害。
**原文描述**
给予1个敌方的随从6点伤害。
**结论**
通过

---

### 900711020 《圣炎猛虎》
**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
主教随从（衍生物），4费 4/4。无效果。
**原文描述**
（衍生物）4费 4/4
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
复仇者随从（衍生物），1费 1/1。无效果。
**原文描述**
（衍生物）1费 1/1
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
复仇者创造物随从（衍生物），3费 3/3。无效果。
**原文描述**
（衍生物）3费 3/3 创造物随从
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
复仇者创造物随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2 创造物随从
**结论**
通过

---

### 900811090 《增殖的创造物》
**PyAST**
```
card 900811090 "增殖的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者创造物随从（衍生物），2费 2/2。无效果。
**原文描述**
（衍生物）2费 2/2 创造物随从
**结论**
通过

---

### 107813030 《加速装置》
**PyAST**
```
card 107813030 "加速装置" (Amulet, clan=复仇者 cost=1, rarity=1, token):
    countdown(3)
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_keyword rush to $trigger
```
**真实效果**
复仇者护符（衍生物），1费。倒数 3。自己回合中，创造物随从进入自己战场时，使其获得突进。
**原文描述**
吟唱 3 自己的回合中，当创造物随从进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 900841070 《格莱亚斯的威光》
**PyAST**
```
card 900841070 "格莱亚斯的威光" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        buff self:board<Follower> All +1/+1
```
**真实效果**
复仇者法术（衍生物），3费。使自己全体随从获得+1/+1。
**原文描述**
给予自己的随从全体+1/+1效果。
**结论**
通过

---

### 900841080 《格莱亚斯的咆哮》
**PyAST**
```
card 900841080 "格莱亚斯的咆哮" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
复仇者法术（衍生物），3费。给予敌方全体随从3点伤害。
**原文描述**
给予敌方的随从全体3点伤害。
**结论**
通过

---

### 900841090 《杀戮女神·提西福涅》
**PyAST**
```
card 900841090 "杀戮女神·提西福涅" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```
**真实效果**
复仇者机械随从（衍生物），6费 6/6。无效果。
**原文描述**
（衍生物）6费 6/6 机械随从
**结论**
通过

---

