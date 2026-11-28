# 217 · Reshadow-Omega 研究协议实施与复验

2026-11-28。本文记录 216 号方案的实现入口、目前取得的本机证据和正式实验仍缺的数据。游戏规则和卡牌数据由原有 KernelV3 提供。候选权重与评估结果按次落盘，旧版报告继续作为历史基线。

## 公平赛程与信息边界

一次对局区块有四局。A、B 保持实体座位和牌表绑定，挑战者与参照驾驶员交换牌表，两个组合各执先、执后一次。记录含区块编号、种子、牌表键、职业、四个原始赛果、运行时间和无效局。任一局无效时该区块不进入胜率统计，报告同时保留请求分母及标记为无效的原始结果。

教师现在默认从仅依公开信息的先验采样。原来的真实暗牌多重集合模式保留为实验对照。公开先验预算不足时，使用按公开候选补采的定义。未公开的额外区域和手牌也包含在采样边界内。隐含区域的现有先验仍是近似，应把隐藏信息合同测试扩充到每类涉及特殊隐藏区域和响应的机制。

```powershell
dotnet run --project game/tools/decksearch -c Release -- --omega-contract-test
dotnet run --project game/tools/decksearch -c Release -- --omega-baseline all 32 0 12 20261128
dotnet run --project game/tools/decksearch -c Release -- --omega-baseline search8 1 13 1 20261128
```

第二条生成独立目录 `game/.omega-work/baseline-…`，其中的清单保存模型、执行程序集、AST、牌表和赛程指纹。第三条单独复验区块 13。保留同一权重、程序和卡池时，可以对照其四个原始赛果。可单独选测 `legacy-mirror`、`policy-vs-legacy`、`search8`、`search16`、`lethal-only`、`search16-lethal`、`fair-teacher`、`privileged-teacher`、`search8-public-prior`、`search8-fixed-continuation`。教师两项中挑战者为教师。最后两项的对手为同权重标准八次搜索。

历史的 ID 剥离检验在新报告中仍作为表征诊断。主训练的战力门禁对区间不足采用单独状态，区分失败和精度不足。权重始终先落为候选，默认模型通过独立指针选取。使用 `--omega-promote <candidate.json> <transfer-report.json>` 时，程序校验候选指纹、不同的参考权重、面板 B、教师双阈值和十二题战术门禁。正式盲测面板由评估者保管。

## 训练、反事实与诊断

```powershell
$env:OMEGA_WORKERS = '12'
$env:OMEGA_TRAIN_SEED = '20261128'
$env:OMEGA_SEMANTICS = 'ordered'
$env:OMEGA_CF_GAMES = '160'
dotnet run --project game/tools/decksearch -c Release -- --train-omega
```

BC、DAgger、联赛和测试产物进入 `game/.omega-work/train-…`。一次训练保存候选、报告、轨迹摘要、卡池和牌表。增量精调可用 `--refine-v6 <既有训练目录>`。现行课程可用 `OMEGA_STAGE4_GAMES`、`OMEGA_DAGGER_GAMES`、`OMEGA_STAGE5_GENS`、`OMEGA_STAGE5_GAMES`、`OMEGA_DRILLS`、`OMEGA_EPOCHS` 和 `OMEGA_EVAL_BLOCKS` 缩小流程试运行。设置 `OMEGA_ANCHOR_KL=0` 即可做锚点消融。策略锚点属于实际实现的蒸馏损失，其收益由同样本的对照实验度量。

`OMEGA_EXCLUSION_PLAN` 指向预注册 JSON，字段为 `cardIds` 和 `coreCombinations`，分别接收卡号数组和卡号数组的数组。训练牌表及联赛变异都遵守这份组合约束。随机生成、发现与演练中的曝光另由轨迹统计审查。

`OTRAJ002` 为每局保存显式 ID 和步数。学习器按每个数据源稳定散列排序后整局划分验证，拒绝截断、同源重复 ID、旧无帧格式和没有验证数据的训练。逐步记录教师、纠偏、演练、策略先验、搜索、采样斩杀等标签来源。Counterfactual 数据独立存放，使用同一公开根、同一决定化，克隆后分别执行两个合法动作。两支均能完成结算才收录。监督目标为双方生命变化、己方 PP 变化和场面数量差变化。它只训练动作条件辅助头。含挂起选择和跨回合的长期反事实仍属于未覆盖领域。

消融时可用同一份轨迹直接调用 `tools/reshadow_omega/train_omega.py`，分别选 `--semantics legacy|ordered`，再将 `--counterfactual-weight` 取 `0` 或 `0.30`，后者通过 `--counterfactual-file` 引用同一个采样文件。还可以选择 `id` 或 `text` 作为卡向量的 ID 与规则文本对照。四者均保留其余局面和战术特征。新语义通道保留规则序列的缩进、字段、数值、分支、操作时序和引用，无原卡表层名字或主卡 ID。它采用有序词元编码，仍存在哈希碰撞和语义等价规范化问题。RNET 推理使用导出的卡向量，保持旧权重兼容。

信念报告同时输出全池均匀、职业条件均匀、训练频率三套口径，以及逐手牌槽 NLL、Brier 分数和训练轨迹记录到的卡牌曝光。记录到的曝光可证明污染发生，缺少记录的卡需要进一步审计生成路径和训练池。

## 泛化与构筑

```powershell
dotnet run --project game/tools/decksearch -c Release -- --omega-transfer <面板.json> <候选.rnet> <冻结参照.rnet>
```

面板字段为 `kind`、`seed`、`blocksPerDeck`、`workers`、`trainingRoster`、`decks`、`opponents`。每个牌表条目包含 `family` 与符合游戏存档格式的 `deck`。可从训练目录的 `rosters.json` 读取已知卡范围。C 面板传 `unseenCardIds` 和包含 `recordedExposureCardIds` 的 `exposureManifests`。D 面板传 `heldOutCoreCombinations`。B、D 运行时拒绝与训练牌表张数重合 ≥85% 的近亲，训练中出现完整留出组合也会被拒绝。

两位驾驶员分别用同一测试牌组对同一个冻结对手各打先后手，报告每个家族的差值区间、近亲距离、实际用局和排名。排名含 Kendall τ-b、前三名单重叠和第二位驾驶员下选择首名的得分损失。判据为差值下界高于 −3 个百分点，家族间以 Bonferroni 控制区间覆盖。该报告能比较所给面板和参照。家族样本设计、跨多个训练种子的推断及真实隐藏测试包仍需独立预注册。

常规构筑配置新增 `constructionMethod`，支持 `random`、`single-swap`、`map-elites`、`surrogate` 四条路径，共用牌表约束和真实对局筛选。比较方法时应固定相同初始种群、搜索驾驶员、对手面板和请求预算，再看实测对局数。缓存复用和候选去重可能造成各方法消耗的实际局数不同，报告中的局数需要进入比较。用 `--omega-transfer` 对决赛牌表和外部候选做第二驾驶员复核。

```powershell
dotnet run --project game/tools/decksearch -c Release -- --omega-population <RNET> 3 2 8 20261128 2 25
```

个人实验中，25 人配置有 18 人能跨职业、七职各一位固定职业爱好者。100 人配置为 72 人和七职各四位。所有人共享冻结驾驶员，每人只有自己的牌表候选、随机流和赛果。每轮先锁定牌组再随机配对，赛后同步更新。另以同一初始七职业牌表估计静态收益矩阵，重采样每格的先后手对子得到静态份额经验区间。此模式用来比较反馈动态与矩阵求解，矩阵覆盖范围由报告中的候选牌表决定。

## 性能复验

`--omega-baseline` 报告墙钟、累计 CPU 时间、进程分配量、有效局/秒、逐阶段分位延迟、合法候选裁剪、SIMD 推理、CUDA 请求和实送批大小。主训练另输出 `timing.json`。累计样本中的嵌套计时可能重合。

默认后端是 SIMD。使用以下设置测相同权重、区块和线程数，并以报告里的实际后端和批分布核查是否成功走 GPU。

```powershell
$env:OMEGA_BASELINE_BACKEND = 'cuda'
$env:OMEGA_CUDA_AGGREGATE = '1'
$env:OMEGA_CUDA_MAX_BATCH = '32'
$env:OMEGA_CUDA_WAIT_US = '250'
dotnet run --project game/tools/decksearch -c Release -- --omega-baseline policy-vs-legacy 32 0 12 20261128
```

取 `OMEGA_CUDA_AGGREGATE=0` 测原有混合路径，取 `OMEGA_BASELINE_BACKEND=simd` 测 SIMD。不同 Python/CUDA 版本的数值差异也应记入结果。汇总有效局/小时、决策 p95 和同算力实际胜率后再选择后端。

## 本机验证与结论边界

- 冻结 v211 权重跑了前八项基线中的每项 8 个区块，共 256 局，零无效。旧贪心自对战为 50%，裸网对旧贪心为 68.75%，N=16 对同权重裸网为 65.63%。这是测量链路和候选方向的数据。
- 25 人生态执行了两次，每次三轮，共 72 场个体赛，另有 84 场静态矩阵赛。转移面板的两组小样本返回「精度不足」。
- 100 人配置验证了一轮，包含 72 位自适应者、七职各四位爱好者和 50 场个体赛。四种构筑筛选均已在单职业小面板运行。三个无代理方法各 650 场，代理方法 CPU 复验 624 场，全部零无效对子。代理没有足够的独立留出牌表用于相关性判断。不同真实局数下不判优劣。
- 已在 RTX 4060 打通 BC、DAgger、单代自对弈和权重导出。该试验的战术题为 11/12。旧权重的 P01 失败在改动前已复现，战力门禁与轨迹录制器功能断言现分别评估。
- 两种语义编码与反事实开关的四组合均跑通。采集 496 条公共状态转移，464 条用于训练，32 条用于验证。这个小样本验证了训练路径。ID 与文本对照也运行成功，检查点重新导出的 RNET 与训练导出逐字节一致。
- 另一轮使用反事实损失的小课程从采样一直跑到候选清单，战术结果 9/12。教师赛程只有一个区块，报告为精度不足。功能、自检和 Stage 3 后端测试通过，PyTorch 与 SIMD 的最大误差低于 0.0001。RTX 4060 微基准约 7,040 局面/秒，额外卡包有 370 张卡的适配自检通过。
- CUDA 两 worker 测了同样的 8 局，结果与 SIMD 均为 87.5%。一次 CUDA 总墙钟 5.6 秒、SIMD 1.7 秒，CUDA 的 248 批中 243 批仅一条。这是包括进程冷启动在内的小样本结果，仅代表本机该并发和预算。

正式发布还需要独立 B/C/D 面板、家族级盲测、多个训练种子的相同预算实验、L4 服务器计时，以及经多个驾驶员复核的生态决赛。动态全合法动作解码、可解子博弈上的搜索后悔值、等价 AST 的归一化、文本模型的外部复现、跨代异步 Actor/Learner 属于剩余研发。现有实现允许直接启动小范围研究，并将缺乏统计精度的结果保留为待判定。
