# DN 起源之光·终焉之暗 · 进化后效果补全与审阅

> 进度：87 / 87（通过 86 / 错误 1 / 悬置 0）

---

### 108511030 《恶趣之灵》
**PyAST**
```
card 108511030 "恶趣之灵" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        pay shadow(3):
            summon 1 #900511020
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 108621010 《血罪少女·布拉》
**PyAST**
```
card 108621010 "血罪少女·布拉" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=2):
    choice: #900621010 if ctr:pp >= 5
    choice: #900621020 if ctr:pp >= 5
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 108211010 《巨斧公主》
**PyAST**
```
card 108211010 "巨斧公主" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    on_enhance turn=Self on(self:leader):
        draw 1
```
**真实效果**
进化后 3/3。每当自己以爆能强化能力使用卡牌时，抽取1张卡牌（与进化前相同）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 108531030 《亡骸勋爵》
**PyAST**
```
card 108531030 "亡骸勋爵" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=3):
    last_words if not is Evolved:
        grant_ability to self:board<Follower> Random(1):
            last_words:
                summon 1 #900511010
    last_words if is Evolved:
        grant_ability to self:board<Follower> Random(1):
            last_words:
                summon 1 #900512020
```
**真实效果**
进化后 3/5。谢幕曲（已进化时），随机给予1个自己的随从「谢幕曲 召唤1个傀儡到战场上」效果。
**原文描述**
进化后 3/5：谢幕曲 随机给予1个自己的随从「谢幕曲 召唤1个傀儡到战场上」效果。
**结论**
通过

---

### 108631020 《宵之暗夜眷属·瓦妮亚》
**PyAST**
```
card 108631020 "宵之暗夜眷属·瓦妮亚" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=3):
    choice: #900631010 if ctr:pp >= 2 and is Vengeance(self:leader)
    choice: #900631020 if ctr:pp >= 2 and is Vengeance(self:leader)
    fanfare:
        summon 1 #900611010
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 108241010 《天空指挥官·榭莉亚》
**PyAST**
```
card 108241010 "天空指挥官·榭莉亚" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=4):
    choice: #900241020 if ctr:pp >= 5
    choice: #900241030 if ctr:pp >= 5
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108131010 《爱之妖精·宝拉》
**PyAST**
```
card 108131010 "爱之妖精·宝拉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    choice: #900131020 if ctr:pp >= 2 and ctr:combo >= 2
    choice: #900131030 if ctr:pp >= 2 and ctr:combo >= 2
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108011020 《蛋塔人》
**PyAST**
```
card 108011020 "蛋塔人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1, evolved_attack=2, evolved_life=2):
    evolve:
        bounce opponent:board<Follower> Random(1)
```
**真实效果**
进化后 2/2（非标准身材，`evolved_attack=2, evolved_life=2`）。进化时，随机使1个敌方的随从回到敌方的手牌中。
**原文描述**
进化后 2/2：进化时 随机使1个敌方的随从回到敌方的手牌中。
**结论**
通过

---

### 108021010 《秩序的女武神》
**PyAST**
```
card 108021010 "秩序的女武神" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +5/+5
        else:
            if ctr:pp_at_play >= 5:
                buff $self +2/+2
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108321020 《马纳历亚龙术师》
**PyAST**
```
card 108321020 "马纳历亚龙术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    choice: #900321010 if ctr:pp >= 6
    choice: #900321020 if ctr:pp >= 6
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108811010 《博识的史学家》
**PyAST**
```
card 108811010 "博识的史学家" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spawn 1 #900811060 to Deck
    evolve:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后 4/4。进化时，随机将1张创造物卡牌从自己的牌堆加入到手牌中。
**原文描述**
进化后 4/4：进化时 随机将1张创造物卡牌，由自己的牌堆加入到手牌中。
**结论**
通过

---

### 108211030 《白熊圣骑士》
**PyAST**
```
card 108211030 "白熊圣骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
```
**真实效果**
进化后 4/4。拥有【守护】。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 108311030 《兽面魔法师》
**PyAST**
```
card 108311030 "兽面魔法师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    clash:
        add_to_hand 1 #900312010
```
**真实效果**
进化后 4/4。交战时，将1张土之魔片加入手牌（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 108421010 《屠龙勇士》
**PyAST**
```
card 108421010 "屠龙勇士" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=2):
    fanfare:
        select self:hand<Card> Choose(1) where has clan 龙
        transform $selected into #104412010
```
**真实效果**
进化后 5/3，无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 108621020 《银锁的使徒》
**PyAST**
```
card 108621020 "银锁的使徒" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            deal 1 damage to self:leader
            deal 1 damage to opponent:leader
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108111020 《魔界树的仆从》
**PyAST**
```
card 108111020 "魔界树的仆从" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            grant_keyword cannot_attack to $opposing [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 4/4。攻击时，若攻击随从，则使该随从在下回合无法攻击（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 108311010 《预知魔女》
**PyAST**
```
card 108311010 "预知魔女" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1)
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 108031020 《天界的尖兵》
**PyAST**
```
card 108031020 "天界的尖兵" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life == 1
        banish $selected
```
**真实效果**
进化后 4/4。进化时，选择1个生命值为1的敌方随从使其消失。
**原文描述**
进化后 4/4：进化时 使1个生命值为1的敌方随从消失。
**结论**
通过

---

### 108711020 《巨镰修女》
**PyAST**
```
card 108711020 "巨镰修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    turn_start turn=Opponent:
        grant_keyword bane to $self
    turn_start turn=Self:
        remove_keyword bane from $self
```
**真实效果**
进化后 4/4。敌方回合中获得【必杀】（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 108411040 《昼梦白龙》
**PyAST**
```
card 108411040 "昼梦白龙" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=1):
    last_words:
        add_to_hand 1 #104412010
```
**真实效果**
进化后 4/3。谢幕曲，增加1张龙之卵卡牌到手牌中（与进化前相同）。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 108731010 《宝石巫女》
**PyAST**
```
card 108731010 "宝石巫女" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=3):
    choice: #900733020
    choice: #900733030
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900733020 or base_card_id==900733030)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 108231010 《无邪公主·普莉姆》
**PyAST**
```
card 108231010 "无邪公主·普莉姆" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=3):
    keywords: [ambush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +3/+3
            add_to_hand 1 #108221010
            set_cost self:hand<Follower> All where base_card_id==108221010 to 0
```
**真实效果**
进化后 3/5。拥有【潜行】。
**原文描述**
进化后 3/5：潜行
**结论**
通过

---

### 108821010 《被赋生者·米莉亚姆》
**PyAST**
```
card 108821010 "被赋生者·米莉亚姆" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=2):
    choice: #900821010 if ctr:pp >= 2 and prop:DeckCount % 2 == 0
    choice: #900821020 if ctr:pp >= 2 and prop:DeckCount % 2 == 0
```
**真实效果**
进化后 4/3，无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 108511010 《骸骨的代言者》
**PyAST**
```
card 108511010 "骸骨的代言者" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=1):
    last_words:
        summon 1 #900511010
```
**真实效果**
进化后 3/3。谢幕曲，召唤1个骸骨士兵到战场上（与进化前相同）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 108221020 《粗暴的豪剑士》
**PyAST**
```
card 108221020 "粗暴的豪剑士" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
            grant_keyword rush to $self
```
**真实效果**
进化后 5/3，无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 108131030 《历战的驯鹰师》
**PyAST**
```
card 108131030 "历战的驯鹰师" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3, evolved_attack=2, evolved_life=4):
    fanfare:
        add_to_hand 1 #900134010
    evolve:
        grant_keyword bane to self:hand<Follower> All where base_card_id==900134010
```
**真实效果**
进化后 2/4（非标准身材，`evolved_attack=2, evolved_life=4`）。进化时，给予全部自己手牌中的翱翔的猎鹰【必杀】效果。
**原文描述**
进化后 2/4：进化时 给予全部自己手牌中的翱翔的猎鹰 毁灭 效果。
**结论**
通过

---

### 108231020 《恶魔伯爵·达利欧》
**PyAST**
```
card 108231020 "恶魔伯爵·达利欧" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=3):
    keywords: [taunt_only_me, cannot_destroy]
```
**真实效果**
进化后 4/3。拥有【唯一嘲讽】（敌方能力只能指定本随从）与【不可被能力破坏】（与进化前相同）。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 108441030 《银冰龙人·菲琳》
**PyAST**
```
card 108441030 "银冰龙人·菲琳" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=4, evolved_attack=2, evolved_life=4):
    fanfare:
        add_to_hand 1 #900441040
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后 2/4（非标准身材，`evolved_attack=2, evolved_life=4`）。进化时，选择1个敌方随从并给予其1点伤害。
**原文描述**
进化后 2/4：进化时 给予1个敌方的随从1点伤害。
**结论**
通过

---

### 108431010 《斩龙剑士·罗伊》
**PyAST**
```
card 108431010 "斩龙剑士·罗伊" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=3):
    choice: #900434010
    choice: #900434020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900434010 or base_card_id==900434020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108721010 《和平的推动者》
**PyAST**
```
card 108721010 "和平的推动者" (Follower, clan=主教, cost=3, atk=3, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #108714010
```
**真实效果**
进化后 5/4。拥有【守护】。
**原文描述**
进化后 5/4：守护
**结论**
通过

---

### 108221030 《魔导狙击手·瓦路兹》
**PyAST**
```
card 108221030 "魔导狙击手·瓦路兹" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    choice: #900224010
    choice: #900224020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900224010 or base_card_id==900224020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 108321010 《天才魔法师·艾尔莎》
**PyAST**
```
card 108321010 "天才魔法师·艾尔莎" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2, evolved_attack=2, evolved_life=3):
```
**真实效果**
进化后 2/3（非标准身材，`evolved_attack=2, evolved_life=3`）。进化时效果因衍生Token缺失尚未编写。
**原文描述**
进化后 2/3：进化时 召唤1只帝国猛犸象到战场上，并给予该帝国猛犸象 突进 与「自己的回合开始时，使这个随从消失」效果。土之秘术 给予该帝国猛犸象 守护 效果。
**结论**
错误（引擎缺口）：衍生Token「帝国猛犸象」未收录于数据包中，无法实现进化时召唤并赋予突进/回合开始消失/土之秘术赋予守护的效果。

---

### 108831020 《境界线的恶魔》
**PyAST**
```
card 108831020 "境界线的恶魔" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=3):
    choice: #900834010
    choice: #900834020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900834010 or base_card_id==900834020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 108121020 《夜鹰人》
**PyAST**
```
card 108121020 "夜鹰人" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+0
            grant_keyword ambush to $self
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 108531020 《恒暗之枭》
**PyAST**
```
card 108531020 "恒暗之枭" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=3):
    on_burial_rite turn=Self on(self:leader):
        restore 1 life to self:leader
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            tutor self:deck<Follower> Random(1) where has clan 死灵术士
```
**真实效果**
进化后 5/4。每当自己发动葬送时，回复自己的主战者1点生命值（与进化前相同）。
**原文描述**
进化后 5/4：每当自己发动葬送 时，回复自己的主战者1点生命值。
**结论**
通过

---

### 108111030 《蚱蜢指挥家》
**PyAST**
```
card 108111030 "蚱蜢指挥家" (Follower, clan=精灵, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where prop:Attack == ctr:combo
```
**真实效果**
进化后 4/3，无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 108411030 《龙甲大剑师》
**PyAST**
```
card 108411030 "龙甲大剑师" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword bane to $self
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 108211020 《武士宗师》
**PyAST**
```
card 108211020 "武士宗师" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
            grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 108611010 《梦魇恶魔》
**PyAST**
```
card 108611010 "梦魇恶魔" (Follower, clan=吸血鬼, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900611010
    last_words:
        summon 1 #900611010
```
**真实效果**
进化后 3/3。谢幕曲，召唤1只丛林蝙蝠到战场上。
**原文描述**
进化后 3/3：谢幕曲 召唤1只丛林蝙蝠到战场上。
**结论**
通过

---

### 108811030 《废弃物》
**PyAST**
```
card 108811030 "废弃物" (Follower, clan=复仇者, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
    last_words:
        add_to_hand 1 #900811050
```
**真实效果**
进化后 3/4。谢幕曲，增加1张悬丝傀儡卡牌到手牌中。
**原文描述**
进化后 3/4：谢幕曲 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 108221010 《沉默的女仆·诺嘉》
**PyAST**
```
card 108221010 "沉默的女仆·诺嘉" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_keyword bane to $self
```
**真实效果**
进化后 4/5。拥有【守护】。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 108521010 《巨魂猎手》
**PyAST**
```
card 108521010 "巨魂猎手" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All where prop:Attack >= 5) > 0:
            pay shadow(6):
                select opponent:board<Follower> Random(1) where prop:Attack >= 5
                destroy $selected
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 108011010 《混沌的女武神》
**PyAST**
```
card 108011010 "混沌的女武神" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        modes Random(pick=1):
            option 1:
                grant_keyword rush to $self
            option 2:
                grant_keyword ward to $self
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 108641030 《狼人之王·华兹》
**PyAST**
```
card 108641030 "狼人之王·华兹" (Follower, clan=吸血鬼, cost=3, atk=3, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #104633010
    on_enter turn=Self on(self:board<Amulet> All where base_card_id==104633010):
        evolve $self
```
**真实效果**
进化后 5/4，无额外进化后效果（进化前效果与进化后相同）。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 108121010 《时尚女王·奈尔香》
**PyAST**
```
card 108121010 "时尚女王·奈尔香" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    choice: #900124010
    choice: #900124020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900124010 or base_card_id==900124020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 108811020 《冷酷的人偶师》
**PyAST**
```
card 108811020 "冷酷的人偶师" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=1):
    clash:
        add_to_hand 1 #900811050
```
**真实效果**
进化后 5/5。交战时，增加1张悬丝傀儡卡牌到手牌中（与进化前相同）。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 108341010 《宿命宣读者·露妮》
**PyAST**
```
card 108341010 "宿命宣读者·露妮" (Follower, clan=巫师, cost=4, atk=2, life=3, rarity=4):
    choice: #900344010
    choice: #900344020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900344010 or base_card_id==900344020)
        spawn_copy 1 of $selected to Hand
    strike:
        spellboost self:hand All by 1
```
**真实效果**
进化后 4/5。攻击时，发动魔力增幅。
**原文描述**
进化后 4/5：攻击时 发动魔力增幅。
**结论**
通过

---

### 108111010 《精灵战将》
**PyAST**
```
card 108111010 "精灵战将" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
进化后 5/6。拥有【守护】。
**原文描述**
进化后 5/6：守护
**结论**
通过

---

### 108521020 《巨腕骸骨》
**PyAST**
```
card 108521020 "巨腕骸骨" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    choice: #900521010 if ctr:pp >= 8
    choice: #900521020 if ctr:pp >= 8
```
**真实效果**
进化后 6/5，无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 108311020 《月影魔法师》
**PyAST**
```
card 108311020 "月影魔法师" (Follower, clan=巫师, cost=4, atk=1, life=4, rarity=1):
    fanfare:
        buff $self +(1 + ctr:spellboost)/+0
```
**真实效果**
进化后 3/6，无进化后效果。
**原文描述**
进化后 3/6：(无效果)
**结论**
通过

---

### 108031030 《俄刻阿诺斯》
**PyAST**
```
card 108031030 "俄刻阿诺斯" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=3):
    choice: #900034010
    choice: #900034020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900034010 or base_card_id==900034020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 108421020 《异相之息·迦鲁亚》
**PyAST**
```
card 108421020 "异相之息·迦鲁亚" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=2):
    choice: #900424020
    choice: #900424030
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900424020 or base_card_id==900424030)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 108821020 《豪腕斗士·迪尔克》
**PyAST**
```
card 108821020 "豪腕斗士·迪尔克" (Follower, clan=复仇者, cost=5, atk=5, life=3, rarity=2):
    keywords: [rush]
    fanfare:
        tutor self:deck<Card> Random(1) where (has trait 创造物 and prop:Cost >= 3)
```
**真实效果**
进化后 7/5。拥有【突进】。
**原文描述**
进化后 7/5：突进
**结论**
通过

---

### 108131020 《瞬速的巨狼》
**PyAST**
```
card 108131020 "瞬速的巨狼" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=3):
    on_play on(self:hand<Follower> other All):
        grant_keyword storm to $trigger
        bounce $self
```
**真实效果**
进化后 6/6。每当自己使用其他随从时，使其获得【疾驰】，本随从返回手牌（与进化前相同）。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 108611030 《激愤的恶魔》
**PyAST**
```
card 108611030 "激愤的恶魔" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=1):
    strike:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to self:leader
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +0/+1
            grant_ability to $self:
                strike:
                    deal 1 damage to opponent:board<Follower> All
                    deal 1 damage to self:leader
```
**真实效果**
进化后 6/7。攻击时，给予敌方随从全体与自己主战者各1点伤害。
**原文描述**
进化后 6/7：攻击时 给予敌方的随从全体与自己的主战者1点伤害。
**结论**
通过

---

### 108631010 《血脉之王》
**PyAST**
```
card 108631010 "血脉之王" (Follower, clan=吸血鬼, cost=5, atk=1, life=4, rarity=3):
    keywords: [ambush]
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611010):
        buff $trigger +1/+0 [dur=ThisTurn]
        grant_keyword storm to $trigger [dur=ThisTurn]
```
**真实效果**
进化后 3/6。拥有【潜行】；每当丛林蝙蝠进入自己的战场时，到回合结束为止给予该丛林蝙蝠+1/+0与【疾驰】（与进化前相同）。
**原文描述**
进化后 3/6：与进化前能力相同。
**结论**
通过

---

### 108741020 《刻律涅》
**PyAST**
```
card 108741020 "刻律涅" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=4):
    choice: #900741010 if ctr:pp >= 5 and count(self:board<Amulet> All) >= 2
    choice: #900741020 if ctr:pp >= 5 and count(self:board<Amulet> All) >= 2
    strike if is Evolved:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
进化后 5/7。攻击时（已进化时），随机将1张护符卡从自己的牌堆抽取到手牌中。
**原文描述**
进化后 5/7：攻击时 随机将1张护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 108411020 《龙翼偷袭者》
**PyAST**
```
card 108411020 "龙翼偷袭者" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=1):
    keywords: [rush]
    on_play on(self:hand<Spell> All):
        buff $self +1/+0
    on_play on(self:hand<Amulet> All):
        buff $self +1/+0
```
**真实效果**
进化后 6/6。拥有【突进】；每当自己使用非随从卡牌时，获得+1/+0（与进化前相同）。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 108511020 《厄夜亡者之王》
**PyAST**
```
card 108511020 "厄夜亡者之王" (Follower, clan=死灵术士, cost=5, atk=4, life=4, rarity=1):
    keywords: [bane]
    last_words:
        gain_shadows 1
```
**真实效果**
进化后 6/6。拥有【必杀】；谢幕曲使自己的墓场+1（与进化前相同）。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 108711030 《莱卡翁》
**PyAST**
```
card 108711030 "莱卡翁" (Follower, clan=主教, cost=5, atk=5, life=4, rarity=1):
    fanfare:
        if count(self:hand<Amulet> All) >= 2:
            select opponent:board<Follower> +leader Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 108341030 《真实考究者·浮士德》
**PyAST**
```
card 108341030 "真实考究者·浮士德" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:board<Follower> All) > 0:
                    pay earth_sigil(1):
                        buff self:board<Follower> Random(1) +2/+1
```
**真实效果**
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 108641010 《暗夜公主·斑比》
**PyAST**
```
card 108641010 "暗夜公主·斑比" (Follower, clan=吸血鬼, cost=6, atk=3, life=6, rarity=4):
    choice: #900641020 if ctr:pp >= 6 and is Vengeance(self:leader)
    choice: #900641030 if ctr:pp >= 6 and is Vengeance(self:leader)
    fanfare:
        deal 2 damage to self:leader
        deal 2 damage to opponent:leader
        summon 1 #900611010
```
**真实效果**
进化后 5/8，无进化后效果。
**原文描述**
进化后 5/8：(无效果)
**结论**
通过

---

### 108141010 《世界树》
**PyAST**
```
card 108141010 "世界树" (Follower, clan=精灵, cost=6, atk=2, life=6, rarity=4):
    choice: #900144020
    choice: #900144030
    keywords: [drain]
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900144020 or base_card_id==900144030)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/8。拥有【吸血】。
**原文描述**
进化后 4/8：虹吸
**结论**
通过

---

### 108031010 《苏图恩》
**PyAST**
```
card 108031010 "苏图恩" (Follower, clan=中立, cost=6, atk=3, life=2, rarity=3):
    fanfare:
        if count(opponent:board<Amulet> All) > 0:
            select opponent:board<Amulet> Choose(1)
            banish $selected
        else:
            buff $self +3/+3
```
**真实效果**
进化后 5/4，无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 108141020 《白鬃圣猿》
**PyAST**
```
card 108141020 "白鬃圣猿" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=4, evolved_attack=5, evolved_life=5):
    keywords: [ward]
    on_buff:
        evolve $self
    aura if is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后 5/5（非标准身材，`evolved_attack=5, evolved_life=5`）。拥有【守护】，处于进化状态时获得【疾驰】。
**原文描述**
进化后 5/5：疾驰 守护
**结论**
通过

---

### 108541010 《永劫欲求者·关德温》
**PyAST**
```
card 108541010 "永劫欲求者·关德温" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=4):
    choice: #900544030
    choice: #900544040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900544030 or base_card_id==900544040)
        spawn_copy 1 of $selected to Hand
    strike:
        counter pp by 1
```
**真实效果**
进化后 6/7。攻击时，回复自己的能量点1点。
**原文描述**
进化后 6/7：攻击时 回复自己的能量点 1点。
**结论**
通过

---

### 108411010 《暗影龙骑士·克妲》
**PyAST**
```
card 108411010 "暗影龙骑士·克妲" (Follower, clan=龙族, cost=6, atk=5, life=2, rarity=1):
    keywords: [intimidate]
```
**真实效果**
进化后 7/4。本随从不会被攻击（与进化前相同）。
**原文描述**
进化后 7/4：与进化前能力相同。
**结论**
通过

---

### 108241030 《斯巴达克斯》
**PyAST**
```
card 108241030 "斯巴达克斯" (Follower, clan=皇家护卫, cost=6, atk=4, life=5, rarity=4):
    fanfare:
        mark_victory_card
    turn_end turn=Self:
        tutor self:deck<Follower> Random(2) where has trait 士兵
```
**真实效果**
进化后 6/7。自己的回合结束时，随机将2张士兵随从卡从自己的牌堆抽取到手牌中。
**原文描述**
进化后 6/7：自己的回合结束时，随机将2张士兵随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 108141030 《翠岚的大斧手》
**PyAST**
```
card 108141030 "翠岚的大斧手" (Follower, clan=精灵, cost=6, atk=6, life=5, rarity=4):
    keywords: [rush]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if ctr:combo >= 3:
                    deal 2 damage to opponent:leader
```
**真实效果**
进化后 8/7。拥有【突进】。
**原文描述**
进化后 8/7：突进
**结论**
通过

---

### 108641020 《噬暗巨蝠》
**PyAST**
```
card 108641020 "噬暗巨蝠" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal ctr:wrath damage to $selected
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 108831010 《屠戮人偶·枷薇》
**PyAST**
```
card 108831010 "屠戮人偶·枷薇" (Follower, clan=复仇者, cost=7, atk=4, life=4, rarity=3, evolved_attack=4, evolved_life=4):
    fanfare:
        summon 1 #900841040
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==900841040
        grant_keyword max_attacks_per_turn(2) to $selected
```
**真实效果**
进化后 4/4（非标准身材，`evolved_attack=4, evolved_life=4`）。进化时，选择1个自己的维多利亚并给予其「这个随从在1回合中可进行2次攻击」效果。
**原文描述**
进化后 4/4：进化时 给予1个自己的维多利亚「这个随从在1回合中可进行2次攻击」效果。
**结论**
通过

---

### 108331010 《雪人大王》
**PyAST**
```
card 108331010 "雪人大王" (Follower, clan=巫师, cost=7, atk=2, life=3, rarity=3):
    choice: #119314010
    choice: #900331020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900331010 or base_card_id==900331020)
        move $selected to Board
        repeat ctr:spellboost times:
            move self:hand<Card> Random(1) where (base_card_id==900331010 or base_card_id==900331020) to Board
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 108041010 《马尔杜克》
**PyAST**
```
card 108041010 "马尔杜克" (Follower, clan=中立, cost=7, atk=7, life=7, rarity=4):
    fanfare:
        grant_keyword cannot_be_played to self:hand<Follower> All
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                draw 1
        grant_ability to self:leader:
            on_play on(self:hand<Amulet> All):
                deal 2 damage to opponent:leader
    on_leave on($self):
        remove_keyword cannot_be_played from self:hand<Follower> All
```
**真实效果**
进化后 9/9，无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 108841020 《抹灭之物》
**PyAST**
```
card 108841020 "抹灭之物" (Follower, clan=复仇者, cost=7, atk=6, life=4, rarity=4):
    on_add_to_deck on(self:deck<Card> All):
        banish opponent:board<Card> Random(1)
```
**真实效果**
进化后 8/6。每当发动将卡牌加入自己牌组的能力时，随机消灭敌方1个随从或护符（与进化前相同）。
**原文描述**
进化后 8/6：与进化前能力相同。
**结论**
通过

---

### 108531010 《反复无常的复活师》
**PyAST**
```
card 108531010 "反复无常的复活师" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=3, evolved_attack=5, evolved_life=5):
    choice: #900531010 if ctr:shadow >= 6
    choice: #900531020 if ctr:shadow >= 6
    fanfare:
        if ctr:shadow >= 6:
            pay shadow(6):
                select self:hand<Card> Choose(1) where (base_card_id==900531010 or base_card_id==900531020)
                move $selected to Board
    evolve:
        evolve self:board<Follower> All where (base_card_id==900531010 or base_card_id==900531020)
```
**真实效果**
进化后 5/5（非标准身材，`evolved_attack=5, evolved_life=5`）。进化时，使全部自己的魔铠骑兵与全部自己的骸骨骑兵进化。
**原文描述**
进化后 5/5：进化时 使全部自己的魔铠骑兵与全部自己的骸骨骑兵进化。
**结论**
通过

---

### 108741010 《神之盾·布罗蒂雅》
**PyAST**
```
card 108741010 "神之盾·布罗蒂雅" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            aura:
                damage_modifier TakenCap amount=4 mask=All reduce on $self
```
**真实效果**
进化后 7/7。拥有【守护】。
**原文描述**
进化后 7/7：守护
**结论**
通过

---

### 108541020 《终末之骸》
**PyAST**
```
card 108541020 "终末之骸" (Follower, clan=死灵术士, cost=7, atk=6, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:shadow >= 30:
            deal 6 damage to opponent:board<Follower> All
            deal 6 damage to opponent:leader
    fanfare:
        add_to_hand 10 #900511010
```
**真实效果**
进化后 8/7。自己的回合结束时，如果自己的墓场卡牌数为30张以上，则会给予敌方的主战者与敌方的随从全体6点伤害。
**原文描述**
进化后 8/7：自己的回合结束时，如果自己的墓场卡牌数为30张以上，则会给予敌方的主战者与敌方的随从全体6点伤害。
**结论**
通过

---

### 108541030 《幽灵支配者·阿卡斯》
**PyAST**
```
card 108541030 "幽灵支配者·阿卡斯" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Follower> All where prop:BaseCost <= 3):
                counter X on $self = prop:BaseCost($trigger)
                destroy $trigger
                repeat ctr:X times:
                    summon 1 #900511020
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 108841030 《魔导电磁巨犀》
**PyAST**
```
card 108841030 "魔导电磁巨犀" (Follower, clan=复仇者, cost=7, atk=0, life=7, rarity=4):
    keywords: [rush]
    fanfare:
        buff $self +count(self:deck<Card> All where has trait 创造物)/+0
    strike:
        spawn 3 #900841050 to Deck
```
**真实效果**
进化后 2/9。拥有【突进】；攻击时，增加3张创造物电磁巨犀卡牌到牌堆中。
**原文描述**
进化后 2/9：突进 攻击时 增加3张创造物电磁巨犀卡牌到牌堆中。
**结论**
通过

---

### 108331020 《洋葱军团长·芭赛特》
**PyAST**
```
card 108331020 "洋葱军团长·芭赛特" (Follower, clan=巫师, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        summon 1 #900331030
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                summon 1 #900331030
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 108841010 《人偶少女·奥契丝》
**PyAST**
```
card 108841010 "人偶少女·奥契丝" (Follower, clan=复仇者, cost=8, atk=5, life=5, rarity=4):
    choice: #900841020 if ctr:pp >= 8 and count(self:hand<Card> All where base_card_id==900811010) >= 2
    choice: #900841030 if ctr:pp >= 8 and count(self:hand<Card> All where base_card_id==900811010) >= 2
    fanfare:
        add_to_hand 3 #900811050
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 108241020 《空天城塞》
**PyAST**
```
card 108241020 "空天城塞" (Follower, clan=皇家护卫, cost=8, atk=5, life=6, rarity=4):
    keywords: [rush]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +3/+4
        if has trait 士兵($selected):
            grant_keyword ward to $selected
        if has trait 指挥官($selected):
            grant_ability to $selected:
                clash:
                    draw 1
```
**真实效果**
进化后 7/8。拥有【突进】。
**原文描述**
进化后 7/8：突进
**结论**
通过

---

### 108431020 《龙铠战士》
**PyAST**
```
card 108431020 "龙铠战士" (Follower, clan=龙族, cost=8, atk=7, life=7, rarity=3):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Spell> All):
                deal 1 damage to opponent:leader
        grant_ability to self:leader:
            on_play on(self:hand<Amulet> All):
                deal 1 damage to opponent:leader
```
**真实效果**
进化后 9/9。拥有【守护】。
**原文描述**
进化后 9/9：守护
**结论**
通过

---

### 108441010 《龙魂战将·吉尔沃》
**PyAST**
```
card 108441010 "龙魂战将·吉尔沃" (Follower, clan=龙族, cost=9, atk=5, life=5, rarity=4):
    fanfare:
        set_stats self:leader to _/10
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(opponent:board<Follower> All) > 0:
                    deal 5 damage to opponent:board<Follower> Random(1)
                else:
                    deal 5 damage to opponent:leader
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 108341020 《无面魔女》
**PyAST**
```
card 108341020 "无面魔女" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=4):
    keywords: [ward]
    turn_start turn=Self:
        evolve $self
    fanfare:
        select self:hand<Card> Choose(1)
        repeat 8 times:
            if count(self:hand All) < 9:
                spawn_copy 1 of $selected to Hand
    on_evolve:
        remove_keyword ward from $self
    strike if is Evolved:
        spellboost self:hand All by 10
```
**真实效果**
进化后 6/6。进化时移除自身的【守护】；攻击时（已进化时），发动10次魔力增幅。
**原文描述**
进化后 6/6：（没有守护效果） 攻击时 发动10次魔力增幅。
**结论**
通过

---

### 108611020 《灾厄的魔神》
**PyAST**
```
card 108611020 "灾厄的魔神" (Follower, clan=吸血鬼, cost=9, atk=7, life=7, rarity=1):
    fanfare:
        deal 4 damage to self:leader
        deal 4 damage to opponent:leader
```
**真实效果**
进化后 9/9，无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 108441020 《林德沃姆》
**PyAST**
```
card 108441020 "林德沃姆" (Follower, clan=龙族, cost=10, atk=10, life=10, rarity=4):
    choice: #900441010 if ctr:pp >= 10 and count(self:hand<Card> history=PlayedThisMatch All where not has kind Follower) >= 10
    choice: #900411030 if ctr:pp >= 10 and count(self:hand<Card> history=PlayedThisMatch All where not has kind Follower) >= 10
```
**真实效果**
进化后 12/12，无进化后效果。
**原文描述**
进化后 12/12：(无效果)
**结论**
通过
