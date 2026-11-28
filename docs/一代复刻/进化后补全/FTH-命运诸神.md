# FTH 命运诸神 · 进化后效果补全与审阅

> 进度：87 / 87（通过 85 / 错误 2 / 悬置 0）

---

### 117121020 《碎击巨虫》
**PyAST**
```
card 117121020 "碎击巨虫" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff $self +2/+2
        if ctr:combo >= 5:
            buff $self +2/+2
            grant_keyword ward to $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 117221020 《武器商人·艾尔涅丝塔》
**PyAST**
```
card 117221020 "武器商人·艾尔涅丝塔" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:rally >= 10:
            add_to_hand 1 #900221010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 117321010 《魔猫奇术师》
**PyAST**
```
card 117321010 "魔猫奇术师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+1
            grant_ability to $self:
                last_words:
                    summon 2 #900312010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 117411020 《龙装枪术士》
**PyAST**
```
card 117411020 "龙装枪术士" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            deal 2 damage to $selected
            draw 1
            buff $self +2/+1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 117611020 《银箭狩猎者》
**PyAST**
```
card 117611020 "银箭狩猎者" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        buff self:board<Follower> Random(1) +1/+1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留谢幕曲：随机使 1 个自己的从者获得 +1/+1。
**原文描述**
进化后 3/4：谢幕曲 随机给予1个自己的从者+1/+1效果。
**结论**
通过

---

### 117811020 《机械技师》
**PyAST**
```
card 117811020 "机械技师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #900814010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留谢幕曲：将 1 张《典范转移》加入手牌。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 117341010 《愚者·琳库露》
**PyAST**
```
card 117341010 "愚者·琳库露" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    choice: #900344060
    choice: #900344070
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900344060 or base_card_id==900344070)
        spawn_copy 1 of $selected to Hand
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时回复自己 2 点 PP。
**原文描述**
进化后 4/4：进化时 回复自己的PP 2点。
**结论**
通过

---

### 117531020 《狂欢死灵法师》
**PyAST**
```
card 117531020 "狂欢死灵法师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    on_burial_rite turn=Self on(self:leader):
        draw 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            reanimate(10)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留「每当自己发动葬送时，抽取 1 张卡」效果。
**原文描述**
进化后 4/4：每当自己发动葬送 时，抽取1张卡片。
**结论**
通过

---

### 117631020 《讥讽的恶魔》
**PyAST**
```
card 117631020 "讥讽的恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        deal 1 damage to self:leader
    turn_start turn=Self:
        restore 2 life to self:leader
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
    on_damaged turn=Self on(self:leader) max=10 if $self is Evolved:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留回合结束时对己方主战者造成 1 点伤害、回合开始时回复己方主战者 2 点生命值，并新增进化后效果：己方回合中每当己方主战者受到伤害时，随机对 1 个敌方从者造成 3 点伤害（每回合最多 10 次）。
**原文描述**
进化后 4/4：自己的回合结束时，给予自己的主战者1点伤害。
自己的回合开始时，回复自己的主战者2点生命值。
自己的回合中，每当自己的主战者受到伤害时，随机给予1个敌方的从者3点伤害。1回合内的上限为10次。
**结论**
通过

---

### 117621020 《迅鞭小恶魔》
**PyAST**
```
card 117621020 "迅鞭小恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:wrath >= 7:
            buff $self +1/+4
            grant_keyword rush to $self
            grant_keyword drain to $self
        if ctr:pp_at_play >= 6:
            summon 1 #100611040
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117111020 《花绽弓箭手》
**PyAST**
```
card 117111020 "花绽弓箭手" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_accelerate turn=Self on(self:leader):
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留「每当自己发动激奏时，随机对 1 个敌方从者造成 2 点伤害」效果。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 117211030 《诚实的盗贼》
**PyAST**
```
card 117211030 "诚实的盗贼" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if ctr:rally >= 7:
            evolve $self
    last_words:
        add_to_hand 1 #900214030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲：将 1 张《黄金之靴》加入手牌。
**原文描述**
进化后 4/4：谢幕曲 增加1张黄金之靴卡片到手牌中。
**结论**
通过

---

### 117311010 《创物魔法师》
**PyAST**
```
card 117311010 "创物魔法师" (Follower, clan=巫师, cost=2, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
        else:
            pay earth_sigil(1):
                add_to_hand 1 #900314070
```
**真实效果**
进化后身材为 4/4（非标准身材，补齐 `evolved_attack=4, evolved_life=4`），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117421020 《大洋钓手》
**PyAST**
```
card 117421020 "大洋钓手" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:shadow<Card> history=DiscardedThisTurn Random(1)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117411010 《召水驭龙使》
**PyAST**
```
card 117411010 "召水驭龙使" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
        select self:hand Choose(1)
        discard $selected
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117411030 《热带铠鱼》
**PyAST**
```
card 117411030 "热带铠鱼" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=1):
    on_evolve on(self:board<Follower> other All):
        summon 1 #117411030
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #117411030
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留「当自己的其他从者进化时，召唤 1 只《热带铠鱼》到战场上」效果。
**原文描述**
进化后 3/4：自己的回合中，当自己的其他从者进化时，召唤1只热带铠鱼到战场上。
**结论**
通过

---

### 117521020 《幽灵女仆》
**PyAST**
```
card 117521020 "幽灵女仆" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            summon 1 #900511020
        if count(self:board<Amulet> All) >= 2:
            evolve $created
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117611010 《月下的狼人》
**PyAST**
```
card 117611010 "月下的狼人" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +0/+2
            grant_keyword ward to $self
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 117711020 《刚健的翼人》
**PyAST**
```
card 117711020 "刚健的翼人" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            restore count(self:board<Amulet> All) life to self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留【守护】关键词。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 117711030 《优雅的丽鸟》
**PyAST**
```
card 117711030 "优雅的丽鸟" (Follower, clan=主教, cost=2, atk=3, life=1, rarity=1):
    last_words:
        modes Random(pick=1):
            option 1:
                summon 1 #900711240
            option 2:
                summon 1 #900711250
```
**真实效果**
进化后身材为 5/3（标准 +2/+2）；保留谢幕曲：从《咏唱：召唤天马》与《咏唱：银翼祷告》中随机召唤 1 个到战场上。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 117821010 《巧猫调律师》
**PyAST**
```
card 117821010 "巧猫调律师" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    turn_end turn=Self:
        discover 1 from self:shadow<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:Cost == ctr:pp
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留回合结束时将 1 张与本局已被破坏且消费等于剩余 PP 的己方从者同名卡加入手牌效果。
**原文描述**
进化后 3/5：与进化前能力相同。
**结论**
通过

---

### 117811010 《持偶者》
**PyAST**
```
card 117811010 "持偶者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲：将 1 张《悬丝傀儡》加入手牌。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 117021010 《腾云巨灵》
**PyAST**
```
card 117021010 "腾云巨灵" (Follower, clan=中立, cost=2, atk=5, life=5, evolved_attack=5, evolved_life=5, rarity=2):
    keywords: [ward]
    turn_start turn=Self if not $self is Evolved:
        spawn 1 #117021010 to Deck
        banish $self
```
**真实效果**
进化后身材为 5/5（非标准身材，补齐 `evolved_attack=5, evolved_life=5`）；保留【守护】，且进化后不再于自己回合开始时洗回牌堆并消失。
**原文描述**
进化后 5/5：守护
**结论**
通过

---

### 117341030 《决意预言者·露妮》
**PyAST**
```
card 117341030 "决意预言者·露妮" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=4):
    fanfare:
        spellboost self:hand All by 1
        if ctr:spellboost >= 1:
            draw 1
        if ctr:spellboost >= 4:
            deal 3 damage to opponent:board<Follower> Random(1)
        if ctr:spellboost >= 7:
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
        if ctr:spellboost >= 10:
            add_to_hand 3 #117341030
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 117231020 《动乱商人·伊尔米斯娜》
**PyAST**
```
card 117231020 "动乱商人·伊尔米斯娜" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:rally >= 15:
            recover_ep 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All) damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时选择 1 个敌方从者，对其造成等同于己方场上从者数量的伤害。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者与「自己战场上的从者数」等量的伤害。
**结论**
通过

---

### 117831020 《界门的人造体·菈姿莉》
**PyAST**
```
card 117831020 "界门的人造体·菈姿莉" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where has clan 复仇者
            invoke_ability OnPlay on $created
    evolve:
        select self:board<Follower> +leader Choose(1)
        damage_modifier TakenCap amount=0 mask=All reduce on $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留【守护】；进化时选择己方主战者或 1 个己方从者，赋予其「下一次受到的伤害转变为 0」效果。
**原文描述**
进化后 4/4：守护 
进化时 给予自己的主战者或1个自己的从者「下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 117141010 《倒吊人·罗弗拉德》
**PyAST**
```
card 117141010 "倒吊人·罗弗拉德" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    keywords: [cannot_destroy]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 1 #900144070
            banish $self
    evolve:
        if ctr:combo >= 3:
            buff $self +3/+3
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留无法被能力破坏；进化时若本回合已使用的卡片数为 3 张以上，则获得 +3/+3。
**原文描述**
进化后 5/5：无法被能力破坏。
进化时 本回合中如果已经使用的卡片数为3张以上，则会获得+3/+3效果。
**结论**
通过

---

### 117441020 《恶极唤龙者》
**PyAST**
```
card 117441020 "恶极唤龙者" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=4):
    on_discard on($self):
        add_to_hand 1 #900441100
    keywords: [ward]
    fanfare:
        select self:hand Choose(1)
        discard $selected
        add_to_hand 1 #900441090
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留【守护】关键词。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 117731020 《传教司祭·萝蕾娜》
**PyAST**
```
card 117731020 "传教司祭·萝蕾娜" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    on_healed turn=Self on(self:leader) max=1:
        grant_keyword free_evolve to $self
    fanfare:
        add_to_hand 1 #900711270
    evolve:
        select opponent:board<Follower> Choose(1)
        deal maxof:Attack(self:board<Follower> All) damage to $selected
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时选择 1 个敌方从者，对其造成等同于己方从者最高攻击力的伤害。
**原文描述**
进化后 4/5：进化时 给予1个敌方的从者与「自己的从者之最高攻击力」等量的伤害。
**结论**
通过

---

### 117241010 《战车·奥辂昂》
**PyAST**
```
card 117241010 "战车·奥辂昂" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            transform $self into #900241050
    turn_end turn=Self:
        modes Random(pick=1):
            option 1:
                grant_keyword ward to $self
            option 2:
                summon 1 #900211010
            option 3:
                deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留己方回合结束时从「获得守护」「召唤 1 个骑士」「给予敌方主战者 2 点伤害」中随机发动 1 项的效果。
**原文描述**
进化后 5/5：自己的回合结束时，由「获得守护 效果」、「召唤1个骑士到战场上」、「给予敌方的主战者2点伤害」之中，随机发动1种能力。
**结论**
通过

---

### 117841010 《命运之轮·斯洛士》
**PyAST**
```
card 117841010 "命运之轮·斯洛士" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if prop:DeckCount % 2 == 0:
            summon 1 #900841140 [owner=Opponent]
            banish $self
    turn_start turn=Opponent:
        if prop:DeckCount % 2 == 0:
            buff $self +1/+1
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留敌方回合开始时若共鸣已发动则自身获得 +1/+1 并随机破坏 1 个敌方从者的效果。
**原文描述**
进化后 4/5：敌方的回合开始时，如果共鸣 状态已发动，则会获得+1/+1效果，并随机破坏1个敌方的从者。
**结论**
通过

---

### 117431010 《虐杀的龙人》
**PyAST**
```
card 117431010 "虐杀的龙人" (Follower, clan=龙族, cost=3, atk=2, life=8, evolved_attack=2, evolved_life=8, rarity=3):
    keywords: [bane]
    turn_start turn=Self:
        if not overflow:
            grant_keyword cannot_attack to $self
        else:
            remove_keyword cannot_attack from $self
    fanfare:
        banish self:deck<Card> All where prop:BaseCost % 2 == 1
    evolve:
        deal 4 damage to any:board<Follower> All
```
**真实效果**
进化后身材为 2/8（非标准身材，补齐 `evolved_attack=2, evolved_life=8`）；保留【必杀】与觉醒未发动时无法攻击；进化时对双方场上全部从者造成 4 点伤害。
**原文描述**
进化后 2/8：必杀 
如果觉醒 状态未发动，则无法进行攻击。
进化时 给予双方的从者全体4点伤害。（包含这个从者）
**结论**
通过

---

### 117721010 《圣柱巨龟》
**PyAST**
```
card 117721010 "圣柱巨龟" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Follower> Random(1) where (has clan 主教 and prop:Cost == 4)
            option 2:
                tutor self:deck<Amulet> Random(1) where (has clan 主教 and prop:Cost == 4)
```
**真实效果**
进化后身材为 3/6（标准 +2/+2）；保留【守护】关键词。
**原文描述**
进化后 3/6：守护
**结论**
通过

---

### 117741020 《破闇煌辉·萨莉沙》
**PyAST**
```
card 117741020 "破闇煌辉·萨莉沙" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=4):
    on_destroy on(self:board<Follower> All where has ward):
        buff $self +2/+2
    fanfare [enhance(6)]:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:pp_at_play >= 6:
            discover 1 from self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) offer=1 to Board where has ward
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留「每当自己拥有守护效果的从者被破坏时，自身获得 +2/+2」效果。
**原文描述**
进化后 4/4：每当自己「有守护 效果的从者」被破坏时，获得+2/+2效果。
**结论**
通过

---

### 117221010 《安宁的女王》
**PyAST**
```
card 117221010 "安宁的女王" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 5:
            summon 3 #900211070
        else:
            summon 1 #900211070
        if ctr:pp_at_play >= 10:
            buff self:board<Follower> All where base_card_id==900211110 +3/+3
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 117311020 《魔导书撰写者》
**PyAST**
```
card 117311020 "魔导书撰写者" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    last_words:
        add_to_hand 1 #100314010
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲：将 1 张《智慧之光》加入手牌。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 117421010 《日轮之龙》
**PyAST**
```
card 117421010 "日轮之龙" (Follower, clan=龙族, cost=3, atk=1, life=5, rarity=2):
    on_discard on($self):
        summon 1 #101411010
        if overflow:
            draw 1
    on_discard turn=Self on(self:leader):
        restore count($trigger) life to self:leader
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留「自己回合中每当自己舍弃手牌时，回复己方主战者等同于舍弃张数的生命值」效果。
**原文描述**
进化后 3/7：自己的回合中，每当自己舍弃手牌时，回复自己的主战者X点生命值。X为「舍弃的卡片张数」。
**结论**
通过

---

### 117511020 《灵魂鉴定师》
**PyAST**
```
card 117511020 "灵魂鉴定师" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 117621010 《暴虐的恶魔》
**PyAST**
```
card 117621010 "暴虐的恶魔" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        draw 1
        if is Vengeance(self:leader):
            deal 2 damage to opponent:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 117811030 《钢之猛虎》
**PyAST**
```
card 117811030 "钢之猛虎" (Follower, clan=复仇者, cost=3, atk=1, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        buff $self +distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物)/+0
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留【突进】关键词。
**原文描述**
进化后 3/7：突进
**结论**
通过

---

### 117441030 《绝对零度·菲琳》
**PyAST**
```
card 117441030 "绝对零度·菲琳" (Follower, clan=龙族, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
        add_to_hand 1 #900441040
    evolve:
        add_to_hand 1 #900441040
        set_cost $created to 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；进化时将 1 张《银冰吐息》加入手牌，并使其消费转变为 1。
**原文描述**
进化后 3/5：进化时 增加1张银冰吐息卡片到手牌中，并使其消费转变为1。
**结论**
通过

---

### 117641030 《芭力》
**PyAST**
```
card 117641030 "芭力" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=4):
    fuse: any:board All where (has clan 吸血鬼 and prop:BaseCost <= 3)
    fanfare:
        if ctr:fuse_count >= 3:
            draw 6 - count(self:hand All)
        if ctr:fuse_count >= 6:
            deal 6 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 117141030 《恒久的光辉·艾琳》
**PyAST**
```
card 117141030 "恒久的光辉·艾琳" (Follower, clan=精灵, cost=3, atk=1, life=5, rarity=4):
    on_accelerate turn=Self on(self:leader) max=1:
        restore 2 life to self:leader
        recover_ep 1
    evolve:
        tutor self:deck<Follower> Random(1) where has accelerate
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留「每当自己发动激奏时，回复己方主战者 2 点生命值并回复 1 点 EP（每回合限 1 次）」；进化时随机从牌堆检索 1 张带有激奏效果的从者卡加入手牌。
**原文描述**
进化后 3/7：当自己发动激奏 时，回复自己的主战者2点生命值，并回复自己的EP 1点。（每个自己的回合仅限发动1次）
进化时 随机将1张「有激奏 效果的从者卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 117041020 《天霸风神·斐兰》
**PyAST**
```
card 117041020 "天霸风神·斐兰" (Follower, clan=中立, cost=4, atk=1, life=1, rarity=4):
    turn_start zone=Deck turn=Self:
        if ctr:rally >= 10:
            invoke_self
    turn_end turn=Self:
        buff self:board<Follower> All +1/+1
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            buff $self +0/+2
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留己方回合结束时给予己方全体从者 +1/+1 的效果。
**原文描述**
进化后 3/3：自己的回合结束时，给予自己的从者全体+1/+1效果。
**结论**
通过

---

### 117841020 《次元支配者》
**PyAST**
```
card 117841020 "次元支配者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1)
        grant_ability to $selected:
            fanfare:
                counter pp by 2
    evolve:
        grant_ability to self:leader unique="117841020_leader":
            on_play on(self:hand<Follower> All) turn=Self max=1:
                counter pp by 1
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；进化时给予己方主战者「本局对战中，当自己使用从者卡时回复 1 点 PP（每回合限 1 次，不可重复叠加）」效果。
**原文描述**
进化后 6/5：进化时 这场对战中，给予自己的主战者「当自己使用从者卡时，回复自己的PP 1点（每个自己的回合仅限发动1次）」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 117231010 《静寂的元帅》
**PyAST**
```
card 117231010 "静寂的元帅" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=3):
    evolve:
        grant_ability to self:leader unique="117231010_leader":
            turn_end turn=Self:
                summon 1 #900211030
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；进化时给予己方主战者「本局对战中，自己回合结束时召唤 1 个《铁甲骑士》到战场上（不可重复叠加）」效果。
**原文描述**
进化后 5/6：进化时 这场对战中，给予自己的主战者「自己的回合结束时，召唤1个铁甲骑士到战场上」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 117331010 《魔导君临者》
**PyAST**
```
card 117331010 "魔导君临者" (Follower, clan=巫师, cost=4, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                summon 1 #900332010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            recover_ep 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时对 1 个敌方从者造成等同于「本局已消耗蓄积数」的伤害暂缺（引擎无累计消耗蓄积计数器）。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者与「本次对战中自己已消耗的蓄积数量」等量的伤害。
**结论**
错误（引擎缺口）：引擎缺少「本次对战中自己已消耗的蓄积数量」计数器，无法编写进化时伤害效果

---

### 117641020 《深渊之契·达尔霍德》
**PyAST**
```
card 117641020 "深渊之契·达尔霍德" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=4):
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        deal 3 damage to opponent:leader
    evolve:
        deal 3 damage to self:leader
        summon 1 #101633010
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；进化时对己方主战者造成 3 点伤害，并召唤 1 个《漆黑之契》到战场上。
**原文描述**
进化后 6/5：进化时 给予自己的主战者3点伤害。召唤1个漆黑之契到战场上。
**结论**
通过

---

### 117131010 《船孃精灵》
**PyAST**
```
card 117131010 "船孃精灵" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=3):
    accelerate #117131010 (cost=1):
        on_play:
            summon 1 #100011020
    on_accelerate turn=Self on(self:leader):
        summon 1 #100011020
        evolve $created
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留「每当自己发动激奏时，召唤 1 个《剑斗士》并使其进化」效果。
**原文描述**
进化后 6/5：与进化前能力相同。
**结论**
通过

---

### 117111010 《深谋的兽人》
**PyAST**
```
card 117111010 "深谋的兽人" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=1):
    accelerate #117111010 (cost=1):
        on_play:
            draw 1
    keywords: [ambush]
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留【潜行】关键词。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 117311030 《魔药巫师》
**PyAST**
```
card 117311030 "魔药巫师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        if prop:DeckCount <= 20:
            deal 3 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 117511010 《死之魔鸟》
**PyAST**
```
card 117511010 "死之魔鸟" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    crystallize #117511010 (cost=1):
        countdown(3)
        last_words:
            gain_shadows 4
    fanfare:
        gain_shadows 4
    last_words:
        draw 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲：抽取 1 张卡片。
**原文描述**
进化后 5/5：谢幕曲 抽取1张卡片。
**结论**
通过

---

### 117611030 《蛮吼的巨魔》
**PyAST**
```
card 117611030 "蛮吼的巨魔" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            if is Vengeance(self:leader):
                buff self:board<Follower> All where has clan 吸血鬼 +2/+2
            else:
                buff self:board<Follower> All where has clan 吸血鬼 +1/+1
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 117711010 《先见的神官》
**PyAST**
```
card 117711010 "先见的神官" (Follower, clan=主教, cost=4, atk=2, life=5, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where has ward) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        else:
            grant_keyword ward to $self
```
**真实效果**
进化后身材为 4/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/7：(无效果)
**结论**
通过

---

### 117821020 《劲力操偶师》
**PyAST**
```
card 117821020 "劲力操偶师" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    turn_end turn=Self:
        buff self:hand<Card> All where base_card_id==900811010 +1/+1
    fanfare:
        add_to_hand 2 #900811050
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留自己回合结束时给予全部手牌中的《悬丝傀儡》+1/+1 的效果。
**原文描述**
进化后 5/5：自己的回合结束时，给予全部自己手牌中的悬丝傀儡+1/+1效果。
**结论**
通过

---

### 117011020 《翔翼信使》
**PyAST**
```
card 117011020 "翔翼信使" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
    last_words:
        draw 1
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留谢幕曲：抽取 1 张卡片。
**原文描述**
进化后 6/5：与进化前能力相同。
**结论**
通过

---

### 117241030 《战争商人·阿尔亚斯卡》
**PyAST**
```
card 117241030 "战争商人·阿尔亚斯卡" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword free_evolve to $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留「因能力所受到的伤害皆转变为 0」光环；进化时增加 1 张《终战兵器》到手牌并减费的效果因衍生卡未收录而暂缺。
**原文描述**
进化后 6/6：因能力所受到的伤害皆转变为0。
进化时 增加1张终战兵器卡片到手牌中，并使其消费-X。X为「这场对战中，自己的从者进化的次数」。
**结论**
错误（缺失衍生卡）：衍生卡「终战兵器」尚未在 pack.json 中收录，进化时增加该卡并减费的效果暂缺

---

### 117541010 《恋人·米路缇欧》
**PyAST**
```
card 117541010 "恋人·米路缇欧" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=4):
    last_words:
        draw 2
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            evolve $self
        else:
            burial_rite 2 -> $buried
    turn_end turn=Self if $self is Evolved:
        destroy any:board<Follower> other Random(6)
        if prop:Life(opponent:leader) >= 7:
            deal (prop:Life(opponent:leader) - 6) damage to opponent:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化后在自己的回合结束时，随机破坏 6 个其他从者；若敌方主战者生命值为 7 以上，则对其造成使其生命值变为 6 的伤害。
**原文描述**
进化后 6/6：自己的回合结束时，随机破坏6个其他的从者。如果敌方主战者的生命值为7以上，则会给予使其生命值转变为6的伤害。
**结论**
通过

---

### 117741010 《力量·索菲娜》
**PyAST**
```
card 117741010 "力量·索菲娜" (Follower, clan=主教, cost=5, atk=2, life=6, rarity=4):
    accelerate #117741010 (cost=2):
        on_play:
            summon 1 #900711280
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on self:board<Follower> All
    fanfare:
        buff self:board<Follower> other All +1/+1
        grant_keyword ward to self:board<Follower> other All
```
**真实效果**
进化后身材为 4/8（标准 +2/+2）；保留「自己场上全体从者受到 4 以上伤害时转变为 3」光环。
**原文描述**
进化后 4/8：只要这个从者在战场上，自己的从者全体与所有新进入自己战场的从者所受到的伤害如果为4以上，则会转变为3。
**结论**
通过

---

### 117731010 《神域的法王》
**PyAST**
```
card 117731010 "神域的法王" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=3):
    keywords: [ward]
    on_healed turn=Self on(self:leader):
        summon 1 #100711010
    fanfare:
        restore 2 life to self:leader
        draw 1
    evolve:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留【守护】与「己方回合中每当己方主战者回复生命值时，召唤 1 个《蛇神女祭司》到战场上」；进化时回复己方主战者 2 点生命值。
**原文描述**
进化后 4/5：守护 
自己的回合中，每当自己的主战者回复生命值时，召唤1个蛇神女祭司到战场上。
进化时 回复自己的主战者2点生命值。
**结论**
通过

---

### 117041010 《世界·捷尔加内亚》
**PyAST**
```
card 117041010 "世界·捷尔加内亚" (Follower, clan=中立, cost=5, atk=5, life=5, evolved_attack=10, evolved_life=10, rarity=4):
    fanfare:
        restore 5 life to self:leader
        if prop:Life(self:leader) <= 14:
            draw 2
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
    turn_start zone=Deck turn=Self:
        if prop:TurnIndex >= 10:
            invoke_self
            evolve $self
    strike if $self is Evolved:
        grant_ability to self:leader unique="117041010_leader":
            turn_end turn=Self:
                deal 4 damage to any:board<Follower> All
                deal 4 damage to self:leader
                deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 10/10（非标准身材，补齐 `evolved_attack=10, evolved_life=10`）；进化后攻击时给予己方主战者「本局对战中，自己回合结束时给予双方主战者及全体从者 4 点伤害（不可重复叠加）」效果。
**原文描述**
进化后 10/10：攻击时 这场对战中，给予自己的主战者「自己的回合结束时，给予双方的主战者及从者全体4点伤害」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 117031010 《星辉女神》
**PyAST**
```
card 117031010 "星辉女神" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=3):
    fanfare:
        spawn_copy 1 of self:hand<Card> First(1) to Hand
        spawn_copy 1 of self:hand<Card> First(2) to Hand
        spawn_copy 1 of self:hand<Card> First(3) to Hand
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 117831010 《神志分割者》
**PyAST**
```
card 117831010 "神志分割者" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    turn_end turn=Self:
        if ctr:pp >= 1:
            draw 1
        if ctr:pp >= 3:
            reduce_cost self:hand<Card> Random(1) by 2
    fanfare:
        counter pp by count(self:board<Follower> All)
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留自己回合结束时若剩余 PP 为 1 以上则抽 1 张牌、3 以上则随机使手牌中 1 张卡消费 -2 的效果。
**原文描述**
进化后 6/6：自己的回合结束时，如果自己剩余的PP为1以上，则会抽取1张卡片。如果为3以上，则会使其消费-2。
**结论**
通过

---

### 117121010 《赞誉之驭兽使》
**PyAST**
```
card 117121010 "赞誉之驭兽使" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=2):
    on_accelerate turn=Self on(self:leader):
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    fanfare:
        tutor self:deck<Follower> Random(1) where has accelerate
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留「每当自己发动激奏时，对敌方主战者与敌方全体从者造成 2 点伤害」效果。
**原文描述**
进化后 6/7：每当自己发动激奏 时，给予敌方的主战者与敌方的从者全体2点伤害。
**结论**
通过

---

### 117211020 《冲锋骑士》
**PyAST**
```
card 117211020 "冲锋骑士" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 指挥官) > 0:
            evolve $self
        else:
            if count(self:board<Follower> All where has trait 指挥官) > 0:
                evolve $self
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 117321020 《甜品魔术师》
**PyAST**
```
card 117321020 "甜品魔术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=2):
    on_play on(self:hand<Spell> All):
        summon 1 #107011030
    evolve:
        evolve self:board<Follower> All where (base_card_id==107011030 and not is Evolved)
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留「每当自己使用法术卡时，召唤 1 只《快乐小猪》到战场上」；进化时使自己场上未进化的《快乐小猪》全部进化。
**原文描述**
进化后 6/6：每当自己使用法术卡时，召唤1只快乐小猪到战场上。
进化时 使自己未进化的快乐小猪全部进化。
**结论**
通过

---

### 117511030 《灵魂之箱》
**PyAST**
```
card 117511030 "灵魂之箱" (Follower, clan=死灵术士, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
进化后身材为 7/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 117031020 《降罪之大天使》
**PyAST**
```
card 117031020 "降罪之大天使" (Follower, clan=中立, cost=5, atk=3, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        modify_cost opponent:hand<Card> All where (not has kind Follower) by 1 [dur=UntilEndOfOpponentTurn]
    evolve:
        set_stats self:leader to _/(prop:MaxLife(self:leader) + 5)
        restore 5 life to self:leader
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留【守护】；进化时使己方主战者生命值上限 +5，并回复己方主战者 5 点生命值。
**原文描述**
进化后 5/7：守护 
进化时 使自己主战者生命值的最大值+5。回复自己的主战者5点生命值。
**结论**
通过

---

### 117841030 《遗物守门人·璐契儿》
**PyAST**
```
card 117841030 "遗物守门人·璐契儿" (Follower, clan=复仇者, cost=5, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    on_enter on(self:board<Card> All where has trait 创造物):
        grant_keyword free_evolve to $self
    fanfare:
        spawn 1 #900841150 to Deck
    evolve:
        summon 1 #900811040
```
**真实效果**
进化后身材为 4/4（非标准身材，补齐 `evolved_attack=4, evolved_life=4`）；进化时召唤 1 个《绚烂的创造物》到战场上。
**原文描述**
进化后 4/4：进化时 召唤1个绚烂的创造物到战场上。
**结论**
通过

---

### 117741030 《光辉显世·拉》
**PyAST**
```
card 117741030 "光辉显世·拉" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if prop:TurnIndex >= 6:
                    deal (prop:TurnIndex - 5) damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留【守护】关键词。
**原文描述**
进化后 7/7：守护
**结论**
通过

---

### 117141020 《裂地异种》
**PyAST**
```
card 117141020 "裂地异种" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=4):
    fuse: any:board All where (has clan 精灵 and prop:BaseCost >= 2)
    on_fuse:
        if event_amount >= 2:
            buff $self +2/+0
            draw 1
    fanfare:
        if ctr:fuse_count >= 2:
            grant_keyword storm to $self
        if ctr:fuse_count >= 4:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 117241020 《耀钻圣骑士》
**PyAST**
```
card 117241020 "耀钻圣骑士" (Follower, clan=皇家护卫, cost=6, atk=4, life=5, rarity=4):
    keywords: [rush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            grant_keyword free_evolve to $self
    on_destroy turn=Self on(opponent:board<Follower> All):
        if prop:Life($self) > 0:
            counter pp by 2
            grant_keyword max_attacks_per_turn(2) to $self [dur=ThisTurn]
    evolve:
        select opponent:board<Follower> Choose(1)
        buff $selected -4/+0
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留【突进】与「自己回合中攻击并破坏敌方从者且自身未被破坏时，回复 2 点 PP 并本回合获得 1 回合 2 次攻击」；进化时选择 1 个敌方从者使其获得 -4/+0。
**原文描述**
进化后 6/7：突进 
自己的回合中，如果攻击并破坏敌方的从者后，这个从者仍未被破坏，则会回复自己的PP 2点，并到回合结束为止获得「1回合中可进行2次攻击」效果。
进化时 给予1个敌方的从者-4/-0效果。
**结论**
通过

---

### 117341020 《精金巨像》
**PyAST**
```
card 117341020 "精金巨像" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=4):
    on_deck_to_hand turn=Self on($self):
        if count(self:board<Amulet> All where has trait 土之印) <= 2:
            reveal $self
            summon 1 #900312010
    fanfare:
        repeat 1 + ctr:earth_sigil times:
            modes Random(pick=1):
                option 1:
                    summon 1 #900311030
                option 2:
                    add_to_hand 1 #111314010
                    set_cost self:hand<Spell> All where base_card_id==111314010 to 0
                option 3:
                    deal 2 damage to opponent:leader
                    restore 2 life to self:leader
```
**真实效果**
进化后身材为 7/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 117521010 《幽暗守墓者》
**PyAST**
```
card 117521010 "幽暗守墓者" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=2):
    crystallize #117521010 (cost=2):
        countdown(4)
        on_burial_rite on(self:leader):
            advance_countdown $self by 1
        last_words:
            summon 1 #117521010
    keywords: [ward]
    evolve:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
            restore 3 life to self:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留【守护】；进化时可发动葬送，若葬送成功则破坏 1 个攻击力最高的敌方从者（复数时随机），并回复己方主战者 3 点生命值。
**原文描述**
进化后 7/7：守护 
进化时 如果葬送 已发动，则会破坏1个攻击力最高的敌方从者，并回复自己的主战者3点生命值。（如果为复数，则会在其中随机选择）
**结论**
通过

---

### 117721020 《光明神父》
**PyAST**
```
card 117721020 "光明神父" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=2):
    accelerate #117721020 (cost=1):
        on_play:
            restore 1 life to self:leader
            if count(self:board<Follower> All where has ward) > 0:
                draw 1
    fanfare:
        restore 4 life to self:leader
        restore 4 life to self:board<Follower> All
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 117431020 《永恒巨鲸》
**PyAST**
```
card 117431020 "永恒巨鲸" (Follower, clan=龙族, cost=6, atk=5, life=7, rarity=3):
    keywords: [ward]
    on_enter on($self):
        deal 2 damage to opponent:leader
    on_leave on($self):
        spawn 4 #117431020 to Deck
        set_cost $created to 1
```
**真实效果**
进化后身材为 7/9（标准 +2/+2）；保留【守护】、入场给予敌方主战者 2 点伤害及离场洗入 4 张 1 费《永恒巨鲸》到牌堆效果。
**原文描述**
进化后 7/9：与进化前能力相同。
**结论**
通过

---

### 117541030 《冥府的女主宰·奈芙蒂斯》
**PyAST**
```
card 117541030 "冥府的女主宰·奈芙蒂斯" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=4):
    fanfare [enhance(10)]:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Board where base_card_id != 117541030
        destroy $created
        if ctr:pp_at_play >= 10:
            if distinct:BaseCost(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
                win_match
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 117631010 《灾祸吸血鬼》
**PyAST**
```
card 117631010 "灾祸吸血鬼" (Follower, clan=吸血鬼, cost=7, atk=7, life=7, rarity=3):
    accelerate #117631010 (cost=1):
        on_play:
            deal 1 damage to self:leader
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    keywords: [rush]
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> +leader Choose(1)
            deal 4 damage to $selected
            restore 4 life to self:leader
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留【突进】关键词。
**原文描述**
进化后 9/9：突进
**结论**
通过

---

### 117131020 《森之闇念·莱昂内尔》
**PyAST**
```
card 117131020 "森之闇念·莱昂内尔" (Follower, clan=精灵, cost=7, atk=5, life=6, rarity=3):
    accelerate #117131020 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Life($t)
        deal 5 damage to $t
        if ctr:X <= 5:
            evolve $self
    on_play turn=Opponent on(opponent:hand<Follower> All) max=1 if $self is Evolved:
        deal 10 damage to $trigger
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；进化后当敌方使用从者卡时，对该从者造成 10 点伤害（每个敌方回合限 1 次）。
**原文描述**
进化后 7/8：当敌方使用从者卡时，给予该从者10点伤害。（每个敌方的回合仅限发动1次）
**结论**
通过

---

### 117111030 《森林之狼》
**PyAST**
```
card 117111030 "森林之狼" (Follower, clan=精灵, cost=7, atk=3, life=3, evolved_attack=6, evolved_life=6, rarity=1):
    accelerate #117111030 (cost=1):
        on_play:
            select self:board Choose(1) where (has kind Follower or has kind Amulet)
            bounce $selected
            draw 1
    keywords: [storm]
    on_accelerate turn=Self on(self:leader):
        evolve $self
```
**真实效果**
进化后身材为 6/6（非标准身材，补齐 `evolved_attack=6, evolved_life=6`）；保留【疾驰】关键词。
**原文描述**
进化后 6/6：疾驰
**结论**
通过

---

### 117541020 《征伐的死帝》
**PyAST**
```
card 117541020 "征伐的死帝" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=4):
    on_burial_rite zone=Deck turn=Self on(self:leader):
        if ctr:burial_rite == 5 or ctr:burial_rite == 7 or ctr:burial_rite == 9:
            invoke_self
            bounce $self
    on_leave on($self):
        summon 1 #900511040
    turn_end turn=Self:
        summon 1 #900511040
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留离场或自己回合结束时召唤 1 个《巫妖》到战场上的效果。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 117011010 《圣贯天使》
**PyAST**
```
card 117011010 "圣贯天使" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=1):
    accelerate #117011010 (cost=2):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 117331020 《矮人工房长》
**PyAST**
```
card 117331020 "矮人工房长" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=3):
    accelerate #117331020 (cost=2):
        on_play:
            summon 1 #900312010
            spawn 1 #117331020 to Hand
            set_cost $created to 7
            reduce_cost $created by ctr:earth_sigil
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 4 damage to $selected
    evolve:
        pay earth_sigil(1):
            summon 1 #900311030
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留【守护】；进化时可发动土之秘术召唤 1 个《守护者巨像》到战场上。
**原文描述**
进化后 6/6：守护 
进化时 土之秘术 召唤1个守护者巨像到战场上。
**结论**
通过

---

### 117641010 《节制·卢泽》
**PyAST**
```
card 117641010 "节制·卢泽" (Follower, clan=吸血鬼, cost=9, atk=7, life=7, rarity=4):
    accelerate #117641010 (cost=0):
        on_play:
            if ctr:deck_cards_added_to_hand_this_turn >= 2:
                add_to_hand 1 #900641090
            else:
                add_to_hand 1 #900641100
    keywords: [untouchable]
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on self:leader
    on_damaged on(self:leader):
        set_stats opponent:leader to _/(prop:MaxLife(opponent:leader) - 3)
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留敌方能力无法指定、主战者所受伤害为 2 以上时转变为 1、以及每当己方主战者受伤时敌方主战者生命上限 -3 的效果。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 117531010 《死灭召来者》
**PyAST**
```
card 117531010 "死灭召来者" (Follower, clan=死灵术士, cost=9, atk=7, life=7, rarity=3):
    crystallize #117531010 (cost=2):
        countdown(3)
        fanfare:
            transform opponent:board<Follower> Random(1) into #900511010
        last_words:
            transform opponent:board<Follower> Random(1) into #900511010
    turn_end turn=Self:
        destroy opponent:board<Follower> Random(2)
        restore 5 life to self:leader
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留自己回合结束时随机破坏 2 个敌方从者并回复己方主战者 5 点生命值的效果。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 117211010 《无私的贵族》
**PyAST**
```
card 117211010 "无私的贵族" (Follower, clan=皇家护卫, cost=9, atk=9, life=7, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        buff $self +prop:BaseCost($discarded)/+prop:BaseCost($discarded)
```
**真实效果**
进化后身材为 11/9（标准 +2/+2），无进化后能力。
**原文描述**
进化后 11/9：(无效果)
**结论**
通过

---

### 117441010 《正义·伊兰翠》
**PyAST**
```
card 117441010 "正义·伊兰翠" (Follower, clan=龙族, cost=10, atk=11, life=8, evolved_attack=8, evolved_life=11, rarity=4):
    keywords: [ward]
    on_enter on($self):
        modes Random(pick=1):
            option 1:
                draw 3
            option 2:
                evolve $self
    on_leave on($self):
        restore 8 life to self:leader
    on_evolve:
        remove_keyword ward from $self
        grant_keyword storm to $self
        grant_keyword ignores ward to $self
        grant_keyword untouchable to $self
```
**真实效果**
进化后身材为 8/11（非标准身材，补齐 `evolved_attack=8, evolved_life=11`）；进化时失去【守护】并获得【疾驰】、可无视守护进行攻击、以及敌方能力无法指定。
**原文描述**
进化后 8/11：疾驰 
可无视守护 效果进行攻击。
敌方的能力无法指定此卡片。
**结论**
通过
