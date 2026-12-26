# Reshadow 历代 AI 架构演进文档（V1 – V8）

> **整理日期**：2026-12-14  
> **编写原则**：严格基于当前工作区（`e:\text\reshadow`）实际可检索的文档、C#/Python 源码、脚本与实验记录（含 2026-12-14 云端已完成的 E486–E491 现场核查）。对已删除、仅留存隔离目录、或仅在后代文档中被提及的版本均明确标注存在形态与出处，绝不凭空补全。

> **编号体系区分说明**：工作区中存在两套不同抽象层级的“V1–V3”编号：
> 1. **游戏规则引擎内核线**（`V1 → V2 → V3`：`game/src/KernelV3/`，`docs/55-ReshadowV3重写总纲.md`、`docs/183.md:111`）——负责卡牌规则虚拟机与战斗状态机，当前现役为 `KernelV3`。
> 2. **AI 对弈与训练架构线**（`Reshadow-Omega V1 – V5.3`、隔离分支 `V6`、未启用原型 `V7`、独立重构体系 `Reshadow V8`）——本文档主体按 `V1 → V2 → V3 → V4 → V5 → V5.1 → V5.2 → V5.3 → V5.4 → V6 → V7 → V8` 逐代展开。

---

## 一、版本存在性总览

| 版本 | 项目中存在形态 | 核心协议 / 规格标识 | 关键文档与代码锚点 | 当前状态 |
|---|---|---|---|---|
| **V1**（Omega v0.1 / v0.2） | 完整文档 + 历史指标 JSON + 兼容合成器（权重加载已移除） | `RNETv210 / RNETv211`、`OMG2`、`OTRAJ001–003`、`48×30` 实体、`8` 维动作、`192d/6H/4L (2.31M)` | `docs/209–215`、`docs/218–219`、`SyntheticRnet.cs:19`、`OmegaEncoder.cs:54`、`OmegaInference.cs:271-273` | 已淘汰（V5 移除旧权重加载） |
| **V2 / V2.1** | 完整设计/验收文档 + 遗留诊断/测试脚本（权重加载已移除） | `RNETv212`、`OMG3`、`OTRAJ004 / 005`、`48×30` 实体、`20` 维动作、纯在线 PPO + 特权 Critic | `docs/226–231`、`test_v2_upgrades.py`、`diagnose_v2_calibration.py`、`OmegaOnPolicyTrajectory.cs:15-18` | 已淘汰（V5 移除旧权重加载） |
| **V3**（V3.1–V3.3） | 完整审阅与实施文档 + 代码结构原地演进至 V4/V5 | `RNETv213–215`、`OTRAJ006 / 007`、`64×40` 实体、动态 `K×20` 动作、8 槽历史 Token、AdaLN | `docs/231:71-89`、`docs/235–237`、`docs/239`、`OmegaContractChecks.cs:319-321`、`OmegaEncoder.cs:1553,1930` | 原地升级为 V4/V5 |
| **V4**（含 V4.1） | 完整文档 + 源码主干原地扩容为 V5（根 `README.md` 仍以 V4 为主） | `RNETv216–219`、`OMG5–8 + OMSH`、`OTRAJ008 / 009`、`64×56` 实体、动态 `K×28` 动作 | `README.md`、`docs/237`、`docs/240–259`、`OmegaEncoder.cs:1617`、`OmegaContractChecks.cs:1182-1184` | 原地升级为 V5 |
| **V5**（Omega V5 / DynamicPeak） | **完整源码 + 完整文档 + 历史权重** | `RNETv220 / RNETv221`、`OTRAJ008–010`、`64×56`、`K×28`、`256d/8H/6L (~10.8M)` 或 `192d` 轻量档 | `docs/259–270`、`docs/HANDOFF_V5_UPGRADE_20261210.md`、`omega_core.py`、`OmegaInference.cs:271-300` | 现役 Omega 代码底座 |
| **V5.1** | **仅文档与配置引用**（无独立代码目录，系 V5 单线联赛配置） | `league_v5p1_d192`、`192d/6H/4L/K4 (5.39M)`、8 代窗口连续联赛 + OTRAJ010 | `docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:164,183`、`run_v53_upgrade.sh:9` | 演进为 V5.2 |
| **V5.2** | **仅文档、监控注释与云端路径引用**（本地无独立 `reshadow_omega_v52/` 目录） | `G30–G82`、`192d/6H/4L/K4`、G32 起四头 CUDA 批推理 | `docs/GEMINI_CONVERSATION_REVIEW_20261211.md:1-33`、`v5_cloud_mcp_server.py:2`、`run_v53_upgrade.sh:31` | 演进为 V5.3 |
| **V5.3** | **完整源码 + 5 份云端训练脚本 + Linux 发布包 + 完整审阅报告** | `192d/6H/6L/K1 (6.91M)` + PP 上限修复 + PCR 变预算 + 双时钟 + `WorldlineMiner` + SIL | `docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md`、`cloud_scripts/run_v53~v57*.sh`、`WorldlineMiner.cs` | Omega 线最终实跑架构 |
| **V5.4**（及 v55–v57） | **无独立架构**（全库检索 `V5.4` 为 0；`v54` 仅为 V5.3 下的云端配方脚本名） | `run_v54_worldline_pol25.sh`（沿用 V5.3 `192d/6H/6L/K1`，接入 25% 世界线精选池） | `docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:8`、`cloud_scripts/run_v54_worldline_pol25.sh`、`publish_v54_miner/` | V5.3 的阶段训练配方 |
| **V6**（V6-A / B / C） | **仅设计/交接文档 + 隔离实验脚本与临时工程**（未合入主线） | `32d/4H/1L` 本地 CPU 原型；动作后果(A) + 整回合搜索(B) + 反事实偏好(C) | `docs/RESHADOW_V6_LOCAL_DESIGN_20261209.md`、`docs/V6_TONIGHT_HANDOFF_20261209.md`、`v6a_*.py`、`v6_c_*.py` | 已废弃（仅 A 思想并入 V5） |
| **V7** | **仅评估原型代码与零权重接口**（设计评估后放弃，从未实跑） | `V7GoalStitchExperiment`（技能库+两段拼接）+ `v7_her_goals.py`（HER，权重恒为 0） | `V7GoalStitchExperiment.cs:1-893`、`v7_her_goals.py:1-140`、`omega_core.py:758-849`、`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:8,182` | 设计评估后未采用 |
| **V8**（含 V8.1 与持续实验线） | **完整物理隔离代码库（C# 50 文件 + Python 独立包）+ 全套文档与归档** | 共享关系 Transformer (`192d/6H`) + 规则编译 (`32` 维) + 反向条件策略图 `PolicyGraph` + 后期 R50–R136 补丁/规划线 | `tools/decksearch/V8/`、`tools/reshadow_v8/`、`docs/RESHADOW_V8_ARCHITECTURE_20261212.md`、`docs/RESHADOW_V8_PERSISTENT_LOG.md` | 最新独立研究主线（E483/E487 已结项） |

> **并行已停支线补充**：在 V5 与 V6 之间还存在一条独立 CPU 零搜索对比支线 **Fighter（F1 / F2 / F3）**（`dim=64, 4H, 2L + 32d GRU`，见 `tools/reshadow_omega/overnight_fighter_*.py`、`fighter2_*.py`、`fighter3_*.py`、`docs/HANDOFF_V5_UPGRADE_20261210.md:5-6`），因容量与吞吐不足已于 2026-12-10 停止投入。  
> **目录命名避坑**：`tools/decksearch/models/v7_vast/` 存放的是云端 V5 Peak 权重（`train-v7-peak7/8`），并非 V7 算法权重；`tools/decksearch/models/v6_cloud_20k/` 为早期云端词表/AST 归档，并非 V6 本地研究分支。

---

## 二、历代架构逐代详述

### 1. V1（Reshadow-Omega 初代 v0.1 / v0.2）

- **存在形态**：完整设计与技术报告留存 + 历史消融 JSON + 合成兼容工具；旧版 V1–V4 权重加载分支已在 `tools/decksearch/Omega/OmegaInference.cs:271-273` 显式移除。
- **定位与出处**：`docs/209-AI对弈与生态演化系统重构方案.md`、`docs/210-ReshadowOmega-交接文档.md`、`docs/215-ReshadowOmega-初期技术报告.md`、`docs/218-ReshadowOmega-第二轮训练技术与成果汇报.md`、`docs/219-ReshadowOmega-第三轮开发与研究执行计划.md`、`tools/decksearch/SyntheticRnet.cs:19-23`、`tools/decksearch/Omega/OmegaEncoder.cs:54`。
- **相对前代解决的问题**：取代早期纯启发式线性 `DeckPlaybook` + 均匀决定化束搜索（组合技在 4 局初筛中常被误杀、退化为按费拍怪，`docs/209:9-20`），建立首个零人类回放的神经符号对弈闭环。
- **核心架构**：
  - **输入与战争迷雾**：`48` 个实体槽 × `30` 维特征（含 `[CLS_GLOBAL]`、`[OPP_BELIEF_CTX]`、`[MY_DECK_CTX]`、`[CHOICE_CANDS]`）；合法动作上限 `64` 槽 × `8` 维；对手暗牌/牌库/未公开 ExArea 走严格匿名分支。
  - **牌义编码**：`SymbolicAstEncoder` 双通道（规则 AST 序列 + 可学习 `id_residual`），训练期对 10 张留出卡清零 `id_residual` 做零样本测试。
  - **主干与协议**：4 层 Pre-LN Transformer，`d_model = 192, n_heads = 6`，约 `2.31M` 参数（`2,309,773`）；权重协议 `RNETv210 → RNETv211`，IPC 协议 `OMG2`。
  - **记忆与搜索**：无跨回合隐状态，仅靠 `PublicHandTracker` 追踪对手暗手持有回合/增幅/融合次数；搜索采用 `GumbelSearchPilot`（Gumbel Sequential Halving + 公共随机数 CRN + `OpponentRosterBelief` 决定化采样 + 10 费终盘 3 步桥接 + 精确斩杀校验 `TryFindExactEngineTerminalWin`）。
  - **输出头**：Pointer Policy Head + 3 分类真实胜负 WDL Value Head + 训练期 KataGo 4 维辅助头。
- **训练范式**：零人类棋谱，三阶段离线课程（`OTRAJ001–003`）：Stage 4-BC（`BootstrapBeamTeacher` 集束教师 720 局 + 战术演练 640 项）→ Stage 4-DAgger（裸网实战 + 教师纠偏 420 局）→ Stage 5（Gumbel MCTS 自对弈 + R-NaD KL 正则，3 代 × 280 局），纯 AdamW + CosineAnnealing。
- **实测结果与瓶颈**：
  - v0.1/v0.2 裸网对旧贪心约 `67%–70%`（首轮 75.89% 样本较小，三种子稳定在 66.96%–69.64%），12 道战术残局达到 `12/12`，零样本衰减压至 `0.0%`；但 `Gate 5A`（Gumbel 搜索 vs 集束教师）仅 `44.2%–46.4%`（未过 >58% 线）。
  - **核心瓶颈**：① 动作特征仅 8 维，缺失交换/斩杀算术特征；② 离线小样本（~1,800 局）多 epoch 过拟合，缺乏在线 RL 闭环与特权 Critic；③ 超过 64 个合法动作直接硬截断。

---

### 2. V2 与 V2.1（在线 PPO + 确定性动作后果升级）

- **存在形态**：完整施工与实测验收文档 + 遗留测试/诊断脚本（`test_v2_upgrades.py`、`diagnose_v2_calibration.py`、`run_v2_ppo_sprint.py`、`OmegaOnPolicyTrajectory.cs:15-18`）；旧权重加载已随 V5 移除。
- **定位与出处**：`docs/226-ReshadowOmega-V2全面升级施工方案.md`、`docs/228-ReshadowOmega-V2实测成果与227修复报告.md`、`docs/230-229审阅全量修复与V2.1零样本隔离实测报告.md`、`docs/231.md`。
- **相对前代解决的问题**：借鉴 `AlphaDefect`（`docs/222`），补齐 V1 裸网的确定性交换/斩杀算术短板，并打通无教师在线自博弈 PPO 闭环与价值校准。
- **核心架构**：
  - **输入升级**：实体仍为 `48 × 30`；动作特征由 `8` 维扩至 **`20` 维**（加入引擎预计算的确定性后果：剩余 PP、后续可出牌数、随从交换击杀/存活、破守护/圣盾、明牌斩杀、反杀风险、场面身材净值、手牌差、进化/连击推进）；通过分页原始 logits 解除 64 动作硬截断。
  - **编码与主干**：新增多头查询池化 `DeckEncoder`（编码原构筑+剩余牌库）与语义化 `OpponentBeliefNet v2`；主干升级为 `RMSNorm + SwiGLU + QK-Norm`，增加 1 层 `Legal-Action Set Attention`；支持 `256d/6L` 扩展档与轻量档；协议 `RNETv212 / OMG3`。
  - **搜索与输出头**：新增研究搜索器 `OmegaHistoryPilot`（共享观测历史树 + 置换缓存 + Virtual-Loss 批叶评估）；输出头新增**不对称特权 Critic（`PrivilegedValueHead`，仅训练期读暗手/牌库）**与 HL-Gauss / Two-Hot 血差/回合分布头。
- **训练范式**：新一代在线轨迹 `OTRAJ004 → OTRAJ005`（V2.1 强制在线采集 `simulations == 0` 保证重要性采样严格对齐，实现 10 张留出卡 `0 / 9,479` 暴露）；纯在线 PPO + R-NaD EMA 磁体正则 + **Muon/AdamW 混合优化器** + EMA + 跨代快照池集成蒸馏 + PFSP 联赛 + 焦灼局断点重采样。
- **实测结果与瓶颈**：
  - V2 最终版（`v2_final_cal.rnet`）在 224 局 0 搜索裸网对旧贪心首次突破 **76.34%**，32 局公平教师对照从 31.2% 跃至 **56.2%（+25pp）**，WDL ECE 从 `0.1317` 降至 `0.0612`。V2.1 零样本隔离冲刺跨语言概率回放误差压至 `4.29e-6 ~ 6.68e-6`。
  - **核心瓶颈**：① >64 动作跨页打乱时，页内 `ActionSetAttention` 被割裂导致 7/10 Top-1 翻转；② 缺少公开动作历史、ExArea 与敌方资源计数；③ 离散 `zoneCode` 被当成连续标量线性投影；④ AST 编码仍为扁平序列，缺树拓扑偏置。

---

### 3. V3（V3.1 / V3.2 / V3.3 迭代）

- **存在形态**：完整审阅与演进文档，代码结构原地升级并留存在现行 `OmegaEncoder.cs`、`OmegaContractChecks.cs`、`omega_core.py` 中（多处保留 `V3` 注释标记与 `LEGACY_FEAT_DIM = 40`）。
- **定位与出处**：`docs/231.md:71-89`、`docs/235-ReshadowOmega多维度代码审阅与满分演进方案.md`、`docs/236-ReshadowOmega架构与代码逻辑深度审阅及满分训练方案.md`、`docs/237`、`docs/239`、`OmegaEncoder.cs:1553,1881,1930,2183`、`omega_core.py:351,1372`。
- **相对前代解决的问题**：消除 65+ 动作分页割裂破坏置换不变性的问题；补齐公开历史节奏与对手留费读牌信号；缓解跨职业/跨阶段表征干扰。
- **核心架构**：
  - **输入升级**：实体由 `48 × 30` 扩至 **`64` 槽 × `40` 维**，首次加入 **ExArea 槽位**、**8 槽公开动作历史事件 Token**（最近 4 张己方 + 4 张敌方出牌，严格读公开 `PlayedSnapshotsThisMatch`）、暗手槽读牌信号（上回合对手未耗 PP、换牌抽入）与扩展实体状态（免伤、沉默、已攻次数等）。
  - **AST 与主干**：`SymbolicAstEncoder` 升级为 **Tree-Aware 树结构感知编码器**（父子/兄弟边 + 相对深度偏置）+ `OrderedRuleEncoder`（Conv1d 规则序列汇聚）；主干引入 **Conditioned Pre-RMSNorm (AdaLN)**；策略头重构为**解耦动态 K 动作策略头**（1 次主干前向 + 任意 K 个合法动作全量送入 `ActionSetAttention` + `src * dst` 双线性交互）。协议演进为 `RNETv213 → RNETv215`，轨迹 `OTRAJ006 → OTRAJ007`（跨语言回放误差 `5.48e-6`）。
  - **搜索**：`OmegaHistoryPilot` 升级为双向 PUCT 信息集历史树 + 32 粒子增量信念过滤 + 精确观测哈希 TT。
- **暴露瓶颈与演进原因**（见 `docs/235`、`236`、`239`、`241` 深度审阅）：
  - 离散 `zoneCode`（1..15）与 `ownClan` 仍作连续标量投影，造成 15× 幅值畸变；
  - 缺少墓地（Cemetery）语义摘要、敌方 Extra PP / 超进化解锁与部分免疫关键词，且 `FuseCards` 多素材仅编码 `Materials[0]` 造成严重混叠；
  - 特权 Critic 将暗手与牌库混池稀释 6 倍；RL 管线存在每轮 PPO 重置 EMA 吞掉 ~60% 更新、`intraTurnLambda=0.85` 截断连招信用等 P0 缺陷。

---

### 4. V4（含 V4.1 补丁）

- **存在形态**：完整文档留存（根目录 `README.md` 仍以 V4 `RNETv219` 为主文档），源码主干直接原地演进为 V5（保留 `omegaV4` 与 V4.1 注释标记）。
- **定位与出处**：`README.md:1-405`、`docs/237-ReshadowOmega-V4长期范式演进备忘录.md`（注：备忘录中设想的 ReBeL-lite CFR 与深度双塔未实施）、`docs/240–259`、`OmegaEncoder.cs:1617`、`OmegaContractChecks.cs:1182-1184`。
- **相对前代解决的问题**：一次性清除 V3 审阅暴露的全部特征畸变、融合多素材混叠、特权 Critic 混池稀释、PPO 梯度缺陷与跨进程推理吞吐瓶颈。
- **核心架构**：
  - **输入定型**：实体扩至 **`64` 槽 × `56` 维**（补齐 4 槽公开墓地摘要、双方 Extra PP、超进化解锁、潜伏/威压拆分、各类免疫与减伤上限、实体计数器 `X`）；动作扩至 **`28` 维**（补齐抉择角色位、`SelectMode` 及 `af[24..26]` **3×22 位掩码表达 `FuseCards` 多素材集合**，彻底消除融合混叠）。V4.1 零增维复用 Token 0 空闲槽补齐全局公开历史计数。
  - **AST 与主干**：升级为 **Deep Tree-Aware `SymbolicAstEncoder`**（17 维静态元数据 + 2 层树偏置 Transformer + 4-Query 注意力池化 + 30% Inverted Card-ID Dropout）；主干增加离散 `zone_emb` 与**实体对关系注意力偏置**；支持 `192d/6H/4L` 与 `256d/8H/6L` 两档；协议 `RNETv216 → RNETv219`；推理引入**共享内存 `OMSH` + 13 档批大小 CUDA Graph 守护进程**（`OMG5–8`）。
  - **输出头与搜索**：动态 K（最高 4096）`ActionSetBlock`（含 4 关系 16 项 LUT 动作对偏置）+ **16-Query Cross-Attention 独立不对称特权 Critic**（暗手与牌库分离池化、独立 AdamW 更新）+ **GPU 异步残局重分析器 `OmegaSearchReanalysis`**（默认 64 模拟产出 Completed-Q 软标签）。
- **训练范式**：轨迹升级为 `OTRAJ008`（课程/重分析）与 `OTRAJ009`（在线列式 mmap 缓存）；支持 `train_omega.py` 课程路线与 `train_policy_ppo.py` 纯在线非对称 **SPO** / Dual-Clip PPO + `intraTurnLambda=1.0` + 持久化残局前缀池 + 独立 Exploiter（`train_exploiter.py`）。
- **实测结果与瓶颈**：
  - 首次全课程训练（13,245s）Stage 4 裸网 vs 旧贪心 `75.4%`，Stage 5 `ReshadowZero` vs 旧贪心 `78.6%`、vs 裸网 `60.3%`；PPO 跨语言比率误差压至 `2.384e-7`。
  - **暴露瓶颈**：`192d/4L` 容量与单 `[CLS]` 读出在 14 套复杂天梯构筑下见顶；仍有 `belief_slot_loss` 梯度消失及缺失对手当前 PP / `isActivePlayer` 等关键信号；早期 DynamicPeak 频繁退回 `peak1.pt` 重启加多山头排斥导致组合技陷入局部死锁。

---

### 5. V5（Omega V5 主干与 DynamicPeak 阶段）

- **存在形态**：**完整源码 + 完整文档 + 本地/云端历史权重**（现役 `tools/reshadow_omega/omega_core.py`、`tools/decksearch/Omega/OmegaInference.cs`、`OmegaEncoder.cs` 即为此代代码底座）。
- **定位与出处**：`docs/259–270`（封板开训裁决）、`tools/reshadow_omega/README.md`、`docs/HANDOFF_V5_UPGRADE_20261210.md`、`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:32-36`、`OmegaInference.cs:271-300`、`tools/decksearch/models/v7_vast/`、`runs/v5_takeover/`。
- **相对前代解决的问题**：根治 8 类梯度爆炸源（`docs/270:31`），扩容主干与状态读出以承载 14 套现役天梯构筑，清除换牌人工启发式偏置并补齐对手 PP/超进化信号；2026-12-10 起彻底拆除 Peak 重启与教师蒸馏，转向连续单线自博弈联赛。
- **核心架构**：
  - **输入补齐**：维持 `64 × 56` 与 `K × 28` 契约不变，在槽位内补齐 `isActivePlayer`、对手当前可用 PP、对手超进化解锁、公开追踪已知暗手基础属性与 0 费唤灵桶，默认关闭换牌人工启发式（`DisableMulliganHeuristics = true`）。
  - **主干扩容与多头读出**：默认规格升至 **6 层 Transformer、`d_model = 256, n_heads = 8`（~10.8M 参数）**（同时支持 `192d/4L/K4` 5.39M 与 `192d/6L/K1` 6.91M）；前 2 层带连续实体关系偏置，后 4 层走 FlashAttention2/SDPA；用 **3-Token 拼接读出（`[CLS] + [OPP_BELIEF_CTX] + [MY_DECK_CTX] = 3×D`）** 取代单 `[CLS]` 瓶颈。彻底移除 V1–V4 旧格式兼容，协议升级为 **`RNETv220`（单头） / `RNETv221`（K 策略头）**。
  - **新增输出头与自监督**：2 层宽 FFN 双向 5-bit `ActionSetBlock` + `30*tanh(x/30)` 软截断指针头（支持 K 个整局一致探索头）；Phase 1 从 V6-A 吸收并合入 **动作后果辅助头 `DynamicsAuxHead`**（预测 8 维标量变化 + 9 槽手牌变形，对应 `OTRAJ010` 56 字节扩展尾）；后续再加入 **双时钟辅助头 `DualClock`**。
- **训练与实测**：
  - 跨语言 FP32 与 C# SIMD 偏差压至 `4.768e-7`。早期 Peak 7 Gen-3 对旧贪心 `78.1%`，但 Peak 1–6 虫妖对混土法仅 `25~40/144`，造物鱼 432 局 526 次融合全为单材——说明仅靠按费拍怪与多山头重启无法涌现复杂组合技。

---

### 6. V5.1（连续单线联赛 `league_v5p1_d192` 阶段）

- **存在形态**：**仅后代文档与脚本配置引用**（无独立 `v5.1` 源码目录，系 V5 代码底座下的连续联赛运行配置）。
- **定位与出处**：`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:94-101,164,183-207`、`docs/ROACH_OTK_SELF_DISCOVERY_DOSSIER_20261211.md:24`、`runs/v5_takeover/gen020_metrics.json`、`cloud_scripts/run_v53_upgrade.sh:9`。
- **架构与训练配置**：复用 Omega V5（`RNETv221`），规格 `192d / 6H / 4L / K=4`（`5,385,415` 参数），启用全阶段可控决策（换牌/待选/弃牌）、`OTRAJ010` 动作后果联合监督与整局固定抽头一致探索；放弃 Peak 重启，采用 8 代滑动窗口、每代 256 局、14 套构筑连续联赛（`run_v5_league.py`），并跑至 G90 产出固定评测锚点 `league_v5p1_d192/gen090.rnet`。
- **实测与瓶颈**：G20 对 genesis 裸网达 `87.05%`（195/224），对封存 Peak1 仅 `33.04%`；但 **4 个策略头间平均 KL 仅 `0.0005`（严重同质化）**，虫妖 20 血斩杀专项裸网 `0/4`、搜 48 仍 `0/4`，造物鱼清场/治疗专项裸网 `0/4`。

---

### 7. V5.2（多头 CUDA 批推理与 G30–G82 持续联赛）

- **存在形态**：**仅后代文档、监控脚本注释与云端路径引用**（本地无独立 `tools/reshadow_omega_v52/` 目录及云端原始 JSON）。
- **定位与出处**：`docs/GEMINI_CONVERSATION_REVIEW_20261211.md:1-33`、`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:35,162,213-215`、`docs/ROACH_OTK_SELF_DISCOVERY_DOSSIER_20261211.md:25`、`tools/reshadow_omega/v5_cloud_mcp_server.py:2`、`cloud_scripts/run_v53_upgrade.sh:31`。
- **架构与训练配置**：沿用 V5 `192d / 6H / 4L / K=4`（`RNETv221`），自 G32 起启用四策略头 CUDA 批推理并配套云端 MCP 监控与无人值守看门狗；战术斩杀采样权重由 2.5 调至 1.5，软广播 0.35，WDL 平滑 0.14。
- **实测与瓶颈**：
  - G80 对 Peak1 总体裸/搜8 升至 `51.79% / 56.70%`（首次整体过半），14 套牌对削弱中速皇裸网平均 `59.82%`；G75 在预置 7 PP+Extra 虫妖残局上搜 48 达到 `4/4`（裸网仍 `0/4`）。
  - **暴露重大缺陷**：① 发现引擎 PP 上限漏洞（年幼宝石兽 6 PP 回 3 PP 溢出到 9 PP，部分高搜斩杀依赖非法超上限费用）；② 特定克制局严重失衡（G80 裸网虫妖打混土法仅 `2/16`、造物鱼打中速皇仅 `2/24`）；③ 头间 KL 仍小（`0.0039`），均匀浅搜（`sims=8`）加 8 代短窗口难以发现并留住长线组合技。

---

### 8. V5.3（Omega 现役最终实跑架构：PP 修复 + PCR + 双时钟 + 世界线挖掘 + SIL）

- **存在形态**：**完整源码 + 5 份云端训练配方脚本（`run_v53`–`run_v57`）+ Linux 发布包 + 完整审阅与诊断报告**。
- **定位与出处**：`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md`、`docs/ROACH_OTK_SELF_DISCOVERY_DOSSIER_20261211.md:26,50-63`、`docs/RESHADOW_V8_EVIDENCE_20261212.md:7-68`、`tools/decksearch/Omega/WorldlineMiner.cs`、`TurnStateSignature.cs`、`ArchetypeDummyEngine.cs`、`tools/reshadow_omega/cloud_scripts/run_v53~v57*.sh`、`tools/decksearch/publish_v53_linux/`。
- **相对前代解决的问题**：修复 PP 上限规则漏洞；用变预算搜索（PCR）集中算力到关键决策步；用离线世界线挖掘（`WorldlineMiner`）+ 自模仿学习（SIL）+ 跨两回合搜索试图打破“长线 OTK 冷启动死结”。
- **核心架构与训练升级**：
  - **规则与主干**：修复 `CardVm.Nodes.cs:1194-1214` PP 回复上限；5 份云端脚本统一收口为 **`d_model = 192, n_heads = 6, n_layers = 6, K = 1`（单头深网络，`6,906,509` 参数，`RNETv220 / OTRAJ010`）**，加挂 `DualClock` 双时钟辅助头（`v7_her_goals.py` 接口保留但权重恒设 `0.0`）。
  - **搜索三件套**：① **PCR 变预算搜索**（大部分步快搜 2/4 sims，35%–50% 关键步深搜 8/12 sims，仅深搜步与 `SampledLethal` 写入策略监督）；② **`OMEGA_TURN_BEAM_LEAF=1`** 回合末去重叶评价，并在 `v57` 开启 `--max-search-turns 2`（跨 2 个己方回合展开）；③ **离线世界线挖掘器 `WorldlineMiner.cs`**（从败局根出发，低先验随机探索 + 束宽 8 价值挽救 + 4 个未见洗牌复核，产出翻盘精选池）。
  - **信号重分配**：双边优势（`--bilateral-adv-weight 0.20`）+ 自模仿学习 **SIL**（`--sil-weight 0.15`，v56/v57 启用）+ 滚动精选池混入（`--elite-fraction 0.25 --elite-policy-only`，屏蔽价值头防全胜偏差）。
- **实测结果与根本瓶颈**（核查云端 `v57` G1–G7 共 1,792 局与 107 条精选池，`docs/RESHADOW_V8_EVIDENCE_20261212.md:9-68`）：
  - 329 个精确匹配虫妖局中，121 局见过 0 费，55 局虫与单张 0 费同手，**`0 / 329` 局虫与两张 0 费同时在手**；107 条精选池里 12 条虫妖胜局旧留零代理触发 `0 / 12`；唯一 20 血斩杀依赖上回合遗留随从场攻（9+5+2），非纯手牌组织。
  - **工程与范式双重瓶颈**：`WorldlineMiner` 存在对手配对索引偏差（每套牌仅固定遇 2 个对手且绑定先后手）及重放失配误计；单回合最多扩 12 步容不下 15 步级虫妖完整斩杀链；**更根本的是前向搜索 + 短视叶子价值头在后续策略尚未学会兑现时，会诚实判定“现在留牌亏节奏必输”，直接淘汰一切早期准备动作**——这成为转向 V8 的直接导火索。

---

### 9. V5.4（及 v55 / v56 / v57 说明）

- **存在形态**：**项目中不存在独立的 V5.4 架构**（全工作区搜索 `V5.4` 命中为 0）。`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:8` 明确澄清：`v54`–`v57` 只是同一 **V5.3 架构**下连续调整训练配方的 4 份云端脚本名：
  - `run_v54_worldline_pol25.sh`（配合 `publish_v54_miner/`）：与 `run_v53_upgrade.sh` 完全共享 `bin_v53_upgrade/DeckSearch` 与 `192d/6H/6L/K1` 架构，从 `v53` G10 热启动，首次接入 25% 离线世界线精选池（`--elite-fraction 0.25 --elite-policy-only`）。
  - `run_v55_deeppcr12.sh`：提高深搜预算至 PCR 12 并试跑价值惊喜度加权（0.35）。
  - `run_v56_calval_sil15.sh`：关闭惊喜度加权，开启 SIL（0.15）。
  - `run_v57_horizon2.sh`：在 V5.3 架构上打开 `--max-search-turns 2` 跨两回合展开。

---

### 10. V6（本地研究分支：V6-A / V6-B / V6-C，已废弃）

- **存在形态**：**仅设计/交接文档 + 隔离实验脚本与临时工程**（未合入现役主线，无独立长期目录）。
- **定位与出处**：`docs/RESHADOW_V6_LOCAL_DESIGN_20261209.md`、`docs/V6_TONIGHT_HANDOFF_20261209.md`、`docs/V6A_PUBLIC_TRANSITIONS_20261209.md`、`docs/V6A_ROUND_CARRY_20261209.md`、`docs/DOT_TRAINING_RESEARCH_20261209.md:74-120`、`tools/reshadow_omega/run_v6_research.py`、`v6a_*.py`、`v6_c_*.py`。
- **相对前代解决的问题**：摆脱旧 V5 Peak 反复回退与教师标签依赖，从零随机权重探索“动作动力学 + 整回合前瞻 + 同根反事实对比”的三段式自进化闭环。
- **核心架构**：极小本地 CPU 原型（`d_model=32, n_heads=4, n_layers=1`），构造严格保守可见投影（将己方与对手剩余牌库袋全部置零，防未排序多重集泄露），拆为三组件：
  - **V6-A（动作后果预测头）**：冻结主干，仅训辅助头预测单步后 4 维标量差分 + 持久手牌槽变形；
  - **V6-B（整回合多路线搜索 + 回退 B4）**：在采样世界展开多条整回合路线至回合末/终局，菜单变化时退回统一策略；
  - **V6-C（反事实偏好学习）**：在同一自主根、同合法目录、同续局种子下比较基线与替代路线，仅当两次续局核验均不变差且至少一次变好时才更新策略输出头。
- **实测结果与废弃原因**：
  - V6-A 跑通两轮（logits 误差 `2.68e-7`）；
  - V6-B 在 64 个自然根（128 对）上等预算仅 `+1.56 pp`（95% CI `[-3.125, +6.25]` 跨零，未过 +5 pp 门槛）；
  - **V6-C 首轮 14 根仅产 2 个有效训练根，第二/三轮严格为 `0`**，A+C 组合对随机初代零搜索仅打成 `8:8`。
  - **结论**：整回合搜索在弱价值头下昂贵无净胜；**反事实重打整局被后续抽牌噪声淹没导致有效样本极度稀疏**。2026-12-10 决定废弃 V6 分支，仅把 **V6-A（动作后果自监督）** 思想移植并入 V5 主干。

---

### 11. V7（后见多回合目标提取 + 两段技能拼接，从未实跑）

- **存在形态**：**仅评估原型代码与零权重挂接点**（项目负责人明确确认设计评估后未采用，从未实跑，五份云端脚本均设 `--v7-her-weight 0.0`）。
- **定位与出处**：`tools/decksearch/Omega/V7GoalStitchExperiment.cs:1-893`、`tools/reshadow_omega/v7_her_goals.py:1-140`、`tools/reshadow_omega/omega_core.py:758-849`、`docs/RESHADOW_AI_ARCHITECTURE_AND_TRAINING_REPORT_20261212.md:8,182,225`、`docs/RESHADOW_V8_ARCHITECTURE_20261212.md:43`。
- **设计构想**：
  - `v7_her_goals.py` 从连续 `.otraj` 轨迹（跨度 ≤12 步 / 3 回合）事后抽取 8 维通用状态差分目标 `goal_scalars[8]`（掉血、回血、清场、囤 `<=1PP` 牌净增等）及新生成卡牌索引；在 `ReshadowOmegaModel` 挂载目标条件策略与可达性头。
  - `V7GoalStitchExperiment.cs` 离线统计通用 `SkillLibrary`（造卡可达率 + 用卡解场/打脸/回血达成率），在造物鱼局面对比普通 Gumbel、单步目标 `g1` 与两段拼接 `g1 → g2`。
- **放弃原因**：HER 与技能拼接**本质上依赖“历史轨迹里已经发生过子目标事件”**；当高阶组合技（如虫妖双零费同手）在现有自博弈里接近 0 发生率时，事后拼接无法从无到有发明新路线，因此在设计评估阶段直接弃用，转向 V8。

---

### 12. V8（含 V8.1 与持续云端实验线 E01–E491）

- **存在形态**：**完整物理隔离的新代码库**（C# `tools/decksearch/V8/` 共 50 个文件 + Python `tools/reshadow_v8/` 含核心包及 `ops/` 下约 200 个实验脚本）+ 全套设计/四轮验收/持续实验日志 + 本地/云端归档产物。
- **定位与出处**：`docs/RESHADOW_V8_ARCHITECTURE_20261212.md`、`docs/RESHADOW_V8_ULTRA_IMPLEMENTATION_20261212.md`、`docs/RESHADOW_V8_PERSISTENT_HANDOFF_20261212.md`、`docs/RESHADOW_V8_PERSISTENT_LOG.md`、`tools/reshadow_v8/model.py`、`schema.py`、`losses.py`、`ops/suffix_event.py`。
- **相对前代解决的问题**：突破 V5.3 前向短视淘汰与 V7 依赖历史偶发样本的死结，尝试直接从引擎规则读写依赖出发，由双方终局判定反向合成可执行条件策略图，并在同未来配对终局对比下零人工示范地验证早期准备动作。
- **核心设计（理论蓝图，V8 / V8.1）**：
  - **统一数据结构 `PolicyGraph P`**：6 类节点（`root, action_step, observation_branch, loop_unroll, abort_fallback, terminal_goal`）、守卫（`guards`）、4 类偏序边（含 `cross_turn_preserve`）与实体版本绑定。
  - **输入与隔离（`schema.py:49-98`）**：严格递归拦截隐藏信息（`FORBIDDEN_HIDDEN_KEYS`）；彻底禁止 `CardId` 查表，全部规则语义由 `V8RuleCompiler` 编译至 **`RULE_OP_FEAT_DIM = 32`**（11 个标量 + 21 个 0/1 `EFFECT_CHANNELS` 通道）；`ENTITY_FEAT_DIM = 52`、`GLOBAL_STATE_DIM = 16`、`LEGAL_ACTION_FEAT_DIM = 172`。
  - **网络主干（`model.py:40-50`）**：面向 8 GB 显存预算的轻量共享关系 Transformer（`d_model = 192, n_heads = 6, ff_mult = 3`）：2 层 `RuleEncoder` + 4 层 `StateEncoder`（含 `GRUCell` 跨决策记忆）+ 2 层 `PlanDecoder` + 独立 `SelectorHead`（仅用 `natural_paired` 终局差训练）与 `ExecutorHead`（等价动作集对数概率损失）。
  - **反向符号合成**：`V8RuleCompiler + V8ConstraintSolver + V8RouteSynthesis` 支持 1–3 次循环展开与整数费用/场位约束，冷启动即可无样本提出跨回合准备候选（并在早期 E99 #5603 探索样例中验证双零费留两回合接破魔虫 20 血斩杀链路可达）。
- **实际云端演化轨迹（E28 → E260 → E491）与偏离现状**：
  1. **早期纯自博弈主线（E28 → E69 G90 → E260）**：实际运行时冻结了 `PlanDecoder`、`SelectorHead`、`StateEncoder` 与 `GRU`，仅靠 `public_actions` + `PublicInteraction` 菜单残差跑自然 PPO 自博弈（E42 G49 vs G17 `62.69%`，E67 vs G49 `52.87%`，经滚动教学演化至 `E241/E258/E260` 裸网底座）。
  2. **在线搜索与规划外挂线（收益显著）**：在 E260 底座上逐层叠加 C# 推演/条件续接/跨回合搜索：E287 规划（`+5.52pp`）→ E346 R50 终局搜索（`+2.81pp`）→ E389 R61 条件续接（`+1.85pp`）→ E393 R62（`+2.55pp`）→ E396 R65 可修订规划（`+2.16pp`）→ E466 R105 三回合后备（`+1.15pp`）→ **E487 R130 终局陪审盲测（`+1.16pp`，4,704 对净 +54.5，代价 88.5 万次推演查询）**。
  3. **裸网补丁与单步反事实探针线（E300–E491，严重撞墙）**：
     - E300 G020 直接微调主干蒸馏规划器失败（1,568 对直出 `-30.5`、带规划 `-34.5`）后，**`E241/E258` 主干被长期冻结**。
     - 后续 200+ 实验反复在冻结底座上外挂极小 MLP（如 `E480` 仅 3 个 `d=128` 2 层 MLP 覆盖器，见 `suffix_event.py:16-28`）并做单步/四格反事实扰动（E419 `-153.5`、E451a `-79/-99`、E459 `-329.5`、E479a `-62`、E486 `-179.5`）。
     - 截至 2026-12-14 最新结果：唯一通过独立盲测晋升的裸网增量是 **E483（E260 + E480，9,408 对净 +41 分 = +0.44pp，且 100% 限于同回合后段，T4 及以前改招为 0）**，已由 E491 导出为 `policy.ts`（16.57 MB）；最新的跨回合提前准备头 **E488（`qualified: false`）/ E489（+11/4352 跨零）** 仍未过线。虫妖囤零满血斩、增幅法十费换库超越满血斩与造物鱼主动跨轮留卖均未稳定达成。

---

## 三、核心技术演进脉络与跨代反思

```text
[早期启发式 DeckPlaybook + 均匀束搜索]
   │  缺神经约束，退化为按费拍怪
   ▼
[V1 (48×30 · 8维动作 · 192d/4L · 2.31M · 离线 BC→DAgger→Gumbel)]
   │  突破：SymbolicAstEncoder 零样本 + 战争迷雾隔离
   │  瓶颈：8 维动作缺算术；离线过拟合；>64 动作截断
   ▼
[V2 / V2.1 (48×30 · 20维动作后果 · 在线 PPO + 特权 Critic + Muon/EMA)]
   │  突破：确定性动作算术 + 在线自博弈闭环 (裸网 76.34%)
   │  瓶颈：>64 分页割裂；缺公开历史与 ExArea；离散特征线性畸变
   ▼
[V3.1–3.3 (64×40 · 动态 K×20 · 8 槽公开历史 + Tree-Aware AST + AdaLN)]
   │  突破：动态 K 全量动作交互 + 短程公开历史 + 树感知 AST
   │  瓶颈：缺墓地与融合多素材掩码；特权 Critic 混池稀释
   ▼
[V4 / V4.1 (64×56 · 动态 K×28 · 3×22bit 融合掩码 + 16-Query 特权 Critic + OMSH)]
   │  突破：特征契约与工程吞吐基本成型；引入 SPO 与 GPU 异步残局重分析
   │  瓶颈：192d/4L + 单 [CLS] 容量见顶；DynamicPeak 频繁回退致局部均衡死锁
   ▼
[V5 → V5.1 → V5.2 → V5.3 (256d/6L 或 192d/6L · 3-Token 读出 · OTRAJ010)]
   ├─ 废弃分叉：V6-A/B/C (32d 原型；仅 A 动作后果并入 V5，B/C 噪声过大废弃)
   ├─ 废弃支线：Fighter F1–F3 (64d CPU 零搜索，容量与吞吐不足停用)
   └─ V5.3 实跑主线：PP 上限修复 + PCR 变预算 + 双时钟 + WorldlineMiner + SIL
      瓶颈：前向搜索 + 短视价值头在下游未会兑现前稳定淘汰早期留牌动作（虫妖双零同手 0/329）
   ▼
[未采用原型：V7 (HER 后见目标 + 两段技能拼接)]
   │  放弃：依赖轨迹已偶发子目标，无法零样本发明未见组合技
   ▼
[V8 / V8.1 (物理隔离新库 · 192d 关系 Transformer · 32 维规则编译 · PolicyGraph)]
      突破：冷启动反向规则合成 + 严谨信息集配对协议 + 搜索外挂线累计涨分显著（E287~E487）
      死结：① 抛弃了 V4/V5 的 Tree-Aware AST、28 维确定性动作算术与特权 Critic，退回 32 维粗规则通道；
           ② E260 后主干长期冻结，后期 E419–E490 实质上重走了 V6-C“高方差单步反事实补丁”的老路。
```

### 跨代回看最值得警醒的历史教训

1. **V8 在“概念范式”上超越了 V5.3，但在“神经表征与训练闭环”上反而大幅倒退回 V1/V6 时代**：
   - Omega V4/V5 已经把输入表征打磨到 `64 × 56`（含墓地、8 槽历史、对手 PP/超进化）+ `28` 维确定性动作算术 + `3×22bit` 多素材掩码 + **Deep Tree-Aware AST** + **16-Query 特权 Critic** + **6L 256d (10.8M)**；
   - V8 重起炉灶时为严格零 `CardId` 与 8 GB 显存妥协，退回了 `192d`、`32` 维粗糙 0/1 规则通道、无特权 Critic、无确定性动作算术；且实际主线还冻死了 `PlanDecoder`/`StateEncoder`/`GRU`。
2. **V8 后期（E419–E490）在无意间重演了 V6-C 的失败规律**：
   - V6-C 在 2026-12-09 已经证明：在弱/冻结策略上做“单步反事实改招 → 靠后续自由终局胜负（±1）反推信号”，会被后续数十步发牌与对手随机性彻底淹没（样本极稀或严重过拟合）。V8 后期围绕冻结的 E260 做了上百轮单步/四格反事实扰动 + 小 MLP 覆盖头（直到 E488 仅 50–100 步就过拟合），撞的是同一堵墙。
3. **未来真正合理的合流方向（Omega V5 底座能力 × V8 符号/配对思想）**：
   - 保留 V8 的**严格信息集配对验收协议 + 规则反向合成/条件规划搜索作为强老师**；
   - 找回并升级 V4/V5 已经验证有效的**高保真结构化表征（Tree-Aware AST / 精细规则子图、完整历史与公开状态、特权 Critic / 低方差价值头 $V(I)$）**，在统一大容量主干上做**搜索反哺主干的端到端全盘策略+价值迭代**，彻底告别在冻结旧底座上打微型补丁。
