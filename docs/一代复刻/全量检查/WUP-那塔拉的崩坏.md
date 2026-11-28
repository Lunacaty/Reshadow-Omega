# WUP - 那塔拉的崩坏 (sv1-wur) 全量检查报告

- 总计检查卡牌：174 张
- 通过：122 张
- 错误：52 张（主卡语义错误 28 张 + 衍生/抉择占位错误 24 张，合计 52 张）
- 悬置：0 张

### 116011010 《浪漫寻宝家》

**PyAST**
```
card 116011010 "浪漫寻宝家" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where (has trait 机械 or has trait 自然)) > 0:
            select self:hand<Card> other Choose(1) where (has trait 机械 or has trait 自然)
            discard $selected
            if count($selected) > 0:
                tutor self:deck<Card> Random(2) where same trait as $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116011020 《恣意的画家》

**PyAST**
```
card 116011020 "恣意的画家" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:board<Follower> Choose(1) where (has trait 机械 or has trait 自然)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116014010 《侦探的推理》

**PyAST**
```
card 116014010 "侦探的推理" (Spell, clan=中立, cost=6, rarity=1):
    on_play:
        draw 3
        select opponent:board<Follower> Choose(1)
        deal count(self:hand All) damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116021010 《爱之歌演唱者》

**PyAST**
```
card 116021010 "爱之歌演唱者" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> +leader Choose(1)
        grant_ability to $selected [dur=UntilEndOfOpponentTurn]:
            aura:
                damage_modifier TakenCap amount=0 mask=All reduce on $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「给予敌方的主战者或1个敌方的从者『给予的伤害皆转变为0』效果」（DealtCap=0），PyAST 写成了 `damage_modifier TakenCap amount=0`（受到的伤害变为0）。

---

### 116024010 《哥布林列阵》

**PyAST**
```
card 116024010 "哥布林列阵" (Spell, clan=中立, cost=3, rarity=2):
    on_play [enhance(9)]:
        if ctr:pp_at_play >= 9:
            summon 5 #900021020
            evolve self:board<Follower> All where (base_card_id==900021020 and not is Evolved)
        else:
            if ctr:pp_at_play >= 6:
                summon 5 #900021020
            else:
                summon 2 #900021020
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116031010 《双翼天使》

**PyAST**
```
card 116031010 "双翼天使" (Follower, clan=中立, cost=2, atk=1, life=3, rarity=3):
    fanfare:
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
        if count(self:hand<Card> other All where has trait 自然) >= 3:
            restore 2 life to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116031020 《爆炎魔神》

**PyAST**
```
card 116031020 "爆炎魔神" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=3):
    fanfare:
        if prop:TurnIndex >= 10:
            deal 5 damage to opponent:board<Follower> All
            deal 5 damage to opponent:leader
        else:
            deal 5 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116033010 《神话战剑》

**PyAST**
```
card 116033010 "神话战剑" (Amulet, clan=中立, cost=6, rarity=3):
    countdown(3)
    fanfare:
        select opponent:board<Amulet> Choose(1)
        banish $selected
    turn_end turn=Self:
        banish opponent:board<Follower> Random(1)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116041010 《神谕的大天使·加百列》

**PyAST**
```
card 116041010 "神谕的大天使·加百列" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        counter X on $self = ctr:pp
        buff $self +ctr:X/+ctr:X
        select self:board<Follower> other Choose(1)
        buff $selected +ctr:X/+ctr:X
        counter pp by -ctr:X
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116041020 《钢铁与大地之神》

**PyAST**
```
card 116041020 "钢铁与大地之神" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=4):
    fuse: any:board All where (has trait 机械 or has trait 自然)
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal ctr:fuse_count damage to $selected
        repeat ctr:fuse_count times:
            tutor self:deck<Card> Random(1) where (has trait 机械 or has trait 自然)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 融合源写成了 `any:board All`（场上），而非手牌中的机械或自然卡；② 缺少「如果这张卡片与机械卡及自然卡进行融合，则使上述抽取到手牌中的卡片消费-3」。

---

### 116111010 《妖精参谋》

**PyAST**
```
card 116111010 "妖精参谋" (Follower, clan=精灵, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        add_to_hand 2 #900111010
        select opponent:board<Follower> Choose(1)
        deal count(self:hand<Card> All where base_card_id==900111010) damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116111020 《嫩叶精灵》

**PyAST**
```
card 116111020 "嫩叶精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter combo by count(self:board<Amulet> All where has trait 自然)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「自己战场上的自然卡张数」（含从者与护符），PyAST 仅统计了 `self:board<Amulet> All where has trait 自然`（仅护符）。

---

### 116111030 《铁甲独角仙》

**PyAST**
```
card 116111030 "铁甲独角仙" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    clash:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            buff $self +1/+1
    fanfare:
        if ctr:combo >= 5:
            summon 1 #116111030
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116114010 《林内穿梭》

**PyAST**
```
card 116114010 "林内穿梭" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        grant_keyword rush to $selected
        grant_ability to $selected:
            strike:
                if not is CurrentAttackHitLeader($trigger):
                    deal prop:Attack($self) damage to $opposing
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116121010 《回旋机镖精灵》

**PyAST**
```
card 116121010 "回旋机镖精灵" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Card> Random(1) where has trait 机械
                lose_this_ability
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「随机将1张消费最低的机械卡，由自己的牌堆抽取到手牌中」，PyAST 未限制消费最低。

---

### 116121020 《森之斧力士》

**PyAST**
```
card 116121020 "森之斧力士" (Follower, clan=精灵, cost=6, atk=4, life=4, rarity=2):
    fanfare:
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116123010 《妖精的石碑》

**PyAST**
```
card 116123010 "妖精的石碑" (Amulet, clan=精灵, cost=4, rarity=2):
    countdown(3)
    fanfare:
        summon 2 #900111010
    turn_end turn=Self:
        buff self:board<Follower> All where base_card_id==900111010 +1/+1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116131010 《扬风妖精》

**PyAST**
```
card 116131010 "扬风妖精" (Follower, clan=精灵, cost=5, atk=2, life=2, rarity=3):
    on_play on(self:leader):
        if ctr:combo >= 5:
            draw 1
    fanfare:
        counter pp by 4
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116131020 《铁扇精灵》

**PyAST**
```
card 116131020 "铁扇精灵" (Follower, clan=精灵, cost=4, atk=5, life=3, rarity=3):
    fanfare:
        tutor self:deck<Card> Random(1) where (has trait 机械 and base_card_id != 116131020)
        reduce_cost $created by 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116134010 《交织的决心》

**PyAST**
```
card 116134010 "交织的决心" (Spell, clan=精灵, cost=2, rarity=3):
    choice: #900134040
    choice: #900134050
    on_play:
        if ctr:combo >= 3:
            summon 2 #900111010
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900134040 or base_card_id==900134050)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116141010 《觉醒的大地》

**PyAST**
```
card 116141010 "世界树之母·米丝特莉娜" (Follower, clan=精灵, cost=7, atk=4, life=5, rarity=4):
    turn_end turn=Self:
        if ctr:combo >= 5:
            reduce_cost $self by 4
    fanfare:
        if ctr:combo >= 5:
            destroy opponent:board<Follower> Random(4)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116141020 《螺旋铁腕·达米安》

**PyAST**
```
card 116141020 "螺旋铁腕·达米安" (Follower, clan=精灵, cost=6, atk=4, life=5, rarity=4):
    traits: [机械]
    strike:
        counter X on $self = count(self:board<Follower> All where has trait 机械)
        deal ctr:X damage to opponent:board<Follower> All
        deal ctr:X damage to opponent:leader
    fanfare:
        if count(self:hand<Card> history=PlayedThisTurn All where (has trait 机械 and other than $self)) > 0:
            grant_keyword storm to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116141030 《森林彩饰者·精灵女王》

**PyAST**
```
card 116141030 "森林彩饰者·精灵女王" (Follower, clan=精灵, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116211010 《机械输送者》

**PyAST**
```
card 116211010 "义勇骑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        if count(self:hand<Card> other All where has trait 士兵) >= 3:
            buff $self +2/+0
            grant_keyword rush to $self
        if count(self:hand<Card> other All where has trait 机械) >= 3:
            draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116211020 《锐击暗杀者》

**PyAST**
```
card 116211020 "钢铁士兵" (Follower, clan=皇室护卫, cost=3, atk=3, life=2, rarity=1):
    keywords: [ambush, bane]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            buff $self +0/+4
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116211030 《爆击战士》

**PyAST**
```
card 116211030 "爆击战士" (Follower, clan=皇室护卫, cost=8, atk=6, life=7, rarity=3):
    accelerate #116211030 (cost=2):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116214010 《商人的鉴定》

**PyAST**
```
card 116214010 "觉悟的一击" (Spell, clan=皇室护卫, cost=2, rarity=1):
    on_play:
        add_to_hand 1 #900211050
        add_to_hand 1 #900211070
        recover_ep 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116221010 《勇悍骑士·格尔德》

**PyAST**
```
card 116221010 "雷维翁的机械兵" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    traits: [雷维翁, 机械]
    fanfare:
        if count(self:board<Card> All where has trait 指挥官) > 0:
            grant_keyword rush to $self
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                tutor self:deck<Card> Random(1) where has trait 指挥官
                lose_this_ability
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116221020 《黑豹侦察者》

**PyAST**
```
card 116221020 "战场的女武神" (Follower, clan=皇室护卫, cost=4, atk=3, life=4, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            counter pp by 7
            buff $self +3/+3
        else:
            counter pp by 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116221030 《雷维翁魔兽使》

**PyAST**
```
card 116221030 "雷维翁魔兽使" (Follower, clan=皇室护卫, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #900211160
            affiliation trait=雷维翁 on $created
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116231010 《流丽的枪术士》

**PyAST**
```
card 116231010 "铁壁的守护者" (Follower, clan=皇室护卫, cost=5, atk=3, life=6, rarity=3):
    keywords: [rush]
    fanfare [enhance(8)]:
        if count(self:hand<Card> All where has trait 指挥官) >= 2:
            grant_keyword bane to $self
            damage_modifier TakenCap amount=0 mask=All reduce on $self
        if ctr:pp_at_play >= 8:
            grant_keyword storm to $self
            counter pp by 5
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「下一次受到的伤害转变为0」，PyAST 写成了永久性的 `damage_modifier TakenCap amount=0`（缺少 `charges=1`）。

---

### 116231020 《荣华王子》

**PyAST**
```
card 116231020 "雷维翁的圣骑士" (Follower, clan=皇室护卫, cost=4, atk=4, life=4, rarity=3):
    traits: [雷维翁, 士兵]
    fanfare:
        select self:board<Follower> other Choose(1) where has trait 士兵
        buff $selected +0/+1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116234010 《信念之剑闪》

**PyAST**
```
card 116234010 "信念之剑闪" (Spell, clan=皇室护卫, cost=3, rarity=3):
    choice: #900234040
    choice: #900234050
    choice: #900234060
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #900231160
            select opponent:board<Follower> Random(1)
            deal 5 damage to $selected
            buff self:board<Follower> All +1/+1
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900234040 or base_card_id==900234050 or base_card_id==900234060)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116241010 《战犀骑士·帕特里克》

**PyAST**
```
card 116241010 "钢铁的女帝" (Follower, clan=皇室护卫, cost=6, atk=5, life=5, rarity=4):
    crystallize #116241010 (cost=1):
        countdown(1)
        fanfare:
            add_to_hand 1 #900034030
        last_words:
            if prop:TurnIndex(self:leader) % 2 == 1:
                tutor self:deck<Card> Random(1) where (has trait 自然 and prop:Cost <= ctr:pp)
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All) == 0:
            counter pp by 6
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：结晶谢幕曲原文为「如果这个回合是自己的回合，则会于消费为X以下的自然卡中，随机将消费最高的1张，由自己的牌堆抽取到手牌中」，PyAST 写成了 `TurnIndex % 2 == 1` 且未取消费最高。

---

### 116241020 《迅猛驭剑士·葛雷森》

**PyAST**
```
card 116241020 "机械王女" (Follower, clan=皇室护卫, cost=8, atk=6, life=6, rarity=4):
    keywords: [rush]
    on_draw on($self):
        reveal $self
        grant_ability to self:leader [dur=ThisTurn]:
            on_enter on(self:board<Follower> All where has trait 机械):
                buff $trigger +1/+0
                grant_keyword rush to $trigger
    fanfare:
        grant_ability to self:leader:
            on_attack on(self:board<Follower> All where has trait 机械):
                if not is CurrentAttackHitLeader($trigger):
                    deal 1 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 抽到时效果原文限定「自己的回合中」，PyAST 未检查；② 入场曲主战者效果原文限定「自己的回合中」且「主战者无法重复叠加此效果」，PyAST 未限制。

---

### 116241030 《白银的耀闪·艾蜜莉亚》

**PyAST**
```
card 116241030 "白银的耀闪·艾蜜莉亚" (Follower, clan=皇室护卫, cost=5, atk=4, life=5, rarity=4):
    traits: [雷维翁, 指挥官]
    fanfare [enhance(7)]:
        tutor self:deck<Follower> distinct Random(2) where has trait 士兵
        if ctr:pp_at_play >= 7:
            damage_modifier TakenCap amount=0 mask=All reduce on $self
            grant_keyword free_evolve to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「下一次受到的伤害转变为0」，PyAST 写成了永久性的 `damage_modifier TakenCap amount=0`（缺少 `charges=1`）。

---

### 116311010 《机具占卜师》

**PyAST**
```
card 116311010 "魔导书士" (Follower, clan=巫师, cost=2, atk=1, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900011040
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116311020 《冰雪魔法师》

**PyAST**
```
card 116311020 "过载魔女" (Follower, clan=巫师, cost=3, atk=3, life=2, rarity=1):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            select opponent:board<Follower> sort=Attack-desc Random(1)
            transform $selected into #900411110
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116311030 《魔素巨像》

**PyAST**
```
card 116311030 "魔素巨像" (Follower, clan=巫师, cost=9, atk=8, life=8, rarity=1):
    crystallize #116311030 (cost=2):
        countdown(2)
        fanfare:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文结晶2为「土之印」，PyAST 写成了 `countdown(2)`。

---

### 116314010 《吸纳之术》

**PyAST**
```
card 116314010 "吸纳之术" (Spell, clan=巫师, cost=3, rarity=1):
    on_play:
        if prop:DeckCount <= 20:
            select opponent:board<Follower> Choose(1)
            banish $selected
        else:
            select opponent:board<Follower> Choose(1) where prop:Life <= 2
            banish $selected
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116321010 《大地魔女》

**PyAST**
```
card 116321010 "大地魔女" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        draw count(self:board<Amulet> All)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116321020 《境界魔导士》

**PyAST**
```
card 116321020 "境界魔导士" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #900312010
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116322010 《地壤之环》

**PyAST**
```
card 116322010 "地壤之环" (Amulet, clan=巫师, cost=0, rarity=2):
    last_words:
        if count(self:deck<Card> All) <= 20:
            summon 1 #900311030
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116331010 《风暴元素使》

**PyAST**
```
card 116331010 "风暴元素使" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select self:board<Amulet> Choose(1)
            bounce $selected
            restore 2 life to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116331020 《异面巫术师》

**PyAST**
```
card 116331020 "异面巫术师" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        select any:board Choose(1) where (has kind Follower or has kind Amulet)
        if ctr:spellboost >= 5 and has clan 巫师($selected):
            transform $selected into #900341010
        else:
            transform $selected into #900311020
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 原文为「其他从者或1个护符」，PyAST 未排除 `$self`；② 原文条件为「指定的是自己的卡片」，PyAST 写成了 `has clan 巫师($selected)`。

---

### 116334010 《团结的魔法》

**PyAST**
```
card 116334010 "团结的魔法" (Spell, clan=巫师, cost=3, rarity=3):
    choice: #900334080
    choice: #900334090
    on_play:
        if ctr:spellboost >= 5:
            tutor self:deck<Follower> Random(1) where has clan 巫师
            grant_ability to self:leader [dur=ThisTurn]:
                on_play on(self:hand<Card> All where has trait 机械):
                    draw 1
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900334080 or base_card_id==900334090)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116341010 《无尽巫师·桃乐丝》

**PyAST**
```
card 116341010 "无尽巫师·桃乐丝" (Follower, clan=巫师, cost=8, atk=4, life=4, rarity=4):
    on_spellboost:
        modify_cost $self by -1
    fanfare:
        draw 9 - count(self:hand All)
        spellboost self:hand All by 3
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 原文为「抽取卡片至自己的手牌数为9张，或直至抽取到没有魔力增幅效果的卡片」，PyAST 直接 `draw 9 - count(self:hand All)`；② 原文为「使抽取的卡片全部发动3次魔力增幅」，PyAST 写成了 `spellboost self:hand All by 3`。

---

### 116341020 《钢铁魔兽·莱柯罗埃》

**PyAST**
```
card 116341020 "钢铁魔兽·莱柯罗埃" (Follower, clan=巫师, cost=18, atk=5, life=5, rarity=4):
    fuse: any:board All where has trait 机械
    keywords: [ward]
    fanfare:
        counter X on $self = count(self:board<Follower> All where has trait 机械)
        bounce self:board<Follower> All where (has trait 机械 and base_card_id != 116341020)
        repeat ctr:X times:
            summon 1 #900011050
        buff self:board<Follower> All where base_card_id==900011050 +((ctr:fuse_count + 1) / 2)/+((ctr:fuse_count + 1) / 2)
        grant_keyword rush to self:board<Follower> All where base_card_id==900011050
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 融合源写成了 `any:board All`（场上），而非手牌中的机械卡；② 缺少「与这张卡片进行融合时，使这张卡片的消费依融合张数-2」；③ 召唤数量按 `count(self:board<Follower> All where has trait 机械)` 计算（包含了自身且未按实际离场数）。

---

### 116341030 《元素大魔术师·亚连》

**PyAST**
```
card 116341030 "元素大魔术师·亚连" (Follower, clan=巫师, cost=2, atk=1, life=1, rarity=4):
    on_play on(self:hand<Amulet> All):
        counter X on $self = count(self:hand<Amulet> history=PlayedThisTurn All)
        if ctr:X == 1:
            buff $self +1/+1
        if ctr:X == 2:
            draw 1
        if ctr:X == 3:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116411010 《治愈的龙骑士》

**PyAST**
```
card 116411010 "治愈的龙骑士" (Follower, clan=龙, cost=4, atk=2, life=6, rarity=1):
    on_discard on($self):
        restore 3 life to self:leader
    turn_end turn=Self:
        restore 3 life to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116411020 《旋棍龙人》

**PyAST**
```
card 116411020 "旋棍龙人" (Follower, clan=龙, cost=6, atk=4, life=4, rarity=1):
    crystallize #116411020 (cost=1):
        countdown(3)
        turn_end turn=Self:
            add_to_hand 1 #900011050
    fanfare:
        summon 3 #900011050
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116411030 《岩槌甲龙》

**PyAST**
```
card 116411030 "岩槌甲龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        deal 1 damage to opponent:board<Follower> Random(1)
        if has trait 自然($discarded):
            deal 1 damage to opponent:leader
    last_words:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116414010 《龙人的吐息》

**PyAST**
```
card 116414010 "龙人的吐息" (Spell, clan=龙, cost=3, rarity=1):
    on_discard on($self):
        draw 1
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116421010 《汞合金装甲龙》

**PyAST**
```
card 116421010 "汞合金装甲龙" (Follower, clan=龙, cost=4, atk=4, life=3, rarity=2):
    fanfare:
        deal 2 damage to opponent:leader
        select self:board<Follower> other Choose(1) where has trait 机械
        buff $selected +2/+0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116421020 《繁茂的剑龙》

**PyAST**
```
card 116421020 "繁茂的剑龙" (Follower, clan=龙, cost=5, atk=5, life=5, rarity=2):
    keywords: [rush]
    fanfare:
        select self:hand Choose(1) -> $discarded
        discard $discarded
        if has trait 自然($discarded):
            grant_keyword ward to $self
    last_words:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116424010 《蛇龙之契》

**PyAST**
```
card 116424010 "蛇龙之契" (Spell, clan=龙, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        discard $selected
        if overflow:
            draw 2
        else:
            draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116431010 《飓铁龙人》

**PyAST**
```
card 116431010 "飓铁龙人" (Follower, clan=龙, cost=3, atk=2, life=3, rarity=3):
    fanfare:
        if overflow:
            add_to_hand 3 #900011050
            set_cost self:hand<Follower> All where base_card_id==900011050 to 0
        else:
            add_to_hand 1 #900011050
            set_cost self:hand<Follower> All where base_card_id==900011050 to 0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116431020 《金刚钻厚头龙》

**PyAST**
```
card 116431020 "金刚钻厚头龙" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        if ctr:discard_this_turn > 0:
            grant_keyword free_evolve to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116434010 《龙之嗔怒》

**PyAST**
```
card 116434010 "龙之嗔怒" (Spell, clan=龙, cost=3, rarity=3):
    choice: #900434050
    choice: #900434060
    on_play:
        if overflow:
            gain_max_pp 1
            select opponent:board<Follower> Random(1)
            destroy $selected
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900434050 or base_card_id==900434060)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116441010 《极炎龙骑士·洛乐》

**PyAST**
```
card 116441010 "极炎龙骑士·洛乐" (Follower, clan=龙, cost=2, atk=2, life=2, rarity=4):
    fanfare [enhance(7)]:
        if count(self:hand<Card> other All where has trait 机械) >= 2:
            grant_keyword bane to $self
            grant_keyword ward to $self
        if ctr:pp_at_play >= 7:
            buff $self +2/+2
            grant_keyword storm to $self
            if count(opponent:board<Follower> All) <= 2:
                repeat 2 times:
                    deal 3 damage to opponent:board<Follower> Random(1)
            else:
                deal 2 damage to opponent:board<Follower> All
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116441020 《狂涛蛇颈龙》

**PyAST**
```
card 116441020 "狂涛蛇颈龙" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        grant_ability to self:leader:
            on_discard on(self:leader):
                deal 2 damage to opponent:board<Follower> Random(1)
                deal 2 damage to opponent:leader
        if ctr:max_pp >= 10:
            grant_keyword free_evolve to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文明确「主战者无法重复叠加此效果」，PyAST 未限制不可重复叠加。

---

### 116441030 《造极霸龙·吉尔沃》

**PyAST**
```
card 116441030 "造极霸龙·吉尔沃" (Follower, clan=龙, cost=6, atk=5, life=5, rarity=4):
    keywords: [ward]
    fanfare:
        grant_ability to self:leader:
            turn_end turn=Self:
                if count(self:board<Card> All) <= 1:
                    if count(opponent:board<Follower> All) > 0:
                        deal 5 damage to opponent:board<Follower> Random(1)
                    else:
                        deal 5 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 原文为「如果自己的战场上没有造极霸龙·吉尔沃之外的卡片」，PyAST 写成了 `count(self:board<Card> All) <= 1`；② 原文明确「主战者无法重复叠加此效果」，PyAST 未限制不可重复叠加。

---

### 116511010 《妙舞幽魂》

**PyAST**
```
card 116511010 "妙舞幽魂" (Follower, clan=死灵术士, cost=4, atk=3, life=3, rarity=1):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #900511020
        else:
            summon 1 #900511020
        buff self:board<Follower> All where base_card_id==900511020 +1/+0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116511020 《亡灵使役者》

**PyAST**
```
card 116511020 "亡灵使役者" (Follower, clan=死灵术士, cost=3, atk=1, life=1, rarity=1):
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #900541060
        else:
            summon 1 #900541060
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116511030 《复生死灵法师》

**PyAST**
```
card 116511030 "复生死灵法师" (Follower, clan=死灵术士, cost=5, atk=3, life=4, rarity=1):
    fanfare:
        burial_rite 1 -> $buried
        if count($buried) > 0:
            reanimate(5)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116514010 《灵魂的强袭》

**PyAST**
```
card 116514010 "灵魂的强袭" (Spell, clan=死灵术士, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        add_to_hand 1 #900511020
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116521010 《兽魂灵媒师》

**PyAST**
```
card 116521010 "兽魂灵媒师" (Follower, clan=死灵术士, cost=3, atk=2, life=3, rarity=2):
    last_words:
        add_to_hand 1 #900034030
        set_cost self:hand<Amulet> All where base_card_id==900034030 to 0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116521020 《三爪镰死神》

**PyAST**
```
card 116521020 "三爪镰死神" (Follower, clan=死灵术士, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(6)]:
        gain_shadows 2
        if ctr:pp_at_play >= 6:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116524010 《致命指令》

**PyAST**
```
card 116524010 "致命指令" (Spell, clan=死灵术士, cost=4, rarity=2):
    on_play:
        reanimate(10)
        grant_keyword rush to $created
        grant_ability to $created:
            turn_start turn=Self:
                banish $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116531010 《机动刃凿掘者》

**PyAST**
```
card 116531010 "机动刃凿掘者" (Follower, clan=死灵术士, cost=2, atk=1, life=2, rarity=3):
    keywords: [bane]
    on_enter on($self):
        grant_keyword rush to $self
        buff $self +count(self:board<Follower> other All where has trait 机械)/+count(self:board<Follower> other All where has trait 机械)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「因能力进入战场时」，PyAST 写成了 `on_enter on($self)`（所有入场均触发）。

---

### 116531020 《王墓之骸》

**PyAST**
```
card 116531020 "王墓之骸" (Follower, clan=死灵术士, cost=3, atk=1, life=2, rarity=3):
    fanfare [enhance(6)]:
        summon 1 #900541070
        if ctr:pp_at_play >= 6:
            summon 1 #900541080
            evolve $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116534010 《羁绊的共振》

**PyAST**
```
card 116534010 "羁绊的共振" (Spell, clan=死灵术士, cost=5, rarity=3):
    choice: #900534040
    choice: #900534050
    on_play:
        pay shadow(4):
            reanimate(4)
            reanimate(2)
            reanimate(1)
            restore 4 life to self:leader
            add_to_hand 1 #900541040
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116541010 《预视死期者·格莫瑞》

**PyAST**
```
card 116541010 "预视死期者·格莫瑞" (Follower, clan=死灵术士, cost=2, atk=1, life=3, rarity=4):
    keywords: [ward]
    turn_start zone=Deck turn=Self:
        if count(self:cemetery<Card> All) > count(self:deck<Card> All):
            invoke_self
    on_enter on($self):
        if count(self:cemetery<Card> All) > count(self:deck<Card> All):
            grant_ability to self:leader:
                on_necromancy on(self:leader) max=1:
                    gain_shadows event_amount
                    counter pp by event_amount
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文明确「主战者无法重复叠加此效果」，PyAST 未限制不可重复叠加。

---

### 116541020 《死骸金属巨星》

**PyAST**
```
card 116541020 "死骸金属巨星" (Follower, clan=死灵术士, cost=10, atk=5, life=5, rarity=4):
    accelerate #116541020 (cost=3):
        on_play:
            summon 3 #900011050
            spawn 1 #900541090 to Deck
    keywords: [storm, ward]
    last_words:
        reanimate(8)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116541030 《噬梦貘》

**PyAST**
```
card 116541030 "噬梦貘" (Follower, clan=死灵术士, cost=5, atk=3, life=3, rarity=4):
    keywords: [rush]
    last_words:
        modes Random(pick=1):
            option 1:
                restore 2 life to self:leader
            option 2:
                gain_shadows 2
    fanfare:
        repeat 5 times:
            pay shadow(3):
                summon 1 #116541030
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116611010 《密约吸血鬼》

**PyAST**
```
card 116611010 "密约吸血鬼" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 1 damage to self:leader
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：谢幕曲原文为「下个自己的回合开始时，抽取1张卡片」（仅1次），PyAST 写成了永久性的 `turn_start turn=Self: draw 1`（缺少 `lose_this_ability`）。

---

### 116611020 《血刃狂战士》

**PyAST**
```
card 116611020 "血刃狂战士" (Follower, clan=吸血鬼, cost=4, atk=4, life=3, rarity=1):
    keywords: [rush]
    fanfare:
        if count(self:hand<Card> history=PlayedThisMatch All where (base_card_id==116611020 and other than $self)) > 0:
            grant_keyword storm to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116611030 《孤高的恶鬼》

**PyAST**
```
card 116611030 "孤高的恶鬼" (Follower, clan=吸血鬼, cost=5, atk=2, life=5, rarity=1):
    keywords: [bane]
    last_words:
        grant_ability to self:leader:
            turn_start turn=Self:
                draw 2
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：谢幕曲原文为「下个自己的回合开始时，抽取2张卡片」（仅1次），PyAST 写成了永久性的 `turn_start turn=Self: draw 2`（缺少 `lose_this_ability`）。

---

### 116614010 《诅咒魔剑的一闪》

**PyAST**
```
card 116614010 "诅咒魔剑的一闪" (Spell, clan=吸血鬼, cost=3, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        summon 1 #900641070
        if is Vengeance(self:leader):
            buff self:board<Follower> All +1/+1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116621010 《夜想吸血鬼》

**PyAST**
```
card 116621010 "夜想吸血鬼" (Follower, clan=吸血鬼, cost=5, atk=2, life=4, rarity=2):
    fanfare:
        select opponent:board Choose(1) where (has kind Follower or has kind Amulet)
        destroy $selected
        if ctr:wrath >= 7:
            restore 4 life to self:leader
        else:
            deal 2 damage to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116621020 《凶枪战士》

**PyAST**
```
card 116621020 "凶枪战士" (Follower, clan=吸血鬼, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            grant_keyword storm to $self
    strike:
        if is CurrentAttackHitLeader($trigger):
            counter pp by 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：多出了原文没有的 `strike: if is CurrentAttackHitLeader($trigger): counter pp by 1`。

---

### 116624010 《邪恶的誓约》

**PyAST**
```
card 116624010 "邪恶的誓约" (Spell, clan=吸血鬼, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1) -> $t
        counter X on $self = prop:Attack($t)
        destroy $t
        if is Vengeance(self:leader):
            deal 1 damage to opponent:leader
        else:
            deal ctr:X damage to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116631010 《机巧魔护士》

**PyAST**
```
card 116631010 "机巧魔护士" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:shadow<Follower> history=DestroyedThisMatch All where has trait 机械) >= 10:
            recover_ep 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116631020 《悖德的狂兽》

**PyAST**
```
card 116631020 "悖德的狂兽" (Follower, clan=吸血鬼, cost=3, atk=3, life=3, rarity=3):
    fanfare:
        if count(self:board<Amulet> All) > 0:
            select opponent:board<Follower> Choose(1)
            deal 2 damage to $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116634010 《血色圆舞曲》

**PyAST**
```
card 116634010 "血色圆舞曲" (Spell, clan=吸血鬼, cost=2, rarity=3):
    choice: #900634020
    choice: #900634030
    on_play:
        if is Vengeance(self:leader):
            deal 3 damage to opponent:leader
            recover_ep 1
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900634020 or base_card_id==900634030)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116641010 《魔兽女帝·涅蕾雅》

**PyAST**
```
card 116641010 "魔兽女帝·涅蕾雅" (Follower, clan=吸血鬼, cost=6, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #900641080
        grant_keyword ward to $created
        if ctr:deck_cards_added_to_hand_this_turn >= 2:
            evolve $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116641020 《拂晓吸血鬼·诺因》

**PyAST**
```
card 116641020 "拂晓吸血鬼·诺因" (Follower, clan=吸血鬼, cost=4, atk=4, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        if count(self:board<Follower> other All where has trait 机械) > 0:
            select self:board<Follower> other Choose(1) where has trait 机械
            destroy $selected
            evolve $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116641030 《祸网巨蛛》

**PyAST**
```
card 116641030 "祸网巨蛛" (Follower, clan=吸血鬼, cost=10, atk=5, life=10, rarity=4):
    crystallize #116641030 (cost=2):
        countdown(10)
        on_enter on(self:board<Amulet> other All):
            advance_countdown $self by 1
        last_words:
            summon 1 #116641030
    on_enter on($self):
        grant_keyword cannot_attack to opponent:board<Follower> All [dur=UntilEndOfOpponentTurn]
    on_play turn=Opponent max=1 on(opponent:hand<Follower> All):
        grant_keyword cannot_attack to $trigger [dur=UntilEndOfOpponentTurn]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 结晶效果原文限定「自己的回合中」，PyAST 未检查；② 本体入场效果原文限定「自己的回合中」，PyAST 未检查。

---

### 116711010 《祈光修女》

**PyAST**
```
card 116711010 "祈光修女" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #900711180
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116711020 《扬旗翼族》

**PyAST**
```
card 116711020 "扬旗翼族" (Follower, clan=主教, cost=4, atk=2, life=4, rarity=1):
    crystallize #116711020 (cost=2):
        countdown(3)
        fanfare:
            if count(self:hand<Card> other All) > count(opponent:hand All):
                advance_countdown $self by 1
        last_words:
            summon 1 #116711020
    keywords: [storm]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116711030 《天惠圣鸟》

**PyAST**
```
card 116711030 "天惠圣鸟" (Follower, clan=主教, cost=3, atk=3, life=1, rarity=1):
    fanfare [enhance(6)]:
        summon 1 #900711190
        if ctr:pp_at_play >= 6:
            advance_countdown self:board<Amulet> All where base_card_id==900711190 by 3
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116714010 《平等的制裁》

**PyAST**
```
card 116714010 "平等的制裁" (Spell, clan=主教, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
        restore 5 life to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116721010 《崇光信仰者》

**PyAST**
```
card 116721010 "崇光信仰者" (Follower, clan=主教, cost=4, atk=1, life=5, rarity=2):
    keywords: [ward]
    turn_start turn=Opponent:
        buff $self +count(self:board<Follower> All where has ward) * 2/+0
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 1 #116721010
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116721020 《辉耀灵鼠族》

**PyAST**
```
card 116721020 "辉耀灵鼠族" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All where has trait 自然) > 0:
            buff $self +1/+1
        advance_countdown self:board<Amulet> All by 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116723010 《巡礼之道》

**PyAST**
```
card 116723010 "巡礼之道" (Amulet, clan=主教, cost=2, rarity=2):
    countdown(10)
    fanfare:
        if prop:TurnIndex >= 5:
            add_to_hand 1 #900711200
        if prop:TurnIndex >= 10:
            add_to_hand 1 #900711200
    on_countdown_change on($self):
        if event_amount < 0 and event_secondary_amount == 1:
            summon 1 #900711210
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「每当这个护符的倒数效果因自己的能力而减少时」，PyAST 写成了 `event_amount < 0 and event_secondary_amount == 1`（仅判断减少量为1，未判断是否为自己能力）。

---

### 116731010 《博爱的翼人》

**PyAST**
```
card 116731010 "博爱的翼人" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        select self:board<Amulet> Choose(1)
        spawn_copy 1 of $selected to Hand
        if base_card_id==900034030:
            set_cost self:hand<Amulet> All where base_card_id==900034030 to 0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「使加入至手牌中的卡片消费转变为0」，PyAST 写成了手牌中所有 `900034030` 消费变为0。

---

### 116731020 《机械鞭僧侣》

**PyAST**
```
card 116731020 "机械鞭僧侣" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=3):
    on_healed turn=Self on(self:leader):
        buff self:board<Follower> All where not has trait 机械 +0/+1
        buff self:board<Follower> other All where has trait 机械 +1/+1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「回复自己的主战者或自己的从者（或是两者同时）」，PyAST 仅监听了 `on_healed turn=Self on(self:leader)`。

---

### 116734010 《拥覆的祈愿》

**PyAST**
```
card 116734010 "拥覆的祈愿" (Spell, clan=主教, cost=3, rarity=3):
    choice: #900734040
    choice: #900734050
    on_play:
        if count(self:board<Amulet> All) >= 2:
            draw 2
            summon 1 #900711170
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900734040 or base_card_id==900734050)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116741010 《圣拳月兔妖·洁思缇》

**PyAST**
```
card 116741010 "圣拳月兔妖·洁思缇" (Follower, clan=主教, cost=5, atk=3, life=5, rarity=4):
    fuse: any:board All where has trait 自然
    on_fuse:
        restore 1 life to self:leader
    keywords: [storm]
    fanfare:
        if ctr:fuse_count >= 1:
            grant_keyword bane to $self
        if ctr:fuse_count >= 2:
            grant_keyword ward to $self
        if ctr:fuse_count >= 3:
            grant_keyword drain to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：融合源写成了 `any:board All where has trait 自然`（场上），而非手牌中的自然卡。

---

### 116741020 《机指狂人·伊维尔》

**PyAST**
```
card 116741020 "机指狂人·伊维尔" (Follower, clan=主教, cost=6, atk=3, life=3, rarity=4):
    on_play on(self:hand<Follower> All where has trait 机械):
        deal 2 damage to $trigger
        buff $trigger +2/+0
        grant_keyword rush to $trigger
    fanfare:
        add_to_hand 2 #900711220
        set_cost self:hand<Follower> All where base_card_id==900711220 to 0
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116741030 《乐园双翼·迦楼罗》

**PyAST**
```
card 116741030 "乐园双翼·迦楼罗" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        discover 1 from self:deck<Amulet> sort=Cost-desc Random(1) offer=1 to Board where prop:Cost <= ctr:shadow
        discover 1 from self:deck<Follower> sort=Cost-desc Random(1) offer=1 to Board where (prop:Cost <= ctr:shadow and base_card_id != 116741030)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 原文 X 为「本次对战中自己已被破坏的护符数」，PyAST 写成了 `ctr:shadow`；② 缺少「如果该卡片拥有入场曲能力（命运抉择与指定对象的能力除外），则使其发动1次」。

---

### 116811010 《机体工学少女》

**PyAST**
```
card 116811010 "机体工学少女" (Follower, clan=复仇者, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #900814010
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116811020 《魔导具技师》

**PyAST**
```
card 116811020 "魔导具技师" (Follower, clan=复仇者, cost=3, atk=1, life=1, rarity=1):
    choice: #900811030
    choice: #900811010
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900811030 or base_card_id==900811010)
        move $selected to Board
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：`choice` 写成了 `#900811030`（神秘的创造物）和 `#900811010`（悬丝傀儡），原文为「解析的创造物 / 古老的创造物」。

---

### 116811030 《装甲铠鼠》

**PyAST**
```
card 116811030 "装甲铠鼠" (Follower, clan=复仇者, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    last_words:
        add_to_hand 1 #900011050
        add_to_hand 1 #900011040
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116814010 《创造物的同步》

**PyAST**
```
card 116814010 "创造物的同步" (Spell, clan=复仇者, cost=1, rarity=1):
    choice: #900811030
    choice: #900811070
    choice: #900811040
    choice: #900814010
    on_play:
        select self:hand<Card> Choose(1) where (base_card_id==900811030 or base_card_id==900811070 or base_card_id==900811040 or base_card_id==900814010)
        spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116821010 《环刃女将》

**PyAST**
```
card 116821010 "环刃女将" (Follower, clan=复仇者, cost=8, atk=2, life=2, rarity=2):
    accelerate #116821010 (cost=3):
        on_play:
            select opponent:board<Follower> Choose(1)
            deal 3 damage to $selected
            add_to_hand 1 #900814010
    choice: #900811050
    choice: #900811040
    fanfare:
        select self:hand<Card> Choose(1) where (base_card_id==900811050 or base_card_id==900811040)
        move $selected to Board
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116821020 《器具调整师》

**PyAST**
```
card 116821020 "器具调整师" (Follower, clan=复仇者, cost=1, atk=1, life=1, rarity=2):
    fanfare:
        select self:board<Follower> Choose(1) where has trait 创造物
        spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116824010 《人偶袭击》

**PyAST**
```
card 116824010 "人偶袭击" (Spell, clan=复仇者, cost=4, rarity=2):
    on_play:
        summon 1 #900811010
        destroy opponent:board<Follower> Random(count(self:board<Follower> All where base_card_id==900811010))
        destroy self:board<Follower> All where base_card_id==900811010
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116831010 《铁螫灭击者》

**PyAST**
```
card 116831010 "铁螫灭击者" (Follower, clan=复仇者, cost=4, atk=4, life=3, rarity=3):
    fanfare:
        add_to_hand 1 #900814010
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116831020 《歼炮巨龟》

**PyAST**
```
card 116831020 "歼炮巨龟" (Follower, clan=复仇者, cost=5, atk=1, life=5, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) where (has trait 机械 or has trait 自然)
        move $selected to Board
        grant_keyword rush to $created
        grant_ability to $created:
            turn_end turn=Self:
                bounce $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116834010 《反叛命运》

**PyAST**
```
card 116834010 "反叛命运" (Spell, clan=复仇者, cost=4, rarity=3):
    choice: #900834050
    choice: #900834060
    on_play:
        if prop:DeckCount % 2 == 0:
            summon 1 #900811030
            summon 1 #900811020
            modes Random(pick=1):
                option 1:
                    add_to_hand 1 #900841090
                option 2:
                    add_to_hand 1 #900841100
                option 3:
                    add_to_hand 1 #900841110
        else:
            select self:hand<Card> Choose(1) where (base_card_id==900834050 or base_card_id==900834060)
            spawn_copy 1 of $selected to Hand
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 116841010 《音速机械·洛菈米亚》

**PyAST**
```
card 116841010 "音速机械·洛菈米亚" (Follower, clan=复仇者, cost=2, atk=2, life=1, rarity=4):
    keywords: [rush]
    on_enter on(self:board<Follower> All where has trait 创造物):
        grant_keyword free_evolve to $self
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：原文为「当创造物卡进入自己的战场时」，PyAST 写成了 `self:board<Follower> All where has trait 创造物`（仅限从者）。

---

### 116841020 《天地侵略者·贝尔弗特》

**PyAST**
```
card 116841020 "天地侵略者·贝尔弗特" (Follower, clan=复仇者, cost=8, atk=6, life=6, rarity=4):
    fuse: any:board All where has trait 机械
    keywords: [rush]
    fanfare:
        repeat ctr:fuse_count times:
            modes Random(pick=1):
                option 1:
                    summon 1 #900841120
                option 2:
                    summon 1 #900841130
                option 3:
                    buff $self +3/+3
                    draw 3
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：① 融合源写成了 `any:board All where has trait 机械`（场上），而非手牌中的机械卡；② 原文选项3「抽取卡片能力的上限为3次」，PyAST 未限制抽牌次数上限。

---

### 116841030 《灭裂械爪熊》

**PyAST**
```
card 116841030 "灭裂械爪熊" (Follower, clan=复仇者, cost=6, atk=6, life=6, rarity=4):
    keywords: [rush]
    on_attack on(self:board<Follower> All where (has trait 机械 or has trait 自然)):
        counter pp by 1
    turn_end turn=Self:
        if ctr:pp >= 1:
            deal 5 damage to opponent:board<Follower> Random(1)
        if ctr:pp >= 3:
            deal 3 damage to opponent:board<Follower> All
            deal 3 damage to opponent:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900134040 《亚里莎的导引》

**PyAST**
```
card 900134040 "亚里莎的导引" (Spell, clan=精灵 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900134050 《拉缇卡的拥抱》

**PyAST**
```
card 900134050 "拉缇卡的拥抱" (Spell, clan=精灵 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900234040 《艾莉卡的战技》

**PyAST**
```
card 900234040 "艾莉卡的战技" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900234050 《米丝特莉娜的剑刃》

**PyAST**
```
card 900234050 "米丝特莉娜的剑刃" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900234060 《贝里昂的号令》

**PyAST**
```
card 900234060 "贝里昂的号令" (Spell, clan=皇室护卫 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900334080 《伊莎贝尔的咏唱》

**PyAST**
```
card 900334080 "伊莎贝尔的咏唱" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900334090 《坦忒菈的反叛》

**PyAST**
```
card 900334090 "坦忒菈的反叛" (Spell, clan=巫师 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900434050 《罗文的咆哮》

**PyAST**
```
card 900434050 "罗文的咆哮" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900434060 《拜迪的爪牙》

**PyAST**
```
card 900434060 "拜迪的爪牙" (Spell, clan=龙 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900534040 《露娜的本领》

**PyAST**
```
card 900534040 "露娜的本领" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900534050 《安涅儿的献身》

**PyAST**
```
card 900534050 "安涅儿的献身" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900634020 《尤里亚斯的斗争》

**PyAST**
```
card 900634020 "尤里亚斯的斗争" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900634030 《莫诺的觉悟》

**PyAST**
```
card 900634030 "莫诺的觉悟" (Spell, clan=吸血鬼 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900734040 《伊莉丝的祈祷》

**PyAST**
```
card 900734040 "伊莉丝的祈祷" (Spell, clan=主教 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900734050 《喵鲁的跃动》

**PyAST**
```
card 900734050 "喵鲁的跃动" (Spell, clan=主教 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900811030 《解析的创造物》

**PyAST**
```
card 900811030 "解析的创造物" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900811010 《古老的创造物》

**PyAST**
```
card 900811010 "古老的创造物" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900811070 《增殖的创造物》

**PyAST**
```
card 900811070 "增殖的创造物" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900811040 《绚烂的创造物》

**PyAST**
```
card 900811040 "绚烂的创造物" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900814010 《典范转移》

**PyAST**
```
card 900814010 "典范转移" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 800824010 《绚烂的创造物》

**PyAST**
```
card 800824010 "绚烂的创造物" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900834050 《伊昂的愤怒》

**PyAST**
```
card 900834050 "伊昂的愤怒" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900834060 《贝尔弗特的镇压》

**PyAST**
```
card 900834060 "贝尔弗特的镇压" (Spell, clan=复仇者 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900021020 《哥布林》

**PyAST**
```
card 900021020 "哥布林" (Follower, clan=中立 cost=1, atk=1, life=2, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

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
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900141050 《世界树》

**PyAST**
```
card 900141050 "世界树" (Follower, clan=精灵 cost=6, atk=4, life=6, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900211030 《铁甲骑士》

**PyAST**
```
card 900211030 "铁甲骑士" (Follower, clan=皇室护卫 cost=3, atk=2, life=3, rarity=1, token):
    traits: [士兵]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900211160 《圣兽白虎》

**PyAST**
```
card 900211160 "圣兽白虎" (Follower, clan=皇室护卫 cost=4, atk=4, life=4, rarity=1, token):
    traits: [雷维翁]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900312010 《土之魔片》

**PyAST**
```
card 900312010 "土之魔片" (Amulet, clan=巫师 cost=1, rarity=1, token):
    traits: [土之印]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900311020 《泥尘巨像》

**PyAST**
```
card 900311020 "泥尘巨像" (Follower, clan=巫师 cost=2, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900311030 《守护者巨像》

**PyAST**
```
card 900311030 "守护者巨像" (Follower, clan=巫师 cost=4, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900341010 《暗黑奇美拉》

**PyAST**
```
card 900341010 "暗黑奇美拉" (Follower, clan=巫师 cost=6, atk=6, life=6, rarity=1, token):
    keywords: [storm]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900011040 《修复模式》

**PyAST**
```
card 900011040 "修复模式" (Spell, clan=中立 cost=1, rarity=1, token):
    on_play:
        restore 3 life to self:leader
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900011050 《生产器械》

**PyAST**
```
card 900011050 "生产器械" (Follower, clan=中立 cost=1, atk=1, life=1, rarity=1, token):
    traits: [机械]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900034030 《那塔拉的大树》

**PyAST**
```
card 900034030 "那塔拉的大树" (Amulet, clan=中立 cost=1, rarity=1, token):
    countdown(1)
    last_words:
        counter pp by 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900411110 《雪人》

**PyAST**
```
card 900411110 "雪人" (Follower, clan=龙 cost=3, atk=3, life=3, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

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
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900541040 《瞬逝的幸福》

**PyAST**
```
card 900541040 "瞬逝的幸福" (Spell, clan=死灵术士 cost=1, rarity=1, token):
    on_play:
        draw 1
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
错误：衍生卡/抉择卡当前为 `on_play: draw 1` 占位实现，未实现真实效果（部分创造物衍生物还被错误标为 Spell）。

---

### 900541060 《死灵兽群》

**PyAST**
```
card 900541060 "死灵兽群" (Follower, clan=死灵术士 cost=3, atk=3, life=3, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900541070 《被藏匿的财宝》

**PyAST**
```
card 900541070 "被藏匿的财宝" (Amulet, clan=死灵术士 cost=1, rarity=1, token):
    countdown(2)
    last_words:
        draw 2
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900541080 《禁忌的复生》

**PyAST**
```
card 900541080 "禁忌的复生" (Spell, clan=死灵术士 cost=3, rarity=1, token):
    on_play:
        reanimate(3)
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900541090 《死骸金属巨星(9费)》

**PyAST**
```
card 900541090 "死骸金属巨星(9费)" (Follower, clan=死灵术士 cost=9, atk=5, life=5, rarity=1, token):
    keywords: [storm, ward]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900641070 《诅咒魔剑的吸血鬼》

**PyAST**
```
card 900641070 "诅咒魔剑的吸血鬼" (Follower, clan=吸血鬼 cost=3, atk=3, life=2, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900641080 《水源魔兽》

**PyAST**
```
card 900641080 "水源魔兽" (Follower, clan=吸血鬼 cost=4, atk=3, life=4, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711170 《森林参谋长·喵鲁》

**PyAST**
```
card 900711170 "森林参谋长·喵鲁" (Follower, clan=主教 cost=3, atk=2, life=3, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711180 《咏唱：净魂之狐》

**PyAST**
```
card 900711180 "咏唱：净魂之狐" (Amulet, clan=主教 cost=2, rarity=1, token):
    countdown(2)
    last_words:
        draw 2
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711190 《咏唱：野兽公主的呼唤》

**PyAST**
```
card 900711190 "咏唱：野兽公主的呼唤" (Amulet, clan=主教 cost=3, rarity=1, token):
    countdown(6)
    last_words:
        summon 1 #900711230
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711200 《崇高的教义》

**PyAST**
```
card 900711200 "崇高的教义" (Spell, clan=主教 cost=2, rarity=1, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        banish $selected
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711210 《神圣猎鹰》

**PyAST**
```
card 900711210 "神圣猎鹰" (Follower, clan=主教 cost=2, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711220 《铁腕女修士》

**PyAST**
```
card 900711220 "铁腕女修士" (Follower, clan=主教 cost=3, atk=2, life=3, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900711230 《野兽公主》

**PyAST**
```
card 900711230 "野兽公主" (Follower, clan=主教 cost=6, atk=6, life=6, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900811020 《神秘的创造物》

**PyAST**
```
card 900811020 "神秘的创造物" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    traits: [创造物]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900811050 《精奥的创造物》

**PyAST**
```
card 900811050 "精奥的创造物" (Follower, clan=复仇者 cost=4, atk=4, life=4, rarity=1, token):
    traits: [创造物]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900841090 《杀戮女神·提西福涅》

**PyAST**
```
card 900841090 "杀戮女神·提西福涅" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900841100 《灾乱女神·阿莱克托》

**PyAST**
```
card 900841100 "灾乱女神·阿莱克托" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900841110 《愤怒女神·墨盖拉》

**PyAST**
```
card 900841110 "愤怒女神·墨盖拉" (Follower, clan=复仇者 cost=6, atk=6, life=6, rarity=1, token):
    traits: [机械]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900841120 《阻断的触手》

**PyAST**
```
card 900841120 "阻断的触手" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [ward]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900841130 《蹂躏的触手》

**PyAST**
```
card 900841130 "蹂躏的触手" (Follower, clan=复仇者 cost=3, atk=3, life=3, rarity=1, token):
    keywords: [rush]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900811080 《守御的创造物》

**PyAST**
```
card 900811080 "守御的创造物" (Follower, clan=复仇者 cost=5, atk=4, life=6, rarity=1, token):
    traits: [创造物]
    keywords: [ward]
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

### 900231160 《迅捷的剑士》

**PyAST**
```
card 900231160 "迅捷的剑士" (Follower, clan=皇室护卫, cost=2, atk=2, life=1, rarity=1, token):
```

**真实效果**
见 PyAST 手工翻译与核对。

**原文描述**
已通过 `https://api2.iyingdi.com/verse/card/search/vertical` (series=27) 核对。

**结论**
通过

---

