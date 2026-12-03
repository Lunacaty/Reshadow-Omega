# 226 · Reshadow-Omega V2 全面升级施工方案

> 目标：在抛弃旧模型权重沉没成本的前提下，将 [221](file:///e:/text/reshadow/docs/221-ReshadowOmega-演化吞吐性能报告.md)、[222](file:///e:/text/reshadow/docs/222-AlphaDefect调研与ReshadowOmega可借鉴技术报告.md)、[223](file:///e:/text/reshadow/docs/223-Omega挑战者代码施工规格.md)、[224](file:///e:/text/reshadow/docs/224-竞技AI方案与Omega对照.md)、[225](file:///e:/text/reshadow/docs/225-竞技AI工程方案.md) 以及源码审计中识别出的 19 项核心升级一次性融合落地，并经由全量 C# / Python 契约测试与本地 RTX 4060 端到端冒烟验证。

---

## 1. 升级总览与模块落点

| 编号 | 升级项 | 主要落点文件 |
|---|---|---|
| 1 | 动作特征扩至 20 维（引擎预计算确定性后果：交换击杀/存活、破守护/破膜、剩余PP、明牌斩杀、反杀风险、抽牌/进化/Buff 净变化） | `OmegaEncoder.cs`, `omega_core.py`, `OmegaInference.cs`, `OmegaTrajectoryShards.cs` |
| 2 | 动作间自注意力层（1 层 Legal-Action Set Attention） | `omega_core.py` |
| 3 | 现代化主干（RMSNorm + SwiGLU FFN + Attention QK-Norm，支持 v2 配置 `d=256, L=6` 及轻量测试档） | `omega_core.py`, `OmegaInference.cs` |
| 4 | 多头查询注意力池化卡组编码器 `DeckEncoder`（编码原始构筑 + 剩余牌库） | `omega_core.py`, `OmegaEncoder.cs` |
| 5 | 语义化 `OpponentBeliefNet` v2（AST 嵌入加权池化 + 全局局势上下文，支持零样本新卡推断） | `omega_core.py` |
| 6 | 不对称特权信息 Critic（`PrivilegedValueHead`，仅训练期消费真实暗手/牌库） | `omega_core.py`, `train_omega.py`, `train_policy_ppo.py` |
| 7 | 辅助目标增强（KataGo 4 维 + Two-Hot / HL-Gauss 预期血差与残局回合分布） | `omega_core.py`, `train_omega.py`, `train_policy_ppo.py` |
| 8 | 新一代变长在线轨迹格式 `OTRAJ004`（记录真实 `chosen_local`、`old_logp`、`old_v`、全量合法动作数、阶段标签与特权真值） | `OmegaTrajectoryShards.cs`, `training_columns.py`, `train_policy_ppo.py` |
| 9 | 纯在线 PPO + R-NaD EMA KL 磁体正则（GAE、Value Clipping、严格隔离教师行） | `tools/reshadow_omega/train_policy_ppo.py` |
| 10 | 中后期焦灼局断点重采样 + 可学习度加权 $[\hat{p}(1-\hat{p})]^3$ | `OmegaSelfPlayWork.cs`, `train_omega.py`, `train_policy_ppo.py` |
| 11 | 训练工艺三件套：Muon + AdamW 混合优化器、EMA（`0.995–0.999`）、跨代快照池集成蒸馏 | `tools/reshadow_omega/omega_optim.py`, `train_omega.py`, `train_policy_ppo.py`, `distill_snapshot_pool.py` |
| 12 | PFSP 优先虚拟自博弈对手池 + 流式低 Epoch 训练 | `tools/reshadow_omega/pfsp_league.py`, `train_policy_ppo.py` |
| 13 | S0 动作目录三层审计（kernel/expanded/offered）+ 分页原始 logits 解除 64 槽上限 | `OmegaEncoder.cs`, `OmegaInference.cs`, `OmegaActionAudit.cs`, `omega_core.py` |
| 14 | S1 共享观测历史树 `OmegaHistoryPilot` + `--omega-challenge-study` 统一研究命令 | `OmegaHistoryPilot.cs`, `OmegaChallengeStudy.cs`, `Program.cs` |
| 15 | 搜索期同回合置换缓存（Transposition Cache） | `OmegaHistoryPilot.cs`, `OmegaSelfPlayWork.cs` |
| 16 | 树内多叶批量请求（Virtual-Loss Batched Leaves）+ 异步流水线 IPC | `OmegaHistoryPilot.cs`, `OmegaInference.cs`, `omega_core.py` |
| 17 | S3 共享种子 `(experiment_id, foe, replicate)` 母子配对复赛 + 2–4 张多卡联动包替换 | `OmegaPairEvaluation.cs`, `OmegaDeckEditStudy.cs` |
| 18 | S2 泛化驾驶差 `skill_gap`（G1–G4 未见体系评估框架） | `OmegaChallengeStudy.cs`, `tools/reshadow_omega/eval_skill_gap.py` |
| 19 | S4 动态多轮 7-忠诚 + 1-流动生态模拟（滞后/惯性/换职成本）+ `AnalyzePrefix` 策略路线 DAG（`--omega-route-study`） | `OmegaPopulationStudy.cs`, `OmegaRouteAnalysis.cs`, `Program.cs` |

---

## 2. 关键契约与兼容性策略

- **二进制协议与权重版本**：
  - 守护进程推理协议支持双版本：`0x4F4D4732` (`OMG2` 旧 8 维动作) 与 `0x4F4D4733` (`OMG3` v2 20 维动作 + 可选分页原始 logits 模式 + 多叶批量协议)，确保旧测试不崩、新引擎全速运行。
  - 模型权重 `.pt` / `.rnet` 标注 `arch_version = 2`（RMSNorm + SwiGLU + QK-Norm + Action Self-Attention + DeckEncoder + Semantic Belief v2 + Privileged Critic + HL-Gauss Aux）；`NativeSimdInferencer` 同步支持 v2 推理与导出校验。
  - 轨迹分片新增 `OTRAJ004`（保留 `OTRAJ003` 读取兼容以便既有单元测试全部通过），在线 PPO 仅消费 `OTRAJ004` 中的真实在线决策行。

---

## 3. 验证清单（对应 223 §10 + V2 扩展）

1. `dotnet build`（Release）零错误通过；
2. `DeckSearch --omega-contract-test` 全量契约测试通过；
3. 新增 V2 单元测试：
   - 动作 20 维确定性后果与 64/65 边界分页 logits 一致性；
   - `omega_core.py` V2 主干 / Action Self-Attention / DeckEncoder / Semantic Belief / Privileged Critic / HL-Gauss 前向与梯度；
   - Muon + AdamW、EMA、快照池蒸馏、PFSP 对手池与 `train_policy_ppo.py`（含 `OTRAJ004` 读写指纹与非在线行隔离）；
   - `OmegaHistoryPilot` 隐藏信息等价性、同回合置换缓存与多叶批量评估；
   - S3 共享种子母子配对与多卡联动包、S4 动态生态质量守恒与 `AnalyzePrefix` 路线 DAG；
4. 本地 RTX 4060 端到端冒烟验证（`OMG3` CUDA daemon + `OmegaHistoryPilot` + `OTRAJ004` 采集 + `train_policy_ppo.py` + 快照池蒸馏）。
