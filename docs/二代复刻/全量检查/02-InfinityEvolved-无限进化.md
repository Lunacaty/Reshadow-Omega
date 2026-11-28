# sv2-02 Infinity Evolved 无限进化 全量检查

### 10201110 《双刀哥布林》
**PyAST**
```
card 10201110 "双刀哥布林" (Follower, clan=中立, cost=1, atk=1, life=1, rarity=1):
    fanfare if count(self:board<Follower> All where is SuperEvolved) >= 1:
        select opponent:board<Follower> Choose(1)
        deal 4 damage to $selected
```
**真实效果**：1费1/1 中立随从。入场曲：若自己场上有至少1个超进化随从，选择1个敌方随从，对其造成4点伤害。

**原文描述**：cost=1, atk=1, life=1 | 【入场曲】若自己的战场上有超进化后的随从，则选择对手的战场上的1个随从，对其造成4点伤害。

**结论**：通过

### 10201310 《逆向变化》
**PyAST**
```
card 10201310 "逆向变化" (Spell, clan=中立, cost=2, rarity=1):
    on_play:
        select any:board<Follower> Choose(1)
        buff $selected +2/-2
```
**真实效果**：2费 中立法术。使用时：选择1个双方场上的随从，使其获得+2/-2。

**原文描述**：cost=2, atk=0, life=0 | 选择战场上的1个随从，使其+2/-2。

**结论**：通过

### 10202110 《女仆天使·切蕾塔》
**PyAST**
```
card 10202110 "女仆天使·切蕾塔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=2):
    keywords: [ward]
    fanfare if ctr:sep >= 1:
        buff $self +0/+3
```
**真实效果**：2费2/2 中立随从。守护。入场曲：若自己的超进化点（SEP）>= 1，使自身获得+0/+3。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】若为超进化已解禁的回合，则本随从+0/+3。
【守护】

**结论**：错误：PyAST判断条件为 `ctr:sep >= 1`（超进化点 >= 1），而原文为“若为超进化已解禁的回合”（超进化点用完后仍应触发）。

### 10203110 《联结的天使·蕾娜》
**PyAST**
```
card 10203110 "联结的天使·蕾娜" (Follower, clan=中立, cost=7, atk=5, life=5, rarity=3):
    evolve:
        evolve self:board<Follower> All where not is Evolved
```
**真实效果**：7费5/5 中立随从。进化时：使自己场上所有未进化的随从进化。

**原文描述**：cost=7, atk=5, life=5 | 【进化时】使自己的战场上的所有进化前的随从进化。

**结论**：通过

### 10203120 《雷火双神·福尼加尔&亚文哈尔》
**PyAST**
```
card 10203120 "雷火双神·福尼加尔&亚文哈尔" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=3):
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            evolve $self
    last_words if is Evolved:
        deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**：2费2/2 中立随从。入场曲 [增效(5)]：若使用时的PP >= 5，使自身进化。谢幕曲：若自身已进化，随机对1个敌方随从造成4点伤害。

**原文描述**：cost=2, atk=2, life=2 | 【爆能强化_5】本随从进化。
【谢幕曲】若本随从为进化后，则对对手的战场上的随机1个随从造成4点伤害。

**结论**：通过

### 10204110 《命运黄昏·奥丁》
**PyAST**
```
card 10204110 "命运黄昏·奥丁" (Follower, clan=中立, cost=7, atk=4, life=2, rarity=4):
    keywords: [storm]
    fanfare:
        select opponent:board Choose(1)
        banish $selected
```
**真实效果**：7费4/2 中立随从。疾驰。入场曲：选择1个敌方场上卡牌（随从或护符），将其消失。

**原文描述**：cost=7, atk=4, life=2 | 【入场曲】选择对手的战场上的1张卡牌，使其消失。
【疾驰】

**结论**：通过

### 10204120 《飓风天业·格里姆尼尔》
**PyAST**
```
card 10204120 "飓风天业·格里姆尼尔" (Follower, clan=中立, cost=3, atk=2, life=3, rarity=4):
    keywords: [ward]
    fanfare:
        gain_crest #10204120

    crest #10204120 (cost=0):
        turn_end turn=Self if count(self:board<Follower> All where is SuperEvolved) >= 1:
            deal 2 damage to opponent:board<Follower> All
```
**真实效果**：3费2/3 中立随从。守护。入场曲：获得纹章 #10204120（自己回合结束时，若自己场上有至少1个超进化随从，对所有敌方随从造成2点伤害）。

**原文描述**：cost=3, atk=2, life=3 | 【入场曲】使自己获得『纹章：飓风天业·格里姆尼尔』。
【守护】 | [纹章] 自己的回合结束时，若自己的战场上有超进化后的随从，则对对手的战场上的所有随从造成2点伤害。

**结论**：通过

### 10211110 《狂野女孩》
**PyAST**
```
card 10211110 "狂野女孩" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=1):
    keywords: [rush]
```
**真实效果**：3费3/3 精灵随从。突进。

**原文描述**：cost=3, atk=3, life=3 | 【突进】

**结论**：通过

### 10211120 《木锤矮人》
**PyAST**
```
card 10211120 "木锤矮人" (Follower, clan=精灵, cost=5, atk=5, life=5, rarity=1):
    fanfare:
        if ctr:combo >= 3:
            deal 4 damage to opponent:board<Follower> All
        else:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
```
**真实效果**：5费5/5 精灵随从。入场曲：若连击数 >= 3，对所有敌方随从造成4点伤害；否则选择1个敌方随从，对其造成4点伤害。

**原文描述**：cost=5, atk=5, life=5 | 【入场曲】选择对手的战场上的1个随从，对其造成4点伤害。【连击_3】改为对对手的战场上的所有随从造成4点伤害。

**结论**：通过

### 10211310 《森林的游行》
**PyAST**
```
card 10211310 "森林的游行" (Spell, clan=精灵, cost=7, rarity=1):
    on_play:
        summon 3 #10011130
```
**真实效果**：7费 精灵法术。使用时：召唤3个 #10011130。

**原文描述**：cost=7, atk=0, life=0 | 召唤3个『温厚的树精』。

**结论**：通过

### 10212110 《热情的精灵·莱昂内尔》
**PyAST**
```
card 10212110 "热情的精灵·莱昂内尔" (Follower, clan=精灵, cost=6, atk=6, life=6, rarity=2):
    keywords: [ward]
    fanfare:
        summon 2 #10112130
```
**真实效果**：6费6/6 精灵随从。守护。入场曲：召唤2个 #10112130。

**原文描述**：cost=6, atk=6, life=6 | 【入场曲】召唤2个『年幼宝石兽』。
【守护】

**结论**：通过

### 10212120 《妖精击剑士》
**PyAST**
```
card 10212120 "妖精击剑士" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=2):
    on_super_evolve zone=Hand on(self:board<Follower> All):
        set_cost $self to 1
    fanfare:
        add_to_hand 1 #90011110
```
**真实效果**：2费2/2 精灵随从。在手牌中时，当自己场上的随从超进化时，使自身费用变为1。入场曲：将1张 #90011110 加入手牌。

**原文描述**：cost=2, atk=2, life=2 | 在手牌中发动。自己的随从超进化时，使本卡牌的费用变为1。
【入场曲】将1张『妖精』加入手牌。

**结论**：通过

### 10212310 《来自树上的偷袭》
**PyAST**
```
card 10212310 "来自树上的偷袭" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        if ctr:combo >= 3:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
        else:
            repeat 1 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**：1费 精灵法术。使用时：若连击数 >= 3，重复2次“随机对1个敌方随从造成2点伤害”；否则执行1次“随机对1个敌方随从造成2点伤害”。

**原文描述**：cost=1, atk=0, life=0 | 发动1次「对对手的战场上的随机1个随从造成2点伤害」。【连击_3】改为发动2次。

**结论**：通过

### 10213110 《森林骑士道·辛西亚》
**PyAST**
```
card 10213110 "森林骑士道·辛西亚" (Follower, clan=精灵, cost=4, atk=4, life=3, rarity=3):
    fanfare:
        summon 2 #90011110
    evolve:
        buff self:board<Follower> All where has trait 妖精 +1/+0
```
**真实效果**：4费4/3 精灵随从。入场曲：召唤2个 #90011110。进化时：使自己场上所有具有“妖精”特征的随从获得+1/+0。

**原文描述**：cost=4, atk=4, life=3 | 【入场曲】召唤2个『妖精』。
【进化时】使自己的战场上的所有妖精·随从+1/+0。

**结论**：通过

### 10213310 《花园的指引》
**PyAST**
```
card 10213310 "花园的指引" (Spell, clan=精灵, cost=2, rarity=3):
    on_play:
        if ctr:fuse_count >= 1:
            draw 2
        else:
            draw 1
```
**真实效果**：2费 精灵法术。使用时：若融合次数 >= 1，抽2张牌；否则抽1张牌。

**原文描述**：cost=2, atk=0, life=0 | 【融合】精灵·卡牌
抽取1张卡牌。若已与本卡牌【融合】，则改为抽取2张。

**结论**：错误：PyAST缺少【融合】精灵·卡牌的融合声明（仅判断了 `ctr:fuse_count >= 1`）。

### 10214110 《翅翼女王·提泰妮娅》
**PyAST**
```
card 10214110 "翅翼女王·提泰妮娅" (Follower, clan=精灵, cost=4, atk=2, life=2, rarity=4):
    fanfare:
        summon 1 #90011110
        gain_crest #10214110
    evolve:
        select opponent:board<Follower> Choose(1)
        transform $selected into #90011110

    crest #10214110 (cost=0):
        turn_start turn=Self:
            add_to_hand 1 #90011110
```
**真实效果**：4费2/2 精灵随从。入场曲：召唤1个 #90011110，并获得纹章 #10214110（自己回合开始时，将1张 #90011110 加入手牌）。进化时：选择1个敌方随从，将其变身为 #90011110。

**原文描述**：cost=4, atk=2, life=2 | 【入场曲】召唤1个『妖精』。使自己获得『纹章：翅翼女王·提泰妮娅』。
【进化时】选择对手的战场上的1个随从，使其变身为『妖精』。 | [纹章] 自己的回合开始时，将1张『妖精』加入手牌。

**结论**：通过

### 10214120 《缠绕密林·丽梅格》
**PyAST**
```
card 10214120 "缠绕密林·丽梅格" (Follower, clan=精灵, cost=7, atk=7, life=7, rarity=4):
    fanfare:
        select opponent:board<Follower> Choose(2)
        grant_keyword cannot_attack to $selected [dur=UntilEndOfOpponentTurn]
    super_evolve:
        select opponent:board<Follower> Choose(2)
        grant_ability to $selected:
            turn_end:
                deal 1 damage to self:leader
                deal 2 damage to $self
```
**真实效果**：7费7/7 精灵随从。入场曲：选择2个敌方随从，使其获得“无法攻击”（持续至敌方回合结束）。超进化时：选择2个敌方随从，赋予其能力“回合结束时，对自己的主战者造成1点伤害，并对自身造成2点伤害”。

**原文描述**：cost=7, atk=7, life=7 | 【入场曲】选择对手的战场上的2个随从，对手的回合结束前，使其获得「无法攻击随从或主战者」。
【超进化时】选择对手的战场上的2个随从，使其获得「回合结束时，对自己的主战者造成1点伤害，对本随从造成2点伤害」。

**结论**：通过

### 10221110 《扳机女仆·赛莉亚》
**PyAST**
```
card 10221110 "扳机女仆·赛莉亚" (Follower, clan=皇家护卫, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        deal 1 damage to opponent:board<Follower> Random(2)
```
**真实效果**：2费2/1 皇家护卫随从。入场曲：随机对2个敌方随从造成1点伤害。

**原文描述**：cost=2, atk=2, life=1 | 【入场曲】对对手的战场上的随机2个随从造成1点伤害。

**结论**：通过

### 10221120 《暗斗的忍者大师》
**PyAST**
```
card 10221120 "暗斗的忍者大师" (Follower, clan=皇家护卫, cost=5, atk=4, life=5, rarity=1):
    keywords: [ambush]
```
**真实效果**：5费4/5 皇家护卫随从。潜伏。

**原文描述**：cost=5, atk=4, life=5 | 【潜行】

**结论**：通过

### 10221310 《商谈成立》
**PyAST**
```
card 10221310 "商谈成立" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play:
        draw 2
        draw 1 [owner=Opponent]
```
**真实效果**：2费 皇家护卫法术。使用时：自己抽2张牌，对手抽1张牌。

**原文描述**：cost=2, atk=0, life=0 | 抽取2张卡牌。对手抽取1张卡牌。

**结论**：通过

### 10222110 《无畏的副团长·格尔德》
**PyAST**
```
card 10222110 "无畏的副团长·格尔德" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    keywords: [ward]
    turn_end turn=Self if count(self:board<Follower> All where is SuperEvolved) >= 1:
        buff self:board<Follower> All +1/+1
```
**真实效果**：3费3/3 皇家护卫随从。守护。自己回合结束时，若自己场上有至少1个超进化随从，使自己场上所有随从获得+1/+1。

**原文描述**：cost=3, atk=3, life=3 | 【守护】
自己的回合结束时，若自己的战场上有超进化后的随从，则使自己的战场上的所有随从+1/+1。

**结论**：通过

### 10222120 《平凡骑士·拉奇尔》
**PyAST**
```
card 10222120 "平凡骑士·拉奇尔" (Follower, clan=皇家护卫, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        tutor self:deck<Spell> Random(1)
    evolve:
        recover_pp 2
```
**真实效果**：4费3/3 皇家护卫随从。入场曲：从自己牌库随机检索1张法术牌。进化时：回复2点PP。

**原文描述**：cost=4, atk=3, life=3 | 【入场曲】抽取1张法术。
【进化时】回复自己2点能量点。

**结论**：通过

### 10222310 《三将姬的乱击》
**PyAST**
```
card 10222310 "三将姬的乱击" (Spell, clan=皇家护卫, cost=2, rarity=2):
    on_play [enhance(4)]:
        if ctr:pp_at_play >= 4:
            deal 4 damage to opponent:board<Follower> Random(3)
        else:
            deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**：2费 皇家护卫法术。使用时 [增效(4)]：若使用时的PP >= 4，随机对3个敌方随从造成4点伤害；否则随机对1个敌方随从造成4点伤害。

**原文描述**：cost=2, atk=0, life=0 | 对对手的战场上的随机1个随从造成4点伤害。
【爆能强化_4】改为对对手的战场上的随机3个随从造成4点伤害。

**结论**：通过

### 10223110 《剑士公主·萝泽》
**PyAST**
```
card 10223110 "剑士公主·萝泽" (Follower, clan=皇家护卫, cost=3, atk=3, life=2, rarity=3):
    keywords: [rush]
    fanfare [enhance(5)]:
        if ctr:pp_at_play >= 5:
            tutor self:deck<Follower> Random(1) where (has clan 皇家护卫 and prop:Cost <= 2)
            set_cost $created to 0
    strike if (not is CurrentAttackHitLeader and is Damaged($opposing)):
        destroy $opposing
```
**真实效果**：3费3/2 皇家护卫随从。突进。入场曲 [增效(5)]：若使用时的PP >= 5，从自己牌库随机检索1张费用 <= 2的皇家护卫随从，并使其费用变为0。攻击时：若本次攻击未击中主战者且交战的敌方随从已受伤，破坏该敌方随从。

**原文描述**：cost=3, atk=3, life=2 | 【爆能强化_5】抽取1张费用为2或以下的皇家护卫·随从，使其费用变为0。
【突进】
【攻击时】若攻击受伤的随从，则破坏交战对手。

**结论**：通过

### 10223120 《假日中的王女·普莉姆》
**PyAST**
```
card 10223120 "假日中的王女·普莉姆" (Follower, clan=皇家护卫, cost=2, atk=1, life=1, rarity=3):
    keywords: [ambush]
    fanfare:
        add_to_hand 1 #90023110
    super_evolve:
        buff self:board<Follower> other All +1/+1
```
**真实效果**：2费1/1 皇家护卫随从。潜伏。入场曲：将1张 #90023110 加入手牌。超进化时：使自己场上其他所有随从获得+1/+1。

**原文描述**：cost=2, atk=1, life=1 | 【入场曲】将1张『安静的女仆·诺嘉』加入手牌。
【潜行】
【超进化时】使自己的战场上的其他所有随从+1/+1。

**结论**：通过

### 10224110 《静寂的安纳提玛·吉尔达利娅》
**PyAST**
```
card 10224110 "静寂的安纳提玛·吉尔达利娅" (Follower, clan=皇家护卫, cost=6, atk=4, life=4, rarity=4):
    traits: [安纳提玛]
    fanfare [rally(20)]:
        super_evolve $self
    on_enter on(self:board<Follower> other All):
        deal 1 damage to opponent:board<Follower> All
    on_evolve on($self):
        summon 2 #90021120
        grant_keyword rush to $created
```
**真实效果**：6费4/4 皇家护卫随从（安纳提玛）。入场曲 [协作(20)]：使自身超进化。其他自己的随从进场时：对所有敌方随从造成1点伤害。自身进化时：召唤2个 #90021120，并使其获得突进。

**原文描述**：cost=6, atk=4, life=4 | 【入场曲】【协作_20】本随从超进化。
自己的其他随从进入战场时，对对手的战场上的所有随从造成1点伤害。
本随从进化时，召唤2个『铁甲骑士』，使其获得【突进】。

**结论**：通过

### 10224120 《雷维翁超越者·尤里乌斯》
**PyAST**
```
card 10224120 "雷维翁超越者·尤里乌斯" (Follower, clan=皇家护卫, cost=8, atk=5, life=7, rarity=4):
    traits: [雷维翁]
    fanfare:
        summon 2 #90021110 [owner=Opponent]
    on_enter on(opponent:board<Follower> All):
        grant_keyword cannot_attack to $trigger [dur=UntilEndOfOpponentTurn]
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**：8费5/7 皇家护卫随从（雷维翁）。入场曲：在对手场上召唤2个 #90021110。敌方随从进场时：使其获得“无法攻击”（持续至敌方回合结束），对敌方主战者造成1点伤害，回复自己主战者1点生命值。

**原文描述**：cost=8, atk=5, life=7 | 【入场曲】在对手的战场上召唤2个『骑士』。
对手的随从进入战场时，对手的回合结束前，使其获得「无法攻击随从或主战者」。对对手的主战者造成1点伤害。回复自己的主战者1点生命值。

**结论**：通过

### 10231110 《憧憬的魔女·梅薇》
**PyAST**
```
card 10231110 "憧憬的魔女·梅薇" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        add_to_hand 1 #10031210
        if count(self:board<Follower> All where is SuperEvolved) >= 1:
            gain_earth_sigil 2
```
**真实效果**：2费2/2 巫师随从。入场曲：将1张 #10031210 加入手牌；若自己场上有至少1个超进化随从，获得2层土之印。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】将1张『魔女的炼金炉』加入手牌。若自己的战场上有超进化后的随从，则使自己的战场上的土之印+2。

**结论**：通过

### 10231120 《魔导图书管理员》
**PyAST**
```
card 10231120 "魔导图书管理员" (Follower, clan=巫师, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select self:hand Choose(1)
        return_to_deck $selected
        tutor self:deck<Spell> Random(1)
```
**真实效果**：2费2/2 巫师随从。入场曲：选择1张手牌放回牌库，从自己牌库随机检索1张法术牌。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】选择自己的1张手牌，使其返回牌组。抽取1张法术。

**结论**：通过

### 10231310 《冰锥穿击》
**PyAST**
```
card 10231310 "冰锥穿击" (Spell, clan=巫师, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        pay earth_sigil(1):
            deal 2 damage to opponent:leader
```
**真实效果**：4费 巫师法术。使用时：选择1个敌方随从将其破坏；消耗1层土之印，对敌方主战者造成2点伤害。

**原文描述**：cost=4, atk=0, life=0 | 选择对手的战场上的1个随从，破坏该随从。【土之秘术_1】对对手的主战者造成2点伤害。

**结论**：通过

### 10232110 《否定的咏唱·芭赛特》
**PyAST**
```
card 10232110 "否定的咏唱·芭赛特" (Follower, clan=巫师, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        summon 2 #90032110
    evolve:
        gain_crest #10232110

    crest #10232110 (cost=0):
        turn_start turn=Self:
            summon 1 #90032110
```
**真实效果**：5费4/4 巫师随从。入场曲：召唤2个 #90032110。进化时：获得纹章 #10232110（自己回合开始时，召唤1个 #90032110）。

**原文描述**：cost=5, atk=4, life=4 | 【入场曲】召唤2个『洋葱军团兵』。
【进化时】使自己获得『纹章：否定的咏唱·芭赛特』。 | [纹章] 自己的回合开始时，召唤1个『洋葱军团兵』。

**结论**：通过

### 10232120 《调香的魔法师》
**PyAST**
```
card 10232120 "调香的魔法师" (Follower, clan=巫师, cost=4, atk=3, life=3, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
        gain_earth_sigil 1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**：4费3/3 巫师随从。入场曲：选择1个敌方随从对其造成3点伤害，获得1层土之印。进化时：再次触发自身的入场曲（OnPlay）能力。

**原文描述**：cost=4, atk=3, life=3 | 【入场曲】选择对手的战场上的1个随从，对其造成3点伤害。使自己的战场上的土之印+1。
【进化时】发动与【入场曲】相同的能力。

**结论**：通过

### 10232310 《混沌赤焰》
**PyAST**
```
card 10232310 "混沌赤焰" (Spell, clan=巫师, cost=3, rarity=2):
    on_spellboost:
        counter X on $self by 1
    on_play:
        deal ctr:X damage to opponent:board<Follower> All split
    aura:
        counter X on $self = 0
```
**真实效果**：3费 巫师法术。魔力增幅时：X+1（初始X=0）。使用时：对所有敌方随从分配造成X点伤害。

**原文描述**：cost=3, atk=0, life=0 | X起始为0。
【魔力增幅时】使本卡牌的X+1。
对对手的战场上的所有随从分配X点伤害。

**结论**：通过

### 10233110 《玛纳利亚剑士·欧文》
**PyAST**
```
card 10233110 "玛纳利亚剑士·欧文" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=3):
    traits: [玛纳利亚]
    keywords: [ward]
    clash:
        spellboost self:hand All by 1
    evolve:
        tutor self:deck<Follower> Random(2)
```
**真实效果**：3费3/3 巫师随从（玛纳利亚）。守护。交战时：使自己所有手牌魔力增幅1次。进化时：从自己牌库随机检索2张随从。

**原文描述**：cost=3, atk=3, life=3 | 【守护】
【交战时】使自己的所有手牌发动1次魔力增幅。
【进化时】抽取2张随从。

**结论**：通过

### 10233310 《帕梅拉的舞蹈》
**PyAST**
```
card 10233310 "帕梅拉的舞蹈" (Spell, clan=巫师, cost=2, rarity=3):
    on_play:
        gain_earth_sigil 1
        gain_crest #10233310

    crest #10233310 (cost=0):
        countdown(1)
        turn_end turn=Self:
            draw 1
            pay earth_sigil(10):
                set_stats self:board<Follower> All to (prop:Attack * 2)/(prop:Life * 2)
```
**真实效果**：2费 巫师法术。使用时：获得1层土之印，并获得纹章 #10233310（倒数1；自己回合结束时，抽1张牌，并消耗10层土之印使自己场上所有随从的攻击力与生命值翻倍）。

**原文描述**：cost=2, atk=0, life=0 | 使自己的战场上的土之印+1。使自己获得『纹章：帕梅拉的舞蹈』。 | [纹章] 【吟唱_1】
自己的回合结束时，抽取1张卡牌。【土之秘术_10】使自己的战场上的所有随从的攻击力/生命值变为2倍。

**结论**：通过

### 10234110 《暴食的安纳提玛·拉拉安瑟姆》
**PyAST**
```
card 10234110 "暴食的安纳提玛·拉拉安瑟姆" (Follower, clan=巫师, cost=8, atk=5, life=5, rarity=4):
    traits: [安纳提玛]
    keywords: [aura]
    last_words [earth_rite(2)]:
        summon 1 #10234110
    super_evolve:
        select opponent:board<Follower> Choose(2)
        destroy $selected
```
**真实效果**：8费5/5 巫师随从（安纳提玛）。灵气。谢幕曲 [土之秘术(2)]：召唤1个 #10234110。超进化时：选择2个敌方随从并将其破坏。

**原文描述**：cost=8, atk=5, life=5 | 【灵气】
【谢幕曲】【土之秘术_2】召唤1个『暴食的安纳提玛·拉拉安瑟姆』。
【超进化时】选择对手的战场上的2个随从，破坏这些随从。

**结论**：通过

### 10234120 《精金炼金术师·诺曼》
**PyAST**
```
card 10234120 "精金炼金术师·诺曼" (Follower, clan=巫师, cost=6, atk=5, life=5, rarity=4):
    traits: [玛纳利亚]
    fanfare [earth_rite(1)]:
        modes Choose(pick=1):
            option 1:
                summon 1 #90031120
                grant_keyword barrier to $created
            option 2:
                draw 3
            option 3:
                restore 4 life to self:leader
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**：6费5/5 巫师随从（玛纳利亚）。入场曲 [土之秘术(1)]：抉择1项：1) 召唤1个 #90031120 并使其获得屏障；2) 抽3张牌；3) 回复自己主战者4点生命值。进化时：再次触发自身的入场曲（OnPlay）能力。

**原文描述**：cost=6, atk=5, life=5 | 【入场曲】【土之秘术_1】【模式】选择1个能力发动。
（1）召唤1个『守护者巨像』，使其获得【屏障】。
（2）抽取3张卡牌。
（3）回复自己的主战者4点生命值。
【进化时】发动与【入场曲】相同的能力。

**结论**：通过

### 10241110 《庇护的智龙》
**PyAST**
```
card 10241110 "庇护的智龙" (Follower, clan=龙族, cost=10, atk=4, life=4, rarity=1):
    on_super_evolve zone=Hand on(self:board<Follower> All):
        modify_cost $self by -3
    fanfare:
        summon 1 #90041120
```
**真实效果**：10费4/4 龙族随从。在手牌中时，当自己场上的随从超进化时，使自身费用-3。入场曲：召唤1个 #90041120。

**原文描述**：cost=10, atk=4, life=4 | 在手牌中发动。自己的随从超进化时，使本卡牌的费用-3。
【入场曲】召唤1个『巨翼飞龙』。

**结论**：通过

### 10241120 《飞跃的银白幼龙》
**PyAST**
```
card 10241120 "飞跃的银白幼龙" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare if overflow:
        draw 1
```
**真实效果**：1费1/1 龙族随从。突进。入场曲：若处于觉醒状态，抽1张牌。

**原文描述**：cost=1, atk=1, life=1 | 【入场曲】若为【觉醒】，则抽取1张卡牌。
【突进】

**结论**：通过

### 10241310 《虎鲸的呼声》
**PyAST**
```
card 10241310 "虎鲸的呼声" (Spell, clan=龙族, cost=2, rarity=1):
    on_play:
        summon 1 #90041130
        if overflow:
            bounce card:#10241310@self:deck Random(1)
```
**真实效果**：2费 龙族法术。使用时：召唤1个 #90041130；若处于觉醒状态，从自己牌库随机将1张 #10241310 返回手牌。

**原文描述**：cost=2, atk=0, life=0 | 召唤1个『大海虎鲸』。若为【觉醒】，则抽取1张『虎鲸的呼声』。

**结论**：通过

### 10242110 《宿愿的龙人公主》
**PyAST**
```
card 10242110 "宿愿的龙人公主" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=2):
    fanfare if count(self:board<Follower> All where is SuperEvolved) >= 1:
        draw 2
```
**真实效果**：2费2/2 龙族随从。入场曲：若自己场上有至少1个超进化随从，抽2张牌。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】若自己的战场上有超进化后的随从，则抽取2张卡牌。

**结论**：通过

### 10242120 《身经百战的鱼人》
**PyAST**
```
card 10242120 "身经百战的鱼人" (Follower, clan=龙族, cost=5, atk=3, life=3, rarity=2):
    fanfare:
        summon 2 #90041130
    evolve:
        summon 1 #90041130
```
**真实效果**：5费3/3 龙族随从。入场曲：召唤2个 #90041130。进化时：召唤1个 #90041130。

**原文描述**：cost=5, atk=3, life=3 | 【入场曲】召唤2个『大海虎鲸』。
【进化时】召唤1个『大海虎鲸』。

**结论**：通过

### 10242210 《炎龙之剑》
**PyAST**
```
card 10242210 "炎龙之剑" (Amulet, clan=龙族, cost=1, rarity=2):
    engage [engage(1)]:
        destroy $self
        select self:board<Follower> Choose(1)
        buff $selected +1/+1
        grant_ability to $selected:
            last_words:
                summon 1 #10242210
```
**真实效果**：1费 龙族护符。起动 [1费]：破坏自身，选择1个己方随从，使其获得+1/+1，并赋予其“谢幕曲：召唤1个 #10242210”。

**原文描述**：cost=1, atk=0, life=0 | 费用1【启动】破坏本卡牌。选择自己的战场上的1个随从，使其+1/+1且获得「【谢幕曲】召唤1张『炎龙之剑』」。

**结论**：通过

### 10243110 《苍海的制裁·尼普顿》
**PyAST**
```
card 10243110 "苍海的制裁·尼普顿" (Follower, clan=龙族, cost=7, atk=5, life=5, rarity=3):
    keywords: [ward]
    fanfare:
        gain_crest #10243110
        summon 2 #90041130
    super_evolve:
        summon 2 #90041130

    crest #10243110 (cost=0):
        on_enter on(self:board<Follower> All where has trait 海洋):
            restore 1 life to self:leader
```
**真实效果**：7费5/5 龙族随从。守护。入场曲：获得纹章 #10243110（自己具有“海洋”特征的随从进场时，回复自己主战者1点生命值），召唤2个 #90041130。超进化时：召唤2个 #90041130。

**原文描述**：cost=7, atk=5, life=5 | 【入场曲】使自己获得『纹章：苍海的制裁·尼普顿』。召唤2个『大海虎鲸』。
【守护】
【超进化时】召唤2个『大海虎鲸』。 | [纹章] 自己的海洋·随从进入战场时，回复自己的主战者1点生命值。

**结论**：通过

### 10243310 《龙骑突击》
**PyAST**
```
card 10243310 "龙骑突击" (Spell, clan=龙族, cost=6, rarity=3):
    on_play:
        select self:hand Choose(1)
        modify_cost $selected by -2
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**：6费 龙族法术。使用时：选择1张手牌使其费用-2，对所有敌方随从造成3点伤害。

**原文描述**：cost=6, atk=0, life=0 | 选择自己的1张手牌，使其费用-2。对对手的战场上的所有随从造成3点伤害。

**结论**：通过

### 10244110 《银冰龙少女·菲琳》
**PyAST**
```
card 10244110 "银冰龙少女·菲琳" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=4):
    keywords: [bane]
    fanfare if overflow:
        add_to_hand 1 #90044310
    evolve:
        deal 1 damage to opponent:board<Follower> All
```
**真实效果**：2费2/2 龙族随从。必杀。入场曲：若处于觉醒状态，将1张 #90044310 加入手牌。进化时：对所有敌方随从造成1点伤害。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】若为【觉醒】，则将1张『银冰吐息』加入手牌。
【毁灭】
【进化时】对对手的战场上的所有随从造成1点伤害。

**结论**：通过

### 10244120 《绚丽凤凰·小凤》
**PyAST**
```
card 10244120 "绚丽凤凰·小凤" (Follower, clan=龙族, cost=8, atk=4, life=4, rarity=4):
    fanfare:
        halve_cost self:deck All
```
**真实效果**：8费4/4 龙族随从。入场曲：使自己牌库中所有卡牌的费用减半。

**原文描述**：cost=8, atk=4, life=4 | 【入场曲】使自己的牌组中的所有卡牌的费用变为一半。

**结论**：通过

### 10251110 《银色子弹·雷文》
**PyAST**
```
card 10251110 "银色子弹·雷文" (Follower, clan=梦魇, cost=5, atk=3, life=4, rarity=1):
    keywords: [bane]
    evolve:
        select opponent:board<Follower> Choose(2)
        destroy $selected
        deal 2 damage to self:leader
```
**真实效果**：5费3/4 梦魇随从。必杀。进化时：选择2个敌方随从将其破坏，对自己主战者造成2点伤害。

**原文描述**：cost=5, atk=3, life=4 | 【毁灭】
【进化时】选择对手的战场上的2个随从，破坏这些随从。对自己的主战者造成2点伤害。

**结论**：通过

### 10251120 《怨恨的栽培者》
**PyAST**
```
card 10251120 "怨恨的栽培者" (Follower, clan=梦魇, cost=1, atk=1, life=1, rarity=1):
    last_words:
        add_to_hand 1 #90051130
```
**真实效果**：1费1/1 梦魇随从。谢幕曲：将1张 #90051130 加入手牌。

**原文描述**：cost=1, atk=1, life=1 | 【谢幕曲】将1张『怨灵』加入手牌。

**结论**：通过

### 10251310 《诅咒派对》
**PyAST**
```
card 10251310 "诅咒派对" (Spell, clan=梦魇, cost=2, rarity=1):
    on_play:
        add_to_hand 1 #90051130
        add_to_hand 1 #90051110
        add_to_hand 1 #90051140
```
**真实效果**：2费 梦魇法术。使用时：将1张 #90051130、1张 #90051110、1张 #90051140 加入手牌。

**原文描述**：cost=2, atk=0, life=0 | 将1张『怨灵』和1张『骸骨士兵』和1张『腐臭的僵尸』加入手牌。

**结论**：通过

### 10252110 《爆破之翼·圮尤拉》
**PyAST**
```
card 10252110 "爆破之翼·圮尤拉" (Follower, clan=梦魇, cost=3, atk=2, life=4, rarity=2):
    keywords: [rush]
    on_super_evolve on(self:board<Follower> other All):
        buff $trigger +2/+0
        buff $self +2/+0
```
**真实效果**：3费2/4 梦魇随从。突进。其他自己的随从超进化时：使触发该效果的随从和自身各获得+2/+0。

**原文描述**：cost=3, atk=2, life=4 | 【突进】
自己的其他随从超进化时，使该随从和本随从+2/+0。

**结论**：通过

### 10252120 《尸兵》
**PyAST**
```
card 10252120 "尸兵" (Follower, clan=梦魇, cost=6, atk=3, life=3, rarity=2):
    fanfare:
        summon 2 #90051140
```
**真实效果**：6费3/3 梦魇随从。入场曲：召唤2个 #90051140。

**原文描述**：cost=6, atk=3, life=3 | 【入场曲】召唤2个『腐臭的僵尸』。

**结论**：通过

### 10252310 《使唤蝙蝠》
**PyAST**
```
card 10252310 "使唤蝙蝠" (Spell, clan=梦魇, cost=2, rarity=2):
    on_play:
        summon 2 #90051120
```
**真实效果**：2费 梦魇法术。使用时：召唤2个 #90051120。

**原文描述**：cost=2, atk=0, life=0 | 召唤2个『蝙蝠』。

**结论**：通过

### 10253110 《悲惨战争·萝拉》
**PyAST**
```
card 10253110 "悲惨战争·萝拉" (Follower, clan=梦魇, cost=3, atk=3, life=2, rarity=3):
    fanfare:
        select self:board<Follower> other Choose(1)
        grant_keyword bane to $selected
    super_evolve:
        select self:board<Follower> other Choose(1)
        grant_keyword storm to $selected
```
**真实效果**：3费3/2 梦魇随从。入场曲：选择1个其他己方随从，使其获得必杀。超进化时：选择1个其他己方随从，使其获得疾驰。

**原文描述**：cost=3, atk=3, life=2 | 【入场曲】选择自己的战场上的1个其他随从，使其获得【毁灭】。
【超进化时】选择自己的战场上的1个其他随从，使其获得【疾驰】。

**结论**：通过

### 10253120 《夜曲将军·艾瑟拉》
**PyAST**
```
card 10253120 "夜曲将军·艾瑟拉" (Follower, clan=梦魇, cost=4, atk=1, life=3, rarity=3):
    keywords: [storm]
    fanfare:
        buff $self +count(self:board<Follower> other All)/+0
        deal 2 damage to self:leader
```
**真实效果**：4费1/3 梦魇随从。疾驰。入场曲：使自身获得+X/+0（X为自己场上其他随从的数量），对自己主战者造成2点伤害。

**原文描述**：cost=4, atk=1, life=3 | 【入场曲】本随从+X/+0。X为自己的战场上的其他随从的张数。对自己的主战者造成2点伤害。
【疾驰】

**结论**：通过

### 10254110 《双轮夜行·吟雪&夕月》
**PyAST**
```
card 10254110 "双轮夜行·吟雪&夕月" (Follower, clan=梦魇, cost=9, atk=5, life=9, rarity=4):
    fanfare:
        modes Choose(pick=1):
            option 1:
                summon 4 #90054130
            option 2:
                destroy opponent:board<Follower> Random(4)
                restore 4 life to self:leader
```
**真实效果**：9费5/9 梦魇随从。入场曲：抉择1项：1) 召唤4个 #90054130；2) 随机破坏4个敌方随从，回复自己主战者4点生命值。

**原文描述**：cost=9, atk=5, life=9 | 【入场曲】【模式】选择1个能力发动。
（1）召唤4个『一尾狐』。
（2）破坏对手的战场上的随机4个随从。回复自己的主战者4点生命值。

**结论**：通过

### 10254120 《流动堕落的冥河·凯伦》
**PyAST**
```
card 10254120 "流动堕落的冥河·凯伦" (Follower, clan=梦魇, cost=5, atk=4, life=4, rarity=4):
    fanfare:
        reanimate(2) +departed
        reanimate(1) +departed
    on_enter on(self:board<Follower> All where has trait 亡者):
        grant_keyword ward to $trigger
    super_evolve:
        gain_crest #10254120

    crest #10254120 (cost=0):
        countdown(2)
        turn_start turn=Self:
            reanimate(3) +departed
```
**真实效果**：5费4/4 梦魇随从。入场曲：通灵(2)+亡者、通灵(1)+亡者。自己具有“亡者”特征的随从进场时：使其获得守护。超进化时：获得纹章 #10254120（倒数2；自己回合开始时，通灵(3)+亡者）。

**原文描述**：cost=5, atk=4, life=4 | 【入场曲】发动【亡者召还_2】和【亡者召还_1】。
自己的亡者·随从进入战场时，使其获得【守护】。
【超进化时】使自己获得『纹章：流动堕落的冥河·凯伦』。 | [纹章] 【吟唱_2】
自己的回合开始时，发动【亡者召还_3】。

**结论**：通过

### 10261110 《粉碎的圣职者》
**PyAST**
```
card 10261110 "粉碎的圣职者" (Follower, clan=主教, cost=3, atk=2, life=4, rarity=1):
    keywords: [ward]
    evolve:
        select opponent:board<Follower> Choose(1) where is SuperEvolved
        destroy $selected
```
**真实效果**：3费2/4 主教随从。守护。进化时：选择1个敌方超进化随从并将其破坏。

**原文描述**：cost=3, atk=2, life=4 | 【守护】
【进化时】选择对手的战场上的1个超进化后的随从，破坏该随从。

**结论**：通过

### 10261120 《恶意的神谕·达姆斯》
**PyAST**
```
card 10261120 "恶意的神谕·达姆斯" (Follower, clan=主教, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        grant_ability to $selected:
            turn_end turn=Self:
                destroy $self
```
**真实效果**：2费2/2 主教随从。入场曲：选择1个敌方随从，赋予其能力“自己回合结束时，破坏自身”。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】选择对手的战场上的1个随从，使其获得「自己的回合结束时，破坏本卡牌」。

**结论**：通过

### 10261210 《流光香炉》
**PyAST**
```
card 10261210 "流光香炉" (Amulet, clan=主教, cost=2, rarity=1):
    engage [engage(1)]:
        destroy $self
        restore 4 life to self:leader
```
**真实效果**：2费 主教护符。起动 [1费]：破坏自身，回复自己主战者4点生命值。

**原文描述**：cost=2, atk=0, life=0 | 费用1【启动】破坏本卡牌。回复自己的主战者4点生命值。

**结论**：通过

### 10262110 《弹幕驱魔人·珂蕾特》
**PyAST**
```
card 10262110 "弹幕驱魔人·珂蕾特" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=2):
    fanfare:
        if count(self:board<Amulet> All) >= 2:
            repeat 2 times:
                deal 2 damage to opponent:board<Follower> Random(1)
        else:
            repeat 1 times:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**：3费2/2 主教随从。入场曲：若自己场上的护符数量 >= 2，重复2次“随机对1个敌方随从造成2点伤害”；否则执行1次“随机对1个敌方随从造成2点伤害”。

**原文描述**：cost=3, atk=2, life=2 | 【入场曲】发动1次「对对手的战场上的随机1个随从造成2点伤害」。若自己的战场上的护符的张数为2张或以上，则改为发动2次。

**结论**：通过

### 10262120 《有洁癖的审判者》
**PyAST**
```
card 10262120 "有洁癖的审判者" (Follower, clan=主教, cost=5, atk=4, life=4, rarity=2):
    fanfare:
        select opponent:board<Follower> Choose(1)
        banish $selected
```
**真实效果**：5费4/4 主教随从。入场曲：选择1个敌方随从将其消失。

**原文描述**：cost=5, atk=4, life=4 | 【入场曲】选择对手的战场上的1个随从，使其消失。

**结论**：通过

### 10262310 《神圣守护》
**PyAST**
```
card 10262310 "神圣守护" (Spell, clan=主教, cost=1, rarity=2):
    on_play:
        select self:board<Follower> Choose(1) where has ward
        buff $selected +0/+1
        deal prop:Life($selected) damage to opponent:board<Follower> Random(1)
```
**真实效果**：1费 主教法术。使用时：选择1个具有守护的己方随从，使其获得+0/+1，随机对1个敌方随从造成等同于该随从生命值的伤害。

**原文描述**：cost=1, atk=0, life=0 | 选择自己的战场上的1个拥有【守护】的随从，使其+0/+1。对对手的战场上的随机1个随从造成X点伤害。X为选择的随从的生命值。

**结论**：通过

### 10263110 《速断之刃·阿尼耶丝》
**PyAST**
```
card 10263110 "速断之刃·阿尼耶丝" (Follower, clan=主教, cost=5, atk=3, life=4, rarity=3):
    keywords: [storm]
    strike if count(self:board<Amulet> All) >= 2:
        destroy opponent:board<Follower> Random(1) where other than $opposing
```
**真实效果**：5费3/4 主教随从。疾驰。攻击时：若自己场上的护符数量 >= 2，随机破坏1个除交战随从以外的敌方随从。

**原文描述**：cost=5, atk=3, life=4 | 【疾驰】
【攻击时】若自己的战场上的护符的张数为2张或以上，则破坏对手的战场上的随机1个非交战对手的随从。

**结论**：通过

### 10263310 《疯狂的恩宠》
**PyAST**
```
card 10263310 "疯狂的恩宠" (Spell, clan=主教, cost=4, rarity=3):
    on_play:
        restore 10 life to self:leader
        gain_crest #10263310

    crest #10263310 (cost=0):
        countdown(2)
        last_words:
            deal 10 damage to self:leader
```
**真实效果**：4费 主教法术。使用时：回复自己主战者10点生命值，获得纹章 #10263310（倒数2；谢幕曲：对自己主战者造成10点伤害）。

**原文描述**：cost=4, atk=0, life=0 | 回复自己的主战者10点生命值。使自己获得『纹章：疯狂的恩宠』。 | [纹章] 【吟唱_2】
【谢幕曲】对自己的主战者造成10点伤害。

**结论**：通过

### 10264110 《天之守护神·埃忒耳》
**PyAST**
```
card 10264110 "天之守护神·埃忒耳" (Follower, clan=主教, cost=7, atk=2, life=4, rarity=4):
    keywords: [ward]
    fanfare:
        move self:deck<Follower> distinct Random(3) where prop:Cost <= 3 to Board
    super_evolve:
        buff self:board<Follower> other All +0/+2
        grant_keyword aura to self:board<Follower> other All
```
**真实效果**：7费2/4 主教随从。守护。入场曲：从自己牌库随机将3张不同名且费用 <= 3的随从移入战场。超进化时：使自己场上其他所有随从获得+0/+2，并使其获得灵气。

**原文描述**：cost=7, atk=2, life=4 | 【入场曲】召唤随机3种自己的牌组中费用为3或以下的随从。
【守护】
【超进化时】使自己的战场上的其他所有随从+0/+2且获得【灵气】。

**结论**：通过

### 10264120 《呜咽的圣骑士·维尔伯特》
**PyAST**
```
card 10264120 "呜咽的圣骑士·维尔伯特" (Follower, clan=主教, cost=6, atk=4, life=6, rarity=4):
    keywords: [ward]
    last_words:
        summon 2 #90064110
    evolve:
        gain_crest #10264120

    crest #10264120 (cost=0):
        on_enter on(self:board<Follower> All where has ward):
            buff $trigger +1/+2
```
**真实效果**：6费4/6 主教随从。守护。谢幕曲：召唤2个 #90064110。进化时：获得纹章 #10264120（自己具有守护的随从进场时，使其获得+1/+2）。

**原文描述**：cost=6, atk=4, life=6 | 【守护】
【谢幕曲】召唤2个『圣骑兵』。
【进化时】使自己获得『纹章：呜咽的圣骑士·维尔伯特』。 | [纹章] 自己的拥有【守护】的随从进入战场时，使其+1/+2。

**结论**：通过

### 10271110 《引擎剑士》
**PyAST**
```
card 10271110 "引擎剑士" (Follower, clan=超越者, cost=6, atk=4, life=5, rarity=1):
    fanfare:
        summon 1 #90072110
        add_to_hand 1 #90071220
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**：6费4/5 超越者随从。入场曲：召唤1个 #90072110，将1张 #90071220 加入手牌。进化时：再次触发自身的入场曲（OnPlay）能力。

**原文描述**：cost=6, atk=4, life=5 | 【入场曲】召唤1个『攻击创造物』。将1张『过往核心』加入手牌。
【进化时】发动与【入场曲】相同的能力。

**结论**：通过

### 10271120 《猫偶》
**PyAST**
```
card 10271120 "猫偶" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=1):
    keywords: [rush]
    fanfare if count(self:board<Follower> All where is SuperEvolved) >= 1:
        add_to_hand 1 #90071110
        buff $created +3/+0
```
**真实效果**：1费1/1 超越者随从。突进。入场曲：若自己场上有至少1个超进化随从，将1张 #90071110 加入手牌，并使其获得+3/+0。

**原文描述**：cost=1, atk=1, life=1 | 【入场曲】若自己的战场上有超进化后的随从，则将1张『悬丝傀儡』加入手牌，使其+3/+0。
【突进】

**结论**：通过

### 10271210 《创造物弹射器》
**PyAST**
```
card 10271210 "创造物弹射器" (Amulet, clan=超越者, cost=1, rarity=1):
    fanfare:
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
    engage [engage(3)]:
        destroy $self
        select self:hand<Follower> Choose(1) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
        grant_ability to $created:
            turn_end turn=Opponent:
                destroy $self
```
**真实效果**：1费 超越者护符。入场曲：将1张 #90071210 和1张 #90071220 加入手牌。起动 [3费]：破坏自身，选择手牌中1张费用 <= 5的创造物随从，召唤1个它的精确复制，并赋予该复制“敌方回合结束时，破坏自身”。

**原文描述**：cost=1, atk=0, life=0 | 【入场曲】将1张『未来核心』和1张『过往核心』加入手牌。
费用3【启动】破坏本卡牌。选择自己的手牌中的1张费用为5或以下的创造物·随从，召唤对应数量的复制随从，使其获得「对手的回合结束时，破坏本卡牌」。

**结论**：通过

### 10272110 《心灵屠戮者·菲亚》
**PyAST**
```
card 10272110 "心灵屠戮者·菲亚" (Follower, clan=超越者, cost=2, atk=1, life=1, rarity=2):
    keywords: [bane]
    fanfare:
        select self:hand<Follower> Choose(1) where has trait 人偶
        transform $selected into #90072130
```
**真实效果**：2费1/1 超越者随从。必杀。入场曲：选择手牌中1张具有“人偶”特征的随从，使其变身为 #90072130。

**原文描述**：cost=2, atk=1, life=1 | 【入场曲】选择自己的手牌中的1张人偶·随从，使其变身为『屠戮人偶』。
【毁灭】

**结论**：通过

### 10272120 《绝望之王·阿基姆》
**PyAST**
```
card 10272120 "绝望之王·阿基姆" (Follower, clan=超越者, cost=5, atk=3, life=3, rarity=2):
    evolve:
        select opponent:board<Follower> Choose(1) where prop:Attack <= 4
        banish $selected
        spawn_exact_copy 1 of $selected to Board
```
**真实效果**：5费3/3 超越者随从。进化时：选择1个攻击力 <= 4的敌方随从，将其消失，并在自己场上召唤1个它的精确复制。

**原文描述**：cost=5, atk=3, life=3 | 【进化时】选择对手的战场上的1个攻击力为4或以下的随从，使其消失，召唤对应数量的复制随从。

**结论**：通过

### 10272310 《伊卡洛斯的飞翔》
**PyAST**
```
card 10272310 "伊卡洛斯的飞翔" (Spell, clan=超越者, cost=1, rarity=2):
    on_play:
        select self:hand<Follower> Choose(1) where has trait 创造物
        grant_keyword rush to $selected
        grant_ability to $selected:
            last_words:
                draw 1
```
**真实效果**：1费 超越者法术。使用时：选择手牌中1张具有“创造物”特征的随从，使其获得突进，并赋予其“谢幕曲：抽1张牌”。

**原文描述**：cost=1, atk=0, life=0 | 选择自己的手牌中的1张创造物·随从，使其获得【突进】和「【谢幕曲】抽取1张卡牌」。

**结论**：通过

### 10273110 《暗狱的余晖·贾丝珀》
**PyAST**
```
card 10273110 "暗狱的余晖·贾丝珀" (Follower, clan=超越者, cost=2, atk=2, life=2, rarity=3):
    fanfare:
        add_to_hand 1 #90071220
    evolve:
        select self:hand<Follower> Choose(1) where has trait 创造物
        grant_keyword ward to $selected
        grant_keyword cannot_destroy to $selected
```
**真实效果**：2费2/2 超越者随从。入场曲：将1张 #90071220 加入手牌。进化时：选择手牌中1张具有“创造物”特征的随从，使其获得守护和无法被破坏。

**原文描述**：cost=2, atk=2, life=2 | 【入场曲】将1张『过往核心』加入手牌。
【进化时】选择自己的手牌中的1张创造物·随从，使其获得【守护】和「不会被能力破坏」。

**结论**：通过

### 10273310 《心有灵犀的共斗》
**PyAST**
```
card 10273310 "心有灵犀的共斗" (Spell, clan=超越者, cost=6, rarity=3):
    on_play:
        summon 1 #90074120
        summon 1 #90074130
```
**真实效果**：6费 超越者法术。使用时：召唤1个 #90074120 和1个 #90074130。

**原文描述**：cost=6, atk=0, life=0 | 召唤1个『洛伊德』和1个『维多利亚』。

**结论**：通过

### 10274110 《交响之心·枷薇》
**PyAST**
```
card 10274110 "交响之心·枷薇" (Follower, clan=超越者, cost=5, atk=3, life=3, rarity=4):
    fanfare:
        summon 1 #90074130
    on_enter on(self:board<Follower> All where has trait 人偶):
        grant_keyword ward to $trigger
    evolve:
        summon 1 #90071120
```
**真实效果**：5费3/3 超越者随从。入场曲：召唤1个 #90074130。自己具有“人偶”特征的随从进场时：使其获得守护。进化时：召唤1个 #90071120。

**原文描述**：cost=5, atk=3, life=3 | 【入场曲】召唤1个『维多利亚』。
自己的人偶·随从进入战场时，使其获得【守护】。
【进化时】召唤1个『改良型·悬丝傀儡』。

**结论**：通过

### 10274120 《精神武艺·迦尔拉》
**PyAST**
```
card 10274120 "精神武艺·迦尔拉" (Follower, clan=超越者, cost=5, atk=5, life=4, rarity=4):
    fanfare:
        select self:hand<Follower> Choose(1) where (has trait 创造物 and prop:Cost <= 5)
        spawn_exact_copy 1 of $selected to Board
    super_evolve:
        grant_keyword max_attacks_per_turn(2) to $self
```
**真实效果**：5费5/4 超越者随从。入场曲：选择手牌中1张费用 <= 5的创造物随从，召唤1个它的精确复制。超进化时：使自身获得每回合可攻击2次。

**原文描述**：cost=5, atk=5, life=4 | 【入场曲】选择自己的手牌中的1张费用为5或以下的创造物·随从，召唤对应数量的复制随从。
【超进化时】本随从获得「1回合可以攻击2次」。

**结论**：通过

---
## 检查汇总
- 总计检查：77 张
- 通过：75 张
- 错误：2 张
- 悬置：0 张
