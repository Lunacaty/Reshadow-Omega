# Darkness Evolved / 暗影进化 (sv1-darkness) 全量检查

### 102011010 《帝国猛玛象》

**PyAST**
```
card 102011010 "帝国猛玛象" (Follower, clan=中立, cost=7, atk=6, life=7, rarity=1):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102011020 《愤怒的双头巨魔》

**PyAST**
```
card 102011020 "愤怒的双头巨魔" (Follower, clan=中立, cost=6, atk=4, life=5, rarity=1):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
守护

**结论**
通过

### 102014030 《殒命之舞》

**PyAST**
```
card 102014030 "殒命之舞" (Spell, clan=中立, cost=5, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        deal 2 damage to opponent:leader
```

**真实效果**
选择1个敌方随从，破坏该随从，并对敌方主战者造成2点伤害。

**原文描述**
破坏1个敌方的随从， 并给予敌方的主战者2点伤害。

**结论**
通过

### 102014040 《魔法书的解析》

**PyAST**
```
card 102014040 "魔法书的解析" (Spell, clan=中立, cost=6, rarity=1):
    on_play:
        draw 3
```

**真实效果**
抽取3张卡片。

**原文描述**
抽取3张卡片。

**结论**
通过

### 102021020 《独角兽舞者·独角子》

**PyAST**
```
card 102021020 "独角兽舞者·独角子" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    turn_start turn=Self:
        restore 2 life to self:leader
```

**真实效果**
自己的回合开始时，回复自己的主战者2点生命值。

**原文描述**
自己的回合开始时，回复自己的主战者2点生命值。

**结论**
通过

### 102021030 《蛋蛋先生》

**PyAST**
```
card 102021030 "蛋蛋先生" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102024010 《烈焰魔弹》

**PyAST**
```
card 102024010 "烈焰魔弹" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if is Evolved($selected):
            deal 5 damage to $selected
        else:
            deal 3 damage to $selected
```

**真实效果**
选择1个敌方随从；若其已进化则造成5点伤害，否则造成3点伤害。

**原文描述**
给予1个敌方的随从3点伤害。 如果该随从为进化后状态，则会由原本的3点伤害转变为5点伤害。

**结论**
通过

### 102031020 《大天使·蕾娜》

**PyAST**
```
card 102031020 "大天使·蕾娜" (Follower, clan=中立, cost=8, atk=5, life=5, rarity=3):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102031030 《禁忌魔像》

**PyAST**
```
card 102031030 "禁忌魔像" (Follower, clan=中立, cost=2, atk=0, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where is Evolved) >= 2:
            buff $self +4/+2
```

**真实效果**
守护。入场曲：若自己场上有2个以上已进化随从，获得+4/+2。

**原文描述**
守护  入场曲 如果自己的战场上进化后的随从有2个以上，则会获得+4/+2效果。

**结论**
通过

### 102041010 《黑暗天使·奥莉薇》

**PyAST**
```
card 102041010 "黑暗天使·奥莉薇" (Follower, clan=中立, cost=9, atk=4, life=4, rarity=4):
    fanfare:
        counter ep = 3
```

**真实效果**
入场曲：使自己的EP变为3。

**原文描述**
入场曲 使自己的EP转变为3点。

**结论**
通过

### 102041020 《奥丁》

**PyAST**
```
card 102041020 "奥丁" (Follower, clan=中立, cost=8, atk=4, life=3, rarity=4):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        banish $selected
```

**真实效果**
入场曲：选择1个敌方随从或护符，使其消失。

**原文描述**
入场曲 使1个敌方的随从或1个敌方的护符消失。

**结论**
通过

### 102111010 《香水矮人》

**PyAST**
```
card 102111010 "香水矮人" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            grant_keyword cannot_attack to opponent:board<Follower> Random(1) [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：若自己场上有已进化随从，随机使1个敌方随从直到敌方回合结束为止无法攻击。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会使1个敌方的随从于下个回合无法进行攻击。

**结论**
错误：PyAST 使用 Random(1) 随机选择目标，原文为指定1个敌方随从（Choose(1)）。

### 102111020 《精灵吟游诗人》

**PyAST**
```
card 102111020 "精灵吟游诗人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        add_to_hand 1 #900111010
```

**真实效果**
每当自己的其他随从进化时，增加1张妖精（#900111010）到手牌中。

**原文描述**
每当其他的随从进化时，增加1张妖精卡片到手牌中。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102111030 《治愈精灵》

**PyAST**
```
card 102111030 "治愈精灵" (Follower, clan=精灵, cost=3, atk=1, life=3, rarity=1):
    on_enter on(self:board<Follower> other All):
        restore 1 life to self:leader
```

**真实效果**
每当自己的其他随从进入战场时，回复自己的主战者1点生命值。

**原文描述**
每当自己的其他随从进入战场时，回复自己的主战者1点生命值。

**结论**
通过

### 102111040 《林荫中的兽人》

**PyAST**
```
card 102111040 "林荫中的兽人" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword ambush to $self
```

**真实效果**
入场曲：若本回合已使用卡片数（含本卡）>=3，获得潜行。

**原文描述**
入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得潜行 效果。

**结论**
通过

### 102111060 《深绿守护者》

**PyAST**
```
card 102111060 "深绿守护者" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 2 #900111010
```

**真实效果**
守护。谢幕曲：增加2张妖精（#900111010）到手牌中。

**原文描述**
守护  谢幕曲 增加2张妖精卡片到手牌中。

**结论**
通过

### 102114050 《羽翅的光辉》

**PyAST**
```
card 102114050 "羽翅的光辉" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        if ctr:combo >= 3:
            draw 2
        else:
            draw 1
```

**真实效果**
若本回合已使用卡片数（含本卡）>=3，抽取2张卡片，否则抽取1张卡片。

**原文描述**
抽取1张卡片。 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本抽取1张卡片转变为抽取2张卡片。

**结论**
通过

### 102121010 《千年妖狐·尤埃尔》

**PyAST**
```
card 102121010 "千年妖狐·尤埃尔" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102121030 《太古森林守护神》

**PyAST**
```
card 102121030 "太古森林守护神" (Follower, clan=精灵, cost=6, atk=1, life=1, rarity=2):
    fanfare:
        buff $self +(count(self:hand All) - 1)/+(count(self:hand All) - 1)
```

**真实效果**
入场曲：获得+(自己手牌数-1)/+(自己手牌数-1)。

**原文描述**
入场曲 依「自己的其他手牌张数」获得+1/+1效果。

**结论**
通过

### 102121040 《精灵王·沃尔特》

**PyAST**
```
card 102121040 "精灵王·沃尔特" (Follower, clan=精灵, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        add_to_hand 2 #900111010
        set_cost self:hand<Follower> All where base_card_id==900111010 to 0
```

**真实效果**
入场曲：增加2张妖精（#900111010）到手牌中，并使手牌中所有妖精消费变为0。

**原文描述**
入场曲 增加2张妖精卡片到手牌中，并使其消费转变为0。

**结论**
错误：PyAST 将手牌中所有妖精消费变为0，原文仅使本次增加的2张妖精消费变为0。

### 102124020 《精灵的弓术》

**PyAST**
```
card 102124020 "精灵的弓术" (Spell, clan=精灵, cost=3, rarity=2):
    on_play:
        repeat ctr:combo times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**
随机对1个敌方随从造成1点伤害，重复本回合已使用卡片数（含本卡）次。

**原文描述**
随机给予1个敌方的随从1点伤害。这个行动将进行与「本回合中已使用的卡片张数（包含这张卡片）」同等次数。

**结论**
通过

### 102131010 《精灵骑士·辛西亚》

**PyAST**
```
card 102131010 "精灵骑士·辛西亚" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=3):
    on_attack on(self:board<Follower> other All):
        buff $trigger +1/+0
```

**真实效果**
自己的其他随从攻击时，使其获得+1/+0。

**原文描述**
自己的其他随从进行攻击时，给予该随从+1/+0效果。

**结论**
通过

### 102131020 《神箭手·塞尔文》

**PyAST**
```
card 102131020 "神箭手·塞尔文" (Follower, clan=精灵, cost=6, atk=4, life=6, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if prop:Attack($selected) <= 3:
            bounce $selected
        else:
            grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：选择1个敌方随从；若其攻击力<=3则使其回到手牌，否则使其直到敌方回合结束为止无法攻击。

**原文描述**
入场曲 使1个敌方的随从于下个回合无法进行攻击。 如果该随从的攻击力为3以下，则会由原本的使之无法攻击转变为回到手牌中。

**结论**
通过

### 102131030 《精灵少女·莉莎》

**PyAST**
```
card 102131030 "精灵少女·莉莎" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```

**真实效果**
入场曲：直到敌方回合结束为止，己方全体随从受到的能力伤害变为0。

**原文描述**
入场曲 到敌方的回合结束为止，给予自己的随从全体「能力给予的伤害皆转变为0」效果。（「攻击给予的伤害」不受影响）

**结论**
通过

### 102141010 《冰晶公主·蒂亚》

**PyAST**
```
card 102141010 "冰晶公主·蒂亚" (Follower, clan=精灵, cost=5, atk=1, life=1, rarity=4):
    fanfare:
        summon 1 #900141010
        if ctr:combo >= 3:
            evolve $created
            grant_keyword ward to $created
```

**真实效果**
入场曲：召唤1个冰晶光芒·伊芙（#900141010）；若本回合已使用卡片数（含本卡）>=3，使其进化并获得守护。

**原文描述**
入场曲 召唤1个冰晶光芒·伊芙到战场上。 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使该冰晶光芒·伊芙进化，并给予守护 效果。

**结论**
通过

### 102211010 《迅捷潜行者》

**PyAST**
```
card 102211010 "迅捷潜行者" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +1/+0
            grant_keyword ambush to $self
```

**真实效果**
入场曲：若自己场上有已进化随从，获得+1/+0与潜行。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会获得+1/+0与潜行 效果。

**结论**
通过

### 102211020 《勇战的旗手》

**PyAST**
```
card 102211020 "勇战的旗手" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #900211010
```

**真实效果**
每当自己的其他随从进化时，召唤1个骑士（#900211010）。

**原文描述**
每当其他的随从进化时，召唤1个骑士到战场上。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102211040 《突击队司令官》

**PyAST**
```
card 102211040 "突击队司令官" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        buff self:board<Follower> All where has trait 士兵 +1/+0
```

**真实效果**
入场曲：给予自己场上全体士兵随从+1/+0。

**原文描述**
入场曲 给予自己的士兵随从全体+1/+0效果。

**结论**
通过

### 102211050 《破阵之刃》

**PyAST**
```
card 102211050 "破阵之刃" (Follower, clan=皇室护卫, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(2) where has trait 士兵
```

**真实效果**
入场曲：从自己牌堆中随机抽取2张士兵随从卡。

**原文描述**
入场曲 随机将2张士兵卡，由自己的牌堆抽取到手牌中。

**结论**
通过

### 102211060 《幻象守卫者》

**PyAST**
```
card 102211060 "幻象守卫者" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
守护

**结论**
通过

### 102214040 《师长的教诲》

**PyAST**
```
card 102214040 "师长的教诲" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        buff $selected +1/+0 [dur=ThisTurn]
        draw 1
```

**真实效果**
选择场上任意1个随从，本回合中使其获得+1/+0，并抽取1张卡片。

**原文描述**
到回合结束为止， 给予1个自己的随从或1个敌方的随从+1/+0效果，并抽取1张卡片。

**结论**
通过

### 102221010 《女仆枪手·赛莉亚》

**PyAST**
```
card 102221010 "女仆枪手·赛莉亚" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102221020 《冷酷的暗杀者》

**PyAST**
```
card 102221020 "冷酷的暗杀者" (Follower, clan=皇室护卫, cost=3, atk=1, life=1, rarity=2):
    keywords: [bane]
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_keyword storm to $self
```

**真实效果**
必杀。入场曲：若自己场上有指挥官随从，获得疾驰。

**原文描述**
必杀  入场曲 如果自己的战场上有指挥官卡，则会获得疾驰 效果。

**结论**
通过

### 102221040 《甲贺女忍者》

**PyAST**
```
card 102221040 "甲贺女忍者" (Follower, clan=皇室护卫, cost=7, atk=3, life=3, rarity=2):
    keywords: [ambush]
    fanfare:
        summon 1 #102221040
```

**真实效果**
潜行。入场曲：召唤1个甲贺女忍者（#102221040）。

**原文描述**
潜行  入场曲 召唤1个甲贺女忍者到战场上。

**结论**
通过

### 102224040 《全力斩击》

**PyAST**
```
card 102224040 "全力斩击" (Spell, clan=皇室护卫, cost=2, rarity=2):
    on_play:
        if count(opponent:board<Follower> All) > count(self:board<Follower> All):
            summon 1 #900211010
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```

**真实效果**
若敌方随从数多于己方随从数，召唤1个骑士（#900211010）；选择1个敌方随从造成2点伤害。

**原文描述**
如果「敌方战场上的随从数」多于自己战场上的随从数，则会召唤1个骑士到战场上。 给予1个敌方的随从2点伤害。

**结论**
通过

### 102231010 《白银圣骑士》

**PyAST**
```
card 102231010 "白银圣骑士" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=3):
    keywords: [ward]
```

**真实效果**
守护。

**原文描述**
守护

**结论**
通过

### 102231030 《列奥尼达》

**PyAST**
```
card 102231030 "列奥尼达" (Follower, clan=皇室护卫, cost=9, atk=7, life=8, rarity=3):
    last_words:
        summon 1 #900241010
```

**真实效果**
谢幕曲：召唤1个列奥尼达的遗志（#900241010）。

**原文描述**
谢幕曲 召唤1个列奥尼达的遗志到战场上。

**结论**
通过

### 102232020 《盗贼的奥义》

**PyAST**
```
card 102232020 "盗贼的奥义" (Amulet, clan=皇室护卫, cost=3, rarity=3):
    turn_end turn=Self:
        buff self:board<Follower> All where has ambush +1/+1
```

**真实效果**
自己的回合结束时，给予自己场上所有具有潜行的随从+1/+1。

**原文描述**
自己的回合结束时，给予自己的战场上为潜行 状态的随从全体+1/+1效果。

**结论**
通过

### 102241010 《亚历山大》

**PyAST**
```
card 102241010 "亚历山大" (Follower, clan=皇室护卫, cost=8, atk=6, life=7, rarity=4):
    keywords: [rush, max_attacks_per_turn(14), cannot_attack_leaders]
```

**真实效果**
突进；1回合最多攻击14次；无法攻击主战者。

**原文描述**
突进  这个随从无法攻击敌方的主战者，但1回合中可对敌方的随从进行14次攻击。

**结论**
通过

### 102311020 《水晶魔击手》

**PyAST**
```
card 102311020 "水晶魔击手" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    on_evolve on(self:board<Follower> other All):
        spellboost self:hand All by 1
```

**真实效果**
每当自己的其他随从进化时，使自己所有手牌魔力增幅1次。

**原文描述**
每当其他的随从进化时，发动魔力增幅。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102311050 《幼年女巫·爱蜜儿》

**PyAST**
```
card 102311050 "幼年女巫·爱蜜儿" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    on_spellboost:
        modify_cost $self by -1
```

**真实效果**
魔力增幅：消费-1。

**原文描述**
魔力增幅 消费-1

**结论**
通过

### 102311060 《伟大的圣石像》

**PyAST**
```
card 102311060 "伟大的圣石像" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=1):
    last_words:
        summon 1 #900312010
```

**真实效果**
谢幕曲：召唤1个土之魔片（#900312010）。

**原文描述**
谢幕曲 召唤1个土之魔片到战场上。

**结论**
通过

### 102312050 《灼热的术式》

**PyAST**
```
card 102312050 "灼热的术式" (Amulet, clan=巫师, cost=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```

**真实效果**
入场曲：选择1个敌方随从，造成2点伤害。

**原文描述**
入场曲 给予1个敌方的随从2点伤害。

**结论**
通过

### 102314010 《魔女的雷击》

**PyAST**
```
card 102314010 "魔女的雷击" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if count(self:board<Follower> All where is Evolved) > 0:
            draw 1
```

**真实效果**
选择1个敌方随从造成4点伤害；若自己场上有已进化随从，抽取1张卡片。

**原文描述**
给予1个敌方的随从4点伤害。 如果自己的战场上有进化后的随从，则会抽取1张卡片。

**结论**
通过

### 102321010 《双子女巫·蕾米拉米》

**PyAST**
```
card 102321010 "双子女巫·蕾米拉米" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102321020 《暗影女巫》

**PyAST**
```
card 102321020 "暗影女巫" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        pay earth_sigil(1):
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            transform $selected into #900311020
```

**真实效果**
入场曲 土之秘术：选择1个敌方随从或护符，使其变身为泥尘巨像（#900311020）。

**原文描述**
入场曲 土之秘术 使1个敌方的随从或1个敌方的护符变身为泥尘巨像。

**结论**
通过

### 102324030 《连环实验》

**PyAST**
```
card 102324030 "连环实验" (Spell, clan=巫师, cost=7, rarity=2):
    on_play:
        repeat 1 + ctr:spellboost times:
            summon 1 #900311020
```

**真实效果**
召唤1+魔力增幅次数个泥尘巨像（#900311020）。

**原文描述**
召唤个泥尘巨像 到战场上。 魔力增幅 +1个

**结论**
通过

### 102324040 《冰像召唤术》

**PyAST**
```
card 102324040 "冰像召唤术" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        summon 1 #900324010
```

**真实效果**
召唤1个冰结巨像（#900324010）。

**原文描述**
召唤1个冰结巨像到战场上。

**结论**
通过

### 102331010 《年迈的魔法师·里维》

**PyAST**
```
card 102331010 "年迈的魔法师·里维" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102334020 《白霜之风》

**PyAST**
```
card 102334020 "白霜之风" (Spell, clan=巫师, cost=5, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 1 + ctr:spellboost
        bounce $selected
        repeat 1 + ctr:spellboost times:
            summon 1 #900311010
```

**真实效果**
选择1个生命值<=1+魔力增幅次数的敌方随从使其回到手牌，并召唤1+魔力增幅次数个雪人（#900311010）。

**原文描述**
使1个生命值为 以下的敌方随从回到手牌中，并召唤个 雪人到战场上。 魔力增幅 能指定的敌方随从生命值+1，召唤的雪人+1个

**结论**
通过

### 102334030 《破灭的禁术》

**PyAST**
```
card 102334030 "破灭的禁术" (Spell, clan=巫师, cost=6, rarity=3):
    on_play:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                banish opponent:board<Follower> All where prop:Life <= 5
        else:
            banish opponent:board<Follower> All where prop:Life <= 2
```

**真实效果**
若有土之印则消耗1个，使生命值<=5的敌方随从全部消失；否则使生命值<=2的敌方随从全部消失。

**原文描述**
使生命值为2以下的敌方随从全部消失。 土之秘术 由原本的生命值2以下转变为使生命值5以下的敌方随从全部消失。

**结论**
通过

### 102341010 《太阳巫女·帕梅拉》

**PyAST**
```
card 102341010 "太阳巫女·帕梅拉" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        pay earth_sigil(1):
            grant_ability to $self:
                turn_end turn=Self:
                    multiply_stats self:board<Follower> other All by 2/2
```

**真实效果**
入场曲 土之秘术：赋予自身“自己回合结束时，使自己其他随从全体攻击力与生命值变为2倍”。

**原文描述**
入场曲 土之秘术 本回合结束时，如果这个随从仍在战场上，则会使自己的其他随从攻击力/生命值增为2倍。

**结论**
错误：PyAST 授予的 turn_end 会在每个自己回合结束时触发，原文为仅“本回合结束时”触发一次。

### 102411010 《铁鳞龙人》

**PyAST**
```
card 102411010 "铁鳞龙人" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```

**真实效果**
入场曲：若自己场上有已进化随从，选择1个敌方随从造成2点伤害。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会给予1个敌方的随从2点伤害。

**结论**
通过

### 102411020 《赤怒蛇》

**PyAST**
```
card 102411020 "赤怒蛇" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        buff $self +2/+0
```

**真实效果**
每当自己的其他随从进化时，自身获得+2/+0。

**原文描述**
每当其他的随从进化时，获得+2/+0效果。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102411040 《暴虐的龙少女》

**PyAST**
```
card 102411040 "暴虐的龙少女" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    on_discard on(any:hand All):
        deal count($trigger) damage to opponent:leader
```

**真实效果**
每当任一方舍弃手牌时，对敌方主战者造成等同于舍弃张数的伤害。

**原文描述**
每当自己舍弃手牌中的卡片时，给予敌方的主战者与「舍弃的卡片张数」等量的伤害。

**结论**
错误：PyAST 监听了 any:hand All（包含敌方弃牌），原文为“每当自己舍弃手牌中的卡片时”（应为 self:hand All）。

### 102411050 《岛屿巨鲸》

**PyAST**
```
card 102411050 "岛屿巨鲸" (Follower, clan=龙, cost=6, atk=5, life=7, rarity=1):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102411060 《巨蛇女王》

**PyAST**
```
card 102411060 "巨蛇女王" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900444020
```

**真实效果**
入场曲：若觉醒已发动，召唤1个虎鲸（#900444020）。

**原文描述**
入场曲 如果觉醒 状态已发动，召唤1只虎鲸到战场上。

**结论**
通过

### 102414030 《龙的智慧》

**PyAST**
```
card 102414030 "龙的智慧" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        select self:hand sort=Cost First(1)
        discard $selected
        draw 3
```

**真实效果**
舍弃1张手牌中消费最低的卡片，抽取3张卡片。

**原文描述**
随机舍弃1张手牌中消费最低的卡片，并抽取3张卡片。

**结论**
通过

### 102421010 《变异巨龙》

**PyAST**
```
card 102421010 "变异巨龙" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102421020 《齐格菲》

**PyAST**
```
card 102421020 "齐格菲" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) where is Damaged
        destroy $selected
```

**真实效果**
入场曲：选择1个已受伤的敌方随从，破坏该随从。

**原文描述**
入场曲 破坏1个已受到伤害的敌方随从。

**结论**
通过

### 102421040 《魔吼龙》

**PyAST**
```
card 102421040 "魔吼龙" (Follower, clan=龙, cost=4, atk=4, life=3, rarity=2):
    on_discard on(any:hand All):
        deal count($trigger) damage to self:board<Follower> other All
        deal count($trigger) damage to opponent:board<Follower> All
```

**真实效果**
每当任一方舍弃手牌时，对其他己方随从与全部敌方随从造成等同于舍弃张数的伤害。

**原文描述**
每当自己舍弃手牌中的卡片时，给予其他随从全体与「舍弃的卡片张数」等量的伤害。

**结论**
错误：PyAST 监听了 any:hand All（包含敌方弃牌），原文为“每当自己舍弃手牌中的卡片时”（应为 self:hand All）。

### 102424030 《龙人的怒拳》

**PyAST**
```
card 102424030 "龙人的怒拳" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
        select self:hand sort=Cost First(1)
        discard $selected
```

**真实效果**
随机对1个敌方随从造成2点伤害，重复2次；舍弃1张手牌中消费最低的卡片。

**原文描述**
给予随机1个敌方的随从2点伤害，此行动将进行2次。 随机舍弃1张手牌中消费最低的卡片。

**结论**
通过

### 102431010 《尼普顿》

**PyAST**
```
card 102431010 "尼普顿" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900444020
```

**真实效果**
守护。入场曲：召唤1个虎鲸（#900444020）。

**原文描述**
守护  入场曲 召唤1只虎鲸到战场上。

**结论**
通过

### 102432020 《不绝的龙吼》

**PyAST**
```
card 102432020 "不绝的龙吼" (Amulet, clan=龙, cost=9, rarity=3):
    turn_start turn=Self:
        summon 1 #900411020
```

**真实效果**
自己的回合开始时，召唤1个风暴巨龙（#900411020）。

**原文描述**
自己的回合开始时，召唤1只风暴巨龙到战场上。

**结论**
通过

### 102432030 《龙女巫的仪式》

**PyAST**
```
card 102432030 "龙女巫的仪式" (Amulet, clan=龙, cost=3, rarity=3):
    on_discard on(any:hand All):
        draw count($trigger)
```

**真实效果**
每当任一方舍弃手牌时，抽取等同于舍弃张数的卡片。

**原文描述**
每当自己舍弃手牌中的卡片时，抽取与「舍弃的卡片张数」等张数的卡片。

**结论**
错误：PyAST 监听了 any:hand All（包含敌方弃牌），原文为“每当自己舍弃手牌中的卡片时”（应为 self:hand All）。

### 102442010 《唤龙魔笛》

**PyAST**
```
card 102442010 "唤龙魔笛" (Amulet, clan=龙, cost=1, rarity=2):
    fanfare:
        if overflow:
            transform self:hand All where prop:BaseCost <= 3 into #900444030
    on_add_to_hand on(self:hand All):
        if overflow:
            transform $trigger into #900444030
    on_play on(self:hand<Follower> All where base_card_id==900444030):
        grant_keyword storm to $trigger
```

**真实效果**
入场曲：若觉醒已发动，将手牌中所有原始消费<=3的卡片变身为地狱火魔龙（#900444030）。若觉醒已发动，每当有卡片加入手牌时，将其变身为地狱火魔龙。每当自己使用地狱火魔龙时，使其获得疾驰。

**原文描述**
当自己使用「地狱火魔龙」卡片时，给予该卡片疾驰 效果。（每个自己的回合仅限发动1次） 如果觉醒状态已发动，每当有「原始消费为3以下的卡片」加入自己的手牌中时，使其变身为「地狱火魔龙」。 入场曲 如果觉醒状态已发动，则会使自己手牌中「原始消费为3以下的卡片」全部变身为「地狱火魔龙」。

**结论**
错误：PyAST 的 on_play 缺少“每个自己的回合仅限发动1次”的限制。

### 102511010 《暗黑奇术师》

**PyAST**
```
card 102511010 "暗黑奇术师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            summon 1 #900511020
```

**真实效果**
入场曲：若自己场上有已进化随从，召唤1个怨灵（#900511020）。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会召唤1个怨灵到战场上。

**结论**
通过

### 102511020 《死之追随者》

**PyAST**
```
card 102511020 "死之追随者" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    on_evolve on(self:board<Follower> other All):
        gain_shadows 2
```

**真实效果**
每当自己的其他随从进化时，自己的墓场+2。

**原文描述**
每当其他的随从进化时，自己的墓场+2。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102511030 《邪恶亡魂》

**PyAST**
```
card 102511030 "邪恶亡魂" (Follower, clan=死灵术士, cost=4, atk=4, life=2, rarity=1):
    last_words:
        buff self:board<Follower> Random(1) +2/+0
```

**真实效果**
谢幕曲：随机给予1个己方随从+2/+0。

**原文描述**
谢幕曲 给予随机1个自己的随从+2/+0效果。

**结论**
通过

### 102511040 《尸魂指挥官》

**PyAST**
```
card 102511040 "尸魂指挥官" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        pay shadow(4):
            buff $self +2/+1
```

**真实效果**
守护。入场曲 死灵术4：自身获得+2/+1。

**原文描述**
守护  入场曲 死灵术 4； 获得+2/+1效果。

**结论**
通过

### 102511060 《尸魂士兵》

**PyAST**
```
card 102511060 "尸魂士兵" (Follower, clan=死灵术士, cost=3, atk=1, life=3, rarity=1):
    keywords: [ward]
    last_words:
        gain_shadows 2
```

**真实效果**
守护。谢幕曲：自己的墓场+2。

**原文描述**
守护  谢幕曲 自己的墓场+2。

**结论**
通过

### 102514050 《死之一闪》

**PyAST**
```
card 102514050 "死之一闪" (Spell, clan=死灵术士, cost=3, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        destroy $selected
        if ctr:shadow >= 4:
            pay shadow(4):
                select opponent:board<Follower> Choose(1) where prop:Life >= 4
                destroy $selected
```

**真实效果**
选择1个生命值<=3的敌方随从并破坏；若自己墓场>=4，消耗4墓场再选择1个生命值>=4的敌方随从并破坏。

**原文描述**
破坏1个生命值为3以下的敌方随从。 如果自己的墓场内卡片张数为4以上，则转变为可指定1个生命值为4以上的敌方随从。如果指定生命值为4以上的敌方随从，则会发动死灵术 4； 破坏该随从。

**结论**
错误：PyAST 先破坏1个<=3血随从，再额外发动死灵术4破坏1个>=4血随从（共破坏2个）；原文为仅破坏1个随从，墓场>=4时扩展可选范围为>=4血，且仅指定>=4血时才消耗4墓场。

### 102521010 《凯伦》

**PyAST**
```
card 102521010 "凯伦" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102521020 《安托士》

**PyAST**
```
card 102521020 "安托士" (Follower, clan=死灵术士, cost=9, atk=5, life=9, rarity=2):
    keywords: [bane]
    fanfare:
        pay shadow(4):
            grant_keyword storm to $self
```

**真实效果**
必杀。入场曲 死灵术4：自身获得疾驰。

**原文描述**
必杀  入场曲 死灵术 4； 获得疾驰 效果。

**结论**
通过

### 102521040 《白骨奇美拉》

**PyAST**
```
card 102521040 "白骨奇美拉" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    last_words:
        summon 2 #900511010
```

**真实效果**
谢幕曲：召唤2个骸骨士兵（#900511010）。

**原文描述**
谢幕曲 召唤2个骷髅士兵到战场上。

**结论**
通过

### 102524030 《死者的复归》

**PyAST**
```
card 102524030 "死者的复归" (Spell, clan=死灵术士, cost=2, rarity=2):
    on_play:
        select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
从本次对战中被破坏的己方随从卡中随机选择1张基础消费最高的卡片，复制并加入手牌。

**原文描述**
复制自己在本次对战里已被破坏的随从卡中消费最高的1张，并将该卡片加入自己的手牌中。 （如果消费最高的随从为复数时，则会在其中随机选择）

**结论**
通过

### 102531010 《关德温》

**PyAST**
```
card 102531010 "关德温" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=3):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102533010 《灵魂回收》

**PyAST**
```
card 102533010 "灵魂回收" (Amulet, clan=死灵术士, cost=3, rarity=2):
    countdown(2)
    turn_end turn=Self:
        draw 1
    on_necromancy turn=Self on(self:leader):
        delay_countdown $self by 1
```

**真实效果**
倒数2。自己回合结束时抽取1张卡片。自己回合中每当自己发动死灵术时，使自身倒数+1。

**原文描述**
倒数 2 自己的回合结束时，抽取1张卡片。 每当自己发动死灵术 时，使这个护符增加1回合倒数 。

**结论**
通过

### 102533020 《死灵之宴》

**PyAST**
```
card 102533020 "死灵之宴" (Amulet, clan=死灵术士, cost=3, rarity=2):
    countdown(2)
    fanfare:
        gain_shadows 13
    last_words:
        counter shadow = 0
```

**真实效果**
倒数2。入场曲：墓场+13。谢幕曲：墓场变为0。

**原文描述**
倒数 2 入场曲 自己的墓场+13。 谢幕曲 使自己的墓场变为0。

**结论**
通过

### 102541010 《苍蝇王》

**PyAST**
```
card 102541010 "苍蝇王" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        modes Random(pick=1):
            option 1:
                summon 1 #900544030
            option 2:
                summon 1 #900544040
            option 3:
                summon 1 #900544050
    turn_start turn=Self:
        modes Random(pick=1):
            option 1:
                summon 1 #900544030
            option 2:
                summon 1 #900544040
            option 3:
                summon 1 #900544050
```

**真实效果**
入场曲与自己回合开始时，从绝对速度的甲虫、绝对死亡的毒蜂、绝对守护的魔蝎中随机召唤1只。

**原文描述**
入场曲 与自己的回合开始时，由绝对速度的甲虫，绝对死亡的毒蜂，绝对守护的魔蝎之中，随机召唤1只到战场上。

**结论**
通过

### 102611010 《享乐的恶魔》

**PyAST**
```
card 102611010 "享乐的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +1/+0
            grant_keyword drain to $self
```

**真实效果**
入场曲：若自己场上有已进化随从，获得+1/+0与吸血。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会获得+1/+0与吸血 效果。

**结论**
通过

### 102611020 《迷你灵魔》

**PyAST**
```
card 102611020 "迷你灵魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```

**真实效果**
每当自己的其他随从进化时，对敌方主战者造成1点伤害，并回复自己的主战者1点生命值。

**原文描述**
每当其他的随从进化时，给予敌方的主战者1点伤害，并回复自己的主战者1点生命值。

**结论**
错误：PyAST 仅监听己方其他随从进化（self:board<Follower> other All），原文为“其他的随从进化时”（包含敌方随从）。

### 102611030 《恶魔奴隶》

**PyAST**
```
card 102611030 "恶魔奴隶" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
```

**真实效果**
入场曲：若复仇已发动，获得+2/+2。

**原文描述**
入场曲 如果复仇 状态已发动，则会获得+2/+2效果。

**结论**
通过

### 102611040 《巨蛇魅术师》

**PyAST**
```
card 102611040 "巨蛇魅术师" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=1):
    last_words:
        deal 2 damage to self:leader
```

**真实效果**
谢幕曲：对自己的主战者造成2点伤害。

**原文描述**
谢幕曲 给予自己的主战者2点伤害。

**结论**
通过

### 102611060 《灵魂引路人》

**PyAST**
```
card 102611060 "灵魂引路人" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=1):
    turn_end turn=Self:
        deal 1 damage to self:leader
        summon 1 #900611010
```

**真实效果**
自己的回合结束时，对自己的主战者造成1点伤害，并召唤1只丛林蝙蝠（#900611010）。

**原文描述**
自己的回合结束时，给予自己的主战者1点伤害，并召唤1只丛林蝙蝠到战场上。

**结论**
通过

### 102614050 《鲜血的吻唇》

**PyAST**
```
card 102614050 "鲜血的吻唇" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
```

**真实效果**
选择1个敌方随从造成2点伤害，并回复自己的主战者2点生命值。

**原文描述**
给予1个敌方的随从2点伤害。回复自己的主战者2点生命值。

**结论**
通过

### 102621010 《迷宫中的恶魔》

**PyAST**
```
card 102621010 "迷宫中的恶魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102621020 《狂人暴君》

**PyAST**
```
card 102621020 "狂人暴君" (Follower, clan=吸血鬼, cost=7, atk=7, life=8, rarity=2):
    fanfare:
        if not is Vengeance(self:leader):
            deal 4 damage to self:leader
```

**真实效果**
入场曲：若复仇未发动，对自己的主战者造成4点伤害。

**原文描述**
入场曲 如果复仇 状态未发动，则给予自己的主战者4点伤害。

**结论**
通过

### 102624030 《高贵的血牙》

**PyAST**
```
card 102624030 "高贵的血牙" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        deal count(opponent:board<Follower> All) damage to self:leader
        repeat count(opponent:board<Follower> All) times:
            summon 1 #900611010
```

**真实效果**
对自己的主战者造成等同于敌方随从数的伤害，并召唤等同于敌方随从数的丛林蝙蝠（#900611010）。

**原文描述**
给予自己的主战者与「敌方战场上的随从数」等量的伤害， 并召唤与「敌方战场上的随从数」等量的丛林蝙蝠到战场上。

**结论**
通过

### 102624040 《梅杜莎的魔眼》

**PyAST**
```
card 102624040 "梅杜莎的魔眼" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        grant_ability to $selected [dur=ThisTurn]:
            strike:
                destroy $opposing
```

**真实效果**
选择1个己方随从，本回合中赋予其“攻击随从时，破坏目标随从”。

**原文描述**
到回合结束为止，给予1个自己的随从「攻击时 如果对随从进行攻击，则会在计算伤害之前便破坏目标随从」效果。

**结论**
通过

### 102631010 《阿撒塞勒》

**PyAST**
```
card 102631010 "阿撒塞勒" (Follower, clan=吸血鬼, cost=8, atk=7, life=7, rarity=3):
    fanfare:
        if prop:Life(self:leader) > 10:
            deal (prop:Life(self:leader) - 10) damage to self:leader
        else:
            restore (10 - prop:Life(self:leader)) life to self:leader
        if prop:Life(opponent:leader) > 10:
            deal (prop:Life(opponent:leader) - 10) damage to opponent:leader
        else:
            restore (10 - prop:Life(opponent:leader)) life to opponent:leader
```

**真实效果**
入场曲：使双方主战者生命值变为10（高于10则受到差额伤害，低于10则回复差额生命）。

**原文描述**
入场曲 使双方的主战者生命值转变为10。（如果主战者的生命值在9以下则会回复至10，生命值在11以上则会受到降至10的伤害）

**结论**
通过

### 102631030 《吸血鬼公主·斑比》

**PyAST**
```
card 102631030 "吸血鬼公主·斑比" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where base_card_id==900611010):
        deal 1 damage to opponent:leader
```

**真实效果**
每当丛林蝙蝠（#900611010）进入己方战场时，对敌方主战者造成1点伤害。

**原文描述**
每当有丛林蝙蝠进入自己的战场时，给予敌方的主战者1点伤害。

**结论**
通过

### 102632020 《吸血鬼的古城》

**PyAST**
```
card 102632020 "吸血鬼的古城" (Amulet, clan=吸血鬼, cost=2, rarity=2):
    turn_end turn=Self:
        if count(self:board<Follower> All where base_card_id==900611010) > 0:
            summon 1 #900611010
    turn_end turn=Self:
        if count(self:board All) >= 4:
            summon 1 #900611010
            deal count(self:board<Follower> All where base_card_id==900611010) damage to opponent:leader
            destroy $self
```

**真实效果**
自己的回合结束时，若自己场上有丛林蝙蝠，召唤1只丛林蝙蝠；若自己场上卡片数>=4，再召唤1只丛林蝙蝠，对敌方主战者造成等同于自己场上丛林蝙蝠数量的伤害，并破坏自身。

**原文描述**
自己的回合结束时，如果自己的战场上有丛林蝙蝠，则会再召唤1只到战场上。 回合结束时，如果自己战场上的卡片总数包含丛林蝙蝠在内共有4张，则会再召唤1只到战场上，且给予敌方的主战者与「自己战场上的丛林蝙蝠数量」等量的伤害，并破坏这个护符。

**结论**
通过

### 102641010 《血腥玛丽》

**PyAST**
```
card 102641010 "血腥玛丽" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    aura turn=Self:
        grant_keyword redirect_damage_to_enemy_leader to self:leader
```

**真实效果**
自己的回合中，只要自身在场，己方主战者受到的伤害转移给敌方主战者。

**原文描述**
只要这个随从在战场上，在自己的回合中，自己的主战者所受的全部伤害都将转移到敌方的主战者身上。

**结论**
通过

### 102711010 《天界的忠犬》

**PyAST**
```
card 102711010 "天界的忠犬" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +0/+2
            grant_keyword ward to $self
```

**真实效果**
入场曲：若自己场上有已进化随从，获得+0/+2与守护。

**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会获得+0/+2与守护 效果。

**结论**
通过

### 102711020 《天空之灵》

**PyAST**
```
card 102711020 "天空之灵" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword rush to $selected
```

**真实效果**
入场曲：选择1个己方其他随从，使其获得突进。

**原文描述**
入场曲 给予1个自己的其他随从突进 效果。

**结论**
通过

### 102711030 《圣光狐·格里莫》

**PyAST**
```
card 102711030 "圣光狐·格里莫" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    keywords: [untouchable]
```

**真实效果**
敌方的能力无法指定此卡片。

**原文描述**
敌方的能力无法指定此卡片。

**结论**
通过

### 102711050 《飞翼王子》

**PyAST**
```
card 102711050 "飞翼王子" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```

**真实效果**
入场曲：选择1个己方护符，使其减少1回合倒数。

**原文描述**
入场曲 使1个自己的护符减少1回合倒数 。

**结论**
通过

### 102713010 《咏唱：神铁之翼》

**PyAST**
```
card 102713010 "咏唱：神铁之翼" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(4)
    on_evolve on(self:board<Follower> other All):
        advance_countdown $self by 1
    last_words:
        summon 1 #900724010
```

**真实效果**
倒数4。每当自己的其他随从进化时，使自身减少1回合倒数。谢幕曲：召唤1只金刚神鹰（#900724010）。

**原文描述**
倒数 4 每当自己的随从进化时，这个护符减少1回合倒数 。 谢幕曲 召唤1只金刚神鹰到战场上。

**结论**
通过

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
选择自己的主战者或1个己方随从回复2点生命值，并抽取1张卡片。

**原文描述**
回复自己的主战者或1个自己的随从2点生命值，并抽取1张卡片。

**结论**
通过

### 102721010 《狂热驱魔师》

**PyAST**
```
card 102721010 "狂热驱魔师" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=2):
```

**真实效果**
无效果。

**原文描述**
（无）

**结论**
通过

### 102721030 《光辉天使》

**PyAST**
```
card 102721030 "光辉天使" (Follower, clan=主教, cost=5, atk=2, life=4, rarity=2):
    fanfare:
        restore 3 life to self:leader
        draw 1
```

**真实效果**
入场曲：回复自己的主战者3点生命值，并抽取1张卡片。

**原文描述**
入场曲 回复自己的主战者3点生命值，并抽取1张卡片。

**结论**
通过

### 102723010 《咏唱：野兽公主的呼唤》

**PyAST**
```
card 102723010 "咏唱：野兽公主的呼唤" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(3)
    last_words:
        summon 1 #900711210
        summon 1 #900711020
```

**真实效果**
倒数3。谢幕曲：召唤1只神圣猎鹰（#900711210）与1只圣炎猛虎（#900711020）。

**原文描述**
倒数 3 谢幕曲 召唤1只神圣猎鹰与1只圣炎猛虎到战场上。

**结论**
通过

### 102723020 《咏唱：禁忌仪式》

**PyAST**
```
card 102723020 "咏唱：禁忌仪式" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(1)
    last_words:
        banish opponent:board<Follower> All where prop:Life <= 2
```

**真实效果**
倒数1。谢幕曲：使生命值<=2的敌方随从全部消失。

**原文描述**
倒数 1 谢幕曲 使生命值为2以下的敌方随从全部消失。

**结论**
通过

### 102731010 《辉夜姬》

**PyAST**
```
card 102731010 "辉夜姬" (Follower, clan=主教, cost=6, atk=5, life=6, rarity=3):
    last_words:
        summon 1 #900734010
```

**真实效果**
谢幕曲：召唤1个幻胧之月（#900734010）。

**原文描述**
谢幕曲 召唤1个幻胧之月到战场上。

**结论**
通过

### 102731030 《天空守护者·迦楼罗》

**PyAST**
```
card 102731030 "天空守护者·迦楼罗" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 3
        deal 3 damage to opponent:leader
```

**真实效果**
入场曲：选择1个己方护符使其减少3回合倒数，并对敌方主战者造成3点伤害。

**原文描述**
入场曲 使1个自己的护符减少3回合倒数 ，并给予敌方的主战者3点伤害。

**结论**
通过

### 102732020 《耶拉的祈祷》

**PyAST**
```
card 102732020 "耶拉的祈祷" (Amulet, clan=主教, cost=3, rarity=3):
    on_healed on(self:leader):
        buff self:board<Follower> All +1/+1
```

**真实效果**
每当自己的主战者回复生命值时，给予自己场上全体随从+1/+1。

**原文描述**
每当自己的主战者回复生命值，给予自己的随从全体+1/+1效果。

**结论**
通过

### 102743010 《封印的炽天使》

**PyAST**
```
card 102743010 "封印的炽天使" (Amulet, clan=主教, cost=8, rarity=4):
    countdown(1)
    last_words:
        summon 1 #900744010
```

**真实效果**
倒数1。谢幕曲：召唤1个觉醒的炽天使（#900744010）。

**原文描述**
倒数 1 谢幕曲 召唤1个觉醒的炽天使到战场上。

**结论**
通过

### 900111010 《妖精》

**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900141010 《冰晶光芒·伊芙》

**PyAST**
```
card 900141010 "冰晶光芒·伊芙" (Follower, clan=精灵, cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900211010 《骑士》

**PyAST**
```
card 900211010 "骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900241010 《列奥尼达的遗志》

**PyAST**
```
card 900241010 "列奥尼达的遗志" (Amulet, clan=皇室护卫, cost=1, rarity=1, token):
    turn_start turn=Self:
        summon 1 #900241020
    countdown(3)
    last_words:
        summon 1 #102231030
```

**真实效果**
倒数3。自己的回合开始时，召唤1个斯巴达士兵（#900241020）。谢幕曲：召唤1个列奥尼达（#102231030）。

**原文描述**
每当自己的随从进入战场时，给予该随从+3/+3与突进 效果。

**结论**
错误：PyAST 完全错误（写成了倒数3+召唤斯巴达士兵+谢幕曲召唤列奥尼达），原文为“每当自己的随从进入战场时，给予该随从+3/+3与突进效果”。

### 900241020 《斯巴达士兵》

**PyAST**
```
card 900241020 "斯巴达士兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900311010 《雪人》

**PyAST**
```
card 900311010 "雪人" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900311020 《泥尘巨像》

**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900312010 《土之魔片》

**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师, cost=1, rarity=1, token):
    traits: [土之印]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900324010 《冰结巨像》

**PyAST**
```
card 900324010 "冰结巨像" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1, token):
    traits: [巨像]
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900411020 《风暴巨龙》

**PyAST**
```
card 900411020 "风暴巨龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900444010 《唤龙魔笛》

**PyAST**
```
card 900444010 "唤龙魔笛(护符)" (Amulet, clan=龙, cost=2, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900444020 《虎鲸》

**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900511010 《骸骨士兵》

**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900511020 《怨灵》

**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900544030 《绝对速度的甲虫》

**PyAST**
```
card 900544030 "绝对速度的甲虫" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900544040 《绝对死亡的毒蜂》

**PyAST**
```
card 900544040 "绝对死亡的毒蜂" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```

**真实效果**
必杀。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900544050 《绝对守护的魔蝎》

**PyAST**
```
card 900544050 "绝对守护的魔蝎" (Follower, clan=死灵术士, cost=3, atk=1, life=5, rarity=1, token):
    keywords: [ward]
```

**真实效果**
守护。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900611010 《丛林蝙蝠》

**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900711020 《圣炎猛虎》

**PyAST**
```
card 900711020 "圣炎猛虎" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900724010 《金刚神鹰》

**PyAST**
```
card 900724010 "金刚神鹰" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900734010 《幻胧之月》

**PyAST**
```
card 900734010 "幻胧之月" (Amulet, clan=主教, cost=3, rarity=1, token):
    countdown(3)
    turn_end turn=Self:
        restore 2 life to self:leader
    last_words:
        draw 2
```

**真实效果**
倒数3。自己的回合结束时，回复自己的主战者2点生命值。谢幕曲：抽取2张卡片。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
悬置：PyAST 为倒数3、自己回合结束回复主战者2血、谢幕曲抽2张，需核对衍生物《幻胧之月》原文效果（原版影之诗中为自己回合结束时使攻击力最高的敌方随从攻击力变为1）。

### 900744010 《觉醒的炽天使》

**PyAST**
```
card 900744010 "觉醒的炽天使" (Follower, clan=主教, cost=8, atk=8, life=8, rarity=1, token):
    keywords: [storm, ward]
```

**真实效果**
疾驰，守护。（8/8 随从衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
错误：PyAST 将《觉醒的炽天使》做成了 8/8 疾驰守护随从，原版为倒数1护符链（共4阶最终直接获胜）。

### 900444030 《地狱火魔龙》

**PyAST**
```
card 900444030 "地狱火魔龙" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=1, token):
```

**真实效果**
无效果。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

### 900711210 《神圣猎鹰》

**PyAST**
```
card 900711210 "神圣猎鹰" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```

**真实效果**
疾驰。（衍生物）

**原文描述**
（衍生物，API未收录）

**结论**
通过

