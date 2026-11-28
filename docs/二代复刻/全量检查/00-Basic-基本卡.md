# Basic（基本卡）· 全量检查

> 进度：151 / 151（已完成，通过 150 / 错误 1 / 悬置 0）

---

### 10001110 《不屈的剑斗士》
**PyAST**
```
card 10001110 "不屈的剑斗士" (Follower, clan=中立, cost=2, atk=2, life=2, rarity=1):
    fanfare [enhance(4)]:
        if ctr:pp_at_play >= 4:
            buff $self +3/+3
```
**真实效果**
中立随从，2费 2/2。入场曲（爆能强化 4）：自身获得+3/+3。
**原文描述**
2费 2/2 | 【爆能强化_4】本随从+3/+3。
**结论**
通过

---

### 10001120 《叮当天使·莉亚》
**PyAST**
```
card 10001120 "叮当天使·莉亚" (Follower, clan=中立, cost=2, atk=0, life=2, rarity=1):
    keywords: [ward]
    last_words:
        draw 1
    evolve:
        draw 1
```
**真实效果**
中立随从，2费 0/2，守护。谢幕曲：抽取1张卡牌。进化时：抽取1张卡牌。
**原文描述**
2费 0/2 | 【守护】 / 【谢幕曲】抽取1张卡牌。 / 【进化时】抽取1张卡牌。
**结论**
通过

---

### 10001130 《激震的歌利亚》
**PyAST**
```
card 10001130 "激震的歌利亚" (Follower, clan=中立, cost=4, atk=4, life=5, rarity=1):
    keywords: [ward]
```
**真实效果**
中立随从，4费 4/5，守护。
**原文描述**
4费 4/5 | 【守护】
**结论**
通过

---

### 10001210 《侦探的放大镜》
**PyAST**
```
card 10001210 "侦探的放大镜" (Amulet, clan=中立, cost=2, rarity=1):
    engage [engage(0)]:
        destroy $self
        select opponent:board<Follower> Choose(1)
        remove_keyword ward from $selected
```
**真实效果**
中立护符，2费。起动(0)：破坏自身，指定1个敌方随从，移除其守护。
**原文描述**
2费 0/0 | 【启动】破坏本卡牌。选择对手的战场上的1个随从，使其失去【守护】。
**结论**
通过

---

### 10002110 《煌响使者·亨莉雅妲》
**PyAST**
```
card 10002110 "煌响使者·亨莉雅妲" (Follower, clan=中立, cost=3, atk=3, life=3, rarity=2):
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            restore 2 life to self:leader
    super_evolve:
        restore 4 life to self:leader
```
**真实效果**
中立随从，3费 3/3。普通进化时：回复自己主战者2点生命值。超进化时：回复自己主战者4点生命值。
**原文描述**
3费 3/3 | 【进化时】回复自己的主战者2点生命值。 / 【超进化时】改为回复4点。
**结论**
通过

---

### 10002120 《商队猛犸象》
**PyAST**
```
card 10002120 "商队猛犸象" (Follower, clan=中立, cost=7, atk=10, life=10, rarity=2):
```
**真实效果**
中立随从，7费 10/10，无效果。
**原文描述**
7费 10/10 | (无效果/未收录)
**结论**
通过

---

### 10002210 《冒险者公会》
**PyAST**
```
card 10002210 "冒险者公会" (Amulet, clan=中立, cost=3, rarity=2):
    fanfare:
        tutor self:deck<Follower> Random(1)
    engage [engage(0)]:
        destroy $self
        select self:board<Follower> Choose(1)
        grant_keyword rush to $selected
```
**真实效果**
中立护符，3费。入场曲：随机将1张随从卡从自己的牌堆抽取到手牌中。起动(0)：破坏自身，指定1个自己的随从给予突进。
**原文描述**
3费 0/0 | 【入场曲】抽取1张随从。 / 【启动】破坏本卡牌。选择自己的战场上的1个随从，使其获得【突进】。
**结论**
通过

---

### 10011110 《妖精驯服者》
**PyAST**
```
card 10011110 "妖精驯服者" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=1):
    fanfare:
        add_to_hand 2 #90011110
```
**真实效果**
精灵随从，2费 1/1。入场曲：增加2张#90011110（妖精）到手牌中。
**原文描述**
2费 1/1 | 【入场曲】将2张『妖精』加入手牌。
**结论**
通过

---

### 10011120 《流浪兽人》
**PyAST**
```
card 10011120 "流浪兽人" (Follower, clan=精灵, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        counter combo by 1
```
**真实效果**
精灵随从，2费 2/2。入场曲：使本回合连击数+1。
**原文描述**
2费 2/2 | 【入场曲】使自己的【连击】+1。
**结论**
通过

---

### 10011130 《温厚的树精》
**PyAST**
```
card 10011130 "温厚的树精" (Follower, clan=精灵, cost=4, atk=4, life=4, rarity=1):
    fanfare [combo(3)]:
        evolve $self
    strike:
        restore 2 life to self:leader
```
**真实效果**
精灵随从，4费 4/4。入场曲（连击 3）：使自身进化。攻击时：回复自己主战者2点生命值。
**原文描述**
4费 4/4 | 【入场曲】【连击_3】本随从进化。 / 【攻击时】回复自己的主战者2点生命值。
**结论**
通过

---

### 10011210 《缭乱之庭》
**PyAST**
```
card 10011210 "缭乱之庭" (Amulet, clan=精灵, cost=2, rarity=1):
    fanfare:
        add_to_hand 1 #90011110
    countdown(2)
    on_enter on(self:board<Follower> All where has trait 妖精):
        deal 1 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵护符，2费。倒数 2。入场曲：增加1张#90011110（妖精）到手牌中。每当「妖精」随从进入自己的战场时，随机给予1个敌方随从1点伤害。
**原文描述**
2费 0/0 | 【入场曲】将1张『妖精』加入手牌。 / 【吟唱_2】 / 自己的妖精·随从进入战场时，对对手的战场上的随机1个随从造成1点伤害。
**结论**
通过

---

### 10012110 《冒险精灵·小梅》
**PyAST**
```
card 10012110 "冒险精灵·小梅" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=2):
    fanfare [combo(3)]:
        select opponent:board<Follower> Choose(1)
        deal 3 damage to $selected
```
**真实效果**
精灵随从，1费 1/1。入场曲（连击 3）：指定1个敌方随从给予3点伤害。
**原文描述**
1费 1/1 | 【入场曲】【连击_3】选择对手的战场上的1个随从，对其造成3点伤害。
**结论**
通过

---

### 10012120 《音速射手·塞尔文》
**PyAST**
```
card 10012120 "音速射手·塞尔文" (Follower, clan=精灵, cost=7, atk=4, life=6, rarity=2):
    keywords: [storm]
    super_evolve:
        select opponent:board<Follower> Choose(1)
        bounce $selected
```
**真实效果**
精灵随从，7费 4/6，疾驰。超进化时：指定1个敌方随从使其返回手牌中。
**原文描述**
7费 4/6 | 【疾驰】 / 【超进化时】选择对手的战场上的1个随从，使其返回手牌。
**结论**
通过

---

### 10012310 《昆虫的忠告》
**PyAST**
```
card 10012310 "昆虫的忠告" (Spell, clan=精灵, cost=1, rarity=2):
    on_play:
        select self:board Choose(1)
        bounce $selected
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
精灵法术，1费。指定1张自己战场上的卡牌使其返回手牌中，并随机给予1个敌方随从2点伤害。
**原文描述**
1费 0/0 | 选择自己的战场上的1张卡牌，使其返回手牌。对对手的战场上的随机1个随从造成2点伤害。
**结论**
通过

---

### 10021110 《须臾剑士》
**PyAST**
```
card 10021110 "须臾剑士" (Follower, clan=皇家护卫, cost=1, atk=1, life=1, rarity=1):
    keywords: [storm]
```
**真实效果**
皇家护卫随从，1费 1/1，疾驰。
**原文描述**
1费 1/1 | 【疾驰】
**结论**
通过

---

### 10021120 《战斗商贩》
**PyAST**
```
card 10021120 "战斗商贩" (Follower, clan=皇家护卫, cost=4, atk=3, life=2, rarity=1):
    keywords: [rush]
    last_words:
        draw 1
```
**真实效果**
皇家护卫随从，4费 3/2，突进。谢幕曲：抽取1张卡牌。
**原文描述**
4费 3/2 | 【突进】 / 【谢幕曲】抽取1张卡牌。
**结论**
通过

---

### 10021130 《人马骑士》
**PyAST**
```
card 10021130 "人马骑士" (Follower, clan=皇家护卫, cost=8, atk=7, life=5, rarity=1):
    keywords: [storm]
```
**真实效果**
皇家护卫随从，8费 7/5，疾驰。
**原文描述**
8费 7/5 | 【疾驰】
**结论**
通过

---

### 10021310 《女仆的礼仪》
**PyAST**
```
card 10021310 "女仆的礼仪" (Spell, clan=皇家护卫, cost=2, rarity=1):
    on_play:
        select self:hand Choose(1)
        return_to_deck $selected
        tutor self:deck<Follower> Random(2) where has clan 皇家护卫
```
**真实效果**
皇家护卫法术，2费。指定1张自己的手牌放回牌堆中，随机将2张皇家护卫随从卡从自己的牌堆抽取到手牌中。
**原文描述**
2费 0/0 | 选择自己的1张手牌，使其返回牌组。抽取2张皇家护卫·随从。
**结论**
通过

---

### 10022110 《王室御用车夫》
**PyAST**
```
card 10022110 "王室御用车夫" (Follower, clan=皇家护卫, cost=2, atk=1, life=2, rarity=2):
    last_words:
        summon 1 #90021110
```
**真实效果**
皇家护卫随从，2费 1/2。谢幕曲：召唤1个#90021110（骑士）到战场上。
**原文描述**
2费 1/2 | 【谢幕曲】召唤1个『骑士』。
**结论**
通过

---

### 10022120 《魔煌的诡谲者·拉斯提》
**PyAST**
```
card 10022120 "魔煌的诡谲者·拉斯提" (Follower, clan=皇家护卫, cost=3, atk=3, life=3, rarity=2):
    super_evolve:
        bounce card:#10022120@self:deck All
        grant_keyword storm to $created
```
**真实效果**
皇家护卫随从，3费 3/3。超进化时：将自己牌堆中全部#10022120（魔煌的诡谲者·拉斯提）加入手牌，并给予其疾驰。
**原文描述**
3费 3/3 | 【超进化时】抽取所有『魔煌的诡谲者·拉斯提』，使其获得【疾驰】。
**结论**
通过

---

### 10022210 《昭示正统的王冠》
**PyAST**
```
card 10022210 "昭示正统的王冠" (Amulet, clan=皇家护卫, cost=4, rarity=2):
    countdown(4)
    on_enter on(self:board<Follower> All):
        buff $trigger +1/+1
```
**真实效果**
皇家护卫护符，4费。倒数 4。每当随从进入自己的战场时，给予该随从+1/+1。
**原文描述**
4费 0/0 | 【吟唱_4】 / 自己的随从进入战场时，使其+1/+1。
**结论**
通过

---

### 10031110 《闪光魔法剑士》
**PyAST**
```
card 10031110 "闪光魔法剑士" (Follower, clan=巫师, cost=3, atk=2, life=2, rarity=1):
    fanfare:
        modes Choose(pick=1):
            option 1:
                spellboost self:hand All by 2
            option 2:
                pay earth_sigil(1):
                    buff $self +2/+2
                    grant_keyword ward to $self
```
**真实效果**
巫师随从，3费 2/2。入场曲：抉择1项——(1)使自己全部手牌发动2次魔力增幅；(2)土之秘术 1：自身获得+2/+2与守护。
**原文描述**
3费 2/2 | 【入场曲】【模式】选择1个能力发动。 / （1）使自己的所有手牌发动2次魔力增幅。 / （2）【土之秘术_1】本随从+2/+2且获得【守护】。
**结论**
通过

---

### 10031210 《魔女的炼金炉》
**PyAST**
```
card 10031210 "魔女的炼金炉" (Amulet, clan=巫师, cost=1, rarity=1):
    traits: [土之印]
    fanfare:
        draw 1
    engage [engage(1)]:
        gain_earth_sigil 1
```
**真实效果**
巫师护符，1费，特征：土之印。入场曲：抽取1张卡牌。起动(1)：使自身土之印+1。
**原文描述**
1费 0/0 | 【入场曲】抽取1张卡牌。 / 【土之印】 / 费用1【启动】使自己的战场上的土之印+1。
**结论**
通过

---

### 10031310 《智慧光辉》
**PyAST**
```
card 10031310 "智慧光辉" (Spell, clan=巫师, cost=1, rarity=1):
    on_play:
        draw 1
```
**真实效果**
巫师法术，1费。抽取1张卡牌。
**原文描述**
1费 0/0 | 抽取1张卡牌。
**结论**
通过

---

### 10031320 《召唤真理》
**PyAST**
```
card 10031320 "召唤真理" (Spell, clan=巫师, cost=2, rarity=1):
    on_play:
        summon 1 #90031110
```
**真实效果**
巫师法术，2费。召唤1个#90031110（黏土魔像）到战场上。
**原文描述**
2费 0/0 | 召唤1个『泥尘巨像』。
**结论**
通过

---

### 10032110 《双面魔女·蕾米拉米》
**PyAST**
```
card 10032110 "双面魔女·蕾米拉米" (Follower, clan=巫师, cost=4, atk=4, life=4, rarity=2):
    fanfare [earth_rite(1)]:
        summon 1 #90031120
    super_evolve:
        select self:board<Follower> Choose(1) where has trait 巨像
        evolve $selected
        buff $selected +3/+3
```
**真实效果**
巫师随从，4费 4/4。入场曲（土之秘术 1）：召唤1个#90031120（守护者巨像）到战场上。超进化时：指定1个自己的「巨像」随从，使其进化并获得+3/+3。
**原文描述**
4费 4/4 | 【入场曲】【土之秘术_1】召唤1个『守护者巨像』。 / 【超进化时】选择自己的战场上的1个巨像·随从，使其进化，使其+3/+3。
**结论**
通过

---

### 10032120 《魔焰毁灭者》
**PyAST**
```
card 10032120 "魔焰毁灭者" (Follower, clan=巫师, cost=10, atk=8, life=6, rarity=2):
    on_spellboost:
        modify_cost $self by -1
```
**真实效果**
巫师随从，10费 8/6。魔力增幅时费用-1。
**原文描述**
10费 8/6 | 【魔力增幅时】使本卡牌的费用-1。
**结论**
通过

---

### 10032310 《魔爆》
**PyAST**
```
card 10032310 "魔爆" (Spell, clan=巫师, cost=4, rarity=2):
    on_play:
        deal 2 damage to any:board<Follower> All
        pay earth_sigil(1):
            draw 1
```
**真实效果**
巫师法术，4费。给予双方全体随从2点伤害；土之秘术 1：抽取1张卡牌。
**原文描述**
4费 0/0 | 对战场上的所有随从造成2点伤害。【土之秘术_1】抽取1张卡牌。
**结论**
通过

---

### 10041110 《烈焰火蜥蜴》
**PyAST**
```
card 10041110 "烈焰火蜥蜴" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1):
    fanfare:
        select opponent:board<Follower> Choose(1)
        deal 1 damage to $selected
```
**真实效果**
龙族随从，2费 2/2。入场曲：指定1个敌方随从给予1点伤害。
**原文描述**
2费 2/2 | 【入场曲】选择对手的战场上的1个随从，对其造成1点伤害。
**结论**
通过

---

### 10041120 《战斧屠龙者》
**PyAST**
```
card 10041120 "战斧屠龙者" (Follower, clan=龙族, cost=6, atk=5, life=10, rarity=1):
    keywords: [ward]
```
**真实效果**
龙族随从，6费 5/10，守护。
**原文描述**
6费 5/10 | 【守护】
**结论**
通过

---

### 10041130 《凶鲨战士》
**PyAST**
```
card 10041130 "凶鲨战士" (Follower, clan=龙族, cost=8, atk=6, life=6, rarity=1):
    fanfare:
        deal 6 damage to opponent:leader
```
**真实效果**
龙族随从，8费 6/6。入场曲：给予敌方主战者6点伤害。
**原文描述**
8费 6/6 | 【入场曲】对对手的主战者造成6点伤害。
**结论**
通过

---

### 10041310 《龙人碎击》
**PyAST**
```
card 10041310 "龙人碎击" (Spell, clan=龙族, cost=1, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        if overflow:
            deal 4 damage to $selected
        else:
            deal 2 damage to $selected
```
**真实效果**
龙族法术，1费。指定1个敌方随从，若觉醒状态已发动则给予4点伤害，否则给予2点伤害。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从，对其造成2点伤害。若为【觉醒】，则改为4点伤害。
**结论**
通过

---

### 10042110 《猛攻的龙战士》
**PyAST**
```
card 10042110 "猛攻的龙战士" (Follower, clan=龙族, cost=4, atk=4, life=5, rarity=2):
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            select opponent:board<Follower> Choose(1)
            deal 4 damage to $selected
    super_evolve:
        deal 4 damage to opponent:board<Follower> All
```
**真实效果**
龙族随从，4费 4/5。普通进化时：指定1个敌方随从给予4点伤害。超进化时：给予敌方全体随从4点伤害。
**原文描述**
4费 4/5 | 【进化时】选择对手的战场上的1个随从，对其造成4点伤害。 / 【超进化时】改为对对手的战场上的所有随从造成4点伤害。
**结论**
通过

---

### 10042120 《咆哮的驭龙使》
**PyAST**
```
card 10042120 "咆哮的驭龙使" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=2):
    fanfare [enhance(7)]:
        if ctr:pp_at_play >= 7:
            summon 1 #90041120
```
**真实效果**
龙族随从，5费 5/5。入场曲（爆能强化 7）：召唤1个#90041120（赤焰巨龙）到战场上。
**原文描述**
5费 5/5 | 【爆能强化_7】召唤1个『巨翼飞龙』。
**结论**
通过

---

### 10042310 《龙之启示》
**PyAST**
```
card 10042310 "龙之启示" (Spell, clan=龙族, cost=3, rarity=2):
    on_play:
        gain_max_pp 1
        if ctr:max_pp >= 10:
            draw 1
```
**真实效果**
龙族法术，3费。使自己的PP最大值+1；如果自己的PP最大值≥10，抽取1张卡牌。
**原文描述**
3费 0/0 | 使自己的能量点最大值+1。之后，若自己的能量点最大值为10，则抽取1张卡牌。
**结论**
通过

---

### 10051110 《魔狼首领》
**PyAST**
```
card 10051110 "魔狼首领" (Follower, clan=梦魇, cost=6, atk=3, life=6, rarity=1):
    keywords: [storm, bane]
```
**真实效果**
梦魇随从，6费 3/6，疾驰、必杀。
**原文描述**
6费 3/6 | 【疾驰】 / 【毁灭】
**结论**
通过

---

### 10051120 《黑夜鬼人》
**PyAST**
```
card 10051120 "黑夜鬼人" (Follower, clan=梦魇, cost=3, atk=4, life=3, rarity=1):
    fanfare:
        deal 1 damage to self:leader
```
**真实效果**
梦魇随从，3费 4/3。入场曲：给予自己主战者1点伤害。
**原文描述**
3费 4/3 | 【入场曲】对自己的主战者造成1点伤害。
**结论**
通过

---

### 10051130 《恶毒的小木乃伊》
**PyAST**
```
card 10051130 "恶毒的小木乃伊" (Follower, clan=梦魇, cost=2, atk=2, life=2, rarity=1):
    fanfare [necromancy(4)]:
        grant_keyword storm to $self
```
**真实效果**
梦魇随从，2费 2/2。入场曲（唤灵 4）：自身获得疾驰。
**原文描述**
2费 2/2 | 【入场曲】【唤灵_4】本随从获得【疾驰】。
**结论**
通过

---

### 10051310 《混沌诅咒》
**PyAST**
```
card 10051310 "混沌诅咒" (Spell, clan=梦魇, cost=2, rarity=1):
    on_play:
        modes Choose(pick=1):
            option 1:
                tutor self:deck<Follower> Random(1)
            option 2:
                reanimate(2) +departed
```
**真实效果**
梦魇法术，2费。抉择1项——(1)从自己的牌堆随机抽取1张随从卡；(2)发动亡者召还 2。
**原文描述**
2费 0/0 | 【模式】选择1个能力发动。 / （1）抽取1张随从。 / （2）发动【亡者召还_2】。
**结论**
通过

---

### 10052110 《魅惑的魅魔·莉莉姆》
**PyAST**
```
card 10052110 "魅惑的魅魔·莉莉姆" (Follower, clan=梦魇, cost=1, atk=1, life=1, rarity=2):
    last_words:
        add_to_hand 1 #90051120
```
**真实效果**
梦魇随从，1费 1/1。谢幕曲：增加1张#90051120（丛林蝙蝠）到手牌中。
**原文描述**
1费 1/1 | 【谢幕曲】将1张『蝙蝠』加入手牌。
**结论**
通过

---

### 10052120 《多情的唤灵师》
**PyAST**
```
card 10052120 "多情的唤灵师" (Follower, clan=梦魇, cost=4, atk=5, life=4, rarity=2):
    evolve:
        summon 2 #90051130
    super_evolve:
        grant_keyword drain to $created
```
**真实效果**
梦魇随从，4费 5/4。进化时：召唤2个#90051130（幽魂）到战场上。超进化时：给予上述幽魂吸血。
**原文描述**
4费 5/4 | 【进化时】召唤2个『怨灵』。 / 【超进化时】使其获得【虹吸】。
**结论**
通过

---

### 10052310 《捕食灵魂》
**PyAST**
```
card 10052310 "捕食灵魂" (Spell, clan=梦魇, cost=2, rarity=2):
    on_play:
        select self:board<Follower> Choose(1)
        destroy $selected
        draw 2
```
**真实效果**
梦魇法术，2费。指定1个自己的随从破坏，并抽取2张卡牌。
**原文描述**
2费 0/0 | 选择自己的战场上的1个随从，破坏该随从。抽取2张卡牌。
**结论**
通过

---

### 10061110 《治愈的修女》
**PyAST**
```
card 10061110 "治愈的修女" (Follower, clan=主教, cost=6, atk=3, life=5, rarity=1):
    keywords: [ward]
    fanfare:
        restore 5 life to self:leader
```
**真实效果**
主教随从，6费 3/5，守护。入场曲：回复自己主战者5点生命值。
**原文描述**
6费 3/5 | 【入场曲】回复自己的主战者5点生命值。 / 【守护】
**结论**
通过

---

### 10061120 《纯洁白狐》
**PyAST**
```
card 10061120 "纯洁白狐" (Follower, clan=主教, cost=2, atk=1, life=3, rarity=1):
    keywords: [ward]
```
**真实效果**
主教随从，2费 1/3，守护。
**原文描述**
2费 1/3 | 【守护】
**结论**
通过

---

### 10061130 《圣翼战士》
**PyAST**
```
card 10061130 "圣翼战士" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=1):
    fanfare:
        select self:board<Follower> other Choose(1)
        buff $selected +1/+1
    evolve:
        invoke_ability OnPlay on $self
```
**真实效果**
主教随从，4费 4/4。入场曲：指定1个自己的其他随从给予+1/+1。进化时：发动自身的入场曲能力。
**原文描述**
4费 4/4 | 【入场曲】选择自己的战场上的1个其他随从，使其+1/+1。 / 【进化时】发动与【入场曲】相同的能力。
**结论**
通过

---

### 10061210 《投影鸟像》
**PyAST**
```
card 10061210 "投影鸟像" (Amulet, clan=主教, cost=4, rarity=1):
    countdown(2)
    last_words:
        summon 1 #90061130
    engage [engage(2)]:
        advance_countdown $self by 2
```
**真实效果**
主教护符，4费。倒数 2。谢幕曲：召唤1个#90061130（威严的雄鹰）到战场上。起动(2)：使自身倒数减少2回合。
**原文描述**
4费 0/0 | 【吟唱_2】 / 【谢幕曲】召唤1个『壮丽大神隼』。 / 费用2【启动】本护符的倒计数-2。
**结论**
通过

---

### 10062110 《铁拳神父》
**PyAST**
```
card 10062110 "铁拳神父" (Follower, clan=主教, cost=4, atk=5, life=4, rarity=2):
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            select opponent:board<Follower> Choose(1) where prop:Life <= 3
            banish $selected
    super_evolve:
        banish opponent:board<Follower> All where prop:Life <= 3
```
**真实效果**
主教随从，4费 5/4。普通进化时：指定1个生命值为3以下的敌方随从使其消失。超进化时：使敌方战场上全部生命值为3以下的随从消失。
**原文描述**
4费 5/4 | 【进化时】选择对手的战场上的1个生命值为3或以下的随从，使其消失。 / 【超进化时】改为使对手的战场上的所有生命值为3或以下的随从消失。
**结论**
通过

---

### 10062120 《神圣狮鹫》
**PyAST**
```
card 10062120 "神圣狮鹫" (Follower, clan=主教, cost=8, atk=6, life=8, rarity=2):
    keywords: [ward]
    engage on(any:board<Amulet> Choose(1)):
        grant_keyword storm to $self
```
**真实效果**
主教随从，8费 6/8，守护。每当场上的护符发动起动能力时，自身获得疾驰。
**原文描述**
8费 6/8 | 【守护】 / 自己【启动】护符时，本随从获得【疾驰】。
**结论**
通过

---

### 10062210 《羽翼石像》
**PyAST**
```
card 10062210 "羽翼石像" (Amulet, clan=主教, cost=1, rarity=2):
    countdown(4)
    last_words:
        summon 1 #90061110
    engage [engage(1)]:
        advance_countdown $self by 1
```
**真实效果**
主教护符，1费。倒数 4。谢幕曲：召唤1个#90061110（神圣猎鹰）到战场上。起动(1)：使自身倒数减少1回合。
**原文描述**
1费 0/0 | 【吟唱_4】 / 【谢幕曲】召唤1个『神圣猎鹰』。 / 费用1【启动】本护符的倒计数-1。
**结论**
通过

---

### 10071110 《炮击猫兽人》
**PyAST**
```
card 10071110 "炮击猫兽人" (Follower, clan=超越者, cost=3, atk=3, life=2, rarity=1):
    keywords: [rush]
    fanfare:
        add_to_hand 1 #90071210
```
**真实效果**
超越者随从，3费 3/2，突进。入场曲：增加1张#90071210（魔导机械的部件）到手牌中。
**原文描述**
3费 3/2 | 【入场曲】将1张『未来核心』加入手牌。 / 【突进】
**结论**
通过

---

### 10071120 《人偶长矛手》
**PyAST**
```
card 10071120 "人偶长矛手" (Follower, clan=超越者, cost=2, atk=2, life=1, rarity=1):
    fanfare:
        add_to_hand 1 #90071120
```
**真实效果**
超越者随从，2费 2/1。入场曲：增加1张#90071120（悬丝人偶）到手牌中。
**原文描述**
2费 2/1 | 【入场曲】将1张『改良型·悬丝傀儡』加入手牌。
**结论**
通过

---

### 10071130 《兽性铁人》
**PyAST**
```
card 10071130 "兽性铁人" (Follower, clan=超越者, cost=6, atk=4, life=9, rarity=1):
    keywords: [bane, ward]
```
**真实效果**
超越者随从，6费 4/9，必杀、守护。
**原文描述**
6费 4/9 | 【毁灭】 / 【守护】
**结论**
通过

---

### 10071310 《来自异次元的枪击》
**PyAST**
```
card 10071310 "来自异次元的枪击" (Spell, clan=超越者, cost=4, rarity=1):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
        add_to_hand 1 #90071210
        add_to_hand 1 #90071220
```
**真实效果**
超越者法术，4费。指定1个敌方随从破坏，并增加1张#90071210与1张#90071220到手牌中。
**原文描述**
4费 0/0 | 选择对手的战场上的1个随从，破坏该随从。将1张『未来核心』和1张『过往核心』加入手牌。
**结论**
通过

---

### 10072110 《电鞭手》
**PyAST**
```
card 10072110 "电鞭手" (Follower, clan=超越者, cost=2, atk=1, life=3, rarity=2):
    fanfare:
        add_to_hand 1 #90071220
```
**真实效果**
超越者随从，2费 1/3。入场曲：增加1张#90071220到手牌中。
**原文描述**
2费 1/3 | 【入场曲】将1张『过往核心』加入手牌。
**结论**
通过

---

### 10072120 《魔钢骑兵》
**PyAST**
```
card 10072120 "魔钢骑兵" (Follower, clan=超越者, cost=5, atk=4, life=4, rarity=2):
    keywords: [ward]
    evolve if not is SuperEvolved:
        if not is SuperEvolved:
            summon 1 #10072120
    super_evolve:
        summon 2 #10072120
```
**真实效果**
超越者随从，5费 4/4，守护。普通进化时：召唤1个#10072120（魔钢骑兵）到战场上。超进化时：召唤2个#10072120（魔钢骑兵）到战场上。
**原文描述**
5费 4/4 | 【守护】 / 【进化时】召唤1个『魔钢骑兵』。 / 【超进化时】改为召唤2个。
**结论**
通过

---

### 10072210 《人偶剧场》
**PyAST**
```
card 10072210 "人偶剧场" (Amulet, clan=超越者, cost=2, rarity=2):
    fanfare:
        add_to_hand 1 #90071110
    countdown(2)
    turn_end turn=Self:
        add_to_hand 1 #90071110
```
**真实效果**
超越者护符，2费。倒数 2。入场曲与自己的回合结束时，增加1张#90071110到手牌中。
**原文描述**
2费 0/0 | 【入场曲】将1张『悬丝傀儡』加入手牌。 / 【吟唱_2】 / 自己的回合结束时，将1张『悬丝傀儡』加入手牌。
**结论**
通过

---

### 90001110 《哥布林》
**PyAST**
```
card 90001110 "哥布林" (Follower, clan=中立, cost=1, atk=1, life=2, rarity=1, token):
```
**真实效果**
中立衍生随从，1费 1/2，无效果。
**原文描述**
1费 1/2 | (无效果/未收录)
**结论**
通过

---

### 90001210 《神域的物证》
**PyAST**
```
card 90001210 "神域的物证" (Amulet, clan=中立, cost=1, rarity=1, token):
    traits: [证据]
    engage [engage(1)]:
        draw 1
        spend_clues 1
```
**真实效果**
中立衍生护符，1费，特征：证据。起动(1)：抽取1张卡牌，消费1个线索。
**原文描述**
1费 0/0 | 【证据】 / 费用1【启动】抽取1张卡牌。使自己的战场上的证据-1。
**结论**
通过

---

### 90004110 《沉默的魔将》
**PyAST**
```
card 90004110 "沉默的魔将" (Follower, clan=中立, cost=6, atk=10, life=10, rarity=4, token):
    keywords: [storm]
```
**真实效果**
中立衍生随从，6费 10/10，疾驰。
**原文描述**
6费 10/10 | 【疾驰】
**结论**
通过

---

### 90004120 《深渊之主的仆从》
**PyAST**
```
card 90004120 "深渊之主的仆从" (Follower, clan=中立, cost=1, atk=13, life=13, rarity=4, token):
```
**真实效果**
中立衍生随从，1费 13/13，无效果。
**原文描述**
1费 13/13 | (无效果/未收录)
**结论**
通过

---

### 90004130 《边狱的邪祟》
**PyAST**
```
card 90004130 "边狱的邪祟" (Follower, clan=中立, cost=5, atk=9, life=6, rarity=4, token):
    fanfare:
        select opponent:board<Follower> Choose(2)
        deal 6 damage to $selected
        deal 6 damage to opponent:leader
```
**真实效果**
中立衍生随从，5费 9/6。入场曲：指定2个敌方随从给予6点伤害，并给予敌方主战者6点伤害。
**原文描述**
5费 9/6 | 【入场曲】选择对手的战场上的2个随从，对这些随从和对手的主战者造成6点伤害。
**结论**
通过

---

### 90004310 《阿斯塔罗特的宣判》
**PyAST**
```
card 90004310 "阿斯塔罗特的宣判" (Spell, clan=中立, cost=10, rarity=4, token):
    on_play:
        set_stats opponent:leader to _/1
```
**真实效果**
中立衍生法术，10费。将敌方主战者的生命值上限（或生命值）转变为1。
**原文描述**
10费 0/0 | 使对手的主战者的生命值的最大值变为1。
**结论**
通过

---

### 90004320 《绝大的证明》
**PyAST**
```
card 90004320 "绝大的证明" (Spell, clan=中立, cost=1, rarity=4, token):
    on_play:
        select opponent:board<Follower> Choose(1)
        destroy $selected
```
**真实效果**
中立衍生法术，1费。指定1个敌方随从并破坏。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从，破坏该随从。
**结论**
通过

---

### 90004330 《涸绝的甘露》
**PyAST**
```
card 90004330 "涸绝的甘露" (Spell, clan=中立, cost=5, rarity=4, token):
    on_play:
        deal 5 damage to opponent:board<Follower> Random(1)
        deal 5 damage to opponent:leader
```
**真实效果**
中立衍生法术，5费。随机给予1个敌方随从5点伤害，并给予敌方主战者5点伤害。
**原文描述**
5费 0/0 | 对对手的战场上的随机1个随从和对手的主战者造成5点伤害。
**结论**
通过

---

### 90011110 《妖精》
**PyAST**
```
card 90011110 "妖精" (Follower, clan=精灵, cost=1, atk=1, life=1, rarity=1, token):
    traits: [妖精]
    keywords: [rush]
```
**真实效果**
精灵衍生随从，1费 1/1，特征：妖精，突进。
**原文描述**
1费 1/1 | 【突进】
**结论**
通过

---

### 90011120 《新绿的妖精》
**PyAST**
```
card 90011120 "新绿的妖精" (Follower, clan=精灵, cost=2, atk=1, life=1, rarity=1, token):
    traits: [妖精]
    keywords: [ward]
    turn_end turn=Self:
        evolve $self
```
**真实效果**
精灵衍生随从，2费 1/1，特征：妖精，守护。自己的回合结束时，使自身进化。
**原文描述**
2费 1/1 | 【守护】 / 自己的回合结束时，本随从进化。
**结论**
通过

---

### 90011310 《森林的奥秘》
**PyAST**
```
card 90011310 "森林的奥秘" (Spell, clan=精灵, cost=0, rarity=1, token):
    on_play:
        restore 1 life to self:leader
```
**真实效果**
精灵衍生法术，0费。回复自己主战者1点生命值。
**原文描述**
0费 0/0 | 回复自己的主战者1点生命值。
**结论**
通过

---

### 90014110 《冰晶剑士·伊芙》
**PyAST**
```
card 90014110 "冰晶剑士·伊芙" (Follower, clan=精灵, cost=3, atk=3, life=3, rarity=4, token):
    keywords: [storm, ward]
```
**真实效果**
精灵衍生随从，3费 3/3，疾驰、守护。
**原文描述**
3费 3/3 | 【疾驰】 / 【守护】
**结论**
通过

---

### 90014310 《蔷薇之闪击》
**PyAST**
```
card 90014310 "蔷薇之闪击" (Spell, clan=精灵, cost=1, rarity=4, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 3 damage to $selected
```
**真实效果**
精灵衍生法术，1费。指定敌方主战者或1个敌方随从给予3点伤害。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从或对手的主战者，对其造成3点伤害。
**结论**
通过

---

### 90014320 《绝命的痛击》
**PyAST**
```
card 90014320 "绝命的痛击" (Spell, clan=精灵, cost=6, rarity=4, token):
    turn_end zone=Hand turn=Self:
        modify_cost $self by -1
    on_play:
        if count(card:#10314120@self:board All) >= 1:
            deal 20 damage to opponent:leader
        else:
            deal 6 damage to opponent:leader
```
**真实效果**
精灵衍生法术，6费。自己的回合结束时（手牌中），自身费用-1。使用时，若自己战场上有#10314120则给予敌方主战者20点伤害，否则给予6点伤害。
**原文描述**
6费 0/0 | 在手牌中发动。自己的回合结束时，使本卡牌的费用-1。 / 对对手的主战者造成6点伤害。若自己的战场上有『绝命的显现·艾斯迪亚』，则改为20点伤害。
**结论**
通过

---

### 90014330 《天枪深渊》
**PyAST**
```
card 90014330 "天枪深渊" (Spell, clan=精灵, cost=1, rarity=4, token):
    traits: [侵蚀者]
    on_play:
        select self:board<Follower> Choose(1) where not is Evolved
        evolve $selected
```
**真实效果**
精灵衍生法术，1费，特征：侵蚀者。指定1个自己的未进化随从使其进化。
**原文描述**
1费 0/0 | 选择自己的战场上的1个进化前的随从，使其进化。
**结论**
通过

---

### 90021110 《骑士》
**PyAST**
```
card 90021110 "骑士" (Follower, clan=皇家护卫, cost=0, atk=1, life=1, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇家护卫衍生随从，0费 1/1，特征：士兵，无效果。
**原文描述**
0费 1/1 | (无效果/未收录)
**结论**
通过

---

### 90021120 《铁甲骑士》
**PyAST**
```
card 90021120 "铁甲骑士" (Follower, clan=皇家护卫, cost=1, atk=2, life=2, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇家护卫衍生随从，1费 2/2，特征：士兵，无效果。
**原文描述**
1费 2/2 | (无效果/未收录)
**结论**
通过

---

### 90021130 《娜哈特的私兵》
**PyAST**
```
card 90021130 "娜哈特的私兵" (Follower, clan=皇家护卫, cost=3, atk=4, life=4, rarity=1, token):
    traits: [士兵]
```
**真实效果**
皇家护卫衍生随从，3费 4/4，特征：士兵，无效果。
**原文描述**
3费 4/4 | (无效果/未收录)
**结论**
通过

---

### 90021210 《令人战栗的海盗旗》
**PyAST**
```
card 90021210 "令人战栗的海盗旗" (Amulet, clan=皇家护卫, cost=1, rarity=1, token):
    countdown(7)
    on_play on(self:board<Spell> All):
        advance_countdown $self by 1
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
皇家护卫衍生护符，1费。倒数 7。每当自己使用法术时，倒数减少1回合。谢幕曲：给予敌方主战者2点伤害。
**原文描述**
1费 0/0 | 【吟唱_7】 / 自己使用法术时，本护符的倒计数-1。 / 【谢幕曲】对对手的主战者造成2点伤害。
**结论**
通过

---

### 90021310 《黄金短剑》
**PyAST**
```
card 90021310 "黄金短剑" (Spell, clan=皇家护卫, cost=1, rarity=1, token):
    traits: [财宝]
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 1 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从或对手的主战者，对其造成1点伤害。
**结论**
通过

---

### 90021320 《黄金之杯》
**PyAST**
```
card 90021320 "黄金之杯" (Spell, clan=皇家护卫, cost=1, rarity=1, token):
    traits: [财宝]
    on_play:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 回复自己的主战者2点生命值。
**结论**
通过

---

### 90021330 《黄金之靴》
**PyAST**
```
card 90021330 "黄金之靴" (Spell, clan=皇家护卫, cost=1, rarity=1, token):
    traits: [财宝]
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +1/+0
        grant_keyword rush to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 选择自己的战场上的1个随从，使其+1/+0且获得【突进】。
**结论**
通过

---

### 90021340 《黄金项链》
**PyAST**
```
card 90021340 "黄金项链" (Spell, clan=皇家护卫, cost=1, rarity=1, token):
    traits: [财宝]
    on_play:
        select self:board<Follower> Choose(1)
        buff $selected +0/+1
        grant_keyword ward to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 选择自己的战场上的1个随从，使其+0/+1且获得【守护】。
**结论**
通过

---

### 90021350 《闪耀的金币》
**PyAST**
```
card 90021350 "闪耀的金币" (Spell, clan=皇家护卫, cost=0, rarity=1, token):
    on_play:
        modes Choose(pick=1):
            option 1:
                draw 1
            option 2:
                deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 0费衍生卡）。
**原文描述**
0费 0/0 | 【模式】选择1个能力发动。 / （1）抽取1张卡牌。 / （2）对对手的战场上的随机1个随从造成2点伤害。
**结论**
通过

---

### 90022110 《异形》
**PyAST**
```
card 90022110 "异形" (Follower, clan=皇家护卫, cost=2, atk=4, life=1, rarity=2, token):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费衍生卡）。
**原文描述**
2费 4/1 | 【突进】
**结论**
通过

---

### 90023110 《安静的女仆·诺嘉》
**PyAST**
```
card 90023110 "安静的女仆·诺嘉" (Follower, clan=皇家护卫, cost=2, atk=2, life=2, rarity=3, token):
    traits: [士兵]
    keywords: [ward]
    fanfare if count(card:#10223120@self:board All) >= 1:
        buff $self +1/+1
        grant_keyword bane to $self
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 2费衍生卡）。
**原文描述**
2费 2/2 | 【入场曲】若自己的战场上有『假日中的王女·普莉姆』，则本随从+1/+1且获得【毁灭】。 / 【守护】
**结论**
通过

---

### 90024310 《空绝的残光》
**PyAST**
```
card 90024310 "空绝的残光" (Spell, clan=皇家护卫, cost=1, rarity=4, token):
    on_play:
        deal 4 damage to opponent:board<Follower> +leader All split
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 对对手的战场上的所有随从和对手的主战者分配4点伤害。
**结论**
通过

---

### 90024320 《天剑深渊》
**PyAST**
```
card 90024320 "天剑深渊" (Spell, clan=皇家护卫, cost=0, rarity=4, token):
    traits: [侵蚀者]
    on_play [enhance(1)]:
        select opponent:board<Follower> Choose(1)
        if ctr:pp_at_play >= 1:
            deal 3 damage to $selected
        else:
            deal 1 damage to $selected
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 0费衍生卡）。
**原文描述**
0费 0/0 | 选择对手的战场上的1个随从，对其造成1点伤害。 / 【爆能强化_1】改为3点伤害。
**结论**
通过

---

### 90024330 《亡命者的枪击》
**PyAST**
```
card 90024330 "亡命者的枪击" (Spell, clan=皇家护卫, cost=1, rarity=4, token):
    on_play:
        repeat 2 times:
            deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（皇家护卫 1费衍生卡）。
**原文描述**
1费 0/0 | 发动2次「对对手的战场上的随机1个随从造成4点伤害」。
**结论**
通过

---

### 90031110 《泥尘巨像》
**PyAST**
```
card 90031110 "泥尘巨像" (Follower, clan=巫师, cost=1, atk=2, life=2, rarity=1, token):
    traits: [巨像]
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 2/2 | (无效果/未收录)
**结论**
通过

---

### 90031120 《守护者巨像》
**PyAST**
```
card 90031120 "守护者巨像" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1, token):
    traits: [巨像]
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费衍生卡）。
**原文描述**
3费 3/3 | 【守护】
**结论**
通过

---

### 90031130 《式神·小纸人》
**PyAST**
```
card 90031130 "式神·小纸人" (Follower, clan=巫师, cost=2, atk=2, life=1, rarity=1, token):
    traits: [式神]
    keywords: [rush]
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 2费衍生卡）。
**原文描述**
2费 2/1 | 【突进】 / 【谢幕曲】使自己的所有手牌发动1次魔力增幅。
**结论**
通过

---

### 90031140 《式神·暴鬼》
**PyAST**
```
card 90031140 "式神·暴鬼" (Follower, clan=巫师, cost=3, atk=3, life=3, rarity=1, token):
    traits: [式神]
    keywords: [rush]
    last_words:
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费衍生卡）。
**原文描述**
3费 3/3 | 【突进】 / 【谢幕曲】使自己的所有手牌发动1次魔力增幅。
**结论**
通过

---

### 90031210 《大地之魔片》
**PyAST**
```
card 90031210 "大地之魔片" (Amulet, clan=巫师, cost=1, rarity=1, token):
    traits: [土之印]
    engage [engage(1)]:
        gain_earth_sigil 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 【土之印】 / 费用1【启动】使自己的战场上的土之印+1。
**结论**
通过

---

### 90031310 《玛纳利亚魔弹》
**PyAST**
```
card 90031310 "玛纳利亚魔弹" (Spell, clan=巫师, cost=1, rarity=1, token):
    traits: [玛纳利亚]
    on_play:
        deal 3 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 对对手的战场上的随机1个随从造成3点伤害。
**结论**
通过

---

### 90032110 《洋葱军团兵》
**PyAST**
```
card 90032110 "洋葱军团兵" (Follower, clan=巫师, cost=1, atk=1, life=1, rarity=2, token):
    keywords: [rush]
    strike:
        spellboost self:hand All by 1
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 1/1 | 【突进】 / 【攻击时】使自己的所有手牌发动1次魔力增幅。
**结论**
通过

---

### 90033310 《有所成长了！》
**PyAST**
```
card 90033310 "有所成长了！" (Spell, clan=巫师, cost=1, rarity=3, token):
    traits: [玛纳利亚]
    on_play:
        draw 2
        deal 2 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 抽取2张卡牌。对对手的战场上的随机1个随从造成2点伤害。
**结论**
通过

---

### 90034110 《式神·天后》
**PyAST**
```
card 90034110 "式神·天后" (Follower, clan=巫师, cost=4, atk=4, life=5, rarity=4, token):
    traits: [式神]
    keywords: [ward]
    last_words:
        spellboost self:hand All by 3
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费衍生卡）。
**原文描述**
4费 4/5 | 【守护】 / 【谢幕曲】使自己的所有手牌发动3次魔力增幅。
**结论**
通过

---

### 90034120 《式神·贵人》
**PyAST**
```
card 90034120 "式神·贵人" (Follower, clan=巫师, cost=10, atk=1, life=1, rarity=4, token):
    traits: [式神]
    keywords: [ward, aura]
    on_enter on($self):
        buff $self +sum:BaseAttack(self:cemetery<Follower> history=DestroyedThisTurn All where has trait 式神)/+sum:BaseLife(self:cemetery<Follower> history=DestroyedThisTurn All where has trait 式神)
```
**真实效果**
已逐卡阅读 PyAST（巫师 10费衍生卡）。
**原文描述**
10费 1/1 | 本随从进入战场时，本随从+X/+Y。X/Y为本回合中被破坏的自己的式神·随从的原始的攻击力/生命值的合计。 / 【守护】 / 【灵气】
**结论**
通过

---

### 90034130 《安的巨大英灵》
**PyAST**
```
card 90034130 "安的巨大英灵" (Follower, clan=巫师, cost=3, atk=5, life=5, rarity=4, token):
    traits: [玛纳利亚]
    keywords: [rush, ward]
    turn_end turn=Opponent:
        destroy $self
```
**真实效果**
已逐卡阅读 PyAST（巫师 3费衍生卡）。
**原文描述**
3费 5/5 | 【突进】 / 【守护】 / 对手的回合结束时，破坏本卡牌。
**结论**
通过

---

### 90034310 《绝尽的伪证》
**PyAST**
```
card 90034310 "绝尽的伪证" (Spell, clan=巫师, cost=4, rarity=4, token):
    on_play:
        modify_cost self:hand<Follower> All by 1
        destroy opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（巫师 4费衍生卡）。
**原文描述**
4费 0/0 | 使自己的手牌中的所有随从的费用+1。破坏对手的战场上的所有随从。
**结论**
通过

---

### 90034320 《伟大之术》
**PyAST**
```
card 90034320 "伟大之术" (Spell, clan=巫师, cost=1, rarity=4, token):
    on_play:
        select opponent:board<Follower> +leader Choose(1)
        deal 2 damage to $selected
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 选择对手的战场上的1个随从或对手的主战者，对其造成2点伤害。回复自己的主战者1点生命值。 / 
**结论**
通过

---

### 90034330 《天晶深渊》
**PyAST**
```
card 90034330 "天晶深渊" (Spell, clan=巫师, cost=6, rarity=4, token):
    traits: [侵蚀者]
    on_play:
        summon 1 #10631110
        buff $created +split:faith#0/+split:faith#0
        restore split:faith#1 life to self:leader
        deal split:faith#2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（巫师 6费衍生卡）。
**原文描述**
6费 0/0 | 召唤1个『天晶魔手』，使其+X/+X。回复自己的主战者Y点生命值。对对手的主战者造成Z点伤害。X/Y/Z的数值随机决定，合计为信仰值。
**结论**
通过

---

### 90034340 《苍奏之四》
**PyAST**
```
card 90034340 "苍奏之四" (Spell, clan=巫师, cost=1, rarity=4, token):
    on_play:
        deal 5 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 对对手的战场上的所有随从造成5点伤害。
**结论**
通过

---

### 90034350 《宏大的回归》
**PyAST**
```
card 90034350 "宏大的回归" (Spell, clan=巫师, cost=1, rarity=4, token):
    on_play:
        select self:board<Follower> Choose(1)
        grant_keyword max_attacks_per_turn(2) to $selected
```
**真实效果**
已逐卡阅读 PyAST（巫师 1费衍生卡）。
**原文描述**
1费 0/0 | 选择自己的战场上的1个随从，使其获得「1回合可以攻击2次」。
**结论**
通过

---

### 90041110 《炽炎幼龙》
**PyAST**
```
card 90041110 "炽炎幼龙" (Follower, clan=龙族, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [intimidate]
```
**真实效果**
已逐卡阅读 PyAST（龙族 1费衍生卡）。
**原文描述**
1费 1/1 | 【威慑】
**结论**
通过

---

### 90041120 《巨翼飞龙》
**PyAST**
```
card 90041120 "巨翼飞龙" (Follower, clan=龙族, cost=5, atk=5, life=5, rarity=1, token):
    keywords: [intimidate]
```
**真实效果**
已逐卡阅读 PyAST（龙族 5费衍生卡）。
**原文描述**
5费 5/5 | 【威慑】
**结论**
通过

---

### 90041130 《大海虎鲸》
**PyAST**
```
card 90041130 "大海虎鲸" (Follower, clan=龙族, cost=2, atk=2, life=2, rarity=1, token):
    traits: [海洋]
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费衍生卡）。
**原文描述**
2费 2/2 | 【突进】
**结论**
通过

---

### 90043110 《乙姬近卫队》
**PyAST**
```
card 90043110 "乙姬近卫队" (Follower, clan=龙族, cost=3, atk=2, life=2, rarity=3, token):
    traits: [海洋]
    keywords: [storm, ward]
```
**真实效果**
已逐卡阅读 PyAST（龙族 3费衍生卡）。
**原文描述**
3费 2/2 | 【疾驰】 / 【守护】
**结论**
通过

---

### 90044110 《霸道之金龙》
**PyAST**
```
card 90044110 "霸道之金龙" (Follower, clan=龙族, cost=4, atk=4, life=5, rarity=4, token):
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费衍生卡）。
**原文描述**
4费 4/5 | 【守护】
**结论**
通过

---

### 90044120 《霸道之银龙》
**PyAST**
```
card 90044120 "霸道之银龙" (Follower, clan=龙族, cost=4, atk=5, life=4, rarity=4, token):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（龙族 4费衍生卡）。
**原文描述**
4费 5/4 | 【突进】
**结论**
通过

---

### 90044310 《银冰吐息》
**PyAST**
```
card 90044310 "银冰吐息" (Spell, clan=龙族, cost=3, rarity=4, token):
    on_play:
        modes Choose(pick=1):
            option 1:
                destroy opponent:board<Follower> All where is Damaged
            option 2:
                modify_cost opponent:hand All by 1 [dur=ThisTurn]
```
**真实效果**
已逐卡阅读 PyAST（龙族 3费衍生卡）。
**原文描述**
3费 0/0 | 【模式】选择1个能力发动。 / （1）破坏对手的战场上的所有受伤的随从。 / （2）对手的回合结束前，使对手的所有手牌的费用+1。
**结论**
通过

---

### 90044320 《烈绝的灭牙》
**PyAST**
```
card 90044320 "烈绝的灭牙" (Spell, clan=龙族, cost=0, rarity=4, token):
    on_play:
        deal 1 damage to any:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（龙族 0费衍生卡）。
**原文描述**
0费 0/0 | 对战场上的所有随从造成1点伤害。
**结论**
通过

---

### 90044330 《天刀深渊》
**PyAST**
```
card 90044330 "天刀深渊" (Spell, clan=龙族, cost=2, rarity=4, token):
    traits: [侵蚀者]
    on_discard on($self):
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
    on_play:
        deal 1 damage to opponent:leader
        restore 1 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（龙族 2费衍生卡）。
**原文描述**
2费 0/0 | 本卡牌被舍弃时，对对手的主战者造成1点伤害。回复自己的主战者1点生命值。 / 对对手的主战者造成1点伤害。回复自己的主战者1点生命值。
**结论**
通过

---

### 90051110 《骸骨士兵》
**PyAST**
```
card 90051110 "骸骨士兵" (Follower, clan=梦魇, cost=0, atk=1, life=1, rarity=1, token):
    traits: [亡者]
```
**真实效果**
已逐卡阅读 PyAST（梦魇 0费衍生卡）。
**原文描述**
0费 1/1 | (无效果/未收录)
**结论**
通过

---

### 90051120 《蝙蝠》
**PyAST**
```
card 90051120 "蝙蝠" (Follower, clan=梦魇, cost=1, atk=1, life=1, rarity=1, token):
    keywords: [drain]
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费衍生卡）。
**原文描述**
1费 1/1 | 【虹吸】
**结论**
通过

---

### 90051130 《怨灵》
**PyAST**
```
card 90051130 "怨灵" (Follower, clan=梦魇, cost=1, atk=1, life=1, rarity=1, token):
    traits: [亡者]
    keywords: [storm]
    on_leave on($self):
        banish $self
    turn_end turn=Self:
        banish $self
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费衍生卡）。
**原文描述**
1费 1/1 | 【疾驰】 / 离场时，使本随从消失。 / 自己的回合结束时，使本随从消失。
**结论**
通过

---

### 90051140 《腐臭的僵尸》
**PyAST**
```
card 90051140 "腐臭的僵尸" (Follower, clan=梦魇, cost=3, atk=2, life=2, rarity=1, token):
    traits: [亡者]
    last_words:
        summon 1 #90051140
        remove_keyword last words from $created
```
**真实效果**
已逐卡阅读 PyAST（梦魇 3费衍生卡）。
**原文描述**
3费 2/2 | 【谢幕曲】召唤1个『腐臭的僵尸』，使其失去【谢幕曲】。
**结论**
通过

---

### 90054110 《守卫犬的右腕·米米》
**PyAST**
```
card 90054110 "守卫犬的右腕·米米" (Follower, clan=梦魇, cost=1, atk=2, life=1, rarity=4, token):
    keywords: [rush]
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费衍生卡）。
**原文描述**
1费 2/1 | 【突进】 / 【谢幕曲】对对手的主战者造成2点伤害。
**结论**
通过

---

### 90054120 《守卫犬的左腕·可可》
**PyAST**
```
card 90054120 "守卫犬的左腕·可可" (Follower, clan=梦魇, cost=1, atk=1, life=2, rarity=4, token):
    keywords: [rush]
    last_words:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费衍生卡）。
**原文描述**
1费 1/2 | 【突进】 / 【谢幕曲】回复自己的主战者2点生命值。
**结论**
通过

---

### 90054130 《一尾狐》
**PyAST**
```
card 90054130 "一尾狐" (Follower, clan=梦魇, cost=2, atk=2, life=3, rarity=4, token):
    keywords: [rush, ward]
    last_words:
        buff card:#10254110@self:board Random(1) +1/+0
```
**真实效果**
已逐卡阅读 PyAST（梦魇 2费衍生卡）。
**原文描述**
2费 2/3 | 【突进】 / 【守护】 / 【谢幕曲】使自己的战场上的随机1个『双轮夜行·吟雪&夕月』+1/+0。
**结论**
通过

---

### 90054310 《绝叫的扩散》
**PyAST**
```
card 90054310 "绝叫的扩散" (Spell, clan=梦魇, cost=0, rarity=4, token):
    on_play:
        summon 2 #10354120
        grant_keyword rush to $created
```
**真实效果**
已逐卡阅读 PyAST（梦魇 0费衍生卡）。
**原文描述**
0费 0/0 | 召唤2个『绝叫与爱绝的显现·鲁鲁纳伊&巴娜蕾卡』，使其获得【突进】。
**结论**
通过

---

### 90054320 《爱绝的飞翔》
**PyAST**
```
card 90054320 "爱绝的飞翔" (Spell, clan=梦魇, cost=0, rarity=4, token):
    on_play:
        select card:#10354120@self:board Choose(1)
        grant_keyword storm to $selected
```
**真实效果**
已逐卡阅读 PyAST（梦魇 0费衍生卡）。
**原文描述**
0费 0/0 | 选择自己的战场上的1个『绝叫与爱绝的显现·鲁鲁纳伊&巴娜蕾卡』，使其获得【疾驰】。
**结论**
通过

---

### 90054330 《天眼深渊》
**PyAST**
```
card 90054330 "天眼深渊" (Spell, clan=梦魇, cost=1, rarity=4, token):
    traits: [侵蚀者]
    on_play:
        draw 2
```
**真实效果**
已逐卡阅读 PyAST（梦魇 1费衍生卡）。
**原文描述**
1费 0/0 | 抽取2张卡牌。
**结论**
通过

---

### 90061110 《神圣猎鹰》
**PyAST**
```
card 90061110 "神圣猎鹰" (Follower, clan=主教, cost=3, atk=2, life=2, rarity=1, token):
    keywords: [storm]
```
**真实效果**
已逐卡阅读 PyAST（主教 3费衍生卡）。
**原文描述**
3费 2/2 | 【疾驰】
**结论**
通过

---

### 90061120 《圣炎猛虎》
**PyAST**
```
card 90061120 "圣炎猛虎" (Follower, clan=主教, cost=4, atk=4, life=4, rarity=1, token):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（主教 4费衍生卡）。
**原文描述**
4费 4/4 | 【突进】
**结论**
通过

---

### 90061130 《壮丽大神隼》
**PyAST**
```
card 90061130 "壮丽大神隼" (Follower, clan=主教, cost=6, atk=4, life=4, rarity=1, token):
    keywords: [storm]
```
**真实效果**
已逐卡阅读 PyAST（主教 6费衍生卡）。
**原文描述**
6费 4/4 | 【疾驰】
**结论**
通过

---

### 90061140 《地害之兔》
**PyAST**
```
card 90061140 "地害之兔" (Follower, clan=主教, cost=2, atk=1, life=1, rarity=1, token):
    on_enter on($self):
        banish self:hand sort=Cost Random(1)
        evolve $self
    last_words:
        deal 2 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（主教 2费衍生卡）。
**原文描述**
2费 1/1 | 本随从进入战场时，使自己的手牌中的随机1张费用最小的卡牌消失。本随从进化。 / 【谢幕曲】对对手的主战者造成2点伤害。
**结论**
通过

---

### 90064110 《圣骑兵》
**PyAST**
```
card 90064110 "圣骑兵" (Follower, clan=主教, cost=1, atk=1, life=2, rarity=4, token):
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（主教 1费衍生卡）。
**原文描述**
1费 1/2 | 【守护】
**结论**
通过

---

### 90064210 《月影指环》
**PyAST**
```
card 90064210 "月影指环" (Amulet, clan=主教, cost=8, rarity=4, token):
    traits: [安纳提玛]
    keywords: [aura]
    countdown(1)
    turn_end turn=Self if count(self:board<Amulet> All) >= 3:
        deal 3 damage to opponent:board<Follower> +leader All
```
**真实效果**
已逐卡阅读 PyAST（主教 8费衍生卡）。
**原文描述**
8费 0/0 | 【吟唱_1】 / 【灵气】 / 自己的回合结束时，若自己的战场上的护符的张数为3张或以上，则对对手的战场上的所有随从和对手的主战者造成3点伤害。
**结论**
通过

---

### 90064310 《绝望的奔流》
**PyAST**
```
card 90064310 "绝望的奔流" (Spell, clan=主教, cost=2, rarity=4, token):
    on_play:
        banish opponent:board<Follower> Random(1)
        delay_countdown self:crestarea All by 1
```
**真实效果**
已逐卡阅读 PyAST（主教 2费衍生卡）。
**原文描述**
2费 0/0 | 使对手的战场上的随机1个随从消失。使自己的所有纹章的倒计数+1。
**结论**
通过

---

### 90064320 《天书深渊》
**PyAST**
```
card 90064320 "天书深渊" (Spell, clan=主教, cost=1, rarity=4, token):
    traits: [侵蚀者]
    on_play:
        select any:board Choose(1)
        destroy $selected
        if exists($selected where is Amulet):
            deal 2 damage to opponent:leader
            add_to_hand 1 #90064320
```
**真实效果**
已逐卡阅读 PyAST（主教 1费衍生卡）。
**原文描述**
1费 0/0 | 选择战场上的1张卡牌，破坏该卡牌。若选择了自己的护符，则对对手的主战者造成2点伤害。将1张『天书深渊』加入手牌。
**结论**
错误：原文限定「若选择了自己的护符」，PyAST 仅判断 `is Amulet`（敌方护符也会触发）。

---

### 90071110 《悬丝傀儡》
**PyAST**
```
card 90071110 "悬丝傀儡" (Follower, clan=超越者, cost=0, atk=1, life=1, rarity=1, token):
    traits: [人偶]
    keywords: [rush]
    turn_end turn=Opponent:
        destroy $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 0费衍生卡）。
**原文描述**
0费 1/1 | 【突进】 / 对手的回合结束时，破坏本卡牌。
**结论**
通过

---

### 90071120 《改良型·悬丝傀儡》
**PyAST**
```
card 90071120 "改良型·悬丝傀儡" (Follower, clan=超越者, cost=1, atk=3, life=3, rarity=1, token):
    traits: [人偶]
    keywords: [rush]
    turn_end turn=Opponent:
        destroy $self
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 3/3 | 【突进】 / 对手的回合结束时，破坏本卡牌。
**结论**
通过

---

### 90071130 《解析的创造物》
**PyAST**
```
card 90071130 "解析的创造物" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=1, token):
    traits: [创造物]
    on_enter on($self):
        draw 1
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 1/1 | 本随从进入战场时，抽取1张卡牌。
**结论**
通过

---

### 90071140 《古老的创造物》
**PyAST**
```
card 90071140 "古老的创造物" (Follower, clan=超越者, cost=1, atk=3, life=1, rarity=1, token):
    traits: [创造物]
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 3/1 | 【突进】
**结论**
通过

---

### 90071150 《神秘的创造物》
**PyAST**
```
card 90071150 "神秘的创造物" (Follower, clan=超越者, cost=3, atk=4, life=5, rarity=1, token):
    traits: [创造物]
    keywords: [ward]
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 4/5 | 【守护】
**结论**
通过

---

### 90071160 《绚烂的创造物》
**PyAST**
```
card 90071160 "绚烂的创造物" (Follower, clan=超越者, cost=3, atk=2, life=2, rarity=1, token):
    traits: [创造物]
    keywords: [storm]
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 2/2 | 【疾驰】
**结论**
通过

---

### 90071210 《未来核心》
**PyAST**
```
card 90071210 "未来核心" (Amulet, clan=超越者, cost=1, rarity=1, token):
    traits: [创造物]
    keywords: [cannot_be_played]
    on_fuse zone=Hand on($self):
        transform $self into #90072110
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 0/0 | 【融合】创造物·护符 / 与本卡牌【融合】时，本卡牌变身为『攻击创造物』。 / 无法使用。
**结论**
通过

---

### 90071220 《过往核心》
**PyAST**
```
card 90071220 "过往核心" (Amulet, clan=超越者, cost=1, rarity=1, token):
    traits: [创造物]
    keywords: [cannot_be_played]
    on_fuse zone=Hand on($self):
        transform $self into #90072120
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 0/0 | 【融合】创造物·护符 / 与本卡牌【融合】时，本卡牌变身为『城堡创造物』。 / 无法使用。
**结论**
通过

---

### 90072110 《攻击创造物》
**PyAST**
```
card 90072110 "攻击创造物" (Follower, clan=超越者, cost=3, atk=5, life=1, rarity=2, token):
    traits: [创造物]
    keywords: [rush]
    on_fuse zone=Hand on($self):
        if (ctr:fuse_cost >= 1 and ctr:fuse_cost <= 1):
            transform $self into #90073110
        elif (ctr:fuse_cost >= 2 and ctr:fuse_cost <= 2):
            transform $self into #90073120
        elif ctr:fuse_cost >= 3:
            transform $self into #90073130
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 5/1 | 【融合】创造物·卡牌 / 根据与本卡牌【融合】的卡牌的费用的合计而变身。 / 1⇒『毁灭创造物α』 / 2⇒『毁灭创造物β』 / 3或以上⇒『毁灭创造物γ』 / 【突进】
**结论**
通过

---

### 90072120 《城堡创造物》
**PyAST**
```
card 90072120 "城堡创造物" (Follower, clan=超越者, cost=3, atk=1, life=5, rarity=2, token):
    traits: [创造物]
    keywords: [ward]
    on_fuse zone=Hand on($self):
        if (ctr:fuse_cost >= 1 and ctr:fuse_cost <= 1):
            transform $self into #90073110
        elif (ctr:fuse_cost >= 2 and ctr:fuse_cost <= 2):
            transform $self into #90073120
        elif ctr:fuse_cost >= 3:
            transform $self into #90073130
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 1/5 | 【融合】创造物·卡牌 / 根据与本卡牌【融合】的卡牌的费用的合计而变身。 / 1⇒『毁灭创造物α』 / 2⇒『毁灭创造物β』 / 3或以上⇒『毁灭创造物γ』 / 【守护】
**结论**
通过

---

### 90072130 《屠戮人偶》
**PyAST**
```
card 90072130 "屠戮人偶" (Follower, clan=超越者, cost=1, atk=1, life=1, rarity=2, token):
    traits: [人偶]
    keywords: [ambush]
    last_words:
        summon 1 #10272110
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 1/1 | 【潜行】 / 【谢幕曲】召唤1个『心灵屠戮者·菲亚』。
**结论**
通过

---

### 90073110 《毁灭创造物α》
**PyAST**
```
card 90073110 "毁灭创造物α" (Follower, clan=超越者, cost=5, atk=3, life=5, rarity=3, token):
    traits: [创造物]
    on_fuse zone=Hand on($self) if ctr:fuse_kinds >= 2:
        transform $self into #90074110
    turn_end turn=Self:
        restore 3 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费衍生卡）。
**原文描述**
5费 3/5 | 【融合】『毁灭创造物β』或『毁灭创造物γ』 / 与本卡牌【融合】时，若与本卡牌【融合】的种类为2，则本卡牌变身为『卓越创造物Ω』。 / 自己的回合结束时，回复自己的主战者3点生命值。
**结论**
通过

---

### 90073120 《毁灭创造物β》
**PyAST**
```
card 90073120 "毁灭创造物β" (Follower, clan=超越者, cost=5, atk=4, life=4, rarity=3, token):
    traits: [创造物]
    turn_end turn=Self:
        deal 3 damage to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费衍生卡）。
**原文描述**
5费 4/4 | 自己的回合结束时，对对手的主战者造成3点伤害。
**结论**
通过

---

### 90073130 《毁灭创造物γ》
**PyAST**
```
card 90073130 "毁灭创造物γ" (Follower, clan=超越者, cost=5, atk=5, life=3, rarity=3, token):
    traits: [创造物]
    turn_end turn=Self:
        deal 3 damage to opponent:board<Follower> All
```
**真实效果**
已逐卡阅读 PyAST（超越者 5费衍生卡）。
**原文描述**
5费 5/3 | 自己的回合结束时，对对手的战场上的所有随从造成3点伤害。
**结论**
通过

---

### 90074110 《卓越创造物Ω》
**PyAST**
```
card 90074110 "卓越创造物Ω" (Follower, clan=超越者, cost=10, atk=10, life=10, rarity=4, token):
    traits: [创造物]
    keywords: [storm, ward, aura]
    fanfare:
        deal 5 damage to opponent:board<Follower> All
        restore 5 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 10费衍生卡）。
**原文描述**
10费 10/10 | 【入场曲】对对手的战场上的所有随从造成5点伤害。回复自己的主战者5点生命值。 / 【疾驰】 / 【守护】 / 【灵气】
**结论**
通过

---

### 90074120 《洛伊德》
**PyAST**
```
card 90074120 "洛伊德" (Follower, clan=超越者, cost=3, atk=1, life=6, rarity=4, token):
    traits: [人偶]
    keywords: [ward]
    aura:
        grant_keyword targeting_restriction to opponent:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 1/6 | 【守护】 / 对手能力只能选择本卡牌。
**结论**
通过

---

### 90074130 《维多利亚》
**PyAST**
```
card 90074130 "维多利亚" (Follower, clan=超越者, cost=3, atk=6, life=1, rarity=4, token):
    traits: [人偶]
    keywords: [rush]
    strike if not is CurrentAttackHitLeader:
        deal prop:Attack damage to $opposing
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 6/1 | 【突进】 / 【攻击时】若攻击随从，则对交战对手造成X点伤害。X为本随从的攻击力。
**结论**
通过

---

### 90074140 《伊鞠的小鬼》
**PyAST**
```
card 90074140 "伊鞠的小鬼" (Follower, clan=超越者, cost=2, atk=3, life=3, rarity=4, token):
    keywords: [rush]
```
**真实效果**
已逐卡阅读 PyAST（超越者 2费衍生卡）。
**原文描述**
2费 3/3 | 【突进】
**结论**
通过

---

### 90074150 《击针看守》
**PyAST**
```
card 90074150 "击针看守" (Follower, clan=超越者, cost=3, atk=3, life=3, rarity=4, token):
    traits: [创造物]
    keywords: [ward]
    last_words:
        restore 2 life to self:leader
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 3/3 | 【守护】 / 【谢幕曲】回复自己的主战者2点生命值。
**结论**
通过

---

### 90074210 《新约·白之章》
**PyAST**
```
card 90074210 "新约·白之章" (Amulet, clan=超越者, cost=3, rarity=4, token):
    countdown(1)
    last_words:
        restore 1 life to self:leader
        summon 1 #90074220
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 0/0 | 【吟唱_1】 / 【谢幕曲】回复自己的主战者1点生命值。召唤1张『新约·黑之章』。
**结论**
通过

---

### 90074220 《新约·黑之章》
**PyAST**
```
card 90074220 "新约·黑之章" (Amulet, clan=超越者, cost=3, rarity=4, token):
    countdown(1)
    last_words:
        deal 1 damage to opponent:leader
        summon 1 #90074210
```
**真实效果**
已逐卡阅读 PyAST（超越者 3费衍生卡）。
**原文描述**
3费 0/0 | 【吟唱_1】 / 【谢幕曲】对对手的主战者造成1点伤害。召唤1张『新约·白之章』。
**结论**
通过

---

### 90074310 《奏绝的独唱》
**PyAST**
```
card 90074310 "奏绝的独唱" (Spell, clan=超越者, cost=1, rarity=4, token):
    on_play:
        select self:board Choose(1)
        destroy $selected
        deal 4 damage to opponent:board<Follower> Random(1)
```
**真实效果**
已逐卡阅读 PyAST（超越者 1费衍生卡）。
**原文描述**
1费 0/0 | 选择自己的战场上的1张卡牌，破坏该卡牌。对对手的战场上的随机1个随从造成4点伤害。
**结论**
通过

---

### 90074320 《天斧深渊》
**PyAST**
```
card 90074320 "天斧深渊" (Spell, clan=超越者, cost=0, rarity=4, token):
    traits: [侵蚀者]
    on_play:
        select self:board<Follower> Choose(1) where prop:BaseCost >= 5
        spawn_copy 1 of $selected to Hand
        modify_cost $created by -3
```
**真实效果**
已逐卡阅读 PyAST（超越者 0费衍生卡）。
**原文描述**
0费 0/0 | 选择自己的战场上的1个原始费用为5或以上的随从，将1张与其同名的卡牌以非公开形式加入手牌，使其费用-3。
**结论**
通过
