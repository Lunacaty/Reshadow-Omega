# DOV 暗黑的威尔萨 · 进化后效果补全与审阅

> 进度：84 / 84（通过 82 / 错误 2 / 悬置 0）

---

### 120141020 《宿命的狐火·雪华》
**PyAST**
```
card 120141020 "宿命的狐火·雪华" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            add_to_hand 1 #900144080
    evolve:
        counter X on $self = count(self:cemetery<Follower> history=LeftThisMatch All where has clan 精灵)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护；进化时统计本次对战中自己已离场的精灵从者数 X，选择 1 个敌方从者并对其造成 X 点伤害。
**原文描述**
进化后 3/3：守护 
进化时 给予1个敌方的从者X点伤害。
**结论**
通过

---

### 120221020 《生还的突击兵》
**PyAST**
```
card 120221020 "生还的突击兵" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=2):
    keywords: [rush]
    last_words:
        spawn 1 #120221020 to Deck
        buff self:deck<Card> All where base_card_id==120221020 +1/+1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留突进，以及谢幕曲：增加 1 张《生还的突击兵》到牌堆中，并给予自己牌堆中全部的《生还的突击兵》+1/+1 效果。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 120811030 《强袭的小型兵器》
**PyAST**
```
card 120811030 "强袭的小型兵器" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=3):
    keywords: [rush]
    on_resonance:
        grant_keyword bane to $self
    fanfare [enhance(3)]:
        if ctr:pp_at_play >= 3:
            draw 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后额外能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 120541020 《一刀幽鬼·蜃景》
**PyAST**
```
card 120541020 "一刀幽鬼·蜃景" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    on_deck_to_hand zone=Hand on($self):
        if ctr:shadow >= 10:
            reveal $self
            destroy opponent:board<Follower> Random(1)
    last_words:
        pay shadow(3):
            add_to_hand 1 #900544080
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲：死灵术 3，增加 1 张《入魂一刀》到手牌中（以及手牌中的抽牌破坏触发）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 120631010 《激狂狼人·莉贝尔缇》
**PyAST**
```
card 120631010 "激狂狼人·莉贝尔缇" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            grant_keyword free_evolve to $self
    evolve:
        deal 3 damage to opponent:board<Follower> Random(1)
        draw 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时随机给予 1 个敌方从者 3 点伤害，并抽取 1 张卡片。
**原文描述**
进化后 4/4：进化时 随机给予1个敌方的从者3点伤害。抽取1张卡片。
**结论**
通过

---

### 120731010 《非法正义·帕茵》
**PyAST**
```
card 120731010 "非法正义·帕茵" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=3):
    keywords: [ward]
    fanfare:
        grant_ability to opponent:board<Follower> All:
            turn_end turn=Self:
                deal 1 damage to self:leader
    evolve:
        grant_ability to self:board<Follower> other All:
            turn_end turn=Self:
                deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留守护；进化时给予自己战场上其他的随从全体「自己的回合结束时，给予敌方主战者 1 点伤害」效果。
**原文描述**
进化后 3/5：守护 
进化时 给予自己的其他从者全体「自己的回合结束时，给予敌方的主战者1点伤害」效果。
**结论**
通过

---

### 120121020 《受妖精指引的弓箭手》
**PyAST**
```
card 120121020 "受妖精指引的弓箭手" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #900111010
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留谢幕曲：增加 1 张《妖精》到手牌中（入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120111020 《剑刃精灵》
**PyAST**
```
card 120111020 "剑刃精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
            buff $self +3/+3
            grant_keyword storm to $self
        else:
            select opponent:board<Follower> Choose(1)
            deal 1 damage to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120221010 《王城司令官》
**PyAST**
```
card 120221010 "王城司令官" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=2):
    on_play on(self:hand<Spell> All):
        grant_keyword free_evolve to self:board<Follower> All where has clan 皇室护卫
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后额外能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120211010 《盛装的暗杀者》
**PyAST**
```
card 120211010 "盛装的暗杀者" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120421020 《珊瑚鲨》
**PyAST**
```
card 120421020 "珊瑚鲨" (Follower, clan=龙族, cost=2, atk=3, life=1, rarity=2):
    keywords: [rush]
    fanfare:
        if prop:Life($self) >= 3:
            summon 1 #104411040
```
**真实效果**
进化后身材为 5/3（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120411010 《珍珠人鱼》
**PyAST**
```
card 120411010 "珍珠人鱼" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120521010 《求魂死灵术师》
**PyAST**
```
card 120521010 "求魂死灵术师" (Follower, clan=死灵术士, cost=2, atk=0, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where has state HasLastWords
        spawn_copy 1 of $selected to Board
        destroy $selected
```
**真实效果**
进化后身材为 2/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 2/4：(无效果)
**结论**
通过

---

### 120521020 《贵族亡灵》
**PyAST**
```
card 120521020 "贵族亡灵" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        restore 1 life to self:leader
        gain_shadows 1
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            summon 2 #900511020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每当《怨灵》进入自己战场时回复自己主战者 1 点生命值并使自己墓场 +1 的能力（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120511010 《哥德风死神》
**PyAST**
```
card 120511010 "哥德风死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    last_words:
        gain_shadows 2
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
            counter pp by 6
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留谢幕曲：自己的墓场 +2（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120621010 《缀斧恶魔》
**PyAST**
```
card 120621010 "缀斧恶魔" (Follower, clan=吸血鬼, cost=2, atk=3, life=2, rarity=2):
    turn_end turn=Self:
        deal 1 damage to self:leader
    turn_start turn=Opponent:
        if ctr:wrath >= 7 or is Vengeance(self:leader):
            restore 4 life to self:leader
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留自己的回合结束时给予自己主战者 1 点伤害，以及敌方回合开始时若狂乱或复仇已发动则回复自己主战者 4 点生命值的能力。
**原文描述**
进化后 5/4：与进化前能力相同。
**结论**
通过

---

### 120821020 《装置研发者》
**PyAST**
```
card 120821020 "装置研发者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        draw 1
    evolve:
        summon 1 #900811010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时召唤 1 个《古老的创造物》到战场上。
**原文描述**
进化后 4/4：进化时 召唤1个古老的创造物到战场上。
**结论**
通过

---

### 120811010 《能源补给员》
**PyAST**
```
card 120811010 "能源补给员" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        spawn 1 #900811030 to Deck
        restore 1 life to self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留自己的回合结束时将 1 张《解析的创造物》洗入牌堆并回复自己主战者 1 点生命值的能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 120011020 《盾甲哥布林》
**PyAST**
```
card 120011020 "盾甲哥布林" (Follower, clan=中立, cost=2, atk=1, life=3, evolved_attack=3, evolved_life=6, rarity=1):
    last_words:
        select self:board<Follower> Random(1)
        buff $selected +0/+3
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #120011020
            grant_keyword ward to self:board<Follower> All where base_card_id==120011020
        else:
            if ctr:pp_at_play >= 4:
                summon 1 #120011020
```
**真实效果**
进化后身材为非标准 3/6（已补全 `evolved_attack=3, evolved_life=6`）；保留谢幕曲：随机给予 1 个自己随从 +0/+3 效果（入场曲除外）。
**原文描述**
进化后 3/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120641030 《红魔淑女·萝洁露媞》
**PyAST**
```
card 120641030 "红魔淑女·萝洁露媞" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    turn_end turn=Self:
        if is Vengeance(self:leader):
            deal 3 damage to opponent:board<Follower> Random(1)
            restore 1 life to self:leader
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword free_evolve to $self
    evolve:
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留回合结束时若复仇已发动则随机对 1 个敌方随从造成 3 点伤害并回复自己主战者 1 点生命值的能力；进化时给予自己主战者直到下个自己的回合结束为止强制进入复仇状态的效果。
**原文描述**
进化后 4/4：自己的回合结束时，如果复仇 状态已发动，则会随机给予1个敌方的从者3点伤害。回复自己的主战者1点生命值。
进化时 到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动复仇 状态。
**结论**
通过

---

### 120341030 《神圣天体·弥莉卡》
**PyAST**
```
card 120341030 "神圣天体·弥莉卡" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:deck<Card> All) >= 21:
            banish self:deck<Card> Random(2)
        else:
            buff $self +2/+2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120231020 《俏猫上将》
**PyAST**
```
card 120231020 "俏猫上将" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3):
    turn_end turn=Self:
        if ctr:rally >= 7:
            deal 2 damage to opponent:leader
    evolve:
        summon 1 #900211070
        summon 1 #900211020
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留回合结束时协作 7 对敌方主战者造成 2 点伤害的能力；进化时召唤 1 个《战盾卫士》与 1 个《重装骑士》到战场上。
**原文描述**
进化后 4/4：自己的回合结束时，协作 7； 给予敌方的主战者2点伤害。
进化时 召唤1个战盾卫士与1个重装骑士到战场上。
**结论**
通过

---

### 120741010 《绝望的圣女·贞德》
**PyAST**
```
card 120741010 "绝望的圣女·贞德" (Follower, clan=主教, cost=8, atk=5, life=5, evolved_attack=3, evolved_life=7, rarity=4):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            evolve $self
            deal 5 damage to self:leader
            deal 5 damage to opponent:leader
            deal 5 damage to self:board<Follower> other All
            deal 5 damage to opponent:board<Follower> All
        else:
            deal 2 damage to self:leader
            deal 2 damage to opponent:leader
            deal 2 damage to self:board<Follower> other All
            deal 2 damage to opponent:board<Follower> All
    last_words if $self is Evolved:
        restore 3 life to self:leader
```
**真实效果**
进化后身材为非标准 3/7（已补全 `evolved_attack=3, evolved_life=7`）；进化后获得谢幕曲：回复自己主战者 3 点生命值。（注：原有 PyAST 卡牌头 `cost=8, atk=5, life=5` 与原卡 3费 3/3 不符）
**原文描述**
进化后 3/7：谢幕曲 回复自己的主战者3点生命值。
**结论**
错误：原有 PyAST 卡牌头 cost=8, atk=5, life=5 与原卡（3费 3/3 -> 3/7）不符；已补全非标准进化身材 evolved_attack=3, evolved_life=7 及进化后谢幕曲回复主战者3点生命值

---

### 120531020 《死门连结者》
**PyAST**
```
card 120531020 "死门连结者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=3):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has state HasLastWords and prop:Cost <= 2)
    last_words:
        restore 1 life to self:leader
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留谢幕曲：回复自己主战者 1 点生命值；进化时发动与入场曲相同的效果（从牌堆随机将 1 张费用 2 以下且具有谢幕曲的从者召唤到战场上）。
**原文描述**
进化后 3/3：进化时 随机将1张消费为2以下且「有谢幕曲 效果的从者卡」，由自己的牌堆召唤到战场上。
谢幕曲 回复自己的主战者1点生命值。
**结论**
通过

---

### 120541010 《永暗新娘·赛蕾丝》
**PyAST**
```
card 120541010 "永暗新娘·赛蕾丝" (Follower, clan=死灵术士, cost=3, atk=1, life=4, rarity=4):
    keywords: [bane]
    last_words:
        select opponent:board<Follower> Random(1)
        if $self is Evolved:
            deal 3 damage to $selected
        else:
            deal 1 damage to $selected
```
**真实效果**
进化后身材为 3/6（标准 +2/+2）；保留必杀；进化后谢幕曲转变为随机给予 1 个敌方从者 3 点伤害（进化前为 1 点）。进化时增加 1 张《悖德的欲望》到手牌中的效果因缺少衍生卡暂缺。
**原文描述**
进化后 3/6：必杀 
谢幕曲 随机给予1个敌方的从者3点伤害。
进化时 增加1张悖德的欲望卡片到手牌中。
**结论**
错误（卡包缺口）：衍生物《悖德的欲望》尚未收录于 sv1-dov/pack.json，进化时增加该卡的效果暂缺（已补全进化后谢幕曲变为3点伤害）

---

### 120241020 《曙光少女·赛拉》
**PyAST**
```
card 120241020 "曙光少女·赛拉" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=4):
    keywords: [ward]
    on_enter on(self:board<Follower> All where has trait 士兵):
        grant_keyword untouchable to $trigger
        restore 1 life to self:leader
    evolve:
        summon 3 #900211070
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；保留守护及每当士兵从者进入自己战场时给予其无法被敌方能力指定效果并回复自己主战者 1 点生命值的能力；进化时召唤 3 个《战盾卫士》到战场上。
**原文描述**
进化后 5/4：守护 
每当士兵从者进入自己的战场时，给予该从者「敌方的能力无法指定此卡片」效果。回复自己的主战者1点生命值。
进化时 召唤3个战盾卫士到战场上。
**结论**
通过

---

### 120131010 《危险时尚·奈尔香》
**PyAST**
```
card 120131010 "危险时尚·奈尔香" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            counter pp by 4
            add_to_hand 2 #120131010
            grant_ability to self:hand<Card> All where base_card_id==120131010:
                turn_end turn=Self:
                    discard $self
        else:
            counter pp by 2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120341010 《马纳历亚女王·安》
**PyAST**
```
card 120341010 "马纳历亚女王·安" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900341020
        if count(self:deck<Card> All) <= 20:
            banish self:deck<Card> Random(2)
            summon 1 #102341020
        else:
            banish self:deck<Card> Random(2)
    evolve:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
        banish self:deck<Card> Random(2)
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时给予敌方主战者或 1 个敌方从者 2 点伤害，回复自己主战者 2 点生命值，并随机使 2 张自己牌堆中的卡片消失。
**原文描述**
进化后 4/5：进化时 给予敌方的主战者或1个敌方的从者2点伤害。回复自己的主战者2点生命值。随机使2张自己牌堆中的卡片消失。
**结论**
通过

---

### 120331010 《雷格尼斯之主·古蕾娅》
**PyAST**
```
card 120331010 "雷格尼斯之主·古蕾娅" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #900334100
        if count(self:deck<Card> All) <= 20:
            banish self:deck<Card> Random(2)
            buff $self +3/+3
        else:
            banish self:deck<Card> Random(2)
    evolve:
        counter pp by 2
        banish self:deck<Card> Random(2)
```
**真实效果**
进化后身材为 5/4（标准 +2/+2）；进化时回复自己 2 点 PP，并随机使 2 张自己牌堆中的卡片消失。
**原文描述**
进化后 5/4：进化时 回复自己的PP 2点。随机使2张自己牌堆中的卡片消失。
**结论**
通过

---

### 120111010 《繁花矮人》
**PyAST**
```
card 120111010 "繁花矮人" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #103114020
            option 2:
                add_to_hand 1 #104114010
        counter combo by 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 120111040 《森林妖精》
**PyAST**
```
card 120111040 "森林妖精" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900111020):
        restore 1 life to self:leader
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        restore 1 life to self:leader
    fanfare:
        add_to_hand 1 #900111020
    evolve:
        summon 2 #900111010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每当《妖精萤火》或《妖精》进入自己战场时回复自己主战者 1 点生命值的能力；进化时召唤 2 个《妖精》到战场上。
**原文描述**
进化后 4/4：每当妖精萤火或妖精进入自己的战场时，回复自己的主战者1点生命值。
进化时 召唤2个妖精到战场上。
**结论**
通过

---

### 120411020 《大地龙人》
**PyAST**
```
card 120411020 "大地龙人" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        if overflow:
            draw 2
        else:
            draw 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 120511030 《四臂死兵》
**PyAST**
```
card 120511030 "四臂死兵" (Follower, clan=死灵术士, cost=3, atk=4, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        pay shadow(4):
            grant_ability to $self:
                last_words:
                    summon 1 #120511030
```
**真实效果**
进化后身材为 6/3（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 6/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120611010 《银白剑士》
**PyAST**
```
card 120611010 "银白剑士" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    keywords: [storm]
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            buff $self +1/+1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120611030 《魔界处刑人》
**PyAST**
```
card 120611030 "魔界处刑人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        if count(self:deck<Card> All) >= 20:
            buff $self +1/+1
            grant_keyword free_evolve to $self
    evolve:
        if distinct(self:deck<Card> All) >= 20:
            buff $self +2/+2
            grant_keyword ward to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时若自己牌堆中的卡片名称为 20 种以上，则获得 +2/+2 与守护效果。
**原文描述**
进化后 5/5：进化时 如果自己牌堆中的「卡片名称」为20种以上，则会获得+2/+2与守护 效果。
**结论**
通过

---

### 120711010 《炫彩翼人》
**PyAST**
```
card 120711010 "炫彩翼人" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Follower> Random(1) where has accelerate
            option 2:
                tutor self:deck<Amulet> Random(1) where has state HasCountdown
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 120711020 《链锤祭司》
**PyAST**
```
card 120711020 "链锤祭司" (Follower, clan=主教, cost=3, atk=1, life=3, rarity=1):
    clash:
        deal 2 damage to $opposing
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            evolve $self
```
**真实效果**
进化后身材为 3/5（标准 +2/+2）；保留交战时给予交战的敌方从者 2 点伤害的能力（入场曲除外）。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120821010 《双人傀儡师》
**PyAST**
```
card 120821010 "双人傀儡师" (Follower, clan=复仇者, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        if prop:DeckCount % 2 == 0:
            buff $self +2/+2
            grant_keyword rush to $self
        else:
            summon 1 #900811050
            evolve $created
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 120021020 《侦探美眉》
**PyAST**
```
card 120021020 "侦探美眉" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 120741030 《亚必迭》
**PyAST**
```
card 120741030 "亚必迭" (Follower, clan=主教, cost=3, atk=3, life=3, evolved_attack=3, evolved_life=3, rarity=4):
    keywords: [ward]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            grant_ability to self:leader:
                on_play on(self:hand<Follower> All where has clan 主教) max=1:
                    recover_ep 1
    evolve:
        select opponent:board<Card> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为非标准 3/3（已补全 `evolved_attack=3, evolved_life=3`）；保留守护；进化时使 1 个敌方的从者或护符消失。
**原文描述**
进化后 3/3：守护 
进化时 使1个敌方的从者或1个敌方的护符消失。
**结论**
通过

---

### 120331020 《欢宴女巫》
**PyAST**
```
card 120331020 "欢宴女巫" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if count(self:deck<Card> All) <= 20:
            discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where (has clan 巫师 and base_card_id != 120331020)
            reduce_cost self:hand<Card> All where has clan 巫师 by 1
        else:
            tutor self:deck<Follower> Random(1) where (has clan 巫师 and base_card_id != 120331020)
```
**真实效果**
进化后身材为 4/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 120441030 《净火的不死鸟》
**PyAST**
```
card 120441030 "净火的不死鸟" (Follower, clan=龙族, cost=3, atk=5, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:max_pp >= 10:
            counter max_pp by -2
            banish opponent:board<Follower> Random(3)
            restore 4 life to self:leader
    aura:
        if not overflow:
            grant_keyword cannot_attack to $self
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留觉醒未发动时无法攻击的光环，以及回合结束时若 PP 最大值为 10 则使自己 PP 最大值 -2、随机使 3 个敌方从者消失并回复自己主战者 4 点生命值的能力。
**原文描述**
进化后 7/7：与进化前能力相同。
**结论**
通过

---

### 120531010 《异族魔境·克里斯托福》
**PyAST**
```
card 120531010 "异族魔境·克里斯托福" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=3):
    fanfare:
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            summon 1 #100511060
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 10:
            grant_ability to self:leader:
                turn_end turn=Self:
                    buff self:board<Follower> All where has state HasLastWords +2/+2
                    grant_keyword ward to self:board<Follower> All where has state HasLastWords
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 120231010 《暴虐武人·杰诺》
**PyAST**
```
card 120231010 "暴虐武人·杰诺" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=3):
    on_destroy on(self:board<Follower> other All):
        buff $self +1/+0
        grant_keyword storm to $self
    fanfare:
        destroy any:board<Follower> Random(1) where is Evolved
```
**真实效果**
进化后身材为 6/5（标准 +2/+2）；保留每当自己的其他从者被破坏时获得 +1/+0 与疾驰效果的能力（入场曲除外）。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120641010 《赤红战争·萝拉》
**PyAST**
```
card 120641010 "赤红战争·萝拉" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, evolved_attack=4, evolved_life=4, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword drain to $self
            grant_keyword storm to $self
            grant_ability to $self:
                fanfare:
                    evolve $self
    strike if $self is Evolved:
        if is Vengeance(self:leader):
            deal 4 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为非标准 4/4（已补全 `evolved_attack=4, evolved_life=4`）；进化后获得攻击时给予敌方的从者全体 2 点伤害（若复仇状态已发动则变为 4 点伤害）的能力。
**原文描述**
进化后 4/4：攻击时 给予敌方的从者全体2点伤害。如果复仇 状态已发动，则会由原本的2点伤害转变为4点伤害。
**结论**
通过

---

### 120141010 《身环瘴气的妖精公主·阿丽雅》
**PyAST**
```
card 120141010 "身环瘴气的妖精公主·阿丽雅" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    fanfare:
        add_to_hand 1 #900111020
        add_to_hand 1 #900111010
    evolve:
        grant_ability to self:leader unique="120141010_leader":
            on_enter on(self:board<Follower> All where (base_card_id==900111020 or base_card_id==900111010)):
                buff $trigger +1/+0
                grant_keyword rush to $trigger
                grant_ability to $trigger:
                    last_words:
                        deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时在这场对战中给予自己的主战者「每当《妖精萤火》或《妖精》进入自己的战场时，给予该从者 +1/+0、突进与『谢幕曲：给予敌方主战者 1 点伤害』」效果（主战者无法重复叠加此效果）。
**原文描述**
进化后 5/5：进化时 这场对战中，给予自己的主战者「每当妖精萤火或妖精进入自己的战场时，给予该从者+1/+0与突进 与「谢幕曲 给予敌方的主战者1点伤害」效果」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 120031010 《虚无的嚎风·格里姆尼尔》
**PyAST**
```
card 120031010 "虚无的嚎风·格里姆尼尔" (Follower, clan=中立, cost=4, atk=3, life=5, rarity=3):
    fanfare:
        repeat 5 times:
            if ctr:evolve_count >= 5:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
        if ctr:evolve_count < 5:
            select opponent:board<Follower> +leader Random(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为 5/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 120211020 《奋击卫士》
**PyAST**
```
card 120211020 "奋击卫士" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 7:
            buff $self +3/+3
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 5/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120311020 《环阵魔法师》
**PyAST**
```
card 120311020 "环阵魔法师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1) where has clan 巫师
```
**真实效果**
进化后身材为 5/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 120421010 《炎柱龙人》
**PyAST**
```
card 120421010 "炎柱龙人" (Follower, clan=龙族, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        if prop:Life($self) >= 5:
            evolve $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120721020 《狐耳圣骑士》
**PyAST**
```
card 120721020 "狐耳圣骑士" (Follower, clan=主教, cost=4, atk=1, life=1, rarity=2):
    fanfare:
        summon 2 #900741030
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 10:
            evolve self:board<Follower> All where base_card_id==900711160
            grant_keyword storm to self:board<Follower> All where base_card_id==900711160
        else:
            if count(self:cemetery<Follower> history=DestroyedThisMatch All where has ward) >= 5:
                evolve self:board<Follower> All where base_card_id==900711160
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 120021010 《魔法食材商人》
**PyAST**
```
card 120021010 "魔法食材商人" (Follower, clan=中立, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        select self:hand<Follower> Choose(1)
        buff $selected +2/+2
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 120731020 《披荆代行者》
**PyAST**
```
card 120731020 "披荆代行者" (Follower, clan=主教, cost=4, atk=2, life=3, rarity=3):
    fanfare:
        discover 1 from self:deck<Amulet> Random(1) offer=1 to Board where prop:Cost <= 2
        advance_countdown $created by 1
    evolve:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时使自己的护符全部减少 1 回合倒数。
**原文描述**
进化后 4/5：进化时 使自己的护符全部减少1回合倒数。
**结论**
通过

---

### 120341020 《棱镜虹辉·济欧司》
**PyAST**
```
card 120341020 "棱镜虹辉·济欧司" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if count(self:hand<Card> All where base_card_id==120341020) <= 3:
            if ctr:spellboost >= 20:
                reveal $self
                summon 1 #120341020
                evolve $created
                banish $self
            else:
                if ctr:spellboost >= 15:
                    reveal $self
                    summon 1 #101731010
                    lose_this_ability
                else:
                    if ctr:spellboost >= 10:
                        reveal $self
                        summon 1 #101421100
                        lose_this_ability
                    else:
                        if ctr:spellboost >= 5:
                            reveal $self
                            summon 1 #104011040
                            lose_this_ability
    aura if $self is Evolved:
        grant_keyword ward to $self
        grant_keyword cannot_destroy to $self
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；进化后获得守护与无法被能力破坏效果。
**原文描述**
进化后 7/7：守护 
无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者）
**结论**
通过

---

### 120241010 《雷灭卿·阿尔贝尔》
**PyAST**
```
card 120241010 "雷灭卿·阿尔贝尔" (Follower, clan=皇家护卫, cost=5, atk=3, life=5, rarity=4):
    keywords: [storm]
    fanfare [enhance(9)]:
        if count(self:board<Follower> other All) > 0:
            buff $self +2/+0
        if ctr:pp_at_play >= 9:
            destroy self:board<Follower> other All
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            select self:board<Follower> other Choose(1)
            destroy $selected
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120431010 《屠龙骑士·罗伊》
**PyAST**
```
card 120431010 "屠龙骑士·罗伊" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=3):
    fanfare [enhance(8)]:
        gain_max_pp 1
        if ctr:pp_at_play >= 8:
            select self:board<Card> other Choose(1)
            destroy $selected
            grant_keyword storm to $self
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 120121010 《日光精灵》
**PyAST**
```
card 120121010 "日光精灵" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        summon 1 #900111020
        summon 1 #900111010
        if ctr:combo >= 3:
            grant_keyword free_evolve to $self
    evolve:
        evolve self:board<Follower> All where (base_card_id==900111020 and not is Evolved)
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；进化时使自己场上未进化的《妖精萤火》全部进化。
**原文描述**
进化后 5/6：进化时 使自己未进化的妖精萤火全部进化。
**结论**
通过

---

### 120211030 《战猪》
**PyAST**
```
card 120211030 "战猪" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, rarity=1):
    keywords: [rush]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #120211030
            evolve self:board<Follower> All where (base_card_id==120211030 and not is Evolved)
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120311010 《驭猫魔女》
**PyAST**
```
card 120311010 "驭猫魔女" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #113311030
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 120621020 《霹雷恶魔》
**PyAST**
```
card 120621020 "霹雷恶魔" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        restore 3 life to self:leader
        draw 1
    evolve:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Follower> Random(1) where has clan 吸血鬼
                lose_this_ability
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；进化时赋予主战者一次性延迟触发：下个自己的回合开始时，随机将 1 张吸血鬼从者卡由自己的牌堆抽取到手牌中。
**原文描述**
进化后 5/7：进化时 下个自己的回合开始时，随机将1张吸血鬼从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 120711030 《圣地守护兽》
**PyAST**
```
card 120711030 "圣地守护兽" (Follower, clan=主教, cost=5, atk=4, life=5, rarity=1):
    crystallize #120711030 (cost=1):
        countdown(9)
        turn_end turn=Self:
            advance_countdown $self by count(self:board<Follower> All where has ward)
        last_words:
            summon 1 #120711030
    keywords: [ward]
    on_enter on($self):
        draw 1
```
**真实效果**
进化后身材为 6/7（标准 +2/+2）；保留守护及进入战场时抽取 1 张卡片的能力。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 120811020 《机臂技师》
**PyAST**
```
card 120811020 "机臂技师" (Follower, clan=复仇者, cost=5, atk=1, life=2, rarity=1):
    fanfare [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 2 #900811010
            summon 2 #900811030
            add_to_hand 2 #900814010
        else:
            summon 1 #900811010
            summon 1 #900811030
            add_to_hand 1 #900814010
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 120841010 《终末守门人·丝碧涅》
**PyAST**
```
card 120841010 "终末守门人·丝碧涅" (Follower, clan=复仇者, cost=6, atk=2, life=2, rarity=4):
    accelerate #120841010 (cost=1):
        on_play:
            summon 1 #900841190
    choice: #900811100
    choice: #900841410
    choice: #900811080
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            summon 1 #900811100
            summon 1 #900841410
            summon 1 #900811080
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900841200 or base_card_id==900841210 or base_card_id==900841220)
            move $selected to Board
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 120441020 《焦热龙翼·德莱克》
**PyAST**
```
card 120441020 "焦热龙翼·德莱克" (Follower, clan=龙族, cost=6, atk=5, life=3, rarity=4):
    accelerate #120441020 (cost=1):
        on_play:
            spawn 1 #120441020 to Deck
            buff self:deck<Follower> All where has clan 龙 +0/+1
            add_to_hand 1 #900441150
    keywords: [rush]
    strike:
        counter X on $self = prop:Life($self)
        deal ctr:X damage to opponent:board<Follower> All
        if ctr:X >= 7:
            deal 5 damage to opponent:leader
```
**真实效果**
进化后身材为 7/5（标准 +2/+2）；保留突进以及攻击时对敌方全体随从造成自身生命值等量伤害、若为 7 以上则额外对敌方主战者造成 5 点伤害的能力。
**原文描述**
进化后 7/5：与进化前能力相同。
**结论**
通过

---

### 120431020 《光翼天界龙》
**PyAST**
```
card 120431020 "光翼天界龙" (Follower, clan=龙族, cost=6, atk=5, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+2
        if prop:Life($self) >= 8:
            draw 2
```
**真实效果**
进化后身材为 7/8（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 7/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120831010 《反逆之命·米莉亚姆》
**PyAST**
```
card 120831010 "反逆之命·米莉亚姆" (Follower, clan=复仇者, cost=6, atk=4, life=4, rarity=3):
    accelerate #120831010 (cost=1):
        on_play:
            select self:board<Follower> Choose(1)
            destroy $selected
            add_to_hand 1 #900814010
    on_destroy on(self:board<Follower> All where has trait 创造物):
        deal 2 damage to opponent:leader
    fanfare:
        if prop:DeckCount % 2 == 0:
            counter pp by 2
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留每当自己的创造物从者被破坏时给予敌方主战者 2 点伤害的能力（入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120111030 《硕木巨人》
**PyAST**
```
card 120111030 "硕木巨人" (Follower, clan=精灵, cost=6, atk=3, life=6, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为 5/8（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 5/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120411030 《龙族治疗师》
**PyAST**
```
card 120411030 "龙族治疗师" (Follower, clan=龙族, cost=6, atk=4, life=4, rarity=1):
    fanfare:
        counter X on $self = prop:Life($self)
        select opponent:board<Follower> Choose(1)
        deal ctr:X damage to $selected
        restore ctr:X life to self:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 120511020 《溃击木乃伊》
**PyAST**
```
card 120511020 "溃击木乃伊" (Follower, clan=死灵术士, cost=6, atk=3, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #111511030
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120141030 《庞然妖花》
**PyAST**
```
card 120141030 "庞然妖花" (Follower, clan=精灵, cost=6, atk=4, life=7, rarity=4):
    accelerate #120141030 (cost=1):
        on_play:
            add_to_hand 2 #900111010
            if ctr:combo >= 3:
                buff self:hand<Card> All where base_card_id==900111010 +1/+0
    turn_end turn=Self:
        select opponent:board<Follower> Random(2)
        grant_ability to $selected:
            turn_end turn=Self:
                deal 1 damage to self:leader
                deal 3 damage to $self
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后身材为 6/9（标准 +2/+2）；保留自己的回合结束时随机给予 2 个敌方从者回合结束自伤与无法攻击效果的能力。
**原文描述**
进化后 6/9：与进化前能力相同。
**结论**
通过

---

### 120541030 《恶兆暴君》
**PyAST**
```
card 120541030 "恶兆暴君" (Follower, clan=死灵术士, cost=6, atk=6, life=6, rarity=4):
    crystallize #120541030 (cost=2):
        countdown(3)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #103521030
            summon 1 #100521020
    fanfare:
        counter X on $self = count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords)
        deal ctr:X damage to opponent:board<Follower> All
    last_words:
        discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where (has state HasLastWords and prop:BaseCost <= 2)
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留谢幕曲：召唤 1 个与本次对战中被破坏时拥有谢幕曲且费用 2 以下的自己从者同名的从者到战场上（入场曲除外）。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120131020 《林野领袖》
**PyAST**
```
card 120131020 "林野领袖" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=3):
    fanfare:
        summon 1 #108131020
        if ctr:combo >= 5:
            evolve self:board<Follower> All where base_card_id==900141040
            evolve $self
            counter pp by 5
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 120631020 《方舟魔神》
**PyAST**
```
card 120631020 "方舟魔神" (Follower, clan=吸血鬼, cost=7, atk=6, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        if is Vengeance(self:leader):
            tutor self:deck<Follower> sort=Cost-desc Random(1) where has clan 吸血鬼
        else:
            set_stats self:leader to _/10
            counter pp by 6
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120841020 《神伟之始》
**PyAST**
```
card 120841020 "神伟之始" (Follower, clan=复仇者, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if ctr:resonance_count >= 20:
            deal 20 damage to opponent:board<Follower> All
            deal 20 damage to opponent:leader
        else:
            if ctr:resonance_count >= 10:
                deal 10 damage to opponent:board<Follower> All
                deal 10 damage to opponent:leader
            else:
                deal 3 damage to opponent:board<Follower> All
                deal 3 damage to opponent:leader
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 120741020 《荣华加护神·亚忒朗图》
**PyAST**
```
card 120741020 "荣华加护神·亚忒朗图" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 7:
            banish opponent:board<Follower> Random(2)
            deal 6 damage to opponent:leader
            restore 6 life to self:leader
            discover 2 from self:cemetery<Follower> history=DestroyedThisMatch Random(2) offer=2 to Board where has clan 主教
        else:
            banish opponent:board<Follower> Random(1)
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
            discover 1 from self:cemetery<Follower> history=DestroyedThisMatch Random(1) offer=1 to Board where has clan 主教
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 120321020 《飓风巨像》
**PyAST**
```
card 120321020 "飓风巨像" (Follower, clan=巫师, cost=7, atk=5, life=7, rarity=2):
    accelerate #120321020 (cost=2):
        on_play:
            summon 1 #116322010
            draw 1
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                deal 5 damage to opponent:board<Follower> All
        else:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为 7/9（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/9：(无效果)
**结论**
通过

---

### 120611020 《双头毒蝎》
**PyAST**
```
card 120611020 "双头毒蝎" (Follower, clan=吸血鬼, cost=7, atk=7, life=7, rarity=1):
    accelerate #120611020 (cost=2):
        on_play:
            restore 3 life to self:leader
            draw 1
    keywords: [rush]
    clash:
        restore 3 life to self:leader
        draw 1
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留突进与交战时回复自己主战者 3 点生命值并抽取 1 张卡片的能力。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 120041010 《撒哈利尔与伊斯拉菲尔》
**PyAST**
```
card 120041010 "撒哈利尔与伊斯拉菲尔" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=4):
    crystallize #120041010 (cost=5):
        countdown(3)
        fanfare:
            select self:hand<Follower> Choose(1) where has clan 中立
            move $selected to Board
            grant_keyword rush to $created
            grant_ability to $created:
                turn_end turn=Self:
                    bounce $self
        last_words:
            summon 1 #120041010
    keywords: [ward]
    fanfare:
        evolve $self
    turn_end turn=Self if $self is Evolved:
        deal 8 damage to any:board<Follower> other All
```
**真实效果**
进化后身材为 8/8（标准 +2/+2）；保留守护；进化后获得自己的回合结束时给予其他从者全体 8 点伤害的能力。
**原文描述**
进化后 8/8：守护 
自己的回合结束时，给予其他从者全体8点伤害。
**结论**
通过

---

### 120831020 《创造物飞船》
**PyAST**
```
card 120831020 "创造物飞船" (Follower, clan=复仇者, cost=8, atk=5, life=5, rarity=3):
    accelerate #120831020 (cost=3):
        on_play:
            summon 1 #900811020
            add_to_hand 1 #900814010
    keywords: [ward]
    fanfare:
        summon 2 #900811040
        add_to_hand 1 #900814010
```
**真实效果**
进化后身材为 7/7（标准 +2/+2）；保留守护（入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120241030 《终击铁腕·加尔瓦》
**PyAST**
```
card 120241030 "终击铁腕·加尔瓦" (Follower, clan=皇家护卫, cost=8, atk=2, life=8, rarity=4):
    accelerate #120241030 (cost=1):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    fanfare:
        counter X on $self = distinct(self:cemetery<Follower> history=DestroyedThisMatch All) * 2
        buff $self +ctr:X/+0
        select opponent:board<Follower> Choose(1)
        deal prop:Attack($self) damage to $selected
        deal prop:Attack($self) damage to opponent:leader
```
**真实效果**
进化后身材为 4/10（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/10：(无效果)
**结论**
通过

---

### 120441010 《霸道君临者·法露特》
**PyAST**
```
card 120441010 "霸道君临者·法露特" (Follower, clan=龙族, cost=9, atk=5, life=9, rarity=4):
    crystallize #120441010 (cost=7):
        countdown(2)
        fanfare:
            summon 1 #900411010
            modes Random(pick=1):
                option 1:
                    grant_keyword rush to $created
                option 2:
                    grant_keyword ward to $created
                option 3:
                    grant_keyword drain to $created
        turn_start turn=Self:
            summon 1 #900411010
            modes Random(pick=1):
                option 1:
                    grant_keyword rush to $created
                option 2:
                    grant_keyword ward to $created
                option 3:
                    grant_keyword drain to $created
        last_words:
            summon 1 #120441010
    keywords: [ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为 7/11（标准 +2/+2）；保留守护与谢幕曲：随机破坏 1 个敌方从者的能力。
**原文描述**
进化后 7/11：与进化前能力相同。
**结论**
通过

---

### 120321010 《魔书术师》
**PyAST**
```
card 120321010 "魔书术师" (Follower, clan=巫师, cost=9, atk=3, life=3, rarity=2):
    on_spellboost:
        modify_cost $self by -1
    keywords: [rush]
    fanfare:
        spellboost self:hand All by 2
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留突进（入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 120031020 《轮回的女神》
**PyAST**
```
card 120031020 "轮回的女神" (Follower, clan=中立, cost=10, atk=7, life=7, rarity=3):
    accelerate #120031020 (cost=1):
        on_play:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #114031020
                option 2:
                    add_to_hand 1 #109034010
    keywords: [ward]
    turn_end turn=Self:
        restore 7 life to self:leader
```
**真实效果**
进化后身材为 9/9（标准 +2/+2）；保留守护与自己的回合结束时回复自己主战者 7 点生命值的能力。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 120841030 《绝高无上·宽容》
**PyAST**
```
card 120841030 "绝高无上·宽容" (Follower, clan=复仇者, cost=30, atk=9, life=9, rarity=4):
    keywords: [storm]
    turn_start zone=Hand turn=Opponent:
        reduce_cost $self by ctr:damage_dealt_this_turn
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
进化后身材为 11/11（标准 +2/+2）；保留疾驰（入场曲除外）。
**原文描述**
进化后 11/11：与进化前能力相同。（入场曲 能力除外）
**结论**
通过
