# HOR（密宝传说）· 全量检查

> 进度：181 / 181（已完成，通过 157 / 错误 24 / 悬置 0）

---

### 129011010 《正义的V手势·菲娜》
**PyAST**
```
card 129011010 "正义的V手势·菲娜" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #125021010
```
**真实效果**
入场曲：将1张 #125021010 加入手牌。
**原文描述**
入场曲 增加1张迷你哥布林法师卡牌到手牌中。
**结论**
通过

---

### 129014010 《格萝德的搜索》
**PyAST**
```
card 129014010 "格萝德的搜索" (Spell, clan=中立, cost=5, rarity=1):
    on_play:
        summon 1 #900041420
        grant_ability to $created:
            clash:
                restore 1 life to self:leader
        evolve $created
```
**真实效果**
召唤1个 #900041420，赋予其「交战时：回复己方主战者1点生命」，并使其进化。
**原文描述**
召唤1个格萝德到战场上。给予该随从「交战时 回复自己的主战者1点生命值」效果，并使其进化。
**结论**
通过

---

### 129014020 《堕天使的加护》
**PyAST**
```
card 129014020 "堕天使的加护" (Spell, clan=中立, cost=1, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900041400
            option 2:
                add_to_hand 1 #900041410
        set_cost self:hand<Card> All where (base_card_id==900041400 or base_card_id==900041410) to 5
```
**真实效果**
抉择：将1张 #900041400 加入手牌，或将1张 #900041410 加入手牌；将己方手牌中所有基础卡ID为900041400或900041410的卡牌费用变为5。
**原文描述**
·黑暗天使·奥莉薇
·路西法
增加1张抉择 所指定的卡牌到手牌中。使其费用转变为5。
**结论**
通过

---

### 129021010 《女武神·布兰》
**PyAST**
```
card 129021010 "女武神·布兰" (Follower, clan=中立, cost=5, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        destroy opponent:board<Follower> Random(2)
```
**真实效果**
守护。入场曲：随机破坏2个敌方随从。
**原文描述**
守护 
入场曲 破坏2个敌方的随从。
**结论**
错误：原文为「破坏2个敌方随从」（指定2个），PyAST写成了Random(2)随机破坏

---

### 129024010 《庆典的飨宴》
**PyAST**
```
card 129024010 "庆典的飨宴" (Spell, clan=中立, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        select self:board<Follower> other Random(1)
        grant_ability to $selected:
            last_words:
                draw 1
```
**真实效果**
选择1个己方随从获得+1/+1；随机使另1个己方随从获得「谢幕曲：抽1张牌」。
**原文描述**
给予1个自己的随从+1/+1效果。
随机给予1个自己的其他随从「谢幕曲 抽取1张卡牌」效果。
**结论**
通过

---

### 129024020 《永恒指令》
**PyAST**
```
card 129024020 "永恒指令" (Spell, clan=中立, cost=6, rarity=2):
    on_play:
        counter X on $self = count(self:board<Follower> All)
        destroy self:board<Follower> All
        destroy opponent:board<Follower> All
        restore ctr:X life to self:leader
```
**真实效果**
破坏双方场上所有随从，回复己方主战者等同于被破坏前己方场上随从数的生命。
**原文描述**
破坏双方战场上的全体随从。
回复自己的主战者与「这张卡牌所破坏的自己随从数」等量的生命值。
**结论**
通过

---

### 129031010 《希望的残片·奇利烨》
**PyAST**
```
card 129031010 "希望的残片·奇利烨" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        tutor self:deck<Follower> Random(1)
```
**真实效果**
守护。入场曲：从己方牌库随机检索1张随从卡加入手牌。
**原文描述**
守护 
入场曲 随机将1张随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129031020 《双生姊妹·明日香与诗织》
**PyAST**
```
card 129031020 "双生姊妹·明日香与诗织" (Follower, clan=中立, cost=3, atk=1, life=1, rarity=3):
    fanfare:
        draw 2
        if ctr:ep@self > ctr:ep@opp:
            restore 2 life to self:leader
            counter pp by 2
```
**真实效果**
入场曲：抽2张牌；若己方EP大于敌方EP，回复己方主战者2点生命并回复2点PP。
**原文描述**
入场曲 抽取2张卡牌。如果自己剩余的进化点多于敌方的进化点，则会回复自己的主战者2点生命值。回复自己的能量点 2点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 129034010 《通向过往的旅程》
**PyAST**
```
card 129034010 "通向过往的旅程" (Spell, clan=中立, cost=6, rarity=3):
    on_play:
        discover 3 from self:cemetery<Follower> history=DestroyedThisTurn distinct Random(3) offer=3 to Board
```
**真实效果**
从本回合被破坏的己方随从（不重复）中随机发现3个，并召唤到场上。
**原文描述**
召唤3种与「上个敌方的回合中或本回合中自己已被破坏的随从」同名的随从各1个到战场上。
**结论**
错误：PyAST仅统计本回合被破坏的随从(DestroyedThisTurn)，漏了上个敌方的回合中被破坏的随从

---

### 129041010 《诸神黄昏之揭幕·奥丁》
**PyAST**
```
card 129041010 "诸神黄昏之揭幕·奥丁" (Follower, clan=中立, cost=7, atk=4, life=3, rarity=4):
    accelerate #129041010 (cost=4):
        on_play:
            counter X on $self = 0
            banish opponent:board<Follower> Random(2)
            banish self:board<Follower> All
            add_to_hand 1 #900041450
    keywords: [storm]
    fanfare:
        select opponent:board<Card> Choose(1)
        banish $selected
```
**真实效果**
激奏4：随机消失2个敌方随从，消失己方场上所有随从，将1张 #900041450 加入手牌。本体：疾驰。入场曲：选择1个敌方场上的卡牌使其消失。
**原文描述**
激奏 4； 随机使2个敌方的随从与自己的全体随从消失。
增加1张没有激奏 效果的诸神黄昏之揭幕·奥丁卡牌到手牌中。使其费用-X。X为「因这张卡牌而消失的随从数」。
---------- 
疾驰 
入场曲 使1张敌方战场上的卡牌消失。
**结论**
错误：激奏4未统计因本卡消失的随从数X，也未使加入手牌的奥丁费用-X

---

### 129041020 《飓风天枪·格里姆尼尔》
**PyAST**
```
card 129041020 "飓风天枪·格里姆尼尔" (Follower, clan=中立, cost=4, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        if ctr:evolve_count >= 7:
            repeat 2 times:
                deal 5 damage to opponent:board<Follower> Random(1)
                deal 5 damage to opponent:leader
        else:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
```
**真实效果**
守护。入场曲：若本局己方进化次数>=7，则重复2次「对随机1个敌方随从造成5点伤害，对敌方主战者造成5点伤害」；否则重复2次「对随机1个敌方随从造成2点伤害，对敌方主战者造成2点伤害」。
**原文描述**
守护 
入场曲 给予随机2个敌方的随从与敌方的主战者各2点伤害。如果「这场对战中，自己的随从进化的次数」为7次以上，则会由原本的2点伤害转变为5点伤害。
**结论**
错误：PyAST在repeat 2 times循环中对敌方主战者也造成了2次伤害（总计4/10点），原文仅对主战者造成1次2/5点伤害

---

### 129041030 《浑然的双极之烈焰·琉璃》
**PyAST**
```
card 129041030 "浑然的双极之烈焰·琉璃" (Follower, clan=中立, cost=6, atk=6, life=6, rarity=4):
    keywords: [ward, untouchable]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
        select opponent:board<Follower> other Random(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
    last_words:
        summon 1 #900041430
        summon 1 #900041440
```
**真实效果**
守护、不可被指定。入场曲：选择1个敌方随从造成6点伤害，随机使另1个敌方随从下回合结束前不能攻击。谢幕曲：召唤 #900041430 和 #900041440 各1个。
**原文描述**
守护 
敌方的能力无法指定此卡牌。
入场曲 指定1个敌方的随从，并给予该随从6点伤害。随机使1个未指定的敌方随从到敌方的回合结束为止无法进行攻击。
谢幕曲 召唤1个被封印的双子·烈焰与1个被封印的双子·琉璃到战场上。
**结论**
通过

---

### 129111010 《救援精灵》
**PyAST**
```
card 129111010 "救援精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        select self:board<Card> other Choose(1)
        bounce $selected
```
**真实效果**
突进。入场曲：选择1个其他己方场上的卡牌回手。
**原文描述**
突进 
入场曲 使1个自己的其他随从或1个自己的护符返回手牌中。
**结论**
通过

---

### 129111020 《迅虎少女》
**PyAST**
```
card 129111020 "迅虎少女" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
疾驰。入场曲 爆能强化5：获得+2/+2，选择1个敌方随从造成4点伤害。
**原文描述**
疾驰 
入场曲 爆能强化 5； 获得+2/+2效果。给予1个敌方的随从4点伤害。
**结论**
通过

---

### 129111030 《冷酷的黑暗精灵》
**PyAST**
```
card 129111030 "冷酷的黑暗精灵" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=1):
    fanfare [enhance(7)]:
        select self:hand Choose(1)
        discard $selected
        draw 1
        if ctr:pp_at_play >= 7:
            deal 5 damage to opponent:board<Follower> Random(1)
            deal 5 damage to opponent:leader
            buff $self +5/+5
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
            deal 1 damage to opponent:leader
```
**真实效果**
入场曲 爆能强化7：选择1张手牌舍弃并抽1张牌；若爆能7，对随机1个敌方随从和敌方主战者各造成5点伤害并自身+5/+5；否则对随机1个敌方随从和敌方主战者各造成1点伤害。
**原文描述**
入场曲 舍弃1张自己的手牌。抽取1张卡牌。给予随机1个敌方的随从与敌方的主战者各1点伤害。
爆能强化 7； 由原本的1点伤害转变为5点伤害。获得+5/+5效果。
**结论**
通过

---

### 129111040 《遍绿的巨人》
**PyAST**
```
card 129111040 "遍绿的巨人" (Follower, clan=精灵, cost=4, atk=3, life=5, rarity=1):
    keywords: [ward]
    last_words:
        draw 1
    fanfare:
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
守护。谢幕曲：抽1张牌。入场曲：若本回合已使用卡牌数(combo)>=3，进化自身。
**原文描述**
守护 
谢幕曲 抽取1张卡牌。
入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会使这个随从进化。
**结论**
通过

---

### 129121010 《恩惠的祈愿·琳茵》
**PyAST**
```
card 129121010 "恩惠的祈愿·琳茵" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 中立
```
**真实效果**
入场曲：从己方牌库随机检索1张中立随从卡加入手牌。
**原文描述**
入场曲 随机将1张中立随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129121020 《珍宝蜻蜓》
**PyAST**
```
card 129121020 "珍宝蜻蜓" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                summon 1 #129121020
            evolve self:board<Follower> Random(2) where (base_card_id==129121020 and not is Evolved)
        else:
            if ctr:pp_at_play >= 4:
                repeat 3 times:
                    summon 1 #129121020
```
**真实效果**
突进。入场曲 爆能强化7：若爆能7，召唤3个 #129121020 并随机进化2个未进化的 #129121020；否则若爆能4，召唤3个 #129121020。
**原文描述**
突进 
入场曲 爆能强化 4； 召唤3只珍宝蜻蜓到战场上。
爆能强化 7； 随机使2个自己「未进化的珍宝蜻蜓」进化。
**结论**
通过

---

### 129124010 《女王的厚意》
**PyAST**
```
card 129124010 "女王的厚意" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        discover 1 from self:deck<Follower> sort=Cost Random(1) offer=1 to Hand where has clan 精灵
        if ctr:combo >= 3:
            discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Hand where has clan 精灵
```
**真实效果**
从己方牌库中检索费用最低的1张精灵随从卡加入手牌；若本回合combo>=3，再从己方牌库中检索费用最高的1张精灵随从卡加入手牌。
**原文描述**
随机将1张费用最低的精灵随从卡，由自己的牌堆抽取到手牌中。
本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会随机将1张费用最高的精灵随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129131010 《想望的少女·珈诺》
**PyAST**
```
card 129131010 "想望的少女·珈诺" (Follower, clan=精灵, cost=1, atk=1, life=2, rarity=3):
    on_leave on($self):
        add_to_hand 1 #900111010
        restore 1 life to self:leader
```
**真实效果**
离场时：将1张 #900111010 加入手牌，回复己方主战者1点生命。
**原文描述**
离场时，增加1张妖精卡牌到手牌中。回复自己的主战者1点生命值。（变身除外）
**结论**
通过

---

### 129131020 《猛悍战斧·艾比》
**PyAST**
```
card 129131020 "猛悍战斧·艾比" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        counter combo by 3
```
**真实效果**
入场曲：选择1个敌方随从造成3点伤害，本回合已使用卡牌数(combo)+3。
**原文描述**
入场曲 给予1个敌方的随从3点伤害。使本回合中已使用的卡牌张数+3。
**结论**
通过

---

### 129131030 《新芽之风·小梅》
**PyAST**
```
card 129131030 "新芽之风·小梅" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    on_play turn=Self on(self:leader):
        if ctr:combo == 4:
            invoke_self
            bounce $self
    fanfare:
        if ctr:combo >= 5:
            deal 2 damage to opponent:board<Follower> All
        else:
            if ctr:combo >= 3:
                deal 1 damage to opponent:board<Follower> All
```
**真实效果**
己方回合使用卡牌时，若combo==4，直接召唤自身并使其回手。入场曲：若combo>=5，对敌方全体随从造成2点伤害；否则若combo>=3，对敌方全体随从造成1点伤害。
**原文描述**
瞬念召唤 当自己使用卡牌时，如果该卡牌为本回合中使用的第4张，则会将1张此卡牌由自己的牌堆召唤到战场上。随后，使这张卡牌返回手牌中。
---------- 
入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会给予敌方的随从全体1点伤害。如果已经使用的卡牌数为4张以上，则会由原本的1点伤害转变为2点伤害。
**结论**
通过

---

### 129141010 《身负使命的妖精公主·阿丽雅》
**PyAST**
```
card 129141010 "身负使命的妖精公主·阿丽雅" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900111010
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            fanfare:
                evolve $self
        grant_ability to self:hand<Card> All where base_card_id==900111010:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
入场曲：将1张 #900111010 加入手牌；赋予己方手牌中所有 #900111010「入场曲：进化自身」与「己方回合结束时：使自身回手」。
**原文描述**
入场曲 增加1张妖精卡牌到手牌中。给予该卡牌「入场曲 使这个随从进化」与「自己的回合结束时返回手牌中」效果。
**结论**
错误：PyAST将能力赋予了手牌中所有妖精，而非仅本次加入手牌的那1张妖精

---

### 129141020 《奥伯隆》
**PyAST**
```
card 129141020 "奥伯隆" (Follower, clan=精灵, cost=9, atk=8, life=8, rarity=4):
    accelerate #129141020 (cost=3):
        on_play:
            summon 1 #129141020
    keywords: [ward]
    fanfare:
        evolve $self
```
**真实效果**
激奏3：召唤1个 #129141020。本体：守护。入场曲：进化自身。
**原文描述**
本次对战中如果自己已使用的卡牌张数为30张以上，则可发动激奏 效果。
激奏 3； 召唤1个奥伯隆到战场上。
---------- 
守护 
入场曲 使这个随从进化。
**结论**
错误：PyAST缺少激奏3的前置条件「本次对战中自己已使用的卡牌张数为30张以上」

---

### 129141030 《耀灿冰晶·莉莉》
**PyAST**
```
card 129141030 "耀灿冰晶·莉莉" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        restore 2 life to self:leader
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            on_attack on(opponent:board<Follower> All where has storm):
                if is CurrentAttackHitLeader($trigger):
                    debuff $trigger -2/-0
```
**真实效果**
入场曲：回复己方主战者2点生命；赋予己方主战者「直到敌方回合结束为止，当拥有疾驰的敌方随从攻击时，若本次攻击目标为己方主战者，使其-2/-0」。
**原文描述**
入场曲 回复自己的主战者2点生命值。到敌方的回合结束为止，给予自己的主战者「当有疾驰 效果的敌方随从对自己的主战者进行攻击时，给予该随从-2/-0效果」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 129211010 《剑刃侠客》
**PyAST**
```
card 129211010 "剑刃侠客" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=2):
    clash:
        add_to_hand 1 #900211040
    fanfare:
        if ctr:rally >= 7:
            grant_keyword rush to $self
```
**真实效果**
交战时：将1张 #900211040 加入手牌。入场曲：若协作>=7，获得突进。
**原文描述**
交战时 增加1张黄金短剑卡牌到手牌中。
入场曲 协作 7； 获得突进 效果。
**结论**
通过

---

### 129211020 《灼热的刚强剑士》
**PyAST**
```
card 129211020 "灼热的刚强剑士" (Follower, clan=皇室护卫, cost=7, atk=7, life=7, rarity=1):
    clash:
        deal 7 damage to $opposing
```
**真实效果**
交战时：对交战的敌方随从造成7点伤害。
**原文描述**
交战时 给予与这个随从交战的敌方随从7点伤害。
**结论**
通过

---

### 129211030 《扫除的猫人族》
**PyAST**
```
card 129211030 "扫除的猫人族" (Follower, clan=皇室护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #129211030
            evolve self:board<Follower> All where (base_card_id==129211030 and not is Evolved)
```
**真实效果**
突进。攻击时：对敌方全体随从造成1点伤害。入场曲 爆能强化6：召唤1个 #129211030，并使己方场上所有未进化的 #129211030 进化。
**原文描述**
突进 
攻击时 给予敌方的随从全体1点伤害。
入场曲 爆能强化 6； 召唤1个扫除的猫人族到战场上。使自己未进化的扫除的猫人族全部进化。
**结论**
通过

---

### 129214010 《投入兵力》
**PyAST**
```
card 129214010 "投入兵力" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        select self:hand Choose(1)
        discard $selected
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where has clan 皇室护卫
```
**真实效果**
选择1张手牌舍弃，从己方牌库中随机发现2张不同的皇室护卫随从卡加入手牌。
**原文描述**
舍弃1张自己的手牌。
随机将2种皇家护卫随从卡各1张，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129221010 《暮光护卫》
**PyAST**
```
card 129221010 "暮光护卫" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 指挥官
```
**真实效果**
守护。入场曲：从己方牌库随机检索1张指挥官随从卡加入手牌。
**原文描述**
守护 
入场曲 随机将1张指挥官卡，由自己的牌堆抽取到手牌中。
**结论**
错误：原文为检索「指挥官卡」，PyAST限定为随从(Follower)

---

### 129221020 《豪放的战士·马尔克》
**PyAST**
```
card 129221020 "豪放的战士·马尔克" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:rally >= 7:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:rally >= 10:
            evolve $self
```
**真实效果**
突进。入场曲：若协作>=7，自身受到的所有伤害变为0；若协作>=10，进化自身。
**原文描述**
突进 
入场曲 协作 7； 获得「使下一次受到的伤害转变为0」效果。协作 10； 使这个随从进化。
**结论**
错误：PyAST未限制为「下一次」受到的伤害，写成了永久免伤

---

### 129224010 《雷迅卿的电光》
**PyAST**
```
card 129224010 "雷迅卿的电光" (Spell, clan=皇室护卫, cost=2, rarity=3):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            deal 3 damage to opponent:board<Follower> All
            counter pp by 9
        else:
            deal 3 damage to opponent:board<Follower> Random(1)
        add_to_hand 1 #900211420
        set_cost self:hand<Card> All where base_card_id==900211420 to 4
```
**真实效果**
爆能强化9：若爆能9，对敌方全体随从造成3点伤害并回复9点PP；否则对随机1个敌方随从造成3点伤害。将1张 #900211420 加入手牌，并使己方手牌中所有 #900211420 费用变为4。
**原文描述**
随机给予1个敌方的随从3点伤害。增加1张雷维翁剑士·阿尔贝尔卡牌到手牌中。使其费用转变为4。
爆能强化 9； 由原本的随机给予1个敌方的随从，转变为给予敌方的随从全体。回复自己的能量点 9点。
**结论**
通过

---

### 129231010 《光剑使役者》
**PyAST**
```
card 129231010 "光剑使役者" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [rush, ward, untouchable]
    turn_end turn=Self:
        counter X on $self = 4 - prop:Life($self)
        restore prop:Life($self) life to $self
        restore ctr:X life to self:leader
```
**真实效果**
突进、守护、不可被指定。己方回合结束时：回复自身生命，并回复己方主战者「4 - 自身当前生命」点生命。
**原文描述**
突进 
守护 
敌方的能力无法指定此卡牌。
自己的回合结束时，这个随从的生命值会回复至上限。回复自己的主战者与「这个随从回复的值」等量的生命值。
**结论**
错误：PyAST硬编码生命上限为4，未按实际生命上限计算回复量

---

### 129231020 《向往炽爱的淑女》
**PyAST**
```
card 129231020 "向往炽爱的淑女" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900211400
            option 2:
                add_to_hand 1 #900211410
        if ctr:rally >= 10:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (base_card_id==900211400 or base_card_id==900211410)
```
**真实效果**
入场曲：抉择：将1张 #900211400 或 #900211410 加入手牌；若协作>=10，从己方牌库中随机将1张 #900211400 或 #900211410 召唤到场上。
**原文描述**
·领主将军·罗密欧
·战地王女·茱丽叶
入场曲 增加1张抉择 所指定的卡牌到手牌中。协作 10； 由原本的增加到手牌中转变为召唤到战场上。
**结论**
错误：PyAST在协作10时仍先加入手牌再从牌库召唤，与原文「由增加到手牌转变为召唤到战场」不符

---

### 129234010 《黄昏与白银》
**PyAST**
```
card 129234010 "黄昏与白银" (Spell, clan=皇室护卫, cost=5, rarity=3):
    on_play:
        summon 1 #900211430
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where has trait 士兵
        if ctr:rally >= 10:
            summon 1 #900211440
```
**真实效果**
召唤1个 #900211430，从己方牌库随机发现2张不同的士兵随从卡加入手牌；若协作>=10，召唤1个 #900211440。
**原文描述**
召唤1个白银的耀闪·艾蜜莉亚到战场上。随机将2种士兵随从卡各1张，由自己的牌堆抽取到手牌中。
协作 10； 召唤1个苍空剑士·莉夏到战场上。
**结论**
通过

---

### 129241010 《时空提督·莫妮卡》
**PyAST**
```
card 129241010 "时空提督·莫妮卡" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        summon 1 #900211030
    last_words:
        if ctr:rally >= 10:
            grant_ability to self:leader:
                turn_start turn=Self:
                    summon 1 #129241010
                    evolve $created
                    lose_this_ability
```
**真实效果**
入场曲：召唤1个 #900211030。谢幕曲：若协作>=10，赋予己方主战者「己方回合开始时：召唤1个 #129241010 并进化，然后失去此能力」。
**原文描述**
入场曲 召唤1个骑士到战场上。
谢幕曲 协作 10； 给予自己的主战者「下个自己的回合开始时，召唤1个时空提督·莫妮卡到战场上，并使其进化。而后失去此能力」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 129241020 《天下无双的武人》
**PyAST**
```
card 129241020 "天下无双的武人" (Follower, clan=皇室护卫, cost=5, atk=1, life=1, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        counter X on $self = sum:Attack(self:board<Follower> other All)
        counter Y on $self = sum:Life(self:board<Follower> other All)
        buff $self +ctr:X/+ctr:Y
        destroy self:board<Follower> other All
        if ctr:X + ctr:Y >= 20:
            evolve $self
```
**真实效果**
不能使用EP进化。入场曲：获得等同于其他己方随从攻击力总和与生命值总和的+X/+Y，破坏其他己方所有随从；若X+Y>=20，进化自身。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化）
入场曲 获得+X/+Y效果。X为「自己的其他随从的攻击之合计数值」。Y为「自己的其他随从的生命值之合计数值」。破坏全部自己的其他随从。如果X与Y的合计数值为20以上，则会使这个随从进化。
**结论**
通过

---

### 129241030 《大海征服者·罗杰》
**PyAST**
```
card 129241030 "大海征服者·罗杰" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=4):
    accelerate #129241030 (cost=1):
        on_play:
            summon 1 #900211350
    fanfare:
        add_to_hand 1 #900211050
        counter pp by 2
```
**真实效果**
激奏1：召唤1个 #900211350。入场曲：将1张 #900211050 加入手牌，回复2点PP。
**原文描述**
本回合中如果已经使用财宝卡，则可发动激奏 效果。
激奏 1； 召唤1个加农炮水手到战场上。
---------- 
入场曲 增加1张黄金之杯卡牌到手牌中。回复自己的能量点 2点。
**结论**
错误：PyAST缺少激奏1的前置条件「本回合中如果已经使用财宝卡」

---

### 129311010 《速成驯魔师》
**PyAST**
```
card 129311010 "速成驯魔师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900341010
            summon 1 #900611170
            grant_ability to self:board<Follower> All where (base_card_id==900341010 or base_card_id==900611170):
                turn_end turn=Opponent:
                    banish $self
        else:
            summon 2 #900311120
```
**真实效果**
入场曲 爆能强化6：若爆能6，召唤 #900341010 和 #900611170 各1个，并赋予其「敌方回合结束时：消失自身」；否则召唤2个 #900311120。
**原文描述**
入场曲 召唤2个大地之魔片到战场上。
爆能强化 6； 由原本的2个大地之魔片转变为召唤1个暗黑奇美拉与1个暗黑恶魔到战场上。给予上述随从「敌方的回合结束时，使这个随从消失」效果。
**结论**
通过

---

### 129311020 《景观魔导士》
**PyAST**
```
card 129311020 "景观魔导士" (Follower, clan=巫师, cost=7, atk=4, life=5, rarity=1):
    accelerate #129311020 (cost=1):
        on_play:
            deal 2 damage to opponent:board<Follower> Random(1)
            summon 1 #900311120
    fanfare:
        repeat 3 times:
            summon 1 #900341030
        evolve self:board<Follower> All where (base_card_id==900341030 and not is Evolved)
```
**真实效果**
激奏1：对随机1个敌方随从造成2点伤害，召唤1个 #900311120。入场曲：召唤3个 #900341030，并使己方场上所有未进化的 #900341030 进化。
**原文描述**
激奏 1； 随机给予1个敌方的随从2点伤害。召唤1个大地之魔片到战场上。
---------- 
入场曲 召唤3个泥尘巨像到战场上。使自己未进化的泥尘巨像全部进化。
**结论**
通过

---

### 129314010 《火山爆发》
**PyAST**
```
card 129314010 "火山爆发" (Spell, clan=巫师, cost=4, rarity=2):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 8:
            repeat 2 times:
                deal 6 damage to opponent:board<Follower> Random(1)
                deal 6 damage to opponent:leader
        else:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 3 damage to opponent:leader
```
**真实效果**
爆能强化8：若爆能8，重复2次「对随机1个敌方随从造成6点伤害，对敌方主战者造成6点伤害」；否则重复2次「对随机1个敌方随从造成3点伤害，对敌方主战者造成3点伤害」。
**原文描述**
给予随机2个敌方的随从与敌方的主战者各3点伤害。
爆能强化 8； 由原本的3点伤害转变为6点伤害。
**结论**
错误：PyAST在repeat 2 times循环中对敌方主战者也造成了2次伤害（总计6/12点），原文仅对主战者造成1次3/6点伤害

---

### 129314020 《与使魔的契约》
**PyAST**
```
card 129314020 "与使魔的契约" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        tutor self:deck<Follower> Random(1) where has earth_rite
        summon 1 #900311120
```
**真实效果**
从己方牌库随机检索1张拥有土之秘术的随从卡加入手牌，召唤1个 #900311120。
**原文描述**
随机将1张「有土之秘术 效果的随从卡」，由自己的牌堆抽取到手牌中。
召唤1个大地之魔片到战场上。
**结论**
通过

---

### 129321010 《多元魔法师》
**PyAST**
```
card 129321010 "多元魔法师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        add_to_hand 1 #900314050
    last_words:
        summon 1 #900311120
```
**真实效果**
入场曲：将1张 #900314050 加入手牌。谢幕曲：召唤1个 #900311120。
**原文描述**
入场曲 增加1张扩展的魔法卡牌到手牌中。
谢幕曲 召唤1个大地之魔片到战场上。
**结论**
通过

---

### 129321020 《老鼠奇术师》
**PyAST**
```
card 129321020 "老鼠奇术师" (Follower, clan=巫师, cost=3, atk=2, life=1, rarity=3):
    fanfare [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900711330
        if ctr:pp_at_play >= 5:
            summon 1 #120733010
            invoke_ability OnPlay on $created
```
**真实效果**
入场曲 爆能强化5：选择1个敌方随从变身为 #900711330；若爆能5，召唤1个 #120733010 并触发其入场曲。
**原文描述**
入场曲 使1个敌方的随从变身为着火的老鼠。
爆能强化 5； 召唤1个圣鼠神殿到战场上。使其入场曲 能力发动1次。
**结论**
通过

---

### 129322010 《束缚术式》
**PyAST**
```
card 129322010 "束缚术式" (Amulet, clan=巫师, cost=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Random(1) where prop:Attack <= 2
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        draw 1
```
**真实效果**
入场曲：随机使1个攻击力<=2的敌方随从直到敌方回合结束为止不能攻击，抽1张牌。
**原文描述**
蓄积 2
无法被能力破坏，并且敌方的能力无法指定此卡牌。（蓄积 效果可以破坏这个护符）
入场曲 随机使1个攻击为2以下的敌方随从到敌方的回合结束为止无法进行攻击。抽取1张卡牌。
**结论**
错误：PyAST缺少蓄积2（土之印）、无法被能力破坏及不可被指定

---

### 129331010 《猫头鹰使役者》
**PyAST**
```
card 129331010 "猫头鹰使役者" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform $self into #900341250
        else:
            summon 1 #900341260
            summon 1 #900341270
```
**真实效果**
入场曲 爆能强化6：若爆能6，使自身变身为 #900341250；否则召唤 #900341260 和 #900341270 各1个。
**原文描述**
入场曲 召唤1只魔法猫头鹰与1只时之猫头鹰到战场上。
爆能强化 6； 使这个随从变身为枭面巨熊。
**结论**
通过

---

### 129331020 《爆破法师》
**PyAST**
```
card 129331020 "爆破法师" (Follower, clan=巫师, cost=5, atk=2, life=2, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    on_play on(self:hand<Spell> All):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        tutor self:deck<Spell> Random(1) where (has clan 巫师 and prop:Cost == 1)
```
**真实效果**
魔力增幅：费用-1。每当己方使用法术卡时，对随机1个敌方随从造成2点伤害。入场曲：从己方牌库随机检索1张1费巫师法术卡加入手牌。
**原文描述**
魔力增幅 费用-1
每当自己使用法术卡时，随机给予1个敌方的随从2点伤害。
入场曲 随机将1张费用为1的巫师法术卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129334010 《双花齐力》
**PyAST**
```
card 129334010 "双花齐力" (Spell, clan=巫师, cost=3, rarity=4):
    on_play [enhance(8)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900341230
            summon 1 #900341240
            evolve self:board<Follower> All where (base_card_id==900341230 or base_card_id==900341240)
        else:
            modes Choose(pick=1):
                option 1:
                    summon 1 #900341230
                option 2:
                    summon 1 #900341240
        if ctr:pp_at_play >= 8:
            grant_keyword storm to self:board<Follower> All where has trait 马纳历亚
```
**真实效果**
爆能强化8：若pp_at_play>=5，召唤 #900341230 和 #900341240 各1个并使其进化；否则抉择召唤 #900341230 或 #900341240 1个。若爆能8，使己方场上所有马纳历亚随从获得疾驰。
**原文描述**
·马纳历亚公主·安
·马纳历亚龙人·古蕾娅
使1个抉择 所指定的随从进入战场。
爆能强化 5； 由原本的抉择 转变为各召唤1个到战场上。使上述随从进化。
爆能强化 8； 给予全部自己的马纳历亚随从疾驰 效果。
**结论**
通过

---

### 129341010 《轮回的大魔法师·里维》
**PyAST**
```
card 129341010 "轮回的大魔法师·里维" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        counter X on $self = ctr:earth_sigil * 2
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        add_to_hand 1 #900314030
        if ctr:earth_sigil >= 7:
            recover_ep 1
```
**真实效果**
入场曲：选择1个敌方随从造成「土之印记数*2」点伤害，将1张 #900314030 加入手牌；若土之印记数>=7，回复1点EP。
**原文描述**
入场曲 给予1个敌方的随从与「自己战场上的蓄积 数的2倍」等量的伤害。增加1张红莲的法术卡牌到手牌中。如果本次对战中自己已消耗的蓄积 为7以上，则会回复自己的进化点 1点。
**结论**
错误：PyAST将「本次对战中自己已消耗的蓄积为7以上」写成了当前场上蓄积(ctr:earth_sigil >= 7)

---

### 129341020 《灿烂巫女·帕梅拉》
**PyAST**
```
card 129341020 "灿烂巫女·帕梅拉" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    turn_end turn=Self:
        if ctr:earth_sigil >= 7:
            buff self:board<Follower> other All + prop:Attack($self) /+prop:Life($self)
    fanfare:
        pay earth_sigil(3):
            restore 5 life to self:leader
            draw 2
```
**真实效果**
己方回合结束时：若土之印记数>=7，使其他己方所有随从获得等同于自身攻击力/生命值的+X/+Y。入场曲：土之秘术3：回复己方主战者5点生命，抽2张牌。
**原文描述**
自己的回合结束时，如果本次对战中自己已消耗的蓄积 为7以上，则会使自己的其他随从全部攻击/生命值增为2倍。
入场曲 土之秘术 3； 回复自己的主战者5点生命值。抽取2张卡牌。
**结论**
错误：PyAST将「已消耗蓄积>=7」写成了当前蓄积>=7，且buff值写成了帕梅拉自身攻防而非其他随从各自攻防翻倍

---

### 129341030 《欢庆巨像》
**PyAST**
```
card 129341030 "欢庆巨像" (Follower, clan=巫师, cost=7, atk=7, life=10, rarity=4):
    crystallize #129341030 (cost=2):
        countdown(1)
    keywords: [ward, cannot_destroy, untouchable]
    turn_end turn=Self:
        if ctr:earth_sigil >= 2:
            restore 2 life to self:leader
            pay earth_sigil(1):
                counter pp by 1
    fanfare:
        gain_earth_sigil 5
        if ctr:earth_sigil >= 7:
            deal 7 damage to opponent:board<Follower> All
            restore 7 life to self:leader
```
**真实效果**
结晶2：倒数1。本体：守护、不会被破坏、不可被指定。己方回合结束时：若土之印记>=2，回复己方主战者2点生命，消耗1个土之印记回复1点PP。入场曲：获得5个土之印记；若土之印记>=7，对敌方全体随从造成7点伤害并回复己方主战者7点生命。
**原文描述**
结晶 2； 土之印； 蓄积 3
无法被能力破坏，并且敌方的能力无法指定此卡牌。（蓄积 效果可以破坏这个护符）
自己的回合结束时，如果自己战场上的蓄积 为2以上，则会回复自己的主战者2点生命值。发动1次土之秘术。
---------- 
守护 
入场曲 使自己战场上的蓄积 +5。如果本次对战中自己已消耗的蓄积 为7以上，则会给予敌方的随从全体7点伤害。回复自己的主战者7点生命值。
**结论**
错误：结晶2未实现土之印/蓄积3与抗性；入场曲将「已消耗蓄积>=7」写成了当前蓄积>=7

---

### 129411010 《止风祈祷师》
**PyAST**
```
card 129411010 "止风祈祷师" (Follower, clan=龙, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        gain_max_pp 1
```
**真实效果**
入场曲：己方PP最大值+1。
**原文描述**
入场曲 使自己的能量点最大值+1。
**结论**
通过

---

### 129411020 《雷龙》
**PyAST**
```
card 129411020 "雷龙" (Follower, clan=龙, cost=8, atk=5, life=8, rarity=2):
    accelerate #129411020 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            if overflow:
                deal 5 damage to $selected
            else:
                deal 3 damage to $selected
            draw 1
            counter max_pp by -1
    keywords: [storm, bane]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
激奏1：选择1个敌方随从，若觉醒则造成5点伤害，否则造成3点伤害；抽1张牌；己方PP最大值-1。本体：疾驰、必杀。入场曲：选择1个敌方随从造成5点伤害。
**原文描述**
激奏 1； 给予1个敌方的随从3点伤害。如果觉醒 状态已发动，则会由原本的3点伤害转变为5点伤害。抽取1张卡牌。使自己的能量点最大值-1。
---------- 
疾驰 
毁灭 
入场曲 给予1个敌方的随从5点伤害。
**结论**
通过

---

### 129411030 《海藻之灵》
**PyAST**
```
card 129411030 "海藻之灵" (Follower, clan=龙, cost=2, atk=2, life=3, rarity=1):
    keywords: [cannot_attack_leaders]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
```
**真实效果**
不能攻击主战者。入场曲：使己方牌库中所有龙族随从获得+0/+1。
**原文描述**
无法攻击敌方的主战者。
入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。
**结论**
通过

---

### 129414010 《屠龙良机》
**PyAST**
```
card 129414010 "屠龙良机" (Spell, clan=龙, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1) where has state Damaged
        destroy $selected
        draw 1
```
**真实效果**
选择1个受伤的敌方随从破坏，抽1张牌。
**原文描述**
破坏1个已受到伤害的敌方随从。
抽取1张卡牌。
**结论**
通过

---

### 129421010 《覆羽蜥蜴》
**PyAST**
```
card 129421010 "覆羽蜥蜴" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    last_words:
        summon 1 #900441360
```
**真实效果**
突进。谢幕曲：召唤1个 #900441360。
**原文描述**
突进 
谢幕曲 召唤1个龙之卵到战场上。
**结论**
通过

---

### 129421020 《异爪龙人》
**PyAST**
```
card 129421020 "异爪龙人" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=2):
    keywords: [bane]
    fanfare:
        if overflow:
            evolve $self
```
**真实效果**
必杀。入场曲：若觉醒则进化自身。
**原文描述**
毁灭 
入场曲 如果觉醒 状态已发动，则会使这个随从进化。
**结论**
通过

---

### 129424010 《巨蟹夹击》
**PyAST**
```
card 129424010 "巨蟹夹击" (Spell, clan=龙, cost=3, rarity=1):
    on_play:
        select opponent:board<Card> Choose(1)
        destroy $selected
        restore 2 life to self:leader
```
**真实效果**
选择1个敌方场上的卡牌破坏，回复己方主战者2点生命。
**原文描述**
破坏1张敌方战场上的卡牌。
回复自己的主战者2点生命值。
**结论**
通过

---

### 129431010 《白金龙剑士》
**PyAST**
```
card 129431010 "白金龙剑士" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
守护 
**结论**
通过

---

### 129431020 《珊瑚礁精灵》
**PyAST**
```
card 129431020 "珊瑚礁精灵" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:evolve_count >= 1:
            select opponent:board<Follower> Choose(1)
            banish $selected
        if ctr:evolve_count >= 3:
            restore 3 life to self:leader
        if ctr:evolve_count >= 5:
            evolve $self
```
**真实效果**
入场曲：若进化次数>=1，选择1个敌方随从使其消失；若>=3，回复己方主战者3点生命；若>=5，进化自身。
**原文描述**
入场曲 如果「这场对战中，自己的随从进化的次数」为1次以上，则会使1个敌方的随从消失。如果为3次以上，则会回复自己的主战者3点生命值。如果为5次以上，则会使这个随从进化。
**结论**
通过

---

### 129434010 《狱火陨坠》
**PyAST**
```
card 129434010 "狱火陨坠" (Spell, clan=龙, cost=3, rarity=4):
    on_play:
        tutor self:deck<Card> Random(1) where prop:BaseCost >= 7
        if overflow:
            repeat 5 times:
                deal 2 damage to opponent:board<Follower> Random(1)
        else:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
从己方牌库随机检索1张基础费用>=7的卡牌加入手牌；若觉醒，重复5次对随机1个敌方随从造成2点伤害，否则重复2次。
**原文描述**
随机将1张「原始费用为7以上的卡牌」，由自己的牌堆抽取到手牌中。
随机给予1个敌方的随从2点伤害。此行动将进行2次。如果觉醒 状态已发动，则会由原本的2次转变为5次。
**结论**
通过

---

### 129441010 《黑苍之绊·法露特与米莉亚姆》
**PyAST**
```
card 129441010 "黑苍之绊·法露特与米莉亚姆" (Follower, clan=龙, cost=6, atk=4, life=6, rarity=4):
    keywords: [storm]
    strike:
        select self:hand<Follower> Random(1) where has clan 龙
        buff $selected +2/+2
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 龙
        if ctr:max_pp >= 10:
            grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
疾驰。攻击时：随机使己方手牌中1张龙族随从卡+2/+2。入场曲：从己方牌库随机检索1张龙族随从卡加入手牌；若最大PP>=10，自身获得1回合可攻击2次。
**原文描述**
疾驰 
攻击时 随机给予1张自己手牌中的龙族随从卡+2/+2效果。
入场曲 随机将1张龙族随从卡，由自己的牌堆抽取到手牌中。如果自己的能量点最大值为10，则会使这个随从获得「1回合中可进行2次攻击」效果。
**结论**
通过

---

### 129441020 《邪智之龙·法夫纳》
**PyAST**
```
card 129441020 "邪智之龙·法夫纳" (Follower, clan=龙, cost=8, atk=8, life=10, rarity=4):
    fanfare:
        deal 8 damage to self:board<Follower> other All
        deal 8 damage to opponent:board<Follower> All
        grant_ability to self:leader:
            turn_end turn=Self:
                counter X on $self = 5 - count(self:board<Follower> All)
                if count(opponent:board<Follower> All) > 0:
                    deal ctr:X damage to opponent:board<Follower> Random(1)
                else:
                    deal ctr:X damage to opponent:leader
```
**真实效果**
入场曲：对其他己方全体随从与敌方全体随从造成8点伤害；赋予己方主战者「己方回合结束时：计算5-己方场上随从数X，若敌方场上有随从则对随机1个敌方随从造成X点伤害，否则对敌方主战者造成X点伤害」。
**原文描述**
入场曲 给予其他随从全体8点伤害。这场对战中，给予自己的主战者「自己的回合结束时，如果敌方的战场上有随从，则会随机给予1个敌方的随从X点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。X为5减去自己战场上的随从数后的数值」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 129441030 《灭世巨鲨》
**PyAST**
```
card 129441030 "灭世巨鲨" (Follower, clan=龙, cost=5, atk=5, life=2, rarity=4):
    accelerate #129441030 (cost=1):
        on_play:
            spawn 2 #900441370 to Deck
            buff self:deck<Follower> All where has clan 龙 +0/+1
    keywords: [rush]
    fanfare:
        summon 1 #129441030
    last_words:
        buff self:deck<Follower> All where has clan 龙 +0/+2
```
**真实效果**
激奏1：将2张 #900441370 加入己方牌库，使己方牌库中所有龙族随从获得+0/+1。本体：突进。入场曲：召唤1个 #129441030。谢幕曲：使己方牌库中所有龙族随从获得+0/+2。
**原文描述**
激奏 1； 增加2张珊瑚鲨卡牌到牌堆中。给予自己牌堆中全部的龙族随从卡+0/+1效果。
---------- 
突进 
入场曲 召唤1只灭世巨鲨到战场上。
谢幕曲 给予自己牌堆中全部的龙族随从卡+0/+2效果。
**结论**
通过

---

### 129511010 《绽樱幽灵》
**PyAST**
```
card 129511010 "绽樱幽灵" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        draw 1
        pay shadow(4):
            evolve $self
```
**真实效果**
入场曲：抽1张牌；死灵术4：进化自身。
**原文描述**
入场曲 抽取1张卡牌。唤灵 4； 使这个随从进化。
**结论**
通过

---

### 129511020 《幽灵之友》
**PyAST**
```
card 129511020 "幽灵之友" (Follower, clan=死灵术士, cost=1, atk=0, life=1, rarity=2):
    on_banish on(self:board<Follower> other All):
        gain_shadows 1
    fanfare:
        summon 1 #900511020
```
**真实效果**
当其他己方随从被消失时，获得1个墓地。入场曲：召唤1个 #900511020。
**原文描述**
当自己的其他随从消失时，自己的墓场+1。
入场曲 召唤1个怨灵到战场上。
**结论**
通过

---

### 129511030 《骸骨掠夺者》
**PyAST**
```
card 129511030 "骸骨掠夺者" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900514010
        set_cost self:hand<Card> All where base_card_id==900514010 to 1
```
**真实效果**
守护。入场曲：将1张 #900514010 加入手牌，并使己方手牌中所有 #900514010 费用变为1。
**原文描述**
守护 
入场曲 增加1张骸骨爆裂卡牌到手牌中。使其费用转变为1。
**结论**
通过

---

### 129511040 《骷髅掠食怪》
**PyAST**
```
card 129511040 "骷髅掠食怪" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    turn_start turn=Self:
        restore 1 life to self:leader
        if count(self:hand<Card> All where base_card_id==900511010) > 0:
            select self:hand<Card> Random(1) where base_card_id==900511010
            discard $selected
            draw 1
    fanfare [enhance(6)]:
        add_to_hand 1 #900511010
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            evolve $self
```
**真实效果**
己方回合开始时：回复己方主战者1点生命，若手牌中有 #900511010 则随机舍弃1张并抽1张牌。入场曲 爆能强化6：将1张 #900511010 加入手牌；若爆能6，选择1个敌方随从破坏并进化自身。
**原文描述**
自己的回合开始时，回复自己的主战者1点生命值。如果自己的手牌中有骸骨士兵，则会随机舍弃1张该卡牌，并抽取1张卡牌。
入场曲 增加1张骸骨士兵卡牌到手牌中。
爆能强化 6； 破坏1个敌方的随从。使这个随从进化。
**结论**
通过

---

### 129521010 《亡骸复活者》
**PyAST**
```
card 129521010 "亡骸复活者" (Follower, clan=死灵术士, cost=3, atk=2, life=1, rarity=2):
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            draw 2
```
**真实效果**
入场曲：葬送1张随从，若葬送成功则抽2张牌。
**原文描述**
入场曲 如果葬送 已发动，则会抽取2张卡牌。
**结论**
通过

---

### 129521020 《返魂的小提琴家》
**PyAST**
```
card 129521020 "返魂的小提琴家" (Follower, clan=死灵术士, cost=5, atk=2, life=2, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1) -> $t
        if prop:Cost($t) <= 5 and not has clan 死灵术士($t):
            spawn_copy 1 of $t to Board
        destroy $t
        evolve $self
```
**真实效果**
入场曲：选择1个敌方随从，若其费用<=5且不是死灵术士随从，召唤1个其复制体到己方场上；破坏该敌方随从并进化自身。
**原文描述**
入场曲 指定1个敌方的随从，并将其破坏。如果指定的是「费用为5以下的非唤灵师随从」，则会使1个与之同名的随从进入自己的战场。使这个随从进化。
**结论**
通过

---

### 129524010 《骇人大镰》
**PyAST**
```
card 129524010 "骇人大镰" (Spell, clan=死灵术士, cost=5, rarity=2):
    on_play:
        grant_ability to opponent:leader:
            turn_start turn=Self:
                select self:hand Random(1)
                discard $selected
                lose_this_ability
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where prop:BaseCost == 4) > 0:
            pay shadow(8):
                discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Hand where prop:BaseCost == 4
                reduce_cost self:hand<Card> All where has clan 死灵术士 by 4 [dur=ThisTurn]
```
**真实效果**
赋予敌方主战者「己方回合开始时：随机舍弃1张手牌，然后失去此能力」。若本局己方曾有基础费用为4的随从被破坏，死灵术8：从本局被破坏的己方随从中随机发现1张基础费用为4的随从加入手牌，本回合中使己方手牌中所有死灵术士卡牌费用-4。
**原文描述**
给予敌方的主战者「下个自己的回合开始时，随机舍弃1张手牌」效果。
如果本次对战中已有「费用为4的自己的随从」被破坏，则会发动唤灵 8； 增加1张与之同名的随从卡到手牌中。到回合结束为止，使其费用-4。（如果为复数，则会在其中随机选择）
**结论**
通过

---

### 129531010 《索魂魔》
**PyAST**
```
card 129531010 "索魂魔" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=3):
    on_necromancy turn=Self on(self:leader):
        draw 1
    fanfare:
        pay shadow(6):
            recover_ep 1
```
**真实效果**
己方回合发动死灵术时，抽1张牌。入场曲：死灵术6：回复1点EP。
**原文描述**
自己的回合中，当自己发动唤灵 时，抽取1张卡牌。
入场曲 唤灵 6； 回复自己的进化点 1点。
**结论**
通过

---

### 129531020 《死尸驱除者》
**PyAST**
```
card 129531020 "死尸驱除者" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=3):
    accelerate #129531020 (cost=0):
        on_play:
            pay shadow(4):
                summon 1 #900511440
                grant_ability to $created:
                    last_words:
                        deal 1 damage to opponent:leader
    keywords: [rush]
    fanfare:
        summon 2 #900511440
        grant_ability to self:board<Follower> All where base_card_id==900511440:
            last_words:
                deal 1 damage to opponent:leader
        pay shadow(8):
            evolve self:board<Follower> All where base_card_id==900511440
```
**真实效果**
激奏0：死灵术4：召唤1个 #900511440，赋予其「谢幕曲：对敌方主战者造成1点伤害」。本体：突进。入场曲：召唤2个 #900511440，赋予己方场上所有 #900511440「谢幕曲：对敌方主战者造成1点伤害」；死灵术8：使己方场上所有 #900511440 进化。
**原文描述**
激奏 0； 唤灵 4； 召唤1个傀儡到战场上。给予该随从「谢幕曲 给予敌方的主战者1点伤害」效果。
---------- 
突进 
入场曲 召唤2个傀儡到战场上。给予上述随从「谢幕曲 给予敌方的主战者1点伤害」效果。唤灵 8； 使其全数进化。
**结论**
通过

---

### 129534010 《魔炎斩击》
**PyAST**
```
card 129534010 "魔炎斩击" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play:
        deal 2 damage to opponent:leader
        pay shadow(4):
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
对敌方主战者造成2点伤害；死灵术4：对敌方全体随从造成2点伤害。
**原文描述**
给予敌方的主战者2点伤害。
唤灵 4； 给予敌方的随从全体2点伤害。
**结论**
通过

---

### 129541010 《冥境咆哮犬·凯尔贝洛斯》
**PyAST**
```
card 129541010 "冥境咆哮犬·凯尔贝洛斯" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    on_necromancy turn=Self on(self:leader):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        if ctr:evolve_count >= 1:
            add_to_hand 1 #900541010
            set_cost self:hand<Card> All where base_card_id==900541010 to 0
        else:
            add_to_hand 1 #900541020
            set_cost self:hand<Card> All where base_card_id==900541020 to 0
```
**真实效果**
己方回合发动死灵术时，对敌方主战者造成1点伤害，回复己方主战者1点生命。入场曲：若己方进化次数>=1，将1张 #900541010 加入手牌并使其费用变为0；否则将1张 #900541020 加入手牌并使其费用变为0。
**原文描述**
自己的回合中，当自己发动唤灵 时，给予敌方的主战者1点伤害。回复自己的主战者1点生命值。
入场曲 增加1张冥界斗犬·欧特鲁斯卡牌到手牌中。使其费用转变为0。上个自己的回合中如果自己的随从已进化，则会由原本的冥界斗犬·欧特鲁斯转变为增加冥河引渡者·凯伦卡牌到手牌中。
**结论**
错误：PyAST将「上个自己的回合中自己的随从已进化」写成了本局进化次数>=1(ctr:evolve_count >= 1)

---

### 129541020 《不灭航海家》
**PyAST**
```
card 129541020 "不灭航海家" (Follower, clan=死灵术士, cost=7, atk=2, life=4, rarity=4):
    on_enter on(self:board<Follower> All where (base_card_id==900511440 or base_card_id==900541030)):
        grant_keyword storm to $trigger
    fanfare:
        summon 1 #900511440
        summon 1 #900541030
        invoke_ability OnPlay on self:board<Follower> Random(1) where base_card_id==900541030
    last_words:
        summon 1 #129541020
```
**真实效果**
每当 #900511440 或 #900541030 进入己方战场时，赋予其疾驰。入场曲：召唤 #900511440 和 #900541030 各1个，并触发 #900541030 的入场曲。谢幕曲：召唤1个 #129541020。
**原文描述**
当傀儡或航海家傀儡进入自己的战场时，给予该随从疾驰 效果。
入场曲 召唤1个傀儡与1个航海家傀儡到战场上。使该航海家傀儡的入场曲 能力发动1次。
谢幕曲 召唤1个不灭航海家到战场上。
**结论**
通过

---

### 129541030 《死亡摇篮·命忒》
**PyAST**
```
card 129541030 "死亡摇篮·命忒" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            tutor self:deck<Follower> Random(1) where has necromancy
```
**真实效果**
入场曲：葬送1张随从，若葬送成功则从己方牌库随机检索1张拥有死灵术的随从卡加入手牌。
**原文描述**
入场曲 如果葬送 已发动，则会随机将1张「有唤灵 效果的随从卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129611010 《血剑锻造师》
**PyAST**
```
card 129611010 "血剑锻造师" (Follower, clan=吸血鬼, cost=6, atk=5, life=6, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
守护。入场曲：选择1个敌方随从造成5点伤害，使己方主战者直到敌方回合结束为止处于复仇状态。
**原文描述**
守护 
入场曲 给予1个敌方的随从5点伤害。到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动反击 状态。
**结论**
错误：PyAST持续时间为UntilEndOfOpponentTurn，原文为「到下个自己的回合结束为止」

---

### 129611020 《恶魔小队长》
**PyAST**
```
card 129611020 "恶魔小队长" (Follower, clan=吸血鬼, cost=2, atk=0, life=1, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            repeat 3 times:
                summon 1 #900611160
        else:
            summon 1 #900611160
```
**真实效果**
入场曲 爆能强化5：若爆能5，召唤3个 #900611160；否则召唤1个 #900611160。
**原文描述**
入场曲 召唤1个恶魔到战场上。
爆能强化 5； 由原本的1个转变为3个。
**结论**
通过

---

### 129611030 《假面绅士》
**PyAST**
```
card 129611030 "假面绅士" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            evolve $self
```
**真实效果**
入场曲：若己方处于复仇状态，进化自身。
**原文描述**
入场曲 如果反击 状态已发动，则会使这个随从进化。
**结论**
通过

---

### 129614010 《血腥演奏》
**PyAST**
```
card 129614010 "血腥演奏" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(2) where has clan 吸血鬼 -> $a
        counter ATK on $self = maxof:Attack($a)
        counter LIF on $self = maxof:Life($a)
        deal ctr:ATK damage to opponent:board<Follower> All
        restore ctr:LIF life to self:leader
```
**真实效果**
选择2个己方吸血鬼随从，对敌方全体随从造成「所选随从中最大攻击力」点伤害，回复己方主战者「所选随从中最大生命值」点生命。
**原文描述**
指定2个自己的暗夜眷属随从。给予敌方的随从全体与「前者的攻击」等量的伤害。回复自己的主战者与「后者的生命值」等量的生命值。
（有2个可指定的随从时才可使用）
**结论**
错误：PyAST取所选2个随从的最大攻击力和最大生命值，而非「前者攻击力/后者生命值」

---

### 129621010 《恶魔护士》
**PyAST**
```
card 129621010 "恶魔护士" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        pass
    last_words:
        deal 1 damage to self:leader
        draw 1
```
**真实效果**
谢幕曲：对己方主战者造成1点伤害，抽1张牌。
**原文描述**
入场曲 谢幕曲 给予自己的主战者1点伤害。抽取1张卡牌。
**结论**
通过

---

### 129621020 《阔步巨蝎》
**PyAST**
```
card 129621020 "阔步巨蝎" (Follower, clan=吸血鬼, cost=7, atk=5, life=10, rarity=3):
    keywords: [rush, bane, ward]
    last_words:
        deal 5 damage to opponent:leader
```
**真实效果**
突进、必杀、守护。谢幕曲：对敌方主战者造成5点伤害。
**原文描述**
突进 
毁灭 
守护 
谢幕曲 给予敌方的主战者5点伤害。
**结论**
通过

---

### 129624010 《公主们的遨游》
**PyAST**
```
card 129624010 "公主们的遨游" (Spell, clan=吸血鬼, cost=0, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900641370
            option 2:
                add_to_hand 1 #900641380
```
**真实效果**
抉择：将1张 #900641370 或 #900641380 加入手牌。
**原文描述**
·魔眼蛇神·美杜莎
·暗夜公主·斑比
增加1张抉择 所指定的卡牌到手牌中。
**结论**
通过

---

### 129631010 《饥欲之王·葛帝尔》
**PyAST**
```
card 129631010 "饥欲之王·葛帝尔" (Follower, clan=吸血鬼, cost=2, atk=1, life=2, rarity=3):
    keywords: [drain]
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1) -> $t
            destroy $t
            draw 2
            if is Evolved($t):
                evolve $self
```
**真实效果**
吸血。入场曲：若场上有其他己方随从，选择1个破坏并抽2张牌；若该被破坏随从已进化，进化自身。
**原文描述**
虹吸 
入场曲 如果自己的战场上有其他随从，则会破坏其中1个随从，并抽取2张卡牌。如果指定的是进化后随从，则会使这个随从进化。
**结论**
通过

---

### 129631020 《魔性扇动者》
**PyAST**
```
card 129631020 "魔性扇动者" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
无效果（白板）。
**原文描述**

**结论**
通过

---

### 129634010 《无尽痛楚》
**PyAST**
```
card 129634010 "无尽痛楚" (Spell, clan=吸血鬼, cost=5, rarity=3):
    on_play:
        if ctr:ep@self > ctr:ep@opp:
            deal 5 damage to self:board<Follower> All
            deal 5 damage to opponent:board<Follower> All
        else:
            deal 3 damage to self:board<Follower> All
            deal 3 damage to opponent:board<Follower> All
        grant_ability to self:leader:
            on_enter turn=Self max=1 on(self:board<Follower> All):
                deal 2 damage to $trigger
                deal 2 damage to self:leader
                deal 2 damage to opponent:leader
        grant_ability to opponent:leader:
            on_enter turn=Self max=1 on(opponent:board<Follower> All):
                deal 2 damage to $trigger
                deal 2 damage to self:leader
                deal 2 damage to opponent:leader
```
**真实效果**
若己方EP大于敌方EP，对双方全体随从造成5点伤害，否则造成3点伤害。赋予双方主战者「己方回合中每当有己方随从进入战场时（每回合限1次），对该随从造成2点伤害，对双方主战者各造成2点伤害」。
**原文描述**
给予双方的随从全体3点伤害。如果自己剩余的进化点多于敌方的进化点，则会由原本的3点伤害转变为5点伤害。（若该回合尚未进化解禁，则剩余进化点为0）
这场对战中，给予双方的主战者「当随从进入自己的战场时，给予该随从与双方的主战者各2点伤害，此效果每个自己的回合仅限发动1次」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 129641010 《芭伦·完美之念》
**PyAST**
```
card 129641010 "芭伦·完美之念" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900041310
            option 2:
                add_to_hand 1 #900641390
        set_cost self:hand<Card> All where (base_card_id==900041310 or base_card_id==900641390) to 1
        if ctr:evolve_count >= 5:
            evolve $self
```
**真实效果**
入场曲：抉择将 #900041310 或 #900641390 加入手牌，并使己方手牌中该卡费用变为1；若本局进化次数>=5，进化自身。
**原文描述**
·饥欲的猫头鹰
·豹狮魔兽
入场曲 增加1张抉择 所指定的卡牌到手牌中。使其费用转变为1。
入场曲 如果「这场对战中，自己的随从进化的次数」为5次以上，则会使这个随从进化。
**结论**
通过

---

### 129641020 《终焉魔狼·芬里尔》
**PyAST**
```
card 129641020 "终焉魔狼·芬里尔" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=4):
    keywords: [rush, max_attacks_per_turn(2)]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            destroy $opposing
            evolve $self
```
**真实效果**
突进、1回合可攻击2次。攻击时：若攻击目标不是敌方主战者，破坏交战的敌方随从并进化自身。
**原文描述**
如果反击 状态未发动，则无法使用进化点进化。（能力可以使这个随从进化）
突进 
1回合中可进行2次攻击。
攻击时 如果对随从进行攻击，则会在计算伤害之前破坏该随从。使这个随从进化。
**结论**
错误：PyAST缺少「如果反击状态未发动，则无法使用进化点进化」的限制

---

### 129641030 《转轮魔神》
**PyAST**
```
card 129641030 "转轮魔神" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=4):
    turn_start zone=Deck turn=Self if ctr:evolve_count >= 5:
        invoke_self
    keywords: [rush]
    fanfare:
        restore 3 life to self:leader
    last_words:
        spawn 1 #129641030 to Deck
```
**真实效果**
瞬念召唤：己方回合开始时，若进化次数>=5，从牌库召唤自身。突进。入场曲：回复己方主战者3点生命。谢幕曲：将1张 #129641030 加入己方牌库。
**原文描述**
瞬念召唤 自己的回合开始时，如果「这场对战中，自己的随从进化的次数」为5次以上，则会将1张攻击为5以下的转轮魔神卡牌，由自己的牌堆召唤到战场上。
---------- 
突进 
入场曲 回复自己的主战者3点生命值。
谢幕曲 增加1张转轮魔神卡牌到牌堆中。使其费用转变为1。给予该卡牌+5/+5效果。
**结论**
错误：瞬念召唤未限制「攻击为5以下」；谢幕曲加入牌库的转轮魔神未将费用变为1且未给予+5/+5

---

### 129711010 《仙狐巡礼者》
**PyAST**
```
card 129711010 "仙狐巡礼者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900711520
        set_cost self:hand<Card> All where base_card_id==900711520 to 1
```
**真实效果**
入场曲：将1张 #900711520 加入手牌并使其费用变为1。
**原文描述**
入场曲 增加1张僧侣的圣水卡牌到手牌中。使其费用转变为1。
**结论**
通过

---

### 129711020 《采集药草的兔人》
**PyAST**
```
card 129711020 "采集药草的兔人" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=1):
    turn_end turn=Self:
        banish opponent:board<Follower> All where prop:Life <= 4
```
**真实效果**
己方回合结束时：使敌方场上所有生命值<=4的随从消失。
**原文描述**
自己的回合结束时，使生命值为4以下的敌方随从全部消失。
**结论**
通过

---

### 129713010 《禁忌的祭坛》
**PyAST**
```
card 129713010 "禁忌的祭坛" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(4)
    last_words:
        destroy self:board<Follower> All
        destroy opponent:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            advance_countdown $self by 4
```
**真实效果**
倒数4。谢幕曲：破坏双方场上所有随从。入场曲 爆能强化6：使自身倒数减少4。
**原文描述**
吟唱 4
谢幕曲 破坏双方战场上的全体随从。
入场曲 爆能强化 6； 使这个护符减少4回合吟唱。
**结论**
通过

---

### 129713020 《洁净的喷泉》
**PyAST**
```
card 129713020 "洁净的喷泉" (Amulet, clan=主教, cost=1, rarity=2):
    countdown(4)
    fanfare:
        advance_countdown $self by ctr:evolve_count
    last_words:
        restore 2 life to self:leader
        draw 2
```
**真实效果**
倒数4。入场曲：使自身倒数减少「本局进化次数」。谢幕曲：回复己方主战者2点生命，抽2张牌。
**原文描述**
吟唱 4
入场曲 使这个护符的吟唱 减少与「这场对战中，自己的随从进化的次数」等量的回合数。
谢幕曲 回复自己的主战者2点生命值。抽取2张卡牌。
**结论**
通过

---

### 129721010 《神圣翼猫》
**PyAST**
```
card 129721010 "神圣翼猫" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
入场曲：若己方场上有护符，进化自身。
**原文描述**
入场曲 如果自己的战场上有护符，则会使这个随从进化。
**结论**
通过

---

### 129721020 《绿松石修女》
**PyAST**
```
card 129721020 "绿松石修女" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=2):
    crystallize #129721020 (cost=1):
        countdown(3)
        last_words:
            summon 1 #129721020
    keywords: [ward]
    on_attack on(self:board<Follower> All where (has storm and has ward)):
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
结晶1：倒数3，谢幕曲：召唤1个 #129721020。本体：守护。每当己方同时拥有疾驰和守护的随从攻击时，对敌方全体随从造成1点伤害。
**原文描述**
结晶 1； 吟唱 3
谢幕曲 召唤1个绿松石修女到战场上。
---------- 
守护 
当自己「有疾驰 与守护 效果的随从」进行攻击时，给予敌方的随从全体1点伤害。
**结论**
通过

---

### 129724010 《宝石光耀》
**PyAST**
```
card 129724010 "宝石光耀" (Spell, clan=主教, cost=1, rarity=1):
    on_play:
        tutor self:deck<Amulet> Random(1)
        if ctr:crystallize_count >= 5:
            select self:board<Follower> Random(1)
            buff $selected +1/+3
```
**真实效果**
从己方牌库随机检索1张护符卡加入手牌；若本局结晶次数>=5，随机使1个己方随从获得+1/+3。
**原文描述**
随机将1张护符卡，由自己的牌堆抽取到手牌中。
如果自己在这场对战中已发动结晶 的卡牌为5张以上，则会随机给予1个自己的随从+1/+3效果。
**结论**
通过

---

### 129731010 《神域之狼》
**PyAST**
```
card 129731010 "神域之狼" (Follower, clan=主教, cost=5, atk=2, life=2, rarity=3):
    crystallize #129731010 (cost=2):
        countdown(2)
        last_words:
            summon 1 #129731010
    on_enter on($self):
        if count(self:board<Amulet> All) > 0:
            evolve $self
    keywords: [ward]
    fanfare:
        summon 1 #129731010
    last_words:
        restore 2 life to self:leader
```
**真实效果**
结晶2：倒数2，谢幕曲：召唤1个 #129731010。当自身进入战场时，若己方场上有护符，进化自身。守护。入场曲：召唤1个 #129731010。谢幕曲：回复己方主战者2点生命。
**原文描述**
结晶 2； 吟唱 2
谢幕曲 召唤1只神域之狼到战场上。
---------- 
进入战场时，如果自己的战场上有护符，则会使这个随从进化。
守护 
入场曲 召唤1只神域之狼到战场上。
谢幕曲 回复自己的主战者2点生命值。
**结论**
通过

---

### 129731020 《玉兔治疗师》
**PyAST**
```
card 129731020 "玉兔治疗师" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=3):
    turn_end turn=Self:
        restore 5 life to self:board<Follower> All where base_card_id==120721010
    fanfare:
        summon 1 #120721010
        recover_ep 1
```
**真实效果**
己方回合结束时：回复己方场上所有 #120721010 5点生命。入场曲：召唤1个 #120721010，回复1点EP。
**原文描述**
自己的回合结束时，回复全部自己的跃剑月兔妖5点生命值。
入场曲 召唤1个跃剑月兔妖到战场上。回复自己的进化点 1点。
**结论**
通过

---

### 129732010 《烈风巨镰》
**PyAST**
```
card 129732010 "烈风巨镰" (Amulet, clan=主教, cost=6, rarity=2):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    aura:
        damage_modifier DealtDelta amount=1 increase on self:leader
    fanfare:
        if count(self:board<Amulet> other All where base_card_id==129732010) > 0:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            destroy $self
```
**真实效果**
每当己方回合己方随从进化时，手牌中自身费用-1。光环：己方主战者造成的伤害+1。入场曲：若己方场上有其他 #129732010，选择1个敌方随从破坏，并破坏自身。
**原文描述**
自己的回合中，当自己的随从进化时，使自己手牌中的这张卡牌费用-1。
---------- 
只要这个护符在战场上，给予自己的主战者「使自己的随从、法术、护符，及主战者所造成的伤害+1」效果。（攻击与能力所造成的伤害皆会+1）
入场曲 如果自己的战场上有其他的烈风巨镰，则会破坏1个敌方的随从与这个护符。
**结论**
通过

---

### 129741010 《白翼的慈爱·埃忒耳》
**PyAST**
```
card 129741010 "白翼的慈爱·埃忒耳" (Follower, clan=主教, cost=4, atk=1, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        if ctr:evolve_count >= 5:
            discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where (has clan 主教 and prop:Cost < ctr:max_pp and base_card_id != 129741010)
            invoke_ability OnPlay on $created
        else:
            discover 1 from self:deck<Follower> sort=Cost -desc Random(1) offer=1 to Board where (has clan 主教 and prop:Cost < ctr:max_pp and base_card_id != 129741010)
```
**真实效果**
守护。入场曲：从己方牌库中检索费用最高且小于己方最大PP的非 #129741010 主教随从召唤到场上；若本局进化次数>=5，触发其入场曲。
**原文描述**
守护 
入场曲 于费用低于「自己的能量点最大值」的主教随从卡中，随机将费用最高的1张（白翼的慈爱·埃忒耳除外），由自己的牌堆召唤到战场上。如果「这场对战中，自己的随从进化的次数」为5次以上，且该卡牌拥有入场曲 能力（抉择 与指定对象的能力除外），则使其发动1次。
**结论**
通过

---

### 129741020 《神谕的启程·贞德》
**PyAST**
```
card 129741020 "神谕的启程·贞德" (Follower, clan=主教, cost=7, atk=3, life=3, rarity=4):
    on_play on(self:hand<Follower> All):
        if ctr:combo >= 3:
            evolve $self
            deal 5 damage to opponent:board<Follower> All
    fanfare:
        counter pp by 4
```
**真实效果**
当己方使用随从卡时，若combo>=3，进化自身并对敌方全体随从造成5点伤害。入场曲：回复4点PP。
**原文描述**
当自己使用随从卡时，如果该卡牌为本回合中使用的第3张以上的卡牌，则会使这个随从进化。给予敌方的随从全体5点伤害。
入场曲 回复自己的能量点 4点。
**结论**
通过

---

### 129741030 《圣铠使徒》
**PyAST**
```
card 129741030 "圣铠使徒" (Follower, clan=主教, cost=8, atk=5, life=5, rarity=4):
    accelerate #129741030 (cost=1):
        on_play:
            repeat 3 times:
                deal 1 damage to opponent:board<Follower> Random(1)
    fanfare:
        counter X on $self = ctr:evolve_count
        repeat ctr:X times:
            select opponent:board<Follower> +leader Random(1)
            deal 2 damage to $selected
            restore 1 life to self:leader
```
**真实效果**
激奏1：重复3次对随机1个敌方随从造成1点伤害。入场曲：重复「本局进化次数」次「对随机1个敌方随从或敌方主战者造成2点伤害，回复己方主战者1点生命」。
**原文描述**
激奏 1； 随机给予1个敌方的随从1点伤害。此行动将进行3次。
---------- 
入场曲 「随机给予敌方的主战者或1个敌方的随从2点伤害。回复自己的主战者1点生命值」此行动将进行X次。X为「这场对战中，自己的随从进化的次数」。上限为10次。
**结论**
错误：PyAST缺少「上限为10次」的限制

---

### 129811010 《妖精傀儡》
**PyAST**
```
card 129811010 "妖精傀儡" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            add_to_hand 3 #900811010
            summon 2 #900841510
        else:
            if ctr:pp_at_play >= 6:
                add_to_hand 3 #900811010
                summon 1 #900841510
            else:
                add_to_hand 1 #900811010
```
**真实效果**
入场曲 爆能强化8：若爆能8，将3张 #900811010 加入手牌并召唤2个 #900841510；否则若爆能6，将3张 #900811010 加入手牌并召唤1个 #900841510；否则将1张 #900811010 加入手牌。
**原文描述**
入场曲 增加1张悬丝傀儡卡牌到手牌中。
爆能强化 6； 由原本的1张转变为3张。召唤1个傀儡龙到战场上。
爆能强化 8； 由原本的1个转变为2个。
**结论**
通过

---

### 129811020 《机关雄狮》
**PyAST**
```
card 129811020 "机关雄狮" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        spawn 4 #900811030 to Deck
```
**真实效果**
守护。入场曲：将4张 #900811030 加入己方牌库。
**原文描述**
守护 
入场曲 增加4张神秘的创造物卡牌到牌堆中。使上述卡牌费用转变为1。
**结论**
错误：PyAST未将加入牌库的神秘的创造物费用转变为1

---

### 129811030 《喷射旋棍手》
**PyAST**
```
card 129811030 "喷射旋棍手" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=3):
    keywords: [storm]
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            spawn 4 #900841430 to Deck
        else:
            spawn 4 #900811040 to Deck
```
**真实效果**
疾驰。入场曲：若本局被破坏的己方创造物种类>=6，将4张 #900841430 加入己方牌库；否则将4张 #900811040 加入己方牌库。
**原文描述**
疾驰 
入场曲 增加4张解析的创造物卡牌到牌堆中。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会由原本的解析的创造物转变为增加4张迅袭的创造物卡牌到牌堆中。使上述卡牌费用转变为1。
**结论**
错误：PyAST未将加入牌库的创造物费用转变为1

---

### 129814010 《机械的暴走》
**PyAST**
```
card 129814010 "机械的暴走" (Spell, clan=复仇者, cost=3, rarity=1):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            repeat 3 times:
                summon 1 #900841530
            grant_keyword storm to self:board<Follower> All where base_card_id==900841530
        else:
            repeat 3 times:
                summon 1 #900011050
            grant_keyword rush to self:board<Follower> All where base_card_id==900011050
```
**真实效果**
爆能强化9：若爆能9，召唤3个 #900841530 并使其获得疾驰；否则召唤3个 #900011050 并使其获得突进。
**原文描述**
召唤3个生产器械到战场上。给予上述随从突进 效果。
爆能强化 9； 由原本的生产器械转变为召唤空翔战机到战场上。由原本的突进 转变为疾驰 效果。
**结论**
通过

---

### 129821010 《虚伪双翼·伊里娜》
**PyAST**
```
card 129821010 "虚伪双翼·伊里娜" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 4 #900841410 to Deck
```
**真实效果**
入场曲：将4张 #900841410 加入己方牌库。
**原文描述**
入场曲 增加4张锋锐的创造物卡片到牌堆中。
**结论**
通过

---

### 129821020 《织系丝线·艾葳米亚》
**PyAST**
```
card 129821020 "织系丝线·艾葳米亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 2 #900811030 to Deck
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            evolve $self
```
**真实效果**
入场曲：将2张 #900811030 加入己方牌库；若本局被破坏的己方创造物种类>=6，进化自身。
**原文描述**
入场曲 增加2张神秘的创造物卡牌到牌堆中。使上述卡牌费用转变为1。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会使这个随从进化。
**结论**
错误：PyAST未将加入牌库的神秘的创造物费用转变为1

---

### 129824010 《混沌暗息》
**PyAST**
```
card 129824010 "混沌暗息" (Spell, clan=复仇者, cost=1, rarity=4):
    on_play:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 129824010)
        if ctr:X >= 5:
            summon 1 #900841520
        else:
            deal ctr:X damage to opponent:board<Follower> Random(1)
            spawn 3 #129824010 to Deck
            grant_ability to self:leader:
                turn_end turn=Self:
                    draw 1
                    lose_this_ability
```
**真实效果**
统计本局己方已使用的 #129824010 数量X；若X>=5，召唤1个 #900841520；否则对随机1个敌方随从造成X点伤害，将3张 #129824010 加入己方牌库，赋予己方主战者「己方回合结束时：抽1张牌，然后失去此能力」。
**原文描述**
如果X为4以下，则会随机给予1个敌方的随从X点伤害。增加3张混沌暗息卡牌到牌堆中。本回合结束时，抽取1张卡牌。
如果为5以上，则会召唤1个混沌之暗·辛恩到战场上。
X为「本次对战中自己已使用的混沌暗息卡牌张数（不包含本卡牌）」。
**结论**
通过

---

### 129831010 《门扉解放者·拉姿莉》
**PyAST**
```
card 129831010 "门扉解放者·拉姿莉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        spawn 2 #900811050 to Deck
        tutor self:deck<Spell> Random(1) where prop:Cost == 1
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            recover_ep 1
```
**真实效果**
入场曲：将2张 #900811050 加入己方牌库，从己方牌库随机检索1张1费法术卡加入手牌；若本局被破坏的己方创造物种类>=6，回复1点EP。
**原文描述**
入场曲 增加2张绚烂的创造物卡牌到牌堆中。使上述卡牌费用转变为1。随机将1张费用为1的法术卡，由自己的牌堆抽取到手牌中。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会回复自己的进化点 1点。
**结论**
错误：PyAST未将加入牌库的绚烂的创造物费用转变为1

---

### 129831020 《失却记忆·贾丝珀》
**PyAST**
```
card 129831020 "失却记忆·贾丝珀" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            grant_keyword free_evolve to $self
```
**真实效果**
入场曲：若本局被破坏的己方创造物种类>=6，自身获得免费进化。
**原文描述**
入场曲 如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会获得「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 129834010 《遗物的同步》
**PyAST**
```
card 129834010 "遗物的同步" (Spell, clan=复仇者, cost=0, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900841190
            option 2:
                add_to_hand 1 #900841500
```
**真实效果**
抉择：将1张 #900841190 或 #900841500 加入手牌。
**原文描述**
·丝碧涅的创造物
·神秘的遗物·丝碧涅与璐契儿
增加1张抉择 所指定的卡牌到手牌中。
**结论**
通过

---

### 129841010 《混沌的终幕·辛恩》
**PyAST**
```
card 129841010 "混沌的终幕·辛恩" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=4):
    keywords: [cannot_evolve_with_ep, ward]
    fanfare:
        if ctr:evolve_count >= 5:
            evolve $self
```
**真实效果**
不能使用EP进化、守护。入场曲：若本局进化次数>=5，进化自身。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化）
守护 
入场曲 如果「这场对战中，自己的随从进化的次数」为5次以上，则会使这个随从进化。
**结论**
通过

---

### 129841020 《天降曙光·蕾德拉菲雅》
**PyAST**
```
card 129841020 "天降曙光·蕾德拉菲雅" (Follower, clan=复仇者, cost=9, atk=7, life=7, rarity=4):
    crystallize #129841020 (cost=1):
        countdown(10)
        on_enter on(self:board<Follower> All where has trait 创造物):
            grant_keyword rush to $trigger
            advance_countdown $self by 1
        last_words:
            summon 1 #129841020
    on_enter on(self:board<Follower> All where has trait 创造物):
        grant_keyword rush to $trigger
        grant_keyword ward to $trigger
    fanfare:
        counter X on $self = distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物)
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
```
**真实效果**
结晶1：倒数10；每当创造物随从进入己方战场时，赋予其突进并使自身倒数减少1；谢幕曲：召唤1个 #129841020。本体：每当创造物随从进入己方战场时，赋予其突进和守护。入场曲：对敌方全体随从与敌方主战者造成「本局被破坏的己方创造物种类数」点伤害。
**原文描述**
结晶 1； 吟唱 10
自己的回合中，每当创造物随从进入自己的战场时，给予该随从突进 效果。使这个护符减少1回合吟唱。
谢幕曲 召唤1个天降曙光·蕾德拉菲雅到战场上。
---------- 
自己的回合中，每当创造物随从进入自己的战场时，给予该随从突进 与守护 效果。
入场曲 给予敌方的主战者及敌方的随从全体与「本次对战中自己已被破坏的创造物卡名称之种类」等量的伤害。
**结论**
通过

---

### 129841030 《卫星侵略体》
**PyAST**
```
card 129841030 "卫星侵略体" (Follower, clan=复仇者, cost=7, atk=6, life=6, rarity=3):
    fanfare [enhance(8)]:
        banish self:board<Follower> other All
        banish opponent:board<Follower> All
        if ctr:pp_at_play >= 8:
            grant_ability to opponent:leader:
                turn_start turn=Self:
                    select self:hand Random(2)
                    discard $selected
                    lose_this_ability
```
**真实效果**
入场曲 爆能强化8：使其他己方全体随从与敌方全体随从消失；若爆能8，赋予敌方主战者「己方回合开始时：随机舍弃2张手牌，然后失去此能力」。
**原文描述**
入场曲 使其他的随从全部消失。
爆能强化 8； 给予敌方的主战者「下个自己的回合开始时，随机舍弃2张手牌」效果。
**结论**
通过

---

### 718141020 《幻狸老板娘·穗积》
**PyAST**
```
card 718141020 "幻狸老板娘·穗积" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:combo >= 5:
            counter X on $self = count(self:board<Follower> other All)
            banish self:board<Follower> other All
            discover ctr:X from self:deck<Follower> distinct Random(ctr:X) offer=ctr:X to Board where (has clan 精灵 and base_card_id != 718141020)
```
**真实效果**
入场曲：若combo>=5，计算其他己方随从数X，使其他己方全体随从消失，从己方牌库随机发现X张不同的非 #718141020 精灵随从召唤到场上。
**原文描述**
入场曲 本回合中如果已经使用的卡牌数为4张以上（不包含本卡牌），则会使自己的其他随从全部消失。随机将X张费用各不相同的精灵随从卡（幻狸老板娘·穗积除外），由自己的牌堆召唤到战场上。X为「因这张卡牌而消失的自己的随从数」。
**结论**
错误：PyAST按卡名去重(distinct)，原文为「费用各不相同」

---

### 718441010 《崇高的雳雷·罗玛洛尼雅》
**PyAST**
```
card 718441010 "崇高的雳雷·罗玛洛尼雅" (Follower, clan=龙, cost=4, atk=2, life=4, rarity=4):
    keywords: [rush, bane]
    strike:
        select self:hand<Follower> Random(1) where has clan 龙
        buff $selected +0/+2
        grant_keyword rush to $selected
        grant_keyword bane to $selected
    on_leave on($self):
        summon 1 #900441180
```
**真实效果**
突进、必杀。攻击时：随机使己方手牌中1张龙族随从卡获得+0/+2、突进、必杀。离场时：召唤1个 #900441180。
**原文描述**
突进 
毁灭 
攻击时 随机给予1张自己手牌中的龙族随从卡+0/+2与突进 及毁灭 效果。
离场时，召唤1个遗留的电击到战场上。（变身除外）
**结论**
通过

---

### 718841020 《永久之盾·席翁》
**PyAST**
```
card 718841020 "永久之盾·席翁" (Follower, clan=复仇者, cost=6, atk=4, life=8, rarity=4):
    accelerate #718841020 (cost=1):
        on_play:
            add_to_hand 1 #900841340
    keywords: [ward, cannot_destroy]
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    fanfare:
        add_to_hand 1 #900841340
        reduce_cost self:hand<Card> All where base_card_id==900841340 by 1
```
**真实效果**
激奏1：将1张 #900841340 加入手牌。本体：守护、不会被破坏、受到的能力伤害变为0。入场曲：将1张 #900841340 加入手牌并使其费用-1。
**原文描述**
0
**结论**
通过

---

### 720624010 《公主们的遨游》
**PyAST**
```
card 720624010 "公主们的遨游" (Spell, clan=吸血鬼, cost=0, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900641370
            option 2:
                add_to_hand 1 #900641380
```
**真实效果**
抉择：将1张 #900641370 或 #900641380 加入手牌。
**原文描述**
·魔眼蛇神·美杜莎
·暗夜公主·斑比
增加1张抉择 所指定的卡牌到手牌中。
**结论**
通过

---

### 720831010 《门扉解放者·拉姿莉》
**PyAST**
```
card 720831010 "门扉解放者·拉姿莉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        spawn 2 #900811050 to Deck
        tutor self:deck<Spell> Random(1) where prop:Cost == 1
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            recover_ep 1
```
**真实效果**
入场曲：将2张 #900811050 加入己方牌库，从己方牌库随机检索1张1费法术卡加入手牌；若本局被破坏的己方创造物种类>=6，回复1点EP。
**原文描述**
入场曲 增加2张绚烂的创造物卡牌到牌堆中。使上述卡牌费用转变为1。随机将1张费用为1的法术卡，由自己的牌堆抽取到手牌中。如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会回复自己的进化点 1点。
**结论**
错误：PyAST未将加入牌库的绚烂的创造物费用转变为1

---

### 120721010 《圣杖月兔妖》
**PyAST**
```
card 120721010 "圣杖月兔妖" (Follower, clan=主教 cost=4, atk=1, life=1, rarity=1, token):
    keywords: [storm, ward]
```
**真实效果**
疾驰、守护。
**原文描述**
（衍生卡）
**结论**
通过

---

### 120733010 《圣鼠神殿》
**PyAST**
```
card 120733010 "圣鼠神殿" (Amulet, clan=主教 cost=5, rarity=1, token):
    countdown(2)
```
**真实效果**
倒数2。
**原文描述**
（衍生卡）
**结论**
通过

---

### 125021010 《宏愿之迷你哥布林法师》
**PyAST**
```
card 125021010 "宏愿之迷你哥布林法师" (Follower, clan=中立 cost=2, atk=2, life=1, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
（衍生卡）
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
无效果（衍生随从）。
**原文描述**
0
**结论**
通过

---

### 900041310 《饥欲的猫头鹰》
**PyAST**
```
card 900041310 "饥欲的猫头鹰" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    fanfare:
        draw 1
```
**真实效果**
入场曲：抽1张牌。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900041400 《黑暗天使·奥莉薇》
**PyAST**
```
card 900041400 "黑暗天使·奥莉薇" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
0
**结论**
通过

---

### 900041410 《路西法》
**PyAST**
```
card 900041410 "路西法" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [drain]
```
**真实效果**
吸血。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900041420 《格萝德》
**PyAST**
```
card 900041420 "格萝德" (Follower, clan=中立 cost=5, atk=5, life=5, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
召唤1个格萝德到战场上。给予该随从「交战时 回复自己的主战者1点生命值」效果，并使其进化。
**结论**
通过

---

### 900041430 《被封印的双子·烈焰》
**PyAST**
```
card 900041430 "被封印的双子·烈焰" (Follower, clan=中立 cost=4, atk=2, life=3, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900041440 《被封印的双子·琉璃》
**PyAST**
```
card 900041440 "被封印的双子·琉璃" (Follower, clan=中立 cost=4, atk=2, life=3, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900041450 《诸神黄昏之揭幕·奥丁(无激奏)》
**PyAST**
```
card 900041450 "诸神黄昏之揭幕·奥丁(无激奏)" (Follower, clan=中立 cost=7, atk=4, life=3, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰（无入场曲）。
**原文描述**
激奏 4； 随机使2个敌方的随从与自己的全体随从消失。
增加1张没有激奏 效果的诸神黄昏之揭幕·奥丁卡牌到手牌中。使其费用-X。X为「因这张卡牌而消失的随从数」。
---------- 
疾驰 
入场曲 使1张敌方战场上的卡牌消失。
**结论**
错误：无激奏版本的奥丁衍生卡缺少入场曲「使1张敌方战场上的卡牌消失」

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
无效果（衍生随从）。
**原文描述**
入场曲 增加1张悬丝傀儡卡牌到手牌中。
爆能强化 6； 由原本的1张转变为3张。召唤1个傀儡龙到战场上。
爆能强化 8； 由原本的1个转变为2个。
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
无效果（衍生随从）。
**原文描述**
0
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
选择1个敌方随从造成2点伤害。
**原文描述**
（衍生卡）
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
抽1张牌。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900211350 《加农炮水手》
**PyAST**
```
card 900211350 "加农炮水手" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
无效果（士兵衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900211400 《领主将军·罗密欧》
**PyAST**
```
card 900211400 "领主将军·罗密欧" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    traits: [指挥官]
```
**真实效果**
无效果（指挥官衍生随从）。
**原文描述**
守护
**结论**
通过

---

### 900211410 《战地王女·茱丽叶》
**PyAST**
```
card 900211410 "战地王女·茱丽叶" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [指挥官]
    keywords: [ward]
```
**真实效果**
守护（指挥官衍生随从）。
**原文描述**
疾驰
**结论**
通过

---

### 900211420 《雷维翁剑士·阿尔贝尔》
**PyAST**
```
card 900211420 "雷维翁剑士·阿尔贝尔" (Follower, clan=皇室护卫 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900211430 《白银的耀闪·艾蜜莉亚》
**PyAST**
```
card 900211430 "白银的耀闪·艾蜜莉亚" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [指挥官]
```
**真实效果**
无效果（指挥官衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900211440 《苍空剑士·莉夏》
**PyAST**
```
card 900211440 "苍空剑士·莉夏" (Follower, clan=皇室护卫 cost=5, atk=4, life=4, rarity=1, token):
    traits: [指挥官]
    keywords: [storm]
```
**真实效果**
疾驰（指挥官衍生随从）。
**原文描述**
攻击时 如果自己的战场上没有黄昏之刃·奈诺，则会召唤1个黄昏之刃·奈诺到战场上。
攻击时 如果为第10回合以上，则会增加1张暮光之刃卡牌到手牌中。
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
土之印衍生护符。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900314030 《红莲的法术》
**PyAST**
```
card 900314030 "红莲的法术" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
选择1个敌方随从造成3点伤害。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900314050 《扩展的魔法》
**PyAST**
```
card 900314050 "扩展的魔法" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
抽2张牌。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341010 《暗黑奇美拉》
**PyAST**
```
card 900341010 "暗黑奇美拉" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900341030 《泥尘巨像》
**PyAST**
```
card 900341030 "泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
**真实效果**
无效果（巨像衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341230 《马纳历亚公主·安》
**PyAST**
```
card 900341230 "马纳历亚公主·安" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    traits: [马纳历亚]
```
**真实效果**
无效果（马纳历亚衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341240 《马纳历亚龙人·古蕾娅》
**PyAST**
```
card 900341240 "马纳历亚龙人·古蕾娅" (Follower, clan=巫师 cost=4, atk=4, life=4, rarity=1, token):
    traits: [马纳历亚]
```
**真实效果**
无效果（马纳历亚衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341250 《枭面巨熊》
**PyAST**
```
card 900341250 "枭面巨熊" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341260 《魔法猫头鹰》
**PyAST**
```
card 900341260 "魔法猫头鹰" (Follower, clan=巫师 cost=2, atk=1, life=2, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900341270 《时之猫头鹰》
**PyAST**
```
card 900341270 "时之猫头鹰" (Follower, clan=巫师 cost=3, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900441180 《遗留的电击》
**PyAST**
```
card 900441180 "遗留的电击" (Amulet, clan=龙 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        deal 2 damage to opponent:leader
```
**真实效果**
倒数2。己方回合结束时：对敌方主战者造成2点伤害。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900441360 《龙之卵》
**PyAST**
```
card 900441360 "龙之卵" (Follower, clan=龙 cost=2, atk=0, life=2, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900441370 《珊瑚鲨》
**PyAST**
```
card 900441370 "珊瑚鲨" (Follower, clan=龙 cost=2, atk=3, life=1, rarity=1, token):
    keywords: [rush]
```
**真实效果**
突进。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
0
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
疾驰。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900511440 《傀儡》
**PyAST**
```
card 900511440 "傀儡" (Follower, clan=死灵术士 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
入场曲 增加1张悬丝傀儡卡牌到手牌中。
爆能强化 6； 由原本的1张转变为3张。召唤1个傀儡龙到战场上。
爆能强化 8； 由原本的1个转变为2个。
**结论**
通过

---

### 900514010 《骸骨爆裂》
**PyAST**
```
card 900514010 "骸骨爆裂" (Spell, clan=死灵术士 cost=3, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
对敌方全体随从造成3点伤害。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900541010 《冥界斗犬·欧特鲁斯》
**PyAST**
```
card 900541010 "冥界斗犬·欧特鲁斯" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush, bane]
```
**真实效果**
突进、必杀。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900541020 《冥河引渡者·凯伦》
**PyAST**
```
card 900541020 "冥河引渡者·凯伦" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900541030 《航海家傀儡》
**PyAST**
```
card 900541030 "航海家傀儡" (Follower, clan=死灵术士 cost=4, atk=4, life=4, rarity=1, token):
    fanfare:
        draw 1
```
**真实效果**
入场曲：抽1张牌。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900611160 《恶魔》
**PyAST**
```
card 900611160 "恶魔" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
入场曲 召唤1个恶魔到战场上。
爆能强化 5； 由原本的1个转变为3个。
**结论**
通过

---

### 900611170 《暗黑恶魔》
**PyAST**
```
card 900611170 "暗黑恶魔" (Follower, clan=吸血鬼 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900641370 《魔眼蛇神·美杜莎》
**PyAST**
```
card 900641370 "魔眼蛇神·美杜莎" (Follower, clan=吸血鬼 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [bane]
```
**真实效果**
必杀。
**原文描述**
自己的回合结束时，随机给予1只自己的毒蛇 毁灭 效果。
自己的回合结束时，随机给予1只自己的毒蛇 守护 效果。
进化时 增加1张梅杜希亚娜卡牌到手牌中。
**结论**
通过

---

### 900641380 《暗夜公主·斑比》
**PyAST**
```
card 900641380 "暗夜公主·斑比" (Follower, clan=吸血鬼 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [drain]
```
**真实效果**
吸血。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900641390 《豹狮魔兽》
**PyAST**
```
card 900641390 "豹狮魔兽" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**
突进。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900711330 《着火的老鼠》
**PyAST**
```
card 900711330 "着火的老鼠" (Follower, clan=主教 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900711520 《僧侣的圣水》
**PyAST**
```
card 900711520 "僧侣的圣水" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        restore 4 life to self:leader
```
**真实效果**
回复己方主战者4点生命。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果（衍生随从）。
**原文描述**
（衍生卡）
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
无效果（创造物衍生随从）。
**原文描述**
与进化前能力相同。（入场曲 能力除外）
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
无效果（创造物衍生随从）。
**原文描述**
谢幕曲 抽取1张卡牌。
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
无效果（创造物衍生随从）。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900841190 《丝碧涅的创造物》
**PyAST**
```
card 900841190 "丝碧涅的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```
**真实效果**
无效果（创造物衍生随从）。
**原文描述**
与进化前能力相同。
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
选择1个敌方随从沉默并破坏。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900841410 《锋锐的创造物》
**PyAST**
```
card 900841410 "锋锐的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [bane]
```
**真实效果**
必杀（创造物衍生随从）。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900841430 《迅袭的创造物》
**PyAST**
```
card 900841430 "迅袭的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
疾驰（创造物衍生随从）。
**原文描述**
与进化前能力相同。
**结论**
通过

---

### 900841500 《神秘的遗物·丝碧涅与璐契儿》
**PyAST**
```
card 900841500 "神秘的遗物·丝碧涅与璐契儿" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [创造物]
```
**真实效果**
无效果（创造物衍生随从）。
**原文描述**
攻击时 给予敌方的随从全体6点伤害，并失去此能力。
**结论**
通过

---

### 900841510 《傀儡龙》
**PyAST**
```
card 900841510 "傀儡龙" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900841520 《混沌之暗·辛恩》
**PyAST**
```
card 900841520 "混沌之暗·辛恩" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。
**原文描述**
（衍生卡）
**结论**
通过

---

### 900841530 《空翔战机》
**PyAST**
```
card 900841530 "空翔战机" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [机械]
    keywords: [storm]
```
**真实效果**
疾驰（机械衍生随从）。
**原文描述**
（衍生卡）
**结论**
通过

---

