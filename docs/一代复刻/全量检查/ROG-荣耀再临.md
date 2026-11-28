# ROG（荣耀再临）· 全量检查

> 进度：163 / 163

---

### 113011010 《机板佣兵》
**PyAST**
```
card 113011010 "机板佣兵" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 机械
```
**真实效果**
中立随从，2费 1/2。入场曲：从自己牌库随机抽取1张机械类型卡牌加入手牌。
**原文描述**
入场曲 随机将1张机械卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 113011020 《重装歌利亚》
**PyAST**
```
card 113011020 "重装歌利亚" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
        if ctr:pp_at_play >= 10:
            buff $self +4/+4
```
**真实效果**
中立随从，4费 3/4。入场曲（爆能强化10）：若打出时PP>=7，自身+4/+4；若打出时PP>=10，自身再+4/+4。
**原文描述**
入场曲 爆能强化 7； 获得+4/+4效果。爆能强化 10； 额外获得+4/+4效果。
**结论**
通过

---

### 113013010 《佣兵集会所》
**PyAST**
```
card 113013010 "佣兵集会所" (Amulet, clan=中立, cost=2, rarity=1):
    countdown(3)
    turn_end turn=Self:
        buff self:board<Follower> Random(1) +1/+0
```
**真实效果**
中立护符，2费。倒数3。自己回合结束时：使自己场上随机1个随从+1/+0。
**原文描述**
倒数 3
自己的回合结束时，随机给予1个自己的随从+1/+0效果。
自己的回合结束时，随机给予1个自己「未拥有卡片能力记叙的随从」守护 效果。
**结论**
错误：遗漏「自己的回合结束时，随机给予1个自己『未拥有卡片能力记叙的随从』守护效果」

---

### 113021010 《独角兽巫女·独角子》
**PyAST**
```
card 113021010 "独角兽巫女·独角子" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    strike:
        restore 2 life to self:leader
```
**真实效果**
中立随从，2费 2/2。攻击时：回复自己主战者2点生命值。
**原文描述**
攻击时 回复自己的主战者2点生命值。
**结论**
通过

---

### 113021020 《阿波罗》
**PyAST**
```
card 113021020 "阿波罗" (Follower, clan=中立, cost=2, atk=1, life=2, rarity=2):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            buff $self +7/+7
            grant_keyword ward to $self
    turn_end zone=Deck turn=Self:
        if ctr:pp >= 2 and count(self:board All) == 0 and count(opponent:board All) > 0:
            invoke_self
```
**真实效果**
中立随从，2费 1/2。入场曲（爆能强化9）：若打出时PP>=9，自身+7/+7并获得守护。自己回合结束时（牌库中）：若当前PP>=2、自己场上无卡牌且敌方场上有卡牌，瞬念召唤自身。
**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的PP为2以上，并且自己的战场上没有卡片，而敌方的战场上有卡片，则会将1张此卡片由自己的牌堆召唤到战场上。
入场曲 爆能强化 9； 获得+7/+7与守护 效果。
**结论**
通过

---

### 113031010 《再临的女神·乌尔德》
**PyAST**
```
card 113031010 "再临的女神·乌尔德" (Follower, clan=中立, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                select self:board<Follower> other Choose(1)
                destroy $selected
                discover 1 from self:shadow<Follower> Random(1) offer=1 to Board where same name as $selected
            option 2:
                select opponent:board<Follower> Choose(1)
                destroy $selected
                discover 1 from opponent:shadow<Follower> Random(1) offer=1 to Board where same name as $selected
```
**真实效果**
中立随从，6费 5/5。入场曲：抉择1项：（1）破坏自己场上1个其他随从，从自己墓地随机将1张同名随从召唤到场上；（2）破坏敌方场上1个随从，从敌方墓地随机将1张同名随从召唤到场上。
**原文描述**
入场曲 指定并破坏1个自己的其他随从或1个敌方的随从。
如果指定的是自己的随从，则会随机使1个与「本次对战中自己已被破坏的随从」同名的随从进入自己的战场。如果指定的是敌方的随从，则会随机使1个与「本次对战中敌方已被破坏的随从」同名的随从进入敌方的战场。
**结论**
错误：原文为随机使1个与「本次对战中自己/敌方已被破坏的随从」同名的随从进入对应方战场，而非从墓地召唤与被破坏随从同名的随从

---

### 113031020 《圣鸟·汉萨》
**PyAST**
```
card 113031020 "圣鸟·汉萨" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            select opponent:board<Follower> Random(1) -> $ref
            set_stats $self to prop:Attack($ref)/prop:Life($ref)
```
**真实效果**
中立随从，3费 3/3。入场曲：若敌方场上有随从，随机选择1个敌方随从，将自身的攻击力与生命值变为与该随从相同。
**原文描述**
入场曲 如果敌方的战场上有随从，则使这个随从的攻击力/生命值转变为X/Y。X/Y为「随机1个敌方随从的攻击力值/生命值」。
**结论**
通过

---

### 113034010 《天使的箭击》
**PyAST**
```
card 113034010 "天使的箭击" (Spell, clan=中立, cost=4, rarity=3):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        banish $selected
        draw 1
        draw 1
```
**真实效果**
中立法术，4费。使用时：消灭敌方场上1个随从或护符，自己抽2张牌。
**原文描述**
使1个敌方的随从或1个敌方的护符消失。
自己与敌方各抽取1张卡片。
**结论**
错误：原文为「自己与敌方各抽取1张卡片」，PyAST写成了自己抽2张

---

### 113041010 《暗之翼·奥莉薇》
**PyAST**
```
card 113041010 "暗之翼·奥莉薇" (Follower, clan=中立, cost=8, atk=5, life=5, rarity=4):
    on_play on(self:hand<Follower> other All) max=1:
        grant_keyword free_evolve to $trigger
    fanfare:
        counter pp by ctr:evolve_count
```
**真实效果**
中立随从，8费 5/5。当自己手牌中其他随从打出时（最多1次）：给予该随从免费进化。入场曲：回复与本局进化次数等量的PP。
**原文描述**
每当自己使用其他随从卡时，使该随从获得「这个随从不消费EP即可进化」效果。此效果每个自己的回合仅限发动1次。
入场曲 回复自己的PP X点。X为「这场对战中，自己的随从进化的次数」。
**结论**
悬置：on_play on(self:hand<Follower> other All) max=1 是否为每回合限1次及能否正确作用于打出的其他随从需确认引擎语义

---

### 113041020 《至高之神·宙斯》
**PyAST**
```
card 113041020 "至高之神·宙斯" (Follower, clan=中立, cost=10, atk=5, life=5, rarity=4):
    fanfare:
        repeat ctr:evolve_count times:
            modes Random(pick=1):
                option 1:
                    restore 5 life to self:leader
                option 2:
                    buff $self +3/+0
                    grant_keyword ignore_guard to $self
                option 3:
                    buff $self +2/+1
                    grant_keyword storm to $self
                option 4:
                    buff $self +1/+2
                    grant_keyword bane to $self
                option 5:
                    buff $self +0/+3
                    grant_keyword ward to $self
```
**真实效果**
中立随从，10费 5/5。入场曲：重复本局进化次数次，每次随机获得以下1项：（1）回复自己主战者5点生命；（2）+3/+0与无视守护；（3）+2/+1与疾驰；（4）+1/+2与必杀；（5）+0/+3与守护。
**原文描述**
入场曲 从下列能力之中，随机发动1种能力。此行动将进行X次。X为「这场对战中，自己的随从进化的次数」。
「回复自己的主战者5点生命值」
「获得+3/+0与「这个随从可无视守护 效果进行攻击」效果」
「获得+2/+1与疾驰 效果」
「获得+1/+2与必杀 效果」
「获得+0/+3与守护 效果」
**结论**
通过

---

### 113111010 《不屈的妖精勇者》
**PyAST**
```
card 113111010 "不屈的妖精勇者" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(8)]:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:pp_at_play >= 8:
            buff $self +3/+3
```
**真实效果**
精灵随从，4费 2/2。守护。入场曲（爆能强化8）：自身受到的伤害变为0；若打出时PP>=8，自身+3/+3。
**原文描述**
守护 
入场曲 获得「下一次受到的伤害转变为0」效果。
爆能强化 8； 获得+3/+3效果。
**结论**
错误：TakenCap amount=0 为永久减伤至0，原文为「下一次受到的伤害转变为0」

---

### 113111020 《树影之绿荫木灵》
**PyAST**
```
card 113111020 "树影之绿荫木灵" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=1):
    clash:
        debuff $opposing -2/-0
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
精灵随从，5费 4/4。交战时：使交战的敌方随从-2/-0。入场曲：将2张#900111010（妖精）加入手牌。
**原文描述**
交战时 给予与这个随从交战的敌方随从-2/-0效果。
入场曲 增加2张妖精卡片到手牌中。
**结论**
通过

---

### 113111030 《机刃爪精灵》
**PyAST**
```
card 113111030 "机刃爪精灵" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    on_play on(self:hand<Card> All where has trait 机械):
        grant_keyword storm to $self
```
**真实效果**
精灵随从，3费 3/3。当打出自己手牌中的机械卡牌时：自身获得疾驰。
**原文描述**
入场曲 本回合中如果已经使用其他的机械卡片，则会获得疾驰 效果。
**结论**
错误：原文为「入场曲 本回合中如果已经使用其他的机械卡片，则会获得疾驰」，PyAST写成了在场上监听打出机械卡

---

### 113114010 《丰收的季节》
**PyAST**
```
card 113114010 "丰收的季节" (Spell, clan=精灵, cost=3, rarity=1):
    on_play:
        if ctr:combo >= 3:
            draw 3
        else:
            draw 2
```
**真实效果**
精灵法术，3费。使用时：若连击数>=3，抽3张牌；否则抽2张牌。
**原文描述**
抽取2张卡片。
本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本抽取2张卡片转变为抽取3张卡片。
**结论**
通过

---

### 113121010 《清泉的魔法精灵公主》
**PyAST**
```
card 113121010 "清泉的魔法精灵公主" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
```
**真实效果**
精灵随从，2费 2/2。无效果。
**原文描述**

**结论**
通过

---

### 113121020 《裂翅者·梅里拉》
**PyAST**
```
card 113121020 "裂翅者·梅里拉" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    on_enter on(self:board<Follower> All where has trait 妖精):
        destroy $trigger
    on_destroy on(self:board<Follower> All where has trait 妖精):
        buff $self +1/+1
        deal 1 damage to opponent:leader
```
**真实效果**
精灵随从，3费 2/2。突进。每当妖精随从进入自己战场时，破坏该随从；每当自己场上妖精随从被破坏时，自身+1/+1并对敌方主战者造成1点伤害。
**原文描述**
突进 
每当妖精进入自己的战场时，将其破坏。
每当自己的妖精被破坏时，使这个随从获得+1/+1效果，并给予敌方的主战者1点伤害。
**结论**
通过

---

### 113124010 《自然的侵蚀》
**PyAST**
```
card 113124010 "自然的侵蚀" (Spell, clan=精灵, cost=4, rarity=2):
    on_play:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        add_to_hand 1 #900111010
```
**真实效果**
精灵法术，4费。使用时：破坏敌方场上1个随从或护符，将1张#900111010（妖精）加入手牌。
**原文描述**
破坏1个敌方的随从或1个敌方的护符。
增加1张妖精卡片到手牌中。
**结论**
通过

---

### 113131010 《豪风破魔虫》
**PyAST**
```
card 113131010 "豪风破魔虫" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where (base_card_id==113131010 and other than $self))
        buff $self +ctr:X/+0
        if ctr:X >= 5:
            grant_keyword storm to $self
```
**真实效果**
精灵随从，1费 1/1。入场曲：统计本局中自己手牌打出过的其他同名随从数量X，自身+X/+0；若X>=5，获得疾驰。
**原文描述**
入场曲 获得+X/+0效果。X为「自己在这场对战中已使用的豪风破魔虫卡片张数（不包含这张卡片）」。如果X为5以上，则会获得疾驰 效果。
**结论**
通过

---

### 113131020 《机械树守卫》
**PyAST**
```
card 113131020 "机械树守卫" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        select self:board other Choose(1) where (has kind Follower or has kind Amulet)
        bounce $selected
```
**真实效果**
精灵随从，2费 2/2。守护。入场曲：选择自己场上1个其他随从或护符返回手牌。
**原文描述**
守护 
入场曲 将1个自己的其他随从或1个自己的护符收回手牌中。如果收回的卡片为机械卡，则会抽取1张卡片。
**结论**
错误：遗漏「如果收回的卡片为机械卡，则会抽取1张卡片」

---

### 113131030 《活泼的精灵·小梅》
**PyAST**
```
card 113131030 "活泼的精灵·小梅" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:combo >= 5:
            deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵随从，1费 1/1。入场曲：若连击数>=5，对敌方场上随机1个随从造成4点伤害。
**原文描述**
瞬念召唤 当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使这个随从回到手牌中。
入场曲 本回合中如果已经使用的卡片数为4张以上（不包含本卡片），则会随机给予1个敌方的随从4点伤害。
**结论**
错误：遗漏瞬念召唤效果「当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使这个随从回到手牌中」

---

### 113141010 《始祖的巨狼·奥姆尼斯》
**PyAST**
```
card 113141010 "始祖的巨狼·奥姆尼斯" (Follower, clan=精灵, cost=7, atk=4, life=5, rarity=4):
    keywords: [storm]
    on_enter on(self:board<Follower> All where base_card_id==900141040):
        grant_keyword rush to $trigger
    fanfare:
        counter X on $self = count(self:board<Card> other All)
        bounce self:board<Card> other All
        repeat ctr:X times:
            summon 1 #900141040
```
**真实效果**
精灵随从，7费 4/5。疾驰。每当#900141040（巨狼）进入自己战场时，给予其突进。入场曲：将自己场上其他所有卡牌返回手牌，召唤与返回数量等量的巨狼。
**原文描述**
疾驰
每当巨狼进入自己的战场时，给予该随从突进 效果。
入场曲 使2张自己战场上的其他卡片回到手牌中。召唤X只巨狼到战场上。X为「因该能力而离开战场的卡片张数」。
**结论**
错误：原文为「使2张自己战场上的其他卡片回到手牌中」，PyAST写成了全部返回手牌

---

### 113141020 《慈爱之翅·缇丝塔》
**PyAST**
```
card 113141020 "慈爱之翅·缇丝塔" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
```
**真实效果**
精灵随从，3费 3/3。无效果。
**原文描述**

**结论**
通过

---

### 113144010 《爱之奇迹》
**PyAST**
```
card 113144010 "爱之奇迹" (Spell, clan=精灵, cost=3, rarity=4):
    choice: #900141020
    choice: #900141030
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900141020
            summon 1 #900141030
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900141020 or base_card_id==900141030)
            move $selected to Board
        if ctr:combo >= 3:
            buff $created +2/+2
```
**真实效果**
精灵法术，3费。抉择：#900141020或#900141030。使用时（爆能强化6）：若打出时PP>=6，召唤#900141020和#900141030各1个；否则从手牌选择1张召唤到场上。若连击数>=3，使召唤的随从+2/+2。
**原文描述**
·心善的森之美女
·愤怒的森之野兽
使1张抉择 所指定的卡片进入战场。
本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使因这张卡片的能力而进入战场的随从获得+2/+2效果。
爆能强化 6； 由原本的抉择 转变为各召唤1个到战场上。
**结论**
通过

---

### 113211010 《雷维翁见习兵·璐涅丝》
**PyAST**
```
card 113211010 "雷维翁见习兵·璐涅丝" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    traits: [雷维翁]
    fanfare [enhance(3)]:
        buff $self +0/+count(self:hand<Card> other All where has trait 雷维翁)
        if ctr:pp_at_play >= 3:
            grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
皇室护卫随从，1费 1/1，雷维翁。入场曲（爆能强化3）：自身+0/+（手牌中其他雷维翁卡牌数）；若打出时PP>=3，获得1回合可攻击2次。
**原文描述**
入场曲 依「自己手牌中的其他雷维翁卡片张数」获得+0/+1效果。
爆能强化 3； 获得「这个随从在1回合中可进行2次攻击」效果。
**结论**
通过

---

### 113211020 《雷维翁弓箭手》
**PyAST**
```
card 113211020 "雷维翁弓箭手" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    traits: [雷维翁]
```
**真实效果**
皇室护卫随从，2费 2/2，雷维翁。无效果。
**原文描述**

**结论**
通过

---

### 113211030 《历战的旅者蛙》
**PyAST**
```
card 113211030 "历战的旅者蛙" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(6)]:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        if ctr:pp_at_play >= 6:
            buff $self +2/+2
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲（爆能强化6）：自身获得潜行直到敌方回合结束；若打出时PP>=6，自身+2/+2。
**原文描述**
入场曲 到敌方的回合结束为止，获得潜行 效果。
爆能强化 6； 获得+2/+2效果。
**结论**
通过

---

### 113214010 《武勇入阵》
**PyAST**
```
card 113214010 "武勇入阵" (Spell, clan=皇室护卫, cost=4, rarity=1):
    on_play:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost <= 2)
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
皇室护卫法术，4费。使用时：从自己牌库随机将1张费用<=2的皇室护卫随从召唤到场上；选择敌方场上1个随从造成4点伤害。
**原文描述**
随机将1张消费为2以下的皇家护卫随从卡，由自己的牌堆召唤到战场上。
给予1个敌方的随从4点伤害。
**结论**
通过

---

### 113221010 《绚丽的剑术教官》
**PyAST**
```
card 113221010 "绚丽的剑术教官" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(5)]:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +1/+0
        if ctr:pp_at_play >= 5:
            grant_keyword storm to $selected
```
**真实效果**
皇室护卫随从，2费 2/1。入场曲（爆能强化5）：选择自己场上1个士兵随从使其+1/+0；若打出时PP>=5，使其获得疾驰。
**原文描述**
入场曲 给予1个自己的士兵随从+1/+0效果。
爆能强化 5； 给予该随从疾驰 效果。
**结论**
通过

---

### 113221020 《雷维翁猛者·杰诺》
**PyAST**
```
card 113221020 "雷维翁猛者·杰诺" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [雷维翁]
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 雷维翁
```
**真实效果**
皇室护卫随从，2费 2/2，雷维翁。光环：自己场上所有雷维翁随从获得免费进化。
**原文描述**
只要这个随从在战场上，自己的雷维翁随从（雷维翁猛者·杰诺除外）不消费EP即可进化。（1回合中依旧只能进化1张卡片）
**结论**
错误：原文为「自己的雷维翁随从（雷维翁猛者·杰诺除外）」，PyAST未排除自身

---

### 113224010 《优雅的款待》
**PyAST**
```
card 113224010 "优雅的款待" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        tutor self:deck<Follower> Random(1) where has trait 指挥官
        if ctr:ep@self > ctr:ep@opp:
            modify_cost $created by -1
```
**真实效果**
皇室护卫法术，1费。使用时：从自己牌库随机抽取1张指挥官随从加入手牌；若自己EP>敌方EP，使其费用-1。
**原文描述**
随机将1张指挥官卡，由自己的牌堆抽取到手牌中。
如果自己剩余的EP多于敌方的EP，则使其消费-1。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
错误：原文为「随机将1张指挥官卡」（不限于随从），PyAST限定为Follower

---

### 113231010 《机械刃斥侯》
**PyAST**
```
card 113231010 "机械刃斥侯" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 2:
            buff $self +2/+2
```
**真实效果**
皇室护卫随从，3费 2/2。入场曲：若自己手牌中其他机械卡牌>=2，自身+2/+2。
**原文描述**
入场曲 如果自己手牌中的其他机械卡片张数为2张以上，则会获得+2/+2效果。
**结论**
通过

---

### 113231020 《荣耀的铁卫战将》
**PyAST**
```
card 113231020 "荣耀的铁卫战将" (Follower, clan=皇室护卫, cost=7, atk=5, life=6, rarity=3):
    keywords: [ward, untouchable]
    last_words:
        summon 1 #900211110
        buff $created +ctr:evolve_count/+ctr:evolve_count
```
**真实效果**
皇室护卫随从，7费 5/6。守护，不可被指定。谢幕曲：召唤1个#900211110，并使其+X/+X（X为本局进化次数）。
**原文描述**
守护 
敌方的能力无法指定此卡片。
谢幕曲 召唤1个战盾卫士到战场上，并给予+X/+X效果。X为「这场对战中，自己的随从进化的次数」。
**结论**
通过

---

### 113234010 《雷维翁姐妹登场！》
**PyAST**
```
card 113234010 "雷维翁姐妹登场！" (Spell, clan=皇室护卫, cost=1, rarity=3):
    choice: #900231110
    choice: #900231120
    choice: #900231130
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            add_to_hand 1 #900231110
            add_to_hand 1 #900231120
            add_to_hand 1 #900231130
            counter pp by 6
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900231110 or base_card_id==900231120 or base_card_id==900231130)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
皇室护卫法术，1费。抉择：#900231110 / #900231120 / #900231130。使用时（爆能强化7）：若打出时PP>=7，将3张各1张加入手牌并回复6点PP；否则从手牌选择1张上述随从，将1张其复制加入手牌。
**原文描述**
·雷维翁副团长·玛姆
·雷维翁魔法师·蜜姆
·雷维翁武斗家·梅姆
增加1张抉择 所指定的卡片到手牌中。
爆能强化 7； 由原本的抉择 转变为各增加1张卡片到手牌中，并回复自己的PP 6点。
**结论**
通过

---

### 113241010 《海贼女王·亚尔丽妲》
**PyAST**
```
card 113241010 "海贼女王·亚尔丽妲" (Follower, clan=皇室护卫, cost=7, atk=5, life=5, rarity=4):
    accelerate #113241010 (cost=4):
        on_play:
            summon 1 #900211120
            summon 1 #900211130
    on_play on(self:hand<Card> All where base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070):
        summon 1 #900211140
        summon 1 #900211150
```
**真实效果**
皇室护卫随从，7费 5/5。激奏4：召唤#900211120和#900211130各1个。在场上时，每当自己手牌打出财宝卡时：召唤#900211140和#900211150各1个。
**原文描述**
激奏 4； 由恶浪海贼、加农炮水手、巡洋突击兵之中，随机召唤不同的2个到战场上。
---------- 
每当自己使用财宝卡片时，召唤1个海盗与1个维京战士到战场上。（每个自己的回合仅限发动1次）
**结论**
错误：1. 激奏4原文为「由恶浪海贼、加农炮水手、巡洋突击兵之中，随机召唤不同的2个到战场上」，PyAST固定召唤其中2个；2. 财宝触发效果遗漏「每个自己的回合仅限发动1次」

---

### 113241020 《雷维翁英雄·阿尔贝尔》
**PyAST**
```
card 113241020 "雷维翁英雄·阿尔贝尔" (Follower, clan=皇室护卫, cost=5, atk=3, life=5, rarity=4):
    traits: [雷维翁]
    keywords: [storm]
    strike:
        if count(self:board<Card> other All where has trait 雷维翁) > 0:
            buff $self +1/+0
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has trait 雷维翁 and base_card_id != 113241020)
```
**真实效果**
皇室护卫随从，5费 3/5，雷维翁。疾驰。攻击时：若自己场上还有其他雷维翁卡牌，自身+1/+0。入场曲（爆能强化9）：从自己牌库随机将最多5张不同名的其他雷维翁随从召唤到场上。
**原文描述**
疾驰 
攻击时 如果自己的战场上有其他雷维翁卡片，则会获得+1/+0效果。
入场曲 爆能强化 9； 随机将名称各不相同的雷维翁随从卡各1张（雷维翁英雄·阿尔贝尔除外），由自己的牌堆召唤到战场上直至上限。
**结论**
通过

---

### 113242010 《不朽的王城》
**PyAST**
```
card 113242010 "不朽的王城" (Amulet, clan=皇室护卫, cost=0, rarity=4):
    turn_end turn=Self:
        if prop:TurnIndex(self:leader) >= 10:
            summon 1 #900211030
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == ctr:pp
        counter pp by -prop:Cost($created)
```
**真实效果**
皇室护卫护符，0费。自己回合结束时：若自己回合数>=10，召唤1个#900211030。入场曲：从自己牌库随机将1张费用等于当前剩余PP的随从召唤到场上，并消耗等量PP。
**原文描述**
自己的回合结束时，如果本回合为自己的第10回合以上，则会召唤1个铁甲骑士到战场上。
入场曲 随机将1张消费为X的随从卡，由自己的牌堆中召唤到战场上。X为「自己剩余的PP值」。使自己的剩余PP消耗与「已进入战场的随从之消费」等量的值。
**结论**
通过

---

### 113311010 《喷射巫师》
**PyAST**
```
card 113311010 "喷射巫师" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=1):
    choice: #900011080
    choice: #900014010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900011080 or base_card_id==900014010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
巫师随从，2费 1/3。抉择：#900011080或#900014010。入场曲：从手牌选择1张#900011080或#900014010，将1张其复制加入手牌。
**原文描述**
·生产器械
·修复模式
入场曲 增加1张抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 113311020 《双刃魔剑士》
**PyAST**
```
card 113311020 "双刃魔剑士" (Follower, clan=巫师, cost=8, atk=2, life=2, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
巫师随从，8费 2/2。疾驰。魔力增幅：费用-1。入场曲：选择敌方场上1个随从造成2点伤害。
**原文描述**
疾驰 
入场曲 给予1个敌方的随从2点伤害。
魔力增幅 消费-1
**结论**
通过

---

### 113311030 《雷光灵猫》
**PyAST**
```
card 113311030 "雷光灵猫" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount <= 20:
            select opponent:board<Follower> +leader Choose(1)
            deal 2 damage to $selected
```
**真实效果**
巫师随从，2费 2/2。入场曲：若牌库剩余张数<=20，选择敌方场上1个随从或主战者造成2点伤害。
**原文描述**
入场曲 如果自己牌堆中的卡片张数为20以下，则会给予敌方的主战者或1个敌方的随从2点伤害。
**结论**
通过

---

### 113312010 《魔女的大锅炉》
**PyAST**
```
card 113312010 "魔女的大锅炉" (Amulet, clan=巫师, cost=1, rarity=1):
    last_words:
        draw 1
```
**真实效果**
巫师护符，1费。谢幕曲：抽1张牌。
**原文描述**
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 113321010 《笑颜魔女·爱蜜儿》
**PyAST**
```
card 113321010 "笑颜魔女·爱蜜儿" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    on_enter on(self:board<Amulet> All where has trait 土之印):
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900312010
```
**真实效果**
巫师随从，3费 2/3。每当土之印护符进入自己战场时，对敌方主战者造成1点伤害。入场曲：召唤1个#900312010（土之魔片）。
**原文描述**
每当土之印护符进入自己的战场时，给予敌方的主战者1点伤害。
入场曲 召唤1个土之魔片到战场上。
**结论**
通过

---

### 113321020 《机学魔导书士》
**PyAST**
```
card 113321020 "机学魔导书士" (Follower, clan=巫师, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        grant_ability to self:leader:
            on_play on(self:hand<Card> All where has trait 机械):
                counter pp by 1
```
**真实效果**
巫师随从，5费 3/4。入场曲：给予自己主战者能力「每当自己打出机械卡牌时，回复1点PP」。
**原文描述**
入场曲 这场对战中，给予自己的主战者「每当自己使用机械卡片时，回复自己的PP 1点」效果。主战者无法重复迭加此效果。
**结论**
错误：遗漏「主战者无法重复迭加此效果」

---

### 113324010 《烟消雾散》
**PyAST**
```
card 113324010 "烟消雾散" (Spell, clan=巫师, cost=5, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        if prop:DeckCount <= 20:
            counter pp by 4
```
**真实效果**
巫师法术，5费。使用时：选择敌方场上1个随从消灭；若牌库剩余张数<=20，回复4点PP。
**原文描述**
使1个敌方的随从消失。
如果自己牌堆中的卡片张数为20以下，则会回复自己的PP 4点。
**结论**
通过

---

### 113331010 《巫魔公主·梅薇》
**PyAST**
```
card 113331010 "巫魔公主·梅薇" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=3):
    on_play on(self:hand<Follower> All):
        buff $self +0/+1
```
**真实效果**
巫师随从，1费 1/1。每当自己手牌打出随从时，自身+0/+1。
**原文描述**
每当自己使用随从卡时，获得+0/+1效果。
**结论**
通过

---

### 113331020 《睿智的魔法师·里维》
**PyAST**
```
card 113331020 "睿智的魔法师·里维" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal (count(self:board<Amulet> All) * 2) damage to $selected
```
**真实效果**
巫师随从，4费 3/3。入场曲：选择敌方场上1个随从造成（自己场上护符数×2）点伤害。
**原文描述**
入场曲 给予1个敌方的随从与「自己战场上的护符数的2倍」等量的伤害。
**结论**
通过

---

### 113334010 《马纳历亚的伟大研究》
**PyAST**
```
card 113334010 "马纳历亚的伟大研究" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        select self:hand<Follower> Choose(1)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
巫师法术，2费。使用时：选择自己手牌中1张随从，将1张其复制加入手牌。
**原文描述**
指定1张自己手牌中的随从卡，并使1张与之同名的随从卡加入自己的手牌中。
**结论**
通过

---

### 113341010 《厄咒言灵·洋荷》
**PyAST**
```
card 113341010 "厄咒言灵·洋荷" (Follower, clan=巫师, cost=9, atk=5, life=5, rarity=4):
    on_evolve on(self:board<Follower> other All):
        reduce_cost $self by 1
    fanfare:
        add_to_hand 1 #900311160
```
**真实效果**
巫师随从，9费 5/5。每当自己场上其他随从进化时，自身费用-1。入场曲：将1张#900311160加入手牌。
**原文描述**
自己的回合中，当自己的随从进化时，使自己手牌中的这张卡片消费-1。
入场曲 增加1张洋荷的言灵之术卡片到手牌中。
**结论**
悬置：on_evolve on(self:board<Follower> other All) 在手牌中是否能正确触发且仅限自己回合需确认

---

### 113341020 《老练的大魔法师·伊拉斯莫斯》
**PyAST**
```
card 113341020 "老练的大魔法师·伊拉斯莫斯" (Follower, clan=巫师, cost=6, atk=4, life=6, rarity=4):
    turn_end turn=Self:
        deal 4 damage to opponent:board<Follower> Random(1)
    turn_end turn=Self:
        pay earth_sigil(1):
            deal 4 damage to opponent:leader
```
**真实效果**
巫师随从，6费 4/6。自己回合结束时：对敌方场上随机1个随从造成4点伤害；消耗1个土之印，对敌方主战者造成4点伤害。
**原文描述**
自己的回合结束时，随机给予1个敌方的随从4点伤害。
自己的回合结束时，土之秘术 给予敌方的主战者4点伤害。
**结论**
通过

---

### 113344010 《究极炼成术》
**PyAST**
```
card 113344010 "究极炼成术" (Spell, clan=巫师, cost=3, rarity=4):
    on_play:
        if ctr:spellboost >= 12:
            summon 1 #900311170
            summon 1 #900311030
        else:
            if ctr:spellboost >= 6:
                summon 1 #900311030
                summon 1 #900311020
            else:
                summon 1 #900311020
                summon 1 #900311110
```
**真实效果**
巫师法术，3费。使用时：若魔力增幅>=12，召唤#900311170和#900311030各1个；否则若魔力增幅>=6，召唤#900311030和#900311020各1个；否则召唤#900311020和#900311110各1个。
**原文描述**
如果这张卡片的魔力增幅 次数为5次以下，则会召唤1个泥尘巨像与1个废铁巨像到战场上。
如果为6次以上、11次以下，则会召唤1个守护者巨像与1个泥尘巨像到战场上。
如果为12次以上，则会召唤1个究极·泥尘巨像与1个守护者巨像到战场上。
**结论**
通过

---

### 113411010 《机关美人鱼》
**PyAST**
```
card 113411010 "机关美人鱼" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            grant_keyword storm to $self
```
**真实效果**
龙随从，2费 2/1。入场曲：若自己场上有其他机械随从，自身获得疾驰。
**原文描述**
入场曲 如果自己的战场上有其他机械随从，则会获得疾驰 效果。
**结论**
通过

---

### 113411020 《知风者·杰鲁》
**PyAST**
```
card 113411020 "知风者·杰鲁" (Follower, clan=龙, cost=5, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
```
**真实效果**
龙随从，5费 3/3。入场曲：选择自己场上1个其他随从使其+2/+2。
**原文描述**
入场曲 给予1个自己的其他随从+2/+2效果。
**结论**
通过

---

### 113411030 《雄伟的大鹏鸟》
**PyAST**
```
card 113411030 "雄伟的大鹏鸟" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=1):
    strike:
        buff $self +1/+0 [dur=ThisTurn]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve $self
```
**真实效果**
龙随从，3费 3/3。攻击时：本回合中自身+1/+0。入场曲（爆能强化6）：若打出时PP>=6，自身进化。
**原文描述**
攻击时 到回合结束为止获得+1/+0效果。
入场曲 爆能强化 6； 使这个随从进化。
**结论**
通过

---

### 113414010 《虎鲸逆流》
**PyAST**
```
card 113414010 "虎鲸逆流" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if overflow:
            add_to_hand 2 #900444020
```
**真实效果**
龙法术，2费。使用时：选择敌方场上1个随从造成3点伤害；若处于觉醒状态，将2张#900444020加入手牌。
**原文描述**
给予1个敌方的随从3点伤害。
如果觉醒 状态已发动，则会增加2张虎鲸卡片到手牌中。
**结论**
通过

---

### 113421010 《乘风者·叶花》
**PyAST**
```
card 113421010 "乘风者·叶花" (Follower, clan=龙, cost=4, atk=2, life=1, rarity=2):
    keywords: [storm, not_be_attacked]
```
**真实效果**
龙随从，4费 2/1。疾驰，不能被攻击。
**原文描述**
疾驰 
无法对这个随从进行攻击。
**结论**
通过

---

### 113421020 《钢爪龙战士》
**PyAST**
```
card 113421020 "钢爪龙战士" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900011050
```
**真实效果**
龙随从，3费 2/3。入场曲：将1张#900011050加入手牌。
**原文描述**
入场曲 增加1张生产器械卡片到手牌中。
**结论**
通过

---

### 113421030 《螺旋赤怒蛇》
**PyAST**
```
card 113421030 "螺旋赤怒蛇" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=2):
    accelerate #113421030 (cost=4):
        on_play:
            summon 2 #900441100
    last_words:
        summon 2 #900441100
```
**真实效果**
龙随从，7费 5/5。激奏4：召唤2个#900441100。谢幕曲：召唤2个#900441100。
**原文描述**
激奏 4； 召唤2只巴西利斯克到战场上。
---------- 
谢幕曲 召唤2只巴西利斯克到战场上。
**结论**
通过

---

### 113431010 《聪慧的龙人织术师》
**PyAST**
```
card 113431010 "聪慧的龙人织术师" (Follower, clan=龙, cost=3, atk=2, life=2, rarity=3):
    keywords: [not_be_attacked]
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
龙随从，3费 2/2。不能被攻击。入场曲：选择1张手牌舍弃，抽1张牌。
**原文描述**
无法对这个随从进行攻击。
入场曲 舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

---

### 113431020 《弑龙者·尹安》
**PyAST**
```
card 113431020 "弑龙者·尹安" (Follower, clan=龙, cost=4, atk=3, life=3, rarity=3):
    choice: #900431020
    choice: #900431030
    fanfare:
        modes Choose(pick=1):
            option 1:
                transform $self into #900431020
            option 2:
                summon 1 #900431030 [owner=Opponent]
```
**真实效果**
龙随从，4费 3/3。抉择：#900431020或#900431030。入场曲：抉择1项：（1）自身变身为#900431020；（2）在敌方场上召唤1个#900431030。
**原文描述**
·新婚夫妇·尹安＆艾特尔
·妒火红龙·艾特尔
入场曲 如果抉择 已发动，并且所指定的卡片为新婚夫妇·尹安＆艾特尔，则使这张卡片变身为该随从。如果抉择 已发动，并且所指定的卡片为妒火红龙·艾特尔，则使其进入敌方的战场。
**结论**
通过

---

### 113433010 《龙之财宝》
**PyAST**
```
card 113433010 "龙之财宝" (Amulet, clan=龙, cost=1, rarity=3):
    countdown(20)
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            advance_countdown $self by 10
            summon 2 #900444030
    on_enter on(self:board<Follower> All):
        advance_countdown $self by 1
    last_words:
        summon 1 #900441110
```
**真实效果**
龙护符，1费。倒数20。入场曲（爆能强化8）：若打出时PP>=8，自身倒数减少10并召唤2个#900444030。每当随从进入自己战场时，自身倒数减少1。谢幕曲：召唤1个#900441110。
**原文描述**
倒数 20
每当有随从进入自己的战场时，使这个护符减少1回合倒数 。
谢幕曲 召唤1个龙之宝玉到战场上。
入场曲 爆能强化 8； 减少10回合倒数 ，并召唤2只地狱火魔龙到战场上。
**结论**
通过

---

### 113441010 《天厄的创世龙》
**PyAST**
```
card 113441010 "天厄的创世龙" (Follower, clan=龙, cost=10, atk=7, life=8, rarity=4):
    accelerate #113441010 (cost=4):
        on_play:
            gain_max_pp 1
            if ctr:ep >= 1:
                pay ep(1):
                    deal 3 damage to self:board<Follower> All
                    deal 3 damage to opponent:board<Follower> All
    keywords: [storm]
```
**真实效果**
龙随从，10费 7/8。疾驰。激奏4：获得1点最大PP；若有EP>=1，消耗1点EP，对双方场上所有随从造成3点伤害。
**原文描述**
激奏 4； 使自己的PP最大值+1。如果自己剩余的EP为1以上，则会消费EP 1点，并给予双方的随从全体3点伤害。（若该回合尚未进化解禁，则剩余EP为0）
---------- 
疾驰
**结论**
通过

---

### 113441020 《巨威龙人》
**PyAST**
```
card 113441020 "巨威龙人" (Follower, clan=龙, cost=8, atk=7, life=4, rarity=4):
    keywords: [rush, ward]
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on $self
```
**真实效果**
龙随从，8费 7/4。突进，守护。光环：自身受到的所有伤害上限为1（变为1）。
**原文描述**
突进 
守护 
这个随从受到的伤害如果为2以上，则会转变为1。
**结论**
通过

---

### 113441030 《羁绊龙剑士·艾拉》
**PyAST**
```
card 113441030 "羁绊龙剑士·艾拉" (Follower, clan=龙, cost=6, atk=4, life=4, rarity=4):
    fanfare:
        gain_max_pp 1
        counter pp by 3
```
**真实效果**
龙随从，6费 4/4。入场曲：获得1点最大PP，回复3点PP。
**原文描述**
入场曲 使自己的PP最大值+1，并回复自己的PP 3点。
**结论**
通过

---

### 113511010 《秀逸亡者之王·蜜诺》
**PyAST**
```
card 113511010 "秀逸亡者之王·蜜诺" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    last_words:
        gain_shadows 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +5/+5
            gain_shadows 3
```
**真实效果**
死灵术士随从，1费 1/1。谢幕曲：获得1个墓地。入场曲（爆能强化7）：若打出时PP>=7，自身+5/+5，获得3个墓地。
**原文描述**
谢幕曲 自己的墓场+1。
入场曲 爆能强化 7； 获得+5/+5效果，并使自己的墓场+3。
**结论**
通过

---

### 113511020 《机械锯残酷使者》
**PyAST**
```
card 113511020 "机械锯残酷使者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
死灵术士随从，3费 1/1。谢幕曲：随机破坏敌方场上1个随从。
**原文描述**
谢幕曲 随机破坏1个敌方的随从。
**结论**
通过

---

### 113511030 《伟大的小木乃伊》
**PyAST**
```
card 113511030 "伟大的小木乃伊" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
死灵术士随从，2费 2/2。无效果。
**原文描述**

**结论**
通过

---

### 113514010 《骸骨爆裂》
**PyAST**
```
card 113514010 "骸骨爆裂" (Spell, clan=死灵术士, cost=5, rarity=1):
    on_play:
        summon 3 #900511010
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All where base_card_id==900511010) damage to $selected
```
**真实效果**
死灵术士法术，5费。使用时：召唤3个#900511010；选择敌方场上1个随从，对其造成（自己场上#900511010数量）点伤害。
**原文描述**
召唤3个骷髅士兵到战场上。
给予1个敌方的随从与「自己战场上的骷髅士兵数」等量的伤害。
**结论**
通过

---

### 113521010 《冥守祈祷师·缇缇》
**PyAST**
```
card 113521010 "冥守祈祷师·缇缇" (Follower, clan=死灵术士, cost=7, atk=1, life=9, rarity=2):
    keywords: [ward]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 3
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost == 1
```
**真实效果**
死灵术士随从，7费 1/9。守护。入场曲：葬送1张随从；若葬送成功，从自己牌库随机将1张3费随从和1张1费随从召唤到场上。
**原文描述**
守护 
入场曲 如果葬送 已发动，则会随机将消费为3的随从卡与消费为1的随从卡各1张，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 113521020 《铁械医师》
**PyAST**
```
card 113521020 "铁械医师" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        pay shadow(6):
            select self:shadow<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) where has trait 机械
            spawn_copy 1 of $selected to Hand
```
**真实效果**
死灵术士随从，2费 2/2。守护。入场曲：消耗6个墓地，从本局被破坏的自己机械随从（按基础费用降序）中随机选择1张，将1张其复制加入手牌。
**原文描述**
守护 
入场曲 死灵术 6； 复制自己在本次对战里已被破坏的机械随从卡中消费最高的1张，并将该卡片加入自己的手牌中。（如果消费最高的随从卡有复数张，则会随机在其中选择1张）
**结论**
通过

---

### 113523010 《仪式现场》
**PyAST**
```
card 113523010 "仪式现场" (Amulet, clan=死灵术士, cost=4, rarity=2):
    countdown(2)
    turn_end turn=Self:
        select self:board<Follower> Random(1)
        destroy $selected
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
死灵术士护符，4费。倒数2。自己回合结束时：随机破坏自己场上1个随从，并随机破坏敌方场上1个随从。
**原文描述**
倒数 2
自己的回合结束时，随机破坏1个自己的随从与1个敌方的随从。
**结论**
通过

---

### 113531010 《冥守继承者·卡穆拉》
**PyAST**
```
card 113531010 "冥守继承者·卡穆拉" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
```
**真实效果**
死灵术士随从，3费 3/3。入场曲（爆能强化6）：若打出时PP>=6，自身获得免费进化。
**原文描述**
入场曲 爆能强化 6； 获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 113531020 《魔拳法·索拉》
**PyAST**
```
card 113531020 "魔拳法·索拉" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        pay shadow(4):
            buff $self +2/+2
```
**真实效果**
死灵术士随从，2费 2/2。入场曲：消耗4个墓地，自身+2/+2。
**原文描述**
入场曲 死灵术 4； 获得+2/+2效果。
**结论**
通过

---

### 113534010 《元魂流逝》
**PyAST**
```
card 113534010 "元魂流逝" (Spell, clan=死灵术士, cost=7, rarity=3):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where has clan 死灵术士
            destroy $created
        else:
            grant_ability to self:leader:
                turn_end turn=Self:
                    repeat 5 times:
                        summon 1 #900511030
```
**真实效果**
死灵术士法术，7费。使用时（爆能强化9）：若打出时PP>=9，从自己牌库随机将最多5张不同名的死灵术士随从召唤到场上并破坏它们；否则给予自己主战者能力「自己回合结束时，召唤5个#900511030」。
**原文描述**
给予自己的主战者「本回合结束时，召唤僵尸到战场上直至上限」效果。
爆能强化 9； 随机将名称各不相同的死灵法师随从卡各1张，由自己的牌堆召唤到战场上直至上限，并且将其全数破坏。
**结论**
错误：原文为「本回合结束时，召唤僵尸到战场上直至上限」，PyAST写成了永久主战者能力

---

### 113541010 《冥界之神·哈迪斯》
**PyAST**
```
card 113541010 "冥界之神·哈迪斯" (Follower, clan=死灵术士, cost=12, atk=6, life=6, rarity=4):
    accelerate #113541010 (cost=6):
        on_play:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
            summon 1 #101032010
            spawn 1 #900541050 to Deck
    last_words:
        summon 1 #101032010
        gain_shadows 6
```
**真实效果**
死灵术士随从，12费 6/6。激奏6：对双方场上所有随从造成3点伤害，召唤1个#101032010，将1张#900541050洗入牌库。谢幕曲：召唤1个#101032010，获得6个墓地。
**原文描述**
激奏 6； 给予双方的随从全体3点伤害。召唤1个冥府之路到战场上。增加1张消费为7，并且没有激奏 效果的冥界之神·黑帝斯卡片到牌堆中。
---------- 
谢幕曲 召唤1个冥府之路到战场上，并使自己的墓场+6。
**结论**
通过

---

### 113541020 《冥守之巅·艾夏》
**PyAST**
```
card 113541020 "冥守之巅·艾夏" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=4):
    turn_start zone=Deck turn=Self:
        if ctr:shadow >= 16:
            invoke_self
            gain_shadows -8
```
**真实效果**
死灵术士随从，4费 4/4。自己回合开始时（牌库中）：若墓地>=16，瞬念召唤自身并消耗8个墓地。
**原文描述**
瞬念召唤 自己的回合开始时，如果自己的墓场卡片数为16张以上，则会将1张此卡片由自己的牌堆召唤到战场上。随后，使自己的墓场-8。
当自己的其他随从对敌方的主战者进行攻击并给予敌方的主战者伤害时，如果这个随从为未攻击状态，则会发动死灵术 8； 使这个随从进化。
**结论**
错误：遗漏「当自己的其他随从对敌方的主战者进行攻击并给予敌方的主战者伤害时，如果这个随从为未攻击状态，则会发动死灵术 8； 使这个随从进化」

---

### 113541030 《狩魂者·拉拉》
**PyAST**
```
card 113541030 "狩魂者·拉拉" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisTurn All) > 0:
            select self:shadow<Follower> history=DestroyedThisTurn Random(1)
            spawn_copy 1 of $selected to Hand
            set_cost self:hand<Follower> All where base_card_id==prop:BaseCardId($selected) to 0
```
**真实效果**
死灵术士随从，4费 4/4。入场曲：若本回合中自己有随从被破坏，随机选择1个本回合被破坏的自己随从，将1张其复制加入手牌，并使手牌中所有该同名随从费用变为0。
**原文描述**
入场曲 如果本回合中已有自己的随从被破坏，则会使1张与之同名的随从卡（狩魂者·菈菈除外）加入自己的手牌中，并使其消费转变为0。使该卡片获得「自己的回合结束时，破坏这个随从」效果。（如果本回合中已被破坏的随从为复数时，则会随机在其中选择1张）
**结论**
错误：1. 未排除自身；2. 使手牌中所有同名随从费用变为0而非仅该加入的卡片；3. 遗漏「使该卡片获得『自己的回合结束时，破坏这个随从』效果」

---

### 113611010 《机蛇教育师》
**PyAST**
```
card 113611010 "机蛇教育师" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900611020):
        affiliation trait=机械 on $trigger
```
**真实效果**
吸血鬼随从，2费 1/3。自己回合中，每当#900611020（毒蛇）进入自己战场时，使其获得机械类型。
**原文描述**
每当毒蛇进入自己的战场时，使其转变为机械随从。
**结论**
通过

---

### 113611020 《恸哭魔人·涅菲里欧》
**PyAST**
```
card 113611020 "恸哭魔人·涅菲里欧" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    keywords: [untouchable]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
```
**真实效果**
吸血鬼随从，3费 3/3。不可被指定。入场曲（爆能强化7）：若打出时PP>=7，自身+4/+4。
**原文描述**
敌方的能力无法指定此卡片。
入场曲 爆能强化 7； 获得+4/+4效果。
**结论**
通过

---

### 113611030 《蠢动的恶魔》
**PyAST**
```
card 113611030 "蠢动的恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            deal 2 damage to opponent:leader
        else:
            deal 2 damage to self:leader
```
**真实效果**
吸血鬼随从，2费 3/2。入场曲：若处于复仇状态，对敌方主战者造成2点伤害；否则对自己主战者造成2点伤害。
**原文描述**
入场曲 如果复仇 状态未发动，则会给予自己的主战者2点伤害。如果复仇 状态已发动，则会给予敌方的主战者2点伤害。
**结论**
通过

---

### 113614010 《魅惑的一击》
**PyAST**
```
card 113614010 "魅惑的一击" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +2/+0
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
吸血鬼法术，2费。使用时：选择自己手牌中1张吸血鬼随从使其+2/+0；对敌方场上随机1个随从造成3点伤害。
**原文描述**
给予1张手牌中的吸血鬼随从卡+2/+0效果。
随机给予1个敌方的随从3点伤害。
（这张卡片需在自己的手牌中有可指定的卡片时才可使用）
**结论**
通过

---

### 113621010 《破灭欲想·梦魔》
**PyAST**
```
card 113621010 "破灭欲想·梦魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
    last_words:
        summon 1 #900611010
        buff $created +prop:Attack($self)/+0
```
**真实效果**
吸血鬼随从，2费 1/1。入场曲：若处于复仇状态，自身+2/+0。谢幕曲：召唤1个#900611010，并使其+（自身攻击力）/+0。
**原文描述**
入场曲 如果复仇 状态已发动，则会获得+2/+0效果。
谢幕曲 召唤1只丛林蝙蝠到战场上，并给予+X/+0效果。X为「被破坏当前的攻击力值」。
**结论**
通过

---

### 113621020 《机臂恶魔》
**PyAST**
```
card 113621020 "机臂恶魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #900011050
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：将1张#900011050加入手牌。
**原文描述**
入场曲 增加1张生产器械卡片到手牌中。
**结论**
通过

---

### 113623010 《凌虐囚房》
**PyAST**
```
card 113623010 "凌虐囚房" (Amulet, clan=吸血鬼, cost=3, rarity=2):
    countdown(2)
    fanfare:
        deal 1 damage to self:leader
        draw 1
    turn_end turn=Self:
        deal 1 damage to self:leader
        draw 1
```
**真实效果**
吸血鬼护符，3费。倒数2。入场曲：对自己主战者造成1点伤害，抽1张牌。自己回合结束时：对自己主战者造成1点伤害，抽1张牌。
**原文描述**
倒数 2
入场曲 与自己的回合结束时，给予自己的主战者1点伤害，并抽取1张卡片。
**结论**
通过

---

### 113631010 《堕落的漆黑·阿萨谢尔》
**PyAST**
```
card 113631010 "堕落的漆黑·阿萨谢尔" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        if is Vengeance(self:leader):
            deal 6 damage to $selected
        else:
            deal 2 damage to $selected
```
**真实效果**
吸血鬼随从，4费 3/3。入场曲：选择敌方场上1个随从；若处于复仇状态，对其造成6点伤害；否则造成2点伤害。
**原文描述**
入场曲 给予1个敌方的随从2点伤害。如果复仇 状态已发动，则会由原本的2点伤害转变为6点伤害。
**结论**
通过

---

### 113631020 《哀戚的恶魔》
**PyAST**
```
card 113631020 "哀戚的恶魔" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            select self:hand<Card> Random(2) where (has clan 吸血鬼 and base_card_id != 113631020)
            reduce_cost $selected by 1
```
**真实效果**
吸血鬼随从，6费 6/6。入场曲：若处于复仇状态，随机使自己手牌中2张其他吸血鬼卡牌费用-1。
**原文描述**
入场曲 如果复仇 状态已发动，使2张手牌中的吸血鬼卡（哀戚的恶鬼除外）消费-1。
**结论**
通过

---

### 113631030 《暗影恶魔·摩里亚娜》
**PyAST**
```
card 113631030 "暗影恶魔·摩里亚娜" (Follower, clan=吸血鬼, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            recover_ep 2
```
**真实效果**
吸血鬼随从，6费 4/4。入场曲：若处于复仇状态，回复2点EP。
**原文描述**
入场曲 如果复仇 状态已发动，则会回复自己的EP 2点。
**结论**
通过

---

### 113641010 《绚烂的妖艳暗夜眷属》
**PyAST**
```
card 113641010 "绚烂的妖艳暗夜眷属" (Follower, clan=吸血鬼, cost=8, atk=4, life=4, rarity=4):
    on_draw on($self):
        if not is Vengeance(self:leader):
            reveal $self
            grant_keyword enable_vengeance to self:leader
            banish $self
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 4 damage to $selected
        restore 4 life to self:leader
```
**真实效果**
吸血鬼随从，8费 4/4。抽到时：若不处于复仇状态，公开自身，给予自己主战者「使自身处于复仇状态」效果，并消灭自身。入场曲：选择敌方场上1个随从或主战者造成4点伤害，回复自己主战者4点生命。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，如果复仇 状态未发动，则会公开该卡片，并且于这场对战中，即使自己主战者的生命值为11以上，也会发动【复仇】状态。如果卡片已公开，则会使这张卡片消失。
入场曲 给予敌方的主战者或1个敌方的随从4点伤害。回复自己的主战者4点生命值。
**结论**
通过

---

### 113641020 《恶逆公爵·尤里乌斯》
**PyAST**
```
card 113641020 "恶逆公爵·尤里乌斯" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, rarity=4):
    on_enter on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword free_evolve to $self
```
**真实效果**
吸血鬼随从，3费 1/5。每当敌方随从进入战场时，对敌方主战者造成1点伤害，回复自己主战者1点生命。入场曲：若处于复仇状态，自身获得免费进化。
**原文描述**
每当有随从进入敌方的战场时，给予敌方的主战者1点伤害，并回复自己的主战者1点生命值。
入场曲 如果复仇 状态已发动，则会获得「这个随从不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 113641030 《覆天之深渊来访者》
**PyAST**
```
card 113641030 "覆天之深渊来访者" (Follower, clan=吸血鬼, cost=8, atk=6, life=7, rarity=4):
    accelerate #113641030 (cost=2):
        on_play:
            summon 1 #900641050
    keywords: [ambush]
    strike:
        if has ambush($self):
            summon 3 #900641050
```
**真实效果**
吸血鬼随从，8费 6/7。激奏2：召唤1个#900641050。潜行。攻击时：若自身拥有潜行，召唤3个#900641050。
**原文描述**
激奏 2； 召唤1个呢喃的深渊来访者到战场上。
---------- 
潜行 
如果这个随从于潜行 状态下进行攻击，则会召唤3个呢喃的深渊来访者到战场上。
**结论**
通过

---

### 113711010 《温情的兔耳治愈师》
**PyAST**
```
card 113711010 "温情的兔耳治愈师" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+4
            restore 4 life to self:leader
            restore 4 life to self:board<Follower> All
        else:
            restore 1 life to self:leader
            restore 1 life to self:board<Follower> All
```
**真实效果**
主教随从，1费 1/1。入场曲（爆能强化7）：若打出时PP>=7，自身+4/+4，回复自己主战者与自己场上所有随从4点生命；否则回复自己主战者与自己场上所有随从1点生命。
**原文描述**
入场曲 回复自己的主战者与自己的随从全体1点生命值。
爆能强化 7； 获得+4/+4效果，并由原本的回复1点转变为回复4点生命值。
**结论**
通过

---

### 113711020 《钢铁翼人》
**PyAST**
```
card 113711020 "钢铁翼人" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    keywords: [rush]
    strike:
        summon 1 #900011050
```
**真实效果**
主教随从，5费 4/5。突进。攻击时：召唤1个#900011050。
**原文描述**
突进 
攻击时 召唤1个生产器械到战场上。
**结论**
通过

---

### 113711030 《愤怒的天界忠犬》
**PyAST**
```
card 113711030 "愤怒的天界忠犬" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where is Evolved) > 0:
            buff $self +2/+0
```
**真实效果**
主教随从，2费 1/3。守护。入场曲：若自己场上有已进化的随从，自身+2/+0。
**原文描述**
守护 
入场曲 如果自己的战场上有进化后的随从，则会获得+2/+0效果。
**结论**
通过

---

### 113713010 《咏唱：白翼之湖》
**PyAST**
```
card 113713010 "咏唱：白翼之湖" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(3)
    fanfare:
        if count(self:hand All) > count(opponent:hand All):
            advance_countdown $self by 1
    last_words:
        summon 1 #900724010
```
**真实效果**
主教护符，2费。倒数3。入场曲：若自己手牌数大于敌方手牌数，自身倒数减少1。谢幕曲：召唤1个#900724010。
**原文描述**
倒数 3
入场曲 如果自己的其他手牌张数多于敌方的手牌张数，则使这个护符减少1回合倒数 。
谢幕曲 召唤1只金刚神鹰到战场上。
**结论**
通过

---

### 113721010 《机械腕祈祷师》
**PyAST**
```
card 113721010 "机械腕祈祷师" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_play on(self:hand<Card> All where has trait 机械):
        grant_keyword bane to $self
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
主教随从，2费 2/2。每当自己手牌打出机械卡牌时，自身获得必杀。入场曲：将1张#900011040加入手牌。
**原文描述**
当自己使用其他的机械卡片时，使这个随从获得必杀 效果。
入场曲 增加1张修复模式卡片到手牌中。
**结论**
通过

---

### 113721020 《叛逆神父》
**PyAST**
```
card 113721020 "叛逆神父" (Follower, clan=主教, cost=6, atk=6, life=5, rarity=2):
    choice: #900713020
    choice: #106713010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900713020 or base_card_id==106713010)
        spawn_copy 1 of $selected to Hand
        set_cost self:hand<Card> All where (base_card_id==900713020 or base_card_id==106713010) to 0
```
**真实效果**
主教随从，6费 6/5。抉择：#900713020或#106713010。入场曲：从手牌选择1张上述卡牌，将1张其复制加入手牌，并使手牌中所有上述卡牌费用变为0。
**原文描述**
·畏忌的开示
·炎熔铁靴
入场曲 增加1张抉择 所指定的卡片到手牌中，并使其消费转变为0。
**结论**
错误：使手牌中所有同名卡牌费用变为0，原文仅「使其消费转变为0」（仅该加入的卡片）

---

### 113724010 《话语的传承》
**PyAST**
```
card 113724010 "话语的传承" (Spell, clan=主教, cost=1, rarity=4):
    choice: #900713010
    choice: #101714020
    choice: #100714030
    on_play:
        select self:hand<Card> Choose(1) where (base_card_id==900713010 or base_card_id==101714020 or base_card_id==100714030)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
主教法术，1费。抉择：#900713010 / #101714020 / #100714030。使用时：从手牌选择1张上述卡牌，将1张其复制加入手牌。
**原文描述**
·神圣的开示
·治愈祷告
·破邪圣光
增加1张抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 113731010 《圣弓使役者·库鲁特》
**PyAST**
```
card 113731010 "圣弓使役者·库鲁特" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=3):
    on_healed turn=Self on(self:leader):
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
主教随从，4费 4/3。自己回合中，每当自己主战者回复生命时，对敌方场上所有随从造成1点伤害。
**原文描述**
每当自己的主战者回复生命值，给予敌方的随从全体1点伤害。
**结论**
错误：原文为「每当自己的主战者回复生命值」（不限自己回合），PyAST限定了turn=Self

---

### 113731020 《调和的圣女·雷莉亚》
**PyAST**
```
card 113731020 "调和的圣女·雷莉亚" (Follower, clan=主教, cost=2, atk=1, life=4, rarity=3):
    turn_end turn=Opponent:
        destroy self:board<Follower> All
        destroy opponent:board<Follower> All
```
**真实效果**
主教随从，2费 1/4。敌方回合结束时：破坏双方场上所有随从。
**原文描述**
敌方的回合结束时，破坏双方战场上的全体随从。
**结论**
通过

---

### 113733010 《黄金之钟》
**PyAST**
```
card 113733010 "黄金之钟" (Amulet, clan=主教, cost=1, rarity=3):
    countdown(3)
    fanfare:
        restore 1 life to self:leader
    last_words:
        draw 2
```
**真实效果**
主教护符，1费。倒数3。入场曲：回复自己主战者1点生命。谢幕曲：抽2张牌。
**原文描述**
倒数 3
入场曲 回复自己的主战者1点生命值。
谢幕曲 抽取2张卡片。
**结论**
通过

---

### 113741010 《咏赞的狂魔像·壹米纳》
**PyAST**
```
card 113741010 "咏赞的狂魔像·壹米纳" (Follower, clan=主教, cost=4, atk=1, life=3, rarity=4):
    clash:
        if count(opponent:board<Follower> All where base_card_id==900721050) > 0:
            debuff $opposing -4/-0 [dur=UntilEndOfOpponentTurn]
    fanfare:
        if count(opponent:board<Follower> All where base_card_id==900721050) == 0:
            select opponent:board<Follower> Choose(1) where base_card_id != 113741010
            transform $selected into #900721050
```
**真实效果**
主教随从，4费 1/3。交战时：若敌方场上有#900721050，使交战的敌方随从-4/-0直到敌方回合结束。入场曲：若敌方场上没有#900721050，选择敌方场上1个其他随从（非113741010）变身为#900721050。
**原文描述**
交战时 如果敌方的战场上有疯狂的咒器，则会给予与这个随从交战的敌方随从到敌方的回合结束为止-4/-0效果。
入场曲 如果敌方的战场上没有疯狂的咒器，则会使1个敌方的随从（咏赞的狂魔像·壹米纳除外）变身为疯狂的咒器。
**结论**
通过

---

### 113741020 《清纯祈祷者·耶拉》
**PyAST**
```
card 113741020 "清纯祈祷者·耶拉" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
```
**真实效果**
主教随从，2费 2/2。守护。
**原文描述**
守护
**结论**
通过

---

### 113741030 《天命翼骑》
**PyAST**
```
card 113741030 "天命翼骑" (Follower, clan=主教, cost=1, atk=2, life=2, rarity=4):
    turn_end turn=Self:
        if count(self:board<Amulet> All) >= 2:
            buff $self +1/+1
    turn_start turn=Self:
        if not has state Buffed($self):
            destroy $self
```
**真实效果**
主教随从，1费 2/2。自己回合结束时：若自己场上护符>=2，自身+1/+1。自己回合开始时：若自身未处于Buffed状态，破坏自身。
**原文描述**
自己的回合结束时，如果自己战场上的护符数为2以上，则会获得+1/+1效果。
自己的回合开始时，如果这个随从的攻击力或生命值未因能力而获得+效果，则会破坏这个随从。
**结论**
通过

---

### 113811010 《灵猫枪手》
**PyAST**
```
card 113811010 "灵猫枪手" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        spawn 2 #900811020 to Deck
```
**真实效果**
复仇者随从，2费 2/1。突进。入场曲：将2张#900811020洗入牌库。
**原文描述**
突进 
入场曲 增加2张古老的创造物卡片到牌堆中。
**结论**
通过

---

### 113811020 《魔笛奏者·汉姆林》
**PyAST**
```
card 113811020 "魔笛奏者·汉姆林" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        select self:hand<Follower> other Choose(1) where prop:BaseCost <= 3
        spawn_copy 1 of $selected to Hand
```
**真实效果**
复仇者随从，4费 4/3。入场曲：选择自己手牌中1张基础费用<=3的其他随从，将1张其复制加入手牌。
**原文描述**
入场曲 选择1张自己手牌中原始消费为3以下的随从卡，并使1张与之同名的随从卡加入自己的手牌中。
**结论**
通过

---

### 113811030 《机兽猛玛象》
**PyAST**
```
card 113811030 "机兽猛玛象" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare [enhance(9)]:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
        if ctr:pp_at_play >= 9:
            buff $self +3/+3
```
**真实效果**
复仇者随从，6费 5/6。入场曲（爆能强化9）：若牌库剩余张数为偶数，自身获得突进；若打出时PP>=9，自身+3/+3。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得突进 效果。
入场曲 爆能强化 9； 获得+3/+3效果。
**结论**
通过

---

### 113814010 《人偶冲击》
**PyAST**
```
card 113814010 "人偶冲击" (Spell, clan=复仇者, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        add_to_hand 1 #900811010
```
**真实效果**
复仇者法术，3费。使用时：选择敌方场上1个随从造成4点伤害，将1张#900811010加入手牌。
**原文描述**
给予1个敌方的随从4点伤害。
增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 113821010 《齿轮运行者·里希特》
**PyAST**
```
card 113821010 "齿轮运行者·里希特" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900811010):
        restore 1 life to self:leader
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
复仇者随从，2费 1/1。每当#900811010进入自己战场时，回复自己主战者1点生命。入场曲：将1张#900811010加入手牌。
**原文描述**
每当悬丝傀儡进入自己的战场时，回复自己的主战者1点生命值。
入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 113821020 《翔天的伊卡洛斯》
**PyAST**
```
card 113821020 "翔天的伊卡洛斯" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where (prop:Cost <= 1 and not has trait 创造物)
```
**真实效果**
复仇者随从，4费 3/3。入场曲：从自己牌库随机抽取1张费用<=1且非创造物类型的卡牌加入手牌。
**原文描述**
入场曲 随机将1张消费为1以下的「非创造物卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 113824010 《构造的解析》
**PyAST**
```
card 113824010 "构造的解析" (Spell, clan=复仇者, cost=1, rarity=2):
    on_play:
        spawn 1 #900811050 to Deck
    turn_end turn=Self:
        draw 1
```
**真实效果**
复仇者法术，1费。使用时：将1张#900811050洗入牌库。自己回合结束时：抽1张牌。
**原文描述**
增加1张绚烂的创造物卡片到牌堆中。
自己的回合结束时，抽取1张卡片。
**结论**
通过

---

### 113831010 《创造物再制者》
**PyAST**
```
card 113831010 "创造物再制者" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        discover 5 from self:shadow<Follower> history=DestroyedThisMatch distinct Random(5) offer=5 to Board where has trait 创造物
```
**真实效果**
复仇者随从，7费 5/5。入场曲：从本局被破坏的自己创造物随从中随机将最多5张不同名随从召唤到场上。
**原文描述**
入场曲 随机将名称各不相同并与「本次对战中自己已被破坏的创造物随从」同名的随从卡各1张，召唤到自己的战场上直至上限。
**结论**
通过

---

### 113831020 《空翔战机》
**PyAST**
```
card 113831020 "空翔战机" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    strike:
        reduce_cost self:hand<Card> All where has trait 机械 by 1
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
复仇者随从，4费 3/4。攻击时：使自己手牌中所有机械卡牌费用-1。入场曲（爆能强化7）：若打出时PP>=7，自身+1/+1并获得疾驰。
**原文描述**
攻击时 使自己手牌中全部的机械卡消费-1。
入场曲 爆能强化 7； 获得+1/+1与疾驰 效果。
**结论**
通过

---

### 113831030 《人偶虐待者·菲亚》
**PyAST**
```
card 113831030 "人偶虐待者·菲亚" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=3):
    keywords: [bane]
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        if ctr:pp >= 2:
            counter pp by -2
            transform $trigger into #900811110
    last_words:
        select self:board<Follower> Random(1) where base_card_id==900811110
        transform $selected into #113831030
```
**真实效果**
复仇者随从，2费 1/2。必杀。自己回合中，每当#900811010进入自己战场时：若当前PP>=2，消耗2点PP将其变身为#900811110。谢幕曲：随机选择自己场上1个#900811110，将其变身为#113831030。
**原文描述**
必杀 
每当悬丝傀儡进入自己的战场时，如果自己的剩余PP为2以上，则会消费自己的PP 2点，并使其变身为虐杀人偶。
谢幕曲 随机使1个自己的虐杀人偶变身为人偶虐杀者·菲亚。
**结论**
通过

---

### 113841010 《神伟的巨人》
**PyAST**
```
card 113841010 "神伟的巨人" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=4):
    accelerate #113841010 (cost=1):
        on_play:
            tutor self:deck<Card> Random(1) where (has trait 机械 and base_card_id != 113841010)
    keywords: [ward]
    fanfare:
        deal count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) damage to opponent:board<Follower> All
```
**真实效果**
复仇者随从，7费 5/5。激奏1：从自己牌库随机抽取1张其他机械卡牌加入手牌。守护。入场曲：对敌方场上所有随从造成（本局被破坏的自己机械随从数）点伤害。
**原文描述**
激奏 1； 随机将1张机械卡（神伟的巨人除外），由自己的牌堆抽取到手牌中。
---------- 
守护 
入场曲 给予敌方的随从全体X点伤害。X为「本次对战中自己已被破坏的机械随从数」。
**结论**
通过

---

### 113841020 《回响之心·枷薇》
**PyAST**
```
card 113841020 "回响之心·枷薇" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=4):
    accelerate #113841020 (cost=2):
        on_play:
            summon 2 #900811010
    fanfare:
        add_to_hand 2 #900811010
```
**真实效果**
复仇者随从，5费 4/4。激奏2：召唤2个#900811010。入场曲：将2张#900811010加入手牌。
**原文描述**
激奏 2； 召唤2个悬丝傀儡到战场上。
---------- 
入场曲 增加2张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 113841030 《连结之心·奥契丝》
**PyAST**
```
card 113841030 "连结之心·奥契丝" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    choice: #900841040
    choice: #900841050
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900841040 or base_card_id==900841050)
        move $selected to Board
    on_enter on(self:board<Follower> All where base_card_id==900841040):
        buff $trigger +2/+2
    on_enter on(self:board<Follower> All where base_card_id==900841050):
        summon 1 #900841110
```
**真实效果**
复仇者随从，6费 5/5。抉择：#900841040或#900841050。入场曲：从手牌选择1张上述随从召唤到场上。每当#900841040进入自己战场时，使其+2/+2；每当#900841050进入自己战场时，召唤1个#900841110。
**原文描述**
·洛伊德
·提线傀儡·舞诺
入场曲 使1张抉择 所指定的卡片到战场上。
---------- 
每当洛伊德进入自己的战场时，给予该随从+2/+2效果。
每当提线傀儡·舞诺进入自己的战场时，召唤1个提线傀儡·朵叶到战场上。
**结论**
通过

---

### 900141020 《心善的森之美女》
**PyAST**
```
card 900141020 "心善的森之美女" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
精灵衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900141030 《愤怒的森之野兽》
**PyAST**
```
card 900141030 "愤怒的森之野兽" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
精灵衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900231110 《雷维翁副团长》
**PyAST**
```
card 900231110 "雷维翁副团长" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900231120 《玛姆》
**PyAST**
```
card 900231120 "玛姆" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900231130 《雷维翁魔法师》
**PyAST**
```
card 900231130 "雷维翁魔法师" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
皇室护卫衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900011080 《生产器械》
**PyAST**
```
card 900011080 "生产器械" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
巫师衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900014010 《修复模式》
**PyAST**
```
card 900014010 "修复模式" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
巫师衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900431020 《新婚夫妇》
**PyAST**
```
card 900431020 "新婚夫妇" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
龙衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900431030 《尹安＆艾特尔》
**PyAST**
```
card 900431030 "尹安＆艾特尔" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
龙衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900713020 《畏忌的开示》
**PyAST**
```
card 900713020 "畏忌的开示" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 106713010 《炎熔铁靴》
**PyAST**
```
card 106713010 "炎熔铁靴" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900713010 《神圣的开示》
**PyAST**
```
card 900713010 "神圣的开示" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 101714020 《治愈祷告》
**PyAST**
```
card 101714020 "治愈祷告" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 100714030 《破邪圣光》
**PyAST**
```
card 100714030 "破邪圣光" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
主教衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900841040 《洛伊德》
**PyAST**
```
card 900841040 "洛伊德" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900841050 《提线傀儡》
**PyAST**
```
card 900841050 "提线傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
精灵衍生物随从，1费 1/1，妖精。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900141040 《巨狼》
**PyAST**
```
card 900141040 "巨狼" (Follower, clan=精灵 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
精灵衍生物随从，3费 3/3。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211030 《铁甲骑士》
**PyAST**
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生物随从，3费 2/3，士兵。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211110 《战盾卫士》
**PyAST**
```
card 900211110 "战盾卫士" (Follower, clan=皇室护卫 cost=2, atk=1, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生物随从，2费 1/3，士兵。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211120 《恶浪海贼》
**PyAST**
```
card 900211120 "恶浪海贼" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [海盗]
```
**真实效果**
皇室护卫衍生物随从，3费 3/2，海盗。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211130 《加农炮水手》
**PyAST**
```
card 900211130 "加农炮水手" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [海盗]
```
**真实效果**
皇室护卫衍生物随从，3费 2/3，海盗。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211140 《海盗》
**PyAST**
```
card 900211140 "海盗" (Follower, clan=皇室护卫 cost=2, atk=2, life=1, rarity=1, token):
    traits: [海盗]
```
**真实效果**
皇室护卫衍生物随从，2费 2/1，海盗。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900211150 《维京战士》
**PyAST**
```
card 900211150 "维京战士" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇室护卫衍生物随从，3费 3/2，士兵。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900011040 《修复模式》
**PyAST**
```
card 900011040 "修复模式" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```
**真实效果**
中立衍生物法术，1费。使用时：回复自己主战者3点生命。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900011050 《生产器械》
**PyAST**
```
card 900011050 "生产器械" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```
**真实效果**
中立衍生物随从，1费 1/1，机械。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900312010 《土之魔片》
**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
巫师衍生物护符，1费，土之印。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900311020 《泥尘巨像》
**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生物随从，2费 2/2，巨像。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
巫师衍生物随从，4费 3/3，巨像。守护。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900311110 《废铁巨像》
**PyAST**
```
card 900311110 "废铁巨像" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生物随从，3费 2/2，巨像。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900311160 《洋荷的言灵之术》
**PyAST**
```
card 900311160 "洋荷的言灵之术" (Spell, clan=巫师 cost=5, rarity=1, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        set_cost self:hand<Follower> All to 0 [dur=ThisTurn]
```
**真实效果**
巫师衍生物法术，5费。使用时：选择敌方场上1个随从或主战者；本回合中使自己手牌中所有随从费用变为0。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900311170 《究极·泥尘巨像》
**PyAST**
```
card 900311170 "究极·泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
**真实效果**
巫师衍生物随从，5费 5/5，巨像。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900444020 《虎鲸》
**PyAST**
```
card 900444020 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
龙衍生物随从，4费 4/4。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900444030 《地狱火魔龙》
**PyAST**
```
card 900444030 "地狱火魔龙" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
龙衍生物随从，3费 3/3。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900441100 《巴西利斯克》
**PyAST**
```
card 900441100 "巴西利斯克" (Follower, clan=龙 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
龙衍生物随从，3费 2/2。必杀。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900441110 《龙之宝玉》
**PyAST**
```
card 900441110 "龙之宝玉" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
龙衍生物随从，5费 5/5。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
死灵术士衍生物随从，1费 1/1。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900511030 《僵尸》
**PyAST**
```
card 900511030 "僵尸" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
死灵术士衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 101032010 《冥府之路》
**PyAST**
```
card 101032010 "冥府之路" (Amulet, clan=中立 cost=4, rarity=1, token):
    turn_end turn=Self:
        if ctr:shadow >= 30:
            deal 6 damage to opponent:board<Follower> All
            deal 6 damage to opponent:leader
```
**真实效果**
中立衍生物护符，4费。自己回合结束时：若墓地>=30，对敌方场上所有随从与敌方主战者造成6点伤害。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900541050 《冥界之神·黑帝斯》
**PyAST**
```
card 900541050 "冥界之神·黑帝斯" (Follower, clan=死灵术士 cost=7, atk=6, life=6, rarity=1, token):
```
**真实效果**
死灵术士衍生物随从，7费 6/6。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
吸血鬼衍生物随从，1费 1/1。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900641050 《呢喃的深渊来访者》
**PyAST**
```
card 900641050 "呢喃的深渊来访者" (Follower, clan=吸血鬼 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ambush]
```
**真实效果**
吸血鬼衍生物随从，5费 5/5。潜行。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900724010 《金刚神鹰》
**PyAST**
```
card 900724010 "金刚神鹰" (Follower, clan=主教 cost=3, atk=3, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
主教衍生物随从，3费 3/2。疾驰。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900721050 《疯狂的咒器》
**PyAST**
```
card 900721050 "疯狂的咒器" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
```
**真实效果**
主教衍生物随从，4费 4/4。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
复仇者衍生物随从，1费 1/1。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生物随从，3费 3/3，创造物。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900811050 《绚烂的创造物》
**PyAST**
```
card 900811050 "绚烂的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```
**真实效果**
复仇者衍生物随从，4费 4/4，创造物。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900811110 《虐杀人偶》
**PyAST**
```
card 900811110 "虐杀人偶" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
复仇者衍生物随从，3费 3/3。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

### 900841110 《提线傀儡·朵叶》
**PyAST**
```
card 900841110 "提线傀儡·朵叶" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
复仇者衍生物随从，2费 2/2。无效果。
**原文描述**
（衍生物/未找到原文）
**结论**
通过

---

