# Standard / Classic（经典卡包）· 全量检查

> 进度：345 / 345（已完成，通过 344 / 错误 1 / 悬置 0）

---

### 90043110 《乙姬近卫队》
**PyAST**
```
card 90043110 "乙姬近卫队" (Follower, clan=皇室护卫 cost=1, atk=1, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/2，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 101011010 《牛头人》
**PyAST**
```
card 101011010 "牛头人" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    keywords: [ward]
```
**真实效果**
中立随从，2费 2/1，守护。
**原文描述**
守护
**结论**
通过

---

### 101011020 《沙漠骑士》
**PyAST**
```
card 101011020 "沙漠骑士" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
```
**真实效果**
中立随从，4费 4/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101011030 《圣盾天使》
**PyAST**
```
card 101011030 "圣盾天使" (Follower, clan=中立, cost=3, atk=1, life=4, rarity=1):
    keywords: [ward]
```
**真实效果**
中立随从，3费 1/4，守护。
**原文描述**
守护
**结论**
通过

---

### 101011040 《治愈天使》
**PyAST**
```
card 101011040 "治愈天使" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        restore 2 life to self:leader
```
**真实效果**
中立随从，3费 2/3。入场曲：回复自己主战者2点生命值。
**原文描述**
入场曲 自己的主战者回复2点生命值。
**结论**
通过

---

### 101014010 《利刃附魔》
**PyAST**
```
card 101014010 "利刃附魔" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+0
```
**真实效果**
中立法术，2费。指定1个自己的随从，给予+2/+0。
**原文描述**
给予1个自己的随从+2/+0效果。
**结论**
通过

---

### 101014020 《天界的乐曲》
**PyAST**
```
card 101014020 "天界的乐曲" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +0/+3
```
**真实效果**
中立法术，3费。指定1个自己的随从，给予+0/+3。
**原文描述**
给予1个自己的随从+0/+3效果。
**结论**
通过

---

### 101014030 《恶魔冲击波》
**PyAST**
```
card 101014030 "恶魔冲击波" (Spell, clan=中立, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
中立法术，4费。指定敌方主战者或1个敌方随从，给予3点伤害。
**原文描述**
给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 101021010 《叮当天使》
**PyAST**
```
card 101021010 "叮当天使" (Follower, clan=中立, cost=2, atk=0, life=2, rarity=1):
    keywords: [ward]
    last_words:
        draw 1
```
**真实效果**
中立随从，2费 0/2，守护。谢幕曲：抽取1张卡牌。
**原文描述**
守护  / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 101021020 《蜥蜴人》
**PyAST**
```
card 101021020 "蜥蜴人" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
```
**真实效果**
中立随从，3费 3/2，守护。
**原文描述**
守护
**结论**
通过

---

### 101021030 《吉尔伽美什》
**PyAST**
```
card 101021030 "吉尔伽美什" (Follower, clan=中立, cost=8, atk=5, life=4, rarity=2):
    keywords: [storm]
```
**真实效果**
中立随从，8费 5/4，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 101021040 《哥布林巨魔骑士》
**PyAST**
```
card 101021040 "哥布林巨魔骑士" (Follower, clan=中立, cost=5, atk=3, life=7, rarity=2):
    keywords: [ward]
    fanfare:
        deal 3 damage to self:board<Follower> other All
```
**真实效果**
中立随从，5费 3/7，守护。入场曲：给予自己的其他全体随从3点伤害。
**原文描述**
守护  / 入场曲 给予自己的其他随从全体3点伤害。
**结论**
通过

---

### 101024010 《天使的圣箭》
**PyAST**
```
card 101024010 "天使的圣箭" (Spell, clan=中立, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
中立法术，1费。指定敌方主战者或1个敌方随从，给予1点伤害。
**原文描述**
给予敌方的主战者或1个敌方的随从1点伤害。
**结论**
通过

---

### 101024020 《天使的箭雨》
**PyAST**
```
card 101024020 "天使的箭雨" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
中立法术，3费。给予敌方全体随从与敌方主战者各1点伤害。
**原文描述**
给予敌方的主战者与敌方的随从全体1点伤害。
**结论**
通过

---

### 101024030 《处决》
**PyAST**
```
card 101024030 "处决" (Spell, clan=中立, cost=5, rarity=1):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
中立法术，5费。指定1个敌方战场上的随从或护符，将其破坏。
**原文描述**
破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 101024040 《光明之路》
**PyAST**
```
card 101024040 "光明之路" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        draw 1
    on_discard on($self):
        draw 1
```
**真实效果**
中立法术，2费。使用时抽取1张卡牌；当自身被舍弃时，抽取1张卡牌。
**原文描述**
抽取1张卡片。 / 如果这张卡片因其他卡片的能力被从手牌中舍弃，则会抽取1张卡片。
**结论**
通过

---

### 101031010 《乌尔德》
**PyAST**
```
card 101031010 "乌尔德" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                select self:board<Follower> other Choose(1)
                spawn_copy 1 of $selected to Board
                destroy $selected
            option 2:
                select opponent:board<Follower> Choose(1)
                spawn_copy 1 of $selected to Board [owner=Opponent]
                destroy $selected
```
**真实效果**
中立随从，4费 3/3。入场曲：抉择1项——(1)指定1个自己的其他随从，在自己场上召唤1个它的复制体并破坏原随从；(2)指定1个敌方随从，在敌方场上召唤1个它的复制体并破坏原随从。
**原文描述**
入场曲 破坏1个自己的其他随从或1个敌方的随从，并使与之同名的随从进入战场。 / （若指定敌方的随从，则该随从就会进入敌方的战场）
**结论**
通过

---

### 101031020 《风神》
**PyAST**
```
card 101031020 "风神" (Follower, clan=中立, cost=5, atk=1, life=3, rarity=1):
    fanfare:
        buff self:board<Follower> All +1/+0
    turn_start turn=Self:
        buff self:board<Follower> All +1/+0
```
**真实效果**
中立随从，5费 1/3。入场曲：给予自己全体随从+1/+0。自己的回合开始时，给予自己全体随从+1/+0。
**原文描述**
入场曲 给予自己的随从全体+1/+0效果。 / 自己的回合开始时，给予自己的随从全体+1/+0效果。
**结论**
通过

---

### 101031030 《天翼吞噬者》
**PyAST**
```
card 101031030 "天翼吞噬者" (Follower, clan=中立, cost=6, atk=6, life=6, rarity=2):
    fanfare:
        counter X on $self = count(self:hand All)
        discard self:hand All
        buff $self +ctr:X/+ctr:X
```
**真实效果**
中立随从，6费 6/6。入场曲：舍弃自己全部手牌，自身获得+X/+X（X为舍弃的手牌数）。
**原文描述**
入场曲 舍弃全部手牌，并依「舍弃的手牌张数」获得+1/+1效果。
**结论**
通过

---

### 101031040 《阿西娜》
**PyAST**
```
card 101031040 "阿西娜" (Follower, clan=中立, cost=6, atk=5, life=4, rarity=2):
    fanfare:
        damage_modifier TakenCap amount=0 mask=All reduce on self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
中立随从，6费 5/4。入场曲：本回合中，使自己的其他全体随从受到的伤害转变为0。
**原文描述**
入场曲 到回合结束为止，给予自己的其他随从全体「受到的伤害皆转变为0」效果。
**结论**
通过

---

### 101032010 《冥府之路》
**PyAST**
```
card 101032010 "冥府之路" (Amulet, clan=中立, cost=4, rarity=2):
    turn_end turn=Self:
        if prop:CemeteryCount >= 30:
            deal 6 damage to opponent:board<Follower> All
            deal 6 damage to opponent:leader
```
**真实效果**
中立护符，4费。自己的回合结束时，如果自己的墓场数≥30，给予敌方全体随从与敌方主战者各6点伤害。
**原文描述**
自己的回合结束时，如果自己的墓场卡片数为30张以上，则会给予敌方的主战者与敌方的随从全体6点伤害。
**结论**
通过

---

### 101034010 《崭新的命运》
**PyAST**
```
card 101034010 "崭新的命运" (Spell, clan=中立, cost=2, rarity=2):
    on_play:
        counter X on $self = count(self:hand All)
        discard self:hand All
        draw ctr:X
```
**真实效果**
中立法术，2费。舍弃自己全部手牌，并抽取与舍弃张数等量的卡牌。
**原文描述**
舍弃手牌中全部卡片，并抽取与被舍弃的卡片等量的卡片进入手牌中。
**结论**
通过

---

### 101041010 《加百列》
**PyAST**
```
card 101041010 "加百列" (Follower, clan=中立, cost=7, atk=3, life=4, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +4/+3
```
**真实效果**
中立随从，7费 3/4。入场曲：指定1个自己的其他随从，给予+4/+3。
**原文描述**
入场曲 给予1个自己的其他随从+4/+3效果。
**结论**
通过

---

### 101041020 《路西法》
**PyAST**
```
card 101041020 "路西法" (Follower, clan=中立, cost=8, atk=6, life=7, rarity=2):
    turn_end turn=Self:
        restore 4 life to self:leader
```
**真实效果**
中立随从，8费 6/7。自己的回合结束时，回复自己主战者4点生命值。
**原文描述**
自己的回合结束时，回复自己的主战者4点生命值。
**结论**
通过

---

### 101041030 《撒旦》
**PyAST**
```
card 101041030 "撒旦" (Follower, clan=中立, cost=10, atk=6, life=6, rarity=3):
    fanfare:
        replace_deck "Apocalypse Deck"
```
**真实效果**
中立随从，10费 6/6。入场曲：将自己的牌堆替换为「Apocalypse Deck」（天启牌组）。
**原文描述**
入场曲 以启示录牌组取代牌堆中的卡片。
**结论**
通过

---

### 101111010 《精灵女孩·小梅》
**PyAST**
```
card 101111010 "精灵女孩·小梅" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，1费 1/1。入场曲：随机给予1个敌方随从1点伤害。
**原文描述**
入场曲 给予随机的1个敌方随从1点伤害。
**结论**
通过

---

### 101111020 《妖精勇者》
**PyAST**
```
card 101111020 "妖精勇者" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
```
**真实效果**
精灵随从，1费 1/1，守护。
**原文描述**
守护
**结论**
通过

---

### 101111030 《地城妖精》
**PyAST**
```
card 101111030 "地城妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board other Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
```
**真实效果**
精灵随从，2费 2/2。入场曲：指定1个自己战场上的其他随从或护符，使其返回手牌中。
**原文描述**
入场曲 将战场上1个自己的其他随从或1个自己的护符收回手牌中。
**结论**
通过

---

### 101111040 《妖精引路人》
**PyAST**
```
card 101111040 "妖精引路人" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        select self:hand<Card> Random(1) where (prop:Cost == 1 and has trait 妖精)
        set_cost $selected to 0
```
**真实效果**
精灵随从，2费 1/3。入场曲：随机将1张自己手牌中费用为1的妖精卡牌，使其费用转变为0。
**原文描述**
入场曲 随机将自己手牌中1张消费为1的妖精卡片转变为消费0。
**结论**
通过

---

### 101111050 《弓箭手》
**PyAST**
```
card 101111050 "弓箭手" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    on_enter on(self:board<Follower> other All):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，3费 2/2。每当自己的其他随从进入战场时，随机给予1个敌方随从1点伤害。
**原文描述**
每当自己的其他随从进入战场时，给予随机1个敌方的随从1点伤害。
**结论**
通过

---

### 101111060 《沼泽妖灵》
**PyAST**
```
card 101111060 "沼泽妖灵" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵随从，3费 2/1。入场曲：指定1个敌方随从，直到敌方回合结束为止使其无法攻击。
**原文描述**
入场曲 使1个敌方的随从于下个回合无法进行攻击。
**结论**
通过

---

### 101111070 《神奇的精灵法师》
**PyAST**
```
card 101111070 "神奇的精灵法师" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            draw 1
```
**真实效果**
精灵随从，2费 2/1。入场曲：如果本回合已使用卡牌数（含本卡）≥3，抽取1张卡牌。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则抽取1张卡片。
**结论**
通过

---

### 101111080 《妖精魔法师》
**PyAST**
```
card 101111080 "妖精魔法师" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 3 #900111010
```
**真实效果**
精灵随从，5费 3/3。入场曲：增加3张#900111010（妖精）到手牌中。
**原文描述**
入场曲 增加3张妖精卡片到手牌中。
**结论**
通过

---

### 101111090 《流浪精灵》
**PyAST**
```
card 101111090 "流浪精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    keywords: [ignore_guard]
```
**真实效果**
精灵随从，2费 2/2，可无视守护效果进行攻击。
**原文描述**
这个随从可无视守护效果进行攻击。
**结论**
通过

---

### 101112010 《妖精的乐园》
**PyAST**
```
card 101112010 "妖精的乐园" (Amulet, clan=精灵, cost=3, rarity=1):
    turn_end turn=Self:
        add_to_hand 1 #900111010
```
**真实效果**
精灵护符，3费。自己的回合结束时，增加1张#900111010（妖精）到手牌中。
**原文描述**
自己的回合结束时，增加1张妖精卡片到手牌中。
**结论**
通过

---

### 101113010 《沉睡之森》
**PyAST**
```
card 101113010 "沉睡之森" (Amulet, clan=精灵, cost=2, rarity=1):
    countdown(2)
    turn_end turn=Self:
        grant_keyword cannot_attack to opponent:board<Follower> Random(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵护符，2费。倒数 2。自己的回合结束时，随机使1个敌方随从直到敌方回合结束为止无法攻击。
**原文描述**
倒数 2 / 自己的回合结束时，使1个随机的敌方随从于下个回合无法进行攻击。
**结论**
通过

---

### 101114020 《妖精的恶作剧》
**PyAST**
```
card 101114020 "妖精的恶作剧" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        select opponent:board<Follower> Random(1)
        bounce $selected
```
**真实效果**
精灵法术，2费。指定1个自己战场上的随从或护符使其返回手牌，并随机使1个敌方随从返回手牌。
**原文描述**
将1个自己的随从或1个自己的护符收回手牌中，并随机使1个敌方的随从回到敌方的手牌中。
**结论**
通过

---

### 101114030 《侠盗的仁义》
**PyAST**
```
card 101114030 "侠盗的仁义" (Spell, clan=精灵, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand All) - 1 damage to $selected
```
**真实效果**
精灵法术，4费。指定1个敌方随从，给予（自己手牌数-1）点伤害。
**原文描述**
给予1个敌方的随从与「自己的其他手牌张数」等量的伤害。
**结论**
通过

---

### 101114040 《精灵的诅咒》
**PyAST**
```
card 101114040 "精灵的诅咒" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
```
**真实效果**
精灵法术，2费。指定1个敌方随从，使其生命值转变为1。
**原文描述**
使1个敌方随从的生命值转变为1。
**结论**
通过

---

### 101114060 《元素之矛》
**PyAST**
```
card 101114060 "元素之矛" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if ctr:combo >= 3:
            deal 6 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
精灵法术，3费。指定1个敌方随从，若本回合已使用卡牌数（含本卡）≥3则给予6点伤害，否则给予3点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的3点伤害转变为6点伤害。
**结论**
通过

---

### 101121010 《舞夜妖精》
**PyAST**
```
card 101121010 "舞夜妖精" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=2):
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
精灵随从，3费 2/2。谢幕曲：增加1张#900111010（妖精）到手牌中。
**原文描述**
入场曲 谢幕曲 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 101121020 《妖精舞蹈家》
**PyAST**
```
card 101121020 "妖精舞蹈家" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        buff self:board<Follower> All +1/+0 [dur=ThisTurn]
```
**真实效果**
精灵随从，2费 1/1。入场曲：本回合中，给予自己全体随从+1/+0。
**原文描述**
入场曲 到回合结束为止，给予自己的随从全体+1/+0效果。
**结论**
通过

---

### 101121030 《塔姆林》
**PyAST**
```
card 101121030 "塔姆林" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        buff $self +(ctr:combo - 1)/+(ctr:combo - 1)
```
**真实效果**
精灵随从，3费 2/2。入场曲：自身获得+(本回合已使用卡牌数-1)/+(本回合已使用卡牌数-1)。
**原文描述**
入场曲 依「本回合中（不包含这张卡片）已使用的卡片数」获得+1/+1效果。
**结论**
通过

---

### 101121040 《魔化食人花》
**PyAST**
```
card 101121040 "魔化食人花" (Follower, clan=精灵, cost=3, atk=3, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
精灵随从，3费 3/1。入场曲：如果本回合已使用卡牌数（含本卡）≥3，指定1个敌方护符并破坏。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会破坏1个敌方的护符。
**结论**
通过

---

### 101121050 《精灵预言者》
**PyAST**
```
card 101121050 "精灵预言者" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        select self:board other Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
```
**真实效果**
精灵随从，3费 2/3，守护。入场曲：指定1个自己战场上的其他随从或护符，使其返回手牌中。
**原文描述**
守护  / 入场曲 将1个自己的其他随从或1个自己的护符收回到手牌中。
**结论**
通过

---

### 101121060 《远古树精》
**PyAST**
```
card 101121060 "远古树精" (Follower, clan=精灵, cost=6, atk=5, life=4, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
精灵随从，6费 5/4。入场曲：如果本回合已使用卡牌数（含本卡）≥3，使自身进化。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则此随从将会进化。
**结论**
通过

---

### 101121070 《妖精守护圣兽》
**PyAST**
```
card 101121070 "妖精守护圣兽" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=2):
    fanfare:
        restore count(self:hand All) - 1 life to self:leader
```
**真实效果**
精灵随从，6费 4/4。入场曲：回复自己主战者（自己手牌数-1）点生命值。
**原文描述**
入场曲 回复自己的主战者与「自己的其他手牌数」等量的生命值。
**结论**
通过

---

### 101121080 《魔法精灵公主》
**PyAST**
```
card 101121080 "魔法精灵公主" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
```
**真实效果**
精灵随从，4费 3/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101121090 《魔法雄鹿》
**PyAST**
```
card 101121090 "魔法雄鹿" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=2):
    on_strike on(self:board<Follower> other All where prop:Attack == 1):
        deal 1 damage to opponent:leader
```
**真实效果**
精灵随从，4费 4/3。每当自己的其他攻击力为1的随从攻击时，给予敌方主战者1点伤害。
**原文描述**
自己的其他攻击力为1的随从进行攻击时，给予敌方的主战者1点伤害。
**结论**
通过

---

### 101121100 《森之巨人》
**PyAST**
```
card 101121100 "森之巨人" (Follower, clan=精灵, cost=8, atk=5, life=6, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal count(self:hand All) - 1 damage to $selected
```
**真实效果**
精灵随从，8费 5/6。入场曲：指定1个敌方随从，给予（自己手牌数-1）点伤害。
**原文描述**
入场曲 给予1个敌方的随从与「自己的其他手牌数」等量的伤害。
**结论**
通过

---

### 101121110 《森林之怒》
**PyAST**
```
card 101121110 "森林之怒" (Follower, clan=精灵, cost=7, atk=5, life=7, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵随从，7费 5/7。入场曲：如果本回合已使用卡牌数（含本卡）≥3，直到敌方回合结束为止使敌方全体随从无法攻击。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使敌方的随从全体于下个回合无法进行攻击。
**结论**
通过

---

### 101122010 《丰年祭》
**PyAST**
```
card 101122010 "丰年祭" (Amulet, clan=精灵, cost=2, rarity=2):
    turn_end turn=Self:
        if ctr:combo >= 3:
            draw 1
```
**真实效果**
精灵护符，2费。自己的回合结束时，如果本回合已使用卡牌数≥3，抽取1张卡牌。
**原文描述**
自己的回合结束时，如果本回合中使用的卡片数为3张以上，则会抽取1张卡片。
**结论**
通过

---

### 101122020 《森林圣域》
**PyAST**
```
card 101122020 "森林圣域" (Amulet, clan=精灵, cost=1, rarity=2):
    turn_end turn=Self:
        buff self:board<Follower> Random(1) where prop:Attack == 1 +1/+0
```
**真实效果**
精灵护符，1费。自己的回合结束时，随机给予1个自己攻击力为1的随从+1/+0。
**原文描述**
自己的回合结束时，随机给予1个自己攻击力为1的随从+1/+0效果。
**结论**
通过

---

### 101131010 《花仙剑士》
**PyAST**
```
card 101131010 "花仙剑士" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where has trait 妖精):
        transform $trigger into #101131010
```
**真实效果**
精灵随从，4费 2/2。每当「妖精」随从进入自己的战场时，将该随从变身为#101131010（花仙剑士）。
**原文描述**
使每个自己的妖精进入战场时，都会变身为花仙剑士。
**结论**
通过

---

### 101131020 《破魔虫》
**PyAST**
```
card 101131020 "破魔虫" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=3):
    keywords: [storm]
    fanfare:
        buff $self +(ctr:combo - 1)/+0 [dur=ThisTurn]
```
**真实效果**
精灵随从，2费 1/1，疾驰。入场曲：本回合中，自身获得+(本回合已使用卡牌数-1)/+0。
**原文描述**
疾驰  / 入场曲 到回合结束为止，依「本回合中（不包含这张卡片）已使用的卡片数」获得+1/+0效果。
**结论**
通过

---

### 101131030 《妖精贵族》
**PyAST**
```
card 101131030 "妖精贵族" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if ctr:combo >= 3:
            set_stats opponent:board<Follower> All to _/1
```
**真实效果**
精灵随从，5费 4/4。入场曲：如果本回合已使用卡牌数（含本卡）≥3，使敌方全体随从的生命值转变为1。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使敌方的随从全体生命值转变为1。
**结论**
通过

---

### 101131040 《远古森林巨龙》
**PyAST**
```
card 101131040 "远古森林巨龙" (Follower, clan=精灵, cost=8, atk=6, life=8, rarity=3):
    keywords: [ward]
    fanfare:
        grant_keyword untouchable to self:board<Follower> other All
```
**真实效果**
精灵随从，8费 6/8，守护。入场曲：给予自己的其他全体随从「无法被能力指定」。
**原文描述**
守护  / 入场曲 给予自己的其他随从全体「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 101131050 《罗宾汉》
**PyAST**
```
card 101131050 "罗宾汉" (Follower, clan=精灵, cost=5, atk=3, life=6, rarity=3):
    on_attack turn=Opponent on(opponent:board<Follower> All):
        deal 1 damage to $trigger
```
**真实效果**
精灵随从，5费 3/6。敌方回合中，每当敌方随从攻击时，给予该随从1点伤害。
**原文描述**
敌方的回合中，敌方的随从进行攻击时，给予该随从1点伤害。
**结论**
通过

---

### 101132010 《提泰妮娅的妖精乡》
**PyAST**
```
card 101132010 "提泰妮娅的妖精乡" (Amulet, clan=精灵, cost=5, rarity=3):
    aura:
        grant_keyword can_evolve_without_ep to self:board<Follower> All where has trait 妖精
```
**真实效果**
精灵护符，5费。常驻光环：给予自己全体「妖精」随从「不消费进化点即可进化」。
**原文描述**
自己的妖精不消费EP即可进化。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 101134010 《森林的意志》
**PyAST**
```
card 101134010 "森林的意志" (Spell, clan=精灵, cost=5, rarity=3):
    on_play:
        repeat count(self:hand All) - 1 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵法术，5费。随机给予1个敌方随从1点伤害，此行动进行（自己手牌数-1）次。
**原文描述**
随机给予1个敌方的随从1点伤害。这个行动将进行与「自己的其他手牌张数」同等次数。
**结论**
通过

---

### 101134020 《白银的箭击》
**PyAST**
```
card 101134020 "白银的箭击" (Spell, clan=精灵, cost=9, rarity=3):
    on_play:
        draw 1
        select opponent:board<Follower> +leader Choose(1)
        deal count(self:hand All) - 1 damage to $selected
```
**真实效果**
精灵法术，9费。抽取1张卡牌；指定敌方主战者或1个敌方随从，给予（自己手牌数-1）点伤害。
**原文描述**
抽取1张卡片，随后给予敌方的主战者或1个敌方的随从与「自己的其他手牌张数」等量的伤害。
**结论**
通过

---

### 101134030 《回归根源》
**PyAST**
```
card 101134030 "回归根源" (Spell, clan=精灵, cost=5, rarity=3):
    on_play:
        bounce self:board<Follower> All
        bounce opponent:board<Follower> All
```
**真实效果**
精灵法术，5费。使双方战场上全体随从返回各自的手牌中。
**原文描述**
使双方的随从全部回到各自的手牌中。
**结论**
通过

---

### 101141010 《妖精公主》
**PyAST**
```
card 101141010 "妖精公主" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        repeat 9 - count(self:hand All) times:
            add_to_hand 1 #900111010
```
**真实效果**
精灵随从，6费 4/4。入场曲：增加（9-自己手牌数）张#900111010（妖精）到手牌中（即补满至9张）。
**原文描述**
入场曲 增加妖精卡片到手牌中直至上限。（上限为9张）
**结论**
通过

---

### 101141020 《远古精灵》
**PyAST**
```
card 101141020 "远古精灵" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Follower> other All)
        bounce self:board<Follower> other All
        buff $self +ctr:X/+ctr:X
```
**真实效果**
精灵随从，3费 2/3，守护。入场曲：使自己其他全体随从返回手牌中，自身获得+X/+X（X为返回手牌的随从数）。
**原文描述**
守护  / 入场曲 将自己的其他随从全体收回手牌中，并依收回张数获得+1/+1效果。
**结论**
通过

---

### 101141030 《玫瑰皇后》
**PyAST**
```
card 101141030 "玫瑰皇后" (Follower, clan=精灵, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        transform self:hand All where has trait 妖精 into #900144010
```
**真实效果**
精灵随从，8费 5/5。入场曲：将自己手牌中全部「妖精」卡牌变身为#900144010（蔷薇的一击）。
**原文描述**
入场曲 将手牌中的妖精卡片全部变身为蔷薇的猛击。
**结论**
通过

---

### 101211010 《忍者学徒》
**PyAST**
```
card 101211010 "忍者学徒" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
```
**真实效果**
皇室护卫随从，1费 1/1，潜行。
**原文描述**
潜行
**结论**
通过

---

### 101211020 《不屈的士兵》
**PyAST**
```
card 101211020 "不屈的士兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    on_enter turn=Self on(self:board<Card> All where has trait 指挥官):
        buff $self +1/+0 [dur=ThisTurn]
```
**真实效果**
皇室护卫随从，2费 2/2。自己的回合中，每当「指挥官」卡牌进入自己的战场时，本回合中自身获得+1/+0。
**原文描述**
每当指挥官卡进入自己的战场时，到自己的回合结束为止获得 / +1/+0效果。
**结论**
通过

---

### 101211030 《宫廷剑士》
**PyAST**
```
card 101211030 "宫廷剑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+0
```
**真实效果**
皇室护卫随从，2费 2/1。入场曲：指定1个自己的「士兵」随从，给予+1/+0。
**原文描述**
入场曲 给予1个自己的士兵随从+1/+0效果。
**结论**
通过

---

### 101211040 《暴风战士》
**PyAST**
```
card 101211040 "暴风战士" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=1):
```
**真实效果**
皇室护卫随从，2费 3/1，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101211050 《人马斥候》
**PyAST**
```
card 101211050 "人马斥候" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword storm to $self
```
**真实效果**
皇室护卫随从，2费 2/1。入场曲：如果自己战场上有「指挥官」卡牌，自身获得疾驰。
**原文描述**
入场曲 如果自己的战场上有指挥官卡，则会获得疾驰 效果。
**结论**
通过

---

### 101211060 《剑术教官》
**PyAST**
```
card 101211060 "剑术教官" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+1
```
**真实效果**
皇室护卫随从，3费 2/2。入场曲：指定1个自己的「士兵」随从，给予+1/+1。
**原文描述**
入场曲 给予1个自己的士兵随从+1/+1效果。
**结论**
通过

---

### 101211070 《勇猛的骑士》
**PyAST**
```
card 101211070 "勇猛的骑士" (Follower, clan=皇室护卫, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #900211030
```
**真实效果**
皇室护卫随从，4费 2/2。入场曲：召唤1个#900211030（高洁的骑士）到战场上。
**原文描述**
入场曲 召唤1个铁甲骑士到战场上。
**结论**
通过

---

### 101211080 《守护骑士》
**PyAST**
```
card 101211080 "守护骑士" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword ward to $self
```
**真实效果**
皇室护卫随从，5费 4/5。入场曲：如果自己战场上有「指挥官」卡牌，自身获得守护。
**原文描述**
入场曲 如果自己的战场上有指挥官卡，则会获得守护 效果。
**结论**
通过

---

### 101211090 《见习骑兵》
**PyAST**
```
card 101211090 "见习骑兵" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
```
**真实效果**
皇室护卫随从，3费 2/2，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 101211100 《骄傲的园艺师》
**PyAST**
```
card 101211100 "骄傲的园艺师" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            buff $self +1/+1
```
**真实效果**
皇室护卫随从，3费 3/2。入场曲：如果自己战场上有「指挥官」卡牌，自身获得+1/+1。
**原文描述**
入场曲 如果自己的战场上有指挥官卡，则会获得+1/+1效果。
**结论**
通过

---

### 101211110 《身经百战的长枪兵》
**PyAST**
```
card 101211110 "身经百战的长枪兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
```
**真实效果**
皇室护卫随从，2费 2/2，守护。
**原文描述**
守护
**结论**
通过

---

### 101211120 《斥候军团兵》
**PyAST**
```
card 101211120 "斥候军团兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=1):
```
**真实效果**
皇室护卫随从，1费 1/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101211130 《战地铁骑兵》
**PyAST**
```
card 101211130 "战地铁骑兵" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=1):
    fanfare:
        summon 1 #900211010
```
**真实效果**
皇室护卫随从，6费 5/5。入场曲：召唤1个#900211010（骑士）到战场上。
**原文描述**
入场曲 召唤1个骑士到战场上。
**结论**
通过

---

### 101211140 《海军上将》
**PyAST**
```
card 101211140 "海军上将" (Follower, clan=皇室护卫, cost=6, atk=4, life=4, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +2/+2
```
**真实效果**
皇室护卫随从，6费 4/4。入场曲：指定1个自己的「士兵」随从，给予+2/+2。
**原文描述**
入场曲 给予1个自己的士兵随从+2/+2效果。
**结论**
通过

---

### 101214010 《激励之舞》
**PyAST**
```
card 101214010 "激励之舞" (Spell, clan=皇室护卫, cost=4, rarity=1):
    on_play:
        buff self:board<Follower> All +1/+1
```
**真实效果**
皇室护卫法术，4费。给予自己全体随从+1/+1。
**原文描述**
给予自己的随从全体+1/+1效果。
**结论**
通过

---

### 101214020 《猛袭》
**PyAST**
```
card 101214020 "猛袭" (Spell, clan=皇室护卫, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(self:board<Card> All where has trait 指挥官) > 0:
            summon 1 #900211010
```
**真实效果**
皇室护卫法术，5费。指定1个敌方随从并破坏；如果自己战场上有「指挥官」卡牌，召唤1个#900211010（骑士）到战场上。
**原文描述**
破坏1个敌方的随从。 / 如果自己的战场上有指挥官卡，则会召唤1个骑士到战场上。
**结论**
通过

---

### 101214030 《巨人杀手》
**PyAST**
```
card 101214030 "巨人杀手" (Spell, clan=皇室护卫, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 5
        destroy $selected
```
**真实效果**
皇室护卫法术，3费。指定1个攻击力为5以上的敌方随从，将其破坏。
**原文描述**
破坏1个攻击力为5以上的敌方随从。
**结论**
通过

---

### 101221010 《女仆事务长》
**PyAST**
```
card 101221010 "女仆事务长" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 指挥官
```
**真实效果**
皇室护卫随从，2费 1/1。入场曲：随机将1张「指挥官」卡牌从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张指挥官卡由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 101221020 《刺客》
**PyAST**
```
card 101221020 "刺客" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 指挥官
        grant_keyword ambush to $selected
```
**真实效果**
皇室护卫随从，2费 2/1。入场曲：指定1个自己的「指挥官」随从，给予潜行。
**原文描述**
入场曲 给予1个自己的指挥官随从潜行 效果。
**结论**
通过

---

### 101221030 《被诅咒的将军》
**PyAST**
```
card 101221030 "被诅咒的将军" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        grant_keyword storm to $trigger
```
**真实效果**
皇室护卫随从，4费 3/3。自己的回合中，每当「士兵」随从进入自己的战场时，给予该随从疾驰。
**原文描述**
使每个士兵随从进入自己的战场时，都会获得疾驰 效果。
**结论**
通过

---

### 101221040 《珀西瓦里》
**PyAST**
```
card 101221040 "珀西瓦里" (Follower, clan=皇室护卫, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        deal count(self:board<Follower> All where has trait 士兵) damage to opponent:leader
```
**真实效果**
皇室护卫随从，5费 4/3。入场曲：给予敌方主战者等同于自己战场上「士兵」随从数量的伤害。
**原文描述**
入场曲 给予敌方的主战者与「自己战场上的士兵随从数」等量的伤害。
**结论**
通过

---

### 101221050 《舰队指挥官》
**PyAST**
```
card 101221050 "舰队指挥官" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        grant_keyword ward to self:board<Follower> All where has trait 士兵
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：给予自己全体「士兵」随从守护。
**原文描述**
入场曲 自己的士兵随从全体获得守护 效果。
**结论**
通过

---

### 101221060 《贵族骑士》
**PyAST**
```
card 101221060 "贵族骑士" (Follower, clan=皇室护卫, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        summon 2 #900211010
```
**真实效果**
皇室护卫随从，5费 3/3。入场曲：召唤2个#900211010（骑士）到战场上。
**原文描述**
入场曲 召唤2个骑士到战场上。
**结论**
通过

---

### 101221070 《任性的公主》
**PyAST**
```
card 101221070 "任性的公主" (Follower, clan=皇室护卫, cost=3, atk=2, life=1, rarity=2):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 1
```
**真实效果**
皇室护卫随从，3费 2/1。入场曲：随机将1张费用为1的随从卡从自己的牌堆召唤到战场上。
**原文描述**
入场曲 随机将1张消费为1的随从卡，由自己的牌堆中召唤到战场上。
**结论**
通过

---

### 101221080 《鲁米那斯骑士》
**PyAST**
```
card 101221080 "鲁米那斯骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=2):
    traits: [鲁米那斯]
```
**真实效果**
皇室护卫随从，2费 2/1，特征：鲁米那斯，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101221090 《公主的近卫兵》
**PyAST**
```
card 101221090 "公主的近卫兵" (Follower, clan=皇室护卫, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where prop:Cost == 1
        buff $selected +1/+0
```
**真实效果**
皇室护卫随从，2费 1/3。入场曲：指定1个自己的费用为1的随从，给予+1/+0。
**原文描述**
入场曲 给予1个自己战场上消费为1的随从+1/+0效果。
**结论**
通过

---

### 101221100 《剑豪》
**PyAST**
```
card 101221100 "剑豪" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=2):
```
**真实效果**
皇室护卫随从，4费 4/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101221110 《愤怒的将军》
**PyAST**
```
card 101221110 "愤怒的将军" (Follower, clan=皇室护卫, cost=8, atk=6, life=6, rarity=2):
    fanfare:
        recover_pp count(self:board<Follower> other All)
```
**真实效果**
皇室护卫随从，8费 6/6。入场曲：回复等同于自己其他随从数量的能量点。
**原文描述**
入场曲 回复与「自己战场上其他的随从数」等量的PP值。
**结论**
通过

---

### 101222010 《铁壁要塞》
**PyAST**
```
card 101222010 "铁壁要塞" (Amulet, clan=皇室护卫, cost=2, rarity=2):
    on_enter turn=Self on(self:board<Card> All where has trait 指挥官):
        summon 1 #900211020
```
**真实效果**
皇室护卫护符，2费。自己的回合中，每当「指挥官」卡牌进入自己的战场时，召唤1个#900211020（重装骑士）到战场上。
**原文描述**
每当指挥官卡进入自己的战场时，召唤1个重装骑士到战场上。
**结论**
通过

---

### 101224010 《征兵》
**PyAST**
```
card 101224010 "征兵" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            tutor self:deck<Card> Random(2) where has trait 士兵
        else:
            tutor self:deck<Card> Random(1) where has trait 士兵
```
**真实效果**
皇室护卫法术，2费。如果自己战场上有「指挥官」卡牌，随机将2张「士兵」卡牌从自己的牌堆抽取到手牌中；否则抽取1张。
**原文描述**
随机将1张士兵卡，由自己的牌堆抽取到手牌中。 / 如果自己的战场上有指挥官卡，则会抽取2张。
**结论**
通过

---

### 101231010 《影夜暗杀者》
**PyAST**
```
card 101231010 "影夜暗杀者" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        grant_keyword ambush to self:board<Follower> other All
```
**真实效果**
皇室护卫随从，4费 3/3。入场曲：给予自己的其他全体随从潜行。
**原文描述**
入场曲 给予自己的其他随从全体潜行 效果。
**结论**
通过

---

### 101231020 《龙人少女·夏洛特》
**PyAST**
```
card 101231020 "龙人少女·夏洛特" (Follower, clan=皇室护卫, cost=8, atk=4, life=7, rarity=3):
    keywords: [storm, ward]
```
**真实效果**
皇室护卫随从，8费 4/7，疾驰、守护。
**原文描述**
疾驰  / 守护
**结论**
通过

---

### 101231030 《执宝杖的司令官》
**PyAST**
```
card 101231030 "执宝杖的司令官" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=3):
```
**真实效果**
皇室护卫随从，3费 3/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101231040 《铁卫战将》
**PyAST**
```
card 101231040 "铁卫战将" (Follower, clan=皇室护卫, cost=7, atk=5, life=6, rarity=3):
    keywords: [ward]
    last_words:
        summon 1 #900211060
```
**真实效果**
皇室护卫随从，7费 5/6，守护。谢幕曲：召唤1个#900211060（神盾卫士）到战场上。
**原文描述**
守护  / 谢幕曲 召唤1个神盾卫士到战场上。
**结论**
通过

---

### 101231050 《无惧的先锋·雷瑟姆》
**PyAST**
```
card 101231050 "无惧的先锋·雷瑟姆" (Follower, clan=皇室护卫, cost=4, atk=4, life=3, rarity=3):
    strike:
        summon 1 #900211010
```
**真实效果**
皇室护卫随从，4费 4/3。攻击时，召唤1个#900211010（骑士）到战场上。
**原文描述**
攻击时 召唤1个骑士到战场上。
**结论**
通过

---

### 101232010 《骑士王的威望》
**PyAST**
```
card 101232010 "骑士王的威望" (Amulet, clan=皇室护卫, cost=5, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where prop:BaseCost == 1):
        grant_keyword storm to $trigger
    turn_start turn=Self:
        summon 1 #900211010
```
**真实效果**
皇室护卫护符，5费。自己的回合中，每当原始费用为1的随从进入自己的战场时，给予该随从疾驰。自己的回合开始时，召唤1个#900211010（骑士）到战场上。
**原文描述**
每当原始消费为1的随从进入自己的战场时，给予该随从疾驰 效果。 / 自己的回合开始时，召唤1个骑士到战场上。
**结论**
通过

---

### 101232020 《战场最前线》
**PyAST**
```
card 101232020 "战场最前线" (Amulet, clan=皇室护卫, cost=1, rarity=3):
    turn_end turn=Self:
        buff self:board<Follower> Random(1) where has trait 士兵 +1/+0
```
**真实效果**
皇室护卫护符，1费。自己的回合结束时，随机给予1个自己的「士兵」随从+1/+0。
**原文描述**
自己的回合结束时，给予随机1个自己的士兵随从+1/+0效果。
**结论**
通过

---

### 101234010 《军师的妙计》
**PyAST**
```
card 101234010 "军师的妙计" (Spell, clan=皇室护卫, cost=4, rarity=3):
    on_play:
        draw count(self:board<Follower> All)
```
**真实效果**
皇室护卫法术，4费。抽取等同于自己场上随从数量的卡牌。
**原文描述**
抽取与「自己战场上的随从数」等量张数的卡片。
**结论**
通过

---

### 101234020 《亚尔丽妲的号令》
**PyAST**
```
card 101234020 "亚尔丽妲的号令" (Spell, clan=皇室护卫, cost=6, rarity=3):
    on_play:
        summon 1 #900211040
        summon 1 #900211050
```
**真实效果**
皇室护卫法术，6费。召唤1个#900211040（海盗）与1个#900211050（维京战士）到战场上。
**原文描述**
召唤1个海盗与1个维京战士到战场上。
**结论**
通过

---

### 101241010 《海底都市霸主·乙姬》
**PyAST**
```
card 101241010 "海底都市霸主·乙姬" (Follower, clan=皇室护卫, cost=6, atk=3, life=6, rarity=4):
    fanfare:
        summon 5 #90043110
```
**真实效果**
皇室护卫随从，6费 3/6。入场曲：召唤5个#90043110（乙姬近卫队）到战场上（受场上空位上限限制）。
**原文描述**
入场曲 召唤乙姬近卫队到战场上直至随从数上限。（上限为5个）
**结论**
通过

---

### 101241020 《皇家剑士·奥蕾莉亚》
**PyAST**
```
card 101241020 "皇家剑士·奥蕾莉亚" (Follower, clan=皇室护卫, cost=5, atk=2, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        buff $self +count(opponent:board<Follower> All)/+0
        if count(opponent:board<Follower> All) >= 3:
            grant_keyword untouchable to $self
```
**真实效果**
皇室护卫随从，5费 2/6，守护。入场曲：自身获得+（敌方场上随从数）/+0；如果敌方场上随从数≥3，自身获得「无法被能力指定」。
**原文描述**
守护  / 入场曲 依「敌方战场上的随从数」获得+1/+0效果。敌方的随从数如果有3个以上，则会另外获得「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 101241030 《椿》
**PyAST**
```
card 101241030 "椿" (Follower, clan=皇室护卫, cost=6, atk=4, life=3, rarity=4):
    keywords: [ambush]
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 5
        destroy $selected
```
**真实效果**
皇室护卫随从，6费 4/3，潜行。入场曲：指定1个攻击力为5以上的敌方随从并破坏。
**原文描述**
潜行  / 入场曲 破坏1个攻击力为5以上的敌方随从。
**结论**
通过

---

### 101311010 《企鹅魔法师》
**PyAST**
```
card 101311010 "企鹅魔法师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    on_play on(self:hand<Spell> All):
        buff $self +1/+0 [dur=ThisTurn]
```
**真实效果**
巫师随从，2费 2/2。每当自己使用法术卡时，本回合中自身获得+1/+0。
**原文描述**
每当自己使用法术卡时，到回合结束为止获得+1/+0效果。
**结论**
通过

---

### 101311020 《睿智的术士》
**PyAST**
```
card 101311020 "睿智的术士" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1):
    last_words:
        summon 1 #900312010
```
**真实效果**
巫师随从，2费 2/1。谢幕曲：召唤1个#900312010（大地之魔片）到战场上。
**原文描述**
谢幕曲 召唤1个土之魔片到战场上。
**结论**
通过

---

### 101311030 《结界魔法师》
**PyAST**
```
card 101311030 "结界魔法师" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=1):
    keywords: [untouchable]
```
**真实效果**
巫师随从，4费 4/3，无法被能力指定。
**原文描述**
敌方的能力无法指定此卡片。
**结论**
通过

---

### 101311040 《符文守卫》
**PyAST**
```
card 101311040 "符文守卫" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
巫师随从，3费 2/3。入场曲（土之秘术 1）：自身获得+1/+1与守护。
**原文描述**
入场曲 土之秘术 获得+1/+1与守护 效果。
**结论**
通过

---

### 101311050 《金属腕甲治疗师》
**PyAST**
```
card 101311050 "金属腕甲治疗师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    on_play on(self:hand<Spell> All):
        restore 1 life to self:leader
```
**真实效果**
巫师随从，3费 2/3。每当自己使用法术卡时，回复自己主战者1点生命值。
**原文描述**
每当自己使用法术卡时，回复自己的主战者1点生命值。
**结论**
通过

---

### 101311060 《见习炼金术师》
**PyAST**
```
card 101311060 "见习炼金术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        pay earth_sigil(1):
            add_to_hand 1 #900314010
```
**真实效果**
巫师随从，2费 2/2。入场曲（土之秘术 1）：增加1张#900314010（炼金术的代偿）到手牌中。
**原文描述**
入场曲 土之秘术 增加1张守护者炼成术卡片到手牌中。
**结论**
通过

---

### 101311070 《炼金大师》
**PyAST**
```
card 101311070 "炼金大师" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        pay earth_sigil(1):
            add_to_hand 1 #900314010
```
**真实效果**
巫师随从，6费 5/6。入场曲（土之秘术 1）：增加1张#900314010（炼金术的代偿）到手牌中。
**原文描述**
入场曲 土之秘术 增加1张守护者炼成术卡片到手牌中。
**结论**
通过

---

### 101311080 《旋风奇术师》
**PyAST**
```
card 101311080 "旋风奇术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    on_play on(self:hand<Spell> All):
        buff $self +1/+1
```
**真实效果**
巫师随从，5费 4/4。每当自己使用法术卡时，自身获得+1/+1。
**原文描述**
每当自己使用法术卡时，获得+1/+1效果。
**结论**
通过

---

### 101311090 《怨念的魔女》
**PyAST**
```
card 101311090 "怨念的魔女" (Follower, clan=巫师, cost=6, atk=5, life=4, rarity=1):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，6费 5/4。入场曲：给予敌方全体随从1点伤害。
**原文描述**
入场曲 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101311100 《高阶炼金术师》
**PyAST**
```
card 101311100 "高阶炼金术师" (Follower, clan=巫师, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        pay earth_sigil(1):
            restore 5 life to self:leader
```
**真实效果**
巫师随从，4费 2/3。入场曲（土之秘术 1）：回复自己主战者5点生命值。
**原文描述**
入场曲 土之秘术 回复自己的主战者5点生命值。
**结论**
通过

---

### 101312010 《睿智的教诲》
**PyAST**
```
card 101312010 "睿智的教诲" (Amulet, clan=巫师, cost=2, rarity=1):
    fanfare:
        draw 1
```
**真实效果**
巫师护符，2费。入场曲：抽取1张卡牌。
**原文描述**
入场曲 抽取1张卡片。
**结论**
通过

---

### 101312020 《炼金工房》
**PyAST**
```
card 101312020 "炼金工房" (Amulet, clan=巫师, cost=4, rarity=1):
    fanfare:
        summon 1 #900311030
```
**真实效果**
巫师护符，4费。入场曲：召唤1个#900311030（守护者巨像）到战场上。
**原文描述**
入场曲 召唤1个守护者巨像到战场上。
**结论**
通过

---

### 101312030 《初级炼金实验》
**PyAST**
```
card 101312030 "初级炼金实验" (Amulet, clan=巫师, cost=3, rarity=1):
    fanfare:
        summon 1 #900311020
```
**真实效果**
巫师护符，3费。入场曲：召唤1个#900311020（泥尘巨像）到战场上。
**原文描述**
入场曲 召唤1个泥尘巨像到战场上。
**结论**
通过

---

### 101314010 《虹色光辉》
**PyAST**
```
card 101314010 "虹色光辉" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select any:board Choose(1) where ((has kind Follower or has kind Amulet) and prop:Cost <= 2)
        bounce $selected
        draw 1
```
**真实效果**
巫师法术，2费。指定双方战场上1个费用为2以下的随从或护符使其返回手牌，并抽取1张卡牌。
**原文描述**
使1个消费为2以下的随从，或1个消费为2以下的护符回到手牌中，并抽取1张卡片。
**结论**
通过

---

### 101314030 《地裂弹》
**PyAST**
```
card 101314030 "地裂弹" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        pay earth_sigil(1):
            add_to_hand 1 #900314010
```
**真实效果**
巫师法术，4费。指定1个敌方随从给予5点伤害；土之秘术 1：增加1张#900314010（守护者炼成术）到手牌中。
**原文描述**
给予1个敌方的随从5点伤害。 / 土之秘术 增加1张守护者炼成术卡片到手牌中。
**结论**
通过

---

### 101314040 《双壁召唤术》
**PyAST**
```
card 101314040 "双壁召唤术" (Spell, clan=巫师, cost=7, rarity=1):
    on_play:
        summon 2 #900311030
        pay earth_sigil(1):
            buff self:board<Follower> All where base_card_id==900311030 +1/+1
```
**真实效果**
巫师法术，7费。召唤2个#900311030（守护者巨像）到战场上；土之秘术 1：给予自己全体守护者巨像+1/+1。
**原文描述**
召唤2个守护者巨像到战场上。 / 土之秘术 给予自己的守护者巨像全体+1/+1效果。
**结论**
通过

---

### 101321010 《宝石巨像》
**PyAST**
```
card 101321010 "宝石巨像" (Follower, clan=巫师, cost=6, atk=4, life=6, rarity=2):
    keywords: [ward]
    fanfare:
        pay earth_sigil(1):
            grant_keyword untouchable to $self
```
**真实效果**
巫师随从，6费 4/6，守护。入场曲（土之秘术 1）：自身获得「无法被能力指定」。
**原文描述**
守护  / 入场曲 土之秘术 获得「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 101321020 《幻影巫术师》
**PyAST**
```
card 101321020 "幻影巫术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
巫师随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101321030 《创造的魔女·玛吉纱》
**PyAST**
```
card 101321030 "创造的魔女·玛吉纱" (Follower, clan=巫师, cost=6, atk=5, life=4, rarity=2):
    on_play on(self:hand<Spell> All):
        summon 1 #900311020
```
**真实效果**
巫师随从，6费 5/4。每当自己使用法术卡时，召唤1个#900311020（泥尘巨像）到战场上。
**原文描述**
每当自己使用法术卡时，召唤1个泥尘巨像到战场上。
**结论**
通过

---

### 101321040 《精通咒法的女巫》
**PyAST**
```
card 101321040 "精通咒法的女巫" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=2):
```
**真实效果**
巫师随从，2费 2/1，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101321050 《女王·梅芙》
**PyAST**
```
card 101321050 "女王·梅芙" (Follower, clan=巫师, cost=4, atk=4, life=5, rarity=2):
    on_enter on($self):
        grant_counter_ability to followers_locked owner=Self:
            aura:
                grant_keyword cannot_be_played to self:hand<Follower> All
```
**真实效果**
巫师随从，4费 4/5。进入战场时，使自己无法使用手牌中的随从卡（followers_locked 计数器光环）。
**原文描述**
这个随从进入战场时，给予自己的主战者「无法使用自己手牌中的随从卡」效果。此能力在这个随从离场时失效。
**结论**
通过

---

### 101321060 《缚炎女巫》
**PyAST**
```
card 101321060 "缚炎女巫" (Follower, clan=巫师, cost=5, atk=3, life=5, rarity=2):
    on_play on(self:hand<Spell> All):
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，5费 3/5。每当自己使用法术卡时，给予敌方全体随从1点伤害。
**原文描述**
每当自己使用法术卡时，给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101321070 《符文之剑召唤师》
**PyAST**
```
card 101321070 "符文之剑召唤师" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=2):
    fanfare:
        buff $self +1/+1
    on_spellboost:
        buff $self +1/+1
```
**真实效果**
巫师随从，4费 1/1。入场曲：自身获得+1/+1。魔力增幅时自身获得+1/+1。
**原文描述**
入场曲 获得+/+ 效果。 / 魔力增幅 +1/+1
**结论**
通过

---

### 101322010 《炼金术的代价》
**PyAST**
```
card 101322010 "炼金术的代价" (Amulet, clan=巫师, cost=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 2
        banish $selected
```
**真实效果**
巫师护符，3费。入场曲：指定1个生命值为2以下的敌方随从，使其消失。
**原文描述**
入场曲 使1个生命值2以下的敌方随从消失。
**结论**
通过

---

### 101324010 《巨像守护术》
**PyAST**
```
card 101324010 "巨像守护术" (Spell, clan=巫师, cost=5, rarity=2):
    on_play:
        summon 1 #900311030
        pay earth_sigil(1):
            buff self:board<Follower> All where base_card_id==900311030 +2/+2
```
**真实效果**
巫师法术，5费。召唤1个#900311030（守护者巨像）到战场上；土之秘术 1：给予自己全体守护者巨像+2/+2。
**原文描述**
召唤1个守护者巨像到战场上。 / 土之秘术 给予全部自己的守护者巨像+2/+2效果。
**结论**
通过

---

### 101324020 《炼金术的知识》
**PyAST**
```
card 101324020 "炼金术的知识" (Spell, clan=巫师, cost=7, rarity=2):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
巫师法术，7费。给予敌方全体随从3点伤害。
**原文描述**
给予敌方的随从全体3点伤害。
**结论**
通过

---

### 101324030 《实验开始》
**PyAST**
```
card 101324030 "实验开始" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        summon 1 #900312010
```
**真实效果**
巫师法术，1费。召唤1个#900312010（大地之魔片）到战场上。
**原文描述**
召唤1个土之魔片到战场上。
**结论**
通过

---

### 101324040 《魔力积蓄》
**PyAST**
```
card 101324040 "魔力积蓄" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        select self:hand<Card> Choose(1) where has state HasOnSpellboost
        spellboost $selected by 2
        draw 1
```
**真实效果**
巫师法术，3费。指定1张自己手牌中带有魔力增幅效果的卡牌，使其发动2次魔力增幅，并抽取1张卡牌。
**原文描述**
使手牌中1张有魔力增幅 效果的卡片，进行2次魔力增幅， / 并抽取1张卡片。
**结论**
通过

---

### 101324050 《转化的魔法》
**PyAST**
```
card 101324050 "转化的魔法" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                banish $selected
        else:
            transform $selected into #900311020
```
**真实效果**
巫师法术，2费。指定1个敌方随从或护符；若自己场上有土之印，消费1个土之印使其消失，否则将其变身为#900311020（泥尘巨像）。
**原文描述**
使1个敌方的随从或1个敌方的护符变身为泥尘巨像。 / 土之秘术 变身效果转变为使该目标消失。
**结论**
通过

---

### 101331010 《远古炼金术师》
**PyAST**
```
card 101331010 "远古炼金术师" (Follower, clan=巫师, cost=5, atk=2, life=4, rarity=3):
    fanfare:
        pay earth_sigil(1):
            add_to_hand 3 #900314010
```
**真实效果**
巫师随从，5费 2/4。入场曲（土之秘术 1）：增加3张#900314010（守护者炼成术）到手牌中。
**原文描述**
入场曲 土之秘术 增加3张守护者炼成术卡片到手牌中。
**结论**
通过

---

### 101331020 《龙魂契约者》
**PyAST**
```
card 101331020 "龙魂契约者" (Follower, clan=巫师, cost=7, atk=4, life=2, rarity=3):
    on_play on(self:hand<Spell> All):
        summon 1 #900411010
```
**真实效果**
巫师随从，7费 4/2。每当自己使用法术卡时，召唤1个#900411010（龙）到战场上。
**原文描述**
每当自己使用法术卡时，召唤1只飞龙到战场上。
**结论**
通过

---

### 101332010 《魔导力场》
**PyAST**
```
card 101332010 "魔导力场" (Amulet, clan=巫师, cost=5, rarity=3):
    on_play on(self:hand<Spell> All):
        buff self:board<Follower> All +1/+0
```
**真实效果**
巫师护符，5费。每当自己使用法术卡时，给予自己全体随从+1/+0。
**原文描述**
每当自己使用法术卡时，给予自己的随从全体+1/+0效果。
**结论**
通过

---

### 101333010 《诺诺的秘密研究室》
**PyAST**
```
card 101333010 "诺诺的秘密研究室" (Amulet, clan=巫师, cost=7, rarity=3):
    countdown(3)
    fanfare:
        pay earth_sigil(1):
            summon 1 #900311030
    turn_end turn=Self:
        summon 1 #900311030
```
**真实效果**
巫师护符，7费。倒数 3。入场曲（土之秘术 1）：召唤1个#900311030（守护者巨像）到战场上。自己的回合结束时，召唤1个#900311030（守护者巨像）到战场上。
**原文描述**
倒数 3 / 入场曲 土之秘术 召唤1个守护者巨像到战场上。 / 自己的回合结束时，召唤1个守护者巨像到战场上。
**结论**
通过

---

### 101334010 《神秘的礼物》
**PyAST**
```
card 101334010 "神秘的礼物" (Spell, clan=巫师, cost=6, rarity=3):
    on_play:
        draw 1 + ctr:spellboost
```
**真实效果**
巫师法术，6费。抽取（1+魔力增幅次数）张卡牌。
**原文描述**
抽取张卡片 。 / 魔力增幅 +1张
**结论**
通过

---

### 101334020 《次元超越》
**PyAST**
```
card 101334020 "次元超越" (Spell, clan=巫师, cost=20, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        extra_turn 1
```
**真实效果**
巫师法术，20费。魔力增幅时费用-1。使用时获得1个额外回合。
**原文描述**
在本回合结束后，追加1次自己的回合。 / 魔力增幅 消费-1
**结论**
通过

---

### 101334030 《初级诅咒》
**PyAST**
```
card 101334030 "初级诅咒" (Spell, clan=巫师, cost=3, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        add_to_hand 1 #900334010
```
**真实效果**
巫师法术，3费。指定1个敌方随从给予2点伤害，并增加1张#900334010（二级诅咒）到手牌中。
**原文描述**
给予1个敌方的随从2点伤害，并增加1张中级诅咒卡片到手牌中。
**结论**
通过

---

### 101334040 《火焰连锁》
**PyAST**
```
card 101334040 "火焰连锁" (Spell, clan=巫师, cost=4, rarity=3):
    on_play:
        repeat 1 + ctr:spellboost times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师法术，4费。随机给予1个敌方随从1点伤害，此行动进行（1+魔力增幅次数）次。
**原文描述**
给予随机1个敌方的随从1点伤害。此行动将进行次 。 / 魔力增幅 +1次
**结论**
通过

---

### 101334050 《冬之女王的即兴艺术》
**PyAST**
```
card 101334050 "冬之女王的即兴艺术" (Spell, clan=巫师, cost=5, rarity=3):
    on_play:
        transform self:board<Follower> All into #900311010
        transform opponent:board<Follower> All into #900311010
```
**真实效果**
巫师法术，5费。将双方战场上全体随从变身为#900311010（雪人）。
**原文描述**
使双方的随从全体变身为雪人。
**结论**
通过

---

### 101341010 《秘银巨像》
**PyAST**
```
card 101341010 "秘银巨像" (Follower, clan=巫师, cost=9, atk=6, life=7, rarity=4):
    fanfare:
        deal 1 + ctr:spellboost damage to opponent:board<Follower> All
```
**真实效果**
巫师随从，9费 6/7。入场曲：给予敌方全体随从（1+魔力增幅次数）点伤害。
**原文描述**
入场曲 给予敌方的随从全体点伤害 。 / 魔力增幅 +1点伤害
**结论**
通过

---

### 101341020 《默林》
**PyAST**
```
card 101341020 "默林" (Follower, clan=巫师, cost=4, atk=3, life=2, rarity=4):
    fanfare:
        tutor self:deck<Spell> Random(1) where has state HasOnSpellboost
    strike:
        spellboost self:hand All by 1
```
**真实效果**
巫师随从，4费 3/2。入场曲：随机将1张带有魔力增幅效果的法术卡从自己的牌堆抽取到手牌中。攻击时，使自己全部手牌发动1次魔力增幅。
**原文描述**
入场曲 随机将1张有魔力增幅 效果的法术卡，由自己的牌堆抽取到手牌中。 / 攻击时 发动魔力增幅 效果。
**结论**
通过

---

### 101341030 《大召唤师·伊拉斯莫斯》
**PyAST**
```
card 101341030 "大召唤师·伊拉斯莫斯" (Follower, clan=巫师, cost=8, atk=5, life=6, rarity=4):
    turn_end turn=Self:
        deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师随从，8费 5/6。自己的回合结束时，随机给予1个敌方随从5点伤害。
**原文描述**
自己的回合结束时，给予随机的1个敌方随从5点伤害。
**结论**
通过

---

### 101411010 《银白幼龙》
**PyAST**
```
card 101411010 "银白幼龙" (Follower, clan=龙, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if overflow:
            draw 1
```
**真实效果**
龙族随从，1费 1/2。入场曲：如果觉醒状态已发动，抽取1张卡牌。
**原文描述**
入场曲 如果觉醒 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 101411020 《暴岚的巨龙》
**PyAST**
```
card 101411020 "暴岚的巨龙" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
龙族随从，2费 2/1。入场曲：如果觉醒状态已发动，自身获得疾驰。
**原文描述**
入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 101411030 《龙骑士·埃拉》
**PyAST**
```
card 101411030 "龙骑士·埃拉" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=1):
    last_words:
        gain_max_pp 1
```
**真实效果**
龙族随从，3费 2/2。谢幕曲：使自己的PP最大值+1。
**原文描述**
谢幕曲 使自己的PP最大值+1。
**结论**
通过

---

### 101411040 《邪翼双头龙》
**PyAST**
```
card 101411040 "邪翼双头龙" (Follower, clan=龙, cost=3, atk=1, life=4, rarity=1):
    aura:
        if overflow:
            buff $self +3/+0
```
**真实效果**
龙族随从，3费 1/4。常驻光环：如果觉醒状态已发动，自身获得+3/+0。
**原文描述**
如果觉醒 状态已发动，则会获得+3/+0效果。
**结论**
通过

---

### 101411050 《闪光魔弹翼龙》
**PyAST**
```
card 101411050 "闪光魔弹翼龙" (Follower, clan=龙, cost=4, atk=4, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
龙族随从，4费 4/2。入场曲：指定1个敌方随从给予1点伤害。
**原文描述**
入场曲 给予1个敌方的随从1点伤害。
**结论**
通过

---

### 101411060 《沙暴龙》
**PyAST**
```
card 101411060 "沙暴龙" (Follower, clan=龙, cost=2, atk=1, life=4, rarity=1):
```
**真实效果**
龙族随从，2费 1/4，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101411070 《海剑龙》
**PyAST**
```
card 101411070 "海剑龙" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
龙族随从，5费 4/4。入场曲：如果觉醒状态已发动，自身获得疾驰。
**原文描述**
入场曲 如果觉醒 状态已发动，则会获得疾驰 效果。
**结论**
通过

---

### 101411080 《闇骸龙》
**PyAST**
```
card 101411080 "闇骸龙" (Follower, clan=龙, cost=7, atk=4, life=7, rarity=1):
    strike:
        buff $self +4/+0 [dur=ThisTurn]
```
**真实效果**
龙族随从，7费 4/7。攻击时，本回合中自身获得+4/+0。
**原文描述**
攻击时 到回合结束为止，获得+4/+0效果。
**结论**
通过

---

### 101411090 《地狱炎龙》
**PyAST**
```
card 101411090 "地狱炎龙" (Follower, clan=龙, cost=8, atk=8, life=8, rarity=1):
```
**真实效果**
龙族随从，8费 8/8，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101411100 《大鹏鸟》
**PyAST**
```
card 101411100 "大鹏鸟" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=1):
    strike:
        buff $self +2/+0 [dur=ThisTurn]
```
**真实效果**
龙族随从，3费 2/2。攻击时，本回合中自身获得+2/+0。
**原文描述**
攻击时 到回合结束为止，获得+2/+0效果。
**结论**
通过

---

### 101411110 《火焰蜥蜴》
**PyAST**
```
card 101411110 "火焰蜥蜴" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
龙族随从，2费 2/1。入场曲：指定1个敌方随从给予1点伤害。
**原文描述**
入场曲 给予1个敌方的随从1点伤害。
**结论**
通过

---

### 101411120 《圣白龙》
**PyAST**
```
card 101411120 "圣白龙" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=1):
    keywords: [not_be_attacked]
```
**真实效果**
龙族随从，3费 2/2，无法被攻击。
**原文描述**
无法对这个随从进行攻击。
**结论**
通过

---

### 101411130 《急冻的魔龙》
**PyAST**
```
card 101411130 "急冻的魔龙" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
龙族随从，7费 5/5。入场曲：给予双方战场上其他全体随从1点伤害。
**原文描述**
入场曲 给予其他的随从全体1点伤害。
**结论**
通过

---

### 101414010 《龙之翼击》
**PyAST**
```
card 101414010 "龙之翼击" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        deal 1 damage to any:board<Follower> All
```
**真实效果**
龙族法术，2费。给予双方全体随从1点伤害。
**原文描述**
给予双方的随从全体1点伤害。
**结论**
通过

---

### 101414020 《龙之咆哮》
**PyAST**
```
card 101414020 "龙之咆哮" (Spell, clan=龙, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal maxof prop:Attack (self:board<Follower> All) damage to $selected
```
**真实效果**
龙族法术，3费。指定1个敌方随从，给予等同于自己场上随从最大攻击力的伤害。
**原文描述**
给予1个敌方的随从与「自己战场上的随从中最高攻击力值」等量的伤害。
**结论**
通过

---

### 101414030 《龙之力》
**PyAST**
```
card 101414030 "龙之力" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        if overflow:
            buff $selected +3/+3
        else:
            buff $selected +2/+2
```
**真实效果**
龙族法术，4费。指定1个自己的随从，如果觉醒状态已发动则给予+3/+3，否则给予+2/+2。
**原文描述**
给予1个自己的随从+2/+2效果。 / 如果觉醒 状态已发动，则会由原本的+2/+2转变为+3/+3。
**结论**
通过

---

### 101414040 《狂野追击》
**PyAST**
```
card 101414040 "狂野追击" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where is Damaged
        destroy $selected
```
**真实效果**
龙族法术，2费。指定1个已受到伤害的敌方随从并破坏。
**原文描述**
破坏1个已受到伤害的敌方随从。
**结论**
通过

---

### 101421010 《龙人公主》
**PyAST**
```
card 101421010 "龙人公主" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if overflow:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
龙族随从，3费 2/2。入场曲：如果觉醒状态已发动，指定1个敌方随从给予3点伤害。
**原文描述**
入场曲 如果觉醒 状态已发动，则会给予1个敌方的随从3点伤害。
**结论**
通过

---

### 101421020 《死亡收割者》
**PyAST**
```
card 101421020 "死亡收割者" (Follower, clan=龙, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
龙族随从，4费 3/4。入场曲：如果觉醒状态已发动，自身获得+1/+1与守护。
**原文描述**
入场曲 如果觉醒 状态已发动，则会获得+1/+1与守护 效果。
**结论**
通过

---

### 101421030 《天龙之女·艾琪卡》
**PyAST**
```
card 101421030 "天龙之女·艾琪卡" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
龙族随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101421040 《利维坦》
**PyAST**
```
card 101421040 "利维坦" (Follower, clan=龙, cost=4, atk=6, life=5, rarity=2):
    on_enter turn=Self on($self):
        if ctr:max_pp < 7:
            grant_keyword cannot_attack to $self
    turn_start turn=Self:
        if ctr:max_pp < 7:
            grant_keyword cannot_attack to $self
        else:
            remove_keyword cannot_attack from $self
```
**真实效果**
龙族随从，4费 6/5。进入战场时及自己的回合开始时，如果觉醒状态未发动（PP最大值＜7），自身获得无法攻击；否则移除无法攻击。
**原文描述**
如果觉醒 状态未发动，则这个随从无法进行攻击。
**结论**
通过

---

### 101421050 《雷霆之贝西摩斯》
**PyAST**
```
card 101421050 "雷霆之贝西摩斯" (Follower, clan=龙, cost=5, atk=6, life=6, rarity=2):
    last_words:
        deal 2 damage to self:board<Follower> All
        deal 2 damage to self:leader
```
**真实效果**
龙族随从，5费 6/6。谢幕曲：给予自己全体随从与自己主战者各2点伤害。
**原文描述**
谢幕曲 给予自己的主战者与自己的随从全体2点伤害。
**结论**
通过

---

### 101421060 《恶魔龙骑士》
**PyAST**
```
card 101421060 "恶魔龙骑士" (Follower, clan=龙, cost=6, atk=5, life=3, rarity=2):
    fanfare:
        select opponent:board<Amulet> Choose(1)
        destroy $selected
```
**真实效果**
龙族随从，6费 5/3。入场曲：指定1个敌方护符并破坏。
**原文描述**
入场曲 破坏1个敌方的护符。
**结论**
通过

---

### 101421070 《神龙》
**PyAST**
```
card 101421070 "神龙" (Follower, clan=龙, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 2
```
**真实效果**
龙族随从，7费 5/6。入场曲：舍弃自己手牌中费用最低的1张卡牌，并抽取2张卡牌。
**原文描述**
入场曲 随机舍弃1张手牌中消费最低的卡片，并抽取2张卡片。
**结论**
通过

---

### 101421080 《被封印的古代巨龙》
**PyAST**
```
card 101421080 "被封印的古代巨龙" (Follower, clan=龙, cost=3, atk=4, life=3, rarity=2):
    keywords: [ward, cannot_attack]
```
**真实效果**
龙族随从，3费 4/3，守护、无法攻击。
**原文描述**
守护  / 这随从无法进行攻击。
**结论**
通过

---

### 101421090 《王牌龙骑士》
**PyAST**
```
card 101421090 "王牌龙骑士" (Follower, clan=龙, cost=3, atk=0, life=3, rarity=2):
    fanfare:
        buff $self +maxof prop:Attack(self:board<Follower> other All)/+0
```
**真实效果**
龙族随从，3费 0/3。入场曲：自身获得+（自己其他随从的最大攻击力）/+0。
**原文描述**
入场曲 依「自己的随从中最大攻击力值」获得+1/+0效果。
**结论**
通过

---

### 101421100 《迷雾巨龙》
**PyAST**
```
card 101421100 "迷雾巨龙" (Follower, clan=龙, cost=6, atk=4, life=3, rarity=2):
    keywords: [not_be_attacked]
```
**真实效果**
龙族随从，6费 4/3，无法被攻击。
**原文描述**
无法对这个随从进行攻击。
**结论**
通过

---

### 101422010 《黄金龙的巢穴》
**PyAST**
```
card 101422010 "黄金龙的巢穴" (Amulet, clan=龙, cost=2, rarity=2):
    turn_end turn=Self:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 1
```
**真实效果**
龙族护符，2费。自己的回合结束时，舍弃自己手牌中费用最低的1张卡牌，并抽取1张卡牌。
**原文描述**
自己的回合结束时，随机舍弃1张手牌中消费最低的卡片，并抽取1张卡片。
**结论**
通过

---

### 101424010 《龙之传令》
**PyAST**
```
card 101424010 "龙之传令" (Spell, clan=龙, cost=2, rarity=2):
    on_play:
        tutor self:deck Random(1) where prop:Cost >= 5
        reduce_cost $selected by 1
```
**真实效果**
龙族法术，2费。随机将1张费用为5以上的卡牌从自己的牌堆抽取到手牌中，并使其费用-1。
**原文描述**
随机将1张消费为5以上的卡片，由自己的牌堆抽取到手牌中，并使其消费-1。
**结论**
通过

---

### 101424020 《龙化秘术》
**PyAST**
```
card 101424020 "龙化秘术" (Spell, clan=龙, cost=4, rarity=2):
    on_play:
        select any:board<Follower> Choose(1)
        transform $selected into #900411010
```
**真实效果**
龙族法术，4费。指定双方战场上1个随从，将其变身为#900411010（龙）。
**原文描述**
使1个自己或敌方的随从变身为飞龙。
**结论**
通过

---

### 101431010 《龙人织术师》
**PyAST**
```
card 101431010 "龙人织术师" (Follower, clan=龙, cost=2, atk=1, life=2, rarity=3):
    keywords: [not_be_attacked]
    strike:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 1
```
**真实效果**
龙族随从，2费 1/2，无法被攻击。攻击时，舍弃自己手牌中费用最低的1张卡牌，并抽取1张卡牌。
**原文描述**
无法对这个随从进行攻击。 / 攻击时 随机舍弃1张手牌中消费最低的卡片，并抽取1张卡片。
**结论**
通过

---

### 101431020 《创世龙》
**PyAST**
```
card 101431020 "创世龙" (Follower, clan=龙, cost=10, atk=7, life=9, rarity=3):
    keywords: [storm]
```
**真实效果**
龙族随从，10费 7/9，疾驰。
**原文描述**
疾驰
**结论**
通过

---

### 101431030 《绯天炎龙骑兵》
**PyAST**
```
card 101431030 "绯天炎龙骑兵" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        select self:hand Choose(1)
        reduce_cost $selected by 2
```
**真实效果**
龙族随从，6费 5/5。入场曲：指定自己手牌中1张卡牌，使其费用-2。
**原文描述**
入场曲 使1张手牌中的卡片消费-2。
**结论**
通过

---

### 101431040 《半龙人魔法师》
**PyAST**
```
card 101431040 "半龙人魔法师" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    turn_start turn=Self:
        if overflow:
            transform $self into #900411020
```
**真实效果**
龙族随从，2费 2/2。自己的回合开始时，如果觉醒状态已发动，将自身变身为#900411020（飞龙）。
**原文描述**
如果觉醒 状态已发动，自己的回合开始时，变身为风暴巨龙。
**结论**
通过

---

### 101431050 《宝石龙》
**PyAST**
```
card 101431050 "宝石龙" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
龙族随从，7费 5/5。入场曲：指定1个敌方战场上的随从或护符并破坏。
**原文描述**
入场曲 破坏1个敌方的随从或1个敌方的护符。
**结论**
通过

---

### 101431060 《海德拉》
**PyAST**
```
card 101431060 "海德拉" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=3):
    keywords: [max_attacks_per_turn(2)]
```
**真实效果**
龙族随从，7费 5/5，1回合中可进行2次攻击。
**原文描述**
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 101431070 《死雾魔龙》
**PyAST**
```
card 101431070 "死雾魔龙" (Follower, clan=龙, cost=4, atk=2, life=2, rarity=3):
    keywords: [not_be_attacked]
    turn_start turn=Self:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
龙族随从，4费 2/2，无法被攻击。自己的回合开始时，给予双方战场上其他全体随从1点伤害。
**原文描述**
无法对这个随从进行攻击。 / 自己的回合开始时，给予其他的随从全体1点伤害。
**结论**
通过

---

### 101432010 《龙化之塔》
**PyAST**
```
card 101432010 "龙化之塔" (Amulet, clan=龙, cost=6, rarity=3):
    turn_end turn=Self:
        transform self:board<Follower> Random(1) where prop:Cost <= 3 into #900411010
```
**真实效果**
龙族护符，6费。自己的回合结束时，随机将1个自己费用为3以下的随从变身为#900411010（龙）。
**原文描述**
自己的回合结束时，随机使1个自己消费为3以下的随从变身为飞龙。
**结论**
通过

---

### 101432020 《凤凰的庭园》
**PyAST**
```
card 101432020 "凤凰的庭园" (Amulet, clan=龙, cost=5, rarity=3):
    fanfare:
        halve_cost self:hand All
        halve_cost opponent:hand All
    on_add_to_hand on(any:hand All):
        halve_cost $trigger
```
**真实效果**
龙族护符，5费。入场曲：使双方全部手牌的费用减半。每当卡牌加入双方手牌时，使该卡牌的费用减半。
**原文描述**
入场曲 双方的手牌中全部卡片的消费减少为一半（小数点后无条件进位）。 / 每当有卡片增加到双方的手牌中时，该卡片的消费减少为一半（小数点后无条件进位）。
**结论**
通过

---

### 101441010 《法夫纳》
**PyAST**
```
card 101441010 "法夫纳" (Follower, clan=龙, cost=9, atk=8, life=10, rarity=4):
    fanfare:
        deal 2 damage to any:board<Follower> other All
```
**真实效果**
龙族随从，9费 8/10。入场曲：给予双方战场上其他全体随从2点伤害。
**原文描述**
入场曲 给予其他的随从全体2点伤害。
**结论**
通过

---

### 101441020 《黑龙骑士·法露特》
**PyAST**
```
card 101441020 "黑龙骑士·法露特" (Follower, clan=龙, cost=6, atk=5, life=1, rarity=4):
    keywords: [storm]
    fanfare:
        if overflow:
            grant_keyword not_be_attacked to $self
```
**真实效果**
龙族随从，6费 5/1，疾驰。入场曲：如果觉醒状态已发动，自身获得「无法被攻击」。
**原文描述**
疾驰  / 如果觉醒 状态已发动，则无法对这个随从进行攻击。
**结论**
通过

---

### 101441030 《吉尔尼特拉》
**PyAST**
```
card 101441030 "吉尔尼特拉" (Follower, clan=龙, cost=8, atk=3, life=1, rarity=4):
    keywords: [storm]
    fanfare:
        summon 1 #900411010
```
**真实效果**
龙族随从，8费 3/1，疾驰。入场曲：召唤1个#900411010（龙）到战场上。
**原文描述**
疾驰  / 入场曲 召唤1只飞龙到战场上。
**结论**
通过

---

### 101511010 《骷骨巨蛇》
**PyAST**
```
card 101511010 "骷骨巨蛇" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        pay shadow(4):
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
死灵术士随从，2费 1/3。入场曲（死灵术 4）：自身获得+1/+1与守护。
**原文描述**
入场曲 死灵术 4； 获得+1/+1与守护 效果。
**结论**
通过

---

### 101511020 《亡骨寡妇》
**PyAST**
```
card 101511020 "亡骨寡妇" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=1):
    last_words:
        draw 1
```
**真实效果**
死灵术士随从，2费 1/2。谢幕曲：抽取1张卡牌。
**原文描述**
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 101511030 《不散的阴魂》
**PyAST**
```
card 101511030 "不散的阴魂" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    keywords: [ambush]
```
**真实效果**
死灵术士随从，3费 2/3，潜行。
**原文描述**
潜行
**结论**
通过

---

### 101511040 《兔灵邪法师》
**PyAST**
```
card 101511040 "兔灵邪法师" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
死灵术士随从，3费 3/2。谢幕曲：给予敌方主战者2点伤害。
**原文描述**
谢幕曲 给予敌方的主战者2点伤害。
**结论**
通过

---

### 101511050 《骷髅骑士》
**PyAST**
```
card 101511050 "骷髅骑士" (Follower, clan=死灵术士, cost=3, atk=3, life=1, rarity=1):
    last_words:
        summon 1 #900511010
```
**真实效果**
死灵术士随从，3费 3/1。谢幕曲：召唤1个#900511010（骸骨士兵）到战场上。
**原文描述**
谢幕曲 召唤1个骷髅士兵到战场上。
**结论**
通过

---

### 101511060 《尸鬼》
**PyAST**
```
card 101511060 "尸鬼" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    on_destroy on(self:board<Follower> other All):
        deal 1 damage to opponent:leader
```
**真实效果**
死灵术士随从，2费 2/1。每当自己的其他随从被破坏时，给予敌方主战者1点伤害。
**原文描述**
每当自己的其他随从被破坏时，给予敌方的主战者1点伤害。
**结论**
通过

---

### 101511070 《巨镰骷髅兵》
**PyAST**
```
card 101511070 "巨镰骷髅兵" (Follower, clan=死灵术士, cost=7, atk=5, life=4, rarity=1):
    fanfare:
        pay shadow(4):
            deal 4 damage to opponent:leader
```
**真实效果**
死灵术士随从，7费 5/4。入场曲（死灵术 4）：给予敌方主战者4点伤害。
**原文描述**
入场曲 死灵术 4； 给予敌方的主战者4点伤害。
**结论**
通过

---

### 101511080 《噬魂魔》
**PyAST**
```
card 101511080 "噬魂魔" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=1):
    on_destroy on(self:board<Follower> other All):
        restore 2 life to self:leader
```
**真实效果**
死灵术士随从，5费 4/5。每当自己的其他随从被破坏时，回复自己主战者2点生命值。
**原文描述**
每当自己的其他随从被破坏时，回复自己的主战者2点生命值。
**结论**
通过

---

### 101511090 《骷髅狂战士》
**PyAST**
```
card 101511090 "骷髅狂战士" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    turn_end turn=Self:
        gain_shadows 1
```
**真实效果**
死灵术士随从，3费 3/2。自己的回合结束时，自己的墓场+1。
**原文描述**
自己的回合结束时，自己的墓场+1。
**结论**
通过

---

### 101511100 《奥迦斯》
**PyAST**
```
card 101511100 "奥迦斯" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=1):
    fanfare:
        pay shadow(4):
            restore 4 life to self:leader
```
**真实效果**
死灵术士随从，7费 6/6。入场曲（死灵术 4）：回复自己主战者4点生命值。
**原文描述**
入场曲 死灵术 4； 回复自己的主战者4点生命值。
**结论**
通过

---

### 101511110 《小木乃伊》
**PyAST**
```
card 101511110 "小木乃伊" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        pay shadow(4):
            grant_keyword storm to $self
```
**真实效果**
死灵术士随从，2费 2/2。入场曲（死灵术 4）：自身获得疾驰。
**原文描述**
入场曲 死灵术 4； 获得疾驰 效果。
**结论**
通过

---

### 101511120 《骸骨兽》
**PyAST**
```
card 101511120 "骸骨兽" (Follower, clan=死灵术士, cost=1, atk=1, life=2, rarity=1):
    last_words:
        gain_shadows 1
```
**真实效果**
死灵术士随从，1费 1/2。谢幕曲：自己的墓场+1。
**原文描述**
谢幕曲 自己的墓场+1。
**结论**
通过

---

### 101511130 《罪恶信使》
**PyAST**
```
card 101511130 "罪恶信使" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=1):
    on_destroy on(self:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
死灵术士随从，4费 3/4。每当自己的其他随从被破坏时，自身获得+1/+0。
**原文描述**
每当自己的其他随从被破坏时，获得+1/+0效果。
**结论**
通过

---

### 101514020 《死亡捷径》
**PyAST**
```
card 101514020 "死亡捷径" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
死灵术士法术，2费。指定1个自己的随从，给予必杀。
**原文描述**
给予1个自己的随从必杀 效果。
**结论**
通过

---

### 101514030 《灵魂狩猎》
**PyAST**
```
card 101514030 "灵魂狩猎" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        gain_shadows 1
```
**真实效果**
死灵术士法术，3费。指定1个敌方随从给予3点伤害，并使自己的墓场+1。
**原文描述**
给予1个敌方的随从3点伤害， / 并使自己的墓场+1。
**结论**
通过

---

### 101514040 《不洁重生》
**PyAST**
```
card 101514040 "不洁重生" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        summon 1 #900511040
```
**真实效果**
死灵术士法术，3费。指定1个自己的随从破坏，并召唤1个#900511040（巫妖）到战场上。
**原文描述**
破坏1个自己的随从，并召唤1个巫妖到战场上。
**结论**
通过

---

### 101521010 《骷髅战将》
**PyAST**
```
card 101521010 "骷髅战将" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        pay shadow(1):
            buff $self +1/+1
```
**真实效果**
死灵术士随从，1费 1/1。入场曲（死灵术 1）：自身获得+1/+1。
**原文描述**
入场曲 死灵术 1； 获得+1/+1效果。
**结论**
通过

---

### 101521020 《闇命未亡人》
**PyAST**
```
card 101521020 "闇命未亡人" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        pay shadow(6):
            buff $self +2/+2
```
**真实效果**
死灵术士随从，2费 2/2。入场曲（死灵术 6）：自身获得+2/+2。
**原文描述**
入场曲 死灵术 6； 获得+2/+2效果。
**结论**
通过

---

### 101521030 《死灵使者》
**PyAST**
```
card 101521030 "死灵使者" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    last_words:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
死灵术士随从，3费 2/2。谢幕曲：给予敌方全体随从1点伤害。
**原文描述**
谢幕曲 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101521040 《战魂骑士》
**PyAST**
```
card 101521040 "战魂骑士" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        pay shadow(6):
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
死灵术士随从，4费 4/3。入场曲（死灵术 6）：指定1个敌方随从给予4点伤害。
**原文描述**
入场曲 死灵术 6； 给予1个敌方的随从4点伤害。
**结论**
通过

---

### 101521050 《魔神法师》
**PyAST**
```
card 101521050 "魔神法师" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        pay shadow(4):
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
死灵术士随从，3费 2/2。入场曲（死灵术 4）：指定1个敌方护符并破坏。
**原文描述**
入场曲 死灵术 4； 破坏1个敌方的护符。
**结论**
通过

---

### 101521060 《闇魂暴食者》
**PyAST**
```
card 101521060 "闇魂暴食者" (Follower, clan=死灵术士, cost=5, atk=2, life=5, rarity=2):
    keywords: [bane]
```
**真实效果**
死灵术士随从，5费 2/5，必杀。
**原文描述**
必杀
**结论**
通过

---

### 101521070 《死者之都女王》
**PyAST**
```
card 101521070 "死者之都女王" (Follower, clan=死灵术士, cost=6, atk=5, life=4, rarity=2):
    on_destroy on(self:board<Follower> other All):
        draw 1
```
**真实效果**
死灵术士随从，6费 5/4。每当自己的其他随从被破坏时，抽取1张卡牌。
**原文描述**
每当自己的其他随从被破坏时，抽取1张卡片。
**结论**
通过

---

### 101521080 《求魂亡灵》
**PyAST**
```
card 101521080 "求魂亡灵" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        pay shadow(4):
            buff $self +1/+1
            grant_keyword ambush to $self
```
**真实效果**
死灵术士随从，5费 4/4。入场曲（死灵术 4）：自身获得+1/+1与潜行。
**原文描述**
入场曲 死灵术 4； 获得+1/+1与潜行 效果。
**结论**
通过

---

### 101521090 《灵魂收割者》
**PyAST**
```
card 101521090 "灵魂收割者" (Follower, clan=死灵术士, cost=8, atk=4, life=7, rarity=2):
    keywords: [ward, bane]
```
**真实效果**
死灵术士随从，8费 4/7，守护、必杀。
**原文描述**
守护  / 必杀
**结论**
通过

---

### 101521100 《杜拉汉》
**PyAST**
```
card 101521100 "杜拉汉" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2):
```
**真实效果**
死灵术士随从，5费 4/5，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101522010 《集体埋葬地》
**PyAST**
```
card 101522010 "集体埋葬地" (Amulet, clan=死灵术士, cost=1, rarity=2):
    turn_end turn=Self:
        gain_shadows 1
```
**真实效果**
死灵术士护符，1费。自己的回合结束时，自己的墓场+1。
**原文描述**
自己的回合结束时，自己的墓场+1。
**结论**
通过

---

### 101524010 《重生的咒印》
**PyAST**
```
card 101524010 "重生的咒印" (Spell, clan=死灵术士, cost=4, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+0
        grant_ability to $selected:
            last_words:
                summon 1 #900511030
```
**真实效果**
死灵术士法术，4费。指定1个自己的随从，给予+2/+0与「谢幕曲：召唤1个#900511030（僵尸）到战场上」。
**原文描述**
给予1个自己的随从+2/+0与「谢幕曲 召唤1个僵尸到战场上」效果。
**结论**
通过

---

### 101524020 《灵体化》
**PyAST**
```
card 101524020 "灵体化" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword ignore_guard to $selected
        pay shadow(4):
            buff $selected +2/+0
```
**真实效果**
死灵术士法术，2费。指定1个自己的随从，给予「无视守护效果进行攻击」；死灵术 4：再给予该随从+2/+0。
**原文描述**
给予1个自己的随从「可无视守护 效果进行攻击」能力。 / 死灵术 4； 给予该随从+2/+0效果。
**结论**
通过

---

### 101531010 《尸鬼之王》
**PyAST**
```
card 101531010 "尸鬼之王" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        pay shadow(4):
            buff $self +1/+1
            grant_keyword ward to $self
            grant_keyword bane to $self
```
**真实效果**
死灵术士随从，4费 3/4。入场曲（死灵术 4）：自身获得+1/+1、守护与必杀。
**原文描述**
入场曲 死灵术 4； 获得+1/+1与守护 及必杀 效果。
**结论**
通过

---

### 101531020 《巫妖女士》
**PyAST**
```
card 101531020 "巫妖女士" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        pay shadow(6):
            grant_keyword bane to self:board<Follower> All
```
**真实效果**
死灵术士随从，3费 2/3。入场曲（死灵术 6）：给予自己全体随从必杀。
**原文描述**
入场曲 死灵术 6； 给予自己的随从全体必杀 效果。
**结论**
通过

---

### 101531030 《幻魔龙》
**PyAST**
```
card 101531030 "幻魔龙" (Follower, clan=死灵术士, cost=4, atk=4, life=1, rarity=3):
    on_destroy on(self:board<Follower> other All):
        grant_keyword ambush to $self
```
**真实效果**
死灵术士随从，4费 4/1。每当自己的其他随从被破坏时，自身获得潜行。
**原文描述**
每当自己的其他随从被破坏时，获得潜行 效果。
**结论**
通过

---

### 101531040 《死亡暴君》
**PyAST**
```
card 101531040 "死亡暴君" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=3):
    keywords: [storm]
    fanfare:
        pay shadow(20):
            buff $self +10/+10
```
**真实效果**
死灵术士随从，6费 3/3，疾驰。入场曲（死灵术 20）：自身获得+10/+10。
**原文描述**
疾驰  / 入场曲 死灵术 20； 获得+10/+10效果。
**结论**
通过

---

### 101531050 《不死斗士·莫迪凯》
**PyAST**
```
card 101531050 "不死斗士·莫迪凯" (Follower, clan=死灵术士, cost=8, atk=5, life=5, rarity=3):
    last_words:
        summon 1 #101531050
```
**真实效果**
死灵术士随从，8费 5/5。谢幕曲：召唤1个#101531050（不死斗士·莫迪凯）到战场上。
**原文描述**
谢幕曲 召唤1个不死斗士·莫迪凯到战场上。
**结论**
通过

---

### 101532010 《恶灵的飨宴》
**PyAST**
```
card 101532010 "恶灵的飨宴" (Amulet, clan=死灵术士, cost=1, rarity=3):
    on_necromancy turn=Self on(self:leader):
        summon 1 #900511020
```
**真实效果**
死灵术士护符，1费。自己的回合中，每当自己发动死灵术时，召唤1个#900511020（怨灵）到战场上。
**原文描述**
每当自己发动死灵术 时，召唤1个怨灵到战场上。
**结论**
通过

---

### 101534010 《幻影之啸》
**PyAST**
```
card 101534010 "幻影之啸" (Spell, clan=死灵术士, cost=4, rarity=3):
    on_play:
        repeat 5 times:
            if ctr:shadow >= 1:
                pay shadow(1):
                    summon 1 #900511020
```
**真实效果**
死灵术士法术，4费。重复5次：如果墓场≥1，消费1墓场召唤1个#900511020（怨灵）到战场上。
**原文描述**
「死灵术 1； 召唤1个怨灵到战场上」重复此动作直至随从数上限或墓场卡片耗尽。（上限为5个）
**结论**
通过

---

### 101534020 《腐坏飓风》
**PyAST**
```
card 101534020 "腐坏飓风" (Spell, clan=死灵术士, cost=3, rarity=3):
    on_play:
        if ctr:shadow >= 6:
            pay shadow(6):
                deal 3 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
死灵术士法术，3费。若墓场≥6则消费6墓场给予敌方全体随从3点伤害，否则给予1点伤害。
**原文描述**
给予敌方的随从全体1点伤害。 / 死灵术 6； 原本的1点伤害转变为3点伤害。
**结论**
通过

---

### 101534030 《死亡祝福》
**PyAST**
```
card 101534030 "死亡祝福" (Spell, clan=死灵术士, cost=6, rarity=3):
    on_play:
        summon 3 #900511030
        pay shadow(6):
            buff self:board<Follower> All where base_card_id==900511030 +0/+1
            grant_keyword ward to self:board<Follower> All where base_card_id==900511030
```
**真实效果**
死灵术士法术，6费。召唤3个#900511030（僵尸）到战场上；死灵术 6：给予自己全体僵尸+0/+1与守护。
**原文描述**
召唤3个僵尸到战场上。 / 死灵术 6； 给予自己的僵尸全体+0/+1与守护 效果。
**结论**
通过

---

### 101541010 《凯尔贝洛斯》
**PyAST**
```
card 101541010 "凯尔贝洛斯" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900544010
        add_to_hand 1 #900544020
```
**真实效果**
死灵术士随从，5费 3/3。入场曲：增加1张#900544010（咪咪）与1张#900544020（可可）到手牌中。
**原文描述**
入场曲 增加米米与可可卡片各1张到手牌中。
**结论**
通过

---

### 101541020 《骨骸王》
**PyAST**
```
card 101541020 "骨骸王" (Follower, clan=死灵术士, cost=9, atk=8, life=8, rarity=4):
    aura zone=Hand:
        if count(self:board All) >= 4:
            reduce_cost $self by 8
    fanfare:
        if count(self:board<Follower> other All) + count(self:board<Amulet> All) == 4:
            destroy self:board other All
```
**真实效果**
死灵术士随从，9费 8/8。手牌光环：如果自己战场上的卡牌数≥4，自身费用-8（即变为1费）。入场曲：如果自己战场上的其他随从与护符合计为4个，破坏自己战场上的其他全部卡牌。
**原文描述**
如果自己的战场上卡片有4张以上，则使自己手牌中的这张卡片消费 -8。 / 入场曲 如果自己战场上的其他卡片张数为4张，则会破坏全部自己战场上的其他卡片。
**结论**
通过

---

### 101541030 《普鲁托》
**PyAST**
```
card 101541030 "普鲁托" (Follower, clan=死灵术士, cost=8, atk=1, life=1, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $self +prop:Attack($selected)/+prop:Life($selected)
        destroy $selected
```
**真实效果**
死灵术士随从，8费 1/1。入场曲：指定1个敌方随从，自身获得等同于该随从攻击力/生命值的+X/+Y，并破坏该随从。
**原文描述**
入场曲 破坏1个敌方的随从，并将该随从的攻击力/生命值附加至这个随从的既有攻击力/生命值。
**结论**
通过

---

### 101611010 《莉莉姆》
**PyAST**
```
card 101611010 "莉莉姆" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=1):
    strike:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
```
**真实效果**
吸血鬼随从，2费 2/1。攻击时，给予双方主战者各1点伤害。
**原文描述**
攻击时 给予双方的主战者各1点伤害。
**结论**
通过

---

### 101611020 《毒牙眼镜蛇》
**PyAST**
```
card 101611020 "毒牙眼镜蛇" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword bane to $self
```
**真实效果**
吸血鬼随从，2费 1/3。入场曲：如果复仇状态已发动，自身获得必杀。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得必杀 效果。
**结论**
通过

---

### 101611030 《雨魔》
**PyAST**
```
card 101611030 "雨魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            draw 1
```
**真实效果**
吸血鬼随从，2费 2/1。入场曲：如果复仇状态已发动，抽取1张卡牌。
**原文描述**
入场曲 如果复仇 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 101611040 《影魔》
**PyAST**
```
card 101611040 "影魔" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
```
**真实效果**
吸血鬼随从，1费 1/2。入场曲：给予双方主战者各1点伤害。
**原文描述**
入场曲 给予双方的主战者各1点伤害。
**结论**
通过

---

### 101611050 《嗜血魔狼》
**PyAST**
```
card 101611050 "嗜血魔狼" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=1):
    keywords: [storm]
    fanfare:
        deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，2费 2/1，疾驰。入场曲：给予自己主战者2点伤害。
**原文描述**
疾驰  / 入场曲 给予自己的主战者2点伤害。
**结论**
通过

---

### 101611060 《金属的石像鬼》
**PyAST**
```
card 101611060 "金属的石像鬼" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
吸血鬼随从，3费 2/3。入场曲：如果复仇状态已发动，自身获得+1/+0与守护。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+1/+0与守护 效果。
**结论**
通过

---

### 101611070 《小恶魔》
**PyAST**
```
card 101611070 "小恶魔" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        summon 1 #900611010
```
**真实效果**
吸血鬼随从，3费 2/1。入场曲：召唤1个#900611010（丛林蝙蝠）到战场上。
**原文描述**
入场曲 召唤1只丛林蝙蝠到战场上。
**结论**
通过

---

### 101611080 《狂怒的巨人》
**PyAST**
```
card 101611080 "狂怒的巨人" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
```
**真实效果**
吸血鬼随从，4费 3/4。入场曲：如果复仇状态已发动，自身获得+2/+0。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+2/+0效果。
**结论**
通过

---

### 101611090 《野蛮的恶魔》
**PyAST**
```
card 101611090 "野蛮的恶魔" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=1):
    strike:
        deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，4费 4/4。攻击时，给予自己主战者2点伤害。
**原文描述**
攻击时 给予自己的主战者2点伤害。
**结论**
通过

---

### 101611100 《强欲的魔兽》
**PyAST**
```
card 101611100 "强欲的魔兽" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword drain to $self
```
**真实效果**
吸血鬼随从，5费 4/4。入场曲：如果复仇状态已发动，自身获得吸血。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得吸血 效果。
**结论**
通过

---

### 101611110 《魔掌暗杀者》
**PyAST**
```
card 101611110 "魔掌暗杀者" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword drain to $self
```
**真实效果**
吸血鬼随从，3费 3/2。入场曲：如果复仇状态已发动，自身获得吸血。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得吸血 效果。
**结论**
通过

---

### 101611120 《万夫莫敌的巨人》
**PyAST**
```
card 101611120 "万夫莫敌的巨人" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
吸血鬼随从，6费 5/6。入场曲：如果复仇状态已发动，自身获得+1/+0与守护。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+1/+0与守护 效果。
**结论**
通过

---

### 101611130 《恶魔射手》
**PyAST**
```
card 101611130 "恶魔射手" (Follower, clan=吸血鬼, cost=3, atk=4, life=1, rarity=1):
```
**真实效果**
吸血鬼随从，3费 4/1，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101611140 《魅魔》
**PyAST**
```
card 101611140 "魅魔" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=1):
    turn_end turn=Self:
        if prop:Life(self:leader) < prop:Life(opponent:leader):
            deal 2 damage to opponent:leader
```
**真实效果**
吸血鬼随从，3费 2/3。自己的回合结束时，如果自己主战者的生命值低于敌方主战者的生命值，给予敌方主战者2点伤害。
**原文描述**
自己的回合结束时，如果自己的主战者生命值少于敌方主战者，则会给予敌方的主战者2点伤害。
**结论**
通过

---

### 101614010 《莉蜜儿的秘密》
**PyAST**
```
card 101614010 "莉蜜儿的秘密" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword drain to $selected
```
**真实效果**
吸血鬼法术，2费。指定1个自己的随从，给予吸血。
**原文描述**
给予1个自己的随从吸血 效果。
**结论**
通过

---

### 101614030 《沸血之怒》
**PyAST**
```
card 101614030 "沸血之怒" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if is Vengeance(self:leader):
            deal 6 damage to $selected
        else:
            deal 3 damage to $selected
```
**真实效果**
吸血鬼法术，3费。指定1个敌方随从；如果复仇状态已发动则给予6点伤害，否则给予3点伤害。
**原文描述**
给予1个敌方的随从3点伤害。 / 如果复仇 状态已发动，则会由原本的3点伤害转变为6点伤害。
**结论**
通过

---

### 101621010 《复仇的恶魔》
**PyAST**
```
card 101621010 "复仇的恶魔" (Follower, clan=吸血鬼, cost=3, atk=4, life=4, rarity=2):
    fanfare:
        if not is Vengeance(self:leader):
            grant_keyword cannot_attack to $self
    turn_start turn=Self:
        if not is Vengeance(self:leader):
            grant_keyword cannot_attack to $self
        else:
            remove_keyword cannot_attack from $self
```
**真实效果**
吸血鬼随从，3费 4/4。入场曲及自己的回合开始时：如果复仇状态未发动，自身获得无法攻击；否则移除无法攻击。
**原文描述**
如果复仇 状态未发动，则这个随从无法进行攻击。
**结论**
通过

---

### 101621020 《摩耳摩》
**PyAST**
```
card 101621020 "摩耳摩" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            summon 2 #900611010
```
**真实效果**
吸血鬼随从，2费 1/3。入场曲：如果复仇状态已发动，召唤2个#900611010（丛林蝙蝠）到战场上。
**原文描述**
入场曲 如果复仇 状态已发动，则会召唤2只丛林蝙蝠到战场上。
**结论**
通过

---

### 101621030 《午夜的吸血鬼》
**PyAST**
```
card 101621030 "午夜的吸血鬼" (Follower, clan=吸血鬼, cost=3, atk=1, life=4, rarity=2):
    fanfare:
        buff self:board<Follower> All where base_card_id==900611010 +1/+0
```
**真实效果**
吸血鬼随从，3费 1/4。入场曲：给予自己全体#900611010（丛林蝙蝠）+1/+0。
**原文描述**
入场曲 给予自己的丛林蝙蝠全体+1/+0效果。
**结论**
通过

---

### 101621040 《革律翁》
**PyAST**
```
card 101621040 "革律翁" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：如果复仇状态已发动，指定1个敌方护符并破坏。
**原文描述**
入场曲 如果复仇 状态已发动，则会破坏1个敌方的护符。
**结论**
通过

---

### 101621050 《阿鲁卡多》
**PyAST**
```
card 101621050 "阿鲁卡多" (Follower, clan=吸血鬼, cost=7, atk=4, life=4, rarity=2):
    keywords: [storm]
    fanfare:
        if is Vengeance(self:leader):
            restore 4 life to self:leader
```
**真实效果**
吸血鬼随从，7费 4/4，疾驰。入场曲：如果复仇状态已发动，回复自己主战者4点生命值。
**原文描述**
疾驰  / 入场曲 如果复仇 状态已发动，则回复自己的主战者4点生命值。
**结论**
通过

---

### 101621060 《诅咒魔剑的吸血鬼》
**PyAST**
```
card 101621060 "诅咒魔剑的吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +1/+1
```
**真实效果**
吸血鬼随从，1费 1/2。入场曲：如果复仇状态已发动，自身获得+1/+1。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+1/+1效果。
**结论**
通过

---

### 101621070 《黑暗召唤师》
**PyAST**
```
card 101621070 "黑暗召唤师" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
吸血鬼随从，2费 2/2，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101621080 《狼魂吸血鬼》
**PyAST**
```
card 101621080 "狼魂吸血鬼" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
吸血鬼随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101621090 《铁面虐杀者》
**PyAST**
```
card 101621090 "铁面虐杀者" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
吸血鬼随从，3费 3/2。入场曲：如果复仇状态已发动，给予敌方全体随从1点伤害。
**原文描述**
入场曲 如果复仇 状态已发动，则会给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101621100 《吸血鬼吟游诗人》
**PyAST**
```
card 101621100 "吸血鬼吟游诗人" (Follower, clan=吸血鬼, cost=5, atk=4, life=2, rarity=2):
    last_words:
        summon 1 #900611010
```
**真实效果**
吸血鬼随从，5费 4/2。谢幕曲：召唤1个#900611010（丛林蝙蝠）到战场上。
**原文描述**
入场曲 谢幕曲 召唤1只丛林蝙蝠到战场上。
**结论**
通过

---

### 101623010 《鲜血花园》
**PyAST**
```
card 101623010 "鲜血花园" (Amulet, clan=吸血鬼, cost=1, rarity=2):
    countdown(4)
    turn_end turn=Self:
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
```
**真实效果**
吸血鬼护符，1费。倒数 4。自己的回合结束时，给予双方主战者各1点伤害。
**原文描述**
倒数 4 / 自己的回合结束时，给予双方的主战者各1点伤害。
**结论**
通过

---

### 101624010 《暗夜中的兽群》
**PyAST**
```
card 101624010 "暗夜中的兽群" (Spell, clan=吸血鬼, cost=4, rarity=2):
    on_play:
        summon 2 #900611010
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All where base_card_id==900611010) damage to $selected
```
**真实效果**
吸血鬼法术，4费。召唤2个#900611010（丛林蝙蝠）到战场上；指定1个敌方随从，给予等同于自己场上丛林蝙蝠数量的伤害。
**原文描述**
召唤2只丛林蝙蝠到战场上， / 并给予1个敌方的随从与自己战场上丛林蝙蝠数等量的伤害。
**结论**
通过

---

### 101624020 《残酷猎杀》
**PyAST**
```
card 101624020 "残酷猎杀" (Spell, clan=吸血鬼, cost=5, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if is Vengeance(self:leader):
            draw 1
```
**真实效果**
吸血鬼法术，5费。指定1个敌方随从并破坏；如果复仇状态已发动，抽取1张卡牌。
**原文描述**
破坏1个敌方的随从。 / 如果复仇 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 101631010 《孚里埃》
**PyAST**
```
card 101631010 "孚里埃" (Follower, clan=吸血鬼, cost=8, atk=7, life=7, rarity=3):
    turn_end turn=Self:
        deal 1 damage to opponent:leader
        draw 1
```
**真实效果**
吸血鬼随从，8费 7/7。自己的回合结束时，给予敌方主战者1点伤害，并抽取1张卡牌。
**原文描述**
自己的回合结束时，给予敌方的主战者1点伤害，并抽取1张卡片。
**结论**
通过

---

### 101631020 《恶魔司令·劳拉》
**PyAST**
```
card 101631020 "恶魔司令·劳拉" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
```
**真实效果**
吸血鬼随从，3费 2/2。入场曲：如果复仇状态已发动，指定1个自己的其他随从，给予疾驰。
**原文描述**
入场曲 如果复仇 状态已发动，则会给予1个自己的其他随从疾驰 效果。
**结论**
通过

---

### 101631030 《厄里倪厄斯》
**PyAST**
```
card 101631030 "厄里倪厄斯" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=3):
    turn_end turn=Self:
        if prop:Life(self:leader) < prop:Life(opponent:leader):
            deal 2 damage to opponent:leader
            deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
吸血鬼随从，5费 3/5。自己的回合结束时，如果自己主战者的生命值低于敌方主战者的生命值，给予敌方主战者与随机1个敌方随从各2点伤害。
**原文描述**
自己的回合结束时，自己的主战者生命值如果少于敌方主战者，则会给予敌方的主战者与随机的1个敌方随从各2点伤害。
**结论**
通过

---

### 101631040 《恶魔审判官》
**PyAST**
```
card 101631040 "恶魔审判官" (Follower, clan=吸血鬼, cost=4, atk=2, life=5, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword bane to $self
            grant_keyword drain to $self
```
**真实效果**
吸血鬼随从，4费 2/5。入场曲：如果复仇状态已发动，自身获得必杀与吸血。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得必杀 与吸血 效果。
**结论**
通过

---

### 101631050 《妖艳的吸血鬼》
**PyAST**
```
card 101631050 "妖艳的吸血鬼" (Follower, clan=吸血鬼, cost=9, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 5 damage to $selected
        restore 5 life to self:leader
```
**真实效果**
吸血鬼随从，9费 5/5。入场曲：指定敌方主战者或1个敌方随从，给予5点伤害，并回复自己主战者5点生命值。
**原文描述**
入场曲 给予敌方的主战者或1个敌方的随从5点伤害，并回复自己的主战者5点生命值。
**结论**
通过

---

### 101631060 《梅杜莎》
**PyAST**
```
card 101631060 "梅杜莎" (Follower, clan=吸血鬼, cost=6, atk=5, life=4, rarity=3):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            destroy $opposing
```
**真实效果**
吸血鬼随从，6费 5/4。攻击时，如果攻击的对象不是主战者（即对随从攻击时），在伤害结算前破坏该敌方随从。
**原文描述**
攻击时 如果对随从进行攻击，则会在计算伤害之前便破坏目标随从。
**结论**
通过

---

### 101633010 《漆黑之契》
**PyAST**
```
card 101633010 "漆黑之契" (Amulet, clan=吸血鬼, cost=3, rarity=3):
    countdown(3)
    fanfare:
        deal 6 damage to self:leader
    turn_start turn=Self:
        restore 2 life to self:leader
        draw 1
```
**真实效果**
吸血鬼护符，3费。倒数 3。入场曲：给予自己主战者6点伤害。自己的回合开始时，回复自己主战者2点生命值，并抽取1张卡牌。
**原文描述**
倒数 3 / 入场曲 给予自己的主战者6点伤害。 / 自己的回合开始时，回复自己的主战者2点生命值，并抽取1张卡片。
**结论**
通过

---

### 101634010 《破坏神的气息》
**PyAST**
```
card 101634010 "破坏神的气息" (Spell, clan=吸血鬼, cost=5, rarity=3):
    aura zone=Hand:
        if is Vengeance(self:leader):
            reduce_cost $self by 4
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        restore 2 life to self:leader
```
**真实效果**
吸血鬼法术，5费。手牌光环：如果复仇状态已发动，自身费用-4（变为1费）。使用时指定1个敌方随从给予4点伤害，并回复自己主战者2点生命值。
**原文描述**
给予1个敌方的随从4点伤害，并回复自己的主战者2点生命值。 / 如果复仇 状态已发动，则会使自己手牌中的这张卡片消费-4。
**结论**
通过

---

### 101634020 《启示录》
**PyAST**
```
card 101634020 "启示录" (Spell, clan=吸血鬼, cost=8, rarity=3):
    aura zone=Hand:
        if is Vengeance(self:leader):
            reduce_cost $self by 4
    on_play:
        deal 8 damage to any:board<Follower> All
```
**真实效果**
吸血鬼法术，8费。手牌光环：如果复仇状态已发动，自身费用-4（变为4费）。使用时给予双方全体随从8点伤害。
**原文描述**
给予双方的随从全体8点伤害。 / 如果复仇 状态已发动，则会使自己手牌中的这张卡片消费-4。
**结论**
通过

---

### 101641010 《吸血鬼女王》
**PyAST**
```
card 101641010 "吸血鬼女王" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        summon 2 #900611010
        grant_keyword ward to self:board<Follower> All where base_card_id==900611010
```
**真实效果**
吸血鬼随从，6费 4/4。入场曲：召唤2个#900611010（丛林蝙蝠）到战场上，并给予自己全体丛林蝙蝠守护。
**原文描述**
入场曲 召唤2只丛林蝙蝠到战场上，并给予全部自己的丛林蝙蝠 守护 效果。
**结论**
通过

---

### 101641020 《灵魂商人》
**PyAST**
```
card 101641020 "灵魂商人" (Follower, clan=吸血鬼, cost=4, atk=6, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        set_stats self:leader to _/((prop:Life(self:leader) + 1) / 2)
```
**真实效果**
吸血鬼随从，4费 6/4，守护。入场曲：使自己主战者的生命值转变为当前生命值的一半（向上取整）。
**原文描述**
守护  / 入场曲 给予自己的主战者伤害，使生命值减少为现有的一半（剩余生命值小数点后无条件进位）。
**结论**
通过

---

### 101641030 《魔兽支配者》
**PyAST**
```
card 101641030 "魔兽支配者" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=4):
    turn_start turn=Self:
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
            buff $self -2/-0
```
**真实效果**
吸血鬼随从，5费 6/6。自己的回合开始时，如果复仇状态未发动，给予自己主战者2点伤害，自身获得-2/+0。
**原文描述**
自己的回合开始时，如果复仇 状态未发动，则会给予自己的主战者2点伤害，并且这个随从获得-2/-0效果。
**结论**
通过

---

### 101711010 《兔耳治愈师》
**PyAST**
```
card 101711010 "兔耳治愈师" (Follower, clan=主教, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select self:board<Follower> +leader Choose(1)
        restore 2 life to $selected
```
**真实效果**
主教随从，2费 2/1。入场曲：指定自己的主战者或1个自己的随从，回复2点生命值。
**原文描述**
入场曲 回复自己的主战者或1个自己的随从2点生命值。
**结论**
通过

---

### 101711020 《充满热诚的修女》
**PyAST**
```
card 101711020 "充满热诚的修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    aura turn=Opponent:
        buff $self +1/+0
```
**真实效果**
主教随从，2费 2/2。常驻光环（敌方回合中）：自身获得+1/+0。
**原文描述**
在敌方的回合中，获得+1/+0效果。
**结论**
通过

---

### 101711030 《见习修女》
**PyAST**
```
card 101711030 "见习修女" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
主教随从，3费 3/2。入场曲：指定1个自己的护符，使其倒数减少1回合。
**原文描述**
入场曲 使1个自己的护符减少1回合倒数 。
**结论**
通过

---

### 101711040 《黑暗牧师》
**PyAST**
```
card 101711040 "黑暗牧师" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    aura turn=Opponent:
        grant_keyword bane to $self
```
**真实效果**
主教随从，3费 2/3。常驻光环（敌方回合中）：自身获得必杀。
**原文描述**
在敌方的回合中，获得必杀 效果。
**结论**
通过

---

### 101711050 《修女卫士》
**PyAST**
```
card 101711050 "修女卫士" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    aura turn=Opponent:
        buff $self +2/+0
```
**真实效果**
主教随从，4费 3/4。常驻光环（敌方回合中）：自身获得+2/+0。
**原文描述**
在敌方的回合中，获得+2/+0效果。
**结论**
通过

---

### 101711060 《光之治愈牧师》
**PyAST**
```
card 101711060 "光之治愈牧师" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
```
**真实效果**
主教随从，5费 4/4。入场曲：回复自己主战者与自己全体随从各1点生命值。
**原文描述**
入场曲 回复自己的主战者与自己的随从全体1点生命值。
**结论**
通过

---

### 101711070 《神圣战甲》
**PyAST**
```
card 101711070 "神圣战甲" (Follower, clan=主教, cost=6, atk=6, life=4, rarity=1):
    keywords: [untouchable]
```
**真实效果**
主教随从，6费 6/4，无法被能力指定。
**原文描述**
敌方的能力无法指定此卡片。
**结论**
通过

---

### 101711080 《假面巨人》
**PyAST**
```
card 101711080 "假面巨人" (Follower, clan=主教, cost=8, atk=7, life=7, rarity=1):
    keywords: [ward]
```
**真实效果**
主教随从，8费 7/7，守护。
**原文描述**
守护
**结论**
通过

---

### 101711090 《曼纽》
**PyAST**
```
card 101711090 "曼纽" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [untouchable]
```
**真实效果**
主教随从，2费 2/2，无法被能力指定。
**原文描述**
敌方的能力无法指定此卡片。
**结论**
通过

---

### 101711100 《虔诚的女修士》
**PyAST**
```
card 101711100 "虔诚的女修士" (Follower, clan=主教, cost=4, atk=1, life=6, rarity=1):
```
**真实效果**
主教随从，4费 1/6，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101713010 《咏唱：银翼祷告》
**PyAST**
```
card 101713010 "咏唱：银翼祷告" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900711210
```
**真实效果**
主教护符，1费。倒数 2。谢幕曲：召唤1个#900711210（银翼猎鹰）到战场上。
**原文描述**
倒数 2 / 谢幕曲 召唤1只神圣猎鹰到战场上。
**结论**
通过

---

### 101713020 《咏唱：神圣祈愿》
**PyAST**
```
card 101713020 "咏唱：神圣祈愿" (Amulet, clan=主教, cost=1, rarity=1):
    countdown(3)
    last_words:
        draw 2
```
**真实效果**
主教护符，1费。倒数 3。谢幕曲：抽取2张卡牌。
**原文描述**
倒数 3 / 谢幕曲 抽取2张卡片。
**结论**
通过

---

### 101713030 《咏唱：异端审判》
**PyAST**
```
card 101713030 "咏唱：异端审判" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(1)
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
主教护符，2费。倒数 1。谢幕曲：随机破坏1个敌方随从。
**原文描述**
倒数 1 / 谢幕曲 随机破坏1个敌方的随从。
**结论**
通过

---

### 101713040 《咏唱：净魂之狐》
**PyAST**
```
card 101713040 "咏唱：净魂之狐" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(1)
    last_words:
        summon 1 #900711040
```
**真实效果**
主教护符，4费。倒数 1。谢幕曲：召唤1个#900711040（净魂之狐）到战场上。
**原文描述**
倒数 1 / 谢幕曲 召唤1只守护仙狐到战场上。
**结论**
通过

---

### 101713050 《咏唱：神鸟之笛》
**PyAST**
```
card 101713050 "咏唱：神鸟之笛" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(2)
    last_words:
        summon 1 #900711060
```
**真实效果**
主教护符，3费。倒数 2。谢幕曲：召唤1个#900711060（神鸟）到战场上。
**原文描述**
倒数 2 / 谢幕曲 召唤1只壮丽大神隼到战场上。
**结论**
通过

---

### 101714010 《守护之力》
**PyAST**
```
card 101714010 "守护之力" (Spell, clan=主教, cost=3, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+2
        grant_keyword ward to $selected
```
**真实效果**
主教法术，3费。指定1个自己的随从，给予+1/+2与守护。
**原文描述**
给予1个自己的随从+1/+2与守护 效果。
**结论**
通过

---

### 101714020 《治愈祷告》
**PyAST**
```
card 101714020 "治愈祷告" (Spell, clan=主教, cost=3, rarity=1):
    on_play:
        select self:board<Follower> +leader Choose(1)
        restore 3 life to $selected
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
主教法术，3费。指定自己的主战者或1个自己的随从回复3点生命值，并使自己的护符全体倒数减少1回合。
**原文描述**
回复自己的主战者或1个自己的随从3点生命值，并使自己的护符全部减少1回合倒数 。
**结论**
通过

---

### 101721010 《教会守护者》
**PyAST**
```
card 101721010 "教会守护者" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    keywords: [ward]
    aura turn=Opponent:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
```
**真实效果**
主教随从，3费 2/2，守护。常驻光环（敌方回合中）：自身受到的伤害-1。
**原文描述**
守护  / 在敌方的回合中，这个随从受到的伤害-1。
**结论**
通过

---

### 101721020 《圣之光棱牧师》
**PyAST**
```
card 101721020 "圣之光棱牧师" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        tutor self:deck<Amulet> Random(1) where has state HasCountdown
```
**真实效果**
主教随从，3费 2/2。入场曲：随机将1张带有倒数效果的护符卡从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 从自己的牌堆中，随机抽取1张有倒数 效果的护符卡到自己的手牌中。
**结论**
通过

---

### 101721030 《教团圣枪兵》
**PyAST**
```
card 101721030 "教团圣枪兵" (Follower, clan=主教, cost=5, atk=1, life=6, rarity=2):
    keywords: [ward]
    aura turn=Opponent:
        buff $self +4/+0
```
**真实效果**
主教随从，5费 1/6，守护。常驻光环（敌方回合中）：自身获得+4/+0。
**原文描述**
守护  / 在敌方的回合中，获得+4/+0效果。
**结论**
通过

---

### 101721040 《残暴的女修士》
**PyAST**
```
card 101721040 "残暴的女修士" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=2):
```
**真实效果**
主教随从，4费 4/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101721050 《白银骑士》
**PyAST**
```
card 101721050 "白银骑士" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=2):
    fanfare:
        fully_restore self:board<Follower> All
```
**真实效果**
主教随从，7费 6/6。入场曲：回复自己全体随从至生命值上限。
**原文描述**
入场曲 使自己的随从全体生命值回复至上限。
**结论**
通过

---

### 101721060 《圣护的女修士》
**PyAST**
```
card 101721060 "圣护的女修士" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +0/+2
```
**真实效果**
主教随从，2费 1/2。入场曲：指定1个自己的其他随从，给予+0/+2。
**原文描述**
入场曲 给予1个自己的其他随从+0/+2效果。
**结论**
通过

---

### 101721070 《光耀萨满》
**PyAST**
```
card 101721070 "光耀萨满" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2):
```
**真实效果**
主教随从，3费 2/3，无效果。
**原文描述**
(无效果)
**结论**
通过

---

### 101721080 《圣光法师》
**PyAST**
```
card 101721080 "圣光法师" (Follower, clan=主教, cost=3, atk=1, life=2, rarity=2):
    keywords: [ambush]
    on_enter on(self:board<Amulet> All):
        buff $self +1/+1
```
**真实效果**
主教随从，3费 1/2，潜行。每当护符进入自己的战场时，自身获得+1/+1。
**原文描述**
潜行  / 每当护符进入自己的战场时，获得+1/+1效果。
**结论**
通过

---

### 101721090 《神谕的贵族》
**PyAST**
```
card 101721090 "神谕的贵族" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=2):
    keywords: [cannot_attack_leaders]
```
**真实效果**
主教随从，6费 6/6，无法攻击敌方主战者。
**原文描述**
这个随从无法攻击敌方的主战者。
**结论**
通过

---

### 101721100 《圣殿女骑士》
**PyAST**
```
card 101721100 "圣殿女骑士" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        grant_keyword untouchable to self:board<Follower> All
```
**真实效果**
主教随从，5费 4/4。入场曲：给予自己全体随从「无法被能力指定」。
**原文描述**
入场曲 给予自己的随从全体「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 101722010 《庇护的天光》
**PyAST**
```
card 101722010 "庇护的天光" (Amulet, clan=主教, cost=2, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where prop:Life >= 4):
        grant_keyword ward to $trigger
```
**真实效果**
主教护符，2费。自己的回合中，每当生命值为4以上的随从进入自己的战场时，给予该随从守护。
**原文描述**
每当生命值为4以上的随从进入自己的战场时，给予该随从守护 效果。
**结论**
通过

---

### 101723010 《咏唱：圣狮之牙》
**PyAST**
```
card 101723010 "咏唱：圣狮之牙" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(4)
    last_words:
        summon 1 #900711070
```
**真实效果**
主教护符，2费。倒数 4。谢幕曲：召唤1个#900711070（圣狮）到战场上。
**原文描述**
倒数 4 / 谢幕曲 召唤1个巴隆到战场上。
**结论**
通过

---

### 101723020 《咏唱：死亡宣告》
**PyAST**
```
card 101723020 "咏唱：死亡宣告" (Amulet, clan=主教, cost=4, rarity=2):
    countdown(1)
    last_words:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
主教护符，4费。倒数 1。谢幕曲：随机破坏2个敌方随从。
**原文描述**
倒数 1 / 谢幕曲 随机破坏2个敌方的随从。
**结论**
通过

---

### 101731010 《神圣光明龙》
**PyAST**
```
card 101731010 "神圣光明龙" (Follower, clan=主教, cost=9, atk=8, life=6, rarity=3):
    on_attack turn=Opponent on(opponent:board<Follower> All):
        buff $trigger -2/-0
```
**真实效果**
主教随从，9费 8/6。敌方回合中，每当敌方随从攻击时，给予该随从-2/-0。
**原文描述**
在敌方的回合中，如果敌方的随从进行攻击，则会给予该随从-2/-0效果。
**结论**
通过

---

### 101731020 《大主教·雷莉亚》
**PyAST**
```
card 101731020 "大主教·雷莉亚" (Follower, clan=主教, cost=6, atk=0, life=6, rarity=3):
    aura:
        grant_keyword attack_by_life to self:board<Follower> All
```
**真实效果**
主教随从，6费 0/6。常驻光环：给予自己全体随从「以生命值数值作为攻击力进行攻击」。
**原文描述**
只要这个随从在战场上，自己的随从全体与新进入自己战场的随从进行攻击或受到攻击时，给予的伤害不采计攻击力，变更为给予与生命值等量的伤害。
**结论**
通过

---

### 101733010 《咏唱：幻想白兔》
**PyAST**
```
card 101733010 "咏唱：幻想白兔" (Amulet, clan=主教, cost=1, rarity=3):
    countdown(3)
    last_words:
        summon 1 #900711080
```
**真实效果**
主教护符，1费。倒数 3。谢幕曲：召唤1个#900711080（幻想白兔）到战场上。
**原文描述**
倒数 3 / 谢幕曲 召唤1只梦境白兔到战场上。
**结论**
通过

---

### 101733020 《咏唱：神域守护者》
**PyAST**
```
card 101733020 "咏唱：神域守护者" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(5)
    fanfare:
        advance_countdown $self by count(opponent:board<Follower> All) + count(opponent:board<Amulet> All)
    last_words:
        summon 1 #900711040
```
**真实效果**
主教护符，2费。倒数 5。入场曲：使自身的倒数减少等同于敌方场上随从与护符总数的回合数。谢幕曲：召唤1个#900711040（守护仙狐）到战场上。
**原文描述**
倒数 5 / 入场曲 减少与「敌方的随从与敌方的护符总数」等量的倒数 回合数。 / 谢幕曲 召唤1只守护仙狐到战场上。
**结论**
通过

---

### 101733030 《咏唱：祈愿者的号召》
**PyAST**
```
card 101733030 "咏唱：祈愿者的号召" (Amulet, clan=主教, cost=6, rarity=3):
    countdown(4)
    turn_end turn=Self:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where has state HasCountdown
```
**真实效果**
主教护符，6费。倒数 4。自己的回合结束时，随机将1张带有倒数效果的护符卡从自己的牌堆召唤到战场上。
**原文描述**
倒数 4 / 自己的回合结束时，随机将1张消费与本卡片的倒数 数相同并有「倒数 效果」的护符卡，由自己的牌堆召唤到战场上。
**结论**
错误：原文要求「消费与本卡片的倒数数相同」，PyAST 缺少费用等于自身剩余倒数的过滤条件。

---

### 101733040 《咏唱：噬天圣龙》
**PyAST**
```
card 101733040 "咏唱：噬天圣龙" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(5)
    last_words:
        summon 1 #900711050
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
主教护符，2费。倒数 5。谢幕曲：召唤1个#900711050（圣翼的白龙）到战场上，并给予敌方全体随从1点伤害。
**原文描述**
倒数 5 / 谢幕曲 召唤1只圣翼的白龙到战场上，并给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101734010 《忒弥斯的审判》
**PyAST**
```
card 101734010 "忒弥斯的审判" (Spell, clan=主教, cost=6, rarity=3):
    on_play:
        destroy self:board<Follower> All
        destroy opponent:board<Follower> All
```
**真实效果**
主教法术，6费。破坏双方战场上全体随从。
**原文描述**
破坏双方战场上的全体随从。
**结论**
通过

---

### 101734020 《慈爱福音》
**PyAST**
```
card 101734020 "慈爱福音" (Spell, clan=主教, cost=2, rarity=3):
    on_play:
        restore 3 life to self:leader
        restore 3 life to self:board<Follower> All
```
**真实效果**
主教法术，2费。回复自己主战者与自己全体随从各3点生命值。
**原文描述**
回复自己的主战者与自己的随从全体3点生命值。
**结论**
通过

---

### 101734030 《暗黑供奉》
**PyAST**
```
card 101734030 "暗黑供奉" (Spell, clan=主教, cost=4, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        restore prop:Life($selected) life to self:leader
        draw prop:Life($selected)
        destroy $selected
```
**真实效果**
主教法术，4费。指定1个自己的随从，回复自己主战者等同于该随从生命值的生命值、抽取等同于该随从生命值张数的卡牌，并破坏该随从。
**原文描述**
破坏1个自己的随从，并回复主战者与「该随从的生命值」等量的生命值，抽取同样数量的卡片。
**结论**
通过

---

### 101741010 《白骨圣堂教主》
**PyAST**
```
card 101741010 "白骨圣堂教主" (Follower, clan=主教, cost=10, atk=4, life=4, rarity=4):
    on_play on(self:hand<Amulet> All):
        reduce_cost $self by 1
    fanfare:
        destroy self:board<Amulet> All
```
**真实效果**
主教随从，10费 4/4。每当自己使用护符卡时，自身费用-1。入场曲：破坏自己战场上全部护符。
**原文描述**
每当自己使用护符时，使自己手牌中的这张卡片消费-1。 / ———— / 入场曲 破坏自己的全部护符。
**结论**
通过

---

### 101741020 《黑天月兔妖》
**PyAST**
```
card 101741020 "黑天月兔妖" (Follower, clan=主教, cost=6, atk=3, life=5, rarity=4):
    keywords: [storm]
    turn_end turn=Self:
        set_stats $self to _/prop:MaxLife($self)
```
**真实效果**
主教随从，6费 3/5，疾驰。自己的回合结束时，使自身的生命值回复至上限。
**原文描述**
疾驰  / 自己的回合结束时，这个随从的生命值会回复至上限。
**结论**
通过

---

### 101741030 《圣女贞德》
**PyAST**
```
card 101741030 "圣女贞德" (Follower, clan=主教, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        deal 2 damage to opponent:board<Follower> All
        buff self:board<Follower> other All +0/+2
```
**真实效果**
主教随从，8费 5/5。入场曲：给予敌方全体随从2点伤害，并给予自己的其他全体随从+0/+2。
**原文描述**
入场曲 给予敌方随从全体2点伤害，并给予自己的其他随从全体+0/+2效果。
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

### 900144010 《蔷薇的猛击》
**PyAST**
```
card 900144010 "蔷薇的猛击" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
精灵衍生法术，2费。指定敌方主战者或1个敌方随从，给予3点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211010 《骑士》
**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/1，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211020 《重装骑士》
**PyAST**
```
card 900211020 "重装骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，1费 1/2，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211030 《铁甲骑士》
**PyAST**
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生随从，2费 2/2，特征：士兵，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211040 《海盗》
**PyAST**
```
card 900211040 "海盗" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
皇室护卫衍生随从，3费 2/3，特征：士兵，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211050 《维京战士》
**PyAST**
```
card 900211050 "维京战士" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [士兵]
    keywords: [storm]
```
**真实效果**
皇室护卫衍生随从，3费 3/2，特征：士兵，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211060 《神盾卫士》
**PyAST**
```
card 900211060 "神盾卫士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
皇室护卫衍生随从，3费 2/3，特征：士兵，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311010 《雪人》
**PyAST**
```
card 900311010 "雪人" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
巫师衍生随从，1费 1/1，无效果。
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

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
巫师衍生护符，1费，特征：土之印，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900314010 《守护者炼成术》
**PyAST**
```
card 900314010 "守护者炼成术" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        summon 1 #900311030
```
**真实效果**
巫师衍生法术，2费。召唤1个#900311030（守护者巨像）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900334010 《中级诅咒》
**PyAST**
```
card 900334010 "中级诅咒" (Spell, clan=巫师 cost=6, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        add_to_hand 1 #900334020
```
**真实效果**
巫师衍生法术，6费。指定1个敌方随从给予5点伤害，并增加1张#900334020（致命诅咒）到手牌中。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900334020 《致命诅咒》
**PyAST**
```
card 900334020 "致命诅咒" (Spell, clan=巫师 cost=9, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 8 damage to $selected
```
**真实效果**
巫师衍生法术，9费。指定1个敌方随从给予8点伤害。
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

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，1费 1/1，无效果。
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

### 900511040 《巫妖》
**PyAST**
```
card 900511040 "巫妖" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
死灵术士衍生随从，4费 4/4，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544010 《米米》
**PyAST**
```
card 900544010 "米米" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
死灵术士衍生法术，1费。指定敌方主战者或1个敌方随从，给予2点伤害。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900544020 《可可》
**PyAST**
```
card 900544020 "可可" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+0
```
**真实效果**
死灵术士衍生法术，1费。指定1个自己的随从，给予+2/+0。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼衍生随从，1费 1/1，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711040 《守护仙狐》
**PyAST**
```
card 900711040 "守护仙狐" (Follower, clan=主教 cost=5, atk=4, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
主教衍生随从，5费 4/5，守护。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711050 《圣翼的白龙》
**PyAST**
```
card 900711050 "圣翼的白龙" (Follower, clan=主教 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
主教衍生随从，6费 6/6，无效果。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711060 《壮丽大神隼》
**PyAST**
```
card 900711060 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
主教衍生随从，5费 3/4，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711070 《巴隆》
**PyAST**
```
card 900711070 "巴隆" (Follower, clan=主教 cost=6, atk=5, life=4, rarity=1, token):
    keywords: [ward, untouchable]
```
**真实效果**
主教衍生随从，6费 5/4，守护、无法被能力指定。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711080 《梦境白兔》
**PyAST**
```
card 900711080 "梦境白兔" (Follower, clan=主教 cost=4, atk=1, life=2, rarity=1, token):
    keywords: [ward]
    last_words:
        summon 1 #900711090
```
**真实效果**
主教衍生随从，4费 1/2，守护。谢幕曲：召唤1个#900711090（咏唱：幻想白兔）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711090 《咏唱：幻想白兔》
**PyAST**
```
card 900711090 "咏唱：幻想白兔" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(3)
    last_words:
        summon 1 #900711080
```
**真实效果**
主教衍生护符，2费。倒数 3。谢幕曲：召唤1个#900711080（梦境白兔）到战场上。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711210 《神圣猎鹰》
**PyAST**
```
card 900711210 "神圣猎鹰" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
主教衍生随从，2费 2/2，疾驰。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
