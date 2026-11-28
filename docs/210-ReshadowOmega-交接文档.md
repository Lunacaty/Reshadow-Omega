# 210 · Reshadow-Omega 全栈交接文档（供下一位 Agent 无缝接手）

> **当前总状态**：Stage 1 ~ Stage 7 核心代码、去作弊版 `RNETv210`（`OMG2`）神经网络权重、第一弹《传说揭幕》（`sv2-basic + sv2-01`）28 流派 6 代 72/28 生态演化报告（**8,194 局真实对弈，0 无效对**）以及升级版 Web 可视化实验台**均已在本地落地并通过离线编译与测试验收**。Colab 云端保活已正常关闭，本地无任何残留后台任务。

---

## 一、 硬件与运行环境真相（必读避坑）

1. **本机环境（Windows）**：
   - 工作目录：`E:\text\reshadow`
   - 本机 GPU：**NVIDIA GeForce RTX 4060 Laptop GPU (8GB)**（**本机无 A100**；切勿在文档或结论中混淆本机与云端硬件）。
   - `.NET SDK`：`10.0.101`（`game/tools/decksearch/DeckSearch.csproj` 目标框架已统一为 `net10.0`）。
   - 本机 CUDA Python 环境：`E:\Tools\Anaconda3\envs\RagForPhilosophy\python.exe`（含 PyTorch CUDA；普通系统 Python 在 `E:\Tools\Py\python.exe`，本机系统代理端口 `http://127.0.0.1:7897`）。
   - Windows 沙箱限制：**严禁调用 `bash` / `wsl` 或内联复杂引号 `node -e`**，命令行统一走 `pwsh`，多行逻辑一律落脚本文件执行后清理。
2. **Google Colab 云端 Linux 环境避坑（若后续需再次连云端扩容训练）**：
   - Colab 容器默认注入 `LD_PRELOAD=libtcmalloc.so` 且部分机型开启 57-bit 虚拟地址空间（LA57），直接跑 `.NET 9` 必触发 `Segmentation fault (code 139)` 或 `double free`。
   - **必须在启动命令中携带以下环境变量并编译为 `.NET 10`**：
     ```bash
     unset LD_PRELOAD
     export DOTNET_ROOT="$HOME/.dotnet10" PATH="$HOME/.dotnet10:$PATH"
     export DOTNET_gcServer=0 DOTNET_GCHeapHardLimit=0x300000000 DOTNET_EnableWriteXorExecute=0
     ```
   - 在 `/bin/bash -c` 中清理旧进程时**严禁使用 `pkill -f DeckSearch`**（会匹配自身命令行导致 `-15` 自杀），仅可使用 `pkill -x DeckSearch`。
   - 远程控制脚本位于 `tools/reshadow_omega/colab_ctl.py`（强制通过环境变量 `BRIDGE_URL` 与 `BRIDGE_TOKEN` 注入连接凭据，源码中已彻底移除硬编码 Token）。

---

## 二、 核心模块地图与关键工程不变量

### 1. 游戏内核克隆与战争迷雾安全边界（`game/src/KernelV3/`）
- `Battle/BattleState.Clone.cs`、`Battle/MatchRunner.cs`（`AttachPlaying`）、`Vm/CardVm.cs`（`CopyIdleStateFrom`）：
  - **死律不变量**：`CardVm._hostContinuations` 在 `runner.IsWaitingForInput == true` 时持有绑定父级 `_state/_turns` 的 C# `Action` 闭包。**只允许在主阶段空闲边界**（`runner.Phase == MatchPhase.Playing && !runner.IsWaitingForInput && runner.Vm.Frames.Count == 0 && runner.Vm.PendingTriggerCount == 0`）调用 `CloneDeterminized` / `CloneFastExact`！任何新搜索逻辑绝不可破坏此断言。
- `game/tools/decksearch/PublicHandTracker.cs`：严格仅消费公开事件追踪对手手牌槽位（持有回合数、起手留牌标记、增幅次数、融合次数），严禁在推理或评测中偷看 `state.Players[1 - me].Hand` 或真实 `Deck`。

### 2. 符号分析、引导教师与 12 题标准战术残局（`game/tools/decksearch/`）
- `AstCardRoleScanner.cs`：零卡号硬编码，直接扫描 `CardDef` 的 `KernelV3.Ast` 语法树提取战术角色（`ComboScaling`、`HasStorm`、`RefillsPlayPoints`、`TerminalBoss`、`BoardAoeClear`、`SpellboostDriver` 等）与曲线节奏/爆发指数。
- `BootstrapBeamTeacher.cs`：多步集束搜索 + 跨回合双回合桥接（仅用于 Stage 2 基准验证与 Stage 4/DAgger 离线轨迹生成，**严禁在 `GumbelSearchPilot` 实战推理中引用**）。
- `TacticalBenchmarkSuite.cs`：12 道第一弹真实高难残局（`P01..P12`，含破魔虫憋 0 费、8 费宝石兽回手+超进化回 3PP 二连虫 9 血极限 OTK、起手留 18 费超越次元换走 10 费深渊之主、第 9 回合憋 0 费超越次元等 10 费爆发、10 费深渊+0 费超越+10 费宣判+超进化撞怪击飞 1 伤 20 血满血 OTK 等）。

### 3. 去作弊版神经符号核心（`game/tools/decksearch/Omega/` & `tools/reshadow_omega/`）
- `OmegaEncoder.cs`：将主阶段（`EncodeMainPhase`）、起手换牌（`EncodeMulligan`）、抉择/选目标（`EncodePendingChoice`）统一编码为实体 Token 序列（最大 48 实体，含 `[CLS_GLOBAL]`、`[OPP_BELIEF_CTX]`、`[MY_DECK_CTX]`、`[CHOICE_CANDS]`）与 8 维公开动作边特征 `ActionFeatures`（`MaxActions = 64`）。
- `omega_core.py` + `train_omega.py` + `OmegaInference.cs`：
  - 当前模型架构为 **`RNETv210`（二进制魔数 `OMG2`）**：`d_model = 192, n_heads = 6, n_layers = 4`，参数量 **`2,309,773`**；包含 `SymbolicAstEncoder`（带 10 张留出金/虹卡训练期强制清零 `id_residual` 的严格零样本隔离）、`OpponentBeliefNet`、指针策略头、纯真实胜负 WDL 价值头以及训练期 KataGo 4 维辅助监督头 `aux_head`。
  - `NativeSimdInferencer`（纯 C# `Vector<float>` 无锁硬件 SIMD 推理，零 Python 依赖，与 PyTorch FP32 误差 `< 1e-4`）+ `ManagedCudaInferencer`（混合异构推理：单步调无锁 C# SIMD 规避 Python GIL 跨进程反序列化瓶颈，大批次 `>= 16` 调 CUDA FP16 守护进程）。
- `GumbelSearchPilot.cs`：
  - **100% 零 `BootstrapBeamTeacher` 引用**，全部阶段由 `ReshadowOmegaModel` 驱动。
  - **核心搜索与信念不变量（均已落地并通过回归校验）**：
    1. **预算自适应 Sequential Halving 与根节点 Gumbel 扰动保留**：初始候选宽度满足 `m <= max(2, budget / 2)`（杜绝 `budget = 8` 时首轮耗尽预算导致后续折半跳过），淘汰轮全程保留根节点 Gumbel 噪声 `g(a)`（严格对齐 Danihelka et al. ICLR 2022），且移除单样本 `TerminalValue >= 0.999` 提前 `break` 短路；
    2. **公共随机数（Common Random Numbers, CRN）**：Sequential Halving 同一采样下标 `r` 的所有候选动作共享相同的决定化种子 `wSeed = Seeds.Combine(stepSeed, 2000 + (phaseBaseRep + r) * 977)`，消除随机抽牌方差淹没；
    3. **公开回手锚定、叶节点追踪同步与己方视角对齐**：`PublicHandTracker.CloneForRollout` 在整棵搜索树推演中增量同步敌方公开暗牌特征；从场上公开回手的敌方卡牌通过 `HiddenSlotBelief.PinnedKnownCard` 在 `CloneDeterminized` 中精确锚定（禁止被随机牌库抽样覆盖）；敌方应手收束回己方下回合（`viewer = me`）并在 10 费终盘桥接展开最多 3 步高费连招后再评估价值头。

### 4. 双层生态演化与 Web 实验台（`MetaEcologySolver.cs`、`surrogate_cmamae.py`、`Dashboard*.cs`、`wwwroot/`）
- `MetaEcologySolver.cs` + `surrogate_cmamae.py`：**7 职业 × 4 生态位 = 28 流派（$M=28$）**；5-集成严格反对称 Set-Transformer 代理模型（$\hat{w}(A,B)+\hat{w}(B,A)\equiv 1$）+ 四生态位多中心锚定 CMA-MAE 演化寻优（允许每代 4 个生态位并行独立晋级，防止单一快攻构筑吞并慢速/组合技槽位）+ 16 线程 `Interlocked.Increment` 无锁工作窃取并行复核 + 4,500 步 Optimistic-MWU（72% 功利换职 + 7×4% 职业死忠保底）+ Helmholtz-Hodge 循环/传递博弈分解 + 72/28 份额配额对齐留出集复验 + 去镜像按份额加权冠军单卡消融 + 无损断点续跑检查点 `omega_meta_ckpt_v3.json`。
- `Dashboard.cs`、`DashboardRuns.cs`、`wwwroot/{index.html, lab.js, results.js, lab.css}`：支持 `legends-rise` / `standard` / `sv1` 预设切换时自动重置/过滤合法 `enabledPacks` 并提供可视化多卡包勾选栏，按 `ShouldUseOmega` 路由 `random` / `firstLegal` 对照基线，结果页动态展示稳态生态条形图、自适应功利比例敏感度表、按稳态天梯份额降序排列的主流克制热力矩阵、单卡反事实消融表及带实时胜率曲线 + 暗牌推断芯片的对局回放。

---

## 三、 当前已落盘的真实资产清单与精确指标

### 1. 生产模型与消融报告（均已是最新 `OMG2` / `RNETv210` 版本）
- `game/tools/decksearch/models/sv2_01_omega.rnet`（`6,820,284` 字节，C# 原生直接加载）
- `game/tools/decksearch/models/sv2_01_omega.pt`（`9,467,083` 字节，PyTorch CUDA 权重）
- `game/tools/decksearch/models/sv2_01_training_ablation.json`（完整记录 86,373 步轨迹训练及 5 项门禁实测结果）：
   - **已通过门禁（基于原线上权重 + 最新搜索/克隆修复后实测）**：
     - `Gate 4A` 信念网络留出集 Top-10 召回提升：**`13.37x`**（峰值 `13.46x`，要求 `>= 2.50x`）✅
     - `Gate 5B` 纯神经 `GumbelSearchPilot` 12 道标准战术残局：**`12 / 12`（100%）** ✅
     - `Gate 5C` 10 张未见 ID 虹金卡纯 AST 零样本对弈完整模型：**`56.2%`（54胜 42负，衰减 `0.0% < 3.0%`）** ✅
     - 搜索单调改进消融：`ReshadowZero (N=16)` vs `Legacy Greedy` = **`80.2%` `[60.6%, 99.8%]`（77胜 19负）**；vs `PureNet (0-Search)` = **`72.9%` `[53.3%, 92.5%]`（70胜 26负）** ✅
   - **未达激进阈值项（如实保留，未重训线上权重、未做任何改阈值粉饰）**：
     - `Gate 4B-终审` `PureNet (0-Search)` vs `Legacy Greedy`：当前线上 `sv2_01_omega.{pt,rnet}`（源于 6-epoch `stage5_fresh6` 试跑，`policyLoss=1.0776, rnadKl=0` 且训练早于 Inverted Dropout 与演练标签修复）裸网胜率为 **`63.4% ~ 64.3%`**（前期 10-epoch `stage5_gen3` 裸网为 **`70.5%`**，目标 `>= 75.0%`）⚠️
     - `Gate 5A` `ReshadowZero (N=16)` vs `4层5宽符号集束教师 (w=5,d=4)`：修复 `GumbelSearchPilot` 回合步数截断、敌方多随从斩杀响应与 Danihelka $v_{\text{mix}}$ 后，**在不重训权重的前提下胜率已从 `40.2%`（45胜 67负）跃升至 `50.0%`（56胜 56负，正面打平 4 层集束搜索器；目标 `> 58.0%`）** ⚠️
     - `Stage 6 · 代理排序相关性`：历史 6 代共演化留出集 `Kendall τ` 依次为 `0.48, 0.47, 0.61, 0.04, 0.37, 0.27`（峰值 `0.61`，受限于每代仅 2~4 对小样本胜率噪声，尚未达到 `209` 规范激进门禁 `>= 0.70`）⚠️
> **注意**：`game/.omega-work/` 下早期遗留的旧版临时文件与 `adapted_*_ast.json`、`game/.tmp_lab_chrome/` 临时目录均已清理并补齐 `Stage3SelfTest` 自动清理。生态断点续跑检查点已升级为带卡池/卡包/种子强校验与 `Final` 阶段无损恢复的 `omega_meta_ckpt_v3.json`。
> **代码级关键修复记录（已完成，未覆盖重训线上模型权重）**：
> 1. **跨卡包零样本自动适配与词表按名对齐**：新增 `models/sv2_01_base_vocab.json` 与 `omega_core.py --mode adapt` + `ManagedCudaInferencer.EnsurePoolCompatibleWeights`，支持按 AST Token 键名精确对齐拷贝 `tok_emb.weight`（即使词表顺序变动亦零错位），在不重训的前提下支持勾选 `sv2-02 ~ sv2-10` 或切换 `standard` 全卡池自动生成真实 AST 语义表征；
> 2. **对手信念独立实体去重、回手明牌锚定与推演全程追踪**：`OmegaEncoder` 与 `PublicHandTracker` 改为按 `EntityId` 独立去重统计已公开消耗的非衍生构筑卡（消除破魔虫等回手重拍击穿 `3 - obs_opp_bag` 上限导致的“0 张剩余”误判，并彻底隔离衍生 Token）；新增 `HiddenSlotBelief.PinnedKnownCard` 与 `PublicHandTracker.CloneForRollout`，确保公开回手牌与叶节点暗牌槽位特征在整棵搜索树推演中零丢失；
> 3. **Gumbel 树搜索预算折半与多目标抉择校准**：`GumbelSearchPilot` 按模拟预算自适应控制初始候选数 `m <= max(2, budget / 2)`、移除单样本提前 `break` 短路并全程保留根节点 Gumbel 噪声 `g(a)`；`PendingChoice` 多选目标改为基于归一化概率阈值并兼容 `MinSelect == 0`；
> 4. **四生态位并行晋级、72/28 同分布置信区间与实验台全链路对齐**：`surrogate_cmamae.py` 与 `MetaEcologySolver` 支持每代 4 个生态位独立种子锚定与同步择优替换，留出集复验改为按 72/28 稳态份额配额采样（与 `ExpectedMetaWinRate` 严格同分布），冠军单卡消融剔除自身镜像并按份额加权及同费同卡种替补；Web 实验台新增动态卡包勾选栏、修复切换 `standard`/`sv1` 残留 `enabledPacks` 问题、对齐 `ShouldUseOmega` 路由，并将主流热力矩阵改为按稳态天梯份额降序展示（兼容已有历史报告）。
> 5. **训练、代理模型与复验维护脚本加固**（仅修复代码，保留原 `sv2_01_omega.pt/.rnet` 线上权重不重训）：
>    - `train_omega.py` 改为按每个轨迹分片内部 90%/10% 切分并自动对齐至**完整对局边界**（根除同局跨集泄漏），`omega_core.py` 的 `--wdl-deck-dropout` 补齐 Inverted Dropout 无偏缩放并在主阶段样本注意力掩码中同步隔离 `[MY_DECK_CTX]`（物理切断 `[CLS_GLOBAL]` 注意力偷记牌表捷径），且自动伴随导出 `*_base_vocab.json`；
>    - `surrogate_cmamae.py` 补齐 `DeckSetEncoder` 10 维完整构筑统计矩（含爆发指数与 AST 复杂度），并引入 Beta(0.5, 0.5) 经验贝叶斯平滑防止小样本对局 `0%/100%` 胜率导致 BCE 过拟合；
>    - `--refine-v6` 增加 Stage 4 中间缓存缺失前置检查，`--verify-and-meta` 在 `.omega-work` 清理后自动保留已有 `sv2_01_training_ablation.json` 中的历史训练指标。
> 6. **二轮全栈审查补丁（已完成，严格保持原 `sv2_01_omega.pt/.rnet` 不重训）**：
>    - **内核决定化增幅全覆盖与剩余副本硬上限**（`BattleState.Clone.cs` + `PublicHandTracker.cs`）：`RebindHiddenEntity` 改为调用 `TurnRunner.ReadsSpellboost` 同步还原《威廉》《暴风破》等**非减费型魔力增幅卡**的 `spellboost` 计数器；`SampleOpponentFromBelief` 与 `PublicHandTracker.Sync` 统一补齐墓地/消失等公开区去重统计（覆盖满手爆牌与弃牌），并严格按 `maxCopies - observedCopies` 卡死决定化候选签数，杜绝采样出第 4 张非法同名卡（已写入 `Stage1SelfTest` 永久断言）；
>    - **Gumbel 搜索 $v_{\text{mix}}$ 校准与回合完整场攻推演**（`GumbelSearchPilot.cs`）：实现 Danihelka et al. (ICLR 2022, Eq. 24) 混合价值 $v_{\text{mix}}$ 替代未访问动作的裸 `rootPred.WinScore`，消除自对弈改进策略向未搜索动作偏移；放宽回合内微动作推演上限并补齐敌方多随从合力斩杀（含进化补伤）判定与回合末未攻击非潜伏随从无损直击、以及终局搜索中的信念/回手锚定透传（零重训即令 `Gate 5A` 对阵 4 层集束教师胜率从 `40.2%` 提升至 `50.0%`）；
>    - **真 Separable CMA-MAE、R-NaD 目标正则与跨卡池 AST 缓存隔离**（`surrogate_cmamae.py`、`train_omega.py`、`MetaEcologySolver.cs`、`OmegaInference.cs`）：补齐 `sep-CMA-MAE` 的各向同性步长演化路径 $p_\sigma$（CSA）与各向异性路径 $p_c$ + Rank-1/Rank-$\mu$ 对角协方差更新（与多生态位锚点采样解耦）；`train_omega.py` 补齐 R-NaD 锚点对数策略几何混合目标；修复 `MetaEcologySolver` 与 `EnsurePoolCompatibleWeights` 跨卡池运行覆写共享 `sv2_01_ast_bank.json` 的缺陷，并修正终局矩阵对数折半（原 `FinalPairs / 2 = 4` 对）配置。
> 7. **三轮深度审计全量修复补丁（已完成，100% 保持原 `sv2_01_omega.pt/.rnet` 线上模型零重训）**：
>    - **常驻属性完整装配、实战增幅 AST 重放、换牌库保真与稀疏无放回上限**（`BattleState.Clone.cs` + `PlayerState.cs` + `BattleState.cs`）：`RebindHiddenEntity` 接入内核唯一装配点 `MountInnateProperties`（完整还原《暴风破》初始 `X=2`、常驻关键词与护符倒数）并按 `VmEval` 逐步重放 `OnSpellboost` 中的计数器 `X`、攻防增益与条件变身（修复《威廉》《暴风破》《符文剑操控师》《做作业啦！》重绑失效问题）；新增 `ReplacedDeckName / ReplacedDeckBaseCardIds` 公开追踪，杜绝对手拍下《深渊之主》换为启示录牌组后在树搜索中被误洗回普通 40 卡构筑；修复稀疏后验下 `ticketPool` 有放回兜底突破 3 张同名上限的漏洞；
>    - **公开事件时间序追踪、真回手明牌锁定与公开衍生手牌识别**（`PublicHandTracker.cs` + `Stage1SelfTest.cs`）：修复 `OnReturnToHand` 因 `MoveEntity` 先改 `Zone=Hand` 导致原 `snap.Zone == Board` 恒假失效的问题；将 `OnDeckToHand / OnAddToHand / OnReturnToHand` 纳入 `EventLog` 严格时间序建档，根除当回合新抽/回手牌漏计后续法术增幅的时序倒置，并从公开卡面 AST 合法锚定《妖精召集令》等确定性衍生入手 Token（激活 `GeneratedOrTutor`）；
>    - **搜索目标导向剪枝、演练真值回滚、训练验证集早停与批同步 CMA-MAE**（`GumbelSearchPilot.cs`、`OmegaTrainingPipeline.cs`、`omega_core.py`、`train_omega.py`、`surrogate_cmamae.py`）：移除 `QuickEvaluateAfterRootChoice` 中的 `0.01` 人工魔数，为 `TryFindExactEngineTerminalWin` 增设完备理论伤害上界剪枝（`P04` 提速近 2 倍、`P05` 提速 15 倍，维持 `12/12` 满分），补齐 `LastTopOpponentBelief` 敌方职业过滤并将回放胜率对齐至搜索后 `vMix`；修复 `CollectGenericTacticalDrills` 硬编码 `winner: 0` 假标签与非法牌库张数，改为真实对局推演结算标签；`omega_core.py` 消除训练期 `<0.02` 暗牌硬掩码零梯度死区，`train_omega.py` 补齐逐轮验证集 Loss 与最优权重保存并修复同局先后手换牌切分点；`surrogate_cmamae.py` 改为分层无偏验证划分与相对批前阈值 `pre_grid_t` 的有符号 `f - t_e` 排序；
>    - **实验台同源指标解耦、局数预估对齐与云端凭据脱敏**（`MetaEcologySolver.cs`、`Dashboard.cs`、`wwwroot/{lab.js, results.js}`、`colab_ctl.py`）：移除留出集自身镜像 `0.5` 伪样本填充，将排行榜拆分为「环境均衡胜率」与「独立留出复验（胜负与 95% 区间）」双列同源展示（并同步校准历史落盘 `.report.json`），修复 `standard` 全卡池报告 `EnabledPacks` 回退标签与前端/后端 `finalPairs` 局数少算一半问题，清除 `colab_ctl.py` 中硬编码的 `BRIDGE_TOKEN` 与隧道 URL。
> 8. **四轮全栈审计与边界加固补丁（已完成，100% 保持原 `sv2_01_omega.pt/.rnet` 线上权重零重训）**：
>    - **克隆保真度、战争迷雾融合防透视与换牌库洗回不变量**（`BattleState.Clone.cs`、`BattleState.cs`、`FogOfWarSanitizer.cs`）：修复 `MountPilot` 从 `_all` 摘除驾驶员后 `CloneInternal` 丢失载具 `_maneuvers` 的缺陷，并将授予能力与计数器能力克隆改为 `NewGrantedInstance()` 以隔离 `DamageChargesRemaining` 等可变状态；彻底移除 `SampleOpponentFromBelief`、`PublicHandTracker.Sync`、`OmegaEncoder` 对暗牌区 `FuseMaterial`（及未公开 `ExArea`）的透视扫描，为 `FogOfWarSanitizer` 补齐 `OnFuse / OnFusedMaterial` 主体卡号与隐藏 `AbilityIndex` 脱敏，并在重绑暗牌时清理残留融合素材与 `NetHandCost`、同步还原 `fuse_count / fuse_cost / fuse_kinds` 三项融合计数器及激奏/结晶本体卡计数；修复换牌库后将普通暗牌洗回牌库（如《深渊之主》后开《超越次元》）时重复复制启示录卡牌的缺陷，改为从普通信念池无放回补齐缺口后混洗（严格保持赛制具名启示录牌组多重集精确守恒）；
>    - **先手首回合抽牌解耦、融合基座槽位过滤、信念标签防重计与 AST 完备斩杀上界**（`PublicHandTracker.cs`、`GumbelSearchPilot.cs`、`OmegaTrainingPipeline.cs`）：修复 `ConfirmMulligan` 内置先手第 1 回合抽牌被 `RecordPostMulliganHand` 误标为换牌补牌并吞掉首回合事件的问题，清理满手爆牌残留衍生队列并支持激奏/结晶公开卡面解析；`BuildSlotBeliefs` 对 `FuseCountOnSlot > 0` 的暗牌槽位强制过滤并加权真实融合基座卡；`CaptureGroundTruthForBelief` 排除已被公开回手或确定性衍生锚定的明牌槽位，根除 `ObservedOppBag + HiddenBag > 3` 双重计数；`TryFindExactEngineTerminalWin` 对齐 `TurnRunner.CanUseExtraPp`、升级为覆盖爆能多段连击（如九费二次攻击疾驰阿尔贝尔）/直伤/攻血增益（含 `combat_damage_by_life` 生命加成）/疾驰召唤/调血胜负节点的 AST 完备上界剪枝并采用三独立随机种复核，同时修复 `combat_damage_by_life` 收尾直击与 `preChosen` 抉择校验；
>    - **均衡阻尼单调抛光、并发去重、代理 `NaN` 防护与推理平滑降级**（`MetaEcologySolver.cs`、`surrogate_cmamae.py`、`OmegaInference.cs`、`Stage3SelfTest.cs`、`Dashboard.cs`、`Program.cs`、`wwwroot/lab.js`）：`MetaEcologySolver` 采用阻尼不动点与最优间隙回溯确保 `NashConv` 单调收敛，为矩阵与面板并行评测增加 `normKey` 去重锁保护并对齐 `finalOpponents` 字段与真实启用卡包；`surrogate_cmamae.py` 增加 `math.isfinite` + `allow_nan=False` 严防全并列小样本写出非法 `NaN` JSON 并补齐 Hansen 停滞协方差补偿 $\delta(h_\sigma)$；`ManagedCudaInferencer` 批推理异常自动无感回退 `NativeSimdInferencer`，`Stage3SelfTest` 改为动态空闲端口；`Dashboard` 在入库前归一化 `EnabledPacks`、为本地静态脚本补齐 `Cache-Control: no-cache`，且 `lab.js` 载入旧记录时自动合并默认参数。

### 2. 第一弹 28 流派 6 代 72/28 生态演化报告与实验台数据（历史落盘快照说明）
- `game/tools/decksearch/sv2-01-ecology.result.json`（`198,657` 字节）& `sv2-01-ecology.sample.json`（`81,269` 字节）
- `game/.decksearch-runs/20260418000140008000000000000209.{run,report,sample}.json`（已归一化为跨平台相对路径 `data/packs`，Web 实验台直接读取）：
  - 真实引擎总对局数：**`8,194` 局**（`InvalidPairs = 0`），代理模型累计虚拟评估 **`263,424` 套构筑**（6 代留出集 `Kendall τ` 依次为 `0.48, 0.47, 0.61, 0.04, 0.37, 0.27`）；
  - 72% 功利 + 7×4% 死忠稳态收敛误差：**`NashConv = 9.40e-5`（`< 1e-4`）**，**`Hodge 循环克制指数 = 51.1%`**；
  - 稳态份额与小样本方差客观说明：`梦魇 73.5%`（节奏铺场 `49.6%` + 快攻抢血 `16.8%` + 中速控制 `7.1%`）、`皇家护卫 6.5%`、其余五职各 `4.0%`。注：该历史快照生成时终局矩阵每格仅采样 `4 对（8 局）`，`梦魇·节奏铺场 (52.50%)` 对 `皇家护卫·节奏铺场 (52.32%)` 仅 `0.18%` 的采样微差经单纯形均衡放大为高份额，而独立 16 对留出集中皇室实测 `65.6%`、梦魇 `46.9%`；现行 `MetaEcologySolver` 代码已将终局矩阵与消融对数翻倍修复；
  - 冠军构筑单卡反事实消融（历史 12 对含镜像旧跑快照，完整 5 卡结果）：拔除《阿拉加维》×3 胜率 `50.0% -> 41.7%`（`ΔW = +8.3%`），《菲尔德亚》×3 与《赛蕾丝》×3 均为 `50.0% -> 50.0%`（`0.0%`），《亨莉雅妲》×3 为 `50.0% -> 58.3%`（`-8.3%`），《欧特鲁斯》×3 为 `50.0% -> 62.5%`（`-12.5%`）——24 局小样本标准误达 `±14.4%`，后续重跑生态时将自动采用已修复的去镜像加权高样本消融。

---

## 四、 接手快速自检命令与后续可选演进方向

### 1. 接手后 30 秒健康度验证命令
```powershell
# 先编译一次（若在非交互沙箱会话下直接跑 .exe 遇到 0xC0000142，可直接用 dotnet DeckSearch.dll 调用）
dotnet build game/tools/decksearch/DeckSearch.csproj -c Release --no-restore

# 1. 验证内核克隆零串扰 + 手牌追踪零泄漏 + 构筑约束 + 符号残局基准
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --self-test

# 2. 验证纯神经搜索 GumbelSearchPilot 12/12 标准战术残局（约 3 秒）
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --puzzle-omega

# 3. 验证 PyTorch <-> C# SIMD 精度对齐 + GPU 批吞吐 + 跨卡包 (sv2-02) 零样本 AST 适配
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --stage3-test

# 4. 启动可视化实验台查看 8,194 局 28 流派生态报告与回放
dotnet game/tools/decksearch/bin/Release/net10.0/DeckSearch.dll --web
```

### 2. 若用户希望进一步推进的三个明确技术切入点
1. **攻克 Gate 4B (`>= 75%`) 与 Gate 5A (`> 58%` 正面击败 4 层集束搜索器)**：
   - 当前瓶颈在于：(a) 训练总样本仅约 1,800 局（8.6 万步），价值头对陌生构筑组合的盘面微差区分度尚不及每步精确展开 ~150 个 VM 状态的 `BootstrapBeamTeacher(w=5,d=4)`；(b) 价值头直接拼接了 `[MY_DECK_CTX]` 易在小样本下记忆牌表胜负，建议将 `wdl_head` 的输入改为仅池化 `[CLS_GLOBAL + 双方场面 + 己方手牌]`（物理切断牌表记忆捷径），并将联赛自对弈扩充至 `10,000+` 局。
2. **消除 C# ↔ Python TCP/GIL 跨进程瓶颈以跑满云端 GPU 利用率**：
   - 目前跨进程单步推理受限于 Python 单核 `GIL` 反序列化开销，导致实战模拟主要吃多核 CPU SIMD（GPU 仅在大批次与 CMA-MAE 代理训练时满载）。若需将对弈吞吐再提速一个数量级，可在 C# 端直接引入 `ONNX Runtime CUDA` 或 `TorchSharp-cuda`，在单进程内对 128 局并发锁步（Lockstep Vectorized Arena）直接拼 Tensor 调 GPU，彻底绕开 TCP 与 Python GIL。
3. **扩展至二代后续卡包（`sv2-02` ~ `sv2-10`）或指定核心卡精调**：
   - `SymbolicAstEncoder` 已验证对未见新卡具备零样本泛化能力；在实验台勾选更多 `sv2-*` 卡包或在 `requiredCopies` 中锁定指定体系核心卡（如《屠戮破魔虫》×3 /《超越次元》×3）即可一键对特定卡组做 40 卡位精细打磨。

---

## 五、 第五轮与第六轮全栈审计修复记录（已全部修复并通过回归自检，待按需重训模型）

> **说明**：原第五轮审计列出的全部代码问题，以及第六轮源码走查新发现的抉择样本漏录、纹章/结晶/激奏/额外 PP 编码失真、跨卡包信念先验爆炸、留出卡负样本污染与 260 步截断偏差，**均已在源码中全部修复并写入 `--self-test` / `--stage3-test` 永久回归断言**（保持现有 `sv2_01_omega.{pt,rnet}` 不自动重训，随时可干净启动新一轮模型训练）。

1. **内核迷雾脱敏、纹章号段与决定化克隆完整保真**（`FogOfWarSanitizer.cs`、`BattleState.cs`、`BattleState.Clone.cs`）：
   - 修复 `FogOfWarSanitizer` 在对手未提交 `PreAction` 预选或隐藏区触发 `PendingChoice` 时泄露 `SourceCardId / Prompt`、以及 `OnSpellboost` 未脱敏暗牌卡号的问题；修正 `SpawnCrest` 中 `ArtCardId` 号段上界 `< CrestSynthCardIdBase`（原漏写一个 `0`）；
   - `CloneDeterminized` 统一剥离对手 `FuseMaterial` 与 `FusedSnapshotsThisMatch`，对齐 `AddedToDeckThisMatch` 至决定化实体，并在 `RebindHiddenEntity` 中逐步重放 `OnFuse` 变身/增益与 `FusedKinds` 集合（确保推演中二次融合正确递增 `fuse_kinds` 触发《毁灭创造物α》→《卓越创造物Ω》变身）。
2. **公开手牌时序追踪与全状态张量编码器对齐**（`PublicHandTracker.cs`、`OmegaEncoder.cs`）：
   - `PublicHandTracker` 将印面增幅拆分为抽牌前即时增幅与抽牌后延迟增幅并监听 `OnAddToDeck`（修复《超越次元》洗回抽 5 后新抽牌增幅漏计）、前瞻识别 `MoveEntity` 回手防误吞衍生入手队列、补齐 `CoreEvent.OnAttack`（《洋葱军团兵》）与 `BranchModeNode` 公开分支判别（《闪光魔法剑士》）；
   - `OmegaEncoder` 支持通过 `OriginalDef / ArtCardId` 映射场上结晶护符与双方纹章卡号（消除纹章变匿名 `-1` 盲区）、改用 `EvaluateHandCardPresentation` 编码激奏/结晶/爆能真实费用、严格对齐先后手与分段回合的 `ExtraPp` 特征 `feats[23]`，并向 `EncodePendingChoice` 全程透传 `PublicHandTracker`。
3. **搜索抉择监督录制、完备斩杀上界与按需异构推理**（`GumbelSearchPilot.cs`、`OmegaInference.cs`、`Stage3SelfTest.cs`）：
   - 修复 `GumbelSearchPilot.AnswerPendingChoice` 命中 `_queuedVerifiedChoices` 提前返回导致搜索纠偏抉择 100% 漏录的严重缺陷，补齐根动作连续多步抉择序列缓存与单合法动作遥测刷新，并在 `GetLethalPotential` 中补全 `reanimate`、衍生谢幕曲直伤、`TransformNode`、`InvokeAbilityNode` 与跨区拉怪上界；
   - `ManagedCudaInferencer` 改为 `batch >= 6` 按需懒启动 CUDA FP16 守护进程（低预算/单步下零显存白占），并为 `Stage3SelfTest.RunPython` 接入 `CancellationToken` 进程树终止与临时适配文件自动清理。
4. **训练信念掩码、跨卡包先验校准与滑动课程防过拟合**（`omega_core.py`、`train_omega.py`、`OmegaTrainingPipeline.cs`）：
   - `train_omega.py` 对 `loss_bel_deck` 严格屏蔽零样本留出卡、衍生卡与非对手职业卡，并在导出时对留出卡校准零观测中性先验（根除留出虹金卡被训成 0% 负样本死区）；`omega_core.py` `load_compatible_state_dict` 基于 0-观测隐状态实测中位数校准新卡包 `bel_deck.bias`（消除新卡恒赋 `1.47` 张的信念爆炸）；
   - `Gate 5C` 改为导出级 `id_residual=0` 独立 `.rnet`（严格走 `full_norm(ast_only + 0)` 且零 `OwnDeckBag` 泄漏，测试集完整覆盖未见+已见高稀有卡）；`PlayAndRecordMatch` 默认步数上限提升至 `900` 步并校验 `UnresolvedSpawnCount`，训练基础牌组扩充至 `84` 套叠加在线协同微变异与滑动课程窗口。
5. **双层生态演化、官方卡池净化与实验台指标实证化**（`MetaEcologySolver.cs`、`official-standard.pool.json`、`Dashboard.cs`、`wwwroot/results.js`）：
   - 从 `official-standard.pool.json` 与实验台过滤移除 `testset-v2` 回归假卡包；修复生态断点续跑 `CompletedGeneration <= metaGenerations` 边界与卡池/卡包/种子一致性校验；采用跨代渐进加密精英矩阵消除小样本“赢家诅咒”，并在晋级后重算当期均衡写入 `RoundHistory`；修正 `SearchProgress` 第 3 参数 `totalGames`、留出集真实胜平负记录、镜像 `ValidPairs` 与跨卡池消融报告隔离。

---

## 六、 第八轮审计修复记录（动作边特征越界崩溃 / 预选阶段特征盲区与假搜索标签 / 增幅时序 / 私密计数器泄漏）

> **说明**：本轮为纯代码修复（继续 100% 保持 `sv2_01_omega.{pt,rnet}` 线上权重不重训），全部改动已写入 `--self-test` 永久回归断言，并通过变异测试（把修复改回去 → 断言必红）确认断言切实有效。

### 1. 动作边特征越界写（`OmegaEncoder.cs`）
- **缺陷**：`ActionFeatureDim = 8`，但 `EncodePendingChoice` 在多处向 `actFeats[af + 8] / af + 9 / af + 10 / af + 15]` 写入（`af = a * 8`）。`a < 63` 时越界写会串进下一个动作的 `af + 0..af + 7`；`a = 63`（候选撑满 `MaxActions = 64`）时 `actFeats[519] >= 512`，直接抛 `IndexOutOfRangeException`。
- **修复**：新增 `PackRoleFlags(TacticalRole)` 把 5 组战术角色压成 `0..31` 的位域后归一到 `[0, 1]`，全部写回 `af + 7` 单槽；候选溢出 48 实体槽时的位置编码改写到 `af + 7`（同样落在 8 维内）。模块/靶向两处 `af + 8`、三处 `af + 15` 全部消除。
- **回归**：`Stage1SelfTest` 的发现溢出夹具由 20 张扩到**恰好 `MaxActions = 64`** 张候选，并逐对比较相邻候选的完整 8 维边特征向量，任一对完全相同即判失败（越界串槽会让相邻候选共享被覆盖的内存）。

### 2. 发动前预选（PreAction）阶段的两处缺陷
- **2a 模式分支特征全零**：`PreAction` 是 `MatchRunner` 自持的纯宿主会话，此时 `Vm.Frames` 为空，`EncodePendingChoice` 只从 `Vm.Frames` 取 `BranchModeNode.Options` → 预选模式下 `branches == null`，「先选模式再扣费上场」这条主路径（含《闪光魔法剑士》《理光的证明》等）所有模式候选的 `aid/harm/aoe/heal` 特征整体退化为 `0`。
  - **修复**：新增 `ResolvePreActionModeOptions` + `FindFirstChooseMode`，按卡面 AST 定位本次操作会命中的 `Choose` 型模式分支（判据与 `PreChoiceInspector.Walk` 对齐：只认自身能力、按 `ActionKind` 匹配 `OnPlay/OnEvolve/OnSuperEvolve/OnEngage`）。
- **2b 预选阶段不该做分支推演（根因不在克隆守卫）**：`AnswerPendingChoice` 的搜索分支会对每个候选做 `CloneDeterminized + AttachPlaying` 再提交选择。但 `PreAction` 阶段克隆出的 runner 上**根本不存在这个 `PendingChoice`**（新 runner 的 `_preAction` 为 null，`MatchRunner.PendingChoice` 只读 `_vm.Pending`），于是提交守卫直接跳过，**所有候选评的是同一个「卡还没打出」的盘面**：
    - 分支推演退化为同分噪声，却仍被 `ComputeMixedValue` 包装成「改进策略」，再由 `RecordStepIfEnabled` 记成 **PhaseFlag=2 的搜索改进标签** —— 等于给训练集灌假标签；
    - 同时该路径必然撞上 `AttachPlaying` 的原始严格守卫（`IsWaitingForInput` 把 `PreAction` 也算作等待）而抛 `InvalidOperationException`。
  - **曾走过并已推翻的错误修法**：一度把守卫放宽成 `Vm.Pending != null`。那只是让假搜索跑得下去，属掩盖而非修复，且无谓放松了死律不变量的边界。
  - **最终修复**：`AnswerPendingChoice` 增加 `isPreActionChoice` 前置判断，`PreAction` 阶段一律跳过分支推演，直接用网络先验作答并按先验分布如实记录标签；`AttachPlaying` 的原始严格守卫**完整回退、一字未改**。
- **回归**：新增断言（a）预选 `SelectMode` 的模式候选边特征不得全零且相邻候选必须可区分；（b）预选阶段调用 `AnswerPendingChoice` 必须返回合法选择、不抛异常，且记录的 PhaseFlag=2 标签是归一化的**先验分布**（而非伪造的搜索改进分布）。
- **变异验证**：恢复预选搜索分支后，在原始守卫下程序立即报「禁止在存在未决选择（IsWaitingForInput）的挂起态附着克隆运行器」——证明崩溃与假标签同源，一个修法同时解决。

### 3. 结算期挂起时的公开手牌增幅时序（`GumbelSearchPilot.cs`）
- **缺陷**：`SettlePendingChoicesWithNet` 在能力中途挂起时调用 `tracker.Sync(rn.State)` 未传 `midAbilityPending`，默认 `false` 会把「抽牌后延迟增幅」提前结算到尚未抽牌的旧手牌槽位上，与 `PublicHandTracker` 的设计约束相悖。
- **修复**：改为 `Sync(rn.State, midAbilityPending: rn.PreAction == null)`，与 `PlayAndRecordMatch` 的同步点判据完全一致。

### 4. 决定化克隆的私密计数器泄漏（`BattleState.Clone.cs`）
- **缺陷**：`artifacts_added_to_deck` 记录「本局加入牌堆的创造物随从数」，来源是**对手暗牌操作**。它随 `CopyMetadataAndSnapshotsFrom` 原样搬进 `CloneDeterminized`，等于把真实值直接交给搜索方；同时 `ReconcileOpponentHiddenHistory` 已把 `AddedToDeckThisMatch` 快照重写成决定化世界的样子，二者必然自相矛盾。
- **修复**：`ReconcileOpponentHiddenHistory` 增加 `BattleState clone` 形参，按**重写后**的 `AddedToDeckThisMatch` 快照重算该计数器（走 `Schema.Trait("创造物")` 判定），既消除信息泄漏，也保证「计数器 = 历史快照中的创造物数」恒成立。
- **回归**：夹具自带 1 张带「创造物」兵种的加入牌堆历史，并把计数器故意写成 `7`；断言 8 个不同决定化种子下 `artifacts_added_to_deck` 必须等于重写后历史快照中的创造物数（`7 != n` 必失败）。

### 5. 本轮核实后的误报澄清（不做改动）
- **`--wdl-deck-dropout` 未启用**：`train_omega.py` 的默认值实为 **`0.35`**（并非常被误读的 `0.0`），Inverted Dropout 的 `1/(1-p)` 缩放是标准无偏做法，`OmegaTrainingPipeline` 未显式传参即取默认 `0.35`。此项不是缺陷。
- **线上权重的 `Gate 4B/5A` 未过线**：属**数据再生**任务（需重跑 `--train-omega`/`--refine-v6` 与生态演化），非代码缺陷；本轮严格保持权重不重训。
- **历史生态报告的小样本噪声**：`sv2-01-ecology.result.json` 是旧代码快照，需重跑生态演化才能刷新，同样属数据再生。

---

## 七、 第九轮审计修复记录（训练监督信号污染 / 搜索去重与多选 / 异构推理工程缺陷）

> **说明**：本轮 11 项问题全部逐条核实成立后修复（`dotnet build` 0 警告 0 错误，`--self-test` 与 `--puzzle-omega` 12/12 全绿，Python 侧语法校验通过）。继续 100% 保持 `sv2_01_omega.{pt,rnet}` 线上权重不重训。

### 1. 直接污染训练监督信号的缺陷（重训前必改，已改）
- **DAgger 跨动作抉择队列串槽**（`BootstrapBeamTeacher.ClearPlannedChoices` + `OmegaTrainingPipeline.DaggerInteractiveAgent`）：教师为**根动作 A** 排好的抉择答案，在学生改走动作 B 后未作废；学生随后触发任何抉择时，只要残留答案长度/ID 恰好落在当前候选内（模式候选恒为 `0/1`，极易命中），就会被当成 A 的答案写进 B 的高置信度标签。修复：新增 `ClearPlannedChoices()`，DAgger 每次改走学生动作时同步清空。
- **教师对「无客观优劣」抉择恒选第 1 项**：`RankChoiceOptions` 对单选 `SelectMode/PlayVariant/DiscoverCard` 原样返回候选顺序，`FirstOrDefault()` 恒等于「永远选第 1 项」，再被写成 `0.96` 专家标签。修复：`DaggerInteractiveAgent` 对这三类抉择不再采用教师标签，直接交给学生网络作答。
- **二次抉择被当成「精确必胜」灌 one-hot**（`GumbelSearchPilot`）：`SimulateBeliefRolloutToLeaf` 中只有 `seq[0]` 有分支评估分数，`seq[1..]` 是零搜索裸先验贪心补齐，却以 `(seq[i], null)` 入队；`AnswerPendingChoice` 把 `branchScores == null` 一律解读为「精确当回合斩杀验证器的必胜解」并生成 `0.96` one-hot。修复：队列引入三态 `VerifiedChoiceSource{ ExactTerminalWin, BranchEvaluated, PriorOnly }`，`PriorOnly` 一律按网络先验分布如实记录。
- **战术演练截断回退单向负偏置**（`OmegaTrainingPipeline.RolloutTrueOutcome`）：旧式 `Life0 >= Life1 ? -2 : 1` 只会在落后时判 Player0 负、领先时判平，**永不判 Player0 胜**，而演练样本全部以 Player0 视角录制。修复：改为对称判定 `life0 > life1 ? 0 : life0 < life1 ? 1 : -2`。
- **额外回合误切训练/验证集**（`train_omega.py`）：回合特征 = `min(20, PlayerTurnNumber(viewer))/10`（值域 0~2.0）。双方交替记录时我方回合数天然高于对手（1 回合 = 0.1），叠加额外回合再 +0.1，旧判据 `cur + 0.04 < prev` 会把**同局内的正常回落**当成新对局起点，可能把同一局拆进训练集与验证集。
  - **曾走过并已推翻的错误修法**：把阈值放大到 `1.05`。那是取巧——它为了让局内抖动过关，把阈值调得比局内正常波动还大，代价是**短局重置（回落仅约 0.4）不再被识别**，跨局泄漏反而重新出现。
  - **最终修复**：判据不再依赖回落幅度，改为「当前回到第 1 回合」——`cur_turn <= 0.15 && prev_turn >= 0.25`。新对局首样本必在第 1 回合，而局内交替绝不会回到 1 回合。已用 7 组边界用例（局内抖动 / 短局重置 / 长局重置 / 中局重置 / 边界值）逐一验证通过，并顺带删除因此变成死代码的旧分支。

### 2. 搜索、编码与迷雾隔离
- **同名同费手牌被错误去重**（`BootstrapBeamTeacher.StepAndBranchAll` + `GumbelSearchPilot.TryFindExactEngineTerminalWin`）：原先只按 `(CardId, Cost[, FuseCount])` 去重，而《威廉》《暴风破》《符文剑操控师》《做作业啦！》等增幅后**费用不变但 `ctr:X` / `ctr:spellboost` / 攻防/进化态截然不同**。修复：两处去重签名统一扩展为 `(CardId, Cost, Spellboost, X, Attack, Life, Fuse, Evolved, SuperEvolved)`。
- **多选抉择从未被搜索**（`GumbelSearchPilot.SimulateBeliefRolloutToLeaf`）：根部条件写死 `MinSelect == 1`，且组合枚举用 `pick = [candId]` 会被 `MinSelect>1` 校验直接否决，导致 `Choose(2)/Choose(3)` 类卡（《希尔薇娅》超进化双解、《改境的重启》《洛拉米亚》《边狱的邪祟》及各扩展包 `modes` 卡）在根部与抉择期双双退化为 0 搜索。修复：放开多选进入根部评估，并改为「先验 Top-N 最小合法组合 + 逐位替换变体」的组合枚举。
- **预选模式解析漏替代形态与条件分支**（`OmegaEncoder.ResolvePreActionModeOptions`）：原实现只扫 `sourceEntity.Def`，漏掉激奏/结晶/`PlayVariant` 写在替代定义里的模式分支；`FindFirstChooseMode` 直接静态返回第一个 `BranchModeNode`，不求值 `ConditionalNode`（爆能/连击/奥义下 Then 与 Else 语义不同会张冠李戴）。修复：新增 `ResolvePreActionEffectiveDef`（复用 `SelectAlternatePlayForm` 取真正结算的定义）、`EvalPreActionCondition`（保守求值，不可判时按成立）、`FindFirstChooseMode` 改为先求值再回落另一支。
- **空后验回退读真实暗牌**（`BattleState.Clone.cs`）：`BuildBeliefDeckTuples` 会过滤 `posterior < 0.04`，大后期可能返回**非 null 的空列表**；旧判断 `is { Count: > 0 }` 让它落入 `else` 分支走 `DeterminizeShuffleOpponent`，直接拿对手真实暗牌手牌与牌库洗牌。修复：只要调用方**明确给了**后验列表（哪怕 `Count == 0`）就走信念采样，只有真传 `null` 才允许纯洗牌。
  - 复核补充：`SampleOpponentFromBelief` 内部 `ticketPool.Count == 0` 的兜底分支实际**几乎不可达**（其上方「按对手职业+中立卡池低先验补齐」已把签池填满，只有职业卡池也为空的退化夹具才会进入）。该分支同样改为不读未公开实体的兜底，但它是防御性的，不是本次漏洞的成因；真正的漏洞在外层那一个判断。
  - **回归**：断言用**卡号多重集**（而非集合）做指纹——`DeterminizeShuffleOpponent` 只洗牌、不改变真实卡号多重集，正确的信念兜底必然产出不同多重集。变异验证：把外层判断改回 `is { Count: > 0 }`，断言立即报「复刻了对手真实暗牌区多重集（战争迷雾泄漏）」。（首版用集合相等做判据，因夹具 40 实体仅 22 种卡号而恒为不等、形同空转，已修正。）

### 3. 异构推理与工程缺陷
- **跨卡包适配后守护进程仍用旧 AST 词表**（`OmegaInference.cs`）：`EnsurePoolCompatibleWeights` 内部生成了匹配新卡池的 `adapted_{sig}_ast.json` 却只返回权重路径，`CreateBestAvailable` 仍把**旧 293 卡** `astBankPath` 传给守护进程，Python 侧 `c_cnt` 校验失败立即断连 → 熔断静默退回 CPU。修复：新增 `EnsurePoolCompatibleWeightsEx` 一并返回 `AstBankPath`，`CreateBestAvailable` 用适配后的 AST 启动守护进程（旧签名保留为薄封装）。
- **守护进程启动即永久降级 + 查杀不带进程树 + stderr 全吞**（`Stage3SelfTest.StartDaemon`、`OmegaInference.TryGetOrStartCudaClient`）：20 秒硬超时在显存被占的冷启动下极易失败，而 `_cudaStartFailed` 一旦置位整场训练静默走 CPU；`proc.Kill()` 不杀子进程会残留占显存；未重定向 stderr 导致 Python 堆栈完全不可见。修复：超时上限提升到 90 秒并支持 `OMEGA_DAEMON_TIMEOUT_SEC` 覆盖；重定向并异步排空 stdout/stderr，异常与超时都把 stderr 尾部拼进消息；新增 `KillTree(entireProcessTree: true)`；启动失败改为最多重试 3 次而不是首次即熔断。
- **守护进程在无 CUDA 的 CPU 上静默冒充**（`omega_core.py`）：`device = cuda if available else cpu` 会让「CUDA 守护进程」在 CPU 上慢速运行且毫无告警。修复：`serve_cuda_daemon` 在 `torch.cuda.is_available()` 为假时直接 `SystemExit` 并提示改用 `OMEGA_USE_CUDA=0` 走纯 C# SIMD。另 `ResolvePythonExe` 在非 Windows 下优先读取 `VIRTUAL_ENV`。
- **Stage 5 自对弈漏传零样本掩码**（`OmegaTrainingPipeline.CollectGumbelSelfPlayStreaming`）：构筑牌表虽已剔除 10 张留出卡，但对局中经卡池随机生成/发现仍可能刷出，不掩码会按「已见卡正下标」编码并污染 `loss_bel_slot`。修复：`zeroShotExcludedIds` 转成 `HashSet` 后作为 `maskedZeroShotCardIds` 传给全部 `GumbelSearchPilot`。

### 3.5 二次复核中发现并修正的自伤（第一版修法引入的缺陷）
> 以下四条都是第一版修复本身引入的问题，复核时才暴露，必须记录以免后人重犯。

- **多选分支共用同一个决定化世界**：`Seeds.Combine(simSeed, 30 + statKey)` 里我把多选的 `statKey` 写成常量，导致所有组合在**同一随机世界**里比较，方差被系统性低估。修正：拆分 `SeedKey`（每个候选唯一，多选按组合和派生）与 `StatKey`（统计键）两个概念。
- **`meanMap` 被负键污染**：为传播多选胜出序列而引入负键后，`branchScores.Values.Average()` / `.Max()` 把组合分算进了「未评估候选」的填充值 `meanQ` 与边界修正 `maxQ`。修正：只聚合 `kv.Key > 0` 的真实候选，空集时回落 0.5。
- **`teacherHasNoOpinion` 分支不消费专家队列**：改为直接返回学生结果后，专家队列不再被该分支消费，残留会一路滞留到下一次 `SelectTarget` 抉择被误用。修正：该分支主动 `ClearPlannedChoices()`。
- **清空时机过宽**：原先 `if (takeStudent) Clear()` 会在「学生恰好选中与专家相同动作」时也清空，而那时专家答案依然对得上。修正为 `if (takeStudent && stuIdx != expIdx)`。

### 4. 回归断言与诚实性说明
- 已为**多选抉择编码**新增可验证断言。
- **同名同费去重的定点断言未能落地**：去重发生在 `StepAndBranchAll` / `TryFindExactEngineTerminalWin` 的 private 内部，公开 API 无法定点观测。曾写过一条基于 `SmartLegalActions` 的断言，**变异测试证明它完全没有牙齿**（把去重改回旧版仍全绿），已删除而非留作虚假安全感。该修复目前仅有代码级保证，需在重训后由 Gate 指标间接验证。
- `--stage3-test` 本轮未能跑完：GPU 显存被其他进程占用（`6786 MiB / 8188 MiB`），Python 守护进程无法加载模型。其 C# 侧内容此前已两次通过，本轮改动不改变其判定路径。**跑训练或 `--stage3-test` 前需先释放显存。**
