# AOA 悠久学园 · 进化后效果补全与审阅

> 进度：85 / 85（通过 82 / 错误 3 / 悬置 0）

---

### 128011010 《聪颖的哥布林》
**PyAST**
```
card 128011010 "聪颖的哥布林" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        if count(opponent:board<Follower> All) >= 3 and count(self:board<Follower> other All) == 0:
            evolve $self
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 128111030 《剑兔》
**PyAST**
```
card 128111030 "剑兔" (Follower, clan=精灵, cost=1, atk=1, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +2/+2
            counter pp by 2
            evolve $self
    strike if is Evolved:
        restore 2 life to self:leader
```
**真实效果**
进化后 3/4。进化后攻击时，回复自己的主战者2点生命值。
**原文描述**
进化后 3/4：攻击时 回复自己的主战者2点生命值。
**结论**
通过

---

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
进化后 3/3。谢幕曲，增加1张《妖精的学习》到手牌中（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128141010 《嫩绿的新生·卡诗黛儿》
**PyAST**
```
card 128141010 "嫩绿的新生·卡诗黛儿" (Follower, clan=精灵, cost=1, atk=0, life=1, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            add_to_hand 1 #900144130
```
**真实效果**
进化后 2/3，无进化后效果。
**原文描述**
进化后 2/3：(无效果)
**结论**
通过

---

### 128341010 《童话公主·爱玛莉莉丝》
**PyAST**
```
card 128341010 "童话公主·爱玛莉莉丝" (Follower, clan=巫师, cost=1, atk=0, life=3, evolved_attack=0, evolved_life=7, rarity=4):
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
        add_to_hand 1 #900344160
    aura if is Evolved:
        damage_modifier DealtDelta amount=1 mask=Ability increase on self:leader
```
**真实效果**
进化后 0/7。潜行；受到伤害后仍未被破坏时随机触发「回复主战者1点生命」「抽1张牌」「魔力增幅1次」之一（每回合1次）；进化后只要在场，使自己主战者的能力伤害+1。
**原文描述**
进化后 0/7：潜行 
如果这个随从受到伤害后仍未被破坏，则会由「回复自己的主战者1点生命值」「抽取1张卡牌」「发动1次魔力增幅」之中，随机发动1种尚未发动的能力。
只要这个随从在战场上，给予自己的主战者「使自己的法术及主战者所造成的伤害+1」效果。
**结论**
错误（引擎缺口）：DamageSourceMask 仅支持 Combat/Ability/All，无法单独限定「法术及主战者」造成的伤害+1，此处以 mask=Ability 近似

---

### 128411010 《龙人前锋》
**PyAST**
```
card 128411010 "龙人前锋" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
    fanfare:
        if prop:Life($self) >= 3:
            evolve $self
```
**真实效果**
进化后 3/3。疾驰（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 3/3。谢幕曲，唤灵 2；随机使1个敌方随从变身为《骸骨士兵》（与进化前能力相同）。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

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
进化后 3/4。谢幕曲，抽取1张卡牌（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 5/3，无进化后效果。
**原文描述**
进化后 5/3：(无效果)
**结论**
通过

---

### 128731010 《优雅修练·露》
**PyAST**
```
card 128731010 "优雅修练·露" (Follower, clan=主教, cost=1, atk=0, life=1, evolved_attack=1, evolved_life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> All where has state Buffed) > 0:
            restore 1 life to self:leader
            evolve $self
    turn_end turn=Self if is Evolved:
        deal maxof:Attack(self:board<Follower> All) damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 1/2。进化后自己的回合结束时，随机给予1个敌方随从与「自己随从之最高攻击」等量的伤害。
**原文描述**
进化后 1/2：自己的回合结束时，随机给予1个敌方的随从与「自己的随从之最高攻击」等量的伤害。
**结论**
通过

---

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
            summon 2 #900711100
            grant_keyword storm to self:board<Follower> All where base_card_id==900711490
            grant_keyword ward to self:board<Follower> All where base_card_id==900711490
            evolve self:board<Follower> All where base_card_id==900711490
```
**真实效果**
进化后 3/4。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 128031010 《煌奏学徒·亨莉雅妲》
**PyAST**
```
card 128031010 "煌奏学徒·亨莉雅妲" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        if count(self:hand<Card> other All where has trait 学园) >= 3:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
    evolve:
        if count(self:hand<Card> All where has trait 学园) >= 3 and ctr:ep@self > ctr:ep@opp:
            gain_max_pp 1
```
**真实效果**
进化后 3/5。进化时，如果自己手牌中的学园卡为3张以上，且自己剩余的进化点多于敌方的进化点，则使自己的能量点最大值+1。
**原文描述**
进化后 3/5：进化时 如果自己手牌中的学园卡张数为3张以上，且自己剩余的进化点多于敌方的进化点，则会使自己的能量点最大值+1。（若该回合尚未进化解禁，则剩余进化点为0）
**结论**
通过

---

### 128031020 《盛放舞者》
**PyAST**
```
card 128031020 "盛放舞者" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        if count(self:board<Follower> other All where is Evolved) > 0:
            evolve $self
    last_words if is Evolved:
        draw 1
```
**真实效果**
进化后 4/3。进化后谢幕曲，抽取1张卡牌。
**原文描述**
进化后 4/3：谢幕曲 抽取1张卡牌。
**结论**
通过

---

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
进化后 5/3。突进（与进化前能力相同）。
**原文描述**
进化后 5/3：与进化前能力相同。
**结论**
通过

---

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
进化后 3/3。疾驰（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 3/3。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 4/4。突进（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128211020 《耿直的琢磨·托尼》
**PyAST**
```
card 128211020 "耿直的琢磨·托尼" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has trait 指挥官
        if ctr:rally >= 10:
            evolve $self
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 128211030 《企鹅武斗家》
**PyAST**
```
card 128211030 "企鹅武斗家" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900214010
    evolve:
        add_to_hand 1 #900214040
```
**真实效果**
进化后 4/4。进化时，增加1张《黄金首饰》到手牌中。
**原文描述**
进化后 4/4：进化时 增加1张黄金首饰卡牌到手牌中。
**结论**
通过

---

### 128241030 《约定之荣耀·高文》
**PyAST**
```
card 128241030 "约定之荣耀·高文" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=4):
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
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
```
**真实效果**
进化后 4/4。突进（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 128321020 《鲁纳尔的教会长·葛芮妮》
**PyAST**
```
card 128321020 "鲁纳尔的教会长·葛芮妮" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    turn_start turn=Opponent:
        if ctr:earth_sigil >= 3:
            add_to_hand 1 #900311080
    fanfare:
        summon 1 #900312010
    evolve:
        counter earth_sigil by 1
        debuff opponent:board<Follower> All -1/-1
```
**真实效果**
进化后 4/4。敌方回合开始时若自己场上蓄积为3以上则增加1张《真理的术式》到手牌中；进化时，使自己战场上的蓄积+1，并给予敌方随从全体-1/-1效果。
**原文描述**
进化后 4/4：敌方的回合开始时，如果自己战场上的蓄积 为3以上，则会增加1张真理的术式卡牌到手牌中。
进化时 使自己战场上的蓄积 +1。给予敌方的随从全体-1/-1效果。
**结论**
通过

---

### 128331010 《缔结之红莲·古蕾娅》
**PyAST**
```
card 128331010 "缔结之红莲·古蕾娅" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    aura:
        grant_keyword free_evolve to self:board<Follower> All where has trait 马纳历亚
    fanfare:
        add_to_hand 1 #900334050
```
**真实效果**
进化后 4/4。只要在场，自己的马纳历亚随从获得免费进化（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128421010 《虎鲸冲浪家》
**PyAST**
```
card 128421010 "虎鲸冲浪家" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        tutor self:deck<Follower> Random(1) where (has trait 学园 and base_card_id != 128421010)
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 128431020 《绯色贵公子·迪翁》
**PyAST**
```
card 128431020 "绯色贵公子·迪翁" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
        if prop:Life($self) >= 3:
            gain_max_pp 1
        if prop:Life($self) >= 7:
            recover_ep 1
```
**真实效果**
进化后 4/3。突进（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128441010 《龙之魔女·莉莉尤姆》
**PyAST**
```
card 128441010 "龙之魔女·莉莉尤姆" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        select self:hand Choose(1)
        discard $selected
        add_to_hand 1 #900444070
    evolve:
        select self:hand<Card> Random(1) where base_card_id==900444070
        reduce_cost $selected by 2
```
**真实效果**
进化后 4/4。进化时，随机使1张自己手牌中的《龙之创造》费用-2。
**原文描述**
进化后 4/4：进化时 随机使1张自己手牌中的龙之创造卡牌费用-2。
**结论**
通过

---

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
进化后 4/4。突进（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
    aura if is Evolved:
        grant_keyword ward to $self
```
**真实效果**
进化后 3/4。进化后获得守护；谢幕曲，抽取1张卡牌。
**原文描述**
进化后 3/4：守护 
谢幕曲 抽取1张卡牌。
**结论**
通过

---

### 128541020 《夜想教镰·玫美丹特》
**PyAST**
```
card 128541020 "夜想教镰·玫美丹特" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
```
**真实效果**
进化后 4/4。毁灭（进化时赋予主战者「使用含葬送入场曲卡牌时，跳过葬送重放其余入场曲1次」效果因引擎缺口未实现）。
**原文描述**
进化后 4/4：毁灭 
进化时 这场对战中，给予自己的主战者「当自己使用「拥有包含葬送 之入场曲 能力的卡牌」时，使该葬送 之外的入场曲 能力再发动1次」效果。主战者无法重复迭加此效果。
**结论**
错误（引擎缺口）：引擎暂不支持检测「入场曲是否包含葬送」及「跳过葬送部分仅重放其余入场曲能力」

---

### 128621020 《魔眼太妹》
**PyAST**
```
card 128621020 "魔眼太妹" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        grant_keyword heal_cap_one to opponent:leader [dur=UntilEndOfOpponentTurn]
    evolve:
        if is Vengeance(self:leader):
            modify_cost opponent:hand<Card> All by 1 [dur=UntilStartOfOwnTurn]
```
**真实效果**
进化后 4/4。进化时，如果反击状态已发动，则到下个自己的回合开始为止，使敌方手牌中的全部卡牌费用+1。
**原文描述**
进化后 4/4：进化时 如果反击 状态已发动，则到下个自己的回合开始为止，使敌方手牌中的全部卡牌费用+1。
**结论**
通过

---

### 128631010 《凶轮手·亚琉嘉》
**PyAST**
```
card 128631010 "凶轮手·亚琉嘉" (Follower, clan=吸血鬼, cost=2, atk=2, life=3, rarity=3):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword max_attacks_per_turn(2) to $self
        else:
            deal 2 damage to self:leader
    strike if is Evolved:
        restore 2 life to self:leader
```
**真实效果**
进化后 4/5。进化后攻击时，回复自己的主战者2点生命值。
**原文描述**
进化后 4/5：攻击时 回复自己的主战者2点生命值。
**结论**
通过

---

### 128641020 《逢魔校长·沃露嘉丝》
**PyAST**
```
card 128641020 "逢魔校长·沃露嘉丝" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
    evolve:
        set_stats self:leader to _/10
        grant_ability to self:leader unique="128641020_leader":
            aura:
                damage_modifier TakenCap amount=3 mask=All reduce on self:leader
```
**真实效果**
进化后 4/4。进化时，使自己主战者生命值最大值转变为10；这场对战中，给予自己主战者「受到的伤害如果为4以上则转变为3」效果（不可重复迭加）。
**原文描述**
进化后 4/4：进化时 使自己主战者生命值的最大值转变为10（剩余生命值如果为10以下，则不会随最大值而变动）。这场对战中，给予自己的主战者「受到的伤害如果为4以上，则会转变为3」效果。主战者无法重复迭加此效果。
**结论**
通过

---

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
进化后 4/4。自身被增益时抽1张牌（每回合1次）；自己主战者回复生命值时抽1张牌（每回合1次）（与进化前能力相同）。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 128721010 《恒心少女·琪蓝》
**PyAST**
```
card 128721010 "恒心少女·琪蓝" (Follower, clan=主教, cost=2, atk=1, life=2, rarity=2):
    keywords: [ward]
    fanfare:
        tutor self:deck<Card> Random(1) where (has clan 主教 and prop:Cost == 4 and (has kind Follower or has kind Amulet))
```
**真实效果**
进化后 3/4。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128741010 《异端指导者·贝尔迪俪亚》
**PyAST**
```
card 128741010 "异端指导者·贝尔迪俪亚" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    fuse: any:board All where has trait 学园
    on_fuse:
        restore 1 life to self:leader
    fanfare:
        if ctr:fuse_count >= 1:
            add_to_hand 1 #900744060
        select self:board<Follower> other Choose(1) -> $t
        grant_keyword rush to $t
        if has trait 学园($t):
            buff $t +1/+1
    evolve:
        restore 3 life to self:leader
```
**真实效果**
进化后 4/4。进化时，回复自己的主战者3点生命值。
**原文描述**
进化后 4/4：进化时 回复自己的主战者3点生命值。
**结论**
通过

---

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
进化后 4/4。守护；谢幕曲，增加1张《生产器械》到手牌中（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128821010 《悬浮车手》
**PyAST**
```
card 128821010 "悬浮车手" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        counter X on $self = count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园))
        if ctr:X >= 10:
            add_to_hand 1 #116421010
            set_cost self:hand<Card> All where base_card_id==900841460 to 1
        else:
            add_to_hand 1 #900011050
```
**真实效果**
进化后 3/5。疾驰（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128821020 《勤学工匠·霍弗乐》
**PyAST**
```
card 128821020 "勤学工匠·霍弗乐" (Follower, clan=复仇者, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where (has trait 机械 or has trait 学园)) >= 5:
            summon 1 #112321020
    last_words:
        summon 1 #900011050
```
**真实效果**
进化后 3/3。谢幕曲，召唤1个《生产器械》到战场上（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
    evolve:
        summon 1 #900811280
```
**真实效果**
进化后 3/5。进化时，召唤1个《改良型·悬丝傀儡》到战场上。
**原文描述**
进化后 3/5：进化时 召唤1个改良型·悬丝傀儡到战场上。
**结论**
通过

---

### 128021010 《青春物语·剑斗士与骸骨士兵》
**PyAST**
```
card 128021010 "青春物语·剑斗士与骸骨士兵" (Follower, clan=中立, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        summon 1 #900511010
    evolve:
        select self:board<Follower> Random(1) where (base_card_id==900511010 and not is Evolved)
        evolve $selected
```
**真实效果**
进化后 4/4。进化时，随机使1个自己未进化的《骸骨士兵》进化。
**原文描述**
进化后 4/4：进化时 随机使1个自己「未进化的骸骨士兵」进化。
**结论**
通过

---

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
    evolve:
        if has clan 精灵(opponent:leader) or has clan 巫师(opponent:leader):
            counter pp by 2
        if has clan 死灵术士(opponent:leader) or has clan 复仇者(opponent:leader):
            summon 2 #900811010
        if has clan 皇家护卫(opponent:leader) or has clan 龙族(opponent:leader):
            select opponent:board<Amulet> Choose(1)
            destroy $selected
        if has clan 吸血鬼(opponent:leader) or has clan 主教(opponent:leader):
            deal 4 damage to opponent:leader
```
**真实效果**
进化后 5/5。毁灭；进化时根据敌方主战者的职业触发对应效果：精灵/巫师回2PP；死灵术士/复仇者召唤2个《古老的创造物》；皇家护卫/龙族破坏1个敌方护符；吸血鬼/主教给予敌方主战者4点伤害。
**原文描述**
进化后 5/5：毁灭 
进化时 如果敌方主战者的职业为精灵或巫师，则会回复自己的能量点 2点。如果为唤灵师或超越者，则会召唤2个古老的创造物到战场上。如果为皇家护卫或龙族，则会破坏1个敌方的护符。如果为暗夜眷属或主教，则会给予敌方的主战者4点伤害。
**结论**
通过

---

### 128221010 《神准训练生》
**PyAST**
```
card 128221010 "神准训练生" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        if ctr:rally >= 10:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            deal 3 damage to opponent:leader
```
**真实效果**
进化后 5/5。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128241010 《校舍的黄昏·莉夏与奈诺》
**PyAST**
```
card 128241010 "校舍的黄昏·莉夏与奈诺" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    keywords: [bane]
    fanfare:
        if ctr:rally >= 15:
            add_to_hand 1 #900244010
            set_cost self:hand<Card> All where base_card_id==900211390 to 1
    evolve:
        summon 1 #104232010
```
**真实效果**
进化后 4/5。毁灭；进化时，召唤1个《炮击支援》到战场上。
**原文描述**
进化后 4/5：毁灭 
进化时 召唤1个炮击支援到战场上。
**结论**
通过

---

### 128321010 《手铃魔法师》
**PyAST**
```
card 128321010 "手铃魔法师" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900311050
        add_to_hand 1 #900311060
        set_cost self:hand<Card> All where (base_card_id==900341210 or base_card_id==900341220) to 1
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 128341020 《光艳之魔导·安》
**PyAST**
```
card 128341020 "光艳之魔导·安" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #102341020
        if count(self:hand<Card> history=PlayedThisMatch All where has trait 马纳历亚) >= 10:
            grant_keyword drain to self:hand<Card> All where base_card_id==102341020
    evolve:
        tutor self:deck<Card> Random(1) where has enhance
        counter pp by 1
```
**真实效果**
进化后 5/5。守护；进化时，随机将1张拥有爆能强化效果的卡牌由自己的牌堆抽取到手牌中，并回复自己的能量点1点。
**原文描述**
进化后 5/5：守护 
进化时 随机将1张「有爆能强化 效果的卡牌」，由自己的牌堆抽取到手牌中。回复自己的能量点 1点。
**结论**
通过

---

### 128411020 《伊普皮亚拉》
**PyAST**
```
card 128411020 "伊普皮亚拉" (Follower, clan=龙族, cost=3, atk=3, life=3, evolved_attack=3, evolved_life=7, rarity=2):
    keywords: [bane]
    fanfare:
        if overflow:
            evolve $self
    strike if is Evolved:
        draw 1
```
**真实效果**
进化后 3/7。毁灭；进化后攻击时，抽取1张卡牌。
**原文描述**
进化后 3/7：毁灭 
攻击时 抽取1张卡牌。
**结论**
通过

---

### 128431010 《全胜驭龙使》
**PyAST**
```
card 128431010 "全胜驭龙使" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=3):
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
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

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
进化后 3/3。疾驰（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 5/5。守护、能力无法破坏或使其消失（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128711020 《圣水神职者》
**PyAST**
```
card 128711020 "圣水神职者" (Follower, clan=主教, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        add_to_hand 1 #106724010
        set_cost self:hand<Card> All where base_card_id==900711510 to 0
        if ctr:pp_at_play >= 7:
            summon 2 #900711060
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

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
进化后 3/3。自己回合中自身被增益时给予敌方随从全体1点伤害，每回合上限10次（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128211010 《奋勇格斗家》
**PyAST**
```
card 128211010 "奋勇格斗家" (Follower, clan=皇家护卫, cost=4, atk=5, life=4, rarity=1):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #128211010
```
**真实效果**
进化后 7/6。突进（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 7/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128231010 《飞跃的双剑手》
**PyAST**
```
card 128231010 "飞跃的双剑手" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=3):
    keywords: [storm]
    fanfare:
        if count(self:board<Follower> other All where has trait 学园) > 0:
            buff $self +0/+2
        if ctr:rally >= 15:
            grant_keyword max_attacks_per_turn(2) to $self
            evolve $self
```
**真实效果**
进化后 5/5。疾驰（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128231020 《拣选的教员·韦斯》
**PyAST**
```
card 128231020 "拣选的教员·韦斯" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=1):
    aura if is Evolved:
        grant_keyword no_fanfare to opponent:leader
```
**真实效果**
进化后 6/6。进化后只要在场，给予敌方主战者「无法发动自己的入场曲能力」效果。
**原文描述**
进化后 6/6：只要这个随从在战场上，给予敌方的主战者「无法发动自己的入场曲 能力」效果。
**结论**
通过

---

### 128331020 《奇幻主教》
**PyAST**
```
card 128331020 "奇幻主教" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=3):
    on_enter on(self:board<Follower> All where has trait 西洋棋):
        deal 1 damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
    fanfare:
        summon 1 #900311090
    evolve:
        summon 1 #900311090
```
**真实效果**
进化后 5/6。每当其他西洋棋随从进入自己战场时给予敌方主战者与敌方随从全体1点伤害；进化时，召唤1个《奇幻士兵》到战场上。
**原文描述**
进化后 5/6：每当其他的西洋棋随从进入自己的战场时，给予敌方的主战者与敌方的随从全体1点伤害。
进化时 召唤1个奇幻士兵到战场上。
**结论**
通过

---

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
进化后 5/6。突进；自己回合结束时若葬送次数为5次以上则给予敌方主战者3点伤害（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 5/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 5/6。自己回合结束时回复主战者1点生命值并从牌堆随机抽取1张吸血鬼随从卡（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 5/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 6/6。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128741020 《华丽淑女·耶伦毕拉》
**PyAST**
```
card 128741020 "华丽淑女·耶伦毕拉" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=4):
    keywords: [ward]
    turn_end turn=Self:
        restore 1 life to self:leader
    evolve:
        grant_ability to self:leader unique="128741020_leader":
            on_healed turn=Self on(self:leader):
                buff self:board<Follower> All +1/+1
```
**真实效果**
进化后 5/5。守护；自己回合结束时回复主战者1点生命值；进化时，这场对战中给予自己主战者「自己回合中主战者回复生命值时，给予自己随从全体+1/+1」效果（不可重复迭加）。
**原文描述**
进化后 5/5：守护 
自己的回合结束时，回复自己的主战者1点生命值。
进化时 这场对战中，给予自己的主战者「自己的回合中，当自己的主战者回复生命值时，给予自己的随从全体+1/+1效果」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 128831010 《玩具记者》
**PyAST**
```
card 128831010 "玩具记者" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        grant_ability to self:leader:
            on_enter on(self:board<Follower> All where has trait 机械):
                grant_keyword rush to $trigger
    evolve:
        summon 3 #900011050
```
**真实效果**
进化后 5/6。进化时，召唤3个《生产器械》到战场上。
**原文描述**
进化后 5/6：进化时 召唤3个生产器械到战场上。
**结论**
通过

---

### 128121020 《农作精灵》
**PyAST**
```
card 128121020 "农作精灵" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            summon 2 #119111030
            evolve self:board<Follower> All where base_card_id==900141140
        else:
            summon 1 #119111030
            evolve $created
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 128141020 《幻想使役者·霏璃》
**PyAST**
```
card 128141020 "幻想使役者·霏璃" (Follower, clan=精灵, cost=5, atk=3, life=3, rarity=4):
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        counter pp by 1
    on_play on(self:leader):
        if ctr:combo == 3:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #101121070
            invoke_ability OnPlay on $created
        if ctr:combo == 6:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #126121020
            invoke_ability OnPlay on $created
        if ctr:combo == 9:
            destroy self:board<Follower> All where base_card_id==900111010
            summon 1 #109141030
```
**真实效果**
进化后 5/5。妖精进场时回1PP；第3/6/9张用牌时破坏全部妖精并召唤对应随从（与进化前能力相同）。
**原文描述**
进化后 5/5：与进化前能力相同。
**结论**
通过

---

### 128341030 《帝王巨像》
**PyAST**
```
card 128341030 "帝王巨像" (Follower, clan=巫师, cost=5, atk=5, life=5, rarity=4):
    accelerate #128341030 (cost=1):
        on_play:
            pay earth_sigil(1):
                summon 1 #102341020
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
进化后 7/7。自己回合结束时给予敌方主战者X点伤害，X为本场对战进入自己战场的泥尘巨像与守护者巨像总数（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128441020 《热血龙教师·乔》
**PyAST**
```
card 128441020 "热血龙教师·乔" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4):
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
    evolve:
        if prop:Life($self) >= 11:
            deal 7 damage to opponent:leader
```
**真实效果**
进化后 7/7。守护；进化时，如果这个随从的生命值为11以上，则给予敌方的主战者7点伤害。
**原文描述**
进化后 7/7：守护 
进化时 如果这个随从的生命值为11以上，则会给予敌方的主战者7点伤害。
**结论**
通过

---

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
进化后 6/5。突进、守护；谢幕曲，回复自己的主战者2点生命值（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128131020 《伐木斧的矮人》
**PyAST**
```
card 128131020 "伐木斧的矮人" (Follower, clan=精灵, cost=6, atk=6, life=6, rarity=3):
    fanfare [enhance(9)]:
        if count(self:cemetery<Follower> history=EnteredThisMatch All where has clan 精灵) >= 10:
            destroy opponent:board<Follower> Random(3) -> $d
            deal count($d) * 2 damage to opponent:leader
        else:
            destroy opponent:board<Follower> Random(1) -> $d
            deal count($d) * 2 damage to opponent:leader
        if ctr:pp_at_play >= 9:
            summon 1 #114141030
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 128221020 《妙才战略家》
**PyAST**
```
card 128221020 "妙才战略家" (Follower, clan=皇家护卫, cost=6, atk=6, life=6, rarity=2):
    fanfare:
        summon 2 #900211060
    evolve:
        add_to_hand 1 #101234010
        set_cost $created to 0
```
**真实效果**
进化后 8/8。进化时，增加1张《军师的妙计》到手牌中，并使其费用转变为0。
**原文描述**
进化后 8/8：进化时 增加1张军师的妙计卡牌到手牌中。使其费用转变为0。
**结论**
通过

---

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
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 128421020 《威严的龙人·刚培恩》
**PyAST**
```
card 128421020 "威严的龙人·刚培恩" (Follower, clan=龙族, cost=6, atk=5, life=5, rarity=2):
    accelerate #128421020 (cost=1):
        on_play:
            buff self:deck<Follower> All where has clan 龙 +0/+1
            deal 2 damage to opponent:board<Follower> Random(1)
    keywords: [ward]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+2
        if prop:Life($self) >= 7:
            evolve $self
    last_words if is Evolved:
        summon 1 #128421020
```
**真实效果**
进化后 7/7。守护；进化后谢幕曲，召唤1个《威严的龙人·刚培恩》到战场上。
**原文描述**
进化后 7/7：守护 
谢幕曲 召唤1个威严的龙人·刚培恩到战场上。
**结论**
通过

---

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
进化后 6/8，无进化后效果。
**原文描述**
进化后 6/8：(无效果)
**结论**
通过

---

### 128541030 《复活之神》
**PyAST**
```
card 128541030 "复活之神" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=4):
    on_reanimate turn=Self on(self:leader):
        pay shadow(6):
            grant_keyword storm to $trigger
    fanfare:
        reanimate(3)
    evolve:
        reanimate(3)
```
**真实效果**
进化后 5/8。自己回合中有随从因亡者召还进入自己战场时唤灵6给予其疾驰；进化时，发动亡者召还3。
**原文描述**
进化后 5/8：自己的回合中，当有随从因亡者召还 进入自己的战场时，唤灵 6； 给予该随从疾驰 效果。
进化时 发动亡者召还 3。
**结论**
通过

---

### 128641030 《坠狱之门》
**PyAST**
```
card 128641030 "坠狱之门" (Follower, clan=吸血鬼, cost=6, atk=4, life=8, evolved_attack=4, evolved_life=8, rarity=4):
    keywords: [cannot_evolve_with_ep]
    turn_end turn=Self:
        if is Vengeance(self:leader) and ctr:deck_cards_added_to_hand_this_turn >= 2 and ctr:wrath >= 7:
            evolve $self
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            evolve $self
    on_evolve:
        deal 8 damage to any:board<Follower> All
    last_words if is Evolved:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Follower> Random(1) where prop:Cost == maxof:Cost(self:deck<Follower> All) -> $d
                set_cost $d to 0
                lose_this_ability
```
**真实效果**
进化后 4/8。这个随从进化时，给予双方的随从全体8点伤害（包含自身）；进化后谢幕曲，下个自己的回合开始时，随机将1张费用最高的随从卡由自己的牌堆抽取到手牌中，并使其费用转变为0。
**原文描述**
进化后 4/8：这个随从进化时，给予双方的随从全体8点伤害。（包含这个随从）
谢幕曲 下个自己的回合开始时，随机将1张费用最高的随从卡，由自己的牌堆抽取到手牌中。使其费用转变为0。
**结论**
通过

---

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
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 128811030 《远古遗物》
**PyAST**
```
card 128811030 "远古遗物" (Follower, clan=复仇者, cost=6, atk=5, life=4, rarity=1):
    fanfare:
        summon 2 #900011050
        evolve self:board<Follower> All where (base_card_id==900011050 and not is Evolved)
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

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
进化后 5/7。疾驰；攻击时若本场对战自己被破坏的机械或学园随从为10个以上，则给予敌方主战者与敌方随从全体3点伤害（与进化前能力相同）。
**原文描述**
进化后 5/7：与进化前能力相同。
**结论**
通过

---

### 128011020 《远足巨灵》
**PyAST**
```
card 128011020 "远足巨灵" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=1):
    on_play on(self:hand<Card> All where has trait 学园):
        reduce_cost $self by 1
    keywords: [rush]
    aura if is Evolved:
        grant_keyword ward to $self
```
**真实效果**
进化后 8/8。进化后获得守护。
**原文描述**
进化后 8/8：守护
**结论**
通过

---

### 128241020 《英杰学园长·盖尔德鲁》
**PyAST**
```
card 128241020 "英杰学园长·盖尔德鲁" (Follower, clan=皇家护卫, cost=7, atk=6, life=6, rarity=4):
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
进化后 8/8。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128411030 《荒天圣龙》
**PyAST**
```
card 128411030 "荒天圣龙" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        buff self:hand<Follower> All where has clan 龙 +0/+2
        buff self:deck<Follower> All where has clan 龙 +0/+2
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        restore 5 life to self:leader
```
**真实效果**
进化后 7/7。进化时，给予1个敌方随从5点伤害，并回复自己的主战者5点生命值。
**原文描述**
进化后 7/7：进化时 给予1个敌方的随从5点伤害。回复自己的主战者5点生命值。
**结论**
通过

---

### 128531010 《幽灵钢琴家》
**PyAST**
```
card 128531010 "幽灵钢琴家" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        burial_rite 2 -> $b
        if count($b) == 2:
            summon 2 #128531010
    last_words:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
进化后 6/7。守护；谢幕曲，给予敌方主战者1点伤害并回复自己主战者1点生命值（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 6/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128541010 《殒术王·科里内路司》
**PyAST**
```
card 128541010 "殒术王·科里内路司" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        destroy opponent:board<Follower> All
        discover 4 from opponent:cemetery<Follower> history=DestroyedThisMatch distinct Random(4) offer=4 to Board where (prop:BaseCost >= 2 and prop:BaseCost <= 5)
```
**真实效果**
进化后 8/8（进化时增加1张《王者尸术》到手牌中的效果因缺少该衍生卡未实现）。
**原文描述**
进化后 8/8：进化时 增加1张王者尸术卡牌到手牌中。
**结论**
错误（引擎缺口）：衍生卡「王者尸术」尚未录入 pack.json

---

### 128441030 《塔拉斯克》
**PyAST**
```
card 128441030 "塔拉斯克" (Follower, clan=龙族, cost=8, atk=8, life=1, rarity=4):
    turn_start zone=Deck turn=Self on($self):
        if prop:Life($self) >= 11:
            invoke_self
    keywords: [rush, ward]
    fanfare:
        buff $self +0/+7
        deal 7 damage to opponent:leader
```
**真实效果**
进化后 10/3。突进、守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 10/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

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
进化后 9/9。守护（与进化前能力相同，入场曲除外）。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 128841030 《灾厄之匣·潘朵拉》
**PyAST**
```
card 128841030 "灾厄之匣·潘朵拉" (Follower, clan=复仇者, cost=8, atk=8, life=8, evolved_attack=8, evolved_life=8, rarity=4):
    keywords: [untouchable, not_be_attacked]
    fanfare:
        debuff opponent:board<Follower> All -8/-8
    evolve:
        set_stats opponent:leader to _/8
        if count(self:deck<Card> All) >= 2:
            banish self:deck<Card> Random(count(self:deck<Card> All) - 1)
```
**真实效果**
进化后 8/8。无法被敌方能力指定且无法被攻击；进化时，使敌方主战者生命值最大值转变为8，若自己牌堆卡牌为2张以上则使其余卡牌消失使牌堆剩余1张。
**原文描述**
进化后 8/8：无法被敌方的能力指定，并且无法对这个随从进行攻击。
进化时 使敌方主战者生命值的最大值转变为8（剩余生命值如果为8以下，则不会随最大值而变动）。如果自己牌堆中的卡牌张数为2以上，则会使牌堆的卡牌张数转变为1，并使其余卡牌消失。
**结论**
通过

---

### 128141030 《深根的多臂异种》
**PyAST**
```
card 128141030 "深根的多臂异种" (Follower, clan=精灵, cost=10, atk=1, life=1, evolved_attack=1, evolved_life=1, rarity=4):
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
    evolve:
        deal prop:Attack($self) damage to opponent:board<Follower> +leader All split
```
**真实效果**
进化后 1/1。守护；进化时，轮流给予敌方随从全体及敌方主战者共计与自身攻击力等量的伤害。
**原文描述**
进化后 1/1：守护 
进化时 轮流给予敌方的随从全体及敌方的主战者共计与「这个随从的攻击」等量的伤害。
**结论**
通过
