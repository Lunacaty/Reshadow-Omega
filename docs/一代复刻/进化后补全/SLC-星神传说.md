# SLC 星神传说 · 进化后效果补全与审阅

> 进度：73 / 73（通过 71 / 错误 2 / 悬置 0）

---

### 106231020 《帕尔修斯》
**PyAST**
```
card 106231020 "帕尔修斯" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=3):
    evolve:
        if count(self:board<Follower> All where has clan 皇室护卫) >= 4:
            buff $self +1/+0
            grant_keyword ward to $self
```
**真实效果**
进化后 3/4。进化时，如果自己战场上的皇家护卫随从数为4个以上，则使自身获得+1/+0与【守护】效果。
**原文描述**
进化后 3/4：进化时 如果自己战场上的皇家护卫随从数为4个以上，则会获得+1/+0与守护 效果。
**结论**
通过

---

### 106021010 《堕天使·伊芙莉西亚》
**PyAST**
```
card 106021010 "堕天使·伊芙莉西亚" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/3，无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 106111010 《和善的精灵·斐特》
**PyAST**
```
card 106111010 "和善的精灵·斐特" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    on_buff:
        draw 1
```
**真实效果**
进化后 4/4。每当这个随从的攻击力或生命值因能力而获得+效果时，抽取1张卡片。
**原文描述**
进化后 4/4：这个随从的攻击力或生命值因能力而获得+效果时，抽取1张卡片。
**结论**
通过

---

### 106121010 《精灵歌手·柏尔嘉》
**PyAST**
```
card 106121010 "精灵歌手·柏尔嘉" (Follower, clan=精灵, cost=2, atk=3, life=2, rarity=2):
    aura:
        grant_keyword cannot_be_played to self:hand<Follower> All
```
**真实效果**
进化后 5/4。光环持续使自己手牌中的随从卡无法被使用（离场失效，卡片描述中以进化前入场曲形式书写）。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 106221010 《库胡林》
**PyAST**
```
card 106221010 "库胡林" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword bane to $self [dur=ThisTurn]
            damage_modifier TakenCap amount=0 mask=All reduce on $self [dur=ThisTurn]
```
**真实效果**
进化后 4/3。拥有【突进】。
**原文描述**
进化后 4/3：突进
**结论**
通过

---

### 106231010 《太阳之枪·璐》
**PyAST**
```
card 106231010 "太阳之枪·璐" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=3):
    fanfare [enhance(4)]:
        tutor self:deck<Follower> Random(1) where (has trait 指挥官 and prop:Cost <= 5)
        if ctr:pp_at_play >= 4:
            tutor self:deck<Follower> Random(1) where (has trait 指挥官 and prop:Cost >= 6)
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 106311030 《魔法猫头鹰》
**PyAST**
```
card 106311030 "魔法猫头鹰" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    evolve:
        spellboost self:hand All by 2
```
**真实效果**
进化后 4/4。进化时，使自己手牌中的所有卡片发动2次魔力增幅。
**原文描述**
进化后 4/4：进化时 发动2次魔力增幅 。
**结论**
通过

---

### 106341010 《观星魔女·丝特拉》
**PyAST**
```
card 106341010 "观星魔女·丝特拉" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=4):
    turn_end turn=Self:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #106131010
            option 2:
                add_to_hand 1 #106211030
            option 3:
                add_to_hand 1 #106431020
            option 4:
                add_to_hand 1 #106511020
            option 5:
                add_to_hand 1 #106611030
            option 6:
                add_to_hand 1 #106731010
```
**真实效果**
进化后 4/3。自己的回合结束时，由维纳斯、波鲁克斯、星之不死鸟、卡斯托尔、邪毒天蝎、安朵美达之中，随机增加1张卡片到手牌中。
**原文描述**
进化后 4/3：自己的回合结束时，由维纳斯、波鲁克斯、星之不死鸟、卡斯托尔、邪毒天蝎、安朵美达之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 106411010 《育龙者·玛蒂达》
**PyAST**
```
card 106411010 "育龙者·玛蒂达" (Follower, clan=龙族, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900441010
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 106511030 《百勒努斯》
**PyAST**
```
card 106511030 "百勒努斯" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/4。谢幕曲：随机给予1个敌方随从1点伤害。
**原文描述**
进化后 4/4：谢幕曲 随机给予1个敌方的随从1点伤害。
**结论**
通过

---

### 106531020 《安德雷斐斯》
**PyAST**
```
card 106531020 "安德雷斐斯" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=3, evolved_attack=2, evolved_life=3):
    last_words:
        draw 1
    evolve:
        grant_ability to self:hand<Follower> All:
            last_words:
                draw 1
```
**真实效果**
进化后 2/3（非标准身材，`evolved_attack=2, evolved_life=3`）。谢幕曲：抽取1张卡片。进化时：给予全部自己手牌中的随从卡「谢幕曲：抽取1张卡片」效果。
**原文描述**
进化后 2/3：谢幕曲 抽取1张卡片。
进化时 给予全部自己手牌中的随从卡「谢幕曲 抽取1张卡片」效果。
**结论**
通过

---

### 106621030 《恶夜魔羊》
**PyAST**
```
card 106621030 "恶夜魔羊" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=2):
    on_damaged turn=Self on(self:leader):
        buff $self +1/+0
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 106711030 《星辰主教》
**PyAST**
```
card 106711030 "星辰主教" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        restore 2 life to $selected
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 106011010 《倪克斯》
**PyAST**
```
card 106011010 "倪克斯" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 106021020 《纯真的歌唱者》
**PyAST**
```
card 106021020 "纯真的歌唱者" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
    last_words:
        draw 1
```
**真实效果**
进化后 3/4。谢幕曲：抽取1张卡片。
**原文描述**
进化后 3/4：谢幕曲 抽取1张卡片。
**结论**
通过

---

### 106111020 《星光精灵》
**PyAST**
```
card 106111020 "星光精灵" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 106131020 《魔族少年·翟恩》
**PyAST**
```
card 106131020 "魔族少年·翟恩" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
    clash:
        if count(self:board<Follower> other All) == 0:
            buff $self +1/+0
```
**真实效果**
进化后 4/5。拥有【守护】。交战时，如果自己的战场上没有其他随从，则使自身获得+1/+0效果。
**原文描述**
进化后 4/5：守护 
交战时 如果自己的战场上没有其他随从，则会使这个随从获得+1/+0效果。
**结论**
通过

---

### 106211010 《星锤骑士》
**PyAST**
```
card 106211010 "星锤骑士" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    clash:
        deal 1 damage to $opposing
```
**真实效果**
进化后 4/4。交战时，给予与这个随从交战的敌方随从1点伤害。
**原文描述**
进化后 4/4：交战时 给予与这个随从交战的敌方随从1点伤害。
**结论**
通过

---

### 106221020 《战地王女·朱丽叶》
**PyAST**
```
card 106221020 "战地王女·朱丽叶" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    traits: [指挥官]
    keywords: [storm]
    on_play on(self:hand<Follower> All where (prop:BaseCost == 3 and has trait 指挥官)):
        if prop:Cost($self) == 3:
            set_cost $self to 2 [dur=ThisTurn]
```
**真实效果**
进化后 4/4。拥有【疾驰】。
**原文描述**
进化后 4/4：疾驰
**结论**
通过

---

### 106221030 《领主将军·罗密欧》
**PyAST**
```
card 106221030 "领主将军·罗密欧" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    traits: [指挥官]
    keywords: [ward]
    on_play on(self:hand<Follower> All where (prop:BaseCost == 3 and has trait 指挥官)):
        if prop:Cost($self) == 3:
            set_cost $self to 2 [dur=ThisTurn]
```
**真实效果**
进化后 4/5。拥有【守护】。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 106241010 《沉默的炎将·玛尔斯》
**PyAST**
```
card 106241010 "沉默的炎将·玛尔斯" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    on_enter turn=Self on(self:board<Follower> other All where has clan 皇室护卫):
        buff $trigger +0/+1
        grant_ability to $trigger:
            clash:
                buff $self +1/+0
```
**真实效果**
进化后 4/5。每当自己的其他皇家护卫随从进入战场时，使该随从获得+0/+1与「交战时 获得+1/+0」效果。
**原文描述**
进化后 4/5：每当自己的其他皇家护卫随从进入战场时，使该随从获得+0/+1与「交战时 获得+1/+0」效果。
**结论**
通过

---

### 106321020 《魔枪狩猎者》
**PyAST**
```
card 106321020 "魔枪狩猎者" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) == 0:
            grant_keyword rush to $self
            grant_ability to $self [dur=ThisTurn]:
                last_words:
                    add_to_hand 1 #106321020
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 106321030 《圣魔法教师·费洛》
**PyAST**
```
card 106321030 "圣魔法教师·费洛" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    on_enter turn=Self on(self:board<Amulet> All where has trait 土之印):
        restore 1 life to self:leader
    fanfare:
        summon 1 #900312010
```
**真实效果**
进化后 4/5。每当土之印护符进入自己的战场时，回复自己的主战者1点生命值。
**原文描述**
进化后 4/5：每当土之印护符进入自己的战场时，回复自己的主战者1点生命值。
**结论**
通过

---

### 106331010 《欧罗芭》
**PyAST**
```
card 106331010 "欧罗芭" (Follower, clan=巫师, cost=3, atk=1, life=4, rarity=3, evolved_attack=1, evolved_life=4):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    aura if is Evolved:
        grant_keyword storm to $self
        grant_keyword bane to $self
        grant_keyword ward to $self
```
**真实效果**
进化后 1/4（非标准身材，`evolved_attack=1, evolved_life=4`）。处于进化状态时获得【疾驰】、【必杀】、【守护】。
**原文描述**
进化后 1/4：疾驰 必杀 守护
**结论**
通过

---

### 106411030 《星辰兽》
**PyAST**
```
card 106411030 "星辰兽" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    keywords: [untouchable]
```
**真实效果**
进化后 4/5。敌方的能力无法指定此卡片。
**原文描述**
进化后 4/5：敌方的能力无法指定此卡片。
**结论**
通过

---

### 106421020 《贝奥武夫》
**PyAST**
```
card 106421020 "贝奥武夫" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1) where prop:Life >= 5
            destroy $selected
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 106441010 《元祖驭龙使》
**PyAST**
```
card 106441010 "元祖驭龙使" (Follower, clan=龙族, cost=3, atk=1, life=5, rarity=4, evolved_attack=3, evolved_life=5):
    turn_start turn=Self:
        if overflow:
            grant_keyword intimidate to $self
        else:
            remove_keyword intimidate from $self
    on_enter turn=Self on(self:board<Follower> other All where (has clan 龙 and prop:BaseCost <= 3)):
        if overflow:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
```
**真实效果**
进化后 3/5（非标准身材，`evolved_attack=3, evolved_life=5`）。如果觉醒状态已发动，则无法对这个随从进行攻击；且每当其他原始消费为3以下的龙族随从进入自己的战场时，随机给予1个敌方随从2点伤害并给予敌方主战者1点伤害。
**原文描述**
进化后 3/5：如果觉醒 状态已发动，则无法对这个随从进行攻击。
如果觉醒 状态已发动，每当原始消费为3以下的龙族随从进入自己的战场时，随机给予1个敌方的随从2点伤害并给予敌方的主战者1点伤害。
**结论**
通过

---

### 106521010 《恶魔拳法家·索拉》
**PyAST**
```
card 106521010 "恶魔拳法家·索拉" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    evolve:
        deal 1 damage to opponent:board<Follower> Random(2)
```
**真实效果**
进化后 4/5。进化时，随机给予2个敌方随从各1点伤害。
**原文描述**
进化后 4/5：进化时 随机给予2个敌方的随从各1点伤害。
**结论**
通过

---

### 106611020 《狂牙巨蛇》
**PyAST**
```
card 106611020 "狂牙巨蛇" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=1):
    keywords: [ward]
    last_words:
        restore 2 life to self:leader
```
**真实效果**
进化后 5/4。拥有【守护】。谢幕曲：回复自己的主战者2点生命值。
**原文描述**
进化后 5/4：守护 
谢幕曲 回复自己的主战者2点生命值。
**结论**
通过

---

### 106711010 《惩戒的修女》
**PyAST**
```
card 106711010 "惩戒的修女" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1) where has state Buffed
        deal 2 damage to $selected
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 106721020 《埃癸娜》
**PyAST**
```
card 106721020 "埃癸娜" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    fanfare:
        grant_ability to $self:
            aura:
                damage_modifier TakenDelta amount=3 mask=All reduce on self:leader
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 106121020 《大自然的教师·阿蕾雅》
**PyAST**
```
card 106121020 "大自然的教师·阿蕾雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #104114010
        if count(self:board<Follower> All) >= 3:
            set_cost self:hand<Spell> All where base_card_id==104114010 to 1
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 106311010 《雷光长枪手》
**PyAST**
```
card 106311010 "雷光长枪手" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=1, evolved_attack=5, evolved_life=4):
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后 5/4（非标准身材，`evolved_attack=5, evolved_life=4`）。进化时，选择1个敌方随从并给予3点伤害。
**原文描述**
进化后 5/4：进化时 给予1个敌方的随从3点伤害。
**结论**
通过

---

### 106321010 《太阳舞者·萝莉亚》
**PyAST**
```
card 106321010 "太阳舞者·萝莉亚" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    fanfare [enhance(10)]:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
        if ctr:pp_at_play >= 10:
            multiply_stats self:board<Follower> other All by 2/2
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 106531010 《闇夜千金·赛蕾丝》
**PyAST**
```
card 106531010 "闇夜千金·赛蕾丝" (Follower, clan=死灵术士, cost=4, atk=1, life=4, rarity=3):
    turn_end turn=Self:
        restore 2 life to self:leader
    clash:
        deal 2 damage to $opposing
```
**真实效果**
进化后 3/6。自己的回合结束时，回复自己的主战者2点生命值。交战时，给予与这个随从交战的敌方随从2点伤害。
**原文描述**
进化后 3/6：自己的回合结束时，回复自己的主战者2点生命值。
交战时 给予与这个随从交战的敌方随从2点伤害。
**结论**
通过

---

### 106541010 《暮光女皇》
**PyAST**
```
card 106541010 "暮光女皇" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=4):
    last_words:
        grant_keyword double_last_words_once to self:leader
```
**真实效果**
进化后 6/5。谢幕曲：给予自己的主战者「下个自己随从的谢幕曲能力发动时，使该能力再发动1次」效果（无法重复叠加）。
**原文描述**
进化后 6/5：谢幕曲 给予自己的主战者「下个自己随从的谢幕曲 能力发动时，使该能力再发动1次」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 106621010 《尤芮艾莉》
**PyAST**
```
card 106621010 "尤芮艾莉" (Follower, clan=吸血鬼, cost=4, atk=2, life=3, rarity=2):
    keywords: [bane, ward]
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 吸血鬼
        grant_keyword untouchable to $selected
```
**真实效果**
进化后 4/5。拥有【必杀】、【守护】。
**原文描述**
进化后 4/5：必杀 
守护
**结论**
通过

---

### 106641010 《毒牙公主·梅杜莎》
**PyAST**
```
card 106641010 "毒牙公主·梅杜莎" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900611020
    turn_start turn=Self:
        if count(self:board<Follower> All where base_card_id==900611020) >= 2:
            merge_board self:board<Follower> All where base_card_id==900611020 into #900641010
    evolve:
        summon 1 #900611020
```
**真实效果**
进化后 5/5。自己的回合开始时，如果自己战场上的《毒蛇》数量为2只以上，则会使2只《毒蛇》合体为《梅杜希亚娜》。进化时：召唤1只《毒蛇》到战场上。
**原文描述**
进化后 5/5：自己的回合开始时，如果自己战场上的毒蛇数量为2只以上，则会使2只毒蛇合体为梅杜希亚娜。
进化时 召唤1只毒蛇到战场上。
**结论**
通过

---

### 106711020 《追逐繁星的精灵》
**PyAST**
```
card 106711020 "追逐繁星的精灵" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        draw count(self:board<Amulet> All)
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 106031020 《芙琳蒂》
**PyAST**
```
card 106031020 "芙琳蒂" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            grant_ability to $self:
                turn_end turn=Self:
                    repeat 2 times:
                        deal 2 damage to opponent:board<Follower> Random(1)
                        deal 2 damage to opponent:leader
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 106031030 《麒麟》
**PyAST**
```
card 106031030 "麒麟" (Follower, clan=中立, cost=5, atk=0, life=5, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        buff $self +2/+0
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to $opposing
```
**真实效果**
进化后 2/7。拥有【守护】。自己的回合结束时，获得+2/+0效果。攻击时，如果对随从进行攻击，则给予目标随从与自身攻击力等量的伤害。
**原文描述**
进化后 2/7：守护 
自己的回合结束时，获得+2/+0效果。
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 106111030 《虹灵巨蜥》
**PyAST**
```
card 106111030 "虹灵巨蜥" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 106241020 《巴巴洛萨》
**PyAST**
```
card 106241020 "巴巴洛萨" (Follower, clan=皇家护卫, cost=5, atk=5, life=4, rarity=4):
    keywords: [rush]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                add_to_hand 1 #106241020
                if count(opponent:board<Follower> All) >= 2:
                    set_cost $created to 2
                lose_this_ability
```
**真实效果**
进化后 7/6。拥有【突进】。谢幕曲：下个自己的回合开始时，增加1张《巴巴洛萨》到手牌中，根据敌方战场随从数调整其费用。
**原文描述**
进化后 7/6：突进 
谢幕曲 下个自己的回合开始时，增加1张巴巴洛萨卡片到手牌中。如果敌方战场上的随从数为2个以下，则使其消费转变为8；如果敌方战场上的随从数为3个以上，则使其消费转变为2。
**结论**
通过

---

### 106331020 《暴虐的巨像》
**PyAST**
```
card 106331020 "暴虐的巨像" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=3, evolved_attack=3, evolved_life=4):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+2
    turn_end turn=Self:
        repeat prop:Attack($self) times (max=10):
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 3/4（非标准身材，`evolved_attack=3, evolved_life=4`）。自己的回合结束时，随机给予1个敌方随从1点伤害，此行动重复与自身攻击力等量的次数（上限为10次）。
**原文描述**
进化后 3/4：自己的回合结束时，随机给予1个敌方的随从1点伤害。这个行动将进行与「这个随从的攻击力」同等次数（上限为10次）。
**结论**
通过

---

### 106421010 《魔兽骑手》
**PyAST**
```
card 106421010 "魔兽骑手" (Follower, clan=龙族, cost=5, atk=2, life=6, rarity=2, evolved_attack=2, evolved_life=6):
    keywords: [rush]
    strike:
        multiply_stats $self by 2/1
    aura if is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后 2/6（非标准身材，`evolved_attack=2, evolved_life=6`）。处于进化状态时获得【疾驰】；攻击时使自身的攻击力转变为2倍。
**原文描述**
进化后 2/6：疾驰 
自己的回合中，这个随从攻击并给予敌方的主战者或随从伤害后，使这个随从的攻击力转变为2倍。
**结论**
通过

---

### 106431010 《驭龙歌姬》
**PyAST**
```
card 106431010 "驭龙歌姬" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        select self:hand Choose(1) where has clan 龙
        reduce_cost $selected by 1
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 106511010 《漆黑之剑鬼》
**PyAST**
```
card 106511010 "漆黑之剑鬼" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    turn_end turn=Self:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(2):
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 5/7。拥有【守护】。自己的回合结束时，如果敌方战场上有随从，则发动死灵术 2：随机给予1个敌方随从2点伤害。
**原文描述**
进化后 5/7：守护 
自己的回合结束时，如果敌方的战场上有随从，则会发动死灵术 2； 随机给予1个敌方的随从2点伤害。
**结论**
通过

---

### 106521030 《赫拉斯瓦格尔》
**PyAST**
```
card 106521030 "赫拉斯瓦格尔" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=2):
    on_destroy on(self:board<Follower> other All):
        draw 1
```
**真实效果**
进化后 6/6。每当自己的其他随从被破坏时，抽取1张卡片。
**原文描述**
进化后 6/6：每当自己的其他随从被破坏时，抽取1张卡片。
**结论**
通过

---

### 106631020 《轰雷的恶魔》
**PyAST**
```
card 106631020 "轰雷的恶魔" (Follower, clan=吸血鬼, cost=5, atk=4, life=4, rarity=3):
    turn_end turn=Self:
        if is Vengeance(self:leader):
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
        else:
            deal 1 damage to self:leader
            deal 1 damage to opponent:leader
```
**真实效果**
进化后 6/6。自己的回合结束时，如果复仇状态未发动，则给予双方主战者各1点伤害；如果复仇状态已发动，则给予敌方主战者与敌方随从全体1点伤害。
**原文描述**
进化后 6/6：自己的回合结束时，如果复仇 状态未发动，则会给予双方的主战者各1点伤害。如果复仇 状态已发动，则会给予敌方的主战者与敌方的随从全体1点伤害。
**结论**
通过

---

### 106721030 《神殿的狂鬼》
**PyAST**
```
card 106721030 "神殿的狂鬼" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=2, evolved_attack=4, evolved_life=3):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=0 max_incoming=2 mask=All reduce on $self
    aura if is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
    strike:
        buff $self +0/+1
```
**真实效果**
进化后 4/3（非标准身材，`evolved_attack=4, evolved_life=3`）。处于进化状态时1回合可进行2次攻击；受到2点以下的伤害皆转变为0；攻击时获得+0/+1效果。（另注：原有 PyAST 含多余 `ward` 关键词且 header 写为 4费 3/4。）
**原文描述**
进化后 4/3：这个随从在1回合中可进行2次攻击。
这个随从受到2点以下的伤害皆转变为0。
攻击时 获得+0/+1效果。
**结论**
错误：原有 PyAST 费用/身材(4费 3/4)与原卡(5费 4/3)不符且含多余的 ward 关键词

---

### 106641020 《耶梦加得》
**PyAST**
```
card 106641020 "耶梦加得" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=4):
    last_words:
        grant_ability to self:leader:
            on_damaged on(self:leader) max=1:
                deal 3 damage to opponent:board<Follower> All
                deal 3 damage to opponent:leader
```
**真实效果**
进化后 7/7。谢幕曲：这场对战中，给予自己的主战者「自己的主战者受到伤害时，给予敌方主战者与敌方随从全体3点伤害（每回合限1次）」效果。
**原文描述**
进化后 7/7：谢幕曲 这场对战中，给予自己的主战者「自己的主战者受到伤害时，给予敌方的主战者与敌方的随从全体3点伤害（每个自己的回合仅限发动1次）」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 106041010 《洛基》
**PyAST**
```
card 106041010 "洛基" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        grant_keyword double_fanfare_once to self:leader [dur=ThisMatch]
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 106011020 《满月先生》
**PyAST**
```
card 106011020 "满月先生" (Follower, clan=中立, cost=6, atk=3, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> sort=Attack-desc Random(1)
        set_stats $selected to 1/_
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 106121030 《忌刃鬼》
**PyAST**
```
card 106121030 "忌刃鬼" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=2):
    clash:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后 7/7。交战时，给予敌方随从全体1点伤害。
**原文描述**
进化后 7/7：交战时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 106311020 《神秘占星者》
**PyAST**
```
card 106311020 "神秘占星者" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            pay earth_sigil(1):
                select self:board<Follower> other Choose(1)
                buff $selected +1/+1
                grant_keyword ward to $selected
```
**真实效果**
进化后 7/8，无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 106411020 《铁鳞狂战士》
**PyAST**
```
card 106411020 "铁鳞狂战士" (Follower, clan=龙族, cost=6, atk=4, life=5, rarity=1):
    keywords: [bane]
```
**真实效果**
进化后 6/7。拥有【必杀】。
**原文描述**
进化后 6/7：必杀
**结论**
通过

---

### 106621020 《芬里尔》
**PyAST**
```
card 106621020 "芬里尔" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=2):
    keywords: [rush]
    on_attack_destroy turn=Self:
        deal 2 damage to opponent:leader
```
**真实效果**
进化后 6/8。拥有【突进】。自己的回合中攻击并破坏敌方随从后，对敌方主战者造成2点伤害（与原卡描述不符）。
**原文描述**
进化后 6/8：突进 
自己的回合中，如果攻击并破坏敌方的随从后，这个随从仍未被破坏，则会随机给予1个敌方的随从2点伤害。
**结论**
错误：原有 PyAST 费用/身材(4费 3/4)与原卡(6费 4/6)不符，且攻击并破坏敌方随从后的效果误写为对敌方主战者造成2点伤害（应为随机对1个敌方随从造成2点伤害）

---

### 106721010 《星辰女神官》
**PyAST**
```
card 106721010 "星辰女神官" (Follower, clan=主教, cost=6, atk=2, life=3, rarity=2):
    fanfare:
        select self:board other Choose(1) where (has kind Follower or (has kind Amulet and has state HasCountdown))
        spawn_copy 1 of $selected to Board
        destroy $selected
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 106741010 《白翼守护神·埃忒耳》
**PyAST**
```
card 106741010 "白翼守护神·埃忒耳" (Follower, clan=主教, cost=6, atk=1, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where (has clan 主教 and prop:Cost < prop:MaxPlayPoint(self:leader) and prop:BaseCardId != 106741010)
        buff self:board<Follower> other All +0/+1
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 106741020 《邪教化身》
**PyAST**
```
card 106741020 "邪教化身" (Follower, clan=主教, cost=7, atk=6, life=5, rarity=4):
    last_words:
        grant_ability to self:leader:
            on_play on(self:hand<Amulet> All where has state HasCountdown):
                destroy $trigger
```
**真实效果**
进化后 8/7。谢幕曲：这场对战中，给予自己的主战者「每当自己使用有倒数效果的护符卡时，破坏该护符」效果。
**原文描述**
进化后 8/7：谢幕曲 这场对战中，给予自己的主战者「每当自己使用有倒数 效果的护符卡时，破坏该护符」效果。
**结论**
通过

---

### 106021030 《癸干忒斯》
**PyAST**
```
card 106021030 "癸干忒斯" (Follower, clan=中立, cost=7, atk=7, life=5, rarity=2):
    clash:
        damage_modifier TakenCap amount=3 mask=All reduce on $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 9/7。交战时，到敌方的回合结束为止，这个随从受到的伤害如果为4以上，则转变为3。
**原文描述**
进化后 9/7：交战时 到敌方的回合结束为止，这个随从受到的伤害如果为4以上，则会转变为3。
**结论**
通过

---

### 106041020 《黄道天魔》
**PyAST**
```
card 106041020 "黄道天魔" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where prop:BaseCost <= 7
        counter X on $self = prop:Attack($selected)
        move $selected to Board
        destroy $created
        if count(opponent:board<Follower> All) > 0:
            deal ctr:X damage to opponent:board<Follower> Random(1)
        else:
            deal ctr:X damage to opponent:leader
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 106541020 《灭杀之铠》
**PyAST**
```
card 106541020 "灭杀之铠" (Follower, clan=死灵术士, cost=7, atk=0, life=7, rarity=4):
    fanfare:
        buff $self +count(self:shadow<Follower> history=DestroyedThisMatch All)/+0
```
**真实效果**
进化后 2/9，无进化后效果。
**原文描述**
进化后 2/9：(无效果)
**结论**
通过

---

### 106611010 《格萝德》
**PyAST**
```
card 106611010 "格萝德" (Follower, clan=吸血鬼, cost=7, atk=4, life=7, rarity=1):
    clash:
        buff $self +3/+0
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
进化后 6/9。交战时，获得+3/+0效果；如果复仇状态未发动，则给予自己的主战者2点伤害。
**原文描述**
进化后 6/9：交战时 获得+3/+0效果。如果复仇 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 106631010 《斯忒诺》
**PyAST**
```
card 106631010 "斯忒诺" (Follower, clan=吸血鬼, cost=7, atk=3, life=6, rarity=3):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611020):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        summon 2 #900611020
```
**真实效果**
进化后 5/8。每当《毒蛇》进入自己的战场时，随机给予1个敌方随从2点伤害。
**原文描述**
进化后 5/8：每当毒蛇进入自己的战场时，随机给予1个敌方的随从2点伤害。
**结论**
通过

---

### 106011030 《暴躁猛玛象》
**PyAST**
```
card 106011030 "暴躁猛玛象" (Follower, clan=中立, cost=8, atk=7, life=8, rarity=1, evolved_attack=8, evolved_life=9):
    evolve:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 8/9（非标准身材，`evolved_attack=8, evolved_life=9`）。进化时，随机给予1个敌方随从2点伤害，此行动重复2次。
**原文描述**
进化后 8/9：进化时 随机给予1个敌方的随从2点伤害。此行动将进行2次。
**结论**
通过

---

### 106211020 《角冠之王》
**PyAST**
```
card 106211020 "角冠之王" (Follower, clan=皇家护卫, cost=8, atk=7, life=7, rarity=1):
    fanfare:
        deal 1 damage to opponent:board<Follower> All
    strike:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后 9/9。攻击时，给予敌方随从全体1点伤害。
**原文描述**
进化后 9/9：攻击时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 106521020 《鲁纳尔的死灵术师·琉特》
**PyAST**
```
card 106521020 "鲁纳尔的死灵术师·琉特" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=2):
    fanfare:
        summon 3 #900511010
    turn_end turn=Self:
        if count(self:board<Follower> All) >= 4:
            debuff opponent:board<Follower> Random(1) -4/-0 [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 6/6。自己的回合结束时，如果自己战场上的随从数为4个以上，则随机给予1个敌方随从到敌方回合结束为止-4/-0效果。
**原文描述**
进化后 6/6：自己的回合结束时，如果自己战场的随从数为4个以上，则会随机给予1个敌方的随从到敌方的回合结束为止-4/-0效果。
**结论**
通过

---

### 106731020 《巨天金牛》
**PyAST**
```
card 106731020 "巨天金牛" (Follower, clan=主教, cost=8, atk=5, life=3, rarity=3):
    keywords: [storm]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            deal prop:Attack($self) damage to $opposing
```
**真实效果**
进化后 7/5。拥有【疾驰】。攻击时，如果对随从进行攻击，则给予目标随从与自身攻击力等量的伤害。
**原文描述**
进化后 7/5：疾驰 
攻击时 如果对随从进行攻击，（在计算伤害之前）给予目标随从与「这个随从的攻击力」等量的伤害。
**结论**
通过

---

### 106341020 《巨兽奇美拉》
**PyAST**
```
card 106341020 "巨兽奇美拉" (Follower, clan=巫师, cost=9, atk=6, life=6, rarity=4):
    fanfare:
        deal (3 + ctr:spellboost) damage to opponent:board<Follower> +leader All split
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 106421030 《塞特斯》
**PyAST**
```
card 106421030 "塞特斯" (Follower, clan=龙族, cost=9, atk=6, life=7, rarity=2):
    fanfare:
        select opponent:board<Follower> sort=Cost Random(1)
        destroy $selected
```
**真实效果**
进化后 8/9，无进化后效果。
**原文描述**
进化后 8/9：(无效果)
**结论**
通过

---

### 106141020 《王者巨象》
**PyAST**
```
card 106141020 "王者巨象" (Follower, clan=精灵, cost=10, atk=1, life=1, rarity=4):
    keywords: [storm, ignore_guard]
    fanfare:
        bounce self:board<Follower> other All
        buff $self +count(self:hand<Card> other All)/+count(self:hand<Card> other All)
```
**真实效果**
进化后 3/3。拥有【疾驰】，且可无视【守护】进行攻击。
**原文描述**
进化后 3/3：疾驰 
这个随从可无视守护 效果进行攻击。
**结论**
通过

---

### 106441020 《培冬》
**PyAST**
```
card 106441020 "培冬" (Follower, clan=龙族, cost=10, atk=8, life=9, rarity=4):
    fanfare:
        banish self:deck<Card> All where prop:Cost <= 7
```
**真实效果**
进化后 10/11，无进化后效果。
**原文描述**
进化后 10/11：(无效果)
**结论**
通过
