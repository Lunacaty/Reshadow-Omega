# SOR 勒比卢的旋风 · 进化后效果补全与审阅

> 进度：88 / 88（通过 87 / 错误 1 / 悬置 0）

---

### 118821010 《密舱人造少女》
**PyAST**
```
card 118821010 "密舱人造少女" (Follower, clan=复仇者, cost=0, atk=0, life=2, rarity=2):
    turn_end turn=Self:
        if ctr:pp >= 1:
            restore 2 life to self:leader
        if ctr:pp >= 3:
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 2/4（标准 +2/+2）；保留回合结束时根据剩余 PP 回复主战者 2 点生命值、PP 为 3 以上额外对敌方主战者造成 2 点伤害的能力。
**原文描述**
进化后 2/4：与进化前能力相同。
**结论**
通过

---

### 118341010 《疾速英雄·麦哲》
**PyAST**
```
card 118341010 "疾速英雄·麦哲" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=4):
    on_leave turn=Self on(self:board<Amulet> All):
        add_to_hand 1 #900344080
    fanfare:
        add_to_hand 1 #900012020
    evolve:
        add_to_hand 1 #900344080
        reduce_cost self:hand<Card> All where base_card_id==900344080 by 1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留自己回合中护符离场时增加 1 张《迅枪连击》到手牌中的能力；进化时增加 1 张《迅枪连击》到手牌中，并使自己手牌中所有《迅枪连击》消费 -1。
**原文描述**
进化后 3/4：自己的回合中，每当自己的护符离场时，增加1张迅枪连击卡片到手牌中。
进化时 增加1张迅枪连击卡片到手牌中。使全部自己手牌中的迅枪连击消费-1。
**结论**
通过

---

### 118141010 《优美的猫姊妹·暹罗与暹玛》
**PyAST**
```
card 118141010 "优美的猫姊妹·暹罗与暹玛" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            grant_keyword storm to $self
        if ctr:combo >= 5:
            evolve $self
        if ctr:combo >= 7:
            add_to_hand 1 #900134010
            add_to_hand 1 #900134020
            set_cost self:hand<Card> All where (base_card_id==900134010 or base_card_id==900134020) to 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力（入场曲包含满足连击条件时自身进化的效果）。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 118841010 《缥缈虚无·依璐凯诺》
**PyAST**
```
card 118841010 "缥缈虚无·依璐凯诺" (Follower, clan=复仇者, cost=1, atk=1, life=1, evolved_attack=2, evolved_life=2, rarity=4):
    last_words:
        add_to_hand 1 #118841010
        buff self:hand<Follower> All where base_card_id==118841010 +0/+prop:Life($self)
    fanfare:
        if prop:Life($self) >= 4:
            add_to_hand 1 #900841160
            banish $self
    evolve:
        debuff opponent:board<Follower> All -1/-1
```
**真实效果**
进化后身材为 2/2（非标准，已标注 `evolved_attack=2, evolved_life=2`）；保留谢幕曲增加 1 张《缥缈虚无·依璐凯诺》到手牌中并赋予 +0/+X（X 为破坏时生命值）的效果；进化时给予敌方全体随从 -1/-1 效果。
**原文描述**
进化后 2/2：谢幕曲 增加1张缥缈虚无·依璐凯诺卡片到手牌中，并给予+0/+X效果。X为「被破坏当前的生命值」。
进化时 给予敌方的从者全体-1/-1效果。（生命值最大值为0以下的从者将会被破坏）
**结论**
通过

---

### 118111030 《仙人掌牛仔》
**PyAST**
```
card 118111030 "仙人掌牛仔" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    last_words:
        summon 1 #900012020
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进关键词与谢幕曲召唤 1 个《顺从的骏马》到战场上的能力。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 118211030 《忍者狸猫》
**PyAST**
```
card 118211030 "忍者狸猫" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
    on_buff max=1:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留潜行关键词与每回合 1 次被能力加攻/加血时获得「下一次受到的伤害转变为 0」的能力。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 118411020 《龙炎设计师》
**PyAST**
```
card 118411020 "龙炎设计师" (Follower, clan=龙族, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900012030
        else:
            add_to_hand 1 #900012030
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 118511020 《白骨怪客》
**PyAST**
```
card 118511020 "白骨怪客" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    last_words:
        pay shadow(1):
            summon 1 #900511010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform $self into #900511220
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留谢幕曲死灵术 1 召唤 1 个《骷髅士兵》到战场上的能力。
**原文描述**
进化后 3/3：谢幕曲 死灵术 1； 召唤1个骷髅士兵到战场上。
**结论**
通过

---

### 118711010 《圣石的使徒》
**PyAST**
```
card 118711010 "圣石的使徒" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if count(self:board<Amulet> All) > 0:
            buff $self +1/+1
        if ctr:pp_at_play >= 5:
            summon 1 #900711070
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 3/3：守护
**结论**
通过

---

### 118811020 《线偶大师》
**PyAST**
```
card 118811020 "线偶大师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        add_to_hand 2 #900811050
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +4/+4
            add_to_hand 2 #900811050
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留每回合 1 次《悬丝傀儡》进入自己战场时增加 2 张《悬丝傀儡》到手牌中的能力。
**原文描述**
进化后 3/3：当悬丝傀儡进入自己的战场时，增加2张悬丝傀儡卡片到手牌中。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 118011010 《勒比卢的恶徒》
**PyAST**
```
card 118011010 "勒比卢的恶徒" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    on_buff max=1:
        buff $self +1/+2
        grant_keyword rush to $self
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #118011010
            buff self:board<Follower> All where base_card_id==118011010 +1/+1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时获得 +1/+2 与突进的能力。
**原文描述**
进化后 3/3：当这个从者的攻击力或生命值因能力而获得+效果时，获得+1/+2与突进 效果。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 118231020 《激进的神枪手》
**PyAST**
```
card 118231020 "激进的神枪手" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare:
        grant_ability to self:leader:
            on_enter on(self:board<Amulet> All):
                counter rally by 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        summon 1 #900012020
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留必杀关键词；进化时对 1 个敌方随从造成 3 点伤害，并召唤 1 个《顺从的骏马》到自己战场上。
**原文描述**
进化后 3/3：必杀
进化时 给予1个敌方的随从3点伤害，召唤1个顺从的骏马到自己的场上。
**结论**
通过

---

### 118311010 《勒比卢的保安官》
**PyAST**
```
card 118311010 "勒比卢的保安官" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900012020
        draw 1
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 118541010 《淘金潮的狂魂》
**PyAST**
```
card 118541010 "淘金潮的狂魂" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 3 #900511020
    evolve:
        grant_ability to self:leader unique="118541010_leader":
            turn_end turn=Self:
                modes RandomUnused(pick=1):
                    option 1:
                        summon 1 #103521030
                    option 2:
                        summon 1 #900012040
                    option 3:
                        draw 1
                        gain_shadows 1
                    option 4:
                        deal 2 damage to opponent:leader
                        restore 2 life to self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时在本场对战中给予自己主战者不可重复叠加的能力：「自己的回合结束时，从『召唤 1 个《蹒跚的活尸》』『召唤 1 个《魔导装甲车》』『抽 1 张牌并墓场 +1』『对敌方主战者造成 2 点伤害并回复自己主战者 2 点生命值』中随机发动 1 种尚未发动的能力」。
**原文描述**
进化后 4/4：进化时 这场对战中，给予自己的主战者「自己的回合结束时，从下列能力之中，随机发动1种尚未发动的能力」效果。主战者无法重复叠加此效果。
「召唤1个蹒跚的活尸到战场上」「召唤1个魔导装甲车到战场上」「抽取1张卡片。自己的墓场+1」「给予敌方的主战者2点伤害。回复自己的主战者2点生命值」
**结论**
通过

---

### 118031010 《浪游厨人》
**PyAST**
```
card 118031010 "浪游厨人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    on_buff max=1:
        deal 3 damage to opponent:board<Follower> Random(1)
        restore 3 life to self:leader
    evolve:
        summon 1 #900012040
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时随机对 1 个敌方随从造成 3 点伤害并回复自己主战者 3 点生命值的能力；进化时召唤 1 个《魔导装甲车》到战场上。
**原文描述**
进化后 4/4：当这个从者的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的从者3点伤害。回复自己的主战者3点生命值。（每个自己的回合仅限发动1次）
进化时 召唤1个魔导装甲车到战场上。
**结论**
通过

---

### 118611010 《斗志高昂的狼人》
**PyAST**
```
card 118611010 "斗志高昂的狼人" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if ctr:wrath >= 7:
            buff $self +1/+1
            grant_keyword storm to $self
        else:
            deal 1 damage to self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 4/4：突进
**结论**
通过

---

### 118731010 《伐罪狙击手》
**PyAST**
```
card 118731010 "伐罪狙击手" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        counter X on $self = (count(self:shadow<Amulet> history=DestroyedThisMatch All) + 1) / 2
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        deal ctr:X damage to opponent:leader
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护关键词；进化时使 1 个生命值为 3 以下的敌方随从消失。
**原文描述**
进化后 4/4：守护 
进化时 使1个生命值为3以下的敌方从者消失。
**结论**
通过

---

### 118131020 《小槌勇士·斯库娜》
**PyAST**
```
card 118131020 "小槌勇士·斯库娜" (Follower, clan=精灵, cost=2, atk=2, life=2, evolved_attack=2, evolved_life=4, rarity=3):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            evolve $self
    on_evolve on($self):
        grant_keyword storm to $self
    strike if $self is Evolved:
        counter X on $self = distinct(self:cemetery<Amulet> history=LeftThisMatch All)
        buff $self +ctr:X/+0
```
**真实效果**
进化后身材为 2/4（非标准，已标注 `evolved_attack=2, evolved_life=4`）；进化时获得疾驰关键词；进化后攻击时获得 +X/+0 效果（X 为本次对战中自己已离场的护符名称种类数）。
**原文描述**
进化后 2/4：疾驰 
攻击时 获得+X/+0效果。X为「本次对战中自己已离场的护符名称之种类」。
**结论**
通过

---

### 118211020 《娜哈特的私兵》
**PyAST**
```
card 118211020 "娜哈特的私兵" (Follower, clan=皇家护卫, cost=2, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900012020
    last_words:
        summon 1 #900211030 [owner=Opponent]
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲召唤 1 个《铁甲骑士》到敌方战场上的能力。
**原文描述**
进化后 5/5：谢幕曲 召唤1个铁甲骑士到敌方的战场上。
**结论**
通过

---

### 118631010 《梭牌俏恶魔》
**PyAST**
```
card 118631010 "梭牌俏恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand Random(2)
        discard $selected
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 2
                lose_this_ability
    evolve:
        modes Random(pick=1):
            option 1:
                summon 1 #900012030
            option 2:
                summon 1 #900012040
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时从《机动二轮车》《魔导装甲车》之中随机召唤 1 个到战场上。
**原文描述**
进化后 4/4：进化时 由机动二轮车、魔导装甲车之中，随机召唤1个到战场上。
**结论**
通过

---

### 118431010 《万花凤凰》
**PyAST**
```
card 118431010 "万花凤凰" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=3):
    strike:
        restore 2 life to self:leader
    evolve:
        summon 1 #101432020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留攻击时回复自己主战者 2 点生命值的能力；进化时召唤 1 个《凤凰的庭园》到战场上。
**原文描述**
进化后 4/4：攻击时 回复自己的主战者2点生命值。
进化时 召唤1个凤凰的庭园到战场上。
**结论**
通过

---

### 118041020 《蕾米尔》
**PyAST**
```
card 118041020 "蕾米尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    turn_end turn=Self if $self is Evolved:
        if ctr:ep@self > ctr:ep@opp:
            gain_max_pp 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护关键词与能力伤害减为 0 的光环；进化后自己的回合结束时，若自己剩余 EP 多于敌方 EP，则使自己的 PP 最大值 +1。
**原文描述**
进化后 4/4：守护 
因能力所受到的伤害皆转变为0。
自己的回合结束时，如果自己剩余的EP多于敌方的EP，则会使自己的PP最大值+1。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 118111020 《森林巡检者》
**PyAST**
```
card 118111020 "森林巡检者" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=1):
    on_leave turn=Self on(self:board<Amulet> All):
        draw 1
```
**真实效果**
进化后身材为 5/3（标准 +2/+2）；保留自己回合中护符离场时抽 1 张牌的能力。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

### 118421020 《龙人工匠》
**PyAST**
```
card 118421020 "龙人工匠" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    on_buff max=1:
        if overflow:
            summon 1 #900444030
        else:
            summon 1 #900012030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时召唤《机动二轮车》（觉醒时改为《地狱火魔龙》）的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 118511030 《逐梦骷髅》
**PyAST**
```
card 118511030 "逐梦骷髅" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        summon 1 #900012030
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲召唤 1 个《机动二轮车》到战场上的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 118621010 《双骰恶魔》
**PyAST**
```
card 118621010 "双骰恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=2):
    keywords: [bane]
    on_buff max=1:
        if is Vengeance(self:leader):
            restore 6 life to self:leader
        else:
            restore rand(1,6) life to self:leader
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留必杀关键词与每回合 1 次被能力加攻/加血时随机回复主战者 1~6 点（复仇时改为 6 点）生命值的能力。
**原文描述**
进化后 3/4：与进化前能力相同。
**结论**
通过

---

### 118711020 《着魔的圣战士》
**PyAST**
```
card 118711020 "着魔的圣战士" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        draw count(self:board<Follower> All where has ward)
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 3/4：守护
**结论**
通过

---

### 118821020 《道班机狼》
**PyAST**
```
card 118821020 "道班机狼" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    on_buff max=1:
        counter pp by 1
    turn_end turn=Self:
        if ctr:pp >= 1:
            summon 1 #900012020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时回复 1 点 PP 的能力，以及自己回合结束时剩余 PP 为 1 以上则召唤 1 个《顺从的骏马》的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 118011020 《自由的冒险者》
**PyAST**
```
card 118011020 "自由的冒险者" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:TurnIndex >= 5:
            summon 1 #900012030
        else:
            summon 1 #900012020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 118731020 《赦罪圣骑士》
**PyAST**
```
card 118731020 "赦罪圣骑士" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=3):
    fanfare [enhance(5)]:
        restore 1 life to self:leader
        if ctr:pp_at_play >= 5:
            summon 1 #104723010
            draw 1
    evolve:
        draw 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；进化时抽取 1 张卡片。
**原文描述**
进化后 3/5：进化时 抽取1张卡片。
**结论**
通过

---

### 118341030 《无尽的魔像》
**PyAST**
```
card 118341030 "无尽的魔像" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_destroy]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            grant_keyword max_attacks_per_turn(2) to $self
            evolve $self
    strike if $self is Evolved:
        if prop:DeckCount >= 21:
            counter X on $self = prop:DeckCount - 20
            banish self:deck<Card> Random(ctr:X)
        if prop:DeckCount <= 20:
            add_to_hand 1 #900314070
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留不会被能力破坏关键词；进化后攻击时若自己牌堆为 21 张以上则随机使牌堆中的牌消失至 20 张，若牌堆为 20 张以下则增加 1 张《巨像创造》到手牌中。
**原文描述**
进化后 4/4：不会被能力破坏。
攻击时 如果自己的牌堆中牌的数量为21张或以上，则随机令自己牌堆中的卡牌消失，直至变为20张。如果自己的牌堆中的牌的数量为20张或以下，则会增加1张巨像创造到手牌中。
**结论**
通过

---

### 118221010 《亡命枪手》
**PyAST**
```
card 118221010 "亡命枪手" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    choice: #900012030
    choice: #900012040
    fanfare:
        if ctr:rally >= 5:
            select self:hand<Card> Choose(1) where (base_card_id==900012030 or base_card_id==900012040)
            move $selected to Board
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118641020 《无伤双翼·圮尤菈》
**PyAST**
```
card 118641020 "无伤双翼·圮尤菈" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, evolved_attack=3, evolved_life=4, rarity=4):
    fanfare:
        draw 1
        if ctr:deck_cards_added_to_hand_this_match >= 15:
            evolve $self
    on_evolve on($self):
        grant_keyword storm to $self
```
**真实效果**
进化后身材为 3/4（非标准，已标注 `evolved_attack=3, evolved_life=4`）；进化时获得疾驰关键词。
**原文描述**
进化后 3/4：疾驰
**结论**
通过

---

### 118441020 《烈霸工匠·蕾吉》
**PyAST**
```
card 118441020 "烈霸工匠·蕾吉" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=4):
    on_buff max=1:
        gain_max_pp 1
    fanfare:
        if overflow:
            grant_keyword storm to $self
    evolve:
        buff self:board<Follower> All +1/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时使自己 PP 最大值 +1 的能力；进化时给予自己全体随从 +1/+1 效果。
**原文描述**
进化后 4/4：当这个从者的攻击力或生命值因能力而获得+效果时，使自己的PP最大值+1。（每个自己的回合仅限发动1次）
进化时 给予自己的从者全体+1/+1效果。
**结论**
通过

---

### 118431020 《燎火的扳手铁匠》
**PyAST**
```
card 118431020 "燎火的扳手铁匠" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900012020 -> $c
            option 2:
                add_to_hand 1 #900012030 -> $c
            option 3:
                add_to_hand 1 #900012040 -> $c
        if overflow:
            reduce_cost $c by 3
        else:
            reduce_cost $c by 1
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时给予 1 个敌方随从 4 点伤害。
**原文描述**
进化后 4/5：进化时 给予1个敌方的从者4点伤害。
**结论**
通过

---

### 118331010 《魔导枪击手》
**PyAST**
```
card 118331010 "魔导枪击手" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where not has fanfare
        add_to_hand 1 #900012020
    evolve:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时给予敌方主战者或 1 个敌方随从 2 点伤害。
**原文描述**
进化后 4/5：进化时 给予敌方的主战者或1个敌方的从者2点伤害。
**结论**
通过

---

### 118111010 《伺察精灵》
**PyAST**
```
card 118111010 "伺察精灵" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            add_to_hand 2 #900111010
            buff $self +2/+2
            counter pp by 2
        else:
            add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118211010 《前线教官》
**PyAST**
```
card 118211010 "前线教官" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 10:
            buff self:board<Follower> All where has trait 士兵 +1/+1
        else:
            select self:board<Follower> Choose(1) where has trait 士兵
            buff $selected +1/+1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 118311030 《水晶魔剑士》
**PyAST**
```
card 118311030 "水晶魔剑士" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if prop:DeckCount <= 20:
            spellboost self:hand All by 5
        else:
            spellboost self:hand All by 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118411010 《美人鱼向导》
**PyAST**
```
card 118411010 "美人鱼向导" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if ctr:discard_this_turn > 0:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118511010 《怨恨传诵者》
**PyAST**
```
card 118511010 "怨恨传诵者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    on_enter on($self):
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118621020 《红帽怪》
**PyAST**
```
card 118621020 "红帽怪" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    on_keyword_modified turn=Self max=1 on($self):
        if keyword_gained("rush") or keyword_gained("ward"):
            buff $self +2/+2
    fanfare:
        add_to_hand 1 #900641120
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合 1 次获得突进或守护时自身 +2/+2 的能力。
**原文描述**
进化后 4/4：当这个从者拥有突进 或守护 效果时，获得+2/+2效果。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 118811010 《光束溜球少女》
**PyAST**
```
card 118811010 "光束溜球少女" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        select self:hand<Card> Choose(1) where (has trait 创造物 or base_card_id==900814010)
        reduce_cost $selected by 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 118021010 《荒原蜥蜴》
**PyAST**
```
card 118021010 "荒原蜥蜴" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900012020
    last_words:
        summon 1 #900012030
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留谢幕曲召唤 1 个《机动二轮车》到战场上的能力。
**原文描述**
进化后 5/5：谢幕曲 召唤1个机动二轮车到战场上。
**结论**
通过

---

### 118031020 《哥布林女王》
**PyAST**
```
card 118031020 "哥布林女王" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 2 #100011010
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==100011010
        transform $selected into #900541060
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时使 1 个自己的《哥布林》变身为《哥布林王》。
**原文描述**
进化后 5/5：进化时 令1个自己的哥布林变身为哥布林王
**结论**
通过

---

### 118811030 《异形》
**PyAST**
```
card 118811030 "异形" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    last_words:
        summon 1 #900012030
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留突进关键词与谢幕曲召唤 1 个《机动二轮车》到战场上的能力。
**原文描述**
进化后 6/5：与进化前能力相同。
**结论**
通过

---

### 118631020 《魔剑骑士·哈萨恩》
**PyAST**
```
card 118631020 "魔剑骑士·哈萨恩" (Follower, clan=吸血鬼, cost=4, atk=2, life=4, evolved_attack=2, evolved_life=8, rarity=3):
    keywords: [max_attacks_per_turn(2)]
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
    on_evolve on($self):
        grant_keyword bane to $self
        grant_keyword drain to $self
```
**真实效果**
进化后身材为 2/8（非标准，已标注 `evolved_attack=2, evolved_life=8`）；保留 1 回合可攻击 2 次，并在进化时获得必杀与吸血关键词。
**原文描述**
进化后 2/8：必杀 
吸血 
1回合中可进行2次攻击。
**结论**
通过

---

### 118121020 《害兽猎人》
**PyAST**
```
card 118121020 "害兽猎人" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=2):
    on_leave turn=Self on(self:board<Amulet> All):
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900012020
    evolve:
        counter pp by 2
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留自己回合中护符离场时对随机 1 个敌方随从造成 3 点伤害并对敌方主战者造成 1 点伤害的能力；进化时回复自己 2 点 PP。
**原文描述**
进化后 5/5：自己的回合中，每当自己的护符离场时，随机给予1个敌方的从者3点伤害，并给予敌方的主战者1点伤害。
进化时 回复自己的PP 2点。
**结论**
通过

---

### 118341020 《和平维系者·宾森特》
**PyAST**
```
card 118341020 "和平维系者·宾森特" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    on_buff:
        grant_keyword free_evolve to $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；缺少进化时赋予自己主战者「被能力加攻/加血时增加《宣判之词》到手牌」与「第 3/6/9/12/15/18 次使用同名法术时造成 3 点 AOE 伤害」的能力。
**原文描述**
进化后 6/6：进化时 这场对战中，给予自己的主战者「自己的回合中，当自己从者的攻击力或生命值因能力而获得+效果时，增加X张宣判之词卡片到手牌中。X为「因该能力而获得+效果的从者数」。1回合内的上限为3张」与「当自己使用法术卡时，包含与该卡片同名的法术卡在内，如果为这场对战中使用的第3、6、9、12、15、18次，则会给予敌方的主战者与敌方的从者全体3点伤害」效果。主战者无法重复叠加上述效果。
**结论**
错误（缺失衍生卡）：衍生卡「宣判之词」尚未在 pack.json 中收录，且「使用同名法术第3/6/9/12/15/18次」计数逻辑暂缺，进化时赋予主战者的双重能力未实现

---

### 118241020 《咒箱女王·娜哈特·娜哈特》
**PyAST**
```
card 118241020 "咒箱女王·娜哈特·娜哈特" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #118211020 [owner=Opponent]
            evolve $self
        add_to_hand 1 #900244030
    turn_end turn=Self if $self is Evolved:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；进化后自己的回合结束时，随机给予 1 个敌方随从 3 点伤害。
**原文描述**
进化后 6/5：自己的回合结束时，随机给予1个敌方的从者3点伤害。
**结论**
通过

---

### 118831010 《暗狱使者·贾丝珀》
**PyAST**
```
card 118831010 "暗狱使者·贾丝珀" (Follower, clan=复仇者, cost=4, atk=1, life=3, evolved_attack=2, evolved_life=4, rarity=3):
    fanfare:
        summon 1 #900811070
        if distinct(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            grant_keyword free_evolve to $self
    evolve:
        summon 1 #900811090
```
**真实效果**
进化后身材为 2/4（非标准，已标注 `evolved_attack=2, evolved_life=4`）；进化时召唤 1 个《攻击型巨像》到战场上。
**原文描述**
进化后 2/4：进化时 召唤1个攻击型巨像到战场上。
**结论**
通过

---

### 118531010 《大十字镐之骸》
**PyAST**
```
card 118531010 "大十字镐之骸" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    on_banish on(any:board<Card> All) max=1:
        spawn_copy 1 of $trigger to Board
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            summon 1 #900511020
    evolve:
        if count(self:board<Follower> other All) > 0 and count(opponent:board<Follower> All) > 0:
            select self:board<Follower> other Choose(1) -> $ally
            select opponent:board<Follower> Choose(1) -> $enemy
            destroy $ally
            destroy $enemy
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；保留每回合 1 次其他卡片消失时召唤同名卡片进入战场的能力；进化时若自己与敌方战场上均有可指定的随从，则破坏 1 个自己的其他随从与 1 个敌方随从。
**原文描述**
进化后 5/6：当自己的其他卡片消失时，使1张与之同名的卡片进入战场。（每个回合仅限发动1次）
进化时 破坏1个自己的其他从者与1个敌方的从者。（在自己的战场与敌方的战场上皆有可指定的卡片时才可发动）
**结论**
通过

---

### 118741010 《炽熔霜糖·圣里奈》
**PyAST**
```
card 118741010 "炽熔霜糖·圣里奈" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        if count(self:board<Amulet> All) >= 1:
            add_to_hand 1 #900711310
        if count(self:board<Amulet> All) >= 2:
            counter pp by 2
        if count(self:board<Amulet> All) >= 3:
            deal 3 damage to opponent:leader
        if count(self:board<Amulet> All) >= 4:
            advance_countdown self:board<Amulet> All by 4
    evolve:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；进化时回复自己的主战者 2 点生命值。
**原文描述**
进化后 5/6：进化时 回复自己的主战者2点生命值。
**结论**
通过

---

### 118331020 《欲望观察者·浮士德》
**PyAST**
```
card 118331020 "欲望观察者·浮士德" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    turn_end turn=Self:
        if count(self:board<Amulet> All where has trait 土之印) <= 1:
            summon 2 #900312010
        if count(self:board<Amulet> All where has trait 土之印) >= 2:
            pay earth_sigil(2):
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
    turn_end turn=Opponent:
        if count(self:board<Amulet> All where has trait 土之印) <= 1:
            summon 2 #900312010
        if count(self:board<Amulet> All where has trait 土之印) >= 2:
            pay earth_sigil(2):
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留双方回合结束时根据场上土之印数量召唤 2 个《大地之魔片》或发动土之秘术 2 造成 4 点全场敌方伤害的能力。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 118311020 《镜之女巫》
**PyAST**
```
card 118311020 "镜之女巫" (Follower, clan=巫师, cost=4, atk=3, life=7, rarity=1):
    keywords: [storm]
    fanfare:
        summon 1 #118311020 [owner=Opponent]
```
**真实效果**
进化后身材为 5/9（标准 +2/+2）；保留疾驰关键词。
**原文描述**
进化后 5/9：疾驰
**结论**
通过

---

### 118521020 《漆黑的恶灵》
**PyAST**
```
card 118521020 "漆黑的恶灵" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            buff $self +1/+1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰关键词。
**原文描述**
进化后 5/5：疾驰
**结论**
通过

---

### 118441030 《圣乔治》
**PyAST**
```
card 118441030 "圣乔治" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        grant_keyword cannot_reduce_pp to self:leader
        if overflow:
            select opponent:board<Follower> Choose(1)
            if ctr:max_pp >= 10:
                deal 4 damage to $selected
                deal 4 damage to opponent:leader
            else:
                deal 2 damage to $selected
                deal 2 damage to opponent:leader
    evolve:
        destroy opponent:board<Follower> All where prop:Life <= 3
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化时破坏全部生命值为 3 以下的敌方随从。
**原文描述**
进化后 6/6：进化时 破坏全部生命值为3以下的敌方从者。
**结论**
通过

---

### 118241030 《苍空总长·瓦佛利特》
**PyAST**
```
card 118241030 "苍空总长·瓦佛利特" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, evolved_attack=5, evolved_life=5, rarity=4):
    keywords: [free_evolve]
    evolve:
        if count(self:deck<Follower> All where (base_card_id != 118241030 and not has trait 士兵)) == 0:
            buff self:deck<Follower> All where has trait 士兵 +2/+2
```
**真实效果**
进化后身材为 5/5（非标准，已标注 `evolved_attack=5, evolved_life=5`）；保留免费进化关键词；进化时若自己牌堆中的随从卡（《苍空总长·瓦佛利特》除外）皆为士兵随从卡，则给予牌堆中全部士兵随从卡 +2/+2 效果。
**原文描述**
进化后 5/5：进化时 如果自己牌堆中的从者卡（苍空总长·瓦佛利特除外）皆为士兵从者卡，则会给予上述全部的士兵从者卡+2/+2效果。
**结论**
通过

---

### 118841030 《均衡之刃·希尔薇娅》
**PyAST**
```
card 118841030 "均衡之刃·希尔薇娅" (Follower, clan=复仇者, cost=4, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    keywords: [ward]
    fanfare:
        if prop:DeckCount % 2 == 0:
            evolve $self
            counter pp by 2
```
**真实效果**
进化后身材为 4/4（非标准，已标注 `evolved_attack=4, evolved_life=4`）；保留守护关键词。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 118241010 《幻影拍档·巴妮与巴隆》
**PyAST**
```
card 118241010 "幻影拍档·巴妮与巴隆" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, rarity=4):
    accelerate #118241010 (cost=1):
        on_play:
            add_to_hand 1 #900211210
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            destroy $opposing
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900211220
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留突进关键词、攻击随从时交战前破坏该随从的能力以及谢幕曲下回合开始时召唤《魔导四轮车·V》的能力。
**原文描述**
进化后 7/7：与进化前能力相同。
**结论**
通过

---

### 118231010 《改革者·莱恩哈尔特》
**PyAST**
```
card 118231010 "改革者·莱恩哈尔特" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, evolved_attack=5, evolved_life=5, rarity=3):
    on_damaged on($self) max=10 if prop:Life($trigger) > 0:
        buff $self +1/+1
        if $self is Evolved:
            counter X on $self = prop:MaxLife($self) - prop:Life($self)
        fully_restore $self
        if $self is Evolved:
            restore ctr:X life to self:leader
    fanfare:
        if ctr:evolve_count >= 3:
            evolve $self
```
**真实效果**
进化后身材为 5/5（非标准，已标注 `evolved_attack=5, evolved_life=5`）；保留每回合最多 10 次受伤未死时自身 +1/+1 并回满生命值的能力，且在已进化时额外回复自己主战者与自身回复量等量的生命值。
**原文描述**
进化后 5/5：如果这个从者受到伤害后仍未被破坏，则会获得+1/+1效果，并且使这个从者的生命值回复至上限。回复自己的主战者与「这个从者回复的值」等量的生命值。1回合内的上限为10次。
**结论**
通过

---

### 118141020 《套索的拓荒者·洛奇萨斯》
**PyAST**
```
card 118141020 "套索的拓荒者·洛奇萨斯" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=4):
    keywords: [ward]
    on_enter turn=Self on(self:board<Amulet> All):
        counter pp by 1
    on_leave turn=Self on(self:board<Amulet> All):
        if prop:BoardSpace(self:leader) > 0:
            modes RandomUnused(pick=1):
                option 1:
                    summon 1 #900012020
                option 2:
                    summon 1 #900012030
                option 3:
                    summon 1 #900012040
    turn_end turn=Self:
        counter mode_activated_mask on $self = 0
```
**真实效果**
进化后身材为 7/6（标准 +2/+2）；保留守护关键词、护符进场回 1 PP 与护符离场随机召唤未召唤过的载具护符的能力。
**原文描述**
进化后 7/6：与进化前能力相同。
**结论**
通过

---

### 118121010 《嬉笑的破坏者·卡嫚茵》
**PyAST**
```
card 118121010 "嬉笑的破坏者·卡嫚茵" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=2):
    accelerate #118121010 (cost=1):
        on_play:
            deal 3 damage to any:board<Follower> Random(1)
    on_enhance turn=Self on(self:leader):
        destroy any:board<Follower> Random(1)
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留自己发动激奏时随机破坏 1 个其他随从的能力。
**原文描述**
进化后 7/7：与进化前能力相同。
**结论**
通过

---

### 118221020 《甩石士兵》
**PyAST**
```
card 118221020 "甩石士兵" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=2):
    on_buff max=1:
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        if count(self:hand<Card> All where has trait 指挥官) >= 2:
            buff $self +1/+1
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时随机对 1 个敌方随从造成 3 点伤害的能力。
**原文描述**
进化后 6/7：当这个从者的攻击力或生命值因能力而获得+效果时，随机给予1个敌方的从者3点伤害。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 118321010 《魔法艺术家》
**PyAST**
```
card 118321010 "魔法艺术家" (Follower, clan=巫师, cost=5, atk=0, life=5, rarity=2):
    crystallize #118321010 (cost=1):
        countdown(3)
        turn_end turn=Self:
            buff self:board<Follower> Random(1) +1/+0
    keywords: [ward]
    fanfare:
        repeat 3 times:
            buff self:board<Follower> Random(1) +2/+0
```
**真实效果**
进化后身材为 2/7（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 2/7：守护
**结论**
通过

---

### 118721010 《渎职的神父》
**PyAST**
```
card 118721010 "渎职的神父" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    crystallize #118721010 (cost=1):
        countdown(2)
        last_words:
            banish opponent:board<Follower> Random(1)
    on_enter on(self:board<Amulet> All):
        banish opponent:board<Follower> Random(1)
    evolve:
        tutor self:deck<Card> Random(1) where ((has kind Follower and has crystallize) or (has kind Amulet and has state HasCountdown))
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留护符进入自己战场时随机使 1 个敌方随从消失的能力；进化时从牌堆中随机检索 1 张「有结晶效果的随从卡」或「有倒数效果的护符卡」到手牌中。
**原文描述**
进化后 6/6：每当护符进入自己的战场时，随机使1个敌方的从者消失。
进化时 随机将1张「有结晶 效果的从者卡」或「有倒数 效果的护符卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 118021020 《雷鸣吉他手》
**PyAST**
```
card 118021020 "雷鸣吉他手" (Follower, clan=中立, cost=5, atk=2, life=3, rarity=2):
    on_buff max=1:
        counter pp by 3
    fanfare:
        draw 2
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留每回合 1 次被能力加攻/加血时回复 3 点 PP 的能力。
**原文描述**
进化后 4/5：当这个从者的攻击力或生命值因能力而获得+效果时，回复自己的PP 3点。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 118141030 《天香剑士·卢梵》
**PyAST**
```
card 118141030 "天香剑士·卢梵" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=4):
    crystallize #118141030 (cost=1):
        countdown(3)
        fanfare:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            destroy $selected
        last_words:
            add_to_hand 1 #118141030
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(opponent:cemetery<Follower> history=DestroyedThisMatch All where prop:BaseCardId == 118141030) >= 4:
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 118741030 《歼灭的月兔妖》
**PyAST**
```
card 118741030 "歼灭的月兔妖" (Follower, clan=主教, cost=5, atk=5, life=3, rarity=4):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            counter X on $self = prop:Attack($self) - prop:Life($opposing)
            if count(opponent:board<Follower> other All) > 0:
                deal ctr:X damage to opponent:board<Follower> Random(1)
            else:
                deal ctr:X damage to opponent:leader
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            buff $self +3/+0
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为 7/5（标准 +2/+2）；保留突进关键词与攻击随从时的溢出伤害能力。
**原文描述**
进化后 7/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 118131010 《牧地巨人》
**PyAST**
```
card 118131010 "牧地巨人" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=3):
    accelerate #118131010 (cost=1):
        on_play:
            summon 1 #900012020
    fanfare:
        summon 1 #900012040
        summon 1 #900012030
        deal count(self:board<Amulet> All) damage to opponent:board<Follower> All
        deal count(self:board<Amulet> All) damage to opponent:leader
```
**真实效果**
进化后身材为 7/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 118521010 《金矿死灵法师》
**PyAST**
```
card 118521010 "金矿死灵法师" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=2):
    accelerate #118521010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            reanimate(3)
    turn_end turn=Self:
        deal 2 damage to opponent:board<Follower> All
        reanimate(3)
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留自己回合结束时对敌方全体随从造成 2 点伤害并发动亡者召还 3 的能力。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 118611030 《轮盘吸血鬼》
**PyAST**
```
card 118611030 "轮盘吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=5, life=7, rarity=1):
    crystallize #118611030 (cost=3):
        countdown(3)
        fanfare:
            summon 1 #900012040
        last_words:
            summon 1 #118611030
    keywords: [rush]
    last_words:
        summon 1 #900012040
```
**真实效果**
进化后身材为 7/9（标准 +2/+2）；保留突进关键词与谢幕曲召唤 1 个《魔导装甲车》到战场上的能力。
**原文描述**
进化后 7/9：与进化前能力相同。
**结论**
通过

---

### 118541030 《伊西丝》
**PyAST**
```
card 118541030 "伊西丝" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=4):
    accelerate #118541030 (cost=3):
        on_play:
            if ctr:ep@self > ctr:ep@opp:
                reanimate(5)
            else:
                reanimate(3)
    keywords: [ward]
    fanfare:
        debuff any:board<Follower> other All -1/-4
    evolve:
        buff self:board<Follower> other All +1/+4
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留守护关键词；进化时给予自己的其他随从全体 +1/+4 效果。
**原文描述**
进化后 6/6：守护
进化时 给予自己的其他从者全体+1/+4效果。
**结论**
通过

---

### 118641010 《享乐的经营者·波耳特欧》
**PyAST**
```
card 118641010 "享乐的经营者·波耳特欧" (Follower, clan=吸血鬼, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if distinct(self:deck<Card> All) == count(self:deck<Card> All):
            deal 5 damage to any:board<Follower> other All
            grant_ability to self:leader:
                turn_end turn=Self:
                    summon 1 #900012040
                    repeat 2 times:
                        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where base_card_id != 118641010
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 118741020 《双炮神罚·安维特》
**PyAST**
```
card 118741020 "双炮神罚·安维特" (Follower, clan=主教, cost=7, atk=5, life=6, rarity=4):
    crystallize #118741020 (cost=1):
        countdown(10)
        turn_end turn=Self:
            advance_countdown $self by count(self:board<Follower> All where has ward)
        last_words:
            summon 1 #118741020
    keywords: [ward]
    on_enter on($self):
        deal 4 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 7/8：守护
**结论**
通过

---

### 118541020 《三体幻怪》
**PyAST**
```
card 118541020 "三体幻怪" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    keywords: [rush, bane, ward]
    turn_end turn=Self:
        deal 3 damage to opponent:leader
    fanfare:
        pay shadow(15):
            summon 1 #118541020
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留突进、必杀、守护关键词，以及自己回合结束时对敌方主战者造成 3 点伤害和谢幕曲随机破坏 1 个敌方随从的能力。
**原文描述**
进化后 8/8：突进 
必杀 
守护 
自己的回合结束时，给予敌方的主战者3点伤害。
谢幕曲 随机破坏1个敌方的从者。
**结论**
通过

---

### 118841020 《混沌支配者·艾希连德凛克》
**PyAST**
```
card 118841020 "混沌支配者·艾希连德凛克" (Follower, clan=复仇者, cost=7, atk=7, life=7, rarity=4):
    keywords: [ward]
    turn_start zone=Deck turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 20:
            invoke_self
    on_enter on($self):
        summon 1 #900841170
    fanfare:
        add_to_hand 1 #900841180
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 9/9：守护
**结论**
通过

---

### 118321020 《巨像治安官》
**PyAST**
```
card 118321020 "巨像治安官" (Follower, clan=巫师, cost=7, atk=3, life=5, rarity=2):
    accelerate #118321020 (cost=1):
        on_play:
            summon 1 #900012020
    fanfare:
        summon 1 #900012040
        summon 1 #900311020
    turn_end turn=Self:
        summon 1 #900012040
        summon 1 #900311020
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留自己回合结束时召唤 1 个《魔导装甲车》与 1 个《泥尘巨像》到战场上的能力。
**原文描述**
进化后 5/7：自己的回合结束时，召唤1个魔导装甲车与1个泥尘巨像到战场上。
**结论**
通过

---

### 118421010 《苍炎龙人》
**PyAST**
```
card 118421010 "苍炎龙人" (Follower, clan=龙族, cost=7, atk=6, life=6, rarity=2):
    accelerate #118421010 (cost=4):
        on_play:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [ward]
    fanfare:
        repeat 2 times:
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 8/8：守护
**结论**
通过

---

### 118721020 《赛特》
**PyAST**
```
card 118721020 "赛特" (Follower, clan=主教, cost=7, atk=2, life=8, rarity=2):
    accelerate #118721020 (cost=1):
        on_play:
            restore 3 life to self:leader
    keywords: [bane, ward, untouchable]
    turn_end turn=Self:
        restore 3 life to self:leader
```
**真实效果**
进化后身材为 4/10（标准 +2/+2）；保留必杀、守护、无法被敌方能力指定关键词，以及自己回合结束时回复主战者 3 点生命值的能力。
**原文描述**
进化后 4/10：与进化前能力相同。
**结论**
通过

---

### 118411030 《南瓜龙》
**PyAST**
```
card 118411030 "南瓜龙" (Follower, clan=龙族, cost=8, atk=5, life=5, rarity=1):
    accelerate #118411030 (cost=3):
        on_play:
            restore 2 life to self:leader
            draw 2
    fanfare:
        restore 3 life to self:leader
        draw 3
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 118831020 《连结驾驶员》
**PyAST**
```
card 118831020 "连结驾驶员" (Follower, clan=复仇者, cost=8, atk=3, life=7, rarity=3):
    accelerate #118831020 (cost=3):
        on_play:
            summon 1 #900012030
            add_to_hand 1 #900811050
    keywords: [ward]
    fanfare:
        counter pp by 7
```
**真实效果**
进化后身材为 5/9（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 5/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 118611020 《激昂的狂战士》
**PyAST**
```
card 118611020 "激昂的狂战士" (Follower, clan=吸血鬼, cost=9, atk=6, life=6, rarity=1):
    accelerate #118611020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            if count(self:board<Amulet> All) > 0:
                draw 1
    keywords: [storm]
    fanfare:
        if count(self:board<Amulet> All) > 0:
            counter pp by 3
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留疾驰关键词。
**原文描述**
进化后 8/8：疾驰
**结论**
通过

---

### 118711030 《左轮枪猎鹰》
**PyAST**
```
card 118711030 "左轮枪猎鹰" (Follower, clan=主教, cost=9, atk=7, life=7, rarity=1):
    crystallize #118711030 (cost=3):
        countdown(2)
        fanfare:
            summon 1 #900012030
        last_words:
            summon 1 #900711060
    keywords: [rush]
    strike:
        summon 1 #900711060
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留突进关键词与攻击时召唤 1 只《壮丽大神隼》到战场上的能力。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 118531020 《死之哲学家》
**PyAST**
```
card 118531020 "死之哲学家" (Follower, clan=死灵术士, cost=9, atk=5, life=5, rarity=3):
    crystallize #118531020 (cost=1):
        countdown(3)
        on_enter on(self:board<Follower> All):
            grant_keyword free_evolve to $trigger
    keywords: [ward]
    fanfare:
        summon 1 #118531020
    turn_end turn=Self:
        summon 1 #118531020
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留守护关键词与自己回合结束时召唤 1 个《死之哲学家》到战场上的能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 118441010 《噬龙的禁忌》
**PyAST**
```
card 118441010 "噬龙的禁忌" (Follower, clan=龙族, cost=10, atk=8, life=8, rarity=4):
    fuse: any:board All where prop:BaseCost >= 7
    on_fuse:
        if ctr:fuse_count == 2:
            gain_max_pp 1
        if ctr:fuse_count == 3:
            draw 2
    fanfare:
        banish opponent:board<Card> Random(ctr:fuse_count + 1)
```
**真实效果**
进化后身材为 10/10（标准 +2/+2），无进化后能力。
**原文描述**
进化后 10/10：(无效果)
**结论**
通过

---

### 118041010 《虚无的堕天使·路西法》
**PyAST**
```
card 118041010 "虚无的堕天使·路西法" (Follower, clan=中立, cost=10, atk=6, life=6, rarity=4):
    keywords: [untouchable, not_be_attacked]
    on_draw on($self):
        if ctr:evolve_count >= 1:
            reveal $self
            reduce_cost $self by ctr:evolve_count
    on_evolve on(self:board<Follower> other All):
        reduce_cost $self by 1
    evolve:
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留无法被敌方能力指定与无法被攻击关键词；进化时给予敌方主战者与敌方全体随从 3 点伤害。
**原文描述**
进化后 8/8：无法被敌方的能力指定，并且无法对这个从者进行攻击。
进化时 给予敌方的主战者与敌方的从者全体3点伤害。
**结论**
通过

---

### 118641030 《屠杀的大恶魔》
**PyAST**
```
card 118641030 "屠杀的大恶魔" (Follower, clan=吸血鬼, cost=11, atk=11, life=11, rarity=4):
    accelerate #118641030 (cost=1):
        on_play:
            draw 1
            spawn 1 #118641030 to Deck
    keywords: [rush]
    on_deck_to_hand zone=Hand on($self):
        reduce_cost $self by (count(self:hand<Spell> history=PlayedThisMatch All where prop:BaseCardId == 118641030) * 2)
    clash:
        if prop:Life($opposing) > 0:
            fully_restore $opposing
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为 13/13（标准 +2/+2）；保留突进关键词与交战后敌方随从存活时回满其生命值并对敌方主战者造成 5 点伤害的能力。
**原文描述**
进化后 13/13：与进化前能力相同。
**结论**
通过
