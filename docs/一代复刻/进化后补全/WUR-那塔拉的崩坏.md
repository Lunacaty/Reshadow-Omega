# WUR 那塔拉的崩坏 · 进化后效果补全与审阅

> 进度：86 / 86（通过 86 / 错误 0 / 悬置 0）

---

### 116111030 《铁甲独角仙》
**PyAST**
```
card 116111030 "铁甲独角仙" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    clash:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            buff $self +1/+1
    fanfare:
        if ctr:combo >= 5:
            summon 1 #116111030
```
**真实效果**
进化后 3/3。拥有突进；交战时，若自己战场上有其他机械从者，则获得+1/+1（与进化前相同）。
**原文描述**
进化后 3/3：突进 
交战时 如果自己的战场上有其他机械从者，则会获得+1/+1效果。
**结论**
通过

---

### 116821020 《器具调整师》
**PyAST**
```
card 116821020 "器具调整师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 创造物
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 116031010 《双翼天使》
**PyAST**
```
card 116031010 "双翼天使" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
        if count(self:hand<Card> other All where has trait 自然) >= 3:
            restore 2 life to self:leader
    evolve:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900011050
            option 2:
                add_to_hand 1 #900034030
```
**真实效果**
进化后 3/5。进化时，从「将1张《生产器械》加入手牌」和「将1张《那塔拉的大树》加入手牌」中选择1项发动。
**原文描述**
进化后 3/5：‧生产器械
‧那塔拉的大树
进化时 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 116311010 《机具占卜师》
**PyAST**
```
card 116311010 "魔导书士" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900011040
    evolve:
        set_cost self:hand<Card> Random(1) where base_card_id==900011040 to 0
```
**真实效果**
进化后 4/4。进化时，随机使自己手牌中1张《修复模式》的消费转变为0。
**原文描述**
进化后 4/4：进化时 随机使1张自己手牌中的修复模式卡片消费转变为0。
**结论**
通过

---

### 116541010 《预视死期者·格莫瑞》
**PyAST**
```
card 116541010 "预视死期者·格莫瑞" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=4):
    keywords: [ward]
    turn_start zone=Deck turn=Self:
        if count(self:cemetery<Card> All) > count(self:deck<Card> All):
            invoke_self
    on_enter on($self):
        if count(self:cemetery<Card> All) > count(self:deck<Card> All):
            grant_ability to self:leader:
                on_necromancy on(self:leader) max=1:
                    gain_shadows event_amount
                    counter pp by event_amount
```
**真实效果**
进化后 3/5。拥有守护（与进化前相同）。
**原文描述**
进化后 3/5：守护
**结论**
通过

---

### 116731020 《机械鞭僧侣》
**PyAST**
```
card 116731020 "机械鞭僧侣" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    on_healed turn=Self on(self:board<Follower> +leader All):
        buff self:board<Follower> All where not has trait 机械 +0/+1
        buff self:board<Follower> other All where has trait 机械 +1/+1
```
**真实效果**
进化后 4/4。自己的回合中每当自己的主战者或从者被回复时，给予自己的非机械从者全体+0/+1、其他机械从者全体+1/+1（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 116441010 《极炎龙骑士·洛乐》
**PyAST**
```
card 116441010 "极炎龙骑士·洛乐" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(7)]:
        if count(self:hand<Card> other All where has trait 机械) >= 2:
            grant_keyword bane to $self
            grant_keyword ward to $self
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword storm to $self
            if count(opponent:board<Follower> All) <= 2:
                repeat 2 times:
                    deal 3 damage to opponent:board<Follower> Random(1)
            else:
                deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116231020 《荣华王子》
**PyAST**
```
card 116231020 "雷维翁的圣骑士" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    traits: [雷维翁, 士兵]
    fanfare:
        select self:board<Follower> other Choose(1) where has trait 士兵
        buff $selected +0/+1
    evolve:
        buff self:deck<Follower> All where has trait 士兵 +1/+1
```
**真实效果**
进化后 4/4。进化时，给予自己牌堆中全部士兵从者卡+1/+1。
**原文描述**
进化后 4/4：进化时 给予自己牌堆中全部的士兵从者卡+1/+1效果。
**结论**
通过

---

### 116811010 《机体工学少女》
**PyAST**
```
card 116811010 "机体工学少女" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900814010
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116841010 《音速机械·洛菈米亚》
**PyAST**
```
card 116841010 "音速机械·洛菈米亚" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=4):
    keywords: [rush]
    on_enter on(self:board<Card> All where has trait 创造物):
        grant_keyword free_evolve to $self
    evolve:
        if ctr:pp >= 6:
            spend_pp 6
            grant_keyword storm to $self
            counter X on $self = distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
            buff $self +ctr:X/+ctr:X
```
**真实效果**
进化后 4/3。拥有突进；进化时，若自己剩余PP为6以上，则消费6点PP，使自身获得疾驰与+X/+X（X为本次对战中自己已被破坏的创造物卡名称种类数）。
**原文描述**
进化后 4/3：突进 
进化时 如果自己剩余的PP为6以上，则会消费自己的PP 6点，并获得疾驰 与+X/+X效果。X为「本次对战中自己已被破坏的创造物卡名称之种类」。
**结论**
通过

---

### 116121010 《回旋机镖精灵》
**PyAST**
```
card 116121010 "回旋机镖精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Card> Random(1) where has trait 机械
                lose_this_ability
```
**真实效果**
进化后 4/4。谢幕曲，下个自己回合开始时从牌堆随机抽取1张机械卡到手牌（与进化前相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 116111020 《嫩叶精灵》
**PyAST**
```
card 116111020 "嫩叶精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter combo by count(self:board<Card> All where has trait 自然)
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116221020 《黑豹侦察者》
**PyAST**
```
card 116221020 "战场的女武神" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            counter pp by 7
            buff $self +3/+3
        else:
            counter pp by 1
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116221030 《雷维翁魔兽使》
**PyAST**
```
card 116221030 "雷维翁魔兽使" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #105711030
            affiliation trait=雷维翁 on $created
    evolve:
        summon 1 #105711030
        affiliation trait=雷维翁 on $created
```
**真实效果**
进化后 4/4。进化时，召唤1只《圣兽白虎》到战场上，并使其获得雷维翁类型。
**原文描述**
进化后 4/4：进化时 召唤1只圣兽白虎到战场上，并使其转变为雷维翁从者。
**结论**
通过

---

### 116211010 《机械输送者》
**PyAST**
```
card 116211010 "义勇骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has trait 士兵) >= 3:
            buff $self +2/+0
            grant_keyword rush to $self
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            draw 1
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116321010 《大地魔女》
**PyAST**
```
card 116321010 "大地魔女" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        draw count(self:board<Amulet> All)
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 116321020 《境界魔导士》
**PyAST**
```
card 116321020 "境界魔导士" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900312010
    evolve:
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                deal 4 damage to opponent:board<Follower> All
        else:
            pay earth_sigil(1):
                deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后 4/4。进化时，土之秘术：给予敌方从者全体2点伤害；土之秘术 2：改为给予4点伤害。
**原文描述**
进化后 4/4：进化时 土之秘术 给予敌方的从者全体2点伤害。
土之秘术 2； 由原本的2点伤害转变为4点伤害。
**结论**
通过

---

### 116411030 《岩槌甲龙》
**PyAST**
```
card 116411030 "岩槌甲龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        deal 1 damage to opponent:board<Follower> Random(1)
        if has trait 自然($discarded):
            deal 1 damage to opponent:leader
    last_words:
        draw 1
```
**真实效果**
进化后 4/4。谢幕曲，抽取1张卡牌（与进化前相同）。
**原文描述**
进化后 4/4：谢幕曲 抽取1张卡片。
**结论**
通过

---

### 116521020 《三爪镰死神》
**PyAST**
```
card 116521020 "三爪镰死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        gain_shadows 2
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116621020 《凶枪战士》
**PyAST**
```
card 116621020 "凶枪战士" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword storm to $self
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116611010 《密约吸血鬼》
**PyAST**
```
card 116611010 "密约吸血鬼" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
进化后 4/4。谢幕曲，下个自己回合开始时抽取1张卡牌（与进化前相同）。
**原文描述**
进化后 4/4：谢幕曲 下个自己的回合开始时，抽取1张卡片。
**结论**
通过

---

### 116711010 《祈光修女》
**PyAST**
```
card 116711010 "祈光修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #101713040
```
**真实效果**
进化后 4/4。拥有守护（与进化前相同）。
**原文描述**
进化后 4/4：守护
**结论**
通过

---

### 116011020 《恣意的画家》
**PyAST**
```
card 116011020 "恣意的画家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where (has trait 机械 or has trait 自然)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116341030 《元素大魔术师·亚连》
**PyAST**
```
card 116341030 "元素大魔术师·亚连" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=4):
    on_play on(self:hand<Amulet> All):
        counter X on $self = count(self:hand<Amulet> history=PlayedThisTurn All)
        if ctr:X == 1:
            buff $self +1/+1
        if ctr:X == 2:
            draw 1
        if ctr:X == 3:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```
**真实效果**
进化后 3/3。当自己使用护符卡时，依本回合使用护符数触发+1/+1、抽1张牌或对敌方全场及主战者造成3点伤害（与进化前相同）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 116731010 《博爱的翼人》
**PyAST**
```
card 116731010 "博爱的翼人" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Amulet> Choose(1)
        spawn_copy 1 of $selected to Hand
        if base_card_id==900034030:
            set_cost self:hand<Amulet> All where base_card_id==900034030 to 0
    evolve:
        select self:hand<Amulet> Choose(1)
        reduce_cost $selected by 1
```
**真实效果**
进化后 4/4。进化时，使自己手牌中1张护符卡消费-1。
**原文描述**
进化后 4/4：进化时 使1张自己手牌中的护符卡消费-1。
**结论**
通过

---

### 116431020 《金刚钻厚头龙》
**PyAST**
```
card 116431020 "金刚钻厚头龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:discard_this_turn > 0:
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        deal 2 damage to opponent:leader
```
**真实效果**
进化后 4/4。进化时，给予1个敌方从者2点伤害，并给予敌方主战者2点伤害。
**原文描述**
进化后 4/4：进化时 给予1个敌方的从者2点伤害，并给予敌方的主战者2点伤害。
**结论**
通过

---

### 116811030 《装甲铠鼠》
**PyAST**
```
card 116811030 "装甲铠鼠" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 1 #900011050
        add_to_hand 1 #900011040
```
**真实效果**
进化后 4/5。拥有守护；谢幕曲，将1张《生产器械》与1张《修复模式》加入手牌（与进化前相同）。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 116041010 《神谕的大天使·加百列》
**PyAST**
```
card 116041010 "神谕的大天使·加百列" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        counter X on $self = ctr:pp
        buff $self +ctr:X/+ctr:X
        select self:board<Follower> other Choose(1)
        buff $selected +ctr:X/+ctr:X
        counter pp by -ctr:X
```
**真实效果**
进化后 4/5。拥有守护（与进化前相同）。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 116331010 《风暴元素使》
**PyAST**
```
card 116331010 "风暴元素使" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            restore 2 life to self:leader
    evolve:
        if count(self:board<Amulet> All) > 0 and count(opponent:board<Follower> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后 5/5。进化时，若自己战场上有护符且敌方战场上有从者，则将1个自己的护符收回手牌，并给予1个敌方从者3点伤害。
**原文描述**
进化后 5/5：进化时 将1个自己的护符收回手牌中。给予1个敌方的从者3点伤害。（在自己的战场与敌方的战场上皆有可指定的卡片时才可发动）
**结论**
通过

---

### 116631010 《机巧魔护士》
**PyAST**
```
card 116631010 "机巧魔护士" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) >= 10:
            recover_ep 1
    evolve:
        if count(self:hand<Card> All where has trait 机械) >= 2:
            grant_ability to self:leader unique="116631010_leader":
                turn_end turn=Opponent:
                    summon 1 #900011050
```
**真实效果**
进化后 5/5。进化时，若自己手牌中的机械卡为2张以上，则在这场对战中给予自己的主战者「敌方回合结束时，召唤1个《生产器械》到战场上」效果（主战者无法重复叠加）。
**原文描述**
进化后 5/5：进化时 如果自己手牌中的机械卡张数为2张以上，则会在这场对战中，给予自己的主战者「敌方的回合结束时，召唤1个生产器械到战场上」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 116431010 《飓铁龙人》
**PyAST**
```
card 116431010 "飓铁龙人" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if overflow:
            add_to_hand 3 #900011050
            set_cost self:hand<Follower> All where base_card_id==900011050 to 0
        else:
            add_to_hand 1 #900011050
            set_cost self:hand<Follower> All where base_card_id==900011050 to 0
    evolve:
        select self:board<Follower> Choose(1) where (has trait 机械 and not is Evolved)
        evolve $selected
```
**真实效果**
进化后 4/5。进化时，使1个自己未进化的机械从者进化。
**原文描述**
进化后 4/5：进化时 使1个自己「未进化的机械从者」进化。（进化时的能力将无法发动）
**结论**
通过

---

### 116221010 《勇悍骑士·格尔德》
**PyAST**
```
card 116221010 "雷维翁的机械兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [雷维翁, 机械]
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword rush to $self
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Card> Random(1) where has trait 指挥官
                lose_this_ability
```
**真实效果**
进化后 5/5。谢幕曲，下个自己回合开始时从牌堆随机抽取1张指挥官卡到手牌（与进化前相同）。
**原文描述**
进化后 5/5：谢幕曲 下个自己的回合开始时，随机将1张指挥官卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 116211020 《锐击暗杀者》
**PyAST**
```
card 116211020 "钢铁士兵" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=1):
    keywords: [ambush, bane]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +0/+4
```
**真实效果**
进化后 4/4。拥有潜行、必杀（与进化前相同）。
**原文描述**
进化后 4/4：潜行 
必杀
**结论**
通过

---

### 116521010 《兽魂灵媒师》
**PyAST**
```
card 116521010 "兽魂灵媒师" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    last_words:
        add_to_hand 1 #900034030
        set_cost self:hand<Amulet> All where base_card_id==900034030 to 0
```
**真实效果**
进化后 4/5。谢幕曲，将1张《那塔拉的大树》加入手牌并使其消费变为0（与进化前相同）。
**原文描述**
进化后 4/5：与进化前能力相同。
**结论**
通过

---

### 116511020 《亡灵使役者》
**PyAST**
```
card 116511020 "亡灵使役者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #900541060
        else:
            summon 1 #900541060
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 116721020 《辉耀灵鼠族》
**PyAST**
```
card 116721020 "辉耀灵鼠族" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All where has trait 自然) > 0:
            buff $self +1/+1
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116711030 《天惠圣鸟》
**PyAST**
```
card 116711030 "天惠圣鸟" (Follower, clan=主教, cost=3, atk=3, life=1, rarity=1):
    fanfare [enhance(6)]:
        summon 1 #102723010
        if ctr:pp_at_play >= 6:
            advance_countdown self:board<Amulet> All where base_card_id==900711190 by 3
```
**真实效果**
进化后 5/3，无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 116811020 《魔导具技师》
**PyAST**
```
card 116811020 "魔导具技师" (Follower, clan=复仇者, cost=3, atk=1, life=1, rarity=1):
    choice: #900811030
    choice: #900811010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900811030 or base_card_id==900811010)
        move $selected to Board
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 116021010 《爱之歌演唱者》
**PyAST**
```
card 116021010 "爱之歌演唱者" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        grant_ability to $selected [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier DealtCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 116011010 《浪漫寻宝家》
**PyAST**
```
card 116011010 "浪漫寻宝家" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where (has trait 机械 or has trait 自然)) > 0:
            select self:hand<Card> other Choose(1) where (has trait 机械 or has trait 自然)
            discard $selected
            if count($selected) > 0:
                tutor self:deck<Card> Random(2) where same trait as $selected
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 116331020 《异面巫术师》
**PyAST**
```
card 116331020 "异面巫术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        select any:board Choose(1) where (has kind Follower or has kind Amulet)
        if ctr:spellboost >= 5 and has clan 巫师($selected):
            transform $selected into #110341010
        else:
            transform $selected into #900311020
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 116141030 《森林彩饰者·精灵女王》
**PyAST**
```
card 116141030 "森林彩饰者·精灵女王" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        draw 1
    evolve:
        repeat count(self:hand All) times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/5。拥有守护；进化时，随机给予1个敌方从者1点伤害，重复执行与自己手牌数等量的次数。
**原文描述**
进化后 4/5：守护 
进化时 随机给予1个敌方的从者1点伤害。这个行动将进行与「自己的手牌张数」同等次数。
**结论**
通过

---

### 116531020 《王墓之骸》
**PyAST**
```
card 116531020 "王墓之骸" (Follower, clan=死灵术士, cost=3, atk=1, life=2, rarity=3):
    fanfare [enhance(6)]:
        summon 1 #900541070
        if ctr:pp_at_play >= 6:
            summon 1 #131531020
            evolve $self
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 116231010 《流丽的枪术士》
**PyAST**
```
card 116231010 "铁壁的守护者" (Follower, clan=皇家护卫, cost=5, atk=3, life=6, rarity=3):
    keywords: [rush]
    fanfare [enhance(8)]:
        if count(self:hand<Card> All where has trait 指挥官) >= 2:
            grant_keyword bane to $self
            damage_modifier TakenCap amount=0 mask=All reduce charges=1 on $self
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
            counter pp by 5
```
**真实效果**
进化后 5/4。拥有突进（与进化前相同）。
**原文描述**
进化后 5/4：突进
**结论**
通过

---

### 116631020 《悖德的狂兽》
**PyAST**
```
card 116631020 "悖德的狂兽" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    evolve:
        grant_ability to self:leader unique="116631020_leader":
            on_deck_to_hand turn=Self on(self:hand<Card> All):
                deal 1 damage to opponent:board<Follower> +leader Random(1)
```
**真实效果**
进化后 5/5。进化时，在这场对战中给予自己的主战者「自己的回合中，每当有卡牌由自己的牌堆加入手牌时，随机给予敌方主战者或1个敌方从者1点伤害」效果（主战者无法重复叠加）。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「自己的回合中，每当有卡片由自己的牌堆增加到手牌中时，随机给予敌方的主战者或1个敌方的从者1点伤害。此行动将进行X次。X为增加的卡片张数」效果。主战者无法重复叠加此效果。（所抽取的卡片视为由牌堆增加到手牌中的卡片）
**结论**
通过

---

### 116131020 《铁扇精灵》
**PyAST**
```
card 116131020 "铁扇精灵" (Follower, clan=精灵, cost=4, atk=5, life=3, rarity=3):
    fanfare:
        tutor self:deck<Card> Random(1) where (has trait 机械 and base_card_id != 116131020)
        reduce_cost $created by 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后 7/5。进化时，发动与入场曲相同的能力（从牌堆随机抽取1张《铁扇精灵》以外的机械卡到手牌并使其消费-1）。
**原文描述**
进化后 7/5：进化时 随机将1张机械卡（铁扇精灵除外），由自己的牌堆抽取到手牌中，并使其消费-1。
**结论**
通过

---

### 116611020 《血刃狂战士》
**PyAST**
```
card 116611020 "血刃狂战士" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where (base_card_id==116611020 and other than $self)) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后 6/5。拥有突进（与进化前相同）。
**原文描述**
进化后 6/5：突进
**结论**
通过

---

### 116711020 《扬旗翼族》
**PyAST**
```
card 116711020 "扬旗翼族" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=1):
    crystallize #116711020 (cost=2):
        countdown(3)
        fanfare:
            if count(self:hand<Card> other All) > count(opponent:hand All):
                advance_countdown $self by 1
        last_words:
            summon 1 #116711020
    keywords: [storm]
```
**真实效果**
进化后 4/6。拥有疾驰（与进化前相同）。
**原文描述**
进化后 4/6：与进化前能力相同。
**结论**
通过

---

### 116641020 《拂晓吸血鬼·诺因》
**PyAST**
```
card 116641020 "拂晓吸血鬼·诺因" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4, evolved_attack=4, evolved_life=4):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            select self:board<Follower> other Choose(1) where has trait 机械
            destroy $selected
            evolve $self
    turn_end turn=Self if $self is Evolved:
        summon 2 #900011050
        if count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) >= 10:
            buff self:board<Follower> other All where has trait 机械 +2/+2
            grant_keyword ward to self:board<Follower> other All where has trait 机械
```
**真实效果**
进化后 4/4。拥有守护；已进化时，自己的回合结束时召唤2个《生产器械》到战场上，若本次对战中自己已被破坏的机械从者数为10个以上，则给予自己的其他机械从者全体+2/+2与守护。
**原文描述**
进化后 4/4：守护 
自己的回合结束时，召唤2个生产器械到战场上。如果本次对战中自己已被破坏的机械从者数为10个以上，则会给予自己的其他机械从者全体+2/+2与守护 效果。
**结论**
通过

---

### 116831010 《铁螫灭击者》
**PyAST**
```
card 116831010 "铁螫灭击者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900814010
    evolve:
        summon 1 #900811010
```
**真实效果**
进化后 6/5。进化时，召唤1个《古老的创造物》到战场上。
**原文描述**
进化后 6/5：进化时 召唤1个古老的创造物到战场上。
**结论**
通过

---

### 116411010 《治愈的龙骑士》
**PyAST**
```
card 116411010 "治愈的龙骑士" (Follower, clan=龙族, cost=4, atk=2, life=6, rarity=1):
    on_discard on($self):
        restore 3 life to self:leader
    turn_end turn=Self:
        restore 3 life to self:leader
```
**真实效果**
进化后 4/8。自己的回合结束时，回复自己的主战者3点生命值（与进化前相同）。
**原文描述**
进化后 4/8：自己的回合结束时，回复自己的主战者3点生命值。
**结论**
通过

---

### 116421010 《汞合金装甲龙》
**PyAST**
```
card 116421010 "汞合金装甲龙" (Follower, clan=龙族, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        deal 2 damage to opponent:leader
        select self:board<Follower> other Choose(1) where has trait 机械
        buff $selected +2/+0
```
**真实效果**
进化后 6/5，无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 116511010 《妙舞幽魂》
**PyAST**
```
card 116511010 "妙舞幽魂" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #900511020
        else:
            summon 1 #900511020
        buff self:board<Follower> All where base_card_id==900511020 +1/+0
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 116721010 《崇光信仰者》
**PyAST**
```
card 116721010 "崇光信仰者" (Follower, clan=主教, cost=4, atk=1, life=5, rarity=2):
    keywords: [ward]
    turn_start turn=Opponent:
        buff $self +count(self:board<Follower> All where has ward) * 2/+0
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #116721010
```
**真实效果**
进化后 3/7。拥有守护；敌方回合开始时，依自己战场上有守护的从者数获得+2/+0（与进化前相同）。
**原文描述**
进化后 3/7：守护 
敌方的回合开始时，依「自己战场上有守护 效果的从者数」获得+2/+0效果。
**结论**
通过

---

### 116741010 《圣拳月兔妖·洁思缇》
**PyAST**
```
card 116741010 "圣拳月兔妖·洁思缇" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=4):
    fuse: self:hand<Card> All where has trait 自然
    on_fuse:
        restore 1 life to self:leader
    keywords: [storm]
    fanfare:
        if ctr:fuse_count >= 1:
            grant_keyword bane to $self
        if ctr:fuse_count >= 2:
            grant_keyword ward to $self
        if ctr:fuse_count >= 3:
            grant_keyword drain to $self
```
**真实效果**
进化后 5/7。拥有疾驰（与进化前相同）。
**原文描述**
进化后 5/7：疾驰
**结论**
通过

---

### 116241020 《迅猛驭剑士·葛雷森》
**PyAST**
```
card 116241020 "机械王女" (Follower, clan=皇家护卫, cost=8, atk=6, life=6, rarity=4):
    keywords: [rush]
    on_draw on($self):
        reveal $self
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All where has trait 机械):
                buff $trigger +1/+0
                grant_keyword rush to $trigger
    fanfare:
        grant_ability to self:leader:
            on_attack on(self:board<Follower> All where has trait 机械):
                if not is CurrentAttackHitLeader($trigger):
                    deal 1 damage to opponent:leader
```
**真实效果**
进化后 6/7。拥有突进（与进化前相同）。
**原文描述**
进化后 6/7：突进
**结论**
通过

---

### 116111010 《妖精参谋》
**PyAST**
```
card 116111010 "妖精参谋" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #900111010
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where base_card_id==900111010) damage to $selected
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 116311020 《冰雪魔法师》
**PyAST**
```
card 116311020 "过载魔女" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            select opponent:board<Follower> sort=Attack-desc Random(1)
            transform $selected into #900311010
```
**真实效果**
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 116421020 《繁茂的剑龙》
**PyAST**
```
card 116421020 "繁茂的剑龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=2):
    keywords: [rush]
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        if has trait 自然($discarded):
            grant_keyword ward to $self
    last_words:
        draw 1
```
**真实效果**
进化后 7/7。拥有突进；谢幕曲，抽取1张卡牌（与进化前相同）。
**原文描述**
进化后 7/7：突进 
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 116511030 《复生死灵法师》
**PyAST**
```
card 116511030 "复生死灵法师" (Follower, clan=死灵术士, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            reanimate(5)
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 116621010 《夜想吸血鬼》
**PyAST**
```
card 116621010 "夜想吸血鬼" (Follower, clan=吸血鬼, cost=5, atk=2, life=4, rarity=2):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        if ctr:wrath >= 7:
            restore 4 life to self:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
进化后 4/6，无进化后效果。
**原文描述**
进化后 4/6：(无效果)
**结论**
通过

---

### 116611030 《孤高的恶鬼》
**PyAST**
```
card 116611030 "孤高的恶鬼" (Follower, clan=吸血鬼, cost=5, atk=2, life=5, rarity=1):
    keywords: [bane]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 2
                lose_this_ability
```
**真实效果**
进化后 4/7。拥有必杀；谢幕曲，下个自己回合开始时抽取2张卡牌（与进化前相同）。
**原文描述**
进化后 4/7：与进化前能力相同。
**结论**
通过

---

### 116131010 《扬风妖精》
**PyAST**
```
card 116131010 "扬风妖精" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=3):
    on_play on(self:leader):
        if ctr:combo >= 5:
            draw 1
    fanfare:
        counter pp by 4
```
**真实效果**
进化后 4/4。当自己使用卡牌时，若为本回合中使用的第5张以上卡牌，则抽取1张卡牌（与进化前相同）。
**原文描述**
进化后 4/4：当自己使用卡片时，如果该卡片为本回合中使用的第5张以上的卡片，则会抽取1张卡片。
**结论**
通过

---

### 116241030 《白银的耀闪·艾蜜莉亚》
**PyAST**
```
card 116241030 "白银的耀闪·艾蜜莉亚" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=4):
    traits: [雷维翁, 指挥官]
    fanfare [enhance(7)]:
        tutor self:deck<Follower> distinct Random(2) where has trait 士兵
        if ctr:pp_at_play >= 7:
            damage_modifier TakenCap amount=0 mask=All reduce charges=1 on $self
            grant_keyword free_evolve to $self
    evolve:
        select self:hand<Follower> Choose(1) where has trait 士兵
        reduce_cost $selected by 3 [dur=ThisTurn]
```
**真实效果**
进化后 6/6。进化时，到回合结束为止使自己手牌中1张士兵从者卡消费-3。
**原文描述**
进化后 6/6：进化时 到回合结束为止，使1张自己手牌中的士兵从者卡消费-3。
**结论**
通过

---

### 116741030 《乐园双翼·迦楼罗》
**PyAST**
```
card 116741030 "乐园双翼·迦楼罗" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        discover 1 from self:deck<Amulet> sort=Cost-desc Random(1) offer=1 to Board where prop:Cost <= ctr:shadow
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where (prop:Cost <= ctr:shadow and base_card_id != 116741030)
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 116831020 《歼炮巨龟》
**PyAST**
```
card 116831020 "歼炮巨龟" (Follower, clan=复仇者, cost=5, atk=1, life=5, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) where (has trait 机械 or has trait 自然)
        move $selected to Board
        grant_keyword rush to $created
        grant_ability to $created:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
进化后 3/7，无进化后效果。
**原文描述**
进化后 3/7：(无效果)
**结论**
通过

---

### 116541030 《噬梦貘》
**PyAST**
```
card 116541030 "噬梦貘" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    keywords: [rush]
    last_words:
        modes Random(pick=1):
            option 1:
                restore 2 life to self:leader
            option 2:
                gain_shadows 2
    fanfare:
        repeat 5 times:
            pay shadow(3):
                summon 1 #116541030
```
**真实效果**
进化后 5/5。拥有突进；谢幕曲，随机发动「回复自己主战者2点生命值」或「自己墓场+2」（与进化前相同）。
**原文描述**
进化后 5/5：突进 
谢幕曲 由「回复自己的主战者2点生命值」及「自己的墓场+2」之中，随机发动1种能力。
**结论**
通过

---

### 116741020 《机指狂人·伊维尔》
**PyAST**
```
card 116741020 "机指狂人·伊维尔" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=4):
    on_play on(self:hand<Follower> All where has trait 机械):
        deal 2 damage to $trigger
        buff $trigger +2/+0
        grant_keyword rush to $trigger
    fanfare:
        add_to_hand 2 #112711010
        set_cost self:hand<Follower> All where base_card_id==900711220 to 0
```
**真实效果**
进化后 5/5。每当自己使用机械从者卡时，给予该从者2点伤害并使其获得+2/+0与突进（与进化前相同）。
**原文描述**
进化后 5/5：每当自己使用机械从者卡时，给予该从者2点伤害。使该从者获得+2/+0与突进 效果。
**结论**
通过

---

### 116141020 《螺旋铁腕·达米安》
**PyAST**
```
card 116141020 "螺旋铁腕·达米安" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=4):
    traits: [机械]
    strike:
        counter X on $self = count(self:board<Follower> All where has trait 机械)
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
    fanfare:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 机械 and other than $self)) > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后 6/7。攻击时，给予敌方主战者与敌方从者全体与自己战场上的机械从者数等量的伤害（与进化前相同）。
**原文描述**
进化后 6/7：攻击时 给予敌方的主战者及敌方的从者全体与「自己战场上的机械从者数」等量的伤害。
**结论**
通过

---

### 116641010 《魔兽女帝·涅蕾雅》
**PyAST**
```
card 116641010 "魔兽女帝·涅蕾雅" (Follower, clan=吸血鬼, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #103621040
        grant_keyword ward to $created
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve $self
    strike if $self is Evolved:
        buff opponent:board<Follower> All -2/-2
```
**真实效果**
进化后 5/5。已进化时，攻击时给予敌方从者全体-2/-2。
**原文描述**
进化后 5/5：攻击时 给予敌方的从者全体-2/-2效果。（生命值最大值为0以下的从者将会被破坏）
**结论**
通过

---

### 116441020 《狂涛蛇颈龙》
**PyAST**
```
card 116441020 "狂涛蛇颈龙" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_discard on(self:leader):
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        if ctr:max_pp >= 10:
            grant_keyword free_evolve to $self
    evolve:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        draw 2
        if has trait 自然($discarded):
            restore 2 life to self:leader
```
**真实效果**
进化后 7/7。进化时，舍弃1张自己的手牌并抽取2张卡牌；若舍弃的卡牌为自然卡，则回复自己的主战者2点生命值。
**原文描述**
进化后 7/7：进化时 舍弃1张自己的手牌。抽取2张卡片。如果舍弃的卡片为自然卡，则会额外再回复自己的主战者2点生命值。
**结论**
通过

---

### 116121020 《森之斧力士》
**PyAST**
```
card 116121020 "森之斧力士" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=2):
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 116411020 《旋棍龙人》
**PyAST**
```
card 116411020 "旋棍龙人" (Follower, clan=龙族, cost=6, atk=4, life=4, rarity=1):
    crystallize #116411020 (cost=1):
        countdown(3)
        turn_end turn=Self:
            add_to_hand 1 #900011050
    fanfare:
        summon 3 #900011050
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 116441030 《造极霸龙·吉尔沃》
**PyAST**
```
card 116441030 "造极霸龙·吉尔沃" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:board<Card> All) <= 1:
                    if count(opponent:board<Follower> All) > 0:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    else:
                        deal 5 damage to opponent:leader
    evolve:
        deal 2 damage to any:board<Follower> other All
```
**真实效果**
进化后 7/7。拥有守护；进化时，给予其他从者全体2点伤害。
**原文描述**
进化后 7/7：守护 
进化时 给予其他从者全体2点伤害。
**结论**
通过

---

### 116841030 《灭裂械爪熊》
**PyAST**
```
card 116841030 "灭裂械爪熊" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    keywords: [rush]
    on_attack on(self:board<Follower> All where (has trait 机械 or has trait 自然)):
        counter pp by 1
    turn_end turn=Self:
        if ctr:pp >= 1:
            deal 5 damage to opponent:board<Follower> Random(1)
        if ctr:pp >= 3:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```
**真实效果**
进化后 8/8。拥有突进；自己的机械或自然从者攻击时回复1点PP；自己的回合结束时依剩余PP造成伤害（与进化前相同）。
**原文描述**
进化后 8/8：与进化前能力相同。
**结论**
通过

---

### 116031020 《爆炎魔神》
**PyAST**
```
card 116031020 "爆炎魔神" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        if prop:TurnIndex >= 10:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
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

### 116041020 《钢铁与大地之神》
**PyAST**
```
card 116041020 "钢铁与大地之神" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    fuse: any:board All where (has trait 机械 or has trait 自然)
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal ctr:fuse_count damage to $selected
        repeat ctr:fuse_count times:
            tutor self:deck<Card> Random(1) where (has trait 机械 or has trait 自然)
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 116241010 《战犀骑士·帕特里克》
**PyAST**
```
card 116241010 "钢铁的女帝" (Follower, clan=皇家护卫, cost=6, atk=5, life=5, rarity=4):
    crystallize #116241010 (cost=1):
        countdown(1)
        fanfare:
            add_to_hand 1 #900034030
        last_words:
            if prop:TurnIndex(self:leader) % 2 == 1:
                tutor self:deck<Card> Random(1) where (has trait 自然 and prop:Cost <= ctr:pp)
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All) == 0:
            counter pp by 6
```
**真实效果**
进化后 8/10。拥有守护（与进化前相同）。
**原文描述**
进化后 8/10：守护
**结论**
通过

---

### 116841020 《天地侵略者·贝尔弗特》
**PyAST**
```
card 116841020 "天地侵略者·贝尔弗特" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fuse: any:board All where has trait 机械
    keywords: [rush]
    fanfare:
        repeat ctr:fuse_count times:
            modes Random(pick=1):
                option 1:
                    summon 1 #900841120
                option 2:
                    summon 1 #900841130
                option 3:
                    buff $self +3/+3
                    draw 3
```
**真实效果**
进化后 8/8。拥有突进（与进化前相同）。
**原文描述**
进化后 8/8：突进
**结论**
通过

---

### 116341010 《无尽巫师·桃乐丝》
**PyAST**
```
card 116341010 "无尽巫师·桃乐丝" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 9 - count(self:hand All)
        spellboost self:hand All by 3
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 116211030 《爆击战士》
**PyAST**
```
card 116211030 "爆击战士" (Follower, clan=皇家护卫, cost=8, atk=6, life=7, rarity=3):
    accelerate #116211030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后 9/10。拥有守护（与进化前相同）。
**原文描述**
进化后 9/10：守护
**结论**
通过

---

### 116821010 《环刃女将》
**PyAST**
```
card 116821010 "环刃女将" (Follower, clan=复仇者, cost=8, atk=2, life=2, rarity=2):
    accelerate #116821010 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            add_to_hand 1 #900814010
    choice: #900811060
    choice: #900811040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900811050 or base_card_id==900811040)
        move $selected to Board
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 116311030 《魔素巨像》
**PyAST**
```
card 116311030 "魔素巨像" (Follower, clan=巫师, cost=9, atk=8, life=8, rarity=1):
    crystallize #116311030 (cost=2):
        traits: [土之印]
        fanfare:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```
**真实效果**
进化后 10/10，无进化后效果。
**原文描述**
进化后 10/10：(无效果)
**结论**
通过

---

### 116641030 《祸网巨蛛》
**PyAST**
```
card 116641030 "祸网巨蛛" (Follower, clan=吸血鬼, cost=10, atk=5, life=10, rarity=4):
    crystallize #116641030 (cost=2):
        countdown(10)
        on_enter on(self:board<Amulet> other All):
            advance_countdown $self by 1
        last_words:
            summon 1 #116641030
    on_enter on($self):
        grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
    on_play turn=Opponent max=1 on(opponent:hand<Follower> All):
        grant_keyword cannot_attack to $trigger [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 7/12。当敌方使用从者卡时，使该从者到敌方回合结束为止无法攻击，每个敌方回合仅限1次（与进化前相同）。
**原文描述**
进化后 7/12：当敌方使用从者卡时，使该从者到敌方的回合结束为止无法进行攻击。（每个敌方的回合仅限发动1次）
**结论**
通过

---

### 116141010 《觉醒的大地》
**PyAST**
```
card 116141010 "世界树之母·米丝特莉娜" (Follower, clan=精灵, cost=7, atk=4, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:combo >= 5:
            reduce_cost $self by 4
    fanfare:
        if ctr:combo >= 5:
            destroy opponent:board<Follower> Random(4)
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 116341020 《钢铁魔兽·莱柯罗埃》
**PyAST**
```
card 116341020 "钢铁魔兽·莱柯罗埃" (Follower, clan=巫师, cost=18, atk=5, life=5, rarity=4):
    fuse: any:board All where has trait 机械
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Follower> All where has trait 机械)
        bounce self:board<Follower> All where (has trait 机械 and base_card_id != 116341020)
        repeat ctr:X times:
            summon 1 #900011050
        buff self:board<Follower> All where base_card_id==900011050 +((ctr:fuse_count + 1) / 2)/+((ctr:fuse_count + 1) / 2)
        grant_keyword rush to self:board<Follower> All where base_card_id==900011050
```
**真实效果**
进化后 7/7。拥有守护（与进化前相同）。
**原文描述**
进化后 7/7：守护
**结论**
通过
