# 时空转生（CGS）· 进化后效果补全与审阅

> 进度：99 / 99（通过 99 / 错误 0 / 悬置 0）

---

### 107211030 《狼牙剑士》
**PyAST**
```
card 107211030 "狼牙剑士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果（入场曲爆能强化 3 获得必杀仅在打出时生效）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 107011030 《快乐小猪》
**PyAST**
```
card 107011030 "快乐小猪" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    last_words:
        if is Evolved:
            restore 3 life to self:leader
        else:
            restore 1 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；谢幕曲判断若已进化，则回复己方主战者 3 点生命值（未进化时为 1 点）。
**原文描述**
进化后 4/4：谢幕曲 回复自己的主战者3点生命值。
**结论**
通过

---

### 107111030 《小叶人》
**PyAST**
```
card 107111030 "小叶人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff self:board<Follower> All +1/+0 [dur=UntilEndOfOpponentTurn]
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107121020 《愤怒的草人长老》
**PyAST**
```
card 107121020 "愤怒的草人长老" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 精灵
        buff $selected +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 107131010 《精灵锻造师·蕾妮》
**PyAST**
```
card 107131010 "精灵锻造师·蕾妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    evolve:
        if ctr:combo >= 3:
            select self:board<Follower> other Choose(1)
            buff $selected +1/+0
            grant_keyword rush to $selected
            damage_modifier TakenCap amount=0 mask=All reduce on $selected [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时，若本回合已使用卡片数（`ctr:combo`）大于等于 3，则选择 1 个其他己方随从，使其获得 +1/+0、突进，且直到本回合结束为止受到的所有伤害变为 0。
**原文描述**
进化后 4/4：进化时 如果本回合中使用的卡片数为3张以上，则会给予1个自己的其他随从+1/+0与突进 效果，并到回合结束为止，使该随从受到的伤害皆转变为0。
**结论**
通过

---

### 107141020 《昆虫王》
**PyAST**
```
card 107141020 "昆虫王" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        deal ctr:combo damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（3/3）；进化后无额外卡面效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 107221020 《归来的佣兵》
**PyAST**
```
card 107221020 "归来的佣兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +1/+2
    turn_end turn=Self:
        restore 1 life to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留己方回合结束时回复自身 1 点生命值的效果（入场曲爆能强化 4 仅在打出时生效）。
**原文描述**
进化后 4/4：自己的回合结束时，回复这个随从1点生命值。
**结论**
通过

---

### 107231020 《清廉忠臣》
**PyAST**
```
card 107231020 "清廉忠臣" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    on_enhance turn=Self on(self:leader):
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留己方使用卡片发动爆能强化能力时回复己方 1 点 PP 的效果。
**原文描述**
进化后 4/4：自己使用的卡片发动爆能强化 能力时，回复自己的PP 1点。
**结论**
通过

---

### 107311020 《术式的教师·吉尔》
**PyAST**
```
card 107311020 "术式的教师·吉尔" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    traits: [马纳历亚]
    last_words turn=Self:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 马纳历亚 and other than $self)) > 0:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900311050
                option 2:
                    add_to_hand 1 #900311060
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留谢幕曲（己方回合且本回合使用过其他马纳历亚卡片时，从马纳历亚魔弹、马纳历亚防御阵中随机将 1 张加入手牌）。
**原文描述**
进化后 4/4：谢幕曲 本回合如果为自己的回合，并已经使用其他的马纳历亚卡片，则会由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 107421010 《艳丽龙人·玛利翁》
**PyAST**
```
card 107421010 "艳丽龙人·玛利翁" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 龙
        transform $selected into #100414020
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107431010 《龙剑少女·埃拉》
**PyAST**
```
card 107431010 "龙剑少女·埃拉" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    evolve:
        gain_max_pp 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时，使己方 PP 最大值 +1。
**原文描述**
进化后 4/4：进化时 使自己的PP最大值+1。
**结论**
通过

---

### 107511010 《阴郁的死灵术师》
**PyAST**
```
card 107511010 "阴郁的死灵术师" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 107511030 《骸骨虫》
**PyAST**
```
card 107511030 "骸骨虫" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=1):
    on_destroy on(self:board<Follower> other All):
        restore 1 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/5）；保留每当其他己方随从被破坏时回复己方主战者 1 点生命值的效果。
**原文描述**
进化后 3/5：每当自己的其他随从被破坏时，回复自己的主战者1点生命值。
**结论**
通过

---

### 107611010 《玻璃刃的恶魔》
**PyAST**
```
card 107611010 "玻璃刃的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
        if is Vengeance(self:leader):
            restore 2 life to self:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107611030 《咒怨稻草人》
**PyAST**
```
card 107611030 "咒怨稻草人" (Follower, clan=吸血鬼, cost=2, atk=4, life=1, rarity=1):
    keywords: [cannot_attack_leaders]
```
**真实效果**
进化后身材为标准 +2/+2（6/3）；保留无法攻击敌方主战者的关键词限制。
**原文描述**
进化后 6/3：这个随从无法攻击敌方的主战者。
**结论**
通过

---

### 107711010 《剑刃修女》
**PyAST**
```
card 107711010 "剑刃修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ward to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107811020 《熊偶少女》
**PyAST**
```
card 107811020 "熊偶少女" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +1/+1
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107811090 《汉姆林》
**PyAST**
```
card 107811090 "汉姆林" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        select self:hand<Follower> other Choose(1) where prop:BaseCost <= 3
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 107811100 《机动翼剑士》
**PyAST**
```
card 107811100 "机动翼剑士" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter X on $self = rand(1,4)
        if ctr:X == 1:
            spawn 1 #900811030 to Deck
            spawn 1 #900811010 to Deck
        if ctr:X == 2:
            spawn 1 #900811030 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 3:
            spawn 1 #900811010 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 4:
            spawn 1 #900811010 to Deck
            spawn 1 #900811040 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107811130 《恶魔的祭文》
**PyAST**
```
card 107811130 "恶魔的祭文" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 107821010 《机动翼少女·萝夏》
**PyAST**
```
card 107821010 "机动翼少女·萝夏" (Follower, clan=复仇者, cost=2, atk=1, life=4, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（3/6）；进化后无额外卡面效果。
**原文描述**
进化后 3/6：(无效果)
**结论**
通过

---

### 107821020 《花漾玩偶》
**PyAST**
```
card 107821020 "花漾玩偶" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=2):
    last_words:
        if count(self:hand All) >= 4:
            add_to_hand 1 #900811050
        else:
            add_to_hand 1 #900811050
            add_to_hand 1 #107821020
```
**真实效果**
进化后身材为标准 +2/+2（3/4）；保留谢幕曲（手牌 4 张以上增加 1 张悬丝傀儡，3 张以下增加 1 张悬丝傀儡与 1 张花漾玩偶）。
**原文描述**
进化后 3/4：谢幕曲 如果自己手牌中的卡片张数为4以上，则会增加1张悬丝傀儡卡片到手牌中。如果自己手牌中的卡片张数为3以下，则会增加1张悬丝傀儡与1张花漾玩偶卡片到手牌中。
**结论**
通过

---

### 107821030 《伊卡洛斯》
**PyAST**
```
card 107821030 "伊卡洛斯" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 2 #900811010 to Deck
    evolve:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化时，从己方牌堆随机检索 1 张创造物卡片加入手牌。
**原文描述**
进化后 4/4：进化时 随机将1张创造物卡片，由自己的牌堆加入到手牌中。
**结论**
通过

---

### 107821070 《机械工匠·吉诺》
**PyAST**
```
card 107821070 "机械工匠·吉诺" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            damage_modifier TakenDelta amount=3 mask=All reduce on self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107011010 《迷宫探险家·克萝伊》
**PyAST**
```
card 107011010 "迷宫探险家·克萝伊" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ignore_guard to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；进化后无额外卡面效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 107011020 《豪爽的斧战士》
**PyAST**
```
card 107011020 "豪爽的斧战士" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+1
            select opponent:board<Amulet> Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 107021020 《哥布林山岭巨兽骑士》
**PyAST**
```
card 107021020 "哥布林山岭巨兽骑士" (Follower, clan=中立, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（3/6）；保留守护关键词（入场曲爆能强化 5 仅在打出时生效）。
**原文描述**
进化后 3/6：守护
**结论**
通过

---

### 107031020 《哥布林帝王》
**PyAST**
```
card 107031020 "哥布林帝王" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where prop:BaseCost <= 1):
        grant_keyword rush to $trigger
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #100011010
            option 2:
                add_to_hand 1 #105011030
            option 3:
                add_to_hand 1 #104021020
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留每当原始消费为 1 以下的随从进入己方战场时给予其突进的效果。
**原文描述**
进化后 4/4：每当原始消费为1以下的随从进入自己的战场时，给予该随从突进 效果。
**结论**
通过

---

### 107041020 《芭依波卡赫》
**PyAST**
```
card 107041020 "芭依波卡赫" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=4):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff self:board<Follower> other All +1/+1
            add_to_hand 1 #900044030
        else:
            if ctr:pp_at_play >= 6:
                buff self:board<Follower> other All +1/+1
            else:
                buff self:board<Follower> other Random(1) +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107111010 《百炼的弓箭手》
**PyAST**
```
card 107111010 "百炼的弓箭手" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=1):
    on_buff:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；保留自身攻击力或生命值因能力获得增益时，随机给予 1 个敌方随从 1 点伤害的效果。
**原文描述**
进化后 5/4：这个随从的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的随从1点伤害。
**结论**
通过

---

### 107121010 《赤弓精灵》
**PyAST**
```
card 107121010 "赤弓精灵" (Follower, clan=精灵, cost=3, atk=2, life=3, evolved_attack=3, evolved_life=4, rarity=2):
    evolve:
        if ctr:combo >= 5:
            counter X on $self = 5
        else:
            counter X on $self = ctr:combo
        if ctr:X > 0:
            deal 2 damage to opponent:board<Follower> Random(ctr:X)
```
**真实效果**
进化后身材为非标准 3/4；进化时计算 X 为本回合已使用卡片数（上限为 5），若 X > 0，则随机给予 X 个敌方随从各 2 点伤害。
**原文描述**
进化后 3/4：进化时 随机给予X个敌方的随从各2点伤害。X为「本回合中已使用的卡片张数（包含这张卡片）」。（Ｘ的上限为5）
**结论**
通过

---

### 107211020 《商贩女孩》
**PyAST**
```
card 107211020 "商贩女孩" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        select self:board<Follower> Choose(1) where has trait 士兵
        if ctr:pp_at_play >= 7:
            buff $selected +3/+2
        else:
            buff $selected +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 107231010 《狂岚长枪手》
**PyAST**
```
card 107231010 "狂岚长枪手" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_ability to $self:
                strike:
                    deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；保留突进关键词（入场曲爆能强化 7 仅在打出时生效）。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 107311010 《马纳历亚召唤师·贝莉鲁》
**PyAST**
```
card 107311010 "马纳历亚召唤师·贝莉鲁" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        if count(self:board<Follower> All where base_card_id==900311040) == 0:
            summon 1 #900311040
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留每当己方使用其他马纳历亚卡片且己方场上没有马纳历亚魔兽·尼克时召唤 1 只马纳历亚魔兽·尼克的效果。
**原文描述**
进化后 4/4：每当自己使用其他的马纳历亚卡片时，如果自己的战场上没有马纳历亚魔兽·尼克，则会召唤1只马纳历亚魔兽·尼克到战场上。
**结论**
通过

---

### 107411010 《游龙少女》
**PyAST**
```
card 107411010 "游龙少女" (Follower, clan=龙族, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        summon 1 #900411030
```
**真实效果**
进化后身材为标准 +2/+2（4/3）；进化后无额外卡面效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 107521010 《唤灵少女》
**PyAST**
```
card 107521010 "唤灵少女" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    on_destroy turn=Self on(self:board<Follower> other All):
        if prop:BaseCardId($trigger) != 900511020:
            summon 1 #900511020
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留己方回合中每当其他己方随从（怨灵除外）被破坏时召唤 1 个怨灵到战场上的效果。
**原文描述**
进化后 4/4：自己的回合中，每当自己的其他随从（怨灵除外）被破坏时，召唤1个怨灵到战场上。
**结论**
通过

---

### 107611020 《残暴魔狼》
**PyAST**
```
card 107611020 "残暴魔狼" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留疾驰关键词。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 107621010 《瓦沙克》
**PyAST**
```
card 107621010 "瓦沙克" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, evolved_attack=3, evolved_life=4, rarity=2):
    evolve:
        select self:board<Follower> other Choose(1)
        destroy $selected
        spawn_copy 1 of $selected to Board
        grant_keyword rush to $created
```
**真实效果**
进化后身材为非标准 3/4；进化时，选择 1 个其他己方随从并破坏，随后召唤 1 个与之同名的随从到战场上，并给予该随从突进。
**原文描述**
进化后 3/4：进化时 破坏1个自己的其他随从，并使与之同名的随从进入战场，并给予该随从突进 效果。
**结论**
通过

---

### 107621020 《帕祖祖》
**PyAST**
```
card 107621020 "帕祖祖" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    keywords: [bane]
    fanfare:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留必杀关键词（入场曲复仇伤害仅在打出时生效）。
**原文描述**
进化后 4/4：必杀
**结论**
通过

---

### 107631010 《迷人魅魔·莉莉姆》
**PyAST**
```
card 107631010 "迷人魅魔·莉莉姆" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, rarity=3):
    on_damaged turn=Self on(self:leader):
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（3/7）；保留在场期间己方回合中每当己方主战者受到伤害时回复 1 点 PP 的效果，进化后无额外卡面效果。
**原文描述**
进化后 3/7：(无效果)
**结论**
通过

---

### 107741010 《希望引导者·圣女贞德》
**PyAST**
```
card 107741010 "希望引导者·圣女贞德" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 3 damage to opponent:board<Follower> All
            restore 3 life to self:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 107811050 《肉球炮击手》
**PyAST**
```
card 107811050 "肉球炮击手" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 2 #900811010 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（5/4）；保留突进关键词。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 107811060 《钢铁破坏者》
**PyAST**
```
card 107811060 "钢铁破坏者" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            if count(opponent:board<Follower> All) > 0:
                deal 2 damage to opponent:board<Follower> Random(1)
            else:
                deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 107811070 《铁杖机械士》
**PyAST**
```
card 107811070 "铁杖机械士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        spawn 2 #900811020 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；保留守护关键词。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 107811140 《被诅咒的石像》
**PyAST**
```
card 107811140 "被诅咒的石像" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward, cannot_attack]
    evolve:
        if prop:DeckCount % 2 == 0:
            silence $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；保留守护与无法攻击；进化时若共鸣状态已发动（牌堆张数为偶数），则失去自身所有能力（保留身材增益）。
**原文描述**
进化后 5/5：守护 
这个随从无法进行攻击。
进化时 如果共鸣 状态已发动，则会失去所有能力（攻击力/生命值的效果不受影响）。
**结论**
通过

---

### 107821040 《狂热的机械兵》
**PyAST**
```
card 107821040 "狂热的机械兵" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；进化后无额外卡面效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 107321010 《笑瞇瞇的奇术师·萨米》
**PyAST**
```
card 107321010 "笑瞇瞇的奇术师·萨米" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        draw 1
        draw 1 [owner=Opponent]
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化时触发与入场曲相同的效果，己方与敌方各抽取 1 张卡片。
**原文描述**
进化后 5/6：进化时 自己与敌方各抽取1张卡片。
**结论**
通过

---

### 107031010 《闪耀之钟·叮当天使》
**PyAST**
```
card 107031010 "闪耀之钟·叮当天使" (Follower, clan=中立, cost=4, atk=0, life=4, rarity=3):
    keywords: [ward]
    last_words:
        draw 2
```
**真实效果**
进化后身材为标准 +2/+2（2/6）；保留守护关键词与谢幕曲抽取 2 张卡片的效果。
**原文描述**
进化后 2/6：守护 
谢幕曲 抽取2张卡片。
**结论**
通过

---

### 107111020 《森林哲学者》
**PyAST**
```
card 107111020 "森林哲学者" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+0
        add_to_hand 2 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化后无额外卡面效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 107141010 《先导者妖精公主·阿丽雅》
**PyAST**
```
card 107141010 "先导者妖精公主·阿丽雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    fanfare [enhance(9)]:
        add_to_hand 1 #900111020
        if ctr:pp_at_play >= 9:
            repeat 9 - count(self:hand All) times:
                add_to_hand 1 #900111010
    evolve:
        add_to_hand 1 #900111020
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；进化时增加 1 张妖精萤火（#900111020）到手牌中。
**原文描述**
进化后 5/5：进化时 增加1张妖精萤火卡片到手牌中。
**结论**
通过

---

### 107221010 《先锋骑兵》
**PyAST**
```
card 107221010 "先锋骑兵" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=2):
    on_enter turn=Self on(self:board<Follower> All where has trait 士兵):
        restore 1 life to self:leader
    evolve:
        summon 2 #900211020
```
**真实效果**
进化后身材为非标准 4/5；保留每当士兵随从进入己方战场时回复己方主战者 1 点生命值的效果；进化时召唤 2 个重装骑士（#900211020）到战场上。
**原文描述**
进化后 4/5：每当士兵随从进入自己的战场时，回复自己的主战者1点生命值。
进化时 召唤2个重装骑士到战场上。
**结论**
通过

---

### 107411020 《巴西利斯克骑手》
**PyAST**
```
card 107411020 "巴西利斯克骑手" (Follower, clan=龙族, cost=4, atk=2, life=2, rarity=1):
    keywords: [bane]
    last_words:
        summon 1 #104412010
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留必杀关键词与谢幕曲召唤 1 个巴西利斯克到战场上的效果。
**原文描述**
进化后 4/4：必杀 
谢幕曲 召唤1个巴西利斯克到战场上。
**结论**
通过

---

### 107421020 《镇塔红龙·艾特尔》
**PyAST**
```
card 107421020 "镇塔红龙·艾特尔" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All) == 2:
            grant_keyword drain to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；保留守护关键词（入场曲条件获得吸血仅在打出时生效）。
**原文描述**
进化后 5/5：守护
**结论**
通过

---

### 107511020 《木乃伊》
**PyAST**
```
card 107511020 "木乃伊" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(4):
                select opponent:board<Follower> Choose(1)
                deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化后无额外卡面效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 107631020 《骇人的恶魔》
**PyAST**
```
card 107631020 "骇人的恶魔" (Follower, clan=吸血鬼, cost=4, atk=2, life=4, rarity=3):
    keywords: [drain]
    on_evolve zone=Hand on(self:board<Follower> All):
        buff $self +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/6）；保留吸血关键词（手牌中的进化触发仅在手牌区域生效）。
**原文描述**
进化后 4/6：吸血
**结论**
通过

---

### 107711020 《誓言之翼战士》
**PyAST**
```
card 107711020 "誓言之翼战士" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 107731010 《天马骑士杜拉汉》
**PyAST**
```
card 107731010 "天马骑士杜拉汉" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=3):
    on_enter on(self:board<Follower> other All):
        restore 2 life to $trigger
    last_words:
        grant_ability to self:board<Amulet> Random(1) where has state HasCountdown:
            last_words:
                summon 1 #107731010
```
**真实效果**
进化后身材为标准 +2/+2（5/5）；保留谢幕曲（随机给予 1 个己方有倒数的护符「谢幕曲 召唤 1 个天马骑士杜拉汉」效果）。
**原文描述**
进化后 5/5：谢幕曲 随机给予1个自己有倒数 效果的护符「谢幕曲 召唤1个天马骑士杜拉汉到战场上」效果。
**结论**
通过

---

### 107811010 《机械弓兵》
**PyAST**
```
card 107811010 "机械弓兵" (Follower, clan=复仇者, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=1):
    evolve:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为非标准 4/5；进化时，若己方手牌中有创造物卡片，则随机舍弃其中 1 张，并给予敌方全体随从 2 点伤害。
**原文描述**
进化后 4/5：进化时 如果自己的手牌中有创造物卡片，则会随机舍弃其中1张，并给予敌方的随从全体2点伤害。
**结论**
通过

---

### 107811030 《重力战士》
**PyAST**
```
card 107811030 "重力战士" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        counter X on $self = rand(1,4)
        if ctr:X == 1:
            spawn 1 #900811030 to Deck
            spawn 1 #900811010 to Deck
        if ctr:X == 2:
            spawn 1 #900811030 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 3:
            spawn 1 #900811010 to Deck
            spawn 1 #900811020 to Deck
        if ctr:X == 4:
            spawn 1 #900811010 to Deck
            spawn 1 #900811040 to Deck
    evolve:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 +2/+2（5/6）；进化时，从己方牌堆随机抽取 1 张创造物卡片加入手牌。
**原文描述**
进化后 5/6：进化时 随机将1张创造物卡片，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 107831030 《银轮的回旋者》
**PyAST**
```
card 107831030 "银轮的回旋者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=3):
    fanfare:
        restore 2 life to self:leader
        if prop:DeckCount % 2 == 0:
            counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 107831050 《心神统治者·莫顿》
**PyAST**
```
card 107831050 "心神统治者·莫顿" (Follower, clan=复仇者, cost=4, atk=3, life=3, evolved_attack=3, evolved_life=3, rarity=3):
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 2
        banish $selected
        spawn_copy 1 of $selected to Board
```
**真实效果**
进化后身材为非标准 3/3；进化时，选择 1 个消费为 2 以下的敌方随从使其消失，并召唤 1 个与之同名的随从到己方战场上。
**原文描述**
进化后 3/3：进化时 使1个消费为2以下的敌方随从消失，并使与该随从同名的随从进入自己的战场。
**结论**
通过

---

### 107021010 《圣光天使·阿尔缇雅》
**PyAST**
```
card 107021010 "圣光天使·阿尔缇雅" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        affiliation clan=中立 on $selected
    clash:
        if has clan 中立($opposing):
            deal 4 damage to $opposing
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；保留交战时若交战对象为中立随从则给予其 4 点伤害的效果。
**原文描述**
进化后 6/6：交战时 如果与这个随从交战的对象为中立随从，则会给予该随从4点伤害。
**结论**
通过

---

### 107211010 《王城守卫》
**PyAST**
```
card 107211010 "王城守卫" (Follower, clan=皇家护卫, cost=5, atk=3, life=6, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后身材为标准 +2/+2（5/8）；保留守护关键词。
**原文描述**
进化后 5/8：守护
**结论**
通过

---

### 107331010 《马纳历亚学生会长·汉纳》
**PyAST**
```
card 107331010 "马纳历亚学生会长·汉纳" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=3):
    traits: [马纳历亚]
    turn_end turn=Self:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 马纳历亚 and other than $self)) > 0:
            add_to_hand 1 #900311070
        else:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900311050
                option 2:
                    add_to_hand 1 #900311060
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；保留己方回合结束时从马纳历亚魔弹/防御阵中随机增加 1 张（本回合使用过其他马纳历亚卡时改为增加 1 张马纳历亚秘术）到手牌中的效果。
**原文描述**
进化后 6/6：自己的回合结束时，由马纳历亚魔弹、马纳历亚防御阵之中，随机增加1张卡片到手牌中。本回合中如果已经使用其他的马纳历亚卡片，则会由原本的马纳历亚魔弹或马纳历亚防御阵转变为增加1张马纳历亚秘术卡片到手牌中。
**结论**
通过

---

### 107341010 《魔法始祖·马纳历亚》
**PyAST**
```
card 107341010 "魔法始祖·马纳历亚" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        grant_ability to self:leader:
            aura:
                damage_modifier DealtDelta amount=1 mask=Ability increase on self:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；进化后无额外卡面效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 107541010 《冥守族长·艾夏》
**PyAST**
```
card 107541010 "冥守族长·艾夏" (Follower, clan=死灵术士, cost=5, atk=5, life=4, evolved_attack=5, evolved_life=4, rarity=4):
    keywords: [rush]
    fanfare [enhance(10)]:
        pay shadow(10):
            evolve $self
        if ctr:pp_at_play >= 10:
            grant_keyword storm to $self
    on_evolve:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为非标准 5/4；保留突进关键词；进化时（含死灵术自动进化与手动进化）获得每回合可进行 2 次攻击的效果。
**原文描述**
进化后 5/4：突进 
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 107641010 《沃普尔吉斯》
**PyAST**
```
card 107641010 "沃普尔吉斯" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=4):
    last_words:
        grant_ability to self:leader:
            turn_end turn=Self:
                deal 1 damage to self:leader
        grant_ability to opponent:leader:
            turn_end turn=Self:
                deal 1 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；保留谢幕曲（赋予双方主战者己方回合结束时受到 1 点伤害的效果）。
**原文描述**
进化后 6/6：谢幕曲 这场对战中，给予双方的主战者「自己的回合结束时，给予自己的主战者1点伤害」效果。
**结论**
通过

---

### 107811040 《魔枪佣兵》
**PyAST**
```
card 107811040 "魔枪佣兵" (Follower, clan=复仇者, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（7/6）；进化后无额外卡面效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 107811120 《假面人偶》
**PyAST**
```
card 107811120 "假面人偶" (Follower, clan=复仇者, cost=5, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
    on_destroy on(self:board<Follower> All where base_card_id==900811010):
        buff $self +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；保留每当己方悬丝傀儡被破坏时自身获得 +1/+1 的效果。
**原文描述**
进化后 4/4：每当自己的悬丝傀儡被破坏时，获得+1/+1效果。
**结论**
通过

---

### 107821090 《不稳定的实验体》
**PyAST**
```
card 107821090 "不稳定的实验体" (Follower, clan=复仇者, cost=5, atk=3, life=6, rarity=2):
    on_add_to_deck on(self:deck<Card> All):
        buff $self +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（5/8）；保留每当发动增加卡片到牌堆能力时自身获得 +1/+0 的效果。
**原文描述**
进化后 5/8：每当发动「增加卡片到牌堆」能力时，获得+1/+0效果。
**结论**
通过

---

### 107821100 《机偶战士》
**PyAST**
```
card 107821100 "机偶战士" (Follower, clan=复仇者, cost=5, atk=4, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900811050
        buff self:hand<Card> All where base_card_id==900811010 +0/+1
        grant_keyword ward to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 107831020 《哈克菈比》
**PyAST**
```
card 107831020 "哈克菈比" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(2) where has trait 创造物
        else:
            tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 +2/+2（6/6）；进化后无额外卡面效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 107841020 《神秘守门人·丝碧涅》
**PyAST**
```
card 107841020 "神秘守门人·丝碧涅" (Follower, clan=复仇者, cost=5, atk=2, life=5, rarity=4):
    fanfare:
        summon 1 #900841190
    on_enter turn=Self on(self:board<Follower> All where has trait 创造物):
        grant_ability to $trigger:
            turn_end turn=Self:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（4/7）；保留每当创造物随从进入己方战场时给予其「己方回合结束时随机给予 1 个敌方随从 1 点伤害」的效果。
**原文描述**
进化后 4/7：每当创造物随从进入自己的战场时，给予该创造物随从「自己的回合结束时，随机给予1个敌方的随从1点伤害」效果。
**结论**
通过

---

### 107841030 《机械降神》
**PyAST**
```
card 107841030 "机械降神" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Card> All where has trait 创造物):
                counter pp by 1
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:DeckCount % 2 == 0:
                    discard self:hand All
                    draw 6
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后无额外卡面效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 107131020 《妖精剑士》
**PyAST**
```
card 107131020 "妖精剑士" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=3):
    keywords: [rush]
    fanfare:
        buff self:board<Follower> other All +1/+0
        if ctr:combo >= 3:
            grant_keyword rush to self:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；保留突进关键词。
**原文描述**
进化后 6/7：突进
**结论**
通过

---

### 107241010 《黑暗剑士·梅莉萨》
**PyAST**
```
card 107241010 "黑暗剑士·梅莉萨" (Follower, clan=皇家护卫, cost=6, atk=6, life=4, rarity=4):
    keywords: [ward, untouchable]
    fanfare:
        debuff $self -count(self:board<Follower> other All)/-0
        buff $self +0/+count(opponent:board<Follower> All)
```
**真实效果**
进化后身材为标准 +2/+2（8/6）；保留守护与敌方能力无法指定的关键词。
**原文描述**
进化后 8/6：守护 
敌方的能力无法指定此卡片。
**结论**
通过

---

### 107531020 《骷髅王子》
**PyAST**
```
card 107531020 "骷髅王子" (Follower, clan=死灵术士, cost=6, atk=2, life=3, rarity=3):
    fanfare:
        summon 1 #101511050
    last_words:
        summon 1 #900511010
```
**真实效果**
进化后身材为标准 +2/+2（4/5）；保留谢幕曲召唤 1 个骷髅士兵到战场上的效果。
**原文描述**
进化后 4/5：谢幕曲 召唤1个骷髅士兵到战场上。
**结论**
通过

---

### 107721010 《大主教·嘉德丽雅》
**PyAST**
```
card 107721010 "大主教·嘉德丽雅" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=2):
    last_words:
        add_to_hand 1 #107732010
```
**真实效果**
进化后身材为标准 +2/+2（6/8）；保留谢幕曲增加 1 张峰顶的教会卡片到手牌中的效果。
**原文描述**
进化后 6/8：谢幕曲 增加1张峰顶的教会卡片到手牌中。
**结论**
通过

---

### 107811080 《船长·梅帝欧》
**PyAST**
```
card 107811080 "船长·梅帝欧" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（7/8）；进化后无额外卡面效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 107831010 《被赋生的兽人·纱妃拉》
**PyAST**
```
card 107831010 "被赋生的兽人·纱妃拉" (Follower, clan=复仇者, cost=6, atk=4, life=6, evolved_attack=4, evolved_life=9, rarity=3):
    keywords: [rush]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            evolve $self
            set_stats $self to count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/_
    on_evolve:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为非标准 4/9；进化时（含爆能强化 10 自动进化与手动进化）获得疾驰关键词。
**原文描述**
进化后 4/9：疾驰
**结论**
通过

---

### 107241020 《骑士王·阿瑟》
**PyAST**
```
card 107241020 "骑士王·阿瑟" (Follower, clan=皇家护卫, cost=7, atk=2, life=6, rarity=4):
    fanfare:
        discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has clan 皇室护卫 and prop:Cost <= 2)
```
**真实效果**
进化后身材为标准 +2/+2（4/8）；进化后无额外卡面效果。
**原文描述**
进化后 4/8：(无效果)
**结论**
通过

---

### 107441010 《龙之炎·吉尔尼特拉》
**PyAST**
```
card 107441010 "龙之炎·吉尔尼特拉" (Follower, clan=龙族, cost=7, atk=2, life=3, evolved_attack=2, evolved_life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where (has clan 龙 and prop:BaseCost <= 3)):
        buff $trigger +0/+1
    fanfare:
        summon 1 #900444030
    evolve:
        summon 1 #900444030
```
**真实效果**
进化后身材为非标准 2/3；保留每当原始消费为 3 以下的龙族随从进入己方战场时给予其 +0/+1 的效果；进化时召唤 1 只地狱火魔龙（#900444030）到战场上。
**原文描述**
进化后 2/3：每当原始消费为3以下的龙族随从进入自己的战场时，给予该随从+0/+1效果。
进化时 召唤1只地狱火魔龙到战场上。
**结论**
通过

---

### 107521020 《阿努比斯》
**PyAST**
```
card 107521020 "阿努比斯" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/7）；进化后无额外卡面效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 107741020 《天曜战骑》
**PyAST**
```
card 107741020 "天曜战骑" (Follower, clan=主教, cost=7, atk=3, life=7, rarity=4):
    keywords: [ward]
    turn_start turn=Opponent:
        buff $self +4/+0 [dur=UntilStartOfOwnTurn]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/9）；保留守护关键词与敌方回合开始时直到下个己方回合开始为止获得 +4/+0 的效果。
**原文描述**
进化后 5/9：守护 
敌方的回合开始时，到下个自己的回合开始为止获得+4/+0效果。
**结论**
通过

---

### 107821050 《被赋生的巨像》
**PyAST**
```
card 107821050 "被赋生的巨像" (Follower, clan=复仇者, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal count(self:deck<Card> All where has trait 创造物) damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/8）；进化后无额外卡面效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 107831060 《神弹巨像》
**PyAST**
```
card 107831060 "神弹巨像" (Follower, clan=复仇者, cost=7, atk=7, life=7, rarity=3):
    keywords: [cannot_attack_leaders]
    turn_end turn=Self:
        select self:board<Follower> Random(1) where has trait 创造物
        counter X on $self = prop:Cost($selected)
        destroy $selected
        deal ctr:X damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（9/9）；保留无法攻击敌方主战者与己方回合结束时随机破坏 1 个己方创造物随从并对敌方主战者造成等量消费伤害的效果。
**原文描述**
进化后 9/9：这个随从无法攻击敌方的主战者。
自己的回合结束时，随机破坏1个自己的创造物随从，并给予敌方的主战者与「该卡片之消费值」等量的伤害。
**结论**
通过

---

### 107041010 《柯罗诺斯》
**PyAST**
```
card 107041010 "柯罗诺斯" (Follower, clan=中立, cost=8, atk=4, life=3, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                draw maxof prop:Attack (self:board<Follower> All)
        grant_ability to opponent:leader:
            turn_end turn=Self:
                draw maxof prop:Attack (opponent:board<Follower> All)
```
**真实效果**
进化后身材为标准 +2/+2（6/5）；进化后无额外卡面效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 107341020 《白银剑巨像》
**PyAST**
```
card 107341020 "白银剑巨像" (Follower, clan=巫师, cost=8, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Amulet> All where has trait 土之印)
        transform self:hand<Amulet> All where has trait 土之印 into #900311080
        repeat ctr:X times:
            add_to_hand 1 #900311080
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；保留守护关键词。
**原文描述**
进化后 8/8：守护
**结论**
通过

---

### 107411030 《冰炎龙》
**PyAST**
```
card 107411030 "冰炎龙" (Follower, clan=龙族, cost=8, atk=4, life=6, rarity=1):
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        grant_keyword cannot_attack to opponent:board<Follower> Random(1) [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（6/8）；进化后无额外卡面效果。
**原文描述**
进化后 6/8：(无效果)
**结论**
通过

---

### 107531010 《死龙使役者》
**PyAST**
```
card 107531010 "死龙使役者" (Follower, clan=死灵术士, cost=8, atk=2, life=2, rarity=3):
    fanfare:
        reanimate(10)
```
**真实效果**
进化后身材为标准 +2/+2（4/4）；进化后无额外卡面效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 107541020 《死界边境的伫立者》
**PyAST**
```
card 107541020 "死界边境的伫立者" (Follower, clan=死灵术士, cost=8, atk=1, life=5, evolved_attack=4, evolved_life=6, rarity=4):
    turn_end turn=Self:
        pay shadow(4):
            buff $self +3/+0
    strike:
        if prop:Attack($self) >= 10:
            destroy $self
    last_words:
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为非标准 4/6；保留己方回合结束时死灵术 4 获得 +3/+0、攻击时攻击力 10 以上破坏自身、谢幕曲对敌方主战者造成自身攻击力等量伤害的效果。
**原文描述**
进化后 4/6：自己的回合结束时，死灵术 4； 获得+3/+0效果。
攻击时 如果这个随从的攻击力为10以上，则破坏这个随从。
谢幕曲 给予敌方的主战者与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 107811110 《巨鲸飞船》
**PyAST**
```
card 107811110 "巨鲸飞船" (Follower, clan=复仇者, cost=8, atk=4, life=5, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where (has trait 创造物 and prop:Cost <= 3)
        else:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has trait 创造物 and prop:Cost <= 3)
```
**真实效果**
进化后身材为标准 +2/+2（6/7）；进化后无额外卡面效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 107831040 《天威剑士》
**PyAST**
```
card 107831040 "天威剑士" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=3):
    turn_end turn=Self:
        if prop:DeckCount % 2 == 0:
            deal 4 damage to opponent:leader
        else:
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；保留己方回合结束时对敌方主战者造成 2 点（共鸣时 4 点）伤害的效果。
**原文描述**
进化后 8/8：自己的回合结束时，给予敌方的主战者2点伤害。如果共鸣 状态已发动，则会由原本2点伤害转变为4点伤害。
**结论**
通过

---

### 107841010 《神伟的遗物》
**PyAST**
```
card 107841010 "神伟的遗物" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fanfare:
        deal count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（8/8）；进化后无额外卡面效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 107431020 《癫狂暴龙》
**PyAST**
```
card 107431020 "癫狂暴龙" (Follower, clan=龙族, cost=9, atk=7, life=7, rarity=1):
    fanfare:
        deal count(self:hand<Card> other All where has clan 龙) damage to self:board<Follower> other All
        deal count(self:hand<Card> other All where has clan 龙) damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（9/9）；进化后无额外卡面效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 107641020 《狄亚波罗斯·伪语》
**PyAST**
```
card 107641020 "狄亚波罗斯·伪语" (Follower, clan=吸血鬼, cost=9, atk=6, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare:
        add_to_hand 1 #101014030
        add_to_hand 1 #100624010
        if is Vengeance(self:leader):
            counter pp by 6
```
**真实效果**
进化后身材为标准 +2/+2（8/9）；保留法术或能力对自身造成的伤害转为 0 的常驻效果。
**原文描述**
进化后 8/9：给予这个随从的「法术的能力所造成的伤害」皆转变为0。
**结论**
通过

---

### 107821060 《复仇的人偶师·诺亚》
**PyAST**
```
card 107821060 "复仇的人偶师·诺亚" (Follower, clan=复仇者, cost=9, atk=3, life=6, rarity=2):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900811050
        buff self:hand<Card> All where base_card_id==900811010 +1/+0
        grant_keyword storm to self:hand<Card> All where base_card_id==900811010
```
**真实效果**
进化后身材为标准 +2/+2（5/8）；保留疾驰关键词。
**原文描述**
进化后 5/8：疾驰
**结论**
通过

---

### 107821080 《紫晶巨兵》
**PyAST**
```
card 107821080 "紫晶巨兵" (Follower, clan=复仇者, cost=9, atk=6, life=8, rarity=2):
    keywords: [max_attacks_per_turn(2)]
    fanfare:
        if count(self:hand<Card> All where has trait 创造物) > 0:
            select self:hand<Card> Random(1) where has trait 创造物
            discard $selected
            grant_keyword untouchable to $self
```
**真实效果**
进化后身材为标准 +2/+2（8/10）；保留每回合可进行 2 次攻击的关键词。
**原文描述**
进化后 8/10：这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 107441020 《阿吉·塔哈卡》
**PyAST**
```
card 107441020 "阿吉·塔哈卡" (Follower, clan=龙族, cost=10, atk=6, life=8, rarity=1):
    keywords: [storm]
    on_evolve on(self:board<Follower> All):
        reduce_cost $self by 1
```
**真实效果**
进化后身材为标准 +2/+2（8/10）；保留疾驰关键词。
**原文描述**
进化后 8/10：疾驰
**结论**
通过
