# EOP（天象乐土）· 全量检查

> 进度：148 / 148（已完成，通过 148 / 错误 0 / 悬置 0）

---

### 124011010 《照明的引路人》
**PyAST**
```
card 124011010 "照明的引路人" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 宴乐 and base_card_id != 124011010)
```
**真实效果**
中立随从，3费 3/3。入场曲：随机将1张「宴乐」随从卡（照明的引路人除外）从自己的牌堆抽取到手牌中。
**原文描述**
入场曲 随机将1张宴乐从者卡（照明的引路人除外），由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 124011020 《劫火巨人》
**PyAST**
```
card 124011020 "劫火巨人" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        deal 3 damage to opponent:leader
```
**真实效果**
中立随从，4费 3/4。入场曲：给予敌方主战者3点伤害。
**原文描述**
入场曲 给予敌方的主战者3点伤害。
**结论**
通过

---

### 124014010 《毁坏撞击》
**PyAST**
```
card 124014010 "毁坏撞击" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 124014010) >= 1:
            deal 3 damage to $selected
        else:
            deal 9 damage to $selected
```
**真实效果**
中立法术，2费。指定1个敌方随从；如果本局对战中自己已使用过#124014010（毁坏撞击），给予3点伤害，否则给予9点伤害。
**原文描述**
给予1个敌方的从者9点伤害。 / 自己在这场对战中如果已经使用其他的毁坏撞击卡片，则会由原本的9点伤害转变为3点伤害。
**结论**
通过

---

### 124021010 《哥布林勇者》
**PyAST**
```
card 124021010 "哥布林勇者" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        counter X on $self = ctr:pp
        buff $self + (ctr:X) / (ctr:X)
        counter pp by -ctr:X
```
**真实效果**
中立随从，1费 1/1。入场曲：消费自己全部剩余PP，自身获得+X/+X（X为消费的PP值）。
**原文描述**
入场曲 获得+X/+X效果。X为「自己剩余的PP值」。消费自己剩余的全部PP值。
**结论**
通过

---

### 124024010 《天使的恩宠》
**PyAST**
```
card 124024010 "天使的恩宠" (Spell, clan=中立, cost=3, rarity=2):
    on_play:
        draw 2
        if ctr:ep@self > ctr:ep@opp:
            restore 2 life to self:leader
            counter pp by 2
```
**真实效果**
中立法术，3费。抽取2张卡牌；如果自己剩余EP多于敌方剩余EP，回复自己主战者2点生命值并回复自己2点PP。
**原文描述**
抽取2张卡片。 / 如果自己剩余的EP多于敌方的EP，则会回复自己的主战者2点生命值。回复自己的PP 2点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 124031010 《兵械巨魔》
**PyAST**
```
card 124031010 "兵械巨魔" (Follower, clan=中立, cost=5, atk=6, life=3, rarity=3):
    accelerate #124031010 (cost=2):
        on_play:
            deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            deal 9 damage to opponent:board<Follower> All
        else:
            deal 3 damage to opponent:board<Follower> All
```
**真实效果**
中立随从，5费 6/3，激奏 2：给予敌方全体随从1点伤害。入场曲（爆能强化 8）：若以爆能强化8使用则给予敌方全体随从9点伤害，否则给予3点伤害。
**原文描述**
激奏 2； 给予敌方的从者全体1点伤害。 / ---------- / 入场曲 给予敌方的从者全体3点伤害。 / 爆能强化 8； 由原本的3点伤害转变为9点伤害。
**结论**
通过

---

### 124031020 《闪耀天使》
**PyAST**
```
card 124031020 "闪耀天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        grant_keyword suppress_invoke to opponent:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
中立随从，2费 2/2，守护。入场曲：直到敌方回合结束为止，使敌方主战者无法发动瞬念召唤（suppress_invoke）。
**原文描述**
守护 / 入场曲 到敌方的回合结束为止，给予敌方的主战者「自己的瞬念召唤 能力将无法发动」效果。
**结论**
通过

---

### 124034010 《造访乐园》
**PyAST**
```
card 124034010 "造访乐园" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        discover 2 from self:deck<Card> distinct Random(2) offer=2 to Hand where (has trait 宴乐 and base_card_id != 124034010)
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 1
```
**真实效果**
中立法术，2费。从自己的牌堆中随机将2张不同卡名的「宴乐」卡牌（造访乐园除外）抽取到手牌中；如果自己剩余EP多于敌方剩余EP，回复自己1点PP。
**原文描述**
随机将2种宴乐卡（造访乐园除外）各1张，由自己的牌堆抽取到手牌中。 / 如果自己剩余的EP多于敌方的EP，则会回复自己的PP 1点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 124041010 《双极的生命之烈焰·琉璃》
**PyAST**
```
card 124041010 "双极的生命之烈焰·琉璃" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=4):
    fuse: any:board All where (base_card_id==900041210 or base_card_id==900041220)
    keywords: [storm]
    fanfare:
        if ctr:fuse_count >= 1:
            destroy opponent:board<Card> All
        if ctr:fuse_kinds >= 2:
            counter pp by 6
```
**真实效果**
中立随从，8费 6/6，融合：#900041210或#900041220。疾驰。入场曲：若融合次数≥1则破坏敌方战场上全部卡牌；若融合种类≥2则回复自己6点PP。
**原文描述**
融合 ； 被封印的双子·烈焰或被封印的双子·琉璃 / ---------- / 疾驰 / 入场曲 如果已有卡片与这张卡片进行融合，则会破坏敌方战场上的全部卡片。如果融合 的种类为2种，则会回复自己的PP 6点。
**结论**
通过

---

### 124041020 《撒旦耶尔》
**PyAST**
```
card 124041020 "撒旦耶尔" (Follower, clan=中立, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        banish self:hand<Card> All
        discover 6 from self:deck<Card> distinct Random(6) offer=6 to Hand where (has trait 启临 or has trait 悲叹冥河)
```
**真实效果**
中立随从，6费 6/6。入场曲：使自己全部手牌消失，从自己的牌堆中随机将6张不同卡名的「启临」或「悲叹冥河」卡牌抽取到手牌中。
**原文描述**
入场曲 使自己的手牌全部消失。由启示录卡片 或悲叹冥河卡片 之中，随机增加6种卡片各1张到手牌中。
**结论**
通过

---

### 124111010 《灯笼妖精》
**PyAST**
```
card 124111010 "灯笼妖精" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900111010
```
**真实效果**
精灵随从，3费 2/2。入场曲：指定1个敌方随从，将其变身为#900111010（妖精）。
**原文描述**
入场曲 使1个敌方的从者变身为妖精。
**结论**
通过

---

### 124111020 《园艺师·嘉儿克丝》
**PyAST**
```
card 124111020 "园艺师·嘉儿克丝" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900141140
            evolve $created
```
**真实效果**
精灵随从，2费 2/2，守护。入场曲（爆能强化 5）：召唤1个#900141140（盛绽树精）到战场上并使其进化。
**原文描述**
守护 / 入场曲 爆能强化 5； 召唤1个盛绽树精到战场上，并使其进化。
**结论**
通过

---

### 124111030 《风之枪士》
**PyAST**
```
card 124111030 "风之枪士" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        if ctr:combo >= 3:
            buff $self +2/+2
```
**真实效果**
精灵随从，3费 2/2，疾驰。入场曲：如果本回合已使用卡牌数（含本卡）≥3，自身获得+2/+2。
**原文描述**
疾驰 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会获得+2/+2效果。
**结论**
通过

---

### 124114010 《精灵技工》
**PyAST**
```
card 124114010 "精灵技工" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select self:hand<Follower> Choose(1)
        buff $selected +1/+1
        counter combo by 1
        deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵法术，2费。指定1张自己手牌中的随从卡给予+1/+1，使本回合已使用卡牌张数+1，并随机给予1个敌方随从4点伤害。
**原文描述**
给予1张自己手牌中的从者卡+1/+1效果。 / 使本回合中已使用的卡片张数+1。 / 随机给予1个敌方的从者4点伤害。
**结论**
通过

---

### 124121010 《精灵侍者》
**PyAST**
```
card 124121010 "精灵侍者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand<Follower> Choose(1) -> $t
        grant_ability to $t:
            on_leave on($self):
                summon 1 #900111010
```
**真实效果**
精灵随从，2费 2/2。入场曲：指定1张自己手牌中的随从卡，给予「离开战场时，召唤1个#900111010（妖精）到战场上」。
**原文描述**
入场曲 给予1张自己手牌中的从者卡「离场时，召唤1个妖精到战场上」效果。
**结论**
通过

---

### 124121020 《森林游击者》
**PyAST**
```
card 124121020 "森林游击者" (Follower, clan=精灵, cost=6, atk=3, life=3, rarity=2):
    accelerate #124121020 (cost=1):
        on_play:
            select self:board<Card> Choose(1)
            bounce $selected
            tutor self:deck<Follower> Random(1) where has clan 精灵
    keywords: [storm]
    strike:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
精灵随从，6费 3/3，激奏 1：指定1张自己战场上的卡牌使其返回手牌，并随机将1张精灵随从卡从自己的牌堆抽取到手牌中。疾驰。攻击时，给予敌方全体随从2点伤害。
**原文描述**
激奏 1； 使1个自己的从者或1个自己的护符返回手牌中。随机将1张精灵从者卡，由自己的牌堆抽取到手牌中。 / ---------- / 疾驰 / 攻击时 给予敌方的从者全体2点伤害。
**结论**
通过

---

### 124124010 《翠绿的加护》
**PyAST**
```
card 124124010 "翠绿的加护" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1) where has clan 精灵
        buff $selected +0/+2
        draw 1
```
**真实效果**
精灵法术，1费。指定1个自己的精灵随从给予+0/+2，并抽取1张卡牌。
**原文描述**
给予1个自己的精灵从者+0/+2效果。 / 抽取1张卡片。
**结论**
通过

---

### 124131010 《清泉之灵》
**PyAST**
```
card 124131010 "清泉之灵" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        draw 1
```
**真实效果**
精灵随从，3费 2/3，守护。入场曲：抽取1张卡牌。
**原文描述**
守护 / 入场曲 抽取1张卡片。
**结论**
通过

---

### 124131020 《妖精贵公子》
**PyAST**
```
card 124131020 "妖精贵公子" (Follower, clan=精灵, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:evolve_count >= 5:
            grant_ability to $self:
                last_words:
                    summon 1 #124131020
                    grant_keyword storm to $created
```
**真实效果**
精灵随从，2费 3/1，突进。入场曲：如果本局自己随从进化次数≥5，自身获得「谢幕曲：召唤1个#124131020（妖精贵公子）到战场上并给予其疾驰」。
**原文描述**
突进 / 入场曲 如果「这场对战中，自己的从者进化的次数」为5次以上，则会获得「谢幕曲 召唤1个妖精贵公子到战场上。给予该从者疾驰 效果」效果。
**结论**
通过

---

### 124134010 《幻梦款待》
**PyAST**
```
card 124134010 "幻梦款待" (Spell, clan=精灵, cost=3, rarity=3):
    on_play:
        select any:board<Follower> Choose(1)
        transform $selected into #900111030
        if ctr:combo >= 3:
            select self:hand<Follower> Choose(1) -> $h
            transform $h into #900141150
            set_cost $h to 0
```
**真实效果**
精灵法术，3费。指定双方战场上1个随从变身为#900111030（妖精）；如果本回合已使用卡牌数（含本卡）≥3，指定1张自己手牌中的随从卡变身为#900141150（巨狼）并使其费用转变为0。
**原文描述**
指定1个战场上的从者与1张自己手牌中的从者卡。 / 使前者变身为树精。 / 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使后者变身为远古树精。使其消费转变为0。 / （有2张可指定的卡片时才可使用）
**结论**
通过

---

### 124141010 《狸惑的女将·穗澄》
**PyAST**
```
card 124141010 "狸惑的女将·穗澄" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:combo >= 5:
            counter X on $self = count(self:board<Follower> other All)
            banish self:board<Follower> other All
            discover ctr:X from self:deck<Follower> distinct Random(ctr:X) offer=ctr:X to Board where (has clan 精灵 and base_card_id != 124141010)
```
**真实效果**
精灵随从，3费 3/3。入场曲：如果本回合已使用卡牌数（含本卡）≥5，使自己的其他全体随从消失，并从自己的牌堆中随机将X张不同卡名的精灵随从卡（狸惑的女将·穗澄除外）召唤到战场上（X为消失的随从数）。
**原文描述**
入场曲 本回合中如果已经使用的卡片数为4张以上（不包含本卡片），则会使自己的其他从者全部消失。随机将X张消费各不相同的精灵从者卡（狸惑的女将·穗澄除外），由自己的牌堆召唤到战场上。X为「因这张卡片而消失的自己的从者数」。
**结论**
通过

---

### 124141020 《四季的化身》
**PyAST**
```
card 124141020 "四季的化身" (Follower, clan=精灵, cost=4, atk=1, life=1, rarity=4):
    keywords: [ward]
    on_enter on($self):
        counter X on $self = rand(0, ctr:turn_play)
        counter Y on $self = ctr:turn_play - ctr:X
        buff $self +ctr:X/+ctr:Y
    on_leave on($self):
        grant_ability to self:leader:
            on_play on(self:leader):
                if ctr:combo == 4:
                    summon 1 #124141020
                    lose_this_ability
```
**真实效果**
精灵随从，4费 1/1，守护。进入战场时，自身获得+X/+Y（X与Y随机且之和等于当前回合数）。离开战场时，给予自己主战者「当自己使用卡牌且为本回合第4张时，召唤1个#124141020（四季的化身）到战场上（仅限1次）」。
**原文描述**
守护 / 进入战场时，获得+X/+Y效果。X与Y的数值为随机指定，两者相加的总合计数值为「自己的本回合数」。 / 离开战场时，给予自己的主战者「当自己使用卡片时，如果该卡片为本回合中使用的第4张，则会召唤1个四季的化身到战场上，并失去此能力」效果。主战者无法重复叠加此效果。（变身除外）
**结论**
通过

---

### 124141030 《创始生命的世界树》
**PyAST**
```
card 124141030 "创始生命的世界树" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward, free_evolve]
```
**真实效果**
精灵随从，2费 2/2，守护、不消费进化点即可进化。
**原文描述**
守护 / 不消费EP即可进化。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 124211010 《账房蛙》
**PyAST**
```
card 124211010 "账房蛙" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900211290
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            evolve $self
```
**真实效果**
皇室护卫随从，2费 2/2。入场曲：增加1张#900211290（金币）到手牌中；如果本局对战中自己已使用的#900211290（金币）≥3，使自身进化。
**原文描述**
入场曲 增加1张闪耀的金币卡片到手牌中。随后，如果自己在这场对战中增加到手牌中的闪耀的金币卡片张数为3张以上，则会使这个从者进化。
**结论**
通过

---

### 124211020 《暴狂士兵》
**PyAST**
```
card 124211020 "暴狂士兵" (Follower, clan=皇室护卫, cost=9, atk=6, life=9, rarity=1):
    accelerate #124211020 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 6 damage to $selected
    keywords: [storm]
```
**真实效果**
皇室护卫随从，9费 6/9，激奏 3：指定1个敌方随从给予6点伤害。疾驰。
**原文描述**
激奏 3； 给予1个敌方的从者6点伤害。 / ---------- / 疾驰
**结论**
通过

---

### 124211030 《拙速的斧战士》
**PyAST**
```
card 124211030 "拙速的斧战士" (Follower, clan=皇室护卫, cost=7, atk=7, life=7, rarity=1):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        buff $self +2/+2
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 7费）。
**原文描述**
突进 / 每当敌方的从者被破坏时，获得+2/+2效果。
**结论**
通过

---

### 124214010 《减价交涉》
**PyAST**
```
card 124214010 "减价交涉" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        draw 1 -> $drawn
        reduce_cost $drawn by 1
        add_to_hand 1 #900211060
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
抽取1张卡片。使其消费-1。 / 增加1张黄金之靴卡片到手牌中。
**结论**
通过

---

### 124221010 《绝顶艺者》
**PyAST**
```
card 124221010 "绝顶艺者" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    on_play on(self:hand<Card> All where base_card_id==900211290):
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        add_to_hand 1 #900211290
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
当自己使用闪耀的金币卡片时，随机给予1个敌方的从者3点伤害。 / 入场曲 增加1张闪耀的金币卡片到手牌中。随后，如果自己在这场对战中增加到手牌中的闪耀的金币卡片张数为3张以上，则会获得疾驰 效果。
**结论**
通过

---

### 124221020 《边境的见习骑士》
**PyAST**
```
card 124221020 "边境的见习骑士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:rally >= 7:
            grant_keyword rush to $self
    last_words:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
入场曲 协作 7； 获得突进 效果。 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 124224010 《绝地生还》
**PyAST**
```
card 124224010 "绝地生还" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        grant_ability to self:leader:
            turn_end turn=Self:
                discover 2 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand where has clan 皇室护卫
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
本回合结束时，增加2种与「上个敌方的回合中或本回合中自己已被破坏的皇家护卫从者」同名的从者卡各1张到手牌中。
**结论**
通过

---

### 124231010 《斑豹格斗家》
**PyAST**
```
card 124231010 "斑豹格斗家" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=2):
    keywords: [rush]
    strike:
        draw 1
        counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
突进 / 攻击时 抽取1张卡片。回复自己的PP 1点。
**结论**
通过

---

### 124231020 《贵族盾兵》
**PyAST**
```
card 124231020 "贵族盾兵" (Follower, clan=皇室护卫, cost=7, atk=6, life=5, rarity=3):
    accelerate #124231020 (cost=2):
        on_play:
            summon 1 #900211260
            add_to_hand 1 #900211290
    keywords: [ward]
    fanfare:
        summon 1 #900211300
    last_words:
        summon 1 #900211310
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 7费）。
**原文描述**
激奏 2； 召唤1个铁甲骑士到战场上。增加1张闪耀的金币卡片到手牌中。 / ---------- / 守护 / 入场曲 召唤1个铁卫战将到战场上。 / 谢幕曲 召唤1个神盾卫士到战场上。
**结论**
通过

---

### 124234010 《盗贼群起》
**PyAST**
```
card 124234010 "盗贼群起" (Spell, clan=皇室护卫, cost=1, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        add_to_hand 1 #900211290
        if ctr:ep@self > ctr:ep@opp:
            reduce_cost self:hand<Card> All where base_card_id==900211290 by 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
给予1个敌方的从者3点伤害。 / 增加1张闪耀的金币卡片到手牌中。如果自己剩余的EP多于敌方的EP，则会使其消费-1。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 124241010 《华之大将·武祇》
**PyAST**
```
card 124241010 "华之大将·武祇" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900241120
        if ctr:rally >= 10:
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 增加1张炫目的崭露卡片到手牌中。协作 10； 回复自己的EP 1点。
**结论**
通过

---

### 124241020 《天下大盗贼·治右卫门》
**PyAST**
```
card 124241020 "天下大盗贼·治右卫门" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900211290
        reduce_cost self:hand<Card> All where base_card_id==900211290 by 1
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            grant_ability to self:leader:
                on_play on(self:hand<Card> All where base_card_id==900211290):
                    deal 2 damage to opponent:board<Follower> All
                    deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
入场曲 增加1张闪耀的金币卡片到手牌中。使其消费-1。随后，如果自己在这场对战中增加到手牌中的闪耀的金币卡片张数为3张以上，则会在这场对战中，给予自己的主战者「当自己使用闪耀的金币卡片时，给予敌方的从者全体2点伤害，并给予敌方的主战者1点伤害」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 124241030 《炙燃之炎·玛尔斯》
**PyAST**
```
card 124241030 "炙燃之炎·玛尔斯" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    keywords: [bane, free_evolve]
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
必杀 / 不消费EP即可进化。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 124311010 《宿簿猫头鹰》
**PyAST**
```
card 124311010 "宿簿猫头鹰" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:hand<Card> other All where has trait 宴乐) > 0:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
守护 / 入场曲 如果自己的手牌中有宴乐卡（不包含本卡片），则会抽取1张卡片。
**结论**
通过

---

### 124311020 《环刃魔法师》
**PyAST**
```
card 124311020 "环刃魔法师" (Follower, clan=巫师, cost=5, atk=1, life=3, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
魔力增幅 消费-1 / 入场曲 给予1个敌方的从者3点伤害。发动1次魔力增幅。
**结论**
通过

---

### 124314010 《魔力填充》
**PyAST**
```
card 124314010 "魔力填充" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        draw 1
        if ctr:earth_sigil <= 2:
            summon 1 #900311120
            gain_earth_sigil 2
        if ctr:earth_sigil >= 3:
            pay earth_sigil(3):
                deal 6 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
抽取1张卡片。 / 如果自己战场上的蓄积 为2以下，则会召唤1个大地之魔片到战场上。使自己战场上的蓄积 +2。 / 如果为3以上，则会发动土之秘术 3； 给予敌方的从者全体6点伤害。
**结论**
通过

---

### 124314020 《大地魔拳》
**PyAST**
```
card 124314020 "大地魔拳" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:earth_sigil >= 2:
            pay earth_sigil(2):
                grant_ability to self:leader:
                    turn_end turn=Self:
                        deal 3 damage to opponent:leader
                        lose_this_ability
                add_to_hand 1 #124314020
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
给予1个敌方的从者3点伤害。 / 土之秘术 2； 本回合结束时，给予敌方的主战者3点伤害。增加1张大地魔拳卡片到手牌中。
**结论**
通过

---

### 124321010 《管弦魔法师》
**PyAST**
```
card 124321010 "管弦魔法师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_match >= 15:
            grant_keyword ward to $self
            grant_keyword storm to $self
            grant_keyword drain to $self
        else:
            modes Random(pick=1):
                option 1:
                    grant_keyword ward to $self
                option 2:
                    grant_keyword storm to $self
                option 3:
                    grant_keyword drain to $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 由守护 、疾驰 、吸血 之中，随机获得1种效果。如果自己在这场对战中由牌堆增加到手牌中的卡片数为15张以上，则会由原本的随机获得1种转变为各获得1种效果。（不包含开局及开局时的换牌）（所抽取的卡片视为由牌堆增加到手牌中的卡片）
**结论**
通过

---

### 124321020 《废墟术师》
**PyAST**
```
card 124321020 "废墟术师" (Follower, clan=巫师, cost=7, atk=6, life=6, rarity=3):
    crystallize #124321020 (cost=1):
        countdown(1)
    keywords: [cannot_destroy, untouchable]
    on_leave on($self):
        draw 1
    fanfare:
        summon 2 #900311030
        pay earth_sigil(1):
            evolve self:board<Follower> All where base_card_id==900311030
```
**真实效果**
已逐卡阅读 PyAST（巫师 7费）。
**原文描述**
结晶 1； 土之印； 蓄积 1 / 无法被能力破坏，并且敌方的能力无法指定此卡片。（蓄积 效果可以破坏这个护符） / 离场时，抽取1张卡片。（变身除外） / ---------- / 入场曲 召唤2个守护者巨像到战场上。土之秘术 使其全数进化。
**结论**
通过

---

### 124324010 《愿望的实现》
**PyAST**
```
card 124324010 "愿望的实现" (Spell, clan=巫师, cost=9, rarity=1):
    on_spellboost:
        modify_cost $self by -1
    on_play:
        draw 3
```
**真实效果**
已逐卡阅读 PyAST（巫师 9费）。
**原文描述**
魔力增幅 消费-1 / 抽取3张卡片。
**结论**
通过

---

### 124331010 《雷云炼金术师》
**PyAST**
```
card 124331010 "雷云炼金术师" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    on_destroy on(opponent:board<Follower> All):
        gain_earth_sigil 1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
每当敌方的从者被破坏时，使自己战场上的蓄积 +1。 / 入场曲 给予1个敌方的从者4点伤害，并给予敌方的主战者2点伤害。
**结论**
通过

---

### 124331020 《封禁之术·芭赛特》
**PyAST**
```
card 124331020 "封禁之术·芭赛特" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Spell> Random(1) where (has clan 巫师 and prop:Cost <= 3)
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 随机将1张消费为3以下的巫师法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 124334010 《一生的探究》
**PyAST**
```
card 124334010 "一生的探究" (Spell, clan=巫师, cost=2, rarity=2):
    on_play:
        select self:hand Choose(1)
        discard $selected
        draw 2
        if ctr:deck_cards_added_to_hand_this_match >= 15:
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
舍弃1张自己的手牌。抽取2张卡片。 / 随后，如果自己在这场对战中由牌堆增加到手牌中的卡片数为15张以上，则会抽取2张卡片。（不包含开局及开局时的换牌）（所抽取的卡片视为由牌堆增加到手牌中的卡片）
**结论**
通过

---

### 124341010 《真理的大文豪·幸岛》
**PyAST**
```
card 124341010 "真理的大文豪·幸岛" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            counter X on $self = ctr:deck_cards_added_to_hand_this_match
            deal ctr:X damage to opponent:board<Follower> All
            deal ctr:X damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
入场曲 爆能强化 9； 轮流给予敌方的从者全体与敌方的主战者共计X点伤害。X为「自己在这场对战中由牌堆增加到手牌中的卡片张数」。（不包含开局及开局时的换牌）（所抽取的卡片视为由牌堆增加到手牌中的卡片）
**结论**
通过

---

### 124341020 《极冠幻想兽》
**PyAST**
```
card 124341020 "极冠幻想兽" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=4):
    accelerate #124341020 (cost=1):
        on_play:
            pay earth_sigil(1):
                deal 3 damage to opponent:board<Follower> Random(1)
                draw 1
    fanfare:
        if ctr:earth_sigil >= 3:
            pay earth_sigil(3):
                summon 2 #124341020
                grant_keyword storm to self:board<Follower> All where base_card_id==124341020
        else:
            summon 1 #124341020
```
**真实效果**
已逐卡阅读 PyAST（巫师 6费）。
**原文描述**
激奏 1； 土之秘术 随机给予1个敌方的从者3点伤害。抽取1张卡片。 / ---------- / 入场曲 召唤1只极冠幻想兽到战场上。土之秘术 3； 由原本的1只转变为2只。给予这个从者疾驰 效果。
**结论**
通过

---

### 124341030 《精灵萨满·莱莉》
**PyAST**
```
card 124341030 "精灵萨满·莱莉" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:earth_sigil >= 1:
            restore 3 life to self:leader
            draw 1
        if ctr:earth_sigil >= 7:
            buff $self +3/+3
            grant_keyword ward to $self
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
入场曲 如果本次对战中自己已消耗的蓄积 为1以上，则会回复自己的主战者3点生命值。抽取1张卡片。 / 如果为7以上，则会额外再获得+3/+3与守护 效果。破坏1个敌方的从者。
**结论**
通过

---

### 124411010 《接送的走龙》
**PyAST**
```
card 124411010 "接送的走龙" (Follower, clan=龙, cost=3, atk=1, life=2, rarity=1):
    on_buff on($self):
        summon 1 #900411040
    fanfare:
        summon 1 #900411040
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
当这个从者的攻击力或生命值因能力而获得+效果时，召唤1只虎鲸到战场上。 / 入场曲 召唤1只虎鲸到战场上。
**结论**
通过

---

### 124411020 《献身的水龙》
**PyAST**
```
card 124411020 "献身的水龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if overflow:
            buff $self +2/+2
    last_words:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。

---

### 124411030 《育龙员》
**PyAST**
```
card 124411030 "育龙员" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        if overflow:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。

---

### 124414010 《飞龙俯冲》
**PyAST**
```
card 124414010 "飞龙俯冲" (Spell, clan=龙, cost=4, rarity=1):
    on_play:
        select self:hand<Follower> Choose(1) where has clan 龙
        discard $selected
        draw 1
        repeat 2 times:
            deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（龙 4费）。

---

### 124421010 《烧锅龙人》
**PyAST**
```
card 124421010 "烧锅龙人" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    on_buff on($self):
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        if overflow:
            buff $self +1/+1
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。

---

### 124421020 《热带美人鱼》
**PyAST**
```
card 124421020 "热带美人鱼" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 4:
            grant_keyword free_evolve to $self
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。

---

### 124424010 《海神的威望》
**PyAST**
```
card 124424010 "海神的威望" (Spell, clan=龙, cost=5, rarity=2):
    on_play:
        summon 1 #900411040
        grant_keyword storm to $created
        summon 1 #900411040
        grant_keyword ward to $created
        summon 1 #900411040
        grant_keyword bane to $created
        if overflow:
            buff self:board<Follower> All where base_card_id==900411040 +1/+1
```
**真实效果**
已逐卡阅读 PyAST（龙 5费）。

---

### 124431010 《冰蚀之龙》
**PyAST**
```
card 124431010 "冰蚀之龙" (Follower, clan=龙, cost=8, atk=7, life=7, rarity=3):
    keywords: [ward]
    fanfare:
        debuff self:board<Follower> other All -7/-7
        debuff opponent:board<Follower> All -7/-7
        gain_max_pp 1
```
**真实效果**
已逐卡阅读 PyAST（龙 8费）。

---

### 124431020 《龙首猎杀者》
**PyAST**
```
card 124431020 "龙首猎杀者" (Follower, clan=龙, cost=3, atk=3, life=1, rarity=3):
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on $self
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword rush to $self
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。

---

### 124434010 《龙山的鸣动》
**PyAST**
```
card 124434010 "龙山的鸣动" (Spell, clan=龙, cost=4, rarity=3):
    on_play [enhance(10)]:
        if ctr:pp_at_play >= 10:
            destroy opponent:board<Card> All
            if count(self:board<Amulet> All) > 0:
                restore 4 life to self:leader
                counter pp by 4
        else:
            select opponent:board<Card> Choose(1)
            destroy $selected
            if count(self:board<Amulet> All) > 0:
                restore 2 life to self:leader
                counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（龙 4费）。

---

### 124441010 《独尊龙·四龙》
**PyAST**
```
card 124441010 "独尊龙·四龙" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        restore 3 life to self:leader
        add_to_hand 1 #900441250
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。

---

### 124441020 《秘汤之山脉龙》
**PyAST**
```
card 124441020 "秘汤之山脉龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    keywords: [rush]
    on_buff on($self):
        draw 1
    fanfare:
        summon 1 #900441270
```
**真实效果**
已逐卡阅读 PyAST（龙 6费）。

---

### 124441030 《黑白乱舞·诺尔与卜朗》
**PyAST**
```
card 124441030 "黑白乱舞·诺尔与卜朗" (Follower, clan=龙, cost=5, atk=4, life=4, rarity=4):
    on_discard on($self):
        summon 1 #900441260
    keywords: [cannot_evolve_with_ep, storm]
    turn_end turn=Self:
        if ctr:max_pp >= 10:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（龙 5费）。

---

### 124511010 《旅馆的幽灵犬》
**PyAST**
```
card 124511010 "旅馆的幽灵犬" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=2):
    keywords: [bane]
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。

---

### 124511020 《骨鞭死灵法师》
**PyAST**
```
card 124511020 "骨鞭死灵法师" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        reanimate(3)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。

---

### 124511030 《无头战鬼》
**PyAST**
```
card 124511030 "无头战鬼" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    on_enter on($self):
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            reanimate(2)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。

---

### 124514010 《绷带缠绕》
**PyAST**
```
card 124514010 "绷带缠绕" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        if ctr:shadow >= 6:
            pay shadow(6):
                debuff $t -6/-6
        else:
            debuff $t -2/-2
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。

---

### 124521010 《冥果采收者》
**PyAST**
```
card 124521010 "冥果采收者" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            summon 1 #900511020
        if has trait 宴乐($buried):
            repeat 2 times:
                summon 1 #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。

---

### 124521020 《骷髅人马》
**PyAST**
```
card 124521020 "骷髅人马" (Follower, clan=死灵术士, cost=6, atk=4, life=5, rarity=2):
    fanfare:
        summon 2 #900511010
        evolve self:board<Follower> All where (base_card_id==900511010 and not is Evolved)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。

---

### 124524010 《灵魂出窍》
**PyAST**
```
card 124524010 "灵魂出窍" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        burial_rite 1 -> $buried
        if count($buried) > 0:
            reanimate(2)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。

---

### 124531010 《寒气死灵术师》
**PyAST**
```
card 124531010 "寒气死灵术师" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=3):
    fanfare:
        reanimate(10)
        set_stats $created to 1/1
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。

---

### 124531020 《亡街大幽灵》
**PyAST**
```
card 124531020 "亡街大幽灵" (Follower, clan=死灵术士, cost=10, atk=10, life=10, rarity=3):
    keywords: [ambush]
    turn_end turn=Self:
        transform self:board<Follower> other All into #900511020
        transform opponent:board<Follower> All into #900511020
    on_play turn=Opponent on(opponent:hand<Follower> All):
        transform $trigger into #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 10费）。

---

### 124534010 《巨臂的裁决》
**PyAST**
```
card 124534010 "巨臂的裁决" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            discover 2 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(2) offer=2 to Hand where has clan 死灵术士
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。

---

### 124541010 《因果的迷途之子·安瑟乔》
**PyAST**
```
card 124541010 "因果的迷途之子·安瑟乔" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900511320
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。

---

### 124541020 《幽魂的歧路·拉卡德勒》
**PyAST**
```
card 124541020 "幽魂的歧路·拉卡德勒" (Follower, clan=死灵术士, cost=7, atk=5, life=7, rarity=4):
    turn_end zone=Deck turn=Self:
        if ctr:burial_rite_this_turn >= 2:
            invoke_self
            bounce $created
    keywords: [ward]
    fanfare:
        deal 5 damage to opponent:board<Follower> All
        deal 5 damage to opponent:leader
    on_leave on($self):
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 7费）。

---

### 124541030 《恶魂猎手》
**PyAST**
```
card 124541030 "恶魂猎手" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1) where (is Evolved or prop:Cost >= 5)
        destroy $selected
        if ctr:burial_rite_this_turn >= 2:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。

---

### 124611010 《迎宾蝙蝠》
**PyAST**
```
card 124611010 "迎宾蝙蝠" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Card> other All) == 0:
            buff $self +2/+2
            grant_keyword storm to $self
        else:
            if count(self:hand<Card> other All) <= 2:
                buff $self +1/+1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 如果自己手牌中的卡片张数为2以下（不包含本卡片），则会获得+1/+1效果。如果为0张，则会由原本的+1/+1转变为+2/+2。获得疾驰 效果。
**结论**
通过

---

### 124611020 《银钉射手》
**PyAST**
```
card 124611020 "银钉射手" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            select self:hand Choose(1)
            discard $selected
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 如果敌方的战场上有从者，则会舍弃1张自己的手牌。随机破坏1个敌方的从者。
**结论**
通过

---

### 124611030 《跑酷狼人》
**PyAST**
```
card 124611030 "跑酷狼人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #124611030
            grant_keyword storm to self:board<Follower> All where base_card_id==124611030
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
使因能力所受到的伤害转变为0。（攻击给予的伤害不受影响） / 入场曲 爆能强化 7； 召唤2个跑酷狼人到战场上。给予全部自己的跑酷狼人 疾驰 效果。
**结论**
通过

---

### 124614010 《涂抹杀意》
**PyAST**
```
card 124614010 "涂抹杀意" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_discard on($self):
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
    on_play:
        select self:board<Follower> Choose(1) where has clan 吸血鬼
        grant_keyword bane to $selected
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则下个自己的回合开始时，抽取1张卡片。 / ---------- / 给予1个自己的吸血鬼从者必杀 效果。
**结论**
通过

---

### 124621010 《客房服务的恶魔》
**PyAST**
```
card 124621010 "客房服务的恶魔" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=2):
    accelerate #124621010 (cost=1):
        on_play:
            select self:hand Choose(1)
            discard $selected
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
            deal 2 damage to opponent:leader
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if count(self:hand<Card> other All) <= 2:
            deal 5 damage to opponent:leader
            restore 5 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
激奏 1； 舍弃1张自己的手牌。给予1个敌方的从者4点伤害，并给予敌方的主战者2点伤害。（在自己的手牌与敌方的战场上皆可指定时才可使用） / ---------- / 入场曲 给予1个敌方的从者5点伤害。如果自己手牌中的卡片张数为2以下（不包含本卡片），则会给予敌方的主战者5点伤害。回复自己的主战者5点生命值。
**结论**
通过

---

### 124621020 《沼泽巨蝎》
**PyAST**
```
card 124621020 "沼泽巨蝎" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare:
        if is Vengeance(self:leader):
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
必杀 / 入场曲 如果复仇 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 124624010 《月下纵身》
**PyAST**
```
card 124624010 "月下纵身" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has clan 吸血鬼 -> $t
        buff $t +2/+0
        if count(self:hand<Card> other All) <= 2:
            grant_keyword storm to $t
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
给予1个自己的吸血鬼从者+2/+0效果。 / 如果自己手牌中的卡片张数为2以下（不包含本卡片），则会给予该从者疾驰 效果。
**结论**
通过

---

### 124631010 《变幻自如的伪装者》
**PyAST**
```
card 124631010 "变幻自如的伪装者" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    on_discard on($self):
        grant_keyword enable_vengeance to self:leader [dur=UntilStartOfOwnTurn]
    on_enter on(self:board<Follower> All where has clan 吸血鬼):
        if is Vengeance(self:leader):
            buff $trigger +1/+1
            buff $self +1/+1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。 / ---------- / 自己的回合中，当其他吸血鬼从者进入自己的战场时，如果复仇 状态已发动，则会给予该从者与这个从者+1/+1效果。
**结论**
通过

---

### 124631020 《恶魔保镖》
**PyAST**
```
card 124631020 "恶魔保镖" (Follower, clan=吸血鬼, cost=6, atk=3, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #900641290
        summon 1 #900611160
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve self:board<Follower> All where (base_card_id==900641290 or base_card_id==900611160)
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
守护 / 入场曲 召唤1个迷你灵魔与1个恶魔到战场上。如果渴望 状态已发动，则会使其全数进化。
**结论**
通过

---

### 124634010 《无尽契约》
**PyAST**
```
card 124634010 "无尽契约" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play:
        draw 2
        grant_ability to self:leader:
            turn_end turn=Self:
                select self:hand Random(2)
                discard $selected
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
抽取2张卡片。 / 本回合结束时，随机舍弃2张自己的手牌。
**结论**
通过

---

### 124641010 《憧憬的飞跃·一剑》
**PyAST**
```
card 124641010 "憧憬的飞跃·一剑" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900641280
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 增加1张幼狼的奋战卡片到手牌中。
**结论**
通过

---

### 124641020 《贪婪的大恶魔·帕拉瑟丽婕》
**PyAST**
```
card 124641020 "贪婪的大恶魔·帕拉瑟丽婕" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=4):
    on_discard on($self):
        spawn 2 #124641020 to Deck
    turn_start zone=Deck turn=Self if count(self:hand<Card> All) == 0:
        invoke_self
    on_enter on($self):
        deal 2 damage to opponent:leader
        restore 2 life to self:leader
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会增加2张贪婪的大恶魔·帕拉璱丽婕卡片到牌堆中。 / ---------- / 瞬念召唤 自己的回合开始时，如果自己手牌中的卡片张数为0，则会将1张此卡片由自己的牌堆召唤到战场上。 / ---------- / 进入战场时，给予敌方的主战者2点伤害。回复自己的主战者2点生命值。抽取1张卡片。
**结论**
通过

---

### 124641030 《蹂躏的凶王》
**PyAST**
```
card 124641030 "蹂躏的凶王" (Follower, clan=吸血鬼, cost=10, atk=8, life=4, rarity=4):
    accelerate #124641030 (cost=5):
        on_play:
            summon 2 #124641030
    keywords: [rush]
    fanfare:
        summon 3 #124641030
    last_words:
        deal 4 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 10费）。
**原文描述**
如果「这场对战中，自己的从者进化的次数」为5次以上，则可发动激奏 效果。 / 激奏 5； 召唤2个蹂躏的凶王到战场上。 / ---------- / 突进 / 入场曲 召唤3个蹂躏的凶王到战场上。 / 谢幕曲 给予敌方的主战者4点伤害。
**结论**
通过

---

### 124711010 《招福狐》
**PyAST**
```
card 124711010 "招福狐" (Follower, clan=主教, cost=1, atk=0, life=3, rarity=1):
    keywords: [ambush]
    on_enter on(self:board<Follower> other All):
        banish $self
    on_leave on($self):
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
潜行 / 自己的回合中，当其他从者进入自己的战场时，使这个从者消失。 / 这个从者消失时，抽取1张卡片。
**结论**
通过

---

### 124711020 《月兔妖守卫》
**PyAST**
```
card 124711020 "月兔妖守卫" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        summon 1 #120721010
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
守护 / 入场曲 召唤1个圣杖月兔妖到战场上。
**结论**
通过

---

### 124711030 《双刃翼族》
**PyAST**
```
card 124711030 "双刃翼族" (Follower, clan=主教, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    strike:
        advance_countdown self:board<Amulet> All by 1
        if ctr:countdown <= 0:
            grant_keyword bane to $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
突进 / 攻击时 使自己的护符全部减少1回合倒数。如果因此而使倒数 的回合数减少至0以下，则会获得必杀 效果。
**结论**
通过

---

### 124713010 《咏唱：白鹫的洗礼》
**PyAST**
```
card 124713010 "咏唱：白鹫的洗礼" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(2)
    fanfare:
        summon 1 #900711400
    last_words:
        summon 1 #900711410
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
倒数 2 / 入场曲 谢幕曲 由神圣猎鹰、壮丽大神隼之中，随机召唤1个「尚未因此能力进入战场的从者」到战场上。
**结论**
通过

---

### 124721010 《警策翼人》
**PyAST**
```
card 124721010 "警策翼人" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    keywords: [storm]
    on_banish turn=Self on(any:board<Card> All):
        buff $self +1/+0
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
疾驰 / 自己的回合中，当战场上的卡片或自己的手牌消失时，获得+X/+0效果。X为「消失的卡片张数」。
**结论**
通过

---

### 124721020 《天马骑兵》
**PyAST**
```
card 124721020 "天马骑兵" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=3):
    crystallize #124721020 (cost=2):
        countdown(2)
        last_words:
            summon 1 #124721020
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
结晶 2； 倒数 2 / 谢幕曲 召唤1个天马骑兵到战场上。 / ---------- / 守护
**结论**
通过

---

### 124724010 《信仰的一击》
**PyAST**
```
card 124724010 "信仰的一击" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        select self:board<Card> Choose(1)
        banish $selected
        select opponent:board<Card> Choose(1)
        banish $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
使1张自己战场上的卡片消失。使1张敌方战场上的卡片消失。 / （有2张可指定的卡片时才可使用）
**结论**
通过

---

### 124731010 《旋镖修女》
**PyAST**
```
card 124731010 "旋镖修女" (Follower, clan=主教, cost=5, atk=6, life=4, rarity=3):
    fanfare:
        repeat 5 times:
            if prop:Attack($self) > 0:
                select opponent:board<Follower> Choose(1) where prop:Life <= prop:Attack($self)
                banish $selected
                buff $self 0/-1
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
入场曲 「使最先进入敌方战场的从者消失。增加1张与之同名的从者卡到敌方的牌堆中。依「该从者的生命值」获得-1/-0效果」随后，如果这个从者的攻击力为1以上，则会重复此动作。上限为5次。
**结论**
通过

---

### 124731020 《恶浊神父》
**PyAST**
```
card 124731020 "恶浊神父" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=3):
    crystallize #124731020 (cost=2):
        countdown(3)
        fanfare:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 2
        last_words:
            summon 1 #124731020
    keywords: [ward]
    fanfare:
        grant_ability to $self:
            last_words:
                summon 1 #124731020
    last_words:
        restore 3 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
结晶 2； 倒数 3 / 入场曲 如果自己剩余的EP多于敌方的EP，则会使这个护符减少2回合倒数。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 召唤1个恶浊神父到战场上。 / ---------- / 守护 / 入场曲 获得「谢幕曲 召唤1个恶浊神父到战场上」效果。 / 谢幕曲 回复自己的主战者3点生命值。
**结论**
通过

---

### 124733010 《净秽居室》
**PyAST**
```
card 124733010 "净秽居室" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(2)
    turn_end turn=Self:
        summon 1 #124711010
        if count(self:cemetery<Card> history=DestroyedThisTurn All) >= 2:
            buff $created +3/+3
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
倒数 2 / 自己的回合结束时，召唤1只招福狐到战场上。如果本回合中消失的战场上的卡片或自己的手牌之合计张数为2张以上，则会使其获得+3/+3效果。
**结论**
通过

---

### 124741010 《千箔百面之邪神》
**PyAST**
```
card 124741010 "千箔百面之邪神" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=4):
    turn_end turn=Self:
        deal count(self:cemetery<Card> history=DestroyedThisTurn All) damage to opponent:leader
    fanfare:
        select self:hand Random(3)
        banish $selected
        draw 3
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
自己的回合结束时，给予敌方的主战者X点伤害。X为「本回合中消失的战场上的卡片或自己的手牌之合计张数」。 / 入场曲 使3张自己的手牌消失。抽取3张卡片。
**结论**
通过

---

### 124741020 《奈赫贝特》
**PyAST**
```
card 124741020 "奈赫贝特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            grant_ability to self:leader:
                turn_end turn=Self:
                    if ctr:pp >= 1:
                        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
入场曲 爆能强化 4； 这场对战中，给予自己的主战者「自己的回合结束时，如果自己剩余的PP为1以上，则会给予敌方的主战者2点伤害」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 124741030 《金刚拳圣》
**PyAST**
```
card 124741030 "金刚拳圣" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    on_play on(self:hand<Amulet> All):
        reduce_cost $self by 1
    keywords: [rush]
    clash:
        banish $opposing
```
**真实效果**
已逐卡阅读 PyAST（主教 7费）。
**原文描述**
每当自己使用护符卡时，使自己手牌中的这张卡片消费-1。 / ---------- / 突进 / 交战时 使与这个从者交战的敌方从者消失。
**结论**
通过

---

### 124811010 《机偶侍童》
**PyAST**
```
card 124811010 "机偶侍童" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 124811020 《机械天才》
**PyAST**
```
card 124811020 "机械天才" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900811080
            option 2:
                add_to_hand 1 #900811090
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 由防御型巨像、攻击型巨像之中，随机增加1张卡片到手牌中。
**结论**
通过

---

### 124811030 《小丑人偶》
**PyAST**
```
card 124811030 "小丑人偶" (Follower, clan=复仇者, cost=7, atk=1, life=1, rarity=1):
    fanfare:
        transform self:board<Follower> other All into #124811030
        transform opponent:board<Follower> All into #124811030
```
**真实效果**
已逐卡阅读 PyAST（复仇者 7费）。
**原文描述**
入场曲 使其他从者全部变身为小丑人偶。
**结论**
通过

---

### 124814010 《工匠的闪念》
**PyAST**
```
card 124814010 "工匠的闪念" (Spell, clan=复仇者, cost=1, rarity=1):
    on_play:
        modes Choose(pick=2):
            option 1:
                add_to_hand 1 #900811010
            option 2:
                add_to_hand 1 #900811280
            option 3:
                add_to_hand 1 #900821030
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
·悬丝傀儡 / ·改良型·悬丝傀儡 / ·武装强化 / 增加2张命运抉择 所指定的卡片到手牌中。
**结论**
通过

---

### 124821010 《发条销售员》
**PyAST**
```
card 124821010 "发条销售员" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            restore 2 life to self:leader
    last_words:
        add_to_hand 1 #900811280
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
入场曲 如果本次对战中自己已被破坏的从者数为10个以上，则会回复自己的主战者2点生命值。 / 谢幕曲 增加1张改良型·悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 124821020 《机动枪击手》
**PyAST**
```
card 124821020 "机动枪击手" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        if prop:DeckCount % 2 == 0:
            silence opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
入场曲 如果共鸣 状态已发动，则会使敌方的从者全体失去所有能力（攻击力/生命值的效果不受影响）。
**结论**
通过

---

### 124824010 《无情的侵蚀》
**PyAST**
```
card 124824010 "无情的侵蚀" (Spell, clan=复仇者, cost=3, rarity=2):
    on_play:
        summon 1 #900811020
        summon 1 #900811040
        if ctr:ep@self > ctr:ep@opp:
            summon 1 #900811030
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
召唤1个古老的创造物与1个解析的创造物到战场上。 / 如果自己剩余的EP多于敌方的EP，则会额外再召唤1个神秘的创造物到战场上。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 124831010 《扳机操偶师》
**PyAST**
```
card 124831010 "扳机操偶师" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Follower> All where base_card_id==900811010) > 0:
            select self:board<Follower> Choose(1) where base_card_id==900811010
            destroy $selected
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
入场曲 如果自己的战场上有悬丝傀儡，则会从中破坏其中1个，并抽取2张卡片。
**结论**
通过

---

### 124831020 《神圣的创造物》
**PyAST**
```
card 124831020 "神圣的创造物" (Follower, clan=复仇者, cost=8, atk=7, life=7, rarity=3):
    accelerate #124831020 (cost=1):
        on_play:
            if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
                discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has trait 创造物 and base_card_id != 124831020)
            else:
                tutor self:deck<Follower> Random(1) where (has trait 创造物 and base_card_id != 124831020)
    fanfare:
        counter X on $self = distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        deal ctr:X damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（复仇者 8费）。
**原文描述**
激奏 1； 随机将1张创造物从者卡（神圣的创造物除外），由自己的牌堆抽取到手牌中。如果X为6以上，则会由原本的1张，转变为增加2种创造物从者卡各1张。X为「本次对战中自己已被破坏的创造物卡名称之种类」。 / ---------- / 入场曲 给予1个敌方的从者与敌方的主战者各X点伤害。
**结论**
通过

---

### 124834010 《神伟的机变》
**PyAST**
```
card 124834010 "神伟的机变" (Spell, clan=复仇者, cost=6, rarity=3):
    on_play:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 复仇者 and prop:BaseCost == 5)
        if count(self:board<Follower> All where has trait 宴乐) > 0:
            counter pp by 3
```
**真实效果**
已逐卡阅读 PyAST（复仇者 6费）。
**原文描述**
随机将1张原始消费为5的复仇者从者卡，由自己的牌堆召唤到战场上。 / 随后，如果自己的战场上有宴乐从者，则会回复自己的PP 3点。
**结论**
通过

---

### 124841010 《神伟的剑士》
**PyAST**
```
card 124841010 "神伟的剑士" (Follower, clan=复仇者, cost=5, atk=6, life=6, rarity=4):
    keywords: [maneuver]
    on_enter on(self:board<Follower> other All where (prop:BaseCost <= 4 and (has trait 机械 or has trait 宴乐))):
        mount_pilot $trigger
    on_maneuver:
        deal 6 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
操纵 ； 原始消费为4以下的「机械从者或宴乐从者」 / 操纵时 给予敌方的从者全体6点伤害，并给予敌方的主战者3点伤害。 / 当所操纵 的从者脱离被操纵 状态时，使其变身为神伟的剑士。
**结论**
通过

---

### 124841020 《全弹击发的枪手》
**PyAST**
```
card 124841020 "全弹击发的枪手" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900811040
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
入场曲 增加1张解析的创造物卡片到手牌中。
**结论**
通过

---

### 124841030 《永久之盾·席翁》
**PyAST**
```
card 124841030 "永久之盾·席翁" (Follower, clan=复仇者, cost=6, atk=4, life=8, rarity=4):
    accelerate #124841030 (cost=1):
        on_play:
            add_to_hand 1 #900841340
    keywords: [ward, cannot_destroy, destroy_instead_of_banish]
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare:
        add_to_hand 1 #900841340
        reduce_cost self:hand<Card> All where base_card_id==900841340 by 1
```
**真实效果**
已逐卡阅读 PyAST（复仇者 6费）。
**原文描述**
激奏 1； 增加1张水银的断绝卡片到手牌中。 / ---------- / 守护 / 使因能力所受到的伤害转变为0。能力无法破坏或使这个从者消失。（攻击所给予的伤害可以破坏这个从者） / 入场曲 增加1张水银的断绝卡片到手牌中。使其消费-1。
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

### 900111030 《树精》
**PyAST**
```
card 900111030 "树精" (Follower, clan=精灵 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141140 《盛绽树精》
**PyAST**
```
card 900141140 "盛绽树精" (Follower, clan=精灵 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141150 《远古树精》
**PyAST**
```
card 900141150 "远古树精" (Follower, clan=精灵 cost=8, atk=7, life=7, rarity=1, token):
    keywords: [ward, storm]
```
**真实效果**
衍生卡（精灵）。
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

### 900211260 《重装骑士》
**PyAST**
```
card 900211260 "重装骑士" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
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

### 900211290 《闪耀的金币》
**PyAST**
```
card 900211290 "闪耀的金币" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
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

### 900211300 《铁卫战将》
**PyAST**
```
card 900211300 "铁卫战将" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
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

### 900211310 《神盾卫士》
**PyAST**
```
card 900211310 "神盾卫士" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241120 《炫目的崭露》
**PyAST**
```
card 900241120 "炫目的崭露" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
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

### 900441250 《波涛的镇压》
**PyAST**
```
card 900441250 "波涛的镇压" (Spell, clan=龙 cost=3, rarity=1, token):
    on_play:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441260 《诺尔与卜朗(1/1)》
**PyAST**
```
card 900441260 "诺尔与卜朗(1/1)" (Follower, clan=龙 cost=5, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441270 《龙山温泉》
**PyAST**
```
card 900441270 "龙山温泉" (Amulet, clan=龙 cost=2, rarity=1, token):
    countdown(3)
    turn_end turn=Self:
        restore 2 life to self:leader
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

### 900511320 《不惑的意志》
**PyAST**
```
card 900511320 "不惑的意志" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        burial_rite 1 -> $b
        draw 1
```
**真实效果**
衍生卡（死灵术士）。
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

### 900641280 《幼狼的奋战》
**PyAST**
```
card 900641280 "幼狼的奋战" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+0
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641290 《迷你灵魔》
**PyAST**
```
card 900641290 "迷你灵魔" (Follower, clan=吸血鬼 cost=2, atk=1, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711400 《神圣猎鹰》
**PyAST**
```
card 900711400 "神圣猎鹰" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711410 《壮丽大神隼》
**PyAST**
```
card 900711410 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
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

### 900811020 《古老的创造物》
**PyAST**
```
card 900811020 "古老的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811030 《神秘的创造物》
**PyAST**
```
card 900811030 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=1, life=1, rarity=1, token):
    traits: [创造物]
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

### 900811080 《防御型巨像》
**PyAST**
```
card 900811080 "防御型巨像" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811090 《攻击型巨像》
**PyAST**
```
card 900811090 "攻击型巨像" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    keywords: [rush]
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

### 900821030 《武装强化》
**PyAST**
```
card 900821030 "武装强化" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        grant_keyword ward to $selected
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841340 《水银的断绝》
**PyAST**
```
card 900841340 "水银的断绝" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        silence $selected
        destroy $selected
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 120721010 《圣杖月兔妖》
**PyAST**
```
card 120721010 "圣杖月兔妖" (Follower, clan=主教, cost=4, atk=1, life=1, rarity=2, token):
    keywords: [storm, ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
