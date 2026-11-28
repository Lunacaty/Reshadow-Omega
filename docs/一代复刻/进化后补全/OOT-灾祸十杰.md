# OOT 灾祸十杰 · 进化后效果补全与审阅

> 进度：91 / 91（通过 88 / 错误 3 / 悬置 0）

---

### 110621020 《狂欲的信徒》
**PyAST**
```
card 110621020 "狂欲的信徒" (Follower, clan=吸血鬼, cost=1, atk=1, life=1, rarity=2):
    strike:
        deal 1 damage to self:leader
    last_words:
        deal 1 damage to opponent:leader
```
**真实效果**
进化后 3/3。攻击时，给予自己的主战者1点伤害；谢幕曲，给予敌方的主战者1点伤害。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 110821010 《唤来光明的发明家》
**PyAST**
```
card 110821010 "唤来光明的发明家" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    choice: #900822010
    choice: #900822020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900822010 or base_card_id==900822020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 110231010 《刺剑大师》
**PyAST**
```
card 110231010 "刺剑大师" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=3):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 2:
            buff $self +1/+1
        if ctr:pp_at_play >= 4:
            buff $self +1/+1
            grant_keyword bane to $self
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword ward to $self
        if ctr:pp_at_play >= 8:
            buff $self +1/+1
            grant_keyword rush to $self
        if ctr:pp_at_play >= 10:
            buff $self +1/+1
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 110421030 《侮蔑的信徒》
**PyAST**
```
card 110421030 "侮蔑的信徒" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            deal 1 damage to $selected
            draw 1
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 110141020 《冰晶皇族·蒂亚》
**PyAST**
```
card 110141020 "冰晶皇族·蒂亚" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            add_to_hand 1 #900141010
            set_cost self:hand<Follower> All where base_card_id==900141010 to 3
            if ctr:combo >= 5:
                set_cost self:hand<Follower> All where base_card_id==900141010 to 1
```
**真实效果**
进化后 3/3，无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 110011020 《刚毅的天使》
**PyAST**
```
card 110011020 "刚毅的天使" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +2/+2
```
**真实效果**
进化后 3/3。拥有【守护】。
**原文描述**
进化后 3/3：守护
**结论**
通过

---

### 110111020 《无戮的随从》
**PyAST**
```
card 110111020 "无戮的随从" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -1/-0 [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110331020 《真理的使徒》
**PyAST**
```
card 110331020 "真理的使徒" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:hand<Card> Choose(1) where has state HasOnSpellboost
        counter X on $self = ctr:spellboost
        discard $selected
        tutor self:deck<Card> Random(1) where (has state HasOnSpellboost and prop:BaseCost > prop:BaseCost($selected))
        spellboost self:hand All by ctr:X
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110721020 《安息的信徒》
**PyAST**
```
card 110721020 "安息的信徒" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            deal 1 damage to opponent:leader
```
**真实效果**
进化后 4/4。自己的回合结束时，若这个随从为未攻击状态，则给予敌方的主战者1点伤害。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 110011030 《哥布林斗士》
**PyAST**
```
card 110011030 "哥布林斗士" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #100011010
            option 2:
                add_to_hand 1 #105011030
```
**真实效果**
进化后 4/3，无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 110611030 《狂欲的随从》
**PyAST**
```
card 110611030 "狂欲的随从" (Follower, clan=吸血鬼, cost=2, atk=4, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    strike:
        if is CurrentAttackHitLeader($trigger):
            restore 2 life to self:leader
            restore 2 life to opponent:leader
```
**真实效果**
进化后 6/4。攻击并给予敌方主战者伤害后，回复双方主战者各2点生命值。
**原文描述**
进化后 6/4：自己的回合中，这个随从攻击并给予敌方的主战者伤害后，回复双方的主战者2点生命值。
**结论**
通过

---

### 110211030 《强夺的随从》
**PyAST**
```
card 110211030 "强夺的随从" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=1):
    clash:
        buff $self +1/+1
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
进化后 3/3。交战时，获得+1/+1，并从黄金短剑、黄金之杯、黄金之靴、黄金首饰之中随机增加1张卡牌到手牌中。
**原文描述**
进化后 3/3：与进化前能力相同。
**结论**
通过

---

### 110821020 《破坏的信徒》
**PyAST**
```
card 110821020 "破坏的信徒" (Follower, clan=复仇者, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            draw 2
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 110511030 《沉默的随从》
**PyAST**
```
card 110511030 "沉默的随从" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            select opponent:board<Follower> Choose(1)
            silence $selected
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110411030 《侮蔑的随从》
**PyAST**
```
card 110411030 "侮蔑的随从" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    on_damaged on($self) if prop:Life($trigger) > 0:
        draw 1
```
**真实效果**
进化后 4/4。受到伤害后若仍未被破坏，则抽取1张卡牌。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 110611020 《嗜血仓鼠》
**PyAST**
```
card 110611020 "嗜血仓鼠" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    on_damaged turn=Self max=1 on(self:leader):
        buff $self +1/+0
```
**真实效果**
进化后 3/5。自己的回合中，当自己的主战者受到伤害时，获得+1/+0（每回合限1次）。
**原文描述**
进化后 3/5：与进化前能力相同。
**结论**
通过

---

### 110811010 《流体操纵者》
**PyAST**
```
card 110811010 "流体操纵者" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            spawn 1 #900811070 to Deck
            spawn 1 #900811080 to Deck
        else:
            spawn 1 #900811070 to Deck
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110311010 《马纳历亚骑士·欧文》
**PyAST**
```
card 110311010 "马纳历亚骑士·欧文" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has trait 马纳历亚 and base_card_id != 110311010)
```
**真实效果**
进化后 3/4，无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 110711010 《神鸟修道女》
**PyAST**
```
card 110711010 "神鸟修道女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 1 #101713050
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110721010 《独角兽骑士》
**PyAST**
```
card 110721010 "独角兽骑士" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=2):
    choice: #900721040
    choice: #900724020
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900721040 or base_card_id==900724020)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 3/5，无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 110831020 《抗争领导者·露琪娜》
**PyAST**
```
card 110831020 "抗争领导者·露琪娜" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        grant_keyword cannot_destroy to self:board<Follower> All where has clan 复仇者
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110131030 《水晶指挥家·莉莉》
**PyAST**
```
card 110131030 "水晶指挥家·莉莉" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=3, evolved_attack=2, evolved_life=2):
    fanfare:
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+0
        if ctr:combo >= 5:
            buff self:board<Follower> All +0/+1
    evolve:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
```
**真实效果**
进化后 2/2。进化时，选择1个自己的其他随从，使其获得+2/+2。
**原文描述**
进化后 2/2：进化时 给予1个自己的其他随从+2/+2效果。
**结论**
通过

---

### 110441030 《暴龙·伊达政宗》
**PyAST**
```
card 110441030 "暴龙·伊达政宗" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare:
        if ctr:max_pp >= 10:
            grant_keyword rush to self:board<Follower> All where has clan 龙
            damage_modifier TakenCap amount=0 mask=All reduce on self:board<Follower> All where has clan 龙 [dur=ThisTurn]
```
**真实效果**
进化后 4/4。拥有【必杀】。
**原文描述**
进化后 4/4：毁灭
**结论**
通过

---

### 110321010 《真理的信徒》
**PyAST**
```
card 110321010 "真理的信徒" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=2):
    accelerate #110321010 (cost=1):
        on_play:
            restore 1 life to self:leader
    fanfare:
        restore 1 life to self:leader
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 110711030 《安息的随从》
**PyAST**
```
card 110711030 "安息的随从" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=1):
    turn_end turn=Self:
        if not has state AttackedThisTurn($self):
            restore 1 life to self:leader
            restore 1 life to self:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            grant_keyword ward to $self
```
**真实效果**
进化后 3/6。自己的回合结束时，若这个随从为未攻击状态，则回复自己的主战者与自己的随从全体各1点生命值。
**原文描述**
进化后 3/6：自己的回合结束时，如果这个随从为未攻击状态，则会回复自己的主战者与自己的随从全体1点生命值。
**结论**
通过

---

### 110641010 《狂欲灾杰·巴娜蕾卡》
**PyAST**
```
card 110641010 "狂欲灾杰·巴娜蕾卡" (Follower, clan=吸血鬼, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        if ctr:wrath >= 7:
            select opponent:board<Follower> Choose(1)
            destroy $selected
            buff $self +1/+1
            grant_keyword storm to $self
    turn_start turn=Opponent:
        if ctr:wrath > 0:
            buff $self +1/+1
```
**真实效果**
进化后 3/5。敌方的回合开始时，若上个自己的回合中自己的主战者已受到伤害（`ctr:wrath > 0`），则获得+1/+1。
**原文描述**
进化后 3/5：敌方的回合开始时，如果上个自己的回合中自己的主战者已受到伤害，则会获得+1/+1效果。
**结论**
通过

---

### 110221030 《强夺的信徒》
**PyAST**
```
card 110221030 "强夺的信徒" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [ambush]
    on_play on(self:hand<Card> All where (base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070)):
        buff $self +0/+1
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
进化后 4/4。拥有【潜行】。每当自己使用财宝卡牌时，获得+0/+1。攻击时，从黄金短剑、黄金之杯、黄金之靴、黄金首饰之中随机增加1张卡牌到手牌中。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 110241010 《强夺灾杰·奥克托丽丝》
**PyAST**
```
card 110241010 "强夺灾杰·奥克托丽丝" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=4):
    fanfare [enhance(8)]:
        select opponent:board<Follower> Choose(1) where has state HasLastWords
        steal_last_words from $selected
        if ctr:pp_at_play >= 8:
            buff $self +2/+2
            grant_keyword free_evolve to $self
            counter pp by 2
    evolve:
        modes Random(pick=2):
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
进化后 4/5。进化时，从黄金短剑、黄金之杯、黄金之靴、黄金首饰之中随机选择不同的2张增加到手牌中。
**原文描述**
进化后 4/5：进化时 由黄金短剑、黄金之杯、黄金之靴、黄金首饰之中，随机增加不同的2张卡牌到手牌中。
**结论**
通过

---

### 110811030 《破坏的随从》
**PyAST**
```
card 110811030 "破坏的随从" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has clan 复仇者) > 1:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            destroy $selected
            deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 110521020 《沉默的信徒》
**PyAST**
```
card 110521020 "沉默的信徒" (Follower, clan=死灵术士, cost=3, atk=1, life=4, rarity=2):
    keywords: [ward]
    clash:
        if has storm($opposing) or has rush($opposing):
            debuff $opposing -2/-0
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
进化后 3/6。拥有【守护】。交战时，若与这个随从交战的随从拥有疾驰或突进，则给予该随从-2/-0。
**原文描述**
进化后 3/6：守护 
交战时 如果与这个随从交战的随从有疾驰 或突进 效果，则会给予该随从-2/-0效果。
**结论**
通过

---

### 110541020 《沉默灾杰·鲁鲁纳伊》
**PyAST**
```
card 110541020 "沉默灾杰·鲁鲁纳伊" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        pay shadow(3):
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                on_play on(self:hand<Spell> All):
                    modify_cost $trigger by 3
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 110211020 《年迈的领导者》
**PyAST**
```
card 110211020 "年迈的领导者" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 3 #900211030
```
**真实效果**
进化后 4/5，无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 110411010 《龙首巨蛇》
**PyAST**
```
card 110411010 "龙首巨蛇" (Follower, clan=龙族, cost=3, atk=3, life=2, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            buff $self +4/+4
    turn_start turn=Opponent:
        if has state Damaged($self):
            summon 1 #110411010
```
**真实效果**
进化后 5/4。敌方的回合开始时，若这个随从已受到伤害，则召唤1只龙首巨蛇到战场上。
**原文描述**
进化后 5/4：敌方的回合开始时，如果这个随从已受到伤害，则会召唤1只龙首巨蛇到战场上。
**结论**
通过

---

### 110221020 《豪爽的海贼》
**PyAST**
```
card 110221020 "豪爽的海贼" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2, evolved_attack=6, evolved_life=6):
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 110141030 《森之女王·莉莎》
**PyAST**
```
card 110141030 "森之女王·莉莎" (Follower, clan=精灵, cost=3, atk=1, life=3, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> sort=Cost Random(1) offer=1 to Hand where has clan 精灵
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Hand where has clan 精灵
                lose_this_ability
```
**真实效果**
进化后 3/5。谢幕曲，下个自己的回合开始时，随机将1张费用最高的精灵随从卡由自己的牌堆抽取到手牌中。
**原文描述**
进化后 3/5：谢幕曲 下个自己的回合开始时，随机将1张费用最高的精灵随从卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 110331030 《马纳历亚龙人公主·古蕾娅》
**PyAST**
```
card 110331030 "马纳历亚龙人公主·古蕾娅" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
```
**真实效果**
进化后 4/5。拥有【守护】；缺少进化时抉择增加「古蕾娅的炎热之术」（OOT版）或「古蕾娅的灼热之术」（OOT版）到手牌中的效果。
**原文描述**
进化后 4/5：·古蕾娅的炎热之术
·古蕾娅的灼热之术
进化时 增加1张抉择 所指定的卡牌到手牌中。
---------- 
守护
**结论**
错误（引擎缺口）：进化时抉择的衍生物「古蕾娅的炎热之术」（OOT版，2费打敌方全体随从2）与「古蕾娅的灼热之术」（OOT版，6费打敌方主战者与全体随从3）尚未收录于卡池，且 choice 机制目前仅绑定入场曲。

---

### 110411020 《驭龙射手》
**PyAST**
```
card 110411020 "驭龙射手" (Follower, clan=龙族, cost=4, atk=2, life=2, rarity=1):
    keywords: [not_be_attacked]
    on_attack turn=Opponent on(opponent:board<Follower> All):
        if is CurrentAttackHitLeader($trigger):
            deal 2 damage to $trigger
            lose_this_ability
```
**真实效果**
进化后 4/4。无法被攻击；敌方的回合中，当敌方随从对自己的主战者进行攻击时，给予该随从2点伤害，并失去此能力。
**原文描述**
进化后 4/4：与进化前能力相同。
**结论**
通过

---

### 110121020 《无戮的信徒》
**PyAST**
```
card 110121020 "无戮的信徒" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        debuff $selected -4/-0 [dur=UntilEndOfOpponentTurn]
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 110511020 《邪恶之棺》
**PyAST**
```
card 110511020 "邪恶之棺" (Follower, clan=死灵术士, cost=4, atk=2, life=2, rarity=1, evolved_attack=3, evolved_life=3):
    last_words:
        reanimate(2)
    evolve:
        summon 3 #900511020
```
**真实效果**
进化后 3/3。谢幕曲，亡者召还 2；进化时，召唤3个怨灵到战场上。
**原文描述**
进化后 3/3：谢幕曲 亡者召还 2
进化时 召唤3个怨灵到战场上。
**结论**
通过

---

### 110221010 《阿洛伊代》
**PyAST**
```
card 110221010 "阿洛伊代" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=2):
    choice: #900224030
    choice: #900224040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900224030 or base_card_id==900224040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 110731010 《安息的使徒》
**PyAST**
```
card 110731010 "安息的使徒" (Follower, clan=主教, cost=4, atk=1, life=4, rarity=3, evolved_attack=1, evolved_life=4):
    keywords: [bane]
    turn_end turn=Self if is Evolved:
        if not has state AttackedThisTurn($self):
            select opponent:board<Follower> sort=Attack-desc Random(1)
            destroy $selected
```
**真实效果**
进化后 1/4。拥有【必杀】。进化后自己的回合结束时，若这个随从为未攻击状态，则随机破坏1个攻击力最高的敌方随从。
**原文描述**
进化后 1/4：毁灭 
自己的回合结束时，如果这个随从为未攻击状态，则会破坏1个攻击力最高的敌方随从（如果攻击力最高的随从为复数时，则会随机在其中选择1个）。
**结论**
通过

---

### 110741020 《安息灾杰·玛温》
**PyAST**
```
card 110741020 "安息灾杰·玛温" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        counter max_pp by 1 [owner=Opponent]
        advance_countdown opponent:board<Amulet> All by 1
        restore 1 life to opponent:leader
        draw 1 [owner=Opponent]
        gain_max_pp 1
        advance_countdown self:board<Amulet> All by 1
        restore 1 life to self:leader
        draw 1
    aura if is Evolved:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
```
**真实效果**
进化后 6/6。进化后具有常驻效果：这个随从受到的所有伤害如果为4以上，则转变为3。
**原文描述**
进化后 6/6：这个随从受到的伤害如果为4以上，则会转变为3。
**结论**
通过

---

### 110831010 《破坏的使徒》
**PyAST**
```
card 110831010 "破坏的使徒" (Follower, clan=复仇者, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Follower> other All where has clan 复仇者) > 0:
            select self:board<Follower> other Choose(1) where has clan 复仇者
            spawn_copy 1 of $selected to Hand
            destroy $selected
            reduce_cost self:hand<Card> All where base_card_id==prop:BaseCardId($selected) by 3
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 110841010 《破坏灾杰·莉洁纳》
**PyAST**
```
card 110841010 "破坏灾杰·莉洁纳" (Follower, clan=复仇者, cost=4, atk=1, life=4, rarity=4):
    keywords: [bane, cannot_destroy]
```
**真实效果**
进化后 3/6。拥有【必杀】与【能力无法破坏】；缺少进化时增加1张「圣白破坏的创造物」到手牌中的效果。
**原文描述**
进化后 3/6：毁灭 
卡牌的能力无法破坏这个随从。
进化时 增加1张圣白破坏的创造物卡牌到手牌中。
**结论**
错误（引擎缺口）：进化时增加到手牌的衍生物「圣白破坏的创造物」（及后续衍生「漆黑破坏的创造物」）尚未收录于 sv1-oot 或其他卡包中。

---

### 110531020 《沉默的使徒》
**PyAST**
```
card 110531020 "沉默的使徒" (Follower, clan=死灵术士, cost=4, atk=3, life=4, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where has ward
        destroy $selected
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 110431010 《侮蔑的使徒》
**PyAST**
```
card 110431010 "侮蔑的使徒" (Follower, clan=龙族, cost=4, atk=1, life=5, rarity=3):
    keywords: [storm]
    on_damaged on($self) if prop:Life($trigger) > 0:
        buff $self +2/+0
```
**真实效果**
进化后 3/7。拥有【疾驰】。受到伤害后若仍未被破坏，则获得+2/+0。
**原文描述**
进化后 3/7：与进化前能力相同。
**结论**
通过

---

### 110621010 《黑暗元素》
**PyAST**
```
card 110621010 "黑暗元素" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisTurn All) > 0:
            deal 2 damage to opponent:board<Follower> Choose(1)
    last_words:
        if not is Vengeance(self:leader):
            deal 4 damage to self:leader
```
**真实效果**
进化后 6/6。谢幕曲，若复仇状态未发动，则给予自己的主战者4点伤害。
**原文描述**
进化后 6/6：谢幕曲 如果复仇 状态未发动，则会给予自己的主战者4点伤害。
**结论**
通过

---

### 110631020 《佛劳洛斯》
**PyAST**
```
card 110631020 "佛劳洛斯" (Follower, clan=吸血鬼, cost=4, atk=5, life=3, rarity=3):
    on_damaged zone=Deck turn=Self on(self:leader):
        if ctr:leader_damaged_this_turn == 4:
            if prop:TurnIndex >= 3 and count(self:board<Follower> All where base_card_id==110631020) == 0:
                invoke_self
    last_words:
        if is Evolved($self):
            restore 5 life to self:leader
        else:
            restore 3 life to self:leader
```
**真实效果**
进化后 7/5。谢幕曲，进化后回复自己的主战者5点生命值（进化前为3点）。
**原文描述**
进化后 7/5：谢幕曲 回复自己的主战者5点生命值。
**结论**
通过

---

### 110421010 《狮鹫兽守卫》
**PyAST**
```
card 110421010 "狮鹫兽守卫" (Follower, clan=龙族, cost=4, atk=3, life=4, rarity=2):
    keywords: [ward]
    fanfare:
        if overflow:
            buff $self +0/+3
```
**真实效果**
进化后 5/6。拥有【守护】。
**原文描述**
进化后 5/6：守护
**结论**
通过

---

### 110841020 《机动铠甲》
**PyAST**
```
card 110841020 "机动铠甲" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=4):
    keywords: [ward]
    turn_end zone=Deck turn=Self:
        if count(self:shadow<Card> history=DestroyedThisMatch All where has trait 创造物) >= 10:
            invoke_self
    evolve:
        move self:deck<Follower> Random(1) where (has trait 创造物 and prop:Cost <= 3) to Board
```
**真实效果**
进化后 5/6。拥有【守护】。进化时，随机将1张费用为3以下的创造物随从卡由自己的牌堆召唤到战场上。
**原文描述**
进化后 5/6：守护 
进化时 随机将1张费用为3以下的创造物随从卡，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 110211010 《粗蛮的女战士》
**PyAST**
```
card 110211010 "粗蛮的女战士" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=1):
    clash:
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 5/6。交战时，随机给予1个敌方随从1点伤害。
**原文描述**
进化后 5/6：与进化前能力相同。
**结论**
通过

---

### 110031010 《爆烈佣兵·菲娜》
**PyAST**
```
card 110031010 "爆烈佣兵·菲娜" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
    evolve:
        destroy opponent:board<Follower> All where prop:Cost <= 1
```
**真实效果**
进化后 5/5。进化时，破坏全部费用为1以下的敌方随从。
**原文描述**
进化后 5/5：进化时 破坏全部费用为1以下的敌方随从。
**结论**
通过

---

### 110521010 《冥界斗犬·欧特鲁斯》
**PyAST**
```
card 110521010 "冥界斗犬·欧特鲁斯" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        if count(opponent:board<Follower> All) > 0:
            pay shadow(3):
                select opponent:board<Follower> Choose(1)
                deal 4 damage to $selected
```
**真实效果**
进化后 6/5，无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 110111010 《震怒的山神》
**PyAST**
```
card 110111010 "震怒的山神" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    strike:
        if is Evolved($self):
            buff $self +2/+0
        else:
            buff $self +1/+0
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword rush to $self
```
**真实效果**
进化后 5/6。攻击时，进化后获得+2/+0（进化前为+1/+0）。
**原文描述**
进化后 5/6：攻击时 获得+2/+0效果。
**结论**
通过

---

### 110611010 《炎蛇剑士》
**PyAST**
```
card 110611010 "炎蛇剑士" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        summon 2 #900611020
        if ctr:pp_at_play >= 8:
            grant_keyword rush to self:board<Follower> All where base_card_id==900611020
            grant_keyword bane to self:board<Follower> All where base_card_id==900611020
```
**真实效果**
进化后 4/4，无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 110031030 《神弓座天使·莉莉耶尔》
**PyAST**
```
card 110031030 "神弓座天使·莉莉耶尔" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=3):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:leader [dur=UntilEndOfOpponentTurn]
            damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> All [dur=UntilEndOfOpponentTurn]
    evolve:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
```
**真实效果**
进化后 5/5。进化时，选择敌方的主战者或1个敌方的随从，给予2点伤害。
**原文描述**
进化后 5/5：进化时 给予敌方的主战者或1个敌方的随从2点伤害。
**结论**
通过

---

### 110741030 《救济的圣狮》
**PyAST**
```
card 110741030 "救济的圣狮" (Follower, clan=主教, cost=4, atk=2, life=5, rarity=4):
    accelerate #110741030 (cost=1):
        on_play:
            add_to_hand 1 #108714010
    keywords: [ward]
    evolve:
        add_to_hand 1 #108714010 -> $c
        set_cost $c to 0
```
**真实效果**
进化后 4/7。拥有【守护】。进化时，增加1张「圣狮结晶」到手牌中，并使该卡牌的费用转变为0。
**原文描述**
进化后 4/7：守护 
进化时 增加1张圣狮结晶卡牌到手牌中，并使该卡牌的费用转变为0。
**结论**
通过

---

### 110541030 《欧西里斯》
**PyAST**
```
card 110541030 "欧西里斯" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=4):
    strike:
        gain_shadows 2
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_ability to $selected:
            last_words:
                draw 1
    last_words if is Evolved:
        pay shadow(5):
            reanimate(3)
            reanimate(1)
```
**真实效果**
进化后 6/5。攻击时，自己的墓场+2。进化后具有谢幕曲：死灵术 5，亡者召还 3、亡者召还 1。
**原文描述**
进化后 6/5：攻击时 自己的墓场+2。
谢幕曲 死灵术 5； 亡者召还 3、亡者召还 1
**结论**
通过

---

### 110631030 《恶魔偶像·朵莉露》
**PyAST**
```
card 110631030 "恶魔偶像·朵莉露" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    choice: #900631030
    choice: #900634010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900631030 or base_card_id==900634010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/5，无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 110431020 《白垩龙骑士》
**PyAST**
```
card 110431020 "白垩龙骑士" (Follower, clan=龙族, cost=4, atk=3, life=4, rarity=3):
    choice: #103331020 if overflow
    choice: #900434040 if overflow
    fanfare:
        if overflow:
            select self:hand<Card> Choose(1) where (base_card_id==900434030 or base_card_id==900434040)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 5/6，无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 110041010 《至尊灾杰·麦哲佩恩》
**PyAST**
```
card 110041010 "至尊灾杰·麦哲佩恩" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        if distinct(self:deck<Card> other All) == count(self:deck<Card> other All):
            grant_ability to self:leader:
                turn_end turn=Self:
                    if count(self:board<Follower> All) == 1:
                        buff self:board<Follower> Random(1) +2/+2
                    deal 2 damage to opponent:board<Follower> Random(1)
                    deal 2 damage to opponent:leader
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 110131020 《无戮的使徒》
**PyAST**
```
card 110131020 "无戮的使徒" (Follower, clan=精灵, cost=5, atk=3, life=6, rarity=3):
    turn_end turn=Self:
        restore count(opponent:board<Follower> All) life to self:leader
    fanfare:
        tutor self:deck<Spell> Random(1) where prop:Cost <= 1
```
**真实效果**
进化后 5/8。自己的回合结束时，回复自己的主战者与敌方战场上的随从数等量的生命值。
**原文描述**
进化后 5/8：自己的回合结束时，回复自己的主战者与「敌方战场上的随从数」等量的生命值。
**结论**
通过

---

### 110631010 《狂欲的使徒》
**PyAST**
```
card 110631010 "狂欲的使徒" (Follower, clan=吸血鬼, cost=5, atk=5, life=4, rarity=3):
    fanfare:
        deal 2 damage to self:leader
        draw 2
        deal 1 damage to opponent:leader
        draw 1 [owner=Opponent]
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 110031020 《饥饿的使徒》
**PyAST**
```
card 110031020 "饥饿的使徒" (Follower, clan=中立, cost=5, atk=5, life=4, rarity=3):
    fanfare:
        select any:board<Follower> other Choose(1)
        buff $selected +3/+0
        grant_ability to $selected:
            strike:
                deal 3 damage to $self
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 110121010 《胡蜂士兵》
**PyAST**
```
card 110121010 "胡蜂士兵" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=2):
    choice: #900121010
    choice: #900124030
    fanfare:
        if ctr:combo >= 3:
            add_to_hand 1 #900121010
            add_to_hand 1 #900124030
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900121010 or base_card_id==900124030)
            spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 7/6，无进化后效果。
**原文描述**
进化后 7/6：(无效果)
**结论**
通过

---

### 110231020 《强夺的使徒》
**PyAST**
```
card 110231020 "强夺的使徒" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=3):
    on_play on(self:hand<Card> All where (base_card_id==900211040 or base_card_id==900211050 or base_card_id==900211060 or base_card_id==900211070)):
        deal 2 damage to opponent:board<Follower> Random(1)
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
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
进化后 6/7。每当自己使用财宝卡牌时，随机给予1个敌方随从2点伤害。
**原文描述**
进化后 6/7：每当自己使用财宝卡牌时，随机给予1个敌方的随从2点伤害。
**结论**
通过

---

### 110441010 《侮蔑灾杰·嘉尔缪》
**PyAST**
```
card 110441010 "侮蔑灾杰·嘉尔缪" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4, evolved_attack=5, evolved_life=5):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            deal 1 damage to self:board<Follower> All
            deal 1 damage to opponent:board<Follower> All
    on_damaged turn=Self on($self) if prop:Life($trigger) > 0:
        evolve $self
    on_damaged max=1 on($self) if (is Evolved($self) and prop:Life($trigger) > 0):
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```
**真实效果**
进化后 5/5。进化后受到伤害且仍未被破坏时，随机给予1个敌方随从3点伤害，并给予敌方的主战者3点伤害（每回合限1次）。
**原文描述**
进化后 5/5：如果这个随从受到伤害后仍未被破坏，则会随机给予1个敌方的随从3点伤害，并给予敌方的主战者3点伤害。（每个回合仅发动1次）
**结论**
通过

---

### 110541010 《冥界守卫犬·凯尔贝洛斯》
**PyAST**
```
card 110541010 "冥界守卫犬·凯尔贝洛斯" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900511130
        summon 1 #900511140
    evolve:
        grant_ability to self:board<Follower> other All:
            last_words:
                deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后 5/5。进化时，使自己的其他随从全体获得「谢幕曲：随机给予1个敌方随从1点伤害」。
**原文描述**
进化后 5/5：进化时 使自己的其他随从全体获得「谢幕曲 随机给予1个敌方的随从1点伤害」效果。
**结论**
通过

---

### 110511010 《冥界骑兵》
**PyAST**
```
card 110511010 "冥界骑兵" (Follower, clan=死灵术士, cost=5, atk=3, life=5, rarity=1):
    keywords: [rush]
    fanfare:
        pay shadow(4):
            deal 2 damage to opponent:leader
```
**真实效果**
进化后 5/7。拥有【突进】。
**原文描述**
进化后 5/7：突进
**结论**
通过

---

### 110231030 《狩猎巨人的剑士》
**PyAST**
```
card 110231030 "狩猎巨人的剑士" (Follower, clan=皇家护卫, cost=5, atk=5, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Attack >= 6
        destroy $selected
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 110341030 《奥利哈钢巨像》
**PyAST**
```
card 110341030 "奥利哈钢巨像" (Follower, clan=巫师, cost=7, atk=5, life=5, rarity=3):
    accelerate #110341030 (cost=2):
        on_play:
            counter X on $self = ctr:earth_sigil
            if ctr:X > 0:
                pay earth_sigil(ctr:X):
                    summon split:X(3)#0 #900311020
                    repeat split:X(3)#1 times:
                        summon 1 #900312010
                    repeat split:X(3)#2 times:
                        deal 3 damage to opponent:leader
    fanfare:
        add_to_hand 1 #900311020
        add_to_hand 1 #900311080
    last_words:
        summon 2 #900312010
        add_to_hand 1 #110341030 -> $c
        set_cost $c to 7
```
**真实效果**
进化后 7/7。谢幕曲，召唤2个大地之魔片到战场上，增加1张奥利哈钢巨像到手牌中并使其费用转变为7。（注：原进化前 PyAST 多出错误的 fanfare）
**原文描述**
进化后 7/7：谢幕曲 召唤2个土之魔片到战场上。增加1张奥利哈钢巨像卡牌到手牌中，并使该卡牌的费用转变为7。
**结论**
错误：原卡多出不存在的 fanfare 效果；进化后描述的谢幕曲已按卡面补全。

---

### 110731020 《暴行神父》
**PyAST**
```
card 110731020 "暴行神父" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=3):
    keywords: [ward]
    fanfare:
        draw 1
    on_evolve:
        remove_keyword ward from $self
    evolve:
        select opponent:board<Follower> Choose(1) where has state AttackedThisTurn
        destroy $selected
```
**真实效果**
进化后 6/6。这个随从进化时失去【守护】；进化时，选择1个已攻击状态的敌方随从并将其破坏。
**原文描述**
进化后 6/6：（没有守护效果）
进化时 破坏1个为已攻击状态的敌方随从。
**结论**
通过

---

### 110641030 《暗黑恶魔·米尔兰特》
**PyAST**
```
card 110641030 "暗黑恶魔·米尔兰特" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
        if count(self:hand<Card> other All) <= 2:
            grant_keyword drain to $self
        if count(self:hand<Card> other All) == 0:
            buff $self +3/+1
```
**真实效果**
进化后 6/7，无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 110241030 《战地歌姬·玛格诺莉雅》
**PyAST**
```
card 110241030 "战地歌姬·玛格诺莉雅" (Follower, clan=皇家护卫, cost=5, atk=1, life=5, rarity=4, evolved_attack=2, evolved_life=6):
    turn_end turn=Self:
        buff self:board<Follower> All where has trait 士兵 +1/+1
    evolve:
        move self:deck<Follower> Random(1) where prop:Cost == 2 to Board
        move self:deck<Follower> Random(1) where prop:Cost == 1 to Board
```
**真实效果**
进化后 2/6。自己的回合结束时，使自己的士兵随从全体获得+1/+1。进化时，随机将费用为2的随从卡与费用为1的随从卡各1张由自己的牌堆召唤到战场上。
**原文描述**
进化后 2/6：自己的回合结束时，给予自己的士兵随从全体+1/+1效果。
进化时 随机将费用为2的随从卡与费用为1的随从卡各1张，由自己的牌堆召唤到战场上。
**结论**
通过

---

### 110531030 《暗堕之魔鸦》
**PyAST**
```
card 110531030 "暗堕之魔鸦" (Follower, clan=死灵术士, cost=5, atk=5, life=5, rarity=3):
    choice: #900533010
    choice: #900534010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900533010 or base_card_id==900534010)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 7/7，无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 110011010 《斯卡萨哈》
**PyAST**
```
card 110011010 "斯卡萨哈" (Follower, clan=中立, cost=6, atk=4, life=4, rarity=1):
    accelerate #110011010 (cost=3):
        on_play:
            select self:board<Follower> Choose(1)
            buff $selected +2/+2
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 110531010 《冥河引渡者·凯伦》
**PyAST**
```
card 110531010 "冥河引渡者·凯伦" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=3, evolved_attack=5, evolved_life=5):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 死灵术士 and prop:Cost == 5)
    evolve:
        pay shadow(5):
            select self:hand<Follower> Choose(1) where has clan 死灵术士
            reduce_cost $selected by 5 [dur=ThisTurn]
```
**真实效果**
进化后 5/5。进化时，死灵术 5，选择手牌中的1张死灵术士随从卡，到回合结束为止使其费用-5。
**原文描述**
进化后 5/5：进化时 死灵术 5； 到回合结束为止，使1张手牌中的死灵术师随从卡费用-5。
**结论**
通过

---

### 110841030 《外界之理》
**PyAST**
```
card 110841030 "外界之理" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        banish self:deck<Card> All
        spawn 10 #900811020 to Deck
        spawn 10 #900811040 to Deck
        spawn 10 #900811040 to Deck
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 110311020 《真理的随从》
**PyAST**
```
card 110311020 "真理的随从" (Follower, clan=巫师, cost=7, atk=3, life=5, rarity=1):
    accelerate #110311020 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后 5/7，无进化后效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 110341020 《真理灾杰·莱奥》
**PyAST**
```
card 110341020 "真理灾杰·莱奥" (Follower, clan=巫师, cost=7, atk=7, life=7, rarity=4):
    fanfare:
        spellboost self:deck<Card> All where has state HasOnSpellboost by 9
```
**真实效果**
进化后 9/9，无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过

---

### 110131010 《煌刃战士·贝鲁》
**PyAST**
```
card 110131010 "煌刃战士·贝鲁" (Follower, clan=精灵, cost=7, atk=4, life=4, rarity=3):
    keywords: [ward]
    on_destroy on(self:board<Follower> All):
        reduce_cost $self by 1
```
**真实效果**
进化后 6/6。拥有【守护】。
**原文描述**
进化后 6/6：守护
**结论**
通过

---

### 110041020 《饥饿灾杰·吉尔内莉莎》
**PyAST**
```
card 110041020 "饥饿灾杰·吉尔内莉莎" (Follower, clan=中立, cost=7, atk=3, life=5, rarity=4):
    keywords: [ambush, drain]
    turn_start turn=Self:
        if prop:TurnIndex >= 10:
            draw 5
            draw 5 [owner=Opponent]
    fanfare:
        buff self:board<Follower> other All +2/+0
```
**真实效果**
进化后 5/7。拥有【潜行】与【吸血】。自己的回合开始时，若为第10回合以上，则双方各抽取5张卡牌。
**原文描述**
进化后 5/7：潜行 
吸血
自己的回合开始时，如果本回合为自己的第10回合以上，则会使自己与敌方各抽取5张卡片。
**结论**
通过

---

### 110021010 《重装巨怪》
**PyAST**
```
card 110021010 "重装巨怪" (Follower, clan=中立, cost=7, atk=8, life=7, rarity=2):
    keywords: [ignore_guard, cannot_attack_followers]
```
**真实效果**
进化后 10/9。可无视守护对主战者进行攻击，且无法对随从进行攻击。
**原文描述**
进化后 10/9：与进化前能力相同。
**结论**
通过

---

### 110641020 《唤厄者》
**PyAST**
```
card 110641020 "唤厄者" (Follower, clan=吸血鬼, cost=7, atk=7, life=4, rarity=4):
    fanfare:
        repeat 3 times:
            destroy any:board<Follower> other Random(1)
        if not is Vengeance(self:leader):
            deal 7 damage to self:leader
    evolve:
        if is Vengeance(self:leader):
            repeat 9 times:
                deal 1 damage to any:board<Follower> other +leader Random(1)
```
**真实效果**
进化后 9/6。进化时，若复仇状态已发动，则随机给予主战者或1个其他随从1点伤害，此行动进行9次。
**原文描述**
进化后 9/6：进化时 如果复仇 状态已发动，则会随机给予主战者或1个其他的随从1点伤害。此行动将进行9次。
**结论**
通过

---

### 110441020 《恶梦之龙·贾巴沃克》
**PyAST**
```
card 110441020 "恶梦之龙·贾巴沃克" (Follower, clan=龙族, cost=7, atk=3, life=3, rarity=4):
    keywords: [cannot_attack]
    fanfare:
        select self:deck<Follower> sort=Cost First(1)
        counter X on $self = prop:Cost($selected)
        banish $selected
        buff $self +ctr:X/+ctr:X
    turn_end turn=Self:
        select self:deck<Follower> sort=Cost First(1)
        counter Y on $self = prop:Cost($selected)
        banish $selected
        buff $self +ctr:Y/+ctr:Y
    turn_start turn=Opponent:
        if is Evolved($self):
            if prop:Attack($self) >= 12:
                if count(opponent:board<Follower> All) > 0:
                    deal 7 damage to opponent:board<Follower> Random(1)
                else:
                    deal 7 damage to opponent:leader
        else:
            if prop:Attack($self) >= 10:
                if count(opponent:board<Follower> All) > 0:
                    deal 5 damage to opponent:board<Follower> Random(1)
                else:
                    deal 5 damage to opponent:leader
```
**真实效果**
进化后 5/5。无法进行攻击。自己的回合结束时，放逐牌堆中费用最低的1张随从卡并获得+X/+X（X为该卡费用）。敌方的回合开始时，进化后若攻击力为12以上，敌方场上有随从则随机给予1个敌方随从7点伤害，否则给予敌方主战者7点伤害（进化前为攻击力10以上造成5点伤害）。
**原文描述**
进化后 5/5：这个随从无法进行攻击。
自己的回合结束时，随机使1张自己牌堆中费用最低的随从卡消失，并获得+X/+X效果。X为「消失的卡牌之费用值」。
敌方的回合开始时，如果这个随从的攻击力为12以上，并且敌方的战场上有随从，则会随机给予1个敌方的随从7点伤害。如果敌方的战场上没有随从，则会将该伤害给予敌方的主战者。
**结论**
通过

---

### 110711020 《圣域执行者》
**PyAST**
```
card 110711020 "圣域执行者" (Follower, clan=主教, cost=7, atk=4, life=5, rarity=1):
    keywords: [storm]
```
**真实效果**
进化后 6/7。拥有【疾驰】。
**原文描述**
进化后 6/7：与进化前能力相同。
**结论**
通过

---

### 110811020 《银之机械像》
**PyAST**
```
card 110811020 "银之机械像" (Follower, clan=复仇者, cost=7, atk=5, life=7, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 2 #900811010
```
**真实效果**
进化后 7/9。拥有【守护】。谢幕曲，增加2张悬丝傀儡到手牌中。
**原文描述**
进化后 7/9：与进化前能力相同。
**结论**
通过

---

### 110741010 《璀璨的炽天使·勒碧丝》
**PyAST**
```
card 110741010 "璀璨的炽天使·勒碧丝" (Follower, clan=主教, cost=8, atk=7, life=6, rarity=4):
    on_leave on($self):
        summon 1 #102743010
```
**真实效果**
进化后 9/8。离场时，召唤1个封印的炽天使到战场上。
**原文描述**
进化后 9/8：与进化前能力相同。
**结论**
通过

---

### 110331010 《马纳历亚魔导公主·安》
**PyAST**
```
card 110331010 "马纳历亚魔导公主·安" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=3):
    choice: #102341020
    choice: #900334040
    on_play on(self:hand<Card> All where has trait 马纳历亚):
        reduce_cost $self by 1
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900331040 or base_card_id==900334040)
        spawn_copy 1 of $selected to Hand
```
**真实效果**
进化后 6/6，无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 110141010 《无戮灾杰·艾斯迪亚》
**PyAST**
```
card 110141010 "无戮灾杰·艾斯迪亚" (Follower, clan=精灵, cost=10, atk=6, life=6, rarity=4):
    fanfare:
        set_stats opponent:leader to _/6
```
**真实效果**
进化后 8/8，无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 110341010 《开辟的预言者》
**PyAST**
```
card 110341010 "开辟的预言者" (Follower, clan=巫师, cost=20, atk=20, life=20, rarity=4):
    accelerate #110341010 (cost=10):
        on_play:
            draw 1
            spawn 1 #110341010 to Deck
            counter pp by 9
    keywords: [untouchable, cannot_destroy]
    turn_end zone=Deck turn=Self:
        if ctr:distinct_base_costs_played >= 10:
            invoke_self
```
**真实效果**
进化后 22/22。敌方的能力无法指定这个随从，并且卡牌的能力无法破坏这个随从。
**原文描述**
进化后 22/22：敌方的能力无法指定这个随从，并且卡牌的能力无法破坏这个随从。
**结论**
通过
