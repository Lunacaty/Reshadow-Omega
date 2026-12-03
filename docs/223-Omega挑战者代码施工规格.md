# Omega 挑战者代码施工规格与配对实验

给在 Reshadow Omega 上工作的执行 Agent。以工作树 `08e10b7` 上可见的源码为接口基线，正式运行时重新记录工作树指纹。第一批交付是同一批局面在两种牌手下可复核的动作、积分差和耗时。先读第 1–4 节和第 9 节即可开始第一批，不必等 PPO 或生态模拟写完。算法背景见[独立设计](竞技AI工程方案.md)，历史赛果见[与 Omega 的对照](竞技AI方案与Omega对照.md)。

## 1　从哪条调用链接入

下表左列均为已有符号。右列是建议修改点；下文标记「拟增」的类型、命令和文件目前均属设计。C# 名称按 DeckSearch 项目组织，Python 按 tools/reshadow_omega 组织。代码块给出接口契约或伪代码，类型名以本地接口为准。

| 打开文件，定位符号 | 第一刀怎么下 | 验收时观察什么 |
|---|---|---|
| [Program.Main](../game/tools/decksearch/Program.cs)、[OmegaTrainingPipeline.EvaluatePairedDuel](../game/tools/decksearch/Omega/OmegaTrainingPipeline.cs) | 增加研究专用命令与两侧牌手配置；四局对抗沿用已有 makeChallenger/makeDefender 工厂。每局每席位新建牌手，冻结模型可跨局共用 | A/A 同权重同工厂控制，重跑同赛程能对上每局动作。四局块的后两局结果已经换成挑战方视角 |
| [ITacticalAgent、IAsyncTacticalAgent、ActionKey](../game/tools/decksearch/BootstrapBeamTeacher.cs) | 新牌手实现已有三种决策方法。独立研究逻辑接收视角快照，由薄适配器将输出映射回当次真实候选 | 实际提交的 action key 对应且仅对应一个合法动作；换牌与选项提交的是所需 ID 集合/序列 |
| [PlayAndRecordMatchAsync](../game/tools/decksearch/Omega/OmegaTrainingPipeline.cs) | 挂研究记录器，旧 onDecision/onDecisionResult 只覆盖普通主阶段。另在起始自动选择、换牌、pending、普通动作的执行前后记录。留意主阶段有 Math.Clamp；研究模式在 clamp 之前捕获越界，计故障 | 各阶段请求数、答复数、引擎接受数能对账。当前 opening-choice 默认取前 MinSelect 项，第一轮双方共用并标 fixed，不给策略标签 |
| [Arena.SmartLegalActions](../game/tools/decksearch/Arena.cs)、[MatchRunner.GetLegalActions](../game/src/KernelV3/Battle/MatchRunner.cs) | 在相同状态下分别观察内核枚举、融合补充后的集合、排序截断后的集合。把既有生成顺序和排序提取成可观察阶段，避免为记录再执行一次有状态规则 | 每个被排除动作写明阶段、种类和键；已有模式产出顺序一致，64 槽前后端口径一致 |
| [GumbelSearchPilot](../game/tools/decksearch/Omega/GumbelSearchPilot.cs)、[PublicHandTracker](../game/tools/decksearch/PublicHandTracker.cs)、[OmegaPublicHistory](../game/tools/decksearch/Omega/OmegaPublicHistory.cs) | 共享隐藏世界准备与可见事件投影。主循环现用 `as GumbelSearchPilot` 调 StageRosterActionEvidenceAsync；需要该证据的两类牌手接相同小接口，保留接受动作后才 commit 的语义 | 同一输入下两牌手得到同序号事件和同后验摘要；失败提交、取消和分支模拟不推进真实 tracker |
| [OmegaEncoder](../game/tools/decksearch/Omega/OmegaEncoder.cs)、[IOmegaInferencer](../game/tools/decksearch/Omega/OmegaInference.cs)、[ReshadowOmegaModel.forward](../tools/reshadow_omega/omega_core.py) | 首批保持相同权重、词表和模型拓扑。以 EvaluateAsync 的 Full/Policy/Value 回包服务实验。主动作超过上限的研究路径见第 3 节 | 样本记录逻辑推理行、物理 batch、后端、等待时间及 CPU/GPU 回退。值分布按 Loss/Draw/Win 解码 |
| [OmegaReplayTrace](../game/tools/decksearch/Omega/OmegaReplayTrace.cs)、[OmegaDuelJournal](../game/tools/decksearch/Omega/OmegaDuelJournal.cs)、[OmegaEvaluationProtocol](../game/tools/decksearch/Omega/OmegaEvaluationProtocol.cs) | 沿用规则/二进制校验、单写者 lease、完整块恢复、职业分层；分支研究记录放旁表。恢复身份纳入双方算法及参数 | 开启日志前后行为一致；半个比赛块不可进入分母；换算法或权重生成新目录 |
| [OmegaPairEvaluation.Run](../game/tools/decksearch/Omega/OmegaPairEvaluation.cs)、[OmegaTransferStudy.Run](../game/tools/decksearch/Omega/OmegaTransferStudy.cs) | 前者固定 new 两个 Gumbel 且共用一个 model，后者有 candidate/ref/common-reference 语义。要评挑战者构筑与驾驶差，接入与竞技场同源的绑定工厂，扩充 cache 身份 | 支付矩阵的两局块按牌表视角；驾驶员锦标赛四局块按挑战方视角；共享对照只计一次成本 |

### 建议的提交边界

| 交付切片 | 拟增主要文件 | 可独立运行的产物 |
|---|---|---|
| S0 诊断与基准 | Omega/OmegaDecisionAudit.cs、Omega/OmegaChallengeStudy.cs | A/A 四局、候选剪枝清单、全局与每阶段的时延基线 |
| S1 冻结牌手的搜索挑战 | Omega/OmegaHistoryPilot.cs、Omega/OmegaSearchWorldFactory.cs | Gumbel 与共享历史树的配对赛，带完整搜索预算账 |
| S2 驾驶泛化与学习挑战 | Omega/OmegaPolicyRollout.cs、tools/reshadow_omega/train_policy_ppo.py | 新鲜行为轨迹、纯网络 A/B、同牌驾驶差 |
| S3 换牌与动态人口 | Omega/OmegaDeckEditStudy.cs、Omega/OmegaPopulationDynamics.cs | 已确认改牌的收益向量与多期环境结果 |
| S4 局面研究 | Omega/OmegaRouteStudy.cs、tools/reshadow_omega/verify_small_game.py | 指定牌对的条件分支树，含精确小局校验或估计标记 |

依赖为 S0 → S1、S0 → S2、S0 → S3，S4 的分支采样复用 S1。S2 同牌驾驶差和 S3 可以先用已有冻结牌手验证数据链。每个切片都是研究选项，旧工厂默认参数和训练协议保留为对照；当接口相同就直接复用已有文件，不必按表逐个建空类。

### 直接复用的四局比赛入口

集成骨架如下。MakePilot 是拟增的绑定函数，已有 EvaluatePairedDuel 的参数名列在示例里。先在单进程内顺序执行两臂，固定模型服务并预热；正式测吞吐时分批做 AB/BA 交错，隔离其它 GPU 作业。牌手工厂分配可变的 tracker/树/队列给单局实例。公共模型服务寿命覆盖整臂。

```csharp
// 设计片段。pools、decks、artifacts 等来自同一个已解析 manifest。
AblationMatchupSummary RunArm(PilotSpec spec, string armDirectory)
    => OmegaTrainingPipeline.EvaluatePairedDuel(
        challengerName: spec.Algorithm, defenderName: "frozen-fair-teacher",
        workerPools: pools, decks: decks, pairCount: blocks, baseSeed: scheduleSeed,
        makeChallenger: (rt, d) => MakePilot(spec, rt, d),
        makeDefender: (rt, d) => MakeFairTeacher(teacherSpec, rt, d),
        firstBlock: firstBlock, evidenceDirectory: armDirectory, evidenceFiles: artifacts);

var control = RunArm(controlSpec, controlDirectory);
var candidate = RunArm(candidateSpec, candidateDirectory);
// Join 按 (stratum, fixture.Index, Seed, DeckA, DeckB)，不是按完成顺序。
// 结果已转换为挑战方视角；不要在聚合时再反转后两局。
```

历史教师参数从已冻结清单解析，对照现有 [OmegaResearchRun 工厂](../game/tools/decksearch/Omega/OmegaResearchRun.cs)中的 fair-teacher 与 privileged-teacher 两个条件，确认两臂均未打开可见性特权。新配置文件本身也列入 evidenceFiles。同一个旧权重搭配不同算法会得到不同研究身份。上述骨架用于复用既有四局赛；新策略随机流、研究回调仍需按下一节传到每局，不可仅靠替换工厂完成。

## 2　决策、随机数和回放合同

建议只为研究入口增加以下值类型。完整裁判对象只交给裁判适配器和测试夹具。不要把 referee replay 或包含真对手牌表的配置传进策略构造函数。

```csharp
// 拟增。下标均从零开始。跨局身份在运行清单里给出。
internal readonly record struct DecisionId(long Episode, int Ordinal, int Seat);
internal enum DecisionPhase { OpeningChoice, Mulligan, Main, Pending }
internal sealed record DecisionAudit(
    DecisionId Id, DecisionPhase Phase, string ViewHash, string ContextHash,
    int KernelCount, int ExpandedCount, int OfferedCount,
    string[] OfferedKeys, string[] SubmittedKeys, bool Accepted, string Source);
internal sealed record PilotSpec(
    string Algorithm, string WeightsHash, string VocabHash, string BeliefMode,
    string CandidateMode, string OpponentPolicyId, int Simulations, int Horizon,
    bool LethalVerifier, int? DecisionLimitMs, string AuxiliaryPolicyId);
```

**一次决策的生命周期。** 给每次请求分配 ordinal（含 pending、起始选择与换牌），冻结 actor、合法集合、上下文和视角摘要，调用策略，检查返回键/数目/顺序，再提交引擎并记录接受结果。pending 用 prompt.PlayerId，普通动作用 runner.ActivePlayer。提交前采集对手事件的似然，接受后才提交后验更新。收集训练样本只接受已经执行的动作，VM fault 或决策上限中断写故障记录。强制动作可跳推理，仍推进历史。注册完整实验输入后由 journal 事务提交整块，研究旁表临时写后校验，以 (run, block, game, ordinal) 幂等归并。恢复时已有比赛结果而缺旁表，则标缺失或按相同版本重建，不能把补表重复计分。

**键的两种用途。** 现有 ActionKey.From 用真实实例号和排序后的 MaterialSig，适合在同一引擎回放中精确定位动作。跨假设世界的 ObservationKey 另编码 kind、玩家可见的源/目标句柄、选择模式、材料和有序选项。可见句柄按该玩家第一次可观察的入区/揭示事件分配；多张同牌保留费用变化、公开来源和先后关系。未公开对象只能用规则公开的匿名槽位。历史树键用模式、座次、己方初始牌表、逐次可见事件与自己提交过的动作；卡表、规则、投影器、蓝图版本作为命名空间。不要仅哈希截断张量；旧历史中揭示过又盖回的卡可能改变合法后验。

**隔离随机流。** 现有主阶段的 stepSeed 来自比赛 seed 和决策计数。新研究赛使用赛程生成器预先独立抽取 engineSeed、policySeedA/B、worldSeed、evaluationSeed。序列化时标记用途，只在裁判清单保存 engineSeed。策略仅接自己的 seed 和可见历史。两个比较臂复用同一套外生种子；与旧成绩历史复现另列。确定性研究按模拟次数截止并使用稳定 tie-break；限时赛按单调墙钟，记录实际完成次数。两者各有 run id。缓存身份至少含 assembly、牌池/AST、全部策略配置与工厂版本、牌表、visibility、赛程、种子协议、时限、硬件/后端与有效环境开关。

**回放前缀。** OmegaReplayTrace.Verify 校验完整终局及可执行文件哈希；分析第 k 步需独立的 prefix replay 操作，使用原二进制或在目标版本生成新开发回放。重演到第 k 个事件提交前，核对上下文、席位、合法键和 k 以前的事件流；只将该席位投影传给规划器。路线复评分开使用新的条件世界。若输入是不可达前缀、版本不匹配或服务在 VM 等待点没有可恢复快照，返回结构化原因，不从真实未来补全。

## 3　合法动作与 64 槽模型如何共存

当前主阶段网络张量为实体 48 × 30、动作 64 × 8，另有卡索引、区域掩码、源/目标 token 与己方/对手牌袋。GetLegalActions 中融合枚举单材料；SmartLegalActions 另补部分双材料或多材料动作，再按类别截到 64。能执行的融合组合可能比这两层都多。建议分三步提交。

1. **测量。** 日志同时留 kernel、expanded、offered 三组键；离线诊断对每个可融合源列出候选材料子集，由 CanFuseCards 校验。若顺序会影响结果就枚举有序选择。多目标、排序和等待提示用 prompt 的实际约束。设穷举上限，到上限时覆盖标为 partial，另记已验数量/未知数量。报告全体局面和争议局面的裁剪率、按动作类别的丢失量、候选碰撞与无法编码的实体。
2. **离线全量打分。** 拆 EncodeMainPhase 为「从完整合法集合计算公共张量与全局统计 → 对每个完整候选生成动作描述 → 对动作描述分页」。现有 playableCards、readyAttacks、合力打脸、nonReservedPlayable 和 EndTurn 回填均可能受页内集合影响，必须在分页前完成。选择提示里有基于序号的特征，应保留规范全局序号。对每页调用同一策略头，收集**未归一化** logits，拼回整表后做一次 masked softmax。不要拼各页概率。实体 token 溢出、多个材料坍缩到同一目标特征需分别测；分页本身不能修复两种动作特征完全相同的问题。
3. **供牌手实际执行。** 裁判给研究牌手与研究回放传同一完整动作目录，输出用键映回原始 PlayerAction，不能把全量目录的索引当旧 64 槽索引。先在小目录验证单页与分成多页时每个 logit/WDL 在固定后端容差内一致，再用 65 个候选、最优动作位于第 65 项的夹具验收。旧版短名单仍由原路径产生。把「扩全候选」与「换搜索算法」做成两个独立实验因素。

```text
context = encode_context(seat_view, full_legal_catalog)
features = encode_all_actions(context, full_legal_catalog)
for page in ordered_chunks(features, 64):
    logits[page.keys] = infer_policy(context.tokens, page).raw_valid_logits
assert keys(logits) == unique_keys(full_legal_catalog)
distribution = softmax_over_all_keys(logits, temperature)
selected_key = sample_or_argmax(distribution, policy_rng)
return validate_and_resolve(selected_key, current_catalog)
```

若相同材料首项导致网络分不清不同组合，先用等先验和独立续局估值评测失分；确有影响再增材料集合池化或前缀头。训练/推理两端同时版本化，固定旧权重继续作对照。宽动作分支抢预算时记录未访问键；「未访问的先验质量」可计算，「被漏掉的真实胜率」须靠反事实评测。

## 4　共享观察历史树的最小可比赛实现

### 4.1　状态所有权与接口

```text
HistoryPilot.Decide(live_request)
    trusted adapter -> freeze seat knowledge, create authorized world factory
    planner(view, factory, inference, opponent policy, budget) -> key, trace
    trusted adapter -> resolve key in live request

WorldFactory.Sample(root_view, world_rng) -> disposable simulated runner + two trackers
Sim.NextDecision() -> Terminal | Main(seat, catalog) | Pending(seat, prompt)
Sim.Apply(key) -> observations visible to each seat, next phase or failure
Tree[history_of_root_player] -> Edge(key, prior, visits, sum_score)
```

真实分支可从 GumbelSearchPilot.CloneSearchWorld、BattleState.CloneExplicitHiddenWorld 和 PublicHandTracker.CloneForRollout 接起；工厂须对未知牌顶、隐藏手牌、生成来源等做不变性验证。MatchRunner.AttachPlaying 约束克隆点；战斗结算中途或等待 VM 输入时不得假定单凭 BattleState 就能恢复解释器。首轮从稳定主动作节点采样，在同一模拟 runner 内自然推进并提交后续 pending。真正根部为 pending/mulligan 时先让两臂使用同一个冻结选择策略，记录 fallback 及分母；要研究这些根，需从最近可恢复边界重放到该提示并核对条件历史。对手 tracker 从该模拟世界下对手有权观察的历史构造，避免携入对手在真实局看到的暗手。无法重建时用约定的无历史对手模型，并单列研究范围。

### 4.2　迭代与计分伪代码

```text
Search(root, budget):
  tree = new decision-local map
  for simulation in deterministic_ids_or_until_deadline:
    sim = root.world_factory.sample(seed_for(simulation, "world"))
    opp = draw_frozen_opponent_once(simulation)   # 有牌表/风格相关性时联合采样
    path = []; root_history = root.visible_history
    while not sim.terminal and not cutoff:
      req = sim.next_request()
      if req.seat != root.seat:
        key = opp.sample(req.actor_view, req.catalog, sim.opponent_rng)
      elif req.phase uses common fixed controller:
        key = common_controller(req.actor_view, req.catalog)
      else:
        node = tree.lookup_or_expand(root_history, req.catalog, network_prior)
        assert node.legal_key_set == req.visible_legal_key_set
        edge = argmax(Q_init_or_mean + c * prior * sqrt(1 + node.N)/(1 + edge.N))
        path.append(edge)
        key = edge.key
      sim.apply(key); root_history.append(sim.events_visible_to_root, own_action_if_any)
    score = final_score_for_root_or_cutoff_value(sim, root.seat)
    for edge in path: edge.N += 1; edge.W += score
  return legal_key_with_max_visits, visits_and_means, completed_simulations
```

初值 Q 可取根视角的网络积分或 0.5，先固定一种。胜/平/负积分为 1/0.5/0。叶估值在网络支持的请求席位上计算；对手请求点的 WinScore 要先做 1−WinScore，再回传给根。若用对手视角估值，它是当前采样世界内的估计，必须跨根后验平均，并做与根视角价值头的消融。固定动作策略的换牌/提示也要计推理和时限。相同玩家连续行动不变号。模拟世界由规则自身推进随机事件；如果规则在 Execute 内结算机会，不再额外抽一次。截止优先选择可编码的稳定叶；非法动作、VM fault 和无可恢复视角标记无效。缺少有效模拟时回退到事先确定的合法根策略，输出原因、耗时与比例。虚拟损失或并发树更新放到串行参考版之后。

**手算夹具。** 同一根视角有两个等概率暗手 H/T。动作 A 只在 H 赢，B 只在 T 赢。从同一根按任意混合选 A/B 的期望为 0.5；逐世界知道答案再取最大会虚报 1。另设观察动作 C，后续看见公开信号再判断，若扣除代价后期望 0.8，规划器应选 C。夹具用人工指定效用以便精确验证。再测连续两次己方选择、对手 pending、纯和局、同一根所有动作强制、零有效粒子。确定性转移和固定叶值下，访问一次的边均值应与手算值相同。

**信念更新勾连。** 复用 OmegaParticleFilter.EffectiveSize、OmegaPublicHistory 的顺序检查。若观察 o 的提议分布为 q，新增子粒子的未归一权重为旧 w × p(转移,o | 旧粒子,行为模型)/q(转移 | 旧粒子,o)；若对手动作已经计入更新便不再在 rollout 根重复乘。公开揭示是硬约束，自己主动出牌不作为对手行为证据。记录 ESS/K、零支持、重采样、fallback、公开事件类型；用可枚举微型牌堆与精确 Bayes 后验比较，再比较关闭证据/开启证据的校准和实战差。完整分支发生概率按后验和行为策略统计，不能用 PUCT 探索次数充当自然发生概率。

## 5　PPO 如何接到现有权重与采样格式

### 5.1　单独定义行为轨迹

[现有 OTRAJ 读入器](../tools/reshadow_omega/train_omega.py)支持 OTRAJ002/003，内含 target_pol、WDL、隐藏标签等字段。target_pol 可来自教师平滑或搜索，无法反推出真实抽样动作和概率。给 PPO 另建版本化 episode 分片，避免改动旧 dtype 的字节边界。首版每分片可用无压缩列式数组加 manifest，先保证 C# 写/Python 读的逐字段测试；吞吐达标后再决定是否换编码。

| 粒度 | 必填数据 | 类型、语义及读入检查 |
|---|---|---|
| manifest | schema、engine/feature/model/vocab/behavior/roster/split 指纹、温度、预算、可训练阶段 | 声明字节序、dtype、shape、每列校验和；同一 PPO 批次绑定同一行为快照。双方牌手不同的对手样本不能混入学习席位 |
| episode | id、seed_block_id、seat_map、各席位 learner 标志、winner、end_reason、step 起止 | 引擎 0/1 是赢家席位，−2 是平，−1 或超限进入故障表。首版仅终局完整轨迹训练 |
| decision | ordinal、seat、phase、source、view/context hash、policy_mask、chosen_local、old_logp、old_v、obs | old_logp/old_v 用 float32；old_v=P(win)−P(loss)。obs 保存当时的实际输入，不能从重放后的未来重新编码 |
| ragged 候选 | action_offsets[T+1]、合法键、各动作特征、chosen_global 或 chosen_local | offsets 从 0 开始单调、最后等于有效总数；chosen_global=offset+chosen_local。每行唯一且合法。沿用 64 模式也保存实际候选数 |
| 旁表 | 席位自己的下一决策、终局积分、可选搜索蒸馏目标、隐藏监督 | 索引按 episode/seat/ordinal 建，不能移到下一局。真暗牌仅可用于离线标签 |

首个 PPO 控制组只学主阶段，换牌/选择沿用冻结辅助牌手，记录行为来源。策略从实际合法 logits 按已登记温度抽样，写入该分布的 log probability。禁用会覆盖采样的斩杀器、argmax、搜索和教师干预；若某些阶段保留固定控制，同轨迹记录但 policy_mask=0。首版将这些中间步折叠到相邻可训练主决策的转移，按席位最后一个有效决策分配终局奖，席位无有效决策时跳过。后续全阶段训练时，换牌需有联合子集分布或不放回的有序前缀分布；若环境只识别无序集合，应定义唯一生成顺序或对等价序列概率求和。不可把旧 2×手牌数的保留/换走评分直接作为整个换牌集合的 logp。

### 5.2　学习器参考计算

```python
# 伪代码。每个 seat_rows 只含同一局同一学习席位按时间排序的有效决策。
for seat_rows in completed_learner_seats:
    next_value, next_adv = 0.0, 0.0
    for i in reversed(range(len(seat_rows))):
        r = seat_rows[i]
        last = (i == len(seat_rows) - 1)
        reward = terminal_signed_score(r.seat, winner) if last else 0.0
        delta = reward + gamma * next_value - r.old_v
        advantage[i] = delta + gamma * gae_lambda * next_adv
        value_target[i] = advantage[i] + r.old_v
        next_value, next_adv = r.old_v, advantage[i]

logp = segmented_log_softmax(valid_action_logits / behavior_temperature)[chosen]
ratio = exp(logp - old_logp)
policy_loss = -mean(min(ratio * normalized_adv, clip(ratio, 1-eps, 1+eps) * normalized_adv))
value_loss = cross_entropy(wdl_logits, final_label_for_this_seat)
loss = policy_loss + 0.5 * value_loss - 0.01 * mean(legal_distribution_entropy)
```

首版用终局 WDL 辅助价值头。value_target 留作 GAE 诊断，改为回归它须单列实验。WDL 标签沿用 0 负、1 平、2 胜，网络三列顺序见 OmegaPrediction。归一化优势只用学习席位有效行，在切 minibatch 前算均值、方差；常量优势使用有限分母。起始 γ=1、λ=0.95、clip=0.2、AdamW 学习率 1e−4，每批 2,048 个有效主动作起步、至多 4 个 epoch、minibatch 256；采样仍收完整局，允许超过批目标。记录有效样本、KL、clip fraction、熵、梯度范数和 WDL 校准。固定采样模型、关闭会改变 logp 的 dropout/数据增强，比较 GPU/SIMD 精度；首次优化前重算 ratio 应在已标定的数值容差内接近 1。若不符，优先查顺序、掩码、精度、温度、参数快照和特征，不训练该批。

手算检查：己方连续两步 old_v=[0.2,0.4]，最后获胜，γ=1、λ=0.95，则第二步优势 0.6，第一步为 (0.4−0.2)+0.95×0.6=0.77。输家最后 old_v=0.1 时优势 −1.1。和局回报 0。专门用这三例查跨席位符号。

**训练与导出。** 同一批次读取冻结行为模型 → 完整局采样 → 原子封存分片 → PPO 更新 → 导出与旧拓扑兼容的 pt/rnet 及词表 → 对同一批合法动作比较 Python/C# 输出 → 冻结为下一行为版本。原始 on-policy 批用完即退役；教师与搜索样本放独立 CE 队列，另记辅助权重与 GPU 小时。模型注册采用现有冻结/登记入口，研究运行只写候选。恢复身份需含优化器、采样快照、RNG、分片清单、已消费 batch/epoch、所用对手混合版本。旧蒸馏与 PPO 尽量从同一 BC 起点各自继续；比较时对账数据生成和训练的总成本。

### 5.3　未见套牌的代码实验

以 B/C/D 的冻结计划为既有基线。用多重集距离 `size − Σ min(count_train, count_test)`（等长同职业）标出离最近训练牌表的距离，另用核心包/版本整族分组。私有开发集用来试结构；最终留出集禁止进入语义调参、自对弈、构筑器代理和对手先验拟合。生成出的留出卡也按既有暴露审计登记。

拟增加输入时，先做相同快照、相同数据的消融：旧网络 → 独立原始牌表 token → 原始牌表加已知增减和公开资源事件。DeckEncoder 的输入为 (card_embedding, copies)，以带 copies 权重的 attention/pooling 聚合，同牌表换排序输出不变。原始身份、电平/数值和可见事件需按卡池版本解析。新增 token 涉及 48 槽位置，首版可以在现有 deck context 槽做投影相加，以零初始化新增投影实现旧模型等价启动。声明语义/导出格式版本，C# 原生后端、Python daemon 与导出布局做同观测逐值/选招对账；新格式未支持的后端明确拒绝研究条件。按每副牌计算 `skill_gap = score(specialist,d) − score(universal,d)`，同一固定对手/预算/种子块换驾驶员，专精训练使用单独适应种子并计成本。汇总每职业最差家族和套牌排序反转；专业牌手自身须在独立复赛达到可复现的强度。
### 5.4　对手池、专精牌手和训练轮次

拟增 league manifest，记录每个对手的 policy_id、父快照、算法、权重/词表、预算、可用规则域和对战行。局开始时按冻结的 opponent_mix 抽一次，整局保持选中的牌手；抽取职业、套牌及对手的联合权重要落盘。第一轮 PPO 实验与旧课程使用同样的对手暴露与起点，单独比较学习法。更换对手课程放在下一项消融。历史模型退役后保留权重与已打比赛，不能在异步 worker 还在采样时覆盖同名快照。

| 角色 | 训练数据与更新范围 | 用途 |
|---|---|---|
| 通用候选 | 所有训练职业与牌表的 on-policy 轨迹。每批只更新一个快照，采样完成后原子封存 | 进入纯网络、搜索和迁移三个固定面板 |
| 对手池成员 | 冻结冠军、历史快照、独立反制者。初期缺少反制者时记录实际重分配权重 | 对手 ID 与牌表条件化时需在 belief prior 中只暴露赛前允许的信息 |
| 专精牌手 | 复制通用起点，在目标牌表的适应种子训练固定 GPU 分钟数；用独立开发种子选择 checkpoint | 与未适应的通用牌手打相同封存对手，估计该牌的驾驶差。独立统计零样本结果 |
| 反制者 | 冻结被测牌手，另一策略对其训练，复赛用未参与训练的牌表/种子；保留多个初始化 | 获得已发现的单边改进下界，并检验新冠军是否只学会打老师 |

若要实现第 4 节原方案中的限制策略集混合，先用固定面板建立有向积分矩阵 M，在同座次平均、同赛制、同候选策略集的情况下转成零和收益 A=2M−1。用线性规划求 `max v, subject to p≥0, sum(p)=1, Σ_i p_i A_ij≥v 对每个 j`。有未测关键单元先补测。按 (1−ε)p+ε·Uniform 冻结成下一轮对手分布，另存种子、求解残差与温度。超过历史池容量时保留能抓住当前弱点或表现差异明显的成员；从训练采样列表移除不影响历史复赛身份。此处 p 只决定训练遇到谁，生态 q 的质量约束由第 7 节管理。

## 6　构筑器如何产生可确认的换牌收益

**接口。** 拟增 `ProposeEdit(parent, rules, pool, proposalRng) -> EditProposal?` 与 `ConfirmEdit(proposal, environment, pilotSpec, schedule) -> EditResult`。EditProposal 保存 parentKey、childKey、职业、完整牌表、remove/add 的 (cardId,copies)、生成策略和环境 epoch。parent 不可变，先复制计数字典，逐张验证余额，删除零份条目，合计张数、限制卡、职业、卡池和规则交给 DeckRuleResolver.ResolveAndValidate；子本有效且规范键不同才排赛。DeckFactory.ProposeSingleSwap 已有可用对照，其 Validate 是 private；扩展时在类内复用或提取同一验证路径。跨赛制的研究 ID 另外包含 format、职业和 chosenExtraClans。每次淘汰都保留母子关系及失败原因。[现有生成与校验](../game/tools/decksearch/DeckFactory.cs)

**给定的一组比较。** 锁定同一驾驶员 p、同一对手 f、同一环境权重 x 和种子块 b。打 child 对 f 的两种先后手，打 parent 对 f 的两种先后手。两边按各自牌表视角取 1/0.5/0，得到 `d[f,b]=(sum_child−sum_parent)/2`。每个独立块的差值在 [−1,1]。常规矩阵任务中的 OmegaAdaptiveAllocation.PairSeed 含两副牌的身份，替换 parent 后会自然变种子；配对换牌实验**另以 (experiment_id, foe, replicate) 派生共同种子**，将 deck key 留给缓存和任务身份。不要假定不同构筑洗出相同的牌，只要求两边的边际洗牌符合规则。方差未改善则报告配对实测方差。

```text
for proposal in deduplicate(propose_from_archive()):
    enqueue(candidate, parent, frozen_opponent_panel, discovery_seeds)
for foe in panel:
    delta[foe] = mean(d[foe, valid_complete_block])
score_delta = sum(environment.share[foe] * delta[foe] for foe in panel)
shortlist = race_with_declared_game_budget(discovery_blocks)
confirm(shortlist, independent_seeds, locked_sample_count, second_frozen_pilot)
```

**存储。** 对已测单元存 `(rules, visibility, rowDeck, columnDeck, rowPilot, colPilot, firstSeat, blockId, gameId, result, valid, seed, replayRef)`，保留独立块，不能只存均值。共享母本比赛可被多个变体引用；重抽样时共享母本的同一块应一起抽。单元漏测且 x_j>0 时，公布已覆盖质量 m 与积分范围 [已测积分, 已测积分+1−m]；优先补测可能改变晋级的未知格。完整缓存身份包括算法配置与搜索预算，缓存命中不抵实战预算。

**提议与档案。** 按原有随机、单换、MAP-Elites、代理搜索做并行条件，分别设置相同新打局数和相同墙钟两套结果。新算法同时提议联合替换（例，两张组件一起进、两张一起出）；每个 proposal 写完整 diff。用代理 ensemble 的均值和分歧选择要实测的区域，保留随机探索；按牌表家族和时间分训练/校准。档案格子的终局回合数等行为描述只由固定参考对手面板产生。环境更新后用实测矩阵重新计分，候选升级使用锁定复赛；Δ 的下界>0 且达到预注册实用幅度才宣称有改良。若另一强牌手导致排序翻转，按驾驶员分别出榜并输出翻转的对局。

## 7　七个忠诚群与流动群的实现合同

拟增纯函数 `Advance(state, publishedObservations, config) -> nextState`。State 包含 epoch、职业与牌表索引、七个职业条件份额、一个全局流动份额、历史可见积分及样本量。对局记录为 epoch t 使用的快照。收益、牌表全集与 q 均双缓冲，所有群从同一个旧状态更新。接入位置为现有矩阵测量与 MetaEcologySolver 之间；旧均衡解、OmegaPopulationStudy 的离散个体实验各作一个参照。[现有矩阵求解](../game/tools/decksearch/Omega/MetaEcologySolver.cs) · [个体对照](../game/tools/decksearch/Omega/OmegaPopulationStudy.cs)

```text
x_t = .72*q_free + sum(.04*embed(c, q_loyal[c]) for c in seven_classes)
payoffs = M @ x_t                          # 仅完整有效或明确标注的估计矩阵
feedback_queue.publish(epoch=t+delay, evidence=draw_observations(payoffs, observation_budget))
update u from entries visible by t         # delay=0 表示本期比赛结束即可看见
for group g, eligible D:
    q_new[g] = zeros(D)
    for source i with q_old[g,i] > 0:
        logits[d] = (u[d] - deck_cost*(d!=i) - class_cost*(class[d]!=class[i])) / tau
        choice = (1-epsilon)*stable_softmax(logits) + epsilon*explore[D]
        q_new[g,i] += (1-eta)*q_old[g,i]
        q_new[g,D] += eta*q_old[g,i]*choice
verify all group masses, then atomically publish epoch t+1
```

限制 τ>0，或单独提供 τ=0 并列均分的分支；对 softmax 先减最大值。explore 在合法牌内归一，职业首次发布正份额前必须有合法候选。新牌在指定公布期进入目录，之前的历史不可见；试验期有少量探索质量，来自原群体总量。每期保存 `epoch, matrixHash, pilotHash, visibleUntil, class, deck, loyalMass, freeMass, totalMass, measuredScore, games, outcomeInterval` 及聚类后的牌表数量。有限样本模式按实际对局抽取反馈；对同一局双方收益互补，收缩先验带上时间与分母，避免将冷门牌一次获胜当成 100% 长期胜率。

**可手算的测试。** 七职业各一副牌，初始流动群均匀，每个职业总份额都等于 1/7。若流动群全选第一职业，新分布应是 [0.76,0.04,0.04,0.04,0.04,0.04,0.04]。取 η=0，任何 M 都不得改变份额；取 η=1、ε=0、无转换成本、两副候选收益相同，流动群应均分候选。后一个夹具在两候选的转移核单测中运行，七职业整体验收另测。复制一份完全等价牌表去重后职业份额不变。运行石剪布循环、强势牌被反制和一次延迟发布试验；分别输出份额曲线、发现到流行的滞后、前 K 名稳定性。未知行为参数作为配置做敏感性分析。

## 8　指定牌表对的路线查询

拟增 `AnalyzePrefix(request, refereeReplay, seatView) -> RouteReport`。请求中须明确 **谁知道哪副牌**。赛前明表可对双方公开两份清单；闭表下分析者可要求“裁判发对手牌组 D 的局”，行动策略仍按席位当时的职业先验推断。分别报告“在分析情景 D 中的实际期望积分”和“牌手根据可见信息估计的积分”。若需分析双方在已知牌表下如何互相反制，则固定为明表模式并登记对手策略族。

**前缀复评步骤。**

1. 用第 2 节的前缀接口还原一个稳定决策，得到可见条件、合法动作和权重归一的后验。从相同的独立根世界块比较各候选；每个候选固定根动作，之后两席由已登记的延续策略各看自己的信息行动。关键动作固定取样数，首轮建议 32 个根世界做探查；从探索结果挑出的动作另取独立样本确认。
2. 用根块均值的配对差估计 Q(a)−Q(b)。同一世界内反复打 8 次可减少未来随机性，独立根世界数不随之乘 8。默认共同根，分歧后的机会按规则用独立子流。两种牌手在该入口必须有同样的迟延、可见性和可探索候选。
3. 将未来同一行动者能看见的事件串作为分支标签；用独立策略 rollout 的加权频率估计条件概率（估计某个固定动作后的分支时条件为该动作）。低概率分支允许聚合 other_visible，并写其总质量；研究报告必要时分别向两席位投影，不公开私有手牌。保存到稳定前缀的引用及公开/私有访问等级。
4. 只有双方私有信息集、合法动作、机会分布和终端都可枚举的小树才能作 certified。按公开历史建树，同信息集共享行为策略，不能每个世界各取一次 max。给定混合策略，在每个玩家信息集用对手及机会到达概率加权求最佳响应。零和时两方单边改进之和为 NashConv；用序列形式 LP 校对小树值，输出双方策略值界、求解残差与证书容差。若证书交给别人验证，一并导出树/分布哈希、动作顺序、策略概率和上下界。任意未枚举机会、未处理 pending、学习叶估值或超预算均返回 estimated 和原因。

```json
{
  "schema": "omega-route-study-v1",
  "informationMode": "closed",
  "requestSeat": 0,
  "phase": "main",
  "prefixRef": "fixture-07/decision-11",
  "continuationPolicy": "frozen-common-policy",
  "status": "estimated",
  "coverage": {"legal": 3, "evaluated": 2, "omittedKeys": ["end"]},
  "actions": [
    {"key": "play:h1", "score": 0.60, "rootWorlds": 50},
    {"key": "attack:b2:b4", "score": 0.56, "rootWorlds": 50}
  ],
  "pairedDifference": {"firstMinusSecond": 0.04, "ci95": [-0.08, 0.16]},
  "next": [{"after": "play:h1", "visibleEvent": "draw:known-to-seat", "child": "n2", "prob": 0.20}],
  "otherVisibleMassAfterPlay": 0.80
}
```

这个示例是接口夹具。0.04 的差包含零，且一个合法动作未评估，渲染器应显示“两个已测动作暂不可区分，仍有一项未测”。不要选点估计最大的动作渲染成必走线路。

## 9　怎样判定比 Omega 有明显提升

### 9.1　最小可交付的 A/B

若只批一轮预算，先做 S0 加 S1 的 **E1**，固定权重、候选、验证器、对手、信息模式与资源约束，只更换搜索。若只有 S0 完成，可以交付覆盖诊断和 A/A 噪声，不能提前宣布棋力提升。下面的默认阈值是本次研究建议，先导后、看正式结果前锁定。

| 实验 | A 与 B 如何配 | 报什么结果 |
|---|---|---|
| E0 接线 | 同一 Gumbel 双工厂、相同牌表和策略随机流；控制条件做两遍 | 每局重放一致性、相同角色的动作/结果、单边故障率。异步后端若有数值漂移，量化基线再定容差 |
| E1 搜索 | 同一权重下 Gumbel / 历史树各对同一冻结教师；再让两名牌手直接交手；斩杀开关等值。先固定可比较的调用预算，再在相同 p95 时限下复验 | 主终点为对共同教师的 28 格等权配对积分差；直战积分率、根估值误差、p50/p95、预算耗尽率、未解决 pending 比率为次终点 |
| E2 动作目录 | 旧/全候选 × Gumbel/历史树的 2×2。首轮 E1 两臂都用旧目录。若 Gumbel 全候选尚不可用，先给纯网络做 1 因素比较，不能归因交互 | 丢失好动作的频率与复评分差；单列无裁剪局面，用于排查分页副作用 |
| E3 学习 | 同一初始 BC、同规则与训练牌表、匹配训练种子。旧课程续训 / 纯 PPO / PPO 加蒸馏；冻结同一个搜索器与纯网络两种推理条件 | 实战积分差、每 GPU 小时和每万采样局提升、过往强手池的遗忘、G1/G2 同牌驾驶差；纯学习与加搜索成绩分列 |
| E4 构筑/生态 | 每种提议器同真实比赛预算，各自产出候选后在共同封存 x、第二驾驶员及独立种子复赛。对同一个 M 再运行三种生态模型 | 母子配对改良、确认后最优积分、前 K 召回/重合、跨牌手后悔、各职业质量守恒和多人群轨迹敏感性 |
| E5 路线 | 完整小树对精确解；大局用盲抽根块、更深搜索、第二延续策略复评 | 精确小局 NashConv、动作后悔，估计局含可见条件、未测质量、分支概率、最优动作翻转率与未决率 |

### 9.2　块、样本量与判定公式

共同教师实验对同一个 fixture 各打四局。原四局中挑战者执 A 与 B 各两局，各有一次先后手；日志已将赢家转换为挑战方视角。令 s_A,b 与 s_B,b 为该固定块两种配置的平均积分，δ_b=s_B,b−s_A,b；一个差值成本是 **8 局**。若直接 A 对 B 只需四局，零假设为积分 0.5。支付矩阵的两局换座块是另一种测量。故障记录保留，核查两臂非对称缺失；有效性严重不平衡时不能只删除失败局得出正面结论。

主终点 `Δ = mean_over_28_strata(mean(delta_block in stratum))`。正式赛每格至少两个独立完整块才能估计格内方差，稀疏时继续采样或报告精度不足。固定模型对固定职业面板可在每格内抽独立种子块做配对 bootstrap；若要外推到新牌表家族或训练过程，还应按家族、匹配训练种子分层，保留共享对照的相关性。只有三颗训练种子时单列每颗的方向、效应与区间，谨慎表述跨训练随机性的结论。现有 Summarize 的积分率区间继续服务旧门禁；不要用两臂区间相减代替配对差区间。

样本量先用开发赛的块差标准差 σ_h 测算。独立格近似下，等权方差为 Σ_h σ_h²/(28²·n_h)。给定要证明的阈值 δ₀ 与预期实际提升 δ₁，设计使标准误 ≤ (δ₁−δ₀)/(z₀.₉₇₅+z₀.₈)，再向上取整到完整的 28 格轮次。例：各格 σ≈0.20、δ₀=0.02、δ₁=0.05，则近似需 (2.80×0.20/0.03)²≈349 个独立配对块，向上取整 364 块，即 2,912 局。若先导方差更高、需校正多重比较或家族相关明显，应重新计算。该数字仅演示估价。

建议预注册 E1 的“明显提升”为**正式 Δ 的双侧 95% 下界 > +2 个百分点**，且两臂均满足同一硬件上的预定 p95 时限、关键战术门、可见性与合法性合同。开发期只选择一个最佳候选进主检验；同时验证多个候选时预注册 Holm 等校正并重算预算。区间上界≤0 表示该设定下无正向提升证据且结果偏向基线；区间跨 +2 点列未决或不足实用幅度，报告原始效应。示例：Δ=+4.5 点、区间 [+2.1,+6.9] 过效果门；区间 [+0.3,+6.9] 仅能支持正向效应。超人水平另按独立设计的人类协议度量。

### 9.3　研究命令、产物与退出语义

先执行现有 `DeckSearch --omega-contract-test` 与 `DeckSearch --omega-verify-replay <same-build-replay>` 确认基线；这两条命令已经存在。以下三个 **拟增** 命令建议统一接受一个 JSON 配置，避免几十个运行开关发生漂移。配置内的种子、资源上限和文件哈希必须写实值。

```text
DeckSearch --omega-challenge-study <experiment.json>       # 审计、共同对手配对赛、直战
DeckSearch --omega-route-study <route-request.json>       # 前缀、双席知识、预算、分支输出
python tools/reshadow_omega/train_policy_ppo.py --manifest <train.json>

run/<identity>/inputs.json           # 实际参数、牌手/引擎/权重/数据/后端指纹
run/<identity>/schedule.json         # 冻结职业格、牌表、座次、种子块与实验臂
run/<identity>/arm-A/, arm-B/        # 现有 journal、各局回放及无效尝试
run/<identity>/decisions/            # 逐阶段覆盖与合法性；裁判与视角日志分开存
run/<identity>/analysis.json         # 分母、按格配对差、区间、成本、状态及原因
```

研究配置的最小示例（数值为开发烟测）：

```json
{
  "schema": "challenge-study-v1",
  "experiment": "E1-dev",
  "arms": {"A": {"pilot": "gumbel", "simulations": 16}, "B": {"pilot": "history", "simulations": 16}},
  "shared": {"weightsManifest": "frozen-pilot.json", "opponent": "frozen-fair-teacher",
    "candidates": "legacy64", "belief": "same-frozen-prior", "lethalVerifier": false,
    "auxiliaryPolicy": "shared-frozen", "information": "closed"},
  "schedule": {"rosters": "dev-rosters.json", "strata": 28, "blocksPerStratum": 2, "seed": 713001},
  "budget": {"mode": "fixed-simulations", "maxMatchDecisions": 900},
  "report": {"primary": "paired-score-difference", "practicalMargin": 0.02, "isConfirmatory": false}
}
```

加载器将名字解析成绝对路径和哈希；未知枚举、空面板、缺失权重、重复 fixture 或未实现的组合直接报错。16 次模拟只用于结构调试；两种搜索每次模拟开销不同，正式等预算比较应固定限时或同时匹配推理行和引擎步上限。封存复验需再加推理 p95、有效后端、校正方法及锁定样本量字段。每轮 status 分为 passed、below-margin、insufficient-precision、invalid-protocol、incomplete，退出码区分程序故障和实验未获胜。建议只有协议完整、统计决议已写盘的研究作业正常退出；模型晋级继续走现有独立入口。

## 10　合并前的最小验证集

| 测试或检查 | 具体输入 | 通过条件 |
|---|---|---|
| 真实决策阶段 | 各一例 opening、换牌、对手 pending、主动作、连续己方行动、强制动作 | 日志每次恰有一对请求/结果；请求 seat、实际提交及有效标签正确 |
| 隐藏信息等价 | 两个真实暗手和牌序不同、根视角相同的局面，同策略 seed | 固定模拟次数时输入、根分布与选择一致。改变已合法揭示的卡时允许改变；故障打印首个不同字段 |
| 动作上下文与分页 | 64/65 个边界、多材料、同名不同费用、EndTurn 不同页 | 键无碰撞、全量模式能执行最后一项、单页/多页同动作 logits 对齐、裁剪原因可查 |
| 离线/在线记录 | 一局有赢、一局有平、一局中止，外加中途强制固定选择 | PPO 双端读写指纹/索引一致；无效局与教师行不入比率损失；终局奖归属和第 5 节手算一致 |
| 搜索与分支 | H/T 隐藏博弈、可观察后再选、等待点不能克隆、取消一次模拟 | 小局价值/最佳动作吻合；失败模拟不回填虚构价值；不修改真实 tracker，不遗留访问计数 |
| 构筑与人口 | 母本与自身、两张联动替换、只对冷门对手变强、η=0、流动群全换职 | 自比较差为零；校验拒绝非法改牌；按 x 加权的改良正确；八群质量及职业底线正确 |
| 重试与报告 | 杀掉一次未完成的块、重复读取共享对照、改一个 belief 开关、缺一臂 | 恢复后有效局不重计；不同配置不串缓存；不完整配对与故障数单列 |

执行顺序建议分两次交付。**第一次交付 S0 的 A/A、64 槽诊断和 S1 的共同对手开发赛**，附输入清单、可复演的败局、按职业格的差值及每千有效局成本。**第二次根据失分来源选一项改动**，锁定正式预算后复验；若泛化或构筑排名先成瓶颈，就从 S2 同牌驾驶测试或 S3 母子复赛开始。这样一份工程报告可以明确写出哪项改动带来多少收益、在哪些牌组失效、为此多花了多少计算。
