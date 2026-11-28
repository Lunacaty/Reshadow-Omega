# HOR 密斯塔尔西亚的英雄 · 进化后效果补全与审阅

> 进度：89 / 89（通过 89 / 错误 0 / 悬置 0）

---

### 129011010 《正义的V手势·菲娜》
**PyAST**
```
card 129011010 "正义的V手势·菲娜" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #125021010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 129021010 《女武神·布兰》
**PyAST**
```
card 129021010 "女武神·布兰" (Follower, clan=中立, cost=5, atk=3, life=3, evolved_attack=6, evolved_life=6, rarity=2):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(2)
        destroy $selected
```
**真实效果**
进化后非标准身材（6/6，+3/+3），保留守护关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        tutor self:deck<Follower> Random(1)
        counter pp by 2
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；保留守护关键词；进化时从自己牌库随机检索 1 张随从卡加入手牌，并回复自己 2 点能量点。
**原文描述**
进化后 5/5：守护
进化时 随机将1张随从卡，由自己的牌堆抽取到手牌中。回复自己的能量点 2点。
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
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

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
            add_to_hand 1 #129041010
    keywords: [storm]
    fanfare:
        select opponent:board<Card> Choose(1)
        banish $selected
```
**真实效果**
进化后身材为 6/5（标准 +2/+2），保留疾驰关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 6/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
    evolve:
        deal 2 damage to opponent:board<Follower> Random(2)
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留守护关键词；进化时对随机 2 个敌方随从与敌方主战者各造成 2 点伤害。
**原文描述**
进化后 4/5：守护
进化时 给予随机2个敌方的随从与敌方的主战者各2点伤害。
**结论**
通过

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
        summon 1 #100031010
        summon 1 #100031020
```
**真实效果**
进化后身材为 8/8（标准 +2/+2），保留守护、敌方能力无法指定与谢幕曲召唤烈焰与琉璃，入场曲除外无其他进化后能力。
**原文描述**
进化后 8/8：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 4/4（标准 +2/+2），保留突进关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 4/4（标准 +2/+2），保留疾驰关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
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
进化后身材为 5/7（标准 +2/+2），保留守护关键词与谢幕曲抽 1 张牌，入场曲除外无其他进化后能力。
**原文描述**
进化后 5/7：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 3/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/5：(无效果)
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
    aura if $self is Evolved:
        grant_keyword drain to $self
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），进化后常驻获得虹吸（drain）关键词。
**原文描述**
进化后 3/3：虹吸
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
进化后身材为 3/4（标准 +2/+2），无进化后能力（离场能力为进化前已有，进化后不保留）。
**原文描述**
进化后 3/4：(无效果)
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
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        restore 3 life to self:leader
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；进化时对 1 个敌方随从造成 3 点伤害，并回复自己主战者 3 点生命值。
**原文描述**
进化后 5/6：进化时 给予1个敌方的随从3点伤害。回复自己的主战者3点生命值。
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
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 129141010 《身负使命的妖精公主·阿丽雅》
**PyAST**
```
card 129141010 "身负使命的妖精公主·阿丽雅" (Follower, clan=精灵, cost=2, atk=2, life=2, evolved_attack=2, evolved_life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900111010 -> $f
        grant_ability to $f:
            fanfare:
                evolve $self
        grant_ability to $f:
            turn_end turn=Self:
                bounce $self
    aura if $self is Evolved:
        grant_keyword storm to $self
    strike if $self is Evolved:
        if ctr:evolve_count >= 7:
            grant_keyword storm to self:board<Follower> All where base_card_id==900111010
```
**真实效果**
进化后非标准身材（2/2，+0/+0）；进化后常驻获得疾驰；进化后攻击时若本局己方随从进化次数达到 7 次以上，则给予场上全部自己的妖精疾驰。
**原文描述**
进化后 2/2：疾驰
攻击时 如果「这场对战中，自己的随从进化的次数」为7次以上，则会给予全部自己的妖精 疾驰 效果。
**结论**
通过

---

### 129141020 《奥伯隆》
**PyAST**
```
card 129141020 "奥伯隆" (Follower, clan=精灵, cost=9, atk=8, life=8, evolved_attack=8, evolved_life=8, rarity=4):
    accelerate #129141020 (cost=3):
        on_play:
            if count(self:hand<Card> history=PlayedThisMatch All) >= 30:
            summon 1 #129141020
    keywords: [ward]
    fanfare:
        evolve $self
    aura if $self is Evolved:
        grant_keyword storm to $self
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**
进化后非标准身材（8/8，+0/+0）；保留守护；进化后常驻获得疾驰与 1 回合可进行 2 次攻击（`max_attacks_per_turn(2)`）。
**原文描述**
进化后 8/8：疾驰
守护
1回合中可进行2次攻击。
**结论**
通过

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
    evolve:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900311010
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时指定 1 个敌方随从使其变身为雪人（#900311010）。
**原文描述**
进化后 4/4：进化时 使1个敌方的随从变身为雪人。
**结论**
通过

---

### 129211010 《剑刃侠客》
**PyAST**
```
card 129211010 "剑刃侠客" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=2):
    clash:
        add_to_hand 1 #900214010
    fanfare:
        if ctr:rally >= 7:
            grant_keyword rush to $self
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），保留交战时增加金银岛地图到手牌的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129211020 《灼热的刚强剑士》
**PyAST**
```
card 129211020 "灼热的刚强剑士" (Follower, clan=皇家护卫, cost=7, atk=7, life=7, rarity=1):
    clash:
        deal 7 damage to $opposing
```
**真实效果**
进化后身材为 9/9（标准 +2/+2），保留交战时对交战的敌方随从造成 7 点伤害的能力。
**原文描述**
进化后 9/9：与进化前能力相同。
**结论**
通过

---

### 129211030 《扫除的猫人族》
**PyAST**
```
card 129211030 "扫除的猫人族" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=2):
    keywords: [rush]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #129211030
            evolve self:board<Follower> All where (base_card_id==129211030 and not is Evolved)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），保留突进与攻击时对敌方全体随从造成 1 点伤害的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129221010 《暮光护卫》
**PyAST**
```
card 129221010 "暮光护卫" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        tutor self:deck<Card> Random(1) where has trait 指挥官
    evolve:
        restore 3 life to self:leader
        counter pp by 3
```
**真实效果**
进化后身材为 5/6（标准 +2/+2）；保留守护关键词；进化时回复自己主战者 3 点生命值，并回复自己 3 点能量点。
**原文描述**
进化后 5/6：守护
进化时 回复自己的主战者3点生命值。回复自己的能量点 3点。
**结论**
通过

---

### 129221020 《豪放的战士·马尔克》
**PyAST**
```
card 129221020 "豪放的战士·马尔克" (Follower, clan=皇家护卫, cost=2, atk=3, life=1, rarity=3):
    keywords: [rush]
    fanfare:
        if ctr:rally >= 7:
            damage_modifier TakenCap amount=0 charges=1 mask=All reduce on $self
        if ctr:rally >= 10:
            evolve $self
```
**真实效果**
进化后身材为 5/3（标准 +2/+2），保留突进关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 5/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129231010 《光剑使役者》
**PyAST**
```
card 129231010 "光剑使役者" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=3):
    keywords: [rush, ward, untouchable]
    turn_end turn=Self:
        counter X on $self = 4 - prop:Life($self)
        restore prop:Life($self) life to $self
        restore ctr:X life to self:leader
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），保留突进、守护、敌方能力无法指定及己方回合结束回复生命的能力。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 129231020 《向往炽爱的淑女》
**PyAST**
```
card 129231020 "向往炽爱的淑女" (Follower, clan=皇家护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #106221030
            option 2:
                add_to_hand 1 #900211410
        if ctr:rally >= 10:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (base_card_id==900211400 or base_card_id==900211410)
```
**真实效果**
进化后身材为 3/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 129241010 《时空提督·莫妮卡》
**PyAST**
```
card 129241010 "时空提督·莫妮卡" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=4):
    fanfare:
        summon 1 #900211010
    last_words:
        if ctr:rally >= 10:
            grant_ability to self:leader:
                turn_start turn=Self:
                    summon 1 #129241010
                    evolve $created
                    lose_this_ability
    strike if $self is Evolved:
        buff self:board<Follower> All where has clan 皇家护卫 +1/+1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；进化后攻击时给予己方场上全体皇家护卫随从 +1/+1。
**原文描述**
进化后 3/3：攻击时 给予自己的皇家护卫随从全体+1/+1效果。
**结论**
通过

---

### 129241020 《天下无双的武人》
**PyAST**
```
card 129241020 "天下无双的武人" (Follower, clan=皇家护卫, cost=5, atk=1, life=1, evolved_attack=1, evolved_life=1, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        counter X on $self = sum:Attack(self:board<Follower> other All)
        counter Y on $self = sum:Life(self:board<Follower> other All)
        buff $self +ctr:X/+ctr:Y
        destroy self:board<Follower> other All
        if ctr:X + ctr:Y >= 20:
            evolve $self
    aura if $self is Evolved:
        grant_keyword immune_damage to $self
        grant_keyword immune_effects_except_stats to $self
```
**真实效果**
进化后非标准身材（1/1，+0/+0）；进化后常驻使受到的伤害转变为 0（`immune_damage`），且不会受到其他卡牌能力影响（改变攻击/生命值的能力除外，`immune_effects_except_stats`）。
**原文描述**
进化后 1/1：使受到的伤害转变为0。
不会受到其他卡牌能力影响（改变攻击/生命值的能力除外）。（例如：「破坏」能力及「消失」能力等皆对这个随从无效）
**结论**
通过

---

### 129241030 《大海征服者·罗杰》
**PyAST**
```
card 129241030 "大海征服者·罗杰" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=4):
    accelerate #129241030 (cost=1):
        on_play:
            if count(self:hand<Card> history=PlayedThisTurn All where has trait 财宝) > 0:
            summon 1 #900211350
    fanfare:
        add_to_hand 1 #900214020
        counter pp by 2
    evolve:
        summon 1 #900211350
        grant_ability to self:leader unique="129241030_leader":
            on_play turn=Self on(self:hand<Card> All where has trait 财宝):
                if count(self:hand<Card> history=PlayedThisTurn All where has trait 财宝) == 1:
                    counter pp by 1
                else:
                    if count(self:hand<Card> history=PlayedThisTurn All where has trait 财宝) == 2:
                        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化时召唤 1 个加农炮水手（#900211350）到战场上，并赋予己方主战者不可叠加（`unique="129241030_leader"`）的永久能力：每当自己使用财宝卡时，若为本回合使用的第 1 张则回复 1 点能量点，若为第 2 张则对敌方主战者造成 2 点伤害。
**原文描述**
进化后 5/5：进化时 召唤1个加农炮水手到战场上。这场对战中，给予自己的主战者「当自己使用财宝卡时，如果该卡牌为本回合中使用的第1张，则会回复自己的能量点 1点。如果为第2张，则会给予敌方的主战者2点伤害」效果。主战者无法重复迭加此效果。
**结论**
通过

---

### 129311010 《速成驯魔师》
**PyAST**
```
card 129311010 "速成驯魔师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #110341010
            summon 1 #900321040
            grant_ability to self:board<Follower> All where (base_card_id==900341010 or base_card_id==900611170):
                turn_end turn=Opponent:
                    banish $self
        else:
            summon 2 #900312010
    evolve:
        summon 1 #900611160
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时召唤 1 个恶魔（#900611160）到战场上。
**原文描述**
进化后 4/4：进化时 召唤1个恶魔到战场上。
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
            summon 1 #900312010
    fanfare:
        repeat 3 times:
            summon 1 #102341020
        evolve self:board<Follower> All where (base_card_id==900341030 and not is Evolved)
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 129321010 《多元魔法师》
**PyAST**
```
card 129321010 "多元魔法师" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        add_to_hand 1 #117314010
    last_words:
        summon 1 #900312010
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），保留谢幕曲召唤大地的魔片，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129321020 《老鼠奇术师》
**PyAST**
```
card 129321020 "老鼠奇术师" (Follower, clan=巫师, cost=3, atk=2, life=1, evolved_attack=3, evolved_life=3, rarity=3):
    fanfare [enhance(5)]:
        select opponent:board<Follower> Choose(1)
        transform $selected into #900711330
        if ctr:pp_at_play >= 5:
            summon 1 #120733010
            invoke_ability OnPlay on $created
```
**真实效果**
进化后非标准身材（3/3，+1/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 129331010 《猫头鹰使役者》
**PyAST**
```
card 129331010 "猫头鹰使役者" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=3):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            transform $self into #109121030
        else:
            summon 1 #106311030
            summon 1 #900341270
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），无进化后能力。
**原文描述**
进化后 3/3：(无效果)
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
    evolve:
        tutor self:deck<Spell> Random(1) where (has clan 巫师 and prop:Cost == 2)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；保留每当自己使用法术卡时随机对 1 个敌方随从造成 2 点伤害；进化时从自己牌库随机检索 1 张费用为 2 的巫师法术卡加入手牌。
**原文描述**
进化后 4/4：每当自己使用法术卡时，随机给予1个敌方的随从2点伤害。
进化时 随机将1张费用为2的巫师法术卡，由自己的牌堆抽取到手牌中。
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
进化后身材为 6/6（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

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
进化后身材为 5/5（标准 +2/+2），保留己方回合结束时若土之印计数 >= 7 则 buff 其他己方随从的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
进化后身材为 9/12（标准 +2/+2），保留守护、无法被破坏、敌方能力无法指定与回合结束土之印回复效果，入场曲除外无其他进化后能力。
**原文描述**
进化后 9/12：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129411010 《止风祈祷师》
**PyAST**
```
card 129411010 "止风祈祷师" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=1):
    fanfare:
        gain_max_pp 1
```
**真实效果**
进化后身材为 6/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 129411020 《雷龙》
**PyAST**
```
card 129411020 "雷龙" (Follower, clan=龙族, cost=8, atk=5, life=8, rarity=2):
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
进化后身材为 7/10（标准 +2/+2），保留疾驰与毁灭（必杀）关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 7/10：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129411030 《海藻之灵》
**PyAST**
```
card 129411030 "海藻之灵" (Follower, clan=龙族, cost=2, atk=2, life=3, rarity=1):
    keywords: [cannot_attack_leaders]
    fanfare:
        buff self:deck<Follower> All where has clan 龙 +0/+1
    on_evolve:
        remove_keyword cannot_attack_leaders from $self
    evolve:
        set_stats $self to prop:Life($self)/_
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；进化时移除无法攻击敌方主战者的限制（可以攻击敌方主战者），并将自身攻击力转变为与自身生命值等量。
**原文描述**
进化后 4/5：（可以攻击敌方的主战者）
进化时 使「这个随从的攻击」转变为与「这个随从的生命值」等量。
**结论**
通过

---

### 129421010 《覆羽蜥蜴》
**PyAST**
```
card 129421010 "覆羽蜥蜴" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=2):
    keywords: [rush]
    last_words:
        summon 1 #104412010
```
**真实效果**
进化后身材为 4/3（标准 +2/+2），保留突进关键词与谢幕曲召唤风之军神·格里姆尼尔/指定衍生物的能力。
**原文描述**
进化后 4/3：与进化前能力相同。
**结论**
通过

---

### 129421020 《异爪龙人》
**PyAST**
```
card 129421020 "异爪龙人" (Follower, clan=龙族, cost=3, atk=2, life=3, rarity=2):
    keywords: [bane]
    fanfare:
        if overflow:
            evolve $self
    strike if $self is Evolved:
        add_to_hand 1 #900411020 -> $c
        set_cost $c to 1
```
**真实效果**
进化后身材为 4/5（标准 +2/+2）；保留毁灭（必杀）关键词；进化后攻击时增加 1 张龙之爪击（#900411020）到手牌中并使其费用转变为 1。
**原文描述**
进化后 4/5：毁灭
攻击时 增加1张龙之爪击卡牌到手牌中。使其费用转变为1。
**结论**
通过

---

### 129431010 《白金龙剑士》
**PyAST**
```
card 129431010 "白金龙剑士" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [ward]
    evolve:
        if ctr:max_pp >= 10:
            select self:board<Follower> other Choose(1) where has clan 龙
            grant_keyword storm to $selected
            grant_keyword ward to $selected
```
**真实效果**
进化后身材为 3/3（标准 +2/+2）；保留守护关键词；进化时若自己的能量点最大值为 10 以上，则给予 1 个自己的其他龙族随从疾驰与守护效果。
**原文描述**
进化后 3/3：守护
进化时 如果自己的能量点最大值为10，则会给予1个自己的其他龙族随从疾驰 与守护 效果。
**结论**
通过

---

### 129431020 《珊瑚礁精灵》
**PyAST**
```
card 129431020 "珊瑚礁精灵" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if ctr:evolve_count >= 1:
            select opponent:board<Follower> Choose(1)
            banish $selected
        if ctr:evolve_count >= 3:
            restore 3 life to self:leader
        if ctr:evolve_count >= 5:
            evolve $self
    aura if $self is Evolved:
        grant_keyword ward to $self
        grant_keyword untouchable to $self
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化后常驻获得守护与敌方能力无法指定（`untouchable`）。
**原文描述**
进化后 5/5：守护
敌方的能力无法指定此卡牌。
**结论**
通过

---

### 129441010 《黑苍之绊·法露特与米莉亚姆》
**PyAST**
```
card 129441010 "黑苍之绊·法露特与米莉亚姆" (Follower, clan=龙族, cost=6, atk=4, life=6, evolved_attack=5, evolved_life=7, rarity=4):
    keywords: [storm]
    strike:
        select self:hand<Follower> Random(1) where has clan 龙
        buff $selected +2/+2
    fanfare:
        tutor self:deck<Follower> Random(1) where has clan 龙
        if ctr:max_pp >= 10:
            grant_keyword max_attacks_per_turn(2) to $self
    evolve:
        summon 1 #900841410
```
**真实效果**
进化后非标准身材（5/7，+1/+1）；保留疾驰关键词与攻击时随机给予 1 张手牌中龙族随从卡 +2/+2；进化时召唤 1 个锋锐的创造物（#900841410）到战场上。
**原文描述**
进化后 5/7：疾驰
攻击时 随机给予1张自己手牌中的龙族随从卡+2/+2效果。
进化时 召唤1个锋锐的创造物到战场上。
**结论**
通过

---

### 129441020 《邪智之龙·法夫纳》
**PyAST**
```
card 129441020 "邪智之龙·法夫纳" (Follower, clan=龙族, cost=8, atk=8, life=10, rarity=4):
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
进化后身材为 10/12（标准 +2/+2），无进化后能力。
**原文描述**
进化后 10/12：(无效果)
**结论**
通过

---

### 129441030 《灭世巨鲨》
**PyAST**
```
card 129441030 "灭世巨鲨" (Follower, clan=龙族, cost=5, atk=5, life=2, rarity=4):
    accelerate #129441030 (cost=1):
        on_play:
            spawn 2 #120421020 to Deck
            buff self:deck<Follower> All where has clan 龙 +0/+1
    keywords: [rush]
    fanfare:
        summon 1 #129441030
    last_words:
        buff self:deck<Follower> All where has clan 龙 +0/+2
```
**真实效果**
进化后身材为 7/4（标准 +2/+2），保留突进关键词与谢幕曲给予牌库中全体龙族随从 +0/+2，入场曲除外无其他进化后能力。
**原文描述**
进化后 7/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129511010 《绽樱幽灵》
**PyAST**
```
card 129511010 "绽樱幽灵" (Follower, clan=死灵术士, cost=2, atk=2, life=1, evolved_attack=2, evolved_life=1, rarity=2):
    fanfare:
        draw 1
        pay shadow(4):
            evolve $self
```
**真实效果**
进化后非标准身材（2/1，+0/+0），入场曲（含唤灵 4 使自身进化）已在进化前实现，无额外进化后能力。
**原文描述**
进化后 2/1：入场曲 抽取1张卡牌。唤灵 4； 使这个随从进化。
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
进化后身材为 2/3（标准 +2/+2），保留其他己方随从被消失时墓场 +1 的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 2/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129511030 《骸骨掠夺者》
**PyAST**
```
card 129511030 "骸骨掠夺者" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        add_to_hand 1 #113514010
        set_cost self:hand<Card> All where base_card_id==900514010 to 1
```
**真实效果**
进化后身材为 6/6（标准 +2/+2），保留守护关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 6/6：与进化前能力相同。（入场曲 能力除外）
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
    turn_end turn=Self if $self is Evolved:
        restore 2 life to self:leader
        if count(self:hand<Card> All where base_card_id==900511010) > 0:
            select self:hand<Card> Random(1) where base_card_id==900511010
            discard $selected
            draw 2
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化后己方回合结束时回复自己主战者 2 点生命值，若自己手牌中有骸骨士兵（#900511010）则随机舍弃 1 张并抽取 2 张卡牌。
**原文描述**
进化后 4/4：自己的回合结束时，回复自己的主战者2点生命值。如果自己的手牌中有骸骨士兵，则会随机舍弃1张该卡牌，并抽取2张卡牌。
**结论**
通过

---

### 129521010 《亡骸复活者》
**PyAST**
```
card 129521010 "亡骸复活者" (Follower, clan=死灵术士, cost=3, atk=2, life=1, evolved_attack=3, evolved_life=2, rarity=2):
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            draw 2
    evolve:
        reanimate(4)
        grant_keyword rush to $created
```
**真实效果**
进化后非标准身材（3/2，+1/+1）；进化时发动亡者召还 4（`reanimate(4)`），并给予召还出来的随从突进效果。
**原文描述**
进化后 3/2：进化时 发动亡者召还 4。给予该随从突进 效果。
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
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为 4/3（标准 +2/+2），保留己方回合发动唤灵时抽 1 张牌的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/3：与进化前能力相同。（入场曲 能力除外）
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
                summon 1 #900512020
                grant_ability to $created:
                    last_words:
                        deal 1 damage to opponent:leader
    keywords: [rush]
    fanfare:
        summon 2 #900512020
        grant_ability to self:board<Follower> All where base_card_id==900511440:
            last_words:
                deal 1 damage to opponent:leader
        pay shadow(8):
            evolve self:board<Follower> All where base_card_id==900511440
```
**真实效果**
进化后身材为 7/7（标准 +2/+2），保留突进关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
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
        if ctr:evolutions_last_own_turn > 0:
            add_to_hand 1 #110521010
            set_cost self:hand<Card> All where base_card_id==900541010 to 0
        else:
            add_to_hand 1 #110531010
            set_cost self:hand<Card> All where base_card_id==900541020 to 0
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），保留己方回合发动唤灵时打敌方主战者 1 点并回复自己主战者 1 点的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 5/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129541020 《不灭航海家》
**PyAST**
```
card 129541020 "不灭航海家" (Follower, clan=死灵术士, cost=7, atk=2, life=4, rarity=4):
    on_enter on(self:board<Follower> All where (base_card_id==900511440 or base_card_id==900541030)):
        grant_keyword storm to $trigger
    fanfare:
        summon 1 #900512020
        summon 1 #900541030
        invoke_ability OnPlay on self:board<Follower> Random(1) where base_card_id==900541030
    last_words:
        summon 1 #129541020
    evolve:
        summon 1 #900541030
        invoke_ability OnPlay on $created
```
**真实效果**
进化后身材为 4/6（标准 +2/+2）；保留傀儡/航海家傀儡进场赋予疾驰与谢幕曲召唤不灭航海家的能力；进化时召唤 1 个航海家傀儡（#900541030）到战场上并触发其入场曲能力 1 次。
**原文描述**
进化后 4/6：当傀儡或航海家傀儡进入自己的战场时，给予该随从疾驰 效果。
进化时 召唤1个航海家傀儡到战场上。使其入场曲 能力发动1次。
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
    evolve:
        grant_ability to self:leader unique="129541030_leader":
            on_necromancy turn=Self max=1:
                gain_shadows event_amount
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时赋予己方主战者不可叠加（`unique="129541030_leader"`）的永久能力：每己方回合限 1 次（`max=1`），当自己发动唤灵时，使自己墓场增加本次唤灵消耗的点数（`event_amount`）。
**原文描述**
进化后 4/4：进化时 这场对战中，给予自己的主战者「当自己发动唤灵 时，使自己的墓场+X。X为该唤灵 的数值。此效果每个自己的回合仅限发动1次」效果。主战者无法重复迭加此效果。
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
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
```
**真实效果**
进化后身材为 7/8（标准 +2/+2），保留守护关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 7/8：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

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
    evolve:
        select self:board<Follower> Choose(1) where base_card_id==900611160
        grant_keyword bane to $selected
        grant_keyword drain to $selected
```
**真实效果**
进化后身材为 2/3（标准 +2/+2）；进化时指定 1 个自己的恶魔（#900611160），给予其毁灭（`bane`）与虹吸（`drain`）效果。
**原文描述**
进化后 2/3：进化时 给予1个自己的恶魔 毁灭 与虹吸 效果。
**结论**
通过

---

### 129611030 《假面绅士》
**PyAST**
```
card 129611030 "假面绅士" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, evolved_attack=6, evolved_life=6, rarity=1):
    fanfare:
        if is Vengeance(self:leader):
            evolve $self
```
**真实效果**
进化后非标准身材（6/6，+3/+3），无进化后能力。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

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
进化后身材为 4/4（标准 +2/+2），保留谢幕曲对自己主战者造成 1 点伤害并抽 1 张牌，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 7/12（标准 +2/+2），保留突进、毁灭、守护关键词与谢幕曲对敌方主战者造成 5 点伤害。
**原文描述**
进化后 7/12：与进化前能力相同。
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
进化后身材为 3/4（标准 +2/+2），保留虹吸关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/4：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129631020 《魔性扇动者》
**PyAST**
```
card 129631020 "魔性扇动者" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, evolved_attack=2, evolved_life=2, rarity=1):
    evolve:
        grant_keyword enable_vengeance to self:leader [dur=UntilEndOfNextOwnTurn]
        select opponent:board<Follower> Choose(1) where prop:Cost <= 2 -> $t
        destroy $t
        spawn_copy 1 of $t to Board
        grant_keyword rush to $created
```
**真实效果**
进化后非标准身材（2/2，+0/+0）；进化时直到下个己方回合结束为止开启复仇状态（`enable_vengeance`），指定 1 个费用为 2 以下的敌方随从破坏之，召唤 1 个与其同名的随从到己方战场上并给予突进效果。
**原文描述**
进化后 2/2：进化时 到下个自己的回合结束为止，即使自己主战者的生命值为11以上，也会发动反击 状态。指定1个费用为2以下的敌方随从，并将其破坏。使1个与「所指定的随从」同名的随从进入自己的战场。给予该随从突进 效果。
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
                add_to_hand 1 #900631040
            option 2:
                add_to_hand 1 #900631050
        set_cost self:hand<Card> All where (base_card_id==900041310 or base_card_id==900641390) to 1
        if ctr:evolve_count >= 5:
            evolve $self
    on_enter on(self:board<Follower> All where (base_card_id==900631040 or base_card_id==900631050)) if $self is Evolved:
        evolve $trigger
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化后每当饥欲的猫头鹰（#900631040）或豹狮魔兽（#900631050）进入己方战场时，使该随从进化。
**原文描述**
进化后 4/4：当饥欲的猫头鹰或豹狮魔兽进入自己的战场时，使该随从进化。
**结论**
通过

---

### 129641020 《终焉魔狼·芬里尔》
**PyAST**
```
card 129641020 "终焉魔狼·芬里尔" (Follower, clan=吸血鬼, cost=5, atk=3, life=5, rarity=4):
    keywords: [cannot_evolve_with_ep, rush, max_attacks_per_turn(2)]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            destroy $opposing
            evolve $self
    aura if $self is Evolved:
        grant_keyword storm to $self
```
**真实效果**
进化后身材为 5/7（标准 +2/+2）；保留 1 回合可进行 2 次攻击与攻击随从时伤害计算前破坏该随从的能力；进化后常驻获得疾驰关键词。
**原文描述**
进化后 5/7：疾驰
1回合中可进行2次攻击。
攻击时 如果对随从进行攻击，则会在计算伤害之前破坏该随从。
**结论**
通过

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
进化后身材为 7/7（标准 +2/+2），保留突进关键词与谢幕曲洗入 1 张自身到牌库，入场曲除外无其他进化后能力。
**原文描述**
进化后 7/7：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129711010 《仙狐巡礼者》
**PyAST**
```
card 129711010 "仙狐巡礼者" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #102714040
        set_cost self:hand<Card> All where base_card_id==900711520 to 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2），无进化后能力。
**原文描述**
进化后 4/4：(无效果)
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
进化后身材为 6/6（标准 +2/+2），保留己方回合结束时消失生命值 4 以下敌方全体随从的能力。
**原文描述**
进化后 6/6：与进化前能力相同。
**结论**
通过

---

### 129721010 《神圣翼猫》
**PyAST**
```
card 129721010 "神圣翼猫" (Follower, clan=主教, cost=1, atk=1, life=1, evolved_attack=2, evolved_life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            evolve $self
```
**真实效果**
进化后非标准身材（2/2，+1/+1），无进化后能力。
**原文描述**
进化后 2/2：(无效果)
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
进化后身材为 4/6（标准 +2/+2），保留守护关键词与兼有疾驰及守护的己方随从攻击时对敌方全体随从造成 1 点伤害的能力。
**原文描述**
进化后 4/6：与进化前能力相同。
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
进化后身材为 4/4（标准 +2/+2），保留守护关键词与谢幕曲回复主战者 2 点生命值，入场曲除外无其他进化后能力。
**原文描述**
进化后 4/4：与进化前能力相同。（入场曲 能力除外）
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
    evolve:
        summon 1 #101741020
```
**真实效果**
进化后身材为 6/6（标准 +2/+2）；保留己方回合结束时回复月兔妖随从 5 点生命值的能力；进化时召唤 1 个黑天月兔妖（#101741020）到战场上。
**原文描述**
进化后 6/6：自己的回合结束时，回复全部自己的跃剑月兔妖5点生命值。
进化时 召唤1个黑天月兔妖到战场上。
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
进化后身材为 3/5（标准 +2/+2），保留守护关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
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
    aura if $self is Evolved:
        grant_keyword storm to $self
        grant_keyword ward to $self
    strike if $self is Evolved:
        damage_modifier TakenCap amount=0 mask=Ability reduce on self:board<Follower> other All where has clan 主教
        evolve self:board<Follower> other All where (has clan 主教 and not is Evolved)
```
**真实效果**
进化后身材为 5/5（标准 +2/+2）；进化后常驻获得疾驰与守护关键词；进化后攻击时给予己方其他全体主教随从「使因能力受到的伤害转变为 0」效果，并使其中未进化的随从进化（不触发进化时能力）。
**原文描述**
进化后 5/5：疾驰
守护
攻击时 给予自己的其他主教随从全体「使因能力所受到的伤害转变为0（攻击给予的伤害不受影响）」效果，并使其进化。（未进化的随从才会进化。进化时的能力将无法发动）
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
进化后身材为 7/7（标准 +2/+2），无进化后能力。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 129811010 《妖精傀儡》
**PyAST**
```
card 129811010 "妖精傀儡" (Follower, clan=复仇者, cost=1, atk=1, life=1, evolved_attack=2, evolved_life=2, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            add_to_hand 3 #900811050
            summon 2 #920841010
        else:
            if ctr:pp_at_play >= 6:
                add_to_hand 3 #900811050
                summon 1 #920841010
            else:
                add_to_hand 1 #900811050
    evolve:
        add_to_hand 1 #900811050
```
**真实效果**
进化后非标准身材（2/2，+1/+1）；进化时增加 1 张悬丝傀儡（#900811050）到手牌中。
**原文描述**
进化后 2/2：进化时 增加1张悬丝傀儡卡牌到手牌中。
**结论**
通过

---

### 129811020 《机关雄狮》
**PyAST**
```
card 129811020 "机关雄狮" (Follower, clan=复仇者, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare:
        spawn 4 #900811020 to Deck -> $sp
        set_cost $sp to 1
```
**真实效果**
进化后身材为 3/5（标准 +2/+2），保留守护关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/5：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129811030 《喷射旋棍手》
**PyAST**
```
card 129811030 "喷射旋棍手" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=3):
    keywords: [storm]
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            spawn 4 #900811100 to Deck -> $sp
            set_cost $sp to 1
        else:
            spawn 4 #900811030 to Deck -> $sp
            set_cost $sp to 1
```
**真实效果**
进化后身材为 3/3（标准 +2/+2），保留疾驰关键词，入场曲除外无其他进化后能力。
**原文描述**
进化后 3/3：与进化前能力相同。（入场曲 能力除外）
**结论**
通过

---

### 129821010 《虚伪双翼·伊里娜》
**PyAST**
```
card 129821010 "虚伪双翼·伊里娜" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 4 #900841410 to Deck
    evolve:
        add_to_hand 1 #111824010 -> $c
        set_cost $c to 1
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时增加 1 张异次元的侵略（#111824010）到手牌中并使其费用转变为 1。
**原文描述**
进化后 4/4：进化时 增加1张异次元的侵略到手牌中。使其消费转变为1。
**结论**
通过

---

### 129821020 《织系丝线·艾葳米亚》
**PyAST**
```
card 129821020 "织系丝线·艾葳米亚" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        spawn 2 #900811020 to Deck -> $sp
        set_cost $sp to 1
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            evolve $self
    aura if $self is Evolved:
        grant_keyword ward to $self
    last_words if $self is Evolved:
        damage_modifier TakenCap amount=0 charges=1 mask=All reduce on self:leader
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化后常驻获得守护关键词，且进化后谢幕曲给予自己主战者「使下一次受到的伤害转变为 0」效果。
**原文描述**
进化后 4/4：守护
谢幕曲 给予自己的主战者「使下一次受到的伤害转变为0」效果。
**结论**
通过

---

### 129831010 《门扉解放者·拉姿莉》
**PyAST**
```
card 129831010 "门扉解放者·拉姿莉" (Follower, clan=复仇者, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        spawn 2 #900811040 to Deck -> $sp
        set_cost $sp to 1
        tutor self:deck<Spell> Random(1) where prop:Cost == 1
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            recover_ep 1
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 129831020 《失却记忆·贾丝珀》
**PyAST**
```
card 129831020 "失却记忆·贾丝珀" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            grant_keyword free_evolve to $self
    evolve:
        tutor self:deck<Card> distinct Random(2) where (has trait 创造物 and prop:Cost == 1)
```
**真实效果**
进化后身材为 4/4（标准 +2/+2）；进化时从自己牌库随机将 2 种不同名（`distinct`）的费用为 1 的创造物卡各 1 张抽取到手牌中。
**原文描述**
进化后 4/4：进化时 随机将2种费用为1的创造物卡各1张，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 129841010 《混沌的终幕·辛恩》
**PyAST**
```
card 129841010 "混沌的终幕·辛恩" (Follower, clan=复仇者, cost=3, atk=3, life=3, evolved_attack=6, evolved_life=6, rarity=4):
    keywords: [cannot_evolve_with_ep, ward]
    fanfare:
        if ctr:evolve_count >= 5:
            evolve $self
    turn_end turn=Self if $self is Evolved:
        if ctr:evolve_count >= 10:
            destroy opponent:board<Follower> Random(3)
            deal 6 damage to opponent:leader
            restore 6 life to self:leader
            modify_cost self:hand<Card> All by -3
```
**真实效果**
进化后非标准身材（6/6，+3/+3）；保留守护关键词；进化后己方回合结束时，若本局己方随从进化次数为 10 次以上，则随机破坏 3 个敌方随从、对敌方主战者造成 6 点伤害、回复自己主战者 6 点生命值，并使自己手牌中的全部卡牌费用 -3。
**原文描述**
进化后 6/6：守护
自己的回合结束时，如果「这场对战中，自己的随从进化的次数」为10次以上，则会随机破坏3个敌方的随从。给予敌方的主战者6点伤害。回复自己的主战者6点生命值。使自己手牌中的全部卡牌费用-3。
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
进化后身材为 9/9（标准 +2/+2），保留创造物随从进场时给予突进与守护的能力，入场曲除外无其他进化后能力。
**原文描述**
进化后 9/9：与进化前能力相同。（入场曲 能力除外）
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
进化后身材为 8/8（标准 +2/+2），无进化后能力。
**原文描述**
进化后 8/8：(无效果)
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
            discover ctr:X from self:deck<Follower> RandomDistinctCost(ctr:X) offer=ctr:X to Board where (has clan 精灵 and base_card_id != 718141020)
```
**真实效果**
进化后身材为 5/5（标准 +2/+2），无进化后能力。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过
