# 暗影进化（Darkness）· 进化后效果补全与审阅

> 进度：48 / 48（通过 48 / 错误 0 / 悬置 0）

---

### 102131030 《精灵少女·莉莎》
**PyAST**
```
card 102131030 "精灵少女·莉莎" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 4/4（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 102111020 《精灵吟游诗人》
**PyAST**
```
card 102111020 "精灵吟游诗人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(any:board<Follower> other All):
        add_to_hand 1 #900111010
```
**真实效果**
进化后 4/4（标准+2/+2）。每当其他随从进化时，将1张「妖精」（#900111010）加入手牌（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/4：每当其他的随从进化时，增加1张妖精卡片到手牌中。
**结论**
通过

---

### 102221010 《女仆枪手·赛莉亚》
**PyAST**
```
card 102221010 "女仆枪手·赛莉亚" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    evolve:
        if count(self:board All where has trait 指挥官) > 0:
            buff $self +1/+1
```
**真实效果**
进化后 4/4（标准+2/+2）。进化时，如果自己的战场上有具有「指挥官」词条的卡，则使自身获得+1/+1。
**原文描述**
进化后 4/4：进化时 如果自己的战场上有指挥官卡，则会获得+1/+1效果。
**结论**
通过

---

### 102611040 《巨蛇魅术师》
**PyAST**
```
card 102611040 "巨蛇魅术师" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=1):
    last_words:
        deal 2 damage to self:leader
```
**真实效果**
进化后 5/4（标准+2/+2）。谢幕曲：给予自己的主战者2点伤害（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 5/4：谢幕曲 给予自己的主战者2点伤害。
**结论**
通过

---

### 102511010 《暗黑奇术师》
**PyAST**
```
card 102511010 "暗黑奇术师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            summon 1 #900511020
```
**真实效果**
进化后 4/4（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 102111010 《香水矮人》
**PyAST**
```
card 102111010 "香水矮人" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            grant_keyword cannot_attack to opponent:board<Follower> Choose(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 5/3（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 102411020 《赤怒蛇》
**PyAST**
```
card 102411020 "赤怒蛇" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    on_evolve on(any:board<Follower> other All):
        buff $self +2/+0
```
**真实效果**
进化后 4/4（标准+2/+2）。每当其他随从进化时，使自身获得+2/+0（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/4：每当其他的随从进化时，获得+2/+0效果。
**结论**
通过

---

### 102021020 《独角兽舞者·独角子》
**PyAST**
```
card 102021020 "独角兽舞者·独角子" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    turn_start turn=Self:
        restore 2 life to self:leader
```
**真实效果**
进化后 4/4（标准+2/+2）。自己的回合开始时，回复自己的主战者2点生命值（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/4：自己的回合开始时，回复自己的主战者2点生命值。
**结论**
通过

---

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
进化后 2/5（标准+2/+2）。具有「守护」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 2/5：守护
**结论**
通过

---

### 102631030 《吸血鬼公主·斑比》
**PyAST**
```
card 102631030 "吸血鬼公主·斑比" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    evolve:
        summon 1 #900611010
    on_enter on(self:board<Follower> All where base_card_id==900611010):
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/4（标准+2/+2）。进化时，召唤1只「丛林蝙蝠」（#900611010）到战场上；每当「丛林蝙蝠」进入自己的战场时，给予敌方主战者1点伤害（进化前已具有后者，进化后保留）。
**原文描述**
进化后 4/4：进化时 召唤1只丛林蝙蝠到战场上。
每当有丛林蝙蝠进入自己的战场时，给予敌方的主战者1点伤害。
**结论**
通过

---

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
进化后 4/4（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 102331010 《年迈的魔法师·里维》
**PyAST**
```
card 102331010 "年迈的魔法师·里维" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    evolve:
        add_to_hand 1 #900314030
```
**真实效果**
进化后 4/4（标准+2/+2）。进化时，将1张「红莲的法术」（#900314030）加入手牌。
**原文描述**
进化后 4/4：进化时 增加1张红莲的法术卡片到手牌中。
**结论**
通过

---

### 102411040 《暴虐的龙少女》
**PyAST**
```
card 102411040 "暴虐的龙少女" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    on_discard on(self:hand All):
        deal count($trigger) damage to opponent:leader
```
**真实效果**
进化后 4/4（标准+2/+2）。每当自己舍弃手牌时，给予敌方主战者与舍弃张数等量的伤害（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/4：每当自己舍弃手牌中的卡片时，给予敌方的主战者与「舍弃的卡片张数」等量的伤害。
**结论**
通过

---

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
进化后 4/4（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 102211020 《勇战的旗手》
**PyAST**
```
card 102211020 "勇战的旗手" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    on_evolve on(any:board<Follower> other All):
        summon 1 #900211010
```
**真实效果**
进化后 4/3（标准+2/+2）。每当其他随从进化时，召唤1个「骑士」（#900211010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/3：每当其他的随从进化时，召唤1个骑士到战场上。
**结论**
通过

---

### 102211010 《迅捷潜行者》
**PyAST**
```
card 102211010 "迅捷潜行者" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +1/+0
            grant_keyword ambush to $self
```
**真实效果**
进化后 5/4（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 102711020 《天空之灵》
**PyAST**
```
card 102711020 "天空之灵" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword rush to $selected
```
**真实效果**
进化后 4/5（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 102511060 《尸魂士兵》
**PyAST**
```
card 102511060 "尸魂士兵" (Follower, clan=死灵术士, cost=3, atk=1, life=3, evolved_attack=4, evolved_life=6, rarity=1):
    keywords: [ward]
    last_words:
        gain_shadows 2
```
**真实效果**
进化后 4/6（非标准身材，已标注 `evolved_attack=4, evolved_life=6`）。具有「守护」，谢幕曲：自己的墓场+2（进化前已具有该关键词与能力，进化后保留）。
**原文描述**
进化后 4/6：守护
谢幕曲 自己的墓场+2。
**结论**
通过

---

### 102721010 《狂热驱魔师》
**PyAST**
```
card 102721010 "狂热驱魔师" (Follower, clan=主教, cost=3, atk=2, life=3, evolved_attack=2, evolved_life=3, rarity=2):
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后 2/3（非标准身材，已标注 `evolved_attack=2, evolved_life=3`）。进化时，选择1个敌方随从并破坏。
**原文描述**
进化后 2/3：进化时 破坏1个敌方的随从。
**结论**
通过

---

### 102611020 《迷你灵魔》
**PyAST**
```
card 102611020 "迷你灵魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    on_evolve on(any:board<Follower> other All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
进化后 5/4（标准+2/+2）。每当其他随从进化时，给予敌方主战者1点伤害，并回复自己的主战者1点生命值（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 5/4：每当其他的随从进化时，给予敌方的主战者1点伤害，并回复自己的主战者1点生命值。
**结论**
通过

---

### 102311050 《幼年女巫·爱蜜儿》
**PyAST**
```
card 102311050 "幼年女巫·爱蜜儿" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
进化后 4/4（标准+2/+2）。无进化后专属效果（仅手牌魔力增幅减费）。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 102521040 《白骨奇美拉》
**PyAST**
```
card 102521040 "白骨奇美拉" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    last_words:
        summon 2 #900511010
```
**真实效果**
进化后 3/3（标准+2/+2）。谢幕曲：召唤2个「骷髅士兵」（#900511010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 3/3：谢幕曲 召唤2个骷髅士兵到战场上。
**结论**
通过

---

### 102231010 《白银圣骑士》
**PyAST**
```
card 102231010 "白银圣骑士" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, evolved_attack=4, evolved_life=3, rarity=3):
    keywords: [ward]
    evolve:
        summon count(opponent:board<Follower> All) #900211070
```
**真实效果**
进化后 4/3（非标准身材，已标注 `evolved_attack=4, evolved_life=3`）。具有「守护」（进化前已具有）；进化时，召唤与「敌方战场上的随从数」等量的「战盾卫士」（#900211070）到战场上。
**原文描述**
进化后 4/3：守护 
进化时 召唤与「敌方战场上的随从数」等量的战盾卫士到战场上。
**结论**
通过

---

### 102511020 《死之追随者》
**PyAST**
```
card 102511020 "死之追随者" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    on_evolve on(any:board<Follower> other All):
        gain_shadows 2
```
**真实效果**
进化后 4/5（标准+2/+2）。每当其他随从进化时，自己的墓场+2（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/5：每当其他的随从进化时，自己的墓场+2。
**结论**
通过

---

### 102411010 《铁鳞龙人》
**PyAST**
```
card 102411010 "铁鳞龙人" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后 4/5（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 102111030 《治愈精灵》
**PyAST**
```
card 102111030 "治愈精灵" (Follower, clan=精灵, cost=3, atk=1, life=3, evolved_attack=4, evolved_life=6, rarity=1):
    on_enter on(self:board<Follower> other All):
        restore 1 life to self:leader
```
**真实效果**
进化后 4/6（非标准身材，已标注 `evolved_attack=4, evolved_life=6`）。每当自己的其他随从进入战场时，回复自己的主战者1点生命值（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 4/6：每当自己的其他随从进入战场时，回复自己的主战者1点生命值。
**结论**
通过

---

### 102221020 《冷酷的暗杀者》
**PyAST**
```
card 102221020 "冷酷的暗杀者" (Follower, clan=皇家护卫, cost=3, atk=1, life=1, rarity=2):
    keywords: [bane]
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后 3/3（标准+2/+2）。具有「必杀」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 3/3：必杀
**结论**
通过

---

### 102421020 《齐格菲》
**PyAST**
```
card 102421020 "齐格菲" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) where is Damaged
        destroy $selected
```
**真实效果**
进化后 5/5（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 102321010 《双子女巫·蕾米拉米》
**PyAST**
```
card 102321010 "双子女巫·蕾米拉米" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    evolve:
        pay earth_sigil(1):
            summon 1 #900311030
```
**真实效果**
进化后 5/6（标准+2/+2）。进化时，发动土之秘术（消耗1层土之印）：召唤1个「守护者巨像」（#900311030）到战场上。
**原文描述**
进化后 5/6：进化时 土之秘术 召唤1个守护者巨像到战场上。
**结论**
通过

---

### 102421040 《魔吼龙》
**PyAST**
```
card 102421040 "魔吼龙" (Follower, clan=龙族, cost=4, atk=4, life=3, rarity=2):
    on_discard on(self:hand All):
        deal count($trigger) damage to self:board<Follower> other All
        deal count($trigger) damage to opponent:board<Follower> All
```
**真实效果**
进化后 6/5（标准+2/+2）。每当自己舍弃手牌时，给予其他随从全体与舍弃张数等量的伤害（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 6/5：每当自己舍弃手牌中的卡片时，给予其他随从全体与「舍弃的卡片张数」等量的伤害。
**结论**
通过

---

### 102021030 《蛋蛋先生》
**PyAST**
```
card 102021030 "蛋蛋先生" (Follower, clan=中立, cost=4, atk=3, life=3, evolved_attack=3, evolved_life=3, rarity=2):
    evolve:
        deal 3 damage to self:board<Follower> All
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
进化后 3/3（非标准身材，已标注 `evolved_attack=3, evolved_life=3`）。进化时，给予双方战场上的全体随从（含自身）各3点伤害。
**原文描述**
进化后 3/3：进化时 给予双方的随从全体3点伤害。（包含这个随从）
**结论**
通过

---

### 102711030 《圣光狐·格里莫》
**PyAST**
```
card 102711030 "圣光狐·格里莫" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    keywords: [untouchable]
```
**真实效果**
进化后 5/6（标准+2/+2）。具有「无法被指定」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 5/6：敌方的能力无法指定此卡片。
**结论**
通过

---

### 102511030 《邪恶亡魂》
**PyAST**
```
card 102511030 "邪恶亡魂" (Follower, clan=死灵术士, cost=4, atk=4, life=2, rarity=1):
    last_words:
        buff self:board<Follower> Random(1) +2/+0
```
**真实效果**
进化后 6/4（标准+2/+2）。谢幕曲：给予随机1个自己的随从+2/+0（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 6/4：谢幕曲 给予随机1个自己的随从+2/+0效果。
**结论**
通过

---

### 102211060 《幻象守卫者》
**PyAST**
```
card 102211060 "幻象守卫者" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后 5/6（标准+2/+2）。具有「守护」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 5/6：守护
**结论**
通过

---

### 102621010 《迷宫中的恶魔》
**PyAST**
```
card 102621010 "迷宫中的恶魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=2):
    evolve:
        if is Vengeance(self:leader):
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 5/6（标准+2/+2）。进化时，如果自己处于复仇状态，则选择1个敌方随从并破坏。
**原文描述**
进化后 5/6：进化时 如果复仇 状态已发动，则会破坏1个敌方随从。
**结论**
通过

---

### 102111040 《林荫中的兽人》
**PyAST**
```
card 102111040 "林荫中的兽人" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword ambush to $self
```
**真实效果**
进化后 6/5（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 102311020 《水晶魔击手》
**PyAST**
```
card 102311020 "水晶魔击手" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    on_evolve on(any:board<Follower> other All):
        spellboost self:hand All by 1
```
**真实效果**
进化后 5/6（标准+2/+2）。每当其他随从进化时，对自己的手牌发动1次魔力增幅（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 5/6：每当其他的随从进化时，发动魔力增幅。
**结论**
通过

---

### 102121010 《千年妖狐·尤埃尔》
**PyAST**
```
card 102121010 "千年妖狐·尤埃尔" (Follower, clan=精灵, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=2):
    turn_end turn=Self if is Evolved($self):
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/5（非标准身材，已标注 `evolved_attack=4, evolved_life=5`）。若自身处于进化状态，在自己的回合结束时，随机对1个敌方随从造成1点伤害，此动作重复进行2次。
**原文描述**
进化后 4/5：自己的回合结束时，给予随机1个敌方的随从1点伤害。此行动将进行2次。
**结论**
通过

---

### 102211040 《突击队司令官》
**PyAST**
```
card 102211040 "突击队司令官" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        buff self:board<Follower> All where has trait 士兵 +1/+0
```
**真实效果**
进化后 6/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 102211050 《破阵之刃》
**PyAST**
```
card 102211050 "破阵之刃" (Follower, clan=皇家护卫, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(2) where has trait 士兵
```
**真实效果**
进化后 5/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 102521010 《凯伦》
**PyAST**
```
card 102521010 "凯伦" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2):
    evolve:
        pay shadow(6):
            summon 1 #900511040
```
**真实效果**
进化后 6/7（标准+2/+2）。进化时，死灵术 6（消耗6墓场）：召唤1个「巫妖」（#900511040）到战场上。
**原文描述**
进化后 6/7：进化时 死灵术 6； 召唤1个巫妖到战场上。
**结论**
通过

---

### 102411060 《巨蛇女王》
**PyAST**
```
card 102411060 "巨蛇女王" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900444020
```
**真实效果**
进化后 6/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 102311060 《伟大的圣石像》
**PyAST**
```
card 102311060 "伟大的圣石像" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=1):
    last_words:
        summon 1 #900312010
```
**真实效果**
进化后 6/7（标准+2/+2）。谢幕曲：召唤1个「土之魔片」（#900312010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 6/7：谢幕曲 召唤1个土之魔片到战场上。
**结论**
通过

---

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
进化后 3/3（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 102531010 《关德温》
**PyAST**
```
card 102531010 "关德温" (Follower, clan=死灵术士, cost=5, atk=5, life=4, evolved_attack=5, evolved_life=4, rarity=3):
    evolve:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) to Board
```
**真实效果**
进化后 5/4（非标准身材，已标注 `evolved_attack=5, evolved_life=4`）。进化时，从本局对战中自己已被破坏的随从里取基础消费最高者（若复数并列则随机选1个），召唤1个同名复制体到战场上。
**原文描述**
进化后 5/4：进化时 召唤1个与「本次对战中自己已被破坏且消费最高的从者」同名的从者到战场上。
（如果消费最高的从者为复数时，则会在其中随机选择1个）
**结论**
通过

---

### 102611060 《灵魂引路人》
**PyAST**
```
card 102611060 "灵魂引路人" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=1):
    turn_end turn=Self:
        deal 1 damage to self:leader
        summon 1 #900611010
```
**真实效果**
进化后 5/7（标准+2/+2）。自己的回合结束时，给予自己的主战者1点伤害，并召唤1只「丛林蝙蝠」（#900611010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 5/7：自己的回合结束时，给予自己的主战者1点伤害，并召唤1只丛林蝙蝠到战场上。
**结论**
通过

---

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
进化后 5/7（标准+2/+2）。具有「守护」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 5/7：守护
**结论**
通过

---

### 102641010 《血腥玛丽》
**PyAST**
```
card 102641010 "血腥玛丽" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    aura turn=Self:
        grant_keyword redirect_damage_to_enemy_leader to self:leader
```
**真实效果**
进化后 6/7（标准+2/+2）。只要自身在战场上，在自己的回合中，自己的主战者所受全部伤害转移到敌方主战者身上（进化前已具有该光环，进化后保留）。
**原文描述**
进化后 6/7：只要这个随从在战场上，在自己的回合中，自己的主战者所受的全部伤害都将转移到敌方的主战者身上。
**结论**
通过

---

### 102721030 《光辉天使》
**PyAST**
```
card 102721030 "光辉天使" (Follower, clan=主教, cost=5, atk=2, life=4, rarity=2):
    fanfare:
        restore 3 life to self:leader
        draw 1
```
**真实效果**
进化后 4/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 102111060 《深绿守护者》
**PyAST**
```
card 102111060 "深绿守护者" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 2 #900111010
```
**真实效果**
进化后 5/7（标准+2/+2）。具有「守护」，谢幕曲：增加2张「妖精」（#900111010）到手牌中（进化前已具有该关键词与能力，进化后保留）。
**原文描述**
进化后 5/7：守护 
谢幕曲 增加2张妖精卡片到手牌中。
**结论**
通过

---

### 102341010 《太阳巫女·帕梅拉》
**PyAST**
```
card 102341010 "太阳巫女·帕梅拉" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        pay earth_sigil(1):
            grant_ability to $self:
                turn_end turn=Self:
                    multiply_stats self:board<Follower> other All by 2/2
                lose_this_ability
```
**真实效果**
进化后 6/7（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 102421010 《变异巨龙》
**PyAST**
```
card 102421010 "变异巨龙" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=2):
    evolve:
        if overflow:
            select self:board<Follower> other Choose(1)
            transform $selected into #900411010
```
**真实效果**
进化后 6/7（标准+2/+2）。进化时，如果觉醒状态已发动，则选择1个自己的其他随从，使其变身为「飞龙」（#900411010）。
**原文描述**
进化后 6/7：进化时 如果觉醒 状态已发动，则会使1个自己的其他随从变身为飞龙。
**结论**
通过

---

### 102711050 《飞翼王子》
**PyAST**
```
card 102711050 "飞翼王子" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
进化后 6/7（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 102411050 《岛屿巨鲸》
**PyAST**
```
card 102411050 "岛屿巨鲸" (Follower, clan=龙族, cost=6, atk=5, life=7, rarity=1):
```
**真实效果**
进化后 7/9（标准+2/+2）。白板随从，无效果。
**原文描述**
进化后 7/9：(无效果)
**结论**
通过

---

### 102131010 《精灵骑士·辛西亚》
**PyAST**
```
card 102131010 "精灵骑士·辛西亚" (Follower, clan=精灵, cost=6, atk=5, life=6, evolved_attack=6, evolved_life=7, rarity=3):
    evolve:
        summon 2 #900111010
    on_attack on(self:board<Follower> other All):
        buff $trigger +1/+0
```
**真实效果**
进化后 6/7（非标准身材，已标注 `evolved_attack=6, evolved_life=7`）。进化时，召唤2个「妖精」（#900111010）到战场上；每当自己的其他随从攻击时，给予该随从+1/+0（进化前已具有后者，进化后保留）。
**原文描述**
进化后 6/7：进化时 召唤2个妖精到战场上。
自己的其他随从进行攻击时，给予该随从+1/+0效果。
**结论**
通过

---

### 102731010 《辉夜姬》
**PyAST**
```
card 102731010 "辉夜姬" (Follower, clan=主教, cost=6, atk=5, life=6, rarity=3):
    last_words:
        summon 1 #900734010
```
**真实效果**
进化后 7/8（标准+2/+2）。谢幕曲：召唤1个「幻胧之月」（#900734010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 7/8：谢幕曲 召唤1个幻胧之月到战场上。
**结论**
通过

---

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
进化后 7/7（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 102611030 《恶魔奴隶》
**PyAST**
```
card 102611030 "恶魔奴隶" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
```
**真实效果**
进化后 7/8（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 102011020 《愤怒的双头巨魔》
**PyAST**
```
card 102011020 "愤怒的双头巨魔" (Follower, clan=中立, cost=6, atk=4, life=5, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后 6/7（标准+2/+2）。具有「守护」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 102121030 《太古森林守护神》
**PyAST**
```
card 102121030 "太古森林守护神" (Follower, clan=精灵, cost=6, atk=1, life=1, rarity=2):
    fanfare:
        buff $self +(count(self:hand All) - 1)/+(count(self:hand All) - 1)
```
**真实效果**
进化后 3/3（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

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
进化后 6/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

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
进化后 6/6（标准+2/+2）。自己的回合开始时，从「绝对速度的甲虫」「绝对死亡的毒蜂」「绝对守护的魔蝎」之中随机召唤1只到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 6/6：自己的回合开始时，由绝对速度的甲虫，绝对死亡的毒蜂，绝对守护的魔蝎之中，随机召唤1只到战场上。
**结论**
通过

---

### 102121040 《精灵王·沃尔特》
**PyAST**
```
card 102121040 "精灵王·沃尔特" (Follower, clan=精灵, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        add_to_hand 2 #900111010
        set_cost self:hand<Follower> All where base_card_id==900111010 to 0
```
**真实效果**
进化后 7/7（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 102221040 《甲贺女忍者》
**PyAST**
```
card 102221040 "甲贺女忍者" (Follower, clan=皇家护卫, cost=7, atk=3, life=3, rarity=2):
    keywords: [ambush]
    fanfare:
        summon 1 #102221040
```
**真实效果**
进化后 5/5（标准+2/+2）。具有「潜行」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 5/5：潜行
**结论**
通过

---

### 102621020 《狂人暴君》
**PyAST**
```
card 102621020 "狂人暴君" (Follower, clan=吸血鬼, cost=7, atk=7, life=8, rarity=2):
    fanfare:
        if not is Vengeance(self:leader):
            deal 4 damage to self:leader
```
**真实效果**
进化后 9/10（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 9/10：(无效果)
**结论**
通过

---

### 102431010 《尼普顿》
**PyAST**
```
card 102431010 "尼普顿" (Follower, clan=龙族, cost=7, atk=5, life=5, evolved_attack=5, evolved_life=5, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900444020
    evolve:
        evolve self:board<Follower> All where (base_card_id==900444020 and not is Evolved)
```
**真实效果**
进化后 5/5（非标准身材，已标注 `evolved_attack=5, evolved_life=5`）。具有「守护」（进化前已具有）；进化时，使自己战场上未进化的「虎鲸」（#900444020）全部进化。
**原文描述**
进化后 5/5：守护 
进化时 使自己的虎鲸全部进化。
**结论**
通过

---

### 102031020 《大天使·蕾娜》
**PyAST**
```
card 102031020 "大天使·蕾娜" (Follower, clan=中立, cost=8, atk=5, life=5, evolved_attack=5, evolved_life=5, rarity=3):
    evolve:
        evolve self:board<Follower> All where (not is Evolved)
```
**真实效果**
进化后 5/5（非标准身材，已标注 `evolved_attack=5, evolved_life=5`）。进化时，使自己战场上未进化的随从全部进化（且不触发这些随从的手动进化时能力）。
**原文描述**
进化后 5/5：进化时 使自己未进化的随从全部进化。（进化时的能力将无法发动）
**结论**
通过

---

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
进化后 9/9（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 102241010 《亚历山大》
**PyAST**
```
card 102241010 "亚历山大" (Follower, clan=皇家护卫, cost=8, atk=6, life=7, rarity=4):
    keywords: [rush, max_attacks_per_turn(14), cannot_attack_leaders]
```
**真实效果**
进化后 8/9（标准+2/+2）。具有「突进」「每回合最多攻击14次」「无法攻击主战者」（进化前已具有，进化后保留）。
**原文描述**
进化后 8/9：突进 
这个随从无法攻击敌方的主战者，但1回合中可对敌方的随从进行14次攻击。
**结论**
通过

---

### 102041020 《奥丁》
**PyAST**
```
card 102041020 "奥丁" (Follower, clan=中立, cost=8, atk=4, life=3, rarity=4):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        banish $selected
```
**真实效果**
进化后 6/5（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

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
进化后 7/11（标准+2/+2）。具有「必杀」（进化前已具有该关键词，进化后保留）。
**原文描述**
进化后 7/11：必杀
**结论**
通过

---

### 102041010 《黑暗天使·奥莉薇》
**PyAST**
```
card 102041010 "黑暗天使·奥莉薇" (Follower, clan=中立, cost=9, atk=4, life=4, rarity=4):
    fanfare:
        counter ep = 3
```
**真实效果**
进化后 6/6（标准+2/+2）。无进化后专属效果（仅入场曲在进化前发动）。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 102231030 《列奥尼达》
**PyAST**
```
card 102231030 "列奥尼达" (Follower, clan=皇家护卫, cost=9, atk=7, life=8, rarity=3):
    last_words:
        summon 1 #900241010
```
**真实效果**
进化后 9/10（标准+2/+2）。谢幕曲：召唤1个「列奥尼达的遗志」（#900241010）到战场上（进化前已具有该能力，进化后保留）。
**原文描述**
进化后 9/10：谢幕曲 召唤1个列奥尼达的遗志到战场上。
**结论**
通过
