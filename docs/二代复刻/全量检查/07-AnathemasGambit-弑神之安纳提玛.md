# Anathema's Gambit（弑神之安纳提玛）· 全量检查

> 进度：77 / 77（已完成，通过 71 / 错误 6 / 悬置 0）

---

### 10701110 《纯真孩童》
**PyAST**
```
card 10701110 "纯真孩童" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    evolve:
        tutor self:deck Random(1) where has clan 中立
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 2/2 | 【进化时】抽取1张中立·卡牌。
**结论**
通过

---

### 10701310 《颓废之泪》
**PyAST**
```
card 10701310 "颓废之泪" (Spell, clan=中立, cost=4, rarity=1):
    on_play:
        select opponent:board Choose(1)
        banish $selected
```
**真实效果**
已逐卡阅读 PyAST（中立 4费）。
**原文描述**
4费 0/0 | 选择对手的战场上的1张卡牌，使其消失。
**结论**
通过

---

### 10702110 《神话记者》
**PyAST**
```
card 10702110 "神话记者" (Follower, clan=中立, cost=3, atk=3, life=2, rarity=2):
    last_words:
        draw 1
    super_evolve:
        summon 2 #10702110
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
3费 3/2 | 【谢幕曲】抽取1张卡牌。 / 【超进化时】召唤2个『神话记者』。
**结论**
通过

---

### 10703110 《享乐的上级市民》
**PyAST**
```
card 10703110 "享乐的上级市民" (Follower, clan=中立, cost=3, atk=1, life=1, rarity=3):
    fanfare:
        select self:hand Choose(1)
        move $selected to Cemetery
        deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
3费 1/1 | 【入场曲】选择自己的1张手牌，舍弃该手牌。对对手的战场上的所有随从造成2点伤害。
**结论**
通过

---

### 10703210 《巴别隆城》
**PyAST**
```
card 10703210 "巴别隆城" (Amulet, clan=中立, cost=1, rarity=3):
    countdown(1)
    turn_end turn=Self:
        modes Sequence(pick=1):
            option 1:
                deal 2 damage to opponent:board<Follower> Random(1)
            option 2:
                restore 2 life to self:leader
            option 3:
                deal 2 damage to opponent:leader
                destroy $self
    engage [engage(1)]:
        select self:hand Choose(1)
        move $selected to Cemetery
        delay_countdown $self by 1
```
**真实效果**
已逐卡阅读 PyAST（中立 1费）。
**原文描述**
1费 0/0 | 【吟唱_1】 / 自己的回合结束时，按顺序发动以下1个能力。 / （1）对对手的战场上的随机1个随从造成2点伤害。 / （2）回复自己的主战者2点生命值。 / （3）对对手的主战者造成2点伤害。破坏本卡牌。 / 费用1【启动】选择自己的1张手牌，舍弃该手牌。本护符的倒计数+1。
**结论**
通过

---

### 10704110 《特殊目标·海雷姆哈妮》
**PyAST**
```
card 10704110 "特殊目标·海雷姆哈妮" (Follower, clan=中立, cost=6, atk=1, life=4, rarity=4):
    strike if not is CurrentAttackHitLeader:
        grant_keyword barrier to $self
        grant_keyword cannot_attack to $opposing
        grant_ability to $opposing:
            turn_end turn=Self:
                banish $self
    last_words:
        gain_crest #10704110

    crest #10704110 (cost=0):
        countdown(2)
        last_words:
            summon 1 #10704110
            evolve $created
```
**真实效果**
已逐卡阅读 PyAST（中立 6费）。
**原文描述**
6费 1/4 | 【攻击时】若攻击随从，则本随从获得【屏障】。使交战对手获得「无法攻击随从或主战者」和「自己的回合结束时，使本随从消失」。 / 【谢幕曲】使自己获得『纹章：特殊目标·海雷姆哈妮』。
**结论**
通过

---

### 10704120 《巴别隆市长·埃尔塔罗》
**PyAST**
```
card 10704120 "巴别隆市长·埃尔塔罗" (Follower, clan=中立, cost=3, atk=0, life=3, rarity=4):
    keywords: [ambush]
    turn_end turn=Self:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（中立 3费）。
**原文描述**
3费 0/3 | 【潜行】 / 自己的回合结束时，抽取1张卡牌。
**结论**
通过

---

### 10711110 《巨型熊》
**PyAST**
```
card 10711110 "巨型熊" (Follower, clan=精灵, cost=8, atk=6, life=6, rarity=1):
    keywords: [rush, ward]
    fanfare:
        spawn_exact_copy 1 of $self to Board
    aura:
        grant_keyword damage_cap(3) to $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 8费）。
**原文描述**
8费 6/6 | 【入场曲】召唤1个本随从的复制随从。 / 【突进】 / 【守护】 / 受到的4点或以上的伤害变为3点。
**结论**
通过

---

### 10711120 《精灵陷阱师》
**PyAST**
```
card 10711120 "精灵陷阱师" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        add_to_hand 2 #90011110
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 1/1 | 【入场曲】选择自己的1张手牌，使其返回牌组。将2张『妖精』加入手牌。
**结论**
通过

---

### 10711310 《人格切换》
**PyAST**
```
card 10711310 "人格切换" (Spell, clan=精灵, cost=1, rarity=1):
    traits: [安纳提玛]
    on_play:
        select self:hand Choose(2)
        return_to_deck $selected
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 0/0 | 选择自己的2张手牌，使其返回牌组。抽取2张卡牌。
**结论**
通过

---

### 10712110 《绿风细剑师》
**PyAST**
```
card 10712110 "绿风细剑师" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare [combo(3)]:
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 2/2 | 【入场曲】【连击_3】本随从获得【疾驰】。
**结论**
通过

---

### 10712120 《弓兵指挥者》
**PyAST**
```
card 10712120 "弓兵指挥者" (Follower, clan=精灵, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        counter combo by 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 5费）。
**原文描述**
5费 4/4 | 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。使自己的【连击】+1。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10712310 《忧虑缩小》
**PyAST**
```
card 10712310 "忧虑缩小" (Spell, clan=精灵, cost=1, rarity=2):
    traits: [安纳提玛]
    on_play:
        restore 1 life to self:leader
        if ctr:combo >= 3:
            gain_crest #10712310

    crest #10712310 (cost=0):
        countdown(1)
        last_words:
            add_to_hand 1 #10713310
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 0/0 | 回复自己的主战者1点生命值。【连击_3】使自己获得『纹章：忧虑缩小』。
**结论**
通过

---

### 10713110 《冰箭射手》
**PyAST**
```
card 10713110 "冰箭射手" (Follower, clan=精灵, cost=3, atk=3, life=1, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal prop:Attack damage to $selected
    turn_end turn=Self [combo(3)]:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 3/1 | 【入场曲】选择对手的战场上的1个随从，对其造成X点伤害。X为本随从的攻击力。 / 自己的回合结束时，【连击_3】抽取1张卡牌。
**结论**
通过

---

### 10713310 《恶意扩大》
**PyAST**
```
card 10713310 "恶意扩大" (Spell, clan=精灵, cost=1, rarity=3):
    traits: [安纳提玛]
    on_play:
        deal 2 damage to opponent:board<Follower> Random(1)
        if ctr:combo >= 3:
            gain_crest #10713310

    crest #10713310 (cost=0):
        countdown(1)
        last_words:
            add_to_hand 1 #10712310
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 0/0 | 对对手的战场上的随机1个随从造成2点伤害。【连击_3】使自己获得『纹章：恶意扩大』。
**结论**
通过

---

### 10714110 《操量的安纳提玛·达斯特迪兹》
**PyAST**
```
card 10714110 "操量的安纳提玛·达斯特迪兹" (Follower, clan=精灵, cost=4, atk=3, life=3, rarity=4):
    traits: [安纳提玛]
    fanfare:
        select opponent:board<Follower> Choose(1)
        buff $selected -0/-prop:Attack
        counter combo by 1
    evolve:
        gain_crest #10714110

    crest #10714110 (cost=0):
        countdown(3)
        turn_end turn=Self [combo(3)]:
            buff self:deck<Follower> All +1/+1
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
4费 3/3 | 【入场曲】选择对手的战场上的1个随从，使其-0/-X。X为本随从的攻击力。使自己的【连击】+1。 / 【进化时】使自己获得『纹章：操量的安纳提玛·达斯特迪兹』。
**结论**
通过

---

### 10714120 《冰界鹿王》
**PyAST**
```
card 10714120 "冰界鹿王" (Follower, clan=精灵, cost=6, atk=5, life=5, rarity=4):
    fanfare:
        add_to_hand 2 #90011310
    turn_end turn=Self:
        deal prop:Attack damage to opponent:board<Follower> All split
    super_evolve:
        gain_crest #10714120

    crest #10714120 (cost=0):
        countdown(3)
        turn_end turn=Self [combo(3)]:
            add_to_hand 1 #90011310
```
**真实效果**
已逐卡阅读 PyAST（精灵 6费）。
**原文描述**
6费 5/5 | 【入场曲】将2张『森林的奥秘』加入手牌。 / 自己的回合结束时，对对手的战场上的所有随从分配X点伤害。X为本随从的攻击力。 / 【超进化时】使自己获得『纹章：冰界鹿王』。
**结论**
通过

---

### 10721110 《曲行工兵》
**PyAST**
```
card 10721110 "曲行工兵" (Follower, clan=皇家护卫, cost=3, atk=2, life=2, rarity=1):
    on_super_evolve zone=Hand on(self:board<Follower> All):
        set_cost $self to 1
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 2/2 | 在手牌中发动。自己的随从超进化时，使本卡牌的费用变为1。 / 【入场曲】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10721120 《传调联络兵》
**PyAST**
```
card 10721120 "传调联络兵" (Follower, clan=皇家护卫, cost=3, atk=2, life=3, rarity=1):
    fanfare:
        summon 1 #90021110
        add_to_hand 1 #90021120
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 2/3 | 【入场曲】召唤1个『骑士』。将1张『铁甲骑士』加入手牌。
**结论**
通过

---

### 10721310 《敌我的调律》
**PyAST**
```
card 10721310 "敌我的调律" (Spell, clan=皇家护卫, cost=1, rarity=1):
    traits: [安纳提玛]
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        if ctr:match_play >= 10:
            grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费）。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从，对其造成3点伤害。【协作_10】对手的回合结束前，使其获得「无法攻击随从或主战者」。
**结论**
错误：原文为「协作 10」（`ctr:rally >= 10`），PyAST 误写为 `ctr:match_play >= 10`。

---

### 10722110 《听略谍报兵》
**PyAST**
```
card 10722110 "听略谍报兵" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=2):
    last_words:
        summon 1 #90021110
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 2/1 | 【谢幕曲】召唤1个『骑士』。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10722120 《斩奏医护兵》
**PyAST**
```
card 10722120 "斩奏医护兵" (Follower, clan=皇家护卫, cost=5, atk=2, life=3, rarity=2):
    fanfare:
        draw 2
        summon 2 #90021110
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 2/3 | 【入场曲】抽取2张卡牌。召唤2个『骑士』。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10722310 《无音的包围》
**PyAST**
```
card 10722310 "无音的包围" (Spell, clan=皇家护卫, cost=1, rarity=2):
    traits: [安纳提玛]
    on_play:
        if ctr:match_play >= 10:
            add_to_hand 2 #90021120
            grant_keyword rush to $created
        else:
            add_to_hand 1 #90021120
            grant_keyword rush to $created
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费）。
**原文描述**
1费 0/0 | 将1张『铁甲骑士』加入手牌，使其获得【突进】。【协作_10】改为2张。
**结论**
错误：原文为「协作 10」（`ctr:rally >= 10`），PyAST 误写为 `ctr:match_play >= 10`。

---

### 10723110 《响爪分队长》
**PyAST**
```
card 10723110 "响爪分队长" (Follower, clan=皇家护卫, cost=5, atk=3, life=2, rarity=3):
    fanfare:
        summon 3 #90021110
        modes Choose(pick=1):
            option 1:
                buff self:board<Follower> other All +1/+0
                grant_keyword rush to self:board<Follower> other All
            option 2:
                buff self:board<Follower> other All +0/+1
                grant_keyword ward to self:board<Follower> other All
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 3/2 | 【入场曲】召唤3个『骑士』。【模式】选择1个能力发动。 / （1）使自己的战场上的其他所有随从+1/+0且获得【突进】。 / （2）使自己的战场上的其他所有随从+0/+1且获得【守护】。
**结论**
通过

---

### 10723310 《带来静寂的拔刀》
**PyAST**
```
card 10723310 "带来静寂的拔刀" (Spell, clan=皇家护卫, cost=3, rarity=3):
    traits: [安纳提玛]
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
        if ctr:match_play >= 10:
            deal count(self:board<Follower> All) damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 0/0 | 选择对手的战场上的1个随从，对其造成6点伤害。【协作_10】对对手的战场上的所有随从造成X点伤害。X为自己的战场上的随从的张数。
**结论**
错误：原文为「协作 10」（`ctr:rally >= 10`），PyAST 误写为 `ctr:match_play >= 10`。

---

### 10724110 《统音的安纳提玛·吉尔达利娅》
**PyAST**
```
card 10724110 "统音的安纳提玛·吉尔达利娅" (Follower, clan=皇家护卫, cost=4, atk=4, life=4, rarity=4):
    traits: [安纳提玛]
    fanfare [rally(20)]:
        gain_crest #10724110
        evolve $self
    on_enter turn=Self on(self:board<Follower> other All):
        grant_keyword rush to $trigger
    on_evolve on($self):
        summon 2 #90021120

    crest #10724110 (cost=0):
        countdown(1)
        on_enter turn=Self on(self:board<Follower> All):
            deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 4/4 | 【入场曲】【协作_20】使自己获得『纹章：统音的安纳提玛·吉尔达利娅』。本随从进化。 / 自己的其他随从进入战场时，若为自己的回合，则使其获得【突进】。 / 本随从进化时，召唤2个『铁甲骑士』。
**结论**
通过

---

### 10724120 《宽严的音帅·塞扎尔》
**PyAST**
```
card 10724120 "宽严的音帅·塞扎尔" (Follower, clan=皇家护卫, cost=7, atk=5, life=7, rarity=4):
    keywords: [ward]
    fanfare:
        summon 2 #90021120
        buff self:board<Follower> other All where has clan 皇家护卫 +1/+3
        grant_keyword ward to self:board<Follower> other All where has clan 皇家护卫
    super_evolve:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 7费）。
**原文描述**
7费 5/7 | 【入场曲】召唤2个『铁甲骑士』。使自己的战场上的其他所有皇家护卫·随从+1/+3且获得【守护】。 / 【守护】 / 【超进化时】选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10731110 《小巧捕食者》
**PyAST**
```
card 10731110 "小巧捕食者" (Follower, clan=巫师, cost=4, atk=2, life=6, rarity=1):
    keywords: [ward]
    fanfare [earth_rite(1)]:
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 2/6 | 【入场曲】【土之秘术_1】本随从进化。 / 【守护】
**结论**
通过

---

### 10731120 《小型怪兽》
**PyAST**
```
card 10731120 "小型怪兽" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
        gain_earth_sigil 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 2/2 | 【入场曲】选择对手的战场上的1个随从，对其造成1点伤害。使自己的战场上的土之印+1。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10731310 《召唤仆从》
**PyAST**
```
card 10731310 "召唤仆从" (Spell, clan=巫师, cost=4, rarity=1):
    traits: [安纳提玛]
    on_earth_rite zone=Hand:
        modify_cost $self by -1
    on_play:
        draw 2
        gain_earth_sigil 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 0/0 | 在手牌中发动。自己发动【土之秘术】时，使本卡牌的费用-1。 / 抽取2张卡牌。使自己的战场上的土之印+1。
**结论**
通过

---

### 10732110 《迷人怪兽》
**PyAST**
```
card 10732110 "迷人怪兽" (Follower, clan=巫师, cost=3, atk=4, life=2, rarity=2):
    keywords: [rush]
    last_words:
        gain_earth_sigil 2
    super_evolve [earth_rite(2)]:
        summon 2 #10732110
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 4/2 | 【突进】 / 【谢幕曲】使自己的战场上的土之印+2。 / 【超进化时】【土之秘术_2】召唤2个『迷人怪兽』。
**结论**
通过

---

### 10732120 《甜蜜猎食者》
**PyAST**
```
card 10732120 "甜蜜猎食者" (Follower, clan=巫师, cost=2, atk=1, life=3, rarity=2):
    keywords: [ward]
    fanfare:
        gain_earth_sigil 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 1/3 | 【入场曲】使自己的战场上的土之印+2。 / 【守护】
**结论**
通过

---

### 10732310 《暴食的零嘴》
**PyAST**
```
card 10732310 "暴食的零嘴" (Spell, clan=巫师, cost=2, rarity=2):
    traits: [安纳提玛]
    on_play:
        modes Choose(pick=1):
            option 1:
                gain_earth_sigil 4
            option 2:
                pay earth_sigil(2):
                    deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 0/0 | 【模式】选择1个能力发动。 / （1）使自己的战场上的土之印+4。 / （2）【土之秘术_2】对对手的战场上的所有随从造成2点伤害。
**结论**
通过

---

### 10733110 《甜美存在》
**PyAST**
```
card 10733110 "甜美存在" (Follower, clan=巫师, cost=5, atk=3, life=3, rarity=3):
    fanfare [earth_rite(1)]:
        modes Choose(pick=1):
            option 1:
                deal 3 damage to opponent:board<Follower> All
            option 2:
                draw 2
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 3/3 | 【入场曲】【土之秘术_1】【模式】选择1个能力发动。 / （1）对对手的战场上的所有随从造成3点伤害。 / （2）抽取2张卡牌。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10733310 《饕餮魔咒》
**PyAST**
```
card 10733310 "饕餮魔咒" (Spell, clan=巫师, cost=4, rarity=3):
    traits: [安纳提玛]
    on_earth_rite zone=Hand:
        modify_cost $self by -1
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        gain_earth_sigil 2
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 0/0 | 在手牌中发动。自己发动【土之秘术】时，使本卡牌的费用-1。 / 选择对手的战场上的1个随从，破坏该随从。使自己的战场上的土之印+2。
**结论**
通过

---

### 10734110 《万食的安纳提玛·拉拉安瑟姆》
**PyAST**
```
card 10734110 "万食的安纳提玛·拉拉安瑟姆" (Follower, clan=巫师, cost=7, atk=4, life=4, rarity=4):
    traits: [安纳提玛]
    keywords: [aura]
    fanfare [earth_rite(1)]:
        gain_crest #10734110
    evolve [earth_rite(1)]:
        select opponent:board<Follower> Choose(1)
        destroy $selected

    crest #10734110 (cost=0):
        countdown(1)
        turn_end turn=Opponent:
            summon 1 #10734110
            evolve $created
```
**真实效果**
已逐卡阅读 PyAST（巫师 7费）。
**原文描述**
7费 4/4 | 【入场曲】【土之秘术_1】使自己获得『纹章：万食的安纳提玛·拉拉安瑟姆』。 / 【灵气】 / 【进化时】【土之秘术_1】选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 10734120 《可爱杰作》
**PyAST**
```
card 10734120 "可爱杰作" (Follower, clan=巫师, cost=8, atk=4, life=8, rarity=4):
    keywords: [ward]
    fanfare:
        deal 6 damage to opponent:board<Follower> All
    last_words [earth_rite(2)]:
        deal 3 damage to opponent:leader
    super_evolve:
        summon 1 #10734120
```
**真实效果**
已逐卡阅读 PyAST（巫师 8费）。
**原文描述**
8费 4/8 | 【入场曲】对对手的战场上的所有随从造成6点伤害。 / 【守护】 / 【谢幕曲】【土之秘术_2】对对手的主战者造成3点伤害。 / 【超进化时】召唤1个『可爱杰作』。
**结论**
通过

---

### 10741110 《宣扬的龙人》
**PyAST**
```
card 10741110 "宣扬的龙人" (Follower, clan=龙族, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            summon 2 #10741110
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 2/1 | 【爆能强化_4】召唤2个『宣扬的龙人』。 / 【突进】
**结论**
通过

---

### 10741120 《载运飞龙》
**PyAST**
```
card 10741120 "载运飞龙" (Follower, clan=龙族, cost=4, atk=3, life=2, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +2/+2
    evolve:
        select self:hand<Follower> Choose(1)
        buff $selected +2/+2
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 3/2 | 【入场曲】选择自己的战场上的1个其他随从，使其+2/+2。 / 【进化时】选择自己的手牌中的1张随从，使其+2/+2。
**结论**
通过

---

### 10741310 《百无聊赖的睥睨》
**PyAST**
```
card 10741310 "百无聊赖的睥睨" (Spell, clan=龙族, cost=4, rarity=1):
    traits: [安纳提玛]
    on_play:
        gain_max_pp 1
        transform card:#10741310@self:hand All into #10742310
        transform card:#10741310@self:deck All into #10742310
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费）。
**原文描述**
4费 0/0 | 使自己的能量点最大值+1。使自己的手牌和自己的牌组中的所有『百无聊赖的睥睨』变身为『焦龙的午睡』。
**结论**
通过

---

### 10742110 《豪龙守门人》
**PyAST**
```
card 10742110 "豪龙守门人" (Follower, clan=龙族, cost=7, atk=10, life=10, rarity=2):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 10/10 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。 / 【守护】
**结论**
通过

---

### 10742120 《龙族侍者》
**PyAST**
```
card 10742120 "龙族侍者" (Follower, clan=龙族, cost=2, atk=1, life=3, rarity=2):
    fanfare if ctr:max_pp >= 10:
        evolve $self
    turn_end turn=Self:
        if is Evolved:
            restore 2 life to self:leader
        else:
            restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 1/3 | 【入场曲】若自己的能量点最大值为10，则本随从进化。 / 自己的回合结束时，回复自己的主战者1点生命值。若本随从为进化后，则改为回复2点。
**结论**
通过

---

### 10742310 《焦龙的午睡》
**PyAST**
```
card 10742310 "焦龙的午睡" (Spell, clan=龙族, cost=3, rarity=2):
    traits: [安纳提玛]
    on_play:
        restore 3 life to self:leader
        if overflow:
            draw 1
```
**真实效果**
已逐卡阅读 PyAST（龙族 3费）。
**原文描述**
3费 0/0 | 回复自己的主战者3点生命值。若为【觉醒】，则抽取1张卡牌。
**结论**
通过

---

### 10743110 《龙人先驱者》
**PyAST**
```
card 10743110 "龙人先驱者" (Follower, clan=龙族, cost=5, atk=2, life=3, rarity=3):
    on_play:
        destroy opponent:board<Follower> sort=Attack-desc Random(1)
    fanfare:
        modes Choose(pick=1):
            option 1:
                evolve $self
            option 2:
                grant_keyword ambush to $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 5费）。
**原文描述**
5费 2/3 | 【入场曲】【模式】选择1个能力发动。破坏对手的战场上的随机1个攻击力最大的随从。 / （1）本随从进化。 / （2）本随从获得【潜行】。
**结论**
通过

---

### 10743310 《黑炎的奔流》
**PyAST**
```
card 10743310 "黑炎的奔流" (Spell, clan=龙族, cost=7, rarity=3):
    traits: [安纳提玛]
    on_play:
        deal 5 damage to opponent:board<Follower> All
        deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 0/0 | 对对手的战场上的所有随从造成5点伤害。对对手的主战者造成3点伤害。
**结论**
通过

---

### 10744110 《焦灰的安纳提玛·班德奈特》
**PyAST**
```
card 10744110 "焦灰的安纳提玛·班德奈特" (Follower, clan=龙族, cost=9, atk=9, life=9, rarity=4):
    traits: [安纳提玛]
    fanfare:
        deal 9 damage to opponent:board<Follower> All
    super_evolve:
        gain_crest #10744110 [owner=Opponent]

    crest #10744110 (cost=0):
        turn_start turn=Self:
            deal 2 damage to self:leader
        on_healed turn=Self max=1 on(self:leader):
            deal 1 damage to $trigger
```
**真实效果**
已逐卡阅读 PyAST（龙族 9费）。
**原文描述**
9费 9/9 | 【入场曲】对对手的战场上的所有随从造成9点伤害。 / 【超进化时】使对手获得『纹章：焦灰的安纳提玛·班德奈特』。
**结论**
通过

---

### 10744120 《龙峪的古龙》
**PyAST**
```
card 10744120 "龙峪的古龙" (Follower, clan=龙族, cost=10, atk=7, life=7, rarity=4):
    keywords: [ward]
    fanfare:
        summon 1 #90041120
        gain_crest #10744120
    super_evolve:
        delay_countdown self:crestarea All where named "Dragon's Vale Elder" by 2

    crest #10744120 (cost=0):
        countdown(2)
        turn_end turn=Self:
            summon 1 #90041120
```
**真实效果**
已逐卡阅读 PyAST（龙族 10费）。
**原文描述**
10费 7/7 | 【入场曲】召唤1个『巨翼飞龙』。使自己获得『纹章：龙峪的古龙』。 / 【守护】 / 【超进化时】使自己的『纹章：龙峪的古龙』的倒计数+2。
**结论**
错误：`named "Dragon's Vale Elder"` 使用了英文名而非中文纹章名「龙峪的古龙」。

---

### 10751110 《暗夜键盘手·露露米》
**PyAST**
```
card 10751110 "暗夜键盘手·露露米" (Follower, clan=梦魇, cost=2, atk=2, life=1, rarity=1):
    keywords: [rush]
    last_words:
        add_to_hand 1 #90051120
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 2/1 | 【突进】 / 【谢幕曲】将1张『蝙蝠』加入手牌。
**结论**
通过

---

### 10751120 《恶魔鼓手·拉兹》
**PyAST**
```
card 10751120 "恶魔鼓手·拉兹" (Follower, clan=梦魇, cost=2, atk=1, life=2, rarity=1):
    last_words:
        summon 1 #90051110
    evolve:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 1/2 | 【谢幕曲】召唤1个『骸骨士兵』。 / 【进化时】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10751310 《灵魂调律》
**PyAST**
```
card 10751310 "灵魂调律" (Spell, clan=梦魇, cost=1, rarity=1):
    traits: [安纳提玛]
    on_play:
        select self:board<Follower> Choose(2)
        buff $selected +0/+1
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费）。
**原文描述**
1费 0/0 | 选择自己的战场上的2个随从，使其+0/+1。抽取1张卡牌。
**结论**
通过

---

### 10752110 《猫咪走绳师》
**PyAST**
```
card 10752110 "猫咪走绳师" (Follower, clan=梦魇, cost=5, atk=4, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        summon 1 #90051110
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（梦魇 5费）。
**原文描述**
5费 4/5 | 【入场曲】选择对手的战场上的1个随从，对其造成3点伤害。召唤1个『骸骨士兵』。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10752120 《乌鸦杂耍师》
**PyAST**
```
card 10752120 "乌鸦杂耍师" (Follower, clan=梦魇, cost=6, atk=6, life=5, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        reanimate(2) +departed
```
**真实效果**
已逐卡阅读 PyAST（梦魇 6费）。
**原文描述**
6费 6/5 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。发动【亡者召还_2】。
**结论**
通过

---

### 10752310 《讴歌青春》
**PyAST**
```
card 10752310 "讴歌青春" (Spell, clan=梦魇, cost=7, rarity=2):
    traits: [安纳提玛]
    on_play:
        summon 1 #90051130
        summon 1 #90051120
        summon 1 #90051110
        evolve $created
```
**真实效果**
已逐卡阅读 PyAST（梦魇 7费）。
**原文描述**
7费 0/0 | 召唤1个『怨灵』和1个『蝙蝠』和1个『骸骨士兵』，使其进化。
**结论**
错误：原文为使召唤的 3 个随从全部进化，PyAST 仅 `evolve $created`（只进化最后一个）。

---

### 10753110 《骸骨驯兽师》
**PyAST**
```
card 10753110 "骸骨驯兽师" (Follower, clan=梦魇, cost=7, atk=3, life=4, rarity=3):
    fanfare:
        summon 1 #90051140
        summon 1 #90051110
    on_enter on(self:board<Follower> All where has trait 亡者):
        grant_keyword storm to $trigger
    super_evolve:
        select self:board<Follower> other Choose(1)
        if is selected:
            destroy $selected
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（梦魇 7费）。
**原文描述**
7费 3/4 | 【入场曲】召唤1个『腐臭的僵尸』和1个『骸骨士兵』。 / 自己的亡者·随从进入战场时，使其获得【疾驰】。 / 【超进化时】选择自己的战场上的1个其他随从，若成功选择，则破坏该随从。破坏对手的战场上的随机1个随从。
**结论**
通过

---

### 10753310 《夜之歌的演唱会》
**PyAST**
```
card 10753310 "夜之歌的演唱会" (Spell, clan=梦魇, cost=3, rarity=3):
    traits: [安纳提玛]
    on_play:
        deal 6 damage to opponent:board<Follower> All split
        pay shadow(6):
            deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费）。
**原文描述**
3费 0/0 | 对对手的战场上的所有随从分配6点伤害。【唤灵_6】对对手的主战者造成2点伤害。
**结论**
通过

---

### 10754110 《傍死的安纳提玛·徒姬》
**PyAST**
```
card 10754110 "傍死的安纳提玛·徒姬" (Follower, clan=梦魇, cost=6, atk=5, life=4, rarity=4):
    traits: [安纳提玛]
    fanfare:
        move self:deck<Follower> distinct Random(2) where (has clan 梦魇 and prop:Cost <= 2) to Board
    on_enter on(self:board<Follower> other All where has clan 梦魇):
        grant_keyword rush to $trigger
    super_evolve:
        buff self:board<Follower> other All where has clan 梦魇 +2/+2
```
**真实效果**
已逐卡阅读 PyAST（梦魇 6费）。
**原文描述**
6费 5/4 | 【入场曲】召唤随机2种自己的牌组中费用为2或以下的梦魇·随从。 / 自己的其他梦魇·随从进入战场时，使其获得【突进】。 / 【超进化时】使自己的战场上的其他所有梦魇·随从+2/+2。
**结论**
通过

---

### 10754120 《死亡主持人·马克米朗》
**PyAST**
```
card 10754120 "死亡主持人·马克米朗" (Follower, clan=梦魇, cost=9, atk=4, life=4, rarity=4):
    fanfare [necromancy(10)]:
        summon 3 #90051140
    on_enter turn=Self on(self:board<Follower> All where has trait 亡者):
        buff $trigger +1/+0
        grant_keyword rush to $trigger
        grant_keyword ward to $trigger
        deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 9费）。
**原文描述**
9费 4/4 | 【入场曲】【唤灵_10】召唤3个『腐臭的僵尸』。 / 自己的亡者·随从进入战场时，若为自己的回合，则使其+1/+0且获得【突进】和【守护】。对对手的主战者造成1点伤害。
**结论**
通过

---

### 10761110 《营利支援者》
**PyAST**
```
card 10761110 "营利支援者" (Follower, clan=主教, cost=4, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare if count(self:board<Amulet> All) >= 3:
        summon 1 #10761110
    last_words:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（主教 4费）。
**原文描述**
4费 3/2 | 【入场曲】若自己的战场上的护符的张数为3张或以上，则召唤1个『营利支援者』。 / 【突进】 / 【谢幕曲】抽取1张卡牌。
**结论**
通过

---

### 10761120 《广域传教士》
**PyAST**
```
card 10761120 "广域传教士" (Follower, clan=主教, cost=6, atk=5, life=5, rarity=1):
    fanfare:
        tutor self:deck<Amulet> Random(2)
    evolve:
        deal count(self:hand<Amulet> All) damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 5/5 | 【入场曲】抽取2张护符。 / 【进化时】对对手的战场上的所有随从造成X点伤害。X为自己的手牌中的护符的张数。
**结论**
通过

---

### 10761210 《阳光耳饰》
**PyAST**
```
card 10761210 "阳光耳饰" (Amulet, clan=主教, cost=1, rarity=1):
    traits: [安纳提玛]
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        draw 1
    engage [engage(0)]:
        destroy $self
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
1费 0/0 | 【入场曲】选择自己的1张手牌，使其返回牌组。抽取1张卡牌。 / 【启动】破坏本卡牌。发动与【入场曲】相同的能力。
**结论**
通过

---

### 10762110 《神圣策划人》
**PyAST**
```
card 10762110 "神圣策划人" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=2):
    fanfare if count(self:board<Amulet> All) >= 3:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 2/2 | 【入场曲】若自己的战场上的护符的张数为3张或以上，则选择对手的战场上的1个随从，对其造成5点伤害。
**结论**
通过

---

### 10762120 《传言圣鸟》
**PyAST**
```
card 10762120 "传言圣鸟" (Follower, clan=主教, cost=8, atk=4, life=3, rarity=2):
    keywords: [storm]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        if count(self:board<Amulet> All) >= 3:
            restore 3 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
8费 4/3 | 【入场曲】选择对手的战场上的1个随从，使其消失。若自己的战场上的护符的张数为3张或以上，则回复自己的主战者3点生命值。 / 【疾驰】
**结论**
通过

---

### 10762210 《完美的时钟》
**PyAST**
```
card 10762210 "完美的时钟" (Amulet, clan=主教, cost=2, rarity=2):
    traits: [安纳提玛]
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            deal 1 damage to opponent:board<Follower> All
    engage [engage(0)]:
        destroy $self
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 【爆能强化_4】对对手的战场上的所有随从造成1点伤害。 / 【启动】破坏本卡牌。对对手的战场上的所有随从造成1点伤害。
**结论**
通过

---

### 10763110 《审理的守卫》
**PyAST**
```
card 10763110 "审理的守卫" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=3):
    keywords: [ward]
    fanfare if count(self:board<Amulet> All) >= 3:
        evolve $self
        grant_keyword barrier to $self
    last_words:
        restore 3 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 4/6 | 【入场曲】若自己的战场上的护符的张数为3张或以上，则本随从进化。本随从获得【屏障】。 / 【守护】 / 【谢幕曲】回复自己的主战者3点生命值。
**结论**
通过

---

### 10763210 《海蚀三叉戟》
**PyAST**
```
card 10763210 "海蚀三叉戟" (Amulet, clan=主教, cost=3, rarity=3):
    traits: [安纳提玛]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
    engage [engage(0)]:
        destroy $self
        select opponent:board<Follower> Choose(1)
        deal 2 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
3费 0/0 | 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。 / 【启动】破坏本卡牌。选择对手的战场上的1个随从，对其造成2点伤害。
**结论**
通过

---

### 10764110 《裁神的安纳提玛·罗德欧》
**PyAST**
```
card 10764110 "裁神的安纳提玛·罗德欧" (Follower, clan=主教, cost=8, atk=5, life=5, rarity=4):
    traits: [安纳提玛]
    fanfare:
        summon 1 #90064210
    evolve:
        delay_countdown card:#90064210@self:board Random(1) by 1
```
**真实效果**
已逐卡阅读 PyAST（主教 8费）。
**原文描述**
8费 5/5 | 【入场曲】召唤1张『月影指环』。 / 【进化时】使自己的战场上的随机1张『月影指环』的倒计数+1。
**结论**
通过

---

### 10764120 《崇拜经理人·伊尼西雅》
**PyAST**
```
card 10764120 "崇拜经理人·伊尼西雅" (Follower, clan=主教, cost=7, atk=4, life=7, rarity=4):
    keywords: [ward, aura]
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
        if count(self:board<Amulet> All) >= 3:
            restore 3 life to self:leader
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（主教 7费）。
**原文描述**
7费 4/7 | 【入场曲】选择对手的战场上的1个随从，使其消失。若自己的战场上的护符的张数为3张或以上，则回复自己的主战者3点生命值。 / 【守护】 / 【灵气】 / 【超进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10771110 《个性店主》
**PyAST**
```
card 10771110 "个性店主" (Follower, clan=超越者, cost=4, atk=3, life=3, rarity=1):
    on_enter on(self:board<Follower> All where has trait 创造物):
        restore 1 life to self:leader
    evolve:
        summon 1 #90071150
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 3/3 | 自己的创造物·随从进入战场时，回复自己的主战者1点生命值。 / 【进化时】召唤1个『神秘的创造物』。
**结论**
通过

---

### 10771120 《炫酷舞者》
**PyAST**
```
card 10771120 "炫酷舞者" (Follower, clan=超越者, cost=7, atk=5, life=4, rarity=1):
    keywords: [rush]
    fanfare:
        if count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) >= 3:
            summon 2 #10771120
        else:
            summon 1 #10771120
```
**真实效果**
已逐卡阅读 PyAST（超越者 7费）。
**原文描述**
7费 5/4 | 【入场曲】召唤1个『炫酷舞者』。若本次对战中进入战场的自己的创造物·随从的种类为3种或以上，则改为召唤2个。 / 【突进】
**结论**
通过

---

### 10771310 《跑酷》
**PyAST**
```
card 10771310 "跑酷" (Spell, clan=超越者, cost=1, rarity=1):
    traits: [安纳提玛]
    on_play:
        if count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) >= 3:
            modes Sequence(pick=2):
                option 1:
                    add_to_hand 1 #90071130
                option 2:
                    add_to_hand 1 #90071140
        else:
            modes Choose(pick=1):
                option 1:
                    add_to_hand 1 #90071130
                option 2:
                    add_to_hand 1 #90071140
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费）。
**原文描述**
1费 0/0 | 【模式】选择1个能力发动。若本次对战中进入战场的自己的创造物·随从的种类为3种或以上，则改为发动所有能力。 / （1）将1张『解析的创造物』加入手牌。 / （2）将1张『古老的创造物』加入手牌。
**结论**
通过

---

### 10772110 《悠然的滑手》
**PyAST**
```
card 10772110 "悠然的滑手" (Follower, clan=超越者, cost=2, atk=2, life=1, rarity=2):
    fanfare:
        add_to_hand 1 #90071140
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 2/1 | 【入场曲】将1张『古老的创造物』加入手牌。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10772120 《大胆的涂鸦师》
**PyAST**
```
card 10772120 "大胆的涂鸦师" (Follower, clan=超越者, cost=6, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) >= 3:
            summon 1 #90071140
            summon 1 #90071150
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 3/3 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。若本次对战中进入战场的自己的创造物·随从的种类为3种或以上，则召唤1个『古老的创造物』和1个『神秘的创造物』。
**结论**
通过

---

### 10772310 《闪光一瞬》
**PyAST**
```
card 10772310 "闪光一瞬" (Spell, clan=超越者, cost=2, rarity=2):
    traits: [安纳提玛]
    on_play:
        buff self:board<Follower> All +1/+0
        if ctr:sep >= 1:
            buff self:hand<Follower> All +1/+0
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费）。
**原文描述**
2费 0/0 | 使自己的战场上的所有随从+1/+0。若为超进化已解禁的回合，则使自己的手牌中的所有随从+1/+0。
**结论**
错误：PyAST 使用 `ctr:sep >= 1`，原文为「若为超进化已解禁的回合」。

---

### 10773110 《狂野播报员》
**PyAST**
```
card 10773110 "狂野播报员" (Follower, clan=超越者, cost=3, atk=1, life=1, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            summon 1 #90071130
            summon 1 #90071150
        else:
            summon 1 #90071130
    on_enter on(self:board<Follower> All where has trait 创造物):
        grant_keyword rush to $trigger
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 1/1 | 【入场曲】召唤1个『解析的创造物』。 / 【爆能强化_5】召唤1个『神秘的创造物』。 / 自己的创造物·随从进入战场时，使其获得【突进】。
**结论**
通过

---

### 10773310 《瞬移斩击》
**PyAST**
```
card 10773310 "瞬移斩击" (Spell, clan=超越者, cost=3, rarity=3):
    traits: [安纳提玛]
    on_play:
        deal count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) damage to opponent:board<Follower> All
        deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 0/0 | 对对手的战场上的所有随从造成X点伤害。X为本次对战中进入战场的自己的创造物·随从的种类。对对手的主战者造成1点伤害。
**结论**
通过

---

### 10774110 《虚刻的安纳提玛·斯卡雷特》
**PyAST**
```
card 10774110 "虚刻的安纳提玛·斯卡雷特" (Follower, clan=超越者, cost=8, atk=6, life=6, rarity=4):
    traits: [安纳提玛]
    keywords: [storm, ward]
    fanfare:
        deal count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（超越者 8费）。
**原文描述**
8费 6/6 | 【入场曲】对对手的战场上的所有随从造成X点伤害。X为本次对战中进入战场的自己的创造物·随从的种类。 / 【疾驰】 / 【守护】
**结论**
通过

---

### 10774120 《奋厉追赶·米乌》
**PyAST**
```
card 10774120 "奋厉追赶·米乌" (Follower, clan=超越者, cost=4, atk=3, life=5, rarity=4):
    on_enter on(self:board<Follower> All where has trait 创造物):
        deal 3 damage to opponent:board<Follower> Random(1)
    evolve:
        summon 1 #90071140
    super_evolve if count(self:board<Follower> history=EnteredThisMatch distinct All where has trait 创造物) >= 3:
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 3/5 | 自己的创造物·随从进入战场时，对对手的战场上的随机1个随从造成3点伤害。 / 【进化时】召唤1个『古老的创造物』。 / 【超进化时】之后，若本次对战中进入战场的自己的创造物·随从的种类为3种或以上，则本随从获得【疾驰】。
**结论**
通过
