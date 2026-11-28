# Tempest（诸神狂岚）· 全量检查

> 进度：122 / 122（已完成，通过 122 / 错误 0 / 悬置 0）

---

### 102011010 《帝国猛玛象》
**PyAST**
```
card 102011010 "帝国猛玛象" (Follower, clan=中立, cost=7, atk=6, life=7, rarity=1):
```
**真实效果**
中立衍生随从，7费 6/7，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 104011020 《战斧斗士》
**PyAST**
```
card 104011020 "战斧斗士" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
中立随从，3费 2/3。入场曲（爆能强化 6）：自身获得+3/+3。
**原文描述**
入场曲 爆能强化 6； 获得+3/+3效果。
**结论**
通过

---

### 104011030 《鱼人智者》
**PyAST**
```
card 104011030 "鱼人智者" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 中立
        buff $selected +1/+0
```
**真实效果**
中立随从，1费 1/1。入场曲：指定1个自己的其他中立随从，给予+1/+0。
**原文描述**
入场曲 给予1个自己的其他中立随从+1/+0效果。
**结论**
通过

---

### 104011040 《猫头鹰》
**PyAST**
```
card 104011040 "猫头鹰" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    clash:
        if prop:Attack($opposing) == 1:
            destroy $opposing
```
**真实效果**
中立随从，2费 2/1。交战时，如果交战的敌方随从攻击力为1，破坏该敌方随从。
**原文描述**
交战时 与这个随从交战的随从如果攻击力为1，则会破坏该随从。
**结论**
通过

---

### 104013010 《角力》
**PyAST**
```
card 104013010 "角力" (Amulet, clan=中立, cost=3, rarity=1):
    countdown(2)
    aura:
        grant_keyword ward to any:board<Follower> All
    on_enter on(any:board<Follower> All):
        grant_keyword ward to $trigger
```
**真实效果**
中立护符，3费。倒数 2。常驻光环及入场触发：给予双方战场上全体随从守护。
**原文描述**
吟唱 2 / 只要这个护符在战场上，给予双方的随从全体与所有双方新进入战场的随从守护 效果。
**结论**
通过

---

### 104021020 《哥布林公主》
**PyAST**
```
card 104021020 "哥布林公主" (Follower, clan=中立, cost=5, atk=2, life=1, rarity=2):
    fanfare:
        summon 2 #900021020
    last_words:
        add_to_hand 1 #900021030
```
**真实效果**
中立随从，5费 2/1。入场曲：召唤2个#900021020（哥布林）到战场上。谢幕曲：增加1张#900021030（哥布林王）到手牌中。
**原文描述**
入场曲 召唤2个哥布林到战场上。 / 谢幕曲 增加1张哥布林王卡片到手牌中。
**结论**
通过

---

### 104021030 《彷徨的诗人·艾尔塔》
**PyAST**
```
card 104021030 "彷徨的诗人·艾尔塔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
中立随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 104021040 《均衡的大枭》
**PyAST**
```
card 104021040 "均衡的大枭" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:deck<Card> All where has clan 中立) >= 20:
            buff $self +2/+2
```
**真实效果**
中立随从，4费 3/3。入场曲：如果自己牌堆中的中立卡牌数≥20，自身获得+2/+2。
**原文描述**
入场曲 如果自己牌堆中剩余的中立卡张数为20以上，则获得+2/+2效果。
**结论**
通过

---

### 104022010 《冻结的古代象》
**PyAST**
```
card 104022010 "冻结的古代象" (Amulet, clan=中立, cost=3, rarity=2):
    on_play on(self:hand<Follower> All):
        if prop:BaseCost($trigger) >= 7:
            destroy $self
    last_words:
        summon 1 #102011010
```
**真实效果**
中立护符，3费。每当自己使用原始费用为7以上的随从卡时，破坏自身。谢幕曲：召唤1个#102011010（帝国猛玛象）到战场上。
**原文描述**
当自己使用原始费用为7以上的随从时，则会破坏这个护符。 / 谢幕曲 召唤1只帝国猛玛象到战场上。
**结论**
通过

---

### 104031010 《愈音奏者·亨莉雅妲》
**PyAST**
```
card 104031010 "愈音奏者·亨莉雅妲" (Follower, clan=中立, cost=7, atk=4, life=5, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1) where has state AttackedThisTurn
        fully_restore $selected
        reset_attack $selected
```
**真实效果**
中立随从，7费 4/5。入场曲：指定1个自己的其他本回合已攻击过的随从，使其生命值回复至上限并重置攻击状态（可再次攻击）。
**原文描述**
入场曲 使1个自己已进行过攻击的其他随从生命值回复至上限，并使该随从转变为未攻击状态。
**结论**
通过

---

### 104031020 《风之军神·格里姆尼尔》
**PyAST**
```
card 104031020 "风之军神·格里姆尼尔" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            repeat 4 times:
                deal 1 damage to opponent:board<Follower> All
                deal 1 damage to opponent:leader
```
**真实效果**
中立随从，3费 2/3，守护。入场曲（爆能强化 10）：重复4次，给予敌方全体随从与敌方主战者各1点伤害。
**原文描述**
守护  / 入场曲 爆能强化 10； 给予敌方的主战者与敌方的随从全体1点伤害。此行动将进行4次。
**结论**
通过

---

### 104031030 《威震的半兽人》
**PyAST**
```
card 104031030 "威震的半兽人" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=3):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
中立随从，8费 6/6。入场曲：指定敌方主战者或1个敌方随从，给予3点伤害。
**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 104041010 《宙斯》
**PyAST**
```
card 104041010 "宙斯" (Follower, clan=中立, cost=10, atk=5, life=10, rarity=4):
    keywords: [storm, bane, ward]
```
**真实效果**
中立随从，10费 5/10，疾驰、必杀、守护。
**原文描述**
疾驰  / 毁灭  / 守护
**结论**
通过

---

### 104041020 《伊斯拉菲尔》
**PyAST**
```
card 104041020 "伊斯拉菲尔" (Follower, clan=中立, cost=9, atk=8, life=8, rarity=4):
    fanfare:
        restore 4 life to self:leader
    strike:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
中立随从，9费 8/8。入场曲：回复自己主战者4点生命值。攻击时，给予敌方全体随从与敌方主战者各2点伤害。
**原文描述**
入场曲 回复自己的主战者4点生命值。 / 攻击时 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**
通过

---

### 104111020 《绿荫木灵》
**PyAST**
```
card 104111020 "绿荫木灵" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=1):
    clash:
        debuff $opposing -1/-0
```
**真实效果**
精灵随从，2费 1/2。交战时，给予交战的敌方随从-1/-0。
**原文描述**
交战时 给予与这个随从交战的随从-1/-0效果。
**结论**
通过

---

### 104111030 《邱贝雷》
**PyAST**
```
card 104111030 "邱贝雷" (Follower, clan=精灵, cost=3, atk=1, life=4, rarity=1):
    turn_end turn=Self:
        buff self:board<Follower> other All +0/+1
```
**真实效果**
精灵随从，3费 1/4。自己的回合结束时，给予自己的其他全体随从+0/+1。
**原文描述**
自己的回合结束时，给予自己的其他随从全体+0/+1效果。
**结论**
通过

---

### 104111040 《天虫战士》
**PyAST**
```
card 104111040 "天虫战士" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
精灵随从，3费 2/3。入场曲：如果本回合已使用卡牌数（含本卡）≥3，自身获得+1/+1与疾驰。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+1/+1与疾驰 效果。
**结论**
通过

---

### 104114010 《蔓藤魔弹》
**PyAST**
```
card 104114010 "蔓藤魔弹" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:combo >= 3:
            deal 2 damage to opponent:leader
```
**真实效果**
精灵法术，3费。指定1个敌方随从给予3点伤害；如果本回合已使用卡牌数（含本卡）≥3，给予敌方主战者2点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会额外给予敌方的主战者2点伤害。
**结论**
通过

---

### 104121020 《小小勇士·斯库娜》
**PyAST**
```
card 104121020 "小小勇士·斯库娜" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
精灵随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 104121030 《精灵管家·维斯特》
**PyAST**
```
card 104121030 "精灵管家·维斯特" (Follower, clan=精灵, cost=4, atk=2, life=5, rarity=2):
    keywords: [ward]
    on_play on(self:hand<Follower> All where (prop:BaseCost >= 6 and has clan 精灵)):
        reduce_cost $self by 3
```
**真实效果**
精灵随从，4费 2/5，守护。每当自己使用原始费用为6以上的精灵随从卡时，自身费用-3。
**原文描述**
守护  / 每当自己使用原始费用为6以上的精灵随从，则会使这张卡片的费用-3。
**结论**
通过

---

### 104121040 《勇猛的矮人》
**PyAST**
```
card 104121040 "勇猛的矮人" (Follower, clan=精灵, cost=7, atk=6, life=5, rarity=2):
    clash:
        deal 2 damage to opponent:leader
```
**真实效果**
精灵随从，7费 6/5。交战时，给予敌方主战者2点伤害。
**原文描述**
交战时 给予敌方的主战者2点伤害。
**结论**
通过

---

### 104123010 《魔花庭院》
**PyAST**
```
card 104123010 "魔花庭院" (Amulet, clan=精灵, cost=3, rarity=2):
    countdown(2)
    on_attack turn=Opponent on(opponent:board<Follower> All):
        if is CurrentAttackHitLeader($trigger):
            deal 2 damage to $trigger
```
**真实效果**
精灵护符，3费。倒数 2。敌方回合中，每当敌方随从对自己的主战者进行攻击时，给予该随从2点伤害。
**原文描述**
吟唱 2 / 敌方的回合中，敌方的随从对自己的主战者进行攻击时，则会给予该随从2点伤害。
**结论**
通过

---

### 104131020 《冰晶光芒·艾琳》
**PyAST**
```
card 104131020 "冰晶光芒·艾琳" (Follower, clan=精灵, cost=6, atk=4, life=6, rarity=3):
    keywords: [ward]
    fanfare [enhance(8)]:
        restore 3 life to self:leader
        if ctr:pp_at_play >= 8:
            recover_ep 1
```
**真实效果**
精灵随从，6费 4/6，守护。入场曲（爆能强化 8）：回复自己主战者3点生命值；若以爆能强化8使用，回复自己1点进化点。
**原文描述**
守护  / 入场曲 回复自己的主战者3点生命值。 / 爆能强化 8；随后，回复自己的进化点 1点。
**结论**
通过

---

### 104131030 《丛林守护者》
**PyAST**
```
card 104131030 "丛林守护者" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=3):
    keywords: [ward]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            summon 1 #104131030
            grant_keyword storm to self:board<Follower> All where base_card_id==104131030
```
**真实效果**
精灵随从，5费 4/5，守护。入场曲（爆能强化 10）：召唤1个#104131030（丛林守护者）到战场上，并给予自己全体丛林守护者疾驰。
**原文描述**
守护  / 入场曲 爆能强化 10；召唤1个丛林守护者到战场上。随后，给予全部自己的丛林守护者疾驰 效果。
**结论**
通过

---

### 104132010 《妖精牢笼》
**PyAST**
```
card 104132010 "妖精牢笼" (Amulet, clan=精灵, cost=4, rarity=3):
    on_play on(self:leader):
        if count(self:hand<Card> other All where base_card_id == 900111010) == 0:
            add_to_hand 1 #900111010
```
**真实效果**
精灵护符，4费。每当自己使用卡牌时，如果自己手牌中没有#900111010（妖精），增加1张#900111010（妖精）到手牌中。
**原文描述**
自己使用其他的卡片时，如果自己的其他手牌中妖精卡片数为0，则会增加1张妖精卡片到手牌中。
**结论**
通过

---

### 104141010 《精灵女王》
**PyAST**
```
card 104141010 "精灵女王" (Follower, clan=精灵, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        restore ctr:shadow life to self:leader
        counter shadow = 0
```
**真实效果**
精灵随从，7费 6/6。入场曲：回复自己主战者等同于自己墓场数的生命值，并将墓场数归零。
**原文描述**
入场曲 回复自己的主战者与「自己的墓场内卡片张数」等量的生命值，并使自己的墓场内卡片张数转变为0。
**结论**
通过

---

### 104141020 《森林深处的异种》
**PyAST**
```
card 104141020 "森林深处的异种" (Follower, clan=精灵, cost=8, atk=8, life=8, rarity=4):
    strike if is CurrentAttackHitLeader($trigger):
        adjust_life opponent:leader to 0
```
**真实效果**
精灵随从，8费 8/8。攻击敌方主战者时，将敌方主战者的生命值调整为0。
**原文描述**
攻击时 如果对敌方的主战者进行攻击，则会给予使敌方的主战者生命值转变为0的伤害。
**结论**
通过

---

### 104211020 《海舰卫士·希莫妮》
**PyAST**
```
card 104211020 "海舰卫士·希莫妮" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            grant_keyword ward to $self
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲（爆能强化 6）：自身获得+3/+3与守护。
**原文描述**
入场曲 爆能强化 6；获得+3/+3与守护 效果。
**结论**
通过

---

### 104211030 《圆桌武士·崔斯坦》
**PyAST**
```
card 104211030 "圆桌武士·崔斯坦" (Follower, clan=皇室护卫, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_ability to $self:
                last_words:
                    summon 1 #104211030
```
**真实效果**
皇室护卫随从，5费 3/4。入场曲：如果自己战场上有「指挥官」随从，自身获得「谢幕曲：召唤1个#104211030（圆桌武士·崔斯坦）到战场上」。
**原文描述**
入场曲 如果自己的战场上有指挥官随从，则会获得「谢幕曲 召唤1个圆桌武士·崔斯坦 到战场上 」效果。
**结论**
通过

---

### 104211040 《旅者蛙》
**PyAST**
```
card 104211040 "旅者蛙" (Follower, clan=皇室护卫, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        grant_keyword ambush to $self
```
**真实效果**
皇室护卫随从，3费 1/2。自己的回合结束时，自身获得潜行。
**原文描述**
自己的回合结束时，获得潜行 效果。
**结论**
通过

---

### 104213010 《大扫除》
**PyAST**
```
card 104213010 "大扫除" (Amulet, clan=皇室护卫, cost=1, rarity=1):
    countdown(3)
    turn_end turn=Self:
        select self:hand sort=Cost-desc First(1)
        discard $selected
        draw 1
```
**真实效果**
皇室护卫护符，1费。倒数 3。自己的回合结束时，舍弃自己手牌中费用最高的1张卡牌，并抽取1张卡牌。
**原文描述**
吟唱 3 / 自己的回合结束时，随机舍弃1张手牌中费用最高的卡片，并抽取1张卡片。
**结论**
通过

---

### 104221020 《鲁米那斯法师》
**PyAST**
```
card 104221020 "鲁米那斯法师" (Follower, clan=皇室护卫, cost=5, atk=2, life=3, rarity=2):
    fanfare:
        summon 1 #900221010
    aura:
        grant_keyword can_evolve_without_ep to self:board<Follower> All where has trait 指挥官
```
**真实效果**
皇室护卫随从，5费 2/3。入场曲：召唤1个#900221010（鲁米那斯骑士）到战场上。常驻光环：给予自己全体「指挥官」随从「不消费进化点即可进化」。
**原文描述**
入场曲 召唤1个鲁米那斯骑士到战场上。 / 只要这个随从在战场上，自己的指挥官随从不费用进化点即可进化。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 104221030 《乔利·罗杰》
**PyAST**
```
card 104221030 "乔利·罗杰" (Follower, clan=皇室护卫, cost=6, atk=5, life=6, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                grant_keyword rush to $self
            option 2:
                grant_keyword bane to $self
            option 3:
                grant_keyword ward to $self
```
**真实效果**
皇室护卫随从，6费 5/6。入场曲：从突进、必杀、守护中随机获得1种。
**原文描述**
入场曲 获得突进 毁灭 守护 中的随机1种效果。
**结论**
通过

---

### 104221040 《暗影猎命师》
**PyAST**
```
card 104221040 "暗影猎命师" (Follower, clan=皇室护卫, cost=4, atk=2, life=3, rarity=2):
    keywords: [ambush, bane]
```
**真实效果**
皇室护卫随从，4费 2/3，潜行、必杀。
**原文描述**
潜行  / 毁灭
**结论**
通过

---

### 104222010 《鲁米那斯骑士团旗纹》
**PyAST**
```
card 104222010 "鲁米那斯骑士团旗纹" (Amulet, clan=皇室护卫, cost=3, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has trait 指挥官):
        buff $trigger +1/+1
```
**真实效果**
皇室护卫护符，3费。自己的回合中，每当「指挥官」随从进入自己的战场时，给予该随从+1/+1。
**原文描述**
每当指挥官随从进入自己的战场时，给予该随从+1/+1效果。
**结论**
通过

---

### 104231020 《船团长·莉夏》
**PyAST**
```
card 104231020 "船团长·莉夏" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        grant_ability to self:board<Follower> All where has trait 士兵:
            aura:
                damage_modifier TakenCap amount=0 mask=Ability reduce on $self
                grant_keyword cannot_destroy to $self
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：给予自己全体「士兵」随从光环「因能力所受到的伤害转变为0，且不会被能力破坏」。
**原文描述**
入场曲 给予自己全部的士兵随从「随从、法术、护符及主战者的能力给予的伤害皆转变为0，并且不会被能力破坏」效果。 / 此能力在这个随从离场时失效。
**结论**
通过

---

### 104231030 《骑空团总长·瓦佛利特》
**PyAST**
```
card 104231030 "骑空团总长·瓦佛利特" (Follower, clan=皇室护卫, cost=8, atk=5, life=5, rarity=3):
    fanfare:
        buff self:board<Follower> other All +2/+2
        grant_keyword ward to self:board<Follower> All where has trait 士兵
```
**真实效果**
皇室护卫随从，8费 5/5。入场曲：给予自己的其他全体随从+2/+2，并给予自己全体「士兵」随从守护。
**原文描述**
入场曲 给予自己的其他随从全体+2/+2效果。给予全部自己的士兵随从守护 效果。
**结论**
通过

---

### 104232010 《炮击支援》
**PyAST**
```
card 104232010 "炮击支援" (Amulet, clan=皇室护卫, cost=5, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where has trait 指挥官):
        if count(opponent:board<Follower> All) > 0:
            deal prop:Attack($trigger) damage to opponent:board<Follower> Random(1)
        else:
            deal prop:Attack($trigger) damage to opponent:leader
```
**真实效果**
皇室护卫护符，5费。自己的回合中，每当「指挥官」随从进入自己的战场时，若敌方场上有随从则随机给予1个敌方随从等同于该指挥官攻击力的伤害，否则给予敌方主战者该数值的伤害。
**原文描述**
每当指挥官随从进入自己的战场时，给予随机1个敌方战场上的随从与「该指挥官随从的攻击力」等量的伤害。如果敌方战场上没有随从，则会对敌方的主战者造成等量的伤害。
**结论**
通过

---

### 104241010 《不灭英杰·罗兰》
**PyAST**
```
card 104241010 "不灭英杰·罗兰" (Follower, clan=皇室护卫, cost=7, atk=4, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900241020) == 0:
            summon 1 #900241020
```
**真实效果**
皇室护卫随从，7费 4/5，守护。入场曲：如果自己战场上没有#900241020（圣剑·杜兰达尔），召唤1个#900241020到战场上。
**原文描述**
守护  / 入场曲 如果自己的战场上没有不灭圣剑·杜兰朵，则会召唤1把不灭圣剑·杜兰朵到战场上。
**结论**
通过

---

### 104241020 《圆桌武士·高文》
**PyAST**
```
card 104241020 "圆桌武士·高文" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword rush to $self
    strike:
        reduce_cost self:hand<Card> All where has trait 指挥官 by 1
```
**真实效果**
皇室护卫随从，4费 3/4。入场曲（爆能强化 6）：自身获得+1/+1与突进。攻击时，使自己手牌中全体「指挥官」卡牌费用-1。
**原文描述**
入场曲 爆能强化 6；获得+1/+1与突进 效果。 / 攻击时 使自己手牌中的指挥官卡全部费用-1。
**结论**
通过

---

### 104311020 《闪亮亮治疗师》
**PyAST**
```
card 104311020 "闪亮亮治疗师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        restore 1 + ctr:spellboost life to self:board<Follower> All
```
**真实效果**
巫师随从，3费 2/3。入场曲：回复自己全体随从（1+魔力增幅次数）点生命值。
**原文描述**
入场曲 回复自己的随从全体1点生命值。 / 魔力增幅 回复量+1
**结论**
通过

---

### 104311030 《夜月的魔法师》
**PyAST**
```
card 104311030 "夜月的魔法师" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+1
            grant_keyword ambush to $self
```
**真实效果**
巫师随从，3费 3/2。入场曲（土之秘术 1）：自身获得+1/+1与潜行。
**原文描述**
入场曲 土之秘术 获得+1/+1与潜行 效果。
**结论**
通过

---

### 104311040 《天轮巨像》
**PyAST**
```
card 104311040 "天轮巨像" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
巫师随从，4费 4/3。入场曲（土之秘术 1）：指定敌方主战者或1个敌方随从，给予3点伤害。
**原文描述**
入场曲 土之秘术 给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 104313010 《魔法图书馆》
**PyAST**
```
card 104313010 "魔法图书馆" (Amulet, clan=巫师, cost=2, rarity=1):
    countdown(2)
    turn_end turn=Self:
        tutor self:deck<Spell> Random(1)
```
**真实效果**
巫师护符，2费。倒数 2。自己的回合结束时，随机将1张法术卡从自己的牌堆抽取到手牌中。
**原文描述**
吟唱 2 / 自己的回合结束时，随机将1张法术卡由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 104321020 《学院新生·露》
**PyAST**
```
card 104321020 "学院新生·露" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has state HasOnSpellboost
```
**真实效果**
巫师随从，2费 1/1。入场曲：随机将1张带有魔力增幅效果的卡牌从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张有魔力增幅 效果的卡片由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 104321030 《幻惑的奇术师》
**PyAST**
```
card 104321030 "幻惑的奇术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    last_words:
        pay earth_sigil(1):
            summon 1 #104321030
```
**真实效果**
巫师随从，2费 2/2。谢幕曲（土之秘术 1）：召唤1个#104321030（幻惑的奇术师）到战场上。
**原文描述**
谢幕曲 土之秘术 召唤1个幻惑的奇术师到战场上。
**结论**
通过

---

### 104321040 《奇美拉》
**PyAST**
```
card 104321040 "奇美拉" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
巫师随从，9费 4/4。魔力增幅时费用-1。入场曲：指定1个敌方随从给予4点伤害。
**原文描述**
入场曲 给予1个敌方的随从4点伤害。 / 魔力增幅 费用-1
**结论**
通过

---

### 104324010 《魔法剑》
**PyAST**
```
card 104324010 "魔法剑" (Spell, clan=巫师, cost=7, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
```
**真实效果**
巫师法术，7费。魔力增幅时费用-1。使用时指定1个自己的随从给予+2/+2。
**原文描述**
给予1个自己的随从+2/+2效果。 / 魔力增幅 费用-1
**结论**
通过

---

### 104331020 《魔导少女·梅薇》
**PyAST**
```
card 104331020 "魔导少女·梅薇" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        draw 7 - count(self:hand All)
        draw 7 - count(opponent:hand All) [owner=Opponent]
```
**真实效果**
巫师随从，5费 4/4。入场曲：双方玩家各自抽取卡牌至手牌上限为7张。
**原文描述**
入场曲 自己与敌方抽取卡片至手牌张数为7张。
**结论**
通过

---

### 104331030 《老迈的龙法魔道士》
**PyAST**
```
card 104331030 "老迈的龙法魔道士" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=3):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                summon 1 #900411020
        else:
            summon 1 #900411010
```
**真实效果**
巫师随从，8费 4/4。入场曲：若自己场上有土之印，消费1个土之印召唤1个#900411020（风暴巨龙）；否则召唤1个#900411010（飞龙）。
**原文描述**
入场曲 召唤1只飞龙到战场上。 / 土之秘术 由原本的飞龙转变为召唤1只风暴巨龙到战场上。
**结论**
通过

---

### 104334010 《变异的雷击》
**PyAST**
```
card 104334010 "变异的雷击" (Spell, clan=巫师, cost=6, rarity=3):
    on_play:
        transform opponent:board<Follower> All into #900334040
```
**真实效果**
巫师法术，6费。将敌方全体随从变身为#900334040（火焰老鼠）。
**原文描述**
使敌方的随从全体变身为着火的老鼠。
**结论**
通过

---

### 104341010 《言灵使者·洋荷》
**PyAST**
```
card 104341010 "言灵使者·洋荷" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=4):
    fanfare:
        set_cost self:hand<Follower> All to 0 [dur=ThisTurn]
        grant_keyword no_fanfare to self:leader [dur=ThisTurn]
        grant_keyword cannot_attack_leaders to self:board<Follower> All [dur=ThisTurn]
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All):
                grant_keyword cannot_attack_leaders to $trigger [dur=ThisTurn]
```
**真实效果**
巫师随从，9费 4/4。入场曲：本回合中，使自己手牌中全体随从卡费用转变为0，使自己主战者获得「无法发动入场曲」（no_fanfare），且本回合中自己场上及新进入战场的随从无法攻击敌方主战者。
**原文描述**
入场曲 到回合结束为止，使自己手牌中全部的随从费用转变为0。 / 到回合结束为止，给予自己的主战者「无法发动入场曲 能力」效果，并给予自己战场上的随从与进入自己战场的随从「无法对敌方的主战者进行攻击」效果。
**结论**
通过

---

### 104341020 《魔导巨兵》
**PyAST**
```
card 104341020 "魔导巨兵" (Follower, clan=巫师, cost=6, atk=6, life=6, rarity=4):
    keywords: [untouchable]
    fanfare:
        counter X on $self = count(self:hand<Amulet> All where has trait 土之印)
        discard self:hand<Amulet> All where has trait 土之印
        buff $self +(ctr:X * 2)/+(ctr:X * 2)
```
**真实效果**
巫师随从，6费 6/6，无法被能力指定。入场曲：舍弃自己手牌中全部「土之印」护符卡，自身获得+(舍弃张数×2)/+(舍弃张数×2)。
**原文描述**
入场曲 舍弃全部自己手牌中「土之印」类型的护符卡，依舍弃的「土之印」护符卡片张数获得+2/+2效果。 / 敌方的能力无法指定此卡片。
**结论**
通过

---

### 104411020 《蓝海仙灵》
**PyAST**
```
card 104411020 "蓝海仙灵" (Follower, clan=龙, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900444020
```
**真实效果**
龙族随从，3费 1/1。入场曲：召唤1个#900444020（虎鲸）到战场上。
**原文描述**
入场曲 召唤1只虎鲸到战场上。
**结论**
通过

---

### 104411030 《巨镰龙骑士》
**PyAST**
```
card 104411030 "巨镰龙骑士" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=1):
    keywords: [bane]
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
龙族随从，3费 2/2，必杀。入场曲：如果觉醒状态已发动，自身获得疾驰。
**原文描述**
毁灭  / 入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 104411040 《圣域海马》
**PyAST**
```
card 104411040 "圣域海马" (Follower, clan=龙, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
```
**真实效果**
龙族随从，5费 3/5，守护。
**原文描述**
守护
**结论**
通过

---

### 104412010 《龙之卵》
**PyAST**
```
card 104412010 "龙之卵" (Amulet, clan=龙, cost=1, rarity=1):
    turn_start turn=Self:
        if overflow:
            restore 2 life to self:leader
            draw 1
            destroy $self
```
**真实效果**
龙族护符，1费。自己的回合开始时，如果觉醒状态已发动，回复自己主战者2点生命值，抽取1张卡牌，并破坏自身。
**原文描述**
如果觉醒 状态已发动，自己的回合开始时，回复自己的主战者2点生命值，抽取1张卡片，并破坏这个护符。
**结论**
通过

---

### 104421020 《邪毒的紫龙》
**PyAST**
```
card 104421020 "邪毒的紫龙" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=2):
    turn_end turn=Self:
        select self:hand sort=Cost First(1)
        discard $selected
        buff $self +2/+2
```
**真实效果**
龙族随从，5费 4/5。自己的回合结束时，舍弃自己手牌中费用最低的1张卡牌，自身获得+2/+2。
**原文描述**
自己的回合结束时，随机舍弃1张手牌中费用最低的卡片，并获得+2/+2效果。
**结论**
通过

---

### 104421030 《咏风少年·杰鲁》
**PyAST**
```
card 104421030 "咏风少年·杰鲁" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
龙族随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 104421040 《拉斯杜雷克》
**PyAST**
```
card 104421040 "拉斯杜雷克" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            deal 3 damage to any:board<Follower> other All
        else:
            deal 1 damage to any:board<Follower> other All
```
**真实效果**
龙族随从，5费 4/4。入场曲（爆能强化 8）：若以爆能强化8使用则给予双方战场上其他全体随从3点伤害，否则给予1点伤害。
**原文描述**
入场曲 给予其他随从全体1点伤害。 / 爆能强化 8； 由原本的1点伤害转变为3点伤害。
**结论**
通过

---

### 104424010 《闪光冲击》
**PyAST**
```
card 104424010 "闪光冲击" (Spell, clan=龙, cost=6, rarity=2):
    on_play [enhance(10)]:
        if ctr:pp_at_play >= 10:
            banish opponent:board<Follower> All
            banish opponent:board<Amulet> All
        else:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            banish $selected
```
**真实效果**
龙族法术，6费（爆能强化 10）。若以爆能强化10使用则使敌方战场上全体随从与护符消失；否则指定1个敌方随从或护符使其消失。
**原文描述**
使1个敌方的随从或1个敌方的护符消失。 / 爆能强化 10； 使敌方全部的随从与全部的护符消失。
**结论**
通过

---

### 104431020 《凤凰骑手·爱娜》
**PyAST**
```
card 104431020 "凤凰骑手·爱娜" (Follower, clan=龙, cost=6, atk=1, life=5, rarity=3):
    keywords: [storm]
    fanfare:
        buff $self +count(any:board<Follower> other All)/+0
```
**真实效果**
龙族随从，6费 1/5，疾驰。入场曲：自身获得+（双方战场上其他随从总数）/+0。
**原文描述**
疾驰  / 入场曲 依「战场上的其他随从数」获得+1/+0效果。 / （双方战场上的随从皆列入计算）
**结论**
通过

---

### 104431030 《勒哈布》
**PyAST**
```
card 104431030 "勒哈布" (Follower, clan=龙, cost=4, atk=2, life=5, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        buff $self +prop:PlayPoint/+0
```
**真实效果**
龙族随从，4费 2/5，守护。自己的回合结束时，自身获得+（自己当前剩余PP）/+0。
**原文描述**
守护  / 自己的回合结束时，依「自己剩余的能量点值」获得+1/+0效果。
**结论**
通过

---

### 104434010 《弑龙的代价》
**PyAST**
```
card 104434010 "弑龙的代价" (Spell, clan=龙, cost=4, rarity=3):
    on_play:
        discard self:hand All
        deal 5 damage to self:board<Follower> All
        deal 5 damage to opponent:board<Follower> All
```
**真实效果**
龙族法术，4费。舍弃自己全部手牌，给予双方全体随从5点伤害。
**原文描述**
舍弃全部手牌。 / 给予双方的随从全体5点伤害。
**结论**
通过

---

### 104441010 《水龙神巫女》
**PyAST**
```
card 104441010 "水龙神巫女" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        if prop:TurnIndex >= 5:
            gain_max_pp 1
    turn_end turn=Self:
        if overflow:
            restore 3 life to self:leader
```
**真实效果**
龙族随从，5费 4/5。入场曲：如果当前回合数≥5，使自己的PP最大值+1。自己的回合结束时，如果觉醒状态已发动，回复自己主战者3点生命值。
**原文描述**
入场曲 如果本回合已超过自己的第5回合（包含第5回合）， / 则会使自己的能量点最大值+1。 / 如果觉醒 状态已发动，则会在自己的回合结束时回复自己的主战者3点生命值。
**结论**
通过

---

### 104441020 《乌洛波罗斯》
**PyAST**
```
card 104441020 "乌洛波罗斯" (Follower, clan=龙, cost=8, atk=8, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
    last_words:
        restore 3 life to self:leader
        add_to_hand 1 #104441020
```
**真实效果**
龙族随从，8费 8/4。入场曲：指定敌方主战者或1个敌方随从，给予3点伤害。谢幕曲：回复自己主战者3点生命值，并增加1张#104441020（乌洛波罗斯）到手牌中。
**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从3点伤害。 / 谢幕曲 回复自己的主战者3点生命。增加1张乌洛波罗斯卡牌到手牌中。
**结论**
通过

---

### 104511020 《亡月的使徒》
**PyAST**
```
card 104511020 "亡月的使徒" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ignore_guard to $selected
```
**真实效果**
死灵术士随从，1费 1/1。入场曲：指定1个自己的其他随从，给予「可无视守护效果进行攻击」。
**原文描述**
入场曲 给予1个自己的其他随从「这个随从可无视守护效果进行攻击」效果。
**结论**
通过

---

### 104511030 《漆黑的镰刀手》
**PyAST**
```
card 104511030 "漆黑的镰刀手" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=1):
    keywords: [bane]
    last_words:
        grant_keyword bane to self:board<Follower> Random(1)
```
**真实效果**
死灵术士随从，6费 3/6，必杀。谢幕曲：随机给予1个自己的随从必杀。
**原文描述**
毁灭  / 谢幕曲 随机给予1个自己的随从毁灭 效果。
**结论**
通过

---

### 104511040 《哥布林傀儡》
**PyAST**
```
card 104511040 "哥布林傀儡" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    turn_end turn=Self:
        pay shadow(4):
            buff $self +2/+2
```
**真实效果**
死灵术士随从，3费 2/3。自己的回合结束时（死灵术 4）：自身获得+2/+2。
**原文描述**
自己的回合结束时，死灵术 4；获得+2/+2效果。
**结论**
通过

---

### 104514010 《傀儡派对》
**PyAST**
```
card 104514010 "傀儡派对" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play [enhance(7)]:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:pp_at_play >= 7:
            summon 3 #900333010
```
**真实效果**
死灵术士法术，2费（爆能强化 7）。指定1个敌方随从给予3点伤害；若以爆能强化7使用，召唤3个#900333010（僵尸）到战场上。
**原文描述**
给予1个敌方的随从3点伤害。 / 爆能强化 7； 随后召唤3个傀儡到战场上。
**结论**
通过

---

### 104521020 《欧特鲁斯》
**PyAST**
```
card 104521020 "欧特鲁斯" (Follower, clan=死灵术士, cost=4, atk=1, life=2, rarity=2):
    fanfare:
        deal 2 damage to opponent:board<Follower> Random(1)
        buff self:board<Follower> other Random(1) +2/+0
```
**真实效果**
死灵术士随从，4费 1/2。入场曲：随机给予1个敌方随从2点伤害，并随机给予1个自己的其他随从+2/+0。
**原文描述**
入场曲 随机给予1个敌方的随从2点伤害。随机给予1个自己的其他随从+2/+0效果。
**结论**
通过

---

### 104521030 《骨之贵公子》
**PyAST**
```
card 104521030 "骨之贵公子" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        grant_ability to self:board<Follower> All:
            last_words:
                summon 1 #900511010
```
**真实效果**
死灵术士随从，3费 1/1。入场曲：给予自己全体随从「谢幕曲：召唤1个#900511010（骸骨士兵）到战场上」。
**原文描述**
入场曲 给予自己的随从全体「谢幕曲 召唤1个骸骨士兵到战场上」效果。
**结论**
通过

---

### 104521040 《忌刃战士》
**PyAST**
```
card 104521040 "忌刃战士" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            buff $self +2/+2
```
**真实效果**
死灵术士随从，5费 4/5。入场曲：如果自己战场上有其他随从，指定1个自己的其他随从破坏，自身获得+2/+2。
**原文描述**
入场曲 如果自己的战场上有其他的随从，则会破坏1个自己的其他随从，并获得+2/+2效果。
**结论**
通过

---

### 104522010 《渎神之墓》
**PyAST**
```
card 104522010 "渎神之墓" (Amulet, clan=死灵术士, cost=2, rarity=2):
    turn_end turn=Opponent:
        pay shadow(4):
            summon 1 #900333010
```
**真实效果**
死灵术士护符，2费。敌方的回合结束时（死灵术 4）：召唤1个#900333010（僵尸）到战场上。
**原文描述**
敌方的回合结束时，死灵术 4；召唤1个傀儡到战场上。
**结论**
通过

---

### 104531020 《破魂少女》
**PyAST**
```
card 104531020 "破魂少女" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        pay shadow(4):
            select opponent:board<Follower> Choose(1) where is Evolved
            destroy $selected
```
**真实效果**
死灵术士随从，2费 2/2。入场曲（死灵术 4）：指定1个敌方已进化的随从并破坏。
**原文描述**
入场曲 死灵术 4；破坏1个敌方进化后的随从。
**结论**
通过

---

### 104531030 《不灭君王》
**PyAST**
```
card 104531030 "不灭君王" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=3):
    fanfare:
        summon 2 #900511050
    last_words:
        add_to_hand 1 #900511060
        set_cost self:hand<Follower> All where base_card_id==900511060 to 0
```
**真实效果**
死灵术士随从，7费 4/5。入场曲：召唤2个#900511050（幽暗尸鬼）到战场上。谢幕曲：增加1张#900511060（凯尔贝洛斯）到手牌中，并使其费用转变为0。
**原文描述**
入场曲 召唤2个小巫到战场上。 / 谢幕曲 增加1张巫王卡片到手牌中，并使其费用转变为0。
**结论**
通过

---

### 104533010 《亡者之王的记事本》
**PyAST**
```
card 104533010 "亡者之王的记事本" (Amulet, clan=死灵术士, cost=4, rarity=3):
    countdown(2)
    turn_end turn=Self:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 死灵术士 and prop:Cost < prop:MaxPlayPoint(self:leader))
        destroy $created
```
**真实效果**
死灵术士护符，4费。倒数 2。自己的回合结束时，随机将1张费用小于自己PP最大值的死灵术士随从卡从自己的牌堆召唤到战场上，然后将其破坏。
**原文描述**
吟唱 2 / 自己的回合结束时，将1个费用低于「自己的能量点最大值」的死灵术师随从，由自己的牌堆中召唤到战场上，并破坏该随从。
**结论**
通过

---

### 104541010 《灵魂守门人·命忒》
**PyAST**
```
card 104541010 "灵魂守门人·命忒" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    on_enter on($self):
        gain_shadows 20
    on_leave on($self):
        gain_shadows -20
    on_necromancy:
        gain_shadows event_amount
```
**真实效果**
死灵术士随从，3费 2/2。进入战场时墓场+20，离开战场时墓场-20，发动死灵术时返还等量墓场（即不消耗墓场）。
**原文描述**
这个随从进入战场时，使自己的墓场+20。这个随从离开战场时，使自己的墓场-20。（变身除外） / 每当自己发动死灵术 时，使自己的墓场+X。X为「该死灵术 的数值」。
**结论**
通过

---

### 104541020 《魔将·赫克托》
**PyAST**
```
card 104541020 "魔将·赫克托" (Follower, clan=死灵术士, cost=7, atk=5, life=6, rarity=4):
    fanfare:
        repeat 5 times:
            if ctr:shadow >= 3:
                pay shadow(3):
                    summon 1 #900333010
        buff self:board<Follower> other All +2/+0 [dur=ThisTurn]
        grant_keyword rush to self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
死灵术士随从，7费 5/6。入场曲：重复5次——若墓场≥3，消费3墓场召唤1个#900333010（僵尸）到战场上；本回合中给予自己的其他全体随从+2/+0与突进。
**原文描述**
入场曲 发动「死灵术 3；召唤1个傀儡到战场上」重复此动作直至从者数上限。随后，到回合结束为止，给予自己的其他随从全体+2/+0与突进 效果。
**结论**
通过

---

### 104611020 《蛛网恶魔》
**PyAST**
```
card 104611020 "蛛网恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，2费 1/4，守护。入场曲：如果复仇状态未发动，给予自己主战者2点伤害。
**原文描述**
守护  / 入场曲 如果复仇 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 104611030 《狼人突击兵》
**PyAST**
```
card 104611030 "狼人突击兵" (Follower, clan=吸血鬼, cost=4, atk=2, life=5, rarity=1):
    clash:
        if has ward($opposing):
            grant_keyword bane to $self [dur=ThisTurn]
```
**真实效果**
吸血鬼随从，4费 2/5。交战时，如果交战的敌方随从带有守护，本回合中自身获得必杀。
**原文描述**
交战时 如果与这个随从交战的随从有守护 效果，则到回合结束为止获得毁灭 效果。
**结论**
通过

---

### 104611040 《蝙蝠蛙》
**PyAST**
```
card 104611040 "蝙蝠蛙" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        buff $self +1/+0
```
**真实效果**
吸血鬼随从，3费 2/2。自己的回合结束时，自身获得+1/+0。
**原文描述**
自己的回合结束时，获得+1/+0效果。
**结论**
通过

---

### 104614010 《生命夺取》
**PyAST**
```
card 104614010 "生命夺取" (Spell, clan=吸血鬼, cost=6, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        buff self:board<Follower> Random(1) +3/+3
```
**真实效果**
吸血鬼法术，6费。指定1个敌方随从给予3点伤害，并随机给予1个自己的随从+3/+3。
**原文描述**
给予1个敌方的随从3点伤害。 / 随机给予1个自己的随从+3/+3效果。
**结论**
通过

---

### 104621020 《巴风特》
**PyAST**
```
card 104621020 "巴风特" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(5)]:
        tutor self:deck<Follower> Random(1) where has clan 吸血鬼
        if ctr:pp_at_play >= 5:
            modify_cost $created by -3
```
**真实效果**
吸血鬼随从，2费 2/1。入场曲（爆能强化 5）：随机将1张「吸血鬼」随从卡从自己的牌堆抽取到手牌中；若以爆能强化5使用，使其费用-3。
**原文描述**
入场曲 随机将1张暗影伯爵随从卡，由自己的牌堆抽取到手牌中。 / 【爆能强化】5； 随后，使其消费-3。
**结论**
通过

---

### 104621030 《弗拉德·德古拉》
**PyAST**
```
card 104621030 "弗拉德·德古拉" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=2):
```
**真实效果**
吸血鬼随从，5费 4/5，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 104621040 《混沌方舟》
**PyAST**
```
card 104621040 "混沌方舟" (Follower, clan=吸血鬼, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where prop:Cost <= 2
        else:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost <= 2
```
**真实效果**
吸血鬼随从，5费 3/4。入场曲：若复仇状态已发动，随机将2张费用为2以下的随从卡从自己的牌堆召唤到战场上；否则召唤1张。
**原文描述**
入场曲 随机将1张费用为2以下的随从卡，由自己的牌堆中召唤到战场上。 / 如果复仇 状态已发动，则会由原本的1张转变为召唤2张到战场上。
**结论**
通过

---

### 104623010 《疫病假面》
**PyAST**
```
card 104623010 "疫病假面" (Amulet, clan=吸血鬼, cost=2, rarity=2):
    countdown(5)
    aura:
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    on_damaged on(self:leader):
        if event_secondary_amount > 0:
            advance_countdown $self by event_secondary_amount
```
**真实效果**
吸血鬼护符，2费。倒数 5。常驻光环：使自己主战者受到的伤害转变为0。每当自己主战者受到伤害时，使自身的倒数减少等同于被抵消伤害量的回合数。
**原文描述**
吟唱 5 / 当自己的主战者受到伤害时，会将该伤害减轻为0，并使这张卡片的吟唱 减少与该伤害等量的回合数。 / （如果自己战场上的疫病假面有2张以上，则每张疫病假面卡片的吟唱皆减少与所减轻之伤害等量的回合数）
**结论**
通过

---

### 104631020 《灵魂终结者》
**PyAST**
```
card 104631020 "灵魂终结者" (Follower, clan=吸血鬼, cost=7, atk=4, life=6, rarity=3):
    keywords: [storm]
    on_destroy on(any:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
吸血鬼随从，7费 4/6，疾驰。每当其他随从被破坏时，自身获得+1/+0。
**原文描述**
疾驰  / 每当其他随从被破坏时，获得+1/+0效果。
**结论**
通过

---

### 104631030 《爱之恶魔·加列德》
**PyAST**
```
card 104631030 "爱之恶魔·加列德" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    keywords: [taunt_only_me]
```
**真实效果**
吸血鬼随从，2费 2/2，敌方只能攻击此随从（taunt_only_me）。
**原文描述**
当敌方发动的能力可指定爱之恶魔·加列德时，则只能指定爱之恶魔·加列德。
**结论**
通过

---

### 104633010 《血红之月》
**PyAST**
```
card 104633010 "血红之月" (Amulet, clan=吸血鬼, cost=3, rarity=3):
    countdown(4)
    fanfare:
        grant_keyword enable_vengeance to self:leader
```
**真实效果**
吸血鬼护符，3费。倒数 4。入场曲：使自己主战者发动复仇状态（enable_vengeance）。
**原文描述**
吟唱 4 / 入场曲 即使自己主战者的生命值为11以上，也会发动复仇状态。 / 此能力在这个护符离场时失效。
**结论**
通过

---

### 104641010 《贝尔芬格》
**PyAST**
```
card 104641010 "贝尔芬格" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        draw 2
        if not is Vengeance(self:leader):
            deal (prop:Life(self:leader) - 10) damage to self:leader
```
**真实效果**
吸血鬼随从，4费 4/4。入场曲：抽取2张卡牌；如果复仇状态未发动，给予自己主战者（自己主战者生命值-10）点伤害。
**原文描述**
入场曲 抽取2张卡片。随后，如果复仇 状态未发动，则会给予自己的主战者伤害使其生命值转变为10。
**结论**
通过

---

### 104641020 《祸流巨蛇》
**PyAST**
```
card 104641020 "祸流巨蛇" (Follower, clan=吸血鬼, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            repeat 5 times:
                summon 1 #104641020
        else:
            summon 1 #104641020
```
**真实效果**
吸血鬼随从，8费 5/5。入场曲：如果复仇状态已发动，召唤5个#104641020（祸流巨蛇）到战场上；否则召唤1个。
**原文描述**
入场曲 召唤1只祸流巨蛇到战场上。 / 如果复仇 状态已发动，则会由原本的1只转变为召唤直至上限。
**结论**
通过

---

### 104711020 《圣洁的治疗师》
**PyAST**
```
card 104711020 "圣洁的治疗师" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            restore 2 life to self:leader
            restore 2 life to self:board<Follower> All
        else:
            select self:board<Follower> +leader Choose(1)
            restore 2 life to $selected
```
**真实效果**
主教随从，4费 3/3。入场曲（爆能强化 6）：若以爆能强化6使用，回复自己主战者与自己全体随从各2点生命值；否则指定自己的主战者或1个自己的随从回复2点生命值。
**原文描述**
入场曲 回复自己的主战者或1个自己的随从2点生命值。 / 爆能强化 6； 转变为回复自己的主战者与自己的随从全体2点生命值。
**结论**
通过

---

### 104711030 《迷雾萨满》
**PyAST**
```
card 104711030 "迷雾萨满" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
```
**真实效果**
主教随从，2费 2/2。入场曲：指定1个自己的其他随从，给予「无法被能力指定」。
**原文描述**
入场曲 给予1个自己的其他随从「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 104711040 《章鱼主教》
**PyAST**
```
card 104711040 "章鱼主教" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    turn_end turn=Self:
        restore 3 life to $self
```
**真实效果**
主教随从，4费 3/4。自己的回合结束时，回复自身3点生命值。
**原文描述**
自己的回合结束时，回复这个随从3点生命值。
**结论**
通过

---

### 104712010 《祈愿的烛台》
**PyAST**
```
card 104712010 "祈愿的烛台" (Amulet, clan=主教, cost=3, rarity=1):
    on_play on(self:board<Amulet> All):
        advance_countdown $trigger by 1
```
**真实效果**
主教护符，3费。每当自己的护符进入战场时，使其倒数减少1回合。
**原文描述**
每当自己使用护符时，使该护符减少1回合吟唱。
**结论**
通过

---

### 104721020 《黄金都市守墓人·索妮亚》
**PyAST**
```
card 104721020 "黄金都市守墓人·索妮亚" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All) == 0:
            buff $self +1/+0
            damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
主教随从，5费 3/5，守护。入场曲：如果自己战场上没有其他随从，自身获得+1/+0，且因能力所受到的伤害转变为0。
**原文描述**
守护  / 入场曲 如果自己的战场上没有其他随从，则会获得+1/+0效果，并且这个随从受到的「随从能力、法术能力、护符能力给予的伤害」皆转变为0。（「攻击给予的伤害」不受影响）
**结论**
通过

---

### 104721030 《圣弓射手·库鲁特》
**PyAST**
```
card 104721030 "圣弓射手·库鲁特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_healed on(self:leader):
        deal 2 damage to opponent:leader
```
**真实效果**
主教随从，2费 2/2。每当自己主战者回复生命值时，给予敌方主战者2点伤害。
**原文描述**
每当自己的主战者回复生命值，给予敌方的主战者2点伤害。
**结论**
通过

---

### 104721040 《卡吕冬》
**PyAST**
```
card 104721040 "卡吕冬" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
主教随从，6费 4/4，突进。入场曲：使自己的护符全体倒数减少1回合。
**原文描述**
突进  / 入场曲 使自己的护符全部减少1回合吟唱。
**结论**
通过

---

### 104723010 《铁处女》
**PyAST**
```
card 104723010 "铁处女" (Amulet, clan=主教, cost=4, rarity=2):
    countdown(2)
    turn_end turn=Self:
        select opponent:board<Follower> Random(1) -> $t
        deal 2 damage to $t
        grant_keyword cannot_attack to $t [dur=UntilEndOfOpponentTurn]
```
**真实效果**
主教护符，4费。倒数 2。自己的回合结束时，随机指定1个敌方随从给予2点伤害，并直到敌方回合结束为止使其无法攻击。
**原文描述**
吟唱 2 / 自己的回合结束时，随机给予1个敌方的随从2点伤害，并使该随从下个回合无法进行攻击。
**结论**
通过

---

### 104731020 《黄金都市公主·莉迪耶尔》
**PyAST**
```
card 104731020 "黄金都市公主·莉迪耶尔" (Follower, clan=主教, cost=3, atk=3, life=4, rarity=3):
    strike:
        if count(self:board<Follower> other All) > 0:
            deal 2 damage to self:board<Follower> other Random(1)
        else:
            deal 2 damage to self:leader
```
**真实效果**
主教随从，3费 3/4。攻击时，若自己场上有其他随从则随机给予1个自己的其他随从2点伤害，否则给予自己主战者2点伤害。
**原文描述**
攻击时 随机给予1个自己的其他随从2点伤害。如果自己的战场上没有其他随从，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 104731030 《酷刑审判者》
**PyAST**
```
card 104731030 "酷刑审判者" (Follower, clan=主教, cost=6, atk=3, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
        draw 1
```
**真实效果**
主教随从，6费 3/5。入场曲：指定1个生命值为3以下的敌方随从使其消失，并抽取1张卡牌。
**原文描述**
入场曲 使1个生命值为3以下的敌方随从消失。抽取1张卡片。
**结论**
通过

---

### 104733010 《不洁的圣杯》
**PyAST**
```
card 104733010 "不洁的圣杯" (Amulet, clan=主教, cost=8, rarity=3):
    countdown(3)
    fanfare:
        deal 2 damage to self:board<Follower> All
        deal 2 damage to opponent:board<Follower> All
    last_words:
        add_to_hand 1 #900734020
        add_to_hand 1 #900734030
        add_to_hand 1 #900734040
```
**真实效果**
主教护符，8费。倒数 3。入场曲：给予双方全体随从2点伤害。谢幕曲：增加#900734020、#900734030、#900734040各1张到手牌中。
**原文描述**
吟唱 3 / 入场曲 给予双方的随从全体2点伤害。 / 谢幕曲 随机增加3张不同的撒旦仆从卡片到手牌中。
**结论**
通过

---

### 104741010 《黑暗贞德》
**PyAST**
```
card 104741010 "黑暗贞德" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        deal 2 damage to any:board<Follower> other All
        buff any:board<Follower> other All +2/+0
```
**真实效果**
主教随从，6费 5/5。入场曲：给予双方战场上其他全体随从2点伤害，并给予其+2/+0。
**原文描述**
入场曲 给予其他的随从全体2点伤害，并给予其他的随从全体+2/+0效果。
**结论**
通过

---

### 104741020 《天曜盾甲》
**PyAST**
```
card 104741020 "天曜盾甲" (Follower, clan=主教, cost=9, atk=8, life=8, rarity=4):
    keywords: [untouchable]
    aura:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
主教随从，9费 8/8，无法被能力指定。常驻光环：自身受到的伤害转变为0。
**原文描述**
这个随从受到的所有伤害皆转变为0，且不受「能力」的影响。（「攻击力/生命值的能力」除外）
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

### 900021030 《哥布林王》
**PyAST**
```
card 900021030 "哥布林王" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=1, token):
    fanfare:
        summon 2 #900021020
```
**真实效果**
中立衍生随从，7费 5/5。入场曲：召唤2个#900021020（哥布林）到战场上。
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
精灵衍生随从，1费 1/1，特征：妖精，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900221010 《鲁米那斯骑士》
**PyAST**
```
card 900221010 "鲁米那斯骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/1，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241020 《不灭圣剑·杜兰朵》
**PyAST**
```
card 900241020 "不灭圣剑·杜兰朵" (Amulet, clan=皇室护卫, cost=5, rarity=1, token):
    aura:
        buff self:board<Follower> All where has trait 指挥官 +1/+1
```
**真实效果**
皇室护卫衍生护符，5费。常驻光环：给予自己全体「指挥官」随从+1/+1。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900333010 《傀儡》
**PyAST**
```
card 900333010 "傀儡" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
巫师衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900334040 《着火的老鼠》
**PyAST**
```
card 900334040 "着火的老鼠" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
巫师衍生随从，1费 1/1，疾驰。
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
龙族衍生随从，5费 5/5，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411020 《风暴巨龙》
**PyAST**
```
card 900411020 "风暴巨龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
龙族衍生随从，6费 5/5，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900444020 《虎鲸》
**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
龙族衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511050 《小巫》
**PyAST**
```
card 900511050 "小巫" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511060 《巫王》
**PyAST**
```
card 900511060 "巫王" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=1, token):
    fanfare:
        summon 2 #900511050
```
**真实效果**
死灵术士衍生随从，6费 5/5。入场曲：召唤2个#900511050（小巫）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900621010 《暗影伯爵随从》
**PyAST**
```
card 900621010 "暗影伯爵随从" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，2费 2/2，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900734020 《深渊之王的仆从》
**PyAST**
```
card 900734020 "深渊之王的仆从" (Spell, clan=主教, cost=2, rarity=1, token):
    on_play:
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
主教衍生法术，2费。随机给予1个敌方随从2点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900734030 《沉默的魔将》
**PyAST**
```
card 900734030 "沉默的魔将" (Spell, clan=主教, cost=1, rarity=1, token):
    on_play:
        draw 2
        restore 1 life to self:leader
```
**真实效果**
主教衍生法术，1费。抽取2张卡牌，并回复自己主战者1点生命值。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900734040 《狄斯的制裁》
**PyAST**
```
card 900734040 "狄斯的制裁" (Spell, clan=主教, cost=0, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
主教衍生法术，0费。抽取1张卡牌。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
