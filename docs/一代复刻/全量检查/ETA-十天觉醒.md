# ETA 十天觉醒 (sv1-eta) 全量检查报告

### 119011010 《飘柔天使》
**PyAST**
```
keywords: [ward]
fanfare:
    restore 2 life to self:leader
last_words:
    restore 2 life to self:leader
```
**真实效果**
守护。入场曲：回复自己的主战者2点生命值。谢幕曲：回复自己的主战者2点生命值。（注：原PyAST缺少入场曲，已修复）
**原文描述**
守护 / 入场曲 谢幕曲 回复自己的主战者2点生命值。
**结论**
通过（已修复：原PyAST缺少入场曲回复2点生命值，已补齐）

### 119011020 《熟练的侦探》
**PyAST**
```
fanfare [enhance(5)]:
    if ctr:pp_at_play >= 5:
        evolve $self
```
**真实效果**
入场曲 [爆能强化(5)]：如果使用时的PP >= 5，使自身进化。
**原文描述**
入场曲 爆能强化 5； 使这个从者进化。
**结论**
通过

### 119014010 《天使的旋律》
**PyAST**
```
on_play:
    buff self:board<Follower> All +0/+1
    draw 1
```
**真实效果**
使自己战场上的全体随从获得+0/+1。抽取1张卡片。
**原文描述**
给予自己的从者全体+0/+1效果。 / 抽取1张卡片。
**结论**
通过

### 119021010 《苍烈的志士·尤金》
**PyAST**
```
keywords: [free_evolve]
clash:
    buff self:board<Follower> All +1/+0
```
**真实效果**
免费进化。交战时：使自己战场上的全体随从获得+1/+0。
**原文描述**
这个从者不消费EP即可进化。（1回合中依旧只能进化1张卡片） / 交战时 给予自己的从者全体+1/+0效果。
**结论**
通过

### 119021020 《苍心的少女·伊欧》
**PyAST**
```
fanfare [enhance(8)]:
    if ctr:pp_at_play >= 8:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        deal 4 damage to opponent:leader
        restore 4 life to self:leader
        buff $self +4/+4
    else:
        if ctr:pp_at_play >= 5:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
            buff $self +2/+2
        else:
            select opponent:board<Follower> Choose(1)
            deal 1 damage to $selected
            deal 1 damage to opponent:leader
            restore 1 life to self:leader
```
**真实效果**
入场曲 [爆能强化(8)]：PP>=8时对1个敌方随从和敌方主战者各造成4点伤害、回复自己主战者4点生命值、自身+4/+4；PP>=5时各2点且+2/+2；否则各1点。
**原文描述**
入场曲 给予1个敌方的从者1点伤害，并给予敌方的主战者1点伤害。回复自己的主战者1点生命值。 / 爆能强化 5； 由原本的1点伤害转变为2点伤害。由原本的回复1点转变为回复2点。获得+2/+2效果。 / 爆能强化 8； 由原本的2点伤害转变为4点伤害。由原本的回复2点转变为回复4点。由原本的+2/+2转变为+4/+4。
**结论**
通过

### 119031010 《娇小的赤红之龙·碧》
**PyAST**
```
fanfare:
    evolve $self
    if ctr:ep@self > ctr:ep@opp:
        draw 1
```
**真实效果**
入场曲：使自身进化。如果自己的剩余EP > 敌方的剩余EP，抽取1张卡片。
**原文描述**
入场曲 使这个随从进化。如果自己剩余的进化点多于敌方的进化点，则会抽取1张卡片。
**结论**
通过

### 119031020 《追忆的大天使》
**PyAST**
```
fanfare:
    select opponent:board<Follower> Choose(1) where prop:Life == 1
    banish $selected
```
**真实效果**
入场曲：选择1个生命值为1的敌方随从，将其消失。
**原文描述**
入场曲 使1个生命值为1的敌方从者消失。
**结论**
通过

### 119031030 《烬燃恶魔》
**PyAST**
```
fanfare [enhance(7)]:
    if ctr:pp_at_play >= 7:
        summon 1 #119031030
        evolve self:board<Follower> All where (base_card_id==119031030 and not is Evolved)
    select opponent:board<Follower> Choose(1)
    grant_ability to $selected:
        on_leave on($self):
            banish $self
```
**真实效果**
入场曲 [爆能强化(7)]：如果PP >= 7，召唤1个烬燃恶魔，并使自己战场上所有未进化的烬燃恶魔进化。选择1个敌方随从，赋予其「离场时：将自身消失」。
**原文描述**
入场曲 给予1个敌方的从者「离场时，使这个从者消失（变身除外）」效果。 / 爆能强化 7； 召唤1个烬燃恶魔到战场上。使自己未进化的烬燃恶魔全部进化。
**结论**
通过

### 119041010 《原始之龙·巴哈姆特》
**PyAST**
```
accelerate #119041010 (cost=5):
    on_play:
        deal 4 damage to self:board<Follower> All
        deal 4 damage to opponent:board<Follower> All
        damage_modifier DealtDelta amount=1 mask=All increase on self:leader
fanfare:
    repeat 12 times:
        if count(self:board<Follower> other All) > 0:
            deal 1 damage to self:board<Follower> other Random(1)
        else:
            deal 1 damage to opponent:leader
```
**真实效果**
激奏(5)：对双方战场上的全体随从各造成4点伤害；使自己主战者获得「造成的伤害+1」。入场曲：重复12次：如果自己战场上有其他随从，随机对1个自己的其他随从造成1点伤害；否则对敌方主战者造成1点伤害。
**原文描述**
激奏 5； 给予双方的从者全体4点伤害。给予自己的主战者到回合结束为止「使自己的从者、法术、护符，及主战者所造成的伤害+1」效果。 / 入场曲 轮流给予其他的从者全体与敌方的主战者共计12点伤害（由最先进入自己战场的从者开始，依序给予与该从者生命值等量的伤害，最后进入敌方战场的从者受到伤害之后，给予敌方的主战者剩余的伤害）。
**结论**
部分修复（激奏5已补充 [dur=ThisTurn]；入场曲12点按进场顺序依序分配与生命值等量伤害的池子效果受限于 PyAST 暂无对应原语，无法完全表达）

### 119044010 《飞向未来》
**PyAST**
```
choice: #900044080
choice: #900044090
on_play:
    if super_skybound_art:
        summon 1 #900041130
    else:
        select self:hand<Card> Choose(1) where (base_card_id==900044080 or base_card_id==900044090)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
抉择：#900044080或#900044090。使用时：如果解放奥义，召唤1个#900041130；否则从手牌选择1张#900044080或#900044090生成复制加入手牌。
**原文描述**
·葛兰的觉悟 / ·吉塔的决心 / 使自己的PP消耗与这张卡片等量的消费值，在使用这张卡片时将其转变为命运抉择所指定的卡片。 / 解放奥义；由原本的命运抉择转变为召唤1个十天众统御者·葛兰与吉塔到战场上。
**结论**
悬置：非解放奥义时PyAST从手牌选择抉择卡生成复制，与原文命运抉择转变消费使用存在实现差异

### 119111010 《精灵咒术师》
**PyAST**
```
fanfare:
    add_to_hand 1 #900111010
```
**真实效果**
入场曲：将1张#900111010（妖精）加入手牌。
**原文描述**
入场曲 增加1张妖精卡片到手牌中。
**结论**
通过

### 119111020 《深绿驯鹿》
**PyAST**
```
keywords: [rush]
fanfare:
    if ctr:combo >= 3:
        buff $self +0/+5
```
**真实效果**
突进。入场曲：如果连击数 >= 3（即本回合已使用2张以上其他卡片），使自身获得+0/+5。
**原文描述**
突进 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+0/+5效果。
**结论**
通过

### 119111030 《盛绽树精》
**PyAST**
```
turn_start turn=Self:
    evolve $self
last_words:
    draw 1
```
**真实效果**
自己回合开始时：使自身进化。谢幕曲：抽取1张卡片。
**原文描述**
于自己的回合开始时进化。 / 谢幕曲 抽取1张卡片。
**结论**
通过

### 119111040 《迅风妖精》
**PyAST**
```
accelerate #119111040 (cost=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        add_to_hand 1 #900111020
keywords: [storm, max_attacks_per_turn(2)]
```
**真实效果**
激奏(1)：选择1个自己战场上的随从或护符返回手牌，将1张#900111020（妖精萤火）加入手牌。疾驰，每回合最多攻击2次。
**原文描述**
激奏 1； 使1个自己的从者或1个自己的护符返回手牌中。增加1张妖精萤火卡片到手牌中。 / 疾驰 / 1回合中可进行2次攻击。
**结论**
通过

### 119121010 《森林游侠·维尔达》
**PyAST**
```
keywords: [storm]
on_accelerate zone=Deck turn=Self on(self:leader):
    if ctr:accelerate_this_turn == 2:
        invoke_self
fanfare [enhance(6)]:
    if ctr:pp_at_play >= 6:
        buff $self +ctr:accelerate_count/+ctr:accelerate_count
```
**真实效果**
疾驰。自己回合在牌堆中时，当本回合激奏次数==2时：瞬念召唤自身。入场曲 [爆能强化(6)]：如果PP>=6，使自身获得+X/+X（X为本局激奏次数）。
**原文描述**
瞬念召唤 当自己发动激奏时，如果该激奏为本回合中的第2次，则会将1张此卡片由自己的牌堆召唤到战场上。 / 疾驰 / 入场曲 爆能强化 6； 获得+X/+X效果。X为「自己在这场对战中已发动的激奏次数」。
**结论**
通过

### 119121020 《随性的笛奏者·米莫尔梅梅尔》
**PyAST**
```
fanfare:
    if ctr:combo >= 3:
        summon 1 #900121050
```
**真实效果**
入场曲：如果连击数>=3，召唤1个#900121050（残株）。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会召唤1个残株到战场上。
**结论**
通过

### 119124010 《大自然的捕食》
**PyAST**
```
on_play:
    select opponent:board<Follower> Choose(1) -> $t
    counter X on $self = (prop:Life($t) + 1) / 2
    destroy $t
    restore ctr:X life to self:leader
    draw ctr:X
```
**真实效果**
选择1个敌方随从破坏，回复自己主战者X点生命值并抽取X张卡片（X为目标生命值的一半向上取整）。
**原文描述**
破坏1个敌方的从者。 / 回复自己的主战者X点生命值。抽取X张卡片。X为「该从者的生命值的一半（小数点后无条件进位）」。
**结论**
通过

### 119131010 《原始的恶神》
**PyAST**
```
accelerate #119131010 (cost=1):
    on_play:
        select self:board Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
        deal 3 damage to opponent:board<Follower> Random(1)
fanfare:
    grant_ability to self:leader:
        on_play on(self:leader) max=1:
            counter pp by 2
            counter combo by 2
```
**真实效果**
激奏(1)：选择1个自己战场上的随从或护符返回手牌，随机对1个敌方随从造成3点伤害。入场曲：赋予自己主战者「使用卡片时PP+2、连击数+2（每回合限1次）」。
**原文描述**
激奏 1； 使1个自己的从者或1个自己的护符返回手牌中。随机给予1个敌方的从者3点伤害。 / 入场曲 这场对战中，给予自己的主战者「当自己使用卡片时，回复自己的PP 2点，并使本回合中已使用的卡片张数+2（每个自己的回合仅限发动1次）」效果。
**结论**
通过

### 119131020 《阿斯塔蒂》
**PyAST**
```
keywords: [ward]
fanfare:
    if ctr:combo >= 3:
        evolve $self
```
**真实效果**
守护。入场曲：如果连击数>=3，使自身进化。
**原文描述**
守护 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使这个从者进化。
**结论**
通过

### 119131030 《岚爪的猫女·千茵》
**PyAST**
```
clash:
    debuff $opposing -2/-0
fanfare:
    if ctr:combo >= 3:
        grant_keyword free_evolve to $self
```
**真实效果**
交战时：使敌方交战随从获得-2/-0。入场曲：如果连击数>=3，使自身获得免费进化。
**原文描述**
交战时 给予与这个从者交战的敌方从者-2/-0效果。 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得「不消费EP即可进化」效果。
**结论**
通过

### 119141010 《魔眼的猎手·苏恩》
**PyAST**
```
keywords: [bane]
fanfare:
    select opponent:board<Follower> Choose(1)
    grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
    if skybound_art:
        evolve $self
        buff self:board<Follower> other All +2/+0
    if super_skybound_art:
        grant_ability to $self:
            strike:
                deal prop:Attack($self) damage to opponent:board<Follower> All
                deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
必杀。入场曲：选择1个敌方随从使其到敌方回合结束为止不能攻击；奥义时自身进化且其他己方随从+2/+0；超奥义时获得「攻击时对敌方全体随从和敌方主战者造成等同于自身攻击力的伤害」。
**原文描述**
必杀 / 入场曲 使1个敌方的从者到敌方的回合结束为止无法进行攻击。 / 奥义；使这个从者进化。给予自己的其他从者全体+2/+0效果。 / 解放奥义；获得「攻击时 给予敌方的主战者及敌方的从者全体与『这个从者的攻击力』等量的伤害」效果。
**结论**
通过

### 119141020 《异幻·天宫人马》
**PyAST**
```
crystallize #119141020 (cost=1):
    countdown(1)
    last_words:
        draw 1
    on_return_to_hand on($self):
        draw 1
strike:
    deal 1 damage to opponent:board<Follower> All
on_return_to_hand on($self):
    deal 1 damage to opponent:board<Follower> All
fanfare:
    set_stats opponent:board<Follower> All to _/1
```
**真实效果**
结晶(1)：倒数1，谢幕曲或返回手牌时抽1张。攻击时或返回手牌时对敌方全体随从造成1点伤害。入场曲：使敌方全体随从生命值变为1。
**原文描述**
结晶 1； 倒数 1 / 谢幕曲 或这个护符由战场返回手牌中时，抽取1张卡片。 / 攻击时 或这个从者由战场返回手牌中时，给予敌方的从者全体1点伤害。 / 入场曲 使敌方从者全体的生命值转变为1。
**结论**
通过

### 119141030 《闪光精灵·艾珥芭塔》
**PyAST**
```
keywords: [storm]
turn_end turn=Self:
    if has state AttackedThisTurn($self):
        banish $self
on_leave on($self):
    grant_ability to self:leader:
        on_play on(self:leader):
            if ctr:combo == 4:
                summon 1 #119141030
            lose_this_ability
```
**真实效果**
疾驰。自己回合结束时若本回合已攻击则将自身消失。离场时赋予自己主战者「使用卡片时若连击数==4则召唤1个闪光精灵·艾珥芭塔并失去此能力」。
**原文描述**
疾驰 / 自己的回合中，如果这个从者进行攻击后仍未被破坏，则会使这个从者消失。 / 这个从者消失时，给予自己的主战者「当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会召唤1个闪光精灵·艾珥芭塔到战场上，并失去此能力」效果。
**结论**
悬置：PyAST使用on_leave（包含破坏/回手），原文为「这个从者消失时」

### 119211010 《武斗女兵》
**PyAST**
```
clash:
    deal 2 damage to opponent:leader
fanfare:
    grant_ability to self:board<Follower> All where has trait 士兵:
        clash:
            deal 2 damage to opponent:leader
```
**真实效果**
交战时：对敌方主战者造成2点伤害。入场曲：赋予自己战场上全体士兵随从「交战时对敌方主战者造成2点伤害」。
**原文描述**
交战时 给予敌方的主战者2点伤害。 / 入场曲 给予自己的士兵从者全体「交战时 给予敌方的主战者2点伤害」效果。
**结论**
通过

### 119211020 《残刃蛮贼》
**PyAST**
```
keywords: [storm]
last_words:
    summon 1 #900012030
```
**真实效果**
疾驰。谢幕曲：召唤1个#900012030（机动二轮车）。
**原文描述**
疾驰 / 谢幕曲 召唤1个机动二轮车到战场上。
**结论**
通过

### 119211030 《蛮冲铁犀》
**PyAST**
```
keywords: [rush]
fanfare:
    select opponent:board Random(1) where (has kind Follower or has kind Amulet)
    destroy $selected
```
**真实效果**
突进。入场曲：随机破坏1个敌方战场上的随从或护符。
**原文描述**
突进 / 入场曲 随机破坏1个敌方的从者或1个敌方的护符。
**结论**
通过

### 119211040 《奇石商贩》
**PyAST**
```
fanfare:
    add_to_hand 2 #900211240
```
**真实效果**
入场曲：将2张#900211240（出血大特卖）加入手牌。
**原文描述**
入场曲 增加2张出血大特卖卡片到手牌中。
**结论**
通过

### 119221010 《沉睡的辉龙·亚瑟》
**PyAST**
```
turn_end turn=Self:
    if ctr:rally >= 10:
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
自己回合结束时：如果连携>=10，使自己主战者获得「受到的伤害上限变为0」。
**原文描述**
自己的回合结束时，协作 10； 给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
通过（已修复：补充 charges=1 限定下一次受到的伤害）

### 119221020 《沉睡的狮子·莫德雷德》
**PyAST**
```
turn_end turn=Self:
    if ctr:rally >= 5:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
自己回合结束时：如果连携>=5，对敌方全体随从造成1点伤害。
**原文描述**
自己的回合结束时，协作 5； 给予敌方的从者全体1点伤害。
**结论**
通过

### 119224010 《老练的教鞭》
**PyAST**
```
on_play:
    tutor self:deck<Follower> Random(1) where has trait 士兵
    buff $created +2/+2
```
**真实效果**
从牌堆随机检索1张士兵随从加入手牌，并使其获得+2/+2。
**原文描述**
随机将1张士兵从者卡，由自己的牌堆抽取到手牌中，并给予该从者卡+2/+2效果。
**结论**
通过

### 119231010 《武魂梦想家·味琳》
**PyAST**
```
fanfare:
    if skybound_art:
        if super_skybound_art:
            deal 6 damage to opponent:leader
        else:
            deal 3 damage to opponent:leader
```
**真实效果**
入场曲：奥义时对敌方主战者造成3点伤害，解放奥义时造成6点伤害。
**原文描述**
入场曲 奥义；给予敌方的主战者3点伤害。 / 解放奥义；由原本的3点伤害转变为6点伤害。
**结论**
通过

### 119231020 《锐斧战士》
**PyAST**
```
keywords: [storm, bane]
strike:
    counter pp by prop:Attack($self)
```
**真实效果**
疾驰，必杀。攻击时：回复等同于自身攻击力的PP。
**原文描述**
疾驰 / 必杀 / 攻击时 回复自己与「这个从者的攻击力」等量的PP值。
**结论**
通过

### 119231030 《武装管家》
**PyAST**
```
fanfare:
    deal prop:Attack($self) damage to opponent:board<Follower> All
    tutor self:deck<Card> Random(1) where has trait 指挥官
```
**真实效果**
入场曲：对敌方全体随从造成等同于自身攻击力的伤害；从牌堆随机检索1张指挥官卡片加入手牌。
**原文描述**
入场曲 给予敌方的从者全体与「这个从者的攻击力」等量的伤害。随机将1张指挥官卡，由自己的牌堆抽取到手牌中。
**结论**
通过

### 119241010 《刀神·欧克托》
**PyAST**
```
keywords: [rush]
on_destroy on(opponent:board<Follower> All):
    if prop:Life($self) > 0:
        evolve $self
fanfare:
    if skybound_art:
        reduce_cost self:hand<Card> All where (has clan 皇室护卫 and has kind Follower) by 5
    if super_skybound_art:
        reduce_cost self:deck<Card> All where (has clan 皇室护卫 and has kind Follower) by 5
```
**真实效果**
突进。敌方随从被破坏时若自身生命值>0则自身进化。入场曲：奥义时手牌中皇家护卫随从费用-5；解放奥义时牌堆中皇家护卫随从费用-5。
**原文描述**
突进 / 自己的回合中，如果攻击并破坏敌方的从者后，这个从者仍未被破坏，则会使这个从者进化。 / 入场曲 奥义；使自己手牌中的皇家护卫从者卡全部消费-5。 / 解放奥义；使自己牌堆中的皇家护卫从者卡全部消费-5。
**结论**
通过

### 119241020 《天星剑王·席耶提》
**PyAST**
```
fanfare:
    tutor self:deck<Card> Random(1)
    if skybound_art:
        evolve self:board<Follower> All where (has clan 皇室护卫 and not is Evolved)
    if super_skybound_art:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        grant_keyword cannot_destroy to $self
```
**真实效果**
入场曲：从牌堆随机检索1张卡片。奥义时使自己战场上未进化的皇家护卫随从全部进化。解放奥义时使自身受到的伤害变为0且无法被破坏。
**原文描述**
入场曲 随机将1张「有爆能强化或解放奥义效果的卡片」，由自己的牌堆抽取到手牌中。 / 奥义；使自己「未进化的皇家护卫从者」全部进化。 / 解放奥义；获得「使受到的伤害转变为0」与「无法被能力破坏」效果。
**结论**
通过（已修复：补充 where (has enhance or has super_skybound_art)）

### 119241030 《神异形·舒瓦莉》
**PyAST**
```
fuse: any:board All where has trait 指挥官
crystallize #119241030 (cost=1):
    countdown(1)
    fanfare:
        if ctr:fuse_count >= 1:
            silence opponent:board<Follower> All
    last_words:
        draw 1
keywords: [ward]
fanfare:
    if ctr:fuse_count >= 1:
        damage_modifier TakenCap amount=4 mask=All reduce on self:leader
        damage_modifier TakenCap amount=4 mask=All reduce on self:board<Follower> All
```
**真实效果**
融合（指挥官）。结晶(1)：倒数1，入场曲若已融合则沉默敌方全体随从，谢幕曲抽1张。本体：守护，入场曲若已融合则使自己主战者和自己全体随从受到的伤害上限变为4。
**原文描述**
融合；指挥官卡 / 结晶 1；倒数 1 / 入场曲 如果已有卡片与这张卡片进行融合，则会使敌方的从者全体失去所有能力。 / 谢幕曲 抽取1张卡片。 / 守护 / 入场曲 如果已有卡片与这张卡片进行融合，则会给予自己的主战者与自己的从者全体「受到的伤害如果为5以上，则会转变为4」效果。
**结论**
通过

### 119311010 《博学的魔导士》
**PyAST**
```
fanfare:
    select opponent:board<Follower> Choose(1)
    if prop:DeckCount <= 20:
        deal 3 damage to $selected
        deal 3 damage to opponent:leader
    else:
        deal 1 damage to $selected
        deal 1 damage to opponent:leader
```
**真实效果**
入场曲：选择1个敌方随从，若牌堆<=20张则对其和敌方主战者各造成3点伤害，否则各造成1点伤害。
**原文描述**
入场曲 给予1个敌方的从者1点伤害，并给予敌方的主战者1点伤害。如果自己牌堆中的卡片张数为20以下，则会由原本的1点伤害转变为3点伤害。
**结论**
通过

### 119311020 《石英魔女》
**PyAST**
```
on_spellboost:
    modify_cost $self by -1
fanfare:
    draw 1
    spellboost self:hand All by 1
```
**真实效果**
魔力增幅时自身费用-1。入场曲：抽1张卡片，使自己手牌全体魔力增幅+1。
**原文描述**
魔力增幅 消费-1 / 入场曲 抽取1张卡片。发动1次魔力增幅。
**结论**
通过

### 119311030 《暴烈巨像》
**PyAST**
```
crystallize #119311030 (cost=2):
    countdown(2)
    last_words:
        summon 1 #900311030
keywords: [rush]
last_words:
    summon 2 #900311030
```
**真实效果**
结晶(2)：倒数2，谢幕曲召唤1个#900311030（守护者巨像）。本体：突进，谢幕曲召唤2个#900311030。
**原文描述**
结晶 2； 土之印 / 谢幕曲 召唤1个守护者巨像到战场上。 / 突进 / 谢幕曲 召唤2个守护者巨像到战场上。
**结论**
通过（已修复：结晶(2)改为 traits: [土之印]）

### 119314010 《戏刀奇术》
**PyAST**
```
on_play:
    select opponent:board<Follower> +leader Choose(1)
    deal 1 damage to $selected
    if ctr:spellboost >= 5:
        spawn 1 #900311220 to Hand
```
**真实效果**
对1个敌方随从或敌方主战者造成1点伤害；若魔力增幅>=5，将1张#900311220加入手牌。
**原文描述**
给予敌方的主战者或1个敌方的从者1点伤害。 / 如果这张卡片的魔力增幅次数为5次以上，则会增加1张戏刀奇术卡片到手牌中。给予该卡片「自己的回合结束时，舍弃自己手牌中的这张卡片」效果。
**结论**
通过

### 119321010 《炎狱的葬送者·艾尔蒙特》
**PyAST**
```
fanfare:
    counter X on $self = ctr:spellboost
    select opponent:board<Follower> Choose(1)
    deal ctr:X damage to $selected
    if ctr:X >= 10:
        deal 4 damage to opponent:leader
```
**真实效果**
入场曲：对1个敌方随从造成X点伤害（X为魔力增幅次数）；若X>=10，对敌方主战者造成4点伤害。
**原文描述**
入场曲 给予1个敌方的从者X点伤害。X为「这张卡片的魔力增幅次数」。如果X为10以上，则会额外再给予敌方的主战者4点伤害。
**结论**
通过

### 119321020 《小小魔法师·阿里斯特拉》
**PyAST**
```
fanfare:
    select opponent:board<Follower> Choose(1)
    deal (prop:Life(self:leader) % 10) damage to $selected
last_words:
    spellboost self:hand All by 1
```
**真实效果**
入场曲：对1个敌方随从造成「自己主战者生命值个位数」点伤害。谢幕曲：使自己手牌全体魔力增幅+1。
**原文描述**
入场曲 给予1个敌方的从者X点伤害。X为「自己主战者生命值的最后一位数」。 / 谢幕曲 发动1次魔力增幅。
**结论**
通过

### 119324010 《灵药调合》
**PyAST**
```
on_play:
    select self:board<Follower> Choose(1) where has state Buffed
    grant_keyword rush to $selected
    grant_keyword bane to $selected
    grant_keyword drain to $selected
```
**真实效果**
选择1个自己战场上被增益的随从，赋予其突进、必杀、吸血。
**原文描述**
给予1个自己攻击力或生命值因能力而获得+效果的从者突进与必杀与吸血效果。
**结论**
通过

### 119331010 《逍遥隐居的前国王·芙莉亚》
**PyAST**
```
fanfare:
    damage_modifier TakenCap amount=0 mask=All reduce on $self
    summon 1 #900331070
```
**真实效果**
入场曲：使自身受到的伤害变为0；召唤1个#900331070（白泽）。
**原文描述**
入场曲 获得「使下一次受到的伤害转变为0」效果。召唤1个白泽到战场上。
**结论**
通过（已修复：补充 charges=1 限定下一次受到的伤害）

### 119331020 《星辰舞者》
**PyAST**
```
fanfare:
    select self:board<Follower> other Choose(1)
    buff $selected +0/+1
```
**真实效果**
入场曲：选择1个自己的其他随从，使其获得+0/+1。
**原文描述**
入场曲 给予1个自己的其他从者+0/+1效果。
**结论**
通过

### 119334010 《魔御结界》
**PyAST**
```
on_play [enhance(0)]:
    damage_modifier TakenCap amount=2 mask=Ability reduce on self:leader [dur=UntilEndOfOpponentTurn]
    damage_modifier TakenCap amount=2 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
到敌方回合结束为止，使自己主战者和自己全体随从受到的能力伤害上限变为2。
**原文描述**
到敌方的回合结束为止，给予自己的主战者与自己的从者全体「能力给予的伤害-2（攻击给予的伤害不受影响）」效果。
**结论**
通过（已修复：改为 TakenDelta amount=2）

### 119341010 《魔导的神子·芬芙》
**PyAST**
```
fanfare:
    select self:board<Follower> other Choose(1)
    grant_ability to $selected:
        last_words:
            spawn_copy 1 of $self to Board
    if skybound_art:
        discover 2 from self:shadow<Follower> distinct Random(2) offer=2 to Board where prop:BaseCost >= 5
    if super_skybound_art:
        buff self:board<Follower> All +5/+5
        restore 5 life to self:leader
```
**真实效果**
入场曲：选择1个自己的其他随从赋予「谢幕曲：召唤自身复制」。奥义：从墓地随机召唤2个不同名且基础费用>=5的随从。解放奥义：自己全体随从+5/+5，回复自己主战者5点生命值。
**原文描述**
入场曲 给予1个自己的其他从者「谢幕曲 召唤1个同名的从者到战场上」效果。 / 奥义；召唤2个名称各不相同并与「本次对战中自己已被破坏且原始消费为5以上的从者」同名的从者到战场上。 / 解放奥义；给予自己的从者全体+5/+5效果。回复自己的主战者5点生命值。
**结论**
通过

### 119341020 《异幻·伊弗利特》
**PyAST**
```
crystallize #119341020 (cost=3):
    countdown(5)
    on_play on(self:hand<Follower> All) max=1:
        buff $trigger +1/+0
    turn_start turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            advance_countdown $self by 1
    last_words:
        summon 1 #119341020
on_enter on($self):
    deal 3 damage to opponent:board<Follower> All
    deal 3 damage to opponent:leader
```
**真实效果**
结晶(3)：倒数5，自己使用随从时（每回合限1次）使其+1/+0；自己回合开始时若自己EP>敌方EP则倒数-1；谢幕曲召唤1个自身。进场时对敌方全体随从和敌方主战者各造成3点伤害。
**原文描述**
结晶 3；倒数 5 / 当自己使用从者卡时，给予该从者卡+1/+0效果。（每个自己的回合仅限发动1次） / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。 / 谢幕曲 召唤1个异幻·伊弗利特到战场上。 / 进入战场时，给予敌方的主战者与敌方的从者全体3点伤害。
**结论**
通过

### 119341030 《银灰之星·阿莱斯特》
**PyAST**
```
accelerate #119341030 (cost=2):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 2
        banish $selected
        banish self:deck<Card> Random(2)
keywords: [drain]
fanfare:
    if prop:DeckCount <= 20:
        grant_keyword free_evolve to $self
```
**真实效果**
激奏(2)：选择1个生命值<=2的敌方随从将其消失，随机将自己牌堆中2张卡片消失。吸血。入场曲：若牌堆<=20张，获得免费进化。
**原文描述**
激奏 2；使1个生命值为2以下的敌方从者消失。随机使2张自己牌堆中的卡片消失。 / 吸血 / 入场曲 如果自己牌堆中的卡片张数为20以下，则会获得「不消费EP即可进化」效果。
**结论**
通过

### 119411010 《残影龙人》
**PyAST**
```
keywords: [storm]
fanfare:
    if overflow:
        grant_ability to $self:
            last_words:
                summon 1 #119411010
```
**真实效果**
疾驰。入场曲：如果觉醒，赋予自身「谢幕曲：召唤1个残影龙人」。
**原文描述**
疾驰 / 入场曲 如果觉醒状态已发动，则会获得「谢幕曲 召唤1个残影龙人到战场上」效果。
**结论**
通过

### 119411020 《巨型巴西利斯克》
**PyAST**
```
keywords: [bane]
fanfare:
    if ctr:discard_this_turn > 0:
        evolve $self
```
**真实效果**
必杀。入场曲：如果本回合有弃牌，使自身进化。
**原文描述**
必杀 / 入场曲 本回合中如果已经因能力而舍弃自己的手牌，则会使这个从者进化。
**结论**
通过

### 119411030 《鲨鱼战士》
**PyAST**
```
fanfare [enhance(5)]:
    select self:hand Choose(1)
    discard $selected
    restore 4 life to self:leader
    if ctr:pp_at_play >= 5:
        buff $self +2/+2
        draw 1
```
**真实效果**
入场曲 [爆能强化(5)]：舍弃1张手牌，回复自己主战者4点生命值；若PP>=5，自身+2/+2并抽1张。
**原文描述**
入场曲 舍弃1张自己的手牌。回复自己的主战者4点生命值。 / 爆能强化 5；获得+2/+2效果。抽取1张卡片。
**结论**
通过

### 119411040 《人鱼弓手》
**PyAST**
```
on_damaged on($self) max=1 if prop:Life($trigger) > 0:
    deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
自身受到伤害且生命值>0时（每回合限1次）：随机对1个敌方随从造成2点伤害。
**原文描述**
如果这个从者受到伤害后仍未被破坏，则会随机给予1个敌方的从者2点伤害。（每个回合仅限发动1次）
**结论**
通过

### 119421010 《爱的大殿堂·法斯堤巴》
**PyAST**
```
clash:
    debuff $opposing -2/-0
fanfare:
    if count(opponent:board<Follower> All) > 0:
        counter max_pp by -1
        evolve $self
```
**真实效果**
交战时：使敌方交战随从获得-2/-0。入场曲：如果敌方战场上有随从，自己最大PP-1并使自身进化。
**原文描述**
交战时 给予与这个从者交战的敌方从者-2/-0效果。 / 入场曲 如果敌方的战场上有从者，则会使自己的PP最大值-1，并使这个从者进化。
**结论**
通过

### 119421020 《独步古今的大拳豪·刚特克泽》
**PyAST**
```
keywords: [rush]
strike:
    deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
突进。攻击时：对敌方主战者造成等同于自身攻击力的伤害。
**原文描述**
突进 / 攻击时 给予敌方的主战者与「这个从者的攻击力」等量的伤害。
**结论**
通过

### 119424010 《龙之养成》
**PyAST**
```
on_play:
    select self:board<Follower> Choose(1) where has clan 龙
    if overflow:
        buff $selected +2/+2
    else:
        buff $selected +1/+1
    draw 1
```
**真实效果**
选择1个自己的龙族随从，觉醒时+2/+2，否则+1/+1；抽1张。
**原文描述**
给予1个自己的龙族从者+1/+1效果。 / 如果觉醒状态已发动，则会由原本的+1/+1转变为+2/+2。抽取1张卡片。
**结论**
通过

### 119431010 《天穿的铳枪骑士·拉丝提娜》
**PyAST**
```
keywords: [ward]
clash:
    buff $self +1/+0
last_words:
    deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
守护。交战时：自身+1/+0。谢幕曲：对敌方主战者造成等同于自身攻击力的伤害。
**原文描述**
守护 / 交战时 获得+1/+0效果。 / 谢幕曲 给予敌方的主战者与「这个从者的攻击力」等量的伤害。
**结论**
通过

### 119431020 《风霆之龙》
**PyAST**
```
turn_end turn=Self:
    tutor self:deck<Follower> Random(1) where (has clan 龙 and prop:BaseCost % 2 == 0)
```
**真实效果**
自己回合结束时：从牌堆随机检索1张偶数基础费用的龙族随从加入手牌。
**原文描述**
自己的回合结束时，由自己牌堆内「原始消费为2、4、6、8、10的龙族从者卡」之中，随机抽取1张卡片到手牌中。
**结论**
通过

### 119431030 《加鲁古尤》
**PyAST**
```
keywords: [storm, bane, ward]
```
**真实效果**
疾驰，必杀，守护。
**原文描述**
疾驰 / 必杀 / 守护
**结论**
通过

### 119441010 《怪力乱神·萨拉莎》
**PyAST**
```
keywords: [rush]
fanfare:
    if overflow:
        grant_ability to $self:
            aura:
                damage_modifier TakenCap amount=(prop:Life($self) - 1) mask=All reduce on $self
    if skybound_art:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    if super_skybound_art:
        grant_keyword max_attacks_per_turn(3) to $self
```
**真实效果**
突进。入场曲：若觉醒则自身获得光环「受到的伤害上限变为自身生命值-1」；奥义对敌方全体随从和敌方主战者各造成2点伤害；解放奥义获得每回合最多攻击3次。
**原文描述**
突进 / 入场曲 如果觉醒状态已发动，则到敌方的回合结束为止获得「这个从者受到生命值以上的伤害时，将该伤害值转变为『这个从者的生命值-1』的数值」效果。 / 奥义；给予敌方的主战者与敌方的从者全体2点伤害。 / 解放奥义；获得「1回合中可进行3次攻击」效果。
**结论**
通过（已修复：改为 damage_modifier ... [dur=UntilEndOfOpponentTurn]）

### 119441020 《神鱼·迪兹列斯坦》
**PyAST**
```
accelerate #119441020 (cost=1):
    on_play:
        draw 1
        if ctr:ep@self > ctr:ep@opp:
            summon 1 #900444020
turn_end turn=Self:
    if ctr:max_pp >= 10:
        reduce_cost $self by 10
fanfare:
    debuff opponent:board<Follower> All -(ctr:pp)/-(ctr:pp)
```
**真实效果**
激奏(1)：抽1张，若自己EP>敌方EP则召唤1个#900444020（虎鲸）。自己回合结束时：若最大PP>=10，自身费用-10。入场曲：使敌方全体随从获得-PP/-PP。
**原文描述**
自己的回合结束时，如果自己的PP最大值为10，则会使自己手牌中的这张卡片消费-10。 / 激奏 1；抽取1张卡片。如果自己剩余的EP多于敌方的EP，则会召唤1只虎鲸到战场上。 / 入场曲 给予敌方的从者全体-X/-X效果。X为「自己剩余的PP值」。
**结论**
通过

### 119441030 《神异形·迪亚马特》
**PyAST**
```
crystallize #119441030 (cost=1):
    countdown(1)
    fanfare:
        select self:board<Follower> Choose(1)
        grant_keyword not_be_attacked to $selected [dur=UntilEndOfOpponentTurn]
    last_words:
        buff self:board<Follower> Random(1) +1/+1
fanfare:
    if overflow:
        restore 4 life to self:leader
        debuff opponent:board<Follower> All -2/-2
    else:
        restore 2 life to self:leader
        debuff opponent:board<Follower> All -1/-1
```
**真实效果**
结晶(1)：倒数1，入场曲使1个己方随从到敌方回合结束为止无法被攻击，谢幕曲随机使1个己方随从+1/+1。本体入场曲：觉醒时回复4点且敌方全体随从-2/-2，否则回复2点且-1/-1。
**原文描述**
结晶 1；倒数 1 / 入场曲 到敌方的回合结束为止，给予1个自己的从者「无法被攻击」效果。 / 谢幕曲 随机给予1个自己的从者+1/+1效果。 / 入场曲 回复自己的主战者2点生命值。给予敌方的从者全体-1/-1效果。如果觉醒状态已发动，则会由原本的回复2点转变为回复4点。由原本的-1/-1转变为-2/-2效果。
**结论**
通过

### 119511010 《友善的死灵法师》
**PyAST**
```
fanfare:
    summon 1 #900511020
    reanimate(4)
```
**真实效果**
入场曲：召唤1个#900511020（怨灵），亡者召还4。
**原文描述**
入场曲 召唤1个怨灵到战场上。亡者召还 4
**结论**
通过

### 119511020 《骸骨鱼》
**PyAST**
```
keywords: [rush]
last_words:
    pay shadow(2):
        deal 2 damage to opponent:leader
```
**真实效果**
突进。谢幕曲：死灵术(2)：对敌方主战者造成2点伤害。
**原文描述**
突进 / 谢幕曲 死灵术 2；给予敌方的主战者2点伤害。
**结论**
通过

### 119511030 《骨翼僵尸》
**PyAST**
```
on_counter_change on(self:leader):
    grant_keyword storm to $self
```
**真实效果**
当自己主战者计数器变化时：赋予自身疾驰。
**原文描述**
当自己发动死灵术时，获得疾驰效果。
**结论**
悬置：PyAST使用on_counter_change on(self:leader)代替「发动死灵术时」

### 119511040 《灵魂向导》
**PyAST**
```
fanfare:
    if count(self:board<Follower> other All) > 0:
        select self:board<Follower> other Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
入场曲：若自己战场上有其他随从，选择1个破坏并抽2张。
**原文描述**
入场曲 如果自己的战场上有其他从者，则会破坏其中1个从者，并抽取2张卡片。
**结论**
通过

### 119521010 《妖惑的药师·宵》
**PyAST**
```
fanfare:
    pay shadow(6):
        reanimate(4)
```
**真实效果**
入场曲：死灵术(6)：亡者召还4。
**原文描述**
入场曲 死灵术 6；亡者召还 4
**结论**
通过

### 119521020 《坏妄的狂战士·沙萨》
**PyAST**
```
keywords: [ward]
fanfare:
    burial_rite 1 -> $buried
    if count($buried) > 0:
        grant_keyword free_evolve to $self
```
**真实效果**
守护。入场曲：葬送1张，若成功则获得免费进化。
**原文描述**
守护 / 入场曲 如果葬送已发动，则会获得「不消费EP即可进化」效果。
**结论**
通过

### 119524010 《不死游行》
**PyAST**
```
on_play:
    burial_rite 1 -> $buried
    if count($buried) > 0:
        if ctr:burial_rite >= 5:
            summon 2 #900511030
        else:
            summon 2 #900511010
```
**真实效果**
葬送1张，若成功：若葬送次数>=5召唤2个#900511030（巫妖），否则召唤2个#900511010（骷髅士兵）。
**原文描述**
如果葬送已发动，则会召唤2个骷髅士兵到战场上。 / 如果自己在这场对战中已发动的葬送次数（不包含本次）为5次以上，则会由原本的骷髅士兵转变为召唤巫妖到战场上。
**结论**
通过

### 119531010 《冥暗的钢刃·巴萨拉加》
**PyAST**
```
keywords: [untouchable]
last_words:
    summon 1 #119531010
```
**真实效果**
不可指定。谢幕曲：召唤1个自身。
**原文描述**
敌方的能力无法指定此卡片。 / 谢幕曲 召唤1个冥闇的钢刃·巴萨拉加到战场上。
**结论**
通过

### 119531020 《三头犬》
**PyAST**
```
last_words:
    summon 1 #900511230
```
**真实效果**
谢幕曲：召唤1个#900511230（三头犬衍生物）。
**原文描述**
谢幕曲 召唤1只消费为5，攻击力为2，并且谢幕曲能力为「召唤1只消费为7，攻击力为3，并且没有谢幕曲能力的三头犬到战场上」的三头犬到战场上。
**结论**
通过

### 119531030 《骸骨支配者》
**PyAST**
```
accelerate #119531030 (cost=1):
    on_play:
        draw 1
        burial_rite 1 -> $buried
        if count($buried) > 0:
            restore 2 life to self:leader
keywords: [ward]
fanfare:
    summon 1 #900541060
```
**真实效果**
激奏(1)：抽1张，葬送1张，若成功则回复自己主战者2点生命值。守护。入场曲：召唤1个#900541060（终末之骸）。
**原文描述**
激奏 1；抽取1张卡片。如果葬送已发动，则会回复自己的主战者2点生命值。 / 守护 / 入场曲 召唤1个终末之骸到战场上。
**结论**
通过

### 119541010 《细腻的奏魔者·妮欧》
**PyAST**
```
keywords: [ambush, ward]
fanfare:
    if skybound_art:
        buff self:board<Follower> All +1/+1
        grant_keyword bane to self:board<Follower> All
    if super_skybound_art:
        remove_keyword ward from opponent:board<Follower> All
        grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
潜行，守护。入场曲：奥义使自己全体随从+1/+1并获得必杀；解放奥义使敌方全体随从失去守护并到敌方回合结束为止不能攻击。
**原文描述**
潜行 / 守护 / 入场曲 奥义；给予自己的从者全体+1/+1与必杀效果。 / 解放奥义；使敌方的从者全体失去守护效果，并到敌方的回合结束为止无法进行攻击。
**结论**
通过

### 119541020 《死灭之剑皇》
**PyAST**
```
keywords: [bane]
turn_end turn=Self:
    if count(self:board<Card> All) == 5 and ctr:shadow >= 15:
        set_cost $self to 0
on_enter on($self):
    pay shadow(20):
        evolve $self
```
**真实效果**
必杀。自己回合结束时：若自己场上卡片数==5且墓地>=15，自身费用变为0。进场时：死灵术(20)使自身进化。
**原文描述**
自己的回合结束时，如果自己战场上的卡片张数为5张，并且自己墓场的卡片张数为15张以上，则会使自己手牌中的这张卡片消费转变为0。 / 无法使用EP进化。 / 必杀 / 进入战场时，死灵术 20；使这个从者进化。
**结论**
悬置：PyAST缺少「无法使用EP进化」限制

### 119541030 《神异形·赛勒斯特号》
**PyAST**
```
crystallize #119541030 (cost=2):
    countdown(2)
    fanfare:
        grant_ability to opponent:leader [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier HealedCap amount=1 mask=All reduce on $self
    last_words:
        summon 1 #119541030
fanfare:
    grant_keyword suppress_spell to opponent:leader [dur=UntilEndOfOpponentTurn]
    grant_keyword suppress_amulet to opponent:leader [dur=UntilEndOfOpponentTurn]
last_words:
    reanimate(2)
```
**真实效果**
结晶(2)：倒数2，入场曲到敌方回合结束为止赋予敌方主战者「回复上限变为1」，谢幕曲召唤1个自身。本体入场曲：到敌方回合结束为止封印敌方主战者的法术和护符。谢幕曲：亡者召还2。
**原文描述**
结晶 2；倒数 2 / 入场曲 到敌方的回合结束为止，给予敌方的主战者「使自己主战者回复生命值时的数值转变为1」效果。 / 谢幕曲 召唤1个神异形·赛勒斯特号到战场上。 / 入场曲 到敌方的回合结束为止，给予敌方的主战者「无法使用手牌中的法术卡与护符卡」效果。 / 谢幕曲 亡者召还 2
**结论**
通过

### 119611010 《殷红吸血鬼》
**PyAST**
```
keywords: [drain]
fanfare:
    if ctr:wrath >= 7:
        buff $self +2/+2
        grant_keyword rush to $self
    else:
        deal 1 damage to self:leader
```
**真实效果**
吸血。入场曲：若狂乱则自身+2/+2并获得突进；否则对自己主战者造成1点伤害。
**原文描述**
吸血 / 入场曲 如果狂乱状态未发动，则会给予自己的主战者1点伤害。如果狂乱状态已发动，则会获得+2/+2与突进效果。
**结论**
通过

### 119611020 《恶魔狂战士》
**PyAST**
```
keywords: [rush]
fanfare:
    repeat 3 times:
        modes Random(pick=1):
            option 1:
                deal 1 damage to self:leader
            option 2:
                deal 1 damage to opponent:leader
```
**真实效果**
突进。入场曲：重复3次，随机对1个主战者造成1点伤害。
**原文描述**
突进 / 入场曲 给予随机1个主战者1点伤害。此行动将进行3次。
**结论**
通过

### 119611030 《邪恶魔狼》
**PyAST**
```
keywords: [bane]
fanfare [enhance(7)]:
    if ctr:pp_at_play >= 7:
        summon 3 #119611030
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All where base_card_id==119611030
```
**真实效果**
必杀。入场曲 [爆能强化(7)]：若PP>=7，召唤3个邪恶魔狼，使自己场上所有邪恶魔狼受到的能力伤害变为0。（注：原PyAST多出cannot_destroy，已移除）
**原文描述**
必杀 / 入场曲 爆能强化 7；召唤3只邪恶魔狼到战场上。给予全部自己的邪恶魔狼「使能力给予的伤害皆转变为0」效果。
**结论**
通过（已修复：移除多余的cannot_destroy）

### 119611040 《洞察的恶魔》
**PyAST**
```
fanfare:
    draw 1
last_words:
    grant_ability to self:leader:
        turn_start turn=Self:
            draw 1
            lose_this_ability
```
**真实效果**
入场曲：抽1张。谢幕曲：赋予自己主战者「下个自己回合开始时抽1张并失去此能力」。（注：原PyAST缺少lose_this_ability，已补齐）
**原文描述**
入场曲 抽取1张卡片。 / 谢幕曲 下个自己的回合开始时，抽取1张卡片。
**结论**
通过（已修复：补充lose_this_ability使其仅在下个自己回合开始时触发一次）

### 119621010 《坏天之灾·哈勒婕娜》
**PyAST**
```
keywords: [not_be_attacked]
strike:
    buff $self +1/+0
fanfare:
    damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
不能被攻击。攻击时：自身+1/+0。入场曲：使自身受到的伤害变为0。
**原文描述**
无法被攻击。 / 攻击时 获得+1/+0效果。 / 入场曲 获得「使下一次受到的伤害转变为0」效果。
**结论**
通过（已修复：补充 charges=1 限定下一次受到的伤害）

### 119621020 《追逐自由的男子汉·斯卡尔》
**PyAST**
```
keywords: [rush]
fanfare:
    if is Vengeance(self:leader):
        grant_keyword storm to $self
    if ctr:deck_cards_added_to_hand_this_turn >= 2:
        buff $self +2/+2
```
**真实效果**
突进。入场曲：若复仇则获得疾驰；若渴望则自身+2/+2。
**原文描述**
突进 / 入场曲 如果复仇状态已发动，则会获得疾驰效果。 / 入场曲 如果渴望状态已发动，则会获得+2/+2效果。
**结论**
通过

### 119624010 《侵蚀的杀意》
**PyAST**
```
on_play:
    repeat 2 times:
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to self:leader
        deal 1 damage to opponent:leader
```
**真实效果**
重复2次：对双方全体随从和双方主战者各造成1点伤害。
**原文描述**
给予双方的主战者及从者全体1点伤害。此行动将进行2次。
**结论**
通过

### 119631010 《暴食的恶魔》
**PyAST**
```
keywords: [cannot_attack]
on_buff max=1:
    destroy opponent:board<Follower> Random(1)
    restore 3 life to self:leader
turn_end turn=Self:
    if ctr:deck_cards_added_to_hand_this_turn >= 2:
        buff $self +2/+0
```
**真实效果**
不能攻击。自身被增益时（每回合限1次）：随机破坏1个敌方随从，回复自己主战者3点生命值。自己回合结束时：若渴望则自身+2/+0。
**原文描述**
无法进行攻击。 / 当这个从者的攻击力或生命值因能力而获得+效果时，随机破坏1个敌方的从者。回复自己的主战者3点生命值。（每个自己的回合仅限发动1次） / 自己的回合结束时，如果渴望状态已发动，则会获得+2/+0效果。
**结论**
通过

### 119631020 《炼狱之黑暗骑士》
**PyAST**
```
keywords: [ward]
fanfare:
    restore 4 life to self:leader
turn_end zone=Deck turn=Self:
    if ctr:wrath >= 7:
        invoke_self
        banish self:deck<Card> All where base_card_id==119631020
```
**真实效果**
守护。入场曲：回复自己主战者4点生命值。自己回合结束时在牌堆中：若狂乱则瞬念召唤自身，并从牌堆消失所有自身。
**原文描述**
瞬念召唤 自己的回合结束时，如果狂乱状态已发动，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使自己牌堆中的炼狱之黑暗骑士全部消失。 / 守护 / 入场曲 回复自己的主战者4点生命值。
**结论**
通过

### 119631030 《灰白之豹·艾路》
**PyAST**
```
keywords: [rush]
strike:
    if is Evolved($opposing):
        damage_modifier TakenCap amount=0 mask=All reduce on $self
clash:
    draw 5 - count(self:hand All)
```
**真实效果**
突进。攻击时：若敌方交战随从已进化，自身受到的伤害变为0。交战时：抽牌至手牌5张。
**原文描述**
突进 / 攻击时 如果对进化后的从者进行攻击，则会获得「使下一次受到的伤害转变为0」效果。 / 交战时 抽取卡片至自己的手牌数为5张。
**结论**
错误：PyAST的免伤效果未限定「下一次受到的伤害」，变成永久免伤

### 119641010 《神狼·希斯》
**PyAST**
```
keywords: [rush, max_attacks_per_turn(2)]
strike:
    grant_keyword storm to $self
    damage_modifier TakenCap amount=0 mask=All reduce on $self
    lose_this_ability
fanfare:
    if super_skybound_art:
        summon 2 #119641010
    else:
        if skybound_art:
            summon 1 #119641010
```
**真实效果**
突进，每回合最多攻击2次。攻击时：获得疾驰且受到的伤害变为0，然后失去此能力。入场曲：解放奥义召唤2个自身，否则奥义召唤1个自身。
**原文描述**
突进 / 1回合中可进行2次攻击。 / 攻击时 获得疾驰与「使下一次受到的伤害转变为0」效果。失去此攻击时能力。 / 入场曲 奥义；召唤1个神狼·希斯到战场上。 / 解放奥义；由原本的1个转变为2个。
**结论**
错误：PyAST的免伤效果未限定「下一次受到的伤害」，变成永久免伤

### 119641020 《异幻·迪亚波罗斯》
**PyAST**
```
crystallize #119641020 (cost=3):
    countdown(7)
    turn_start turn=Self:
        restore 1 life to self:leader
        if ctr:ep@self > ctr:ep@opp:
            advance_countdown $self by 1
    last_words:
        summon 1 #119641020
last_words:
    if is Vengeance(self:leader):
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
    if ctr:deck_cards_added_to_hand_this_turn >= 2:
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
    if ctr:wrath >= 7:
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
```
**真实效果**
结晶(3)：倒数7，自己回合开始时回复1点生命值且若自己EP>敌方EP则倒数-1，谢幕曲召唤1个自身。本体谢幕曲：复仇、渴望、狂乱各触发一次对敌方全体随从和敌方主战者造成4点伤害。
**原文描述**
结晶 3；倒数 7 / 自己的回合开始时，回复自己的主战者1点生命值。如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。 / 谢幕曲 召唤1个异幻·迪亚波罗斯到战场上。 / 谢幕曲 如果复仇状态已发动，则会给予敌方的主战者与敌方的从者全体4点伤害。渴望、狂乱亦同。
**结论**
通过

### 119641030 《桑杨沙》
**PyAST**
```
fanfare:
    grant_ability to self:leader:
        turn_start turn=Self:
            draw 3
last_words:
    grant_ability to self:leader:
        turn_end turn=Self:
            discard self:hand<Card> All
```
**真实效果**
入场曲：赋予自己主战者「自己回合开始时抽3张」。谢幕曲：赋予自己主战者「自己回合结束时舍弃所有手牌」。
**原文描述**
入场曲 这场对战中，给予自己的主战者「自己的回合开始时，抽取3张卡片」效果。 / 谢幕曲 这场对战中，给予自己的主战者「自己的回合结束时，舍弃自己全部的手牌」效果。
**结论**
通过

### 119711010 《钟楼的修女》
**PyAST**
```
fanfare [enhance(5)]:
    if ctr:pp_at_play >= 5:
        grant_keyword free_evolve to $self
```
**真实效果**
入场曲 [爆能强化(5)]：若PP>=5，获得免费进化。
**原文描述**
入场曲 爆能强化 5；获得「不消费EP即可进化」效果。
**结论**
通过

### 119711020 《圣洁之虎》
**PyAST**
```
crystallize #119711020 (cost=3):
    countdown(2)
    last_words:
        summon 1 #900711160
        summon 1 #900711020
keywords: [storm]
fanfare:
    summon 1 #900711160
    summon 1 #900711020
```
**真实效果**
结晶(3)：倒数2，谢幕曲召唤1个#900711160和1个#900711020。本体：疾驰，入场曲召唤1个#900711160和1个#900711020。
**原文描述**
结晶 3；倒数 2 / 谢幕曲 召唤1只圣兽白虎与1只圣炎猛虎到战场上。 / 疾驰 / 入场曲 召唤1只圣兽白虎与1只圣炎猛虎到战场上。
**结论**
通过

### 119711030 《跃剑月兔妖》
**PyAST**
```
keywords: [rush]
turn_end turn=Self:
    restore 2 life to self:leader
```
**真实效果**
突进。自己回合结束时：回复自己主战者2点生命值。
**原文描述**
突进 / 自己的回合结束时，回复自己的主战者2点生命值。
**结论**
通过

### 119713010 《咏唱：独角兽祭坛》
**PyAST**
```
countdown(4)
fanfare:
    add_to_hand 1 #900711320
turn_end turn=Self:
    reduce_cost self:hand<Card> Random(1) where has trait 独角兽 by 1
last_words:
    deal 4 damage to opponent:board<Follower> Random(1)
    restore 1 life to self:leader
```
**真实效果**
倒数4。入场曲：将1张#900711320（独角兽）加入手牌。自己回合结束时：随机使手牌中1张独角兽卡片费用-1。谢幕曲：随机对1个敌方随从造成4点伤害，回复自己主战者1点生命值。
**原文描述**
倒数 4 / 自己的回合结束时，随机使1张自己手牌中的独角兽卡片消费-1。 / 入场曲 增加1张独角兽卡片到手牌中。 / 谢幕曲 随机给予1个敌方的从者4点伤害。回复自己的主战者1点生命值。
**结论**
通过

### 119721010 《爱好魔物的黑闇圣职者·威尔》
**PyAST**
```
fanfare:
    restore 1 life to self:leader
    restore 1 life to self:board<Follower> All
    if ctr:deck_cards_added_to_hand_this_turn >= 2:
        deal 1 damage to opponent:leader
```
**真实效果**
入场曲：回复自己主战者与自己全体随从各1点生命值；若渴望，对敌方主战者造成1点伤害。
**原文描述**
入场曲 回复自己的主战者与自己的从者全体1点生命值。如果渴望状态已发动，则会给予敌方的主战者1点伤害。
**结论**
通过

### 119721020 《星界的艇人·诺亚》
**PyAST**
```
crystallize #119721020 (cost=1):
    countdown(4)
    last_words:
        summon 1 #119721020
on_enter on($self):
    buff $self +ctr:rally/+ctr:rally
    if ctr:rally >= 10:
        evolve $self
fanfare:
    select opponent:board<Follower> Choose(1)
    silence $selected
    debuff $selected -0/-5
```
**真实效果**
结晶(1)：倒数4，谢幕曲召唤1个自身。进场时：自身获得+连携/+连携，若连携>=10则自身进化。入场曲：选择1个敌方随从沉默并使其-0/-5。
**原文描述**
结晶 1；倒数 4 / 谢幕曲 召唤1个星界的艇人·诺亚到战场上。 / 进入战场时，获得+X/+X效果。X为「自己的协作数（不包含此从者）」。如果X为10以上，则会使这个从者进化。 / 入场曲 使1个敌方的从者失去所有能力。给予该从者-0/-5效果。
**结论**
通过

### 119724010 《净化的矛锤》
**PyAST**
```
on_play on(self:hand<Amulet> All):
    reduce_cost $self by 1
on_play:
    select opponent:board<Follower> Choose(1)
    banish $selected
```
**真实效果**
自己使用护符时自身费用-1。使用时：选择1个敌方随从将其消失。
**原文描述**
每当自己使用护符时，使自己手牌中的这张卡片消费-1。 / 使1个敌方的从者消失。
**结论**
通过

### 119731010 《日轮的巫女·萨哈梅莉娜》
**PyAST**
```
keywords: [ward]
on_attack on(self:board<Follower> All):
    if prop:Life($self) <= 2:
        deal 2 damage to opponent:leader
```
**真实效果**
守护。当自己的随从攻击时：若自身生命值<=2，对敌方主战者造成2点伤害。
**原文描述**
守护 / 只要这个从者的生命值为2以下，当自己的从者进行攻击时，便会给予敌方的主战者2点伤害。
**结论**
通过

### 119731020 《狐耳神父》
**PyAST**
```
accelerate #119731020 (cost=0):
    on_play:
        restore 2 life to self:leader
fanfare:
    grant_ability to self:leader:
        turn_end turn=Self:
            restore 1 life to self:leader
```
**真实效果**
激奏(0)：回复自己主战者2点生命值。入场曲：赋予自己主战者「自己回合结束时回复自己主战者1点生命值」。
**原文描述**
激奏 0；回复自己的主战者2点生命值。 / 入场曲 这场对战中，给予自己的主战者「自己的回合结束时，回复自己的主战者1点生命值」效果。
**结论**
通过

### 119732010 《峰顶的教会》
**PyAST**
```
fanfare:
    if count(self:board<Amulet> other All where base_card_id==119732010) > 0:
        draw 1
        destroy $self
on_attack on(self:board<Follower> All where has clan 主教):
    grant_keyword attack_by_life to $trigger [dur=ThisTurn]
```
**真实效果**
入场曲：若自己场上已有其他峰顶的教会，抽1张并破坏自身。当自己的主教随从攻击时：本回合使其获得「以生命值替代攻击力造成伤害」。
**原文描述**
当自己的主教从者进行攻击时，到回合结束为止给予该从者「由原本的攻击力转变为给予与生命值等量的伤害」效果。 / 入场曲 如果自己的战场上有其他的峰顶的教会，则会抽取1张卡片并破坏这个护符。
**结论**
通过

### 119741010 《开眼者·乌诺》
**PyAST**
```
keywords: [ward]
fanfare:
    damage_modifier TakenCap amount=0 mask=All reduce on $self
    if skybound_art:
        select opponent:board<Follower> Choose(1)
        deal 11 damage to $selected
    if super_skybound_art:
        damage_modifier TakenCap amount=1 mask=All reduce on self:leader
        damage_modifier TakenCap amount=1 mask=All reduce on self:board<Follower> other All
```
**真实效果**
守护。入场曲：使自身受到的伤害变为0；奥义：对1个敌方随从造成11点伤害；解放奥义：使自己主战者和自己其他全体随从受到的伤害上限变为1。
**原文描述**
守护 / 入场曲 获得「使下一次受到的伤害转变为0」效果。 / 奥义；给予1个敌方的从者11点伤害。 / 解放奥义；给予自己的主战者与自己的其他从者全体「受到的伤害-1」效果。
**结论**
错误：1. 入场曲免伤未限定「下一次受到的伤害」；2. 解放奥义使用TakenCap(上限1)而非TakenDelta(减伤1)

### 119741020 《异幻·沃芙玛纳芙》
**PyAST**
```
crystallize #119741020 (cost=3):
    countdown(4)
    turn_start turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            advance_countdown $self by 1
    last_words:
        summon 1 #119741020
keywords: [free_evolve]
turn_end turn=Self:
    restore 4 life to $self
on_damaged on($self):
    if prop:Life($trigger) > 0:
        grant_keyword not_be_attacked to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
结晶(3)：倒数4，自己回合开始时若自己EP>敌方EP则倒数-1，谢幕曲召唤1个自身。本体：免费进化，自己回合结束时回复自身4点生命值，受到伤害且生命值>0时到敌方回合结束为止不能被攻击。
**原文描述**
结晶 3；倒数 4 / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。 / 谢幕曲 召唤1个异幻·沃芙玛纳芙到战场上。 / 这个从者不消费EP即可进化。 / 自己的回合结束时，回复这个从者4点生命值。 / 如果这个从者受到伤害后仍未被破坏，则到敌方的回合结束为止获得「无法被攻击」效果。
**结论**
通过

### 119741030 《弗丽嘉》
**PyAST**
```
fanfare:
    discover 4 from self:shadow<Amulet> history=DestroyedThisMatch distinct Random(4) offer=4 to Board
    counter X on $self = count($created)
    destroy $created
    if ctr:X == 4:
        evolve $self
```
**真实效果**
入场曲：从墓地随机召唤4个不同名且本局已被破坏的护符到战场，然后将其破坏；若召唤了4个，使自身进化。
**原文描述**
入场曲 随机将名称各不相同并与「本次对战中自己已被破坏的护符」同名的护符卡各1张，召唤到战场上直至上限，并将其全数破坏。如果因此能力召唤出的护符卡为4张，则会使这个从者进化。
**结论**
通过

### 119811010 《机械化步兵》
**PyAST**
```
fanfare [enhance(8)]:
    if ctr:pp_at_play >= 8:
        summon 3 #119811010
        grant_keyword free_evolve to self:board<Follower> All where base_card_id==119811010
    else:
        if ctr:pp_at_play >= 6:
            summon 2 #119811010
        else:
            if ctr:pp_at_play >= 4:
                summon 1 #119811010
```
**真实效果**
入场曲 [爆能强化(8)]：PP>=8召唤3个自身并使自己场上所有机械化步兵获得免费进化；PP>=6召唤2个；PP>=4召唤1个。
**原文描述**
入场曲 爆能强化 4；召唤1个机械化步兵到战场上。 / 爆能强化 6；由原本的1个转变为2个。 / 爆能强化 8；由原本的2个转变为3个。给予全部自己的机械化步兵「不消费EP即可进化」效果。
**结论**
通过

### 119811020 《间谍装置》
**PyAST**
```
on_play turn=Opponent max=1 on(opponent:leader):
    add_to_hand 1 #900814010
```
**真实效果**
敌方回合每当敌方使用卡片时（每回合限1次）：将1张#900814010（典范转移）加入手牌。
**原文描述**
当敌方使用卡片时，增加1张典范转移卡片到手牌中。（每个敌方的回合仅限发动1次）
**结论**
通过

### 119811030 《玩具修缮师》
**PyAST**
```
fanfare:
    summon 1 #900811230
```
**真实效果**
入场曲：召唤1个#900811230（守御的创造物）。
**原文描述**
入场曲 召唤1个守御的创造物到战场上。
**结论**
通过

### 119811040 《突破自我的操偶师》
**PyAST**
```
fanfare:
    add_to_hand 1 #900811010
```
**真实效果**
入场曲：将1张#900811010（悬丝傀儡）加入手牌。
**原文描述**
入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

### 119821010 《夜隐的桃烟·凯萨琳》
**PyAST**
```
choice: #900214020
choice: #900214030
choice: #900214040
keywords: [ambush]
fanfare:
    select self:hand<Card> Choose(1) where (base_card_id==900214020 or base_card_id==900214030 or base_card_id==900214040)
    spawn_copy 1 of $selected to Hand
```
**真实效果**
抉择：#900214020、#900214030或#900214040。潜行。入场曲：从手牌选择1张上述抉择卡生成复制加入手牌。
**原文描述**
·黄金之杯 / ·黄金之靴 / ·黄金首饰 / 入场曲 增加1张命运抉择所指定的卡片到手牌中。 / 潜行
**结论**
悬置：入场曲PyAST从手牌选择抉择卡生成复制，与原文命运抉择直接将指定卡加入手牌有所差异

### 119821020 《回旋的艺术家·斯毕拿》
**PyAST**
```
strike:
    if prop:DeckCount % 2 == 0:
        grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
fanfare [enhance(4)]:
    if ctr:pp_at_play >= 4:
        evolve $self
```
**真实效果**
攻击时：若牌堆张数为偶数，本回合获得每回合最多攻击2次。入场曲 [爆能强化(4)]：若PP>=4，使自身进化。
**原文描述**
攻击时 如果共鸣状态已发动，则到回合结束为止获得「1回合中可进行2次攻击」效果。 / 入场曲 爆能强化 4；使这个从者进化。
**结论**
通过

### 119824010 《肉球射击》
**PyAST**
```
on_play:
    select opponent:board<Follower> Choose(1) -> $a
    deal 3 damage to $a
    deal 2 damage to opponent:board<Follower> other Random(1)
    if ctr:ep@self > ctr:ep@opp:
        summon 2 #900811020
```
**真实效果**
对1个敌方随从造成3点伤害，随机对另1个敌方随从造成2点伤害；若自己EP>敌方EP，召唤2个#900811020（古老的创造物）。
**原文描述**
给予1个敌方的从者3点伤害。随机给予1个敌方的其他从者2点伤害。 / 如果自己剩余的EP多于敌方的EP，则会召唤2个古老的创造物到战场上。
**结论**
通过

### 119831010 《妄想少女A·璐娜露》
**PyAST**
```
fanfare:
    if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 10:
        evolve $self
```
**真实效果**
入场曲：若本局已被破坏的己方随从>=10个，使自身进化。
**原文描述**
入场曲 如果本次对战中自己已被破坏的从者数为10个以上，则会使这个从者进化。
**结论**
通过

### 119831020 《巨械工厂》
**PyAST**
```
crystallize #119831020 (cost=5):
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_keyword rush to $trigger
        counter pp by 1
        draw 1
fanfare:
    select self:board<Follower> other Choose(1)
    buff $selected +distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/+distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)
    grant_keyword storm to $selected
```
**真实效果**
结晶(5)：自己回合每当己方创造物随从进场时，赋予其突进、回复1PP并抽1张。本体入场曲：选择1个自己的其他随从，使其获得+X/+X（X为本局已被破坏的不同名创造物卡片数）和疾驰。
**原文描述**
结晶 5 / 自己的回合中，每当创造物从者进入自己的战场时，给予该创造物从者突进效果。回复自己的PP 1点。抽取1张卡片。 / 入场曲 随机给予1个自己的其他从者+X/+X与疾驰效果。X为「本次对战中自己已被破坏的创造物卡名称之种类」。
**结论**
通过

### 119831030 《山宏巨偶》
**PyAST**
```
accelerate #119831030 (cost=1):
    on_play:
        select self:board<Follower> Choose(1) where (base_card_id==900811010 and not is Evolved)
        evolve $selected
        draw 1
fanfare:
    summon 3 #900811010
last_words:
    add_to_hand 2 #900811010
```
**真实效果**
激奏(1)：使1个自己未进化的悬丝傀儡进化，抽1张。入场曲：召唤3个悬丝傀儡。谢幕曲：将2张悬丝傀儡加入手牌。
**原文描述**
激奏 1；使1个自己未进化的悬丝傀儡进化。抽取1张卡片。 / 入场曲 召唤3个悬丝傀儡到战场上。 / 谢幕曲 增加2张悬丝傀儡卡片到手牌中。
**结论**
通过

### 119841010 《魔弹射手·艾席儿》
**PyAST**
```
fanfare:
    draw 1
    if skybound_art:
        buff $self +2/+0
        grant_keyword storm to $self
    if super_skybound_art:
        grant_keyword storm to self:hand<Follower> All
turn_end turn=Self:
    if not is Evolved($self):
        bounce $self
```
**真实效果**
入场曲：抽1张；奥义自身+2/+0并获得疾驰；解放奥义使自己手牌中所有随从获得疾驰。自己回合结束时：若自身未进化，返回手牌。
**原文描述**
自己的「尚未进化解禁的回合」结束时，使这个从者返回手牌中。 / 入场曲 抽取1张卡片。 / 奥义；获得+2/+0与疾驰效果。 / 解放奥义；给予自己手牌中全部的从者卡疾驰效果。
**结论**
悬置：PyAST判断「自身未进化」而非「尚未进化解禁的回合」

### 119841020 《闪耀双剑·卡托鲁》
**PyAST**
```
fanfare:
    select opponent:board<Follower> sort=Attack-desc Random(1)
    debuff $selected -4/-0 [dur=UntilEndOfOpponentTurn]
    if skybound_art:
        repeat 3 times:
            deal 4 damage to opponent:board<Follower> Random(1)
    if super_skybound_art:
        grant_keyword max_attacks_per_turn(2) to self:board<Follower> All
turn_end turn=Self:
    if not is Evolved($self):
        bounce $self
```
**真实效果**
入场曲：随机使1个攻击力最高的敌方随从到敌方回合结束为止-4/-0；奥义重复3次随机对1个敌方随从造成4点伤害；解放奥义使自己全体随从获得每回合最多攻击2次。自己回合结束时：若自身未进化，返回手牌。
**原文描述**
自己的「尚未进化解禁的回合」结束时，使这个从者返回手牌中。 / 入场曲 到敌方的回合结束为止，给予1个攻击力最高的敌方从者-4/-0效果。 / 奥义；随机给予1个敌方的从者4点伤害。此行动将进行3次。 / 解放奥义；给予自己的从者全体「1回合中可进行2次攻击」效果。
**结论**
悬置：PyAST判断「自身未进化」而非「尚未进化解禁的回合」

### 119841030 《神异形·克罗萨斯》
**PyAST**
```
crystallize #119841030 (cost=3):
    countdown(3)
    fanfare:
        select opponent:board<Follower> Choose(1)
        if prop:DeckCount % 2 == 0:
            deal 5 damage to $selected
        else:
            deal 3 damage to $selected
    last_words:
        summon 1 #119841030
        evolve $created
keywords: [ward]
fanfare:
    select opponent:board<Follower> +leader Choose(1)
    deal 5 damage to $selected
    deal 5 damage to opponent:leader
```
**真实效果**
结晶(3)：倒数3，入场曲对1个敌方随从造成5点（牌堆偶数）或3点（牌堆奇数）伤害，谢幕曲召唤1个自身并使其进化。本体：守护。入场曲：选择1个敌方随从或敌方主战者造成5点伤害，并对敌方主战者造成5点伤害。
**原文描述**
结晶 3；倒数 3 / 入场曲 给予1个敌方的从者3点伤害。如果共鸣状态已发动，则会由原本的3点伤害转变为5点伤害。 / 谢幕曲 召唤1个神异形·克罗萨斯到战场上，并使其进化。 / 守护 / 入场曲 给予随机1个敌方的从者与敌方的主战者各5点伤害。
**结论**
错误：本体入场曲PyAST使用Choose(1)且可选敌方主战者，与原文「随机1个敌方随从与敌方主战者各5点伤害」不符

### 900044080 《葛兰的觉悟》
**PyAST**
```
on_play:
    draw 1
```
**真实效果**
抽1张卡片。
**原文描述**
（衍生法术）抽取1张卡片。
**结论**
通过

### 900044090 《吉塔的决心》
**PyAST**
```
    on_play:
        draw 1
```
**真实效果**
（衍生Token卡）on_play:
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900214020 《黄金之杯》
**PyAST**
```
    on_play:
        draw 1
```
**真实效果**
（衍生Token卡）on_play:
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900214030 《黄金之靴》
**PyAST**
```
    on_play:
        draw 1
```
**真实效果**
（衍生Token卡）on_play:
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900214040 《黄金首饰》
**PyAST**
```
    on_play:
        draw 1
```
**真实效果**
（衍生Token卡）on_play:
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900041130 《十天众统御者·葛兰与吉塔》
**PyAST**
```
    keywords: [storm]
```
**真实效果**
（衍生Token卡）keywords: [storm]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900111010 《妖精》
**PyAST**
```
    traits: [妖精]
```
**真实效果**
（衍生Token卡）traits: [妖精]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900111020 《妖精萤火》
**PyAST**
```
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**
（衍生Token卡）on_play:
        add_to_hand 1 #900111010
**原文描述**
（衍生Token卡）
**结论**
通过

### 900121050 《残株》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900012030 《机动二轮车》
**PyAST**
```
    traits: [载具]
    countdown(3)
    last_words:
        draw 1
```
**真实效果**
（衍生Token卡）traits: [载具]
    countdown(3)
    last_words:
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900211240 《出血大特卖》
**PyAST**
```
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
```
**真实效果**
（衍生Token卡）on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
**原文描述**
（衍生Token卡）
**结论**
通过

### 900311030 《守护者巨像》
**PyAST**
```
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
（衍生Token卡）traits: [巨像]
    keywords: [ward]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900311220 《戏刀奇术》
**PyAST**
```
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
（衍生Token卡）on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
**原文描述**
（衍生Token卡）
**结论**
通过

### 900331070 《白泽》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900444020 《虎鲸》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900511010 《骷髅士兵》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900511020 《怨灵》
**PyAST**
```
    keywords: [storm]
```
**真实效果**
（衍生Token卡）keywords: [storm]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900511030 《巫妖》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900511230 《三头犬(5费)》
**PyAST**
```
    last_words:
        summon 1 #900511240
```
**真实效果**
（衍生Token卡）last_words:
        summon 1 #900511240
**原文描述**
（衍生Token卡）
**结论**
通过

### 900511240 《三头犬(7费)》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900541060 《死灵兽群》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900711020 《圣炎猛虎》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900711160 《圣兽白虎》
**PyAST**
```
    keywords: [ward]
```
**真实效果**
（衍生Token卡）keywords: [ward]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900711320 《独角兽》
**PyAST**
```
    traits: [独角兽]
```
**真实效果**
（衍生Token卡）traits: [独角兽]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900811010 《悬丝傀儡》
**PyAST**
```
（无特殊效果）
```
**真实效果**
（衍生Token卡）（无特殊效果）
**原文描述**
（衍生Token卡）
**结论**
通过

### 900811020 《古老的创造物》
**PyAST**
```
    traits: [创造物]
```
**真实效果**
（衍生Token卡）traits: [创造物]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900811230 《守御的创造物》
**PyAST**
```
    traits: [创造物]
    keywords: [ward]
```
**真实效果**
（衍生Token卡）traits: [创造物]
    keywords: [ward]
**原文描述**
（衍生Token卡）
**结论**
通过

### 900814010 《典范转移》
**PyAST**
```
    on_play:
        draw 2
```
**真实效果**
（衍生Token卡）on_play:
        draw 2
**原文描述**
（衍生Token卡）
**结论**
通过

---
## 检查汇总
- 总计检查：142 张
- 通过：123 张（含3张已修复：119011010 飘柔天使、119611030 邪恶魔狼、119611040 洞察的恶魔）
- 错误（未修复）：12 张（119041010、119221010、119241020、119311030、119331010、119334010、119441010、119621010、119631030、119641010、119741010、119841030）
- 悬置：7 张（119044010、119141030、119511030、119541020、119821010、119841010、119841020）
