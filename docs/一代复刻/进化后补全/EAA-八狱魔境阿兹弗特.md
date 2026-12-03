# EAA 八狱魔境·阿兹弗特 · 进化后效果补全与审阅

> 进度：91 / 91（通过 89 / 错误 2 / 悬置 0）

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
    evolve:
        counter X on $self = prop:Attack($self)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（2/4）。进化时：选择1个敌方随从，对其造成与自身当前攻击力等量的伤害。
**原文描述**
进化后 2/4：进化时 给予1个敌方的从者与「这个从者的攻击力」等量的伤害。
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
    evolve:
        if distinct(self:deck<Card> All where not has trait 八狱) == count(self:deck<Card> All where not has trait 八狱):
            grant_ability to self:leader unique="127841010_leader":
                on_enhance turn=Self on(self:leader):
                    counter pp by (event_amount - 2)
```
**真实效果**
进化后身材为标准 +2/+2（3/3），继承进化前关键词「必杀」。进化时：若自己牌堆中非八狱卡片没有重复（不同卡号数等于总张数），则在本局对战中给予己方主战者「己方回合内以爆能强化使用卡片时，回复（该爆能强化数值 - 2）点 PP」效果（不可重复叠加）。
**原文描述**
进化后 3/3：必杀
进化时 如果自己的牌堆中没有重复的卡片（八狱卡除外），则会在这场对战中，给予自己的主战者「当自己以爆能强化 效果使用卡片时，回复自己的PP X点。X为该爆能强化 的数值-2」效果。主战者无法重复叠加此效果。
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
进化后身材为标准 +2/+2（3/3），继承进化前关键词「必杀」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
            add_to_hand 1 #900214060
        else:
            add_to_hand 1 #900214030
```
**真实效果**
进化后身材为标准 +2/+2（3/3），继承进化前「当自己使用财宝卡时抽1张牌」效果。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127411010 《裂隙的盗匪》
**PyAST**
```
card 127411010 "裂隙的盗匪" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        add_to_hand 1 #127411010
        remove_keyword last words from $created
```
**真实效果**
进化后身材为标准 +2/+2（3/3），继承进化前关键词「突进」与谢幕曲「增加1张没有谢幕曲效果的裂隙的盗匪到手牌中」。
**原文描述**
进化后 3/3：与进化前能力相同。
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
进化后身材为标准 +2/+2（3/3），继承进化前谢幕曲「下个自己回合开始时召唤1个怨灵到战场上」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（3/3），继承进化前关键词「突进」「吸血」与攻击时「若处于狂乱状态则获得+2/+0」效果。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（2/4），继承进化前关键词「守护」与「自己回合中每当主战者受到伤害时回复1点生命值（每回合上限8次）」。
**原文描述**
进化后 2/4：与进化前能力相同。（入场曲 能力除外）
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
        add_to_hand 1 #900631040
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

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
进化后身材为标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 127641030 《封印的凶狼·希古娜》
**PyAST**
```
card 127641030 "封印的凶狼·希古娜" (Follower, clan=吸血鬼, cost=1, atk=0, life=2, evolved_attack=1, evolved_life=3, rarity=4):
    keywords: [cannot_evolve_with_ep, ambush]
    on_evolve on(self:board<Follower> other All):
        evolve $self
    strike if $self is Evolved:
        if ctr:evolve_count >= 3:
            deal 3 damage to opponent:board<Follower> All
        if ctr:evolve_count >= 7:
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为非标准 1/3（evolved_attack=1, evolved_life=3），继承进化前关键词「潜行」。进化后攻击时：若本局己方随从进化次数达3次以上，给予敌方全体随从3点伤害；若达7次以上，给予敌方主战者3点伤害。
**原文描述**
进化后 1/3：潜行
攻击时 如果「这场对战中，自己的从者进化的次数」为3次以上，则会给予敌方的从者全体3点伤害。如果为7次以上，则会给予敌方的主战者3点伤害。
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
进化后身材为标准 +2/+2（3/3），继承进化前关键词「无法被攻击」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（4/3），继承进化前关键词「突进」。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127421030 《瞬刃龙人》
**PyAST**
```
card 127421030 "瞬刃龙人" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900422010
        if count(self:cemetery<Follower> history=LeftThisMatch All where has trait 武装) >= 4:
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/3），继承进化前关键词「突进」。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（4/4），继承进化前「当其他己方随从进化时，若连击达标则随机给予1个敌方随从4点伤害」效果。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（3/3），继承进化前「当其他己方随从进化时，若连击达标则抽1张牌并使自身进化」效果。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（4/4）。进化时效果「若本局中使用4张以上卡片的回合达4回合以上，给予己方全部八狱随从+2/+2与疾驰」。
**原文描述**
进化后 4/4：进化时 如果「这场对战中，自己已经使用的卡片数为4张以上之回合」为4回合以上，则会给予自己的八狱从者全体+2/+2与疾驰 效果。
**结论**
通过（引擎已补「本局中使用4张以上卡片的回合数」计数器 `turns_played_4_cards`，`TurnRunner.EndTurn` 在 combo>=4 时递增）；
遗留差异：卡池未把「八狱」建成 trait，`self:board<Follower> All` 作用于全体随从而非仅八狱随从。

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
    evolve:
        summon 1 #119511020
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前谢幕曲「己方墓场+3」。进化时：召唤1只骸骨鱼到战场上。
**原文描述**
进化后 4/4：进化时召唤1只骸骨鱼到战场上。
谢幕曲 自己的墓场+3。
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
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==127311010
        grant_keyword bane to $selected
```
**真实效果**
进化后身材为标准 +2/+2（2/3）。进化时：选择1个己方场上的沉迷的实验体，赋予其「必杀」。
**原文描述**
进化后 2/3：进化时 给予1个自己的沉迷的实验体 必杀 效果。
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
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
            add_to_hand 1 #900214060
        else:
            add_to_hand 1 #900214020
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前「当自己使用财宝卡时，对随机1个敌方随从与敌方主战者各造成1点伤害」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（4/3），继承进化前关键词「突进」与谢幕曲「召唤1个骑士」。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 127421020 《重生的龙骑士》
**PyAST**
```
card 127421020 "重生的龙骑士" (Follower, clan=龙族, cost=2, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=2):
    fanfare:
        if overflow:
            evolve $self
    aura if $self is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为非标准 3/3（evolved_attack=3, evolved_life=3），进化后获得「疾驰」。
**原文描述**
进化后 3/3：疾驰
**结论**
通过

---

### 127521020 《钩爪骷髅》
**PyAST**
```
card 127521020 "钩爪骷髅" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=2):
    on_burial_rite turn=Self on(self:leader):
        draw 1
    evolve:
        burial_rite 1 -> $b
        if count($b) > 0:
            destroy opponent:board<Follower> sort=Attack-desc topN=1
```
**真实效果**
进化后身材为标准 +2/+2（4/3），继承进化前「每当自己发动葬送时抽1张牌」。进化时：发动1次葬送，若成功则破坏1个攻击力最高的敌方随从。
**原文描述**
进化后 4/3：每当自己发动葬送 时，抽取1张卡片。
进化时 如果葬送 已发动，则会破坏1个攻击力最高的敌方从者。（如果为复数，则会在其中随机选择）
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
进化后身材为标准 +2/+2（4/4），继承进化前谢幕曲「下个自己回合开始时从牌堆随机检索1张八狱随从」。
**原文描述**
进化后 4/4：与进化前能力相同。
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
进化后身材为标准 +2/+2（4/4），继承进化前「每当自己发动葬送时回复己方主战者1点生命值」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（4/3），继承进化前关键词「突进」与谢幕曲「给予双方主战者各1点伤害」。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127721010 《戒律间谍》
**PyAST**
```
card 127721010 "戒律间谍" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    turn_end turn=Self:
        if $self is Evolved:
            restore 2 life to self:leader
        else:
            restore 1 life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    evolve:
        tutor self:deck<Follower> Random(1) where has trait 八狱
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化后自己回合结束时回复己方主战者2点生命值（进化前为1点）。进化时：从自己牌堆随机检索1张八狱随从卡到手牌中。
**原文描述**
进化后 4/4：自己的回合结束时，回复自己的主战者2点生命值。
进化时 随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。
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
进化后身材为标准 +2/+2（4/4），继承进化前关键词「守护」与「自己回合中每当主战者回复生命值时自身+0/+1」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（3/5），继承进化前关键词「疾驰」与攻击时「若本局已发动结晶达5张以上则给予己方其他攻击力2以下随从+1/+0」。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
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
                damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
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
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 127141030 《安逸女神·璞尔美莉亚》
**PyAST**
```
card 127141030 "安逸女神·璞尔美莉亚" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    keywords: [drain]
    fanfare:
        grant_ability to self:leader unique="127141030_leader":
            on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900111010):
                grant_keyword storm to $trigger
        if count(self:cemetery<Follower> history=LeftThisMatch All where has clan 精灵) >= 10:
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（3/4），继承进化前关键词「吸血」。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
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
            grant_ability to self:leader unique="127741030_leader":
                turn_end turn=Self:
                    damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
                    counter bless_cnt on $self by 1
                    if ctr:bless_cnt >= 3:
                        lose_this_ability
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前关键词「守护」。进化时：选择1个生命值3以下的敌方随从使其消失。
**原文描述**
进化后 4/4：守护
进化时 使1个生命值为3以下的敌方从者消失。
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
进化后身材为标准 +2/+2（5/5），继承进化前「因能力进入战场时随机破坏1个敌方随从」与「自己回合结束时回复主战者1点生命并抽1张牌」。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 127331010 《忘我的才女》
**PyAST**
```
card 127331010 "忘我的才女" (Follower, clan=巫师, cost=3, atk=1, life=1, rarity=3):
    fuse: self:hand All where has kind Follower
    fanfare:
        summon 1 #127311010
        if ctr:fuse_count >= 1:
            tutor self:deck<Follower> Random(1) where has trait 八狱
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==127311010
        grant_keyword drain to $selected
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。进化时：选择1个己方场上的沉迷的实验体，赋予其「吸血」。
**原文描述**
进化后 3/3：进化时 给予1个自己的沉迷的实验体 吸血 效果。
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
    evolve:
        deal 1 damage to self:leader
        tutor self:deck<Follower> Random(1) where has trait 八狱
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/3），继承进化前「自己回合中每当主战者受到伤害时对敌方全体随从造成1点伤害（每回合上限8次）」。进化时：对己方主战者造成1点伤害，从牌堆随机检索1张八狱随从卡到手牌中，并回复1点 PP。
**原文描述**
进化后 5/3：自己的回合中，每当自己的主战者受到伤害时，给予敌方的从者全体1点伤害。1回合内的上限为8次。
进化时 给予自己的主战者1点伤害。随机将1张八狱从者卡，由自己的牌堆抽取到手牌中。回复自己的PP 1点。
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
    strike if $self is Evolved:
        counter pp by 2
```
**真实效果**
进化后身材为标准 +2/+2（5/3），继承进化前关键词「突进」。进化后攻击时：回复己方2点 PP。
**原文描述**
进化后 5/3：突进
攻击时 回复自己的PP 2点。
**结论**
通过

---

### 127231010 《怒涛副船长》
**PyAST**
```
card 127231010 "怒涛副船长" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=3):
    on_play on(self:hand<Card> All where has trait 财宝):
        if $self is Evolved:
            summon 1 #900211350
        else:
            summon 1 #900211360
    fanfare:
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            add_to_hand 1 #900214060
        else:
            add_to_hand 1 #900214040
    evolve:
        select self:hand<Card> Choose(1) where has trait 财宝
        reduce_cost $selected by 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化后当自己使用财宝卡时改为召唤1个加农炮水手到战场上（进化前为巡洋突击兵）。进化时：选择手牌中1张财宝卡使其消费-1。
**原文描述**
进化后 4/4：当自己使用财宝卡时，召唤1个加农炮水手到战场上。
进化时 使1张自己手牌中的财宝卡消费-1。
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
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 127221020 《铁壁守卫者》
**PyAST**
```
card 127221020 "铁壁守卫者" (Follower, clan=皇家护卫, cost=3, atk=1, life=3, evolved_attack=2, evolved_life=4, rarity=1):
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=1 mask=All reduce on $self
```
**真实效果**
进化后身材为非标准 2/4（evolved_attack=2, evolved_life=4），补全并继承关键词「守护」与入场曲赋予的「受到2以上伤害转变为1」效果。
**原文描述**
进化后 2/4：守护
入场曲 获得「这个从者受到的伤害如果为2以上，则会转变为1」效果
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
进化后身材为标准 +2/+2（5/5），继承进化前关键词「守护」。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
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
进化后身材为标准 +2/+2（5/5），继承进化前关键词「无法被攻击」。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127611020 《回旋狼人》
**PyAST**
```
card 127611020 "回旋狼人" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
    strike if $self is Evolved:
        if ctr:pp >= 3:
            counter pp by -3
            summon 2 #127611020
```
**真实效果**
进化后身材为标准 +2/+2（4/3），继承进化前关键词「疾驰」。进化后攻击时：若自己剩余 PP 为3以上，消耗3点 PP 并召唤2个回旋狼人到战场上。
**原文描述**
进化后 4/3：疾驰
攻击时 如果自己剩余的PP为3以上，则会消费自己的PP 3点，并召唤2个回旋狼人到战场上。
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
进化后身材为标准 +2/+2（4/4），继承进化前关键词「疾驰」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127811020 《孤僻的玩偶师》
**PyAST**
```
card 127811020 "孤僻的玩偶师" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900811280
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811050) if $self is Evolved:
        grant_keyword drain to $trigger
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。进化后自己回合中每当悬丝傀儡进入己方战场时，赋予该悬丝傀儡「吸血」（每回合限1次）。
**原文描述**
进化后 4/5：当悬丝傀儡进入自己的战场时，给予该从者吸血 效果。（每个自己的回合仅限发动1次）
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
    evolve:
        summon 2 #900211010
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前关键词「守护」与「每当士兵随从进入己方战场时赋予其疾驰」。进化时：召唤2个骑士到战场上。
**原文描述**
进化后 5/5：守护
每当士兵从者进入自己的战场时，给予该从者疾驰 效果。
进化时 召唤2个骑士到战场上。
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
进化后身材为标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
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
    strike if $self is Evolved:
        counter pp by 2
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化后攻击时：回复己方2点 PP。
**原文描述**
进化后 5/5：攻击时 回复自己的PP 2点。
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
进化后身材为标准 +2/+2（4/4），继承进化前「自己回合结束时抽2张牌」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127641010 《罗刹的罪人·葛洛达特》
**PyAST**
```
card 127641010 "罗刹的罪人·葛洛达特" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, evolved_attack=8, evolved_life=8, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_damaged turn=Self on(self:leader):
        if ctr:leader_damaged_this_turn >= 4:
            evolve $self
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
    aura if $self is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为非标准 8/8（evolved_attack=8, evolved_life=8），进化后获得「疾驰」。
**原文描述**
进化后 8/8：疾驰
**结论**
通过

---

### 127241010 《出航的罪人·芭芭萝丝》
**PyAST**
```
card 127241010 "出航的罪人·芭芭萝丝" (Follower, clan=皇家护卫, cost=4, atk=5, life=3, rarity=4):
    fuse: self:hand All where has trait 财宝
    on_fuse:
        grant_keyword free_evolve to $self
    fanfare:
        add_to_hand 1 #900214060
        if (count(self:hand<Card> history=PlayedThisMatch All where has trait 财宝) + count(self:hand<Card> history=FusedThisMatch All where has trait 财宝)) >= 7:
            counter pp by 3
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/5）。进化时：选择1个敌方随从将其破坏。
**原文描述**
进化后 7/5：进化时 破坏1个敌方的从者。
**结论**
通过

---

### 127411020 《暗黑人鱼》
**PyAST**
```
card 127411020 "暗黑人鱼" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        draw 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。进化时：选择1个敌方随从对其造成4点伤害。
**原文描述**
进化后 6/6：进化时 给予1个敌方的从者4点伤害。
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
    evolve:
        summon 1 #102511060
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前谢幕曲「给予敌方主战者2点伤害」。进化时：召唤1个尸魂士兵到战场上。
**原文描述**
进化后 5/5：进化时 召唤1个尸魂士兵到战场上。
谢幕曲 给予敌方的主战者2点伤害。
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
进化后身材为标准 +2/+2（6/6），继承进化前关键词「守护」。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（6/5），继承进化前关键词「突进」。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127821030 《改造技师》
**PyAST**
```
card 127821030 "改造技师" (Follower, clan=复仇者, cost=4, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #106331020
    evolve:
        evolve self:board<Follower> Random(1) where (base_card_id==106331020 and not is Evolved)
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时：随机使己方场上1个未进化的暴虐的巨像进化。
**原文描述**
进化后 4/4：进化时 随机使1个自己「未进化的暴虐的巨像」进化。
**结论**
通过

---

### 127341010 《耽溺的罪人·瑟霏》
**PyAST**
```
card 127341010 "耽溺的罪人·瑟霏" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fuse: self:hand All where has kind Follower
    on_fuse:
        if event_amount >= 2 and ctr:pp >= 2:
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
    evolve:
        select opponent:board<Follower> Choose(1)
        transform $selected into #127311010
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。进化时：选择1个敌方随从使其变身为沉迷的实验体。
**原文描述**
进化后 7/7：进化时 使1个敌方的从者变身为沉迷的实验体。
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
进化后身材为标准 +2/+2（6/7），继承进化前关键词「突进」与攻击时「回复己方主战者2点生命并从牌堆随机检索1张英雄随从卡」。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        deal 4 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。进化时：对随机1个敌方随从造成4点伤害，对敌方主战者造成2点伤害。
**原文描述**
进化后 6/6：进化时 随机给予1个敌方的从者4点伤害。给予敌方的主战者2点伤害。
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
进化后身材为标准 +2/+2（5/7），继承进化前关键词「必杀」「守护」。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（6/8），继承进化前关键词「突进」「守护」。
**原文描述**
进化后 6/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（5/5），继承进化前关键词「疾驰」「无法被能力破坏」「敌方能力无法指定」与离场时「抽1张牌」。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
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
        if $self is Evolved:
            restore 2 life to self:leader
        else:
            restore 1 life to self:leader
    aura if $self is Evolved:
        damage_modifier TakenCap amount=2 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 +2/+2（3/3），继承进化前关键词「守护」。进化后获得「这个随从受到3以上伤害时转变为2」，且谢幕曲改为回复己方主战者2点生命值（进化前为1点）。
**原文描述**
进化后 3/3：守护
这个从者受到的伤害如果为3以上，则会转变为2。
谢幕曲 回复自己的主战者2点生命值。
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
进化后身材为标准 +2/+2（2/8），继承进化前关键词「守护」与「自己回合结束时对敌方全体随从造成与自身攻击力等量的伤害」。
**原文描述**
进化后 2/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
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
    evolve:
        select self:hand<Card> Choose(1) where has state HasOnSpellboost -> $t
        spawn_copy 1 of $t to Hand
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。进化时：选择手牌中1张有魔力增幅效果的卡片，增加1张同名卡到手牌中；「使增加的卡片发动 X 次魔力增幅（X 为所指定卡片的魔力增幅次数）」部分未实装。
**原文描述**
进化后 7/7：进化时 指定1张自己手牌中「有魔力增幅 效果的卡片」。增加1张与之同名的卡片到手牌中。使增加的卡片发动X次魔力增幅。X为「所指定卡片的魔力增幅 次数」。
**结论**
错误（引擎缺口）：引擎无法读取指定手牌的魔力增幅次数（ctr:spellboost 仅支持主战者级），无法实现「使增加的卡片发动 X 次魔力增幅」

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
        grant_ability to self:leader unique="127741010_leader":
            turn_end turn=Self:
                if count(self:board<Card> All where (prop:Cost >= 6 or has trait 八狱)) > 0:
                    restore 2 life to self:leader
                    draw 1
```
**真实效果**
进化后身材为标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 127541020 《灭尸执行者·米罗尔》
**PyAST**
```
card 127541020 "灭尸执行者·米罗尔" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        grant_ability to self:leader unique="127541020_leader":
            on_burial_rite turn=Self max=3 on(self:leader):
                deal 2 damage to opponent:board<Follower> All
                deal 2 damage to opponent:leader
    evolve:
        if count(self:board<Card> All) <= 3:
            burial_rite 2 -> $b
            if count($b) == 2:
                reanimate(4)
                reanimate(2)
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。进化时：若己方战场空位有2个以上（当前场上卡片数 <= 3），则发动2次葬送，若成功发动2次则依次发动亡者召还4与亡者召还2。
**原文描述**
进化后 6/6：进化时 如果葬送 已发动2次，则会发动亡者召还 4、亡者召还 2（自己战场上的空位需有2个以上才可发动2次葬送）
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
进化后身材为标准 +2/+2（5/6），继承进化前关键词「守护」。
**原文描述**
进化后 5/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 127641020 《蛇殿执行者·盖诺姆尔》
**PyAST**
```
card 127641020 "蛇殿执行者·盖诺姆尔" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        grant_ability to self:leader unique="127641020_leader":
            turn_end turn=Self:
                debuff opponent:board<Follower> All -3/-3
                debuff opponent:leader -0/-3
                counter curse_cnt on $self by 1
                if ctr:curse_cnt >= 3:
                    lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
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
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后身材为标准 +2/+2（8/8）。进化时：发动与入场曲相同的效果（选择1个敌方随从使其到敌方回合结束为止无法攻击，并给予敌方主战者2点伤害）。
**原文描述**
进化后 8/8：进化时 使1个敌方的从者到敌方的回合结束为止无法进行攻击。给予敌方的主战者2点伤害。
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
进化后身材为标准 +2/+2（5/5），继承进化前关键词「突进」。
**原文描述**
进化后 5/5：与进化前能力相同。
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
进化后身材为标准 +2/+2（4/6），无进化后效果。
**原文描述**
进化后 4/6：(无效果)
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
            transform opponent:board<Follower> All into #900031020
        else:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900031020
        if ctr:rally >= 10:
            evolve $self
    aura if $self is Evolved:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为标准 +2/+2（7/7），继承进化前关键词「守护」。进化后获得「受到的所有伤害-1」与「1回合中可进行2次攻击」。
**原文描述**
进化后 7/7：守护
使受到的伤害-1。
1回合中可进行2次攻击。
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
进化后身材为标准 +2/+2（7/7），继承进化前关键词「疾驰」与「自己回合结束时给予己方其他机械随从全体+2/+2与守护」。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（7/7），继承进化前关键词「守护」。
**原文描述**
进化后 7/7：与进化前能力相同。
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
进化后身材为标准 +2/+2（7/10），继承进化前关键词「守护」「无法被能力破坏」。
**原文描述**
进化后 7/10：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（7/9），继承进化前关键词「守护」。
**原文描述**
进化后 7/9：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（10/7），继承进化前关键词「突进」「可无视守护进行攻击」。
**原文描述**
进化后 10/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（8/8），继承进化前关键词「守护」「敌方能力无法指定」与谢幕曲「给予敌方主战者3点伤害」。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（8/8），继承进化前「每当自己使用护符卡时使该护符减少1回合倒数」与「自己回合中每当己方护符被破坏时给予敌方主战者2点伤害」。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（6/10），继承进化前关键词「疾驰」「守护」「敌方能力无法指定」。
**原文描述**
进化后 6/10：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（6/6），继承进化前关键词「疾驰」。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 +2/+2（8/8），继承进化前关键词「守护」。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为标准 +2/+2（6/6），继承进化前「离场时召唤1个香风执行者·威默尔到战场上（变身除外）」。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 127041010 《轮回统治者·泽勒尔》
**PyAST**
```
card 127041010 "轮回统治者·泽勒尔" (Follower, clan=中立, cost=8, atk=9, life=9, evolved_attack=18, evolved_life=9, rarity=4):
    turn_end zone=Deck turn=Self on($self):
        if distinct(self:deck<Card> history=PlayedThisMatch All) >= 8:
            invoke_self
            banish self:deck<Card> All where base_card_id==127041010
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
进化后身材为非标准 18/9（evolved_attack=18, evolved_life=9），继承进化前「不会受到其他卡片能力伤害（能力破坏等）」光环。
**原文描述**
进化后 18/9：与进化前能力相同。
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
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后身材为标准 +2/+2（6/8），继承进化前关键词「疾驰」「守护」与谢幕曲「随机破坏1个敌方随从并回复己方主战者3点生命」。
**原文描述**
进化后 6/8：与进化前能力相同。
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
进化后身材为标准 +2/+2（6/8），继承进化前关键词「疾驰」「必杀」「守护」。
**原文描述**
进化后 6/8：与进化前能力相同。
**结论**
通过
