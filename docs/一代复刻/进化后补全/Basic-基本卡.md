# Basic（基础） · 进化后效果补全与审阅

> 进度：47 / 47（通过 47 / 错误 0 / 悬置 0）

---

### 100011010 《哥布林》
**PyAST**
```
card 100011010 "哥布林" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=1):
```
**真实效果**
进化后身材为标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 100111010 《水之妖精》
**PyAST**
```
card 100111010 "水之妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（3/3），保留进化前的谢幕曲：增加1张《妖精》到手牌中。
**原文描述**
进化后 3/3：谢幕曲 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 100211010 《迅捷的剑士》
**PyAST**
```
card 100211010 "迅捷的剑士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
```
**真实效果**
进化后身材为标准 +2/+2（3/3），保留进化前的疾驰关键字。
**原文描述**
进化后 3/3：疾驰
**结论**
通过

---

### 100011020 《剑斗士》
**PyAST**
```
card 100011020 "剑斗士" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100111020 《妖精语森林使者》
**PyAST**
```
card 100111020 "妖精语森林使者" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 2 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 100111040 《精灵守卫》
**PyAST**
```
card 100111040 "精灵守卫" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（3/5），无进化后效果。
**原文描述**
进化后 3/5：(无效果)
**结论**
通过

---

### 100121020 《金属精灵法师》
**PyAST**
```
card 100121020 "金属精灵法师" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 100311010 《新星魔术师·萨米》
**PyAST**
```
card 100311010 "新星魔术师·萨米" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        draw 1
        draw 1 [owner=Opponent]
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100211020 《背水一战的骑士》
**PyAST**
```
card 100211020 "背水一战的骑士" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900211010
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 100211060 《女忍者学徒》
**PyAST**
```
card 100211060 "女忍者学徒" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    keywords: [ambush]
```
**真实效果**
进化后身材为标准 +2/+2（4/3），保留进化前的潜行关键字。
**原文描述**
进化后 4/3：潜行
**结论**
通过

---

### 100611010 《梦魔》
**PyAST**
```
card 100611010 "梦魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100611020 《魅惑的吸血鬼》
**PyAST**
```
card 100611020 "魅惑的吸血鬼" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=1):
    keywords: [drain]
```
**真实效果**
进化后身材为标准 +2/+2（3/5），保留进化前的吸血关键字。
**原文描述**
进化后 3/5：吸血
**结论**
通过

---

### 100711010 《蛇神女祭司》
**PyAST**
```
card 100711010 "蛇神女祭司" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后身材为标准 +2/+2（3/5），保留进化前的守护关键字。
**原文描述**
进化后 3/5：守护
**结论**
通过

---

### 100411010 《龙骑兵》
**PyAST**
```
card 100411010 "龙骑兵" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    aura:
        if overflow:
            buff $self +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/4），保留进化前的光环效果：如果觉醒状态已发动，获得+2/+0。
**原文描述**
进化后 4/4：如果觉醒 状态已发动，则会获得+2/+0效果。
**结论**
通过

---

### 100511010 《尸魂战士》
**PyAST**
```
card 100511010 "尸魂战士" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        gain_shadows 1
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100511020 《幽魂》
**PyAST**
```
card 100511020 "幽魂" (Follower, clan=死灵术士, cost=2, atk=2, life=1, rarity=1):
    keywords: [bane]
```
**真实效果**
进化后身材为标准 +2/+2（4/3），保留进化前的必杀关键字。
**原文描述**
进化后 4/3：必杀
**结论**
通过

---

### 100811020 《操偶师》
**PyAST**
```
card 100811020 "操偶师" (Follower, clan=复仇者, cost=2, atk=2, life=2, evolved_attack=2, evolved_life=2, rarity=1):
    evolve:
        add_to_hand 1 #900811050
        grant_keyword bane to self:hand<Card> Random(1) where base_card_id==900811050
```
**真实效果**
进化后身材为 2/2（非标准，已标注 `evolved_attack=2, evolved_life=2`）。进化时：增加1张《悬丝傀儡》到手牌中，随机给予自己手牌中的1张《悬丝傀儡》必杀效果。
**原文描述**
进化后 2/2：进化时 增加1张悬丝傀儡卡片到手牌中。随机给予自己手牌中的1张悬丝傀儡 必杀 效果。
**结论**
通过

---

### 100811060 《机械女仆》
**PyAST**
```
card 100811060 "机械女仆" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if prop:DeckCount % 2 == 0:
            grant_keyword rush to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100811070 《魔铁狂狮》
**PyAST**
```
card 100811070 "魔铁狂狮" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        spawn 2 #900811030 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 100821010 《魔钢傀儡》
**PyAST**
```
card 100821010 "魔钢傀儡" (Follower, clan=复仇者, cost=2, atk=2, life=2, evolved_attack=3, evolved_life=3, rarity=2):
    evolve:
        add_to_hand 2 #900811050
```
**真实效果**
进化后身材为 3/3（非标准，已标注 `evolved_attack=3, evolved_life=3`）。进化时：增加2张《悬丝傀儡》到手牌中。
**原文描述**
进化后 3/3：进化时 增加2张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 100011030 《流浪的佣兵》
**PyAST**
```
card 100011030 "流浪的佣兵" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=1):
```
**真实效果**
进化后身材为标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 100031010 《被封印的双子·烈焰》
**PyAST**
```
card 100031010 "被封印的双子·烈焰" (Follower, clan=中立, cost=3, atk=2, life=1, rarity=3):
    strike:
        deal 2 damage to opponent:leader
    turn_start turn=Self:
        merge_board self:board<Follower> All where base_card_id==100031020 into #100031030
```
**真实效果**
进化后身材为标准 +2/+2（4/3），保留进化前效果：攻击时给予敌方主战者2点伤害；自己回合开始时，与自己战场上的《被封印的双子·琉璃》合体成为《烈焰·琉璃》。
**原文描述**
进化后 4/3：攻击时 给予敌方的主战者2点伤害。
自己的回合开始时，与自己战场上的1个被封印的双子·琉璃合体成为烈焰·琉璃。
**结论**
通过

---

### 100031020 《被封印的双子·琉璃》
**PyAST**
```
card 100031020 "被封印的双子·琉璃" (Follower, clan=中立, cost=3, atk=1, life=2, rarity=3):
    strike:
        deal 1 damage to opponent:board<Follower> All
    turn_start turn=Self:
        merge_board self:board<Follower> All where base_card_id==100031010 into #100031030
```
**真实效果**
进化后身材为标准 +2/+2（3/4），保留进化前效果：攻击时给予敌方随从全体1点伤害；自己回合开始时，与自己战场上的《被封印的双子·烈焰》合体成为《烈焰·琉璃》。
**原文描述**
进化后 3/4：攻击时 给予敌方的随从全体1点伤害。
自己的回合开始时，与自己战场上的1个被封印的双子·烈焰合体成为烈焰·琉璃。
**结论**
通过

---

### 100111060 《黑暗精灵·芙蕾》
**PyAST**
```
card 100111060 "黑暗精灵·芙蕾" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    strike:
        add_to_hand 1 #900111010
```
**真实效果**
进化后身材为标准 +2/+2（4/5），保留进化前效果：攻击时增加1张《妖精》到手牌中。
**原文描述**
进化后 4/5：攻击时 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 100211030 《凯旋的骑士》
**PyAST**
```
card 100211030 "凯旋的骑士" (Follower, clan=皇家护卫, cost=3, atk=1, life=2, rarity=1):
    fanfare:
        summon 1 #900211020
```
**真实效果**
进化后身材为标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 100611030 《疯狂的刽子手》
**PyAST**
```
card 100611030 "疯狂的刽子手" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
    fanfare:
        deal 2 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 100411050 《远古飞龙》
**PyAST**
```
card 100411050 "远古飞龙" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=1):
    aura:
        if overflow:
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/5），保留进化前的光环效果：如果觉醒状态已发动，获得守护。
**原文描述**
进化后 4/5：如果觉醒 状态已发动，则会获得守护 效果。
**结论**
通过

---

### 100511030 《见习死灵法师》
**PyAST**
```
card 100511030 "见习死灵法师" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    fanfare [necromancy(4)]:
        summon 1 #900511030
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 100811010 《玩具士兵》
**PyAST**
```
card 100811010 "玩具士兵" (Follower, clan=复仇者, cost=3, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811050
    on_enter on(self:board<Follower> All where base_card_id==900811050) if is Evolved:
        buff $trigger +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。进化后才拥有的能力：每当《悬丝傀儡》进入自己的战场时，给予该随从+1/+0。
**原文描述**
进化后 4/3：每当悬丝傀儡进入自己的战场时，给予该随从+1/+0效果。
**结论**
通过

---

### 100811030 《机偶骑士》
**PyAST**
```
card 100811030 "机偶骑士" (Follower, clan=复仇者, cost=3, atk=3, life=2, rarity=1):
    last_words:
        add_to_hand 1 #900811050
```
**真实效果**
进化后身材为标准 +2/+2（5/4），保留进化前效果：谢幕曲增加1张《悬丝傀儡》到手牌中。
**原文描述**
进化后 5/4：谢幕曲 增加1张悬丝傀儡卡片到手牌中。
**结论**
通过

---

### 100011040 《歌利亚》
**PyAST**
```
card 100011040 "歌利亚" (Follower, clan=中立, cost=4, atk=3, life=4, rarity=1):
```
**真实效果**
进化后身材为标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 100111030 《巨狼》
**PyAST**
```
card 100111030 "巨狼" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=1):
    on_enter on(self:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（5/6），保留进化前效果：每当自己的其他随从进入战场时，获得+1/+0。
**原文描述**
进化后 5/6：每当自己的其他随从进入战场时，获得+1/+0效果。
**结论**
通过

---

### 100121030 《玫瑰花园守卫者》
**PyAST**
```
card 100121030 "玫瑰花园守卫者" (Follower, clan=精灵, cost=4, atk=4, life=3, evolved_attack=5, evolved_life=4, rarity=2):
    evolve:
        select any:board<Follower> other Choose(1)
        bounce $selected
```
**真实效果**
进化后身材为 5/4（非标准，已标注 `evolved_attack=5, evolved_life=4`）。进化时：选择1个自己其他或敌方的随从，使其回到手牌中。
**原文描述**
进化后 5/4：进化时 使1个自己的其他随从或1个敌方的随从回到手牌中。
**结论**
通过

---

### 100321020 《恶魔炎术师》
**PyAST**
```
card 100321020 "恶魔炎术师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=2):
    evolve:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。进化时：给予敌方全体随从1点伤害。
**原文描述**
进化后 5/6：进化时 给予敌方的随从全体1点伤害。
**结论**
通过

---

### 100211040 《白银将军》
**PyAST**
```
card 100211040 "白银将军" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 士兵
        buff $selected +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 100221010 《华丽的花园剑士》
**PyAST**
```
card 100221010 "华丽的花园剑士" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=2):
    evolve:
        summon 1 #900211030
        summon 1 #900211010
```
**真实效果**
进化后身材为 4/5（非标准，已标注 `evolved_attack=4, evolved_life=5`）。进化时：召唤1个《铁甲骑士》与1个《骑士》到战场上。
**原文描述**
进化后 4/5：进化时 召唤1个铁甲骑士与1个骑士到战场上。
**结论**
通过

---

### 100611050 《暗魔女将》
**PyAST**
```
card 100611050 "暗魔女将" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 100621020 《血祭侵略者》
**PyAST**
```
card 100621020 "血祭侵略者" (Follower, clan=吸血鬼, cost=4, atk=3, life=4, rarity=2):
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
        restore 2 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。进化时：给予1个敌方随从2点伤害，并回复自己的主战者2点生命值。
**原文描述**
进化后 5/6：进化时 给予1个敌方的随从2点伤害，并回复自己的主战者2点生命值。
**结论**
通过

---

### 100721020 《持矛锤的僧侣》
**PyAST**
```
card 100721020 "持矛锤的僧侣" (Follower, clan=主教, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=2):
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
```
**真实效果**
进化后身材为 4/5（非标准，已标注 `evolved_attack=4, evolved_life=5`）。进化时：选择1个生命值为3以下的敌方随从并使其消失。
**原文描述**
进化后 4/5：进化时 使1个生命值为3以下的敌方随从消失。
**结论**
通过

---

### 100411030 《尸腐龙》
**PyAST**
```
card 100411030 "尸腐龙" (Follower, clan=龙族, cost=4, atk=4, life=4, rarity=1):
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 100421010 《龙族勇士》
**PyAST**
```
card 100421010 "龙族勇士" (Follower, clan=龙族, cost=4, atk=3, life=4, evolved_attack=4, evolved_life=5, rarity=2):
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
进化后身材为 4/5（非标准，已标注 `evolved_attack=4, evolved_life=5`）。进化时：给予1个敌方随从3点伤害。
**原文描述**
进化后 4/5：进化时 给予1个敌方的随从3点伤害。
**结论**
通过

---

### 100511040 《腐朽的骷髅兵》
**PyAST**
```
card 100511040 "腐朽的骷髅兵" (Follower, clan=死灵术士, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        gain_shadows 2
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 100521010 《爱捣蛋的死灵法师》
**PyAST**
```
card 100521010 "爱捣蛋的死灵法师" (Follower, clan=死灵术士, cost=4, atk=4, life=3, evolved_attack=5, evolved_life=4, rarity=2):
    evolve:
        summon 2 #900511020
```
**真实效果**
进化后身材为 5/4（非标准，已标注 `evolved_attack=5, evolved_life=4`）。进化时：召唤2个《怨灵》到战场上。
**原文描述**
进化后 5/4：进化时 召唤2个怨灵到战场上。
**结论**
通过

---

### 100521020 《地狱献祭者》
**PyAST**
```
card 100521020 "地狱献祭者" (Follower, clan=死灵术士, cost=4, atk=1, life=1, rarity=2):
    last_words:
        summon 1 #900511040
```
**真实效果**
进化后身材为标准 +2/+2（3/3），保留进化前效果：谢幕曲召唤1个《巫妖》到战场上。
**原文描述**
进化后 3/3：谢幕曲 召唤1个巫妖到战场上。
**结论**
通过

---

### 100811040 《钢铁拳斗士》
**PyAST**
```
card 100811040 "钢铁拳斗士" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        spawn 2 #900811040 to Deck
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 100821020 《白黑双翼·涅克丝》
**PyAST**
```
card 100821020 "白黑双翼·涅克丝" (Follower, clan=复仇者, cost=4, atk=3, life=4, rarity=2):
    evolve:
        if prop:DeckCount % 2 == 0:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。进化时：如果共鸣状态已发动（牌库剩余张数为偶数），给予1个敌方随从3点伤害。
**原文描述**
进化后 5/6：进化时 如果共鸣 状态已发动，则会给予1个敌方的随从3点伤害。
**结论**
通过

---

### 100011050 《天女剑士》
**PyAST**
```
card 100011050 "天女剑士" (Follower, clan=中立, cost=5, atk=2, life=6, rarity=1):
    keywords: [ward]
```
**真实效果**
进化后身材为标准 +2/+2（4/8），保留进化前的守护关键字。
**原文描述**
进化后 4/8：守护
**结论**
通过

---

### 100111050 《树精》
**PyAST**
```
card 100111050 "树精" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 100321030 《雷光射手》
**PyAST**
```
card 100321030 "雷光射手" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 + ctr:spellboost damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 100211050 《忍者大师》
**PyAST**
```
card 100211050 "忍者大师" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=1):
    keywords: [ambush]
```
**真实效果**
进化后身材为标准 +2/+2（6/6），保留进化前的潜行关键字。
**原文描述**
进化后 6/6：潜行
**结论**
通过

---

### 100721010 《高阶牧师》
**PyAST**
```
card 100721010 "高阶牧师" (Follower, clan=主教, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 100411020 《灾祸之龙》
**PyAST**
```
card 100411020 "灾祸之龙" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=1):
    strike:
        buff $self +2/+0 [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（6/7），保留进化前效果：攻击时到回合结束为止获得+2/+0。
**原文描述**
进化后 6/7：攻击时 到回合结束为止，获得+2/+0效果。
**结论**
通过

---

### 100511050 《唤尸掘墓人》
**PyAST**
```
card 100511050 "唤尸掘墓人" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=1):
    last_words:
        summon 1 #900511030
```
**真实效果**
进化后身材为标准 +2/+2（5/5），保留进化前效果：谢幕曲召唤1个《僵尸》到战场上。
**原文描述**
进化后 5/5：谢幕曲 召唤1个殭尸到战场上。
**结论**
通过

---

### 100121010 《伟大的药剂师》
**PyAST**
```
card 100121010 "伟大的药剂师" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=2):
    fanfare:
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 100111070 《精灵驱逐者》
**PyAST**
```
card 100111070 "精灵驱逐者" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=1):
    fanfare:
        repeat 2 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 100221020 《睿智指挥官》
**PyAST**
```
card 100221020 "睿智指挥官" (Follower, clan=皇家护卫, cost=6, atk=4, life=6, rarity=2):
    fanfare:
        buff self:board<Follower> other All +1/+1
```
**真实效果**
进化后身材为标准 +2/+2（6/8），无进化后效果。
**原文描述**
进化后 6/8：(无效果)
**结论**
通过

---

### 100611040 《恶魔追猎者》
**PyAST**
```
card 100611040 "恶魔追猎者" (Follower, clan=吸血鬼, cost=6, atk=3, life=6, rarity=1):
    keywords: [storm]
```
**真实效果**
进化后身材为标准 +2/+2（5/8），保留进化前的疾驰关键字。
**原文描述**
进化后 5/8：疾驰
**结论**
通过

---

### 100411040 《龙骑士守护者》
**PyAST**
```
card 100411040 "龙骑士守护者" (Follower, clan=龙族, cost=6, atk=5, life=6, rarity=1):
    aura:
        if overflow:
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（7/8），保留进化前的光环效果：如果觉醒状态已发动，获得守护。
**原文描述**
进化后 7/8：如果觉醒 状态已发动，则会获得守护 效果。
**结论**
通过

---

### 100511060 《死灵骑士》
**PyAST**
```
card 100511060 "死灵骑士" (Follower, clan=死灵术士, cost=6, atk=5, life=5, rarity=1):
    keywords: [ward]
    last_words:
        grant_keyword ward to self:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（7/7），保留进化前效果：守护；谢幕曲给予随机1个自己的随从守护效果。
**原文描述**
进化后 7/7：守护 
谢幕曲 给予随机1个自己的随从守护 效果。
**结论**
通过

---

### 100811050 《黑铁士兵》
**PyAST**
```
card 100811050 "黑铁士兵" (Follower, clan=复仇者, cost=6, atk=5, life=6, rarity=1):
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 创造物
```
**真实效果**
进化后身材为标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 100621010 《深渊巨兽》
**PyAST**
```
card 100621010 "深渊巨兽" (Follower, clan=吸血鬼, cost=7, atk=5, life=6, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            select opponent:board<Follower> Choose(1)
            deal 5 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 100711020 《伟大的女修士》
**PyAST**
```
card 100711020 "伟大的女修士" (Follower, clan=主教, cost=7, atk=5, life=5, rarity=1):
    fanfare:
        select self:board<Follower> +leader Choose(1)
        restore 5 life to $selected
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 100421020 《恐惧龙兽》
**PyAST**
```
card 100421020 "恐惧龙兽" (Follower, clan=龙族, cost=7, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 100521030 《不死之王》
**PyAST**
```
card 100521030 "不死之王" (Follower, clan=死灵术士, cost=7, atk=4, life=4, rarity=2):
    last_words:
        summon 2 #900511030
```
**真实效果**
进化后身材为标准 +2/+2（6/6），保留进化前效果：谢幕曲召唤2个《僵尸》到战场上。
**原文描述**
进化后 6/6：谢幕曲 召唤2个殭尸到战场上。
**结论**
通过

---

### 100321010 《魔炎毁灭者》
**PyAST**
```
card 100321010 "魔炎毁灭者" (Follower, clan=巫师, cost=10, atk=7, life=7, rarity=2):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
进化后身材为标准 +2/+2（9/9），无进化后效果。
**原文描述**
进化后 9/9：(无效果)
**结论**
通过
