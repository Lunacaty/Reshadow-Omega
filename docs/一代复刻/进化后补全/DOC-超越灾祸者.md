# DOC 超越灾祸者 · 进化后效果补全与审阅

> 进度：87 / 87（通过 84 / 错误 3 / 悬置 0）

---

### 122131010 《花叶之狐》
**PyAST**
```
card 122131010 "花叶之狐" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    aura turn=Self:
        duplicate_hand_additions #900111010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留己方回合中将妖精加入手牌的张数翻倍的光环效果。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 122131020 《疾风妖精》
**PyAST**
```
card 122131020 "疾风妖精" (Follower, clan=精灵, cost=1, atk=0, life=1, rarity=3):
    fanfare:
        add_to_hand 1 #900111010
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where base_card_id==900111010) damage to $selected
```
**真实效果**
进化后身材为 2/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 2/3：(无效果)
**结论**
通过

---

### 122431010 《辉饰幼龙》
**PyAST**
```
card 122431010 "辉饰幼龙" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if overflow:
            spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch Random(1) where prop:BaseCost >= 7 to Hand -> $c
            grant_keyword rush to $c
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 122731010 《祸殃之女》
**PyAST**
```
card 122731010 "祸殃之女" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=3):
    on_destroy turn=Self max=1 on(self:board<Amulet> All):
        tutor self:deck<Card> Random(1) where (has crystallize or (has kind Amulet and has state HasCountdown))
    fanfare:
        select self:board<Amulet> Choose(1)
        advance_countdown $selected by 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留己方回合中每当己方护符被破坏时随机检索 1 张结晶随从或倒数护符的能力（每回合限 1 次）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122421010 《海洋之灵》
**PyAST**
```
card 122421010 "海洋之灵" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=2):
    keywords: [ward]
    fanfare:
        counter X on $self = prop:Life($self)
        select opponent:board<Follower> Choose(1) where prop:Life <= ctr:X
        banish $selected
        if ctr:X <= 4:
            banish $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122811020 《年幼的操线手》
**PyAST**
```
card 122811020 "年幼的操线手" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 122231020 《巨斧海盗》
**PyAST**
```
card 122231020 "巨斧海盗" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900211040
    evolve:
        add_to_hand 1 #900211050
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；进化时增加 1 张维京战士（`#900211050`）到手牌中。
**原文描述**
进化后 3/4：进化时 增加1张维京战士卡片到手牌中。
**结论**
通过

---

### 122341030 《卓绝的契约者》
**PyAST**
```
card 122341030 "卓绝的契约者" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=4):
    keywords: [storm]
    fanfare:
        if ctr:earth_sigil >= 7:
            summon 1 #900741030
    last_words:
        summon 1 #900312010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留疾驰关键词与谢幕曲召唤 1 个大地之魔片到战场上。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122141020 《死噬精灵》
**PyAST**
```
card 122141020 "死噬精灵" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    fuse: self:hand All where base_card_id==900111010
    on_fuse:
        if ctr:fuse_count >= 3 and (ctr:fuse_count - event_amount) < 3:
            draw 3
        if ctr:fuse_count >= 6 and (ctr:fuse_count - event_amount) < 6:
            deal 6 damage to opponent:board<Follower> All
        if ctr:fuse_count >= 9 and (ctr:fuse_count - event_amount) < 9:
            restore 9 life to self:leader
    keywords: [bane]
    fanfare:
        if ctr:fuse_count >= 10:
            spawn 10 #900111010 to Deck [owner=Opponent]
    evolve:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；保留必杀关键词；进化时给予敌方战场上的所有随从 2 点伤害。
**原文描述**
进化后 3/4：必杀
进化时 给予敌方的从者全体2点伤害。
**结论**
通过

---

### 122231010 《突击骑士》
**PyAST**
```
card 122231010 "突击骑士" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword rush to $self
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122311020 《黏土术师》
**PyAST**
```
card 122311020 "黏土术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #900312010
    evolve:
        add_to_hand 1 #117314010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护关键词；进化时增加 1 张扩展的魔法（`#117314010`）到手牌中。
**原文描述**
进化后 4/4：守护
进化时 增加1张扩展的魔法卡片到手牌中。
**结论**
通过

---

### 122441020 《天威的龙巫女》
**PyAST**
```
card 122441020 "天威的龙巫女" (Follower, clan=龙族, cost=2, atk=1, life=1, rarity=4):
    keywords: [ward]
    fanfare:
        if prop:Life($self) >= 3:
            grant_keyword free_evolve to $self
    evolve:
        buff self:deck<Follower> All where has clan 龙 +1/+1
        if count(opponent:board<Follower> All) > 0:
            select opponent:board<Follower> Choose(1)
            deal prop:Life($self) damage to $selected
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护关键词；进化时给予己方牌堆中全部龙族随从 +1/+1 效果，并选择 1 个敌方随从给予与自身生命值等量的伤害。
**原文描述**
进化后 3/3：守护
进化时 给予自己牌堆中全部的龙族从者卡+1/+1效果。给予1个敌方的从者与「这个从者的生命值」等量的伤害。
**结论**
通过

---

### 122531010 《丧尸犬》
**PyAST**
```
card 122531010 "丧尸犬" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=3):
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch other All where prop:BaseCardId == 122531010) >= 3:
            evolve $self
    last_words:
        if not is Evolved:
            add_to_hand 1 #122531010
```
**真实效果**
进化后身材为 4/3（标准 +2/+2）；进化后失去谢幕曲能力（谢幕曲仅在未进化时增加 1 张丧尸犬到手牌中）。
**原文描述**
进化后 4/3：（没有谢幕曲能力）
**结论**
通过

---

### 122731020 《奇迹的笑声·加尔蜜亚》
**PyAST**
```
card 122731020 "奇迹的笑声·加尔蜜亚" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    keywords: [ward]
    fanfare:
        if count(self:board<Card> All) == 5:
            evolve $self
        else:
            if count(self:board<Card> All) >= 3:
                draw 1
    strike if is Evolved:
        buff self:board<Follower> other All +1/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护关键词；进化后攻击时给予己方其他随从全体 +1/+1 效果。
**原文描述**
进化后 4/4：守护
攻击时 给予自己的其他从者全体+1/+1效果。
**结论**
通过

---

### 122721020 《虹蛇》
**PyAST**
```
card 122721020 "虹蛇" (Follower, clan=主教, cost=2, atk=1, life=3, evolved_attack=2, evolved_life=4, rarity=2):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:board<Follower> other All where (has ward and prop:EntryOrder > prop:EntryOrder($self))) > 0:
            evolve $self
```
**真实效果**
进化后身材为非标准 2/4；保留守护关键词。
**原文描述**
进化后 2/4：守护
**结论**
通过

---

### 122121030 《妖花捕食者》
**PyAST**
```
card 122121030 "妖花捕食者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> All where prop:Cost <= 1) > 0:
            select self:board<Follower> Choose(1) where prop:Cost <= 1
            bounce $selected
            buff $self +1/+0
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122111030 《怠惰的树懒》
**PyAST**
```
card 122111030 "怠惰的树懒" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(5)]:
        restore 2 life to self:leader
        if ctr:pp_at_play >= 5:
            evolve $self
    aura if is Evolved:
        grant_keyword ward to $self
        damage_modifier TakenDelta amount=2 mask=All reduce on $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化后获得守护关键词，并使自身受到的伤害 -2。
**原文描述**
进化后 4/4：守护
使受到的伤害-2。
**结论**
通过

---

### 122211020 《齐力的骑兵》
**PyAST**
```
card 122211020 "齐力的骑兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 10:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122311030 《马纳历亚吊灯怪》
**PyAST**
```
card 122311030 "马纳历亚吊灯怪" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            select self:board<Follower> other Choose(1) where not is Evolved
            grant_keyword free_evolve to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122411010 《火炎龙斗士》
**PyAST**
```
card 122411010 "火炎龙斗士" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 122411020 《崇敬的龙骑士》
**PyAST**
```
card 122411020 "崇敬的龙骑士" (Follower, clan=龙族, cost=2, atk=2, life=3, rarity=1):
    keywords: [cannot_attack_leaders]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    on_evolve on($self):
        remove_keyword cannot_attack_leaders from $self
    aura if is Evolved:
        grant_keyword bane to $self
    strike if is Evolved:
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时移除无法攻击主战者限制；进化后获得必杀关键词，且攻击时给予敌方主战者 2 点伤害。
**原文描述**
进化后 4/5：（可以攻击敌方的主战者）
必杀
攻击时 给予敌方的主战者2点伤害。
**结论**
通过

---

### 122521020 《静谧的守墓者》
**PyAST**
```
card 122521020 "静谧的守墓者" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    on_necromancy turn=Self max=1 on(self:leader):
        gain_shadows 4
    fanfare:
        gain_shadows 1
    evolve:
        if count(opponent:board<Follower> All where not has untouchable) > 0:
            pay shadow(4):
                select opponent:board<Follower> Choose(1)
                deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每回合限 1 次己方发动死灵术时墓场 +4 的能力；进化时若敌方战场上有可指定的随从，则发动死灵术 4 给予其中 1 个随从 4 点伤害。
**原文描述**
进化后 4/4：当自己发动死灵术 时，使自己的墓场+4。（每个自己的回合仅限发动1次）
进化时 如果敌方的战场上有可指定的从者，则会发动死灵术 4； 给予1个敌方的从者4点伤害。
**结论**
通过

---

### 122511020 《恶灵剑士》
**PyAST**
```
card 122511020 "恶灵剑士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        summon 1 #900511020
        grant_keyword free_evolve to $created
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122511030 《骷髅盗贼》
**PyAST**
```
card 122511030 "骷髅盗贼" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    clash:
        summon 1 #900511010
    fanfare:
        pay shadow(4):
            grant_keyword rush to $self
            grant_keyword bane to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留交战时召唤 1 个骷髅士兵到战场上的能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122611020 《恶魔士兵》
**PyAST**
```
card 122611020 "恶魔士兵" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+2
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122711010 《闪耀的修女》
**PyAST**
```
card 122711010 "闪耀的修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122821010 《伪相操偶师》
**PyAST**
```
card 122821010 "伪相操偶师" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811280
    evolve:
        add_to_hand 1 #900811050
        add_to_hand 1 #900811280
```
**真实效果**
进化后身材为 3/4（标准 +2/+2）；进化时增加 1 张悬丝傀儡（`#900811050`）与 1 张改良型·悬丝傀儡（`#900811280`）到手牌中。
**原文描述**
进化后 3/4：进化时 增加1张悬丝傀儡与1张改良型·悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 122821020 《铁翼探险家》
**PyAST**
```
card 122821020 "铁翼探险家" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811030
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 122821030 《多臂的创造物》
**PyAST**
```
card 122821030 "多臂的创造物" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            buff $self +4/+4
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122011020 《青蛙演奏家》
**PyAST**
```
card 122011020 "青蛙演奏家" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=1):
    fanfare [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
        if ctr:pp_at_play >= 5:
            buff $self +3/+3
            grant_keyword ward to $self
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 122541030 《科尔努诺丝》
**PyAST**
```
card 122541030 "科尔努诺丝" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:shadow >= 20:
            reanimate(10)
        burial_rite 1 -> $buried
        if count($buried) > 0:
            draw 1
    evolve:
        reanimate(4)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时发动亡者召还 4。
**原文描述**
进化后 4/4：进化时 亡者召还 4
**结论**
通过

---

### 122831020 《盘外指标·可萝儿》
**PyAST**
```
card 122831020 "盘外指标·可萝儿" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900231010
            option 2:
                add_to_hand 1 #900231020
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 10:
            reduce_cost self:hand<Card> All where (base_card_id==900231010 or base_card_id==900231020) by 2
    evolve:
        reduce_cost self:hand<Card> Random(1) where base_card_id==900231010 by 2
        reduce_cost self:hand<Card> Random(1) where base_card_id==900231020 by 2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时随机使己方手牌中 1 张净白之王·伊梅拉（`#900231010`）与 1 张漆黑女王·玛格娜丝（`#900231020`）消费 -2。
**原文描述**
进化后 4/4：进化时 随机使1张自己手牌中的净白之王·伊梅拉与1张漆黑女王·玛格娜丝卡片消费-2。
**结论**
通过

---

### 122031020 《导引之钟·叮当天使》
**PyAST**
```
card 122031020 "导引之钟·叮当天使" (Follower, clan=中立, cost=2, atk=0, life=2, evolved_attack=0, evolved_life=2, rarity=3):
    keywords: [ward]
    fanfare:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
    last_words:
        draw 1
    evolve:
        draw 1
        counter X on $self = (count(self:hand<Card> All) + 1) / 2
        buff $self +ctr:X/+ctr:X
```
**真实效果**
进化后身材为非标准 0/2；保留守护关键词与谢幕曲抽 1 张牌；进化时抽 1 张牌，并获得 +X/+X（X 为己方手牌张数的一半，向上取整）。
**原文描述**
进化后 0/2：守护
进化时 抽取1张卡片。获得+X/+X效果。X为「自己的手牌张数的一半（小数点后无条件进位）」。
谢幕曲 抽取1张卡片。
**结论**
通过

---

### 122541020 《狂气收割者》
**PyAST**
```
card 122541020 "狂气收割者" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=4):
    keywords: [bane]
    last_words:
        grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare:
        pay shadow(6):
            grant_keyword free_evolve to $self
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留必杀关键词与谢幕曲赋予主战者伤害上限 3 的效果；进化时选择 1 个敌方随从给予 5 点伤害。
**原文描述**
进化后 5/5：必杀
谢幕曲 到下个自己的回合开始为止，给予自己的主战者「受到的伤害如果为4以上，则会转变为3」效果。
进化时 给予1个敌方的从者5点伤害。
**结论**
通过

---

### 122641020 《夜空吸血鬼》
**PyAST**
```
card 122641020 "夜空吸血鬼" (Follower, clan=吸血鬼, cost=3, atk=1, life=1, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900611010):
        grant_keyword storm to $trigger
        if ctr:wrath >= 7:
            grant_keyword bane to $trigger
            grant_keyword drain to $trigger
        else:
            deal 1 damage to self:leader
    fanfare:
        summon 2 #900611010
        if ctr:pp >= 7:
            add_to_hand 1 #120641020
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留每当丛林蝙蝠进入己方战场时给予疾驰并在狂乱状态时额外给予必杀与吸血（未狂乱时己方主战者受 1 点伤害）的能力。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122741020 《圣辉女剑士》
**PyAST**
```
card 122741020 "圣辉女剑士" (Follower, clan=主教, cost=3, atk=2, life=3, evolved_attack=7, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep, ward]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            add_to_hand 1 #900744030
            if ctr:evolve_count >= 5:
                counter pp by 5
    aura if is Evolved:
        grant_keyword storm to $self
    turn_end turn=Self if is Evolved:
        restore 5 life to self:leader
        restore 5 life to $self
```
**真实效果**
进化后身材为非标准 7/6；保留守护关键词；进化后获得疾驰关键词，且己方回合结束时回复己方主战者与自身各 5 点生命值。
**原文描述**
进化后 7/6：疾驰
守护
自己的回合结束时，回复自己的主战者与这个从者5点生命值。
**结论**
通过

---

### 122831010 《齿轮魔法师·里希特》
**PyAST**
```
card 122831010 "齿轮魔法师·里希特" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900811050
        add_to_hand 1 #900811280
        if count(self:cemetery<Follower> history=DestroyedThisMatch All) >= 20:
            select self:hand<Card> All where base_card_id==900811010 or base_card_id==900811280
            buff $selected +1/+0
            grant_keyword storm to $selected
    on_enter on(self:board<Follower> All where base_card_id==900811050):
        if is Evolved:
            restore 1 life to self:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化后每当悬丝傀儡（`#900811050`）进入己方战场时，回复己方主战者 1 点生命值。
**原文描述**
进化后 4/5：每当悬丝傀儡进入自己的战场时，回复自己的主战者1点生命值。
**结论**
通过

---

### 122121020 《微风精灵》
**PyAST**
```
card 122121020 "微风精灵" (Follower, clan=精灵, cost=3, atk=3, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900111010 -> $f
        grant_ability to $f:
            fanfare:
                evolve $self
        grant_ability to $f:
            turn_end turn=Self:
                bounce $self
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 5/4：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122221020 《刺剑贵族》
**PyAST**
```
card 122221020 "刺剑贵族" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
            draw 2
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 122321010 《炸裂魔女》
**PyAST**
```
card 122321010 "炸裂魔女" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            deal 2 damage to opponent:leader
            if is Evolved:
                deal 2 damage to opponent:board<Follower> All
    fanfare:
        summon 1 #900312010
    evolve:
        gain_earth_sigil 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；敌方回合开始时若己方战场蓄积 ≥ 3，除给予敌方主战者 2 点伤害外，在已进化时还会给予敌方全体随从 2 点伤害；进化时使己方战场蓄积 +1。
**原文描述**
进化后 5/5：敌方的回合开始时，如果自己战场上的蓄积 为3以上，则会给予敌方的主战者与敌方的从者全体2点伤害。
进化时 使自己战场上的蓄积 +1。
**结论**
通过

---

### 122511010 《白骨赞美者》
**PyAST**
```
card 122511010 "白骨赞美者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                summon 1 #900511010
            buff self:board<Follower> All where base_card_id==900511010 +1/+1
            evolve self:board<Follower> All where (base_card_id==900511010 and not is Evolved)
        else:
            summon 1 #900511010
            buff self:board<Follower> All where base_card_id==900511010 +1/+1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 122621030 《狂舞的兽人》
**PyAST**
```
card 122621030 "狂舞的兽人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 122611010 《强欲的恶魔使者》
**PyAST**
```
card 122611010 "强欲的恶魔使者" (Follower, clan=吸血鬼, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900611160
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword bane to $created
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 122811010 《智慧人造体》
**PyAST**
```
card 122811010 "智慧人造体" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        spawn_copy 1 of self:hand<Card> First(1) to Hand
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 122241020 《灿金勇士》
**PyAST**
```
card 122241020 "灿金勇士" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        tutor self:deck<Spell> Random(1)
    evolve:
        summon 1 #101232010
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时召唤 1 个骑士王的威望（`#101232010`）到战场上。
**原文描述**
进化后 4/5：进化时 召唤1个骑士王的威望到战场上。
**结论**
通过

---

### 122141010 《璀璨妖精》
**PyAST**
```
card 122141010 "璀璨妖精" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=4):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        if ctr:combo >= 3:
            buff self:board<Follower> All where base_card_id==900111010 +1/+1
            grant_keyword storm to self:board<Follower> All where base_card_id==900111010
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 122331010 《魔幻奇猫》
**PyAST**
```
card 122331010 "魔幻奇猫" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    keywords: [rush]
    on_spellboost zone=Hand:
        if ctr:spellboost % 2 == 0:
            buff $self +1/+0
    strike:
        draw 2
```
**真实效果**
进化后身材为 3/3（原卡 1/1 标准 +2/+2，但现有 PyAST 头为 2费 2/2）；保留突进关键词、魔力增幅偶数次 +1/+0、以及攻击时抽取 2 张卡片的能力。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
错误：原 PyAST 费用/身材(2费 2/2)与原卡(4费 1/1)不符；已补全进化前后共有的突进与攻击时抽2张牌能力。

---

### 122841010 《创世的创造物》
**PyAST**
```
card 122841010 "创世的创造物" (Follower, clan=复仇者, cost=4, atk=2, life=5, rarity=4):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            add_to_hand 1 #900811290
```
**真实效果**
进化后身材为 4/7（标准 +2/+2）；进化时应召唤 1 个守卫的创造物与 1 个防御的创造物到战场上，但两者均未收录于数据包中。
**原文描述**
进化后 4/7：进化时 召唤1个守卫的创造物与1个防御的创造物到战场上。
**结论**
错误（卡池缺口）：进化时召唤的衍生卡「守卫的创造物」「防御的创造物」未收录于 pack.json。

---

### 122111010 《妖精的引领者》
**PyAST**
```
card 122111010 "妖精的引领者" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=1):
    crystallize #122111010 (cost=1):
        countdown(2)
        turn_end turn=Self:
            add_to_hand 1 #900111010
    fanfare:
        draw 1
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 6/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 122221010 《降星公主》
**PyAST**
```
card 122221010 "降星公主" (Follower, clan=皇家护卫, cost=4, atk=2, life=2, rarity=2):
    keywords: [storm]
    strike:
        if is CurrentAttackHitLeader($trigger):
            draw 2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留疾驰关键词与攻击并给予敌方主战者伤害后抽 2 张牌的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 122221030 《双剑骑士》
**PyAST**
```
card 122221030 "双剑骑士" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=1):
    strike:
        restore 2 life to self:leader
        counter pp by 2
    fanfare:
        if ctr:rally >= 7:
            evolve $self
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留攻击时回复己方主战者 2 点生命值并回复 2 点 PP 的能力。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122211010 《流水长枪手》
**PyAST**
```
card 122211010 "流水长枪手" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #122211010
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留突进关键词与攻击时给予敌方全体随从 1 点伤害的能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122311010 《禁书库守卫》
**PyAST**
```
card 122311010 "禁书库守卫" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    crystallize #122311010 (cost=1):
        traits: [土之印]
    keywords: [cannot_destroy, untouchable]
    on_leave on($self):
        draw 1
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 122021010 《新锐烟火师·玛薇菈》
**PyAST**
```
card 122021010 "新锐烟火师·玛薇菈" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=2):
    fanfare [enhance(6)]:
        deal 1 damage to opponent:board<Follower> All
        if ctr:pp_at_play >= 6:
            grant_keyword free_evolve to $self
    evolve:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时给予敌方全体随从 2 点伤害。
**原文描述**
进化后 5/5：进化时 给予敌方的从者全体2点伤害。
**结论**
通过

---

### 122011010 《净火的天使》
**PyAST**
```
card 122011010 "净火的天使" (Follower, clan=中立, cost=4, atk=2, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 4/5：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122441030 《暴戾龙人》
**PyAST**
```
card 122441030 "暴戾龙人" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if overflow:
            counter pp by 2
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰关键词；进化时选择 1 个敌方随从给予 5 点伤害。
**原文描述**
进化后 5/5：疾驰
进化时 给予1个敌方的从者5点伤害。
**结论**
通过

---

### 122531020 《诅咒制造家·丝姞》
**PyAST**
```
card 122531020 "诅咒制造家·丝姞" (Follower, clan=死灵术士, cost=4, atk=2, life=3, evolved_attack=3, evolved_life=4, rarity=3):
    turn_start zone=Deck turn=Self if ctr:necromancy_total >= 10:
        invoke_self
    on_enter on($self):
        evolve $self
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -0/-6
    strike if is Evolved:
        pay shadow(2):
            buff self:board<Follower> other Random(2) +1/+0
```
**真实效果**
进化后身材为非标准 3/4；进化后攻击时发动死灵术 2，随机给予 2 个己方其他随从 +1/+0 效果。
**原文描述**
进化后 3/4：攻击时 死灵术 2； 随机给予2个自己的其他从者+1/+0效果。
**结论**
通过

---

### 122631020 《幽暗蝙蝠》
**PyAST**
```
card 122631020 "幽暗蝙蝠" (Follower, clan=吸血鬼, cost=4, atk=1, life=5, rarity=3):
    keywords: [bane, ward]
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            draw 1
            counter pp by 1
        if ctr:wrath >= 7:
            draw 1
            counter pp by 1
        if is Vengeance(self:leader):
            draw 1
            counter pp by 1
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留必杀、守护关键词。
**原文描述**
进化后 3/7：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122841020 《睿智之板创造者》
**PyAST**
```
card 122841020 "睿智之板创造者" (Follower, clan=复仇者, cost=5, atk=3, life=3, rarity=4):
    keywords: [rush]
    strike:
        debuff opponent:board<Follower> All -2/-2
        lose_this_ability
    fanfare:
        if ctr:sep >= 3:
            summon 1 #122841020
            grant_keyword storm to $created
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留突进关键词与攻击时给予敌方全体随从 -2/-2 并失去此能力的效果。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122031010 《传统烟火师·弗德》
**PyAST**
```
card 122031010 "传统烟火师·弗德" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if count(self:hand<Card> All where (has kind Spell or has kind Amulet)) > 0:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        else:
            deal 2 damage to opponent:board<Follower> Random(1)
            deal 2 damage to opponent:leader
    evolve:
        destroy opponent:board<Follower> All where has state Damaged
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；进化时破坏全部已受到伤害的敌方随从。
**原文描述**
进化后 6/6：进化时 破坏全部已受到伤害的敌方从者。
**结论**
通过

---

### 122121010 《保卫领域的狐耳战士》
**PyAST**
```
card 122121010 "保卫领域的狐耳战士" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            summon 2 #900711040
            evolve self:board<Follower> All where base_card_id==900141120
        else:
            summon 1 #900711040
            evolve $created
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 122421020 《冰翼贤龙》
**PyAST**
```
card 122421020 "冰翼贤龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=2):
    fanfare:
        if overflow:
            modes Random(pick=3):
                option 1:
                    buff $self +1/+1
                    grant_keyword ward to $self
                option 2:
                    restore 3 life to self:leader
                option 3:
                    deal 5 damage to opponent:board<Follower> Random(1)
                option 4:
                    draw 1
        else:
            modes Random(pick=2):
                option 1:
                    buff $self +1/+1
                    grant_keyword ward to $self
                option 2:
                    restore 3 life to self:leader
                option 3:
                    deal 5 damage to opponent:board<Follower> Random(1)
                option 4:
                    draw 1
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 122621010 《恶魔千金》
**PyAST**
```
card 122621010 "恶魔千金" (Follower, clan=吸血鬼, cost=5, atk=3, life=3, rarity=2):
    accelerate #122621010 (cost=2):
        on_play:
            deal 1 damage to self:leader
            summon 1 #900611160
    on_enter on(self:board<Follower> All where base_card_id==900611160):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    fanfare:
        if ctr:wrath >= 7:
            repeat 3 times:
                summon 1 #900611160
        else:
            summon 1 #900611160
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留每当恶魔进入己方战场时给予敌方主战者 1 点伤害并回复己方主战者 1 点生命值的能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122711030 《圣洁红鹤》
**PyAST**
```
card 122711030 "圣洁红鹤" (Follower, clan=主教, cost=5, atk=1, life=5, rarity=1):
    keywords: [storm]
    clash:
        deal 3 damage to $opposing
```
**真实效果**
进化后身材为 3/7（标准 +2/+2）；保留疾驰关键词与交战时给予敌方交战随从 3 点伤害的能力。
**原文描述**
进化后 3/7：与进化前能力相同。
**结论**
通过

---

### 122331020 《杰出的魔术师》
**PyAST**
```
card 122331020 "杰出的魔术师" (Follower, clan=巫师, cost=6, atk=5, life=6, rarity=3):
    fanfare:
        if ctr:earth_sigil >= 3:
            recover_ep 1
    evolve:
        pay earth_sigil(1):
            select opponent:board<Follower> Choose(1)
            destroy $selected
            summon 1 #110341030
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；进化时发动土之秘术，破坏 1 个敌方随从，并召唤 1 个奥利哈钢巨像（`#110341030`）到战场上。
**原文描述**
进化后 7/8：进化时 土之秘术 破坏1个敌方的从者。召唤1个奥利哈钢巨像到战场上。
**结论**
通过

---

### 122631010 《猩红吸血鬼》
**PyAST**
```
card 122631010 "猩红吸血鬼" (Follower, clan=吸血鬼, cost=6, atk=4, life=5, rarity=3):
    fanfare:
        deal 4 damage to opponent:board<Follower> All
        deal 4 damage to opponent:leader
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 122741010 《灾祸之神》
**PyAST**
```
card 122741010 "灾祸之神" (Follower, clan=主教, cost=6, atk=6, life=6, evolved_attack=0, evolved_life=6, rarity=4):
    crystallize #122741010 (cost=1):
        countdown(10)
        on_play on(self:hand<Amulet> All):
            advance_countdown $self by 1
        last_words:
            summon 1 #122741010
    last_words:
        grant_ability to self:leader unique="122741010_leader":
            turn_start turn=Self:
                summon 1 #122741010
                evolve $created
                lose_this_ability
    aura if is Evolved:
        grant_keyword ambush to $self
        grant_keyword bane to $self
    turn_end turn=Self if is Evolved:
        set_stats opponent:leader to _/(prop:MaxLife(opponent:leader) - 4)
```
**真实效果**
进化后身材为非标准 0/6；进化后获得潜行、必杀关键词，且己方回合结束时使敌方主战者生命值最大值 -4。
**原文描述**
进化后 0/6：潜行
必杀
自己的回合结束时，使敌方主战者生命值的最大值-4。
**结论**
通过

---

### 122041010 《朱庇特》
**PyAST**
```
card 122041010 "朱庇特" (Follower, clan=中立, cost=6, atk=4, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        draw 1
        if ctr:evolve_count >= 5:
            counter pp by 4
        else:
            counter pp by 2
        restore 4 life to self:leader
```
**真实效果**
进化后身材为 6/8（标准 +2/+2）；保留守护关键词。
**原文描述**
进化后 6/8：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122111020 《旋风枪士》
**PyAST**
```
card 122111020 "旋风枪士" (Follower, clan=精灵, cost=6, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare [enhance(8)]:
        buff $self +count(self:hand<Card> other All)/+count(self:hand<Card> other All)
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122211030 《战术军犬》
**PyAST**
```
card 122211030 "战术军犬" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=2):
    accelerate #122211030 (cost=2):
        on_play:
            add_to_hand 2 #111211010
    keywords: [rush, bane]
    fanfare:
        add_to_hand 2 #111211010
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；保留突进、必杀关键词。
**原文描述**
进化后 7/8：与进化前能力相同。
**结论**
通过

---

### 122521010 《怨恨收集者》
**PyAST**
```
card 122521010 "怨恨收集者" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        select self:hand<Spell> Choose(1) where prop:BaseCost <= 6
        set_cost $selected to 0 [dur=ThisTurn]
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 122741030 《光耀圣狮》
**PyAST**
```
card 122741030 "光耀圣狮" (Follower, clan=主教, cost=6, atk=0, life=6, evolved_attack=0, evolved_life=6, rarity=4):
    keywords: [bane]
    aura:
        damage_modifier TakenDelta amount=999 mask=Attack reduce on $self
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            destroy $selected
            evolve $self
```
**真实效果**
进化后身材为非标准 0/6；保留必杀与使因攻击所受伤害转变为 0 的光环；攻击时应增加 1 张狮子的祝福到手牌中，但该衍生卡未收录于数据包中。
**原文描述**
进化后 0/6：必杀
使因攻击所受到的伤害转变为0。
攻击时 增加1张狮子的祝福卡片到手牌中。
**结论**
错误（卡池缺口）：攻击时增加到手牌的衍生卡「狮子的祝福」未收录于 pack.json，已补全非标准进化身材 0/6。

---

### 122241010 《荣胜剑士》
**PyAST**
```
card 122241010 "荣胜剑士" (Follower, clan=皇家护卫, cost=7, atk=5, life=8, rarity=4):
    accelerate #122241010 (cost=2):
        on_play:
            summon 1 #900211020
            summon 1 #900211010
    keywords: [rush, max_attacks_per_turn(2)]
    aura:
        damage_modifier TakenDelta amount=3 mask=All reduce on self:leader
        damage_modifier TakenDelta amount=3 mask=All reduce on self:board<Follower> All
```
**真实效果**
进化后身材为 7/10（标准 +2/+2）；保留突进、1 回合可攻击 2 次，以及使己方主战者与己方全体随从受到的伤害 -3 的光环。
**原文描述**
进化后 7/10：与进化前能力相同。
**结论**
通过

---

### 122441010 《烈焰之龙》
**PyAST**
```
card 122441010 "烈焰之龙" (Follower, clan=龙族, cost=7, atk=3, life=5, rarity=4):
    accelerate #122441010 (cost=3):
        on_play:
            gain_max_pp 1
    strike:
        deal 5 damage to opponent:board<Follower> All
        buff $self +5/+0 [dur=ThisTurn]
    fanfare:
        if count(self:hand<Card> other All) <= 3:
            evolve $self
        draw 2
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留攻击时给予敌方全体随从 5 点伤害并使自身本回合 +5/+0 的能力。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122641010 《暗黑帝王》
**PyAST**
```
card 122641010 "暗黑帝王" (Follower, clan=吸血鬼, cost=7, atk=5, life=7, rarity=4):
    aura:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
    keywords: [cannot_destroy]
    clash:
        deal 3 damage to $opposing
    fanfare:
        destroy opponent:board<Follower> Random(2)
        if is Vengeance(self:leader) or ctr:wrath >= 7:
            evolve $self
            restore 5 life to self:leader
    last_words:
        deal 5 damage to self:leader
        deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为 7/9（标准 +2/+2）；保留能力伤害为 0、无法被能力破坏、交战时给予敌方交战随从 3 点伤害、谢幕曲给予双方主战者各 5 点伤害的能力。
**原文描述**
进化后 7/9：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122711020 《唤风翼人》
**PyAST**
```
card 122711020 "唤风翼人" (Follower, clan=主教, cost=7, atk=4, life=5, rarity=2):
    crystallize #122711020 (cost=1):
        countdown(4)
        last_words:
            summon 1 #122711020
    keywords: [ward]
    on_enter turn=Self max=1 on(self:board<Amulet> All):
        restore 3 life to self:leader
    fanfare:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost <= 5
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留守护关键词与每回合限 1 次护符进入己方战场时回复主战者 3 点生命值的能力。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122431020 《双牙龙人》
**PyAST**
```
card 122431020 "双牙龙人" (Follower, clan=龙族, cost=7, atk=6, life=6, rarity=3):
    accelerate #122431020 (cost=2):
        on_play:
            select self:hand<Follower> Choose(1) where has clan 龙
            buff $selected +0/+2
            draw 1
    keywords: [rush]
    fanfare:
        reduce_cost self:hand<Follower> All where (has clan 龙 and has state Buffed) by 2
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122641030 《嗜血邪魔》
**PyAST**
```
card 122641030 "嗜血邪魔" (Follower, clan=吸血鬼, cost=7, atk=4, life=5, rarity=4):
    turn_start turn=Self:
        if ctr:evolve_count >= 6:
            invoke_self
    keywords: [storm, drain]
    strike:
        if is Vengeance(self:leader):
            deal 8 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留疾驰、吸血关键词与攻击时给予敌方全体随从 2 点（复仇时 8 点）伤害的能力。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 122541010 《死骸突袭者》
**PyAST**
```
card 122541010 "死骸突袭者" (Follower, clan=死灵术士, cost=8, atk=4, life=4, rarity=4):
    on_evolve turn=Self on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [storm]
    on_destroy turn=Self max=10 on(opponent:board<Follower> All):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留疾驰关键词与己方回合中敌方随从被破坏时给予敌方主战者与全体随从 1 点伤害（每回合上限 10 次）的能力。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122611030 《铁球巨魔》
**PyAST**
```
card 122611030 "铁球巨魔" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=1):
    accelerate #122611030 (cost=1):
        on_play:
            deal 1 damage to self:leader
            deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        deal 4 damage to opponent:leader
        repeat 2 times:
            deal 6 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 122141030 《藤蔓之王》
**PyAST**
```
card 122141030 "藤蔓之王" (Follower, clan=精灵, cost=8, atk=5, life=5, rarity=4):
    accelerate #122141030 (cost=1):
        on_play:
            draw 1
            spawn 1 #122141030 to Deck
    turn_start turn=Self:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 15:
            invoke_self
    keywords: [rush]
    fanfare:
        buff $self +3/+3
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122341020 《掠食巨像》
**PyAST**
```
card 122341020 "掠食巨像" (Follower, clan=巫师, cost=9, atk=7, life=7, rarity=4):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            reduce_cost $self by 3
    on_destroy turn=Self max=3 on(opponent:board<Follower> All):
        if ctr:step == 0:
            pay earth_sigil(1):
                grant_keyword rush to $self
                counter step on $self by 1
        else:
            if ctr:step == 1:
                pay earth_sigil(1):
                    grant_keyword ward to $self
                    set_stats $self to _/prop:MaxLife($self)
                    counter step on $self by 1
            else:
                if ctr:step == 2:
                    pay earth_sigil(1):
                        deal 3 damage to opponent:leader
                        restore 3 life to self:leader
                        counter step on $self by 1
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留己方回合中每当敌方随从被破坏时依序发动最多 3 次的土之秘术序列能力（1. 获得突进；2. 获得守护并回复至生命上限；3. 对敌方主战者造成 3 点伤害并回复己方主战者 3 点生命值）。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122721010 《隐秘的代行者》
**PyAST**
```
card 122721010 "隐秘的代行者" (Follower, clan=主教, cost=9, atk=6, life=6, rarity=2):
    crystallize #122721010 (cost=2):
        countdown(2)
        fanfare:
            draw 1
        last_words:
            destroy opponent:board<Follower> Random(1)
    fanfare:
        draw 1
    last_words:
        destroy opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留谢幕曲随机破坏 1 个敌方随从并抽 1 张牌的能力。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122811030 《魔铜守卫》
**PyAST**
```
card 122811030 "魔铜守卫" (Follower, clan=复仇者, cost=9, atk=6, life=6, rarity=1):
    fanfare:
        destroy any:board<Follower> other Random(3)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 122321020 《冰砖巨像》
**PyAST**
```
card 122321020 "冰砖巨像" (Follower, clan=巫师, cost=10, atk=6, life=6, rarity=2):
    accelerate #122321020 (cost=2):
        on_play:
            if ctr:earth_sigil > 0:
                pay earth_sigil(1):
                    draw 2
            else:
                draw 1
    keywords: [ward, untouchable]
    fanfare:
        summon 2 #122321020
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留守护与不可指定（`untouchable`）关键词。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122411030 《魔石巨蟹》
**PyAST**
```
card 122411030 "魔石巨蟹" (Follower, clan=龙族, cost=10, atk=6, life=8, rarity=1):
    accelerate #122411030 (cost=2):
        on_play:
            select self:hand Choose(1)
            discard $selected
            draw 2
    keywords: [rush]
    fanfare:
        summon 1 #105421030
```
**真实效果**
进化后身材为 8/10（标准 +2/+2）；保留突进关键词。
**原文描述**
进化后 8/10：与进化前能力相同。（入场曲能力除外）
**结论**
通过

---

### 122341010 《驭时巫师》
**PyAST**
```
card 122341010 "驭时巫师" (Follower, clan=巫师, cost=13, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        if ctr:spellboost >= 13:
            recover_ep 1
    evolve:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch distinct Random(4) where not has clan 中立 to Board -> $s
        evolve $s
```
**真实效果**
进化后身材为非标准 4/4；进化时召唤 4 种本次对战中己方已被破坏的非中立随从各 1 个到战场上，并使其进化（不触发手动进化时能力）。
**原文描述**
进化后 4/4：进化时 召唤4种与「本次对战中自己已被破坏的非中立从者」同名的从者各1个到战场上。使上述从者进化。（进化时的能力将无法发动）
**结论**
通过
