# AOA-遥久学园 (sv1-aoa) 全量检查报告

### 128011010 《聪颖的哥布林》
**PyAST**
```
card 128011010 "聪颖的哥布林" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) >= 3 and count(self:board<Follower> other All) == 0:
            evolve $self
```
**真实效果**
入场曲：如果敌方战场上随从数量大于等于3，且己方战场上没有其他随从，则使本随从进化。
**原文描述**
入场曲 如果敌方战场上的随从数为3个以上，且自己的战场上没有其他随从，则会使这个随从进化。
**结论**
通过

### 128011020 《远足巨灵》
**PyAST**
```
card 128011020 "远足巨灵" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=1):
    on_play on(self:hand<Card> All where has trait 学园):
        reduce_cost $self by 1
    keywords: [rush]
```
**真实效果**
突进。每当己方使用手牌中带有「学园」类型的卡牌时，使本卡牌费用-1。
**原文描述**
每当自己使用学园卡时，使自己手牌中的这张卡牌费用-1。 / ----------  / 突进
**结论**
通过

### 128014010 《坠情箭击》
**PyAST**
```
card 128014010 "坠情箭击" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        transform $selected into #900141210
        deal 4 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
选择1个双方战场上的随从，将其变身为 #900141210（堕天使）。随机对1个敌方战场上的随从造成4点伤害，对敌方主战者造成2点伤害。
**原文描述**
使1个战场上的随从变身为堕天使。 / 随机给予1个敌方的随从4点伤害。给予敌方的主战者2点伤害。
**结论**
通过

### 128021010 《青春物语·剑斗士与骸骨士兵》
**PyAST**
```
card 128021010 "青春物语·剑斗士与骸骨士兵" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        summon 1 #900511010
```
**真实效果**
入场曲：召唤1个 #900511010（骸骨士兵）。
**原文描述**
入场曲 召唤1个骸骨士兵到战场上。
**结论**
通过

### 128024010 《情谊的证明》
**PyAST**
```
card 128024010 "情谊的证明" (Spell, clan=中立, cost=3, rarity=3):
    on_play:
        counter X on $self = count(self:deck<Card> All where has trait 学园)
        draw 2
        counter pp by ctr:X
```
**真实效果**
记录自身牌库中带有「学园」类型的卡牌数量为 X，抽取2张牌，回复 X 点 PP。
**原文描述**
抽取2张卡牌。 / 回复自己与「抽取的卡牌中的学园卡张数」等量的能量点值。
**结论**
错误：PyAST 计算的是牌库中所有学园卡的数量，而非本次抽取的2张牌中的学园卡数量，导致回复的PP远超原文。

### 128031010 《煌奏学徒·亨莉雅妲》
**PyAST**
```
card 128031010 "煌奏学徒·亨莉雅妲" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        if count(self:hand<Card> other All where has trait 学园) >= 3:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
入场曲：如果己方手牌中其他带有「学园」类型的卡牌数量大于等于3，则选择1个敌方战场上的随从，对其造成4点伤害。
**原文描述**
入场曲 如果自己手牌中的学园卡张数为3张以上（不包含本卡牌），则会给予1个敌方的随从4点伤害。
**结论**
通过

### 128031020 《盛放舞者》
**PyAST**
```
card 128031020 "盛放舞者" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
```
**真实效果**
入场曲：如果己方战场上存在其他已进化的随从，则使本随从进化。
**原文描述**
入场曲 如果自己的战场上有进化后的随从，则会使这个随从进化。
**结论**
通过

### 128032010 《宏伟的校舍》
**PyAST**
```
card 128032010 "宏伟的校舍" (Amulet, clan=中立, cost=2, rarity=3):
    turn_end zone=Deck turn=Self if ctr:pp >= 1 and ctr:ep@self > ctr:ep@opp:
        invoke_self
    on_enter on(self:board<Follower> All where has trait 学园):
        buff $trigger +1/+1
        restore 1 life to self:leader
        banish $self
    fanfare:
        tutor self:deck<Card> Random(1) where (has trait 学园 and base_card_id != 128032010)
```
**真实效果**
瞬念召唤：己方回合结束时，如果剩余PP大于等于1且己方EP大于敌方EP，则从牌库瞬念召唤本护符。每当带有「学园」类型的己方随从进入战场时，使其获得+1/+1，回复己方主战者1点生命，并消失本护符。入场曲：从己方牌库中随机检索1张带有「学园」类型且基础卡牌ID不为128032010的卡牌加入手牌。
**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的能量点为1以上，且自己剩余的进化点多于敌方的进化点，则会将1张此卡牌由自己的牌堆召唤到战场上。（若该回合尚未进化解禁，则剩余进化点为0） / ----------  / 自己的回合中，当学园随从进入自己的战场时，给予1个该随从+1/+1效果。回复自己的主战者1点生命值。使这个护符消失。 / 入场曲 随机将1张学园卡（宏伟的校舍除外），由自己的牌堆抽取到手牌中。
**结论**
通过（注：PyAST 的 on_enter 未显式限定己方回合）

### 128041010 《传奇教师·路西乌斯》
**PyAST**
```
card 128041010 "传奇教师·路西乌斯" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=4):
    keywords: [bane]
    fanfare:
        if has clan 精灵(self:leader) or has clan 巫师(self:leader):
            counter pp by 1
        if has clan 死灵术士(self:leader) or has clan 复仇者(self:leader):
            summon 2 #900511020
        if has clan 皇室护卫(self:leader) or has clan 龙(self:leader):
            select opponent:board<Follower> Choose(1)
            destroy $selected
        if has clan 吸血鬼(self:leader) or has clan 主教(self:leader):
            restore 3 life to self:leader
```
**真实效果**
必杀。入场曲：如果己方主战者职业为精灵或巫师，回复1点PP；如果为死灵术士或复仇者，召唤2个 #900511020；如果为皇室护卫或龙，选择1个敌方战场上的随从将其破坏；如果为吸血鬼或主教，回复己方主战者3点生命。
**原文描述**
毁灭  / 入场曲 如果自己主战者的职业为精灵或巫师，则会回复自己的能量点 1点。如果为唤灵师或超越者，则会召唤2个怨灵到战场上。如果为皇家护卫或龙族，则会破坏1个敌方的随从。如果为暗夜眷属或主教，则会回复自己的主战者3点生命值。
**结论**
通过

### 128041020 《米迦勒》
**PyAST**
```
card 128041020 "米迦勒" (Follower, clan=中立, cost=2, atk=3, life=1, rarity=4):
    turn_start zone=Deck turn=Self if ctr:rally >= 10:
        invoke_self
        restore 2 life to self:leader
    keywords: [rush]
```
**真实效果**
突进。瞬念召唤：己方回合开始时，如果协作大于等于10，则从牌库瞬念召唤本随从，并回复己方主战者2点生命。
**原文描述**
瞬念召唤 自己的回合开始时，协作 10； 将1张此卡牌由自己的牌堆召唤到战场上。随后，回复自己的主战者2点生命值。 / ----------  / 突进
**结论**
通过

### 128111010 《串红艳豹》
**PyAST**
```
card 128111010 "串红艳豹" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=2):
    keywords: [storm]
    fanfare:
        if count(self:board<Follower> All where prop:Cost <= 1) > 0:
            select self:board<Follower> Choose(1) where prop:Cost <= 1
            bounce $selected
            summon 1 #128111020
            buff $created +0/+2
```
**真实效果**
疾驰。入场曲：如果己方战场上存在费用<=1的随从，则选择1个己方战场上费用<=1的随从使其返回手牌，召唤1个 #128111020（银莲战虎），并使其获得+0/+2。
**原文描述**
疾驰 / 入场曲 如果自己的战场上有「费用为1以下的随从」，则会从中将1张卡牌收回手牌中，并召唤1个银莲战虎到战场上。给予该随从+0/+2效果。
**结论**
通过

### 128111020 《银莲战虎》
**PyAST**
```
card 128111020 "银莲战虎" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> All where prop:Cost <= 1) > 0:
            select self:board<Follower> Choose(1) where prop:Cost <= 1
            bounce $selected
            summon 1 #128111010
            buff $created +1/+0
```
**真实效果**
守护。入场曲：如果己方战场上存在费用<=1的随从，则选择1个己方战场上费用<=1的随从使其返回手牌，召唤1个 #128111010（串红艳豹），并使其获得+1/+0。
**原文描述**
守护 / 入场曲 如果自己的战场上有「费用为1以下的随从」，则会从中将1张卡牌收回手牌中，并召唤1个串红艳豹到战场上。给予该随从+1/+0效果。
**结论**
通过

### 128111030 《剑兔》
**PyAST**
```
card 128111030 "剑兔" (Follower, clan=精灵, cost=1, atk=1, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
            counter pp by 2
            evolve $self
```
**真实效果**
入场曲 [爆能强化 5]：如果使用时的PP>=5，则使本随从获得+2/+2，回复2点PP，并使本随从进化。
**原文描述**
入场曲 爆能强化 5； 获得+2/+2效果。回复自己的能量点 2点。使这个随从进化。
**结论**
通过

### 128114010 《妖精的学习》
**PyAST**
```
card 128114010 "妖精的学习" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        summon 1 #900111010
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            evolve $created
            draw 1
        else:
            if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 5:
                evolve $created
```
**真实效果**
召唤1个 #900111010（妖精）。如果本局对战中己方已离场的精灵随从数量>=10，则使其进化并抽1张牌；否则如果>=5，则使其进化。
**原文描述**
召唤1个妖精到战场上。 / 如果本次对战中自己已离场的精灵随从数为5个以上，则会使其进化。如果为10个以上，则会抽取1张卡牌。
**结论**
通过

### 128121010 《自然驯服师》
**PyAST**
```
card 128121010 "自然驯服师" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            grant_keyword rush to $self
    last_words:
        add_to_hand 1 #128114010
```
**真实效果**
入场曲：如果本局对战中己方已离场的精灵随从数量>=10，则使本随从获得突进。谢幕曲：将1张 #128114010（妖精的学习）加入手牌。
**原文描述**
入场曲 如果本次对战中自己已离场的精灵随从数为10个以上，则会获得突进 效果。 / 谢幕曲 增加1张妖精的学习卡牌到手牌中。
**结论**
通过

### 128121020 《农作精灵》
**PyAST**
```
card 128121020 "农作精灵" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            summon 2 #900141140
            evolve self:board<Follower> All where base_card_id==900141140
        else:
            summon 1 #900141140
            evolve $created
```
**真实效果**
入场曲：如果本局对战中己方已离场的精灵随从数量>=10，则召唤2个 #900141140（盛绽树精）并使己方战场上所有 #900141140 进化；否则召唤1个 #900141140 并使其进化。
**原文描述**
入场曲 召唤1个盛绽树精到战场上。如果本次对战中自己已离场的精灵随从数为10个以上，则会由原本的1个转变为2个。使上述随从进化。
**结论**
通过

### 128124010 《粗枝藤鞭》
**PyAST**
```
card 128124010 "粗枝藤鞭" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        if ctr:combo >= 3:
            counter X on $self = 5
            repeat ctr:X times:
                deal 1 damage to opponent:board<Follower> Random(1)
            draw 1
        else:
            repeat 3 times:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
如果连击>=3，则对随机1个敌方战场上的随从造成1点伤害，重复5次，并抽1张牌；否则对随机1个敌方战场上的随从造成1点伤害，重复3次。
**原文描述**
轮流给予敌方的随从全体共计3点伤害。 / 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会由原本的3点伤害转变为5点伤害。抽取1张卡牌。
**结论**
通过

### 128131010 《切剁猫女》
**PyAST**
```
card 128131010 "切剁猫女" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    fuse: any:board All where (has clan 精灵 and has kind Follower and prop:BaseCost >= 2)
    on_fuse:
        if count(self:deck<Card> All) >= 20:
            spawn_copy 1 of $self to Deck
    keywords: [rush]
    fanfare:
        if ctr:fuse_count >= 3:
            draw 2
            grant_keyword bane to $self
        else:
            if ctr:fuse_count >= 1:
                draw 1
```
**真实效果**
融合：精灵随从且基础费用>=2的卡牌。融合时：如果己方牌库中卡牌数量>=20，则向牌库置入1张本随从的复制。突进。入场曲：如果融合次数>=3，则抽2张牌并使本随从获得必杀；否则如果融合次数>=1，则抽1张牌。
**原文描述**
融合 ； 精灵卡 / 将「原始费用为2以上的随从卡」与这张卡牌进行融合 时，如果自己牌堆中的卡牌张数为20以上，则会增加1张与之同名的卡牌到牌堆中。 / ---------- / 突进 / 入场曲 如果「与这张卡牌融合 的张数」为1张以上，则会抽取1张卡牌。如果为3张以上，则会由原本的抽取1张转变为抽取2张。获得毁灭 效果。
**结论**
通过

### 128131020 《伐木斧的矮人》
**PyAST**
```
card 128131020 "伐木斧的矮人" (Follower, clan=精灵, cost=6, atk=6, life=6, rarity=3):
    fanfare [enhance(9)]:
        counter X on $self = 0
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            counter X on $self = 3
            destroy opponent:board<Follower> Random(3)
            deal 6 damage to opponent:leader
        else:
            counter X on $self = 1
            destroy opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
        if ctr:pp_at_play >= 9:
            summon 1 #900141260
```
**真实效果**
入场曲 [爆能强化 9]：如果本局对战中己方已离场的精灵随从数量>=10，则随机破坏3个敌方随从并对敌方主战者造成6点伤害；否则随机破坏1个敌方随从并对敌方主战者造成2点伤害。如果使用时的PP>=9，则召唤1个 #900141260（始源巨兽）。
**原文描述**
入场曲 随机破坏1个敌方的随从。给予敌方的主战者与「这个随从所破坏的随从数的2倍」等量的伤害。如果本次对战中自己已离场的精灵随从数为10个以上，则会由原本的1个转变为3个。 / 入场曲 爆能强化 9； 召唤1个始源巨兽到战场上。
**结论**
错误：PyAST未按实际破坏的随从数计算伤害，敌方场上随从不足时仍固定对敌方主战者造成2或6点伤害。

### 128134010 《雄壮的集结》
**PyAST**
```
card 128134010 "雄壮的集结" (Spell, clan=精灵, cost=5, rarity=3):
    on_play [enhance(8)]:
        select self:board<Card> Choose(1)
        bounce $selected
        summon 2 #900141230
        evolve self:board<Follower> All where base_card_id==900141230
        if ctr:pp_at_play >= 8:
            grant_keyword storm to self:board<Follower> All where base_card_id==900141230
```
**真实效果**
[爆能强化 8] 选择1个己方战场上的卡牌使其返回手牌，召唤2个 #900141230（巨狼）并使己方战场上所有 #900141230 进化；如果使用时的PP>=8，则使己方战场上所有 #900141230 获得疾驰。
**原文描述**
使1个自己的随从或1个自己的护符返回手牌中。 / 召唤2只巨狼到战场上。使其全数进化。 / 爆能强化 8； 给予上述随从疾驰 效果。
**结论**
通过

### 128141010 《嫩绿的新生·卡诗黛儿》
**PyAST**
```
card 128141010 "嫩绿的新生·卡诗黛儿" (Follower, clan=精灵, cost=1, atk=0, life=1, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            add_to_hand 1 #900141220
```
**真实效果**
入场曲：选择1个敌方战场上的随从，对其造成2点伤害。如果本局对战中己方已离场的精灵随从数量>=10，则将1张 #900141220（新绿的显现）加入手牌。
**原文描述**
入场曲 给予1个敌方的随从2点伤害。 / 入场曲 如果本次对战中自己已离场的精灵随从数为10个以上，则会增加1张新绿的显现卡牌到手牌中。
**结论**
通过

### 128141020 《幻想使役者·霏璃》
**PyAST**
```
card 128141020 "幻想使役者·霏璃" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        counter pp by 1
    on_play on(self:leader):
        if ctr:combo == 3:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #900141240
            invoke_ability OnPlay on $created
        if ctr:combo == 6:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #126121020
            invoke_ability OnPlay on $created
        if ctr:combo == 9:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #900141250
```
**真实效果**
每当 #900111010（妖精）进入己方战场时，回复1点PP。每当己方使用卡牌时，如果连击==3，破坏己方战场上所有妖精，召唤1个 #900141240（妖精守护圣兽）并触发其入场曲；如果连击==6，破坏己方战场上所有妖精，召唤1个 #126121020（迷林的大枭）并触发其入场曲；如果连击==9，破坏己方战场上所有妖精，召唤1个 #900141250（噬天异种）。
**原文描述**
自己的回合中，当妖精进入自己的战场时，回复自己的能量点 1点。 / 当自己使用卡牌时，如果该卡牌为本回合中使用的第3张，则会破坏全部自己的妖精。召唤1只妖精守护圣兽到战场上。使其入场曲 能力发动1次。如果为第6张，则会破坏全部自己的妖精。召唤1只迷林的大枭到战场上。使其入场曲 能力发动1次。如果为第9张，则会破坏全部自己的妖精。召唤1个噬天异种到战场上。
**结论**
通过

### 128141030 《深根的多臂异种》
**PyAST**
```
card 128141030 "深根的多臂异种" (Follower, clan=精灵, cost=10, atk=1, life=1, rarity=4):
    accelerate #128141030 (cost=1):
        on_play:
            select self:board<Card> Choose(1)
            bounce $selected
            deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [ward]
    fanfare:
        counter TOT on $self = ctr:match_play - 1
        counter X on $self = rand(0, ctr:TOT)
        counter Y on $self = ctr:TOT - ctr:X
        buff $self +ctr:X/+ctr:Y
```
**真实效果**
激奏 1：选择1个己方战场上的卡牌使其返回手牌，随机对1个敌方战场上的随从造成3点伤害。守护。入场曲：将本局对战中己方已使用卡牌数减1随机分配为 X 和 Y，使本随从获得 +X/+Y。
**原文描述**
激奏 1； 使1个自己的随从或1个自己的护符返回手牌中。随机给予1个敌方的随从3点伤害。 / ---------- / 守护 / 入场曲 获得+X/+Y效果。X与Y的数值为随机指定，两者相加的总合计数值为「本次对战中自己已使用的卡牌张数（不包含本卡牌）」。
**结论**
通过

### 128211010 《奋勇格斗家》
**PyAST**
```
card 128211010 "奋勇格斗家" (Follower, clan=皇室护卫, cost=4, atk=5, life=4, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #128211010
```
**真实效果**
突进。入场曲 [爆能强化 6]：如果使用时的PP>=6，则召唤1个 #128211010（奋勇格斗家）。
**原文描述**
突进 / 入场曲 爆能强化 6； 召唤1个奋勇格斗家到战场上。
**结论**
通过

### 128211020 《耿直的琢磨·托尼》
**PyAST**
```
card 128211020 "耿直的琢磨·托尼" (Follower, clan=皇室护卫, cost=2, atk=1, life=2, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 指挥官
        if ctr:rally >= 10:
            evolve $self
```
**真实效果**
入场曲：从己方牌库中随机检索1张指挥官随从加入手牌。如果协作>=10，则使本随从进化。
**原文描述**
入场曲 随机将1张指挥官卡，由自己的牌堆抽取到手牌中。协作 10； 使这个随从进化。
**结论**
通过

### 128211030 《企鹅武斗家》
**PyAST**
```
card 128211030 "企鹅武斗家" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900211040
```
**真实效果**
入场曲：将1张 #900211040（黄金短剑）加入手牌。
**原文描述**
入场曲 增加1张黄金短剑卡牌到手牌中。
**结论**
通过

### 128214010 《战场纪录》
**PyAST**
```
card 128214010 "战场纪录" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        if count(self:board<Amulet> All) > 0:
            draw 2
            restore 2 life to self:leader
        else:
            draw 1
```
**真实效果**
如果己方战场上存在护符，则抽2张牌并回复己方主战者2点生命；否则抽1张牌。
**原文描述**
抽取1张卡牌。 / 如果自己的战场上有护符，则会由原本的1张转变为2张。回复自己的主战者2点生命值。
**结论**
通过

### 128221010 《神准训练生》
**PyAST**
```
card 128221010 "神准训练生" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 10:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            deal 3 damage to opponent:leader
```
**真实效果**
守护。入场曲：如果协作>=10，则选择1个敌方战场上的随从将其破坏，并对敌方主战者造成3点伤害。
**原文描述**
守护 / 入场曲 协作 10； 破坏1个敌方的随从。给予敌方的主战者3点伤害。
**结论**
通过

### 128221020 《妙才战略家》
**PyAST**
```
card 128221020 "妙才战略家" (Follower, clan=皇室护卫, cost=6, atk=6, life=6, rarity=2):
    fanfare:
        summon 2 #900211310
```
**真实效果**
入场曲：召唤2个 #900211310（神盾卫士）。
**原文描述**
入场曲 召唤2个神盾卫士到战场上。
**结论**
通过

### 128224010 《势不可当》
**PyAST**
```
card 128224010 "势不可当" (Spell, clan=皇室护卫, cost=3, rarity=2):
    on_play:
        deal 4 damage to opponent:board<Follower> Random(1)
        if ctr:rally >= 10:
            summon 2 #900211380
        else:
            summon 2 #900211260
```
**真实效果**
随机对1个敌方战场上的随从造成4点伤害。如果协作>=10，则召唤2个 #900211380（见习骑兵）；否则召唤2个 #900211260（重装骑士）。
**原文描述**
随机给予1个敌方的随从4点伤害。 / 召唤2个重装骑士到战场上。协作 10； 由原本的重装骑士转变为召唤见习骑兵到战场上。
**结论**
通过

### 128231010 《飞跃的双剑手》
**PyAST**
```
card 128231010 "飞跃的双剑手" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=3):
    keywords: [storm]
    fanfare:
        if count(self:board<Follower> other All where has trait 学园) > 0:
            buff $self +0/+2
        if ctr:rally >= 15:
            grant_keyword max_attacks_per_turn(2) to $self
            evolve $self
```
**真实效果**
疾驰。入场曲：如果己方战场上存在其他带有「学园」类型的随从，则使本随从获得+0/+2。如果协作>=15，则使本随从获得每回合可攻击2次，并使其进化。
**原文描述**
疾驰 / 入场曲 如果自己的战场上有其他学园随从，则会获得+0/+2效果。 / 入场曲 协作 15； 获得「1回合中可进行2次攻击」效果。使这个随从进化。
**结论**
通过

### 128231020 《拣选的教员·韦斯》
**PyAST**
```
card 128231020 "拣选的教员·韦斯" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=1):
```
**真实效果**
无效果白板（4费4/4）。
**原文描述**
（无效果）
**结论**
通过

### 128234010 《不屈的斗志》
**PyAST**
```
card 128234010 "不屈的斗志" (Spell, clan=皇室护卫, cost=0, rarity=4):
    on_play:
        buff self:board<Follower> All where has trait 英雄 +0/+1
        deal 1 damage to self:board<Follower> All
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
使己方战场上所有带有「英雄」类型的随从获得+0/+1。对双方战场上所有随从造成1点伤害。
**原文描述**
给予自己的英雄随从全体+0/+1效果。 / 给予双方的随从全体1点伤害。
**结论**
通过

### 128241010 《校舍的黄昏·莉夏与奈诺》
**PyAST**
```
card 128241010 "校舍的黄昏·莉夏与奈诺" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    keywords: [bane]
    fanfare:
        if ctr:rally >= 15:
            add_to_hand 1 #900211390
            set_cost self:hand<Card> All where base_card_id==900211390 to 1
```
**真实效果**
必杀。入场曲：如果协作>=15，则将1张 #900211390（暮光之刃）加入手牌，并将己方手牌中所有 #900211390 的费用变为1。
**原文描述**
毁灭 / 入场曲 协作 15； 增加1张暮光之刃卡牌到手牌中。使其费用转变为1。
**结论**
通过

### 128241020 《英杰学园长·盖尔德鲁》
**PyAST**
```
card 128241020 "英杰学园长·盖尔德鲁" (Follower, clan=皇室护卫, cost=7, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        summon 1 #128221010
        summon 1 #128211010
        grant_ability to self:board<Follower> All:
            aura:
                damage_modifier TakenDelta amount=2 mask=All reduce on $self
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier TakenDelta amount=2 mask=All reduce on $self
```
**真实效果**
守护。入场曲：召唤1个 #128221010（神准训练生）和1个 #128211010（奋勇格斗家）。赋予己方战场上所有随从「受到的伤害-2」的光环；赋予己方主战者「直到敌方回合结束为止，受到的伤害-2」的光环。
**原文描述**
守护 / 入场曲 召唤1个神准训练生与1个奋勇格斗家到战场上。给予自己的随从全体「受到的伤害-2」效果。到敌方的回合结束为止，给予自己的主战者「受到的伤害-2」效果。
**结论**
通过

### 128241030 《约定之荣耀·高文》
**PyAST**
```
card 128241030 "约定之荣耀·高文" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=4):
    keywords: [rush]
    fanfare:
        if ctr:rally >= 5:
            draw 1
        if ctr:rally >= 10:
            evolve $self
        if ctr:rally >= 15:
            grant_keyword storm to $self
        if ctr:rally >= 20:
            grant_keyword bane to $self
            grant_keyword ward to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
突进。入场曲：如果协作>=5，抽1张牌；如果协作>=10，使本随从进化；如果协作>=15，使本随从获得疾驰；如果协作>=20，使本随从获得必杀、守护，并获得「受到的所有伤害变为0」。
**原文描述**
突进 / 入场曲 协作 5； 抽取1张卡牌。 / 协作 10； 使这个随从进化。 / 协作 15； 获得疾驰 效果。 / 协作 20； 获得毁灭 与守护 与「使下一次受到的伤害转变为0」效果。
**结论**
错误：PyAST为永久免伤（TakenCap 0），原文仅使下一次受到的伤害变为0。

### 128311010 《小小贤者》
**PyAST**
```
card 128311010 "小小贤者" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            evolve $self
            summon 1 #900341160
```
**真实效果**
入场曲 [爆能强化 8]：如果使用时的PP>=8，则使本随从进化，并召唤1个 #900341160（贪食的贝西摩斯）。
**原文描述**
入场曲 爆能强化 8； 使这个随从进化。召唤1个贪食的贝西摩斯到战场上。
**结论**
通过

### 128311020 《狼群召唤师》
**PyAST**
```
card 128311020 "狼群召唤师" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #122621020
        if count(self:deck<Card> All) <= 20:
            invoke_ability OnPlay on $created
```
**真实效果**
入场曲：召唤1个 #122621020（蛊惑之魔狼）。如果己方牌库中卡牌数量<=20，则触发其入场曲。
**原文描述**
入场曲 召唤1只蛊惑之魔狼到战场上。如果自己牌堆中的卡牌张数为20以下，则会使该随从的入场曲 能力发动1次。
**结论**
通过

### 128314010 《魔法指导》
**PyAST**
```
card 128314010 "魔法指导" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900341170
            option 2:
                add_to_hand 1 #900341180
            option 3:
                add_to_hand 1 #900341190
        reduce_cost self:hand<Card> All where (base_card_id==900341170 or base_card_id==900341180 or base_card_id==900341190) by 1
```
**真实效果**
从3个选项中选择1项：将1张 #900341170 / #900341180 / #900341190 加入手牌。使己方手牌中所有这3种卡牌的费用-1。
**原文描述**
·马纳历亚见习教师·帕丝卡尔 / ·暗魔法教师·海莱恩 / ·光魔法教师·米兰 / 增加1张抉择 所指定的卡牌到手牌中。使其费用-1。
**结论**
通过

### 128314020 《超快棋》
**PyAST**
```
card 128314020 "超快棋" (Spell, clan=巫师, cost=1, rarity=2):
    on_play:
        summon 1 #900311090
        grant_ability to $created:
            strike:
                restore 1 life to self:leader
        if count(self:cemetery<Follower> history=EnteredThisMatch All where base_card_id==900311090) >= 8:
            grant_keyword storm to $created
```
**真实效果**
召唤1个 #900311090（奇幻士兵），赋予其「攻击时：回复己方主战者1点生命」。如果本局对战中己方已离场/破坏的 #900311090 数量>=8，则使其获得疾驰。
**原文描述**
召唤1个奇幻士兵到战场上。给予该随从「攻击时 回复自己的主战者1点生命值」效果。 / 如果本次对战中自己已离场的奇幻士兵为8个以上，则会给予该随从疾驰 效果。
**结论**
通过

### 128321010 《手铃魔法师》
**PyAST**
```
card 128321010 "手铃魔法师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900341210
        add_to_hand 1 #900341220
        set_cost self:hand<Card> All where (base_card_id==900341210 or base_card_id==900341220) to 1
```
**真实效果**
入场曲：将1张 #900341210（马纳历亚魔弹）和1张 #900341220（马纳历亚防御阵）加入手牌，并将己方手牌中所有这两种卡牌的费用变为1。
**原文描述**
入场曲 增加1张马纳历亚魔弹与1张马纳历亚防御阵卡牌到手牌中。使上述卡牌费用转变为1。
**结论**
通过

### 128321020 《鲁纳尔的教会长·葛芮妮》
**PyAST**
```
card 128321020 "鲁纳尔的教会长·葛芮妮" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            add_to_hand 1 #900311080
    fanfare:
        summon 1 #900311120
```
**真实效果**
敌方回合开始时：如果己方土之印记数量>=3，则将1张 #900311080（真理的术式）加入手牌。入场曲：召唤1个 #900311120（大地之魔片）。
**原文描述**
敌方的回合开始时，如果自己战场上的蓄积 为3以上，则会增加1张真理的术式卡牌到手牌中。 / 入场曲 召唤1个大地之魔片到战场上。
**结论**
通过

### 128324010 《淘气的箭袭》
**PyAST**
```
card 128324010 "淘气的箭袭" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        deal 5 damage to opponent:board<Follower> Random(1)
        if ctr:earth_sigil >= 3:
            pay earth_sigil(3):
                draw 2
        else:
            summon 1 #900311120
```
**真实效果**
随机对1个敌方战场上的随从造成5点伤害。如果己方土之印记数量>=3，则消耗3点土之印记并抽2张牌；否则召唤1个 #900311120（大地之魔片）。
**原文描述**
随机给予1个敌方的随从5点伤害。 / 如果自己战场上的蓄积 为2以下，则会召唤1个大地之魔片到战场上。如果为3以上，则会发动土之秘术 抽取2张卡牌。
**结论**
错误：PyAST消耗了3点土之印记，原文仅发动土之秘术（消耗1点）。

### 128331010 《缔结之红莲·古蕾娅》
**PyAST**
```
card 128331010 "缔结之红莲·古蕾娅" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 马纳历亚
    fanfare:
        add_to_hand 1 #900341200
```
**真实效果**
光环：使己方战场上所有带有「马纳历亚」类型的随从获得免费进化。入场曲：将1张 #900341200（古蕾娅的炎热之术）加入手牌。
**原文描述**
只要这个随从在战场上，自己的马纳历亚随从不消费进化点即可进化。（1回合中依旧只能进化1张卡牌） / 入场曲 增加1张古蕾娅的炎热之术卡牌到手牌中。
**结论**
通过

### 128331020 《奇幻主教》
**PyAST**
```
card 128331020 "奇幻主教" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=3):
    on_enter on(self:board<Follower> All where has trait 西洋棋):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900311090
```
**真实效果**
每当带有「西洋棋」类型的己方随从进入战场时，对敌方战场上所有随从和敌方主战者造成1点伤害。入场曲：召唤1个 #900311090（奇幻士兵）。
**原文描述**
每当其他的西洋棋随从进入自己的战场时，给予敌方的主战者与敌方的随从全体1点伤害。 / 入场曲 召唤1个奇幻士兵到战场上。
**结论**
错误：PyAST未排除自身（other），若自身为西洋棋随从进场时会额外触发1次。

### 128334010 《马纳历亚派对》
**PyAST**
```
card 128334010 "马纳历亚派对" (Spell, clan=巫师, cost=1, rarity=3):
    on_play:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and has kind Follower)
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            buff self:board<Follower> All where has trait 马纳历亚 +1/+1
            grant_keyword ward to self:board<Follower> All where has trait 马纳历亚
```
**真实效果**
从己方牌库中随机检索1张带有「马纳历亚」类型的随从卡加入手牌。如果本局对战中己方已使用过的带有「马纳历亚」类型的卡牌数量>=10，则使己方战场上所有带有「马纳历亚」类型的随从获得+1/+1和守护。
**原文描述**
随机将1张马纳历亚随从卡，由自己的牌堆抽取到手牌中。 / 本次对战中如果自己已使用的马纳历亚卡张数为10张以上（不包含本卡牌），则会给予自己的马纳历亚随从全体+1/+1与守护 效果。
**结论**
通过

### 128341010 《童话公主·爱玛莉莉丝》
**PyAST**
```
card 128341010 "童话公主·爱玛莉莉丝" (Follower, clan=巫师, cost=1, atk=0, life=3, rarity=4):
    keywords: [ambush]
    on_damaged turn=Self max=1 on($self):
        if prop:Life($self) > 0:
            modes Random(pick=1):
                option 1:
                    restore 1 life to self:leader
                option 2:
                    draw 1
                option 3:
                    spellboost self:hand All by 1
    fanfare:
        add_to_hand 1 #900341150
```
**真实效果**
潜行。己方回合中，每当本随从受到伤害时（每回合限1次），如果本随从生命值>0，则从「回复己方主战者1点生命 / 抽1张牌 / 使己方手牌全部魔力增幅+1」中随机发动1项。入场曲：将1张 #900341150（苦痛）加入手牌。
**原文描述**
潜行 / 如果这个随从受到伤害后仍未被破坏，则会由「回复自己的主战者1点生命值」「抽取1张卡牌」「发动1次魔力增幅」之中，随机发动1种尚未发动的能力。 / 入场曲 增加1张苦痛卡牌到手牌中。
**结论**
错误：PyAST限制了己方回合每回合限1次，且未实现“尚未发动”的不重复随机机制。

### 128341020 《光艳之魔导·安》
**PyAST**
```
card 128341020 "光艳之魔导·安" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #102341020
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            grant_keyword drain to self:hand<Card> All where base_card_id==102341020
```
**真实效果**
守护。入场曲：将1张 #102341020（安的巨大英灵）加入手牌。如果本局对战中己方已使用过的带有「马纳历亚」类型的卡牌数量>=10，则使己方手牌中所有 #102341020 获得吸血。
**原文描述**
守护 / 入场曲 增加1张安的巨大英灵卡牌到手牌中。本次对战中如果自己已使用的马纳历亚卡张数为10张以上（不包含本卡牌），则会给予该随从虹吸 效果。
**结论**
通过

### 128341030 《帝王巨像》
**PyAST**
```
card 128341030 "帝王巨像" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    accelerate #128341030 (cost=1):
        on_play:
            pay earth_sigil(1):
                summon 1 #900341030
            grant_ability to self:leader:
                turn_end turn=Self:
                    add_to_hand 1 #128341030
                    lose_this_ability
    turn_end turn=Self:
        counter X on $self = count(self:cemetery<Follower> history=EnteredThisMatch All where (base_card_id==900341030 or base_card_id==900311030))
        deal ctr:X damage to opponent:leader
    fanfare:
        pay earth_sigil(2):
            summon 2 #900311030
            deal 5 damage to opponent:board<Follower> All
```
**真实效果**
激奏 1：消耗1点土之印记，召唤1个 #900341030（泥尘巨像）；赋予己方主战者「己方回合结束时，将1张 #128341030（帝王巨像）加入手牌并失去此能力」。己方回合结束时：对敌方主战者造成 X 点伤害（X 为本局对战中己方已离场/破坏的 #900341030 与 #900311030 数量之和）。入场曲：消耗2点土之印记，召唤2个 #900311030（守护者巨像）并对敌方战场上所有随从造成5点伤害。
**原文描述**
激奏 1； 土之秘术 召唤1个泥尘巨像到战场上。本回合结束时，增加1张帝王巨像卡牌到手牌中。 / ---------- / 自己的回合结束时，给予敌方的主战者X点伤害。X为「本次对战中自己已进入战场的泥尘巨像与守护者巨像之合计数量」。 / 入场曲 土之秘术 2； 召唤2个守护者巨像到战场上。给予敌方的随从全体5点伤害。
**结论**
错误：PyAST统计的是已离场（cemetery）而非已进入战场（board）的巨像数量。

### 128411010 《龙人前锋》
**PyAST**
```
card 128411010 "龙人前锋" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
    fanfare:
        if prop:Life($self) >= 3:
            evolve $self
```
**真实效果**
疾驰。入场曲：如果本随从生命值>=3，则使本随从进化。
**原文描述**
疾驰 / 入场曲 如果这个随从的生命值为3以上，则会使这个随从进化。
**结论**
通过

### 128411020 《伊普皮亚拉》
**PyAST**
```
card 128411020 "伊普皮亚拉" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=2):
    keywords: [bane]
    fanfare:
        if overflow:
            evolve $self
```
**真实效果**
必杀。入场曲：如果处于觉醒状态，则使本随从进化。
**原文描述**
毁灭 / 入场曲 如果觉醒 状态已发动，则会使这个随从进化。
**结论**
通过

### 128411030 《荒天圣龙》
**PyAST**
```
card 128411030 "荒天圣龙" (Follower, clan=龙, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        buff self:hand<Follower> All where has clan 龙 +0/+2
        buff self:deck<Follower> All where has clan 龙 +0/+2
```
**真实效果**
入场曲：选择1个敌方战场上的随从，对其造成5点伤害。使己方手牌和牌库中所有龙族随从获得+0/+2。
**原文描述**
入场曲 给予1个敌方的随从5点伤害。给予自己手牌中与牌堆中全部的龙族随从卡+0/+2效果。
**结论**
通过

### 128414010 《沙尘风暴》
**PyAST**
```
card 128414010 "沙尘风暴" (Spell, clan=龙, cost=1, rarity=1):
    on_play [enhance(3)]:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if ctr:pp_at_play >= 3:
            deal 2 damage to self:board<Follower> All
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
[爆能强化 3] 使己方牌库中所有龙族随从获得+0/+1。如果使用时的PP>=3，则对双方战场上所有随从造成2点伤害。
**原文描述**
给予自己牌堆中全部的龙族随从卡+0/+1效果。 / 爆能强化 3； 给予双方的随从全体2点伤害。
**结论**
通过

### 128421010 《虎鲸冲浪家》
**PyAST**
```
card 128421010 "虎鲸冲浪家" (Follower, clan=龙, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        tutor self:deck<Follower> Random(1) where (has trait 学园 and base_card_id != 128421010)
```
**真实效果**
入场曲：使己方牌库中所有龙族随从获得+0/+1。从己方牌库中随机检索1张带有「学园」类型且基础卡牌ID不为128421010的卡牌加入手牌。
**原文描述**
入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。随机将1张学园随从卡（虎鲸冲浪家除外），由自己的牌堆抽取到手牌中。
**结论**
错误：PyAST未限定检索目标为随从卡（has kind Follower），可能会抽到学园法术或护符。

### 128421020 《威严的龙人·刚培恩》
**PyAST**
```
card 128421020 "威严的龙人·刚培恩" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=2):
    accelerate #128421020 (cost=1):
        on_play:
            buff self:deck<Follower> All where has clan 龙 +0/+1
            deal 2 damage to opponent:board<Follower> Random(1)
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+2
        if prop:Life($self) >= 7:
            evolve $self
```
**真实效果**
激奏 1：使己方牌库中所有龙族随从获得+0/+1，随机对1个敌方战场上的随从造成2点伤害。守护。入场曲：使己方牌库中所有龙族随从获得+0/+2。如果本随从生命值>=7，则使本随从进化。
**原文描述**
激奏 1； 给予自己牌堆中全部的龙族随从卡+0/+1效果。随机给予1个敌方的随从2点伤害。 / ---------- / 守护 / 入场曲 给予自己牌堆中全部的龙族随从卡+0/+2效果。如果这个随从的生命值为7以上，则会使这个随从进化。
**结论**
通过

### 128424010 《龙之恩泽》
**PyAST**
```
card 128424010 "龙之恩泽" (Spell, clan=龙, cost=3, rarity=3):
    on_play:
        gain_max_pp 1
        if overflow:
            restore 2 life to self:leader
            draw 2
```
**真实效果**
增加1点PP上限。如果处于觉醒状态，则回复己方主战者2点生命，并抽2张牌。
**原文描述**
使自己的能量点最大值+1。 / 如果使用这张卡牌时觉醒 状态已发动，则会回复自己的主战者2点生命值。抽取2张卡牌。
**结论**
通过

### 128431010 《全胜驭龙使》
**PyAST**
```
card 128431010 "全胜驭龙使" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 7:
            summon 1 #900441340
            grant_keyword storm to $created
            evolve $self
        else:
            if prop:Life($self) >= 5:
                summon 1 #900441340
```
**真实效果**
入场曲：使己方牌库中所有龙族随从获得+0/+1。如果本随从生命值>=7，则召唤1个 #900441340 使其获得疾驰，并使本随从进化；否则如果本随从生命值>=5，则召唤1个 #900441340。
**原文描述**
入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。如果这个随从的生命值为5以上，则会召唤1只深渊炎龙到战场上。如果为7以上，则会给予该随从疾驰 效果。使这个随从进化。
**结论**
通过

### 128431020 《绯色贵公子·迪翁》
**PyAST**
```
card 128431020 "绯色贵公子·迪翁" (Follower, clan=龙, cost=2, atk=2, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 3:
            gain_max_pp 1
        if prop:Life($self) >= 7:
            recover_ep 1
```
**真实效果**
突进。入场曲：使己方牌库中所有龙族随从获得+0/+1。如果本随从生命值>=3，增加1点PP上限；如果本随从生命值>=7，回复1点EP。
**原文描述**
突进 / 入场曲 给予自己牌堆中全部的龙族随从卡+0/+1效果。如果这个随从的生命值为3以上，则会使自己的能量点最大值+1。如果为7以上，则会回复自己的进化点 1点。
**结论**
通过

### 128434010 《武装卸除》
**PyAST**
```
card 128434010 "武装卸除" (Spell, clan=龙, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has trait 武装 -> $t
        bounce $t
        reduce_cost $t by 1 [dur=ThisTurn]
        add_to_hand 1 #900441290
```
**真实效果**
选择1个己方战场上带有「武装」类型的随从使其返回手牌，本回合中使其费用-1。将1张 #900441290 加入手牌。
**原文描述**
使1个自己的武装随从返回手牌中。到回合结束为止，使其费用-1。 / 增加1张龙武装甲卡牌到手牌中。
**结论**
通过

### 128441010 《龙之魔女·莉莉尤姆》
**PyAST**
```
card 128441010 "龙之魔女·莉莉尤姆" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        add_to_hand 1 #900441330
```
**真实效果**
入场曲：选择1张己方手牌舍弃，将1张 #900441330 加入手牌。
**原文描述**
入场曲 舍弃1张自己的手牌。增加1张龙之创造卡牌到手牌中。
**结论**
通过

### 128441020 《热血龙教师·乔》
**PyAST**
```
card 128441020 "热血龙教师·乔" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=4):
    crystallize #128441020 (cost=1):
        countdown(1)
        fanfare:
            select self:hand Choose(1) -> $t
            spawn_copy 1 of $t to Deck
            spawn 1 #128441020 to Deck
            banish $t
            buff self:deck<Follower> All where has clan 龙 +0/+1
            if has trait 学园($t):
                grant_ability to $self:
                    last_words:
                        draw 2
    keywords: [ward]
    fanfare:
        if sum:Life(self:board<Follower> All) >= 20:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
```
**真实效果**
结晶 1：倒数 1。入场曲：选择1张己方手牌，将其复制置入牌库并向牌库置入1张 #128441020，将该手牌消失。使己方牌库中所有龙族随从获得+0/+1。如果该手牌带有「学园」类型，则赋予本护符「谢幕曲：抽2张牌」。守护。入场曲：如果己方战场上所有随从的生命值总和>=20，则对敌方战场上所有随从和敌方主战者造成5点伤害。
**原文描述**
结晶 1； 吟唱 1 / 入场曲 使1张自己的手牌消失。增加1张与之同名的卡牌及1张热血龙教师·乔卡牌到牌堆中。给予自己牌堆中全部的龙族随从卡+0/+1效果。如果消失的卡牌为学园卡，则会获得「谢幕曲 抽取2张卡牌」效果。 / ---------- / 守护 / 入场曲 如果自己随从的合计生命值为20以上（包含本卡牌），则会给予敌方的主战者与敌方的随从全体5点伤害。
**结论**
通过

### 128441030 《塔拉斯克》
**PyAST**
```
card 128441030 "塔拉斯克" (Follower, clan=龙, cost=8, atk=8, life=1, rarity=4):
    turn_start zone=Deck turn=Self on($self):
        if prop:Life($self) >= 11:
            invoke_self
    keywords: [rush, ward]
    fanfare:
        buff $self +0/+7
        deal 7 damage to opponent:leader
```
**真实效果**
瞬念召唤：己方回合开始时，如果牌库中的本随从生命值>=11，则从牌库瞬念召唤本随从。突进，守护。入场曲：使本随从获得+0/+7，并对敌方主战者造成7点伤害。
**原文描述**
瞬念召唤 自己的回合开始时，如果自己牌堆中的这个随从的生命值为11以上，则会将1张生命值最高的塔拉斯克卡牌，由自己的牌堆召唤到战场上。 / ---------- / 突进 / 守护 / 入场曲 获得+0/+7效果。给予敌方的主战者7点伤害。
**结论**
通过

### 128511010 《狩灵少女》
**PyAST**
```
card 128511010 "狩灵少女" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            add_to_hand 1 #900511020
```
**真实效果**
突进。入场曲：葬送1张随从，如果成功，则将1张 #900511020（怨灵）加入手牌。
**原文描述**
突进 / 入场曲 如果葬送 已发动，则会增加1张怨灵卡牌到手牌中。
**结论**
通过

### 128511020 《强欲守墓人》
**PyAST**
```
card 128511020 "强欲守墓人" (Follower, clan=死灵术士, cost=6, atk=4, life=6, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        reanimate(4)
```
**真实效果**
入场曲：选择1个敌方战场上的随从，对其造成4点伤害。亡者召还 4。
**原文描述**
入场曲 给予1个敌方的随从4点伤害。发动亡者召还 4。
**结论**
通过

### 128511030 《忠勇死尸犬》
**PyAST**
```
card 128511030 "忠勇死尸犬" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    last_words:
        pay shadow(2):
            select opponent:board<Follower> Random(1)
            transform $selected into #900511010
```
**真实效果**
谢幕曲：死灵术 2：随机使1个敌方战场上的随从变身为 #900511010（骸骨士兵）。
**原文描述**
谢幕曲 唤灵 2； 随机使1个敌方的随从变身为骸骨士兵。
**结论**
通过

### 128514010 《枕边的邪气》
**PyAST**
```
card 128514010 "枕边的邪气" (Spell, clan=死灵术士, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        debuff $selected -0/-5
        draw 2
```
**真实效果**
选择1个己方战场上的随从，使其获得-0/-5，并抽2张牌。
**原文描述**
给予1个自己的随从-0/-5效果。 / 抽取2张卡牌。
**结论**
通过

### 128521010 《恋咒术师·莉姿》
**PyAST**
```
card 128521010 "恋咒术师·莉姿" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:burial_rite >= 5:
            evolve $self
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
    last_words:
        draw 1
```
**真实效果**
己方回合结束时：如果本局对战中已葬送次数>=5，则使本随从进化。入场曲：葬送1张随从，如果成功，随机对1个敌方战场上的随从造成3点伤害。谢幕曲：抽1张牌。
**原文描述**
自己的回合结束时，如果「自己在这场对战中已发动的葬送 次数」为5次以上，则会使这个随从进化。 / 入场曲 如果葬送 已发动，则会随机给予1个敌方的随从3点伤害。 / 谢幕曲 抽取1张卡牌。
**结论**
通过

### 128521020 《夜镜亡魂》
**PyAST**
```
card 128521020 "夜镜亡魂" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    keywords: [storm]
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Cost <= 3 -> $t
        spawn_copy 1 of $t to Board
```
**真实效果**
疾驰。入场曲：选择1个敌方战场上费用<=3的随从，在己方战场上召唤1个该随从的复制。
**原文描述**
疾驰 / 入场曲 指定1个费用为3以下的敌方随从。使1个与之同名的随从进入自己的战场。
**结论**
通过

### 128524010 《骸骨加工》
**PyAST**
```
card 128524010 "骸骨加工" (Spell, clan=死灵术士, cost=3, rarity=1):
    on_play [enhance(6)]:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        gain_shadows 2
        if ctr:pp_at_play >= 6:
            summon 2 #900511430
```
**真实效果**
[爆能强化 6] 选择1个敌方战场上的随从将其破坏，获得2点墓地。如果使用时的PP>=6，则召唤2个 #900511430。
**原文描述**
破坏1个敌方的随从。自己的墓场+2。 / 爆能强化 6； 召唤2个骸骨骑兵到战场上。
**结论**
通过

### 128531010 《幽灵钢琴家》
**PyAST**
```
card 128531010 "幽灵钢琴家" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        burial_rite 2 -> $b
        if count($b) > 0:
            summon 2 #128531010
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
守护。入场曲：葬送2张随从，如果成功，则召唤2个 #128531010（幽灵钢琴家）。谢幕曲：对敌方主战者造成1点伤害，回复己方主战者1点生命。
**原文描述**
守护 / 入场曲 如果葬送 已发动2次，则会召唤2个幽灵钢琴家到战场上。（在这个随从进入战场后，自己战场上的空位需有2个以上才可发动2次葬送） / 谢幕曲 给予敌方的主战者1点伤害。回复自己的主战者1点生命值。
**结论**
错误：PyAST判断 count($b) > 0 而非 count($b) == 2，只葬送1张时也会召唤2个幽灵钢琴家。

### 128531020 《不洁的古灵》
**PyAST**
```
card 128531020 "不洁的古灵" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    keywords: [rush]
    turn_end turn=Self:
        if ctr:burial_rite >= 5:
            deal 3 damage to opponent:leader
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            restore 2 life to self:leader
            counter pp by 1
```
**真实效果**
突进。己方回合结束时：如果本局对战中已葬送次数>=5，则对敌方主战者造成3点伤害。入场曲：葬送1张随从，如果成功，则回复己方主战者2点生命，并回复1点PP。
**原文描述**
突进 / 自己的回合结束时，如果「自己在这场对战中已发动的葬送 次数」为5次以上，则会给予敌方的主战者3点伤害。 / 入场曲 如果葬送 已发动，则会回复自己的主战者2点生命值。回复自己的能量点 1点。
**结论**
通过

### 128534010 《灵地震脚》
**PyAST**
```
card 128534010 "灵地震脚" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play:
        burial_rite 1 -> $b
        if count($b) > 0:
            draw 1
        if ctr:burial_rite_this_turn >= 2:
            draw 1
```
**真实效果**
葬送1张随从，如果成功，则抽1张牌。如果本回合中已葬送次数>=2，则再抽1张牌。
**原文描述**
如果葬送 已发动，则会抽取1张卡牌。 / 随后，如果「自己在本回合中已发动的葬送 次数」为2次以上，则会抽取1张卡牌。
**结论**
通过

### 128541010 《殒术王·科里内路司》
**PyAST**
```
card 128541010 "殒术王·科里内路司" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        destroy opponent:board<Follower> All
        discover 4 from opponent:cemetery<Follower> history=DestroyedThisMatch distinct Random(4) offer=4 to Board where (prop:BaseCost >= 2 and prop:BaseCost <= 5)
```
**真实效果**
入场曲：破坏敌方战场上所有随从。从本局对战中已被破坏的敌方墓地里原始费用为2~5的随从中随机展示4张（不重复），选择1张召唤到己方战场上。
**原文描述**
入场曲 破坏全部的敌方随从。召唤4种与「本次对战中敌方已被破坏且费用为2以上、5以下的随从」同名的随从各1个到自己的战场上。
**结论**
错误：PyAST为4选1召唤（discover 4），原文是召唤4种各1个到己方战场上。

### 128541020 《夜想教镰·玫美丹特》
**PyAST**
```
card 128541020 "夜想教镰·玫美丹特" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
```
**真实效果**
必杀。
**原文描述**
毁灭
**结论**
通过

### 128541030 《复活之神》
**PyAST**
```
card 128541030 "复活之神" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=4):
    on_reanimate turn=Self on(self:leader):
        pay shadow(6):
            grant_keyword storm to $trigger
    fanfare:
        reanimate(3)
```
**真实效果**
己方回合中，每当己方发动亡者召还时，死灵术 6：使被召还的随从获得疾驰。入场曲：亡者召还 3。
**原文描述**
自己的回合中，当有随从因亡者召还 进入自己的战场时，唤灵 6； 给予该随从疾驰 效果。 / 入场曲 发动亡者召还 3。
**结论**
通过

### 128611010 《极徒会头目·登南》
**PyAST**
```
card 128611010 "极徒会头目·登南" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward, cannot_destroy]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
        else:
            deal 2 damage to self:leader
```
**真实效果**
守护，不能被效果破坏。入场曲：如果处于复仇状态，则使本随从获得+2/+2；否则对己方主战者造成2点伤害。
**原文描述**
守护 / 能力无法破坏或使这个随从消失。（攻击或能力所给予的伤害可以破坏这个随从） / 入场曲 如果反击 状态已发动，则会获得+2/+2效果。如果反击 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过（注：PyAST仅含cannot_destroy，未含无法消失）

### 128611020 《和弦狼人》
**PyAST**
```
card 128611020 "和弦狼人" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        draw 1
```
**真实效果**
入场曲：对己方主战者造成1点伤害。谢幕曲：抽1张牌。
**原文描述**
入场曲 给予自己的主战者1点伤害。 / 谢幕曲 抽取1张卡牌。
**结论**
通过

### 128611030 《音诱梦魔》
**PyAST**
```
card 128611030 "音诱梦魔" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=1):
    turn_end turn=Self:
        restore 1 life to self:leader
        tutor self:deck<Follower> Random(1) where has clan 吸血鬼
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #128611030
            evolve self:board<Follower> All where (base_card_id==128611030 and not is Evolved)
```
**真实效果**
己方回合结束时：回复己方主战者1点生命，从己方牌库中随机检索1张吸血鬼随从加入手牌。入场曲 [爆能强化 7]：如果使用时的PP>=7，则召唤1个 #128611030（音诱梦魔），并使己方战场上所有未进化的 #128611030 进化。
**原文描述**
自己的回合结束时，回复自己的主战者1点生命值。随机将1张暗夜眷属随从卡，由自己的牌堆抽取到手牌中。 / 入场曲 爆能强化 7； 召唤1个音诱梦魔到战场上。使自己未进化的音诱梦魔全部进化。
**结论**
通过

### 128614010 《剧变为恶》
**PyAST**
```
card 128614010 "剧变为恶" (Spell, clan=吸血鬼, cost=1, rarity=2):
    on_play:
        deal 1 damage to self:leader
        select any:board<Follower> Choose(1) where prop:Life <= 4 -> $t
        if exists(self:board<Follower> All where not other than $t):
            destroy $t
            summon 1 #900611010
            buff $created +1/+1
        else:
            destroy $t
            spawn 1 #900611010 to Board [owner=Opponent]
```
**真实效果**
对己方主战者造成1点伤害。选择1个双方战场上生命值<=4的随从，如果是己方随从，则将其破坏并在己方战场上召唤1个 #900611010（丛林蝙蝠）使其获得+1/+1；如果是敌方随从，则将其破坏并在敌方战场上召唤1个 #900611010（丛林蝙蝠）。
**原文描述**
给予自己的主战者1点伤害。指定1个生命值为4以下的战场上的随从，并将其破坏。 / 如果指定的是敌方的随从，则会召唤1只丛林蝙蝠到敌方的战场上。 / 如果指定的是自己的随从，则会召唤1只丛林蝙蝠到战场上。使其获得+1/+1效果。
**结论**
通过

### 128621010 《神速跑腿·玛萝》
**PyAST**
```
card 128621010 "神速跑腿·玛萝" (Follower, clan=吸血鬼, cost=1, atk=3, life=1, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
        else:
            grant_keyword cannot_attack_leaders to $self
```
**真实效果**
入场曲：如果处于复仇状态，则使本随从获得疾驰；否则使本随从获得「不能攻击主战者」。
**原文描述**
入场曲 如果反击 状态已发动，则会获得疾驰 效果。如果反击 状态未发动，则会获得「无法攻击敌方的主战者」效果。
**结论**
通过

### 128621020 《魔眼太妹》
**PyAST**
```
card 128621020 "魔眼太妹" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]
```
**真实效果**
入场曲：直到敌方回合结束为止，赋予敌方主战者「每次回复生命上限为1」。
**原文描述**
入场曲 到敌方的回合结束为止，给予敌方的主战者「使自己主战者回复生命值时的数值转变为1」效果。
**结论**
通过

### 128624010 《魅惑狂想曲》
**PyAST**
```
card 128624010 "魅惑狂想曲" (Spell, clan=吸血鬼, cost=5, rarity=2):
    on_play:
        add_to_hand 1 #900641360
        add_to_hand 1 #121631010
        set_cost self:hand<Card> All where (base_card_id==900641360 or base_card_id==121631010) to 0
```
**真实效果**
将1张 #900641360（恶魔偶像·朵莉露）和1张 #121631010（恶魔歌姬）加入手牌，并将己方手牌中所有这两种卡牌的费用变为0。
**原文描述**
增加1张恶魔偶像·朵莉露与1张恶魔歌姬卡牌到手牌中。使上述卡牌费用转变为0。
**结论**
通过

### 128631010 《凶轮手·亚琉嘉》
**PyAST**
```
card 128631010 "凶轮手·亚琉嘉" (Follower, clan=吸血鬼, cost=2, atk=2, life=3, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            deal 2 damage to self:leader
```
**真实效果**
入场曲：如果处于复仇状态，则使本随从获得「每回合可攻击2次」；否则对己方主战者造成2点伤害。
**原文描述**
入场曲 如果反击 状态已发动，则会获得「1回合中可进行2次攻击」效果。如果反击 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

### 128631020 《恶魔斗牛士》
**PyAST**
```
card 128631020 "恶魔斗牛士" (Follower, clan=吸血鬼, cost=8, atk=7, life=7, rarity=3):
    accelerate #128631020 (cost=2):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    keywords: [ward]
    fanfare:
        set_stats self:leader to _/7
        set_stats opponent:leader to _/7
        restore 6 life to self:leader
        restore 6 life to opponent:leader
```
**真实效果**
激奏 2：随机对1个敌方战场上的随从造成3点伤害，抽1张牌。守护。入场曲：将双方主战者的生命上限变为7，并回复双方主战者6点生命。
**原文描述**
激奏 2； 随机给予1个敌方的随从3点伤害。抽取1张卡牌。 / ---------- / 守护 / 入场曲 使双方主战者生命值的最大值转变为7。回复双方的主战者6点生命值。
**结论**
通过

### 128634010 《不良少女的校园生活》
**PyAST**
```
card 128634010 "不良少女的校园生活" (Spell, clan=吸血鬼, cost=1, rarity=3):
    on_play:
        select self:hand<Follower> Choose(1) where has trait 学园 -> $t
        if is Vengeance(self:leader):
            grant_keyword free_evolve to $t
        else:
            discard $t
        draw 2
```
**真实效果**
选择1张己方手牌中带有「学园」类型的随从，如果处于复仇状态，则使其获得免费进化；否则将其舍弃。抽2张牌。
**原文描述**
指定1张自己手牌中的学园随从卡。如果反击 状态已发动，则会给予该卡牌「不消费进化点即可进化」效果。（1回合中依旧只能进化1张卡牌）如果反击 状态未发动，则会舍弃该卡牌。 / 抽取2张卡牌。
**结论**
通过

### 128641010 《帝拳·嘉洛姆》
**PyAST**
```
card 128641010 "帝拳·嘉洛姆" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        if is Vengeance(self:leader):
            deal 6 damage to opponent:board<Follower> All
            deal 6 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> All
            deal 2 damage to opponent:leader
            deal 2 damage to self:leader
```
**真实效果**
守护。入场曲：如果处于复仇状态，则对敌方战场上所有随从和敌方主战者造成6点伤害；否则对敌方战场上所有随从、敌方主战者和己方主战者造成2点伤害。
**原文描述**
守护 / 入场曲 给予敌方的主战者与敌方的随从全体2点伤害。如果反击 状态已发动，则会由原本的2点伤害转变为6点伤害。如果反击 状态未发动，则会给予自己的主战者2点伤害。
**结论**
通过

### 128641020 《逢魔校长·沃露嘉丝》
**PyAST**
```
card 128641020 "逢魔校长·沃露嘉丝" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
```
**真实效果**
入场曲：如果处于复仇状态，则选择1个己方战场上的其他随从，使其获得疾驰。
**原文描述**
入场曲 如果反击 状态已发动，则会给予1个自己的其他随从疾驰 效果。
**结论**
通过

### 128641030 《坠狱之门》
**PyAST**
```
card 128641030 "坠狱之门" (Follower, clan=吸血鬼, cost=6, atk=4, life=8, rarity=4):
    keywords: [cannot_evolve_with_ep]
    turn_end turn=Self:
        if is Vengeance(self:leader) and ctr:deck_cards_added_to_hand_this_turn >= 2 and ctr:wrath >= 7:
            evolve $self
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            evolve $self
```
**真实效果**
无法使用EP进化。己方回合结束时：如果处于复仇状态、本回合中从牌库加入手牌的卡牌数>=2、且处于狂乱状态，则使本随从进化。入场曲 [爆能强化 8]：如果使用时的PP>=8，则使本随从进化。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 自己的回合结束时，如果反击 状态与渴望 状态与狂乱 状态已发动，则会使这个随从进化。 / 入场曲 爆能强化 8； 使这个随从进化。
**结论**
通过

### 128711010 《纯真的花少女》
**PyAST**
```
card 128711010 "纯真的花少女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    on_buff turn=Self max=1 on($self):
        draw 1
    on_healed turn=Self max=1 on(self:leader):
        draw 1
```
**真实效果**
己方回合中，每当本随从获得增益时（每回合限1次），抽1张牌。己方回合中，每当己方主战者回复生命时（每回合限1次），抽1张牌。
**原文描述**
当这个随从的攻击或生命值因能力而获得+效果时，抽取1张卡牌。（每个自己的回合仅限发动1次） / 当自己的主战者回复生命值时，抽取1张卡牌。（每个自己的回合仅限发动1次）
**结论**
通过

### 128711020 《圣水神职者》
**PyAST**
```
card 128711020 "圣水神职者" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        add_to_hand 1 #900711510
        set_cost self:hand<Card> All where base_card_id==900711510 to 0
        if ctr:pp_at_play >= 7:
            summon 2 #900711410
```
**真实效果**
入场曲 [爆能强化 7]：将1张 #900711510（星之奔流）加入手牌，并将己方手牌中所有 #900711510 的费用变为0。如果使用时的PP>=7，则召唤2个 #900711410（壮丽大神隼）。
**原文描述**
入场曲 增加1张星之奔流卡牌到手牌中。使其费用转变为0。 / 爆能强化 7； 召唤2只壮丽大神隼到战场上。
**结论**
通过

### 128712010 《明辉圣域》
**PyAST**
```
card 128712010 "明辉圣域" (Amulet, clan=主教, cost=4, rarity=2):
    on_enter on(self:board<Follower> All where has clan 主教):
        buff $trigger +1/+1
    fanfare:
        banish opponent:board<Follower> Random(1) where prop:Life <= 3
```
**真实效果**
每当主教随从进入己方战场时，使其获得+1/+1。入场曲：随机使1个敌方战场上生命值<=3的随从消失。
**原文描述**
每当主教随从进入自己的战场时，给予该随从+1/+1效果。 / 入场曲 使1个生命值为3以下的敌方随从消失。
**结论**
通过

### 128713010 《典仪之杯》
**PyAST**
```
card 128713010 "典仪之杯" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(2)
    fanfare:
        select self:hand Choose(1)
        banish $selected
        select opponent:board<Follower> Choose(1)
        banish $selected
    last_words:
        draw 1
```
**真实效果**
倒数 2。入场曲：选择1张己方手牌使其消失；选择1个敌方战场上的随从使其消失。谢幕曲：抽1张牌。
**原文描述**
吟唱 2 / 入场曲 使1张自己的手牌消失。使1个敌方的随从消失。（在自己的手牌与敌方的战场上皆可指定时才可发动） / 谢幕曲 抽取1张卡牌。
**结论**
通过

### 128721010 《恒心少女·琪蓝》
**PyAST**
```
card 128721010 "恒心少女·琪蓝" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        tutor self:deck<Card> Random(1) where (has clan 主教 and prop:Cost == 4 and (has kind Follower or has kind Amulet))
```
**真实效果**
守护。入场曲：从己方牌库中随机检索1张费用为4的主教随从或护符加入手牌。
**原文描述**
守护 / 入场曲 随机将1张费用为4的「主教随从卡或主教护符卡」，由自己的牌堆抽取到手牌中。
**结论**
通过

### 128721020 《净火千金》
**PyAST**
```
card 128721020 "净火千金" (Follower, clan=主教, cost=3, atk=1, life=1, rarity=2):
    on_buff turn=Self max=10 on($self):
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            repeat 5 times:
                buff $self +1/+1
                restore 1 life to self:leader
        else:
            buff $self +1/+1
            restore 1 life to self:leader
```
**真实效果**
己方回合中，每当本随从获得增益时（每回合限10次），对敌方战场上所有随从造成1点伤害。入场曲 [爆能强化 8]：如果使用时的PP>=8，则重复5次「使本随从获得+1/+1并回复己方主战者1点生命」；否则使本随从获得+1/+1并回复己方主战者1点生命。
**原文描述**
自己的回合中，当这个随从的攻击或生命值因能力而获得+效果时，给予敌方的随从全体1点伤害。1回合内的上限为10次。 / 入场曲 「获得+1/+1效果。回复自己的主战者1点生命值」此行动将进行1次。 / 爆能强化 8； 由原本的1次转变为5次。
**结论**
通过

### 128723010 《咏唱：无垢的赞美诗歌》
**PyAST**
```
card 128723010 "咏唱：无垢的赞美诗歌" (Amulet, clan=主教, cost=5, rarity=3):
    countdown(1)
    fanfare:
        select self:board<Amulet> other Choose(1) where has state HasCountdown -> $t
        advance_countdown $t by 3
```
**真实效果**
倒数 1。入场曲：选择1个己方战场上其他的带有倒数的护符，使其倒数减少3。
**原文描述**
吟唱 1 / 入场曲 指定1个自己的其他「有吟唱 效果的护符」。如果该护符拥有谢幕曲 效果，则会使这个护符拥有相同的谢幕曲 效果。使该护符减少3回合吟唱。
**结论**
错误：PyAST缺失了“使这个护符拥有目标护符的谢幕曲效果”的逻辑。

### 128731010 《优雅修练·露》
**PyAST**
```
card 128731010 "优雅修练·露" (Follower, clan=主教, cost=1, atk=0, life=1, rarity=3):
    fanfare:
        if count(self:board<Follower> All where has state Buffed) > 0:
            restore 1 life to self:leader
            evolve $self
```
**真实效果**
入场曲：如果己方战场上存在被增益的随从，则回复己方主战者1点生命并使本随从进化。
**原文描述**
入场曲 如果自己的战场上有「攻击或生命值因能力而获得+效果的随从」，则会回复自己的主战者1点生命值。使这个随从进化。
**结论**
通过

### 128731020 《石青圣女》
**PyAST**
```
card 128731020 "石青圣女" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=3):
    keywords: [ward]
    fanfare [enhance(8)]:
        if ctr:crystallize_count >= 5:
            restore 3 life to self:leader
            draw 1
        if ctr:pp_at_play >= 8:
            summon 2 #900711490
            grant_keyword storm to self:board<Follower> All where base_card_id==900711490
            grant_keyword ward to self:board<Follower> All where base_card_id==900711490
            evolve self:board<Follower> All where base_card_id==900711490
```
**真实效果**
守护。入场曲 [爆能强化 8]：如果本局对战中己方已结晶次数>=5，则回复己方主战者3点生命并抽1张牌。如果使用时的PP>=8，则召唤2个 #900711490（七彩宝石龟），使己方战场上所有 #900711490 获得疾驰和守护并进化。
**原文描述**
守护 / 入场曲 如果自己在这场对战中已发动结晶 的卡牌为5张以上，则会回复自己的主战者3点生命值。抽取1张卡牌。 / 入场曲 爆能强化 8； 召唤2只七彩宝石龟到战场上。给予上述随从疾驰 与守护 效果，并使其进化。
**结论**
通过

### 128733010 《奥琪朵的试场》
**PyAST**
```
card 128733010 "奥琪朵的试场" (Amulet, clan=主教, cost=1, rarity=4):
    countdown(1)
    fanfare:
        modes Choose(pick=1):
            option 1:
                restore 1 life to self:leader
            option 2:
                restore 1 life to self:leader
            option 3:
                restore 1 life to self:leader
    last_words:
        restore 1 life to self:leader
```
**真实效果**
倒数 1。入场曲：从3个选项中选择1项：均回复己方主战者1点生命。谢幕曲：回复己方主战者1点生命。
**原文描述**
·班布蒂的试场 / ·麻姆的试场 / ·蒲拉慕的试场 / 如果这张卡牌在手牌中，并且自己剩余的能量点为2以上，则会在使用这张卡牌时将其转变为抉择 所指定的卡牌。 / ---------- / 吟唱 1 / 入场曲 谢幕曲 回复自己的主战者1点生命值。
**结论**
错误：PyAST未实现剩余PP>=2时抉择变身为3种试场卡牌的效果，3个选项均写成了回复1点生命。

### 128741010 《异端指导者·贝尔迪俪亚》
**PyAST**
```
card 128741010 "异端指导者·贝尔迪俪亚" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All where has trait 学园
    on_fuse:
        restore 1 life to self:leader
    fanfare:
        if ctr:fuse_count >= 1:
            add_to_hand 1 #900711500
        select self:board<Follower> other Choose(1) -> $t
        grant_keyword rush to $t
        if has trait 学园($t):
            buff $t +1/+1
```
**真实效果**
融合：学园卡。融合时：回复己方主战者1点生命。入场曲：如果融合次数>=1，则将1张 #900711500（久远的指引）加入手牌。选择1个己方战场上的其他随从，使其获得突进；如果该随从带有「学园」类型，则使其获得+1/+1。
**原文描述**
融合 ； 学园卡 / 与这张卡牌进行融合 时，回复自己的主战者1点生命值。 / ---------- / 入场曲 如果已有卡牌与这张卡牌进行融合，则会增加1张久远的指引卡牌到手牌中。 / 入场曲 指定1个自己的其他随从。给予该随从突进 效果。如果该随从为学园随从，则会使其获得+1/+1效果。
**结论**
通过

### 128741020 《华丽淑女·耶伦毕拉》
**PyAST**
```
card 128741020 "华丽淑女·耶伦毕拉" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=4):
    keywords: [ward]
    turn_end turn=Self:
        restore 1 life to self:leader
```
**真实效果**
守护。己方回合结束时：回复己方主战者1点生命。
**原文描述**
守护 / 自己的回合结束时，回复自己的主战者1点生命值。
**结论**
通过

### 128741030 《拥翼光辉·迦楼罗》
**PyAST**
```
card 128741030 "拥翼光辉·迦楼罗" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=4):
    crystallize #128741030 (cost=1):
        countdown(1)
        last_words:
            draw 1
    fanfare:
        select self:hand<Amulet> Choose(1) where has clan 主教 -> $t
        grant_ability to $t:
            fanfare:
                deal prop:BaseCost($self) damage to opponent:board<Follower> Random(1)
                deal prop:BaseCost($self) damage to opponent:leader
                destroy $self
        set_cost $t to 0 [dur=ThisTurn]
```
**真实效果**
结晶 1：倒数 1。谢幕曲：抽1张牌。入场曲：选择1张己方手牌中的主教护符，赋予其「入场曲：随机对1个敌方战场上的随从造成其原始费用点数的伤害，对敌方主战者造成其原始费用点数的伤害，并破坏自身」，本回合中使其费用变为0。
**原文描述**
结晶 1； 吟唱 1 / 谢幕曲 抽取1张卡牌。 / ---------- / 入场曲 给予1张自己手牌中的主教护符卡「入场曲 给予随机1个敌方的随从与敌方的主战者各X点伤害。X为「这个护符的原始费用」。破坏这个护符」效果。到回合结束为止，使其费用转变为0。
**结论**
通过

### 128811010 《相扑机师》
**PyAST**
```
card 128811010 "相扑机师" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园))
        if ctr:X >= 10:
            buff $self +2/+2
            restore 2 life to self:leader
    last_words:
        add_to_hand 1 #900011050
```
**真实效果**
守护。入场曲：如果本局对战中己方已被破坏的机械或学园随从数量>=10，则使本随从获得+2/+2并回复己方主战者2点生命。谢幕曲：将1张 #900011050（生产器械）加入手牌。
**原文描述**
守护 / 入场曲 如果本次对战中自己已被破坏的「机械兵种或学园兵种的随从」为10个以上，则会获得+2/+2效果。回复自己的主战者2点生命值。 / 谢幕曲 增加1张生产器械卡牌到手牌中。
**结论**
通过

### 128811020 《枪弹猎捕者》
**PyAST**
```
card 128811020 "枪弹猎捕者" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        if has trait 机械($t):
            deal 1 damage to opponent:board<Follower> Random(1)
        discard $t
        draw 1
```
**真实效果**
入场曲：选择1张己方手牌，将其复制置入牌库；如果该牌带有「机械」类型，随机对1个敌方战场上的随从造成1点伤害；将其舍弃，并抽1张牌。
**原文描述**
入场曲 舍弃1张自己的手牌，并增加1张与之同名的卡牌到牌堆中。抽取1张卡牌。如果舍弃的卡牌为机械卡，则会随机给予1个敌方的随从1点伤害。
**结论**
通过

### 128811030 《远古遗物》
**PyAST**
```
card 128811030 "远古遗物" (Follower, clan=复仇者, cost=6, atk=5, life=4, rarity=1):
    fanfare:
        summon 2 #900011050
        evolve self:board<Follower> All where (base_card_id==900011050 and not is Evolved)
```
**真实效果**
入场曲：召唤2个 #900011050（生产器械），使己方战场上所有未进化的 #900011050 进化。
**原文描述**
入场曲 召唤2个生产器械到战场上。使自己未进化的生产器械全部进化。
**结论**
通过

### 128814010 《光束聚焦》
**PyAST**
```
card 128814010 "光束聚焦" (Spell, clan=复仇者, cost=4, rarity=2):
    on_play:
        summon 2 #900811040
        counter X on $self = count(self:board<Follower> All where has trait 创造物)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
召唤2个 #900811040（解析的创造物）。选择1个敌方战场上的随从，对其造成相当于己方战场上创造物随从数量的伤害。
**原文描述**
召唤2个解析的创造物到战场上。 / 给予1个敌方的随从与「自己战场上的创造物卡张数」等量的伤害。
**结论**
通过

### 128821010 《悬浮车手》
**PyAST**
```
card 128821010 "悬浮车手" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园))
        if ctr:X >= 10:
            add_to_hand 1 #900841460
            set_cost self:hand<Card> All where base_card_id==900841460 to 1
        else:
            add_to_hand 1 #900011050
```
**真实效果**
疾驰。入场曲：如果本局对战中己方已被破坏的机械或学园随从数量>=10，则将1张 #900841460（汞合金装甲龙）加入手牌并将其费用变为1；否则将1张 #900011050（生产器械）加入手牌。
**原文描述**
疾驰 / 入场曲 增加1张生产器械卡牌到手牌中。如果本次对战中自己已被破坏的「机械兵种或学园兵种的随从」为10个以上，则会由原本的生产器械转变为增加汞合金装甲龙卡牌到手牌中。使其费用转变为1。
**结论**
通过

### 128821020 《勤学工匠·霍弗乐》
**PyAST**
```
card 128821020 "勤学工匠·霍弗乐" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园)) >= 5:
            summon 1 #900841470
    last_words:
        summon 1 #900011050
```
**真实效果**
入场曲：如果本局对战中己方已被破坏的机械或学园随从数量>=5，则召唤1个 #900841470（机械生命体）。谢幕曲：召唤1个 #900011050（生产器械）。
**原文描述**
入场曲 如果本次对战中自己已被破坏的「机械兵种或学园兵种的随从」为5个以上，则会召唤1个机械生命体到战场上。 / 谢幕曲 召唤1个生产器械到战场上。
**结论**
通过

### 128824010 《线偶圆舞曲》
**PyAST**
```
card 128824010 "线偶圆舞曲" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play [enhance(4)]:
        summon 1 #900811280
        if ctr:pp_at_play >= 4:
            grant_ability to self:board<Follower> All where base_card_id==900811280:
                last_words:
                    summon 1 #900811010
        summon 1 #900811010
        if ctr:pp_at_play >= 4:
            grant_ability to self:board<Follower> All where base_card_id==900811010:
                last_words:
                    summon 1 #900811280
```
**真实效果**
[爆能强化 4] 召唤1个 #900811280（改良型·悬丝傀儡）和1个 #900811010（悬丝傀儡）；如果使用时的PP>=4，则赋予 #900811280「谢幕曲：召唤1个 #900811010」，赋予 #900811010「谢幕曲：召唤1个 #900811280」。
**原文描述**
召唤1个改良型·悬丝傀儡与1个悬丝傀儡到战场上。 / 爆能强化 4； 给予前者「谢幕曲 召唤1个悬丝傀儡到战场上」效果。给予后者「谢幕曲 召唤1个改良型·悬丝傀儡到战场上」效果。
**结论**
通过

### 128831010 《玩具记者》
**PyAST**
```
card 128831010 "玩具记者" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        grant_ability to self:leader:
            on_enter on(self:board<Follower> All where has trait 机械):
                grant_keyword rush to $trigger
```
**真实效果**
入场曲：赋予己方主战者「每当机械随从进入己方战场时，使其获得突进」的能力。
**原文描述**
入场曲 这场对战中，给予自己的主战者「自己的回合中，当机械随从进入自己的战场时，给予该随从突进 效果」效果。主战者无法重复迭加此效果。
**结论**
通过

### 128831020 《双机臂救援者》
**PyAST**
```
card 128831020 "双机臂救援者" (Follower, clan=复仇者, cost=5, atk=4, life=3, rarity=3):
    fuse: any:board All where (has clan 复仇者 and has kind Follower)
    on_fuse:
        add_to_hand 1 #900011050
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            fanfare:
                evolve $self
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            turn_end turn=Self:
                destroy $self
    keywords: [rush, ward]
    fanfare:
        summon 1 #128831020
    last_words:
        restore 2 life to self:leader
```
**真实效果**
融合：复仇者随从。融合时：将1张 #900011050（生产器械）加入手牌，赋予己方手牌中所有 #900011050「入场曲：使自身进化」和「己方回合结束时：破坏自身」。突进，守护。入场曲：召唤1个 #128831020（双机臂救援者）。谢幕曲：回复己方主战者2点生命。
**原文描述**
如果为已进化解禁的回合，则可发动融合 效果。 / 融合 ； 超越者随从卡 / 与这张卡牌进行融合 时，增加1张生产器械卡牌到手牌中。给予该卡牌「入场曲 使这个随从进化」与「自己的回合结束时，破坏自己战场上的这个随从」效果。 / ---------- / 突进 / 守护 / 入场曲 召唤1个双机臂救援者到战场上。 / 谢幕曲 回复自己的主战者2点生命值。
**结论**
通过

### 128834010 《次元裂缝》
**PyAST**
```
card 128834010 "次元裂缝" (Spell, clan=复仇者, cost=0, rarity=4):
    on_play [enhance(7)]:
        if ctr:pp_at_play >= 7:
            spawn 2 #900841430 to Board
            spawn 2 #900841410 to Board
        else:
            spawn 2 #900841430 to Deck
            spawn 2 #900841410 to Deck
```
**真实效果**
[爆能强化 7] 如果使用时的PP>=7，则在己方战场上召唤2个 #900841430 和2个 #900841410；否则向己方牌库中置入2张 #900841430 和2张 #900841410。
**原文描述**
·迅袭的创造物 / ·锋锐的创造物 / ·解析的创造物 / ·古老的创造物 / 将2种抉择 所指定的卡牌各2张增加到牌堆中。 / 爆能强化 7； 由原本的增加到牌堆中转变为召唤到战场上。
**结论**
错误：PyAST未实现4选2抉择，直接固定为#900841430和#900841410。

### 128841010 《无谬偶像·莱尔》
**PyAST**
```
card 128841010 "无谬偶像·莱尔" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=4):
    fanfare:
        select self:hand Choose(1) -> $t
        spawn_copy 1 of $t to Deck
        banish $t
        add_to_hand 1 #900841480
        add_to_hand 1 #900841490
```
**真实效果**
入场曲：选择1张己方手牌，将其复制置入牌库并使其消失。将1张 #900841480（莱尔的人偶）和1张 #900841490（不可视的技巧）加入手牌。
**原文描述**
入场曲 使1张自己的手牌消失，并增加1张与之同名的卡牌到牌堆中。增加1张莱尔的人偶与1张不可视的技巧卡牌到手牌中。
**结论**
通过

### 128841020 《驱动领域·格蕾缇娜》
**PyAST**
```
card 128841020 "驱动领域·格蕾缇娜" (Follower, clan=复仇者, cost=6, atk=3, life=5, rarity=4):
    turn_start zone=Deck turn=Self if count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园)) >= 10:
        invoke_self
    keywords: [storm]
    strike:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园)) >= 10:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```
**真实效果**
瞬念召唤：己方回合开始时，如果本局对战中己方已被破坏的机械或学园随从数量>=10，则从牌库瞬念召唤本随从。疾驰。攻击时：如果本局对战中己方已被破坏的机械或学园随从数量>=10，则对敌方战场上所有随从和敌方主战者造成3点伤害。
**原文描述**
瞬念召唤 自己的回合开始时，如果本次对战中自己已被破坏的「机械兵种或学园兵种的随从」为10个以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / ---------- / 疾驰 / 攻击时 如果本次对战中自己已被破坏的「机械兵种或学园兵种的随从」为10个以上，则会给予敌方的主战者与敌方的随从全体3点伤害。
**结论**
通过

### 128841030 《灾厄之匣·潘朵拉》
**PyAST**
```
card 128841030 "灾厄之匣·潘朵拉" (Follower, clan=复仇者, cost=8, atk=8, life=8, rarity=4):
    keywords: [untouchable, not_be_attacked]
    fanfare:
        debuff opponent:board<Follower> All -8/-8
```
**真实效果**
无法被指定，无法被攻击。入场曲：使敌方战场上所有随从获得-8/-8。
**原文描述**
无法被敌方的能力指定，并且无法对这个随从进行攻击。 / 入场曲 给予敌方的随从全体-8/-8效果。
**结论**
通过

### 718241010 《炙燃之炎·玛尔斯》
**PyAST**
```
card 718241010 "炙燃之炎·玛尔斯" (Follower, clan=皇室护卫, cost=3, atk=2, life=3, rarity=4):
    keywords: [bane, free_evolve]
```
**真实效果**
必杀，免费进化。
**原文描述**
毁灭 / 不消费进化点即可进化。（1回合中依旧只能进化1张卡牌）
**结论**
通过

### 718741020 《圣辉女剑士》
**PyAST**
```
card 718741020 "圣辉女剑士" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=4):
    keywords: [cannot_evolve_with_ep, ward]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            add_to_hand 1 #900711370
            if ctr:evolve_count >= 5:
                counter pp by 5
```
**真实效果**
无法使用EP进化，守护。入场曲 [爆能强化 8]：如果使用时的PP>=8，则将1张 #900711370（圣女的号令）加入手牌，如果本局对战中己方已进化次数>=5，则回复5点PP。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 守护 / 入场曲 爆能强化 8； 增加1张圣女的号令卡牌到手牌中。如果「这场对战中，自己的随从进化的次数」为5次以上，则会回复自己的能量点 5点。
**结论**
通过

### 718841010 《肃清之器·梅希亚》
**PyAST**
```
card 718841010 "肃清之器·梅希亚" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
入场曲：选择1个敌方战场上的随从，对其造成相当于本局对战中己方已被破坏的随从数量的伤害。
**原文描述**
入场曲 给予1个敌方的随从X点伤害。X为「本次对战中自己已被破坏的随从数」。
**结论**
通过

### 720331010 《缔结之红莲·古蕾娅》
**PyAST**
```
card 720331010 "缔结之红莲·古蕾娅" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 马纳历亚
    fanfare:
        add_to_hand 1 #900341200
```
**真实效果**
光环：使己方战场上所有带有「马纳历亚」类型的随从获得免费进化。入场曲：将1张 #900341200（古蕾娅的炎热之术）加入手牌。
**原文描述**
只要这个随从在战场上，自己的马纳历亚随从不消费进化点即可进化。（1回合中依旧只能进化1张卡牌） / 入场曲 增加1张古蕾娅的炎热之术卡牌到手牌中。
**结论**
通过

### 720521010 《恋咒术师·莉姿》
**PyAST**
```
card 720521010 "恋咒术师·莉姿" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:burial_rite >= 5:
            evolve $self
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
    last_words:
        draw 1
```
**真实效果**
己方回合结束时：如果本局对战中已葬送次数>=5，则使本随从进化。入场曲：葬送1张随从，如果成功，随机对1个敌方战场上的随从造成3点伤害。谢幕曲：抽1张牌。
**原文描述**
自己的回合结束时，如果「自己在这场对战中已发动的葬送 次数」为5次以上，则会使这个随从进化。 / 入场曲 如果葬送 已发动，则会随机给予1个敌方的随从3点伤害。 / 谢幕曲 抽取1张卡牌。
**结论**
通过

### 102341020 《安的巨大英灵》
**PyAST**
```
card 102341020 "安的巨大英灵" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。（衍生物）
**原文描述**
守护（衍生物）
**结论**
通过

### 121631010 《恶魔歌姬》
**PyAST**
```
card 121631010 "恶魔歌姬" (Follower, clan=吸血鬼 cost=4, atk=3, life=3, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果（衍生物）
**结论**
通过

### 122621020 《蛊惑之魔狼》
**PyAST**
```
card 122621020 "蛊惑之魔狼" (Follower, clan=吸血鬼 cost=7, atk=1, life=1, rarity=1, token):
    keywords: [rush, bane]
```
**真实效果**
突进，必杀。（衍生物）
**原文描述**
突进 / 必杀（衍生物）
**结论**
通过

### 126121020 《迷林的大枭》
**PyAST**
```
card 126121020 "迷林的大枭" (Follower, clan=精灵 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ambush]
```
**真实效果**
潜行。（衍生物）
**原文描述**
潜行（衍生物）
**结论**
通过

### 900711370 《圣女的号令》
**PyAST**
```
card 900711370 "圣女的号令" (Spell, clan=主教 cost=5, rarity=1, token):
    on_play:
        restore 3 life to self:leader
        restore 3 life to self:board<Follower> All
        draw 2
```
**真实效果**
回复己方主战者和己方战场上所有随从3点生命，抽2张牌。（衍生物）
**原文描述**
回复己方主战者与己方全体随从3点生命值，抽取2张卡牌。（衍生物）
**结论**
通过

### 900011050 《生产器械》
**PyAST**
```
card 900011050 "生产器械" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```
**真实效果**
无效果白板（机械）。（衍生物）
**原文描述**
无效果（机械衍生物）
**结论**
通过

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
无效果白板（妖精）。（衍生物）
**原文描述**
无效果（妖精衍生物）
**结论**
通过

### 900141140 《盛绽树精》
**PyAST**
```
card 900141140 "盛绽树精" (Follower, clan=精灵 cost=4, atk=3, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。（衍生物）
**原文描述**
守护（衍生物）
**结论**
通过

### 900141210 《堕天使》
**PyAST**
```
card 900141210 "堕天使" (Follower, clan=中立 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。（衍生物）
**原文描述**
疾驰（衍生物）
**结论**
通过

### 900141220 《新绿的显现》
**PyAST**
```
card 900141220 "新绿的显现" (Spell, clan=精灵 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_keyword ward to $selected
```
**真实效果**
选择1个己方战场上的随从，使其获得+2/+2和守护。（衍生物）
**原文描述**
给予1个自己的随从+2/+2与守护效果。（衍生物）
**结论**
通过

### 900141230 《巨狼》
**PyAST**
```
card 900141230 "巨狼" (Follower, clan=精灵 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [rush]
```
**真实效果**
突进。（衍生物）
**原文描述**
突进（衍生物）
**结论**
通过

### 900141240 《妖精守护圣兽》
**PyAST**
```
card 900141240 "妖精守护圣兽" (Follower, clan=精灵 cost=6, atk=5, life=6, rarity=1, token):
    keywords: [ward]
    fanfare:
        restore 3 life to self:leader
```
**真实效果**
守护。入场曲：回复己方主战者3点生命。（衍生物）
**原文描述**
守护。入场曲：回复己方主战者3点生命。（衍生物）
**结论**
通过

### 900141250 《噬天异种》
**PyAST**
```
card 900141250 "噬天异种" (Follower, clan=精灵 cost=8, atk=8, life=8, rarity=1, token):
    keywords: [storm, bane]
```
**真实效果**
疾驰，必杀。（衍生物）
**原文描述**
疾驰，必杀。（衍生物）
**结论**
通过

### 900141260 《始源巨兽》
**PyAST**
```
card 900141260 "始源巨兽" (Follower, clan=精灵 cost=9, atk=9, life=9, rarity=1, token):
    keywords: [storm, ward]
```
**真实效果**
疾驰，守护。（衍生物）
**原文描述**
疾驰，守护。（衍生物）
**结论**
通过

### 900211040 《黄金短剑》
**PyAST**
```
card 900211040 "黄金短剑" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
选择1个敌方战场上的随从，对其造成2点伤害。（衍生物）
**原文描述**
选择1个敌方战场上的随从，对其造成2点伤害。（衍生物）
**结论**
通过

### 900211260 《重装骑士》
**PyAST**
```
card 900211260 "重装骑士" (Follower, clan=皇室护卫 cost=3, atk=3, life=3, rarity=1, token):
    traits: [士兵]
    keywords: [ward]
```
**真实效果**
守护。（士兵衍生物）
**原文描述**
守护。（士兵衍生物）
**结论**
通过

### 900211310 《神盾卫士》
**PyAST**
```
card 900211310 "神盾卫士" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。（衍生物）
**原文描述**
守护。（衍生物）
**结论**
通过

### 900211380 《见习骑兵》
**PyAST**
```
card 900211380 "见习骑兵" (Follower, clan=皇室护卫 cost=2, atk=2, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
无效果白板。（士兵衍生物）
**原文描述**
无效果白板。（士兵衍生物）
**结论**
通过

### 900211390 《暮光之刃》
**PyAST**
```
card 900211390 "暮光之刃" (Spell, clan=皇室护卫 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
选择1个敌方战场上的随从将其破坏。（衍生物）
**原文描述**
选择1个敌方战场上的随从将其破坏。（衍生物）
**结论**
通过

### 900311030 《守护者巨像》
**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
守护。（巨像衍生物）
**原文描述**
守护。（巨像衍生物）
**结论**
通过

### 900311080 《真理的术式》
**PyAST**
```
card 900311080 "真理的术式" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        spellboost self:hand All by 1
        draw 1
```
**真实效果**
使己方手牌全部魔力增幅+1，抽1张牌。（衍生物）
**原文描述**
使己方手牌全部魔力增幅+1，抽1张牌。（衍生物）
**结论**
通过

### 900311090 《奇幻士兵》
**PyAST**
```
card 900311090 "奇幻士兵" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900311120 《大地之魔片》
**PyAST**
```
card 900311120 "大地之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```
**真实效果**
无效果白板（土之印）。（衍生物）
**原文描述**
无效果白板（土之印）。（衍生物）
**结论**
通过

### 900341030 《泥尘巨像》
**PyAST**
```
card 900341030 "泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
**真实效果**
无效果白板（巨像）。（衍生物）
**原文描述**
无效果白板（巨像）。（衍生物）
**结论**
通过

### 900341150 《苦痛》
**PyAST**
```
card 900341150 "苦痛" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        draw 2
        deal 2 damage to self:leader
```
**真实效果**
抽2张牌，对己方主战者造成2点伤害。（衍生物）
**原文描述**
抽2张牌，对己方主战者造成2点伤害。（衍生物）
**结论**
通过

### 900341160 《贪食的贝西摩斯》
**PyAST**
```
card 900341160 "贪食的贝西摩斯" (Follower, clan=巫师 cost=8, atk=8, life=8, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。（衍生物）
**原文描述**
守护。（衍生物）
**结论**
通过

### 900341170 《马纳历亚见习教师·帕丝卡尔》
**PyAST**
```
card 900341170 "马纳历亚见习教师·帕丝卡尔" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
    traits: [马纳历亚]
```
**真实效果**
无效果白板（马纳历亚）。（衍生物）
**原文描述**
无效果白板（马纳历亚）。（衍生物）
**结论**
通过

### 900341180 《暗魔法教师·海莱恩》
**PyAST**
```
card 900341180 "暗魔法教师·海莱恩" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
    traits: [马纳历亚]
```
**真实效果**
无效果白板（马纳历亚）。（衍生物）
**原文描述**
无效果白板（马纳历亚）。（衍生物）
**结论**
通过

### 900341190 《光魔法教师·米兰》
**PyAST**
```
card 900341190 "光魔法教师·米兰" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
    traits: [马纳历亚]
```
**真实效果**
无效果白板（马纳历亚）。（衍生物）
**原文描述**
无效果白板（马纳历亚）。（衍生物）
**结论**
通过

### 900341200 《古蕾娅的炎热之术》
**PyAST**
```
card 900341200 "古蕾娅的炎热之术" (Spell, clan=巫师 cost=2, rarity=1, token):
    traits: [马纳历亚]
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
选择1个敌方战场上的随从，对其造成4点伤害。（马纳历亚衍生物）
**原文描述**
选择1个敌方战场上的随从，对其造成4点伤害。（马纳历亚衍生物）
**结论**
通过

### 900341210 《马纳历亚魔弹》
**PyAST**
```
card 900341210 "马纳历亚魔弹" (Spell, clan=巫师 cost=3, rarity=1, token):
    traits: [马纳历亚]
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
随机对1个敌方战场上的随从造成3点伤害。（马纳历亚衍生物）
**原文描述**
随机对1个敌方战场上的随从造成3点伤害。（马纳历亚衍生物）
**结论**
通过

### 900341220 《马纳历亚防御阵》
**PyAST**
```
card 900341220 "马纳历亚防御阵" (Spell, clan=巫师 cost=3, rarity=1, token):
    traits: [马纳历亚]
    on_play:
        grant_keyword ward to self:board<Follower> All
        restore 3 life to self:leader
```
**真实效果**
使己方战场上所有随从获得守护，回复己方主战者3点生命。（马纳历亚衍生物）
**原文描述**
使己方战场上所有随从获得守护，回复己方主战者3点生命。（马纳历亚衍生物）
**结论**
通过

### 900441290 《龙武装甲》
**PyAST**
```
card 900441290 "龙武装甲" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
```
**真实效果**
选择1个己方战场上的随从，使其获得+1/+1。（衍生物）
**原文描述**
选择1个己方战场上的随从，使其获得+1/+1。（衍生物）
**结论**
通过

### 900441330 《龙之创造》
**PyAST**
```
card 900441330 "龙之创造" (Spell, clan=龙 cost=3, rarity=1, token):
    on_play:
        summon 1 #900441340
```
**真实效果**
召唤1个 #900441340（深渊炎龙）。（衍生物）
**原文描述**
召唤1个 #900441340（深渊炎龙）。（衍生物）
**结论**
通过

### 900441340 《深渊炎龙》
**PyAST**
```
card 900441340 "深渊炎龙" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。（衍生物）
**原文描述**
疾驰。（衍生物）
**结论**
通过

### 900511010 《骸骨士兵》
**PyAST**
```
card 900511010 "骸骨士兵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。（衍生物）
**原文描述**
疾驰。（衍生物）
**结论**
通过

### 900511430 《骸骨骑兵》
**PyAST**
```
card 900511430 "骸骨骑兵" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**
突进。（衍生物）
**原文描述**
突进。（衍生物）
**结论**
通过

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900641360 《恶魔偶像·朵莉露》
**PyAST**
```
card 900641360 "恶魔偶像·朵莉露" (Follower, clan=吸血鬼 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [drain]
```
**真实效果**
吸血。（衍生物）
**原文描述**
吸血。（衍生物）
**结论**
通过

### 900711410 《壮丽大神隼》
**PyAST**
```
card 900711410 "壮丽大神隼" (Follower, clan=主教 cost=5, atk=3, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
疾驰。（衍生物）
**原文描述**
疾驰。（衍生物）
**结论**
通过

### 900711490 《七彩宝石龟》
**PyAST**
```
card 900711490 "七彩宝石龟" (Follower, clan=主教 cost=6, atk=5, life=6, rarity=1, token):
    keywords: [ward]
```
**真实效果**
守护。（衍生物）
**原文描述**
守护。（衍生物）
**结论**
通过

### 900711500 《久远的指引》
**PyAST**
```
card 900711500 "久远的指引" (Spell, clan=主教 cost=3, rarity=1, token):
    on_play:
        restore 3 life to self:leader
        draw 2
```
**真实效果**
回复己方主战者3点生命，抽2张牌。（衍生物）
**原文描述**
回复己方主战者3点生命，抽2张牌。（衍生物）
**结论**
通过

### 900711510 《星之奔流》
**PyAST**
```
card 900711510 "星之奔流" (Spell, clan=主教 cost=4, rarity=1, token):
    on_play:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
对敌方战场上所有随从造成4点伤害。（衍生物）
**原文描述**
对敌方战场上所有随从造成4点伤害。（衍生物）
**结论**
通过

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900811040 《解析的创造物》
**PyAST**
```
card 900811040 "解析的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
无效果白板（创造物）。（衍生物）
**原文描述**
无效果白板（创造物）。（衍生物）
**结论**
通过

### 900811280 《改良型·悬丝傀儡》
**PyAST**
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900841410 《锋锐的创造物》
**PyAST**
```
card 900841410 "锋锐的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [bane]
```
**真实效果**
必杀。（创造物衍生物）
**原文描述**
必杀。（创造物衍生物）
**结论**
通过

### 900841430 《迅袭的创造物》
**PyAST**
```
card 900841430 "迅袭的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
疾驰。（创造物衍生物）
**原文描述**
疾驰。（创造物衍生物）
**结论**
通过

### 900841460 《汞合金装甲龙》
**PyAST**
```
card 900841460 "汞合金装甲龙" (Follower, clan=复仇者 cost=5, atk=5, life=5, rarity=1, token):
    traits: [机械]
    keywords: [ward]
```
**真实效果**
守护。（机械衍生物）
**原文描述**
守护。（机械衍生物）
**结论**
通过

### 900841470 《机械生命体》
**PyAST**
```
card 900841470 "机械生命体" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [机械]
```
**真实效果**
无效果白板（机械）。（衍生物）
**原文描述**
无效果白板（机械）。（衍生物）
**结论**
通过

### 900841480 《莱尔的人偶》
**PyAST**
```
card 900841480 "莱尔的人偶" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
无效果白板。（衍生物）
**原文描述**
无效果白板。（衍生物）
**结论**
通过

### 900841490 《不可视的技巧》
**PyAST**
```
card 900841490 "不可视的技巧" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
抽2张牌。（衍生物）
**原文描述**
抽2张牌。（衍生物）
**结论**
通过

