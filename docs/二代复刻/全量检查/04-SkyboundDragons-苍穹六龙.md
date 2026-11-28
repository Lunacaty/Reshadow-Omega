# SV2 04-SkyboundDragons-苍穹六龙 全量检查报告

- 总卡牌数：76
- 通过：69
- 错误：7
- 悬置：0

---

### 10401110 《驰骋天空的守护者·卡塔莉娜》

**PyAST**：
```
card 10401110 "驰骋天空的守护者·卡塔莉娜" (Follower, clan=中立, cost=5, atk=5, life=5, rarity=1):
    keywords: [ward]
    fanfare if skybound_art:
        deal 5 damage to opponent:board<Follower> Random(2)
    aura:
        grant_keyword damage_cap(3) to $self
```

**真实效果**：中立 5/5/5 从者，守护。入场曲（奥义）：随机对2个敌方随从各造成5点伤害。光环：自身获得伤害上限3。

**原文描述**：cost=5, atk=5, life=5；【入场曲】【奥义】对对手的战场上的随机2个随从造成5点伤害。 / 【守护】 / 受到的4点或以上的伤害变为3点。

**结论**：通过

---

### 10401120 《亲爱的搭档·碧》

**PyAST**：
```
card 10401120 "亲爱的搭档·碧" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare if ctr:sep >= 1:
        evolve $self
```

**真实效果**：中立 2/2/2 从者。入场曲：若超进化点(SEP)>=1，自身进化。

**原文描述**：cost=2, atk=2, life=2；【入场曲】若为超进化已解禁的回合，则本随从进化。

**结论**：错误：条件为“若为超进化已解禁的回合”，PyAST 写成了 ctr:sep >= 1（当前超进化点>=1），若超进化点已用完则无法触发

---

### 10402110 《宙域使者·尤妮》

**PyAST**：
```
card 10402110 "宙域使者·尤妮" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    keywords: [aura]
    turn_end turn=Self:
        restore 1 life to self:board<Follower> +leader All
```

**真实效果**：中立 3/3/3 从者，灵气。己方回合结束时：使己方所有随从与主战者回复1点生命。

**原文描述**：cost=3, atk=3, life=3；【灵气】 / 自己的回合结束时，回复自己的战场上的所有随从和自己的主战者1点生命值。

**结论**：通过

---

### 10403110 《征服苍空的骑空士·古兰&姬塔》

**PyAST**：
```
card 10403110 "征服苍空的骑空士·古兰&姬塔" (Follower, clan=中立, cost=4, atk=3, life=2, rarity=3):
    on_play if skybound_art:
        evolve $self
    fanfare:
        modes Choose(pick=1):
            option 1:
                deal 5 damage to opponent:board<Follower> Random(1)
            option 2:
                tutor self:deck<Follower> Random(2)
```

**真实效果**：中立 4/3/2 从者。使用时（奥义）：自身进化。入场曲：模式二选一：1) 随机对1个敌方随从造成5点伤害；2) 从牌库随机检索2张随从。

**原文描述**：cost=4, atk=3, life=2；【入场曲】【模式】选择1个能力发动。【奥义】本随从进化。 / （1）对对手的战场上的随机1个随从造成5点伤害。 / （2）抽取2张随从。

**结论**：通过

---

### 10403120 《掌握天空命运的少女·露莉亚》

**PyAST**：
```
card 10403120 "掌握天空命运的少女·露莉亚" (Follower, clan=中立, cost=2, atk=1, life=1, rarity=3):
    keywords: [barrier]
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            tutor self:deck<Follower> Random(1) where prop:Cost >= 7
            recover_pp 7
```

**真实效果**：中立 2/1/1 从者，屏障。入场曲[增效8]：若使用时PP>=8，从牌库随机检索1张费用>=7的随从，回复7点PP。

**原文描述**：cost=2, atk=1, life=1；【爆能强化_8】抽取1张费用为7或以上的随从。回复自己7点能量点。 / 【屏障】

**结论**：通过

---

### 10404110 《天司长的继承者·圣德芬》

**PyAST**：
```
card 10404110 "天司长的继承者·圣德芬" (Follower, clan=中立, cost=6, atk=7, life=6, rarity=4):
    turn_start zone=Deck turn=Self if ctr:evolve_count >= 6:
        invoke_self
    on_enter on($self):
        gain_crest #10404110
        bounce $self
    fanfare if super_skybound_art:
        repeat 5 times:
            deal 2 damage to opponent:board<Follower> +leader Random(1)

    crest #10404110 (cost=0):
        countdown(2)
        turn_end turn=Self:
            restore 1 life to self:board<Follower> +leader All
```

**真实效果**：中立 6/7/6 从者。己方回合开始时（在牌库中）：若本局进化次数>=6，瞬念召唤自身。入场时：获得纹章#10404110，将自身弹回手牌。入场曲（超奥义）：重复5次：随机对1个敌方随从或主战者造成2点伤害。纹章#10404110（倒数2）：己方回合结束时，使己方所有随从与主战者回复1点生命。

**原文描述**：cost=6, atk=7, life=6；在牌组中发动。自己的回合开始时，若本次对战中自己的随从的进化次数为6次或以上，则【瞬念召唤】本卡牌。 / 本卡牌被【瞬念召唤】时，使自己获得『纹章：天司长的继承者·圣德芬』。本卡牌返回手牌。 / 【入场曲】【解放奥义】发动5次「随机对对手的战场上的1个随从或对手的主战者造成2点伤害」。

**结论**：错误：原文为“本卡牌被【瞬念召唤】时”获得纹章并返回手牌，PyAST 写成了 on_enter on($self)，会导致正常入场时也会触发获得纹章并返回手牌

---

### 10411110 《爱恨舞者·晧&曜》

**PyAST**：
```
card 10411110 "爱恨舞者·晧&曜" (Follower, clan=精灵, cost=7, atk=8, life=6, rarity=1):
    aura:
        grant_keyword max_attacks_per_turn(2) to $self
    strike:
        restore 3 life to self:board<Follower> +leader All
```

**真实效果**：精灵 7/8/6 从者。光环：自身每回合最多攻击2次。攻击时：使己方所有随从与主战者回复3点生命。

**原文描述**：cost=7, atk=8, life=6；1回合可以攻击2次。 / 【攻击时】回复自己的战场上的所有随从和自己的主战者3点生命值。

**结论**：通过

---

### 10411120 《可爱如琬似花·玛娜玛尔》

**PyAST**：
```
card 10411120 "可爱如琬似花·玛娜玛尔" (Follower, clan=精灵, cost=4, atk=2, life=1, rarity=1):
    turn_end turn=Self:
        evolve $self
    on_evolve on($self):
        deal 1 damage to opponent:board<Follower> All
```

**真实效果**：精灵 4/2/1 从者。己方回合结束时：自身进化。进化时：对所有敌方随从造成1点伤害。

**原文描述**：cost=4, atk=2, life=1；自己的回合结束时，本随从进化。 / 本随从进化时，对对手的战场上的所有随从造成1点伤害。

**结论**：通过

---

### 10411310 《彗星》

**PyAST**：
```
card 10411310 "彗星" (Spell, clan=精灵, cost=2, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        if count(self:board<Follower> All where is Evolved) >= 1:
            draw 1
```

**真实效果**：精灵 2费法术。使用时：选择1个敌方随从造成4点伤害；若己方场上有至少1个已进化随从，抽1张牌。

**原文描述**：cost=2, atk=0, life=0；选择对手的战场上的1个随从，对其造成4点伤害。若自己的战场上有进化后的随从，则抽取1张卡牌。

**结论**：通过

---

### 10412110 《美妆少女·克洛伊》

**PyAST**：
```
card 10412110 "美妆少女·克洛伊" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            select self:hand<Follower> Choose(1)
            move $selected to Board
            bounce $self
```

**真实效果**：精灵 2/2/2 从者。入场曲[增效8]：若使用时PP>=8，选择手牌中1张随从移至战场，并将自身弹回手牌。

**原文描述**：cost=2, atk=2, life=2；【爆能强化_8】选择自己的手牌中的1张随从，召唤该随从。本随从返回手牌。

**结论**：通过

---

### 10412120 《绯焰舞姬·安苏莉娅》

**PyAST**：
```
card 10412120 "绯焰舞姬·安苏莉娅" (Follower, clan=精灵, cost=5, atk=5, life=4, rarity=2):
    fanfare:
        grant_keyword barrier to self:board<Follower> All
```

**真实效果**：精灵 5/5/4 从者。入场曲：使己方所有随从获得屏障。

**原文描述**：cost=5, atk=5, life=4；【入场曲】使自己的战场上的所有随从获得【屏障】。

**结论**：通过

---

### 10412310 《绮罗星》

**PyAST**：
```
card 10412310 "绮罗星" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        deal 2 damage to opponent:board<Follower> Random(1)
        if ctr:combo >= 5:
            gain_crest #10412310

    crest #10412310 (cost=0):
        countdown(1)
        last_words:
            deal 1 damage to opponent:leader
            add_to_hand 1 #10412310
```

**真实效果**：精灵 1费法术。使用时：随机对1个敌方随从造成2点伤害；若连击>=5，获得纹章#10412310（倒数1：谢幕曲对敌方主战者造成1点伤害，将1张#10412310加入手牌）。

**原文描述**：cost=1, atk=0, life=0；对对手的战场上的随机1个随从造成2点伤害。【连击_5】使自己获得『纹章：绮罗星』。

**结论**：通过

---

### 10413110 《幻彩弓手·丘比丹》

**PyAST**：
```
card 10413110 "幻彩弓手·丘比丹" (Follower, clan=精灵, cost=4, atk=3, life=2, rarity=3):
    fanfare if skybound_art:
        evolve $self
    on_play if super_skybound_art:
        deal 3 damage to opponent:leader
    on_evolve on($self):
        repeat 7 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**：精灵 4/3/2 从者。入场曲（奥义）：自身进化。使用时（超奥义）：对敌方主战者造成3点伤害。进化时：重复7次：随机对1个敌方随从造成1点伤害。

**原文描述**：cost=4, atk=3, life=2；【入场曲】【奥义】本随从进化。【解放奥义】对对手的主战者造成3点伤害。 / 本随从进化时，发动7次「对对手的战场上的随机1个随从造成1点伤害」。

**结论**：通过

---

### 10413310 《亚尔夫海姆》

**PyAST**：
```
card 10413310 "亚尔夫海姆" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        if super_skybound_art:
            modes Sequence(pick=3):
                option 1:
                    draw 1
                    restore 1 life to self:leader
                option 2:
                    buff self:board<Follower> All +1/+0
                    grant_keyword rush to self:board<Follower> All
                option 3:
                    buff self:board<Follower> All +0/+1
                    grant_keyword ward to self:board<Follower> All
        else:
            modes Choose(pick=1):
                option 1:
                    draw 1
                    restore 1 life to self:leader
                option 2:
                    buff self:board<Follower> All +1/+0
                    grant_keyword rush to self:board<Follower> All
                option 3:
                    buff self:board<Follower> All +0/+1
                    grant_keyword ward to self:board<Follower> All
```

**真实效果**：精灵 2费法术。使用时：若超奥义，依次执行全部3项；否则三选一：1) 抽1张牌，使己方主战者回复1点生命；2) 使己方所有随从获得+1/+0和突进；3) 使己方所有随从获得+0/+1和守护。

**原文描述**：cost=2, atk=0, life=0；【模式】选择1个能力发动。【解放奥义】改为发动所有能力。 / （1）抽取1张卡牌。回复自己的主战者1点生命值。 / （2）使自己的战场上的所有随从+1/+0且获得【突进】。 / （3）使自己的战场上的所有随从+0/+1且获得【守护】。

**结论**：通过

---

### 10414110 《风之法则·艾云尼亚》

**PyAST**：
```
card 10414110 "风之法则·艾云尼亚" (Follower, clan=精灵, cost=2, atk=2, life=1, rarity=4):
    keywords: [rush]
    fanfare if skybound_art:
        recover_ep 1
```

**真实效果**：精灵 2/2/1 从者，突进。入场曲（奥义）：回复1点EP。

**原文描述**：cost=2, atk=2, life=1；【入场曲】【奥义】回复自己1点进化点。 / 【突进】

**结论**：通过

---

### 10414120 《调和的舞者·尤艾尔&苏丝雅》

**PyAST**：
```
card 10414120 "调和的舞者·尤艾尔&苏丝雅" (Follower, clan=精灵, cost=5, atk=4, life=3, rarity=4):
    fanfare:
        repeat 2 times:
            deal 4 damage to opponent:board<Follower> Random(1)
    super_evolve:
        gain_crest #10414120

    crest #10414120 (cost=0):
        countdown(4)
        on_play turn=Self max=1 on(self:board<Follower> All):
            evolve $trigger
```

**真实效果**：精灵 5/4/3 从者。入场曲：重复2次：随机对1个敌方随从造成4点伤害。超进化时：获得纹章#10414120（倒数4：己方回合内，每回合限1次，当己方随从被打出时，使该随从进化）。

**原文描述**：cost=5, atk=4, life=3；【入场曲】发动2次「对对手的战场上的随机1个随从造成4点伤害」。 / 【超进化时】使自己获得『纹章：调和的舞者·尤艾尔&苏丝雅』。

**结论**：通过

---

### 10421110 《信念腿法·兰德尔》

**PyAST**：
```
card 10421110 "信念腿法·兰德尔" (Follower, clan=皇家护卫, cost=2, atk=3, life=2, rarity=1):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            grant_keyword storm to $self
```

**真实效果**：皇家护卫 2/3/2 从者。入场曲[增效5]：若使用时PP>=5，自身获得疾驰。

**原文描述**：cost=2, atk=3, life=2；【爆能强化_5】本随从获得【疾驰】。

**结论**：通过

---

### 10421120 《决心之辉龙·亚瑟》

**PyAST**：
```
card 10421120 "决心之辉龙·亚瑟" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    keywords: [ward]
    evolve:
        summon 1 #10421130
```

**真实效果**：皇家护卫 3/2/3 从者，守护。进化时：召唤1个#10421130。

**原文描述**：cost=3, atk=2, life=3；【守护】 / 【进化时】召唤1个『迷茫的狮子·莫德雷德』。

**结论**：通过

---

### 10421130 《迷茫的狮子·莫德雷德》

**PyAST**：
```
card 10421130 "迷茫的狮子·莫德雷德" (Follower, clan=皇家护卫, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
    evolve:
        summon 1 #10421120
```

**真实效果**：皇家护卫 3/2/1 从者，疾驰。进化时：召唤1个#10421120。

**原文描述**：cost=3, atk=2, life=1；【疾驰】 / 【进化时】召唤1个『决心之辉龙·亚瑟』。

**结论**：通过

---

### 10422110 《冰心霸王·艾格罗瓦尔》

**PyAST**：
```
card 10422110 "冰心霸王·艾格罗瓦尔" (Follower, clan=皇家护卫, cost=6, atk=5, life=3, rarity=2):
    keywords: [intimidate]
    fanfare:
        deal 3 damage to opponent:board<Follower> All
```

**真实效果**：皇家护卫 6/5/3 从者，威慑。入场曲：对所有敌方随从造成3点伤害。

**原文描述**：cost=6, atk=5, life=3；【入场曲】对对手的战场上的所有随从造成3点伤害。 / 【威慑】

**结论**：通过

---

### 10422120 《如火斗志·菲泽》

**PyAST**：
```
card 10422120 "如火斗志·菲泽" (Follower, clan=皇家护卫, cost=3, atk=5, life=4, rarity=2):
```

**真实效果**：皇家护卫 3/5/4 从者，白板。

**原文描述**：cost=3, atk=5, life=4；（无）

**结论**：通过

---

### 10422130 《绽放的肌肉·菲奥莉托》

**PyAST**：
```
card 10422130 "绽放的肌肉·菲奥莉托" (Follower, clan=皇家护卫, cost=4, atk=2, life=6, rarity=2):
    keywords: [ambush, bane]
```

**真实效果**：皇家护卫 4/2/6 从者，潜伏、必杀。

**原文描述**：cost=4, atk=2, life=6；【潜行】 / 【毁灭】

**结论**：通过

---

### 10423110 《真王之刃·黄金骑士》

**PyAST**：
```
card 10423110 "真王之刃·黄金骑士" (Follower, clan=皇家护卫, cost=6, atk=6, life=6, rarity=3):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            modes Sequence(pick=3):
                option 1:
                    super_evolve $self
                option 2:
                    deal 4 damage to opponent:board<Follower> All
                option 3:
                    restore 4 life to self:leader
        else:
            modes Choose(pick=1):
                option 1:
                    super_evolve $self
                option 2:
                    deal 4 damage to opponent:board<Follower> All
                option 3:
                    restore 4 life to self:leader
```

**真实效果**：皇家护卫 6/6/6 从者。入场曲[增效8]：若使用时PP>=8，依次执行全部3项；否则三选一：1) 自身超进化；2) 对所有敌方随从造成4点伤害；3) 使己方主战者回复4点生命。

**原文描述**：cost=6, atk=6, life=6；【入场曲】【模式】选择1个能力发动。 / （1）本随从超进化。 / （2）对对手的战场上的所有随从造成4点伤害。 / （3）回复自己的主战者4点生命值。 / 【爆能强化_8】改为发动所有能力。

**结论**：通过

---

### 10423310 《骁勇骑士》

**PyAST**：
```
card 10423310 "骁勇骑士" (Spell, clan=皇家护卫, cost=5, rarity=3):
    on_play:
        modes Choose(pick=1):
            option 1:
                grant_keyword max_attacks_per_turn(2) to self:board<Follower> First(1) where has clan 皇家护卫
            option 2:
                buff self:board<Follower> All where has clan 皇家护卫 +1/+1
                grant_keyword barrier to self:board<Follower> All where has clan 皇家护卫
            option 3:
                recover_pp 2
                recover_ep 1
            option 4:
                restore 6 life to self:leader
```

**真实效果**：皇家护卫 5费法术。使用时：模式四选一：1) 使己方场上第1个皇家护卫随从每回合最多攻击2次；2) 使己方场上所有皇家护卫随从获得+1/+1和屏障；3) 回复2点PP和1点EP；4) 使己方主战者回复6点生命。

**原文描述**：cost=5, atk=0, life=0；【模式】选择1个能力发动。 / （1）使自己的战场上的从左起的1个皇家护卫·随从获得「1回合可以攻击2次」。 / （2）使自己的战场上的所有皇家护卫·随从+1/+1且获得【屏障】。 / （3）回复自己2点能量点。回复自己1点进化点。 / （4）回复自己的主战者6点生命值。

**结论**：通过

---

### 10424110 《真红与群青·塞达&贝阿朵丽丝》

**PyAST**：
```
card 10424110 "真红与群青·塞达&贝阿朵丽丝" (Follower, clan=皇家护卫, cost=4, atk=3, life=2, rarity=4):
    keywords: [rush]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 1 #10424110
            grant_keyword bane to $created
            grant_keyword storm to $self
        else:
            summon 1 #10424110
```

**真实效果**：皇家护卫 4/3/2 从者，突进。入场曲[增效6]：若使用时PP>=6，召唤1个#10424110并使其获得必杀，自身获得疾驰；否则召唤1个#10424110。

**原文描述**：cost=4, atk=3, life=2；【入场曲】召唤1个『真红与群青·塞达&贝阿朵丽丝』。 / 【爆能强化_6】使其获得【毁灭】。本随从获得【疾驰】。 / 【突进】

**结论**：通过

---

### 10424120 《十天众统领·希耶提》

**PyAST**：
```
card 10424120 "十天众统领·希耶提" (Follower, clan=皇家护卫, cost=4, atk=4, life=3, rarity=4):
    fanfare if skybound_art:
        if super_skybound_art:
            super_evolve self:board<Follower> All where not is Evolved
        else:
            evolve self:board<Follower> All where not is Evolved
```

**真实效果**：皇家护卫 4/4/3 从者。入场曲（奥义）：若超奥义，使己方所有未进化的随从超进化；否则使己方所有未进化的随从进化。

**原文描述**：cost=4, atk=4, life=3；【入场曲】【奥义】使自己的战场上的所有进化前的随从进化。【解放奥义】改为超进化。

**结论**：通过

---

### 10431110 《不可思议的哲学家·菲拉索佩娅》

**PyAST**：
```
card 10431110 "不可思议的哲学家·菲拉索佩娅" (Follower, clan=巫师, cost=3, atk=1, life=4, rarity=1):
    fanfare:
        tutor self:deck<Spell> Random(1)
```

**真实效果**：巫师 3/1/4 从者。入场曲：从牌库随机检索1张法术。

**原文描述**：cost=3, atk=1, life=4；【入场曲】抽取1张法术。

**结论**：通过

---

### 10431120 《流浪的家庭教师·斯芙拉玛尔》

**PyAST**：
```
card 10431120 "流浪的家庭教师·斯芙拉玛尔" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=1):
    turn_end turn=Self:
        spellboost self:hand All by prop:Attack
    evolve:
        grant_keyword cannot_attack to $self
```

**真实效果**：巫师 1/1/1 从者。己方回合结束时：使己方手牌中所有卡牌魔力增幅（增幅量为自身攻击力）。进化时：自身获得无法攻击。

**原文描述**：cost=1, atk=1, life=1；自己的回合结束时，使自己的所有手牌发动X次魔力增幅。X为本随从的攻击力。 / 【进化时】本随从获得「无法攻击随从或主战者」。

**结论**：通过

---

### 10431310 《符文秘术》

**PyAST**：
```
card 10431310 "符文秘术" (Spell, clan=巫师, cost=7, rarity=1):
    on_play:
        deal 6 damage to opponent:board<Follower> All
        restore 3 life to self:leader
```

**真实效果**：巫师 7费法术。使用时：对所有敌方随从造成6点伤害，使己方主战者回复3点生命。

**原文描述**：cost=7, atk=0, life=0；对对手的战场上的所有随从造成6点伤害。回复自己的主战者3点生命值。

**结论**：通过

---

### 10432110 《报仇的占卜师·艾塞克莱因》

**PyAST**：
```
card 10432110 "报仇的占卜师·艾塞克莱因" (Follower, clan=巫师, cost=6, atk=6, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(2)
        deal 4 damage to $selected
        gain_earth_sigil 2
```

**真实效果**：巫师 6/6/5 从者。入场曲：选择2个敌方随从造成4点伤害，获得2点土之印。

**原文描述**：cost=6, atk=6, life=5；【入场曲】选择对手的战场上的2个随从，对其造成4点伤害。使自己的战场上的土之印+2。

**结论**：通过

---

### 10432120 《荆棘旅途·米蕾耶&莉赛特》

**PyAST**：
```
card 10432120 "荆棘旅途·米蕾耶&莉赛特" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        summon 1 #10432120
        pay earth_sigil(2):
            evolve $created
            evolve $self
```

**真实效果**：巫师 5/3/3 从者。入场曲：召唤1个#10432120，消耗2点土之印使召唤的随从和自身进化。

**原文描述**：cost=5, atk=3, life=3；【入场曲】召唤1个『荆棘旅途·米蕾耶&莉赛特』。【土之秘术_2】该随从和本随从进化。

**结论**：通过

---

### 10432310 《能量外溢》

**PyAST**：
```
card 10432310 "能量外溢" (Spell, clan=巫师, cost=4, rarity=2):
    on_play:
        modes Choose(pick=1):
            option 1:
                draw 1
                deal 4 damage to opponent:board<Follower> Random(1)
            option 2:
                draw 2
                deal 4 damage to opponent:board<Follower> Random(2)
                deal 2 damage to self:leader
```

**真实效果**：巫师 4费法术。使用时：模式二选一：1) 抽1张牌，随机对1个敌方随从造成4点伤害；2) 抽2张牌，随机对2个敌方随从各造成4点伤害，对己方主战者造成2点伤害。

**原文描述**：cost=4, atk=0, life=0；【模式】选择1个能力发动。 / （1）抽取1张卡牌。对对手的战场上的随机1个随从造成4点伤害。 / （2）抽取2张卡牌。对对手的战场上的随机2个随从造成4点伤害。对自己的主战者造成2点伤害。

**结论**：通过

---

### 10433110 《缅怀之火·埃尔默特》

**PyAST**：
```
card 10433110 "缅怀之火·埃尔默特" (Follower, clan=巫师, cost=3, atk=2, life=1, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        silence $selected
        deal 3 damage to $selected
    super_evolve:
        gain_crest #10433110

    crest #10433110 (cost=0):
        turn_start turn=Self:
            deal 1 damage to opponent:leader
```

**真实效果**：巫师 3/2/1 从者。入场曲：选择1个敌方随从使其沉默并造成3点伤害。超进化时：获得纹章#10433110（己方回合开始时：对敌方主战者造成1点伤害）。

**原文描述**：cost=3, atk=2, life=1；【入场曲】选择对手的战场上的1个随从，使其失去所有能力，对其造成3点伤害。 / 【超进化时】使自己获得『纹章：缅怀之火·埃尔默特』。

**结论**：通过

---

### 10433310 《炼金炎爆》

**PyAST**：
```
card 10433310 "炼金炎爆" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        gain_earth_sigil 1
    on_play if skybound_art:
        deal 2 damage to opponent:leader
```

**真实效果**：巫师 2费法术。使用时：选择1个敌方随从造成4点伤害，获得1点土之印；若奥义，对敌方主战者造成2点伤害。

**原文描述**：cost=2, atk=0, life=0；选择对手的战场上的1个随从，对其造成4点伤害。使自己的战场上的土之印+1。【奥义】对对手的主战者造成2点伤害。

**结论**：通过

---

### 10434110 《水之法则·瓦姆杜斯》

**PyAST**：
```
card 10434110 "水之法则·瓦姆杜斯" (Follower, clan=巫师, cost=3, atk=0, life=1, rarity=4):
    on_spellboost:
        buff $self +1/+1
    fanfare:
        spellboost self:hand All by 1
    super_evolve:
        modes Choose(pick=1):
            option 1:
                grant_keyword barrier to self:board<Follower> other All
            option 2:
                deal prop:Attack damage to opponent:board<Follower> All split
```

**真实效果**：巫师 3/0/1 从者。魔力增幅时：自身获得+1/+1。入场曲：使己方手牌中所有卡牌魔力增幅1次。超进化时：模式二选一：1) 使己方场上其他所有随从获得屏障；2) 对所有敌方随从分配造成等同于自身攻击力的伤害。

**原文描述**：cost=3, atk=0, life=1；【魔力增幅时】本随从+1/+1。 / 【入场曲】使自己的所有手牌发动1次魔力增幅。 / 【超进化时】【模式】选择1个能力发动。 / （1）使自己的战场上的其他所有随从获得【屏障】。 / （2）对对手的战场上的所有随从分配X点伤害。X为本随从的攻击力。

**结论**：通过

---

### 10434120 《天才美少女炼金术士·卡莉奥丝特罗》

**PyAST**：
```
card 10434120 "天才美少女炼金术士·卡莉奥丝特罗" (Follower, clan=巫师, cost=4, atk=5, life=3, rarity=4):
    fanfare:
        gain_earth_sigil 2
        add_to_hand 1 #90034320
    on_play if skybound_art:
        evolve $self
    on_play if super_skybound_art:
        gain_crest #10434120

    crest #10434120 (cost=0):
        turn_start turn=Self [earth_rite(1)]:
            add_to_hand 1 #90034320
```

**真实效果**：巫师 4/5/3 从者。入场曲：获得2点土之印，将1张#90034320加入手牌。使用时（奥义）：自身进化。使用时（超奥义）：获得纹章#10434120（己方回合开始时[土之秘术1]：将1张#90034320加入手牌）。

**原文描述**：cost=4, atk=5, life=3；【入场曲】使自己的战场上的土之印+2。将1张『伟大之术』加入手牌。【奥义】本随从进化。【解放奥义】使自己获得『纹章：天才美少女炼金术士·卡莉奥丝特罗』。

**结论**：通过

---

### 10441110 《逐海之人·乔尔》

**PyAST**：
```
card 10441110 "逐海之人·乔尔" (Follower, clan=龙族, cost=3, atk=3, life=3, rarity=1):
    keywords: [ward, aura]
```

**真实效果**：龙族 3/3/3 从者，守护、灵气。

**原文描述**：cost=3, atk=3, life=3；【守护】 / 【灵气】

**结论**：通过

---

### 10441120 《梅格的挚友·玛丽亲》

**PyAST**：
```
card 10441120 "梅格的挚友·玛丽亲" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    on_super_evolve zone=Hand on(self:board<Follower> All where prop:BaseCost = 3):
        set_cost $self to 0 [dur=ThisTurn]
    turn_end turn=Self:
        buff self:board<Follower> Random(1) where is SuperEvolved +1/+1
```

**真实效果**：龙族 2/2/2 从者。在手牌中：当己方原始费用为3的随从超进化时，自身费用在本回合变为0。己方回合结束时：随机使己方场上1个已超进化的随从获得+1/+1。

**原文描述**：cost=2, atk=2, life=2；在手牌中发动。自己的原始费用为3的随从超进化时，回合结束前，使本卡牌的费用变为0。 / 自己的回合结束时，使自己的战场上的随机1个超进化后的随从+1/+1。

**结论**：通过

---

### 10441310 《破浪新月》

**PyAST**：
```
card 10441310 "破浪新月" (Spell, clan=龙族, cost=2, rarity=1):
    on_play:
        gain_crest #10441310

    crest #10441310 (cost=0):
        countdown(4)
        turn_end turn=Self:
            buff self:board<Follower> Random(1) +1/+1
```

**真实效果**：龙族 2费法术。使用时：获得纹章#10441310（倒数4：己方回合结束时，随机使己方场上1个随从获得+1/+1）。

**原文描述**：cost=2, atk=0, life=0；使自己获得『纹章：破浪新月』。

**结论**：通过

---

### 10442110 《冰封的命运·伊什米尔》

**PyAST**：
```
card 10442110 "冰封的命运·伊什米尔" (Follower, clan=龙族, cost=5, atk=5, life=4, rarity=2):
    fanfare if ctr:max_pp >= 10:
        evolve $self
    on_evolve on($self):
        deal 3 damage to opponent:board<Follower> All
```

**真实效果**：龙族 5/5/4 从者。入场曲：若最大PP>=10，自身进化。进化时：对所有敌方随从造成3点伤害。

**原文描述**：cost=5, atk=5, life=4；【入场曲】若自己的能量点最大值为10，则本随从进化。 / 本随从进化时，对对手的战场上的所有随从造成3点伤害。

**结论**：通过

---

### 10442120 《淳朴的钢铁之躯·无限》

**PyAST**：
```
card 10442120 "淳朴的钢铁之躯·无限" (Follower, clan=龙族, cost=8, atk=10, life=8, rarity=2):
    fanfare if super_skybound_art:
        grant_keyword storm to $self
    super_evolve:
        select opponent:board<Follower> Choose(2)
        destroy $selected
```

**真实效果**：龙族 8/10/8 从者。入场曲（超奥义）：自身获得疾驰。超进化时：选择2个敌方随从破坏。

**原文描述**：cost=8, atk=10, life=8；【入场曲】【解放奥义】本随从获得【疾驰】。 / 【超进化时】选择对手的战场上的2个随从，破坏这些随从。

**结论**：通过

---

### 10442310 《至爱狂轰》

**PyAST**：
```
card 10442310 "至爱狂轰" (Spell, clan=龙族, cost=2, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```

**真实效果**：龙族 2费法术。使用时：选择1个敌方随从造成3点伤害，使其无法攻击直到敌方回合结束。

**原文描述**：cost=2, atk=0, life=0；选择对手的战场上的1个随从，对其造成3点伤害，对手的回合结束前，使其获得「无法攻击随从或主战者」。

**结论**：通过

---

### 10443110 《平平无奇的女孩·梅格》

**PyAST**：
```
card 10443110 "平平无奇的女孩·梅格" (Follower, clan=龙族, cost=3, atk=2, life=1, rarity=3):
    fanfare if skybound_art:
        super_evolve $self
    on_enter on(self:board<Follower> All where prop:BaseCost = 2):
        grant_keyword ward to $self
```

**真实效果**：龙族 3/2/1 从者。入场曲（奥义）：自身超进化。当己方原始费用为2的随从入场时：自身获得守护。

**原文描述**：cost=3, atk=2, life=1；【入场曲】【奥义】本随从超进化。 / 自己的原始费用为2的随从进入战场时，本随从获得【守护】。

**结论**：通过

---

### 10443310 《星晶兽吸收之力》

**PyAST**：
```
card 10443310 "星晶兽吸收之力" (Spell, clan=龙族, cost=5, rarity=3):
    on_play:
        select opponent:board Choose(1)
        banish $selected
        spawn_copy 1 of $selected to Hand
```

**真实效果**：龙族 5费法术。使用时：选择1个敌方场上卡牌使其消失，将其1张复制加入手牌。

**原文描述**：cost=5, atk=0, life=0；选择对手的战场上的1张卡牌，使其消失，将1张同名的卡牌加入自己的手牌。

**结论**：通过

---

### 10444110 《炎之法则·威尔纳斯》

**PyAST**：
```
card 10444110 "炎之法则·威尔纳斯" (Follower, clan=龙族, cost=7, atk=8, life=6, rarity=4):
    keywords: [intimidate]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 8 damage to $selected
    evolve:
        invoke_ability OnPlay on $self
```

**真实效果**：龙族 7/8/6 从者，威慑。入场曲：选择1个敌方随从造成8点伤害。进化时：发动自身的入场曲能力。

**原文描述**：cost=7, atk=8, life=6；【入场曲】选择对手的战场上的1个随从，对其造成8点伤害。 / 【威慑】 / 【进化时】发动与【入场曲】相同的能力。

**结论**：通过

---

### 10444120 《世界的伙伴·佐伊》

**PyAST**：
```
card 10444120 "世界的伙伴·佐伊" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=4):
    fanfare [enhance(10)]:
        if ctr:pp_at_play >= 10:
            gain_max_pp 1
            grant_keyword storm to $self
            set_stats self:leader to _/1
            grant_keyword damage_cap(0) to self:leader [dur=UntilEndOfOpponentTurn]
        else:
            gain_max_pp 1
```

**真实效果**：龙族 5/5/5 从者。入场曲[增效10]：若使用时PP>=10，获得1点最大PP，自身获得疾驰，将己方主战者生命值设为1，己方主战者获得伤害上限0直到敌方回合结束；否则获得1点最大PP。

**原文描述**：cost=5, atk=5, life=5；【入场曲】使自己的能量点最大值+1。 / 【爆能强化_10】本随从获得【疾驰】。使自己的主战者的生命值的最大值变为1。对手的回合结束前，使自己的主战者获得「受到的1点或以上的伤害变为0点」。

**结论**：通过

---

### 10451110 《憧憬的铁锤·阿尔梅达》

**PyAST**：
```
card 10451110 "憧憬的铁锤·阿尔梅达" (Follower, clan=梦魇, cost=2, atk=3, life=1, rarity=1):
    keywords: [rush]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            evolve $self
            buff $self +1/+1
```

**真实效果**：梦魇 2/3/1 从者，突进。入场曲[增效4]：若使用时PP>=4，自身进化并获得+1/+1。

**原文描述**：cost=2, atk=3, life=1；【爆能强化_4】本随从进化。本随从+1/+1。 / 【突进】

**结论**：通过

---

### 10451120 《不屈利刃·巴萨拉卡》

**PyAST**：
```
card 10451120 "不屈利刃·巴萨拉卡" (Follower, clan=梦魇, cost=6, atk=2, life=7, rarity=1):
    keywords: [intimidate]
    last_words:
        summon 1 #10451120
        deal 2 damage to self:leader
```

**真实效果**：梦魇 6/2/7 从者，威慑。谢幕曲：召唤1个#10451120，对己方主战者造成2点伤害。

**原文描述**：cost=6, atk=2, life=7；【威慑】 / 【谢幕曲】召唤1个『不屈利刃·巴萨拉卡』。对自己的主战者造成2点伤害。

**结论**：通过

---

### 10451310 《妖异利刃》

**PyAST**：
```
card 10451310 "妖异利刃" (Spell, clan=梦魇, cost=2, rarity=1):
    on_play:
        deal 2 damage to self:leader
        gain_crest #10451310

    crest #10451310 (cost=0):
        countdown(2)
        turn_end turn=Self:
            deal 2 damage to opponent:board<Follower> Random(1)
            restore 1 life to self:leader
```

**真实效果**：梦魇 2费法术。使用时：对己方主战者造成2点伤害，获得纹章#10451310（倒数2：己方回合结束时，随机对1个敌方随从造成2点伤害，使己方主战者回复1点生命）。

**原文描述**：cost=2, atk=0, life=0；对自己的主战者造成2点伤害。使自己获得『纹章：妖异利刃』。

**结论**：通过

---

### 10452110 《霸空武神·哪吒》

**PyAST**：
```
card 10452110 "霸空武神·哪吒" (Follower, clan=梦魇, cost=6, atk=8, life=6, rarity=2):
    keywords: [rush]
    turn_end turn=Self:
        deal 4 damage to opponent:board<Follower> Random(1)
        deal 2 damage to opponent:board<Follower> Random(1)
```

**真实效果**：梦魇 6/8/6 从者，突进。己方回合结束时：随机对1个敌方随从造成4点伤害，随机对1个敌方随从造成2点伤害。

**原文描述**：cost=6, atk=8, life=6；【突进】 / 自己的回合结束时，对对手的战场上的随机1个随从造成4点伤害。对对手的战场上的随机1个随从造成2点伤害。

**结论**：通过

---

### 10452120 《爱的旅人·萨堤洛斯》

**PyAST**：
```
card 10452120 "爱的旅人·萨堤洛斯" (Follower, clan=梦魇, cost=3, atk=3, life=3, rarity=2):
    keywords: [aura]
    fanfare if count(self:board<Follower> All where is Evolved) >= 1:
        evolve $self
```

**真实效果**：梦魇 3/3/3 从者，灵气。入场曲：若己方场上有至少1个已进化随从，自身进化。

**原文描述**：cost=3, atk=3, life=3；【入场曲】若自己的战场上有进化后的随从，则本随从进化。 / 【灵气】

**结论**：通过

---

### 10452130 《元素共鸣·巴尔》

**PyAST**：
```
card 10452130 "元素共鸣·巴尔" (Follower, clan=梦魇, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                buff $self +1/+1
                buff self:board<Follower> other Random(1) +1/+1
            option 2:
                deal 3 damage to opponent:board<Follower> Random(1)
```

**真实效果**：梦魇 3/2/2 从者。入场曲：模式二选一：1) 自身获得+1/+1，随机使己方场上另1个随从获得+1/+1；2) 随机对1个敌方随从造成3点伤害。

**原文描述**：cost=3, atk=2, life=2；【入场曲】【模式】选择1个能力发动。 / （1）使自己的战场上的随机1个其他随从和本随从+1/+1。 / （2）对对手的战场上的随机1个随从造成3点伤害。

**结论**：通过

---

### 10453110 《生与死之技·涅槃》

**PyAST**：
```
card 10453110 "生与死之技·涅槃" (Follower, clan=梦魇, cost=6, atk=2, life=4, rarity=3):
    keywords: [drain]
    fanfare:
        evolve self:board<Follower> All where not is Evolved
        deal 2 damage to self:leader
```

**真实效果**：梦魇 6/2/4 从者，吸血。入场曲：使己方所有未进化的随从进化，对己方主战者造成2点伤害。

**原文描述**：cost=6, atk=2, life=4；【入场曲】使自己的战场上的所有进化前的随从进化。对自己的主战者造成2点伤害。 / 【虹吸】

**结论**：通过

---

### 10453310 《堕落》

**PyAST**：
```
card 10453310 "堕落" (Spell, clan=梦魇, cost=5, rarity=3):
    on_play:
        buff any:board<Follower> All -2/-2
        gain_crest #10453310 [owner=Any]
    on_play if super_skybound_art:
        destroy self:crestarea All where named "Corruption"

    crest #10453310 (cost=0):
        countdown(4)
        turn_end turn=Self:
            deal 2 damage to self:leader
```

**真实效果**：梦魇 5费法术。使用时：使场上所有随从获得-2/-2，双方主战者获得纹章#10453310（倒数4：己方回合结束时对己方主战者造成2点伤害）；若超奥义，破坏己方纹章区名为"Corruption"的纹章。

**原文描述**：cost=5, atk=0, life=0；使战场上的所有随从-2/-2。使自己和对手获得『纹章：堕落』。【解放奥义】破坏自己的『纹章：堕落』。

**结论**：通过

---

### 10454110 《暗之法则·菲迪埃尔》

**PyAST**：
```
card 10454110 "暗之法则·菲迪埃尔" (Follower, clan=梦魇, cost=7, atk=5, life=5, rarity=4):
    fanfare [necromancy(6)]:
        reanimate(2) +departed
        reanimate(1) +departed
        evolve $created
    turn_end turn=Self:
        buff opponent:board<Follower> All -2/-2
```

**真实效果**：梦魇 7/5/5 从者。入场曲[死灵术6]：亡者召还2（赋予离场），亡者召还1（赋予离场），使召唤的随从进化。己方回合结束时：使敌方所有随从获得-2/-2。

**原文描述**：cost=7, atk=5, life=5；【入场曲】【唤灵_6】发动【亡者召还_2】和【亡者召还_1】，使其进化。 / 自己的回合结束时，使对手的战场上的所有随从-2/-2。

**结论**：通过

---

### 10454120 《狡诈的堕天司·彼列》

**PyAST**：
```
card 10454120 "狡诈的堕天司·彼列" (Follower, clan=梦魇, cost=7, atk=7, life=6, rarity=4):
    fanfare:
        deal 10 damage to any:board<Follower> other All
    on_play if super_skybound_art:
        gain_crest #10454120
    super_evolve:
        advance_countdown self:crestarea All where named "Belial, Archangel of Cunning" by 1

    crest #10454120 (cost=0):
        countdown(4)
        last_words:
            deal 20 damage to opponent:leader
```

**真实效果**：梦魇 7/7/6 从者。入场曲：对场上其他所有随从造成10点伤害。使用时（超奥义）：获得纹章#10454120（倒数4：谢幕曲对敌方主战者造成20点伤害）。超进化时：推进己方纹章区名为"Belial, Archangel of Cunning"的纹章倒数1回合。

**原文描述**：cost=7, atk=7, life=6；【入场曲】对战场上的其他所有随从造成10点伤害。【解放奥义】使自己获得『纹章：狡诈的堕天司·彼列』。 / 【超进化时】使自己的『纹章：狡诈的堕天司·彼列』的倒计数-1。

**结论**：通过

---

### 10461110 《英雄幻视·托路》

**PyAST**：
```
card 10461110 "英雄幻视·托路" (Follower, clan=主教, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
    engage on(any:board<Amulet> Choose(1)):
        grant_keyword drain to $self
```

**真实效果**：主教 3/2/1 从者，疾驰。起动：选择场上1个护符，使自身获得吸血。

**原文描述**：cost=3, atk=2, life=1；【疾驰】 / 自己【启动】护符时，本随从获得【虹吸】。

**结论**：错误：原文为“自己【启动】护符时”，PyAST 写成了 any:board<Amulet>，包含了对手的护符

---

### 10461120 《克己复礼的修女·拉姆蕾达》

**PyAST**：
```
card 10461120 "克己复礼的修女·拉姆蕾达" (Follower, clan=主教, cost=2, atk=1, life=4, rarity=1):
    turn_end turn=Self if is Evolved:
        deal 2 damage to any:board<Follower> All
    evolve:
        grant_keyword cannot_attack to $self [dur=ThisTurn]
```

**真实效果**：主教 2/1/4 从者。己方回合结束时（若已进化）：对场上所有随从造成2点伤害。进化时：自身获得无法攻击（本回合）。

**原文描述**：cost=2, atk=1, life=4；自己的回合结束时，若本随从为进化后，则对战场上的所有随从造成2点伤害。 / 【进化时】回合结束前，本随从获得「无法攻击随从或主战者」。

**结论**：通过

---

### 10461210 《莉莉艾的鼓舞》

**PyAST**：
```
card 10461210 "莉莉艾的鼓舞" (Amulet, clan=主教, cost=0, rarity=1):
    engage [engage(2)]:
        destroy $self
        select self:board<Follower> Choose(1)
        transform $selected into #10461210
        draw 1
```

**真实效果**：主教 0费护符。起动[费用2]：破坏自身，选择己方场上1个随从变身为#10461210，抽1张牌。

**原文描述**：cost=0, atk=0, life=0；费用2【启动】破坏本卡牌。选择自己的战场上的1个随从，使其变身为『莉莉艾的鼓舞』。抽取1张卡牌。

**结论**：通过

---

### 10462110 《沙神的巫女·莎拉》

**PyAST**：
```
card 10462110 "沙神的巫女·莎拉" (Follower, clan=主教, cost=4, atk=4, life=5, rarity=2):
    keywords: [ward]
    fanfare [enhance(6)]:
        if ctr:pp_at_play >= 6:
            buff $self +0/+10
    evolve:
        select opponent:board<Follower> Choose(1) where is Damaged
        destroy $selected
```

**真实效果**：主教 4/4/5 从者，守护。入场曲[增效6]：若使用时PP>=6，自身获得+0/+10。进化时：选择1个受伤的敌方随从破坏。

**原文描述**：cost=4, atk=4, life=5；【爆能强化_6】本随从+0/+10。 / 【守护】 / 【进化时】选择对手的战场上的1个受伤的随从，破坏该随从。

**结论**：通过

---

### 10462120 《赞恩教僧侣·索菲娅》

**PyAST**：
```
card 10462120 "赞恩教僧侣·索菲娅" (Follower, clan=主教, cost=4, atk=3, life=5, rarity=2):
    fanfare:
        move self:deck<Follower> Random(1) where (has clan 主教 and prop:Cost <= 2) to Board
    super_evolve:
        grant_keyword barrier to self:board<Follower> other All
```

**真实效果**：主教 4/3/5 从者。入场曲：从牌库随机将1张费用<=2的主教随从移至战场。超进化时：使己方场上其他所有随从获得屏障。

**原文描述**：cost=4, atk=3, life=5；【入场曲】召唤随机1个自己的牌组中费用为2或以下的主教·随从。 / 【超进化时】使自己的战场上的其他所有随从获得【屏障】。

**结论**：通过

---

### 10462210 《骑驰天空之艇》

**PyAST**：
```
card 10462210 "骑驰天空之艇" (Amulet, clan=主教, cost=4, rarity=2):
    engage zone=Hand on(any:board<Amulet> Choose(1)):
        modify_cost $self by -1
    engage [engage(0)]:
        destroy $self
        select self:board<Follower> Choose(1) where not is Evolved
        evolve $selected
```

**真实效果**：主教 4费护符。在手牌中：当场上护符被起动时，自身费用-1。起动[费用0]：破坏自身，选择己方场上1个未进化的随从使其进化。

**原文描述**：cost=4, atk=0, life=0；在手牌中发动。自己【启动】护符时，使本卡牌的费用-1。 / 【启动】破坏本卡牌。选择自己的战场上的1个进化前的随从，使其进化。

**结论**：错误：原文为“自己【启动】护符时”，PyAST 写成了 any:board<Amulet>，包含了对手的护符

---

### 10463110 《魔杖傍身的外科医生·缇可》

**PyAST**：
```
card 10463110 "魔杖傍身的外科医生·缇可" (Follower, clan=主教, cost=1, atk=0, life=4, rarity=3):
    engage on(any:board<Amulet> Choose(1)):
        restore 1 life to self:leader
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```

**真实效果**：主教 1/0/4 从者。当场上护符被起动时：使己方主战者回复1点生命。进化时：选择1个敌方随从造成3点伤害。

**原文描述**：cost=1, atk=0, life=4；自己【启动】护符时，回复自己的主战者1点生命值。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。

**结论**：错误：原文为“自己【启动】护符时”，PyAST 写成了 any:board<Amulet>，包含了对手的护符

---

### 10463210 《蕾·菲耶的宝石》

**PyAST**：
```
card 10463210 "蕾·菲耶的宝石" (Amulet, clan=主教, cost=3, rarity=3):
    engage [engage(0)]:
        destroy $self
        modes Choose(pick=1):
            option 1:
                destroy opponent:board<Follower> Random(1)
            option 2:
                draw 2
```

**真实效果**：主教 3费护符。起动[费用0]：破坏自身，模式二选一：1) 随机破坏1个敌方随从；2) 抽2张牌。

**原文描述**：cost=3, atk=0, life=0；【启动】破坏本卡牌。【模式】选择1个能力发动。 / （1）破坏对手的战场上的随机1个随从。 / （2）抽取2张卡牌。

**结论**：通过

---

### 10464110 《土之法则·伽莱翁》

**PyAST**：
```
card 10464110 "土之法则·伽莱翁" (Follower, clan=主教, cost=3, atk=5, life=5, rarity=4):
    keywords: [ward, cannot_attack]
    turn_end turn=Self if ctr:sep >= 1:
        evolve self:board<Follower> Random(1) where (not is Evolved and not is AttackedThisTurn)
```

**真实效果**：主教 3/5/5 从者，守护、无法攻击。己方回合结束时：若SEP>=1，随机使己方场上1个未进化且本回合未攻击的随从进化。

**原文描述**：cost=3, atk=5, life=5；【守护】 / 无法攻击随从或主战者。 / 自己的回合结束时，若为超进化已解禁的回合，则使自己的战场上的随机1个「本回合中没有进行过攻击的进化前的随从」进化。

**结论**：错误：条件为“若为超进化已解禁的回合”，PyAST 写成了 ctr:sep >= 1（当前超进化点>=1），若超进化点已用完则无法触发

---

### 10464120 《威严的星晶骑士·薇拉》

**PyAST**：
```
card 10464120 "威严的星晶骑士·薇拉" (Follower, clan=主教, cost=8, atk=6, life=8, rarity=4):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(2)
        banish $selected
    on_play if super_skybound_art:
        super_evolve $self
    aura:
        grant_keyword damage_cap(3) to $self
```

**真实效果**：主教 8/6/8 从者，守护。入场曲：选择2个敌方随从使其消失。使用时（超奥义）：自身超进化。光环：自身获得伤害上限3。

**原文描述**：cost=8, atk=6, life=8；【入场曲】选择对手的战场上的2个随从，使其消失。【解放奥义】本随从超进化。 / 【守护】 / 受到的4点或以上的伤害变为3点。

**结论**：通过

---

### 10471110 《夜王再起·翔》

**PyAST**：
```
card 10471110 "夜王再起·翔" (Follower, clan=超越者, cost=3, atk=2, life=1, rarity=1):
    keywords: [storm]
    fanfare if ctr:sep >= 1:
        grant_keyword barrier to $self
```

**真实效果**：超越者 3/2/1 从者，疾驰。入场曲：若SEP>=1，自身获得屏障。

**原文描述**：cost=3, atk=2, life=1；【入场曲】若为超进化已解禁的回合，则本随从获得【屏障】。 / 【疾驰】

**结论**：错误：条件为“若为超进化已解禁的回合”，PyAST 写成了 ctr:sep >= 1（当前超进化点>=1），若超进化点已用完则无法触发

---

### 10471120 《爆燃老大·翼》

**PyAST**：
```
card 10471120 "爆燃老大·翼" (Follower, clan=超越者, cost=2, atk=3, life=1, rarity=1):
    keywords: [rush]
    fanfare:
        counter skybound_gauge on self:hand All by 1
```

**真实效果**：超越者 2/3/1 从者，突进。入场曲：使己方手牌中所有卡牌的奥义槽+1。

**原文描述**：cost=2, atk=3, life=1；【入场曲】使自己的所有手牌的奥义槽+1。 / 【突进】

**结论**：通过

---

### 10471130 《报恩工匠·艾萨克》

**PyAST**：
```
card 10471130 "报恩工匠·艾萨克" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=1):
    last_words:
        add_to_hand 1 #90072110
```

**真实效果**：超越者 2/2/2 从者。谢幕曲：将1张#90072110加入手牌。

**原文描述**：cost=2, atk=2, life=2；【谢幕曲】将1张『攻击创造物』加入手牌。

**结论**：通过

---

### 10472110 《轰雷闪狼·尤斯提斯》

**PyAST**：
```
card 10472110 "轰雷闪狼·尤斯提斯" (Follower, clan=超越者, cost=5, atk=5, life=4, rarity=2):
    fanfare if skybound_art:
        select self:board<Follower> other Choose(1) where not is Evolved
        evolve $selected
        evolve $self
    clash:
        deal 3 damage to $opposing
```

**真实效果**：超越者 5/5/4 从者。入场曲（奥义）：选择己方场上其他1个未进化的随从使其进化，并使自身进化。交战时：对交战的敌方随从造成3点伤害。

**原文描述**：cost=5, atk=5, life=4；【入场曲】【奥义】选择自己的战场上的1个进化前的其他随从，该随从和本随从进化。 / 【交战时】对交战对手造成3点伤害。

**结论**：通过

---

### 10472120 《严厉的教官·伊尔莎》

**PyAST**：
```
card 10472120 "严厉的教官·伊尔莎" (Follower, clan=超越者, cost=7, atk=7, life=6, rarity=2):
    fanfare:
        modes Choose(pick=1):
            option 1:
                repeat 3 times:
                    deal 4 damage to opponent:board<Follower> Random(1)
            option 2:
                deal 4 damage to opponent:leader
```

**真实效果**：超越者 7/7/6 从者。入场曲：模式二选一：1) 重复3次：随机对1个敌方随从造成4点伤害；2) 对敌方主战者造成4点伤害。

**原文描述**：cost=7, atk=7, life=6；【入场曲】【模式】选择1个能力发动。 / （1）发动3次「对对手的战场上的随机1个随从造成4点伤害」。 / （2）对对手的主战者造成4点伤害。

**结论**：通过

---

### 10472310 《身无长物唯有石》

**PyAST**：
```
card 10472310 "身无长物唯有石" (Spell, clan=超越者, cost=3, rarity=2):
    on_play:
        repeat 6 times:
            deal 1 damage to opponent:board<Follower> Random(1)
```

**真实效果**：超越者 3费法术。使用时：重复6次：随机对1个敌方随从造成1点伤害。

**原文描述**：cost=3, atk=0, life=0；发动6次「对对手的战场上的随机1个随从造成1点伤害」。

**结论**：通过

---

### 10473110 《向往天空的回归者·卡西乌斯》

**PyAST**：
```
card 10473110 "向往天空的回归者·卡西乌斯" (Follower, clan=超越者, cost=5, atk=3, life=2, rarity=3):
    fanfare:
        select self:hand<Follower> Choose(1) where has trait 创造物
        deal prop:Attack($selected) damage to opponent:board<Follower> All
    last_words:
        add_to_hand 1 #90072120
```

**真实效果**：超越者 5/3/2 从者。入场曲：选择手牌中1张创造物随从，对所有敌方随从造成等同于该随从攻击力的伤害。谢幕曲：将1张#90072120加入手牌。

**原文描述**：cost=5, atk=3, life=2；【入场曲】选择自己的手牌中的1张创造物·随从，对对手的战场上的所有随从造成X点伤害。X为选择的随从的攻击力。 / 【谢幕曲】将1张『城堡创造物』加入手牌。

**结论**：通过

---

### 10473310 《混沌军势》

**PyAST**：
```
card 10473310 "混沌军势" (Spell, clan=超越者, cost=6, rarity=3):
    on_play:
        if super_skybound_art:
            deal 6 damage to opponent:board<Follower> +leader All
        else:
            deal 3 damage to opponent:board<Follower> +leader All
```

**真实效果**：超越者 6费法术。使用时：若超奥义，对敌方所有随从与主战者造成6点伤害；否则造成3点伤害。

**原文描述**：cost=6, atk=0, life=0；对对手的战场上的所有随从和对手的主战者造成3点伤害。【解放奥义】改为6点伤害。

**结论**：通过

---

### 10474110 《光之法则·龙敖》

**PyAST**：
```
card 10474110 "光之法则·龙敖" (Follower, clan=超越者, cost=5, atk=6, life=6, rarity=4):
    fanfare:
        repeat 6 times:
            deal 1 damage to opponent:board<Follower> Random(1)
        buff opponent:hand<Follower> All +1/+0
    on_play if skybound_art:
        gain_crest #10474110

    crest #10474110 (cost=0):
        countdown(2)
        strike on(opponent:board<Follower> All where has storm) if is CurrentAttackHitLeader($trigger):
            buff $trigger -3/-0 [dur=ThisTurn]
```

**真实效果**：超越者 5/6/6 从者。入场曲：重复6次：随机对1个敌方随从造成1点伤害；使敌方手牌中所有随从获得+1/+0。使用时（奥义）：获得纹章#10474110（倒数2：当具有疾驰的敌方随从攻击主战者时，使其本回合获得-3/-0）。

**原文描述**：cost=5, atk=6, life=6；【入场曲】发动6次「对对手的战场上的随机1个随从造成1点伤害」。使对手的手牌中的所有随从+1/+0。【奥义】使自己获得『纹章：光之法则·龙敖』。

**结论**：通过

---

### 10474120 《唯一王者·别西卜》

**PyAST**：
```
card 10474120 "唯一王者·别西卜" (Follower, clan=超越者, cost=9, atk=9, life=9, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(2)
        silence $selected
        deal 9 damage to $selected
        grant_keyword damage_taken_bonus(1) to opponent:leader
```

**真实效果**：超越者 9/9/9 从者。入场曲：选择2个敌方随从使其沉默并造成9点伤害，使敌方主战者获得受到伤害+1。

**原文描述**：cost=9, atk=9, life=9；【入场曲】选择对手的战场上的2个随从，使其失去所有能力，对其造成9点伤害。使对手的主战者获得「受到的伤害+1」。

**结论**：通过

---

