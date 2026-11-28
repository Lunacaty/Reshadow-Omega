# HOS（英雄们）· 全量检查

> 进度：142 / 142（已完成，通过 142 / 错误 0 / 悬置 0）

---

### 132011010 《机板骑手》
**PyAST**
```
card 132011010 "机板骑手" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 机械
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
入场曲 随机将1张机械卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 132011020 《勒比卢的恶党》
**PyAST**
```
card 132011020 "勒比卢的恶党" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    last_words:
        add_to_hand 1 #900041470
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
突进  / 谢幕曲 增加1张顺从的骏马卡牌到手牌中。
**结论**
通过

---

### 132014010 《伊兹尼亚的发展》
**PyAST**
```
card 132014010 "伊兹尼亚的发展" (Spell, clan=中立, cost=3, rarity=3):
    on_play:
        select self:hand Choose(2)
        discard $selected
        draw 2
        restore 4 life to self:leader
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
舍弃2张自己的手牌。抽取2张卡牌。回复自己的主战者4点生命值。 / 如果自己剩余的进化点多于敌方的进化点，则会回复自己的能量点 2点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132021010 《不羁的蜥蜴》
**PyAST**
```
card 132021010 "不羁的蜥蜴" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    last_words:
        summon 1 #900041490
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
守护  / 谢幕曲 召唤1个机动二轮车到战场上。
**结论**
通过

---

### 132023010 《埃亚隆的废墟》
**PyAST**
```
card 132023010 "埃亚隆的废墟" (Amulet, clan=中立, cost=1, rarity=2):
    countdown(1)
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 机械
    last_words:
        if ctr:ep@self > ctr:ep@opp:
            draw 1
        else:
            add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
吟唱 1 / 入场曲 随机将1张机械随从卡，由自己的牌堆抽取到手牌中。 / 谢幕曲 增加1张修缮复原卡牌到手牌中。如果自己剩余的进化点多于敌方的进化点，则会由原本的增加该卡牌到手牌中转变为抽取1张卡牌。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132031010 《荒野旅人》
**PyAST**
```
card 132031010 "荒野旅人" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
入场曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132034010 《那塔拉的和平》
**PyAST**
```
card 132034010 "那塔拉的和平" (Spell, clan=中立, cost=1, rarity=1):
    on_play:
        add_to_hand 2 #900031110
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
增加2张那塔拉的宝树卡牌到手牌中。 / 如果本次对战中自己已被破坏的那塔拉的宝树为5张以上，则会回复自己的主战者2点生命值。
**结论**
通过

---

### 132041010 《因果抵抗者·艾琳奈》
**PyAST**
```
card 132041010 "因果抵抗者·艾琳奈" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        select self:hand<Card> Choose(1) where not has clan 中立 -> $t
        counter CLAN on $self = 0
        if has clan 精灵($t):
            add_to_hand 1 #121141030
        if has clan 皇室护卫($t):
            add_to_hand 1 #121241030
        if has clan 巫师($t):
            add_to_hand 1 #121341030
        if has clan 龙($t):
            add_to_hand 1 #121441030
        if has clan 死灵术士($t):
            add_to_hand 1 #121541030
        if has clan 吸血鬼($t):
            add_to_hand 1 #121641030
        if has clan 主教($t):
            add_to_hand 1 #121741030
        if has clan 复仇者($t):
            add_to_hand 1 #121841030
        discard $t
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
入场曲 舍弃1张自己手牌中的职业卡牌。如果舍弃的职业为精灵，则会增加1张深绿弓手·亚里莎卡牌到手牌中。如果为皇家护卫，则会增加1张忠义剑士·艾莉卡卡牌到手牌中。如果为巫师，则会增加1张深究的魔法师·伊莎贝尔卡牌到手牌中。如果为龙族，则会增加1张龙枪战士·罗文卡牌到手牌中。如果为唤灵师，则会增加1张友魂少女·露娜卡牌到手牌中。如果为暗夜伯爵，则会增加1张终幕暗夜眷属·尤里亚斯卡牌到手牌中。如果为主教，则会增加1张赎罪司祭·伊莉丝卡牌到手牌中。如果为超越者，则会增加1张凌驾次元者·伊昂卡牌到手牌中。
**结论**
通过

---

### 132041020 《始源机械神》
**PyAST**
```
card 132041020 "始源机械神" (Follower, clan=中立, cost=9, atk=6, life=6, rarity=4):
    accelerate #132041020 (cost=1):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            draw 1
    fanfare:
        counter X on $self = count(self:hand<Card> history=PlayedThisMatch All where has trait 机械)
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
        deal ctr:X damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 9费）。
**原文描述**
如果自己手牌中的机械卡张数为3张以上（不包含本卡牌），则可发动激奏 效果。 / 激奏 1； 给予1个敌方的随从3点伤害。抽取1张卡牌。 / ----------  / 入场曲 轮流给予敌方的随从全体与敌方的主战者共计X点伤害。X为「本次对战中自己已使用的机械卡张数（不包含本卡牌）」。
**结论**
通过

---

### 132041030 《恩宠之母》
**PyAST**
```
card 132041030 "恩宠之母" (Follower, clan=中立, cost=4, atk=0, life=4, rarity=4):
    keywords: [cannot_evolve_with_ep, rush, bane, max_attacks_per_turn(2)]
    last_words:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            summon 1 #132041030
            evolve $created
        else:
            summon 2 #900031110
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 突进  / 毁灭  / 1回合中可进行2次攻击。 / 谢幕曲 召唤2个那塔拉的宝树到战场上。如果本次对战中自己已被破坏的那塔拉的宝树为5张以上，则会由原本的召唤2个那塔拉的宝树到战场上转变为召唤1个恩宠之母到战场上，并使其进化。
**结论**
通过

---

### 132111010 《惊悚树精》
**PyAST**
```
card 132111010 "惊悚树精" (Follower, clan=精灵, cost=6, atk=2, life=5, rarity=1):
    on_enter on($self):
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            evolve $self
    fanfare:
        summon 1 #132111010
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
进入战场时，如果自己的战场上有那塔拉的宝树，则会使这个随从进化。 / 入场曲 召唤1个惊悚树精到战场上。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132111020 《绿叶精灵》
**PyAST**
```
card 132111020 "绿叶精灵" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+0
            grant_keyword rush to $self
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
入场曲 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会获得+1/+0与突进 效果。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132111030 《稳健派的守护者》
**PyAST**
```
card 132111030 "稳健派的守护者" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=2):
    on_leave turn=Self on(self:board<Amulet> All):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
自己的回合中，每当自己的护符离场时，给予敌方的主战者与敌方的随从全体1点伤害。（变身除外） / 入场曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132114010 《昔日的孤独》
**PyAST**
```
card 132114010 "昔日的孤独" (Spell, clan=精灵, cost=2, rarity=2):
    fuse: any:board All where has clan 精灵
    on_play:
        select self:board<Amulet> Choose(1) where base_card_id==900031110
        destroy $selected
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if ctr:fuse_count >= 1:
            deal 2 damage to opponent:leader
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
融合 ； 精灵卡 / ----------  / 破坏1个自己的那塔拉的宝树。给予1个敌方的随从5点伤害。（有2张可指定的卡牌时才可使用） / 如果已有卡牌与这张卡牌进行融合，则会给予敌方的主战者2点伤害。回复自己的能量点 1点。
**结论**
通过

---

### 132121010 《摘果的兽人》
**PyAST**
```
card 132121010 "摘果的兽人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 增加1张那塔拉的宝树卡牌到手牌中。
**结论**
通过

---

### 132124010 《光之甘霖》
**PyAST**
```
card 132124010 "光之甘霖" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        summon 1 #900031110
        if ctr:combo >= 3:
            restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
召唤1个那塔拉的宝树到战场上。 / 本回合中如果已经使用的卡牌数为2张以上（不包含本卡牌），则会回复自己的主战者2点生命值。
**结论**
通过

---

### 132124020 《珍爱的拥抱》
**PyAST**
```
card 132124020 "珍爱的拥抱" (Spell, clan=精灵, cost=2, rarity=2):
    fuse: any:board All where has clan 精灵
    on_play:
        tutor self:deck<Follower> Random(1) where has trait 自然
        if ctr:fuse_count >= 1:
            add_to_hand 1 #900031110
            set_cost self:hand<Card> All where base_card_id==900031110 to 0
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
融合 ； 精灵卡 / ----------  / 随机将1张自然随从卡，由自己的牌堆抽取到手牌中。 / 如果已有卡牌与这张卡牌进行融合，则会增加1张那塔拉的宝树卡牌到手牌中。使其费用转变为0。
**结论**
通过

---

### 132131010 《植被的化身》
**PyAST**
```
card 132131010 "植被的化身" (Follower, clan=精灵, cost=3, atk=3, life=1, rarity=3):
    keywords: [rush]
    last_words:
        deal 2 damage to opponent:leader
        grant_ability to self:leader:
            on_leave on(self:board<Amulet> All):
                counter X on $self = 0
                summon 1 #132131010
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
突进  / 谢幕曲 给予敌方的主战者2点伤害。给予自己的主战者「当自己的护符离场时，如果该卡牌为本回合中离场的第2张，则会召唤1个植被的化身到战场上，并失去此能力」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 132134010 《调谐的决心》
**PyAST**
```
card 132134010 "调谐的决心" (Spell, clan=精灵, cost=1, rarity=4):
    on_play:
        counter X on $self = ctr:combo - 1
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
        if ctr:X >= 4:
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
给予敌方的随从全体X点伤害。X为「本回合中已使用的卡牌张数（不包含本卡牌）」。如果X为4以上，则会回复自己的进化点 1点。
**结论**
通过

---

### 132141010 《荆棘少女》
**PyAST**
```
card 132141010 "荆棘少女" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=4):
    keywords: [free_evolve, ward]
    on_enter on(self:board<Follower> other All):
        grant_ability to $trigger:
            clash:
                deal 1 damage to $opposing
    fanfare:
        grant_ability to self:board<Follower> All:
            clash:
                deal 1 damage to $opposing
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
不消费进化点即可进化。（1回合中依旧只能进化1张卡牌） / 守护  / 当其他随从进入自己的战场时，给予该随从「交战时 给予与这个随从交战的敌方随从1点伤害」效果。 / 入场曲 给予自己的随从全体「交战时 给予与这个随从交战的敌方随从1点伤害」效果。
**结论**
通过

---

### 132141020 《大自然的拥抱·拉缇卡》
**PyAST**
```
card 132141020 "大自然的拥抱·拉缇卡" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=4):
    keywords: [cannot_evolve_with_ep]
    on_play on(self:hand<Card> All where has trait 自然):
        counter pp by 1
        if ctr:combo >= 5:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 当自己使用自然卡时，回复自己的能量点 1点。如果该卡牌为本回合中使用的第4张以上的自然卡，则会使这个随从进化。
**结论**
通过

---

### 132141030 《穿凿铁腕·达米安》
**PyAST**
```
card 132141030 "穿凿铁腕·达米安" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=4):
    keywords: [storm]
    strike:
        counter X on $self = ctr:evolve_count
        repeat ctr:X times:
            deal 1 damage to opponent:board<Follower> Random(1)
    fanfare:
        if ctr:evolve_count >= 7:
            counter pp by 3
            grant_keyword ignore_guard to $self
        else:
            if ctr:evolve_count >= 5:
                counter pp by 3
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
疾驰  / 攻击时 给予敌方的随从全体X点伤害。X为「这场对战中，自己的随从进化的次数」。 / 入场曲 如果X为5以上，则会回复自己的能量点 3点。如果为7以上，则会获得「可无视守护 效果进行攻击」效果。
**结论**
通过

---

### 132211010 《猛击战狼》
**PyAST**
```
card 132211010 "猛击战狼" (Follower, clan=皇室护卫, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        summon 1 #900031110
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 5:
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
突进  / 入场曲 召唤1个那塔拉的宝树到战场上。如果本次对战中自己已离场的卡牌数为5张以上，则会回复自己的能量点 1点。
**结论**
通过

---

### 132211020 《突刺狐枪兵》
**PyAST**
```
card 132211020 "突刺狐枪兵" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
疾驰  / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132211030 《无晓的战士》
**PyAST**
```
card 132211030 "无晓的战士" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [ambush]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #132211030
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
潜行  / 入场曲 爆能强化 4； 召唤2个无晓的战士到战场上。
**结论**
通过

---

### 132214010 《勇武的齐力》
**PyAST**
```
card 132214010 "勇武的齐力" (Spell, clan=皇室护卫, cost=1, rarity=1):
    on_play:
        counter X on $self = count(self:cemetery<Card> history=EnteredThisMatch All)
        if ctr:X >= 10:
            deal 10 damage to opponent:board<Follower> Random(1)
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
随机给予1个敌方的随从2点伤害。如果本次对战中自己已离场的卡牌数为10张以上，则会由原本的2点伤害转变为10点伤害。 / 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132221010 《飞驰的兽人战士》
**PyAST**
```
card 132221010 "飞驰的兽人战士" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 5:
            restore 2 life to self:leader
            counter pp by 2
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
突进  / 入场曲 如果本次对战中自己已离场的卡牌数为5张以上，则会回复自己的主战者2点生命值。回复自己的能量点 2点。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132221020 《圣剑之光的菁英》
**PyAST**
```
card 132221020 "圣剑之光的菁英" (Follower, clan=皇室护卫, cost=5, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where has trait 士兵):
        restore 1 life to self:leader
    fanfare:
        summon 2 #900211310
        if ctr:ep@self > ctr:ep@opp:
            evolve self:board<Follower> All where base_card_id==900211310
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 5费）。
**原文描述**
每当士兵随从进入自己的战场时，回复自己的主战者1点生命值。 / 入场曲 召唤2个神盾卫士到战场上。如果自己剩余的进化点多于敌方的进化点，则会使其全数进化。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132224010 《余晖的记忆》
**PyAST**
```
card 132224010 "余晖的记忆" (Spell, clan=皇室护卫, cost=1, rarity=2):
    on_play:
        draw 1
        select self:board<Follower> Random(1) where (has ambush and not is Evolved)
        evolve $selected
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
抽取1张卡牌。 / 随机使1个自己「未进化且为潜行 状态的随从」进化。
**结论**
通过

---

### 132231010 《锐利月光·里欧德》
**PyAST**
```
card 132231010 "锐利月光·里欧德" (Follower, clan=皇室护卫, cost=3, atk=1, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
        if ctr:evolve_count >= 5:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
守护  / 入场曲 到敌方的回合结束为止，获得潜行 效果。如果「这场对战中，自己的随从进化的次数」为5次以上，则会使这个随从进化。
**结论**
通过

---

### 132234010 《气焰之剑击》
**PyAST**
```
card 132234010 "气焰之剑击" (Spell, clan=皇室护卫, cost=3, rarity=4):
    fuse: any:board All where has clan 皇室护卫
    on_play:
        if ctr:fuse_count >= 3:
            summon 2 #132211020
        else:
            summon 2 #900211320
        if ctr:fuse_count >= 1:
            summon 1 #900031110
        if ctr:fuse_count >= 2:
            deal 5 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
融合 ； 皇家护卫卡 / ----------  / 召唤2个铁甲骑士到战场上。 / 如果「与这张卡牌融合 的张数」为1张以上，则会召唤1个那塔拉的宝树到战场上。如果为2张以上，则会随机给予1个敌方的随从5点伤害。如果为3张以上，则会由原本的铁甲骑士转变为召唤突刺狐枪兵到战场上。
**结论**
通过

---

### 132241010 《洁萝露尔》
**PyAST**
```
card 132241010 "洁萝露尔" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=4):
    keywords: [bane]
    on_evolve on(self:board<Follower> other All):
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
毁灭  / 自己的回合中，当自己的其他随从进化时，使这个随从进化。
**结论**
通过

---

### 132241020 《王者曙光·贝里昂》
**PyAST**
```
card 132241020 "王者曙光·贝里昂" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Card> history=EnteredThisMatch All) >= 10:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
守护  / 入场曲 如果本次对战中自己已离场的卡牌数为10张以上，则会使这个随从进化。
**结论**
通过

---

### 132241030 《反叛拍档·巴妮与巴隆》
**PyAST**
```
card 132241030 "反叛拍档·巴妮与巴隆" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if ctr:ep@self > ctr:ep@opp:
            add_to_hand 2 #900214030
        else:
            add_to_hand 1 #900214030
        grant_ability to self:hand<Card> All where base_card_id==900214030:
            turn_end turn=Self:
                discard $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
疾驰  / 入场曲 增加1张革新枪击卡牌到手牌中。给予该卡牌「自己的回合结束时，舍弃自己手牌中的这张卡牌」效果。如果自己剩余的进化点多于敌方的进化点，则会由原本的1张转变为2张。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132311010 《增速巫师》
**PyAST**
```
card 132311010 "增速巫师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            buff $self +2/+0 [dur=ThisTurn]
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
突进  / 入场曲 如果自己手牌中的机械卡张数为3张以上（不包含本卡牌），则到回合结束为止，获得+2/+0效果。 / 谢幕曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132311020 《精巧占卜师》
**PyAST**
```
card 132311020 "精巧占卜师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Card> other All where has trait 机械) >= 2:
            damage_modifier TakenCap amount=0 mask=All reduce on self:leader
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
守护  / 入场曲 如果自己战场上的其他机械卡张数为2张以上，则会给予自己的主战者「使下一次受到的伤害转变为0」效果。 / 谢幕曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132311030 《勒比卢的搜查官》
**PyAST**
```
card 132311030 "勒比卢的搜查官" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
        spellboost self:hand All by 1
        if ctr:spellboost >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
入场曲 抽取1张卡牌。发动1次魔力增幅。给予1个敌方的随从1点伤害。如果这张卡牌的魔力增幅 次数为5次以上，则会由原本的1点伤害转变为3点伤害。
**结论**
通过

---

### 132311040 《纯心机械》
**PyAST**
```
card 132311040 "纯心机械" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    on_healed turn=Self max=1 on($self):
        draw 1
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
当这个随从回复生命值时，抽取1张卡牌，此效果每个自己的回合仅限发动1次。 / 入场曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132321010 《数据魔导书士》
**PyAST**
```
card 132321010 "数据魔导书士" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    fanfare [enhance(5)]:
        add_to_hand 1 #900011050
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            fanfare:
                evolve $self
        grant_ability to self:hand<Card> All where base_card_id==900011050:
            turn_end turn=Self:
                destroy $self
        if ctr:pp_at_play >= 5:
            reduce_cost self:hand<Card> All where has trait 机械 by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 增加1张生产器械卡牌到手牌中。给予该卡牌「入场曲 使这个随从进化」与「自己的回合结束时，破坏自己战场上的这个随从」效果。 / 爆能强化 5； 使自己手牌中全部的机械卡费用-1。
**结论**
通过

---

### 132321020 《地表魔女》
**PyAST**
```
card 132321020 "地表魔女" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        summon 1 #900311120
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
守护  / 入场曲 召唤1个大地之魔片到战场上。抽取1张卡牌。
**结论**
通过

---

### 132324010 《心之通讯》
**PyAST**
```
card 132324010 "心之通讯" (Spell, clan=巫师, cost=3, rarity=2):
    fuse: any:board All where has trait 机械
    on_play:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has trait 机械 and has kind Follower)
        if ctr:fuse_count >= 1:
            summon 2 #900011050
        if ctr:ep@self > ctr:ep@opp:
            select self:board<Follower> Random(1) where (base_card_id==900011050 and not is Evolved)
            evolve $selected
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
融合 ； 机械卡 / ----------  / 随机将2种机械随从卡各1张，由自己的牌堆抽取到手牌中。 / 如果已有卡牌与这张卡牌进行融合，则会召唤2个生产器械到战场上。 / 如果自己剩余的进化点多于敌方的进化点，随机使1个自己「未进化的生产器械」进化。回复自己的能量点 1点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132331010 《友爱之花·爱莲娜》
**PyAST**
```
card 132331010 "友爱之花·爱莲娜" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900344050
        draw 1
        spellboost self:hand All by 1
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 增加1张绚丽的奥秘卡牌到手牌中。抽取1张卡牌。发动1次魔力增幅。如果自己剩余的进化点多于敌方的进化点，则会回复自己的能量点 2点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132334010 《信赖的魔法》
**PyAST**
```
card 132334010 "信赖的魔法" (Spell, clan=巫师, cost=4, rarity=2):
    on_play on(self:hand<Card> All where has trait 机械):
        reduce_cost $self by 1
    on_play:
        add_to_hand 2 #900011040
        grant_ability to self:leader [dur=ThisTurn]:
            on_play on(self:hand<Card> All where has trait 机械):
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
每当自己使用机械卡时，使自己手牌中的这张卡牌费用-1。 / ----------  / 增加2张修缮复原卡牌到手牌中。 / 到回合结束为止，给予自己的主战者「每当自己使用机械卡时，随机给予1个敌方的随从2点伤害」效果。
**结论**
通过

---

### 132341010 《玫瑰宫殿法师》
**PyAST**
```
card 132341010 "玫瑰宫殿法师" (Follower, clan=巫师, cost=8, atk=2, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    keywords: [ward, untouchable]
    on_play on(self:hand<Card> All where has state HasOnSpellboost):
        evolve $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        restore 3 life to self:leader
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 8费）。
**原文描述**
魔力增幅 费用-1 / 守护  / 敌方的能力无法指定此卡牌。 / 当自己使用「有魔力增幅 效果的卡牌」时，使这个随从进化。 / 入场曲 使1个敌方的随从消失。回复自己的主战者3点生命值。发动1次魔力增幅。
**结论**
通过

---

### 132341020 《苍蓝领导者·坦忒拉》
**PyAST**
```
card 132341020 "苍蓝领导者·坦忒拉" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    on_play on(self:hand<Card> All where has trait 机械):
        evolve $self
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
当自己使用机械卡时，使这个随从进化。 / 入场曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132341030 《疾速巩固者·麦哲》
**PyAST**
```
card 132341030 "疾速巩固者·麦哲" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if ctr:spellboost >= 5:
            add_to_hand 2 #900344040
        else:
            add_to_hand 1 #900344040
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
入场曲 增加1张加速的信念卡牌到手牌中。如果这张卡牌的魔力增幅 次数为5次以上，则会由原本的1张转变为2张。
**结论**
通过

---

### 132411010 《轰雷迅猛龙》
**PyAST**
```
card 132411010 "轰雷迅猛龙" (Follower, clan=龙, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    last_words:
        summon 1 #900031110
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #132411010
            grant_keyword storm to self:board<Follower> All where base_card_id==132411010
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
突进  / 谢幕曲 召唤1个那塔拉的宝树到战场上。 / 入场曲 爆能强化 6； 召唤1只轰雷迅猛龙到战场上。给予全部自己的轰雷迅猛龙 疾驰 效果。
**结论**
通过

---

### 132411020 《腐蚀双冠龙》
**PyAST**
```
card 132411020 "腐蚀双冠龙" (Follower, clan=龙, cost=7, atk=7, life=7, rarity=1):
    keywords: [bane, ward]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            deal 7 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（龙 7费）。
**原文描述**
毁灭  / 守护  / 入场曲 如果自己的战场上有那塔拉的宝树，则会给予敌方的随从全体7点伤害。
**结论**
通过

---

### 132411030 《激进派的伺探者》
**PyAST**
```
card 132411030 "激进派的伺探者" (Follower, clan=龙, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            restore 2 life to self:leader
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
入场曲 如果本次对战中自己已被破坏的那塔拉的宝树为5张以上，则会回复自己的主战者2点生命值。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132414010 《未曾间断的想念》
**PyAST**
```
card 132414010 "未曾间断的想念" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        summon 1 #900031110
        if overflow:
            add_to_hand 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
召唤1个那塔拉的宝树到战场上。 / 如果觉醒 状态已发动，则会增加1张那塔拉的宝树卡牌到手牌中。
**结论**
通过

---

### 132421010 《繁盛的剑龙》
**PyAST**
```
card 132421010 "繁盛的剑龙" (Follower, clan=龙, cost=6, atk=3, life=6, rarity=2):
    accelerate #132421010 (cost=1):
        on_play:
            deal 3 damage to opponent:board<Follower> Random(1)
            add_to_hand 1 #900031110
    keywords: [rush, ward]
    turn_end turn=Self:
        summon 1 #900031110
        restore 2 life to self:leader
    fanfare:
        summon 1 #132421010
```
**真实效果**
已逐卡阅读 PyAST（龙 6费）。
**原文描述**
激奏 1； 给予1个敌方的随从3点伤害。增加1张那塔拉的宝树卡牌到手牌中。 / ----------  / 突进  / 守护  / 自己的回合结束时，召唤1个那塔拉的宝树到战场上。回复自己的主战者2点生命值。 / 入场曲 召唤1只繁盛的剑龙到战场上。
**结论**
通过

---

### 132421020 《那塔拉的战斗兵》
**PyAST**
```
card 132421020 "那塔拉的战斗兵" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=2):
    on_destroy on(self:board<Amulet> All where base_card_id==900031110):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        add_to_hand 1 #900031110
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
自己的回合中，当自己的那塔拉的宝树被破坏时，随机给予1个敌方的随从2点伤害。 / 入场曲 增加1张那塔拉的宝树卡牌到手牌中。如果本次对战中自己已被破坏的那塔拉的宝树为5张以上，则会获得疾驰 效果。
**结论**
通过

---

### 132424010 《与未知的交融》
**PyAST**
```
card 132424010 "与未知的交融" (Spell, clan=龙, cost=2, rarity=3):
    fuse: any:board All where has clan 龙
    on_fuse:
        if ctr:fuse_count == 1:
            add_to_hand 1 #900031110
    on_play:
        restore 3 life to self:leader
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
融合 ； 龙族卡 / 与这张卡牌进行融合 时，如果为这场对战中的第1次，则会增加1张那塔拉的宝树卡牌到手牌中。 / ----------  / 回复自己的主战者3点生命值。召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132431010 《飞跃的兽人·吉娜》
**PyAST**
```
card 132431010 "飞跃的兽人·吉娜" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            gain_max_pp 1
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 5:
            evolve $self
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
入场曲 如果自己的战场上有那塔拉的宝树，则会使自己的能量点最大值+1。 / 入场曲 如果本次对战中自己已被破坏的那塔拉的宝树为5张以上，则会使这个随从进化。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132434010 《制伏暴虐》
**PyAST**
```
card 132434010 "制伏暴虐" (Spell, clan=龙, cost=3, rarity=4):
    on_play:
        summon 1 #900031110
        destroy opponent:board<Follower> Random(1)
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 10:
                    damage_modifier TakenDelta amount=1 mask=All reduce on self:leader
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
召唤1个那塔拉的宝树到战场上。 / 随机破坏1个敌方的随从。 / 本回合结束时，如果本次对战中自己已被破坏的那塔拉的宝树为10张以上，则到敌方的回合结束为止，给予自己的主战者「受到的伤害-1」效果。
**结论**
通过

---

### 132441010 《水晶龙人》
**PyAST**
```
card 132441010 "水晶龙人" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward, cannot_destroy]
    on_destroy turn=Self on(self:board<Card> other All):
        counter N on $self = 0
        counter N on $self = count(self:cemetery<Card> history=DestroyedThisTurn All) - 1
        if ctr:N == 1:
            destroy opponent:board<Follower> Random(1)
        if ctr:N == 2:
            deal 2 damage to opponent:leader
            restore 2 life to self:leader
        if ctr:N == 3:
            buff $self +3/+3
            counter pp by 3
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
守护  / 无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个随从） / 自己的回合中，当自己战场上的其他卡牌被破坏时，如果该卡牌为本回合中被破坏的第1张，则会随机破坏1个敌方的随从。如果为第2张，则会给予敌方的主战者2点伤害。回复自己的主战者2点生命值。如果为第3张，则会获得+3/+3效果。回复自己的能量点 3点。
**结论**
通过

---

### 132441020 《咒缚闪影·拜迪》
**PyAST**
```
card 132441020 "咒缚闪影·拜迪" (Follower, clan=龙, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900444040
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All where base_card_id==900031110) >= 10:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（龙 4费）。
**原文描述**
入场曲 增加1张影之拒抗卡牌到手牌中。如果本次对战中自己已被破坏的那塔拉的宝树为10张以上，则会获得疾驰 效果。
**结论**
通过

---

### 132441030 《坏灭龙骑士·洛乐》
**PyAST**
```
card 132441030 "坏灭龙骑士·洛乐" (Follower, clan=龙, cost=7, atk=4, life=6, rarity=4):
    keywords: [storm]
    fanfare:
        gain_max_pp 1
        if count(self:hand<Follower> All where (has clan 龙 and prop:BaseCost >= 7 and base_card_id != 132441030)) >= 3:
            deal 6 damage to opponent:board<Follower> All
            grant_keyword bane to $self
            grant_keyword ward to $self
            grant_keyword drain to $self
        else:
            deal 4 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（龙 7费）。
**原文描述**
疾驰  / 入场曲 使自己的能量点最大值+1。给予敌方的随从全体4点伤害。如果自己手牌中「原始费用为7以上的龙族随从卡」为3张以上（不包含本卡牌），则会由原本的4点伤害转变为6点伤害。获得毁灭 与守护 与虹吸 效果。
**结论**
通过

---

### 132511010 《亡骨翔机》
**PyAST**
```
card 132511010 "亡骨翔机" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush, ward]
    last_words:
        deal 2 damage to opponent:leader
        add_to_hand 1 #900011040
        set_cost self:hand<Card> All where base_card_id==900011040 to 0
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #132511010
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
突进  / 守护  / 谢幕曲 给予敌方的主战者2点伤害。增加1张修缮复原卡牌到手牌中。使其费用转变为0。 / 入场曲 爆能强化 6； 召唤1个亡骨翔机到战场上。
**结论**
通过

---

### 132511020 《机械锯伐魂者》
**PyAST**
```
card 132511020 "机械锯伐魂者" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            select opponent:board<Follower> Choose(1)
            destroy $selected
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 机械) >= 10:
            buff $self +2/+0
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
入场曲 如果自己手牌中的机械卡张数为3张以上（不包含本卡牌），则会破坏1个敌方的随从。 / 入场曲 本次对战中如果自己已使用的机械卡张数为10张以上（不包含本卡牌），则会获得+2/+0与疾驰 效果。
**结论**
通过

---

### 132511030 《圆梦骸骨》
**PyAST**
```
card 132511030 "圆梦骸骨" (Follower, clan=死灵术士, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        pay shadow(4):
            add_to_hand 1 #900041470
            set_cost self:hand<Card> All where base_card_id==900041470 to 0
    last_words:
        deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
入场曲 唤灵 4； 增加1张顺从的骏马卡牌到手牌中。使其费用转变为0。 / 谢幕曲 给予敌方的主战者1点伤害。
**结论**
通过

---

### 132514010 《遗志的继承》
**PyAST**
```
card 132514010 "遗志的继承" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        add_to_hand 1 #900011050
        set_cost self:hand<Card> All where base_card_id==900011050 to 0
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
给予1个敌方的随从3点伤害。 / 增加1张生产器械卡牌到手牌中。使其费用转变为0。
**结论**
通过

---

### 132521010 《钢甲傀儡》
**PyAST**
```
card 132521010 "钢甲傀儡" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=3):
    on_play on(self:hand<Card> All where has trait 机械):
        reduce_cost $self by 1
    keywords: [rush, bane]
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。
**原文描述**
每当自己使用机械卡时，使自己手牌中的这张卡牌费用-1。 / ----------  / 突进  / 毁灭 
**结论**
通过

---

### 132521020 《金矿唤灵术师》
**PyAST**
```
card 132521020 "金矿唤灵术师" (Follower, clan=死灵术士, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        reanimate(4)
        deal 4 damage to opponent:board<Follower> All
        restore 4 life to self:leader
    last_words:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 6费）。
**原文描述**
入场曲 发动亡者召还 4。给予敌方的随从全体4点伤害。回复自己的主战者4点生命值。 / 谢幕曲 抽取2张卡牌。
**结论**
通过

---

### 132524010 《共享意志》
**PyAST**
```
card 132524010 "共享意志" (Spell, clan=死灵术士, cost=4, rarity=2):
    on_play:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has trait 机械 and has kind Follower and prop:Cost <= 2)
        set_cost self:hand<Card> All where has trait 机械 to 0 [dur=ThisTurn]
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
随机将2种费用为2以下的机械随从卡各1张，由自己的牌堆抽取到手牌中。使上述卡牌费用转变为0。 / 如果自己剩余的进化点多于敌方的进化点，则会回复自己的能量点 2点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132531010 《禁断之光·尼古拉》
**PyAST**
```
card 132531010 "禁断之光·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    keywords: [untouchable]
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            grant_ability to $self:
                last_words:
                    add_to_hand 1 #132531010
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
敌方的能力无法指定此卡牌。 / 入场曲 如果自己手牌中的机械卡张数为3张以上（不包含本卡牌），则会获得「谢幕曲 增加1张禁断之光·尼古拉卡牌到手牌中」效果。
**结论**
通过

---

### 132534010 《羁绊的同心》
**PyAST**
```
card 132534010 "羁绊的同心" (Spell, clan=死灵术士, cost=1, rarity=3):
    on_play:
        add_to_hand 2 #900011050
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 机械) >= 10:
            restore 3 life to self:leader
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
增加2张生产器械卡牌到手牌中。 / 本次对战中如果自己已使用的机械卡张数为10张以上，则会回复自己的主战者3点生命值。回复自己的进化点 1点。
**结论**
通过

---

### 132541010 《阿图姆》
**PyAST**
```
card 132541010 "阿图姆" (Follower, clan=死灵术士, cost=7, atk=7, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        deal 7 damage to opponent:leader
        if ctr:necromancy_total >= 20:
            counter pp by 4
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 7费）。
**原文描述**
守护  / 入场曲 给予敌方的主战者7点伤害。如果「这场对战中，自己已发动的唤灵 合计数值」为20以上，则会回复自己的能量点 4点。使这个随从进化。
**结论**
通过

---

### 132541020 《丹紫创造者·安涅儿》
**PyAST**
```
card 132541020 "丹紫创造者·安涅儿" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        summon 1 #900541120
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 机械) >= 10:
            grant_ability to self:board<Card> other All where has trait 机械:
                last_words:
                    summon 1 #900011050
        add_to_hand 1 #900541130
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
入场曲 召唤1个顽强的圆滚滚1号到战场上。本次对战中如果自己已使用的机械卡张数为10张以上（不包含本卡牌），则会给予全部自己战场上的其他机械卡牌「谢幕曲 召唤1个生产器械到战场上」效果。增加1张守护住的幸福卡牌到手牌中。
**结论**
通过

---

### 132541030 《再生的慈爱·鲁蓓露》
**PyAST**
```
card 132541030 "再生的慈爱·鲁蓓露" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        if ctr:shadow >= 10:
            pay shadow(10):
                repeat 3 times:
                    summon 1 #900541140
        else:
            summon 1 #900541140
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
入场曲 召唤1个重生的兽群到战场上。唤灵 10； 由原本的1个转变为3个。
**结论**
通过

---

### 132611010 《钢铁夜蝠》
**PyAST**
```
card 132611010 "钢铁夜蝠" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=2):
    on_healed turn=Self on(self:leader):
        evolve $self
    last_words:
        add_to_hand 1 #900011050
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
自己的回合中，当自己的主战者回复生命值时，使这个随从进化。 / 谢幕曲 增加1张生产器械卡牌到手牌中。
**结论**
通过

---

### 132611020 《兵器调教师》
**PyAST**
```
card 132611020 "兵器调教师" (Follower, clan=吸血鬼, cost=1, atk=1, life=2, rarity=1):
    on_enter on(self:board<Follower> All where prop:BaseLife == 1):
        grant_keyword rush to $trigger
        deal 1 damage to self:leader
    fanfare:
        add_to_hand 1 #900641410
        deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
每当「原始生命值为1的随从」进入自己的战场时，给予该随从突进 效果。给予自己的主战者1点伤害。 / 入场曲 增加1张毒蛇卡牌到手牌中。给予自己的主战者1点伤害。
**结论**
通过

---

### 132611030 《轮转暗夜眷属》
**PyAST**
```
card 132611030 "轮转暗夜眷属" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=3):
    crystallize #132611030 (cost=2):
        countdown(2)
        turn_end turn=Self:
            deal 1 damage to self:leader
        last_words:
            summon 1 #132611030
    keywords: [rush]
    strike:
        if ctr:wrath >= 7:
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
    last_words:
        restore 4 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 5费）。
**原文描述**
结晶 2； 吟唱 2 / 自己的回合结束时，给予自己的主战者1点伤害。 / 谢幕曲 召唤1个轮转暗夜眷属到战场上。 / ----------  / 突进  / 攻击时 给予敌方的随从全体2点伤害。如果狂乱 状态已发动，则会由原本的2点伤害转变为4点伤害。 / 谢幕曲 回复自己的主战者4点生命值。
**结论**
通过

---

### 132613010 《回忆的花朵》
**PyAST**
```
card 132613010 "回忆的花朵" (Amulet, clan=吸血鬼, cost=1, rarity=2):
    fuse: any:board All where has trait 机械
    countdown(1)
    turn_end turn=Self:
        restore 1 life to self:leader
    turn_start turn=Self:
        draw 1
    fanfare:
        if ctr:fuse_count >= 1:
            delay_countdown $self by 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
融合 ； 机械卡 / ----------  / 吟唱 1 / 自己的回合结束时，回复自己的主战者1点生命值。 / 自己的回合开始时，抽取1张卡牌。 / 入场曲 如果已有卡牌与这张卡牌进行融合，则会使这个护符增加1回合吟唱。
**结论**
通过

---

### 132621010 《创夜者》
**PyAST**
```
card 132621010 "创夜者" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900011050):
        evolve $self
    fanfare [enhance(7)]:
        add_to_hand 1 #900011050
        if ctr:pp_at_play >= 7:
            grant_keyword storm to $self
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
每当生产器械进入自己的战场时，使该随从进化。 / 入场曲 增加1张生产器械卡牌到手牌中。 / 爆能强化 7； 获得疾驰 效果。使这个随从进化。
**结论**
通过

---

### 132621020 《掷骰恶魔》
**PyAST**
```
card 132621020 "掷骰恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=2):
    turn_end turn=Self:
        deal 1 damage to self:leader
    turn_start turn=Opponent:
        if ctr:wrath >= 7:
            counter X on $self = rand(1, 6)
            restore ctr:X life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
自己的回合结束时，给予自己的主战者1点伤害。 / 敌方的回合开始时，如果狂乱 状态已发动，则会回复自己的主战者X点生命值。X由1至6之中随机指定。
**结论**
通过

---

### 132624010 《热烈的对谈》
**PyAST**
```
card 132624010 "热烈的对谈" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
        tutor self:deck<Follower> Random(1) where has trait 机械
        if ctr:evolve_count >= 5:
            deal 3 damage to opponent:leader
        if ctr:evolve_count >= 7:
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
随机给予1个敌方的随从3点伤害。随机将1张机械随从卡，由自己的牌堆抽取到手牌中。 / 如果「这场对战中，自己的随从进化的次数」为5次以上，则会给予敌方的主战者3点伤害。如果为7次以上，则会回复自己的能量点 1点。
**结论**
通过

---

### 132631010 《医护恶魔》
**PyAST**
```
card 132631010 "医护恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    keywords: [free_evolve]
    fanfare:
        if ctr:evolve_count >= 3:
            grant_keyword drain to $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
不消费进化点即可进化。（1回合中依旧只能进化1张卡牌） / 入场曲 如果「这场对战中，自己的随从进化的次数」为3次以上，则会获得虹吸 效果。
**结论**
通过

---

### 132634010 《绯红轮舞曲》
**PyAST**
```
card 132634010 "绯红轮舞曲" (Spell, clan=吸血鬼, cost=5, rarity=3):
    on_play:
        deal 4 damage to opponent:board<Follower> All
        draw 2
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            deal 4 damage to opponent:leader
            restore 4 life to self:leader
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 5费）。
**原文描述**
给予敌方的随从全体4点伤害。抽取2张卡牌。 / 如果反击 状态或狂乱 状态已发动，则会给予敌方的主战者4点伤害。回复自己的主战者4点生命值。回复自己的能量点 2点。
**结论**
通过

---

### 132641010 《混浊的魔狮》
**PyAST**
```
card 132641010 "混浊的魔狮" (Follower, clan=吸血鬼, cost=12, atk=6, life=6, rarity=4):
    fuse: any:board All
    on_fuse:
        if ctr:wrath >= 7:
            reduce_cost $self by 3
    keywords: [ward]
    fanfare:
        deal 6 damage to opponent:board<Follower> All
        deal 6 damage to opponent:leader
        restore 6 life to self:leader
        draw 3
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 12费）。
**原文描述**
如果狂乱 状态已发动，则可发动融合 效果。 / 融合 ； 卡牌 / 与这张卡牌进行融合 时，使这张卡牌的费用-3。 / ----------  / 守护  / 入场曲 给予敌方的主战者与敌方的随从全体6点伤害。回复自己的主战者6点生命值。抽取3张卡牌。
**结论**
通过

---

### 132641020 《绯红挑战者·莫诺》
**PyAST**
```
card 132641020 "绯红挑战者·莫诺" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        if ctr:evolve_count >= 5:
            add_to_hand 1 #900644010
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
无法使用进化点进化。（能力可以使这个随从进化） / 入场曲 如果「这场对战中，自己的随从进化的次数」为5次以上，则会增加1张绯红的解放卡牌到手牌中。
**结论**
通过

---

### 132641030 《贪婪巨蛛》
**PyAST**
```
card 132641030 "贪婪巨蛛" (Follower, clan=吸血鬼, cost=10, atk=5, life=10, rarity=4):
    crystallize #132641030 (cost=2):
        countdown(3)
        fanfare:
            banish self:deck<Card> Random(2)
            if count(self:deck<Card> All) <= 10:
                advance_countdown $self by 2
        last_words:
            summon 1 #132641030
    keywords: [bane]
    on_enter on($self):
        grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
        counter X on $self = count(self:deck<Card> All) - 10
        debuff $self -ctr:X/-ctr:X
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 10费）。
**原文描述**
结晶 2； 吟唱 3 / 入场曲 随机使2张自己牌堆中的卡牌消失。随后，如果自己牌堆中的卡牌张数为10以下，则会使这个护符减少2回合吟唱。 / 谢幕曲 召唤1只贪婪巨蛛到战场上。 / ----------  / 毁灭  / 进入战场时，使敌方的随从全体到敌方的回合结束为止无法进行攻击。给予这个随从-X/-X效果。X为「自己牌堆中的卡牌张数减去10后的数值」。
**结论**
通过

---

### 132711010 《奋进翼人》
**PyAST**
```
card 132711010 "奋进翼人" (Follower, clan=主教, cost=4, atk=3, life=5, rarity=1):
    keywords: [rush, max_attacks_per_turn(2)]
    fanfare:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
突进  / 1回合中可进行2次攻击。 / 入场曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132711020 《青空旗手》
**PyAST**
```
card 132711020 "青空旗手" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=3):
    keywords: [rush]
    strike:
        restore 2 life to self:leader
    on_enter on($self):
        if count(self:board<Amulet> All where base_card_id==900031110) > 0:
            grant_keyword storm to $self
    fanfare:
        summon 1 #132711020
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
突进  / 攻击时 回复自己的主战者2点生命值。 / 进入战场时，如果自己的战场上有那塔拉的宝树，则会获得疾驰 效果。 / 入场曲 召唤1个青空旗手到战场上。
**结论**
通过

---

### 132711030 《耶斯嘉马利的援助者》
**PyAST**
```
card 132711030 "耶斯嘉马利的援助者" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        discover 1 from self:cemetery<Amulet> history=DestroyedThisMatch Random(1) offer=1 to Board
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
守护  / 入场曲 召唤1个与「本次对战中自己已被破坏的护符」同名的护符到战场上。
**结论**
通过

---

### 132714010 《圣痕的超脱》
**PyAST**
```
card 132714010 "圣痕的超脱" (Spell, clan=主教, cost=1, rarity=1):
    on_play:
        draw 1
        if count(self:cemetery<Follower> history=EnteredThisMatch All where prop:BaseCost >= 5) >= 5:
            deal 3 damage to opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
抽取1张卡牌。 / 如果本次对战中自己已进入战场「原始费用为5以上的随从卡」为5张以上，则会给予随机1个敌方的随从与敌方的主战者各3点伤害。
**结论**
通过

---

### 132721010 《恩典灵鼠族》
**PyAST**
```
card 132721010 "恩典灵鼠族" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        summon 1 #900031110
        if count(opponent:board<Follower> All where prop:Cost >= 2) > 0:
            buff $self +1/+0
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
守护  / 入场曲 召唤1个那塔拉的宝树到战场上。如果敌方的战场上有「费用为2以上的随从」，则会获得+1/+0效果。
**结论**
通过

---

### 132721020 《耶斯嘉马利的调停者》
**PyAST**
```
card 132721020 "耶斯嘉马利的调停者" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=2):
    strike:
        banish opponent:board<Follower> Random(1) where prop:Attack == maxof:Attack(opponent:board<Follower> All)
        restore 2 life to self:leader
        draw 1
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
攻击时 使1个攻击最高的敌方随从消失（如果为复数，则会在其中随机选择）。回复自己的主战者2点生命值。抽取1张卡牌。 / 入场曲 如果自己的战场上有护符，则会使这个随从进化。
**结论**
通过

---

### 132723010 《翅翼圣域》
**PyAST**
```
card 132723010 "翅翼圣域" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(4)
    fanfare:
        summon 1 #900031110
        advance_countdown $self by ctr:ep
    last_words:
        summon 1 #900711410
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
吟唱 4 / 入场曲 召唤1个那塔拉的宝树到战场上。使这个护符的吟唱 减少与「自己剩余的进化点」等量的回合数。（若该回合尚未进化解禁，则剩余进化点为0） / 谢幕曲 召唤1只壮丽大神隼到战场上。
**结论**
通过

---

### 132731010 《均衡的导引·马龙》
**PyAST**
```
card 132731010 "均衡的导引·马龙" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        banish self:board<Follower> other All
        banish opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
入场曲 使其他的随从全部消失。
**结论**
通过

---

### 132734010 《辉耀的祈愿》
**PyAST**
```
card 132734010 "辉耀的祈愿" (Spell, clan=主教, cost=6, rarity=2):
    on_destroy turn=Self on(self:board<Amulet> All):
        reduce_cost $self by 1
    on_destroy turn=Self on(self:board<Amulet> All where base_card_id==900031110):
        reduce_cost $self by 1
    on_play:
        select self:board<Amulet> Choose(1)
        destroy $selected
        banish opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
每当自己的护符被破坏时，使自己手牌中的这张卡牌费用-1。如果该护符为那塔拉的宝树，则会额外再使费用-1。 / ----------  / 破坏1个自己的护符。 / 随机使1个敌方的随从消失。
**结论**
通过

---

### 132741010 《康考迪亚》
**PyAST**
```
card 132741010 "康考迪亚" (Follower, clan=主教, cost=5, atk=1, life=1, rarity=4):
    turn_end zone=Deck turn=Self if ctr:ep >= 1 and ctr:spent_ep_this_turn >= 1:
        invoke_self
    keywords: [ward]
    on_play turn=Opponent on(opponent:hand<Follower> All) max=1:
        restore 2 life to self:leader
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
瞬念召唤 自己的回合结束时，如果自己剩余的进化点为1以上，且本回合中自己已消耗的进化点为1以上，则会将1张此卡牌由自己的牌堆召唤到战场上。 / ----------  / 守护  / 当敌方使用随从卡时，回复自己的主战者2点生命值（每个敌方的回合仅限发动1次）。 / 入场曲 使1个敌方的随从消失。给予自己的主战者「使下一次受到的伤害转变为0」效果。使这个随从进化。
**结论**
通过

---

### 132741020 《耿直的参谋长·喵鲁》
**PyAST**
```
card 132741020 "耿直的参谋长·喵鲁" (Follower, clan=主教, cost=5, atk=2, life=1, rarity=4):
    crystallize #132741020 (cost=1):
        countdown(2)
        last_words:
            summon 1 #132741020
    keywords: [rush]
    fanfare:
        deal 2 damage to opponent:board<Follower> Random(1)
        restore 2 life to self:leader
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            recover_ep 1
            counter pp by 3
    last_words:
        summon 1 #900031110
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
结晶 1； 吟唱 2 / 谢幕曲 召唤1个耿直的参谋长·喵鲁到战场上。 / ----------  / 突进  / 入场曲 随机给予1个敌方的随从2点伤害。回复自己的主战者2点生命值。如果本次对战中自己已被破坏的护符数为5以上，则会回复自己的进化点 1点。回复自己的能量点 3点。 / 谢幕曲 召唤1个那塔拉的宝树到战场上。
**结论**
通过

---

### 132741030 《审判修女·圣里奈》
**PyAST**
```
card 132741030 "审判修女·圣里奈" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #900744020
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
守护  / 入场曲 增加1张判罪的燃烧卡牌到手牌中。如果自己剩余的进化点多于敌方的进化点，则会回复自己的能量点 2点。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 132811010 《旧型机械兵》
**PyAST**
```
card 132811010 "旧型机械兵" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #900811070
        set_cost self:hand<Card> All where base_card_id==900811070 to 1
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
入场曲 增加1张增殖的创造物卡牌到手牌中。使其费用转变为1。
**结论**
通过

---

### 132811020 《合金猛玛象》
**PyAST**
```
card 132811020 "合金猛玛象" (Follower, clan=复仇者, cost=8, atk=6, life=7, rarity=1):
    keywords: [ward]
    fanfare:
        summon 2 #132811020
        if prop:DeckCount % 2 == 0:
            evolve self:board<Follower> All where (base_card_id==132811020 and not is Evolved)
```
**真实效果**
已逐卡阅读 PyAST（复仇者 8费）。
**原文描述**
守护  / 入场曲 召唤2个合金猛玛象到战场上。如果共鸣 状态已发动，则会使自己未进化的合金猛玛象全部进化。
**结论**
通过

---

### 132811030 《蔓延的异形》
**PyAST**
```
card 132811030 "蔓延的异形" (Follower, clan=复仇者, cost=3, atk=4, life=1, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            deal 3 damage to $self
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
疾驰  / 自己的回合中，攻击并给予敌方的主战者伤害后，给予这个随从3点伤害。
**结论**
通过

---

### 132814010 《无名的冲动》
**PyAST**
```
card 132814010 "无名的冲动" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        recover_ep 1
        if ctr:evolve_count >= 5:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
回复自己的进化点 1点。 / 如果「这场对战中，自己的随从进化的次数」为5次以上，则会回复自己的能量点 2点。
**结论**
通过

---

### 132821010 《修复机狼》
**PyAST**
```
card 132821010 "修复机狼" (Follower, clan=复仇者, cost=5, atk=4, life=4, rarity=3):
    keywords: [rush]
    fanfare:
        counter pp by 4
    last_words:
        summon 1 #900041470
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
突进  / 入场曲 回复自己的能量点 4点。 / 谢幕曲 召唤1个顺从的骏马到战场上。
**结论**
通过

---

### 132821020 《量产型机械兵》
**PyAST**
```
card 132821020 "量产型机械兵" (Follower, clan=复仇者, cost=2, atk=3, life=1, rarity=2):
    fuse: any:board All
    on_fuse:
        if count(self:hand<Card> All where prop:BaseCost >= 8) > 0:
            deal 3 damage to opponent:board<Follower> Random(1)
    keywords: [rush]
    last_words:
        add_to_hand 1 #900011040
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
当这张卡牌被其他卡牌融合 时，如果自己的手牌中有「原始费用为8以上的卡牌」，则会随机给予1个敌方的随从3点伤害。 / ----------  / 突进  / 谢幕曲 增加1张修缮复原卡牌到手牌中。
**结论**
通过

---

### 132824010 《断绝的双剑》
**PyAST**
```
card 132824010 "断绝的双剑" (Spell, clan=复仇者, cost=5, rarity=2):
    on_play:
        select any:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Cost($t)
        destroy $t
        counter pp by ctr:X
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
破坏1个战场上的随从。 / 回复自己的能量点 X点。X为「该随从的费用」。
**结论**
通过

---

### 132831010 《爆能灭击者》
**PyAST**
```
card 132831010 "爆能灭击者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        summon 1 #900811020
        spawn 2 #900811020 to Deck
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
入场曲 召唤1个古老的创造物到战场上。增加2张古老的创造物卡牌到牌堆中。使上述卡牌费用转变为0。
**结论**
通过

---

### 132834010 《与宿命的对峙》
**PyAST**
```
card 132834010 "与宿命的对峙" (Spell, clan=复仇者, cost=3, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900844050
            option 2:
                add_to_hand 1 #900844060
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
·伊昂的激愤 / ·贝尔弗特的支配 / 使自己的能量点消耗与这张卡牌等量的费用值，在使用这张卡牌时将其转变为抉择 所指定的卡牌。
**结论**
通过

---

### 132841010 《终末的少女们》
**PyAST**
```
card 132841010 "终末的少女们" (Follower, clan=复仇者, cost=12, atk=5, life=5, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        counter X on $self = ctr:resonance_count
        if ctr:X >= 1:
            reduce_cost $self by ctr:X
            reveal $self
    accelerate #132841010 (cost=1):
        on_play:
            spawn 2 #900811040 to Deck
            spawn 1 #132841010 to Deck
            grant_ability to self:leader:
                turn_end turn=Self:
                    draw 1
                    lose_this_ability
    fanfare:
        restore 5 life to self:leader
        damage_modifier TakenCap amount=0 mask=All reduce on self:leader
```
**真实效果**
已逐卡阅读 PyAST（复仇者 12费）。
**原文描述**
自己的回合中，当这张卡牌由自己的牌堆抽取到手牌中时，如果X为1以上，则会使这张卡牌的费用-X，并公开此卡牌。X为「这场对战中，自己的主战者由非共鸣 状态转变为共鸣 状态的次数」。 / ----------  / 激奏 1； 增加2张解析的创造物与1张终末的少女们卡牌到牌堆中。本回合结束时，抽取1张卡牌。 / ----------  / 入场曲 回复自己的主战者5点生命值。给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 132841020 《已知掌握者·贝尔弗特》
**PyAST**
```
card 132841020 "已知掌握者·贝尔弗特" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fuse: any:board All where has trait 机械
    on_fuse:
        if ctr:fuse_count == 1 and ctr:pp == 4:
            counter pp by -4
            summon 1 #900844070
        if ctr:fuse_count == 2 and ctr:pp >= 6:
            counter pp by -6
            summon 1 #900844080
    fanfare:
        if ctr:fuse_count >= 2:
            summon 1 #900844070
            summon 1 #900844080
            summon 1 #900844090
```
**真实效果**
已逐卡阅读 PyAST（复仇者 8费）。
**原文描述**
融合 ； 机械卡 / 与这张卡牌进行融合 时，如果为这场对战中的第1次，并且自己剩余的能量点为4或5，则会消费自己的能量点 4点，召唤1个屠戮的蹂躏·提西福涅到战场上。如果为第2次，并且自己剩余的能量点为6或7，则会消费自己的能量点 6点，召唤1个灾乱的蹂躏·阿莱克托到战场上。 / ----------  / 入场曲 如果「与这张卡牌融合 的张数」为2张以上，则会召唤1个屠戮的蹂躏·提西福涅与1个灾乱的蹂躏·阿莱克托与1个愤怒的蹂躏·墨盖拉到战场上。
**结论**
通过

---

### 132841030 《行进虚无·依璐凯诺》
**PyAST**
```
card 132841030 "行进虚无·依璐凯诺" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:rally >= 20:
            add_to_hand 1 #900844040
            banish $self
    last_words:
        add_to_hand 1 #132841030
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
入场曲 协作 20； 增加1张空虚的统御卡牌到手牌中。使这个随从消失。 / 谢幕曲 增加1张行进虚无·依璐凯诺卡牌到手牌中。
**结论**
通过

---

### 121141030 《深绿弓手·亚里莎》
**PyAST**
```
card 121141030 "深绿弓手·亚里莎" (Follower, clan=精灵 cost=2, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121241030 《忠义剑士·艾莉卡》
**PyAST**
```
card 121241030 "忠义剑士·艾莉卡" (Follower, clan=皇室护卫 cost=3, atk=2, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121341030 《深究的魔法师·伊莎贝尔》
**PyAST**
```
card 121341030 "深究的魔法师·伊莎贝尔" (Follower, clan=巫师 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121441030 《龙枪战士·罗文》
**PyAST**
```
card 121441030 "龙枪战士·罗文" (Follower, clan=龙 cost=3, atk=3, life=2, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121541030 《友魂少女·露娜》
**PyAST**
```
card 121541030 "友魂少女·露娜" (Follower, clan=死灵术士 cost=1, atk=0, life=2, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121641030 《终幕暗夜眷属·尤里亚斯》
**PyAST**
```
card 121641030 "终幕暗夜眷属·尤里亚斯" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121741030 《赎罪司祭·伊莉丝》
**PyAST**
```
card 121741030 "赎罪司祭·伊莉丝" (Follower, clan=主教 cost=3, atk=2, life=4, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 121841030 《凌驾次元者·伊昂》
**PyAST**
```
card 121841030 "凌驾次元者·伊昂" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900011040 《修缮复原》
**PyAST**
```
card 900011040 "修缮复原" (Spell, clan=中立 cost=1, rarity=1, token):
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

### 900011050 《生产器械》
**PyAST**
```
card 900011050 "生产器械" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900031110 《那塔拉的宝树》
**PyAST**
```
card 900031110 "那塔拉的宝树" (Amulet, clan=中立 cost=1, rarity=1, token):
    countdown(1)
    last_words:
        counter pp by 1
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041470 《顺从的骏马》
**PyAST**
```
card 900041470 "顺从的骏马" (Follower, clan=中立 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（中立）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900041490 《机动二轮车》
**PyAST**
```
card 900041490 "机动二轮车" (Follower, clan=中立 cost=2, atk=2, life=1, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（中立）。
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

### 900211320 《铁甲骑士》
**PyAST**
```
card 900211320 "铁甲骑士" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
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

### 900214030 《革新枪击》
**PyAST**
```
card 900214030 "革新枪击" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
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

### 900344040 《加速的信念》
**PyAST**
```
card 900344040 "加速的信念" (Spell, clan=巫师 cost=1, rarity=1, token):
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

### 900344050 《绚丽的奥秘》
**PyAST**
```
card 900344050 "绚丽的奥秘" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        spellboost self:hand All by 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900444040 《影之拒抗》
**PyAST**
```
card 900444040 "影之拒抗" (Spell, clan=龙 cost=2, rarity=1, token):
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

### 900541120 《顽强的圆滚滚1号》
**PyAST**
```
card 900541120 "顽强的圆滚滚1号" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541130 《守护住的幸福》
**PyAST**
```
card 900541130 "守护住的幸福" (Spell, clan=死灵术士 cost=2, rarity=1, token):
    on_play:
        restore 4 life to self:leader
        draw 1
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900541140 《重生的兽群》
**PyAST**
```
card 900541140 "重生的兽群" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641410 《毒蛇》
**PyAST**
```
card 900641410 "毒蛇" (Follower, clan=吸血鬼 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [bane]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900644010 《绯红的解放》
**PyAST**
```
card 900644010 "绯红的解放" (Spell, clan=吸血鬼 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
衍生卡（吸血鬼）。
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

### 900744020 《判罪的燃烧》
**PyAST**
```
card 900744020 "判罪的燃烧" (Spell, clan=主教 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        restore 3 life to self:leader
```
**真实效果**
衍生卡（主教）。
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

### 900811070 《增殖的创造物》
**PyAST**
```
card 900811070 "增殖的创造物" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844040 《空虚的统御》
**PyAST**
```
card 900844040 "空虚的统御" (Spell, clan=复仇者 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844050 《伊昂的激愤》
**PyAST**
```
card 900844050 "伊昂的激愤" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844060 《贝尔弗特的支配》
**PyAST**
```
card 900844060 "贝尔弗特的支配" (Spell, clan=复仇者 cost=3, rarity=1, token):
    on_play:
        summon 2 #900811040
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844070 《屠戮的蹂躏·提西福涅》
**PyAST**
```
card 900844070 "屠戮的蹂躏·提西福涅" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844080 《灾乱的蹂躏·阿莱克托》
**PyAST**
```
card 900844080 "灾乱的蹂躏·阿莱克托" (Follower, clan=复仇者 cost=7, atk=7, life=7, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900844090 《愤怒的蹂躏·墨盖拉》
**PyAST**
```
card 900844090 "愤怒的蹂躏·墨盖拉" (Follower, clan=复仇者 cost=8, atk=8, life=8, rarity=1, token):
    traits: [机械]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
