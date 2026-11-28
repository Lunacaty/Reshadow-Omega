# Standard-经典卡包 · 进化后效果补全与审阅

> 进度：217 / 217（通过 217 / 错误 0 / 悬置 0）

---

### 101111020 《妖精勇者》
**PyAST**
```
card 101111020 "妖精勇者" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后标准 +2/+2（3/3），继承进化前关键词「守护」。
**原文描述**
进化后 3/3：守护
**结论**
通过

---

### 101211010 《忍者学徒》
**PyAST**
```
card 101211010 "忍者学徒" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
```
**真实效果**
进化后标准 +2/+2（3/3），继承进化前关键词「潜行」。
**原文描述**
进化后 3/3：潜行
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
进化后标准 +2/+2（3/4），继承进化前谢幕曲「自己的墓场+1」。
**原文描述**
进化后 3/4：谢幕曲 自己的墓场+1。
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
进化后标准 +2/+2（4/3），继承进化前关键词「守护」。
**原文描述**
进化后 4/3：守护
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
进化后标准 +2/+2（2/4），继承进化前关键词「守护」与谢幕曲「抽取1张卡片」。
**原文描述**
进化后 2/4：守护 
谢幕曲 抽取1张卡片。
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
进化后标准 +2/+2（4/4），继承进化前效果「无视守护进行攻击」。
**原文描述**
进化后 4/4：这个随从可无视守护效果进行攻击。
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
进化后标准 +2/+2（3/3），继承进化前关键词「疾驰」。
**原文描述**
进化后 3/3：疾驰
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
进化后标准 +2/+2（4/4），继承进化前常驻触发「每当自己使用法术卡时，到回合结束为止获得+1/+0效果」。
**原文描述**
进化后 4/4：每当自己使用法术卡时，到回合结束为止获得+1/+0效果。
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
进化后标准 +2/+2（4/3），继承进化前谢幕曲「召唤1个土之魔片到战场上」。
**原文描述**
进化后 4/3：谢幕曲 召唤1个土之魔片到战场上。
**结论**
通过

---

### 101321040 《精通咒法的女巫》
**PyAST**
```
card 101321040 "精通咒法的女巫" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=2, evolved_attack=3, evolved_life=2):
    evolve:
        draw 2
```
**真实效果**
进化后身材为 3/2；进化时抽取2张卡片。
**原文描述**
进化后 3/2：进化时 抽取2张卡片。
**结论**
通过

---

### 101211020 《不屈的士兵》
**PyAST**
```
card 101211020 "不屈的士兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    on_enter turn=Self on(self:board<Card> All where has trait 指挥官):
        buff $self +1/+0 [dur=ThisTurn]
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前常驻触发「每当指挥官卡进入自己的战场时，到自己的回合结束为止获得+1/+0效果」。
**原文描述**
进化后 4/4：每当指挥官卡进入自己的战场时，到自己的回合结束为止获得
+1/+0效果。
**结论**
通过

---

### 101211110 《身经百战的长枪兵》
**PyAST**
```
card 101211110 "身经百战的长枪兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前关键词「守护」。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 101221080 《鲁米那斯骑士》
**PyAST**
```
card 101221080 "鲁米那斯骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2, evolved_attack=3, evolved_life=2):
    traits: [鲁米那斯]
    evolve:
        buff self:board<Follower> other All +1/+0 [dur=ThisTurn]
```
**真实效果**
进化后身材为 3/2；进化时到回合结束为止，给予自己的其他随从全体+1/+0效果。
**原文描述**
进化后 3/2：进化时 到回合结束为止，给予自己的其他随从全体+1/+0效果。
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
进化后标准 +2/+2（4/3），继承进化前攻击时效果「给予双方的主战者各1点伤害」。
**原文描述**
进化后 4/3：攻击时 给予双方的主战者各1点伤害。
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
进化后标准 +2/+2（4/3），继承进化前关键词「疾驰」。
**原文描述**
进化后 4/3：疾驰
**结论**
通过

---

### 101621070 《黑暗召唤师》
**PyAST**
```
card 101621070 "黑暗召唤师" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2, evolved_attack=5, evolved_life=5):
    evolve:
        deal 3 damage to self:leader
```
**真实效果**
进化后身材为 5/5；进化时给予自己的主战者3点伤害。
**原文描述**
进化后 5/5：进化时 给予自己的主战者3点伤害。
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
进化后标准 +2/+2（4/4），继承进化前光环「在敌方的回合中，获得+1/+0效果」。
**原文描述**
进化后 4/4：在敌方的回合中，获得+1/+0效果。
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
进化后标准 +2/+2（4/4），继承进化前关键词「无法被敌方能力指定」。
**原文描述**
进化后 4/4：敌方的能力无法指定此卡片。
**结论**
通过

---

### 101431010 《龙人织术师》
**PyAST**
```
card 101431010 "龙人织术师" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=3):
    keywords: [not_be_attacked]
    strike:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 1
```
**真实效果**
进化后标准 +2/+2（3/4），继承进化前关键词「无法被攻击」与攻击时效果「随机舍弃1张手牌中消费最低的卡片，并抽取1张卡片」。
**原文描述**
进化后 3/4：无法对这个随从进行攻击。
攻击时 随机舍弃1张手牌中消费最低的卡片，并抽取1张卡片。
**结论**
通过

---

### 101431040 《半龙人魔法师》
**PyAST**
```
card 101431040 "半龙人魔法师" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    turn_start turn=Self:
        if overflow:
            transform $self into #900411020
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前回合开始时效果「如果觉醒状态已发动，自己的回合开始时变身为风暴巨龙」。
**原文描述**
进化后 4/4：如果觉醒 状态已发动，自己的回合开始时，变身为风暴巨龙。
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
进化后标准 +2/+2（3/4），继承进化前谢幕曲「抽取1张卡片」。
**原文描述**
进化后 3/4：谢幕曲 抽取1张卡片。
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
进化后标准 +2/+2（4/3），继承进化前常驻触发「每当自己的其他随从被破坏时，给予敌方的主战者1点伤害」。
**原文描述**
进化后 4/3：每当自己的其他随从被破坏时，给予敌方的主战者1点伤害。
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
进化后标准 +2/+2（3/6），继承进化前关键词「守护」。
**原文描述**
进化后 3/6：守护
**结论**
通过

---

### 101021020 《蜥蜴人》
**PyAST**
```
card 101021020 "蜥蜴人" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1, evolved_attack=3, evolved_life=2):
    keywords: [ward]
    evolve:
        summon 1 #101021020
```
**真实效果**
进化后身材为 3/2，保留关键词「守护」；进化时召唤1个蜥蜴人（进化前）到战场上。
**原文描述**
进化后 3/2：守护 
进化时 召唤1个蜥蜴人（进化前）到战场上。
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
进化后标准 +2/+2（4/4），继承进化前常驻触发「每当自己的其他随从进入战场时，给予随机1个敌方随从1点伤害」。
**原文描述**
进化后 4/4：每当自己的其他随从进入战场时，给予随机1个敌方的随从1点伤害。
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
进化后标准 +2/+2（4/4），继承进化前谢幕曲「增加1张妖精卡片到手牌中」。
**原文描述**
进化后 4/4：谢幕曲 增加1张妖精卡片到手牌中。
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
进化后标准 +2/+2（4/5），继承进化前关键词「守护」。
**原文描述**
进化后 4/5：守护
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
进化后标准 +2/+2（4/5），继承进化前常驻触发「每当自己使用法术卡时，回复自己的主战者1点生命值」。
**原文描述**
进化后 4/5：每当自己使用法术卡时，回复自己的主战者1点生命值。
**结论**
通过

---

### 101321020 《幻影巫术师》
**PyAST**
```
card 101321020 "幻影巫术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2, evolved_attack=3, evolved_life=4):
    evolve:
        spellboost self:hand All by 2
```
**真实效果**
进化后身材为 3/4；进化时发动2次魔力增幅。
**原文描述**
进化后 3/4：进化时 发动2次魔力增幅 。
**结论**
通过

---

### 101211090 《见习骑兵》
**PyAST**
```
card 101211090 "见习骑兵" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前关键词「疾驰」。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 101231030 《执宝杖的司令官》
**PyAST**
```
card 101231030 "执宝杖的司令官" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=3, evolved_attack=4, evolved_life=3):
    evolve:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +2/+2
```
**真实效果**
进化后身材为 4/3；进化时给予1个自己的士兵随从+2/+2效果。
**原文描述**
进化后 4/3：进化时 给予1个自己的士兵随从+2/+2效果。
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
进化后标准 +2/+2（6/6），继承进化前效果「如果复仇状态未发动，则无法进行攻击」。
**原文描述**
进化后 6/6：如果复仇 状态未发动，则这个随从无法进行攻击。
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
进化后标准 +2/+2（4/5），继承进化前回合结束时效果「如果自己的主战者生命值少于敌方主战者，则会给予敌方的主战者2点伤害」。
**原文描述**
进化后 4/5：自己的回合结束时，如果自己的主战者生命值少于敌方主战者，则会给予敌方的主战者2点伤害。
**结论**
通过

---

### 101621080 《狼魂吸血鬼》
**PyAST**
```
card 101621080 "狼魂吸血鬼" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=2, evolved_attack=3, evolved_life=4):
    evolve:
        deal 3 damage to self:leader
        deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 3/4；进化时给予双方的主战者各3点伤害。
**原文描述**
进化后 3/4：进化时 给予双方的主战者3点伤害。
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
进化后标准 +2/+2（4/5），继承进化前光环「在敌方的回合中，获得必杀效果」。
**原文描述**
进化后 4/5：在敌方的回合中，获得必杀 效果。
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
进化后标准 +2/+2（4/4），继承进化前关键词「守护」与光环「在敌方的回合中，受到的伤害-1」。
**原文描述**
进化后 4/4：守护 
在敌方的回合中，这个随从受到的伤害-1。
**结论**
通过

---

### 101721070 《光耀萨满》
**PyAST**
```
card 101721070 "光耀萨满" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2, evolved_attack=3, evolved_life=4):
    evolve:
        select self:board<Follower> +leader Choose(1)
        restore 4 life to $selected
```
**真实效果**
进化后身材为 3/4；进化时回复自己的主战者或1个自己的随从4点生命值。
**原文描述**
进化后 3/4：进化时 回复自己的主战者或1个自己的随从4点生命值。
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
进化后标准 +2/+2（3/4），继承进化前关键词「潜行」与常驻触发「每当护符进入自己的战场时，获得+1/+1效果」。
**原文描述**
进化后 3/4：潜行 
每当护符进入自己的战场时，获得+1/+1效果。
**结论**
通过

---

### 101411030 《龙骑士·埃拉》
**PyAST**
```
card 101411030 "龙骑士·埃拉" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=1):
    last_words:
        gain_max_pp 1
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前谢幕曲「使自己的PP最大值+1」。
**原文描述**
进化后 4/4：谢幕曲 使自己的PP最大值+1。
**结论**
通过

---

### 101411040 《邪翼双头龙》
**PyAST**
```
card 101411040 "邪翼双头龙" (Follower, clan=龙族, cost=3, atk=1, life=4, rarity=1):
    aura:
        if overflow:
            buff $self +3/+0
```
**真实效果**
进化后标准 +2/+2（3/6），继承进化前光环「如果觉醒状态已发动，则会获得+3/+0效果」。
**原文描述**
进化后 3/6：如果觉醒 状态已发动，则会获得+3/+0效果。
**结论**
通过

---

### 101411100 《大鹏鸟》
**PyAST**
```
card 101411100 "大鹏鸟" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=1):
    strike:
        buff $self +2/+0 [dur=ThisTurn]
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前攻击时效果「到回合结束为止，获得+2/+0效果」。
**原文描述**
进化后 4/4：攻击时 到回合结束为止，获得+2/+0效果。
**结论**
通过

---

### 101411120 《圣白龙》
**PyAST**
```
card 101411120 "圣白龙" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=1):
    keywords: [not_be_attacked]
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前关键词「无法对这个随从进行攻击」。
**原文描述**
进化后 4/4：无法对这个随从进行攻击。
**结论**
通过

---

### 101421030 《天龙之女·艾琪卡》
**PyAST**
```
card 101421030 "天龙之女·艾琪卡" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=2, evolved_attack=3, evolved_life=4):
    evolve:
        gain_max_pp 1
```
**真实效果**
进化后身材为 3/4；进化时使自己的PP最大值+1。
**原文描述**
进化后 3/4：进化时 使自己的PP最大值+1。
**结论**
通过

---

### 101421080 《被封印的古代巨龙》
**PyAST**
```
card 101421080 "被封印的古代巨龙" (Follower, clan=龙族, cost=3, atk=4, life=3, rarity=2, evolved_attack=5, evolved_life=4):
    keywords: [ward, cannot_attack]
    on_evolve:
        remove_keyword cannot_attack from $self
```
**真实效果**
进化后身材为 5/4，保留关键词「守护」；进化时移除「无法攻击」效果（可以进行攻击）。
**原文描述**
进化后 5/4：守护 
（可以进行攻击）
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
进化后标准 +2/+2（4/5），继承进化前关键词「潜行」。
**原文描述**
进化后 4/5：潜行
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
进化后标准 +2/+2（5/4），继承进化前谢幕曲「给予敌方的主战者2点伤害」。
**原文描述**
进化后 5/4：谢幕曲 给予敌方的主战者2点伤害。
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
进化后标准 +2/+2（5/3），继承进化前谢幕曲「召唤1个骷髅士兵到战场上」。
**原文描述**
进化后 5/3：谢幕曲 召唤1个骷髅士兵到战场上。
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
进化后标准 +2/+2（5/4），继承进化前回合结束时效果「自己的墓场+1」。
**原文描述**
进化后 5/4：自己的回合结束时，自己的墓场+1。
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
进化后标准 +2/+2（4/4），继承进化前谢幕曲「给予敌方的随从全体1点伤害」。
**原文描述**
进化后 4/4：谢幕曲 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101121080 《魔法精灵公主》
**PyAST**
```
card 101121080 "魔法精灵公主" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2, evolved_attack=4, evolved_life=5):
    evolve:
        add_to_hand 2 #900111010
        set_cost $created to 0
```
**真实效果**
进化后身材为 4/5；进化时增加2张妖精卡片到手牌中，并使其消费转变为0。
**原文描述**
进化后 4/5：进化时 增加2张妖精卡片到手牌中，并使其消费转变为0。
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
进化后标准 +2/+2（6/5），继承进化前常驻触发「自己的其他攻击力为1的随从进行攻击时，给予敌方的主战者1点伤害」。
**原文描述**
进化后 6/5：自己的其他攻击力为1的随从进行攻击时，给予敌方的主战者1点伤害。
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
进化后标准 +2/+2（4/4），继承进化前常驻触发「使每个自己的妖精进入战场时，都会变身为花仙剑士（进化前状态）」。
**原文描述**
进化后 4/4：使每个自己的妖精进入战场时，都会变身为花仙剑士。（妖精变成的花仙剑士为进化前状态）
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
进化后标准 +2/+2（6/5），继承进化前关键词「无法被敌方能力指定」。
**原文描述**
进化后 6/5：敌方的能力无法指定此卡片。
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
进化后标准 +2/+2（6/7），继承进化前常驻能力「无法使用自己手牌中的随从卡（离场失效）」。
**原文描述**
进化后 6/7：这个随从进入战场时，给予自己的主战者「无法使用自己手牌中的随从卡」效果。此能力在这个随从离场时失效。
**结论**
通过

---

### 101311100 《高阶炼金术师》
**PyAST**
```
card 101311100 "高阶炼金术师" (Follower, clan=巫师, cost=4, atk=2, life=3, rarity=1, evolved_attack=4, evolved_life=7):
    fanfare:
        pay earth_sigil(1):
            restore 5 life to self:leader
```
**真实效果**
进化后身材为 4/7，无进化后追加效果。
**原文描述**
进化后 4/7：(无效果)
**结论**
通过

---

### 101341020 《默林》
**PyAST**
```
card 101341020 "默林" (Follower, clan=巫师, cost=4, atk=3, life=2, rarity=4, evolved_attack=4, evolved_life=3):
    fanfare:
        tutor self:deck<Spell> Random(1) where has state HasOnSpellboost
    strike:
        spellboost self:hand All by 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后身材为 4/3，继承攻击时发动魔力增幅效果；进化时触发入场曲（随机从牌堆抽取1张具有魔力增幅效果的法术卡）。
**原文描述**
进化后 4/3：进化时 随机将1张有魔力增幅 效果的法术卡，由自己的牌堆抽取到手牌中。
攻击时 发动魔力增幅 效果。
**结论**
通过

---

### 101221030 《被诅咒的将军》
**PyAST**
```
card 101221030 "被诅咒的将军" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        grant_keyword storm to $trigger
```
**真实效果**
进化后标准 +2/+2（5/5），继承进化前常驻触发「使每个士兵随从进入自己的战场时，都会获得疾驰效果」。
**原文描述**
进化后 5/5：使每个士兵随从进入自己的战场时，都会获得疾驰 效果。
**结论**
通过

---

### 101221100 《剑豪》
**PyAST**
```
card 101221100 "剑豪" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=2, evolved_attack=5, evolved_life=4):
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 5
        destroy $selected
```
**真实效果**
进化后身材为 5/4；进化时破坏1个攻击力为5以上的敌方随从。
**原文描述**
进化后 5/4：进化时 破坏1个攻击力为5以上的敌方随从。
**结论**
通过

---

### 101231050 《无惧的先锋·雷瑟姆》
**PyAST**
```
card 101231050 "无惧的先锋·雷瑟姆" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=3):
    strike:
        summon 1 #900211010
```
**真实效果**
进化后标准 +2/+2（6/5），继承进化前攻击时效果「召唤1个骑士到战场上」。
**原文描述**
进化后 6/5：攻击时 召唤1个骑士到战场上。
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
进化后标准 +2/+2（6/6），继承进化前攻击时效果「给予自己的主战者2点伤害」。
**原文描述**
进化后 6/6：攻击时 给予自己的主战者2点伤害。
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
进化后标准 +2/+2（8/6），继承进化前关键词「守护」。
**原文描述**
进化后 8/6：守护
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
进化后标准 +2/+2（5/6），继承进化前光环「在敌方的回合中，获得+2/+0效果」。
**原文描述**
进化后 5/6：在敌方的回合中，获得+2/+0效果。
**结论**
通过

---

### 101721040 《残暴的女修士》
**PyAST**
```
card 101721040 "残暴的女修士" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=2, evolved_attack=5, evolved_life=4):
    evolve:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 2
```
**真实效果**
进化后身材为 5/4；进化时使1个自己的护符减少2回合倒数。
**原文描述**
进化后 5/4：进化时 使1个自己的护符减少2回合倒数 。
**结论**
通过

---

### 101421040 《利维坦》
**PyAST**
```
card 101421040 "利维坦" (Follower, clan=龙族, cost=4, atk=6, life=5, rarity=2):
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
进化后标准 +2/+2（8/7），继承进化前效果「如果觉醒状态未发动，则无法进行攻击」。
**原文描述**
进化后 8/7：如果觉醒 状态未发动，则这个随从无法进行攻击。
**结论**
通过

---

### 101431070 《死雾魔龙》
**PyAST**
```
card 101431070 "死雾魔龙" (Follower, clan=龙族, cost=4, atk=2, life=2, rarity=3):
    keywords: [not_be_attacked]
    turn_start turn=Self:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
进化后标准 +2/+2（4/4），继承进化前关键词「无法被攻击」与回合开始时效果「给予其他随从全体1点伤害」。
**原文描述**
进化后 4/4：无法对这个随从进行攻击。
自己的回合开始时，给予其他随从全体1点伤害。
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
进化后标准 +2/+2（5/6），继承进化前常驻触发「每当自己的其他随从被破坏时，获得+1/+0效果」。
**原文描述**
进化后 5/6：每当自己的其他随从被破坏时，获得+1/+0效果。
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
进化后标准 +2/+2（6/3），继承进化前常驻触发「每当自己的其他随从被破坏时，获得潜行效果」。
**原文描述**
进化后 6/3：每当自己的其他随从被破坏时，获得潜行 效果。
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
进化后标准 +2/+2（5/9），继承进化前关键词「守护」。
**原文描述**
进化后 5/9：守护
**结论**
通过

---

### 101031020 《风神》
**PyAST**
```
card 101031020 "风神" (Follower, clan=中立, cost=5, atk=1, life=3, rarity=1, evolved_attack=5, evolved_life=7):
    fanfare:
        buff self:board<Follower> All +1/+0
    turn_start turn=Self:
        buff self:board<Follower> All +1/+0
```
**真实效果**
进化后身材为 5/7，继承进化前回合开始时效果「给予自己的随从全体+1/+0效果」。
**原文描述**
进化后 5/7：自己的回合开始时，给予自己的随从全体+1/+0效果。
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
进化后标准 +2/+2（6/7），继承进化前关键词「守护」。
**原文描述**
进化后 6/7：守护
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
进化后标准 +2/+2（5/8），继承进化前常驻触发「敌方的回合中，敌方的随从进行攻击时，给予该随从1点伤害」。
**原文描述**
进化后 5/8：敌方的回合中，敌方的随从进行攻击时，给予该随从1点伤害。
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
进化后标准 +2/+2（6/6），继承进化前常驻触发「每当自己使用法术卡时，获得+1/+1效果」。
**原文描述**
进化后 6/6：每当自己使用法术卡时，获得+1/+1效果。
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
进化后标准 +2/+2（5/7），继承进化前常驻触发「每当自己使用法术卡时，给予敌方的随从全体1点伤害」。
**原文描述**
进化后 5/7：每当自己使用法术卡时，给予敌方的随从全体1点伤害。
**结论**
通过

---

### 101241020 《皇家剑士·奥蕾莉亚》
**PyAST**
```
card 101241020 "皇家剑士·奥蕾莉亚" (Follower, clan=皇家护卫, cost=5, atk=2, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        buff $self +count(opponent:board<Follower> All)/+0
        if count(opponent:board<Follower> All) >= 3:
            grant_keyword untouchable to $self
```
**真实效果**
进化后标准 +2/+2（4/8），继承进化前关键词「守护」。
**原文描述**
进化后 4/8：守护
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
进化后标准 +2/+2（6/4），继承进化前谢幕曲「召唤1只丛林蝙蝠到战场上」。
**原文描述**
进化后 6/4：谢幕曲 召唤1只丛林蝙蝠到战场上。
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
进化后标准 +2/+2（5/7），继承进化前回合结束时效果「如果自己的主战者生命值少于敌方主战者，则会给予敌方的主战者与随机1个敌方的随从各2点伤害」。
**原文描述**
进化后 5/7：自己的回合结束时，自己的主战者生命值如果少于敌方主战者，则会给予敌方的主战者与随机1个敌方的随从各2点伤害。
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
进化后标准 +2/+2（3/8），继承进化前关键词「守护」与光环「在敌方的回合中，获得+4/+0效果」。
**原文描述**
进化后 3/8：守护 
在敌方的回合中，获得+4/+0效果。
**结论**
通过

---

### 101421050 《雷霆之贝西摩斯》
**PyAST**
```
card 101421050 "雷霆之贝西摩斯" (Follower, clan=龙族, cost=5, atk=6, life=6, rarity=2):
    last_words:
        deal 2 damage to self:board<Follower> All
        deal 2 damage to self:leader
```
**真实效果**
进化后标准 +2/+2（8/8），继承进化前谢幕曲「给予自己的主战者与自己的随从全体2点伤害」。
**原文描述**
进化后 8/8：谢幕曲 给予自己的主战者与自己的随从全体2点伤害。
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
进化后标准 +2/+2（6/7），继承进化前常驻触发「每当自己的其他随从被破坏时，回复自己的主战者2点生命值」。
**原文描述**
进化后 6/7：每当自己的其他随从被破坏时，回复自己的主战者2点生命值。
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
进化后标准 +2/+2（4/7），继承进化前关键词「必杀」。
**原文描述**
进化后 4/7：必杀
**结论**
通过

---

### 101521100 《杜拉汉》
**PyAST**
```
card 101521100 "杜拉汉" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2, evolved_attack=5, evolved_life=6):
    evolve:
        gain_shadows 4
```
**真实效果**
进化后身材为 5/6；进化时自己的墓场+4。
**原文描述**
进化后 5/6：进化时 自己的墓场+4。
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
进化后标准 +2/+2（6/8），继承进化前关键词「守护」。
**原文描述**
进化后 6/8：守护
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
进化后标准 +2/+2（7/6），继承进化前常驻触发「每当自己使用法术卡时，召唤1个泥尘巨像到战场上」。
**原文描述**
进化后 7/6：每当自己使用法术卡时，召唤1个泥尘巨像到战场上。
**结论**
通过

---

### 101241010 《海底都市霸主·乙姬》
**PyAST**
```
card 101241010 "海底都市霸主·乙姬" (Follower, clan=皇家护卫, cost=6, atk=3, life=6, rarity=4, evolved_attack=4, evolved_life=6):
    fanfare:
        summon 5 #90043110
```
**真实效果**
进化后身材为 4/6，无进化后追加效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 101241030 《椿》
**PyAST**
```
card 101241030 "椿" (Follower, clan=皇家护卫, cost=6, atk=4, life=3, rarity=4):
    keywords: [ambush]
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 5
        destroy $selected
```
**真实效果**
进化后标准 +2/+2（6/5），继承进化前关键词「潜行」。
**原文描述**
进化后 6/5：潜行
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
进化后标准 +2/+2（7/6），继承进化前攻击时效果「如果对随从进行攻击，则会在计算伤害之前便破坏目标随从」。
**原文描述**
进化后 7/6：攻击时 如果对随从进行攻击，则会在计算伤害之前便破坏目标随从。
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
进化后标准 +2/+2（8/6），继承进化前关键词「无法被敌方能力指定」。
**原文描述**
进化后 8/6：敌方的能力无法指定此卡片。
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
进化后标准 +2/+2（8/8），继承进化前关键词「无法攻击敌方的主战者」。
**原文描述**
进化后 8/8：这个随从无法攻击敌方的主战者。
**结论**
通过

---

### 101731020 《大主教·雷莉亚》
**PyAST**
```
card 101731020 "大主教·雷莉亚" (Follower, clan=主教, cost=6, atk=0, life=6, rarity=3, evolved_attack=0, evolved_life=8):
    aura:
        grant_keyword attack_by_life to self:board<Follower> All
```
**真实效果**
进化后身材为 0/8，继承进化前光环「只要这个随从在战场上，自己的随从全体与新进入自己战场的随从进行攻击或受到攻击时，给予的伤害变更为与生命值等量的伤害」。
**原文描述**
进化后 0/8：只要这个随从在战场上，自己的随从全体与新进入自己战场的随从进行攻击或受到攻击时，给予的伤害不采计攻击力，变更为给予与生命值等量的伤害。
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
进化后标准 +2/+2（5/7），继承进化前关键词「疾驰」与回合结束时效果「生命值回复至上限」。
**原文描述**
进化后 5/7：疾驰 
自己的回合结束时，这个随从的生命值会回复至上限。
**结论**
通过

---

### 101421100 《迷雾巨龙》
**PyAST**
```
card 101421100 "迷雾巨龙" (Follower, clan=龙族, cost=6, atk=4, life=3, rarity=2):
    keywords: [not_be_attacked]
```
**真实效果**
进化后标准 +2/+2（6/5），继承进化前关键词「无法对这个随从进行攻击」。
**原文描述**
进化后 6/5：无法对这个随从进行攻击。
**结论**
通过

---

### 101441020 《黑龙骑士·法露特》
**PyAST**
```
card 101441020 "黑龙骑士·法露特" (Follower, clan=龙族, cost=6, atk=5, life=1, rarity=4):
    keywords: [storm]
    fanfare:
        if overflow:
            grant_keyword not_be_attacked to $self
```
**真实效果**
进化后标准 +2/+2（7/3），继承进化前关键词「疾驰」与觉醒状态效果「无法对这个随从进行攻击」。
**原文描述**
进化后 7/3：疾驰 
如果觉醒 状态已发动，则无法对这个随从进行攻击。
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
进化后标准 +2/+2（7/6），继承进化前常驻触发「每当自己的其他随从被破坏时，抽取1张卡片」。
**原文描述**
进化后 7/6：每当自己的其他随从被破坏时，抽取1张卡片。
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
进化后标准 +2/+2（5/5），继承进化前关键词「疾驰」。
**原文描述**
进化后 5/5：疾驰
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
进化后标准 +2/+2（6/4），继承进化前常驻触发「每当自己使用法术卡时，召唤1只飞龙到战场上」。
**原文描述**
进化后 6/4：每当自己使用法术卡时，召唤1只飞龙到战场上。
**结论**
通过

---

### 101231040 《铁卫战将》
**PyAST**
```
card 101231040 "铁卫战将" (Follower, clan=皇家护卫, cost=7, atk=5, life=6, rarity=3):
    keywords: [ward]
    last_words:
        summon 1 #900211060
```
**真实效果**
进化后标准 +2/+2（7/8），继承进化前关键词「守护」与谢幕曲「召唤1个神盾卫士到战场上」。
**原文描述**
进化后 7/8：守护 
谢幕曲 召唤1个神盾卫士到战场上。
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
进化后标准 +2/+2（6/6），继承进化前关键词「疾驰」。
**原文描述**
进化后 6/6：疾驰
**结论**
通过

---

### 101411080 《闇骸龙》
**PyAST**
```
card 101411080 "闇骸龙" (Follower, clan=龙族, cost=7, atk=4, life=7, rarity=1):
    strike:
        buff $self +4/+0 [dur=ThisTurn]
```
**真实效果**
进化后标准 +2/+2（6/9），继承进化前攻击时效果「到回合结束为止，获得+4/+0效果」。
**原文描述**
进化后 6/9：攻击时 到回合结束为止，获得+4/+0效果。
**结论**
通过

---

### 101431060 《海德拉》
**PyAST**
```
card 101431060 "海德拉" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=3):
    keywords: [max_attacks_per_turn(2)]
```
**真实效果**
进化后标准 +2/+2（7/7），继承进化前效果「在1回合中可进行2次攻击」。
**原文描述**
进化后 7/7：这个随从在1回合中可进行2次攻击。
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
进化后标准 +2/+2（7/6），继承进化前关键词「疾驰」。
**原文描述**
进化后 7/6：疾驰
**结论**
通过

---

### 101041020 《路西法》
**PyAST**
```
card 101041020 "路西法" (Follower, clan=中立, cost=8, atk=6, life=7, rarity=2, evolved_attack=9, evolved_life=8):
    turn_end turn=Self:
        if is Evolved:
            deal 4 damage to opponent:leader
        else:
            restore 4 life to self:leader
```
**真实效果**
进化后身材为 9/8；自己的回合结束时，若已进化则给予敌方的主战者4点伤害（进化前为回复自己主战者4点生命值）。
**原文描述**
进化后 9/8：自己的回合结束时，给予敌方的主战者4点伤害。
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
进化后标准 +2/+2（8/10），继承进化前关键词「守护」。
**原文描述**
进化后 8/10：守护
**结论**
通过

---

### 101231020 《龙人少女·夏洛特》
**PyAST**
```
card 101231020 "龙人少女·夏洛特" (Follower, clan=皇家护卫, cost=8, atk=4, life=7, rarity=3):
    keywords: [storm, ward]
```
**真实效果**
进化后标准 +2/+2（6/9），继承进化前关键词「疾驰」、「守护」。
**原文描述**
进化后 6/9：疾驰 
守护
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
进化后标准 +2/+2（9/9），继承进化前回合结束时效果「给予敌方的主战者1点伤害，并抽取1张卡片」。
**原文描述**
进化后 9/9：自己的回合结束时，给予敌方的主战者1点伤害，并抽取1张卡片。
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
进化后标准 +2/+2（9/9），继承进化前关键词「守护」。
**原文描述**
进化后 9/9：守护
**结论**
通过

---

### 101441030 《吉尔尼特拉》
**PyAST**
```
card 101441030 "吉尔尼特拉" (Follower, clan=龙族, cost=8, atk=3, life=1, rarity=4, evolved_attack=3, evolved_life=1):
    keywords: [storm]
    fanfare:
        summon 1 #900411010
    evolve:
        summon 1 #900411010
```
**真实效果**
进化后身材为 3/1，保留关键词「疾驰」；进化时召唤1只飞龙到战场上。
**原文描述**
进化后 3/1：疾驰 
进化时 召唤1只飞龙到战场上。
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
进化后标准 +2/+2（6/9），继承进化前关键词「守护」、「必杀」。
**原文描述**
进化后 6/9：守护 
必杀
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
进化后标准 +2/+2（7/7），继承进化前谢幕曲「召唤1个不死斗士·莫迪凯（进化前）到战场上」。
**原文描述**
进化后 7/7：谢幕曲 召唤1个不死斗士·莫迪凯（进化前）到战场上。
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
进化后标准 +2/+2（10/8），继承进化前常驻触发「在敌方的回合中，如果敌方的随从进行攻击，则会给予该随从-2/-0效果」。
**原文描述**
进化后 10/8：在敌方的回合中，如果敌方的随从进行攻击，则会给予该随从-2/-0效果。
**结论**
通过

---

### 101431020 《创世龙》
**PyAST**
```
card 101431020 "创世龙" (Follower, clan=龙族, cost=10, atk=7, life=9, rarity=3):
    keywords: [storm]
```
**真实效果**
进化后标准 +2/+2（9/11），继承进化前关键词「疾驰」。
**原文描述**
进化后 9/11：疾驰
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
进化后标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 101211120 《斥候军团兵》
**PyAST**
```
card 101211120 "斥候军团兵" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=1):
```
**真实效果**
进化后标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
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
进化后标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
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
进化后标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 101411010 《银白幼龙》
**PyAST**
```
card 101411010 "银白幼龙" (Follower, clan=龙族, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if overflow:
            draw 1
```
**真实效果**
进化后标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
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
进化后标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 101211030 《宫廷剑士》
**PyAST**
```
card 101211030 "宫廷剑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+0
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 101211040 《暴风战士》
**PyAST**
```
card 101211040 "暴风战士" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=1):
```
**真实效果**
进化后标准 +2/+2（5/3），无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 101211050 《人马斥候》
**PyAST**
```
card 101211050 "人马斥候" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 101221010 《女仆事务长》
**PyAST**
```
card 101221010 "女仆事务长" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 指挥官
```
**真实效果**
进化后标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 101221020 《刺客》
**PyAST**
```
card 101221020 "刺客" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 指挥官
        grant_keyword ambush to $selected
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 101221090 《公主的近卫兵》
**PyAST**
```
card 101221090 "公主的近卫兵" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where prop:Cost == 1
        buff $selected +1/+0
```
**真实效果**
进化后标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
进化后标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 101411020 《暴岚的巨龙》
**PyAST**
```
card 101411020 "暴岚的巨龙" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 101411060 《沙暴龙》
**PyAST**
```
card 101411060 "沙暴龙" (Follower, clan=龙族, cost=2, atk=1, life=4, rarity=1):
```
**真实效果**
进化后标准 +2/+2（3/6），无进化后效果。
**原文描述**
进化后 3/6：(无效果)
**结论**
通过

---

### 101411110 《火焰蜥蜴》
**PyAST**
```
card 101411110 "火焰蜥蜴" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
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
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（5/3），无进化后效果。
**原文描述**
进化后 5/3：(无效果)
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
进化后标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 101211060 《剑术教官》
**PyAST**
```
card 101211060 "剑术教官" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+1
```
**真实效果**
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 101211100 《骄傲的园艺师》
**PyAST**
```
card 101211100 "骄傲的园艺师" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            buff $self +1/+1
```
**真实效果**
进化后标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 101221050 《舰队指挥官》
**PyAST**
```
card 101221050 "舰队指挥官" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        grant_keyword ward to self:board<Follower> All where has trait 士兵
```
**真实效果**
进化后标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 101221070 《任性的公主》
**PyAST**
```
card 101221070 "任性的公主" (Follower, clan=皇家护卫, cost=3, atk=2, life=1, rarity=2):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 1
```
**真实效果**
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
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
进化后标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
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
进化后标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 101611130 《恶魔射手》
**PyAST**
```
card 101611130 "恶魔射手" (Follower, clan=吸血鬼, cost=3, atk=4, life=1, rarity=1):
```
**真实效果**
进化后标准 +2/+2（6/3），无进化后效果。
**原文描述**
进化后 6/3：(无效果)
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
进化后标准 +2/+2（3/6），无进化后效果。
**原文描述**
进化后 3/6：(无效果)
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
进化后标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 101421010 《龙人公主》
**PyAST**
```
card 101421010 "龙人公主" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if overflow:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 101421090 《王牌龙骑士》
**PyAST**
```
card 101421090 "王牌龙骑士" (Follower, clan=龙族, cost=3, atk=0, life=3, rarity=2):
    fanfare:
        buff $self +maxof prop:Attack(self:board<Follower> other All)/+0
```
**真实效果**
进化后标准 +2/+2（2/5），无进化后效果。
**原文描述**
进化后 2/5：(无效果)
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
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 101011020 《沙漠骑士》
**PyAST**
```
card 101011020 "沙漠骑士" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
```
**真实效果**
进化后标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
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
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 101211070 《勇猛的骑士》
**PyAST**
```
card 101211070 "勇猛的骑士" (Follower, clan=皇家护卫, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #900211030
```
**真实效果**
进化后标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 101231010 《影夜暗杀者》
**PyAST**
```
card 101231010 "影夜暗杀者" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        grant_keyword ambush to self:board<Follower> other All
```
**真实效果**
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（4/7），无进化后效果。
**原文描述**
进化后 4/7：(无效果)
**结论**
通过

---

### 101711100 《虔诚的女修士》
**PyAST**
```
card 101711100 "虔诚的女修士" (Follower, clan=主教, cost=4, atk=1, life=6, rarity=1):
```
**真实效果**
进化后标准 +2/+2（3/8），无进化后效果。
**原文描述**
进化后 3/8：(无效果)
**结论**
通过

---

### 101411050 《闪光魔弹翼龙》
**PyAST**
```
card 101411050 "闪光魔弹翼龙" (Follower, clan=龙族, cost=4, atk=4, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后标准 +2/+2（6/4），无进化后效果。
**原文描述**
进化后 6/4：(无效果)
**结论**
通过

---

### 101421020 《死亡收割者》
**PyAST**
```
card 101421020 "死亡收割者" (Follower, clan=龙族, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
进化后标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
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
进化后标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（4/6），无进化后效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 101211080 《守护骑士》
**PyAST**
```
card 101211080 "守护骑士" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword ward to $self
```
**真实效果**
进化后标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 101221040 《珀西瓦里》
**PyAST**
```
card 101221040 "珀西瓦里" (Follower, clan=皇家护卫, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        deal count(self:board<Follower> All where has trait 士兵) damage to opponent:leader
```
**真实效果**
进化后标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 101221060 《贵族骑士》
**PyAST**
```
card 101221060 "贵族骑士" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        summon 2 #900211010
```
**真实效果**
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 101411070 《海剑龙》
**PyAST**
```
card 101411070 "海剑龙" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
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
进化后标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后标准 +2/+2（7/6），无进化后效果。
**原文描述**
进化后 7/6：(无效果)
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
进化后标准 +2/+2（7/6），无进化后效果。
**原文描述**
进化后 7/6：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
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
进化后标准 +2/+2（7/6），无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 101211130 《战地铁骑兵》
**PyAST**
```
card 101211130 "战地铁骑兵" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=1):
    fanfare:
        summon 1 #900211010
```
**真实效果**
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 101211140 《海军上将》
**PyAST**
```
card 101211140 "海军上将" (Follower, clan=皇家护卫, cost=6, atk=4, life=4, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +2/+2
```
**真实效果**
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 101421060 《恶魔龙骑士》
**PyAST**
```
card 101421060 "恶魔龙骑士" (Follower, clan=龙族, cost=6, atk=5, life=3, rarity=2):
    fanfare:
        select opponent:board<Amulet> Choose(1)
        destroy $selected
```
**真实效果**
进化后标准 +2/+2（7/5），无进化后效果。
**原文描述**
进化后 7/5：(无效果)
**结论**
通过

---

### 101431030 《绯天炎龙骑兵》
**PyAST**
```
card 101431030 "绯天炎龙骑兵" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        select self:hand Choose(1)
        reduce_cost $selected by 2
```
**真实效果**
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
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
进化后标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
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
进化后标准 +2/+2（7/9），无进化后效果。
**原文描述**
进化后 7/9：(无效果)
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
进化后标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 101411130 《急冻的魔龙》
**PyAST**
```
card 101411130 "急冻的魔龙" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 101421070 《神龙》
**PyAST**
```
card 101421070 "神龙" (Follower, clan=龙族, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 2
```
**真实效果**
进化后标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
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
进化后标准 +2/+2（7/6），无进化后效果。
**原文描述**
进化后 7/6：(无效果)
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
进化后标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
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
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 101221110 《愤怒的将军》
**PyAST**
```
card 101221110 "愤怒的将军" (Follower, clan=皇家护卫, cost=8, atk=6, life=6, rarity=2):
    fanfare:
        recover_pp count(self:board<Follower> other All)
```
**真实效果**
进化后标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 101411090 《地狱炎龙》
**PyAST**
```
card 101411090 "地狱炎龙" (Follower, clan=龙族, cost=8, atk=8, life=8, rarity=1):
```
**真实效果**
进化后标准 +2/+2（10/10），无进化后效果。
**原文描述**
进化后 10/10：(无效果)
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
进化后标准 +2/+2（8/9），无进化后效果。
**原文描述**
进化后 8/9：(无效果)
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
进化后标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 101431050 《宝石龙》
**PyAST**
```
card 101431050 "宝石龙" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后标准 +2/+2（8/7），无进化后效果。
**原文描述**
进化后 8/7：(无效果)
**结论**
通过

---

### 101441010 《法夫纳》
**PyAST**
```
card 101441010 "法夫纳" (Follower, clan=龙族, cost=9, atk=8, life=10, rarity=4):
    fanfare:
        deal 2 damage to any:board<Follower> other All
```
**真实效果**
进化后标准 +2/+2（10/12），无进化后效果。
**原文描述**
进化后 10/12：(无效果)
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
进化后标准 +2/+2（10/10），无进化后效果。
**原文描述**
进化后 10/10：(无效果)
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
进化后标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过
