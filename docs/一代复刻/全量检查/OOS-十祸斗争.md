# OOS（十祸斗争）· 全量检查

> 进度：174 / 174（已完成，通过 174 / 错误 0 / 悬置 0）

---

### 123011010 《流浪指挥家》
**PyAST**
```
card 123011010 "流浪指挥家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
中立随从，2费 2/2。入场曲：舍弃1张自己的手牌，抽取1张卡牌。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡片。
**结论**
通过

---

### 123011020 《山之巨人》
**PyAST**
```
card 123011020 "山之巨人" (Follower, clan=中立, cost=7, atk=7, life=7, rarity=1):
    keywords: [ward]
    fanfare:
        if prop:Life(self:leader) <= 10:
            evolve $self
```
**真实效果**
中立随从，7费 7/7，守护。入场曲：如果自己主战者生命值≤10，使自身进化。
**原文描述**
守护 / 入场曲 如果自己主战者的生命值为10以下，则会使这个从者进化。
**结论**
通过

---

### 123014010 《冒险的波折》
**PyAST**
```
card 123014010 "冒险的波折" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        if has state AttackedThisTurn($t):
            debuff $t -0/-5
        else:
            debuff $t -0/-3
```
**真实效果**
中立法术，2费。指定1个敌方随从；若其本回合已攻击过则给予-0/-5，否则给予-0/-3。
**原文描述**
给予1个敌方的从者-0/-3效果。 / 如果该从者为已攻击状态，则会由原本的-0/-3转变为-0/-5。
**结论**
通过

---

### 123021010 《天空使者》
**PyAST**
```
card 123021010 "天空使者" (Follower, clan=中立, cost=5, atk=3, life=4, rarity=2):
    keywords: [not_be_attacked]
```
**真实效果**
中立随从，5费 3/4，无法被攻击。
**原文描述**
无法被攻击。
**结论**
通过

---

### 123024010 《哥布林的奇袭》
**PyAST**
```
card 123024010 "哥布林的奇袭" (Spell, clan=中立, cost=4, rarity=2):
    turn_end zone=Hand turn=Self on($self):
        if count(opponent:board<Follower> All) > 0 and ctr:pp == 0:
            reveal $self
            deal 3 damage to opponent:board<Follower> Random(1)
            banish $self
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
中立法术，4费。自己的回合结束时（手牌中），如果敌方场上有随从且自己剩余PP为0，公开自身、随机给予1个敌方随从3点伤害并使自身消失。使用时指定1个敌方随从并破坏。
**原文描述**
自己的回合结束时，如果敌方的战场上有从者，且自己剩余的PP为0，则会公开自己手牌中的这张卡片，并随机给予1个敌方的从者3点伤害。使这张卡片消失。 / 此能力在自己手牌中的哥布林的奇袭卡片张数为3张以下时才会发动。 / ---------- / 破坏1个敌方的从者。
**结论**
通过

---

### 123031010 《亚拉珥》
**PyAST**
```
card 123031010 "亚拉珥" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    last_words:
        select opponent:board<Follower> Random(1)
        debuff $selected -0/-1
```
**真实效果**
中立随从，2费 2/2，守护。谢幕曲：随机给予1个敌方随从-0/-1。
**原文描述**
守护 / 谢幕曲 随机给予1个敌方的从者-0/-1效果。
**结论**
通过

---

### 123031020 《荒天雷神》
**PyAST**
```
card 123031020 "荒天雷神" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=3):
    crystallize #123031020 (cost=1):
        countdown(1)
        last_words:
            draw 1
    accelerate #123031020 (cost=3):
        on_play:
            select opponent:board<Amulet> Choose(1)
            destroy $selected
    keywords: [storm, ward]
```
**真实效果**
中立随从，7费 5/5，结晶 1：倒数 1，谢幕曲抽取1张卡牌。激奏 3：指定1个敌方护符并破坏。疾驰、守护。
**原文描述**
结晶 1； 倒数 1 / 谢幕曲 抽取1张卡片。 / ---------- / 激奏 3； 破坏1个敌方的护符。 / ---------- / 疾驰 / 守护
**结论**
通过

---

### 123034010 《再临的绝大》
**PyAST**
```
card 123034010 "再临的绝大" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        deal 5 damage to opponent:board<Follower> Random(1)
        if distinct(self:deck<Card> All) == count(self:deck<Card> All):
            draw 1
            recover_ep 2
            counter pp by 2
```
**真实效果**
中立法术，2费。随机给予1个敌方随从5点伤害；如果自己牌堆中没有重复卡牌，抽取1张卡牌，回复自己2点EP与2点PP。
**原文描述**
随机给予1个敌方的从者5点伤害。 / 如果自己的牌堆中没有重复的卡片，则会额外再抽取1张卡片。回复自己的EP 2点。回复自己的PP 2点。
**结论**
通过

---

### 123034020 《降诞的涸绝》
**PyAST**
```
card 123034020 "降诞的涸绝" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:hand All) <= 5:
                    draw 1
        grant_ability to opponent:leader:
            turn_end turn=Self:
                if count(self:hand All) <= 5:
                    draw 1
```
**真实效果**
中立法术，2费。给予双方主战者「自己的回合结束时，如果自己手牌数≤5，抽取1张卡牌」。
**原文描述**
这场对战中，给予双方的主战者「自己的回合结束时，如果自己手牌中的卡片张数为5张以下，则会抽取1张卡片」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123041010 《绝大唯我·马塞班恩》
**PyAST**
```
card 123041010 "绝大唯我·马塞班恩" (Follower, clan=中立, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        banish self:deck<Card> duplicates All
        if count(self:deck<Card> All) >= 20:
            grant_ability to self:leader:
                turn_end turn=Self:
                    if count(self:board<Follower> All where prop:Cost <= 6) > 0:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    if count(self:board<Follower> All where prop:Cost >= 6) > 0:
                        deal 3 damage to opponent:leader
```
**真实效果**
中立随从，6费 5/5。入场曲：使自己牌堆中重复的卡牌消失（每种只留1张）；如果自己牌堆剩余张数≥20，给予自己主战者「自己的回合结束时，若自己场上有费用≤6的随从则随机给予1个敌方随从5点伤害，若自己场上有费用≥6的随从则给予敌方主战者3点伤害」。
**原文描述**
入场曲 使自己牌堆中重复的卡片各自转变为1张，并使该重复卡片消失。随后，如果自己牌堆中的卡片张数为20以上，则会在这场对战中，给予自己的主战者「自己的回合结束时，如果自己的战场上有「消费为6以下的从者」，则会随机给予1个敌方的从者5点伤害。如果有「消费为6以上的从者」，则会给予敌方的主战者3点伤害」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123041020 《涸绝饥饿·吉鲁涅莉婕》
**PyAST**
```
card 123041020 "涸绝饥饿·吉鲁涅莉婕" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    turn_start zone=Deck turn=Self if ctr:max_pp >= 10 and prop:MaxLife(opponent:leader) >= 10:
        invoke_self
    keywords: [drain]
    on_enter on($self):
        add_to_hand 1 #900041200
```
**真实效果**
中立随从，2费 2/2，吸血。瞬念召唤：自己的回合开始时，如果自己PP最大值≥10且敌方主战者生命值上限≥10，将自身从牌堆召唤到战场上。进入战场时，增加1张#900041200（涸绝的甘露）到手牌中。
**原文描述**
瞬念召唤 自己的回合开始时，如果自己与敌方的PP最大值为10，则会将1张此卡片由自己的牌堆召唤到战场上。随后，增加1张涸绝的甘露卡片到手牌中。 / ---------- / 吸血
**结论**
通过

---

### 123111010 《不弑的隐者》
**PyAST**
```
card 123111010 "不弑的隐者" (Follower, clan=精灵, cost=5, atk=3, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -5/-0
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
精灵随从，5费 3/5，守护。入场曲：指定1个敌方随从给予-5/-0；如果本回合已使用卡牌数（含本卡）≥3，使自身进化。
**原文描述**
守护 / 入场曲 给予1个敌方的从者-5/-0效果。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使这个从者进化。
**结论**
通过

---

### 123111020 《花束妖精》
**PyAST**
```
card 123111020 "花束妖精" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #900111020
            summon 1 #900111010
```
**真实效果**
精灵随从，2费 2/2。入场曲（爆能强化 4）：召唤1个#900111020（妖精萤火）与1个#900111010（妖精）到战场上。
**原文描述**
入场曲 爆能强化 4； 召唤1个妖精萤火与1个妖精到战场上。
**结论**
通过

---

### 123111030 《辉角兽》
**PyAST**
```
card 123111030 "辉角兽" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    last_words:
        add_to_hand 1 #112114010
```
**真实效果**
精灵随从，3费 3/3。谢幕曲：增加1张#112114010（远古的森之祝福）到手牌中。
**原文描述**
谢幕曲 增加1张大自然的导引卡片到手牌中。
**结论**
通过

---

### 123114010 《种子射击》
**PyAST**
```
card 123114010 "种子射击" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        if ctr:combo >= 3:
            deal 2 damage to opponent:board<Follower> Random(1)
            draw 2
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
            draw 1
```
**真实效果**
精灵法术，2费。若本回合已使用卡牌数（含本卡）≥3则随机给予1个敌方随从2点伤害并抽取2张卡牌，否则给予1点伤害并抽取1张卡牌。
**原文描述**
随机给予1个敌方的从者1点伤害。抽取1张卡片。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会由原本的1点伤害转变为2点伤害。由原本的1张转变为2张。
**结论**
通过

---

### 123121010 《翠玉野狐》
**PyAST**
```
card 123121010 "翠玉野狐" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        counter pp by 4
```
**真实效果**
精灵随从，5费 4/4。入场曲：回复自己4点PP。
**原文描述**
入场曲 回复自己的PP 4点。
**结论**
通过

---

### 123121020 《邪弓精灵》
**PyAST**
```
card 123121020 "邪弓精灵" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) -> $t
        if count(self:deck<Card> All) >= 20:
            deal 6 damage to $t
            draw 3
        else:
            deal 2 damage to $t
            draw 1
```
**真实效果**
精灵随从，4费 2/4。入场曲：指定1个敌方随从；若自己牌堆剩余张数≥20则给予6点伤害并抽取3张卡牌，否则给予2点伤害并抽取1张卡牌。
**原文描述**
入场曲 给予1个敌方的从者2点伤害。抽取1张卡片。如果自己牌堆中的「卡片名称」为20种以上，则会由原本的2点伤害转变为6点伤害。由原本的1张转变为3张。
**结论**
通过

---

### 123121030 《绝命的崇拜者》
**PyAST**
```
card 123121030 "绝命的崇拜者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    on_stats_modified on(opponent:board<Follower> All):
        draw 1
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
精灵随从，2费 2/2。每当敌方随从的攻击力或生命值因能力发生变化时，抽取1张卡牌。入场曲：直到敌方回合结束为止，自身获得潜行。
**原文描述**
当「敌方从者的攻击力或生命值获得-效果」能力发动时，抽取1张卡片。 / 入场曲 到敌方的回合结束为止，获得潜行 效果。
**结论**
通过

---

### 123124010 《轮回重生》
**PyAST**
```
card 123124010 "轮回重生" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has clan 精灵
        grant_keyword free_evolve to $selected
        bounce $selected
```
**真实效果**
精灵法术，1费。指定1个自己的精灵随从，给予「不消费进化点即可进化」并使其返回手牌中。
**原文描述**
使1个自己的精灵从者返回手牌中。 / 给予该从者「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 123131010 《花绽的狐耳族民》
**PyAST**
```
card 123131010 "花绽的狐耳族民" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +0/+2
        if is Evolved($selected):
            evolve $self
```
**真实效果**
精灵随从，2费 1/3，守护。入场曲：指定1个自己的其他随从给予+0/+2；如果该随从已进化，使自身进化。
**原文描述**
守护 / 入场曲 给予1个自己的其他从者+0/+2效果。如果该从者为进化后的从者，则会使这个从者进化。
**结论**
通过

---

### 123131020 《螺旋角巨象》
**PyAST**
```
card 123131020 "螺旋角巨象" (Follower, clan=精灵, cost=9, atk=6, life=7, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    turn_end turn=Self:
        deal count(any:cemetery<Follower> history=DestroyedThisTurn All) damage to opponent:leader
    fanfare:
        deal 6 damage to self:board<Follower> other All
        deal 6 damage to opponent:board<Follower> All
```
**真实效果**
精灵随从，9费 6/7。自己的回合中，每当自己的随从进化时，自身费用-1。自己的回合结束时，给予敌方主战者等同于本回合中双方已被破坏的随从数量的伤害。入场曲：给予双方战场上其他全体随从6点伤害。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费-1。 / ---------- / 自己的回合结束时，给予敌方的主战者X点伤害。X为「本回合中已被破坏的从者数」。 / 入场曲 给予其他从者全体6点伤害。
**结论**
通过

---

### 123134010 《绝命的腐蚀》
**PyAST**
```
card 123134010 "绝命的腐蚀" (Spell, clan=精灵, cost=1, rarity=3):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self:
                debuff opponent:board<Follower> All -1/-1
                counter curse_cnt on $self by 1
                if ctr:curse_cnt >= 3:
                    lose_this_ability
```
**真实效果**
精灵法术，1费。给予自己主战者「自己的回合结束时，给予敌方全体随从-1/-1（发动3次后失效）」。
**原文描述**
给予自己的主战者「自己的回合结束时，给予敌方的从者全体-1/-1效果」效果。主战者无法重复叠加此效果，并且此效果会在发动3次后失效。
**结论**
通过

---

### 123141010 《逆时剑师·阿玛兹》
**PyAST**
```
card 123141010 "逆时剑师·阿玛兹" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward, cannot_destroy]
    turn_end turn=Self:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 20:
            buff $self +3/+3
            destroy opponent:board<Follower> All
        else:
            if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
                buff $self +3/+3
```
**真实效果**
精灵随从，2费 2/2，守护、无法被能力破坏。自己的回合结束时：若本局对战中自己已离场的精灵随从数≥20，自身获得+3/+3并破坏敌方全体随从；若≥10，自身获得+3/+3。
**原文描述**
守护 / 无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者） / 自己的回合结束时，如果本次对战中自己已离场的精灵从者数为10个以上，则会获得+3/+3效果。如果为20个以上，则会额外再破坏全部的敌方从者。
**结论**
通过

---

### 123141020 《冻土女王·皮雅希》
**PyAST**
```
card 123141020 "冻土女王·皮雅希" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        deal 2 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            recover_ep 1
            counter pp by 4
```
**真实效果**
精灵随从，4费 3/3。自己的回合中，每当自己的随从进化时，给予敌方全体随从2点伤害与敌方主战者1点伤害。入场曲（爆能强化 6）：回复自己1点EP与4点PP。
**原文描述**
自己的回合中，当自己的从者进化时，给予敌方的从者全体2点伤害，并给予敌方的主战者1点伤害。 / 入场曲 爆能强化 6； 回复自己的EP 1点。回复自己的PP 4点。
**结论**
通过

---

### 123141030 《绝命不弑·艾兹迪亚》
**PyAST**
```
card 123141030 "绝命不弑·艾兹迪亚" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900141130
        grant_ability to self:leader:
            turn_start turn=Opponent:
                destroy opponent:board<Follower> Random(1) where prop:Attack <= 0
```
**真实效果**
精灵随从，3费 3/3。入场曲：增加1张#900141130（绝命的宣告）到手牌中，并给予自己主战者「敌方回合开始时，随机破坏1个攻击力为0以下的敌方随从」。
**原文描述**
入场曲 增加1张绝命的痛击卡片到手牌中。这场对战中，给予自己的主战者「敌方的回合开始时，随机破坏1个攻击力为0以下的敌方从者」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123211010 《强夺的隐者》
**PyAST**
```
card 123211010 "强夺的隐者" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:rally >= 7:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900211040
                option 2:
                    add_to_hand 1 #900211050
                option 3:
                    add_to_hand 1 #900211060
                option 4:
                    add_to_hand 1 #900211070
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900211040
                option 2:
                    add_to_hand 1 #900211050
                option 3:
                    add_to_hand 1 #900211060
                option 4:
                    add_to_hand 1 #900211070
            counter pp by 2
        else:
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900211040
                option 2:
                    add_to_hand 1 #900211050
                option 3:
                    add_to_hand 1 #900211060
                option 4:
                    add_to_hand 1 #900211070
            counter pp by 1
```
**真实效果**
皇室护卫随从，3费 2/3。入场曲：若协作≥7，从4种财宝卡中随机增加2张到手牌中并回复2点PP；否则随机增加1张并回复1点PP。
**原文描述**
入场曲 由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡片到手牌中。回复自己的PP 1点。协作 7； 由原本的1张，转变为2种上述卡片各1张。由原本的回复1点转变为回复2点。
**结论**
通过

---

### 123211020 《强袭盗贼》
**PyAST**
```
card 123211020 "强袭盗贼" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    strike:
        add_to_hand 1 #900211050
```
**真实效果**
皇室护卫随从，2费 3/1，突进。攻击时，增加1张#900211050（黄金之杯）到手牌中。
**原文描述**
突进 / 攻击时 增加1张黄金之杯卡片到手牌中。
**结论**
通过

---

### 123211030 《企鹅卫兵》
**PyAST**
```
card 123211030 "企鹅卫兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=3):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900211280
        if ctr:rally >= 5:
            buff $self +2/+2
```
**真实效果**
皇室护卫随从，1费 1/1，守护。入场曲：增加1张#900211280（机动二轮车）到手牌中；如果协作≥5，自身获得+2/+2。
**原文描述**
守护 / 入场曲 增加1张坚韧之盾卡片到手牌中。协作 5； 获得+2/+2效果。
**结论**
通过

---

### 123214010 《炮击齐发》
**PyAST**
```
card 123214010 "炮击齐发" (Spell, clan=皇室护卫, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $a
        deal 10 damage to $a
        if ctr:rally >= 10:
            deal 10 damage to opponent:board<Follower> other Random(1)
```
**真实效果**
皇室护卫法术，4费。指定1个敌方随从给予10点伤害；如果协作≥10，随机给予1个其他敌方随从10点伤害。
**原文描述**
给予1个敌方的从者10点伤害。 / 协作 10； 随机给予1个敌方的其他从者10点伤害。
**结论**
通过

---

### 123221010 《驭剑战将》
**PyAST**
```
card 123221010 "驭剑战将" (Follower, clan=皇室护卫, cost=5, atk=4, life=4, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900211030):
        modes Random(pick=1):
            option 1:
                buff $trigger +1/+1
            option 2:
                grant_keyword ward to $trigger
    fanfare:
        repeat 4 times:
            summon 1 #900211030
```
**真实效果**
皇室护卫随从，5费 4/4。每当#900211030（铁甲骑士）进入自己的战场时，随机给予其+1/+1或守护。入场曲：召唤4个#900211030（铁甲骑士）到战场上。
**原文描述**
每当骑士进入自己的战场时，由「给予该从者+1/+1效果」及「给予该从者守护 效果」之中，随机发动1种能力。 / 入场曲 召唤4个骑士到战场上。
**结论**
通过

---

### 123221020 《战乱勇士》
**PyAST**
```
card 123221020 "战乱勇士" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
皇室护卫随从，6费 5/5。入场曲：指定1个敌方随从破坏，并抽取2张卡牌。
**原文描述**
入场曲 破坏1个敌方的从者。抽取2张卡片。
**结论**
通过

---

### 123221030 《空绝的崇拜者》
**PyAST**
```
card 123221030 "空绝的崇拜者" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=3):
    on_play on(self:hand<Card> All where has trait 财宝):
        evolve $self
    on_evolve on(self:board<Follower> other All):
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
```
**真实效果**
皇室护卫随从，1费 1/1。每当自己使用「财宝」卡牌时，使自身进化。每当自己的其他随从进化时，随机增加1张财宝卡到手牌中。
**原文描述**
当自己使用财宝卡时，使这个从者进化。 / 自己的回合中，当自己的其他从者进化时，由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 123224010 《斩刀战技》
**PyAST**
```
card 123224010 "斩刀战技" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play [enhance(3)]:
        if ctr:pp_at_play >= 3:
            deal 6 damage to opponent:board<Follower> Random(1)
        else:
            if count(self:board<Follower> All where is Evolved) > 0:
                repeat 2 times:
                    deal 3 damage to opponent:board<Follower> Random(1)
            else:
                deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
皇室护卫法术，1费（爆能强化 3）。若以爆能强化3使用则随机给予1个敌方随从6点伤害；否则若自己场上有已进化随从则随机给予1个敌方随从3点伤害（2次），若无则1次。
**原文描述**
随机给予1个敌方的从者3点伤害。 / 如果自己的战场上有进化后的从者，则会由原本的1个转变为2个。 / 爆能强化 3； 由原本的3点伤害转变为6点伤害。
**结论**
通过

---

### 123231010 《阔刃熟习者》
**PyAST**
```
card 123231010 "阔刃熟习者" (Follower, clan=皇室护卫, cost=7, atk=4, life=4, rarity=3):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [storm]
```
**真实效果**
皇室护卫随从，7费 4/4，疾驰。自己的回合中，每当自己的随从进化时，自身费用-1。
**原文描述**
自己的回合中，当自己的从者进化时，使自己手牌中的这张卡片消费-1。 / ---------- / 疾驰
**结论**
通过

---

### 123231020 《亚森·罗萍》
**PyAST**
```
card 123231020 "亚森·罗萍" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=3):
    keywords: [ambush]
    fanfare:
        add_to_hand 1 #900211070
        if ctr:rally >= 15 and ctr:ep@opp >= 1:
            counter ep on opponent:leader by -1
            recover_ep 1
```
**真实效果**
皇室护卫随从，2费 2/1，潜行。入场曲：增加1张#900211070（黄金首饰）到手牌中；如果协作≥15且敌方EP≥1，使敌方EP-1并回复自己1点EP。
**原文描述**
潜行 / 入场曲 增加1张黄金首饰卡片到手牌中。协作 15； 如果敌方剩余的EP为1以上，则会消费敌方的EP 1点，并回复自己的EP 1点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 123234010 《精炼的空绝》
**PyAST**
```
card 123234010 "精炼的空绝" (Spell, clan=皇室护卫, cost=1, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        if ctr:fuse_count >= 4:
            deal 4 damage to $t
            restore 4 life to self:leader
        else:
            deal 2 damage to $t
```
**真实效果**
皇室护卫法术，1费。指定1个敌方随从；如果融合次数≥4则给予4点伤害并回复自己主战者4点生命值，否则给予2点伤害。
**原文描述**
给予1个敌方的从者2点伤害。 / 如果自己在这场对战中融合 或已使用的财宝卡张数（不包含本卡片）合计为4张以上，则会由原本的2点伤害转变为4点伤害。回复自己的主战者4点生命值。
**结论**
通过

---

### 123241010 《失落武士·景光》
**PyAST**
```
card 123241010 "失落武士·景光" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=4):
    on_enter on($self):
        if ctr:rally >= 10:
            evolve $self
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #123241010
                lose_this_ability
```
**真实效果**
皇室护卫随从，3费 2/2。进入战场时，如果协作≥10，使自身进化。谢幕曲：给予自己主战者「下个自己的回合开始时，召唤1个#123241010（失落武士·景光）到战场上（仅限1次）」。
**原文描述**
进入战场时，如果自己的协作 为10以上（不包含此从者），则会使这个从者进化。 / 谢幕曲 给予自己的主战者「下下个自己的回合开始时，召唤1个失落武士·景光到战场上。而后失去此能力」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123241020 《空绝篡夺·欧克托莉斯》
**PyAST**
```
card 123241020 "空绝篡夺·欧克托莉斯" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        steal_last_words from $selected
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900211040
            option 2:
                add_to_hand 1 #900211050
            option 3:
                add_to_hand 1 #900211060
            option 4:
                add_to_hand 1 #900211070
        if ctr:rally >= 8:
            grant_keyword free_evolve to $self
```
**真实效果**
皇室护卫随从，3费 3/3。入场曲：指定1个敌方随从夺取其谢幕曲，随机增加1张财宝卡到手牌中；如果协作≥8，自身获得「不消费进化点即可进化」。
**原文描述**
入场曲 指定1个敌方的从者。如果该从者拥有谢幕曲 效果，则会使这个从者拥有相同的谢幕曲 效果。（攻击时 、守护 、疾驰 、必杀 、吸血 、突进 、交战时 效果也同样适用） / 入场曲 由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加1张卡片到手牌中。协作 8； 获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 123244010 《火枪手的誓言》
**PyAST**
```
card 123244010 "火枪手的誓言" (Spell, clan=皇室护卫, cost=5, rarity=4):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #900241080
            summon 1 #900241090
            summon 1 #900241100
            summon 1 #900241110
            if ctr:ep >= 2:
                evolve self:board<Follower> All where (base_card_id==900241080 or base_card_id==900241090 or base_card_id==900241100 or base_card_id==900241110)
        else:
            modes Choose(pick=2):
                option 1:
                    summon 1 #900241080
                option 2:
                    summon 1 #900241090
                option 3:
                    summon 1 #900241100
                option 4:
                    summon 1 #900241110
```
**真实效果**
皇室护卫法术，5费（爆能强化 8）。默认抉择2个火枪手召唤到战场上；若以爆能强化8使用则全部4个火枪手各召唤1个到战场上，且如果自己EP≥2则使其全部进化。
**原文描述**
·阿拉密斯 / ·波尔多斯 / ·阿多斯 / ·达达尼昂 / 使2个命运抉择 所指定的从者进入战场。 / 爆能强化 8； 由原本的命运抉择 转变为各召唤1个到战场上。如果自己剩余的EP为2以上，则会使其全数进化。
**结论**
通过

---

### 123311010 《真实的隐者》
**PyAST**
```
card 123311010 "真实的隐者" (Follower, clan=巫师, cost=5, atk=1, life=1, rarity=1):
    fanfare:
        draw 2
        counter pp by 3
```
**真实效果**
巫师随从，5费 1/1。入场曲：抽取2张卡牌，回复自己3点PP。
**原文描述**
入场曲 抽取2张卡片。回复自己的PP 3点。
**结论**
通过

---

### 123311020 《冰结魔兽》
**PyAST**
```
card 123311020 "冰结魔兽" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=1):
    accelerate #123311020 (cost=1):
        on_play:
            pay earth_sigil(1):
                summon 1 #900311030
    fanfare:
        pay earth_sigil(1):
            summon 2 #900311030
            grant_keyword rush to self:board<Follower> All where base_card_id==900311030
```
**真实效果**
巫师随从，5费 3/3，激奏 1（土之秘术 1）：召唤1个#900311030（守护者巨像）到战场上。入场曲（土之秘术 1）：召唤2个#900311030（守护者巨像）到战场上，并给予自己全体守护者巨像突进。
**原文描述**
激奏 1； 土之秘术 召唤1个守护者巨像到战场上。 / ---------- / 入场曲 土之秘术 召唤2个守护者巨像到战场上。给予上述从者突进 效果。
**结论**
通过

---

### 123314010 《折射魔力》
**PyAST**
```
card 123314010 "折射魔力" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        draw 2
        if ctr:leader_damaged_last_turn > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
巫师法术，3费。抽取2张卡牌；如果上个回合自己主战者受到过伤害，随机给予1个敌方随从3点伤害。
**原文描述**
抽取2张卡片。 / 如果上个敌方的回合中自己的主战者已受到伤害，则会随机给予1个敌方的从者3点伤害。
**结论**
通过

---

### 123314020 《冰冻暴风》
**PyAST**
```
card 123314020 "冰冻暴风" (Spell, clan=巫师, cost=8, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
巫师法术，8费。魔力增幅时费用-1。使用时给予敌方全体随从3点伤害。
**原文描述**
魔力增幅 消费-1 / 给予敌方的从者全体3点伤害。
**结论**
通过

---

### 123321010 《扫帚魔女》
**PyAST**
```
card 123321010 "扫帚魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                draw 2
        else:
            pay earth_sigil(1):
                draw 1
    last_words:
        summon 1 #900311120
```
**真实效果**
巫师随从，2费 2/2。入场曲：若自己场上土之印≥2则消费2个抽2张，否则消费1个抽1张。谢幕曲：召唤1个#900311120（大地之魔片）到战场上。
**原文描述**
入场曲 土之秘术 抽取1张卡片。土之秘术 2； 由原本的1张转变为2张。 / 谢幕曲 召唤1个大地之魔片到战场上。
**结论**
通过

---

### 123321020 《卷轴魔法师》
**PyAST**
```
card 123321020 "卷轴魔法师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:deck<Card> All) <= 20:
            add_to_hand 2 #900311080
            pay earth_sigil(1):
                summon 1 #900311120
                summon 2 #900311120
        else:
            add_to_hand 1 #900311080
            summon 1 #900311120
```
**真实效果**
巫师随从，4费 3/3。入场曲：若自己牌堆剩余张数≤20，增加2张#900311080（真理的术式）到手牌中，土之秘术1：召唤3个#900311120（大地之魔片）到战场上；否则增加1张#900311080并召唤1个#900311120。
**原文描述**
入场曲 增加1张真理的术式卡片到手牌中。使自己战场上的蓄积 +1。如果自己牌堆中的卡片张数为20以下，则会由原本的1张转变为2张。由原本的+1转变为+2。
**结论**
通过

---

### 123321030 《绝尽的崇拜者》
**PyAST**
```
card 123321030 "绝尽的崇拜者" (Follower, clan=巫师, cost=3, atk=0, life=2, rarity=3):
    keywords: [rush]
    on_play on(self:leader):
        buff $self +1/+1
```
**真实效果**
巫师随从，3费 0/2，突进。每当自己使用卡牌时，自身获得+1/+1。
**原文描述**
突进 / 每当自己使用卡片时，获得+1/+1效果。
**结论**
通过

---

### 123324010 《阴阳秘法》
**PyAST**
```
card 123324010 "阴阳秘法" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        select self:hand<Card> Choose(1) where has state HasOnSpellboost
        spellboost $selected by 1
```
**真实效果**
巫师法术，1费。指定1张自己手牌中带有魔力增幅效果的卡牌，使其发动1次魔力增幅。
**原文描述**
使1张自己手牌中「有魔力增幅 效果的卡片」发动1次魔力增幅。
**结论**
通过

---

### 123331010 《强欲魔女》
**PyAST**
```
card 123331010 "强欲魔女" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    keywords: [drain]
    fanfare:
        summon 1 #900311120
```
**真实效果**
巫师随从，2费 2/2，吸血。入场曲：召唤1个#900311120（大地之魔片）到战场上。
**原文描述**
吸血 / 入场曲 召唤1个大地之魔片到战场上。
**结论**
通过

---

### 123331020 《酸蚀巨像》
**PyAST**
```
card 123331020 "酸蚀巨像" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:earth_sigil >= 3:
            pay earth_sigil(3):
                deal 6 damage to opponent:leader
        else:
            if ctr:earth_sigil >= 2:
                pay earth_sigil(2):
                    deal 4 damage to opponent:leader
            else:
                pay earth_sigil(1):
                    deal 2 damage to opponent:leader
```
**真实效果**
巫师随从，3费 3/3。入场曲：根据自己场上土之印数量消费1/2/3个土之印，分别给予敌方主战者2/4/6点伤害。
**原文描述**
入场曲 土之秘术 给予敌方的主战者2点伤害。 / 土之秘术 2； 由原本的2点伤害转变为4点伤害。 / 土之秘术 3； 由原本的4点伤害转变为6点伤害。
**结论**
通过

---

### 123334010 《解放的绝尽》
**PyAST**
```
card 123334010 "解放的绝尽" (Spell, clan=巫师, cost=6, rarity=3):
    on_play:
        counter pp by 3
        tutor self:deck<Follower> sort=Cost-desc Random(1) where has clan 巫师
        if prop:Cost($created) >= 9:
            reduce_cost $created by 2
```
**真实效果**
巫师法术，6费。回复自己3点PP，随机将1张费用最高的巫师随从卡从自己的牌堆抽取到手牌中，如果其费用≥9则使其费用-2。
**原文描述**
回复自己的PP 3点。 / 随机将1张消费最高的巫师从者卡，由自己的牌堆抽取到手牌中。如果该卡片的消费为9以上，则会使其-2。
**结论**
通过

---

### 123341010 《五行宗师·久苑》
**PyAST**
```
card 123341010 "五行宗师·久苑" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        if ctr:spellboost >= 15:
            counter pp by 4
            summon 1 #900341110
            summon 1 #900311120
        else:
            if ctr:spellboost >= 10:
                counter pp by 4
                summon 1 #900311100
                summon 1 #900311120
            else:
                if ctr:spellboost >= 5:
                    counter pp by 2
                    summon 1 #900311100
                    summon 1 #900311090
```
**真实效果**
巫师随从，5费 4/4。入场曲：根据魔力增幅次数（5/10/15以上）回复2/4/4点PP并召唤对应的式神到战场上。
**原文描述**
入场曲 如果这张卡片的魔力增幅 次数为5次以上，则会回复自己的PP 2点。召唤1个式神·暴鬼与1个式神·小纸人到战场上。 / 如果为10次以上，则会由原本的回复2点转变为回复4点。由原本的式神·小纸人转变为召唤式神·天后到战场上。 / 如果为15次以上，则会由原本的式神·暴鬼转变为召唤式神·贵人到战场上。
**结论**
通过

---

### 123341020 《睿智的神鸟》
**PyAST**
```
card 123341020 "睿智的神鸟" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    accelerate #123341020 (cost=1):
        on_play:
            restore 2 life to self:leader
            draw 1
    fanfare [enhance(3)]:
        repeat 2 times:
            deal 2 damage to opponent:board<Follower> Random(1)
        if ctr:pp_at_play >= 3:
            select self:hand Random(1)
            discard $selected
```
**真实效果**
巫师随从，2费 2/2，激奏 1：回复自己主战者2点生命值并抽取1张卡牌。入场曲（爆能强化 3）：随机给予1个敌方随从2点伤害（2次）；若以爆能强化3使用，随机舍弃1张自己的手牌。
**原文描述**
激奏 1； 回复自己的主战者2点生命值。抽取1张卡片。 / ---------- / 入场曲 随机给予2个敌方的从者2点伤害。 / 爆能强化 3； 随机舍弃1张自己的手牌。
**结论**
通过

---

### 123341030 《绝尽真实·莱欧》
**PyAST**
```
card 123341030 "绝尽真实·莱欧" (Follower, clan=巫师, cost=9, atk=9, life=9, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        reveal $self
        add_to_hand 1 #900341120
    fanfare:
        set_cost self:deck<Card> All to 1
```
**真实效果**
巫师随从，9费 9/9。从牌堆抽到自身时，公开自身并增加1张#900341120（绝尽的真理）到手牌中。入场曲：使自己牌堆中全部卡牌费用转变为1。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，则会公开该卡片，并增加1张绝尽的伪证卡片到手牌中。 / ---------- / 入场曲 使自己牌堆中的全部卡片消费转变为1。
**结论**
通过

---

### 123411010 《侮蔑的隐者》
**PyAST**
```
card 123411010 "侮蔑的隐者" (Follower, clan=龙, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    on_damaged on($self):
        if prop:Life($self) > 0:
            draw 1
```
**真实效果**
龙族随从，2费 1/3，守护。当自身受到伤害且生命值＞0时，抽取1张卡牌。
**原文描述**
守护 / 如果这个从者受到伤害后仍未被破坏，则会抽取1张卡片。
**结论**
通过

---

### 123411020 《新手龙骑士》
**PyAST**
```
card 123411020 "新手龙骑士" (Follower, clan=龙, cost=3, atk=1, life=3, rarity=1):
    fanfare:
        if overflow:
            summon 1 #900411010
        else:
            summon 1 #900411030
```
**真实效果**
龙族随从，3费 1/3。入场曲：若觉醒状态已发动则召唤1个#900411010（飞龙）到战场上，否则召唤1个#900411030（龙族幼崽）。
**原文描述**
入场曲 召唤1只炽炎幼龙到战场上。如果觉醒 状态已发动，则会由原本的炽炎幼龙转变为召唤飞龙到战场上。
**结论**
通过

---

### 123411030 《深海触手》
**PyAST**
```
card 123411030 "深海触手" (Follower, clan=龙, cost=4, atk=3, life=5, rarity=1):
    fanfare:
        if overflow:
            evolve $self
```
**真实效果**
龙族随从，4费 3/5。入场曲：如果觉醒状态已发动，使自身进化。
**原文描述**
入场曲 如果觉醒 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 123414010 《猎龙砍击》
**PyAST**
```
card 123414010 "猎龙砍击" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
        if overflow:
            add_to_hand 2 #900411020
        else:
            add_to_hand 1 #900411020
```
**真实效果**
龙族法术，1费。指定敌方主战者或1个敌方随从给予1点伤害；若觉醒状态已发动则增加2张#900411020（炽热吐息）到手牌中，否则增加1张。
**原文描述**
给予敌方的主战者或1个敌方的从者1点伤害。 / 增加1张龙之爪击卡片到手牌中。如果觉醒 状态已发动，则会由原本的1张转变为2张。
**结论**
通过

---

### 123421010 《风之龙人》
**PyAST**
```
card 123421010 "风之龙人" (Follower, clan=龙, cost=2, atk=3, life=1, rarity=2):
    strike:
        restore 2 life to self:leader
    fanfare:
        if prop:Life($self) >= 3:
            grant_keyword storm to $self
```
**真实效果**
龙族随从，2费 3/1。攻击时，回复自己主战者2点生命值。入场曲：如果自身生命值≥3，自身获得疾驰。
**原文描述**
攻击时 回复自己的主战者2点生命值。 / 入场曲 如果这个从者的生命值为3以上，则会获得疾驰 效果。
**结论**
通过

---

### 123421020 《迷你龙》
**PyAST**
```
card 123421020 "迷你龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            deal 4 damage to self:board<Follower> other All
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 1 damage to self:board<Follower> other All
            deal 1 damage to opponent:board<Follower> All
```
**真实效果**
龙族随从，2费 2/2。入场曲（爆能强化 5）：若以爆能强化5使用则给予双方战场上其他全体随从4点伤害，否则给予1点伤害。
**原文描述**
入场曲 给予其他的从者全体1点伤害。 / 爆能强化 5； 由原本的1点伤害转变为4点伤害。
**结论**
通过

---

### 123421030 《烈绝的崇拜者》
**PyAST**
```
card 123421030 "烈绝的崇拜者" (Follower, clan=龙, cost=1, atk=1, life=2, rarity=3):
    on_damaged turn=Self max=1 on($self):
        if prop:Life($self) > 0:
            deal 2 damage to opponent:leader
    fanfare:
        if overflow:
            select self:board<Follower> other Choose(1)
            deal 1 damage to $selected
            deal 1 damage to $self
```
**真实效果**
龙族随从，1费 1/2。自己的回合中，当自身受到伤害且生命值＞0时（每回合限1次），给予敌方主战者2点伤害。入场曲：如果觉醒状态已发动，指定1个自己的其他随从，给予该随从与自身各1点伤害。
**原文描述**
如果这个从者受到伤害后仍未被破坏，则会给予敌方的主战者2点伤害，此效果每个回合仅限发动1次。 / 入场曲 如果觉醒 状态已发动，则会给予1个其他的从者1点伤害。给予这个从者1点伤害。
**结论**
通过

---

### 123424010 《银冰飞雪》
**PyAST**
```
card 123424010 "银冰飞雪" (Spell, clan=龙, cost=3, rarity=4):
    on_play:
        select opponent:board<Follower> sort=EnterOrder topN=1
        deal 4 damage to $selected
        select opponent:board<Follower> sort=EnterOrder topN=1
        deal 3 damage to $selected
        select opponent:board<Follower> sort=EnterOrder topN=1
        deal 2 damage to $selected
        select opponent:board<Follower> sort=EnterOrder topN=1
        deal 1 damage to $selected
        if overflow:
            draw 1
```
**真实效果**
龙族法术，3费。依敌方随从进入战场的顺序，依次对最先进入的随从给予4、3、2、1点伤害；如果觉醒状态已发动，抽取1张卡牌。
**原文描述**
给予最先进入敌方战场的从者4点伤害。继该从者之后，给予下一个进入敌方战场的从者3点伤害。继该从者之后，给予下一个进入敌方战场的从者2点伤害。继该从者之后，给予下一个进入敌方战场的从者1点伤害。 / 如果觉醒 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 123431010 《惩治的人鱼》
**PyAST**
```
card 123431010 "惩治的人鱼" (Follower, clan=龙, cost=7, atk=3, life=3, rarity=3):
    accelerate #123431010 (cost=4):
        on_play:
            buff self:deck<Follower> All where has clan 龙 +0/+1
            summon 2 #900411040
    fanfare:
        if prop:Life($self) >= 5:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 龙 and prop:Cost == 4)
            invoke_ability OnPlay on $created
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 龙 and prop:Cost == 2)
            invoke_ability OnPlay on $created
```
**真实效果**
龙族随从，7费 3/3，激奏 4：给予自己牌堆中全体龙族随从卡+0/+1，并召唤2个#900411040（虎鲸）到战场上。入场曲：如果自身生命值≥5，从自己的牌堆中随机将费用为4与费用为2的龙族随从卡各1张召唤到战场上，并使其入场曲能力发动1次。
**原文描述**
激奏 4； 给予自己牌堆中全部的龙族从者卡+0/+1效果。召唤2只虎鲸到战场上。 / ---------- / 入场曲 如果这个从者的生命值为5以上，则会随机将1张消费为4的龙族从者卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。随机将1张消费为2的龙族从者卡，由自己的牌堆召唤到战场上。如果该卡片拥有入场曲 能力（命运抉择 与指定对象的能力除外），则使其发动1次。
**结论**
通过

---

### 123431020 《龙威佣兵》
**PyAST**
```
card 123431020 "龙威佣兵" (Follower, clan=龙, cost=9, atk=6, life=8, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900441230
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900441240
```
**真实效果**
龙族随从，9费 6/8，守护。入场曲：召唤1个#900441230（大天龙）到战场上，并给予自己主战者「自己的回合开始时，召唤1个#900441240（大天龙）到战场上」。
**原文描述**
守护 / 入场曲 召唤1只地狱火魔龙到战场上。这场对战中，给予自己的主战者「自己的回合开始时，召唤1只风暴巨龙到战场上」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123434010 《炽火的烈绝》
**PyAST**
```
card 123434010 "炽火的烈绝" (Spell, clan=龙, cost=1, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) -> $t
        grant_ability to $t:
            on_damaged on($self):
                if prop:Life($self) > 0:
                    draw 1
        deal 1 damage to $t
```
**真实效果**
龙族法术，1费。指定1个自己的随从，给予其「当自身受到伤害且生命值＞0时，抽取1张卡牌」，并给予该随从1点伤害。
**原文描述**
给予1个自己的从者「如果这个从者受到伤害后仍未被破坏，则会抽取1张卡片」效果。 / 给予该从者1点伤害。
**结论**
通过

---

### 123441010 《冻雪冰心·菲琳》
**PyAST**
```
card 123441010 "冻雪冰心·菲琳" (Follower, clan=龙, cost=2, atk=1, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        if overflow:
            modify_cost opponent:hand<Card> All by 1 [dur=UntilStartOfOwnTurn]
```
**真实效果**
龙族随从，2费 1/2，必杀。入场曲：指定1个敌方随从给予1点伤害；如果觉醒状态已发动，直到自己下个回合开始为止使敌方手牌中全部卡牌费用+1。
**原文描述**
必杀 / 入场曲 给予1个敌方的从者1点伤害。如果觉醒 状态已发动，则到下个自己的回合开始为止，使敌方手牌中的全部卡片消费+1。
**结论**
通过

---

### 123441020 《繁荣的宝石龙》
**PyAST**
```
card 123441020 "繁荣的宝石龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        grant_ability to self:leader:
            on_play turn=Self max=1 on(self:hand<Card> All):
                if ctr:max_pp >= 10:
                    counter pp by 2
```
**真实效果**
龙族随从，6费 5/5，守护。入场曲：指定1个敌方随从或护符破坏，并给予自己主战者「自己的回合中，当自己使用卡牌时（每回合限1次），如果自己PP最大值≥10，回复自己2点PP」。
**原文描述**
守护 / 入场曲 破坏1个敌方的从者或1个敌方的护符。这场对战中，给予自己的主战者「当自己使用卡片时，如果自己的PP最大值已为10，则会回复自己的PP 2点，此效果每个自己的回合仅限发动1次」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123441030 《烈绝侮蔑·嘉鲁蜜儿》
**PyAST**
```
card 123441030 "烈绝侮蔑·嘉鲁蜜儿" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        add_to_hand 1 #900441210
        if ctr:max_pp >= 10:
            add_to_hand 1 #900441220
```
**真实效果**
龙族随从，5费 5/5。入场曲：增加1张#900441210（烈绝的咆哮）到手牌中；如果自己PP最大值≥10，再增加1张#900441220（侮蔑的霸威）到手牌中。
**原文描述**
入场曲 增加1张侮蔑的炎爪卡片到手牌中。如果自己的PP最大值为10，则会额外再增加1张烈绝的灭牙卡片到手牌中。
**结论**
通过

---

### 123511010 《沉默的隐者》
**PyAST**
```
card 123511010 "沉默的隐者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=1):
    on_attack turn=Opponent on(opponent:board<Follower> All where (has storm or has rush)):
        debuff $trigger -2/-0
    fanfare [enhance(6)]:
        buff $self +2/+2
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
死灵术士随从，3费 3/3。敌方回合中，每当带有疾驰或突进的敌方随从攻击时，给予该随从-2/-0。入场曲（爆能强化 6）：自身获得+2/+2，并指定1个敌方随从破坏。
**原文描述**
在敌方的回合中，当「有疾驰 或突进 效果的敌方从者」进行攻击时，给予该从者-2/-0效果。 / 入场曲 爆能强化 6； 获得+2/+2效果。破坏1个敌方的从者。
**结论**
通过

---

### 123511020 《冥府召唤者》
**PyAST**
```
card 123511020 "冥府召唤者" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=1):
    accelerate #123511020 (cost=2):
        on_play:
            summon 2 #900511010
    fanfare:
        summon 1 #900511050
        summon 1 #900511060
```
**真实效果**
死灵术士随从，5费 4/5，激奏 2：召唤2个#900511010（骸骨士兵）到战场上。入场曲：召唤1个#900511050（僵尸）与1个#900511060（巫妖）到战场上。
**原文描述**
激奏 2； 召唤2个骷髅士兵到战场上。 / ---------- / 入场曲 召唤1只骸骨虫与1只骸骨兽到战场上。
**结论**
通过

---

### 123511030 《坎卜斯》
**PyAST**
```
card 123511030 "坎卜斯" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=1):
    accelerate #123511030 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            draw 1
            deal 1 damage to opponent:leader
            gain_shadows 2
    fanfare:
        pass
    last_words:
        destroy opponent:board<Follower> Random(1)
        draw 1
        deal 1 damage to opponent:leader
        gain_shadows 2
```
**真实效果**
死灵术士随从，8费 4/4，激奏 1：指定1个自己的随从破坏，抽取1张卡牌，给予敌方主战者1点伤害，自己的墓场+2。谢幕曲：随机破坏1个敌方随从，抽取1张卡牌，给予敌方主战者1点伤害，自己的墓场+2。
**原文描述**
激奏 1； 破坏1个自己的从者。抽取1张卡片。给予敌方的主战者1点伤害。自己的墓场+2。 / ---------- / 入场曲 谢幕曲 随机破坏1个敌方的从者。抽取1张卡片。给予敌方的主战者1点伤害。自己的墓场+2。
**结论**
通过

---

### 123514010 《灵体入侵》
**PyAST**
```
card 123514010 "灵体入侵" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        summon 1 #900511020
        pay shadow(6):
            evolve $created
```
**真实效果**
死灵术士法术，1费。召唤1个#900511020（怨灵）到战场上；死灵术 6：使其进化。
**原文描述**
召唤1个怨灵到战场上。 / 死灵术 6； 使该从者进化。
**结论**
通过

---

### 123521010 《虚空之船》
**PyAST**
```
card 123521010 "虚空之船" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=2):
    keywords: [free_evolve]
```
**真实效果**
死灵术士随从，4费 3/3，不消费进化点即可进化。
**原文描述**
不消费EP即可进化。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 123521020 《骸骨狂热者》
**PyAST**
```
card 123521020 "骸骨狂热者" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(7)]:
        pay shadow(2):
            summon 1 #900511010
        if ctr:pp_at_play >= 7:
            buff self:board<Follower> All where base_card_id==900511010 +5/+5
            grant_keyword ward to self:board<Follower> All where base_card_id==900511010
            buff $self +5/+5
            grant_keyword ward to $self
```
**真实效果**
死灵术士随从，1费 1/1。入场曲（爆能强化 7）：死灵术 2：召唤1个#900511010（骸骨士兵）到战场上；若以爆能强化7使用，给予自己全体骸骨士兵与自身+5/+5与守护。
**原文描述**
入场曲 死灵术 2； 召唤1个骷髅士兵到战场上。 / 入场曲 爆能强化 7； 给予该从者及这个从者+5/+5与守护 效果。
**结论**
通过

---

### 123521030 《绝叫的崇拜者》
**PyAST**
```
card 123521030 "绝叫的崇拜者" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=3):
    accelerate #123521030 (cost=2):
        on_play:
            reanimate(3)
    fanfare:
        reanimate(3)
        reanimate(3)
```
**真实效果**
死灵术士随从，6费 3/3，激奏 2：发动亡者召还 3。入场曲：发动2次亡者召还 3。
**原文描述**
激奏 2； 亡者召还 3 / ---------- / 入场曲 亡者召还 3、亡者召还 3
**结论**
通过

---

### 123524010 《殄灭宴》
**PyAST**
```
card 123524010 "殄灭宴" (Spell, clan=死灵术士, cost=3, rarity=2):
    on_play:
        summon 2 #900511040
```
**真实效果**
死灵术士法术，3费。召唤2个#900511040（幽灵）到战场上。
**原文描述**
召唤2只一尾狐到战场上。
**结论**
通过

---

### 123531010 《诛魂的猫死神》
**PyAST**
```
card 123531010 "诛魂的猫死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) > 0 and count(opponent:board<Follower> All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            select opponent:board<Follower> Choose(1)
            destroy $selected
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
入场曲 破坏1个自己的其他从者。破坏1个敌方的从者。（有2个可指定的从者时才会发动） / 谢幕曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值。
**结论**
通过

---

### 123531020 《食魂者》
**PyAST**
```
card 123531020 "食魂者" (Follower, clan=死灵术士, cost=9, atk=6, life=6, rarity=3):
    crystallize #123531020 (cost=2):
        countdown(8)
        on_necromancy turn=Self on(self:leader):
            advance_countdown $self by 1
        turn_end turn=Self:
            gain_shadows 1
        last_words:
            summon 1 #123531020
    on_enter on($self):
        destroy opponent:board<Follower> Random(2)
    keywords: [bane]
    on_destroy turn=Self max=10 on(opponent:board<Follower> All):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 9费）。
**原文描述**
结晶 2； 倒数 8 / 自己的回合中，当自己发动死灵术 时，使这个护符减少1回合倒数。 / 自己的回合结束时，自己的墓场+1。 / 谢幕曲 召唤1个食魂者到战场上。 / ---------- / 进入战场时，随机破坏2个敌方的从者。 / 必杀 / 每当敌方的从者被破坏时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。1回合内的上限为10次。
**结论**
通过

---

### 123534010 《怨仇的绝叫》
**PyAST**
```
card 123534010 "怨仇的绝叫" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play:
        select any:board<Follower> Choose(1)
        if exists(self:board<Follower> All where not other than $selected):
            trigger_last_words $selected
        else:
            silence $selected
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
指定1个战场上的从者。 / 如果指定的是敌方的从者，则会使其失去所有能力（攻击力/生命值的效果不受影响）。 / 如果指定的是自己的从者，并且该从者拥有谢幕曲 能力，则使其发动1次。
**结论**
通过

---

### 123541010 《惊骇盛宴·吟雪》
**PyAST**
```
card 123541010 "惊骇盛宴·吟雪" (Follower, clan=死灵术士, cost=5, atk=1, life=3, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_attack on(self:board<Follower> All where base_card_id==900511040):
        buff $trigger +2/+0
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            destroy self:board<Follower> other All
            evolve $self
        else:
            if ctr:shadow >= 9:
                pay shadow(9):
                    repeat 4 times:
                        summon 1 #900511040
            else:
                summon 2 #900511040
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 5费）。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 当自己的一尾狐进行攻击时，给予该从者+2/+0效果。 / 入场曲 召唤2只一尾狐到战场上。死灵术 9； 由原本的2只转变为4只。 / 入场曲 爆能强化 9； 破坏全部自己的其他从者。使这个从者进化。
**结论**
通过

---

### 123541020 《混沌的死物》
**PyAST**
```
card 123541020 "混沌的死物" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=4):
    accelerate #123541020 (cost=1):
        on_play:
            summon 1 #123541020
            destroy self:board<Follower> All where base_card_id==123541020
    keywords: [rush, ward]
    fanfare:
        summon 1 #123541020
    last_words:
        modes Random(pick=1):
            option 1:
                recover_ep 1
            option 2:
                draw 2
            option 3:
                deal 3 damage to opponent:leader
            option 4:
                restore 4 life to self:leader
            option 5:
                deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。
**原文描述**
激奏 1； 召唤1个混沌的死物到战场上。破坏该从者。 / ---------- / 突进 / 守护 / 入场曲 召唤1个混沌的死物到战场上。 / 谢幕曲 由「回复自己的EP 1点」、「抽取2张卡片」、「给予敌方的主战者3点伤害」、「回复自己的主战者4点生命值」、「随机给予1个敌方的从者5点伤害」之中，随机发动1种能力。
**结论**
通过

---

### 123541030 《绝叫沉默·鲁鲁纳伊》
**PyAST**
```
card 123541030 "绝叫沉默·鲁鲁纳伊" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=4):
    keywords: [rush]
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==123541030)
        buff $self +ctr:X/+0
        if ctr:X >= 10:
            deal 3 damage to opponent:leader
            banish opponent:board<Follower> Random(1)
            banish $self
    last_words:
        add_to_hand 1 #900511310
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
突进 / 入场曲 获得+X/+0效果。X为「本次对战中自己已被破坏的绝叫沉默·鲁鲁纳伊数」。如果X为10以上，则会给予敌方的主战者3点伤害。使随机1个敌方的从者与这个从者消失。 / 谢幕曲 增加1张绝叫的扩散卡片到手牌中。
**结论**
通过

---

### 123611010 《狂欲的隐者》
**PyAST**
```
card 123611010 "狂欲的隐者" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [ambush]
    strike:
        if ctr:wrath >= 7:
            buff $self +2/+2
        else:
            deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
潜行 / 攻击时 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会获得+2/+2效果。
**结论**
通过

---

### 123611020 《怪腕魔剑士》
**PyAST**
```
card 123611020 "怪腕魔剑士" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=1):
    keywords: [rush]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
突进 / 入场曲 如果复仇 状态已发动，则会获得+2/+2效果，并破坏1个敌方的从者。
**结论**
通过

---

### 123611030 《偏执恶魔》
**PyAST**
```
card 123611030 "偏执恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=3, rarity=1):
    crystallize #123611030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #123611030
    keywords: [rush]
    fanfare:
        deal 2 damage to opponent:leader
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 5费）。
**原文描述**
结晶 2； 倒数 2 / 谢幕曲 召唤1个偏执恶魔到战场上。 / ---------- / 突进 / 入场曲 给予敌方的主战者2点伤害。回复自己的主战者2点生命值。
**结论**
通过

---

### 123614010 《恶德的传播》
**PyAST**
```
card 123614010 "恶德的传播" (Spell, clan=吸血鬼, cost=2, rarity=1):
    on_play:
        if is Vengeance(self:leader):
            summon 1 #900611160
            grant_keyword bane to $created
            summon 2 #900611010
            grant_keyword bane to self:board<Follower> All where base_card_id==900611010
        else:
            modes Random(pick=1):
                option 1:
                    summon 1 #900611160
                option 2:
                    summon 2 #900611010
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
由「召唤1个恶魔到战场上」及「召唤2只丛林蝙蝠到战场上」之中，随机发动1种能力。 / 如果复仇 状态已发动，则会由原本的随机发动1种转变为每种能力各发动1次。给予上述从者必杀 效果。
**结论**
通过

---

### 123621010 《棘刺吸血鬼》
**PyAST**
```
card 123621010 "棘刺吸血鬼" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:hand Choose(2)
        discard $selected
        draw 1
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
入场曲 舍弃2张自己的手牌。抽取1张卡片。下个自己的回合开始时，抽取1张卡片。
**结论**
通过

---

### 123621020 《邪恶黑狮》
**PyAST**
```
card 123621020 "邪恶黑狮" (Follower, clan=吸血鬼, cost=4, atk=2, life=3, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
入场曲 给予自己的主战者1点伤害。给予1个敌方的从者3点伤害。
**结论**
通过

---

### 123621030 《爱绝的崇拜者》
**PyAST**
```
card 123621030 "爱绝的崇拜者" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        deal 1 damage to self:leader
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            buff $self +1/+1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
入场曲 给予自己的主战者1点伤害。如果渴望 状态已发动，则会获得+1/+1效果。
**结论**
通过

---

### 123624010 《赤红仁义》
**PyAST**
```
card 123624010 "赤红仁义" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        draw 1
        if ctr:evolve_count >= 5:
            deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
给予1个敌方的从者3点伤害。抽取1张卡片。 / 如果「这场对战中，自己的从者进化的次数」为5次以上，则会额外再给予敌方的主战者3点伤害。
**结论**
通过

---

### 123631010 《迦梨》
**PyAST**
```
card 123631010 "迦梨" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 如果渴望 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 123631020 《沉醉的大恶魔》
**PyAST**
```
card 123631020 "沉醉的大恶魔" (Follower, clan=吸血鬼, cost=10, atk=7, life=7, rarity=3):
    accelerate #123631020 (cost=1):
        on_play:
            spawn 1 #123631020 to Deck
            draw 1
    accelerate #123631020 (cost=4):
        on_play:
            counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 123631020)
            if ctr:X >= 2:
                deal 4 damage to opponent:board<Follower> All
                deal 4 damage to opponent:leader
            else:
                deal 4 damage to opponent:board<Follower> Random(1)
    accelerate #123631020 (cost=7):
        on_play:
            restore 7 life to self:leader
            counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 123631020)
            if ctr:X >= 4:
                summon 2 #123631020
    keywords: [storm]
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 10费）。
**原文描述**
激奏 1； 增加1张沉醉的大恶魔卡片到牌堆中。抽取1张卡片。 / ---------- / 激奏 4； 随机给予1个敌方的从者4点伤害。如果X为2以上，则会由原本的1个，转变为给予敌方的主战者与敌方的从者全体。X为「自己在这场对战中以沉醉的大恶魔发动激奏 的次数（不包含本卡片）」。 / ---------- / 激奏 7； 回复自己的主战者7点生命值。如果X为4以上，则会额外再召唤2个沉醉的大恶魔到战场上。X为「自己在这场对战中以沉醉的大恶魔发动激奏 的次数（不包含本卡片）」。 / ---------- / 疾驰
**结论**
通过

---

### 123634010 《憎恶的爱绝》
**PyAST**
```
card 123634010 "憎恶的爱绝" (Spell, clan=吸血鬼, cost=1, rarity=3):
    on_play:
        select self:board<Follower> Choose(1) where has clan 吸血鬼
        grant_keyword drain to $selected
        deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
给予1个自己的吸血鬼从者吸血 效果。 / 给予自己的主战者1点伤害。
**结论**
通过

---

### 123641010 《血艳领主·夕月》
**PyAST**
```
card 123641010 "血艳领主·夕月" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        if ctr:evolve_count >= 5:
            destroy opponent:board<Follower> Random(2)
            draw 2
        else:
            if ctr:evolve_count >= 3:
                destroy opponent:board<Follower> Random(1)
                draw 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
入场曲 如果「这场对战中，自己的从者进化的次数」为3次以上，则会破坏1个敌方的从者。抽取1张卡片。 / 如果为5次以上，则会由原本的1个转变为2个。由原本的1张转变为2张。
**结论**
通过

---

### 123641020 《永远的惨痛》
**PyAST**
```
card 123641020 "永远的惨痛" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    keywords: [storm, bane, ward]
    strike:
        grant_ability to self:leader [dur=UntilStartOfOwnTurn]:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
疾驰 / 必杀 / 守护 / 攻击时 到下个自己的回合开始为止，给予自己的主战者「受到的伤害如果为4以上，则会转变为3」效果。
**结论**
通过

---

### 123641030 《爱绝狂欲·瓦娜蕾格》
**PyAST**
```
card 123641030 "爱绝狂欲·瓦娜蕾格" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=4):
    keywords: [storm]
    fanfare:
        add_to_hand 1 #900641210
        if ctr:wrath >= 7:
            buff $self +2/+2
    last_words:
        if ctr:wrath >= 7:
            spawn 7 #900641220 to Deck
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
疾驰 / 入场曲 增加1张爱绝的飞翔卡片到手牌中。如果狂乱 状态已发动，则会获得+2/+2效果。 / 谢幕曲 如果狂乱 状态已发动，则会增加7张没有谢幕曲 能力的爱绝奸淫·瓦娜蕾格卡片到牌堆中。
**结论**
通过

---

### 123711010 《安息的隐者》
**PyAST**
```
card 123711010 "安息的隐者" (Follower, clan=主教, cost=2, atk=1, life=4, rarity=1):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            deal 1 damage to opponent:board<Follower> Random(1)
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
自己的回合结束时，如果这个从者为未攻击状态，则会随机给予1个敌方的从者1点伤害。 / 入场曲 爆能强化 5； 使这个从者进化。
**结论**
通过

---

### 123711020 《神殿的治愈师》
**PyAST**
```
card 123711020 "神殿的治愈师" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
            draw 2
        else:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
守护 / 入场曲 抽取1张卡片。如果「这场对战中，被破坏时拥有守护 效果的自己的从者」为5个以上，则会由原本的1张转变为2张。
**结论**
通过

---

### 123711030 《医官鸟》
**PyAST**
```
card 123711030 "医官鸟" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    crystallize #123711030 (cost=2):
        countdown(2)
        last_words:
            summon 1 #123711030
    keywords: [rush]
    on_healed turn=Self on(self:leader):
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
结晶 2； 倒数 2 / 谢幕曲 召唤1只医官鸟到战场上。 / ---------- / 突进 / 自己的回合中，当「回复自己的主战者或自己的从者（或是两者同时）」能力发动时，获得疾驰 效果。
**结论**
通过

---

### 123713010 《神圣的法槌》
**PyAST**
```
card 123713010 "神圣的法槌" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(2)
    fanfare:
        banish opponent:board<Follower> Random(1) where prop:Life <= 3
        restore 1 life to self:leader
    last_words:
        banish opponent:board<Follower> Random(1) where prop:Life <= 3
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
倒数 2 / 入场曲 谢幕曲 随机使1个「生命值为3以下的敌方从者」消失。回复自己的主战者1点生命值。
**结论**
通过

---

### 123721010 《熟练的翼战士》
**PyAST**
```
card 123721010 "熟练的翼战士" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    keywords: [ward]
    last_words:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
守护 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 123721020 《破冰的圣兽》
**PyAST**
```
card 123721020 "破冰的圣兽" (Follower, clan=主教, cost=8, atk=5, life=8, rarity=2):
    accelerate #123721020 (cost=1):
        on_play:
            restore 3 life to self:leader
    keywords: [rush, ward]
    strike:
        restore 3 life to self:leader
        restore 3 life to self:board<Follower> All
    fanfare:
        summon 1 #123721020
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
激奏 1； 回复自己的主战者3点生命值。 / ---------- / 突进 / 守护 / 攻击时 回复自己的主战者与自己的从者全体3点生命值。 / 入场曲 召唤1个破冰的圣兽到战场上。
**结论**
通过

---

### 123721030 《绝望的崇拜者》
**PyAST**
```
card 123721030 "绝望的崇拜者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
自己的回合结束时，如果这个从者为未攻击状态，则会给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 123723010 《背理盾·捷诺》
**PyAST**
```
card 123723010 "背理盾·捷诺" (Amulet, clan=主教, cost=2, rarity=3):
    countdown(1)
    fanfare:
        summon 1 #900711160
        grant_keyword untouchable to $created
    last_words:
        summon 1 #900711160
        grant_keyword untouchable to $created
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
倒数 1 / 入场曲 谢幕曲 召唤1个圣骑兵到战场上。给予该从者「敌方的能力无法指定此卡片」效果。
**结论**
通过

---

### 123731010 《受诅咒的双翼·希萝》
**PyAST**
```
card 123731010 "受诅咒的双翼·希萝" (Follower, clan=主教, cost=8, atk=4, life=5, rarity=3):
    on_destroy turn=Self on(self:board<Follower> All where has ward):
        reduce_cost $self by 1
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Follower> All where has ward)
        deal ctr:X damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
每当自己「有守护 效果的从者」被破坏时，使自己手牌中的这张卡片消费-1。 / ---------- / 守护 / 入场曲 给予敌方的从者全体与「自己战场上有守护 效果的从者数」等量的伤害。
**结论**
通过

---

### 123731020 《独角兽战士》
**PyAST**
```
card 123731020 "独角兽战士" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=3):
    on_healed turn=Self max=10 on(self:leader):
        buff self:board<Follower> All +1/+1
        grant_keyword rush to self:board<Follower> All
    fanfare:
        add_to_hand 1 #900711390
        set_cost self:hand<Card> All where base_card_id==900711390 to 1
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
自己的回合中，每当发动「回复自己的主战者或自己的从者（或是两者同时）」能力时，给予自己的从者全体+1/+1与突进 效果。1回合内的上限为10次。 / 入场曲 增加1张独角兽卡片到手牌中，并使其消费转变为1。
**结论**
通过

---

### 123733010 《悠久的绝望》
**PyAST**
```
card 123733010 "悠久的绝望" (Amulet, clan=主教, cost=3, rarity=3):
    countdown(3)
    turn_end turn=Self:
        if count(self:board<Follower> All where has state AttackedThisTurn) == 0:
            restore 2 life to self:leader
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
倒数 3 / 自己的回合结束时，如果自己的战场上没有已攻击状态的从者，则会回复自己的主战者2点生命值。抽取1张卡片。
**结论**
通过

---

### 123741010 《光璨圣骑士·维尔伯特》
**PyAST**
```
card 123741010 "光璨圣骑士·维尔伯特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 10:
            buff $self +1/+3
            summon 1 #900711160
            destroy opponent:board<Follower> Random(1)
            grant_ability to self:leader:
                turn_end turn=Self:
                    deal count(self:board<Follower> All where has ward) damage to opponent:leader
        else:
            if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
                buff $self +1/+3
                summon 1 #900711160
                destroy opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
守护 / 入场曲 如果「这场对战中，被破坏时拥有守护 效果的自己的从者」为5个以上，则会获得+1/+3效果。召唤1个圣骑兵到战场上。破坏1个敌方的从者。如果为10个以上，则会在这场对战中，额外再给予自己的主战者「自己的回合结束时，给予敌方的主战者与「自己战场上有守护 效果的从者数」等量的伤害」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 123741020 《贝勒罗芬》
**PyAST**
```
card 123741020 "贝勒罗芬" (Follower, clan=主教, cost=4, atk=4, life=3, rarity=4):
    turn_end turn=Self:
        restore 1 life to self:leader
        restore 1 life to self:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
自己的回合结束时，回复自己的主战者与自己的从者全体1点生命值。
**结论**
通过

---

### 123741030 《绝望安息·玛文》
**PyAST**
```
card 123741030 "绝望安息·玛文" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=4):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            counter X on $self = count(self:board<Follower> other All)
            destroy self:board<Follower> other All
            if ctr:X >= 4:
                add_to_hand 1 #900711380
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
自己的回合结束时，如果这个从者为未攻击状态，则会破坏全部其他的从者。这个从者所破坏的从者如果为4个以上，则会增加1张绝望的奔流卡片到手牌中。
**结论**
通过

---

### 123811010 《破坏的隐者》
**PyAST**
```
card 123811010 "破坏的隐者" (Follower, clan=复仇者, cost=5, atk=5, life=5, rarity=1):
    keywords: [cannot_destroy]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            destroy self:board<Follower> Random(2)
            destroy opponent:board<Follower> Random(2)
        else:
            destroy self:board<Follower> Random(1)
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者） / 入场曲 随机破坏1个自己的从者与1个敌方的从者。 / 爆能强化 8； 由原本的1个转变为2个。
**结论**
通过

---

### 123811020 《少女人偶》
**PyAST**
```
card 123811020 "少女人偶" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811280
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
谢幕曲 增加1张改良型·悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 123811030 《机械分析器》
**PyAST**
```
card 123811030 "机械分析器" (Follower, clan=复仇者, cost=4, atk=4, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
    last_words:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
入场曲 如果共鸣 状态已发动，则会获得突进 效果。 / 谢幕曲 抽取2张卡片。
**结论**
通过

---

### 123814010 《发现机体》
**PyAST**
```
card 123814010 "发现机体" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        summon 1 #900811040
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 123814010) >= 1:
            grant_keyword rush to $created
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
召唤1个解析的创造物到战场上。 / 自己在这场对战中如果已经使用其他的发现机体卡片，则会给予该从者突进 效果。
**结论**
通过

---

### 123821010 《矮人技师》
**PyAST**
```
card 123821010 "矮人技师" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900821010
            option 2:
                add_to_hand 1 #900821020
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
·人偶手术 / ·人偶房 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 123821020 《光炮鸟》
**PyAST**
```
card 123821020 "光炮鸟" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
入场曲 给予随机1个敌方的从者与敌方的主战者各2点伤害。此行动将进行1次。如果本次对战中自己已被破坏的从者数为10个以上，则会由原本的1次转变为2次。
**结论**
通过

---

### 123821030 《奏绝的崇拜者》
**PyAST**
```
card 123821030 "奏绝的崇拜者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 复仇者
        spawn_copy 1 of $selected to Hand
        destroy $selected
        select self:board<Amulet> Choose(1) where has clan 复仇者
        spawn_copy 1 of $selected to Hand
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 破坏1个自己的其他复仇者从者。增加1张与之同名的从者卡到手牌中。 / 入场曲 破坏1个自己不具倒数 效果的复仇者护符。增加1张与之同名的护符卡到手牌中。
**结论**
通过

---

### 123824010 《突破音速》
**PyAST**
```
card 123824010 "突破音速" (Spell, clan=复仇者, cost=0, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has clan 复仇者 -> $t
        grant_keyword rush to $t
        if has trait 创造物($t):
            grant_keyword free_evolve to $t
```
**真实效果**
已逐卡阅读 PyAST（复仇者 0费）。
**原文描述**
给予1个自己的复仇者从者突进 效果。 / 如果该从者为创造物从者，则会额外再给予「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 123831010 《不祥的人偶师》
**PyAST**
```
card 123831010 "不祥的人偶师" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=3):
    on_destroy on(self:board<Follower> other All):
        debuff opponent:board<Follower> Random(1) -1/-1
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
每当自己的其他从者被破坏时，随机给予1个敌方的从者-1/-1效果。 / 入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 123831020 《喷射炮手》
**PyAST**
```
card 123831020 "喷射炮手" (Follower, clan=复仇者, cost=4, atk=2, life=4, rarity=3):
    keywords: [storm]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            grant_keyword max_attacks_per_turn(3) to $self
        else:
            if ctr:pp_at_play >= 6:
                grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
疾驰 / 入场曲 爆能强化 6； 获得「1回合中可进行2次攻击」效果。 / 爆能强化 8； 由原本的「2次」转变为获得「1回合中可进行3次攻击」效果。
**结论**
通过

---

### 123834010 《重返的奏绝》
**PyAST**
```
card 123834010 "重返的奏绝" (Spell, clan=复仇者, cost=1, rarity=3):
    on_play:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where base_card_id == prop:BaseCardId($buried)
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 3
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 4
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
如果葬送 已发动，则会使1张与之同名的从者卡加入自己的手牌中。 / 随后，如果本次对战中自己已被破坏的从者数为10个以上，则会增加与「本次对战中自己已被破坏且消费为3、4的从者」同名的从者卡各1张到手牌中。（如果相同消费的从者为复数时，则会在其中随机选择）
**结论**
通过

---

### 123841010 《宇宙之翼·洛菈米亚》
**PyAST**
```
card 123841010 "宇宙之翼·洛菈米亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=4):
    keywords: [rush]
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            deal 4 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
突进 / 入场曲 如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会给予敌方的从者全体4点伤害。
**结论**
通过

---

### 123841020 《时空掌握者》
**PyAST**
```
card 123841020 "时空掌握者" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        set_cost $self to rand(2,10)
        reveal $self
    fanfare:
        set_stats $self to prop:Cost($self)/prop:Cost($self)
        modes Random(pick=1):
            option 1:
                grant_keyword ward to $self
            option 2:
                grant_keyword storm to $self
            option 3:
                grant_keyword bane to $self
            option 4:
                grant_keyword free_evolve to $self
            option 5:
                restore 4 life to self:leader
            option 6:
                counter pp by 2
            option 7:
                deal 3 damage to self:board<Follower> other All
                deal 3 damage to opponent:board<Follower> All
            option 8:
                deal 2 damage to opponent:leader
            option 9:
                destroy opponent:board<Follower> Random(1)
            option 10:
                draw 2
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
自己的回合中，当这张卡片由自己的牌堆抽取到手牌中时，使这张卡片的消费转变为指定数值，该数值由2至10之中随机选出，并公开此卡片。 / ---------- / 入场曲 使攻击力/生命值转变为X/X。X为「这张卡片的消费」。 / 入场曲 由「获得守护 效果」、「获得疾驰 效果」、「获得必杀 效果」、「获得不消费EP即可进化效果」、「回复自己的主战者4点生命值」、「回复自己的PP 2点」、「给予其他从者全体3点伤害」、「给予敌方的主战者2点伤害」、「随机破坏1个敌方的从者」、「抽取2张卡片」之中，随机发动X种能力。
**结论**
通过

---

### 123841030 《奏绝破坏·里榭娜》
**PyAST**
```
card 123841030 "奏绝破坏·里榭娜" (Follower, clan=复仇者, cost=4, atk=2, life=4, rarity=4):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            add_to_hand 1 #900841310
            add_to_hand 1 #900841320
            add_to_hand 1 #900841330
        else:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #900841310
                option 2:
                    add_to_hand 1 #900841320
                option 3:
                    add_to_hand 1 #900841330
    keywords: [cannot_destroy]
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
·新约·白之章 / ·新约·黑之章 / ·奏绝的独唱 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。如果本次对战中自己已被破坏的从者数为10个以上，则会由原本的命运抉择 转变为各增加1张卡片到手牌中。 / ---------- / 无法被能力破坏。
**结论**
通过

---

### 112114010 《大自然的导引》
**PyAST**
```
card 112114010 "大自然的导引" (Spell, clan=精灵 cost=1, rarity=1, token):
    on_play:
        select self:hand<Follower> Choose(1)
        buff $selected +1/+1
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041200 《涸绝的甘露》
**PyAST**
```
card 900041200 "涸绝的甘露" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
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
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900111020 《妖精萤火》
**PyAST**
```
card 900111020 "妖精萤火" (Spell, clan=精灵 cost=0, rarity=1, token):
    on_play:
        add_to_hand 1 #900111010
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141130 《绝命的痛击》
**PyAST**
```
card 900141130 "绝命的痛击" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211030 《骑士》
**PyAST**
```
card 900211030 "骑士" (Follower, clan=皇室护卫 cost=1, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211040 《黄金短剑》
**PyAST**
```
card 900211040 "黄金短剑" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211050 《黄金之杯》
**PyAST**
```
card 900211050 "黄金之杯" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211060 《黄金之靴》
**PyAST**
```
card 900211060 "黄金之靴" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword rush to $selected
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211070 《黄金首饰》
**PyAST**
```
card 900211070 "黄金首饰" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        restore 2 life to self:leader
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211280 《坚韧之盾》
**PyAST**
```
card 900211280 "坚韧之盾" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword ward to $selected
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241080 《阿拉密斯》
**PyAST**
```
card 900241080 "阿拉密斯" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241090 《波尔多斯》
**PyAST**
```
card 900241090 "波尔多斯" (Follower, clan=皇室护卫 cost=4, atk=4, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241100 《阿多斯》
**PyAST**
```
card 900241100 "阿多斯" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241110 《达达尼昂》
**PyAST**
```
card 900241110 "达达尼昂" (Follower, clan=皇室护卫 cost=4, atk=4, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [storm]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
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
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311080 《真理的术式》
**PyAST**
```
card 900311080 "真理的术式" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        spellboost self:hand All by 1
        draw 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311090 《式神·小纸人》
**PyAST**
```
card 900311090 "式神·小纸人" (Follower, clan=巫师 cost=2, atk=1, life=2, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311100 《式神·天后》
**PyAST**
```
card 900311100 "式神·天后" (Follower, clan=巫师 cost=3, atk=2, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311120 《大地之魔片》
**PyAST**
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341110 《式神·贵人》
**PyAST**
```
card 900341110 "式神·贵人" (Follower, clan=巫师 cost=6, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341120 《绝尽的伪证》
**PyAST**
```
card 900341120 "绝尽的伪证" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411010 《飞龙》
**PyAST**
```
card 900411010 "飞龙" (Follower, clan=龙 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411020 《龙之爪击》
**PyAST**
```
card 900411020 "龙之爪击" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411030 《炽炎幼龙》
**PyAST**
```
card 900411030 "炽炎幼龙" (Follower, clan=龙 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900411040 《虎鲸》
**PyAST**
```
card 900411040 "虎鲸" (Follower, clan=龙 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441210 《侮蔑的炎爪》
**PyAST**
```
card 900441210 "侮蔑的炎爪" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441220 《烈绝的灭牙》
**PyAST**
```
card 900441220 "烈绝的灭牙" (Spell, clan=龙 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441230 《地狱火魔龙》
**PyAST**
```
card 900441230 "地狱火魔龙" (Follower, clan=龙 cost=7, atk=7, life=7, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441240 《风暴巨龙》
**PyAST**
```
card 900441240 "风暴巨龙" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511010 《骷髅士兵》
**PyAST**
```
card 900511010 "骷髅士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511040 《一尾狐》
**PyAST**
```
card 900511040 "一尾狐" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511050 《骸骨虫》
**PyAST**
```
card 900511050 "骸骨虫" (Follower, clan=死灵术士 cost=3, atk=2, life=3, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511060 《骸骨兽》
**PyAST**
```
card 900511060 "骸骨兽" (Follower, clan=死灵术士 cost=3, atk=3, life=2, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511310 《绝叫的扩散》
**PyAST**
```
card 900511310 "绝叫的扩散" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611160 《恶魔》
**PyAST**
```
card 900611160 "恶魔" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641210 《爱绝的飞翔》
**PyAST**
```
card 900641210 "爱绝的飞翔" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        draw 1
        deal 1 damage to self:leader
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641220 《爱绝奸淫·瓦娜蕾格》
**PyAST**
```
card 900641220 "爱绝奸淫·瓦娜蕾格" (Follower, clan=吸血鬼 cost=2, atk=1, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711160 《圣骑兵》
**PyAST**
```
card 900711160 "圣骑兵" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711380 《绝望的奔流》
**PyAST**
```
card 900711380 "绝望的奔流" (Spell, clan=主教 cost=3, rarity=1, token):
    on_play:
        destroy opponent:board<Follower> All
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711390 《独角兽》
**PyAST**
```
card 900711390 "独角兽" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811280 《改良型·悬丝傀儡》
**PyAST**
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900821010 《人偶手术》
**PyAST**
```
card 900821010 "人偶手术" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900821020 《人偶房》
**PyAST**
```
card 900821020 "人偶房" (Amulet, clan=复仇者 cost=3, rarity=1, token):
    countdown(3)
    turn_end turn=Self:
        summon 1 #900811010
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841310 《新约·白之章》
**PyAST**
```
card 900841310 "新约·白之章" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        restore 5 life to self:leader
        restore 5 life to self:board<Follower> All
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841320 《新约·黑之章》
**PyAST**
```
card 900841320 "新约·黑之章" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841330 《奏绝的独唱》
**PyAST**
```
card 900841330 "奏绝的独唱" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
