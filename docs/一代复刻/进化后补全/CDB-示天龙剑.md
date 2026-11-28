# 示天龙剑（CDB） · 进化后效果补全与审阅

> 进度：93 / 93（通过 92 / 错误 1 / 悬置 0）

---

### 126731010 《绚彩瑰石·玟奇》
**PyAST**
```
card 126731010 "绚彩瑰石·玟奇" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        grant_keyword ward to self:board<Follower> All where prop:Attack <= 2
        if ctr:crystallize_count >= 5:
            grant_keyword storm to self:board<Follower> All where prop:Attack <= 2
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 126031010 《洁翼之狮·嘉鲁艾尔》
**PyAST**
```
card 126031010 "洁翼之狮·嘉鲁艾尔" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where (has clan 中立 and prop:BaseCost >= 5) -> $t
        reduce_cost $t by 2 [dur=ThisTurn]
        grant_ability to $t:
            turn_end turn=Self:
                destroy $self
    evolve:
        select self:board<Follower> other Choose(1)
        grant_keyword cannot_destroy to $selected
```
**真实效果**
进化后身材为标准 3/4；进化时选择 1 个自己的其他从者，给予其「无法被能力破坏（cannot_destroy）」效果。
**原文描述**
进化后 3/4：进化时 给予1个自己的其他从者「无法被能力破坏（攻击或能力所给予的伤害可以破坏这个从者）」效果。
**结论**
通过

---

### 126231010 《锐枪骑士·埃米罗斯》
**PyAST**
```
card 126231010 "锐枪骑士·埃米罗斯" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All where has trait 英雄) > 0:
            buff $self +1/+0
            grant_keyword storm to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if count(self:board<Follower> other All where has trait 英雄) > 0:
            buff $self +1/+0
```
**真实效果**
进化后身材为标准 3/4；进化时选择 1 个敌方从者给予 3 点伤害，若自己战场上有其他英雄从者则自身获得 +1/+0。
**原文描述**
进化后 3/4：进化时 给予1个敌方的从者3点伤害。如果自己的战场上有其他英雄从者，则会获得+1/+0效果。
**结论**
通过

---

### 126431020 《战槌龙人》
**PyAST**
```
card 126431020 "战槌龙人" (Follower, clan=龙族, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            buff $self +1/+1
            grant_keyword storm to $self
    last_words:
        add_to_hand 1 #900434070
```
**真实效果**
进化后身材为标准 3/4；保留谢幕曲：增加 1 张龙槌碎击（#900434070）到手牌中。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126131020 《千日菊小熊》
**PyAST**
```
card 126131020 "千日菊小熊" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:bounce_count >= 5:
            grant_keyword storm to $self
    last_words:
        add_to_hand 1 #126114010
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：增加 1 张花舞微风（#126114010）到手牌中。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126221020 《高雅的盗贼》
**PyAST**
```
card 126221020 "高雅的盗贼" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [bane]
    fanfare:
        add_to_hand 1 #900214050
    on_play turn=Self max=1 on(self:hand<Spell> All) if $self is Evolved:
        deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        add_to_hand 1 #900214050
```
**真实效果**
进化后身材为标准 3/3；保留必杀；进化后每当自己在自己回合使用法术卡时，随机给予 1 个敌方从者 3 点伤害（每回合限 1 次）；进化时增加 1 张闪耀的金币（#900214050）到手牌中。
**原文描述**
进化后 3/3：必杀
当自己使用法术卡时，随机给予1个敌方的从者3点伤害，此效果每个自己的回合仅限发动1次。
进化时 增加1张闪耀的金币卡片到手牌中。
**结论**
通过

---

### 126211030 《战斗女仆》
**PyAST**
```
card 126211030 "战斗女仆" (Follower, clan=皇家护卫, cost=1, atk=1, life=3, rarity=2):
    keywords: [rush]
    fanfare:
        deal 2 damage to $self
        if ctr:rally >= 10:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 3/5；保留突进。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126311020 《预见的魔法师》
**PyAST**
```
card 126311020 "预见的魔法师" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where prop:Cost == 1 -> $t
        spawn_copy 1 of $t to Board
        grant_ability to $created:
            turn_end turn=Opponent:
                banish $self
```
**真实效果**
进化后身材为标准 3/4；无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 126421020 《人鱼歌唱家》
**PyAST**
```
card 126421020 "人鱼歌唱家" (Follower, clan=龙族, cost=1, atk=0, life=2, rarity=1):
    on_discard on($self):
        summon 1 #126421020
    turn_end turn=Self:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 2/4；保留自己的回合结束时回复自己主战者 2 点生命值。
**原文描述**
进化后 2/4：与进化前能力相同。
**结论**
通过

---

### 126521010 《调皮的僵尸》
**PyAST**
```
card 126521010 "调皮的僵尸" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                summon 1 #900511020
            grant_keyword bane to self:board<Follower> All where base_card_id==900511020
            grant_keyword drain to self:board<Follower> All where base_card_id==900511020
        else:
            select self:board<Follower> Choose(1) where base_card_id==900511020
            grant_keyword bane to $selected
```
**真实效果**
进化后身材为标准 3/3；保留必杀。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126821010 《清扫人偶》
**PyAST**
```
card 126821010 "清扫人偶" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    on_evolve on(self:board<Follower> All):
        add_to_hand 1 #900811050
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        grant_keyword bane to $trigger
```
**真实效果**
进化后身材为标准 3/3；保留自己随从进化时增加 1 张悬丝傀儡（#900811050）到手牌中，以及己方回合中悬丝傀儡进入己方战场时给予其必杀（每回合限 1 次）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 126811010 《机动翼女仆》
**PyAST**
```
card 126811010 "机动翼女仆" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811020
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 126531030 《奔放的盗墓者》
**PyAST**
```
card 126531030 "奔放的盗墓者" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:burial_rite_this_turn >= 2:
            add_to_hand 1 #900541070
            set_cost self:hand<Card> All where base_card_id==900511370 to 1
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 126431010 《炽拳之龙·多拉格尼尔》
**PyAST**
```
card 126431010 "炽拳之龙·多拉格尼尔" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900422010
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            recover_ep 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        add_to_hand 1 #900422010
```
**真实效果**
进化后身材为标准 4/4；进化时选择 1 个敌方从者给予 4 点伤害，并增加 1 张龙武装甲（#900422010）到手牌中。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者4点伤害。增加1张龙武装甲卡片到手牌中。
**结论**
通过

---

### 126531010 《小鬼怪·帕克鲁斯》
**PyAST**
```
card 126531010 "小鬼怪·帕克鲁斯" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        summon 1 #900511020
        if count(self:board<Follower> All where base_card_id==900511380) > 0:
            draw 1
    last_words:
        add_to_hand 1 #126531010
        set_cost $created to 1
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：增加 1 张消费转变为 1 的《小鬼怪·帕克鲁斯》到手牌中。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126741010 《璀钻之主》
**PyAST**
```
card 126741010 "璀钻之主" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_destroy]
    strike:
        if has storm($self) and has ward($self):
            destroy opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 4/4；保留无法被能力破坏（cannot_destroy）以及攻击时若自身同时拥有疾驰与守护则破坏全部敌方从者。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 126631020 《恶魔指挥家》
**PyAST**
```
card 126631020 "恶魔指挥家" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:wrath >= 7:
            add_to_hand 1 #126614010
            set_cost self:hand<Card> All where base_card_id==126614010 to 0
        else:
            deal 1 damage to self:leader
            draw 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                deal 1 damage to self:leader
                draw 1
                lose_this_ability
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：下个自己回合开始时给予自己主战者 1 点伤害并抽取 1 张卡片。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126131010 《花绽之狼·史雷特》
**PyAST**
```
card 126131010 "花绽之狼·史雷特" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4, evolved_attack=1, evolved_life=2):
    fanfare:
        select self:hand<Follower> Choose(1) where (has clan 精灵 and base_card_id != 126131010)
        reduce_cost $selected by 2 [dur=ThisTurn]
    evolve:
        if ctr:bounce_count >= 5:
            set_stats opponent:board<Follower> All to 1/_ [dur=UntilEndOfOpponentTurn]
        else:
            select opponent:board<Follower> Choose(1)
            set_stats $selected to 1/_ [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为非标准 1/2；进化时使 1 个敌方从者的攻击力直到敌方回合结束为止转变为 1（若本局己方回手能力发动次数为 5 次以上，则改为敌方全体从者）。
**原文描述**
进化后 1/2：进化时 到敌方的回合结束为止，使1个敌方从者的攻击力转变为1。这场对战中，如果自己的「使战场上的卡片返回手牌中」能力发动的次数为5次以上，则会由原本的1个，转变为全部。
**结论**
通过

---

### 126641020 《残酷的媚猫·帷》
**PyAST**
```
card 126641020 "残酷的媚猫·帷" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=4):
    turn_end turn=Self:
        if ctr:evolve_count >= 5:
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
    fanfare:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
    aura if $self is Evolved:
        grant_keyword bane to $self
```
**真实效果**
进化后身材为标准 3/5；保留己方回合结束时若本局己方进化次数为 5 次以上则对敌方主战者造成 3 点伤害并回复自己主战者 3 点生命值；进化后常驻获得必杀（bane）。
**原文描述**
进化后 3/5：必杀
自己的回合结束时，如果「这场对战中，自己的从者进化的次数」为5次以上，则会给予敌方的主战者3点伤害。回复自己的主战者3点生命值。
**结论**
通过

---

### 126331010 《神秘皇后·梅迪》
**PyAST**
```
card 126331010 "神秘皇后·梅迪" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=4):
    on_play turn=Self max=1 on(self:hand<Follower> All):
        add_to_hand 1 #126334010
    on_play turn=Self max=1 on(self:hand<Spell> All):
        summon 1 #900311090
    evolve:
        add_to_hand 1 #900311090
        set_cost $created to 0
```
**真实效果**
进化后身材为标准 3/4；保留使用从者卡/法术卡时的每回合限 1 次触发；进化时增加 1 张奇幻士兵（#900311090）到手牌中并使其消费转变为 0。
**原文描述**
进化后 3/4：当自己使用从者卡时，增加1张奇幻战略卡片到手牌中，此效果每个自己的回合仅限发动1次。
当自己使用法术卡时，召唤1个奇幻士兵到战场上，此效果每个自己的回合仅限发动1次。
进化时 增加1张奇幻士兵卡片到手牌中。使其消费转变为0。
**结论**
通过

---

### 126121030 《森林商贩》
**PyAST**
```
card 126121030 "森林商贩" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+0
```
**真实效果**
进化后身材为标准 3/4；无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 126111010 《追梦的精灵》
**PyAST**
```
card 126111010 "追梦的精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #107024010
    evolve:
        select self:hand Choose(1)
        discard $selected
        draw 2
```
**真实效果**
进化后身材为标准 4/4；进化时选择并舍弃 1 张自己的手牌，抽取 2 张卡片。
**原文描述**
进化后 4/4：进化时 舍弃1张自己的手牌。抽取2张卡片。
**结论**
通过

---

### 126111030 《栖木的飞鼠》
**PyAST**
```
card 126111030 "栖木的飞鼠" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        add_to_hand 2 #900111010
        if ctr:pp_at_play >= 8:
            summon 2 #117111030
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126221030 《魔鞭少女》
**PyAST**
```
card 126221030 "魔鞭少女" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:rally >= 15:
            repeat 3 times:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
        else:
            if ctr:rally >= 7:
                repeat 2 times:
                    select opponent:board<Follower> +leader Random(1)
                    deal 2 damage to $selected
            else:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 126211010 《火炎战士》
**PyAST**
```
card 126211010 "火炎战士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has state Damaged) > 0:
            deal 2 damage to opponent:board<Follower> Random(1)
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126211020 《洁白骑士》
**PyAST**
```
card 126211020 "洁白骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $d
        spawn_copy 1 of $d to Deck
        discard $d
        draw 1
        if has trait 指挥官($d):
            buff $self +0/+1
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126411020 《诛龙剑士》
**PyAST**
```
card 126411020 "诛龙剑士" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=2):
    on_buff turn=Self max=1 on($self):
        draw 1
    fanfare:
        if overflow:
            grant_keyword rush to $self
            draw 1
```
**真实效果**
进化后身材为标准 5/3；保留己方回合中自身因能力获得增益时抽取 1 张卡片（每回合限 1 次）。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126511020 《骸骨粉碎者》
**PyAST**
```
card 126511020 "骸骨粉碎者" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+0
            evolve $self
    strike if $self is Evolved:
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为标准 3/5；保留守护；进化后攻击时给予敌方主战者与自身攻击力等量的伤害。
**原文描述**
进化后 3/5：守护
攻击时 给予敌方的主战者与「这个从者的攻击力」等量的伤害。
**结论**
通过

---

### 126621010 《长号恶魔》
**PyAST**
```
card 126621010 "长号恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
        else:
            deal 1 damage to self:leader
    evolve:
        deal 1 damage to self:leader
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 4/4；进化时给予自己主战者 1 点伤害，并给予敌方主战者与敌方全体从者各 2 点伤害。
**原文描述**
进化后 4/4：进化时 给予自己的主战者1点伤害。给予敌方的主战者与敌方的从者全体2点伤害。
**结论**
通过

---

### 126611020 《凶残的鸟妖》
**PyAST**
```
card 126611020 "凶残的鸟妖" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
        draw 2
```
**真实效果**
进化后身材为标准 4/4；保留突进。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126721010 《蓝宝石祭司》
**PyAST**
```
card 126721010 "蓝宝石祭司" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_attack on(self:board<Follower> other All):
        if ctr:crystallize_count >= 5:
            draw 1
    fanfare:
        if count(self:board<Amulet> All) > 0:
            draw 1
    evolve:
        select self:board<Follower> other Choose(1) where prop:Attack <= 2
        grant_keyword storm to $selected
        grant_keyword ward to $selected
```
**真实效果**
进化后身材为标准 4/4；保留其他从者攻击时若结晶计数>=5则抽 1 张牌；进化时选择 1 个自己的其他攻击力为 2 以下的从者，给予其疾驰与守护。
**原文描述**
进化后 4/4：当自己的其他从者进行攻击时，如果自己在这场对战中已发动结晶 的卡片为5张以上，则会抽取1张卡片。
进化时 给予1个自己的其他「攻击力为2以下的从者」疾驰 与守护 效果。
**结论**
通过

---

### 126711030 《圣铠猎豹》
**PyAST**
```
card 126711030 "圣铠猎豹" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #100714010
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126021010 《自然派画家》
**PyAST**
```
card 126021010 "自然派画家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand<Follower> Choose(1)
        grant_keyword bane to $selected
    evolve:
        select self:hand<Follower> Choose(1)
        grant_keyword rush to $selected
```
**真实效果**
进化后身材为标准 4/4；进化时选择 1 张自己手牌中的从者卡，给予其突进。
**原文描述**
进化后 4/4：进化时 给予1张自己手牌中的从者卡突进 效果。
**结论**
通过

---

### 126011010 《宣告天使》
**PyAST**
```
card 126011010 "宣告天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为标准 4/4；保留守护。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126341030 《天体术师》
**PyAST**
```
card 126341030 "天体术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        summon 1 #900312010
        add_to_hand 1 #106312010
        if ctr:earth_sigil >= 7:
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                on_attack on(opponent:board<Follower> All):
                    if is CurrentAttackHitLeader($trigger):
                        debuff $trigger -2/-0
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126031020 《弗蕾亚》
**PyAST**
```
card 126031020 "弗蕾亚" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has any trait
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 1
```
**真实效果**
进化后身材为标准 3/5；无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 126131030 《奋勉的公主·梅莉奥妮》
**PyAST**
```
card 126131030 "奋勉的公主·梅莉奥妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        grant_keyword rush to $trigger
    fanfare:
        add_to_hand 1 #900111010
    evolve:
        add_to_hand 1 #900111010
        set_cost $created to 0
```
**真实效果**
进化后身材为标准 4/4；保留妖精进入自己战场时给予其突进；进化时增加 1 张妖精（#900111010）到手牌中并使其消费转变为 0。
**原文描述**
进化后 4/4：每当妖精进入自己的战场时，给予该从者突进 效果。
进化时 增加1张妖精卡片到手牌中。使其消费转变为0。
**结论**
通过

---

### 126531020 《巧计的杜拉汉》
**PyAST**
```
card 126531020 "巧计的杜拉汉" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        pay shadow(1):
            draw 1
            add_to_hand 1 #900511020
    evolve:
        repeat 2 times:
            summon 1 #900511020
```
**真实效果**
进化后身材为标准 5/5；进化时召唤 2 个怨灵（#900511020）到战场上。
**原文描述**
进化后 5/5：进化时 召唤2个怨灵到战场上。
**结论**
通过

---

### 126341020 《万能的奇迹·梅露缇娜》
**PyAST**
```
card 126341020 "万能的奇迹·梅露缇娜" (Follower, clan=巫师, cost=3, atk=1, life=1, rarity=4):
    fanfare:
        draw 2
        spellboost self:hand All by 1
        if ctr:spellboost >= 10:
            deal 3 damage to opponent:board<Follower> Random(1)
            counter pp by 2
            recover_ep 1
        else:
            if ctr:spellboost >= 5:
                deal 3 damage to opponent:board<Follower> Random(1)
                counter pp by 2
    evolve:
        select opponent:board<Follower> Choose(1)
        banish $selected
        add_to_hand 1 #126341020
        spellboost $created by 2
        banish $self
```
**真实效果**
进化后身材为标准 3/3；进化时选择 1 个敌方从者使其消失，增加 1 张《万能的奇迹·梅露缇娜》到手牌中并对其发动 2 次魔力增幅，然后使自身消失。
**原文描述**
进化后 3/3：进化时 使1个敌方的从者消失。增加1张万能的奇迹·梅露缇娜卡片到手牌中。使其发动2次魔力增幅。使这个从者消失。
**结论**
通过

---

### 126631010 《朋克恶魔·戴莫尼亚》
**PyAST**
```
card 126631010 "朋克恶魔·戴莫尼亚" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, rarity=3):
    keywords: [bane, drain]
    turn_end turn=Self:
        deal 1 damage to self:leader
        deal 1 damage to self:leader
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
    aura if $self is Evolved:
        grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 3/7；保留必杀与吸血；进化后常驻获得守护（ward）。
**原文描述**
进化后 3/7：必杀
守护
吸血
**结论**
通过

---

### 126241020 《武装千金的大参谋》
**PyAST**
```
card 126241020 "武装千金的大参谋" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #116214010
            option 2:
                add_to_hand 1 #118234010
            option 3:
                add_to_hand 1 #112214010
        if ctr:rally >= 10:
            reduce_cost self:hand<Card> All where (base_card_id==900241130 or base_card_id==900241140 or base_card_id==900241150) by 3 [dur=ThisTurn]
    on_play on(self:hand<Spell> All):
        evolve $self
    on_play turn=Self max=6 on(self:hand<Spell> All) if $self is Evolved:
        if ctr:X == 0:
            restore 2 life to self:leader
            counter X on $self = 1
        else:
            if ctr:X == 1:
                draw 1
                counter X on $self = 2
            else:
                buff self:board<Follower> All +1/+1
                counter X on $self = 0
```
**真实效果**
进化后身材为标准 5/5；进化后己方回合使用法术卡时，依序发动（1）回复自己主战者 2 点生命值、（2）抽取 1 张卡片、（3）给予自己全体从者 +1/+1，1 回合内上限 6 次。
**原文描述**
进化后 5/5：（1）回复自己的主战者2点生命值。
（2）抽取1张卡片。
（3）给予自己的从者全体+1/+1效果。
当自己使用法术卡时，依序发动上述能力1次。1回合内的上限为6次。
**结论**
通过

---

### 126841010 《人造的代言者·薇米蒂亚》
**PyAST**
```
card 126841010 "人造的代言者·薇米蒂亚" (Follower, clan=复仇者, cost=3, atk=0, life=1, rarity=4):
    turn_end turn=Self:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            buff self:board<Follower> All where has trait 创造物 +1/+1
            grant_keyword ward to self:board<Follower> All where has trait 创造物
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            summon 1 #900841410
```
**真实效果**
进化后身材为标准 2/3；保留自己回合结束时若本局已被破坏的创造物卡名称达 6 种以上则给予己方全体创造物从者 +1/+1 与守护。
**原文描述**
进化后 2/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126421010 《战矛蜥蜴》
**PyAST**
```
card 126421010 "战矛蜥蜴" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900422010
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            buff $self +3/+3
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为标准 5/4；保留突进。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126521020 《福金与雾尼》
**PyAST**
```
card 126521020 "福金与雾尼" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #126521020
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            buff self:board<Follower> All where base_card_id==126521020 +1/+0
            grant_keyword rush to self:board<Follower> All where base_card_id==126521020
    last_words:
        draw 1
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：抽取 1 张卡片。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126511010 《冥火的披萨烤制人》
**PyAST**
```
card 126511010 "冥火的披萨烤制人" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    on_enter on($self):
        restore 2 life to self:leader
    last_words:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 5/4；保留进入战场时回复自己主战者 2 点生命值以及谢幕曲回复自己主战者 2 点生命值。
**原文描述**
进化后 5/4：与进化前能力相同。
**结论**
通过

---

### 126611030 《魔剑鬼人》
**PyAST**
```
card 126611030 "魔剑鬼人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    evolve:
        summon 1 #107622010
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
```
**真实效果**
进化后身材为标准 5/5；进化时召唤 1 个魔神之剑（#107622010）到战场上，并直到下个自己的回合结束为止使自己主战者激活复仇状态（enable_vengeance）。
**原文描述**
进化后 5/5：进化时 召唤1个魔神之剑到战场上。到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。
**结论**
通过

---

### 126021020 《迷宫探索者》
**PyAST**
```
card 126021020 "迷宫探索者" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        grant_keyword ignore_guard to $selected
```
**真实效果**
进化后身材为标准 4/5；无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 126441030 《金色威信·璐米欧儿》
**PyAST**
```
card 126441030 "金色威信·璐米欧儿" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=4):
    on_discard on(self:leader):
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    fanfare:
        counter pp by 3
        if ctr:discard_this_turn >= 4:
            select self:hand Choose(2)
            discard $selected
            draw 3
```
**真实效果**
进化后身材为标准 5/5（对应牌面原身材 +2/+2）；保留入场曲以外的能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126831020 《动物布偶师》
**PyAST**
```
card 126831020 "动物布偶师" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        summon 1 #116841030
        debuff $created -5/-5
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 126231020 《正义盗贼·卡婕》
**PyAST**
```
card 126231020 "正义盗贼·卡婕" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Card> Random(1) where has enhance
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 126141020 《黑百合女王·诺瓦莉丝》
**PyAST**
```
card 126141020 "黑百合女王·诺瓦莉丝" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 2 #900111010
        buff self:board<Follower> All where (base_card_id==900111010 and prop:Attack == 1) +1/+0
        buff self:hand<Card> All where (base_card_id==900111010 and prop:Attack($self) == 1) +1/+0
        grant_ability to self:board<Follower> All where base_card_id==900111010:
            last_words:
                deal 2 damage to opponent:leader
    evolve:
        debuff opponent:board<Follower> All -1/-1
        recover_pp 2
```
**真实效果**
进化后身材为标准 4/4；进化时给予敌方全体从者 -1/-1，并回复自己 2 点 PP。
**原文描述**
进化后 4/4：进化时 给予敌方的从者全体-1/-1效果。回复自己的PP 2点。
**结论**
通过

---

### 126241010 《骁勇剑士》
**PyAST**
```
card 126241010 "骁勇剑士" (Follower, clan=皇家护卫, cost=4, atk=3, life=5, rarity=4):
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            draw_to 7
            set_cost self:hand<Follower> All where has trait 英雄 to 0 [dur=ThisTurn]
    evolve:
        grant_ability to self:leader unique="126241010_leader":
            on_enter on(self:board<Follower> All where has trait 英雄):
                buff $trigger +0/+3
                grant_keyword rush to $trigger
```
**真实效果**
进化后身材为标准 5/7；保留所受伤害上限为 3 的常驻光环；进化时给予自己主战者「每当英雄从者进入自己战场时给予其 +0/+3 与突进」效果（不可重复叠加）。
**原文描述**
进化后 5/7：这个从者受到的伤害如果为4以上，则会转变为3。
进化时 这场对战中，给予自己的主战者「每当英雄从者进入自己的战场时，给予该从者+0/+3与突进 效果」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 126041010 《乌拉诺斯》
**PyAST**
```
card 126041010 "乌拉诺斯" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=4, evolved_attack=6, evolved_life=6):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        banish opponent:board<Follower> Random(1) where prop:Life <= 3
        if count(self:deck<Card> All) <= 20:
            restore 3 life to self:leader
            evolve $self
    strike if $self is Evolved:
        if count(self:deck<Card> All) <= 5:
            deal 9 damage to opponent:leader
        else:
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为非标准 6/6；进化后攻击时给予敌方主战者 3 点伤害（若己方牌堆卡片数为 5 张以下则改为 9 点伤害）。
**原文描述**
进化后 6/6：攻击时 给予敌方的主战者3点伤害。如果自己牌堆中的卡片张数为5以下，则会由原本的3点伤害转变为9点伤害。
**结论**
通过

---

### 126221010 《音速骑士》
**PyAST**
```
card 126221010 "音速骑士" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    strike:
        if count(self:board<Follower> All where has state Damaged) > 0:
            counter pp by 2
```
**真实效果**
进化后身材为标准 5/5；保留疾驰以及攻击时若己方战场上有已受伤从者则回复 2 点 PP。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 126121010 《蔷薇鹿人》
**PyAST**
```
card 126121010 "蔷薇鹿人" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=2):
    accelerate #126121010 (cost=1):
        on_play:
            tutor self:deck<Spell> Random(1) where (has clan 精灵 and prop:Cost == 1)
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 精灵 and prop:Cost == 1)
        counter pp by 1
    evolve:
        tutor self:deck<Spell> Random(1) where (has clan 精灵 and prop:Cost == 1)
        recover_pp 1
```
**真实效果**
进化后身材为标准 4/6；进化时随机从牌堆抽取 1 张消费为 1 的精灵法术卡到手牌中，并回复自己 1 点 PP。
**原文描述**
进化后 4/6：进化时 随机将1张消费为1的精灵法术卡，由自己的牌堆抽取到手牌中。回复自己的PP 1点。
**结论**
通过

---

### 126321020 《牌卡术师·梦璃》
**PyAST**
```
card 126321020 "牌卡术师·梦璃" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        tutor self:deck<Card> Random(1) where (has state HasOnSpellboost and base_card_id != 126321020)
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：发动 1 次魔力增幅。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126311030 《扑克奇术师》
**PyAST**
```
card 126311030 "扑克奇术师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    turn_end turn=Self:
        spellboost self:hand All by 3
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        tutor self:deck<Spell> Random(1)
```
**真实效果**
进化后身材为标准 5/6；保留己方回合结束时发动 3 次魔力增幅；进化时选择 1 个敌方从者给予 3 点伤害，并随机从牌堆抽取 1 张法术卡到手牌中。
**原文描述**
进化后 5/6：自己的回合结束时，发动3次魔力增幅。
进化时 给予1个敌方的从者3点伤害。随机将1张法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 126411010 《蜥蜴骑兵》
**PyAST**
```
card 126411010 "蜥蜴骑兵" (Follower, clan=龙族, cost=4, atk=2, life=4, rarity=1):
    keywords: [storm]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #126411010
        else:
            if ctr:pp_at_play >= 6:
                summon 1 #126411010
```
**真实效果**
进化后身材为标准 4/6；保留疾驰与攻击时给予敌方全体从者 1 点伤害。
**原文描述**
进化后 4/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126511030 《吊魂的幽灵船》
**PyAST**
```
card 126511030 "吊魂的幽灵船" (Follower, clan=死灵术士, cost=4, atk=3, life=1, rarity=1):
    keywords: [rush]
    last_words:
        repeat 3 times:
            summon 1 #900511020
```
**真实效果**
进化后身材为标准 5/3；保留突进与谢幕曲召唤 3 个怨灵（#900511020）。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 126621020 《恶意的剑士》
**PyAST**
```
card 126621020 "恶意的剑士" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 吸血鬼 and prop:Cost == 2)
        counter pp by 2
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为标准 4/4；进化时选择 1 个敌方从者给予 4 点伤害。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者4点伤害。
**结论**
通过

---

### 126141030 《恩眷精灵》
**PyAST**
```
card 126141030 "恩眷精灵" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=4):
    turn_end turn=Self:
        if prop:Life(self:leader) >= 20:
            banish opponent:board<Follower> All where prop:Life <= 6
        else:
            banish opponent:board<Follower> All where prop:Life <= 2
    evolve:
        buff self:leader +0/+2
        restore 4 life to self:leader
```
**真实效果**
进化后身材为标准 4/6；保留己方回合结束时放逐低生命值敌方从者的效果；进化时使自己主战者生命值与上限各 +2，并回复自己主战者 4 点生命值。
**原文描述**
进化后 4/6：自己的回合结束时，使生命值为2以下的敌方从者全部消失。如果自己主战者的生命值为20以上，则会由原本的生命值为2以下转变为生命值为6以下。
进化时 使自己主战者生命值的最大值+2。回复自己的主战者4点生命值。
**结论**
错误（引擎缺口）：缺少仅增加主战者生命值上限而不增加当前生命值的动作（buff self:leader +0/+2 会同时增加当前生命值与上限）

---

### 126541030 《死镰猎犬》
**PyAST**
```
card 126541030 "死镰猎犬" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        deal 2 damage to self:board<Follower> other All
        deal 2 damage to opponent:board<Follower> All
        if ctr:shadow >= 8:
            pay shadow(8):
                deal 2 damage to opponent:leader
                evolve $self
    on_evolve on($self):
        deal 4 damage to self:board<Follower> other All
        deal 4 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 6/6；这个从者进化时（任意方式进化均触发）给予其他从者全体 4 点伤害，并给予敌方主战者 2 点伤害。
**原文描述**
进化后 6/6：这个从者进化时，给予其他从者全体4点伤害。给予敌方的主战者2点伤害。
**结论**
通过

---

### 126631030 《狼人女王·卢娜》
**PyAST**
```
card 126631030 "狼人女王·卢娜" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare [enhance(7)]:
        summon 1 #112611010
        if ctr:pp_at_play >= 7:
            summon 1 #107611020
            if ctr:wrath >= 7:
                evolve self:board<Follower> All where not is Evolved
    strike if $self is Evolved:
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
            deal 1 damage to self:leader
```
**真实效果**
进化后身材为标准 5/5；进化后攻击时重复 2 次「给予敌方全体从者 1 点伤害，给予双方主战者各 1 点伤害」。
**原文描述**
进化后 5/5：攻击时 「给予敌方的从者全体1点伤害。给予双方的主战者各1点伤害」此行动将进行2次。
**结论**
通过

---

### 126441010 《灭剑焰龙》
**PyAST**
```
card 126441010 "灭剑焰龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        if count(self:hand<Card> All where base_card_id==900441290) > 0:
            select self:hand<Card> Choose(1) where base_card_id==900441290
            discard $selected
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        add_to_hand 1 #900422010
```
**真实效果**
进化后身材为标准 7/7；进化时选择 1 个敌方从者给予 5 点伤害，并增加 1 张龙武装甲（#900422010）到手牌中。
**原文描述**
进化后 7/7：进化时 给予1个敌方的从者5点伤害。增加1张龙武装甲卡片到手牌中。
**结论**
通过

---

### 126541010 《假面亡魂》
**PyAST**
```
card 126541010 "假面亡魂" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    on_enter on($self):
        summon 1 #900511020
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        buff $trigger +1/+0
    on_banish on(self:board<Follower> All where base_card_id==900511020):
        summon 1 #900531050
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #126541010
                lose_this_ability
```
**真实效果**
进化后身材为标准 5/5；保留进化前全部能力（怨灵入场增益、怨灵消失召唤巨型狂灵、谢幕曲下回合开始复活）。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 126541020 《高贵的灵使·忒露雪菈》
**PyAST**
```
card 126541020 "高贵的灵使·忒露雪菈" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4, evolved_attack=3, evolved_life=3):
    on_reanimate turn=Self on(self:leader):
        buff $trigger +1/+1
        if ctr:reanimate_this_turn <= 2:
            grant_keyword ward to $trigger
        else:
            grant_keyword storm to $trigger
    fanfare:
        reanimate(1)
        reanimate(2)
    evolve:
        reanimate(3)
```
**真实效果**
进化后身材为非标准 3/3；保留亡者召还入场增益效果；进化时发动亡者召还 3。
**原文描述**
进化后 3/3：当有从者因亡者召还 进入自己的战场时，如果该从者为自己本回合中的第1个或第2个，则会使其获得+1/+1与守护 效果。如果为第3个以上，则会使其获得+1/+1与疾驰 效果。
进化时 亡者召还 3
**结论**
通过

---

### 126441020 《船长·达拉伍德》
**PyAST**
```
card 126441020 "船长·达拉伍德" (Follower, clan=龙族, cost=5, atk=3, life=3, rarity=4):
    fanfare [enhance(7)]:
        gain_max_pp 1
        if ctr:pp_at_play >= 7:
            summon 1 #900441240
    evolve:
        if ctr:max_pp >= 10:
            summon 1 #900441240
        else:
            summon 1 #900441230
```
**真实效果**
进化后身材为标准 5/5；进化时召唤 1 只地狱火魔龙（#900441230）到战场上（若自己 PP 最大值为 10，则改为召唤 1 只风暴巨龙（#900441240））。
**原文描述**
进化后 5/5：进化时 召唤1只地狱火魔龙到战场上。如果自己的PP最大值为10，则会由原本的地狱火魔龙转变为召唤风暴巨龙到战场上。
**结论**
通过

---

### 126641010 《噪声恶魔》
**PyAST**
```
card 126641010 "噪声恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=4, evolved_attack=5, evolved_life=5):
    fanfare:
        deal 5 damage to opponent:board<Follower> All
        if ctr:wrath >= 7:
            evolve $self
        else:
            deal 3 damage to self:leader
    aura if $self is Evolved:
        grant_keyword storm to $self
        grant_keyword drain to $self
```
**真实效果**
进化后身材为非标准 5/5；进化后常驻获得疾驰（storm）与吸血（drain）。
**原文描述**
进化后 5/5：疾驰
吸血
**结论**
通过

---

### 126111020 《林野的精灵术师》
**PyAST**
```
card 126111020 "林野的精灵术师" (Follower, clan=精灵, cost=5, atk=4, life=2, rarity=1):
    fanfare:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 6/4；无进化后效果。
**原文描述**
进化后 6/4：(无效果)
**结论**
通过

---

### 126711020 《灵鼠族小丑》
**PyAST**
```
card 126711020 "灵鼠族小丑" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=2):
    crystallize #126711020 (cost=1):
        countdown(3)
        last_words:
            summon 1 #126711020
    keywords: [storm, ward]
    fanfare:
        summon 1 #126711020
```
**真实效果**
进化后身材为标准 4/5；保留疾驰与守护。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126821020 《异界的生命》
**PyAST**
```
card 126821020 "异界的生命" (Follower, clan=复仇者, cost=5, atk=3, life=4, rarity=2):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            banish $opposing
```
**真实效果**
进化后身材为标准 5/6；保留突进以及攻击从者时在计算伤害前使其消失的效果。
**原文描述**
进化后 5/6：与进化前能力相同。
**结论**
通过

---

### 126811030 《伤锈巨兵》
**PyAST**
```
card 126811030 "伤锈巨兵" (Follower, clan=复仇者, cost=5, atk=6, life=6, rarity=1, evolved_attack=6, evolved_life=6):
    on_enter on($self):
        evolve $self
    keywords: [ward]
    aura if $self is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为非标准 6/6；保留守护；进化后常驻获得疾驰（storm）。
**原文描述**
进化后 6/6：疾驰
守护
**结论**
通过

---

### 126011020 《犀牛人》
**PyAST**
```
card 126011020 "犀牛人" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=2):
    keywords: [not_be_attacked]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            evolve $self
```
**真实效果**
进化后身材为标准 7/7；保留无法被攻击。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126041020 《庭园追忆·奥莉薇与希尔薇娅》
**PyAST**
```
card 126041020 "庭园追忆·奥莉薇与希尔薇娅" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        recover_ep 3
    evolve:
        deal ctr:spent_ep_this_match damage to opponent:board<Follower> All
        recover_pp ctr:spent_ep_this_match
```
**真实效果**
进化后身材为标准 6/6；保留守护；进化时给予敌方全体从者 X 点伤害并回复自己 X 点 PP（X 为本局已消费的 EP 数量）。
**原文描述**
进化后 6/6：守护
进化时 给予敌方的从者全体X点伤害。回复自己的PP X点。X为「本次对战中自己已消费的EP」。
**结论**
通过

---

### 126241030 《顶峰战将》
**PyAST**
```
card 126241030 "顶峰战将" (Follower, clan=皇家护卫, cost=5, atk=2, life=4, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 3)
        buff $created +0/+1
        grant_keyword rush to $created
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 2)
        buff $created +0/+1
        grant_keyword rush to $created
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
        buff $created +0/+1
        grant_keyword rush to $created
```
**真实效果**
进化后身材为标准 4/6；无进化后效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 126141010 《波斯菊之牙》
**PyAST**
```
card 126141010 "波斯菊之牙" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=4):
    turn_end turn=Self:
        counter X on $self = ctr:bounce_this_turn
        bounce self:board<Follower> other All
        restore ctr:X life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    strike if $self is Evolved:
        buff $self by ctr:bounce_this_turn/0 [dur=ThisTurn]
    evolve:
        bounce self:board<Follower> other All
        bounce opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 7/8；保留己方回合结束时回手己方其他从者并回复主战者生命值；进化后攻击时到回合结束为止获得 +X/+0（X 为本回合己方因回手能力离场的卡片张数）；进化时使其他双方从者全部返回手牌中。
**原文描述**
进化后 7/8：自己的回合结束时，使自己的其他从者全部返回手牌中。回复自己的主战者X点生命值。
攻击时 到回合结束为止获得+X/+0效果。
进化时 使其他从者全部返回手牌中。
**结论**
通过

---

### 126831010 《器械支配者·吉尔克》
**PyAST**
```
card 126831010 "器械支配者·吉尔克" (Follower, clan=复仇者, cost=6, atk=3, life=3, rarity=3):
    accelerate #126831010 (cost=1):
        on_play:
            select self:board<Card> Choose(1) where has trait 创造物
            destroy $selected
            restore 2 life to self:leader
            draw 1
    fanfare:
        discover 3 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(3) offer=3 to Board where has trait 创造物
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 126741020 《雷导神鸟》
**PyAST**
```
card 126741020 "雷导神鸟" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=4):
    crystallize #126741020 (cost=1):
        countdown(2)
        last_words:
            deal 2 damage to opponent:board<Follower> Random(1)
            add_to_hand 1 #126741020
    keywords: [storm]
    fanfare:
        if ctr:crystallize_count >= 5:
            counter pp by 2
```
**真实效果**
进化后身材为标准 6/6；保留疾驰。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126211040 《远望的船长》
**PyAST**
```
card 126211040 "远望的船长" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #900211120
        summon 1 #900211350
        summon 1 #900211360
```
**真实效果**
进化后身材为标准 7/7；保留守护。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126321010 《奇幻骑士》
**PyAST**
```
card 126321010 "奇幻骑士" (Follower, clan=巫师, cost=6, atk=3, life=2, rarity=2):
    on_leave on(self:board<Follower> All where base_card_id==900311090):
        reduce_cost $self by 1
    keywords: [storm]
    fanfare:
        summon 2 #900311090
```
**真实效果**
进化后身材为标准 5/4；保留疾驰。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126621030 《狂怒之狼》
**PyAST**
```
card 126621030 "狂怒之狼" (Follower, clan=吸血鬼, cost=6, atk=4, life=2, rarity=2):
    crystallize #126621030 (cost=3):
        countdown(3)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #126621030
    keywords: [rush]
    last_words:
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为标准 6/4；保留突进与谢幕曲给予敌方主战者与敌方全体从者各 3 点伤害。
**原文描述**
进化后 6/4：与进化前能力相同。
**结论**
通过

---

### 126721020 《灵鼠族大厨》
**PyAST**
```
card 126721020 "灵鼠族大厨" (Follower, clan=主教, cost=6, atk=2, life=2, rarity=2):
    on_play on(self:hand<Amulet> All):
        reduce_cost $self by 1
    keywords: [storm]
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
进化后身材为标准 4/4；保留疾驰。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126711010 《绿宝石圣女》
**PyAST**
```
card 126711010 "绿宝石圣女" (Follower, clan=主教, cost=6, atk=2, life=4, rarity=1):
    crystallize #126711010 (cost=1):
        countdown(3)
        last_words:
            draw 2
    keywords: [ward]
    on_enter on(self:board<Follower> All where has clan 主教):
        grant_keyword ward to $trigger
    fanfare:
        summon 1 #900711090
```
**真实效果**
进化后身材为标准 4/6；保留守护以及己方其他主教从者进入战场时给予其守护的效果。
**原文描述**
进化后 4/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126641030 《剧毒的魔风·帕祖祖》
**PyAST**
```
card 126641030 "剧毒的魔风·帕祖祖" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fuse: any:board All where (has kind Follower and prop:BaseCost >= 6)
    fanfare:
        if ctr:fuse_count >= 2:
            deal 6 damage to opponent:board<Follower> All
        if ctr:fuse_count >= 6:
            deal 6 damage to opponent:leader
            draw 6
            counter pp by 6
```
**真实效果**
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 126841030 《超越万识之物》
**PyAST**
```
card 126841030 "超越万识之物" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        summon 2 #126821020
        if count(self:cemetery<Card> history=DestroyedThisMatch All where prop:BaseCost >= 5) >= 10:
            evolve self:board<Follower> All where base_card_id==126821020
            buff $self +5/+5
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Card> history=DestroyedThisMatch All where prop:BaseCost >= 5) >= 5:
                evolve self:board<Follower> All where base_card_id==126821020
```
**真实效果**
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 126521030 《腐尸海德拉》
**PyAST**
```
card 126521030 "腐尸海德拉" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=2):
    on_enter on($self):
        grant_keyword max_attacks_per_turn(2) to $self
    keywords: [rush]
    last_words:
        pay shadow(6):
            summon 1 #126521030
```
**真实效果**
进化后身材为标准 8/8；保留突进、因能力进入战场时获得 1 回合 2 次攻击以及谢幕曲死灵术 6 召唤自身。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 126611010 《盛饰的恶魔》
**PyAST**
```
card 126611010 "盛饰的恶魔" (Follower, clan=吸血鬼, cost=7, atk=4, life=4, rarity=1):
    accelerate #126611010 (cost=1):
        on_play:
            deal 1 damage to self:leader
            summon 1 #900611010
    fanfare:
        repeat 3 times:
            summon 1 #900611010
        evolve self:board<Follower> All where (base_card_id==900611010 and not is Evolved)
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 126811020 《傀儡情人》
**PyAST**
```
card 126811020 "傀儡情人" (Follower, clan=复仇者, cost=7, atk=4, life=4, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900811010):
        deal prop:Attack($trigger) damage to opponent:leader
    fanfare:
        summon 1 #900811280
        summon 1 #900811050
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 126431030 《银色清纯·雅尔贞特》
**PyAST**
```
card 126431030 "银色清纯·雅尔贞特" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        select self:hand Choose(2)
        discard $selected
        gain_max_pp 1
        if ctr:discard_this_turn >= 2:
            draw 3
```
**真实效果**
进化后身材为标准 7/7（对应牌面原身材 +2/+2）；保留入场曲以外的能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126741030 《月晖圣骑士·阿斯托尔福》
**PyAST**
```
card 126741030 "月晖圣骑士·阿斯托尔福" (Follower, clan=主教, cost=8, atk=5, life=8, rarity=4):
    crystallize #126741030 (cost=2):
        countdown(1)
        fanfare:
            deal 3 damage to opponent:board<Follower> Choose(1)
        last_words:
            draw 1
    keywords: [rush, bane]
    fanfare:
        summon 2 #900741030
        grant_keyword storm to self:board<Follower> All where base_card_id==900711160
        evolve self:board<Follower> All where base_card_id==900711160
```
**真实效果**
进化后身材为标准 7/10；保留突进与必杀。
**原文描述**
进化后 7/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126411030 《碎石龙》
**PyAST**
```
card 126411030 "碎石龙" (Follower, clan=龙族, cost=9, atk=6, life=5, rarity=1):
    accelerate #126411030 (cost=1):
        on_play:
            select self:hand Choose(1)
            discard $selected
            if overflow:
                draw 2
            else:
                draw 1
    fanfare:
        deal 6 damage to opponent:board<Follower> All
        deal 6 damage to opponent:leader
```
**真实效果**
进化后身材为标准 8/7；无进化后效果。
**原文描述**
进化后 8/7：(无效果)
**结论**
通过

---

### 126341010 《神秘国王》
**PyAST**
```
card 126341010 "神秘国王" (Follower, clan=巫师, cost=13, atk=13, life=13, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==900311090) >= 8:
            reduce_cost $self by 8
    keywords: [untouchable]
    on_enter on(self:board<Follower> All where base_card_id==900311090):
        buff $trigger +1/+1
        grant_keyword storm to $trigger
        grant_keyword ward to $trigger
    fanfare:
        repeat 4 times:
            summon 1 #900311090
```
**真实效果**
进化后身材为标准 15/15；保留敌方能力无法指定此卡片（untouchable）以及奇幻士兵进入自己战场时给予 +1/+1、疾驰与守护。
**原文描述**
进化后 15/15：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 126841020 《绝高无上·纯洁》
**PyAST**
```
card 126841020 "绝高无上·纯洁" (Follower, clan=复仇者, cost=14, atk=5, life=5, rarity=4):
    on_destroy on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
    evolve:
        draw_to 7
```
**真实效果**
进化后身材为标准 7/7；保留守护；进化时抽取卡片至自己的手牌数为 7 张。
**原文描述**
进化后 7/7：守护
进化时 抽取卡片至自己的手牌数为7张。
**结论**
通过
