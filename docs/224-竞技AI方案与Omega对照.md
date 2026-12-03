# 竞技 AI 方案与 Reshadow Omega 的差异及接入顺序

2026-12-02 · 执行模型交接

**在 Omega 上动手的 Agent 请先打开[《Omega 挑战者代码施工规格与配对实验》](Omega挑战者代码施工规格.md)。** 第一批只需交付同工厂回归、候选动作诊断，以及冻结权重下两种搜索对共同对手的开发赛。施工规格逐项给出源码符号、记录格式、搜索与训练伪代码、手算夹具和正式判定公式。本文用于核对历史证据与技术取舍。

**建议保留 KernelV3、Omega 的赛程与回放、冻结权重以及已经做过的迁移实验。第一笔开发预算用于判别失分来源。** 同一个决策先查强动作能否进入候选，再查牌手在不同隐藏世界中如何评价它，最后查独立续局积分是否支持它。只有知道主要损失在哪一层，才能决定优先改动作接口、叶估值还是训练方法。

先完成的[独立设计](竞技AI工程方案.md)文件 SHA-256 为 `3227337D6D03C1BFAF67C69A906673C4282F9AA0F39597BC9BE7040BE274443D`。随后只读核对工作树（Git HEAD `08e10b7`）中的源码和本地实验产物。以下历史数字来自保存的比赛，无新增训练或对局。文中的种子号是标识符。

## 1　现有强度能支持什么决定

| 核对项 | 仓内证据 | 对执行顺序的影响 |
|---|---|---|
| 公平教师对抗 | strict-v1 三颗种子的 5A 各 224 局，分别 101 胜、98 胜、96 胜，零和局，即 45.09%、43.75%、42.86%。每次统计判定均为 insufficient-precision | 三次点估计均低于 50%，值得以此收集失分局。各次区间仍跨界，赛程有共同结构，不能把 672 局简单当独立样本宣布显著 |
| 同一模型的战术门 | 项目 219 记录三颗均过 5B 的 6/6 终局门，同时 4B 终审裸网对旧贪心点估计为 69.64%、68.75%、66.96% | 已知短战术题留下作回归；新增覆盖资源保留、跨回合交换和对手响应的留出局面 |
| 已见卡组成的新牌表 | 种子 20261203 的封存 Panel B 涵盖 21 套牌、1,176 个四局块。原始 JSON 的排名 Kendall τ=0.84616、前三重合 2/3、所选第一名的参照后悔值为 0，整项状态 insufficient-precision | 保留这颗牌手做选牌排序基线。排名与参照一致并不能给出它与专家驾驶的胜率差，须另测 |
| 旧赛程及吞吐 | 第二轮旧 5A 跨职业只覆盖 7/21 对。后续正式门禁改用 28 格分层。旧 221 报告记录了批推理瓶颈，后续 219 记录 293 卡 T4 对照中矩阵/自博弈墙钟加速中位数分别为 2.636×/2.427× | 新算法直接使用现行分层赛程、异步推理和已记录的固定批形状。重测新算法自己的每步成本；旧速度不可直接换算 |

可复核的输入为[正式种子一](../game/.omega-work/219-evidence/strict-curricula-v3/20261203/training-report.json)、[种子二](../game/.omega-work/219-evidence/strict-curricula-v3/20261204/training-report.json)、[种子三](../game/.omega-work/219-evidence/strict-curricula-v3/20261205/training-report.json)、[封存 B 原始赛果](../game/.omega-work/219-evidence/sealed-evaluation-v4/20261203-panel-B.json)及[第三轮报告 §11.9–11.10](219-ReshadowOmega-第三轮开发与研究执行计划.md)。本次读取的本地 sealed-evaluation-v4 目录有这一个面板结果和状态文件；其余封存面板的最终状态需从相应产物确定。已阅 B 的聚合指标可用于复核历史基线，后续研究另留独立最终面板。

## 2　逐模块接入决定

| 技术面 | Omega 当前代码或证据 | 独立方案的差异与执行决定 |
|---|---|---|
| 裁判与竞技场 | C# 引擎、换座换驾驶员的比赛块、回放中有动作上下文、规则与可执行文件指纹，可重演终局。[回放](../game/tools/decksearch/Omega/OmegaReplayTrace.cs) · [比赛日志](../game/tools/decksearch/Omega/OmegaDuelJournal.cs) | 复用 MatchRunner、ActionKey 和 journal。派生只含本席位知识的历史作为搜索输入。先建立同信息集变换测试；裁判专用 seed/双方牌表留在竞技场 |
| 合法动作 | SmartLegalActions 添加部分融合材料组合，候选超过 64 时按动作类别排序截取，并记录 pruned 计数；编码器主阶段和选择亦有 64 槽上限，裸网在编码范围内取 argmax。[候选处理](../game/tools/decksearch/Arena.cs) · [编码器](../game/tools/decksearch/Omega/OmegaEncoder.cs) · [牌手](../game/tools/decksearch/Omega/GumbelSearchPilot.cs) | 粗搜可以限候选，路线分析需要引擎级完整合法枚举或明确遗漏。先测引擎合法数、组合法覆盖及实际剪枝频率；分清引擎从未枚举、竞技场剪掉、网络低估三类。如果发生在关键分支，先以分块打分/合法前缀做离线参照，再改二进制协议 |
| 牌语义与泛化 | 已有 SymbolicAstEncoder、OrderedRuleEncoder、对手牌袋和暗槽预测，并有 B（已见卡新牌表）、C（含留出卡）、D（留出核心组合）冻结计划；B 生成时要求与训练牌表重叠低于 0.85。[模型](../tools/reshadow_omega/omega_core.py) · [面板生成](../game/tools/decksearch/Omega/OmegaStudyPlan.cs) | 保留现有语义编码及隔离审计。B 可锚定 G1，C 接 G3，D 用作 G2 的一部分；新增整族留出、未见机制 G4，以及同牌同对手的通用/专精驾驶差。先比较「只聚合剩余牌」与「原始牌表、已知变化和当前资源交互」各自带来的收益 |
| 推断隐藏世界 | 搜索已有候选牌表假设、粒子、历史动作证据、fallback 计数。非粒子有假设的路径含 20% 边际采样；各开关具有不同语义。[根决策](../game/tools/decksearch/Omega/GumbelSearchPilot.cs) · [粒子](../game/tools/decksearch/Omega/OmegaParticleFilter.cs) · [公开追踪](../game/tools/decksearch/PublicHandTracker.cs) | 沿用现有采样器作为对照。新分支共享己方观察历史上的动作统计，固定对手快照，比较有无动作证据、闭表/明表和罕见牌的后验校准；先从生成及洗入事件查硬约束。读取己方剩余牌袋的位置也要用双世界测试验证未知洗入时的可见性。这里提出的是测试假设 |
| 对弈搜索 | 当前入口用 Gumbel 根决策、预算分配、决定化 rollout 和可选当回合斩杀验证。已有对根动作和跨回合资源的研究入口。[搜索](../game/tools/decksearch/Omega/GumbelSearchPilot.cs) · [资源研究](../game/tools/decksearch/Omega/OmegaResourceStudy.cs) | 保留强基线。在同一观察和预算上比较 Gumbel 与共享历史树。开/关斩杀验证器作为独立因素。公共信念 CFR+ 仅先做可枚举短局；考虑叶估值和反制者后再扩深 |
| 学习器 | 已有 BC、DAgger、战术演练、自博弈搜索标签。Python 训练器组合策略监督、WDL、辅助项、信念损失及可选锚点 KL；有隔离、恢复和固定数据消融工具。[损失实现](../tools/reshadow_omega/train_omega.py) · [固定数据对照](../tools/reshadow_omega/run_fixed_data_ablation.py) | 保存现有老师和种子。独立方案的 PPO 是新候选；先收新鲜行为概率做纯 on-policy 对照，再加蒸馏。相同总资源下测是否比继续现有课程划算。不要把旧教师标签直接填进 PPO 比率分母 |
| 自主构筑 | 已有协同构筑生成、代理辅助搜索、按格子存精英、对手面板及冠军卡牌消融。[生成器](../game/tools/decksearch/Omega/SynergyDeckGenerator.cs) · [代理](../tools/reshadow_omega/surrogate_cmamae.py) · [矩阵与冠军消融](../game/tools/decksearch/Omega/MetaEcologySolver.cs) | 在现有 random/single-swap/MAP-Elites/surrogate 条件上统一真实新打局数。加母本—子本配对积分差、独立确认集、第二驾驶员和环境变迁下的排名反转；比较同一核心包整体替换与逐张替换 |
| 环境 | MetaEcologySolver 用适应层指数更新、职业内软选择、均值与残差；PopulationStudy 另有 18/25 流动玩家、每职业 1/25 忠诚玩家的个体实验，15% 概率尝试构筑，按个人结果选择。[均衡](../game/tools/decksearch/Omega/MetaEcologySolver.cs) · [个体实验](../game/tools/decksearch/Omega/OmegaPopulationStudy.cs) | 保留这两个参照。新群体转移核显式引入资讯滞后、惯性和转职成本，以同一 M 比较三者的首个反制者、排名、周期和份额区间。用户给定 28/72 只固定人口构成，不能据此辨识玩家多久换卡组 |
| 指定卡组对路线 | 现有 replay 能复演已选动作。OmegaCounterfactual 在选中决策上试两个动作，目标为近端生命、PP、场面变化；另有终局搜索与资源研究工具。[分支采样](../game/tools/decksearch/Omega/OmegaCounterfactual.cs) · [回放](../game/tools/decksearch/Omega/OmegaReplayTrace.cs) | 在同一回放上增加从一个前缀分叉、合法备选列表、冻结对手/反制者、续局配对误差、按观察分支的策略树。未访问动作和概率质量显式输出；只有精确小局模式附最优性证书 |

## 3　执行模型的第一轮工作包

以现有 293 卡范围启动；在运行清单登记实际卡池与覆盖差异。两个比赛协议分开：评牌手沿用四局块换驾驶员及座次，评同一驾驶员的牌表矩阵可以用两局换座块。每个对照保存同权重、同预算、同赛程的配对结果。以下是后续施工规格。

| 顺序及改动范围 | 输入、操作与应交付结果 | 怎样用结果决定下一步 |
|---|---|---|
| A · 已有产物复账 | 读三个 strict-v1 的 candidate、training-report、exposure-audit；对账各 224 局及门禁。取研究用开发局的 replay，并用现有引擎回放入口重演。在干净开发种子重新生成缺失轨迹 | 若回放不能复现，先定位规则哈希、候选键或可见事件差异。封存 B/C/D 不用来选超参 |
| B · 覆盖与败局定位 | 在 28 个职业配对格内抽开发局，初筛每格两块。保留全部决策计数，再以位置、费用、回合、候选数分层抽 128 个争议节点，同时抽随机节点作对照。记录完整合法/竞技场/网络候选、教师动作、先验排名和叶估值。同一规则状态变换隐藏世界后复查策略输入 | 强动作未进入候选则优先修候选；在候选内而搜索压低独立复测的好动作，则查粒子、叶估值和深度；仅对同一老师很弱则转入独立对手面板 |
| C · 最小对弈挑战者 | 从 B 固定的开发节点开始，用相同粒子分别给原搜索和历史树；同一冻结权重、同叶函数，统一高预算续局评估。测试根动作固定后的多分支结果；正式比赛各自遵守同一 p95 时限且计全部推理成本 | 同开发预算无明确收益就保留 Gumbel，按结果调查叶值或另试 PPO。开发赢家需在独立牌表/种子、多个对手上复赛 |
| D · 构筑效度 | 选同职业的母本、一个单卡变体、一个联动包变体，对冻结 x 测配对差。让另一强牌手重复同表。同预算比较随机/旧代理/新提议；保留每一换牌 diff 及复赛局 | 若换驾驶员就翻转且区间足够窄，先分开发布「通用牌手榜」和「专精牌手榜」，回到 G2 找驾驶失误 |
| E · 生态与线路 | 用已测支付矩阵跑七忠诚群加流动群，对照既有均衡解和个体实验；指定一对卡组，从换牌及一个中盘节点各导出一棵可验证分支树 | 生态提交份额守恒及已知循环夹具；路线提交精确小局、估计局、遗漏动作和独立重放。必要的实际高手比赛单列排期 |

第一轮即可执行的既有接口包括 `DeckSearch --omega-verify-replay <path>`、`DeckSearch --omega-baseline [条件] [区块数] [首区块] [workers] [种子] [RNET]` 和 `DeckSearch --omega-population <RNET> <轮数> <重复数> <workers> <种子> <每格对子数> [人数]`。使用既有启动环境、候选权重与相应词表，逐次保存完整参数。冻结迁移实验另用 Python 的 registered evaluation 入口及其哈希检查。[命令分派](../game/tools/decksearch/Program.cs) · [注册评估](../tools/reshadow_omega/run_registered_evaluation.py)

**预算换算。** 例如先复核 128 个节点，每节点 3 个动作、每动作 32 个独立后验世界、各 1 次续局，共 12,288 条续局。先测 8 个节点估计秒/续局与块内方差，再决定做全量还是只保留 2 个候选。开发阶段以差值方向和失败样本筛查；对外给出提升前另锁定正式块数。基于当前本地证据，最值得优先交付的成果是一个能回答「这一步是否漏掉好动作，以及它会把哪副牌评低」的开发面板。
