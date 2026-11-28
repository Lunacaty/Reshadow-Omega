# CDB（示天龙剑）· 全量检查

> 进度：156 / 156（已完成，通过 156 / 错误 0 / 悬置 0）

---

### 126011010 《宣告天使》
**PyAST**
```
card 126011010 "宣告天使" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +3/+3
            deal 5 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
守护 / 入场曲 爆能强化 7； 获得+3/+3效果。给予敌方的主战者5点伤害。
**结论**
通过

---

### 126011020 《犀牛人》
**PyAST**
```
card 126011020 "犀牛人" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=2):
    keywords: [not_be_attacked]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（中立 5费）。
**原文描述**
无法被攻击。 / 入场曲 爆能强化 7； 使这个从者进化。
**结论**
通过

---

### 126014010 《穿刺陷阱》
**PyAST**
```
card 126014010 "穿刺陷阱" (Spell, clan=中立, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
破坏1个敌方的从者。 / 给予敌方的主战者2点伤害。
**结论**
通过

---

### 126021010 《自然派画家》
**PyAST**
```
card 126021010 "自然派画家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        select self:hand<Follower> Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
入场曲 给予1张自己手牌中的从者卡必杀 效果。
**结论**
通过

---

### 126021020 《迷宫探索者》
**PyAST**
```
card 126021020 "迷宫探索者" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        grant_keyword ignore_guard to $selected
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
入场曲 给予1个自己的其他从者+1/+1与「可无视守护 效果进行攻击」效果。
**结论**
通过

---

### 126031010 《洁翼之狮·嘉鲁艾尔》
**PyAST**
```
card 126031010 "洁翼之狮·嘉鲁艾尔" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where (has clan 中立 and prop:BaseCost >= 5) -> $t
        reduce_cost $t by 2 [dur=ThisTurn]
        grant_ability to $t:
            turn_end turn=Self:
                destroy $self
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
入场曲 到回合结束为止，使1张自己手牌中「原始消费为5以上的中立从者卡」消费-2，并给予该卡片「自己的回合结束时，破坏自己战场上的这个从者」效果。
**结论**
通过

---

### 126031020 《弗蕾亚》
**PyAST**
```
card 126031020 "弗蕾亚" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        tutor self:deck<Follower> Random(1) where has any trait
        if ctr:ep@self > ctr:ep@opp:
            counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
入场曲 随机将1张「拥有类型的从者卡」，由自己的牌堆抽取到手牌中。如果自己剩余的EP多于敌方的EP，则会回复自己的PP 1点。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 126034010 《伟大的意志》
**PyAST**
```
card 126034010 "伟大的意志" (Spell, clan=中立, cost=2, rarity=3):
    on_play:
        draw 1
        select opponent:board<Follower> Choose(1)
        damage_modifier DealtCap amount=0 mask=All reduce on $selected [dur=UntilStartOfOwnTurn]
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
抽取1张卡片。 / 到下个自己的回合开始为止，给予1个敌方的从者「使所造成的伤害转变为0」效果。（攻击与能力所造成的伤害皆会转变为0）
**结论**
通过

---

### 126041010 《乌拉诺斯》
**PyAST**
```
card 126041010 "乌拉诺斯" (Follower, clan=中立, cost=4, atk=3, life=3, rarity=4):
    keywords: [cannot_evolve_with_ep]
    fanfare:
        banish opponent:board<Follower> Random(1) where prop:Life <= 3
        if count(self:deck<Card> All) <= 20:
            restore 3 life to self:leader
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
无法使用EP进化。（能力可以使这个从者进化） / 入场曲 使1个生命值为3以下的敌方从者消失。如果自己牌堆中的卡片张数为20以下，则会回复自己的主战者3点生命值。使这个从者进化。
**结论**
通过

---

### 126041020 《庭园追忆·奥莉薇与希尔薇娅》
**PyAST**
```
card 126041020 "庭园追忆·奥莉薇与希尔薇娅" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        recover_ep 3
```
**真实效果**
已逐卡阅读 PyAST（中立 5费）。
**原文描述**
守护 / 入场曲 使自己的EP回复至上限。
**结论**
通过

---

### 126111010 《追梦的精灵》
**PyAST**
```
card 126111010 "追梦的精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900141190
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 增加1张藏宝图卡片到手牌中。
**结论**
通过

---

### 126111020 《林野的精灵术师》
**PyAST**
```
card 126111020 "林野的精灵术师" (Follower, clan=精灵, cost=5, atk=4, life=2, rarity=1):
    fanfare:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
入场曲 给予敌方的从者全体4点伤害。
**结论**
通过

---

### 126111030 《栖木的飞鼠》
**PyAST**
```
card 126111030 "栖木的飞鼠" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(8)]:
        add_to_hand 2 #900111010
        if ctr:pp_at_play >= 8:
            summon 2 #900141200
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 增加2张妖精卡片到手牌中。 / 爆能强化 8； 召唤2只森林之狼到战场上。
**结论**
通过

---

### 126114010 《花舞微风》
**PyAST**
```
card 126114010 "花舞微风" (Spell, clan=精灵, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        bounce $selected
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
使1个自己的从者或1个自己的护符返回手牌中。 / 回复自己的主战者1点生命值。
**结论**
通过

---

### 126121010 《蔷薇鹿人》
**PyAST**
```
card 126121010 "蔷薇鹿人" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=2):
    accelerate #126121010 (cost=1):
        on_play:
            tutor self:deck<Spell> Random(1) where (has clan 精灵 and prop:Cost == 1)
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 精灵 and prop:Cost == 1)
        counter pp by 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
本回合中如果自己的「使战场上的卡片返回手牌中」能力已发动，则可发动激奏 效果。 / 激奏 1； 随机将1张消费为1的精灵法术卡，由自己的牌堆抽取到手牌中。 / ---------- / 入场曲 随机将1张消费为1的精灵从者卡，由自己的牌堆抽取到手牌中。回复自己的PP 1点。
**结论**
通过

---

### 126121020 《迷林的大枭》
**PyAST**
```
card 126121020 "迷林的大枭" (Follower, clan=精灵, cost=4, atk=3, life=4, rarity=2):
    keywords: [ambush]
    fanfare:
        if ctr:combo >= 3:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
潜行 / 入场曲 本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会使这个从者进化。
**结论**
通过

---

### 126121030 《森林商贩》
**PyAST**
```
card 126121030 "森林商贩" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=2):
    fanfare:
        draw 1
        if ctr:combo >= 3:
            buff self:board<Follower> All +1/+0
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 抽取1张卡片。本回合中如果已经使用的卡片数为2张以上（不包含本卡片），则会给予自己的从者全体+1/+0效果。
**结论**
通过

---

### 126131010 《花绽之狼·史雷特》
**PyAST**
```
card 126131010 "花绽之狼·史雷特" (Follower, clan=精灵, cost=2, atk=1, life=2, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where (has clan 精灵 and base_card_id != 126131010)
        reduce_cost $selected by 2 [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
入场曲 到回合结束为止，使1张自己手牌中的精灵从者卡（花绽之狼·史雷特除外）消费-2。
**结论**
通过

---

### 126131020 《千日菊小熊》
**PyAST**
```
card 126131020 "千日菊小熊" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:bounce_count >= 5:
            grant_keyword storm to $self
    last_words:
        add_to_hand 1 #126114010
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
入场曲 这场对战中，如果自己的「使战场上的卡片返回手牌中」能力发动的次数为5次以上，则会获得疾驰 效果。 / 谢幕曲 增加1张花舞微风卡片到手牌中。
**结论**
通过

---

### 126131030 《奋勉的公主·梅莉奥妮》
**PyAST**
```
card 126131030 "奋勉的公主·梅莉奥妮" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=3):
    on_enter on(self:board<Follower> All where base_card_id==900111010):
        grant_keyword rush to $trigger
    fanfare:
        add_to_hand 1 #900111010
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
每当妖精进入自己的战场时，给予该从者突进 效果。 / 入场曲 增加1张妖精卡片到手牌中。
**结论**
通过

---

### 126141010 《波斯菊之牙》
**PyAST**
```
card 126141010 "波斯菊之牙" (Follower, clan=精灵, cost=6, atk=5, life=6, rarity=4):
    turn_end turn=Self:
        counter X on $self = ctr:bounce_this_turn
        bounce self:board<Follower> other All
        restore ctr:X life to self:leader
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
自己的回合结束时，使自己的其他从者全部返回手牌中。回复自己的主战者X点生命值。X为「自己的本回合中，因使战场上的卡片返回手牌中能力而离开战场的卡片张数」。 / 入场曲 到敌方的回合结束为止，获得潜行 效果。
**结论**
通过

---

### 126141020 《黑百合女王·诺瓦莉丝》
**PyAST**
```
card 126141020 "黑百合女王·诺瓦莉丝" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 2 #900111010
        buff self:board<Follower> All where (base_card_id==900111010 and prop:Attack == 1) +1/+0
        buff self:hand<Card> All where (base_card_id==900111010 and prop:Attack($self) == 1) +1/+0
        grant_ability to self:board<Follower> All where base_card_id==900111010:
            last_words:
                deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
入场曲 增加2张妖精卡片到手牌中。给予自己战场上与手牌中全部「攻击力为1的妖精」+1/+0及「谢幕曲 给予敌方的主战者2点伤害」效果。
**结论**
通过

---

### 126141030 《恩眷精灵》
**PyAST**
```
card 126141030 "恩眷精灵" (Follower, clan=精灵, cost=4, atk=2, life=4, rarity=4):
    turn_end turn=Self:
        if prop:Life(self:leader) >= 20:
            banish opponent:board<Follower> All where prop:Life <= 6
        else:
            banish opponent:board<Follower> All where prop:Life <= 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
自己的回合结束时，使生命值为2以下的敌方从者全部消失。如果自己主战者的生命值为20以上，则会由原本的生命值为2以下转变为生命值为6以下。
**结论**
通过

---

### 126211010 《火炎战士》
**PyAST**
```
card 126211010 "火炎战士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:board<Follower> All where has state Damaged) > 0:
            deal 2 damage to opponent:board<Follower> Random(1)
        else:
            deal 1 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 给予1个敌方的从者1点伤害。如果自己的战场上有已受到伤害的从者，则会由原本的1点伤害转变为2点伤害。给予敌方的主战者2点伤害。
**结论**
通过

---

### 126211020 《洁白骑士》
**PyAST**
```
card 126211020 "洁白骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $d
        spawn_copy 1 of $d to Deck
        discard $d
        draw 1
        if has trait 指挥官($d):
            buff $self +0/+1
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 舍弃1张自己的手牌，并增加1张与之同名的卡片到牌堆中。抽取1张卡片。如果舍弃的卡片为指挥官卡，则会获得+0/+1效果。
**结论**
通过

---

### 126211030 《战斗女仆》
**PyAST**
```
card 126211030 "战斗女仆" (Follower, clan=皇室护卫, cost=1, atk=1, life=3, rarity=2):
    keywords: [rush]
    fanfare:
        deal 2 damage to $self
        if ctr:rally >= 10:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
突进 / 入场曲 给予这个从者2点伤害。协作 10； 给予敌方的从者全体2点伤害。
**结论**
通过

---

### 126211040 《远望的船长》
**PyAST**
```
card 126211040 "远望的船长" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        summon 1 #900211120
        summon 1 #900211350
        summon 1 #900211360
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 6费）。
**原文描述**
守护 / 入场曲 召唤1个恶浪海贼、1个加农炮水手与1个巡洋突击兵到战场上。
**结论**
通过

---

### 126221010 《音速骑士》
**PyAST**
```
card 126221010 "音速骑士" (Follower, clan=皇室护卫, cost=4, atk=3, life=3, rarity=2):
    keywords: [storm]
    strike:
        if count(self:board<Follower> All where has state Damaged) > 0:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
疾驰 / 攻击时 如果自己的战场上有已受到伤害的从者，则会回复自己的PP 2点。
**结论**
通过

---

### 126221020 《高雅的盗贼》
**PyAST**
```
card 126221020 "高雅的盗贼" (Follower, clan=皇室护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [bane]
    fanfare:
        add_to_hand 1 #900211290
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
必杀 / 入场曲 增加1张闪耀的金币卡片到手牌中。
**结论**
通过

---

### 126221030 《魔鞭少女》
**PyAST**
```
card 126221030 "魔鞭少女" (Follower, clan=皇室护卫, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:rally >= 15:
            repeat 3 times:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
        else:
            if ctr:rally >= 7:
                repeat 2 times:
                    select opponent:board<Follower> +leader Random(1)
                    deal 2 damage to $selected
            else:
                select opponent:board<Follower> +leader Random(1)
                deal 2 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 2费）。
**原文描述**
入场曲 随机给予敌方的主战者或1个敌方的从者2点伤害。此行动将进行1次。协作 7； 由原本的1次转变为2次。协作 15； 由原本的2次转变为3次。
**结论**
通过

---

### 126231010 《锐枪骑士·埃米罗斯》
**PyAST**
```
card 126231010 "锐枪骑士·埃米罗斯" (Follower, clan=皇室护卫, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(self:board<Follower> other All where has trait 英雄) > 0:
            buff $self +1/+0
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 1费）。
**原文描述**
入场曲 如果自己的战场上有其他英雄从者，则会获得+1/+0与疾驰 效果。
**结论**
通过

---

### 126231020 《正义盗贼·卡婕》
**PyAST**
```
card 126231020 "正义盗贼·卡婕" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        tutor self:deck<Card> Random(1) where has enhance
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
入场曲 随机将1张「有爆能强化 效果的卡片」，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 126234010 《英勇出击！》
**PyAST**
```
card 126234010 "英勇出击！" (Spell, clan=皇室护卫, cost=5, rarity=3):
    on_play:
        discover 2 from self:deck<Follower> distinct Random(2) offer=2 to Hand where has trait 英雄
        counter X on $self = count(self:hand<Card> All where has trait 英雄)
        deal ctr:X damage to opponent:board<Follower> All
        if count(self:board<Follower> All where has state Damaged) > 0:
            summon 1 #126221010
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 5费）。
**原文描述**
随机将2种英雄从者卡各1张，由自己的牌堆抽取到手牌中。随后，给予敌方的从者全体X点伤害。X为「自己手牌中的英雄从者卡张数」。 / 如果自己的战场上有已受到伤害的从者，则会召唤1个音速骑士到战场上。
**结论**
通过

---

### 126241010 《骁勇剑士》
**PyAST**
```
card 126241010 "骁勇剑士" (Follower, clan=皇室护卫, cost=4, atk=3, life=5, rarity=4):
    aura:
        damage_modifier TakenCap amount=3 mask=All reduce on $self
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            draw_to 7
            set_cost self:hand<Follower> All where has trait 英雄 to 0 [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 4费）。
**原文描述**
这个从者受到的伤害如果为4以上，则会转变为3。 / 入场曲 爆能强化 7； 抽取卡片至自己的手牌数为7张。到回合结束为止，使自己手牌中全部的英雄从者卡消费转变为0。
**结论**
通过

---

### 126241020 《武装千金的大参谋》
**PyAST**
```
card 126241020 "武装千金的大参谋" (Follower, clan=皇室护卫, cost=3, atk=3, life=3, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                add_to_hand 1 #900241130
            option 2:
                add_to_hand 1 #900241140
            option 3:
                add_to_hand 1 #900241150
        if ctr:rally >= 10:
            reduce_cost self:hand<Card> All where (base_card_id==900241130 or base_card_id==900241140 or base_card_id==900241150) by 3 [dur=ThisTurn]
    on_play on(self:hand<Spell> All):
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 3费）。
**原文描述**
·商人的鉴定 / ·绚丽的美技 / ·双剑之技 / 入场曲 增加1张命运抉择 所指定的卡片到手牌中。协作 10； 到回合结束为止，使其消费-3。 / ---------- / 当自己使用法术卡时，使这个从者进化。
**结论**
通过

---

### 126241030 《顶峰战将》
**PyAST**
```
card 126241030 "顶峰战将" (Follower, clan=皇室护卫, cost=5, atk=2, life=4, rarity=4):
    fanfare:
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 3)
        buff $created +0/+1
        grant_keyword rush to $created
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 2)
        buff $created +0/+1
        grant_keyword rush to $created
        discover 1 from self:deck<Follower> Random(1) offer=1 to Board where (has clan 皇室护卫 and prop:Cost == 1)
        buff $created +0/+1
        grant_keyword rush to $created
```
**真实效果**
已逐卡阅读 PyAST（皇室护卫 5费）。
**原文描述**
入场曲 随机将消费为3的皇家护卫从者卡与消费为2的皇家护卫从者卡与消费为1的皇家护卫从者卡各1张，由自己的牌堆召唤到战场上。给予上述卡片+0/+1与突进 效果。
**结论**
通过

---

### 126311010 《奇幻城堡》
**PyAST**
```
card 126311010 "奇幻城堡" (Follower, clan=巫师, cost=3, atk=1, life=2, rarity=1):
    keywords: [ward]
    fanfare:
        summon 2 #900311090
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
守护 / 入场曲 召唤2个奇幻士兵到战场上。
**结论**
通过

---

### 126311020 《预见的魔法师》
**PyAST**
```
card 126311020 "预见的魔法师" (Follower, clan=巫师, cost=1, atk=1, life=2, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(1) where prop:Cost == 1 -> $t
        spawn_copy 1 of $t to Board
        grant_ability to $created:
            turn_end turn=Opponent:
                banish $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
入场曲 召唤1个与「消费为1的1个自己的其他从者」同名的从者到战场上。给予该从者「敌方的回合结束时，使这个从者消失」效果。
**结论**
通过

---

### 126311030 《扑克奇术师》
**PyAST**
```
card 126311030 "扑克奇术师" (Follower, clan=巫师, cost=4, atk=3, life=4, rarity=1):
    turn_end turn=Self:
        spellboost self:hand All by 3
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
自己的回合结束时，发动3次魔力增幅。
**结论**
通过

---

### 126314010 《液态球体》
**PyAST**
```
card 126314010 "液态球体" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        repeat 2 times:
            if ctr:spellboost >= 5:
                deal 1 damage to opponent:board<Follower> Random(1)
        if ctr:spellboost < 5:
            deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
魔力增幅 +1点伤害 / 随机给予1个敌方的从者1点伤害。如果这张卡片的魔力增幅 次数为5次以上，则会由原本的1个转变为2个。
**结论**
通过

---

### 126321010 《奇幻骑士》
**PyAST**
```
card 126321010 "奇幻骑士" (Follower, clan=巫师, cost=6, atk=3, life=2, rarity=2):
    on_leave on(self:board<Follower> All where base_card_id==900311090):
        reduce_cost $self by 1
    keywords: [storm]
    fanfare:
        summon 2 #900311090
```
**真实效果**
已逐卡阅读 PyAST（巫师 6费）。
**原文描述**
每当自己的奇幻士兵离场时，使自己手牌中的这张卡片消费-1。（变身除外） / ---------- / 疾驰 / 入场曲 召唤2个奇幻士兵到战场上。
**结论**
通过

---

### 126321020 《牌卡术师·梦璃》
**PyAST**
```
card 126321020 "牌卡术师·梦璃" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=3):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        tutor self:deck<Card> Random(1) where (has state HasOnSpellboost and base_card_id != 126321020)
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
魔力增幅 消费-1 / 入场曲 随机将1张有魔力增幅 效果的卡片（牌卡术师·梦璃除外），由自己的牌堆抽取到手牌中。 / 谢幕曲 发动1次魔力增幅。
**结论**
通过

---

### 126324010 《镜像召唤》
**PyAST**
```
card 126324010 "镜像召唤" (Spell, clan=巫师, cost=4, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) -> $t
        spawn_copy 1 of $t to Board
        grant_keyword ward to $created
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
召唤1个与「自己的1个从者」同名的从者到战场上。给予该从者守护 效果。
**结论**
通过

---

### 126331010 《神秘皇后·梅迪》
**PyAST**
```
card 126331010 "神秘皇后·梅迪" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=4):
    on_play turn=Self max=1 on(self:hand<Follower> All):
        add_to_hand 1 #126334010
    on_play turn=Self max=1 on(self:hand<Spell> All):
        summon 1 #900311090
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
当自己使用从者卡时，增加1张奇幻战略卡片到手牌中，此效果每个自己的回合仅限发动1次。 / 当自己使用法术卡时，召唤1个奇幻士兵到战场上，此效果每个自己的回合仅限发动1次。
**结论**
通过

---

### 126333010 《奇术箱》
**PyAST**
```
card 126333010 "奇术箱" (Amulet, clan=巫师, cost=4, rarity=3):
    fuse: any:board All where (has clan 巫师 and (has kind Follower or has kind Amulet))
    on_fuse:
        modes Random(pick=1):
            option 1:
                add_to_hand 1 #900331010
            option 2:
                add_to_hand 1 #900311150
            option 3:
                add_to_hand 1 #900314040
    countdown(1)
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
    last_words:
        spawn 1 #900341030 to Board [owner=Opponent]
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
融合 ； 巫师从者卡或巫师护符卡 / 与这张卡片进行融合 时，由戏刀奇术、连锁呼唤、烟消雾散之中，随机增加1张「尚未因此能力加入至手牌中的卡片」到手牌中。 / ---------- / 倒数 1 / 入场曲 使1个敌方的从者消失。 / 谢幕曲 召唤1个泥尘巨像到敌方的战场上。
**结论**
通过

---

### 126334010 《奇幻战略》
**PyAST**
```
card 126334010 "奇幻战略" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==900311090) >= 8:
            repeat 2 times:
                summon 1 #900311090
            draw 2
        else:
            summon 1 #900311090
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
召唤1个奇幻士兵到战场上。抽取1张卡片。 / 如果本次对战中自己已离场的奇幻士兵为8个以上，则会由原本的1个转变为2个。由原本的1张转变为2张。
**结论**
通过

---

### 126341010 《神秘国王》
**PyAST**
```
card 126341010 "神秘国王" (Follower, clan=巫师, cost=13, atk=13, life=13, rarity=4):
    turn_end zone=Hand turn=Self on($self):
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where base_card_id==900311090) >= 8:
            reduce_cost $self by 8
    keywords: [untouchable]
    on_enter on(self:board<Follower> All where base_card_id==900311090):
        buff $trigger +1/+1
        grant_keyword storm to $trigger
        grant_keyword ward to $trigger
    fanfare:
        repeat 4 times:
            summon 1 #900311090
```
**真实效果**
已逐卡阅读 PyAST（巫师 13费）。
**原文描述**
自己的回合结束时，如果本次对战中自己已离场的奇幻士兵为8个以上，则会使自己手牌中的这张卡片消费-8。 / ---------- / 敌方的能力无法指定此卡片。 / 每当奇幻士兵进入自己的战场时，给予该从者+1/+1与疾驰 及守护 效果。 / 入场曲 召唤4个奇幻士兵到战场上。
**结论**
通过

---

### 126341020 《万能的奇迹·梅露缇娜》
**PyAST**
```
card 126341020 "万能的奇迹·梅露缇娜" (Follower, clan=巫师, cost=3, atk=1, life=1, rarity=4):
    fanfare:
        draw 2
        spellboost self:hand All by 1
        if ctr:spellboost >= 10:
            deal 3 damage to opponent:board<Follower> Random(1)
            counter pp by 2
            recover_ep 1
        else:
            if ctr:spellboost >= 5:
                deal 3 damage to opponent:board<Follower> Random(1)
                counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
入场曲 抽取2张卡片。发动1次魔力增幅。 / 入场曲 如果这张卡片的魔力增幅 次数为5次以上，则会随机给予1个敌方的从者3点伤害。回复自己的PP 2点。如果为10次以上，则会额外再回复自己的EP 1点。
**结论**
通过

---

### 126341030 《天体术师》
**PyAST**
```
card 126341030 "天体术师" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        summon 1 #900311120
        add_to_hand 1 #900311130
        if ctr:earth_sigil >= 7:
            grant_ability to self:leader [dur=UntilEndOfOpponentTurn]:
                on_attack on(opponent:board<Follower> All):
                    if is CurrentAttackHitLeader($trigger):
                        debuff $trigger -2/-0
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
入场曲 召唤1个大地之魔片到战场上。增加1张观星望远镜卡片到手牌中。如果本次对战中自己已消耗的蓄积 为7以上，则到敌方的回合结束为止，给予自己的主战者「当敌方的从者对自己的主战者进行攻击时，给予该从者-2/-0效果」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 126411010 《蜥蜴骑兵》
**PyAST**
```
card 126411010 "蜥蜴骑兵" (Follower, clan=龙, cost=4, atk=2, life=4, rarity=1):
    keywords: [storm]
    strike:
        deal 1 damage to opponent:board<Follower> All
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 2 #126411010
        else:
            if ctr:pp_at_play >= 6:
                summon 1 #126411010
```
**真实效果**
已逐卡阅读 PyAST（龙 4费）。
**原文描述**
疾驰 / 攻击时 给予敌方的从者全体1点伤害。 / 入场曲 爆能强化 6； 召唤1个蜥蜴骑兵到战场上。 / 爆能强化 8； 由原本的1个转变为2个。
**结论**
通过

---

### 126411020 《诛龙剑士》
**PyAST**
```
card 126411020 "诛龙剑士" (Follower, clan=龙, cost=2, atk=3, life=1, rarity=2):
    on_buff turn=Self max=1 on($self):
        draw 1
    fanfare:
        if overflow:
            grant_keyword rush to $self
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
当这个从者的攻击力或生命值因能力而获得+效果时，抽取1张卡片。（每个自己的回合仅限发动1次） / 入场曲 如果觉醒 状态已发动，则会获得突进 效果。抽取1张卡片。
**结论**
通过

---

### 126411030 《碎石龙》
**PyAST**
```
card 126411030 "碎石龙" (Follower, clan=龙, cost=9, atk=6, life=5, rarity=1):
    accelerate #126411030 (cost=1):
        on_play:
            select self:hand Choose(1)
            discard $selected
            if overflow:
                draw 2
            else:
                draw 1
    fanfare:
        deal 6 damage to opponent:board<Follower> All
        deal 6 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 9费）。
**原文描述**
激奏 1； 舍弃1张自己的手牌。抽取1张卡片。如果觉醒 状态已发动，则会由原本的抽取1张转变为抽取2张。 / ---------- / 入场曲 给予敌方的主战者与敌方的从者全体6点伤害。
**结论**
通过

---

### 126414010 《龙人的怪力》
**PyAST**
```
card 126414010 "龙人的怪力" (Spell, clan=龙, cost=2, rarity=1):
    on_discard on($self):
        draw 1
        if overflow:
            deal 3 damage to opponent:board<Follower> Random(1)
    on_play:
        select self:hand Choose(1)
        discard $selected
        draw 1
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会抽取1张卡片。如果觉醒 状态已发动，则会随机给予1个敌方的从者3点伤害。 / ---------- / 舍弃1张自己的手牌。抽取1张卡片。随机给予1个敌方的从者3点伤害。
**结论**
通过

---

### 126421010 《战矛蜥蜴》
**PyAST**
```
card 126421010 "战矛蜥蜴" (Follower, clan=龙, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #900441290
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            buff $self +3/+3
            deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
突进 / 入场曲 增加1张龙武装甲卡片到手牌中。如果本次对战中自己已离场的武装从者数为4个以上，则会获得+3/+3效果。给予敌方的主战者3点伤害。
**结论**
通过

---

### 126421020 《人鱼歌唱家》
**PyAST**
```
card 126421020 "人鱼歌唱家" (Follower, clan=龙, cost=1, atk=0, life=2, rarity=1):
    on_discard on($self):
        summon 1 #126421020
    turn_end turn=Self:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
如果这张卡片因能力被从手牌中舍弃，则会召唤1个人鱼歌唱家到战场上。 / ---------- / 自己的回合结束时，回复自己的主战者2点生命值。
**结论**
通过

---

### 126424010 《龙之武装》
**PyAST**
```
card 126424010 "龙之武装" (Spell, clan=龙, cost=1, rarity=1):
    on_play:
        add_to_hand 1 #900441290
        if count(self:hand<Card> All where has trait 武装) > 0:
            tutor self:deck<Follower> Random(1) where has trait 武装
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
增加1张龙武装甲卡片到手牌中。 / 如果自己的手牌中有武装从者卡，则会随机将1张武装从者卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 126431010 《炽拳之龙·多拉格尼尔》
**PyAST**
```
card 126431010 "炽拳之龙·多拉格尼尔" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    fanfare:
        add_to_hand 1 #900441290
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            recover_ep 1
```
**真实效果**
已逐卡阅读 PyAST（龙 2费）。
**原文描述**
入场曲 增加1张龙武装甲卡片到手牌中。如果本次对战中自己已离场的武装从者数为4个以上，则会回复自己的EP 1点。
**结论**
通过

---

### 126431020 《战槌龙人》
**PyAST**
```
card 126431020 "战槌龙人" (Follower, clan=龙, cost=1, atk=1, life=2, rarity=3):
    fanfare:
        if count(self:cemetery<Follower> history=DestroyedThisMatch All where has trait 武装) >= 4:
            buff $self +1/+1
            grant_keyword storm to $self
    last_words:
        add_to_hand 1 #900441280
```
**真实效果**
已逐卡阅读 PyAST（龙 1费）。
**原文描述**
入场曲 如果本次对战中自己已离场的武装从者数为4个以上，则会获得+1/+1与疾驰 效果。 / 谢幕曲 增加1张龙槌碎击卡片到手牌中。
**结论**
通过

---

### 126431030 《金色威信·璐米欧儿》
**PyAST**
```
card 126431030 "金色威信·璐米欧儿" (Follower, clan=龙, cost=8, atk=5, life=5, rarity=4):
    on_discard on(self:leader):
        deal 2 damage to opponent:board<Follower> All
        deal 2 damage to opponent:leader
    fanfare:
        counter pp by 3
        if ctr:discard_this_turn >= 4:
            select self:hand Choose(2)
            discard $selected
            draw 3
```
**真实效果**
已逐卡阅读 PyAST（龙 8费）。
**原文描述**
自己的回合中，每当自己舍弃手牌时，给予敌方的主战者与敌方的从者全体X点伤害。X为「舍弃的张数的2倍」。 / 入场曲 回复自己的PP 3点。这场对战中，如果自己的「舍弃自己的手牌」能力发动的次数为4次以上，则会舍弃2张自己的手牌。抽取3张卡片。
**结论**
通过

---

### 126441010 《灭剑焰龙》
**PyAST**
```
card 126441010 "灭剑焰龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        if count(self:hand<Card> All where base_card_id==900441290) > 0:
            select self:hand<Card> Choose(1) where base_card_id==900441290
            discard $selected
            grant_keyword free_evolve to $self
```
**真实效果**
已逐卡阅读 PyAST（龙 5费）。
**原文描述**
·灭剑焰龙·进攻模式 / ·灭剑焰龙·防御模式 / ·灭剑焰龙·爆破模式 / 这个从者进化时，如果本次对战中自己已离场的武装从者数为4个以上，则会进化为命运抉择 所指定的从者。（因能力而进化除外） / ---------- / 入场曲 如果自己的手牌中有龙武装甲，则会随机舍弃1张该卡片，并获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 126441020 《船长·达拉伍德》
**PyAST**
```
card 126441020 "船长·达拉伍德" (Follower, clan=龙, cost=5, atk=3, life=3, rarity=4):
    fanfare [enhance(7)]:
        gain_max_pp 1
        if ctr:pp_at_play >= 7:
            summon 1 #900441240
```
**真实效果**
已逐卡阅读 PyAST（龙 5费）。
**原文描述**
入场曲 使自己的PP最大值+1。 / 爆能强化 7； 召唤1只风暴巨龙到战场上。
**结论**
通过

---

### 126441030 《银色清纯·雅尔贞特》
**PyAST**
```
card 126441030 "银色清纯·雅尔贞特" (Follower, clan=龙, cost=3, atk=3, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        select self:hand Choose(2)
        discard $selected
        gain_max_pp 1
        if ctr:discard_this_turn >= 2:
            draw 3
```
**真实效果**
已逐卡阅读 PyAST（龙 3费）。
**原文描述**
守护 / 入场曲 舍弃2张自己的手牌。使自己的PP最大值+1。这场对战中，如果自己的「舍弃自己的手牌」能力发动的次数为2次以上（不包含本卡片），则会抽取3张卡片。
**结论**
通过

---

### 126511010 《冥火的披萨烤制人》
**PyAST**
```
card 126511010 "冥火的披萨烤制人" (Follower, clan=死灵术士, cost=3, atk=3, life=2, rarity=1):
    on_enter on($self):
        restore 2 life to self:leader
    last_words:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
进入战场时，回复自己的主战者2点生命值。 / 谢幕曲 回复自己的主战者2点生命值。
**结论**
通过

---

### 126511020 《骸骨粉碎者》
**PyAST**
```
card 126511020 "骸骨粉碎者" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            buff $self +4/+0
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
守护 / 入场曲 爆能强化 7； 获得+4/+0效果，并使这个从者进化。
**结论**
通过

---

### 126511030 《吊魂的幽灵船》
**PyAST**
```
card 126511030 "吊魂的幽灵船" (Follower, clan=死灵术士, cost=4, atk=3, life=1, rarity=1):
    keywords: [rush]
    last_words:
        repeat 3 times:
            summon 1 #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
突进 / 谢幕曲 召唤3个怨灵到战场上。
**结论**
通过

---

### 126514010 《死灵嘉年华》
**PyAST**
```
card 126514010 "死灵嘉年华" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900511030
            reanimate(5)
        else:
            summon 1 #900511030
            summon 1 #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
召唤1个僵尸与1个怨灵到战场上。 / 爆能强化 6； 由原本的召唤僵尸到战场上转变为发动亡者召还 5
**结论**
通过

---

### 126521010 《调皮的僵尸》
**PyAST**
```
card 126521010 "调皮的僵尸" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    keywords: [bane]
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            repeat 3 times:
                summon 1 #900511020
            grant_keyword bane to self:board<Follower> All where base_card_id==900511020
            grant_keyword drain to self:board<Follower> All where base_card_id==900511020
        else:
            select self:board<Follower> Choose(1) where base_card_id==900511020
            grant_keyword bane to $selected
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
必杀 / 入场曲 给予1个自己的怨灵 必杀 效果。 / 爆能强化 7； 召唤3个怨灵到战场上。给予上述从者必杀 与吸血 效果。
**结论**
通过

---

### 126521020 《福金与雾尼》
**PyAST**
```
card 126521020 "福金与雾尼" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=2):
    fanfare:
        summon 1 #126521020
        if count(self:cemetery<Card> history=DestroyedThisMatch All where has state HasLastWords) >= 5:
            buff self:board<Follower> All where base_card_id==126521020 +1/+0
            grant_keyword rush to self:board<Follower> All where base_card_id==126521020
    last_words:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
入场曲 召唤1个福金与雾尼到战场上。如果「这场对战中，被破坏时拥有谢幕曲 效果的自己的卡片」为5张以上，则会给予全部自己的福金与雾尼+1/+0与突进 效果。 / 谢幕曲 抽取1张卡片。
**结论**
通过

---

### 126521030 《腐尸海德拉》
**PyAST**
```
card 126521030 "腐尸海德拉" (Follower, clan=死灵术士, cost=7, atk=6, life=6, rarity=2):
    on_enter on($self):
        grant_keyword max_attacks_per_turn(2) to $self
    keywords: [rush]
    last_words:
        pay shadow(6):
            summon 1 #126521030
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 7费）。
**原文描述**
因能力进入战场时，获得「1回合中可进行2次攻击」效果。 / 突进 / 谢幕曲 死灵术 6； 召唤1只腐尸海德拉到战场上。
**结论**
通过

---

### 126531010 《小鬼怪·帕克鲁斯》
**PyAST**
```
card 126531010 "小鬼怪·帕克鲁斯" (Follower, clan=死灵术士, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        summon 1 #900511020
        if count(self:board<Follower> All where base_card_id==900511380) > 0:
            draw 1
    last_words:
        add_to_hand 1 #900511390
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 2费）。
**原文描述**
入场曲 召唤1个怨灵到战场上。如果自己的战场上有巨型狂灵，则会抽取1张卡片。 / 谢幕曲 增加1张消费为1，并且没有谢幕曲 效果的小鬼怪·帕克鲁斯卡片到手牌中。
**结论**
通过

---

### 126531020 《巧计的杜拉汉》
**PyAST**
```
card 126531020 "巧计的杜拉汉" (Follower, clan=死灵术士, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        pay shadow(1):
            draw 1
            add_to_hand 1 #900511020
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 3费）。
**原文描述**
入场曲 死灵术 1； 抽取1张卡片。增加1张怨灵卡片到手牌中。
**结论**
通过

---

### 126531030 《奔放的盗墓者》
**PyAST**
```
card 126531030 "奔放的盗墓者" (Follower, clan=死灵术士, cost=1, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:burial_rite_this_turn >= 2:
            add_to_hand 1 #900511370
            set_cost self:hand<Card> All where base_card_id==900511370 to 1
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 1费）。
**原文描述**
入场曲 如果「自己在本回合中已发动的葬送 次数」为2次以上，则会增加1张被藏匿的财宝卡片到手牌中。使其消费转变为1。
**结论**
通过

---

### 126541010 《假面亡魂》
**PyAST**
```
card 126541010 "假面亡魂" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    on_enter on($self):
        summon 1 #900511020
    on_enter on(self:board<Follower> All where base_card_id==900511020):
        buff $trigger +1/+0
    on_banish on(self:board<Follower> All where base_card_id==900511020):
        summon 1 #900511380
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                summon 1 #900511400
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 5费）。
**原文描述**
进入战场时，召唤1个怨灵到战场上。 / 当怨灵进入自己的战场时，给予该从者+1/+0效果。 / 当自己的怨灵消失时，召唤1个巨型狂灵到战场上。 / 谢幕曲 给予自己的主战者「下个自己的回合开始时，召唤1个消费为6，并且没有谢幕曲 效果的假面亡魂到战场上。而后失去此能力」效果。主战者无法重复叠加此效果。
**结论**
通过

---

### 126541020 《高贵的灵使·忒露雪菈》
**PyAST**
```
card 126541020 "高贵的灵使·忒露雪菈" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    on_reanimate turn=Self on(self:leader):
        buff $trigger +1/+1
        if ctr:reanimate_this_turn <= 2:
            grant_keyword ward to $trigger
        else:
            grant_keyword storm to $trigger
    fanfare:
        reanimate(1)
        reanimate(2)
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 5费）。
**原文描述**
当有从者因亡者召还 进入自己的战场时，如果该从者为自己本回合中的第1个或第2个，则会使其获得+1/+1与守护 效果。如果为第3个以上，则会使其获得+1/+1与疾驰 效果。 / 入场曲 亡者召还 1、亡者召还 2
**结论**
通过

---

### 126541030 《死镰猎犬》
**PyAST**
```
card 126541030 "死镰猎犬" (Follower, clan=死灵术士, cost=4, atk=4, life=4, rarity=2):
    fanfare:
        deal 2 damage to self:board<Follower> other All
        deal 2 damage to opponent:board<Follower> All
        if ctr:shadow >= 8:
            pay shadow(8):
                deal 2 damage to opponent:leader
                evolve $self
```
**真实效果**
已逐卡阅读 PyAST（死灵术士 4费）。
**原文描述**
入场曲 给予其他从者全体2点伤害。死灵术 8； 给予敌方的主战者2点伤害。使这个从者进化。
**结论**
通过

---

### 126611010 《盛饰的恶魔》
**PyAST**
```
card 126611010 "盛饰的恶魔" (Follower, clan=吸血鬼, cost=7, atk=4, life=4, rarity=1):
    accelerate #126611010 (cost=1):
        on_play:
            deal 1 damage to self:leader
            summon 1 #900611010
    fanfare:
        repeat 3 times:
            summon 1 #900611010
        evolve self:board<Follower> All where (base_card_id==900611010 and not is Evolved)
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 7费）。
**原文描述**
激奏 1； 给予自己的主战者1点伤害。召唤1只丛林蝙蝠到战场上。 / ---------- / 入场曲 召唤3只丛林蝙蝠到战场上。使自己未进化的丛林蝙蝠全部进化。
**结论**
通过

---

### 126611020 《凶残的鸟妖》
**PyAST**
```
card 126611020 "凶残的鸟妖" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        if is Vengeance(self:leader):
            buff $self +2/+0
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
突进 / 入场曲 如果复仇 状态已发动，则会获得+2/+0效果。抽取2张卡片。
**结论**
通过

---

### 126611030 《魔剑鬼人》
**PyAST**
```
card 126611030 "魔剑鬼人" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=1):
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
(无效果)
**结论**
通过

---

### 126614010 《邪恶的指挥》
**PyAST**
```
card 126614010 "邪恶的指挥" (Spell, clan=吸血鬼, cost=1, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        grant_keyword rush to $selected
        if ctr:wrath >= 7:
            draw 1
        else:
            deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 1费）。
**原文描述**
给予1个自己的从者+1/+1与突进 效果。 / 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会抽取1张卡片。
**结论**
通过

---

### 126621010 《长号恶魔》
**PyAST**
```
card 126621010 "长号恶魔" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:wrath >= 7:
            grant_keyword free_evolve to $self
        else:
            deal 1 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。如果狂乱 状态已发动，则会获得「不消费EP即可进化」效果。（1回合中依旧只能进化1张卡片）
**结论**
通过

---

### 126621020 《恶意的剑士》
**PyAST**
```
card 126621020 "恶意的剑士" (Follower, clan=吸血鬼, cost=4, atk=2, life=2, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1) where (has clan 吸血鬼 and prop:Cost == 2)
        counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
入场曲 随机将1张消费为2的吸血鬼从者卡，由自己的牌堆抽取到手牌中。回复自己的PP 2点。
**结论**
通过

---

### 126621030 《狂怒之狼》
**PyAST**
```
card 126621030 "狂怒之狼" (Follower, clan=吸血鬼, cost=6, atk=4, life=2, rarity=2):
    crystallize #126621030 (cost=3):
        countdown(3)
        turn_start turn=Self:
            if ctr:ep@self > ctr:ep@opp:
                advance_countdown $self by 1
        last_words:
            summon 1 #126621030
    keywords: [rush]
    last_words:
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
结晶 3； 倒数 3 / 自己的回合开始时，如果自己剩余的EP多于敌方的EP，则会使这个护符减少1回合倒数。（若该回合尚未进化解禁，则剩余EP为0） / 谢幕曲 召唤1只狂怒之狼到战场上。 / ---------- / 突进 / 谢幕曲 给予敌方的主战者与敌方的从者全体3点伤害。
**结论**
通过

---

### 126631010 《朋克恶魔·戴莫尼亚》
**PyAST**
```
card 126631010 "朋克恶魔·戴莫尼亚" (Follower, clan=吸血鬼, cost=3, atk=1, life=5, rarity=3):
    keywords: [bane, drain]
    turn_end turn=Self:
        deal 1 damage to self:leader
        deal 1 damage to self:leader
    fanfare:
        if ctr:wrath >= 7:
            evolve $self
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 3费）。
**原文描述**
必杀 / 吸血 / 自己的回合结束时，给予自己的主战者1点伤害。此行动将进行2次。 / 入场曲 如果狂乱 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 126631020 《恶魔指挥家》
**PyAST**
```
card 126631020 "恶魔指挥家" (Follower, clan=吸血鬼, cost=2, atk=1, life=1, rarity=3):
    fanfare:
        if ctr:wrath >= 7:
            add_to_hand 1 #126614010
            set_cost self:hand<Card> All where base_card_id==126614010 to 0
        else:
            deal 1 damage to self:leader
            draw 1
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                deal 1 damage to self:leader
                draw 1
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
入场曲 如果狂乱 状态未发动，则会给予自己的主战者1点伤害。抽取1张卡片。如果狂乱 状态已发动，则会增加1张邪恶的指挥卡片到手牌中。使其消费转变为0。 / 谢幕曲 下个自己的回合开始时，给予自己的主战者1点伤害。抽取1张卡片。
**结论**
通过

---

### 126631030 《狼人女王·卢娜》
**PyAST**
```
card 126631030 "狼人女王·卢娜" (Follower, clan=吸血鬼, cost=4, atk=3, life=3, rarity=3):
    fanfare [enhance(7)]:
        summon 1 #900641330
        if ctr:pp_at_play >= 7:
            summon 1 #900641340
            if ctr:wrath >= 7:
                evolve self:board<Follower> All where not is Evolved
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 4费）。
**原文描述**
入场曲 召唤1个娇幼狼人·莉贝尔缇到战场上。 / 爆能强化 7； 召唤1只残暴魔狼到战场上。如果狂乱 状态已发动，则会使自己未进化的从者全部进化。（进化时的能力将无法发动）
**结论**
通过

---

### 126641010 《噪声恶魔》
**PyAST**
```
card 126641010 "噪声恶魔" (Follower, clan=吸血鬼, cost=5, atk=5, life=5, rarity=4):
    fanfare:
        deal 5 damage to opponent:board<Follower> All
        if ctr:wrath >= 7:
            evolve $self
        else:
            deal 3 damage to self:leader
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 5费）。
**原文描述**
入场曲 给予敌方的从者全体5点伤害。如果狂乱 状态未发动，则会给予自己的主战者3点伤害。如果狂乱 状态已发动，则会使这个从者进化。
**结论**
通过

---

### 126641020 《残酷的媚猫·帷》
**PyAST**
```
card 126641020 "残酷的媚猫·帷" (Follower, clan=吸血鬼, cost=2, atk=1, life=3, rarity=4):
    turn_end turn=Self:
        if ctr:evolve_count >= 5:
            deal 3 damage to opponent:leader
            restore 3 life to self:leader
    fanfare:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
                lose_this_ability
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 2费）。
**原文描述**
自己的回合结束时，如果「这场对战中，自己的从者进化的次数」为5次以上，则会给予敌方的主战者3点伤害。回复自己的主战者3点生命值。 / 入场曲 下个自己的回合开始时，抽取1张卡片。
**结论**
通过

---

### 126641030 《剧毒的魔风·帕祖祖》
**PyAST**
```
card 126641030 "剧毒的魔风·帕祖祖" (Follower, clan=吸血鬼, cost=6, atk=6, life=6, rarity=4):
    fuse: any:board All where (has kind Follower and prop:BaseCost >= 6)
    fanfare:
        if ctr:fuse_count >= 2:
            deal 6 damage to opponent:board<Follower> All
        if ctr:fuse_count >= 6:
            deal 6 damage to opponent:leader
            draw 6
            counter pp by 6
```
**真实效果**
已逐卡阅读 PyAST（吸血鬼 6费）。
**原文描述**
融合 ； 原始消费为6以上的从者卡 / ---------- / 入场曲 如果「与这张卡片融合 的张数」为2张以上，则会给予敌方的从者全体6点伤害。如果为4张以上，则会额外再给予敌方的主战者6点伤害。如果为6张以上，则会额外再抽取6张卡片。回复自己的PP 6点。
**结论**
通过

---

### 126711010 《绿宝石圣女》
**PyAST**
```
card 126711010 "绿宝石圣女" (Follower, clan=主教, cost=6, atk=2, life=4, rarity=1):
    crystallize #126711010 (cost=1):
        countdown(3)
        last_words:
            draw 2
    keywords: [ward]
    on_enter on(self:board<Follower> All where has clan 主教):
        grant_keyword ward to $trigger
    fanfare:
        summon 1 #900711470
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
结晶 1； 倒数 3 / 谢幕曲 抽取2张卡片。 / ---------- / 守护 / 每当其他的主教从者进入自己的战场时，给予该从者守护 效果。 / 入场曲 召唤1只金刚神鹰到战场上。
**结论**
通过

---

### 126711020 《灵鼠族小丑》
**PyAST**
```
card 126711020 "灵鼠族小丑" (Follower, clan=主教, cost=5, atk=2, life=3, rarity=2):
    crystallize #126711020 (cost=1):
        countdown(3)
        last_words:
            summon 1 #126711020
    keywords: [storm, ward]
    fanfare:
        summon 1 #126711020
```
**真实效果**
已逐卡阅读 PyAST（主教 5费）。
**原文描述**
结晶 1； 倒数 3 / 谢幕曲 召唤1个灵鼠族小丑到战场上。 / ---------- / 疾驰 / 守护 / 入场曲 召唤1个灵鼠族小丑到战场上。
**结论**
通过

---

### 126711030 《圣铠猎豹》
**PyAST**
```
card 126711030 "圣铠猎豹" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900711440
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
入场曲 增加1张崇高的教义卡片到手牌中。
**结论**
通过

---

### 126713010 《祈愿的圣遗物》
**PyAST**
```
card 126713010 "祈愿的圣遗物" (Amulet, clan=主教, cost=3, rarity=1):
    countdown(4)
    on_enter on(self:board<Follower> All where has clan 主教):
        restore 1 life to self:leader
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #900711460
            summon 1 #900141120
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
倒数 4 / 每当主教从者进入自己的战场时，回复自己的主战者1点生命值。 / 入场曲 爆能强化 8； 召唤1个圣域执行者与1只守护仙狐到战场上。
**结论**
通过

---

### 126721010 《蓝宝石祭司》
**PyAST**
```
card 126721010 "蓝宝石祭司" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    on_attack on(self:board<Follower> other All):
        if ctr:crystallize_count >= 5:
            draw 1
    fanfare:
        if count(self:board<Amulet> All) > 0:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
当自己的其他从者进行攻击时，如果自己在这场对战中已发动结晶 的卡片为5张以上，则会抽取1张卡片。 / 入场曲 如果自己的战场上有护符，则会抽取1张卡片。
**结论**
通过

---

### 126721020 《灵鼠族大厨》
**PyAST**
```
card 126721020 "灵鼠族大厨" (Follower, clan=主教, cost=6, atk=2, life=2, rarity=2):
    on_play on(self:hand<Amulet> All):
        reduce_cost $self by 1
    keywords: [storm]
    fanfare:
        tutor self:deck<Amulet> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
每当自己使用护符卡时，使自己手牌中的这张卡片消费-1。 / ---------- / 疾驰 / 入场曲 随机将1张护符卡，由自己的牌堆抽取到手牌中。
**结论**
通过

---

### 126723010 《咏唱：金牛的加护》
**PyAST**
```
card 126723010 "咏唱：金牛的加护" (Amulet, clan=主教, cost=3, rarity=2):
    countdown(3)
    fanfare:
        if count(self:cemetery<Amulet> history=DestroyedThisMatch All) >= 5:
            advance_countdown $self by 2
    last_words:
        summon 1 #900711450
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
倒数 3 / 入场曲 如果本次对战中自己已被破坏的护符数为5以上，则会使这个护符减少2回合倒数。 / 谢幕曲 召唤1个巨天金牛到战场上。
**结论**
通过

---

### 126731010 《绚彩瑰石·玟奇》
**PyAST**
```
card 126731010 "绚彩瑰石·玟奇" (Follower, clan=主教, cost=1, atk=1, life=1, rarity=4):
    fanfare:
        grant_keyword ward to self:board<Follower> All where prop:Attack <= 2
        if ctr:crystallize_count >= 5:
            grant_keyword storm to self:board<Follower> All where prop:Attack <= 2
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
入场曲 给予全部自己「攻击力为2以下的从者」守护 效果。如果自己在这场对战中已发动结晶 的卡片为5张以上，则会额外再给予疾驰 效果。
**结论**
通过

---

### 126732010 《宝石圣堂》
**PyAST**
```
card 126732010 "宝石圣堂" (Amulet, clan=主教, cost=1, rarity=2):
    keywords: [cannot_destroy]
    on_attack on(self:board<Follower> All where (has storm and has ward)):
        if ctr:crystallize_count >= 5:
            buff $trigger +1/+3
        else:
            buff $trigger +1/+1
    fanfare:
        draw 1
        if count(self:board<Amulet> other All where base_card_id==126732010) > 0:
            banish $self
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
无法被能力破坏。 / 当自己「有疾驰 与守护 效果的从者」进行攻击时，给予该从者+1/+1效果。如果自己在这场对战中已发动结晶 的卡片为5张以上，则会由原本的+1/+1转变为+1/+3。 / 入场曲 抽取1张卡片。如果自己的战场上有其他的宝石圣堂，则会使这个护符消失。
**结论**
通过

---

### 126734010 《均衡的天恩》
**PyAST**
```
card 126734010 "均衡的天恩" (Spell, clan=主教, cost=2, rarity=3):
    on_play:
        draw 1
        if count(self:board<Follower> All where has clan 主教) >= 2:
            select self:board<Follower> Choose(2) where has clan 主教
            grant_keyword combat_damage_by_life to $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
抽取1张卡片。 / 到回合结束为止，给予2个自己的主教从者「由原本的攻击力转变为给予与生命值等量的伤害」效果。 / （有2个可指定的从者时才可使用）
**结论**
通过

---

### 126741010 《璀钻之主》
**PyAST**
```
card 126741010 "璀钻之主" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=4):
    keywords: [cannot_destroy]
    strike:
        if has storm($self) and has ward($self):
            destroy opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
无法被能力破坏。（攻击或能力所给予的伤害可以破坏这个从者） / 当这个从者拥有疾驰 效果时，随机给予1个自己「没有疾驰 效果的从者」疾驰 效果。（每个自己的回合仅限发动1次） / 当这个从者拥有守护 效果时，随机给予1个自己「没有守护 效果的从者」守护 效果。（每个自己的回合仅限发动1次） / 攻击时 如果这个从者为「有疾驰 与守护 效果的从者」，则会破坏全部的敌方从者。
**结论**
通过

---

### 126741020 《雷导神鸟》
**PyAST**
```
card 126741020 "雷导神鸟" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=4):
    crystallize #126741020 (cost=1):
        countdown(2)
        last_words:
            deal 2 damage to opponent:board<Follower> Random(1)
            add_to_hand 1 #126741020
    keywords: [storm]
    fanfare:
        if ctr:crystallize_count >= 5:
            counter pp by 2
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
结晶 1； 倒数 2 / 谢幕曲 随机给予1个敌方的从者2点伤害。增加1张雷导神鸟卡片到手牌中。 / ---------- / 疾驰 / 入场曲 如果自己在这场对战中已发动结晶 的卡片为5张以上，则会回复自己的PP 2点。
**结论**
通过

---

### 126741030 《月晖圣骑士·阿斯托尔福》
**PyAST**
```
card 126741030 "月晖圣骑士·阿斯托尔福" (Follower, clan=主教, cost=8, atk=5, life=8, rarity=4):
    crystallize #126741030 (cost=2):
        countdown(1)
        fanfare:
            deal 3 damage to opponent:board<Follower> Choose(1)
        last_words:
            draw 1
    keywords: [rush, bane]
    fanfare:
        summon 2 #900711160
        grant_keyword storm to self:board<Follower> All where base_card_id==900711160
        evolve self:board<Follower> All where base_card_id==900711160
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
结晶 2； 倒数 1 / 入场曲 给予1个敌方的从者3点伤害。 / 谢幕曲 抽取1张卡片。 / ---------- / 突进 / 必杀 / 入场曲 召唤2个圣骑兵到战场上。给予上述从者疾驰 效果，并使其进化。
**结论**
通过

---

### 126811010 《机动翼女仆》
**PyAST**
```
card 126811010 "机动翼女仆" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #900811030
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
入场曲 增加1张神秘的创造物卡片到手牌中。
**结论**
通过

---

### 126811020 《傀儡情人》
**PyAST**
```
card 126811020 "傀儡情人" (Follower, clan=复仇者, cost=7, atk=4, life=4, rarity=1):
    on_enter on(self:board<Follower> All where base_card_id==900811010):
        deal prop:Attack($trigger) damage to opponent:leader
    fanfare:
        summon 1 #900811280
        summon 1 #900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 7费）。
**原文描述**
每当悬丝傀儡进入自己的战场时，给予敌方的主战者与「该从者的攻击力」等量的伤害。 / 入场曲 召唤1个改良型·悬丝傀儡与1个悬丝傀儡到战场上。
**结论**
通过

---

### 126811030 《伤锈巨兵》
**PyAST**
```
card 126811030 "伤锈巨兵" (Follower, clan=复仇者, cost=5, atk=6, life=6, rarity=1):
    on_enter on($self):
        evolve $self
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
因能力进入战场时，使这个从者进化。 / 守护
**结论**
通过

---

### 126814010 《傀儡的团结》
**PyAST**
```
card 126814010 "傀儡的团结" (Spell, clan=复仇者, cost=2, rarity=1):
    on_play:
        add_to_hand 2 #900811010
        if ctr:rally >= 10:
            grant_ability to self:hand<Card> All where base_card_id==900811010:
                last_words:
                    add_to_hand 1 #900811010
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
增加2张悬丝傀儡卡片到手牌中。 / 协作 10； 给予上述卡片「谢幕曲 增加1张悬丝傀儡卡片到手牌中」效果。
**结论**
通过

---

### 126821010 《清扫人偶》
**PyAST**
```
card 126821010 "清扫人偶" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    on_evolve on(self:board<Follower> All):
        add_to_hand 1 #900811010
    on_enter turn=Self max=1 on(self:board<Follower> All where base_card_id==900811010):
        grant_keyword bane to $trigger
```
**真实效果**
已逐卡阅读 PyAST（复仇者 1费）。
**原文描述**
自己的回合中，当自己的从者进化时，增加1张悬丝傀儡卡片到手牌中。 / 当悬丝傀儡进入自己的战场时，给予该从者必杀 效果。（每个自己的回合仅限发动1次）
**结论**
通过

---

### 126821020 《异界的生命》
**PyAST**
```
card 126821020 "异界的生命" (Follower, clan=复仇者, cost=5, atk=3, life=4, rarity=2):
    keywords: [rush]
    strike:
        if not is CurrentAttackHitLeader($trigger):
            banish $opposing
```
**真实效果**
已逐卡阅读 PyAST（复仇者 5费）。
**原文描述**
突进 / 攻击时 如果对从者进行攻击，则会在计算伤害之前使该从者消失。
**结论**
通过

---

### 126824010 《发掘遗物》
**PyAST**
```
card 126824010 "发掘遗物" (Spell, clan=复仇者, cost=4, rarity=2):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #900841430
            summon 1 #900841440
        else:
            modes Choose(pick=1):
                option 1:
                    summon 1 #900841430
                option 2:
                    summon 1 #900841440
```
**真实效果**
已逐卡阅读 PyAST（复仇者 4费）。
**原文描述**
·迅袭的创造物 / ·守御的创造物 / 使1个命运抉择 所指定的从者进入战场。 / 爆能强化 6； 由原本的命运抉择 转变为各召唤1个到战场上。
**结论**
通过

---

### 126831010 《器械支配者·吉尔克》
**PyAST**
```
card 126831010 "器械支配者·吉尔克" (Follower, clan=复仇者, cost=6, atk=3, life=3, rarity=3):
    accelerate #126831010 (cost=1):
        on_play:
            select self:board<Card> Choose(1) where has trait 创造物
            destroy $selected
            restore 2 life to self:leader
            draw 1
    fanfare:
        discover 3 from self:cemetery<Follower> history=DestroyedThisMatch distinct Random(3) offer=3 to Board where has trait 创造物
```
**真实效果**
已逐卡阅读 PyAST（复仇者 6费）。
**原文描述**
激奏 1； 破坏1张自己战场上的创造物卡。回复自己的主战者2点生命值。抽取1张卡片。 / ---------- / 入场曲 召唤3种消费各不相同并与「本次对战中自己已被破坏的创造物从者」同名的从者各1个到战场上。
**结论**
通过

---

### 126831020 《动物布偶师》
**PyAST**
```
card 126831020 "动物布偶师" (Follower, clan=复仇者, cost=3, atk=2, life=2, rarity=3):
    fanfare:
        summon 1 #900841420
        debuff $created -5/-5
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
入场曲 召唤1只灭裂械爪熊到战场上。给予该从者-5/-5效果。
**结论**
通过

---

### 126832010 《弧晶体》
**PyAST**
```
card 126832010 "弧晶体" (Amulet, clan=复仇者, cost=2, rarity=3):
    turn_end turn=Self:
        if ctr:ep@self > ctr:ep@opp:
            select self:board<Follower> Random(1)
            buff $selected +1/+1
            buff self:leader +0/+1
            restore 1 life to self:leader
            tutor self:deck<Follower> Random(1) where has clan 复仇者
        else:
            modes Random(pick=1):
                option 1:
                    select self:board<Follower> Random(1)
                    buff $selected +1/+1
                option 2:
                    buff self:leader +0/+1
                    restore 1 life to self:leader
                option 3:
                    tutor self:deck<Follower> Random(1) where has clan 复仇者
```
**真实效果**
已逐卡阅读 PyAST（复仇者 2费）。
**原文描述**
自己的回合结束时，由「随机给予1个自己的从者+1/+1效果」、「使自己主战者生命值的最大值+1。回复自己的主战者1点生命值」、「随机将1张复仇者从者卡，由自己的牌堆抽取到手牌中」之中，随机发动1种能力。如果自己剩余的EP多于敌方的EP，则会由原本的随机发动1种转变为每种能力各发动1次。（若该回合尚未进化解禁，则剩余EP为0）
**结论**
通过

---

### 126841010 《人造的代言者·薇米蒂亚》
**PyAST**
```
card 126841010 "人造的代言者·薇米蒂亚" (Follower, clan=复仇者, cost=3, atk=0, life=1, rarity=4):
    turn_end turn=Self:
        if distinct(self:cemetery<Card> history=DestroyedThisMatch All where has trait 创造物) >= 6:
            buff self:board<Follower> All where has trait 创造物 +1/+1
            grant_keyword ward to self:board<Follower> All where has trait 创造物
    fanfare:
        burial_rite 1 -> $b
        if count($b) > 0:
            summon 1 #900841410
```
**真实效果**
已逐卡阅读 PyAST（复仇者 3费）。
**原文描述**
自己的回合结束时，如果「本次对战中自己已被破坏的创造物卡名称」为6种以上，则会给予自己的创造物从者全体+1/+1与守护 效果。 / 入场曲 如果葬送 已发动，则会召唤1个锋锐的创造物到战场上。
**结论**
通过

---

### 126841020 《绝高无上·纯洁》
**PyAST**
```
card 126841020 "绝高无上·纯洁" (Follower, clan=复仇者, cost=14, atk=5, life=5, rarity=4):
    on_destroy on(self:board<Follower> All):
        reduce_cost $self by 1
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**
已逐卡阅读 PyAST（复仇者 14费）。
**原文描述**
每当自己的从者被破坏时，使自己手牌中的这张卡片消费-1。 / ---------- / 守护 / 入场曲 使1个敌方的从者消失。
**结论**
通过

---

### 126841030 《超越万识之物》
**PyAST**
```
card 126841030 "超越万识之物" (Follower, clan=复仇者, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        summon 2 #126821020
        if count(self:cemetery<Card> history=DestroyedThisMatch All where prop:BaseCost >= 5) >= 10:
            evolve self:board<Follower> All where base_card_id==126821020
            buff $self +5/+5
            grant_keyword storm to $self
        else:
            if count(self:cemetery<Card> history=DestroyedThisMatch All where prop:BaseCost >= 5) >= 5:
                evolve self:board<Follower> All where base_card_id==126821020
```
**真实效果**
已逐卡阅读 PyAST（复仇者 6费）。
**原文描述**
入场曲 召唤2个异界的生命到战场上。如果「本次对战中自己已被破坏且消费为5以上的从者」为5个以上，则会使其全数进化。如果为10个以上，则会使这个从者获得+5/+5与疾驰 效果。
**结论**
通过

---

### 900111010 《妖精》
**PyAST**
```
card 900111010 "妖精" (Follower, clan=精灵 cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141120 《守护仙狐》
**PyAST**
```
card 900141120 "守护仙狐" (Follower, clan=精灵 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141190 《藏宝图》
**PyAST**
```
card 900141190 "藏宝图" (Amulet, clan=精灵 cost=1, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        draw 1
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900141200 《森林之狼》
**PyAST**
```
card 900141200 "森林之狼" (Follower, clan=精灵 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（精灵）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211120 《恶浪海贼》
**PyAST**
```
card 900211120 "恶浪海贼" (Follower, clan=皇室护卫 cost=3, atk=3, life=2, rarity=1, token):
    traits: [海盗]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211290 《闪耀的金币》
**PyAST**
```
card 900211290 "闪耀的金币" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        draw 1
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211350 《加农炮水手》
**PyAST**
```
card 900211350 "加农炮水手" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900211360 《巡洋突击兵》
**PyAST**
```
card 900211360 "巡洋突击兵" (Follower, clan=皇室护卫 cost=4, atk=3, life=4, rarity=1, token):
    traits: [士兵]
    keywords: [rush]
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241130 《商人的鉴定》
**PyAST**
```
card 900241130 "商人的鉴定" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900241140 《绚丽的美技》
**PyAST**
```
card 900241140 "绚丽的美技" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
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

### 900241150 《双剑之技》
**PyAST**
```
card 900241150 "双剑之技" (Spell, clan=皇室护卫 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +2/+2
        grant_keyword storm to $selected
```
**真实效果**
衍生卡（皇室护卫）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311090 《奇幻士兵》
**PyAST**
```
card 900311090 "奇幻士兵" (Follower, clan=巫师 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（巫师）。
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

### 900311130 《观星望远镜》
**PyAST**
```
card 900311130 "观星望远镜" (Amulet, clan=巫师 cost=2, rarity=1, token):
    countdown(2)
    turn_end turn=Self:
        spellboost self:hand All by 1
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900311150 《连锁呼唤》
**PyAST**
```
card 900311150 "连锁呼唤" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        draw 2
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900314040 《烟消雾散》
**PyAST**
```
card 900314040 "烟消雾散" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900331010 《戏刀奇术》
**PyAST**
```
card 900331010 "戏刀奇术" (Spell, clan=巫师 cost=2, rarity=1, token):
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900341030 《泥尘巨像》
**PyAST**
```
card 900341030 "泥尘巨像" (Follower, clan=巫师 cost=5, atk=5, life=5, rarity=1, token):
    traits: [巨像]
```
**真实效果**
衍生卡（巫师）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441240 《风暴巨龙》
**PyAST**
```
card 900441240 "风暴巨龙" (Follower, clan=龙 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441280 《龙槌碎击》
**PyAST**
```
card 900441280 "龙槌碎击" (Spell, clan=龙 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900441290 《龙武装甲》
**PyAST**
```
card 900441290 "龙武装甲" (Spell, clan=龙 cost=1, rarity=1, token):
    traits: [武装]
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
```
**真实效果**
衍生卡（龙）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511020 《怨灵》
**PyAST**
```
card 900511020 "怨灵" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511030 《巫妖》
**PyAST**
```
card 900511030 "巫妖" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511370 《被藏匿的财宝》
**PyAST**
```
card 900511370 "被藏匿的财宝" (Spell, clan=死灵术士 cost=3, rarity=1, token):
    on_play:
        draw 2
        gain_shadows 2
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511380 《巨型狂灵》
**PyAST**
```
card 900511380 "巨型狂灵" (Follower, clan=死灵术士 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511390 《小鬼怪·帕克鲁斯(1费)》
**PyAST**
```
card 900511390 "小鬼怪·帕克鲁斯(1费)" (Follower, clan=死灵术士 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900511400 《假面亡魂(复制体)》
**PyAST**
```
card 900511400 "假面亡魂(复制体)" (Follower, clan=死灵术士 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
衍生卡（死灵术士）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900611010 《丛林蝙蝠》
**PyAST**
```
card 900611010 "丛林蝙蝠" (Follower, clan=吸血鬼 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641330 《娇幼狼人·莉贝尔缇》
**PyAST**
```
card 900641330 "娇幼狼人·莉贝尔缇" (Follower, clan=吸血鬼 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900641340 《残暴魔狼》
**PyAST**
```
card 900641340 "残暴魔狼" (Follower, clan=吸血鬼 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（吸血鬼）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711160 《圣骑兵》
**PyAST**
```
card 900711160 "圣骑兵" (Follower, clan=主教 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711440 《崇高的教义》
**PyAST**
```
card 900711440 "崇高的教义" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword ward to $selected
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711450 《巨天金牛》
**PyAST**
```
card 900711450 "巨天金牛" (Follower, clan=主教 cost=5, atk=5, life=5, rarity=1, token):
    keywords: [ward, storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711460 《圣域执行者》
**PyAST**
```
card 900711460 "圣域执行者" (Follower, clan=主教 cost=6, atk=5, life=5, rarity=1, token):
    keywords: [ward]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900711470 《金刚神鹰》
**PyAST**
```
card 900711470 "金刚神鹰" (Follower, clan=主教 cost=4, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
衍生卡（主教）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811010 《悬丝傀儡》
**PyAST**
```
card 900811010 "悬丝傀儡" (Follower, clan=复仇者 cost=1, atk=1, life=1, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811030 《神秘的创造物》
**PyAST**
```
card 900811030 "神秘的创造物" (Follower, clan=复仇者 cost=2, atk=1, life=1, rarity=1, token):
    traits: [创造物]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900811280 《改良型·悬丝傀儡》
**PyAST**
```
card 900811280 "改良型·悬丝傀儡" (Follower, clan=复仇者 cost=2, atk=2, life=2, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841410 《锋锐的创造物》
**PyAST**
```
card 900841410 "锋锐的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [bane]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841420 《灭裂械爪熊》
**PyAST**
```
card 900841420 "灭裂械爪熊" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841430 《迅袭的创造物》
**PyAST**
```
card 900841430 "迅袭的创造物" (Follower, clan=复仇者 cost=3, atk=4, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过

---

### 900841440 《守御的创造物》
**PyAST**
```
card 900841440 "守御的创造物" (Follower, clan=复仇者 cost=3, atk=2, life=4, rarity=1, token):
    traits: [创造物]
    keywords: [ward]
```
**真实效果**
衍生卡（复仇者）。
**原文描述**
(衍生卡，无主卡面原文)
**结论**
通过
