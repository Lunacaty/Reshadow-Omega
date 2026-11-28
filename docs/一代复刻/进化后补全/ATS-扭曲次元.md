# ATS 扭曲次元 · 进化后效果补全与审阅

> 进度：89 / 89（通过 86 / 错误 3 / 悬置 0）

---

### 111711010 《神殿的风熊》
**PyAST**
```
card 111711010 "神殿的风熊" (Follower, clan=主教, cost=1, atk=0, life=2, rarity=1):
    choice: #101713020
    choice: #100713010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==101713020 or base_card_id==100713010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后身材为标准 +2/+2（2/4），无进化后效果。
**原文描述**
进化后 2/4：(无效果)
**结论**
通过

---

### 111111030 《树艺师·莱拉》
**PyAST**
```
card 111111030 "树艺师·莱拉" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff self:board<Follower> other All +1/+1
        else:
            select self:board<Follower> other Choose(1) where prop:Attack >= 4
            buff $selected +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 111741030 《乐园的圣兽》
**PyAST**
```
card 111741030 "乐园的圣兽" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=4):
    turn_end turn=Self:
        spawn 1 #111741030 to Deck
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where prop:Cost <= 1
    evolve:
        grant_ability to self:leader unique="111741030_leader":
            turn_end turn=Self:
                buff self:board<Follower> All where prop:Cost <= 1 +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/4）。保留进化前的「自己的回合结束时，将1张乐园的圣兽放入牌堆」。进化时：给予自己的主战者「自己的回合结束时，给予全部自己费用为1以下的随从+1/+0效果」（不可重复叠加）。
**原文描述**
进化后 3/4：自己的回合结束时，增加1张乐园的圣兽卡牌到牌堆中。
进化时 这场对战中，给予自己的主战者「自己的回合结束时，给予全部自己费用为1以下的随从+1/+0效果」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 111721020 《圣洁枪手·珂蕾特》
**PyAST**
```
card 111721020 "圣洁枪手·珂蕾特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #102714040
            option 2:
                select opponent:board<Follower> +leader Random(1)
                deal 1 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111011030 《香料天使·蕾兹》
**PyAST**
```
card 111011030 "香料天使·蕾兹" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111711030 《邪恶的月兔妖》
**PyAST**
```
card 111711030 "邪恶的月兔妖" (Follower, clan=主教, cost=2, atk=0, life=2, rarity=1):
    keywords: [bane]
```
**真实效果**
进化后身材为标准 +2/+2（2/4），继承进化前关键词「必杀（毁灭）」。
**原文描述**
进化后 2/4：与进化前能力相同。
**结论**
通过

---

### 111821010 《傀儡男孩》
**PyAST**
```
card 111821010 "傀儡男孩" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    last_words if is Evolved:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化后获得「谢幕曲：增加1张悬丝傀儡（#900811050）到手牌中」。
**原文描述**
进化后 4/4：谢幕曲 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 111411020 《侮蔑的狂信者》
**PyAST**
```
card 111411020 "侮蔑的狂信者" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:board<Follower> other Random(1)
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111511010 《骸骨犎牛》
**PyAST**
```
card 111511010 "骸骨犎牛" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            grant_ability to $self:
                last_words:
                    summon 2 #900511010
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111121020 《读心少女·米榭儿》
**PyAST**
```
card 111121020 "读心少女·米榭儿" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    strike:
        if not is CurrentAttackHitLeader($trigger):
            set_stats $opposing to 0/_ [dur=UntilEndOfOpponentTurn]
            set_stats $self to 0/_ [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前「攻击时：如果对随从进行攻击，则使目标随从攻击力到敌方回合结束为止变为0，并使自身攻击力到本回合结束为止变为0」。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 111231010 《夜月之刃·里欧德》
**PyAST**
```
card 111231010 "夜月之刃·里欧德" (Follower, clan=皇家护卫, cost=2, atk=1, life=3, rarity=3):
    keywords: [ambush]
```
**真实效果**
进化后身材为标准 +2/+2（3/5），继承进化前关键词「潜行」。缺少进化时增加「隐伏天诛」到手牌中的效果。
**原文描述**
进化后 3/5：潜行 
进化时 增加1张隐伏天诛卡牌到手牌中。
**结论**
错误（缺失衍生卡）：衍生卡「隐伏天诛」尚未在 pack.json 中收录，进化时增加该卡的效果暂缺

---

### 111531010 《禁断之腕·尼古拉》
**PyAST**
```
card 111531010 "禁断之腕·尼古拉" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if prop:Attack($self) >= 4:
            add_to_hand 1 #900534020
            set_stats $self to 1/_
    last_words:
        add_to_hand 1 #111531010
        buff self:hand<Follower> All where base_card_id==111531010 +prop:Attack($self)/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/3），继承进化前谢幕曲「增加1张禁断之腕·尼古拉到手牌中，并给予+X/+0（X为被破坏时的攻击力）」。
**原文描述**
进化后 3/3：谢幕曲 增加1张禁断之腕·尼古拉卡牌到手牌中，并给予+X/+0效果。X为「被破坏当前的攻击力值」。
**结论**
通过

---

### 111311010 《灵兔法师》
**PyAST**
```
card 111311010 "灵兔法师" (Follower, clan=巫师, cost=2, atk=3, life=1, rarity=1):
    fanfare:
        if count(self:board<Amulet> All where has trait 土之印) == 0:
            summon 1 #900312010
```
**真实效果**
进化后身材为标准 +2/+2（5/3），无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 111631010 《片翼恶魔·圮尤菈》
**PyAST**
```
card 111631010 "片翼恶魔·圮尤菈" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +1/+0
    evolve:
        buff self:hand<Follower> All where has clan 吸血鬼 +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时：给予手牌中的全部吸血鬼随从卡+1/+0效果。
**原文描述**
进化后 4/4：进化时 给予手牌中的全部暗夜伯爵随从卡+1/+0效果。
**结论**
通过

---

### 111031010 《圣剑天使·艾菲梅拉》
**PyAST**
```
card 111031010 "圣剑天使·艾菲梅拉" (Follower, clan=中立, cost=2, atk=3, life=1, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) == 0:
            grant_keyword rush to $self
    evolve:
        if count(self:board<Follower> other All) == 0:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（5/3）。进化时：如果自己的战场上没有其他随从，则获得+2/+2效果。
**原文描述**
进化后 5/3：进化时 如果自己的战场上没有其他随从，则会获得+2/+2效果。
**结论**
通过

---

### 111111010 《无戮的狂信者》
**PyAST**
```
card 111111010 "无戮的狂信者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    last_words:
        debuff opponent:board<Follower> Random(1) -2/-0
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前谢幕曲「随机给予1个敌方随从-2/-0效果」。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 111211030 《魔法商贩·艾尔涅丝塔》
**PyAST**
```
card 111211030 "魔法商贩·艾尔涅丝塔" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111521010 《尸巫骑士》
**PyAST**
```
card 111521010 "尸巫骑士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    choice: #900531010 if ctr:pp >= 6
    choice: #900531020 if ctr:pp >= 6
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            select self:hand<Card> Choose(1) where (base_card_id==900531010 or base_card_id==900531020)
            move $selected to Board
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111611040 《恶魔侵略者》
**PyAST**
```
card 111611040 "恶魔侵略者" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            if is Vengeance(self:leader):
                buff $self +5/+5
            else:
                buff $self +4/+4
```
**真实效果**
进化后身材为标准 +2/+2（3/5），继承进化前关键词「守护」。
**原文描述**
进化后 3/5：守护
**结论**
通过

---

### 111341030 《巨锤术师·吉奥斯》
**PyAST**
```
card 111341030 "巨锤术师·吉奥斯" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=4, evolved_attack=1, evolved_life=1):
    keywords: [bane]
    evolve:
        tutor self:deck<Spell> Random(1) where (has clan 巫师 and not has state HasOnSpellboost)
        if count($created) > 0:
            reveal $created
            buff $self +prop:BaseCost($created)/+prop:BaseCost($created)
```
**真实效果**
进化后非标准身材（1/1），继承关键词「必杀（毁灭）」。进化时：随机将1张没有魔力增幅效果的巫师法术卡从自己牌堆抽取到手牌中并公开，获得+X/+X（X为该法术卡的原始费用值）。
**原文描述**
进化后 1/1：毁灭 
进化时 随机将1张没有魔力增幅 效果的巫师法术卡公开，并由自己的牌堆抽取到手牌中。获得+X/+X效果。X为「该法术卡的原始费用值」。
**结论**
通过

---

### 111631020 《狼人狂战士》
**PyAST**
```
card 111631020 "狼人狂战士" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    last_words:
        if prop:Attack($self) >= 4:
            add_to_hand 1 #104633010
            set_cost self:hand<Amulet> All where base_card_id==104633010 to 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前谢幕曲「如果被破坏时的攻击力为4以上，则增加1张血红之月到手牌中并使其费用变为1」。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 111241020 《白翼战神·埃忒耳》
**PyAST**
```
card 111241020 "白翼战神·埃忒耳" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Hand where (has clan 皇室护卫 and prop:Cost <= ctr:max_pp + 1)
    evolve:
        buff self:board<Follower> other All +0/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。进化时：给予全部自己的其他随从+0/+1效果。
**原文描述**
进化后 4/5：进化时 给予全部自己的其他随从+0/+1效果。
**结论**
通过

---

### 111011010 《酒馆老板》
**PyAST**
```
card 111011010 "酒馆老板" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if prop:Life(self:leader) < prop:Life(opponent:leader):
            deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 111111020 《疯狂的黑暗精灵》
**PyAST**
```
card 111111020 "疯狂的黑暗精灵" (Follower, clan=精灵, cost=3, atk=4, life=1, rarity=1):
    keywords: [rush]
    strike:
        add_to_hand 1 #900111010
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
进化后身材为标准 +2/+2（6/3），继承进化前「突进」与「攻击时：增加1张妖精到手牌中」。
**原文描述**
进化后 6/3：突进 
攻击时 增加1张妖精卡牌到手牌中。
**结论**
通过

---

### 111331010 《天外之花·爱莲娜》
**PyAST**
```
card 111331010 "天外之花·爱莲娜" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        select self:hand<Card> Choose(1) where (has state HasOnSpellboost and ctr:spellboost < 3)
        spellboost $selected by 3
    evolve:
        add_to_hand 1 #900334070
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：增加1张绚丽的术式（#900334070）到手牌中。
**原文描述**
进化后 5/5：进化时 增加1张绚丽的术式卡牌到手牌中。
**结论**
通过

---

### 111731010 《均衡之光·马龙》
**PyAST**
```
card 111731010 "均衡之光·马龙" (Follower, clan=主教, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900734030
        add_to_hand 1 #900734030 [owner=Opponent]
    strike if is Evolved:
        recover_pp 1
    evolve:
        add_to_hand 1 #900734030
        add_to_hand 1 #900734030 [owner=Opponent]
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化后获得「攻击时：回复自己1点能量」。进化时：双方各增加1张纪律的圣痕（#900734030）到手牌中。
**原文描述**
进化后 5/5：攻击时 回复自己的能量 1点。
进化时 双方各增加1张纪律的圣痕卡牌到手牌中。
**结论**
通过

---

### 111421030 《灵龙公主》
**PyAST**
```
card 111421030 "灵龙公主" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=2):
    aura:
        damage_modifier TakenDelta amount=1 mask=All reduce on $self
    fanfare:
        add_to_hand 1 #900441070
```
**真实效果**
进化后身材为标准 +2/+2（4/4），继承进化前常驻效果「这个随从受到的伤害-1」。
**原文描述**
进化后 4/4：这个随从受到的伤害-1。
**结论**
通过

---

### 111311030 《马纳历亚创作家·琪可》
**PyAST**
```
card 111311030 "马纳历亚创作家·琪可" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1, evolved_attack=3, evolved_life=2):
    last_words:
        if is Evolved:
            add_to_hand 1 #900311070
        else:
            add_to_hand 1 #900311060
```
**真实效果**
进化后非标准身材（3/2）。进化后谢幕曲替换为「增加1张马纳历亚秘术（#900311070）到手牌中」。
**原文描述**
进化后 3/2：谢幕曲 增加1张马纳历亚秘术卡牌到手牌中。
**结论**
通过

---

### 111611010 《佛尔佛尔》
**PyAST**
```
card 111611010 "佛尔佛尔" (Follower, clan=吸血鬼, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        select self:hand<Follower> Choose(1) where has clan 吸血鬼
        buff $selected +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 111221020 《武器商贩·伊尔米斯娜》
**PyAST**
```
card 111221020 "武器商贩·伊尔米斯娜" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Spell> Random(1)
            option 2:
                tutor self:deck<Amulet> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 111341010 《沉睡的灾祸巨兽》
**PyAST**
```
card 111341010 "沉睡的灾祸巨兽" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(8)]:
        pay earth_sigil(1):
            buff $self +2/+0
        if ctr:pp_at_play >= 8:
            deal prop:Attack($self) damage to opponent:board<Follower> All
            deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/5），继承进化前关键词「守护」。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 111411030 《正义的龙骑士》
**PyAST**
```
card 111411030 "正义的龙骑士" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    choice: #101414010
    choice: #900411020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==101414010 or base_card_id==900414010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 111821020 《机动二轮天使》
**PyAST**
```
card 111821020 "机动二轮天使" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        spawn 1 #900811030 to Deck
        spawn 1 #900811010 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 111521020 《南瓜头·克里斯》
**PyAST**
```
card 111521020 "南瓜头·克里斯" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=2):
    last_words turn=Self:
        summon 1 #900511020
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前谢幕曲「如果这个回合是自己的回合，则召唤1个怨灵到战场上」。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 111811030 《人偶之主·薇奥拉》
**PyAST**
```
card 111811030 "人偶之主·薇奥拉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        buff $trigger +0/+2
    evolve:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前「每当悬丝傀儡进入自己战场时给予其+0/+2」。进化时：增加1张悬丝傀儡（#900811050）到手牌中。
**原文描述**
进化后 5/5：每当悬丝傀儡进入自己的战场时，给予该随从+0/+2效果。
进化时 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 111211010 《战犬》
**PyAST**
```
card 111211010 "战犬" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 111831030 《肃清的英雄·梅希亚》
**PyAST**
```
card 111831030 "肃清的英雄·梅希亚" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=3):
    keywords: [cannot_attack_leaders]
    fanfare:
        draw 1
    on_evolve on($self):
        remove_keyword cannot_attack_leaders from $self
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。进化时移除「无法攻击敌方主战者（cannot_attack_leaders）」限制。缺少进化时增加「肃清的一刀」到手牌中的效果。
**原文描述**
进化后 4/5：（可以对敌方的主战者进行攻击）
进化时 增加1张肃清的一刀卡牌到手牌中。
**结论**
错误（缺失衍生卡）：衍生卡「肃清的一刀」尚未在 pack.json 中收录，进化时增加该卡的效果暂缺（已补全进化后解除 cannot_attack_leaders）

---

### 111431020 《安妮萝洁》
**PyAST**
```
card 111431020 "安妮萝洁" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if overflow:
            deal 1 damage to opponent:board<Follower> Choose(1)
    evolve:
        gain_max_pp 1
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。进化时：使自己的能量最大值+1。
**原文描述**
进化后 4/5：进化时 使自己的能量最大值+1。
**结论**
通过

---

### 111731020 《赛克美特》
**PyAST**
```
card 111731020 "赛克美特" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=3):
    turn_end turn=Self:
        if is Evolved:
            deal 2 damage to any:board<Follower> other All
        else:
            deal 1 damage to any:board<Follower> other All
    turn_end turn=Opponent:
        if is Evolved:
            buff any:board<Follower> other All +0/+2
        else:
            buff any:board<Follower> other All +0/+1
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。进化后自己的回合结束时给予其他随从全体2点伤害，敌方的回合结束时给予其他随从全体+0/+2效果。
**原文描述**
进化后 4/5：自己的回合结束时，给予其他的随从全体2点伤害。
敌方的回合结束时，给予其他的随从全体+0/+2效果。
**结论**
通过

---

### 111321020 《马纳历亚见习教师·帕丝卡尔》
**PyAST**
```
card 111321020 "马纳历亚见习教师·帕丝卡尔" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #109324010
    evolve:
        select self:hand<Card> Choose(1) where has trait 马纳历亚
        reduce_cost $selected by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：选择自己手牌中1张马纳历亚卡牌使其费用-1。
**原文描述**
进化后 5/5：进化时 使1张手牌中的马纳历亚卡牌费用-1。
**结论**
通过

---

### 111831010 《人偶支配者·历亚姆》
**PyAST**
```
card 111831010 "人偶支配者·历亚姆" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        add_to_hand 1 #900811050
    evolve:
        add_to_hand 1 #108831010
        reduce_cost $created by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。进化时：增加1张屠戮人偶·枷薇（#108831010）到手牌中，并使其费用-1。
**原文描述**
进化后 5/6：进化时 增加1张屠戮人偶·枷薇卡牌到手牌中，并使其费用-1。
**结论**
通过

---

### 111611020 《狂欲的狂信者》
**PyAST**
```
card 111611020 "狂欲的狂信者" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        deal 1 damage to self:leader
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 111011020 《高等附魔师》
**PyAST**
```
card 111011020 "高等附魔师" (Follower, clan=中立, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        add_to_hand 1 #101014010
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 111131020 《猛毒公主·莉柯瑞丝》
**PyAST**
```
card 111131020 "猛毒公主·莉柯瑞丝" (Follower, clan=精灵, cost=4, atk=1, life=3, rarity=3):
    keywords: [bane]
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword bane to $selected
    evolve:
        buff self:board<Follower> All where with bane +0/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/5），继承关键词「必杀（毁灭）」。进化时：给予全部自己拥有必杀效果的随从+0/+1效果。
**原文描述**
进化后 3/5：毁灭 
进化时 给予全部自己拥有毁灭 效果的随从+0/+1效果。
**结论**
通过

---

### 111211020 《强夺的狂信者》
**PyAST**
```
card 111211020 "强夺的狂信者" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    keywords: [rush]
    strike:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900214010
            option 2:
                add_to_hand 1 #900214020
            option 3:
                add_to_hand 1 #900214030
            option 4:
                add_to_hand 1 #900214040
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前「突进」与「攻击时随机增加1张财宝卡到手牌中」。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 111511020 《沉默的狂信者》
**PyAST**
```
card 111511020 "沉默的狂信者" (Follower, clan=死灵术士, cost=4, atk=2, life=4, rarity=1):
    keywords: [bane]
```
**真实效果**
进化后身材为标准 +2/+2（4/6），继承进化前关键词「必杀（毁灭）」。
**原文描述**
进化后 4/6：与进化前能力相同。
**结论**
通过

---

### 111641010 《狄亚波罗斯·究极》
**PyAST**
```
card 111641010 "狄亚波罗斯·究极" (Follower, clan=吸血鬼, cost=4, atk=4, life=2, rarity=4):
    keywords: [rush, cannot_destroy]
    fanfare:
        buff $self +0/+ctr:wrath
```
**真实效果**
进化后身材为标准 +2/+2（6/4），继承进化前关键词「突进」与「卡牌的能力无法破坏这个随从（cannot_destroy）」。
**原文描述**
进化后 6/4：突进 
卡牌的能力无法破坏这个随从。（攻击所给予的伤害与能力所给予的伤害可以破坏这个随从）
**结论**
通过

---

### 111411010 《食岩龙蜥》
**PyAST**
```
card 111411010 "食岩龙蜥" (Follower, clan=龙族, cost=4, atk=2, life=5, rarity=1):
    keywords: [ward]
    evolve:
        if overflow:
            buff $self +3/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/7），继承关键词「守护」。进化时：如果觉醒状态已发动，则获得+3/+0效果。
**原文描述**
进化后 4/7：守护 
进化时 如果觉醒 状态已发动，则会获得+3/+0效果。
**结论**
通过

---

### 111541010 《深渊君主·婕贝特》
**PyAST**
```
card 111541010 "深渊君主·婕贝特" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=4, evolved_attack=4, evolved_life=4):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            repeat 3 times:
                modes Random(pick=1):
                    option 1:
                        summon 1 #900544030
                    option 2:
                        summon 1 #900544040
                    option 3:
                        summon 1 #900544050
                    option 4:
                        summon 1 #900544060
                    option 5:
                        summon 1 #900544070
        else:
            if ctr:pp_at_play >= 7:
                modes Random(pick=1):
                    option 1:
                        summon 1 #900544030
                    option 2:
                        summon 1 #900544040
                    option 3:
                        summon 1 #900544050
                    option 4:
                        summon 1 #900544060
                    option 5:
                        summon 1 #900544070
    evolve:
        modes Random(pick=1):
            option 1:
                summon 1 #900544030
            option 2:
                summon 1 #900544040
            option 3:
                summon 1 #900544050
            option 4:
                summon 1 #900544060
            option 5:
                summon 1 #900544070
```
**真实效果**
进化后非标准身材（4/4）。进化时：从5种虫系衍生随从（#900544030~#900544070）中随机召唤1个到战场上。
**原文描述**
进化后 4/4：进化时 由绝对速度的甲虫、绝对灭亡的毒蜂、绝对守护的魔蝎、绝对利刃的螳螂、绝对潜伏的怪蝶之中，随机召唤1个到战场上。
**结论**
通过

---

### 111711020 《安息的狂信者》
**PyAST**
```
card 111711020 "安息的狂信者" (Follower, clan=主教, cost=4, atk=0, life=1, rarity=1):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            destroy opponent:board<Follower> All where prop:Life <= 2
```
**真实效果**
进化后身材为标准 +2/+2（2/3），继承进化前「自己的回合结束时，如果这个随从为未攻击状态，则破坏全部生命值为2以下的敌方随从」。
**原文描述**
进化后 2/3：与进化前能力相同。
**结论**
通过

---

### 111141010 《永恒的辉石·宝石兽》
**PyAST**
```
card 111141010 "永恒的辉石·宝石兽" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=4):
    accelerate #111141010 (cost=2):
        on_play:
            draw 1
            spawn 1 #900144050 to Deck
    fanfare:
        spawn 4 #900144050 to Deck
    evolve:
        restore 2 life to self:leader
        recover_pp 2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时：回复自己的主战者2点生命值，并回复自己2点能量。
**原文描述**
进化后 4/4：进化时 回复自己的主战者2点生命值。回复自己的能量 2点。
**结论**
通过

---

### 111441010 《翔天龙人》
**PyAST**
```
card 111441010 "翔天龙人" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        if not overflow:
            silence $self
    on_play zone=Deck on(self:hand<Card> All where prop:BaseCost >= 7):
        if count(self:hand<Card> history=PlayedThisMatch All where prop:BaseCost >= 7) >= 4:
            invoke_self
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前关键词「疾驰」（未觉醒时入场曲会失去）。
**原文描述**
进化后 5/5：疾驰
**结论**
通过

---

### 111331020 《小可爱★莫妮卡》
**PyAST**
```
card 111331020 "小可爱★莫妮卡" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        summon 1 #900331050
    evolve:
        select opponent:board<Follower> Choose(1)
        deal count(self:board<Follower> All) damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化时：给予1个敌方随从与自己战场上的随从数等量的伤害。
**原文描述**
进化后 5/5：进化时 给予1个敌方的随从与「自己战场上的随从数」等量的伤害。
**结论**
通过

---

### 111441030 《特拉洛克》
**PyAST**
```
card 111441030 "特拉洛克" (Follower, clan=龙族, cost=4, atk=5, life=3, rarity=4):
    evolve:
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
        grant_ability to self:leader unique="111441030_leader":
            on_attack on(self:board<Follower> All):
                if ctr:pp >= 3:
                    spend_pp 3
                    deal 1 damage to opponent:board<Follower> All
                    deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/5）。进化时：给予敌方主战者与敌方随从全体1点伤害；并给予自己的主战者「自己的随从进行攻击时，如果自己的剩余能量为3以上，则消费3点能量并给予敌方主战者与敌方随从全体1点伤害」（不可重复叠加）。
**原文描述**
进化后 7/5：进化时 给予敌方的主战者与敌方的随从全体1点伤害。这场对战中，给予自己的主战者「自己的随从进行攻击时，如果自己的剩余能量为3以上，则会消费自己的能量 3点，并给予敌方的主战者与敌方的随从全体1点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 111131030 《狐耳姊妹·莉娜与列娜》
**PyAST**
```
card 111131030 "狐耳姊妹·莉娜与列娜" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=3, evolved_attack=2, evolved_life=4):
    keywords: [storm]
    fanfare:
        if ctr:combo >= 3:
            evolve $self
    aura if is Evolved:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后非标准身材（2/4），继承关键词「疾驰」。进化后常驻获得「1回合中可进行2次攻击（max_attacks_per_turn(2)）」。
**原文描述**
进化后 2/4：疾驰 
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 111641030 《狂暴司令·萝拉》
**PyAST**
```
card 111641030 "狂暴司令·萝拉" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            if prop:TurnIndex(self:leader) >= 10:
                grant_keyword storm to self:hand<Follower> All where has clan 吸血鬼
            else:
                select self:hand<Follower> Choose(1) where has clan 吸血鬼
                grant_keyword storm to $selected
    aura if is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/5）。进化后常驻获得关键词「疾驰」。
**原文描述**
进化后 5/5：疾驰
**结论**
通过

---

### 111121010 《森之战士》
**PyAST**
```
card 111121010 "森之战士" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=2):
    on_buff:
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（6/7），继承进化前「这个随从的攻击力或生命值因能力获得+效果时，给予敌方随从全体2点伤害」。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 111811020 《破坏的狂信者》
**PyAST**
```
card 111811020 "破坏的狂信者" (Follower, clan=复仇者, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            summon 1 #900811030
```
**真实效果**
进化后身材为标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 111131010 《兽人战士·赛德斯》
**PyAST**
```
card 111131010 "兽人战士·赛德斯" (Follower, clan=精灵, cost=5, atk=3, life=7, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisTurn All) > 0:
            add_to_hand 1 #900134030
```
**真实效果**
进化后身材为标准 +2/+2（5/9），继承进化前「守护」与「自己的回合结束时若本回合已有自己随从被破坏，增加1张仁义的执行到手牌中」。
**原文描述**
进化后 5/9：与进化前能力相同。
**结论**
通过

---

### 111621020 《莎乐美》
**PyAST**
```
card 111621020 "莎乐美" (Follower, clan=吸血鬼, cost=5, atk=2, life=5, rarity=2):
    fanfare:
        counter X on $self = prop:Attack($self)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        restore ctr:X life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/7），无进化后效果。
**原文描述**
进化后 4/7：(无效果)
**结论**
通过

---

### 111321010 《人马萨满》
**PyAST**
```
card 111321010 "人马萨满" (Follower, clan=巫师, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+0
            grant_keyword rush to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 111841010 《远古双剑士·戴恩》
**PyAST**
```
card 111841010 "远古双剑士·戴恩" (Follower, clan=复仇者, cost=5, atk=3, life=5, rarity=4):
    keywords: [rush]
    fanfare:
        if sum:BaseCost (self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 20:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
        else:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/7），继承进化前关键词「突进」。
**原文描述**
进化后 5/7：突进
**结论**
通过

---

### 111421010 《不祥的紫龙》
**PyAST**
```
card 111421010 "不祥的紫龙" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=2):
    on_damaged on($self) if prop:Life($trigger) > 0:
        draw 2
```
**真实效果**
进化后身材为标准 +2/+2（6/6），继承进化前「如果这个随从受到伤害后仍未被破坏，则抽取2张卡牌」。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 111141020 《森之巫女·帕梅拉》
**PyAST**
```
card 111141020 "森之巫女·帕梅拉" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:combo >= 4:
            multiply_stats self:board<Follower> other All by 2/2
            lose_this_ability
```
**真实效果**
进化后身材为标准 +2/+2（6/7），继承进化前「自己的回合结束时若本回合使用卡牌数为4张以上，使全部自己其他随从攻防翻倍并失去此能力」。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 111341020 《小甜心★美杜莎》
**PyAST**
```
card 111341020 "小甜心★美杜莎" (Follower, clan=巫师, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        if ctr:spellboost >= 7:
            summon 1 #900641010
        else:
            repeat 1 + ctr:spellboost times:
                summon 1 #900611020
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 111621010 《誓约的魔人》
**PyAST**
```
card 111621010 "誓约的魔人" (Follower, clan=吸血鬼, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        draw 3
    last_words:
        deal 3 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（7/7），继承进化前谢幕曲「给予自己的主战者3点伤害」。
**原文描述**
进化后 7/7：谢幕曲 给予自己的主战者3点伤害。
**结论**
通过

---

### 111741010 《审判的圣女·莱娜》
**PyAST**
```
card 111741010 "审判的圣女·莱娜" (Follower, clan=主教, cost=6, atk=4, life=5, rarity=4, evolved_attack=4, evolved_life=5):
    fanfare:
        select self:board<Follower> other sort=Attack All where prop:Attack == minof prop:Attack (self:board<Follower> other All)
        buff $selected +1/+2
    evolve:
        if count(opponent:board<Follower> All) > 0:
            destroy opponent:board<Follower> All where prop:Attack == maxof prop:Attack (opponent:board<Follower> All)
```
**真实效果**
进化后非标准身材（4/5）。进化时：破坏攻击力最高的全部敌方随从。
**原文描述**
进化后 4/5：进化时 破坏攻击力最高的敌方随从（如果攻击力最高的随从为复数时，则会破坏全部对象随从）。
**结论**
通过

---

### 111041020 《异界统领者》
**PyAST**
```
card 111041020 "异界统领者" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #100011010
                add_to_hand 1 #100011020
            option 2:
                add_to_hand 1 #100111010
                add_to_hand 1 #100111020
            option 3:
                add_to_hand 1 #100211010
                add_to_hand 1 #100211020
        reduce_cost self:hand<Card> All where (base_card_id==100011010 or base_card_id==100011020 or base_card_id==100111010 or base_card_id==100111020 or base_card_id==100211010 or base_card_id==100211020) by 3
```
**真实效果**
进化后身材为标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 111441020 《愤怒的龙帝·乙姬》
**PyAST**
```
card 111441020 "愤怒的龙帝·乙姬" (Follower, clan=龙族, cost=7, atk=3, life=4, rarity=4):
    accelerate #111441020 (cost=2):
        on_play:
            summon 1 #900441080
    fanfare:
        repeat 5 times:
            summon 1 #900441080
```
**真实效果**
进化后身材为标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 111741020 《圣骑士·赫克托》
**PyAST**
```
card 111741020 "圣骑士·赫克托" (Follower, clan=主教, cost=7, atk=5, life=6, rarity=4):
    fanfare:
        if ctr:shadow >= 9:
            summon 2 #900741030
        buff self:board<Follower> other All +2/+0 [dur=ThisTurn]
        grant_keyword rush to self:board<Follower> other All [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 111221010 《狂枪人马》
**PyAST**
```
card 111221010 "狂枪人马" (Follower, clan=皇家护卫, cost=7, atk=5, life=5, rarity=2):
    fanfare:
        repeat 4 times:
            deal 1 damage to opponent:board<Follower> Random(1)
    on_discard on($self):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 111021010 《进化引导者·蕾娜》
**PyAST**
```
card 111021010 "进化引导者·蕾娜" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where (not is Evolved)
        grant_keyword free_evolve to $selected
```
**真实效果**
进化后身材为标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 111241010 《炎狮大将军》
**PyAST**
```
card 111241010 "炎狮大将军" (Follower, clan=皇家护卫, cost=7, atk=4, life=5, rarity=4):
    keywords: [rush]
    strike:
        buff self:board<Follower> other All +1/+1
    turn_start zone=Deck turn=Self:
        if count(self:shadow<Follower> history=DestroyedThisMatch All) >= 15:
            invoke_self
```
**真实效果**
进化后身材为标准 +2/+2（6/7），继承进化前「突进」与「攻击时：给予自己的其他随从全体+1/+1效果」。
**原文描述**
进化后 6/7：突进 
攻击时 给予自己的其他随从全体+1/+1效果。
**结论**
通过

---

### 111231020 《首席商贩·阿尔亚斯卡》
**PyAST**
```
card 111231020 "首席商贩·阿尔亚斯卡" (Follower, clan=皇家护卫, cost=7, atk=5, life=9, rarity=3):
    keywords: [ward]
    fanfare:
        select self:hand Choose(1) -> $keep
        counter X on $self = count(self:hand All) - 1
        discard self:hand<Card> All where (not is selected)
        draw ctr:X
```
**真实效果**
进化后身材为标准 +2/+2（7/11），继承进化前关键词「守护」。
**原文描述**
进化后 7/11：守护
**结论**
通过

---

### 111531020 《暴食的女帝》
**PyAST**
```
card 111531020 "暴食的女帝" (Follower, clan=死灵术士, cost=7, atk=5, life=5, rarity=3):
    on_destroy on(self:board<Follower> other All):
        restore 2 life to self:leader
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 死灵术士 and prop:Cost <= ctr:max_pp and prop:BaseCardId != 111531020)
        destroy $created
```
**真实效果**
进化后身材为标准 +2/+2（7/7），继承进化前「每当自己的其他随从被破坏时，回复自己的主战者2点生命值」。
**原文描述**
进化后 7/7：每当自己的其他随从被破坏时，回复自己的主战者2点生命值。
**结论**
通过

---

### 111031020 《巨铠牛头人》
**PyAST**
```
card 111031020 "巨铠牛头人" (Follower, clan=中立, cost=7, atk=6, life=5, rarity=3):
    accelerate #111031020 (cost=4):
        on_play:
            summon 2 #101011010
    keywords: [ward]
    on_damaged on($self):
        if prop:Life($trigger) > 0:
            buff $self +0/+2
```
**真实效果**
进化后身材为标准 +2/+2（8/7），继承进化前「守护」与「受到攻击时获得+0/+2效果」。
**原文描述**
进化后 8/7：守护 
这个随从受到攻击时，获得+0/+2效果。
**结论**
通过

---

### 111641020 《鲜红的玫瑰皇后》
**PyAST**
```
card 111641020 "鲜红的玫瑰皇后" (Follower, clan=吸血鬼, cost=8, atk=6, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        transform self:hand<Card> All where (has clan 吸血鬼 and prop:BaseCost <= 2) into #900611030
```
**真实效果**
进化后身材为标准 +2/+2（8/8），继承进化前关键词「守护」。
**原文描述**
进化后 8/8：守护
**结论**
通过

---

### 111811010 《傀儡龙》
**PyAST**
```
card 111811010 "傀儡龙" (Follower, clan=复仇者, cost=8, atk=7, life=7, rarity=1):
    on_enter turn=Self on(self:board<Follower> All where base_card_id==900811010):
        deal 1 damage to opponent:leader
    fanfare:
        add_to_hand 2 #900811050
```
**真实效果**
进化后身材为标准 +2/+2（9/9），继承进化前「每当悬丝傀儡进入自己的战场时，给予敌方的主战者1点伤害」。
**原文描述**
进化后 9/9：每当悬丝傀儡进入自己的战场时，给予敌方的主战者1点伤害。
**结论**
通过

---

### 111521030 《知晓终焉者》
**PyAST**
```
card 111521030 "知晓终焉者" (Follower, clan=死灵术士, cost=8, atk=6, life=6, rarity=2):
    accelerate #111521030 (cost=2):
        on_play:
            burial_rite 1 -> $buried
            if count($buried) > 0:
                draw 2
            else:
                draw 1
    keywords: [ambush]
```
**真实效果**
进化后身材为标准 +2/+2（8/8），继承进化前关键词「潜行」。
**原文描述**
进化后 8/8：潜行
**结论**
通过

---

### 111431010 《震怒的豪炎龙》
**PyAST**
```
card 111431010 "震怒的豪炎龙" (Follower, clan=龙族, cost=8, atk=6, life=8, rarity=3):
    fanfare:
        destroy opponent:board<Follower> All where has state Damaged
```
**真实效果**
进化后身材为标准 +2/+2（8/10），无进化后效果。
**原文描述**
进化后 8/10：(无效果)
**结论**
通过

---

### 111421020 《帝王龙骑士·艾里欧斯》
**PyAST**
```
card 111421020 "帝王龙骑士·艾里欧斯" (Follower, clan=龙族, cost=8, atk=4, life=7, rarity=2):
    keywords: [storm]
    turn_start turn=Opponent:
        if has state Damaged($self):
            restore 2 life to $self
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/9），继承进化前「疾驰」与「敌方回合开始时若已受伤则回复2点生命并获得守护」。
**原文描述**
进化后 6/9：与进化前能力相同。
**结论**
通过

---

### 111611030 《亚略》
**PyAST**
```
card 111611030 "片翼恶魔·圮尤菈" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    accelerate #111611030 (cost=3):
        on_play:
            deal 1 damage to opponent:board<Follower> All
            deal 1 damage to opponent:leader
    fanfare:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后无效果，原卡应为标准 +2/+2（7/7），但 PyAST header 误写为「片翼恶魔·圮尤菈」(cost=2, atk=2, life=2)。
**原文描述**
进化后 7/7：(无效果)
**结论**
错误：原有 PyAST header 误写为 "片翼恶魔·圮尤菈" (cost=2, atk=2, life=2) 与原卡 "亚略" (cost=8, atk=5, life=5) 不符（进化后本身为标准 7/7 无效果）

---

### 111141030 《胡蜂女王·芭比》
**PyAST**
```
card 111141030 "胡蜂女王·芭比" (Follower, clan=精灵, cost=8, atk=6, life=5, rarity=4):
    on_attack on(self:board<Follower> All where base_card_id==900121010):
        if is CurrentAttackHitLeader($trigger):
            add_to_hand 1 #900124030
    fanfare:
        summon 2 #900121010
```
**真实效果**
进化后身材为标准 +2/+2（8/7），继承进化前「自己的胡蜂勇士对敌方主战者攻击时增加1张蜂之毒针到手牌中」。
**原文描述**
进化后 8/7：自己的胡蜂勇士对敌方的主战者进行攻击时，增加1张蜂之毒针卡牌到手牌中。
**结论**
通过

---

### 111721010 《战场审问官》
**PyAST**
```
card 111721010 "战场审问官" (Follower, clan=主教, cost=9, atk=5, life=5, rarity=2):
    accelerate #111721010 (cost=5):
        on_play:
            select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
            destroy $selected
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 111541020 《尸龙·法夫纳》
**PyAST**
```
card 111541020 "尸龙·法夫纳" (Follower, clan=死灵术士, cost=9, atk=8, life=10, rarity=4):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            counter X on $self = maxof prop:Life (opponent:board<Follower> All)
            pay shadow(ctr:X):
                deal ctr:X damage to self:board<Follower> other All
                deal ctr:X damage to opponent:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（10/12），无进化后效果。
**原文描述**
进化后 10/12：(无效果)
**结论**
通过

---

### 111831020 《世界之扉·缇尔》
**PyAST**
```
card 111831020 "世界之扉·缇尔" (Follower, clan=复仇者, cost=9, atk=2, life=2, rarity=3):
    accelerate #111831020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            banish $selected
            spawn 1 #900811070 to Deck
            spawn 1 #900811080 to Deck
    fanfare:
        discover 5 from self:deck<Follower> distinct Random(5) offer=5 to Board where (has trait 创造物 and has kind Follower)
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 111311020 《真理的狂信者》
**PyAST**
```
card 111311020 "真理的狂信者" (Follower, clan=巫师, cost=9, atk=3, life=5, rarity=1):
    keywords: [storm]
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
进化后身材为标准 +2/+2（5/7），继承进化前关键词「疾驰」。
**原文描述**
进化后 5/7：疾驰
**结论**
通过

---

### 111241030 《狂舞之刃·蒂欧涅》
**PyAST**
```
card 111241030 "狂舞之刃·蒂欧涅" (Follower, clan=皇家护卫, cost=10, atk=3, life=3, rarity=4):
    accelerate #111241030 (cost=7):
        on_play:
            deal 3 damage to opponent:board<Follower> All
    accelerate #111241030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [storm, max_attacks_per_turn(2)]
```
**真实效果**
进化后身材为标准 +2/+2（5/5），继承进化前关键词「疾驰」与「1回合可攻击2次（max_attacks_per_turn(2)）」。
**原文描述**
进化后 5/5：疾驰 
这个随从在1回合中可进行2次攻击。
**结论**
通过

---

### 111541030 《幽暗浑浊者·塔尔塔洛斯》
**PyAST**
```
card 111541030 "幽暗浑浊者·塔尔塔洛斯" (Follower, clan=死灵术士, cost=12, atk=8, life=8, rarity=4):
    accelerate #111541030 (cost=1):
        on_play:
            summon 1 #110521010
            destroy $created
            add_to_hand 1 #110531010
    keywords: [ambush]
    strike:
        if has ambush($self):
            destroy opponent:board<Follower> All where prop:Life <= 5
```
**真实效果**
进化后身材为标准 +2/+2（10/10），继承进化前「潜行」与「于潜行状态下攻击时破坏全部生命值为5以下的敌方随从」。
**原文描述**
进化后 10/10：潜行 
如果这个随从于潜行 状态下进行攻击，则会破坏全部生命值为5以下的敌方随从。
**结论**
通过
