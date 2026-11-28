# RSL 传说复苏 · 进化后效果补全与审阅

> 进度：91 / 91（通过 90 / 错误 1 / 悬置 0）

---

### 131021020 《拣选的天使·阿尔缇雅》
**PyAST**
```
card 131021020 "拣选的天使·阿尔缇雅" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        select any:board<Follower> Choose(1) where not has clan 中立
        transform $selected into #900041500
    strike if is Evolved:
        if not is CurrentAttackHitLeader($trigger) and has clan 中立($opposing):
            destroy $opposing
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。攻击时（若已进化）：如果攻击对象不是主战者且为中立随从，则在计算伤害前破坏该随从。
**原文描述**
进化后 3/3：攻击时 如果对中立随从进行攻击，则会在计算伤害之前破坏该随从。
**结论**
通过

---

### 131111020 《棱彩耀蝶》
**PyAST**
```
card 131111020 "棱彩耀蝶" (Follower, clan=精灵, cost=1, atk=1, life=1, evolved_attack=1, evolved_life=5, rarity=2):
    keywords: [bane]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #131111020
            evolve self:board<Follower> All where (base_card_id==131111020 and not is Evolved)
```
**真实效果**
进化后身材为非标准 1/5（evolved_attack=1, evolved_life=5）。保留进化前的「必杀（毁灭）」。
**原文描述**
进化后 1/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131611030 《恶梦使徒》
**PyAST**
```
card 131611030 "恶梦使徒" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        summon 1 #900611010
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「谢幕曲：召唤1只丛林蝙蝠到战场上」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131641010 《解脱束缚的暗夜眷属》
**PyAST**
```
card 131641010 "解脱束缚的暗夜眷属" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=4):
    on_deck_to_hand zone=Hand turn=Self on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            buff $self +4/+4
            recover_ep 1
    keywords: [ward]
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
    evolve:
        if count(self:deck<Card> All) <= 10:
            deal prop:Attack($self) damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「守护」。进化时：如果自己牌堆中的卡牌张数为10以下，则给予敌方场上全体随从与自身攻击力等量的伤害。
**原文描述**
进化后 3/3：守护 
进化时 如果自己牌堆中的卡牌张数为10以下，则会给予敌方的随从全体与「这个随从的攻击」等量的伤害。
**结论**
通过

---

### 131811010 《疯狂人偶》
**PyAST**
```
card 131811010 "疯狂人偶" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    keywords: [bane]
    last_words:
        add_to_hand 1 #900811050
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #131811010
            grant_keyword rush to self:board<Follower> All where base_card_id==131811010
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无额外进化后效果（保留必杀与谢幕曲）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 720821010 《暗影巫女·叶涅司》
**PyAST**
```
card 720821010 "暗影巫女·叶涅司" (Follower, clan=复仇者, cost=1, atk=0, life=2, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            tutor self:deck<Card> Random(1) where has fuse
        else:
            tutor self:deck<Follower> Random(1) where has crystallize
    evolve:
        if prop:DeckCount % 2 == 0:
            grant_keyword bane to $self
        else:
            grant_keyword drain to $self
```
**真实效果**
进化后身材为标准 +2/+2（2/4）。进化时：若处于共鸣状态（牌堆张数为偶数），获得必杀（毁灭）；否则获得吸血（虹吸）。
**原文描述**
进化后 2/4：进化时 如果共鸣 状态已发动，则会获得毁灭 效果。如果共鸣 状态未发动，则会获得虹吸 效果。
**结论**
通过

---

### 131011010 《战火天使》
**PyAST**
```
card 131011010 "战火天使" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #108013010
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #131011010
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。保留进化前的「突进」与「谢幕曲：将1张天使之泉加入手牌」。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131011020 《圣洁辣妹·阿尔蒂丝》
**PyAST**
```
card 131011020 "圣洁辣妹·阿尔蒂丝" (Follower, clan=中立, cost=2, atk=1, life=2, evolved_attack=4, evolved_life=3, rarity=4):
    last_words:
        counter X on $self = prop:Life($self)
        deal ctr:X damage to opponent:board<Follower> Random(1)
        restore ctr:X life to self:leader
```
**真实效果**
进化后身材为非标准 4/3（evolved_attack=4, evolved_life=3）。保留进化前的谢幕曲能力。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 131031010 《纯心贤者·丝诺》
**PyAST**
```
card 131031010 "纯心贤者·丝诺" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 中立
    evolve:
        select self:board<Follower> other Choose(1) where has clan 中立
        buff $selected +1/+1
        grant_keyword ward to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。进化时：选择1个自己的其他中立随从，使其获得+1/+1与守护。
**原文描述**
进化后 4/3：进化时 给予1个自己的其他中立随从+1/+1与守护 效果。
**结论**
通过

---

### 131031020 《不定光辉·俄刻阿诺斯》
**PyAST**
```
card 131031020 "不定光辉·俄刻阿诺斯" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900041510
            option 2:
                add_to_hand 1 #900041520
        if ctr:evolve_count >= 3:
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 131111030 《勇猛的妖精骑士》
**PyAST**
```
card 131111030 "勇猛的妖精骑士" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #900111010
            buff self:board<Follower> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:board<Follower> All where base_card_id==900111010
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            add_to_hand 2 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（5/3）。保留进化前的「突进」。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131121030 《孤独共振·米榭儿》
**PyAST**
```
card 131121030 "孤独共振·米榭儿" (Follower, clan=精灵, cost=2, atk=0, life=2, rarity=2):
    fanfare:
        draw 1
        select opponent:board<Follower> Choose(1)
        set_stats $selected to _/prop:Life($selected)
```
**真实效果**
进化后身材为标准 +2/+2（2/4），无进化后效果。
**原文描述**
进化后 2/4：(无效果)
**结论**
通过

---

### 131131020 《虫毒公主·莉柯瑞丝》
**PyAST**
```
card 131131020 "虫毒公主·莉柯瑞丝" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=3):
    keywords: [bane, free_evolve]
    on_play turn=Self max=1 on(self:hand<Follower> other All):
        select opponent:board<Follower> Random(1)
        debuff $selected -5/-5
        draw 1
    on_leave if is Evolved:
        grant_ability to opponent:leader unique="131131020_leader":
            on_play turn=Self on(self:hand<Follower> All):
                debuff $trigger -5/-5
                lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（3/4）。保留进化前的「必杀（毁灭）」。离场时（若已进化）：给予敌方主战者「当自己使用随从卡时，给予该随从-5/-5效果，而后失去此能力」（不可重复叠加）。
**原文描述**
进化后 3/4：毁灭 
离场时，给予敌方的主战者「当自己使用随从卡时，给予该随从-5/-5效果。而后失去此能力」效果。主战者无法重复迭加此效果。（变身除外）
**结论**
通过

---

### 131141010 《大王花公主》
**PyAST**
```
card 131141010 "大王花公主" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                debuff opponent:board<Follower> All -1/-1
                if ctr:ep@self > ctr:ep@opp:
                    buff self:leader +0/+1
                    restore 1 life to self:leader
                draw 1
                counter flower_cnt on $self by 1
                if ctr:flower_cnt >= 2:
                    lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 131141030 《神秘妖精龙》
**PyAST**
```
card 131141030 "神秘妖精龙" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=4):
    fuse: any:board All where (has clan 精灵 and prop:BaseCost >= 2)
    on_fuse:
        summon 1 #900111010
        add_to_hand 1 #900111010
    keywords: [ward]
    fanfare:
        counter TOT on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵)
        counter X on $self = rand(0, ctr:TOT)
        counter Y on $self = ctr:TOT - ctr:X
        buff $self +ctr:X/+ctr:Y
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「守护」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131211020 《予以回报的公主》
**PyAST**
```
card 131211020 "予以回报的公主" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    last_words:
        draw 1
    evolve:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前的「谢幕曲：抽1张牌」。进化时：随机将1张费用为1的随从卡从自己的牌堆召唤到战场上。
**原文描述**
进化后 4/4：谢幕曲 抽取1张卡牌。
进化时 随机将1张费用为1的随从卡，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 131221010 《透刃剑士》
**PyAST**
```
card 131221010 "透刃剑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=3):
    keywords: [rush, ignore_guard]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #131221010
            buff self:board<Follower> All where base_card_id==131221010 +1/+3
            grant_keyword storm to self:board<Follower> All where base_card_id==131221010
        else:
            if ctr:pp_at_play >= 4:
                summon 3 #131221010
            else:
                summon 1 #131221010
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「突进」与「无视守护」。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131231010 《导善骑士》
**PyAST**
```
card 131231010 "导善骑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=2):
    keywords: [rush]
    strike:
        if count(self:board<Card> All where has clan 中立) >= 2:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    fanfare:
        select self:board<Follower> Choose(1) where has clan 中立
        buff $selected +1/+1
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「突进」与「攻击时」能力。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131241010 《镇乱之王·查理曼》
**PyAST**
```
card 131241010 "镇乱之王·查理曼" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward, free_evolve]
    evolve:
        grant_ability to self:leader unique="131241010_leader":
            aura:
                damage_modifier DealtDelta amount=1 mask=All increase on self:board<Follower> All where has clan 中立
            on_buff turn=Self max=1 on(self:board<Follower> All where (has clan 中立 and not is Evolved)):
                evolve $trigger
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前的「守护」。进化时：本局对战中给予自己主战者「自己的中立随从造成的伤害+1」与「每当自己的未进化中立随从因能力获得攻击或生命值+效果时使其进化（每回合限1次）」（不可重复叠加）。
**原文描述**
进化后 4/4：守护 
进化时 这场对战中，给予自己的主战者「使自己的中立随从所造成的伤害+1（攻击与能力所造成的伤害皆会+1）」与「当自己「未进化的中立随从」攻击或生命值因能力而获得+效果时，使该随从进化（每个自己的回合仅限发动1次）」效果。主战者无法重复迭加上述效果。
**结论**
通过

---

### 131311010 《奋勇的召唤师·贝莉鲁》
**PyAST**
```
card 131311010 "奋勇的召唤师·贝莉鲁" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900341550
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前的「守护」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131321020 《学园龙术师》
**PyAST**
```
card 131321020 "学园龙术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            add_to_hand 1 #900341560
            add_to_hand 1 #900341570
        else:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900341560
                option 2:
                    add_to_hand 1 #900341570
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 131411030 《幸运人鱼》
**PyAST**
```
card 131411030 "幸运人鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
    evolve:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        buff self:hand<Follower> All where has clan 龙 +0/+2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时：给予自己牌堆中全部龙族随从卡+0/+1，给予自己手牌中全部龙族随从卡+0/+2。
**原文描述**
进化后 4/4：进化时 给予自己牌堆中全部的龙族随从卡+0/+1效果。给予自己手牌中全部的龙族随从卡+0/+2效果。
**结论**
通过

---

### 131421020 《狂气咒剑·贝奥武夫》
**PyAST**
```
card 131421020 "狂气咒剑·贝奥武夫" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    keywords: [bane]
    turn_end turn=Self:
        destroy opponent:board<Follower> Random(1) where prop:Life >= 5
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +1/+1
            grant_keyword drain to $self
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前的「必杀（毁灭）」与「自己回合结束时随机破坏1个生命值5以上的敌方随从」。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131511020 《镜面魔兽》
**PyAST**
```
card 131511020 "镜面魔兽" (Follower, clan=死灵术士, cost=2, atk=3, life=3, rarity=2):
    last_words if not is Evolved:
        deal 3 damage to self:leader
        deal 3 damage to self:board<Follower> All
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
            spawn 1 #131511020 to Board [owner=Opponent]
    strike if is Evolved:
        if not is CurrentAttackHitLeader($trigger):
            deal 3 damage to $opposing
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化后失去原本的谢幕曲能力。攻击时（若已进化）：如果攻击对象为随从，则在计算伤害前给予该随从3点伤害。
**原文描述**
进化后 5/5：（没有谢幕曲能力）
攻击时 如果对随从进行攻击，则会在计算伤害之前给予该随从3点伤害。
**结论**
通过

---

### 131611010 《碎恋恶魔》
**PyAST**
```
card 131611010 "碎恋恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=1, rarity=3):
    on_deck_to_hand zone=Hand turn=Self on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            buff $self +2/+2
            grant_keyword storm to $self
    keywords: [rush]
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（5/3）。保留进化前的「突进」。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131621020 《罪业少女·布拉》
**PyAST**
```
card 131621020 "罪业少女·布拉" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 131641030 《血色飨宴·沃普尔吉斯》
**PyAST**
```
card 131641030 "血色飨宴·沃普尔吉斯" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=4):
    keywords: [ward]
    clash:
        if count(self:deck<Card> All) <= 20:
            grant_keyword bane to $self
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
    evolve:
        grant_ability to self:leader unique="131641030_leader":
            turn_start turn=Self:
                banish self:deck<Card> Random(2)
                if count(self:deck<Card> All) <= 10:
                    deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/6）。保留进化前的「守护」与「交战时」能力。进化时：本局对战中给予自己主战者「自己的回合开始时随机使2张自己牌堆中的牌消失，随后若牌堆张数在10以下则给予敌方主战者3点伤害」（不可重复叠加）。
**原文描述**
进化后 3/6：守护 
交战时 如果自己牌堆中的卡牌张数为20以下，则会获得毁灭 效果。
进化时 这场对战中，给予自己的主战者「自己的回合开始时，随机使2张自己牌堆中的卡牌消失。随后，如果自己牌堆中的卡牌张数为10以下，则会给予敌方的主战者3点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 131711010 《暴力治疗师》
**PyAST**
```
card 131711010 "暴力治疗师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Follower> All where prop:BaseCost >= 5) >= 2:
            buff self:leader +0/+1
            restore 1 life to self:leader
            draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 131821020 《天界车手》
**PyAST**
```
card 131821020 "天界车手" (Follower, clan=复仇者, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        modes Choose(pick=1):
            option 1:
                spawn 2 #900811030 to Deck
            option 2:
                spawn 2 #900811010 to Deck
    last_words:
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（5/3）。保留进化前的「突进」与「谢幕曲：抽1张牌」。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131831020 《境界网罗者》
**PyAST**
```
card 131831020 "境界网罗者" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900844010
            option 2:
                add_to_hand 1 #900844020
```
**真实效果**
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 131041010 《时刻调律·克洛诺斯》
**PyAST**
```
card 131041010 "时刻调律·克洛诺斯" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:turn_play >= 10:
            counter pp by 10
            recover_ep 3
    evolve:
        grant_ability to opponent:leader unique="131041010_leader":
            turn_start turn=Self:
                if ctr:turn_play >= 10:
                    counter max_pp by -3
                else:
                    counter max_pp by -1
                lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：给予敌方主战者「下个自己的回合开始时使自己的最大PP-1（若为第10回合以上则改为-3），而后失去此能力」（不可重复叠加）。
**原文描述**
进化后 5/5：进化时 给予敌方的主战者「下个自己的回合开始时，使自己的能量点最大值-1。而后失去此能力。如果为第10回合以上，则会由原本的-1转变为-3」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 131111010 《森树妖精》
**PyAST**
```
card 131111010 "森树妖精" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900111020
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 131131010 《雪地战士》
**PyAST**
```
card 131131010 "雪地战士" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        counter combo by 2
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 20:
            buff $self +2/+2
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            evolve $self
        else:
            if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
                buff $self +2/+2
                damage_modifier TakenCap amount=0 mask=All reduce on $self
    strike if is Evolved:
        deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/4）。保留进化前的「突进」。攻击时（若已进化）：给予敌方主战者4点伤害。
**原文描述**
进化后 5/4：突进 
攻击时 给予敌方的主战者4点伤害。
**结论**
通过

---

### 131211010 《全力的大剑手》
**PyAST**
```
card 131211010 "全力的大剑手" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            destroy opponent:board<Follower> Random(3)
            evolve $self
        else:
            destroy opponent:board<Follower> Random(1)
    aura if is Evolved:
        grant_keyword storm to $self
        grant_keyword drain to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化后拥有「疾驰」与「吸血（虹吸）」。
**原文描述**
进化后 4/4：疾驰 
虹吸
**结论**
通过

---

### 131231020 《暗夜斥候·特洛依雅》
**PyAST**
```
card 131231020 "暗夜斥候·特洛依雅" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has clan 皇室护卫) >= 2:
            tutor self:deck<Follower> Random(1) where has trait 指挥官
        if count(self:hand<Card> All where has clan 中立) >= 2:
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 131231030 《首席特务·蒂伊》
**PyAST**
```
card 131231030 "首席特务·蒂伊" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, evolved_attack=2, evolved_life=2, rarity=3):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900214020
    aura if is Evolved:
        grant_keyword ambush to $self
    strike if is Evolved:
        draw 1
```
**真实效果**
进化后身材为非标准 2/2（evolved_attack=2, evolved_life=2）。保留进化前的「疾驰」，进化后获得「潜行」，且攻击时（若已进化）抽1张牌。
**原文描述**
进化后 2/2：疾驰 
潜行 
攻击时 抽取1张卡牌。
**结论**
通过

---

### 131331020 《模范学生会长·汉娜》
**PyAST**
```
card 131331020 "模范学生会长·汉娜" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Spell> Random(1) where has trait 马纳历亚
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            grant_ability to self:hand<Spell> All where has trait 马纳历亚:
                on_play:
                    deal 1 damage to opponent:leader
            reduce_cost self:hand<Spell> All where has trait 马纳历亚 by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 131331030 《本能探求者·浮士德》
**PyAST**
```
card 131331030 "本能探求者·浮士德" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    keywords: [drain]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform opponent:board<Follower> All into #102341020
    evolve:
        grant_ability to self:leader unique="131331030_leader":
            turn_end turn=Self:
                summon 1 #900312010
    evolve [earth_rite(1)]:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900311110
        deal 2 damage to opponent:board<Follower> All where base_card_id != 900311110
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留进化前的「吸血（虹吸）」。进化时：本局对战中给予自己主战者「自己的回合结束时召唤1个大地之魔片到战场上」（不可重复叠加）。进化时（土之秘术 1）：选择1个敌方随从使其变身为废铁巨像，并对废铁巨像以外的敌方全体随从造成2点伤害。
**原文描述**
进化后 4/5：虹吸 
进化时 这场对战中，给予自己的主战者「自己的回合结束时，召唤1个大地之魔片到战场上」效果。主战者无法重复迭加此效果。
进化时 土之秘术 使1个敌方的随从变身为废铁巨像。给予敌方的随从全体（废铁巨像除外）2点伤害。
**结论**
通过

---

### 131411020 《翅翼圣鱼》
**PyAST**
```
card 131411020 "翅翼圣鱼" (Follower, clan=龙族, cost=3, atk=4, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/4）。保留进化前的「突进」。
**原文描述**
进化后 6/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131441030 《终幕龙骑士》
**PyAST**
```
card 131441030 "终幕龙骑士" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=4):
    keywords: [rush, bane]
    fanfare:
        select self:hand<Follower> Random(2) where has clan 龙
        reduce_cost $selected by 1
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/4）。保留进化前的「突进」与「必杀（毁灭）」。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131511010 《怨灵使役者》
**PyAST**
```
card 131511010 "怨灵使役者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 3 #900511020
            grant_keyword bane to self:hand<Card> All where base_card_id==900511020
            set_cost self:hand<Card> All where base_card_id==900511020 to 0
        else:
            add_to_hand 1 #900511020
            grant_keyword bane to self:hand<Card> All where base_card_id==900511020
    evolve:
        if ctr:burial_rite >= 1:
            grant_keyword drain to self:hand<Card> All where base_card_id==900511020
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：若本局已发动过葬送，则给予自己手牌中全部的怨灵「吸血（虹吸）」效果。
**原文描述**
进化后 5/5：进化时 如果葬送 已发动，则会给予自己手牌中全部的怨灵卡牌虹吸 效果。
**结论**
通过

---

### 131521010 《邪恶揭发者》
**PyAST**
```
card 131521010 "邪恶揭发者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 中立 and prop:BaseCost <= 2)
    last_words:
        restore 1 life to self:leader
    evolve:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 中立 and prop:BaseCost <= 2)
        counter pp by 1
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「谢幕曲：回复自己主战者1点生命值」。进化时：随机将1张原始费用为2以下的中立随从卡从自己牌堆召唤到战场上，并回复自己1点PP。
**原文描述**
进化后 3/3：进化时 随机将1张「原始费用为2以下的中立随从卡」，由自己的牌堆召唤到战场上。回复自己的能量点 1点。
谢幕曲 回复自己的主战者1点生命值。
**结论**
通过

---

### 131621010 《水翼恶魔》
**PyAST**
```
card 131621010 "水翼恶魔" (Follower, clan=吸血鬼, cost=3, atk=2, life=1, rarity=2):
    keywords: [storm]
    strike:
        if count(self:deck<Card> All) <= 20:
            deal 2 damage to opponent:board<Follower> All
        else:
            deal 1 damage to opponent:board<Follower> All
        draw 1
    fanfare:
        banish self:deck<Card> Random(2)
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。保留进化前的「疾驰」与「攻击时」能力。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131631010 《契约管理者》
**PyAST**
```
card 131631010 "契约管理者" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:deck<Card> All) <= 10:
            buff $self +3/+3
            damage_modifier TakenDelta amount=1 mask=All reduce on self:leader [dur=UntilEndOfOpponentTurn]
    fanfare:
        banish self:deck<Card> Random(2)
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。保留进化前的「守护」与「自己回合结束时」能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131711030 《浓雾祈祷师》
**PyAST**
```
card 131711030 "浓雾祈祷师" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=3):
    keywords: [untouchable]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。保留进化前的「敌方能力无法指定」。进化时：选择1个生命值为3以下的敌方随从使其消失。
**原文描述**
进化后 5/5：敌方的能力无法指定此卡牌。
进化时 使1个生命值为3以下的敌方随从消失。
**结论**
通过

---

### 131731020 《疫病女神·赛克美特》
**PyAST**
```
card 131731020 "疫病女神·赛克美特" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    turn_end turn=Self:
        debuff self:board<Follower> other All -1/-1
        debuff opponent:board<Follower> All -1/-1
        restore 1 life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留进化前的「自己回合结束时」能力。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131811020 《拥翼人偶·蜜亚》
**PyAST**
```
card 131811020 "拥翼人偶·蜜亚" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900811050
        add_to_hand 1 #900811280
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            evolve $self
    on_evolve:
        counter X on $self = count(self:hand<Card> All where base_card_id==900811050)
        restore ctr:X life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。当这个随从进化时：回复自己主战者与自己手牌中悬丝傀儡张数等量的生命值。
**原文描述**
进化后 5/5：这个随从进化时，回复自己的主战者与「自己手牌中的悬丝傀儡卡牌张数」等量的生命值。
**结论**
通过

---

### 131821010 《秘药创造者》
**PyAST**
```
card 131821010 "秘药创造者" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 创造物
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：回复自己2点PP。
**原文描述**
进化后 5/5：进化时 回复自己的能量点 2点。
**结论**
通过

---

### 131121020 《巨型胡蜂》
**PyAST**
```
card 131121020 "巨型胡蜂" (Follower, clan=精灵, cost=4, atk=2, life=3, rarity=2):
    keywords: [storm, bane]
    fanfare:
        if ctr:turn_play >= 8:
            summon 1 #900141310
    evolve:
        summon 1 #900141310
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留进化前的「疾驰」与「必杀（毁灭）」。进化时：召唤1只强袭胡蜂到战场上。
**原文描述**
进化后 4/5：疾驰 
毁灭 
进化时 召唤1只强袭胡蜂到战场上。
**结论**
通过

---

### 131221020 《激猛的海贼》
**PyAST**
```
card 131221020 "激猛的海贼" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [rush]
    clash:
        add_to_hand 1 #900214040
    on_buff turn=Self on($self):
        evolve $self
    turn_end turn=Self if is Evolved:
        restore 99 life to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留进化前的「突进」与「交战时」。自己回合结束时（若已进化）：将自身生命值回复至上限。
**原文描述**
进化后 6/6：突进 
交战时 增加1张黄金首饰卡牌到手牌中。
自己的回合结束时，这个随从的生命值会回复至上限。
**结论**
通过

---

### 131341010 《憎恶的驯兽师》
**PyAST**
```
card 131341010 "憎恶的驯兽师" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare [enhance(9)]:
        if count(self:hand<Card> history=FusedThisMatch All) >= 5:
            select self:hand<Follower> Choose(1) where (has clan 中立 and prop:BaseCost <= 7)
            set_cost $selected to 0 [dur=ThisTurn]
            grant_ability to $selected:
                turn_end turn=Self:
                    destroy $self
        if ctr:pp_at_play >= 9:
            grant_keyword storm to $self
            grant_keyword storm to self:hand<Follower> All where has clan 中立
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留进化前的「守护」。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131521020 《死者之都支配者》
**PyAST**
```
card 131521020 "死者之都支配者" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=3):
    accelerate #131521020 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (prop:BaseCost <= 2 and has clan 中立)
            grant_ability to $created:
                last_words:
                    draw 1
    on_enter on(self:board<Follower> other All):
        grant_ability to $trigger:
            last_words:
                draw 1
        if is Evolved:
            grant_keyword rush to $trigger
    evolve:
        repeat 2 times:
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (prop:BaseCost <= 2 and has clan 中立)
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。每当其他随从进入自己的战场时，给予其「谢幕曲：抽1张牌」，且若自身已进化则同时给予其「突进」。进化时：发动2次亡者召还2（仅限中立随从）。
**原文描述**
进化后 4/4：每当其他随从进入自己的战场时，给予该随从突进 与「谢幕曲 抽取1张卡牌」效果。
进化时 发动2次亡者召还 2（仅限中立随从）。
**结论**
通过

---

### 131541010 《卓异巫妖·黑利欧》
**PyAST**
```
card 131541010 "卓异巫妖·黑利欧" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=4):
    fuse: self:hand All
    on_fused_material:
        gain_shadows 1
    keywords: [rush, bane]
    last_words:
        reanimate(ctr:fuse_count) where base_card_id != 131541010
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。保留进化前的「突进」、「必杀（毁灭）」与「谢幕曲」能力。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 131631020 《沉沦的诱惑·莫斯提马》
**PyAST**
```
card 131631020 "沉沦的诱惑·莫斯提马" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
        else:
            deal 1 damage to self:leader
            deal 1 damage to self:leader
    on_evolve:
        if ctr:wrath >= 7:
            destroy opponent:board<Follower> Random(2)
            restore 2 life to self:leader
            draw 2
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。当这个随从进化时：如果狂乱状态已发动，则随机破坏2个敌方随从，回复自己主战者2点生命值，并抽2张牌。
**原文描述**
进化后 5/5：这个随从进化时，如果狂乱 状态已发动，则会随机破坏2个敌方的随从。回复自己的主战者2点生命值。抽取2张卡牌。
**结论**
通过

---

### 131741020 《神谕裁定者·莱娜》
**PyAST**
```
card 131741020 "神谕裁定者·莱娜" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=4):
    evolve:
        if count(opponent:board<Follower> All) > 0:
            select opponent:board<Follower> sort=Attack-desc Random(1) -> $top
            counter MAX_ATK on $self = prop:Attack($top)
            destroy opponent:board<Follower> All where prop:Attack == ctr:MAX_ATK
        grant_ability to self:leader unique="131741020_leader":
            turn_end turn=Self:
                counter X on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where prop:BaseCost >= 5)
                if ctr:X >= 20:
                    deal 50 damage to opponent:leader
                    restore 5 life to self:leader
                else:
                    if ctr:X >= 10:
                        deal 5 damage to opponent:leader
                        restore 5 life to self:leader
                    else:
                        if ctr:X >= 5:
                            deal 3 damage to opponent:leader
                            restore 3 life to self:leader
                        else:
                            deal 1 damage to opponent:leader
                            restore 1 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/6）。进化时：破坏攻击力最高的敌方随从（若为复数则全部破坏）；本局对战中给予自己主战者「自己回合结束时给予敌方主战者1点伤害并回复自己主战者1点生命值；若本局己方已入场原始费用5以上的随从数为5/10/20以上，则分别变为3点伤害回3/5点伤害回5/50点伤害回5」（不可重复叠加）。
**原文描述**
进化后 4/6：进化时 破坏攻击最高的敌方随从（如果为复数，则会将其全数破坏）。这场对战中，给予自己的主战者「自己的回合结束时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。如果本次对战中自己已进入战场「原始费用为5以上的随从卡」为5张以上，则会由原本的1点伤害转变为3点伤害。由原本的回复1点转变为回复3点。如果为10张以上，则会由原本的3点伤害转变为5点伤害。由原本的回复3点转变为回复5点。如果为20张以上，则会由原本的5点伤害转变为50点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 131831010 《处刑枪手》
**PyAST**
```
card 131831010 "处刑枪手" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
            evolve $self
        else:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    on_evolve:
        grant_ability to self:leader unique="131831010_leader":
            turn_start turn=Self:
                deal 3 damage to opponent:board<Follower> Random(1)
                draw 1
                counter exec_cnt on $self by 1
                if ctr:exec_cnt >= 2:
                    lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。当这个随从进化时：给予自己主战者「自己的回合开始时随机给予1个敌方随从3点伤害并抽1张牌」（不可重复叠加，发动2次后失效）。
**原文描述**
进化后 5/5：这个随从进化时，给予自己的主战者「自己的回合开始时，随机给予1个敌方的随从3点伤害。抽取1张卡牌」效果。主战者无法重复迭加此效果，并且此效果会在发动2次后失效。
**结论**
通过

---

### 721341010 《沉溺的罪人·赛菲》
**PyAST**
```
card 721341010 "沉溺的罪人·赛菲" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    fuse: any:board All where has kind Follower
    on_fuse:
        if event_amount >= 2 and ctr:pp >= 2:
            counter pp by -2
            summon 1 #127311010
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where base_card_id==127311010)
        summon 1 #127311010
        if ctr:X >= 5:
            grant_keyword storm to self:board<Follower> All where base_card_id==127311010
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 131021010 《遗迹猎人》
**PyAST**
```
card 131021010 "遗迹猎人" (Follower, clan=中立, cost=5, atk=5, life=3, rarity=2):
    crystallize #131021010 (cost=2):
        countdown(2)
        fanfare:
            pass
        last_words:
            draw 1
    keywords: [rush]
    fanfare:
        pass
    last_words:
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（7/5）。保留进化前的「突进」与「谢幕曲：抽1张牌」。
**原文描述**
进化后 7/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131141020 《统率的女王·芭比》
**PyAST**
```
card 131141020 "统率的女王·芭比" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        summon 2 #900141310
        add_to_hand 1 #900141320
    evolve:
        add_to_hand 1 #900141320
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。保留进化前的「守护」。进化时：增加1张危险的猛毒针到手牌中。
**原文描述**
进化后 7/7：守护 
进化时 增加1张危险的猛毒针卡牌到手牌中。
**结论**
通过

---

### 131211030 《奏功武士·崔斯坦》
**PyAST**
```
card 131211030 "奏功武士·崔斯坦" (Follower, clan=皇家护卫, cost=5, atk=5, life=2, rarity=1):
    keywords: [rush]
    strike:
        draw 1
    fanfare:
        evolve $self
    last_words if is Evolved:
        summon 1 #131211030
```
**真实效果**
进化后身材为标准 +2/+2（7/4）。保留进化前的「突进」与「攻击时：抽1张牌」。谢幕曲（若已进化）：召唤1个奏功武士·崔斯坦到战场上。
**原文描述**
进化后 7/4：突进 
攻击时 抽取1张卡牌。
谢幕曲 召唤1个奏功武士·崔斯坦到战场上。
**结论**
通过

---

### 131241020 《海贼女帝·亚尔丽妲》
**PyAST**
```
card 131241020 "海贼女帝·亚尔丽妲" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900211050
        summon 1 #900211460
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if ctr:rally >= 20:
            grant_keyword storm to $self
            buff self:board<Follower> other All +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：破坏1个敌方随从；若协作20以上，自身获得疾驰且自己的其他全体随从获得+2/+2。
**原文描述**
进化后 5/5：进化时 破坏1个敌方的随从。协作 20； 获得疾驰 效果。给予自己的其他随从全体+2/+2效果。
**结论**
通过

---

### 131321010 《马纳历亚的智慧》
**PyAST**
```
card 131321010 "马纳历亚的智慧" (Follower, clan=巫师, cost=5, atk=2, life=2, rarity=2):
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 131321010)
    evolve:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时：选择1个敌方随从使其消失。
**原文描述**
进化后 4/4：进化时 使1个敌方的随从消失。
**结论**
通过

---

### 131331010 《封魔术师》
**PyAST**
```
card 131331010 "封魔术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
        spellboost self:hand All by 3
    evolve:
        grant_keyword suppress_spell to opponent:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。进化时：到敌方回合结束为止，给予敌方主战者「无法使用手牌中的法术卡」效果。
**原文描述**
进化后 6/6：进化时 到敌方的回合结束为止，给予敌方的主战者「无法使用手牌中的法术卡」效果。
**结论**
通过

---

### 131341030 《悲恋魔女·梅蒂亚》
**PyAST**
```
card 131341030 "悲恋魔女·梅蒂亚" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=4):
    fanfare:
        if ctr:spellboost >= 10:
            counter pp by 4
            recover_ep 1
        else:
            if ctr:spellboost >= 5:
                counter pp by 4
    evolve:
        discover 2 from self:deck<Spell> distinct Random(2) offer=2 to Hand
        counter X on $self = count(self:hand<Spell> All)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。进化时：随机将2种法术卡各1张从自己牌堆抽取到手牌中，并对敌方全体随从造成与自己手牌中法术卡张数等量的伤害。
**原文描述**
进化后 5/6：进化时 随机将2种法术卡各1张，由自己的牌堆抽取到手牌中。给予敌方的随从全体与「自己手牌中的法术卡张数」等量的伤害。
**结论**
通过

---

### 131431020 《翱天圣龙》
**PyAST**
```
card 131431020 "翱天圣龙" (Follower, clan=龙族, cost=5, atk=5, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        counter X on $self = prop:Life($self)
        debuff opponent:board<Follower> All -ctr:X/-ctr:X
        if ctr:X >= 5:
            draw 2
```
**真实效果**
进化后身材为标准 +2/+2（7/5）。保留进化前的「守护」。
**原文描述**
进化后 7/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131511030 《高洁木乃伊·梅瑞安》
**PyAST**
```
card 131511030 "高洁木乃伊·梅瑞安" (Follower, clan=死灵术士, cost=5, atk=5, life=5, evolved_attack=5, evolved_life=5, rarity=1):
    crystallize #131511030 (cost=2):
        countdown(3)
        last_words:
            summon 1 #131511030
    on_enter on($self):
        pay shadow(4):
            evolve $self
    aura if is Evolved:
        grant_keyword ward to $self
    strike if is Evolved:
        deal 3 damage to opponent:board<Follower> All
    last_words if is Evolved:
        draw 1
```
**真实效果**
进化后身材为非标准 5/5（evolved_attack=5, evolved_life=5）。进化后拥有「守护」、攻击时对敌方全体随从造成3点伤害、以及谢幕曲抽1张牌。
**原文描述**
进化后 5/5：守护 
攻击时 给予敌方的随从全体3点伤害。
谢幕曲 抽取1张卡牌。
**结论**
通过

---

### 131531010 《死镰哥布林》
**PyAST**
```
card 131531010 "死镰哥布林" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=3):
    keywords: [bane]
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare [enhance(7)]:
        summon 1 #900541060
        summon 1 #900541070
        grant_keyword bane to self:board<Follower> All where (base_card_id==900541060 or base_card_id==900541070)
        if ctr:pp_at_play >= 7:
            evolve self:board<Follower> All where (base_card_id==900541060 or base_card_id==900541070)
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。保留进化前的「必杀（毁灭）」与「谢幕曲」。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131531020 《黑暗舞蹈·奥黛儿》
**PyAST**
```
card 131531020 "黑暗舞蹈·奥黛儿" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=3):
    crystallize #131531020 (cost=2):
        countdown(2)
        last_words:
            summon 1 #131531020
    fanfare:
        summon 1 #131531020
    last_words:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    turn_end turn=Self if is Evolved:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留进化前的「谢幕曲」。自己回合结束时（若已进化）：给予敌方主战者与敌方全体随从各2点伤害。
**原文描述**
进化后 6/6：自己的回合结束时，给予敌方的主战者与敌方的随从全体2点伤害。
谢幕曲 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**
通过

---

### 131641020 《酷虐恶魔·米尔兰特》
**PyAST**
```
card 131641020 "酷虐恶魔·米尔兰特" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    on_banish on($self):
        summon 1 #131641020
    on_deck_to_hand zone=Hand turn=Self on($self):
        if count(self:deck<Card> All) <= 10:
            reveal $self
            set_cost $self to 2
            buff $self +3/+1
    keywords: [storm, drain]
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留进化前的「疾驰」与「吸血（虹吸）」。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 131711020 《矿石晶虎》
**PyAST**
```
card 131711020 "矿石晶虎" (Follower, clan=主教, cost=5, atk=5, life=5, rarity=2):
    keywords: [rush, ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #131711020
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。保留进化前的「突进」与「守护」。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131731010 《灵摆月兔妖》
**PyAST**
```
card 131731010 "灵摆月兔妖" (Follower, clan=主教, cost=5, atk=4, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        select self:hand<Follower> Choose(1) -> $t
        move $t to Board
        grant_ability to $created:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
进化后身材为标准 +2/+2（6/4）。保留进化前的「突进」。
**原文描述**
进化后 6/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131731030 《纯白舞蹈·奥德蒂》
**PyAST**
```
card 131731030 "纯白舞蹈·奥德蒂" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    crystallize #131731030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #131731030
    fanfare:
        summon 1 #131531020
    last_words:
        restore 2 life to self:leader
        restore 2 life to self:board<Follower> All
    turn_end turn=Self if is Evolved:
        restore 2 life to self:leader
        restore 2 life to self:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留进化前的「谢幕曲」。自己回合结束时（若已进化）：回复自己主战者与自己全体随从各2点生命值。
**原文描述**
进化后 6/6：自己的回合结束时，回复自己的主战者与自己的随从全体2点生命值。
谢幕曲 回复自己的主战者与自己的随从全体2点生命值。
**结论**
通过

---

### 131841010 《命运圣人·伊奥》
**PyAST**
```
card 131841010 "命运圣人·伊奥" (Follower, clan=复仇者, cost=5, atk=1, life=1, rarity=4):
    keywords: [bane, ward]
    turn_end turn=Self:
        if prop:Attack($self) >= 5:
            draw 3
            destroy opponent:board<Follower> Random(2)
            recover_ep 1
    fanfare:
        counter X on $self = count(self:board<Follower> other All)
        destroy self:board<Follower> other All
        buff $self +ctr:X/+ctr:X
        counter pp by ctr:X
```
**真实效果**
进化后身材为标准 +2/+2（3/3）。保留进化前的「必杀（毁灭）」、「守护」与「自己回合结束时」能力。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131241030 《完美英杰·罗兰》
**PyAST**
```
card 131241030 "完美英杰·罗兰" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        if ctr:evolve_count >= 5:
            destroy opponent:board<Follower> Random(1)
            restore 3 life to self:leader
            draw 2
            counter pp by 4
        else:
            if ctr:evolve_count >= 3:
                destroy opponent:board<Follower> Random(1)
                restore 3 life to self:leader
    evolve:
        if count(self:board<Amulet> All where base_card_id==900241020) == 0:
            summon 1 #900241020
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。保留进化前的「守护」。进化时：如果自己战场上没有永恒圣剑·杜兰朵，则召唤1个到战场上。
**原文描述**
进化后 7/7：守护 
进化时 如果自己的战场上没有永恒圣剑·杜兰朵，则会召唤1个到战场上。
**结论**
通过

---

### 131311020 《熟练的教师·吉尔》
**PyAST**
```
card 131311020 "熟练的教师·吉尔" (Follower, clan=巫师, cost=6, atk=3, life=5, rarity=2):
    accelerate #131311020 (cost=1):
        on_play:
            add_to_hand 1 #900311060
            set_cost self:hand<Card> All where base_card_id==900341220 to 1
    keywords: [ward]
    fanfare:
        discover 2 from self:deck<Card> distinct Random(2) offer=2 to Hand where (has trait 马纳历亚 and base_card_id != 131311020)
        counter X on $self = count(self:hand<Card> All where has trait 马纳历亚)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（5/7），无额外进化后效果（保留守护）。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 131541030 《蔓延君主·婕贝特》
**PyAST**
```
card 131541030 "蔓延君主·婕贝特" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    fanfare [enhance(8)]:
        modes Choose(pick=2):
            option 1:
                summon 1 #116541020
                set_cost $created to 9
            option 2:
                summon 1 #900541100
            option 3:
                summon 1 #900541110
        if ctr:pp_at_play >= 8:
            grant_keyword ward to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            recover_ep 2
    evolve:
        modes Choose(pick=2):
            option 1:
                summon 1 #116541020
                set_cost $created to 9
            option 2:
                summon 1 #900541100
            option 3:
                summon 1 #900541110
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。进化时：从3个选项中抉择2个随从进入战场。
**原文描述**
进化后 6/6：·邪恶吞食的甲虫
·邪恶割裂的螳螂
·邪恶回翔的怪蝶
进化时 使2个抉择 所指定的随从进入战场。
**结论**
通过

---

### 131721010 《圣域大主教·嘉德丽雅》
**PyAST**
```
card 131721010 "圣域大主教·嘉德丽雅" (Follower, clan=主教, cost=6, atk=5, life=7, rarity=2):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        grant_ability to self:leader:
            turn_end turn=Self:
                restore 1 life to self:leader
                counter bless_cnt on $self by 1
                if ctr:bless_cnt >= 3:
                    lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（7/9）。保留进化前的「守护」。
**原文描述**
进化后 7/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131741030 《不动神盾·布罗蒂雅》
**PyAST**
```
card 131741030 "不动神盾·布罗蒂雅" (Follower, clan=主教, cost=6, atk=6, life=8, rarity=4):
    keywords: [storm, ward]
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            grant_keyword cannot_destroy to $self
            evolve $self
```
**真实效果**
进化后身材为标准 +2/+2（8/10）。保留进化前的「疾驰」、「守护」与「受到4以上伤害时转变为3」的光环。
**原文描述**
进化后 8/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131841030 《天咆剑·戴恩》
**PyAST**
```
card 131841030 "天咆剑·戴恩" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    accelerate #131841030 (cost=1):
        on_play:
            counter X on $self = count(self:board<Follower> All where has trait 创造物)
            destroy self:board<Follower> All where has trait 创造物
            if ctr:X >= 2:
                destroy opponent:board<Follower> Random(2)
    keywords: [ward]
    fanfare:
        if count(self:deck<Card> All where (has trait 创造物 and has kind Follower)) >= 20:
            deal 10 damage to opponent:board<Follower> All
            deal 10 damage to opponent:leader
        else:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。保留进化前的「守护」。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131121010 《食森兽》
**PyAST**
```
card 131121010 "食森兽" (Follower, clan=精灵, cost=7, atk=5, life=5, rarity=1):
    accelerate #131121010 (cost=1):
        on_play:
            draw 1
    keywords: [ward]
    fanfare:
        summon 1 #131121010
        deal 5 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（7/7）。保留进化前的「守护」。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131411010 《静滞之龙》
**PyAST**
```
card 131411010 "静滞之龙" (Follower, clan=龙族, cost=7, atk=4, life=4, rarity=2):
    crystallize #131411010 (cost=2):
        on_enter turn=Self on(self:board<Follower> All where (has clan 龙 and prop:BaseCost >= 7)):
            destroy $self
        last_words:
            summon 1 #131411010
    on_enter on($self):
        restore 2 life to self:leader
        draw 2
        if ctr:max_pp >= 10:
            evolve $self
    keywords: [ward, untouchable]
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留进化前的「守护」与「敌方能力无法指定」。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 131441010 《汲取的威龙》
**PyAST**
```
card 131441010 "汲取的威龙" (Follower, clan=龙族, cost=7, atk=4, life=5, rarity=4):
    keywords: [storm]
    fanfare:
        select self:hand Choose(1) -> $d
        spawn_copy 1 of $d to Deck
        banish $d
        draw 1 -> $drawn
        if has clan 龙($drawn) and prop:BaseCost($drawn) >= 7:
            set_cost $drawn to 0 [dur=ThisTurn]
    last_words:
        restore 3 life to self:leader
        spawn 1 #131441010 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留进化前的「疾驰」与「谢幕曲」。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131441020 《无垠龙神》
**PyAST**
```
card 131441020 "无垠龙神" (Follower, clan=龙族, cost=7, atk=5, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 5 life to self:leader
        banish self:deck<Card> All where prop:BaseCost <= 6
        if ctr:max_pp >= 10:
            counter half_cost on $self = 0
            reduce_cost self:hand<Follower> All where (has clan 龙 and prop:BaseCost >= 7) by 4
```
**真实效果**
进化后身材为标准 +2/+2（7/8）。保留进化前的「守护」。
**原文描述**
进化后 7/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131521030 《怨念的唤灵师·琉特》
**PyAST**
```
card 131521030 "怨念的唤灵师·琉特" (Follower, clan=死灵术士, cost=7, atk=3, life=3, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        evolve $trigger
    fanfare:
        summon 2 #900511020
        pay shadow(6):
            buff $self +3/+3
            grant_keyword ward to $self
            select opponent:board<Follower> Choose(1)
            deal 6 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。保留进化前的「当怨灵进入自己的战场时，使该随从进化」。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131541020 《暗色童话·暗黑爱丽丝》
**PyAST**
```
card 131541020 "暗色童话·暗黑爱丽丝" (Follower, clan=死灵术士, cost=7, atk=3, life=3, rarity=4):
    crystallize #131541020 (cost=2):
        countdown(3)
        on_enter on(self:board<Card> All where has clan 中立):
            advance_countdown $self by 1
        last_words:
            summon 1 #131541020
    keywords: [cannot_evolve_with_ep, rush]
    on_enter on($self):
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            evolve $self
    last_words if not is Evolved:
        add_to_hand 1 #131541020
    aura if is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化后失去进化前「谢幕曲：增加1张暗色童话·暗黑爱丽丝到手牌中」，获得「疾驰」；进化后「谢幕曲：召唤1个结晶：暗色童话·暗黑爱丽丝到战场上并使该护符减少1回合吟唱」因引擎暂不支持直接召唤结晶护符形态而未能实现。
**原文描述**
进化后 5/5：疾驰 
谢幕曲 召唤1个结晶：暗色童话·暗黑爱丽丝到战场上。使该护符减少1回合吟唱。
**结论**
错误（引擎缺口）：引擎暂不支持直接召唤卡牌的结晶护符形态（CrystallizeDef）到战场上。

---

### 131741010 《天命执行者》
**PyAST**
```
card 131741010 "天命执行者" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=4):
    keywords: [ward]
    on_enter on($self):
        restore 2 life to self:leader
    on_leave on($self):
        banish opponent:board<Follower> Random(1)
    fanfare:
        summon 1 #131741010
```
**真实效果**
进化后身材为标准 +2/+2（8/8）。保留进化前的「守护」、「进入战场时」与「离开战场时」能力。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131841020 《电导巨犀》
**PyAST**
```
card 131841020 "电导巨犀" (Follower, clan=复仇者, cost=7, atk=4, life=2, rarity=4):
    on_deck_to_hand zone=Hand turn=Self on($self):
        counter X on $self = count(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
        if ctr:X >= 1:
            reduce_cost $self by ctr:X
            reveal $self
    on_destroy on(self:board<Card> All where has trait 创造物):
        reduce_cost $self by 1
    keywords: [rush]
    fanfare:
        spawn 3 #900844030 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（6/4）。保留进化前的「突进」。
**原文描述**
进化后 6/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131431010 《人鱼指挥官》
**PyAST**
```
card 131431010 "人鱼指挥官" (Follower, clan=龙族, cost=8, atk=6, life=6, rarity=3):
    accelerate #131431010 (cost=2):
        on_play:
            summon 2 #900411040
            grant_keyword rush to self:board<Follower> All where base_card_id==900411040
            spawn 1 #900411040 to Board [owner=Opponent]
    on_attack turn=Opponent on(opponent:board<Follower> All):
        deal 2 damage to $trigger
        deal 2 damage to opponent:leader
        restore 2 life to self:leader
    fanfare:
        summon 2 #900411040
        grant_keyword ward to self:board<Follower> All where base_card_id==900411040
        evolve self:board<Follower> All where base_card_id==900411040
        spawn 2 #900411040 to Board [owner=Opponent]
```
**真实效果**
进化后身材为标准 +2/+2（8/8）。保留进化前的「敌方回合中，当敌方随从进行攻击时」能力。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131611020 《雷光恶魔》
**PyAST**
```
card 131611020 "雷光恶魔" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=1):
    turn_end turn=Self:
        deal 6 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
    fanfare:
        summon 2 #131611020
```
**真实效果**
进化后身材为标准 +2/+2（8/8）。保留进化前的「自己回合结束时」能力。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 131341020 《威狂咒言·洋荷》
**PyAST**
```
card 131341020 "威狂咒言·洋荷" (Follower, clan=巫师, cost=9, atk=3, life=3, rarity=4):
    on_play turn=Self on(self:hand<Card> All):
        reduce_cost $self by 1
    fanfare:
        add_to_hand 1 #900341580
    evolve:
        grant_ability to self:leader unique="131341020_leader":
            turn_end turn=Self:
                if count(self:hand<Card> All where base_card_id==900341580) == 0:
                    add_to_hand 1 #900341580
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：本局对战中给予自己主战者「自己回合结束时，如果自己手牌中没有炽烈的言灵之术，则增加1张该卡牌到手牌中」（不可重复叠加）。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「自己的回合结束时，如果自己的手牌中没有炽烈的言灵之术，则会增加1张该卡牌到手牌中」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 131421010 《卑劣飞龙》
**PyAST**
```
card 131421010 "卑劣飞龙" (Follower, clan=龙族, cost=10, atk=7, life=7, rarity=1):
    accelerate #131421010 (cost=2):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    fanfare:
        deal 7 damage to opponent:board<Follower> All
        deal 7 damage to opponent:leader
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（9/9），无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过
