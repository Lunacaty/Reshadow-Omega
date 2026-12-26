# V6-A：行动实际造成了什么？2026-12-09（本地研究日志）

## 结论与边界

正式实验由新的随机 genesis 开始，没有借用 Gen4 模型或旧轨迹。两局完整自博弈、一个固定批次，验证**一个行动条件辅助目标能够给共享表示送入梯度**。这不说明强度提高、已掌握卡组或新架构优于 V5；没有发布、生成新原生模型或改云训练。为便于调用现有原生引擎，此实验新起点的计算图仍为 32/4/1 的 V5 形状，不等于定义了最终 V6 架构。

- 正式产物：`game/.omega-work/v6-research-dot-20261209-02/a/{fresh-public.jsonl,update/v6a_base.pt,update/v6a_head.pt,update/receipt.json}`。
- 随机基础 PT `f41178c31f866668a3f3ffb8bf38e7bd02d534b69e9eb41a3f4d75d14c33d694`；固定双边 RNET `5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a`；ordered AST 规则库 `d963c45dcdbe25bb2a74ff50e9f97492f2e7f6ae61de396005b26c30929f2d6b`。规则说明和赛制套牌是游戏输入，不是人类行动记录。此形状仍含原设计的规则词派生 card_threat 先验，不是“完全无先验”。
- 虫妖/造物鱼，预定新 seed 2026120905/906 交替先手；DeckSearch.dll `637872c1e4f2d6cb676b9efe5f73a087cbc3e083ddab239720d615ab51cb14bb`。双方主行动从同一个固定原生策略的完整合法目录按 softmax(T=1) 采样；无搜索、教师、奖励或人类记录。开局不换牌，待决选择随机取其合法候选；这两个阶段不被视为模型学习正确操作的证据。
- `fresh-public.jsonl` SHA-256 `5a944969095252f81c7bd00bcaba6d48819bc279c8eee14aa4ef4337ed4bc787`；两局 77 + 72 个主行动，149 行，103 个完整即时跃迁 + 2 个即时终局可用；10 次触发待选择、34 条跨回合均掩码，不将别人的动作或未来抽牌效果错误算给旧行动。整个未完成、拒绝、虚拟机故障或未解析生成的比赛拒收。
- 105 个行动，617 个仍可对齐的原手牌槽：606 个同卡、11 个同实体变牌（90072110×1、90072120×5、90073110×1、90073130×4）；另 55 个离手槽掩码，不把“失去 A，同时新增 B”臆断为 A 变 B。新增实体和多步选择暂不做分类。大多数实体没有变牌，即使分类器全部猜不变也会有 98.2% 逐槽准确率；不能用这一准确率评估。
- 原生/Python 选中动作 logit 最大绝对差 `2.6822e-7`。唯一已接受并保存的一次 SGD，学习率 0.001；梯度范数：主干 RMSNorm 0.102866、四标量头 0.585710、类别头 3.149597。基础仅 `act_in_norm.weight` 的 32 个数改变（L2=0.000102824），其余键及张量逐项相同；初始原生权重未变。单批次损失不是泛化分数。
- 新基础 `8883d11d89e3ba4c56dc1eb10db9fc4bcfd61267f4015091c16da76201c4ec17`；独立头 `b4d901bf9ff441ca3d2386114164f79ddb85bcaf38e284834b5096fb3b4cd3ad`；更新回执 `242fd4b4b107cf15d371419ff374f566139c9bed273adfc71f7cc2c1a8750a2d`。C 可以严格加载新基础，B 行为锚仍是初始原生模型，两者不是同一行为策略。

## 归因与接口

`tools/reshadow_omega/v6a_capture_strict.ps1:51–69,82–110`：在给原生策略推理之前就投影。己方剩余牌堆袋、观察到的对手牌袋均为零；只保留己手、双方公开战场的卡 ID 与前 10 个公开实体字段，以及领袖上下文的少数公开量。其余槽 pad、card=-1、特征清零。合法目录保留动作类别、源目标指针，以及明确指向领袖和融合材料位掩码的通道 19/24/25/26；不输入后态、未来发牌、敌手手牌真值、候选策略评分或实体整数身份。严格模式丢弃了不少本可合法使用的信息，是验证用的保守子集。

同一真实 runner 执行选中的行动，一次 `Execute` 的前后固定从行为者座位读取 base PP（不含 BonusPP）、combo、双方领袖 HP、自己手牌上当前卡 ID 及对应实体。回合切换、待输入不取 after。输出只绑定准备执行的那一行，`(seed,ordinal,catalog digest,chosen index)` 标识；不靠相邻轨迹行“猜”后继。实体身份仅用于配准训练目标，不进入网络。规则自己造成什么转化，就用什么类别，不规定 α/β/γ 优劣，也不因融合给奖励。这个 schema 是**即时、行动方可见的部分状态**，不是完整世界模型。

`tools/reshadow_omega/v6a_train_once.py:35–81,82–149`：核验牌表、各数组形状/掩码、手牌槽 ID、座位与编码，使用原策略选中行动的 `joint`（`omega_core.py:1238–1249`）和决策前手牌槽 contextual embedding。训练头包含 SmoothL1 的四个带符号差分和逐持久手牌槽分类（0 同卡，1+规则卡索引为转化结果，离手 ignore）。所有可用行动/有效槽参与，不按结果挑样；主干其余部分和策略输出头冻结。核验的是选中动作 logit，不是声称整张输出表逐项一致。不向原生导出私有头，亦未调整 V5/PPO 公用品。

原有 dormant transition_head 只有四个连续量，`omega_core.py:685–690,1245–1247`；`train_omega.py:410–434,961–965` 的反事实辅助优化只有显式启用才运行；`OmegaCounterfactual.cs:27–34,48–77` 的来源包含 LegacyPilot 及 determinized 后继，原四量是双方 HP、己 PP、相对随从数，不含 combo 或变牌类别。这是本次选择**单独训练头和新引擎样本**、而不把旧头称为 A 的理由。

## 运行与复核

仓库根目录，PowerShell 7.4+；采集默认输出每局一行 JSON 到标准输出。正式输出只应写新的专属路径，核验完整两局后再保存。Python 参数的哈希从上面的外部登记读取，不应自行重新计算并“信任”任意输入。重新运行请换空输出目录；下列 `update` 现在已存在，故训练器将拒绝覆盖。

```powershell
$g='game/.omega-work/v6-research-dot-20261209-02/genesis'
$a='game/.omega-work/v6-research-dot-20261209-02/a'
& ./tools/reshadow_omega/v6a_capture_strict.ps1 -ActorRnet "$g/genesis.rnet" -ActorSha 5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a -Seeds @(2026120905,2026120906)
python -B tools/reshadow_omega/test_v6a_train_once.py
python -B tools/reshadow_omega/v6a_train_once.py --data "$a/fresh-public.jsonl" --data-sha 5a944969095252f81c7bd00bcaba6d48819bc279c8eee14aa4ef4337ed4bc787 --base "$g/genesis.pt" --base-sha f41178c31f866668a3f3ffb8bf38e7bd02d534b69e9eb41a3f4d75d14c33d694 --actor "$g/genesis.rnet" --actor-sha 5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a --bank "$g/genesis_ast_bank.json" --out "$a/update" --seeds 2026120905 2026120906
```

五项正反单测覆盖：同实体转化、同牌不同实体和手牌重排、移除/新增不能误配、不同目标 ID 分开、待定/跨回合 masked 非零目标、未知卡/重复实体/错座位/私密字段、非零牌库袋/隐藏槽/越权特征/动作索引错误。整链验证是针对当前受信本地代码和固定输入，不是对任意引擎二进制的资讯流证明。首遍单步验收在写出前拒绝（旧断言误要求 RMSNorm 有 bias），复核后从相同初态同批重算一次，**没有叠加更新**。

单独的 `v6a_capture_public.ps1` + `game/.omega-work/v6a-engine-dot-20261209-01` 是早期 Gen4 参数化路径工具验证；标准编码器包含未排序的己方实际剩余牌库袋（`OmegaEncoder.cs:1971–1975`），因此不得将它当上述严格数据或导入正式训练。正式训练未消费任何旧对局、P02、锁定测试面板或先前诊断。下一步应先用独立新 seed 测适当归一化的标量误差、变牌/未变牌分别的召回及目标 ID top-k，并与相同样本预算的无辅助损失基线比较；不要以偏斜的总体槽位准确率或融合次数提拔模型。
