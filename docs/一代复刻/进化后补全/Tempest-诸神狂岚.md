# Tempest 诸神狂岚 · 进化后效果补全与审阅

> 进度：78 / 78（通过 78 / 错误 0 / 悬置 0）

---

### 104011030 《鱼人智者》
**PyAST**
```
card 104011030 "鱼人智者" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1) where has clan 中立
        buff $selected +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 104511020 《亡月的使徒》
**PyAST**
```
card 104511020 "亡月的使徒" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword ignore_guard to $selected
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 104021030 《彷徨的诗人·艾尔塔》
**PyAST**
```
card 104021030 "彷徨的诗人·艾尔塔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2, evolved_attack=3, evolved_life=3):
    evolve:
        grant_ability to $self:
            aura:
                grant_keyword no_fanfare to self:leader
                grant_keyword no_fanfare to opponent:leader
```
**真实效果**
进化后身材为 3/3（非标准身材，`evolved_attack=3, evolved_life=3`）。进化时给予自身光环：只要本随从在场，双方主战者均获得“无法发动入场曲能力”效果（随本随从离场自动失效）。
**原文描述**
进化后 3/3：进化时 给予双方的主战者「无法发动入场曲 能力」效果。此能力在这个随从离场时失效。
**结论**
通过

---

### 104011040 《猫头鹰》
**PyAST**
```
card 104011040 "猫头鹰" (Follower, clan=中立, cost=2, atk=2, life=1, rarity=1):
    clash:
        if prop:Attack($opposing) == 1:
            destroy $opposing
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。保留进化前“交战时：如果交战随从的攻击力为 1，则破坏该随从”效果。
**原文描述**
进化后 4/3：交战时 与这个随从交战的随从如果攻击力为1，则会破坏该随从。
**结论**
通过

---

### 104111020 《绿荫木灵》
**PyAST**
```
card 104111020 "绿荫木灵" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=1):
    clash:
        debuff $opposing -1/-0
```
**真实效果**
进化后身材为标准 +2/+2（3/4）。保留进化前“交战时：给予交战随从 -1/-0”效果。
**原文描述**
进化后 3/4：交战时 给予与这个随从交战的随从-1/-0效果。
**结论**
通过

---

### 104121020 《小小勇士·斯库娜》
**PyAST**
```
card 104121020 "小小勇士·斯库娜" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    evolve:
        if ctr:combo >= 3:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时，如果本回合已使用的卡牌数达到 3 张以上，则自身获得 +2/+2。
**原文描述**
进化后 4/4：进化时 如果本回合中使用的卡牌数为3张以上，则会获得+2/+2效果。
**结论**
通过

---

### 104211020 《海舰卫士·希莫妮》
**PyAST**
```
card 104211020 "海舰卫士·希莫妮" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
            grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 104321020 《学院新生·露》
**PyAST**
```
card 104321020 "学院新生·露" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=2):
    fanfare:
        tutor self:deck<Card> Random(1) where has state HasOnSpellboost
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 104321030 《幻惑的奇术师》
**PyAST**
```
card 104321030 "幻惑的奇术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    last_words:
        pay earth_sigil(1):
            summon 1 #104321030
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前“谢幕曲：土之秘术 1；召唤 1 个（进化前的）幻惑的奇术师到战场上”效果。
**原文描述**
进化后 4/4：谢幕曲 土之秘术 召唤1个幻惑的奇术师（进化前）到战场上。
**结论**
通过

---

### 104421030 《咏风少年·杰鲁》
**PyAST**
```
card 104421030 "咏风少年·杰鲁" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    evolve:
        if overflow:
            select self:board<Follower> other Choose(1)
            grant_keyword storm to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。进化时，如果觉醒状态已发动，则选择 1 个己方其他随从并给予疾驰。
**原文描述**
进化后 4/4：进化时 如果觉醒 状态已发动， 则会给予1个自己的其他随从疾驰 效果。
**结论**
通过

---

### 104531020 《破魂少女》
**PyAST**
```
card 104531020 "破魂少女" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        pay shadow(4):
            select opponent:board<Follower> Choose(1) where is Evolved
            destroy $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 104611020 《蛛网恶魔》
**PyAST**
```
card 104611020 "蛛网恶魔" (Follower, clan=吸血鬼, cost=2, atk=1, life=4, rarity=1):
    keywords: [ward]
    fanfare:
        if not is Vengeance(self:leader):
            deal 2 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（3/6）。保留守护关键字。
**原文描述**
进化后 3/6：守护
**结论**
通过

---

### 104621020 《巴风特》
**PyAST**
```
card 104621020 "巴风特" (Follower, clan=吸血鬼, cost=2, atk=2, life=1, rarity=2):
    fanfare [enhance(5)]:
        tutor self:deck<Follower> Random(1) where has clan 吸血鬼
        if ctr:pp_at_play >= 5:
            modify_cost $created by -3
```
**真实效果**
进化后身材为标准 +2/+2（4/3），无进化后效果。
**原文描述**
进化后 4/3：(无效果)
**结论**
通过

---

### 104631030 《爱之恶魔·加列德》
**PyAST**
```
card 104631030 "爱之恶魔·加列德" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=3):
    keywords: [taunt_only_me]
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留关键字 `taunt_only_me`（敌方发动可指定本随从的能力时只能指定本随从）。
**原文描述**
进化后 4/4：当敌方发动的能力可指定爱之恶魔·加列德时，则只能指定爱之恶魔·加列德。
**结论**
通过

---

### 104711030 《迷雾萨满》
**PyAST**
```
card 104711030 "迷雾萨满" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword untouchable to $selected
```
**真实效果**
进化后身材为标准 +2/+2（4/4），无进化后效果。
**原文描述**
进化后 4/4：(无效果)
**结论**
通过

---

### 104721030 《圣弓射手·库鲁特》
**PyAST**
```
card 104721030 "圣弓射手·库鲁特" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_healed on(self:leader):
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前“每当己方主战者回复生命值，给予敌方主战者 2 点伤害”效果。
**原文描述**
进化后 4/4：每当自己的主战者回复生命值，给予敌方的主战者2点伤害。
**结论**
通过

---

### 104011020 《战斧斗士》
**PyAST**
```
card 104011020 "战斧斗士" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +3/+3
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 104031020 《风之军神·格里姆尼尔》
**PyAST**
```
card 104031020 "风之军神·格里姆尼尔" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=3):
    keywords: [ward]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            repeat 4 times:
                deal 1 damage to opponent:board<Follower> All
                deal 1 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留守护关键字。
**原文描述**
进化后 4/5：守护
**结论**
通过

---

### 104111030 《邱贝雷》
**PyAST**
```
card 104111030 "邱贝雷" (Follower, clan=精灵, cost=3, atk=1, life=4, rarity=1):
    turn_end turn=Self:
        buff self:board<Follower> other All +0/+1
```
**真实效果**
进化后身材为标准 +2/+2（3/6）。保留进化前“自己回合结束时，给予己方其他随从全体 +0/+1”效果。
**原文描述**
进化后 3/6：自己的回合结束时，给予自己的其他随从全体+0/+1效果。
**结论**
通过

---

### 104111040 《天虫战士》
**PyAST**
```
card 104111040 "天虫战士" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            buff $self +1/+1
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 104211040 《旅者蛙》
**PyAST**
```
card 104211040 "旅者蛙" (Follower, clan=皇家护卫, cost=3, atk=1, life=2, rarity=1):
    turn_end turn=Self:
        grant_keyword ambush to $self
```
**真实效果**
进化后身材为标准 +2/+2（3/4）。保留进化前“自己回合结束时，自身获得潜行”效果。
**原文描述**
进化后 3/4：自己的回合结束时，获得潜行 效果。
**结论**
通过

---

### 104231020 《船团长·莉夏》
**PyAST**
```
card 104231020 "船团长·莉夏" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        grant_ability to self:board<Follower> All where has trait 士兵:
            aura:
                damage_modifier TakenCap amount=0 mask=Ability reduce on $self
                grant_keyword cannot_destroy to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 104311020 《闪亮亮治疗师》
**PyAST**
```
card 104311020 "闪亮亮治疗师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        restore 1 + ctr:spellboost life to self:board<Follower> All
```
**真实效果**
进化后身材为标准 +2/+2（4/5），无进化后效果。
**原文描述**
进化后 4/5：(无效果)
**结论**
通过

---

### 104311030 《夜月的魔法师》
**PyAST**
```
card 104311030 "夜月的魔法师" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        pay earth_sigil(1):
            buff $self +1/+1
            grant_keyword ambush to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/4），无进化后效果。
**原文描述**
进化后 5/4：(无效果)
**结论**
通过

---

### 104411020 《蓝海仙灵》
**PyAST**
```
card 104411020 "蓝海仙灵" (Follower, clan=龙族, cost=3, atk=1, life=1, rarity=1):
    fanfare:
        summon 1 #900444020
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 104411030 《巨镰龙骑士》
**PyAST**
```
card 104411030 "巨镰龙骑士" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=1):
    keywords: [bane]
    fanfare:
        if overflow:
            grant_keyword storm to $self
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留必杀（毁灭）关键字。
**原文描述**
进化后 4/4：毁灭
**结论**
通过

---

### 104511040 《哥布林傀儡》
**PyAST**
```
card 104511040 "哥布林傀儡" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=1):
    turn_end turn=Self:
        pay shadow(4):
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留进化前“自己回合结束时，死灵术 4；自身获得 +2/+2”效果。
**原文描述**
进化后 4/5：自己的回合结束时，死灵术 4；获得+2/+2效果。
**结论**
通过

---

### 104521030 《骨之贵公子》
**PyAST**
```
card 104521030 "骨之贵公子" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        grant_ability to self:board<Follower> All:
            last_words:
                summon 1 #900511010
```
**真实效果**
进化后身材为标准 +2/+2（3/3），无进化后效果。
**原文描述**
进化后 3/3：(无效果)
**结论**
通过

---

### 104611040 《蝙蝠蛙》
**PyAST**
```
card 104611040 "蝙蝠蛙" (Follower, clan=吸血鬼, cost=3, atk=2, life=2, rarity=1):
    turn_end turn=Self:
        buff $self +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留进化前“自己回合结束时，自身获得 +1/+0”效果。
**原文描述**
进化后 4/4：自己的回合结束时，获得+1/+0效果。
**结论**
通过

---

### 104731020 《黄金都市公主·莉迪耶尔》
**PyAST**
```
card 104731020 "黄金都市公主·莉迪耶尔" (Follower, clan=主教, cost=3, atk=3, life=4, rarity=3):
    strike:
        if count(self:board<Follower> other All) > 0:
            deal 2 damage to self:board<Follower> other Random(1)
        else:
            deal 2 damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。保留进化前“攻击时：若己方场上有其他随从则随机给予 1 个己方其他随从 2 点伤害，否则给予己方主战者 2 点伤害”效果。
**原文描述**
进化后 5/6：攻击时 如果自己的战场上有其他的随从，则会随机给予1个自己的其他随从2点伤害，如果自己的战场上没有随从，则会给予自己的主战者2点伤害。
**结论**
通过

---

### 104541010 《灵魂守门人·命忒》
**PyAST**
```
card 104541010 "灵魂守门人·命忒" (Follower, clan=死灵术士, cost=3, atk=2, life=2, rarity=4):
    on_enter on($self):
        gain_shadows 20
    on_leave on($self):
        gain_shadows -20
    on_necromancy:
        gain_shadows event_amount
```
**真实效果**
进化后身材为标准 +2/+2（4/4）。保留离场墓场 -20 与发动死灵术时回复等量墓场效果。
**原文描述**
进化后 4/4：这个随从离开战场时，使自己的墓场-20。（变身除外）
每当自己发动死灵术 时，使自己的墓场+X。X为「该死灵术 的数值」。
**结论**
通过

---

### 104021040 《均衡的大枭》
**PyAST**
```
card 104021040 "均衡的大枭" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        if count(self:deck<Card> All where has clan 中立) >= 20:
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 104121030 《精灵管家·维斯特》
**PyAST**
```
card 104121030 "精灵管家·维斯特" (Follower, clan=精灵, cost=4, atk=2, life=5, rarity=2):
    keywords: [ward]
    on_play on(self:hand<Follower> All where (prop:BaseCost >= 6 and has clan 精灵)):
        reduce_cost $self by 3
```
**真实效果**
进化后身材为标准 +2/+2（4/7）。保留守护关键字。
**原文描述**
进化后 4/7：守护
**结论**
通过

---

### 104221040 《暗影猎命师》
**PyAST**
```
card 104221040 "暗影猎命师" (Follower, clan=皇家护卫, cost=4, atk=2, life=3, rarity=2):
    keywords: [ambush, bane]
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留潜行与必杀（毁灭）关键字。
**原文描述**
进化后 4/5：潜行 毁灭
**结论**
通过

---

### 104241020 《圆桌武士·高文》
**PyAST**
```
card 104241020 "圆桌武士·高文" (Follower, clan=皇家护卫, cost=4, atk=3, life=4, rarity=4):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +1/+1
            grant_keyword rush to $self
    strike:
        reduce_cost self:hand<Card> All where has trait 指挥官 by 1
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。保留进化前“攻击时：己方手牌中的指挥官卡全部费用 -1”效果。
**原文描述**
进化后 5/6：攻击时 自己手牌中的指挥官卡全部费用-1。
**结论**
通过

---

### 104311040 《天轮巨像》
**PyAST**
```
card 104311040 "天轮巨像" (Follower, clan=巫师, cost=4, atk=4, life=3, rarity=1):
    fanfare:
        pay earth_sigil(1):
            select opponent:board<Follower> +leader Choose(1)
            deal 3 damage to $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/5），无进化后效果。
**原文描述**
进化后 6/5：(无效果)
**结论**
通过

---

### 104431030 《勒哈布》
**PyAST**
```
card 104431030 "勒哈布" (Follower, clan=龙族, cost=4, atk=2, life=5, rarity=3):
    keywords: [ward]
    turn_end turn=Self:
        buff $self +prop:PlayPoint/+0
```
**真实效果**
进化后身材为标准 +2/+2（4/7）。保留守护关键字与“自己回合结束时，依己方剩余能量点数获得 +X/+0”效果。
**原文描述**
进化后 4/7：守护 自己的回合结束时，依「自己剩余的能量点值」获得+1/+0效果。
**结论**
通过

---

### 104521020 《欧特鲁斯》
**PyAST**
```
card 104521020 "欧特鲁斯" (Follower, clan=死灵术士, cost=4, atk=1, life=2, rarity=2):
    fanfare:
        deal 2 damage to opponent:board<Follower> Random(1)
        buff self:board<Follower> other Random(1) +2/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/4），无进化后效果。
**原文描述**
进化后 3/4：(无效果)
**结论**
通过

---

### 104611030 《狼人突击兵》
**PyAST**
```
card 104611030 "狼人突击兵" (Follower, clan=吸血鬼, cost=4, atk=2, life=5, rarity=1):
    clash:
        if has ward($opposing):
            grant_keyword bane to $self [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（4/7）。保留进化前“交战时：如果交战随从具有守护，则到回合结束为止获得必杀（毁灭）”效果。
**原文描述**
进化后 4/7：交战时 如果与这个随从交战的随从有守护 效果，则到回合结束为止获得毁灭 效果。
**结论**
通过

---

### 104641010 《贝尔芬格》
**PyAST**
```
card 104641010 "贝尔芬格" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4):
    fanfare:
        draw 2
        if not is Vengeance(self:leader):
            deal (prop:Life(self:leader) - 10) damage to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 104711020 《圣洁的治疗师》
**PyAST**
```
card 104711020 "圣洁的治疗师" (Follower, clan=主教, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            restore 2 life to self:leader
            restore 2 life to self:board<Follower> All
        else:
            select self:board<Follower> +leader Choose(1)
            restore 2 life to $selected
```
**真实效果**
进化后身材为标准 +2/+2（5/5），无进化后效果。
**原文描述**
进化后 5/5：(无效果)
**结论**
通过

---

### 104711040 《章鱼主教》
**PyAST**
```
card 104711040 "章鱼主教" (Follower, clan=主教, cost=4, atk=3, life=4, rarity=1):
    turn_end turn=Self:
        restore 3 life to $self
```
**真实效果**
进化后身材为标准 +2/+2（5/6）。保留进化前“自己回合结束时，回复自身 3 点生命值”效果。
**原文描述**
进化后 5/6：自己的回合结束时，回复这个随从3点生命值。
**结论**
通过

---

### 104021020 《哥布林公主》
**PyAST**
```
card 104021020 "哥布林公主" (Follower, clan=中立, cost=5, atk=2, life=1, rarity=2):
    fanfare:
        summon 2 #100011010
    last_words:
        add_to_hand 1 #900541060
```
**真实效果**
进化后身材为标准 +2/+2（4/3）。保留进化前“谢幕曲：增加 1 张哥布林王到手牌中”效果。
**原文描述**
进化后 4/3：谢幕曲 增加1张哥布林王卡牌到手牌中。
**结论**
通过

---

### 104131030 《丛林守护者》
**PyAST**
```
card 104131030 "丛林守护者" (Follower, clan=精灵, cost=5, atk=4, life=5, rarity=3):
    keywords: [ward]
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            summon 1 #104131030
            grant_keyword storm to self:board<Follower> All where base_card_id==104131030
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留守护关键字。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 104211030 《圆桌武士·崔斯坦》
**PyAST**
```
card 104211030 "圆桌武士·崔斯坦" (Follower, clan=皇家护卫, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has trait 指挥官) > 0:
            grant_ability to $self:
                last_words:
                    summon 1 #104211030
```
**真实效果**
进化后身材为标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 104221020 《鲁米那斯法师》
**PyAST**
```
card 104221020 "鲁米那斯法师" (Follower, clan=皇家护卫, cost=5, atk=2, life=3, rarity=2):
    fanfare:
        summon 1 #101221080
    aura:
        grant_keyword can_evolve_without_ep to self:board<Follower> All where has trait 指挥官
```
**真实效果**
进化后身材为标准 +2/+2（4/5）。保留进化前光环“只要本随从在场，己方指挥官随从不消耗进化点即可进化”。
**原文描述**
进化后 4/5：只要这个随从在战场上，自己的指挥官随从不费用进化点即可进化。（1回合中依旧只能进化1张卡牌）
**结论**
通过

---

### 104331020 《魔导少女·梅薇》
**PyAST**
```
card 104331020 "魔导少女·梅薇" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        draw 7 - count(self:hand All)
        draw 7 - count(opponent:hand All) [owner=Opponent]
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 104411040 《圣域海马》
**PyAST**
```
card 104411040 "圣域海马" (Follower, clan=龙族, cost=5, atk=3, life=5, rarity=1, evolved_attack=7, evolved_life=7):
    keywords: [ward]
    on_evolve:
        remove_keyword ward from $self
```
**真实效果**
进化后身材为 7/7（非标准身材，`evolved_attack=7, evolved_life=7`）。本随从进化时移除自身的守护关键字。
**原文描述**
进化后 7/7：(没有守护效果)
**结论**
通过

---

### 104421020 《邪毒的紫龙》
**PyAST**
```
card 104421020 "邪毒的紫龙" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=2):
    turn_end turn=Self:
        select self:hand sort=Cost First(1)
        discard $selected
        buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留进化前“自己回合结束时，随机舍弃 1 张手牌中费用最低的卡牌，并获得 +2/+2”效果。
**原文描述**
进化后 6/7：自己的回合结束时，随机舍弃1张手牌中费用最低的卡牌，并获得+2/+2效果。
**结论**
通过

---

### 104421040 《拉斯杜雷克》
**PyAST**
```
card 104421040 "拉斯杜雷克" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            deal 3 damage to any:board<Follower> other All
        else:
            deal 1 damage to any:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 104441010 《水龙神巫女》
**PyAST**
```
card 104441010 "水龙神巫女" (Follower, clan=龙族, cost=5, atk=4, life=5, rarity=4):
    fanfare:
        if prop:TurnIndex >= 5:
            gain_max_pp 1
    turn_end turn=Self:
        if overflow:
            restore 3 life to self:leader
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留进化前“自己回合结束时，若觉醒状态已发动，则回复己方主战者 3 点生命值”效果。
**原文描述**
进化后 6/7：如果觉醒 状态已发动，则会在自己的回合结束时回复自己的主战者3点生命值。
**结论**
通过

---

### 104521040 《忌刃战士》
**PyAST**
```
card 104521040 "忌刃战士" (Follower, clan=死灵术士, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        if count(self:board<Follower> other All) > 0:
            select self:board<Follower> other Choose(1)
            destroy $selected
            buff $self +2/+2
```
**真实效果**
进化后身材为标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 104621030 《弗拉德·德古拉》
**PyAST**
```
card 104621030 "弗拉德·德古拉" (Follower, clan=吸血鬼, cost=5, atk=4, life=5, rarity=2):
    turn_end turn=Self if $self is Evolved:
        deal 1 damage to any:board<Follower> other All
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。进化后，自己回合结束时给予其他随从全体 1 点伤害。
**原文描述**
进化后 6/7：自己的回合结束时，给予其他随从全体1点伤害。
**结论**
通过

---

### 104621040 《混沌方舟》
**PyAST**
```
card 104621040 "混沌方舟" (Follower, clan=吸血鬼, cost=5, atk=3, life=4, rarity=2):
    fanfare:
        if is Vengeance(self:leader):
            discover 2 from self:deck<Follower> Random(2) offer=2 to Board where prop:Cost <= 2
        else:
            discover 1 from self:deck<Follower> Random(1) offer=1 to Board where prop:Cost <= 2
```
**真实效果**
进化后身材为标准 +2/+2（5/6），无进化后效果。
**原文描述**
进化后 5/6：(无效果)
**结论**
通过

---

### 104721020 《黄金都市守墓人·索妮亚》
**PyAST**
```
card 104721020 "黄金都市守墓人·索妮亚" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=2):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All) == 0:
            buff $self +1/+0
            damage_modifier TakenCap amount=0 mask=Ability reduce on $self
```
**真实效果**
进化后身材为标准 +2/+2（5/7）。保留守护关键字。
**原文描述**
进化后 5/7：守护
**结论**
通过

---

### 104131020 《冰晶光芒·艾琳》
**PyAST**
```
card 104131020 "冰晶光芒·艾琳" (Follower, clan=精灵, cost=6, atk=4, life=6, rarity=3):
    keywords: [ward]
    fanfare [enhance(8)]:
        restore 3 life to self:leader
        if ctr:pp_at_play >= 8:
            recover_ep 1
```
**真实效果**
进化后身材为标准 +2/+2（6/8）。保留守护关键字。
**原文描述**
进化后 6/8：守护
**结论**
通过

---

### 104221030 《乔利·罗杰》
**PyAST**
```
card 104221030 "乔利·罗杰" (Follower, clan=皇家护卫, cost=6, atk=5, life=6, rarity=2):
    fanfare:
        modes Random(pick=1):
            option 1:
                grant_keyword rush to $self
            option 2:
                grant_keyword bane to $self
            option 3:
                grant_keyword ward to $self
```
**真实效果**
进化后身材为标准 +2/+2（7/8），无进化后效果。
**原文描述**
进化后 7/8：(无效果)
**结论**
通过

---

### 104341020 《魔导巨兵》
**PyAST**
```
card 104341020 "魔导巨兵" (Follower, clan=巫师, cost=6, atk=6, life=6, rarity=4):
    keywords: [untouchable]
    fanfare:
        counter X on $self = count(self:hand<Amulet> All where has trait 土之印)
        discard self:hand<Amulet> All where has trait 土之印
        buff $self +(ctr:X * 2)/+(ctr:X * 2)
```
**真实效果**
进化后身材为标准 +2/+2（8/8）。保留关键字 `untouchable`（敌方的能力无法指定此卡牌）。
**原文描述**
进化后 8/8：敌方的能力无法指定此卡牌。
**结论**
通过

---

### 104431020 《凤凰骑手·爱娜》
**PyAST**
```
card 104431020 "凤凰骑手·爱娜" (Follower, clan=龙族, cost=6, atk=1, life=5, rarity=3):
    keywords: [storm]
    fanfare:
        buff $self +count(any:board<Follower> other All)/+0
```
**真实效果**
进化后身材为标准 +2/+2（3/7）。保留疾驰关键字。
**原文描述**
进化后 3/7：疾驰
**结论**
通过

---

### 104511030 《漆黑的镰刀手》
**PyAST**
```
card 104511030 "漆黑的镰刀手" (Follower, clan=死灵术士, cost=6, atk=3, life=6, rarity=1):
    keywords: [bane]
    last_words:
        grant_keyword bane to self:board<Follower> Random(1)
```
**真实效果**
进化后身材为标准 +2/+2（5/8）。保留必杀（毁灭）关键字与进化前“谢幕曲：随机给予 1 个己方随从必杀（毁灭）”效果。
**原文描述**
进化后 5/8：毁灭 谢幕曲 随机给予1个自己的随从毁灭 效果。
**结论**
通过

---

### 104721040 《卡吕冬》
**PyAST**
```
card 104721040 "卡吕冬" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=2):
    keywords: [rush]
    fanfare:
        advance_countdown self:board<Amulet> All by 1
```
**真实效果**
进化后身材为标准 +2/+2（6/6）。保留突进关键字。
**原文描述**
进化后 6/6：突进
**结论**
通过

---

### 104731030 《酷刑审判者》
**PyAST**
```
card 104731030 "酷刑审判者" (Follower, clan=主教, cost=6, atk=3, life=5, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1) where prop:Life <= 3
        banish $selected
        draw 1
```
**真实效果**
进化后身材为标准 +2/+2（5/7），无进化后效果。
**原文描述**
进化后 5/7：(无效果)
**结论**
通过

---

### 104031010 《愈音奏者·亨莉雅妲》
**PyAST**
```
card 104031010 "愈音奏者·亨莉雅妲" (Follower, clan=中立, cost=7, atk=4, life=5, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1) where has state AttackedThisTurn
        fully_restore $selected
        reset_attack $selected
```
**真实效果**
进化后身材为标准 +2/+2（6/7），无进化后效果。
**原文描述**
进化后 6/7：(无效果)
**结论**
通过

---

### 104121040 《勇猛的矮人》
**PyAST**
```
card 104121040 "勇猛的矮人" (Follower, clan=精灵, cost=7, atk=6, life=5, rarity=2):
    clash:
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（8/7）。保留进化前“交战时：给予敌方主战者 2 点伤害”效果。
**原文描述**
进化后 8/7：交战时 给予敌方的主战者2点伤害。
**结论**
通过

---

### 104141010 《精灵女王》
**PyAST**
```
card 104141010 "精灵女王" (Follower, clan=精灵, cost=7, atk=6, life=6, rarity=4):
    fanfare:
        restore ctr:shadow life to self:leader
        counter shadow = 0
```
**真实效果**
进化后身材为标准 +2/+2（8/8），无进化后效果。
**原文描述**
进化后 8/8：(无效果)
**结论**
通过

---

### 104241010 《不灭英杰·罗兰》
**PyAST**
```
card 104241010 "不灭英杰·罗兰" (Follower, clan=皇家护卫, cost=7, atk=4, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:board<Amulet> All where base_card_id==900241020) == 0:
            summon 1 #900241020
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留守护关键字。
**原文描述**
进化后 6/7：守护
**结论**
通过

---

### 104531030 《不灭君王》
**PyAST**
```
card 104531030 "不灭君王" (Follower, clan=死灵术士, cost=7, atk=4, life=5, rarity=3):
    fanfare:
        summon 2 #107511030
    last_words:
        add_to_hand 1 #900511060
        set_cost self:hand<Follower> All where base_card_id==900511060 to 0
```
**真实效果**
进化后身材为标准 +2/+2（6/7）。保留进化前“谢幕曲：增加 1 张巫王卡牌到手牌中，并使其费用转变为 0”效果。
**原文描述**
进化后 6/7：谢幕曲 增加1张巫王卡牌到手牌中，并使其费用转变为0。
**结论**
通过

---

### 104631020 《灵魂终结者》
**PyAST**
```
card 104631020 "灵魂终结者" (Follower, clan=吸血鬼, cost=7, atk=4, life=6, rarity=3):
    keywords: [storm]
    on_destroy on(any:board<Follower> other All):
        buff $self +1/+0
```
**真实效果**
进化后身材为标准 +2/+2（6/8）。保留疾驰关键字与进化前“每当其他随从被破坏时，获得 +1/+0”效果。
**原文描述**
进化后 6/8：疾驰 每当其他随从被破坏时，获得+1/+0效果。
**结论**
通过

---

### 104031030 《威震的半兽人》
**PyAST**
```
card 104031030 "威震的半兽人" (Follower, clan=中立, cost=8, atk=6, life=6, rarity=3, evolved_attack=6, evolved_life=6):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
进化后身材为 6/6（非标准身材，`evolved_attack=6, evolved_life=6`）。进化时触发自身的入场曲能力（对敌方主战者或 1 个敌方随从造成 3 点伤害）。
**原文描述**
进化后 6/6：进化时 给予敌方的主战者或1个敌方的随从3点伤害。
**结论**
通过

---

### 104141020 《森林深处的异种》
**PyAST**
```
card 104141020 "森林深处的异种" (Follower, clan=精灵, cost=8, atk=8, life=8, rarity=4):
    strike if is CurrentAttackHitLeader($trigger):
        adjust_life opponent:leader to 0
```
**真实效果**
进化后身材为标准 +2/+2（10/10）。保留进化前“攻击时：若攻击敌方主战者，则使其生命值变为 0”效果。
**原文描述**
进化后 10/10：攻击时 如果对敌方的主战者进行攻击，则会给予使敌方的主战者生命值转变为0的伤害。
**结论**
通过

---

### 104231030 《骑空团总长·瓦佛利特》
**PyAST**
```
card 104231030 "骑空团总长·瓦佛利特" (Follower, clan=皇家护卫, cost=8, atk=5, life=5, rarity=3):
    fanfare:
        buff self:board<Follower> other All +2/+2
        grant_keyword ward to self:board<Follower> All where has trait 士兵
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 104331030 《老迈的龙法魔道士》
**PyAST**
```
card 104331030 "老迈的龙法魔道士" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=3):
    fanfare:
        if ctr:earth_sigil > 0:
            pay earth_sigil(1):
                summon 1 #900411020
        else:
            summon 1 #900411010
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 104441020 《乌洛波罗斯》
**PyAST**
```
card 104441020 "乌洛波罗斯" (Follower, clan=龙族, cost=8, atk=8, life=4, rarity=4):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
    last_words:
        restore 3 life to self:leader
        add_to_hand 1 #104441020
```
**真实效果**
进化后身材为标准 +2/+2（10/6）。保留进化前“谢幕曲：回复己方主战者 3 点生命，增加 1 张乌洛波罗斯到手牌中”效果。
**原文描述**
进化后 10/6：谢幕曲 回复自己的主战者3点生命。增加1张乌洛波罗斯卡牌到手牌中。
**结论**
通过

---

### 104641020 《祸流巨蛇》
**PyAST**
```
card 104641020 "祸流巨蛇" (Follower, clan=吸血鬼, cost=8, atk=5, life=5, rarity=4):
    fanfare:
        if is Vengeance(self:leader):
            repeat 5 times:
                summon 1 #104641020
        else:
            summon 1 #104641020
```
**真实效果**
进化后身材为标准 +2/+2（7/7），无进化后效果。
**原文描述**
进化后 7/7：(无效果)
**结论**
通过

---

### 104041020 《伊斯拉菲尔》
**PyAST**
```
card 104041020 "伊斯拉菲尔" (Follower, clan=中立, cost=9, atk=8, life=8, rarity=4):
    fanfare:
        restore 4 life to self:leader
    strike:
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
```
**真实效果**
进化后身材为标准 +2/+2（10/10）。保留进化前“攻击时：给予敌方主战者与敌方随从全体 2 点伤害”效果。
**原文描述**
进化后 10/10：攻击时 给予敌方的主战者与敌方的随从全体2点伤害。
**结论**
通过

---

### 104321040 《奇美拉》
**PyAST**
```
card 104321040 "奇美拉" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=2):
    on_spellboost:
        modify_cost $self by -1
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

### 104341010 《言灵使者·洋荷》
**PyAST**
```
card 104341010 "言灵使者·洋荷" (Follower, clan=巫师, cost=9, atk=4, life=4, rarity=4):
    fanfare:
        set_cost self:hand<Follower> All to 0 [dur=ThisTurn]
        grant_keyword no_fanfare to self:leader [dur=ThisTurn]
        grant_keyword cannot_attack_leaders to self:board<Follower> All [dur=ThisTurn]
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All):
                grant_keyword cannot_attack_leaders to $trigger [dur=ThisTurn]
```
**真实效果**
进化后身材为标准 +2/+2（6/6），无进化后效果。
**原文描述**
进化后 6/6：(无效果)
**结论**
通过

---

### 104741020 《天曜盾甲》
**PyAST**
```
card 104741020 "天曜盾甲" (Follower, clan=主教, cost=9, atk=8, life=8, rarity=4):
    keywords: [untouchable]
    aura:
        damage_modifier TakenCap amount=0 mask=All reduce on $self
```
**真实效果**
进化后身材为标准 +2/+2（10/10）。保留关键字 `untouchable` 与光环“受到的所有伤害皆转变为 0”。
**原文描述**
进化后 10/10：给予这个随从的伤害皆转变为0。这个随从，不会受到其他卡牌能力影响（改变攻击力/生命值的能力除外）。（例如：「破坏」能力及「消失」能力等皆对这个随从无效）
**结论**
通过
