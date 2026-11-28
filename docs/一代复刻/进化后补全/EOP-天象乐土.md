# 天象乐土（EOP） · 进化后效果补全与审阅

> 进度：86 / 86（通过 83 / 错误 3 / 悬置 0）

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
进化后身材为标准 2/5；保留潜行，以及「其他己方随从进入战场时使自身消失」「自身离场（消失）时抽 1 张牌」能力。
**原文描述**
进化后 2/5：与进化前能力相同。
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
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 124221020 《边境的见习骑士》
**PyAST**
```
card 124221020 "边境的见习骑士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if ctr:rally >= 7:
            grant_keyword rush to $self
    last_words:
        draw 1
```
**真实效果**
进化后身材为标准 3/3；保留谢幕曲：抽取 1 张卡牌。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 124411030 《育龙员》
**PyAST**
```
card 124411030 "育龙员" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        if overflow:
            draw 1
```
**真实效果**
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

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
进化后身材为标准 3/3；保留必杀。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 3/3；保留必杀。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 3/3；保留谢幕曲：增加 1 张改良型·悬丝傀儡（#900811280）到手牌中。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124641010 《憧憬的飞跃·一剑》
**PyAST**
```
card 124641010 "憧憬的飞跃·一剑" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900644100
    evolve:
        grant_ability to self:leader unique="124641010_leader":
            turn_end turn=Self:
                if ctr:turn_play == 4 or ctr:turn_play == 6 or ctr:turn_play == 8 or ctr:turn_play == 10:
                    deal 1 damage to opponent:leader
                    restore 1 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；进化时给予己方主战者不可叠加的能力「自己的回合结束时，若为自己的第 4、6、8 或第 10 回合，则给予敌方主战者 1 点伤害并回复己方主战者 1 点生命值」。
**原文描述**
进化后 4/4：进化时 这场对战中，给予自己的主战者「自己的回合结束时，如果为第4、第6、第8、第10回合，则会给予敌方的主战者1点伤害。回复自己的主战者1点生命值」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 124241010 《华之大将·武祇》
**PyAST**
```
card 124241010 "华之大将·武祇" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900241120
        if ctr:rally >= 10:
            recover_ep 1
    evolve:
        reduce_cost self:hand<Card> Random(1) where base_card_id==900241120 by 2
```
**真实效果**
进化后身材为标准 4/4；进化时随机使自己手牌中 1 张炫目的崭露（#900241120）费用 -2。
**原文描述**
进化后 4/4：进化时 随机使1张自己手牌中的炫目的崭露卡片消费-2。
**结论**
通过

---

### 124421020 《热带美人鱼》
**PyAST**
```
card 124421020 "热带美人鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 4:
            grant_keyword free_evolve to $self
    evolve:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        draw 1
```
**真实效果**
进化后身材为标准 4/4；保留突进；进化时给予自己牌堆中全部龙族随从卡 +0/+1，并抽取 1 张卡牌。
**原文描述**
进化后 4/4：突进
进化时 给予自己牌堆中全部的龙族从者卡+0/+1效果。抽取1张卡片。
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
            summon 1 #119111030
            evolve $created
```
**真实效果**
进化后身材为标准 4/4；保留守护。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124211010 《账房蛙》
**PyAST**
```
card 124211010 "账房蛙" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900214050
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            evolve $self
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 4/4；保留守护。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124421010 《烧锅龙人》
**PyAST**
```
card 124421010 "烧锅龙人" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    on_buff on($self):
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        if overflow:
            buff $self +1/+1
```
**真实效果**
进化后身材为标准 4/4；保留「当自身攻击力或生命值因能力获得增益时，随机给予 1 个敌方随从 3 点伤害」能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124411020 《献身的水龙》
**PyAST**
```
card 124411020 "献身的水龙" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        if overflow:
            buff $self +2/+2
    last_words:
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 4/4；保留守护，以及谢幕曲：回复己方主战者 2 点生命值。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为标准 4/4；保留守护，以及「因能力进入战场时，随机给予 1 个敌方随从 3 点伤害」能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 3/4；保留疾驰，以及「己方回合中场上卡牌消失时自身获得 +1/+0」能力。
**原文描述**
进化后 3/4：与进化前能力相同。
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
进化后身材为标准 4/3；保留突进，以及攻击时使己方护符倒数 -1（若倒数降至 0 以下则获得必杀）的能力。
**原文描述**
进化后 4/3：与进化前能力相同。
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
    evolve:
        draw 2
```
**真实效果**
进化后身材为标准 4/3；进化时抽取 2 张卡牌。
**原文描述**
进化后 4/3：进化时 抽取2张卡片。
**结论**
通过

---

### 124811010 《机偶侍童》
**PyAST**
```
card 124811010 "机偶侍童" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 3/5；无进化后效果。
**原文描述**
进化后 3/5：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
        counter pp by 1
```
**真实效果**
进化后身材为标准 4/4；进化时使 1 个生命值为 3 以下的敌方随从消失，并回复自己的 PP 1 点。
**原文描述**
进化后 4/4：进化时 使1个生命值为3以下的敌方从者消失。回复自己的PP 1点。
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
进化后身材为标准 4/4；保留守护；缺少进化时增加 1 张「森罗万象的爱」到手牌中的效果。
**原文描述**
进化后 4/4：守护
进化时 增加1张森罗万象的爱卡片到手牌中。
**结论**
错误（卡池缺口）：衍生卡「森罗万象的爱」尚未在 pack.json 中收录，进化时增加该卡的效果暂缺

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
进化后身材为标准 5/3；保留突进。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为标准 4/4；保留守护；进化时破坏 1 个敌方随从。
**原文描述**
进化后 4/4：守护
进化时 破坏1个敌方的从者。
**结论**
通过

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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 124841020 《全弹击发的枪手》
**PyAST**
```
card 124841020 "全弹击发的枪手" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900811030
    evolve:
        grant_ability to self:leader unique="124841020_leader":
            on_enter turn=Self on(self:board<Card> All where has trait 创造物):
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 4/5；进化时给予己方主战者不可叠加的能力「自己的回合中，每当创造物卡进入己方战场时，随机给予 1 个敌方随从 2 点伤害」。
**原文描述**
进化后 4/5：进化时 这场对战中，给予自己的主战者「自己的回合中，每当创造物卡进入自己的战场时，随机给予1个敌方的从者2点伤害」效果。主战者无法重复叠加此效果。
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
    evolve:
        grant_ability to self:leader unique="124131010_leader":
            turn_start turn=Self:
                counter combo by 1
```
**真实效果**
进化后身材为标准 4/5；保留守护；进化时给予己方主战者不可叠加的能力「自己的回合开始时，使本回合中已使用的卡牌张数 +1」。
**原文描述**
进化后 4/5：守护
进化时 这场对战中，给予自己的主战者「自己的回合开始时，使本回合中已使用的卡片张数+1」效果。主战者无法重复叠加此效果。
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
    evolve:
        select opponent:board<Follower> Choose(2)
        transform $selected into #900111010
```
**真实效果**
进化后身材为标准 5/5；进化时使 2 个敌方随从变身为妖精（#900111010）。
**原文描述**
进化后 5/5：进化时 使2个敌方的从者变身为妖精。
**结论**
通过

---

### 124441010 《独尊龙·四龙》
**PyAST**
```
card 124441010 "独尊龙·四龙" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        restore 3 life to self:leader
        add_to_hand 1 #900444060
    evolve:
        gain_max_pp 1
```
**真实效果**
进化后身材为标准 5/5；进化时使自己的 PP 最大值 +1。
**原文描述**
进化后 5/5：进化时 使自己的PP最大值+1。
**结论**
通过

---

### 124541010 《因果的迷途之子·安瑟乔》
**PyAST**
```
card 124541010 "因果的迷途之子·安瑟乔" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900544110
    on_evolve on($self):
        grant_keyword ignores ward to $self
```
**真实效果**
进化后身材为标准 4/4；进化时获得「无视守护」关键词（可无视守护效果进行攻击）。
**原文描述**
进化后 4/4：可无视守护 效果进行攻击。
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
进化后身材为标准 4/4；无进化后效果。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为标准 4/4；保留疾驰。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124221010 《绝顶艺者》
**PyAST**
```
card 124221010 "绝顶艺者" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    on_play on(self:hand<Card> All where base_card_id==900211290):
        deal 3 damage to opponent:board<Follower> Random(1)
    fanfare:
        add_to_hand 1 #900214050
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 5/5；保留「当自己使用闪耀的金币（#900211290）时，随机给予 1 个敌方随从 3 点伤害」能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 124411010 《接送的走龙》
**PyAST**
```
card 124411010 "接送的走龙" (Follower, clan=龙族, cost=3, atk=1, life=2, rarity=1):
    on_buff on($self):
        summon 1 #900411040
    fanfare:
        summon 1 #900411040
```
**真实效果**
进化后身材为标准 3/4；保留「当自身攻击力或生命值因能力获得增益时，召唤 1 只虎鲸（#900411040）到战场上」能力。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
    evolve:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            draw 2
```
**真实效果**
进化后身材为标准 4/5；进化时若己方战场上存在其他随从，则破坏其中 1 个随从，并抽取 2 张卡牌。
**原文描述**
进化后 4/5：进化时 如果自己的战场上有其他从者，则会破坏其中1个从者，并抽取2张卡片。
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
进化后身材为标准 5/5；保留「当其他吸血鬼随从进入己方战场时，若复仇状态已发动，则给予该随从与自身 +1/+1」能力。
**原文描述**
进化后 5/5：与进化前能力相同。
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
进化后身材为标准 5/5；保留「因能力所受到的伤害转变为 0」光环。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        summon 3 #900811050
```
**真实效果**
进化后身材为标准 5/5；进化时召唤 3 个悬丝傀儡（#900811050）到战场上。
**原文描述**
进化后 5/5：进化时 召唤3个悬丝傀儡到战场上。
**结论**
通过

---

### 124011010 《照明的引路人》
**PyAST**
```
card 124011010 "照明的引路人" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 宴乐 and base_card_id != 124011010)
```
**真实效果**
进化后身材为标准 5/5；无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 124331020 《封禁之术·芭赛特》
**PyAST**
```
card 124331020 "封禁之术·芭赛特" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Spell> Random(1) where (has clan 巫师 and prop:Cost <= 3)
    evolve:
        grant_ability to self:leader unique="124331020_leader":
            turn_end turn=Opponent:
                summon 1 #900331030
```
**真实效果**
进化后身材为标准 5/5；进化时给予己方主战者不可叠加的能力「敌方的回合结束时，召唤 1 个洋葱军团兵（#900331030）到战场上」。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「敌方的回合结束时，召唤1个洋葱军团兵到战场上」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 124431020 《龙首猎杀者》
**PyAST**
```
card 124431020 "龙首猎杀者" (Follower, clan=龙族, cost=3, atk=3, life=1, rarity=3):
    aura:
        damage_modifier TakenCap amount=1 mask=All reduce on $self
    fanfare:
        if overflow:
            buff $self +1/+1
            grant_keyword rush to $self
    evolve:
        select self:hand Choose(1)
        discard $selected
        draw 2
```
**真实效果**
进化后身材为标准 5/3；保留「受到的伤害如果为 2 以上，则转变为 1」光环；进化时舍弃 1 张自己的手牌，并抽取 2 张卡牌。
**原文描述**
进化后 5/3：这个从者受到的伤害如果为2以上，则会转变为1。
进化时 舍弃1张自己的手牌。抽取2张卡片。
**结论**
通过

---

### 124241030 《炙燃之炎·玛尔斯》
**PyAST**
```
card 124241030 "炙燃之炎·玛尔斯" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    keywords: [bane, free_evolve]
```
**真实效果**
进化后身材为标准 4/5；保留必杀；缺少进化时条件满足（牌堆士兵从者卡 20 张以上）召唤 1 个「炎将的双枪」到战场上的效果。
**原文描述**
进化后 4/5：必杀
进化时 如果自己牌堆中的士兵从者卡张数为20以上，则会召唤1个炎将的双枪到战场上。
**结论**
错误（卡池缺口）：衍生卡「炎将的双枪」尚未在 pack.json 中收录，进化时召唤该卡的效果暂缺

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
    evolve:
        grant_ability to self:leader unique="124341010_leader":
            on_deck_to_hand turn=Self on(self:hand<Card> All):
                deal 1 damage to opponent:board<Follower> Random(1)
                buff self:hand<Follower> Random(1) +1/+1
```
**真实效果**
进化后身材为标准 6/6；进化时给予己方主战者不可叠加的能力「己方回合中，每当有卡牌从牌堆加入手牌时，随机给予 1 个敌方随从 1 点伤害，并随机给予 1 张己方手牌中的随从卡 +1/+1」。
**原文描述**
进化后 6/6：进化时 这场对战中，给予自己的主战者「自己的回合中，每当有卡片由自己的牌堆增加到手牌中时，随机给予1个敌方的从者1点伤害。此行动将进行X次。随机给予1张自己手牌中的从者卡+X/+X效果。X为增加的卡片张数」效果。主战者无法重复叠加此效果。
**结论**
错误（引擎缺口）：主战者能力中 on_deck_to_hand 逐张触发，无法获取单次从牌堆加入手牌的卡片张数 X，导致「随机给予 1 张手牌随从 +X/+X」在一次抽多张牌时会被拆分为多次随机 +1/+1

---

### 124241020 《天下大盗贼·治右卫门》
**PyAST**
```
card 124241020 "天下大盗贼·治右卫门" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        add_to_hand 1 #900214050
        reduce_cost self:hand<Card> All where base_card_id==900211290 by 1
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCardId == 900211290) >= 3:
            grant_ability to self:leader:
                on_play on(self:hand<Card> All where base_card_id==900211290):
                    deal 2 damage to opponent:board<Follower> All
                    deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 6/6；无进化后效果。
**原文描述**
进化后 6/6：(无效果)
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
进化后身材为标准 3/3；保留守护，以及进入战场/离开战场能力。
**原文描述**
进化后 3/3：与进化前能力相同。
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
    evolve:
        select self:hand Random(3)
        discard $selected
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为标准 5/5；进化时随机舍弃 3 张自己的手牌，并给予 1 个敌方随从 5 点伤害。
**原文描述**
进化后 5/5：进化时 随机舍弃3张自己的手牌。给予1个敌方的从者5点伤害。
**结论**
通过

---

### 124721020 《天马骑兵》
**PyAST**
```
card 124721020 "天马骑兵" (Follower, clan=主教, cost=4, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=3):
    crystallize #124721020 (cost=2):
        countdown(2)
        last_words:
            summon 1 #124721020
    keywords: [ward]
    evolve:
        summon 1 #900711030
        evolve $created
```
**真实效果**
进化后身材为非标准 4/4；保留守护；进化时召唤 1 只贝卡萨斯（#900711030）到战场上，并使其进化。
**原文描述**
进化后 4/4：守护
进化时 召唤1只贝卡萨斯到战场上，并使其进化。
**结论**
通过

---

### 124231010 《斑豹格斗家》
**PyAST**
```
card 124231010 "斑豹格斗家" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=2):
    keywords: [rush]
    strike:
        draw 1
        counter pp by 1
    on_evolve on($self):
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后身材为标准 5/5；进化时获得「1 回合中可进行 2 次攻击」；保留攻击时抽 1 张牌并回复 1 点 PP 的能力。
**原文描述**
进化后 5/5：1回合中可进行2次攻击。
攻击时 抽取1张卡片。回复自己的PP 1点。
**结论**
通过

---

### 124511020 《骨鞭死灵法师》
**PyAST**
```
card 124511020 "骨鞭死灵法师" (Follower, clan=死灵术士, cost=4, atk=2, life=3, rarity=1):
    fanfare:
        reanimate(3)
    evolve:
        reanimate(3)
```
**真实效果**
进化后身材为标准 4/5；进化时发动亡者召还 3。
**原文描述**
进化后 4/5：进化时 亡者召还 3
**结论**
通过

---

### 124011020 《劫火巨人》
**PyAST**
```
card 124011020 "劫火巨人" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        deal 3 damage to opponent:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
进化后身材为标准 5/6；进化时给予 1 个敌方随从 5 点伤害。
**原文描述**
进化后 5/6：进化时 给予1个敌方的从者5点伤害。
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 6/6；保留「每当敌方随从被破坏时，使自己战场上的蓄积 +1」；进化时给予 1 个敌方随从 4 点伤害，并给予敌方主战者 2 点伤害。
**原文描述**
进化后 6/6：每当敌方的从者被破坏时，使自己战场上的蓄积 +1。
进化时 给予1个敌方的从者4点伤害，并给予敌方的主战者2点伤害。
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
进化后身材为标准 8/8；保留操纵、操纵时与脱离操纵变身相关能力。
**原文描述**
进化后 8/8：与进化前能力相同。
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
进化后身材为标准 8/5；无进化后效果。
**原文描述**
进化后 8/5：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        spellboost self:hand All by 1
```
**真实效果**
进化后身材为标准 3/5；进化时给予 1 个敌方随从 3 点伤害，并发动 1 次魔力增幅。
**原文描述**
进化后 3/5：进化时 给予1个敌方的从者3点伤害。发动1次魔力增幅。
**结论**
通过

---

### 124731010 《旋镖修女》
**PyAST**
```
card 124731010 "旋镖修女" (Follower, clan=主教, cost=5, atk=6, life=4, evolved_attack=6, evolved_life=4, rarity=3):
    fanfare:
        repeat 5 times:
            if prop:Attack($self) > 0:
                select opponent:board<Follower> Choose(1) where prop:Life <= prop:Attack($self)
                banish $selected
                buff $self 0/-1
    evolve:
        set_stats $self to 6/4
```
**真实效果**
进化后身材为非标准 6/4；进化时使自身的攻击力/生命值转变为 6/4。
**原文描述**
进化后 6/4：进化时 使这个从者的攻击力/生命值转变为6/4。
**结论**
通过

---

### 124441030 《黑白乱舞·诺尔与卜朗》
**PyAST**
```
card 124441030 "黑白乱舞·诺尔与卜朗" (Follower, clan=龙族, cost=5, atk=4, life=4, evolved_attack=4, evolved_life=4, rarity=4):
    on_discard on($self):
        summon 1 #124441030
        set_stats $created to 1/1
    keywords: [cannot_evolve_with_ep, storm]
    turn_end turn=Self:
        if ctr:max_pp >= 10:
            evolve $self
    on_evolve on($self):
        grant_keyword ward to $self
        grant_keyword cannot_destroy to $self
    aura if $self is Evolved:
        damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
进化后身材为非标准 4/4；进化时获得守护与无法被能力破坏；进化后拥有「因能力所受到的伤害转变为 0」光环。
**原文描述**
进化后 4/4：守护
使因能力所受到的伤害转变为0。无法被能力破坏。（攻击所给予的伤害可以破坏这个从者）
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
进化后身材为标准 5/5；保留疾驰，以及攻击时给予敌方全体随从 2 点伤害的能力。
**原文描述**
进化后 5/5：与进化前能力相同。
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
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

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
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(2)
        banish $selected
```
**真实效果**
进化后身材为标准 8/8；保留回合结束时给予敌方主战者伤害的能力；进化时使 2 个敌方随从消失。
**原文描述**
进化后 8/8：自己的回合结束时，给予敌方的主战者X点伤害。X为「本回合中消失的战场上的卡片或自己的手牌之合计张数」。
进化时 使2个敌方的从者消失。
**结论**
通过

---

### 124441020 《秘汤之山脉龙》
**PyAST**
```
card 124441020 "秘汤之山脉龙" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=4):
    keywords: [rush]
    on_buff on($self):
        draw 1
    fanfare:
        summon 1 #900443030
```
**真实效果**
进化后身材为标准 7/7；保留突进，以及「当自身攻击力或生命值因能力获得增益时，抽取 1 张卡牌」能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为标准 6/7；无进化后效果。
**原文描述**
进化后 6/7：(无效果)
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
进化后身材为标准 7/7；无进化后效果。
**原文描述**
进化后 7/7：(无效果)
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
    evolve:
        summon 1 #119711030
```
**真实效果**
进化后身材为标准 5/5；保留守护；进化时召唤 1 个跃剑月兔妖（#119711030）到战场上。
**原文描述**
进化后 5/5：守护
进化时 召唤1个跃剑月兔妖到战场上。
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
    evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        gain_earth_sigil 2
```
**真实效果**
进化后身材为标准 7/7；进化时破坏 1 个敌方随从，并使自己战场上的蓄积 +2。
**原文描述**
进化后 7/7：进化时 破坏1个敌方的从者。使自己战场上的蓄积 +2。
**结论**
通过

---

### 124631020 《恶魔保镖》
**PyAST**
```
card 124631020 "恶魔保镖" (Follower, clan=吸血鬼, cost=6, atk=3, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        summon 1 #102611020
        summon 1 #900611160
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve self:board<Follower> All where (base_card_id==900641290 or base_card_id==900611160)
```
**真实效果**
进化后身材为标准 5/7；保留守护。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 6/7；保留守护，以及谢幕曲：回复己方主战者 3 点生命值。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 6/10；保留守护、无法被能力破坏/消失与「因能力所受到的伤害转变为 0」光环。
**原文描述**
进化后 6/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为标准 7/9；保留守护，以及离场时随机给予 1 个敌方随从 3 点伤害的能力。
**原文描述**
进化后 7/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124211030 《拙速的斧战士》
**PyAST**
```
card 124211030 "拙速的斧战士" (Follower, clan=皇家护卫, cost=7, atk=7, life=7, rarity=1):
    keywords: [rush]
    on_destroy on(opponent:board<Follower> All):
        buff $self +2/+2
```
**真实效果**
进化后身材为标准 9/9；保留突进，以及「每当敌方随从被破坏时，自身获得 +2/+2」能力。
**原文描述**
进化后 9/9：与进化前能力相同。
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
进化后身材为标准 8/8；无进化后效果。
**原文描述**
进化后 8/8：(无效果)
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
进化后身材为标准 3/3；无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 124231020 《贵族盾兵》
**PyAST**
```
card 124231020 "贵族盾兵" (Follower, clan=皇家护卫, cost=7, atk=6, life=5, rarity=3):
    accelerate #124231020 (cost=2):
        on_play:
            summon 1 #900211020
            add_to_hand 1 #900214050
    keywords: [ward]
    fanfare:
        summon 1 #101231040
    last_words:
        summon 1 #900211060
```
**真实效果**
进化后身材为标准 8/7；保留守护，以及谢幕曲：召唤 1 个神盾卫士（#900211060）到战场上。
**原文描述**
进化后 8/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 7/7；保留突进，以及交战时使交战的敌方随从消失的能力。
**原文描述**
进化后 7/7：与进化前能力相同。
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
进化后身材为标准 8/8；保留疾驰。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 124431010 《冰蚀之龙》
**PyAST**
```
card 124431010 "冰蚀之龙" (Follower, clan=龙族, cost=8, atk=7, life=7, rarity=3):
    keywords: [ward]
    fanfare:
        debuff self:board<Follower> other All -7/-7
        debuff opponent:board<Follower> All -7/-7
        gain_max_pp 1
```
**真实效果**
进化后身材为标准 9/9；保留守护。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为标准 9/9；无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 124211020 《暴狂士兵》
**PyAST**
```
card 124211020 "暴狂士兵" (Follower, clan=皇家护卫, cost=9, atk=6, life=9, rarity=1):
    accelerate #124211020 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 6 damage to $selected
    keywords: [storm]
```
**真实效果**
进化后身材为标准 8/11；保留疾驰。
**原文描述**
进化后 8/11：与进化前能力相同。
**结论**
通过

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
进化后身材为标准 12/12；保留潜行，以及回合结束与敌方使用随从时的变身能力。
**原文描述**
进化后 12/12：与进化前能力相同。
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
进化后身材为标准 10/6；保留突进，以及谢幕曲：给予敌方主战者 4 点伤害。
**原文描述**
进化后 10/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过
