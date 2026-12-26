# Reshadow V8.1 · 实现与验收日志

2026-12-12 15:15–15:34（UTC+8）｜基线：Git 82dbbbe 的未提交工作树，不能用 HEAD 重建本批 V8 源码。

**裁决：同一自然前缀上，已从只能执行首步，推进到多条不同首步的二步计划真正跑通。** 第四轮的核心反例得到有界引擎实证；还不能把「两步走完」说成打赢一局、学会长期规划或达成 OTK。下列所有本次引擎实测均止于有界转移，不是终局实验。原设计三项研究主张仍待独立实验。

- 对照：[原设计](RESHADOW_V8_ARCHITECTURE_20261212.md)、[第四轮验收](RESHADOW_V8_REACCEPTANCE_ROUND4_20261212.md)。
- 本机只做构建、推理、极短引擎前缀、内存张量/梯度与数据合同检查。未启动训练、更新权重、跑整场比赛、访问或变更云端、改动 V5.3 或重新启用旧调度。没有载入真人回放、卡名路线、牌组专用规则或额外收益。
- 本次文件在 `tools/decksearch/V8/`、`tools/reshadow_v8/` 及本日志。原先已改的 Program.cs、.gitignore、Omega、Kernel、旧收据都不在改动范围内。隔离构建只用了 `tools/decksearch/obj/v8-ultra` 和 `runs/v8_ultra_contract/bin`。未提交、未推送。

## 1. 最小见证和失败记录

旧收据中 6 个自然整图根的 12 张决赛图均以 EndTurn 开始；24 条臂零完整。不能把这组旧终局实验与下面两个新的短前缀当成等样本对照。

| 探针 | 真实前缀 | 全部候选 | 至少两次目标操作、无未计划回退、游标一致 | 不同完整首步 | 未解决 |
|---|---:|---:|---:|---:|---:|
| 中性策略，seed 20261212，actor 1 | 2 个主动作 | 12 | 5 | 3 | 7 个后继不合法 |
| 存量 G1/G2 双进程只读推理，同 seed，actor 0 | 3 个主动作 | 12 | 10 | 5 | 2 个后继不合法 |

两个前缀不是同一个局面，不能用 10/12 与 5/12 推算神经策略更优。每行内部的候选都从同一局面、同一公开先验世界的独立克隆执行。两行的失败均为 `no_matching_legal_action`，原始每条记录可通过命令逐项打印。

中性前缀中的三种首步：

1. 规则自动反推的 `ast_visible_af82361340f8da4a_b0`：T1 EndTurn，过真实对手回合和抽牌，T2 走观测边 `next_turn_draw_and_opponent_action`，绑定实体 65 出牌，PP 从 2 到 1。把后继偏移改为 0，实测拒绝 `turn_offset_mismatch`。
2. 同 T1 先出牌（1→0），后选择额外费用；以及相反的先申请额外费用、再出牌。第二步都重新查询引擎菜单。
3. 游标按 0→1→2 递增，两个执行输入分别是 0 和 1。每次动作有执行前局面、合法集、实际下标、前后游标、接受状态及生命/费用变化。没有把计划耗尽写成已获胜。非终局的 status 仍是 unknown。

初版只保留不同首步而遗漏前向等待候选，实测仅两个完整首步，跨回合门禁失败；改为优先回溯可见手牌对应的 AST 操作符、保留同首步不同来源提案后通过。开发中两次构建曾暴露三元表达式/集合构造错误，Python 曾暴露动作编码循环缩进错误，均修复后复测。非 V8 编译警告没有顺带改动。

## 2. 契约与实现边界

| 位置 | 已实施 | 明确限制 |
|---|---|---|
| V8ConstraintSolver / V8RouteSynthesis | 逆向连接 AST 提供者与读取/消耗端；按层和稀缺读项扩展；多项依赖可合取，追踪重置、实际付款、可见实体、独立材料及显式等待。冷启动允许结束回合，不再强制先花牌。独立前向提案仅用可见菜单，消融走实际观察动作的符号轨迹。 | 有界启发式回溯，不是所有 AST 算术的完备求解器。规则写入是候选依据，不是触发成功证明。当前采集深度上限 5，缺复制、折扣或生成链时可能未解。 |
| V8PlanExecutor / V8PolicyGraph | 游标试推进，Execute 接受后提交；动作后的分支延至提示结算及下一决策检查，回合偏移不符、循环、坏边及不支持的 guard 不得默许。引擎菜单再核对主体、目标、材料与版本；不把同类型任意动作全部当等价。 | `FullPlanCompleted` 只表示这条路径耗尽；边界上实际终局获胜和之后续局胜负另记。未解决提示的局面不作为独立克隆根。 |
| V8PromptMenu / V8PrefixStreams / V8StudentBridge | 换牌及挂起选择按可选子集枚举，包含允许的空选。双席按各自真实视角维护状态，每个强制动作也送入 GRU；重采对手时使用移除私有手牌/额外区和原始私有菜单的公开流。要求有源会话时严格拒绝缺源。 | 提示子集超过 4096 明确报错；冻结策略的提示记入观测历史，不假装为已核实的最优提示答案。公开流是近似，非完整潜态历史重构。 |
| V8PairedEvaluator / V8Seeds | 使用 KernelV3 的显式非 null 空后验 `CloneDeterminized`，走职业与中立合法先验，不重洗对方真实暗袋。初筛、决赛、首分歧按域分离派生非零种子；同一对的双方共用世界、引擎种子及控制器版本。不同首步才能入围。首分歧 B 更优时构造 B 的单步图、绑定和独立零游标；平手或未决不教偏好。 | `kernel_public_clan_prior_v1` 是公开先验，不是完全条件后验。尚需核查特殊已知牌顶/牌底、生成来源及分岔后的逐事件 RNG 对齐。A/A 自控与导师筛选不能直接当强度。 |
| V8ZeroSearchStudent | 可见状态和缓存链生成候选，禁止调用未来回放；网络排序并独立选择实际动作，解释器只在引擎接受且吻合时推进，否则丢弃并重新规划。 | 双权重探针中 seat0 排名 1 次、吻合 1 次；seat1 排名 2 次、吻合 1 次、偏离 1 次。仅证明通路有实效，不代表旧权重质量。 |
| V8BlindBenchHarness / V8SampleContract | 无序构筑对采用 SHA256 高 32 位区间，子样本沿用父局，种子进入不透明父局指纹；跨局分层调度。条件练习要求多项副本与手牌上限检查、指定图、至少两步、完整且无未计划回退，限训练区。 | 条件练习仍是从己方现有实体重排的局部练习，不等同正常洗牌可达，更不能监督 selector。每个父局的原始自然世界集合仍需云端采集。 |
| schema / train_v8 / serve_v8 / losses / model | V8.1 样本拒绝后置游标、坏轨迹、未授权世界及非法下标。训练按获胜臂代表轨迹展开所有接受的计划动作；后继只有执行监督，不复制根的 Δ。训练按当前网络重算历史，线上与线下共用游标/动作编码。未测提供者不作负例；未知和全空批次不作优化器更新。 | 旧错位样本只供审计。执行监督是给定计划如何做，非每一步都有独立收益。每根只取一条代表轨迹，并非把多个世界当成独立父局。 |
| run_v8_loop | 新鲜输出目录、档案对手轮换、双席 SHA 与调用、构筑划分及有方向自然整图门禁、恢复优化器、每代源码/DLL/产物 SHA 与命令。 | 实际新样本、优化器更新及跨代闭环未在本机运行，需隔离云端验收；轮换不是专门训练的对抗性最佳响应。 |

## 3. 两种分母，不能混用

- **可学习路线**：仅在整组决赛中两臂都有完整路线证据、没有未计划回退且有实际终局时给出可比较结果；任一臂未达要求则整根不产生方向标签。Δ 为零也屏蔽策略偏好。它是严格的条件性训练诊断，不能报告为控制器胜率。首分歧独立列出。
- **控制器与真实终局**：新增 `controller_accounting.json` 和 `hidden_meta.jsonl` 的逐臂结构化收据。按尝试父局、入筛、决赛、计划世界、两边有真实终局、未决逐层给分母。所有真实终局对（包括早死、计划失败或回退）均进入描述性 controller_delta。每臂另记路径完成、分支数、提示数、边界终局成功、非计划回退和失败原因。初筛未进入决赛的根不能算决赛输赢；报告分开列。隐藏表不供神经输入。
- **棋力**：有序决赛 A/B 并非学生与基准模型的对局。只有事先封存父局、版本、构筑、先后手和等预算的独立测试，才报告胜率差与不确定性。

## 4. 可复跑的本地轻量检查

在 E:\text\reshadow 用 PowerShell 执行。以下不启动训练；旧 G1/G2 仅作为读入探针。

```powershell
$env:OMP_NUM_THREADS='1'; $env:MKL_NUM_THREADS='1'
$env:DOTNET_PROCESSOR_COUNT='2'; $env:PYTHONDONTWRITEBYTECODE='1'
dotnet build tools/decksearch/DeckSearch.csproj --no-restore -c Release -m:2 -p:BuildInParallel=false -p:IntermediateOutputPath=obj/v8-ultra/ -o E:\text\reshadow\runs\v8_ultra_contract\bin --nologo -v:q
$env:V8_PROBE_DLL='runs/v8_ultra_contract/bin/DeckSearch.dll'
dotnet $env:V8_PROBE_DLL --v8-contract-probe
$old='runs/v8_rectified_receipt/loop_2gen'
dotnet $env:V8_PROBE_DLL --v8-contract-probe --student-ckpt "$old/gen_001/v8_gen001.pt" --opponent-ckpt "$old/gen_002/v8_gen002.pt" --rule-bank "$old/gen_001/data/rule_index.json"
$light = @(
  'test_hidden_metadata_isolation_rejects_leakage',
  'test_plan_graph_4_counterexamples_and_renumbering_invariance',
  'test_invalid_or_fallback_equiv_class_never_defaults_to_index_zero',
  'test_rule_namespace_and_hash_compatibility_rejects_mismatch',
  'test_model_size_vram_budget_and_zero_search_cursor',
  'test_conditional_practice_never_updates_selector_head',
  'test_unknown_status_produces_zero_loss_and_zero_grad',
  'test_holdout_split_isolation_and_overlap_rejection'
) | ForEach-Object { "tools.reshadow_v8.tests.test_v8_suite.TestReshadowV8Suite.$_" }
python -B -X utf8 -m unittest -v $light tools.reshadow_v8.tests.test_v8_transition_contract
python -B -m tools.reshadow_v8.run_v8_loop --preflight-only --decksearch-dll $env:V8_PROBE_DLL --work-dir runs/v8_ultra_contract/preflight_only
```

- 独立编译通过，0 错误、25 个已有非 V8 警告；两个 CLI 探针退出 0，双席真实前缀长度 2/3，私有及公开流以双臂交替调用，重复结果一致，必需源缺失拒绝、强制单动作可克隆。
- 原 8 项轻回归 + 新 6 项共 14/14。新测试含真实 C# `--emit-transitions` 输出经 Python 验证及二步 Dataset 展开，错误时点/回退/错误世界拒绝，构筑对隔离，未测提供者遮罩、提示与材料编码、前缀内存回灌。完整自测及旧 3 项较重测试未运行。
- 单独用现有测试的虚构内存张量、seed 21、维度 24、3 头、状态层 1 做无优化器求导，selector、动作投影、GRU 隐状态矩阵、provider 梯度范数约 0.2420 / 0.2021 / 0.0357 / 1.0466。只证梯度通路，不当作真实优化或棋力结果。
- 预检显示 `collect=false, train=false`，源码 24 份。旧收据 manifest SHA256 仍为 5021e2d8e106aa2af0b41905d5aa140c8fd5a8d755915cb2c5e3ee1b2cb5e8b4。

## 5. 未实现、尚未验收，分别处理

**仍是工程缺口，不是仅缺训练时间**：规则适配目前为有界读写回溯，尚无完备的数值区间/共享变量约束、实体循环的通用代数解与长期反例自动修订库；条件练习还不是从自然洗牌起手逐步可回放的前缀档案。缺失后缀尚不会自动回溯至最早可改变决策并在跨代库重估。提示菜单已能交给网络，但还没有独立的多世界提示分歧收益归因；不能拿冻结控制器的选择当最佳提示监督。公开先验不是完整历史后验；还没有专门训练的反例对手、逐事件随机耦合或统一封存同前缀干预套件。当前网络使用可见绑定图排序和动作指针，尚不具备脱离现有提案库自行解码任意新图的能力。

**代码已接入、还没有实测结果**：跨终局决赛与含回退全分母账本、新样本的真实优化器更新、下一代重读新权重和自然起手无搜索迁移，均需隔离云环境独立复验。这里不能写成完整 V8 已验收。

### 隔离云端试验

1. 冻结下列源码，用新目录、单独的 V8 输出和自己的资源预算。先做一轮小预算真实采集，核对所有父局和未知原因；若缺独立验证/盲测或自然非零方向整图，保留收据、扩大独立根，不能靠挪动分割或平局伪造通过。
2. 通过后再启用 `python -m tools.reshadow_v8.run_v8_loop --work-dir <全新V8目录> --decksearch-dll <该版本DLL> --generations 2 --roots 32 --screen-w 2 --final-w 4` 做两代工程试验。该预算并非统计验收。核查 G2 确实消费 G1、新权重和优化器状态真实变化、双席调用、非空执行/选择掩码、盲测未用于拟合。对照另开目录，加 `--disable-backward-synth`，另做同一前缀库、同预算、相同后续策略的严格干预；两个独立进化的实验不能冒充同前缀。
3. 研究关卡依次是：先冻结自动发现的联合依赖再揭盲；比较同前缀可用/不可用新后续策略时的早期决策翻转；陌生自然起手、跨对手、换先后手的零搜索迁移。机会形成率、同窗口兑现率、分段致胜与未决范围分列。三项都不能由这次非终局测试替代。

## 6. 本次可核对指纹

最终隔离 DLL SHA256：`1d3bbbc7b10e5e0dcfe283bed90f28f93cceb0147988ba5564e50e51160eb2e0`。下面为 V8 源文件 SHA256（含未修改的编译器与旧测试，便于对照；并非 git commit）。

```text
0a1bd23b1e6f65fbeb445371327420dddf67c32eebf86163d58fde8ddd984b7f  V8BlindBenchHarness.cs
10467beda3cdf99fce82c616973061198116f4d03440222e7ea6121e65f5fac3  V8Cli.cs
322050c87a1b9763a525a3d4e8064d94f55a704b86fcc94160cf2abab56f1b17  V8ConstraintSolver.cs
9987686a8277e571ad952628979e723dd2b90bb22c074450f92fa420ccb0e815  V8ContractProbe.cs
033a888e2f3d9f968db0735f10ed6a4be5d63a096e88a2c3a5b8a51639995dc1  V8PairedEvaluator.cs
46217aa4414c145429493dfc523071cb51af1e681baacbc28d69facc735ab88a  V8PlanExecutor.cs
c07e611d151f34feed6fcad95dda44761b8753732fa179fb8beb9e3021759060  V8PolicyGraph.cs
ea79acd93af63a797b0bb8dc2c6cd039bda6401e931b5a4fd4c89a330e60f023  V8PrefixStreams.cs
a7d2c37040c21a87ac0129a857b034b8fcee42e9a8d5e6393e2e8053f6bdd36c  V8PromptMenu.cs
5d082ce8192d6f8612b0c9612f6c8919b683f3ba9dcd8618f011fe928dd97721  V8RouteSynthesis.cs
6b95fe487f6046e5ac4f698acf591eac4b8c647ea91421ba847d870322870bf4  V8RuleCompiler.cs
0a62ab5a01c6c1f7e110503f3d60454a33cae8cee0b055ccbca58325a69d0134  V8SampleContract.cs
f4c1ff041947b1bd9696faa0e23183fd41b2120ab402e0364a9dc5dbb8f1d2ec  V8Seeds.cs
c0389be80968ad9168346a214a99027b0179c9fc472b86dac0398fb62fdc9a34  V8StudentBridge.cs
63867f3c1ef69f5df69ba066b61f0b03bdba239090dea4929ed7603daa551ca6  V8ZeroSearchStudent.cs
18ba791b7c96dea06797aedba3bcbd21bf81ddb6d874ecd88ca49fec4daa4bf4  __init__.py
5dd7d3098eff2fe5d657494e448d85f9bd17be8f48669f188fc77b8480b6f14d  losses.py
ae852b681a20265657d55eac9a814e0812e56ccb46435940341a89bdd740ff84  model.py
fadd265f9cbb54dcbe300aaefd11372cd699d9ad551277616a2556f12827d85f  run_v8_loop.py
a7b3a5b53f4a9998bfffbe9f08d68a499ab87252a6a795c6c4d607db1b513c32  schema.py
83911c1c057de3cd3f655a95713f4c90ff202a01e3214ac4fbc966194a4787da  serve_v8.py
4799b6225889a386f7fa96f3bca955f97a9b7264e12ecd6b0a4200da276bfc32  train_v8.py
c21932d3f6a84ff77973c9559e85949d8f4c4e0e2043a5352b2ad82dfcc1fbab  test_v8_suite.py
654cc80c3341d62856acc14553bd78c2a54992a4480fce1d55abc30e37a2077f  test_v8_transition_contract.py
```
