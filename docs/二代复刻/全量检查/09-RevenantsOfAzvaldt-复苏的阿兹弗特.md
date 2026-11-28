# Revenants of Azvaldt（复苏的阿兹弗特）· 全量检查

> 进度：76 / 76（已完成，通过 73 / 错误 3 / 悬置 0）

---

### 10901110 《最古老的狱卒》
**PyAST**
```
card 10901110 "最古老的狱卒" (Follower, clan=中立, cost=6, atk=6, life=6, rarity=1):
    keywords: [ward]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 6 damage to $selected
        deal 2 damage to opponent:board<Follower> Random(1) where not is selected

    accelerate #10901110 (cost=1):
        on_play:
            deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（中立 6费）。
**原文描述**
6费 6/6 | 【入场曲】选择对手的战场上的1个随从，对其造成6点伤害。对对手的战场上的随机1个未被选择的随从造成2点伤害。 / 【守护】
**结论**
通过

---

### 10901310 《轮回转冲》
**PyAST**
```
card 10901310 "轮回转冲" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch sort=BaseCost-desc Random(1) to Deck
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（中立 2费）。
**原文描述**
2费 0/0 | 将随机1张与本次对战中被破坏的原始费用最大的自己的随从同名的卡牌以非公开形式加入牌组。抽取1张卡牌。
**结论**
通过

---

### 10902110 《圣剑天使》
**PyAST**
```
card 10902110 "圣剑天使" (Follower, clan=中立, cost=7, atk=6, life=6, rarity=2):
    fanfare:
        select self:board<Follower> other Choose(2)
        buff $selected +3/+3
```
**真实效果**
已逐卡阅读 PyAST（中立 7费）。
**原文描述**
7费 6/6 | 【入场曲】选择自己的战场上的2个其他随从，使其+3/+3。
**结论**
通过

---

### 10903110 《无我看守》
**PyAST**
```
card 10903110 "无我看守" (Follower, clan=中立, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        add_to_hand 1 #10901110
        deal count(self:hand All where has clan 中立) damage to opponent:board<Follower> Random(2)
    evolve:
        recover_pp 1
```
**真实效果**
已逐卡阅读 PyAST（中立 5费）。
**原文描述**
5费 4/4 | 【入场曲】将1张『最古老的狱卒』加入手牌。对对手的战场上的随机2个随从造成X点伤害。X为自己的手牌中的中立·卡牌的张数。 / 【进化时】回复自己1点能量点。
**结论**
通过

---

### 10903210 《混沌监狱·阿兹弗特》
**PyAST**
```
card 10903210 "混沌监狱·阿兹弗特" (Amulet, clan=中立, cost=8, rarity=3):
    turn_end turn=Self if ctr:distinct_base_costs_played >= 8:
        destroy $self
    last_words:
        spawn_copy 1 of self:cemetery<Follower> history=DestroyedThisMatch distinct Random(4) to Board
        buff self:board<Follower> All +3/+3
```
**真实效果**
已逐卡阅读 PyAST（中立 8费）。
**原文描述**
8费 0/0 | 自己的回合结束时，若本次对战中自己使用的卡牌的原始费用包含1到8所有数值，则破坏本卡牌。 / 【谢幕曲】召唤随机4种与本次对战中被破坏的自己的随从同名的随从各1个。使自己的战场上的所有随从+3/+3。
**结论**
通过

---

### 10904110 《断绝的轮回·泽勒尔》
**PyAST**
```
card 10904110 "断绝的轮回·泽勒尔" (Follower, clan=中立, cost=9, atk=9, life=9, rarity=4):
    keywords: [intimidate]
    turn_end zone=Deck turn=Self if ctr:distinct_base_costs_played >= 8:
        invoke_self
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 9 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（中立 9费）。
**原文描述**
9费 9/9 | 在牌组中发动。自己的回合结束时，若本次对战中自己使用的卡牌的原始费用包含1到8所有数值，则【瞬念召唤】本卡牌。 / 【入场曲】选择对手的战场上的1个随从，对其造成9点伤害。 / 【威慑】
**结论**
通过

---

### 10911110 《发芽组员》
**PyAST**
```
card 10911110 "发芽组员" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare [combo(3)]:
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 1费）。
**原文描述**
1费 1/1 | 【入场曲】【连击_3】抽取1张卡牌。 / 【突进】
**结论**
通过

---

### 10911120 《金刚伙伴》
**PyAST**
```
card 10911120 "金刚伙伴" (Follower, clan=精灵, cost=7, atk=10, life=8, rarity=1):
    keywords: [intimidate]
```
**真实效果**
已逐卡阅读 PyAST（精灵 7费）。
**原文描述**
7费 10/8 | 【威慑】
**结论**
通过

---

### 10911210 《森林陷阱》
**PyAST**
```
card 10911210 "森林陷阱" (Amulet, clan=精灵, cost=3, rarity=1):
    on_enter on(opponent:board<Follower> All):
        destroy $trigger
        destroy $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 0/0 | 对手的随从进入战场时，破坏该随从和本卡牌。
**结论**
通过

---

### 10912110 《根延潜伏者》
**PyAST**
```
card 10912110 "根延潜伏者" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    fanfare:
        add_to_hand 1 #90011110
        if ctr:combo >= 3:
            grant_keyword bane to $created
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 2/2 | 【入场曲】将1张『妖精』加入手牌。【连击_3】使其获得【毁灭】。
**结论**
通过

---

### 10912120 《温泉度假猴》
**PyAST**
```
card 10912120 "温泉度假猴" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=2):
    fanfare:
        spawn_exact_copy 1 of opponent:hand Random(1) to Hand
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 3/3 | 【入场曲】将对手的手牌中的随机1张卡牌的复制卡牌以非公开形式加入自己的手牌。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10912310 《绿伞会两大招牌》
**PyAST**
```
card 10912310 "绿伞会两大招牌" (Spell, clan=精灵, cost=2, rarity=2):
    on_play:
        if ctr:combo >= 3:
            modes Sequence(pick=2):
                option 1:
                    deal 4 damage to opponent:board<Follower> Random(1)
                option 2:
                    add_to_hand 1 #90011310
                    add_to_hand 1 #90011110
        else:
            modes Choose(pick=1):
                option 1:
                    deal 4 damage to opponent:board<Follower> Random(1)
                option 2:
                    add_to_hand 1 #90011310
                    add_to_hand 1 #90011110
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 0/0 | 【模式】选择1个能力发动。【连击_3】改为发动所有能力。 / （1）对对手的战场上的随机1个随从造成4点伤害。 / （2）将1张『森林的奥秘』和1张『妖精』加入手牌。
**结论**
通过

---

### 10913110 《枝叶大姐大》
**PyAST**
```
card 10913110 "枝叶大姐大" (Follower, clan=精灵, cost=2, atk=1, life=3, rarity=3):
    fanfare [combo(3)]:
        draw 2
    evolve:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
        grant_keyword rush to $selected
```
**真实效果**
已逐卡阅读 PyAST（精灵 2费）。
**原文描述**
2费 1/3 | 【入场曲】【连击_3】抽取2张卡牌。 / 【进化时】选择自己的战场上的1个其他随从，使其+1/+1且获得【突进】。
**结论**
通过

---

### 10913310 《绯岸橙醉》
**PyAST**
```
card 10913310 "绯岸橙醉" (Spell, clan=精灵, cost=4, rarity=3):
    turn_end zone=Hand turn=Self [combo(3)]:
        modify_cost $self by -1
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（精灵 4费）。
**原文描述**
4费 0/0 | 在手牌中发动。自己的回合结束时，【连击_3】使本卡牌的费用-1。 / 选择对手的战场上的1个随从，破坏该随从。抽取1张卡牌。
**结论**
通过

---

### 10914110 《烟管的罪人·曲千代》
**PyAST**
```
card 10914110 "烟管的罪人·曲千代" (Follower, clan=精灵, cost=3, atk=2, life=2, rarity=4):
    fanfare:
        if ctr:combo >= 3:
            deal 4 damage to opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
    super_evolve:
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（精灵 3费）。
**原文描述**
3费 2/2 | 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。【连击_3】改为对对手的战场上的所有随从造成4点伤害。 / 【超进化时】本随从获得【疾驰】。
**结论**
通过

---

### 10914120 《香风的变貌·飞燕》
**PyAST**
```
card 10914120 "香风的变貌·飞燕" (Follower, clan=精灵, cost=9, atk=4, life=4, rarity=4):
    on_play zone=Hand on(self:board All):
        modify_cost $self by -1 [dur=ThisTurn]
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
    last_words:
        summon 1 #10914120
```
**真实效果**
已逐卡阅读 PyAST（精灵 9费）。
**原文描述**
9费 4/4 | 在手牌中发动。自己使用卡牌时，回合结束前，使本卡牌的费用-1。 / 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。 / 【谢幕曲】召唤1个『香风的变貌·飞燕』。
**结论**
通过

---

### 10921110 《海域斥候》
**PyAST**
```
card 10921110 "海域斥候" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        summon 1 #90021210
    evolve:
        add_to_hand 1 #90021330
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 2/2 | 【入场曲】召唤1张『令人战栗的海盗旗』。 / 【进化时】将1张『黄金之靴』加入手牌。
**结论**
通过

---

### 10921120 《团结骑兵》
**PyAST**
```
card 10921120 "团结骑兵" (Follower, clan=皇家护卫, cost=4, atk=5, life=5, rarity=1):
    keywords: [rush, ward]
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 5/5 | 【突进】 / 【守护】
**结论**
通过

---

### 10921310 《方阵》
**PyAST**
```
card 10921310 "方阵" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 5 #90021120
            grant_keyword ward to $created
        else:
            summon 1 #90021120
            grant_keyword ward to $created
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费）。
**原文描述**
2费 0/0 | 召唤1个『铁甲骑士』，使其获得【守护】。 / 【爆能强化_6】改为召唤5个。
**结论**
通过

---

### 10922110 《漩涡炮手》
**PyAST**
```
card 10922110 "漩涡炮手" (Follower, clan=皇家护卫, cost=3, atk=4, life=2, rarity=2):
    keywords: [rush]
    fanfare:
        summon 1 #90021210
        add_to_hand 1 #90021320
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 4/2 | 【入场曲】召唤1张『令人战栗的海盗旗』。将1张『黄金之杯』加入手牌。 / 【突进】
**结论**
通过

---

### 10922120 《凶猛指挥官》
**PyAST**
```
card 10922120 "凶猛指挥官" (Follower, clan=皇家护卫, cost=5, atk=4, life=4, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 2 #90021120
            buff $created +3/+0
            buff $self +3/+0
            grant_keyword rush to $created
            grant_keyword rush to $self
        else:
            summon 2 #90021120
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 4/4 | 【入场曲】召唤2个『铁甲骑士』。 / 【爆能强化_7】使该随从和本随从+3/+0且获得【突进】。
**结论**
通过

---

### 10922310 《燃尽之缘》
**PyAST**
```
card 10922310 "燃尽之缘" (Spell, clan=皇家护卫, cost=3, rarity=2):
    on_play:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
        if prop:Cost = 3:
            add_to_hand 1 #10922310
            set_cost $created to 1
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 3费）。
**原文描述**
3费 0/0 | 选择对手的战场上的1个随从，对其造成5点伤害。若本卡牌的费用为3，则将1张『燃尽之缘』加入手牌，使其费用变为1。
**结论**
通过

---

### 10923110 《波涛副船长》
**PyAST**
```
card 10923110 "波涛副船长" (Follower, clan=皇家护卫, cost=5, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        summon 1 #90021210
    evolve:
        invoke_ability OnPlay on $self
    super_evolve:
        add_to_hand 1 #90021310
        add_to_hand 1 #90021340
        set_cost $created to 0
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 5费）。
**原文描述**
5费 3/3 | 【入场曲】选择对手的战场上的1个随从，对其造成3点伤害。召唤1张『令人战栗的海盗旗』。 / 【进化时】发动与【入场曲】相同的能力。 / 【超进化时】将1张『黄金短剑』和1张『黄金项链』加入手牌，使其费用变为0。
**结论**
错误：超进化时 `set_cost $created to 0` 仅将后加入的『黄金项链』变为 0 费，遗漏『黄金短剑』。

---

### 10923310 《黄金时代》
**PyAST**
```
card 10923310 "黄金时代" (Spell, clan=皇家护卫, cost=4, rarity=3):
    on_play [enhance(6)]:
        if ctr:pp_at_play >= 6:
            summon 2 #90021210
            deal 4 damage to opponent:board<Follower> All
        else:
            summon 1 #90021210
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 4费）。
**原文描述**
4费 0/0 | 召唤1张『令人战栗的海盗旗』。对对手的战场上的所有随从造成2点伤害。 / 【爆能强化_6】改为召唤2张。改为4点伤害。
**结论**
通过

---

### 10924110 《逆行的罪人·巴巴洛丝》
**PyAST**
```
card 10924110 "逆行的罪人·巴巴洛丝" (Follower, clan=皇家护卫, cost=7, atk=4, life=3, rarity=4):
    keywords: [storm]
    fanfare:
        summon 1 #90021210
        advance_countdown card:#90021210@self:board All by 5
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 7费）。
**原文描述**
7费 4/3 | 【入场曲】召唤1张『令人战栗的海盗旗』。使自己的战场上的所有『令人战栗的海盗旗』的倒计数-5。 / 【疾驰】
**结论**
通过

---

### 10924120 《武皇的变貌·贝尔铁佐》
**PyAST**
```
card 10924120 "武皇的变貌·贝尔铁佐" (Follower, clan=皇家护卫, cost=10, atk=2, life=12, rarity=4):
    keywords: [storm, bane, ward, aura]
    aura:
        grant_keyword max_attacks_per_turn(3) to $self
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 10费）。
**原文描述**
10费 2/12 | 【疾驰】 / 【毁灭】 / 【守护】 / 【灵气】 / 1回合可以攻击3次。
**结论**
通过

---

### 10931110 《沉溺的实验体》
**PyAST**
```
card 10931110 "沉溺的实验体" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    keywords: [rush]
    on_enter on($self) if count(card:#10931110@self:board other history=EnteredThisMatch All) >= 5:
        buff $self +3/+3
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费）。
**原文描述**
2费 2/2 | 本随从进入战场时，若本次对战中进入战场的自己的其他『沉溺的实验体』的张数为5张或以上，则本随从+3/+3。 / 【突进】
**结论**
通过

---

### 10931120 《钥灵》
**PyAST**
```
card 10931120 "钥灵" (Follower, clan=巫师, cost=7, atk=4, life=3, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 7 damage to $selected
        deal 4 damage to opponent:leader
    evolve:
        select self:hand Choose(1) where is HasOnSpellboost
        spellboost $selected by 4
```
**真实效果**
已逐卡阅读 PyAST（巫师 7费）。
**原文描述**
7费 4/3 | 【入场曲】选择对手的战场上的1个随从，对其造成7点伤害。对对手的主战者造成4点伤害。 / 【进化时】选择自己的手牌中的1张拥有【魔力增幅时】的卡牌，使其发动4次魔力增幅。
**结论**
通过

---

### 10931310 《过度反应》
**PyAST**
```
card 10931310 "过度反应" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        add_to_hand 3 #10031320
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费）。
**原文描述**
1费 0/0 | 将3张『召唤真理』加入手牌。
**结论**
通过

---

### 10932110 《心醉的研究者》
**PyAST**
```
card 10932110 "心醉的研究者" (Follower, clan=巫师, cost=4, atk=1, life=1, rarity=2):
    fanfare [enhance(8)]:
        if ctr:pp_at_play >= 8:
            summon 3 #10931110
            grant_keyword ward to $created
        else:
            summon 2 #10931110
    evolve:
        select card:#10931110@self:board Choose(1)
        grant_keyword bane to $selected
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费）。
**原文描述**
4费 1/1 | 【入场曲】召唤2个『沉溺的实验体』。 / 【爆能强化_8】改为召唤3个，使其获得【守护】。 / 【进化时】选择自己的战场上的1个『沉溺的实验体』，使其获得【毁灭】。
**结论**
通过

---

### 10932120 《高洁哲学家》
**PyAST**
```
card 10932120 "高洁哲学家" (Follower, clan=巫师, cost=3, atk=2, life=3, rarity=2):
    fanfare:
        return_to_deck self:hand All
        draw ctr:cards_returned_to_hand
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 2/3 | 【入场曲】使自己的所有手牌返回牌组。抽取X张卡牌。X为因本能力返回牌组的张数。
**结论**
通过

---

### 10932310 《人性的爱》
**PyAST**
```
card 10932310 "人性的爱" (Spell, clan=巫师, cost=3, rarity=2):
    on_play:
        summon 1 #10931110
        buff $created +1/+0
        add_to_hand 1 #10931110
        buff $created +1/+0
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费）。
**原文描述**
3费 0/0 | 召唤1个『沉溺的实验体』，使其+1/+0。将1张『沉溺的实验体』加入手牌，使其+1/+0。
**结论**
通过

---

### 10933110 《陶醉的才女》
**PyAST**
```
card 10933110 "陶醉的才女" (Follower, clan=巫师, cost=5, atk=2, life=3, rarity=3):
    fanfare:
        draw 2
        summon 1 #10931110
    super_evolve if ctr:fuse_count >= 1:
        select card:#10931110@self:board Choose(1)
        grant_keyword drain to $selected
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 2/3 | 【融合】卡牌 / 【入场曲】抽取2张卡牌。召唤1个『沉溺的实验体』。 / 【超进化时】若已与本卡牌【融合】，则选择自己的战场上的1个『沉溺的实验体』，使其获得【虹吸】。
**结论**
错误：缺少 `fuse:` 融合材料声明。

---

### 10933310 《乌涅》
**PyAST**
```
card 10933310 "乌涅" (Spell, clan=巫师, cost=5, rarity=3):
    on_play:
        summon 1 #10931110
        repeat 2 times:
            deal 7 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 5费）。
**原文描述**
5费 0/0 | 召唤1个『沉溺的实验体』。发动2次「对对手的战场上的随机1个随从造成7点伤害」。
**结论**
通过

---

### 10934110 《万术的罪人·赛菲》
**PyAST**
```
card 10934110 "万术的罪人·赛菲" (Follower, clan=巫师, cost=7, atk=4, life=4, rarity=4):
    on_fuse zone=Hand on($self):
        pay pp(2):
            summon 1 #10931110
    fanfare:
        summon 2 #10931110
    super_evolve:
        gain_crest #10934110

    crest #10934110 (cost=0):
        on_enter turn=Self max=1 on(card:#10931110@self:board All):
            grant_keyword storm to $trigger
```
**真实效果**
已逐卡阅读 PyAST（巫师 7费）。
**原文描述**
7费 4/4 | 【融合】卡牌 / 与本卡牌【融合】时，消耗自己2点能量点，召唤1个『沉溺的实验体』。 / 【入场曲】召唤2个『沉溺的实验体』。 / 【超进化时】使自己获得『纹章：万术的罪人·赛菲』。
**结论**
错误：缺少 `fuse:` 融合材料声明。

---

### 10934120 《破式的变貌·菲绫》
**PyAST**
```
card 10934120 "破式的变貌·菲绫" (Follower, clan=巫师, cost=10, atk=4, life=6, rarity=4):
    keywords: [bane, ward, aura]
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
已逐卡阅读 PyAST（巫师 10费）。
**原文描述**
10费 4/6 | 【魔力增幅时】使本卡牌的费用-1。 / 【毁灭】 / 【守护】 / 【灵气】
**结论**
通过

---

### 10941110 《碎裂的盗匪》
**PyAST**
```
card 10941110 "碎裂的盗匪" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    fanfare if ctr:ally_attacked_leader_last_turn >= 1:
        grant_keyword storm to $self
    last_words:
        add_to_hand 1 #10941110
        remove_keyword last words from $created
```
**真实效果**
已逐卡阅读 PyAST（龙族 1费）。
**原文描述**
1费 1/1 | 【入场曲】若自己的随从在自己的上一回合中攻击过主战者，则本随从获得【疾驰】。 / 【谢幕曲】将1张『碎裂的盗匪』加入手牌，使其失去【谢幕曲】。
**结论**
通过

---

### 10941120 《洞窟龙》
**PyAST**
```
card 10941120 "洞窟龙" (Follower, clan=龙族, cost=5, atk=5, life=3, rarity=1):
    keywords: [ambush]
    fanfare if overflow:
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 5费）。
**原文描述**
5费 5/3 | 【入场曲】若为【觉醒】，则本随从进化。 / 【潜行】
**结论**
通过

---

### 10941310 《幼龙闹脾气》
**PyAST**
```
card 10941310 "幼龙闹脾气" (Spell, clan=龙族, cost=1, rarity=1):
    on_play [enhance(3)]:
        if ctr:pp_at_play >= 3:
            summon 1 #90041110
            deal 3 damage to opponent:board<Follower> Random(1)
        else:
            summon 1 #90041110
```
**真实效果**
已逐卡阅读 PyAST（龙族 1费）。
**原文描述**
1费 0/0 | 召唤1个『炽炎幼龙』。 / 【爆能强化_3】对对手的战场上的随机1个随从造成3点伤害。
**结论**
通过

---

### 10942110 《绝倒的袭击者》
**PyAST**
```
card 10942110 "绝倒的袭击者" (Follower, clan=龙族, cost=2, atk=1, life=2, rarity=2):
    keywords: [storm]
    strike if ctr:ally_attacked_leader_last_turn >= 1:
        buff $self +1/+0 [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 1/2 | 【疾驰】 / 【攻击时】若自己的随从在自己的上一回合中攻击过主战者，则回合结束前，本随从+1/+0。
**结论**
通过

---

### 10942120 《龙人管家》
**PyAST**
```
card 10942120 "龙人管家" (Follower, clan=龙族, cost=8, atk=6, life=9, rarity=2):
    fanfare:
        restore 3 life to self:leader
        recover_pp 3
    evolve:
        select self:board<Follower> other Choose(1)
        buff $selected +3/+3
```
**真实效果**
已逐卡阅读 PyAST（龙族 8费）。
**原文描述**
8费 6/9 | 【入场曲】回复自己的主战者3点生命值。回复自己3点能量点。 / 【进化时】选择自己的战场上的1个其他随从，使其+3/+3。
**结论**
通过

---

### 10942310 《颚口之别》
**PyAST**
```
card 10942310 "颚口之别" (Spell, clan=龙族, cost=3, rarity=2):
    on_play:
        select self:hand Choose(2)
        move $selected to Cemetery
        deal 3 damage to opponent:board<Follower> Random(1)
        deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 3费）。
**原文描述**
3费 0/0 | 选择自己的2张手牌，舍弃这些手牌。对对手的战场上的随机1个随从和对手的主战者造成3点伤害。
**结论**
通过

---

### 10943110 《尘土的不法者》
**PyAST**
```
card 10943110 "尘土的不法者" (Follower, clan=龙族, cost=5, atk=4, life=4, rarity=3):
    fanfare:
        if ctr:ally_attacked_leader_last_turn >= 1:
            repeat 2 times:
                deal 4 damage to opponent:board<Follower> Random(1)
        else:
            repeat 1 times:
                deal 4 damage to opponent:board<Follower> Random(1)
    evolve:
        summon 1 #10942110
```
**真实效果**
已逐卡阅读 PyAST（龙族 5费）。
**原文描述**
5费 4/4 | 【入场曲】发动1次「对对手的战场上的随机1个随从造成4点伤害」。若自己的随从在自己的上一回合中攻击过主战者，则改为发动2次。 / 【进化时】召唤1个『绝倒的袭击者』。
**结论**
通过

---

### 10943310 《利牙》
**PyAST**
```
card 10943310 "利牙" (Spell, clan=龙族, cost=2, rarity=3):
    on_play:
        if ctr:ally_attacked_leader_last_turn >= 1:
            deal 6 damage to opponent:board<Follower> All split
        else:
            deal 3 damage to opponent:board<Follower> All split
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费）。
**原文描述**
2费 0/0 | 对对手的战场上的所有随从分配3点伤害。若自己的随从在自己的上一回合中攻击过主战者，则改为分配6点伤害。
**结论**
通过

---

### 10944110 《穿孔的罪人·安缇马丽亚》
**PyAST**
```
card 10944110 "穿孔的罪人·安缇马丽亚" (Follower, clan=龙族, cost=7, atk=6, life=5, rarity=4):
    keywords: [rush, ignores ward]
    fanfare if ctr:ally_attacked_leader_last_turn >= 1:
        grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 6/5 | 【入场曲】若自己的随从在自己的上一回合中攻击过主战者，则本随从获得【疾驰】。 / 【突进】 / 可以无视【守护】进行攻击。
**结论**
通过

---

### 10944120 《禁牙的变貌·诺玛格达拉》
**PyAST**
```
card 10944120 "禁牙的变貌·诺玛格达拉" (Follower, clan=龙族, cost=7, atk=5, life=6, rarity=4):
    keywords: [ward]
    fanfare:
        modes Choose(pick=1):
            option 1:
                draw 1
                restore 3 life to self:leader
            option 2:
                buff opponent:board<Follower> All -0/-4
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（龙族 7费）。
**原文描述**
7费 5/6 | 【入场曲】【模式】选择1个能力发动。 / （1）抽取1张卡牌。回复自己的主战者3点生命值。 / （2）使对手的战场上的所有随从-0/-4。 / 【守护】 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10951110 《强袭的特攻队长》
**PyAST**
```
card 10951110 "强袭的特攻队长" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        deal 2 damage to any:leader +leader All
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 2/2 | 【入场曲】对所有主战者造成2点伤害。
**结论**
通过

---

### 10951120 《幽冥中尉》
**PyAST**
```
card 10951120 "幽冥中尉" (Follower, clan=梦魇, cost=2, atk=1, life=1, rarity=1):
    last_words:
        summon 1 #10951120
        buff $created +1/+0
        grant_keyword rush to $created
        remove_keyword last words from $created
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 1/1 | 【谢幕曲】召唤1个『幽冥中尉』，使其+1/+0且获得【突进】，使其失去【谢幕曲】。
**结论**
通过

---

### 10951310 《恐怖惊遇》
**PyAST**
```
card 10951310 "恐怖惊遇" (Spell, clan=梦魇, cost=4, rarity=1):
    on_play:
        summon 1 #90051130
        summon 1 #90051140
```
**真实效果**
已逐卡阅读 PyAST（梦魇 4费）。
**原文描述**
4费 0/0 | 召唤1个『怨灵』和1个『腐臭的僵尸』。
**结论**
通过

---

### 10952110 《渊底上校》
**PyAST**
```
card 10952110 "渊底上校" (Follower, clan=梦魇, cost=6, atk=4, life=6, rarity=2):
    keywords: [ward]
    last_words:
        destroy opponent:board<Follower> Random(1)
        restore 2 life to self:leader

    crystallize #10952110 (cost=2):
        countdown(4)
        last_words:
            summon 1 #10952110
```
**真实效果**
已逐卡阅读 PyAST（梦魇 6费）。
**原文描述**
6费 4/6 | 【守护】 / 【谢幕曲】破坏对手的战场上的随机1个随从。回复自己的主战者2点生命值。
**结论**
通过

---

### 10952120 《闪烁恶魔》
**PyAST**
```
card 10952120 "闪烁恶魔" (Follower, clan=梦魇, cost=7, atk=7, life=7, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 7费）。
**原文描述**
7费 7/7 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。对对手的主战者造成2点伤害。
**结论**
通过

---

### 10952310 《锁链相连》
**PyAST**
```
card 10952310 "锁链相连" (Spell, clan=梦魇, cost=2, rarity=2):
    on_play [enhance(4)]:
        if ctr:pp_at_play >= 4:
            repeat 2 times:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 1 damage to any:leader +leader All
        else:
            repeat 1 times:
                deal 3 damage to opponent:board<Follower> Random(1)
                deal 1 damage to any:leader +leader All
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 0/0 | 发动1次「对对手的战场上的随机1个随从造成3点伤害。对所有主战者造成1点伤害」。 / 【爆能强化_4】改为发动2次。
**结论**
通过

---

### 10953110 《激烈的副总长》
**PyAST**
```
card 10953110 "激烈的副总长" (Follower, clan=梦魇, cost=6, atk=3, life=3, rarity=3):
    fanfare:
        deal 3 damage to opponent:board<Follower> All
        deal 3 damage to any:leader +leader All
    super_evolve:
        draw 2
        deal 1 damage to any:leader +leader All
```
**真实效果**
已逐卡阅读 PyAST（梦魇 6费）。
**原文描述**
6费 3/3 | 【入场曲】对对手的战场上的所有随从造成3点伤害。对所有主战者造成3点伤害。 / 【超进化时】抽取2张卡牌。对所有主战者造成1点伤害。
**结论**
通过

---

### 10953310 《驱逐死神》
**PyAST**
```
card 10953310 "驱逐死神" (Spell, clan=梦魇, cost=2, rarity=3):
    on_play:
        select self:board<Follower> Choose(1)
        grant_ability to $selected:
            last_words:
                spawn_copy 1 of $self to Board
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费）。
**原文描述**
2费 0/0 | 选择自己的战场上的1个随从，使其获得「【谢幕曲】召唤1个与本随从同名的随从」。
**结论**
通过

---

### 10954110 《伊斯坦戴德 对 玛尔奇盖特》
**PyAST**
```
card 10954110 "伊斯坦戴德 对 玛尔奇盖特" (Follower, clan=梦魇, cost=7, atk=3, life=3, rarity=4):
    fanfare:
        repeat 3 times:
            reanimate(2) +departed
        deal 2 damage to opponent:board<Follower> All
    super_evolve:
        gain_crest #10954110

    crest #10954110 (cost=0):
        turn_end turn=Self if count(self:board All where is HasLastWords) >= 1:
            destroy self:board Random(1) where is HasLastWords
            destroy opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（梦魇 7费）。
**原文描述**
7费 3/3 | 【入场曲】发动3次【亡者召还_2】。对对手的战场上的所有随从造成2点伤害。 / 【超进化时】使自己获得『纹章：伊斯坦戴德 对 玛尔奇盖特』。
**结论**
通过

---

### 10954120 《伽罗塔德 对 泽特》
**PyAST**
```
card 10954120 "伽罗塔德 对 泽特" (Follower, clan=梦魇, cost=8, atk=8, life=8, rarity=4):
    turn_end zone=Hand turn=Self if prop:Life(self:leader) <= 12:
        modify_cost $self by -1
    fanfare:
        modes Choose(pick=1):
            option 1:
                grant_keyword storm to $self
                deal 2 damage to self:leader
            option 2:
                grant_keyword ward to $self
                deal 8 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（梦魇 8费）。
**原文描述**
8费 8/8 | 在手牌中发动。自己的回合结束时，若自己的主战者的生命值为12或以下，则使本卡牌的费用-1。 / 【入场曲】【模式】选择1个能力发动。 / （1）本随从获得【疾驰】。对自己的主战者造成2点伤害。 / （2）本随从获得【守护】。对对手的战场上的所有随从造成8点伤害。
**结论**
通过

---

### 10961110 《条规成员》
**PyAST**
```
card 10961110 "条规成员" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    keywords: [ward]
    on_healed turn=Self on(self:leader):
        evolve $self
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 2/2 | 【守护】 / 自己的主战者回复时，若为自己的回合，则本随从进化。
**结论**
通过

---

### 10961120 《鹿鹰兽》
**PyAST**
```
card 10961120 "鹿鹰兽" (Follower, clan=主教, cost=6, atk=3, life=4, rarity=1):
    keywords: [rush]
    fanfare:
        summon 2 #10961120
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 3/4 | 【入场曲】召唤2个『鹿鹰兽』。 / 【突进】
**结论**
通过

---

### 10961210 《咆哮圣堂》
**PyAST**
```
card 10961210 "咆哮圣堂" (Amulet, clan=主教, cost=2, rarity=1):
    countdown(3)
    last_words:
        summon 1 #90061120
        deal 4 damage to opponent:board<Follower> Random(1)
    engage [engage(3)]:
        advance_countdown $self by 3
```
**真实效果**
已逐卡阅读 PyAST（主教 2费）。
**原文描述**
2费 0/0 | 【吟唱_3】 / 【谢幕曲】召唤1个『圣炎猛虎』。对对手的战场上的随机1个随从造成4点伤害。 / 费用3【启动】本护符的倒计数-3。
**结论**
通过

---

### 10962110 《纪律间谍》
**PyAST**
```
card 10962110 "纪律间谍" (Follower, clan=主教, cost=3, atk=1, life=4, rarity=2):
    fanfare:
        grant_keyword ambush to $self [dur=UntilEndOfOpponentTurn]
    turn_end turn=Self:
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
3费 1/4 | 【入场曲】对手的回合结束前，本随从获得【潜行】。 / 自己的回合结束时，回复自己的主战者1点生命值。
**结论**
通过

---

### 10962120 《奇迹独角兔》
**PyAST**
```
card 10962120 "奇迹独角兔" (Follower, clan=主教, cost=3, atk=2, life=1, rarity=2):
    keywords: [storm]

    crystallize #10962120 (cost=1):
        countdown(3)
        last_words:
            summon 1 #10962120
        engage [engage(1)]:
            advance_countdown $self by 1
```
**真实效果**
已逐卡阅读 PyAST（主教 3费）。
**原文描述**
3费 2/1 | 【疾驰】
**结论**
通过

---

### 10962310 《铭刻之约》
**PyAST**
```
card 10962310 "铭刻之约" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        if count(self:board All where prop:BaseCost >= 6) >= 1:
            modes Sequence(pick=2):
                option 1:
                    deal 3 damage to opponent:board<Follower> Random(1)
                option 2:
                    restore 2 life to self:leader
        else:
            modes Choose(pick=1):
                option 1:
                    deal 3 damage to opponent:board<Follower> Random(1)
                option 2:
                    restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 1费）。
**原文描述**
1费 0/0 | 【模式】选择1个能力发动。若自己的战场上有原始费用为6或以上的卡牌，则改为发动所有能力。 / （1）对对手的战场上的随机1个随从造成3点伤害。 / （2）回复自己的主战者2点生命值。
**结论**
通过

---

### 10963110 《誓言干部》
**PyAST**
```
card 10963110 "誓言干部" (Follower, clan=主教, cost=7, atk=6, life=6, rarity=3):
    keywords: [ward]
    fanfare:
        restore 2 life to self:leader
    on_healed turn=Self on(self:leader):
        destroy opponent:board<Follower> Random(1)
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（主教 7费）。
**原文描述**
7费 6/6 | 【入场曲】回复自己的主战者2点生命值。 / 【守护】 / 自己的主战者回复时，若为自己的回合，则破坏对手的战场上的随机1个随从。 / 【超进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10963210 《神纹誓言》
**PyAST**
```
card 10963210 "神纹誓言" (Amulet, clan=主教, cost=6, rarity=3):
    fanfare:
        destroy any:board<Follower> All
    engage [engage(1)]:
        destroy $self
        draw 1
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 0/0 | 【入场曲】破坏战场上的所有随从。 / 费用1【启动】破坏本卡牌。抽取1张卡牌。回复自己的主战者1点生命值。
**结论**
通过

---

### 10964110 《神纹的罪人·艾尔拉德》
**PyAST**
```
card 10964110 "神纹的罪人·艾尔拉德" (Follower, clan=主教, cost=6, atk=6, life=6, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
    evolve:
        gain_crest #10964110

    crest #10964110 (cost=0):
        turn_end turn=Self if count(self:board All where prop:BaseCost >= 6) >= 1:
            deal 1 damage to opponent:leader
            restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 6/6 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。 / 【进化时】使自己获得『纹章：神纹的罪人·艾尔拉德』。
**结论**
通过

---

### 10964120 《翼天的变貌·奥梅里欧》
**PyAST**
```
card 10964120 "翼天的变貌·奥梅里欧" (Follower, clan=主教, cost=6, atk=3, life=5, rarity=4):
    on_destroy on(self:board<Amulet> All):
        modes Sequence(pick=1):
            option 1:
                deal 3 damage to opponent:board<Follower> Random(2)
            option 2:
                restore 2 life to self:leader
            option 3:
                summon 1 #90061110
    evolve:
        destroy self:board<Amulet> All
```
**真实效果**
已逐卡阅读 PyAST（主教 6费）。
**原文描述**
6费 3/5 | 自己的护符被破坏时，按顺序发动以下1个能力。 / （1）对对手的战场上的随机2个随从造成3点伤害。 / （2）回复自己的主战者2点生命值。 / （3）召唤1个『神圣猎鹰』。 / 【进化时】破坏自己的战场上的所有护符。
**结论**
通过

---

### 10971110 《青锈小卒》
**PyAST**
```
card 10971110 "青锈小卒" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare if no duplicates in your deck:
        select opponent:board<Follower> Choose(1)
        deal 5 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费）。
**原文描述**
1费 1/1 | 【入场曲】若自己的牌组中没有重复卡牌，则选择对手的战场上的1个随从，对其造成5点伤害。 / 【突进】
**结论**
通过

---

### 10971120 《双子无人机少女》
**PyAST**
```
card 10971120 "双子无人机少女" (Follower, clan=超越者, cost=4, atk=3, life=3, rarity=1):
    fanfare:
        summon 1 #90071130
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 3/3 | 【入场曲】召唤1个『解析的创造物』。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10971310 《次元选定》
**PyAST**
```
card 10971310 "次元选定" (Spell, clan=超越者, cost=6, rarity=1):
    on_play:
        modes Choose(pick=1):
            option 1:
                deal 5 damage to opponent:board<Follower> All
            option 2:
                summon 2 #90071150
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 0/0 | 【模式】选择1个能力发动。 / （1）对对手的战场上的所有随从造成5点伤害。 / （2）召唤2个『神秘的创造物』。
**结论**
通过

---

### 10972110 《锻磨保镖》
**PyAST**
```
card 10972110 "锻磨保镖" (Follower, clan=超越者, cost=4, atk=4, life=4, rarity=2):
    keywords: [ward]
    fanfare if no duplicates in your deck:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
        restore 4 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 4费）。
**原文描述**
4费 4/4 | 【入场曲】若自己的牌组中没有重复卡牌，则选择对手的战场上的1个随从，对其造成4点伤害。回复自己的主战者4点生命值。 / 【守护】
**结论**
通过

---

### 10972120 《刀线客》
**PyAST**
```
card 10972120 "刀线客" (Follower, clan=超越者, cost=6, atk=4, life=4, rarity=2):
    fanfare:
        summon 1 #90071120
        summon 1 #90071110
    on_enter on(self:board<Follower> All where has trait 人偶):
        deal 1 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 6费）。
**原文描述**
6费 4/4 | 【入场曲】召唤1个『改良型·悬丝傀儡』和1个『悬丝傀儡』。 / 自己的人偶·随从进入战场时，对对手的主战者造成1点伤害。
**结论**
通过

---

### 10972310 《屈辱流放》
**PyAST**
```
card 10972310 "屈辱流放" (Spell, clan=超越者, cost=1, rarity=2):
    on_play:
        select self:hand Choose(1)
        move $selected to Cemetery
        tutor self:deck<Follower> Random(1) where (has clan 超越者 and has bane)
        if no duplicates in your deck:
            draw 2
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费）。
**原文描述**
1费 0/0 | 选择自己的1张手牌，舍弃该手牌。抽取1张拥有【毁灭】的超越者·随从。之后，若自己的牌组中没有重复卡牌，则抽取2张卡牌。
**结论**
通过

---

### 10973110 《铸铁亲信》
**PyAST**
```
card 10973110 "铸铁亲信" (Follower, clan=超越者, cost=5, atk=3, life=3, rarity=3):
    fanfare:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        if no duplicates in your deck:
            grant_keyword storm to $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费）。
**原文描述**
5费 3/3 | 【入场曲】选择对手的战场上的1个随从，破坏该随从。若自己的牌组中没有重复卡牌，则本随从获得【疾驰】。
**结论**
通过

---

### 10973310 《白牙燐敛 》
**PyAST**
```
card 10973310 "白牙燐敛 " (Spell, clan=超越者, cost=3, rarity=3):
    on_play:
        if no duplicates in your deck:
            destroy opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            destroy $selected
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费）。
**原文描述**
3费 0/0 | 选择对手的战场上的1个随从，破坏该随从。若自己的牌组中没有重复卡牌，则改为破坏对手的战场上的所有随从。
**结论**
通过

---

### 10974110 《束刃的罪人·卡特斯罗特》
**PyAST**
```
card 10974110 "束刃的罪人·卡特斯罗特" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=4):
    keywords: [bane]
    evolve:
        tutor self:deck<Follower> Random(1) where (has clan 超越者 and has bane)
        if no duplicates in your deck:
            gain_crest #10974110

    crest #10974110 (cost=0):
        on_play turn=Self max=1 on(self:board<Follower> All):
            evolve $trigger
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费）。
**原文描述**
1费 1/1 | 【毁灭】 / 【进化时】抽取1张拥有【毁灭】的超越者·随从。之后，若自己的牌组中没有重复卡牌，则使自己获得『纹章：束刃的罪人·卡特斯罗特』。
**结论**
通过

---

### 10974120 《弹哭的变貌·艾兹伊甸》
**PyAST**
```
card 10974120 "弹哭的变貌·艾兹伊甸" (Follower, clan=超越者, cost=7, atk=5, life=5, rarity=4):
    fanfare:
        summon 1 #90074150
    on_enter on(self:board<Follower> All where has trait 创造物):
        destroy opponent:board<Follower> Random(1)
    super_evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 7费）。
**原文描述**
7费 5/5 | 【入场曲】召唤1个『击针看守』。 / 自己的创造物·随从进入战场时，破坏对手的战场上的随机1个随从。 / 【超进化时】发动与【入场曲】相同的能力。
**结论**
通过
