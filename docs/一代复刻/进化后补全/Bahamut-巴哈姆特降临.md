# 巴哈姆特降临（Bahamut）· 进化后效果补全与审阅

> 进度：81 / 81（通过 81 / 错误 0 / 悬置 0）

---

### 103111050 《猫人族少女》
**PyAST**
```
card 103111050 "猫人族少女" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果（入场曲仅在打出时生效）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 103021030 《圣弓天使·莉莉耶尔》
**PyAST**
```
card 103021030 "圣弓天使·莉莉耶尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    evolve:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时，选择敌方主战者或1个敌方随从，给予其1点伤害。
**原文描述**
进化后 4/4：进化时 给予敌方的主战者或1个敌方的随从1点伤害。
**结论**
通过

---

### 103011040 《赛克杜尔》
**PyAST**
```
card 103011040 "赛克杜尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where (prop:Cost >= 5 and has clan 中立)) > 0:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103011060 《汉萨》
**PyAST**
```
card 103011060 "汉萨" (Follower, clan=中立, cost=2, atk=0, life=2, rarity=1):
    fanfare:
        buff $self +maxof prop:Attack (opponent:board<Follower> All)/+0
```
**真实效果**
进化后身材为标准 +2/+2（2/4）；进化后无额外卡面效果。
**原文描述**
进化后 2/4：(无效果)
**结论**
通过

---

### 103121030 《冰晶光芒·莉莉》
**PyAST**
```
card 103121030 "冰晶光芒·莉莉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            transform $selected into #900311010
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103221030 《骑士团副队长·格尔德》
**PyAST**
```
card 103221030 "骑士团副队长·格尔德" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103211050 《武士》
**PyAST**
```
card 103211050 "武士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) >= 3:
            buff $self +1/+1
            grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103321030 《矮人炼金术师》
**PyAST**
```
card 103321030 "矮人炼金术师" (Follower, clan=巫师, cost=2, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900312010
    evolve:
        tutor self:deck Random(1) where is HasEarthRite
```
**真实效果**
进化后身材为 3/3（非标准 +1/+1）；进化时，从自己的牌堆中随机检索1张具有土之秘术效果的卡牌到手牌中。
**原文描述**
进化后 3/3：进化时 随机将1张有土之秘术效果的卡牌，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 103311030 《马纳历亚巫术师·克雷格》
**PyAST**
```
card 103311030 "马纳历亚巫术师·克雷格" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand<Follower> Choose(1) where has state HasOnSpellboost
        spellboost $selected by 2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103431030 《伊达政宗》
**PyAST**
```
card 103431030 "伊达政宗" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103411050 《驯龙师》
**PyAST**
```
card 103411050 "驯龙师" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if overflow:
            select self:board<Follower> other Choose(1)
            buff $selected +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103411060 《煌牙战士·基德》
**PyAST**
```
card 103411060 "煌牙战士·基德" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=1):
    on_discard on($self):
        summon 1 #103411060
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果（弃牌触发仅在手牌中生效）。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 103531030 《暗影收割者》
**PyAST**
```
card 103531030 "暗影收割者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    on_destroy on(self:board<Follower> other All):
        buff $self +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后保留“每当自己的其他随从被破坏时，自身获得+1/+1”。
**原文描述**
进化后 3/3：每当自己的其他随从被破坏时，获得+1/+1效果。
**结论**
通过

---

### 103521030 《蹒跚的活尸》
**PyAST**
```
card 103521030 "蹒跚的活尸" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=2):
    keywords: [cannot_attack_followers_without_ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；进化后保留“无法攻击没有守护的随从”与“谢幕曲：随机破坏1个敌方随从”。
**原文描述**
进化后 3/4：这个随从无法攻击没有守护 效果的随从。
谢幕曲 随机破坏1个敌方的随从。
**结论**
通过

---

### 103511030 《怪犬的守墓人》
**PyAST**
```
card 103511030 "怪犬的守墓人" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        grant_keyword destroy_instead_of_banish to self:board<Follower> other All
    on_enter on(self:board<Follower> All):
        grant_keyword destroy_instead_of_banish to $trigger
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留“每当自己的随从进入战场时，给予该随从‘消失时转变为被破坏’”。
**原文描述**
进化后 4/4：每当自己的随从进入战场时，给予该随从「这个随从消失时，转变为被破坏」效果。
**结论**
通过

---

### 103721030 《煌翼战士·莉诺》
**PyAST**
```
card 103721030 "煌翼战士·莉诺" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    clash:
        deal 1 damage to opponent:leader
    evolve:
        deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时给予敌方主战者1点伤害；进化后保留“交战时给予敌方主战者1点伤害”。
**原文描述**
进化后 4/4：进化时 给予敌方的主战者1点伤害。
交战时 给予敌方的主战者1点伤害。
**结论**
通过

---

### 103711050 《圣人蛙》
**PyAST**
```
card 103711050 "圣人蛙" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            select self:board<Follower> +leader Choose(1)
            restore 3 life to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103021040 《霸食帝·凯加》
**PyAST**
```
card 103021040 "霸食帝·凯加" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900021010
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103011030 《迷你哥布林法师》
**PyAST**
```
card 103011030 "迷你哥布林法师" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Cost == 2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103011050 《圣言天使》
**PyAST**
```
card 103011050 "圣言天使" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103111040 《森林之魂》
**PyAST**
```
card 103111040 "森林之魂" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=1):
    last_words:
        add_to_hand 1 #101114040
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“谢幕曲：增加1张精灵的诅咒到手牌中”。
**原文描述**
进化后 5/4：谢幕曲 增加1张精灵的诅咒卡牌到手牌中。
**结论**
通过

---

### 103211030 《雷霆枪士》
**PyAST**
```
card 103211030 "雷霆枪士" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“突进”。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 103211060 《侠客》
**PyAST**
```
card 103211060 "侠客" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    clash:
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留“交战时抽取1张卡牌”。
**原文描述**
进化后 4/4：交战时 抽取1张卡牌。
**结论**
通过

---

### 103321040 《神秘探求者·克拉克》
**PyAST**
```
card 103321040 "神秘探求者·克拉克" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        spellboost self:hand<Follower> All by 2
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 103421020 《翼龙骑士·叶花》
**PyAST**
```
card 103421020 "翼龙骑士·叶花" (Follower, clan=龙族, cost=3, atk=2, life=1, rarity=2):
    keywords: [not_be_attacked]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后保留“无法对这个随从进行攻击”。
**原文描述**
进化后 4/3：无法对这个随从进行攻击。
**结论**
通过

---

### 103411040 《狮鹫兽骑士》
**PyAST**
```
card 103411040 "狮鹫兽骑士" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        select self:hand sort=Cost First(1)
        discard $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 103511040 《双翼警备员》
**PyAST**
```
card 103511040 "双翼警备员" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        pay shadow(4):
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“守护”。
**原文描述**
进化后 5/4：守护
**结论**
通过

---

### 103511050 《暗之从魔》
**PyAST**
```
card 103511050 "暗之从魔" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    keywords: [cannot_attack_followers_without_ward]
    last_words:
        summon 1 #900511040
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后保留“无法攻击没有守护的随从”与“谢幕曲：召唤1个巫妖到战场上”。
**原文描述**
进化后 3/3：这个随从无法攻击没有守护 效果的随从。
谢幕曲 召唤1个巫妖到战场上。
**结论**
通过

---

### 103511060 《傀儡航海家》
**PyAST**
```
card 103511060 "傀儡航海家" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        pay shadow(2):
            grant_ability to $self:
                last_words:
                    summon 1 #900511030
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103621020 《暗夜贵公子·拜特》
**PyAST**
```
card 103621020 "暗夜贵公子·拜特" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=2):
    keywords: [ward]
    clash:
        summon 1 #900611010
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“守护”与“交战时召唤1只丛林蝙蝠到战场上”。
**原文描述**
进化后 5/4：守护 
交战时 召唤1只丛林蝙蝠到战场上。
**结论**
通过

---

### 103611050 《狼人族长》
**PyAST**
```
card 103611050 "狼人族长" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [bane]
    fanfare:
        if is Vengeance(self:leader):
            summon 1 #103611050
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留“必杀”。
**原文描述**
进化后 4/4：毁灭
**结论**
通过

---

### 103721040 《邪恶预言者·达姆斯》
**PyAST**
```
card 103721040 "邪恶预言者·达姆斯" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    on_attack turn=Opponent on(opponent:board<Follower> All):
        grant_ability to $trigger:
            turn_end turn=Self:
                destroy $self
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“敌方回合中，给予进行攻击的敌方随从‘自己的回合结束时破坏自身’”。
**原文描述**
进化后 5/4：敌方的回合中，给予进行攻击的敌方随从「回合结束时，这个随从会自我破坏」效果。
**结论**
通过

---

### 103711030 《圣女智者》
**PyAST**
```
card 103711030 "圣女智者" (Follower, clan=主教, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；进化后保留“自己的回合结束时，使自己的全部护符减少1回合吟唱”。
**原文描述**
进化后 3/4：自己的回合结束时，使自己的护符全部减少1回合吟唱。
**结论**
通过

---

### 103031010 《乌列尔》
**PyAST**
```
card 103031010 "乌列尔" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 103031020 《哥布林狩猎者·汀娜》
**PyAST**
```
card 103031020 "哥布林狩猎者·汀娜" (Follower, clan=中立, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=3):
    evolve:
        select opponent:board<Follower> Choose(1)
        if has clan 中立($selected):
            deal 5 damage to $selected
        else:
            deal 2 damage to $selected
```
**真实效果**
进化后身材为 4/5（非标准 +1/+1）；进化时，选择1个敌方随从，若其为中立随从则给予5点伤害，否则给予2点伤害。
**原文描述**
进化后 4/5：进化时 给予1个敌方的随从2点伤害。如果该随从为中立随从，则由原本的2点伤害转变为5点伤害。
**结论**
通过

---

### 103111030 《妖精骑士》
**PyAST**
```
card 103111030 "妖精骑士" (Follower, clan=精灵, cost=4, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后保留“突进”。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 103231020 《白银骑士·艾蜜莉亚》
**PyAST**
```
card 103231020 "白银骑士·艾蜜莉亚" (Follower, clan=皇家护卫, cost=4, atk=3, life=5, evolved_attack=4, evolved_life=6, rarity=3):
    fanfare:
        add_to_hand 1 #103221030
        if count(opponent:board<Follower> All) >= 3:
            set_cost self:hand<Follower> All where base_card_id==103221030 to 0
```
**真实效果**
进化后身材为 4/6（非标准 +1/+1）；进化后无额外卡面效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 103221040 《雷维翁斥侯·杰诺》
**PyAST**
```
card 103221040 "雷维翁斥侯·杰诺" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=2):
    traits: [雷维翁]
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_ability to $self:
                last_words:
                    summon 2 #900211010
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后保留“突进”。
**原文描述**
进化后 6/5：突进
**结论**
通过

---

### 103311040 《时光巫女》
**PyAST**
```
card 103311040 "时光巫女" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        grant_ability to $self:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后无额外卡面效果（入场曲授予的离场失效光环随自身在场维持）。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 103421030 《辉石龙》
**PyAST**
```
card 103421030 "辉石龙" (Follower, clan=龙族, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        select self:hand sort=Cost First(1)
        discard $selected
        select self:hand sort=Cost First(1)
        discard $selected
    last_words:
        draw 3
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后保留“谢幕曲：抽取3张卡牌”。
**原文描述**
进化后 5/6：谢幕曲 抽取3张卡牌。
**结论**
通过

---

### 103521020 《死灵暗杀者》
**PyAST**
```
card 103521020 "死灵暗杀者" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 103611040 《宝光恶魔·摩里亚娜》
**PyAST**
```
card 103611040 "宝光恶魔·摩里亚娜" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            recover_ep 1
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 103711060 《熟练的驯兽师》
**PyAST**
```
card 103711060 "熟练的驯兽师" (Follower, clan=主教, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        summon 1 #100713010
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 103031030 《哥布林狩猎者·路西乌斯》
**PyAST**
```
card 103031030 "哥布林狩猎者·路西乌斯" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=3):
    fanfare:
        deal 1 damage to self:board<Follower> other All where prop:Cost >= 2
        deal 2 damage to self:board<Follower> other All where prop:Cost == 1
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后无额外卡面效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 103021020 《历战佣兵·菲娜》
**PyAST**
```
card 103021020 "历战佣兵·菲娜" (Follower, clan=中立, cost=5, atk=4, life=5, evolved_attack=5, evolved_life=6, rarity=2):
    evolve:
        add_to_hand 1 #103011030
        set_cost $created to 0
```
**真实效果**
进化后身材为 5/6（非标准 +1/+1）；进化时，增加1张迷你哥布林法师到手牌中，并使其费用变为0。
**原文描述**
进化后 5/6：进化时 增加1张迷你哥布林法师到手牌中，并使其费用转变为0。
**结论**
通过

---

### 103131020 《宝石精灵》
**PyAST**
```
card 103131020 "宝石精灵" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=3):
    on_enter on(self:board<Follower> other All):
        grant_keyword rush to $trigger
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后保留“每当自己的其他随从进入战场时，给予该随从突进”。
**原文描述**
进化后 5/6：每当自己的其他随从进入战场时，给予该随从突进 效果。
**结论**
通过

---

### 103121020 《天马精灵》
**PyAST**
```
card 103121020 "天马精灵" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化时，选择1个敌方随从，给予其1点伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的随从1点伤害。
**结论**
通过

---

### 103121040 《精灵王子·莱昂内尔》
**PyAST**
```
card 103121040 "精灵王子·莱昂内尔" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand Choose(1) where (has clan 精灵 and prop:Cost <= 4)
        set_cost $selected to 0
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 103241010 《雷维翁剑士·阿尔贝尔》
**PyAST**
```
card 103241010 "雷维翁剑士·阿尔贝尔" (Follower, clan=皇家护卫, cost=5, atk=3, life=5, rarity=4):
    traits: [雷维翁]
    keywords: [storm]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            grant_keyword max_attacks_per_turn(2) to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；进化后保留“疾驰”。
**原文描述**
进化后 5/7：疾驰
**结论**
通过

---

### 103221020 《苍穹提督·莫妮卡》
**PyAST**
```
card 103221020 "苍穹提督·莫妮卡" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, evolved_attack=5, evolved_life=5, rarity=2):
    fanfare:
        summon 1 #900211010
    evolve:
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All) damage to $selected
```
**真实效果**
进化后身材为 5/5（非标准 +1/+1）；进化时，选择1个敌方随从，给予其等同于自己场上随从数量的伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的随从与「自己战场上的随从数」等量的伤害。
**结论**
通过

---

### 103311050 《巨眼观察者》
**PyAST**
```
card 103311050 "巨眼观察者" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=1):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后无额外卡面效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 103411030 《阴险的翼龙》
**PyAST**
```
card 103411030 "阴险的翼龙" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=1):
    last_words:
        add_to_hand 1 #100414020
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后保留“谢幕曲：增加1张炽热吐息到手牌中”。
**原文描述**
进化后 6/7：谢幕曲 增加1张炽热吐息卡牌到手牌中。
**结论**
通过

---

### 103631030 《莫斯提马》
**PyAST**
```
card 103631030 "莫斯提马" (Follower, clan=吸血鬼, cost=5, atk=6, life=6, rarity=3):
    keywords: [bane, cannot_attack_followers_without_ward]
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；进化后保留“必杀”与“无法攻击没有守护的随从”。
**原文描述**
进化后 8/8：毁灭 
这个随从无法攻击没有守护 效果的随从。
**结论**
通过

---

### 103621030 《千雨长枪手》
**PyAST**
```
card 103621030 "千雨长枪手" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, evolved_attack=5, evolved_life=6, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后身材为 5/6（非标准 +1/+1）；进化时，选择1个敌方随从，给予其2点伤害。
**原文描述**
进化后 5/6：进化时 给予1个敌方的随从2点伤害。
**结论**
通过

---

### 103741010 《疯狂的魔神像》
**PyAST**
```
card 103741010 "疯狂的魔神像" (Follower, clan=主教, cost=5, atk=0, life=5, evolved_attack=0, evolved_life=5, rarity=4):
    keywords: [cannot_attack, not_be_attacked]
    turn_start turn=Self:
        evolve $self
    turn_end turn=Self if is Evolved:
        destroy self:board<Amulet> All
```
**真实效果**
进化后身材为 0/5（非标准 +0/+0）；进化后保留“无法攻击”与“无法被攻击”，且新增“在进化状态下，自己的回合结束时破坏自己的全部护符”。
**原文描述**
进化后 0/5：这个随从无法进行攻击，也无法对这个随从进行攻击。
自己的回合结束时，破坏自己的全部护符。
**结论**
通过

---

### 103721020 《远古圣狮之魂》
**PyAST**
```
card 103721020 "远古圣狮之魂" (Follower, clan=主教, cost=5, atk=4, life=5, evolved_attack=4, evolved_life=5, rarity=2):
    evolve:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 4/5（非标准 +0/+0）；进化时，给予敌方全部随从2点伤害。
**原文描述**
进化后 4/5：进化时 给予敌方的随从全体2点伤害。
**结论**
通过

---

### 103131030 《马赫斯》
**PyAST**
```
card 103131030 "马赫斯" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        if ctr:combo >= 3:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后保留“守护”。
**原文描述**
进化后 7/7：守护
**结论**
通过

---

### 103211040 《蛇腹剑女仆》
**PyAST**
```
card 103211040 "蛇腹剑女仆" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（7/8）；进化后无额外卡面效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 103331030 《禁忌的研究者》
**PyAST**
```
card 103331030 "禁忌的研究者" (Follower, clan=巫师, cost=6, atk=3, life=5, rarity=3):
    on_destroy turn=Self on(opponent:board<Follower> All):
        summon 1 #900512020
    turn_end turn=Self:
        if count(self:board<Amulet> All where has trait 土之印) > 0:
            pay earth_sigil(1):
                destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/7）；进化后保留“自己回合中每当敌方随从被破坏时召唤1个傀儡”与“自己的回合结束时，土之秘术：随机破坏1个敌方随从”。
**原文描述**
进化后 5/7：自己的回合中，每当敌方的随从被破坏时，召唤1个傀儡到自己的战场上。
自己的回合结束时，如果自己的战场上有土之印护符，则会发动土之秘术 随机破坏1个敌方的随从。
**结论**
通过

---

### 103321020 《灾祸巫女》
**PyAST**
```
card 103321020 "灾祸巫女" (Follower, clan=巫师, cost=6, atk=5, life=4, rarity=2):
    fanfare:
        add_to_hand 1 #900314030
```
**真实效果**
进化后身材为标准 +2/+2（7/6）；进化后无额外卡面效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 103311060 《剑刃魔法师》
**PyAST**
```
card 103311060 "剑刃魔法师" (Follower, clan=巫师, cost=6, atk=2, life=2, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后保留“疾驰”。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 103421040 《夜枭卫士》
**PyAST**
```
card 103421040 "夜枭卫士" (Follower, clan=龙族, cost=6, atk=4, life=6, evolved_attack=5, evolved_life=7, rarity=2):
    keywords: [ward]
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        select self:hand sort=Cost First(1)
        discard $selected
```
**真实效果**
进化后身材为 5/7（非标准 +1/+1）；进化后保留“守护”；进化时，选择1个敌方随从给予5点伤害，并从手牌中随机舍弃1张费用最低的卡牌。
**原文描述**
进化后 5/7：守护 
进化时 给予1个敌方的随从5点伤害，并随机舍弃1张手牌中费用最低的卡牌。
**结论**
通过

---

### 103531020 《巴罗尔》
**PyAST**
```
card 103531020 "巴罗尔" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=3):
    keywords: [bane]
    last_words:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（5/8）；进化后保留“必杀”与“谢幕曲：给予敌方全部随从3点伤害”。
**原文描述**
进化后 5/8：毁灭 
谢幕曲 给予敌方的随从全体3点伤害。
**结论**
通过

---

### 103621040 《水源魔兽》
**PyAST**
```
card 103621040 "水源魔兽" (Follower, clan=吸血鬼, cost=6, atk=4, life=6, rarity=2):
    clash:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（6/8）；进化后保留“交战时给予敌方全部随从1点伤害”。
**原文描述**
进化后 6/8：交战时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 103611060 《傲慢的恶魔》
**PyAST**
```
card 103611060 "傲慢的恶魔" (Follower, clan=吸血鬼, cost=6, atk=3, life=7, rarity=1):
    turn_end turn=Self:
        deal 2 damage to self:leader
        buff $self +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（5/9）；进化后保留“自己的回合结束时，给予自己主战者2点伤害并自身获得+2/+0”。
**原文描述**
进化后 5/9：自己的回合结束时，给予自己的主战者2点伤害并获得+2/+0效果。
**结论**
通过

---

### 103731030 《英灵神殿上将》
**PyAST**
```
card 103731030 "英灵神殿上将" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +3/+3
        grant_keyword rush to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 103041020 《撒哈利尔》
**PyAST**
```
card 103041020 "撒哈利尔" (Follower, clan=中立, cost=7, atk=4, life=4, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 中立
        move $selected to Board
        grant_keyword rush to $selected
        grant_ability to $selected:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；进化后无额外卡面效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 103111060 《森之巨灵》
**PyAST**
```
card 103111060 "森之巨灵" (Follower, clan=精灵, cost=7, atk=1, life=7, rarity=1):
    keywords: [ward]
    fanfare:
        buff $self +(count(self:hand All) - 1)/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/9）；进化后保留“守护”。
**原文描述**
进化后 3/9：守护
**结论**
通过

---

### 103521040 《冥守战士·卡穆拉》
**PyAST**
```
card 103521040 "冥守战士·卡穆拉" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=2):
    keywords: [ward]
    last_words:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        restore prop:Attack($selected) life to self:leader
        destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后保留“守护”与“谢幕曲：随机破坏1个攻击力最高的敌方随从，并回复自己主战者等同于该随从攻击力的生命值”。
**原文描述**
进化后 6/7：守护 
谢幕曲 破坏1个攻击力最高的敌方随从（如果攻击力最高的随从为复数时，则会随机在其中选择1个）。并回复自己的主战者与「该随从的攻击力」等量的生命值。
**结论**
通过

---

### 103641010 《鲜血女帝》
**PyAST**
```
card 103641010 "鲜血女帝" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    fanfare:
        deal 2 damage to opponent:board<Follower> All
    on_destroy on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后保留“每当敌方随从被破坏时，给予敌方主战者1点伤害”。
**原文描述**
进化后 6/7：每当敌方的随从被破坏时，给予敌方的主战者1点伤害。
**结论**
通过

---

### 103631020 《冰剑的战魔》
**PyAST**
```
card 103631020 "冰剑的战魔" (Follower, clan=吸血鬼, cost=7, atk=5, life=7, rarity=3):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            draw 1
```
**真实效果**
进化后身材为标准 +2/+2（7/9）；进化后保留“突进”与“自己回合中攻击并破坏敌方随从且自身未破坏时抽取1张卡牌”。
**原文描述**
进化后 7/9：突进 
自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会抽取1张卡牌。
**结论**
通过

---

### 103731020 《煌角战士·萨莉沙》
**PyAST**
```
card 103731020 "煌角战士·萨莉沙" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=3):
    keywords: [rush]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后保留“突进”与“自身单次受到的伤害上限为3”。
**原文描述**
进化后 7/7：突进 
这个随从单次受到的伤害上限为3。
**结论**
通过

---

### 103711040 《集魂师》
**PyAST**
```
card 103711040 "集魂师" (Follower, clan=主教, cost=7, atk=4, life=3, rarity=1):
    fanfare:
        summon 1 #900714030
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 103141010 《远古之森的白狼》
**PyAST**
```
card 103141010 "远古之森的白狼" (Follower, clan=精灵, cost=8, atk=4, life=4, rarity=4):
    keywords: [rush]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                discover 1 from self:deck<Follower> sort=BaseCost-desc Random(1) offer=1 to Hand where (has clan 精灵 and base_card_id != 103141010)
                set_cost $created to 0
                lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；进化后保留“突进”与“谢幕曲：下个自己回合开始时从牌堆随机检索1张费用最高的精灵卡（远古之森的白狼除外）并使其费用变为0”。
**原文描述**
进化后 6/6：突进 
谢幕曲 下个自己的回合开始时，随机将1张费用最高的精灵卡（远古之森的白狼除外），由自己的牌堆抽取到手牌中，并使其费用转变为0。
**结论**
通过

---

### 103231030 《猎龙者》
**PyAST**
```
card 103231030 "猎龙者" (Follower, clan=皇家护卫, cost=8, atk=3, life=8, rarity=3):
    keywords: [rush, bane]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/10）；进化后保留“突进”、“必杀”与“攻击随从时给予敌方主战者等同于自身攻击力的伤害”。
**原文描述**
进化后 5/10：突进 
毁灭 
攻击时 如果攻击的目标为随从，则会给予敌方的主战者与「猎龙者的攻击力」等量的伤害。
**结论**
通过

---

### 103331020 《马纳历亚公主·安》
**PyAST**
```
card 103331020 "马纳历亚公主·安" (Follower, clan=巫师, cost=8, atk=3, life=3, evolved_attack=4, evolved_life=4, rarity=3):
    fanfare:
        summon 1 #103431020
        evolve $created
    strike if is Evolved:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 4/4（非标准 +1/+1）；进化后新增“在进化状态下，攻击时给予敌方全部随从1点伤害”。
**原文描述**
进化后 4/4：攻击时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 103431020 《马纳历亚龙人·古蕾娅》
**PyAST**
```
card 103431020 "马纳历亚龙人·古蕾娅" (Follower, clan=龙族, cost=8, atk=3, life=3, evolved_attack=4, evolved_life=4, rarity=3):
    fanfare:
        summon 1 #103331020
        evolve $created
    aura if is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为 4/4（非标准 +1/+1）；进化后新增“在进化状态下，获得1回合可进行2次攻击”。
**原文描述**
进化后 4/4：这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 103541010 《奈芙蒂斯》
**PyAST**
```
card 103541010 "奈芙蒂斯" (Follower, clan=死灵术士, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        move self:deck<Follower> RandomDistinctCost(prop:BoardSpace(self:leader)) where prop:BaseCardId != 103541010 to Board
        destroy $created
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后无额外卡面效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 103341010 《次元魔女·桃乐丝》
**PyAST**
```
card 103341010 "次元魔女·桃乐丝" (Follower, clan=巫师, cost=9, atk=5, life=5, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        banish self:hand All
        draw 5
        spellboost self:hand All by 5
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后无额外卡面效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 103441010 《帝国龙骑士》
**PyAST**
```
card 103441010 "帝国龙骑士" (Follower, clan=龙族, cost=9, atk=5, life=5, rarity=4):
    fanfare:
        counter X on $self = count(self:hand All)
        discard self:hand All
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后无额外卡面效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 103041010 《巴哈姆特》
**PyAST**
```
card 103041010 "巴哈姆特" (Follower, clan=中立, cost=10, atk=13, life=13, rarity=4):
    fanfare:
        destroy self:board<Follower> other All
        destroy opponent:board<Follower> All
        destroy self:board<Amulet> other All
        destroy opponent:board<Amulet> All
    turn_start turn=Self:
        if count(opponent:board<Follower> All) >= 2:
            grant_keyword cannot_attack_leaders to $self
        else:
            remove_keyword cannot_attack_leaders from $self
```
**真实效果**
进化后身材为标准 +2/+2（15/15）；进化后保留“如果敌方战场上的随从数为2个以上，则这个随从无法攻击敌方主战者”。
**原文描述**
进化后 15/15：如果敌方战场上的随从数为2个以上，则这个随从无法攻击敌方的主战者。
**结论**
通过
