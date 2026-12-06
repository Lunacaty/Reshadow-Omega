# 261 · Reshadow-Omega 强化学习系统多维度审阅评分与满分方案

> 审阅基准：Omega V5（6L 256d / 8 heads，`RNETv220`，`OTRAJ008/009`）当前主干代码。
> 审阅原则：不考虑旧权重与旧契约兼容；聚焦**训练效果、样本效率、吞吐速率与拖累训练的真实 BUG**；拒绝校验/档案/历史审计等训练成功后才重要的臃肿设计，明确取舍边界。

---

## 一、多维度评分总览

| 维度 | 当前评分 | 权重 | 核心现状与主要扣分项 |
|---|---:|---:|---|
| 1. 表征编码与战争迷雾隔离 | **7.5 / 10** | 15% | V5 补齐了活跃方、敌方可用 PP 与已知暗手攻血费，但存在 `foe.FuseMaterial` 迷雾泄露、C# SIMD `viewer_active` 超进化对齐 BUG、`FusedSnapshots` 训练/搜索分布错配、`DamageCap`/免疫特征缺失及 `SelectMode` 坍缩 |
| 2. 神经网络架构与优化器 | **8.0 / 10** | 15% | 3-Token 读出、每层独立关系偏置、双层双向 `ActionSetBlock` 与 V5 8 源梯度稳定设计扎实；扣分于 `Muon` 宽矩阵过缩放（1.41×–2.45×）、`ModelEma` `0*NaN` 毒化风险、`wdl_deck_dropout` 穿透、BF16 策略 logit 量化与 `compact_slots` 不一致 |
| 3. RL 与课程学习算法逻辑 | **7.0 / 10** | 20% | 非对称特权 Critic + SPO/PPO + R-NaD 框架先进；但 `actor_stopped` 竟把共享主干 LR 弹回 `1.0` 无磁体裸奔、晋升回滚失效/反升 LR、`total_planned_steps` 误算离策略行、纯蒙特卡洛终局价值默认方差过高、课程特权 Critic 梯度泄露进公共主干 |
| 4. 搜索算法与信念推理 | **7.0 / 10** | 15% | 双向 PUCT + 32 粒子过滤 + Gumbel Sequential-Halving 方向正确；但 `OmegaHistoryPilot` 波次循环内串行 `await` 与默认 14–16 步叶展开彻底破坏批推理吞吐、`GumbelSearchPilot` 同步阻塞/重复探测克隆/硬编码种子 `77`、两套搜索对换牌/抉择解码协议割裂 |
| 5. 端到端训练与推理吞吐 | **6.5 / 10** | 15% | CUDA Graph + OMSH + 列缓存基础好，但存在大量细碎性能杀手：CUDA Graph 内 34 次无用 RMSNorm cast、每次命中 12 次 D2D padding、CPU 14 遍 AoS 扫描、每轮冷启子进程、Exploiter 在 CPU 跑 Transformer 拖死冲刺、配对对局短局等长局、`poolLock` 争用、单线程 mmap 随机页缺页 |
| 6. 联赛、蒸馏与样本复用 | **7.0 / 10** | 10% | PFSP + Exploiter + 快照蒸馏 + 搜索重分析拼图完整；但 PFSP 衰减因子反向打压冷门强敌、快照蒸馏 63.8% 权重拉回旧弱策略 + FP16 截断暗知识尾概率、昂贵搜索重分析用完一轮即丢、50% 离策略局有效价值/信念样本全扔 |
| 7. 代码精简度与开训就绪度 | **7.5 / 10** | 10% | 删掉 V1–V4 兼容分支后清爽很多，但各训练器超参比例（`lr_muon/lr_adam` 从 3.5 到 13.3）与标志位（`wideSimdReplay`）仍不统一，存在死参数（`--kl-lr-target`）与未接入的 `criticWarmup` 桩 |
| **综合加权总分** | **72.3 / 100** | **100%** | **骨架已达一线自研卡牌 RL 水准，但上述 P0/P1 逻辑 BUG 与吞吐瓶颈若不先拔除，会直接拉低棋力上限并拖慢 2×–4× 迭代速度** |

---

## 二、各维度满分方案（精确到文件与行号）

### 维度 1：表征编码与战争迷雾隔离（7.5 → 10.0）

#### 1.1 [P0] 根除 `OpponentRosterBelief` 读取隐藏 `foe.FuseMaterial` 的战争迷雾泄露
- **位置**：`tools/decksearch/Omega/OpponentRosterBelief.cs:136`（对照 `game/src/KernelV3/Battle/BattleState.Clone.cs:187-200`）
- **根因**：`foreach (var e in foe.FuseMaterial) AddReveal(e);`（系 257 号文档误以为融合素材公开而引入）直接读取对手面朝下融合素材的真实 `CardId` 并计入 `reveals`。内核 `BattleState.Clone.cs:199` 明确规定「融合素材始终来自手牌暗牌，绝不可保留真实隐藏素材」，该行导致搜索和实战贝叶斯后验（`OverrideDeckPosterior`）偷看暗牌。
- **方案**：直接删除第 136 行（仅在未来规则明确标 `e.IsRevealed == true` 时才可计入），并加注释防止后续再次误加。

#### 1.2 [P0] 修复 C# `NativeSimdInferencer` 忽略 `viewer_active` 的超进化无敌对齐 BUG
- **位置**：`tools/decksearch/Omega/OmegaInference.cs:1286`（对照 `tools/reshadow_omega/omega_core.py:888-890`）
- **根因**：Python V5 已按 `viewer_active = feats[:, 1, 31] > 0.5` 判定超进化己方回合交战免疫，而 C# 仍硬编码 `source[11] > .5f && source[1] > 0f`，在敌方回合挂起抉择或敌方视角估值时算出完全相反的实体关系键。
- **方案**：在 `EncodeEntityRelations` 循环外读取 `bool viewerActive = features[width + 31] > 0.5f;`，按 `bool isActiveOwner = viewerActive ? source[1] > 0f : source[1] < 0f;` 计算 `sourceProtected`。

#### 1.3 [P1] 修复 `FusedSnapshotsThisMatch.Count` 训练/搜索分布错配与 `WriteCemeterySummary` 墓地池错位
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:1482`、`1533-1561`
- **根因**：
  1. `BattleState.Clone.cs:200` 在决定化克隆时清空 `foe.FusedSnapshotsThisMatch`，导致实战轨迹中 `feats[o1 + 30]` 非零，而搜索树中恒为 `0`。
  2. `WriteCemeterySummary` 扫描 `player.Cemetery`（含弃牌与爆牌），而真正的唤灵池（Reanimate）是 `player.DestroyedThisMatch`。
- **方案**：
  1. 在引擎或公开计数中保留公开标量融合次数（不被 `StripOpponentHiddenFuseMaterials` 清空）并写入 `feats[o1 + 30]`。
  2. `WriteCemeterySummary` 改为遍历 `player.DestroyedThisMatch`（过滤 `Follower` 并取 `BaseCardId > 0 ? BaseCardId : CardId`），与上方唤灵桶口径完全一致。

#### 1.4 [P1] 补齐战斗特征 `DamageCap`/免疫与 `SelectMode` 区分度、敌方暗置 ExArea 计数
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:272-309`、`523-576`、`896-972`、`1163-1301`、`1667-1673`
- **具体方案**：
  1. **伤害上限与免疫**：在 `Attack` 的 `kills/survives/statDelta`、`SelectMode` 法术伤害清场以及双端 `entity_relation` 中加入 `DamageCapKeyword` 截断；`statDelta` 补齐 `sImmune` 与 `tBarrier || tImmune`；`EvaluateFaceThreat` 保持 `WardLife` 为真实血量（去掉 `+2` 魔法数，绝不加 `999` 污染特征），改用独立布尔量 `HasCombatImmuneWard` 仅门控纯场面战斗过墙斩杀判定并考虑 `foeLeaderBarrier`。
  2. **进化增益**：`Evolve`/`SuperEvolve` 伤害增益乘以 `RemainingFaceAttacks(subj)`，并尊重 `CombatDamageByLifeKeyword`。
  3. **`SelectMode` 区分度**：在 `AnalyzeModeBranch` 中补齐抽牌/衍生 Token 身材/具体关键词（守护 vs 疾驰）/纹章/攻血分别加减的编码，并为无法区分的分支注入 mode 索引特征，杜绝策略 logit 均匀坍缩。
  4. **暗置 `foe.ExArea`**：在 Token 1 空闲槽位写入 `foe.ExArea.Count / 5f`（零新增实体槽位开销）。

#### 1.5 [P1] 修复战术演练 `CollectGenericTacticalDrillsWorker` 过期追踪器与计数器大小写 BUG
- **位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs:1672`、`1742-1759`、`1834`
- **方案**：`kind == 0` 重建 `state/runner` 后重新实例化 `drillTracker` 并调用 `RecordPreMulliganHand(state)`；第 1834 行 `Counter("X")` 改为小写 `Counter("x")`，与 `OmegaEncoder.cs:135` 一致。

---

### 维度 2：神经网络架构与优化器（8.0 → 10.0）

#### 2.1 [P0] 修正 `Muon.step` 宽矩阵缩放公式（消除 1.41×–2.45× 激活步长过缩放）
- **位置**：`tools/reshadow_omega/omega_optim.py:118`、`172-196`
- **根因**：正交矩阵 $Q \in \mathbb{R}^{d_{\text{out}} \times d_{\text{in}}}$ 满足 $\|Q\|_F = \sqrt{\min(d_{\text{out}}, d_{\text{in}})}$，作用于单位 RMS 激活 $x$ 时输出 RMS 为 $\sqrt{\min(d_{\text{out}}, d_{\text{in}}) / d_{\text{out}}}$。260 号文档建议对齐逐元素权重 RMS（Moonlight `0.2 * max(m,n)**0.5`），但当前落地代码第 118 行写成了对称比值 `(max / min) ** 0.5`，把所有宽矩阵（`ffn_down` `[256,672]`、`ctx_proj/wdl_hid` `[256,768]`、`deck_pool.out_proj` `[256,1024]`、`hl_gauss_head.0/aux_head.0` `[128,768]`）的激活步长放大了 **1.41×–2.45×**（连 `128×768` 的权重 RMS 也比方阵高 1.41×）。
- **方案（二选一锁定，后续不再来回改）**：
  1. **推荐（Spectral $\mu$P，零重调 `lr_muon`）**：第 118 行恢复为标准 `scale = max(1.0, height / float(cols)) ** 0.5`；或若坚持 Moonlight 逐权重对齐，应严格写为 `scale = 0.2 * max(height, cols) ** 0.5` 并同步将 `lr_muon` 对齐 `lr_adam`。
  2. 将 `aux_head.0`、`hl_gauss_head.0` 归入 `is_emb_or_head` 走 AdamW，避免小辅助头混入 Muon 批量正交化。

#### 2.2 [P0] 修复 `ModelEma.update` 的 IEEE-754 `0.0 * NaN = NaN` 影子毒化风险
- **位置**：`tools/reshadow_omega/omega_optim.py:294`、`311-312`
- **根因**：跳过非有限步传入 `valid = tensor(0.0)` 时，`_foreach_lerp_` 计算 `shadow + 0.0 * (src - shadow)`，若 `src` 含 `NaN` 则永久污染整套 EMA 影子权重；且 `self.num_updates += 1` 无条件递增。
- **方案**：在 `valid` 为张量时用 `torch.where(valid_bool, shadow.lerp(src, 1.0 - d), shadow)`（或先 `torch.nan_to_num`）替代直接 `_foreach_lerp_`，并将 `num_updates` 改为仅在有效步递增。

#### 2.3 [P1] 修复 `wdl_deck_dropout` 被 6 层注意力穿透与 `compact_slots` 输出不一致
- **位置**：`tools/reshadow_omega/omega_core.py:1000-1004`、`1046-1091`、`1804-1817`
- **方案**：
  1. `wdl_deck_dropout` 若要真正阻止 WDL 头靠牌库捷径偷懒，应在进入主干前按概率对 `my_deck_vec` 施加 dropout（或只对 `x[:, 0..1]` 屏蔽对 `x[:, 2]` 的 key 注意力）；若只做读出层正则，至少补齐 `1 / (1 - p)` 反向缩放。
  2. 统一 `encode_state` 推理期槽位输出：始终从 3 轮 `project_slot_capacity` 后的 `slot_probs` 计算 `(top_prob, top_id)` 并直接在 GPU 端完成 compact 索引，彻底消除 `OMEGA_COMPACT_HIDDEN_SLOTS=0/1` 数值分叉。

#### 2.4 [P1] 消除 `score_actions` 重复关系键计算、BF16 策略 logit 量化与 `entity_relation` 非连续切片
- **位置**：`tools/reshadow_omega/omega_core.py:507-524`、`897-904`、`1083-1085`、`1193-1201`
- **方案**：
  1. 在 `score_actions` 中用 `uint8`/`int32` **单次**计算 5-bit 动作关系键（并把 `dst_pos` 改为尊重 `explicit_destination`），复用到两层 `ActionSetBlock`，消除宽动作下 2× `[B, A, A]` `int64` 显存带宽浪费。
  2. `score_actions` 的 `30.0 * torch.tanh(pol_logits.float() / 30.0)` 直接返回 FP32（不再 `.to(pol_logits.dtype)` 回 BF16），消除大 logit 区 0.125–0.25 量化噪声对 PPO `logp` 比率的干扰。
  3. `_entity_attention_bias` 改为 `permute(3, 0, 4, 1, 2)` 产出 `[L, B, H, S, S]`，让每层 `relation[li]` 严格内存连续，避免 SDPA 隐式拷贝。
  4. 顺手修复 `configure_rule_ablation`（`omega_core.py:1593`）同步刷新 `_bucket_idx_*` 缓冲区。

---

### 维度 3：RL 与课程学习算法逻辑（7.0 → 10.0）

#### 3.1 [P0] 修复 `actor_stopped` 早停后共享主干 LR 弹回 `1.0` 且无磁体 KL 裸奔的 BUG
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1798-1810`、`1859-1861`、`1882-1906`、`1953-1962`
- **根因**：259/260 号文档保留了早停后继续更新 Critic/Belief 的设计（不退回 258 的直接 `break`），但 260 在第 1860 行加上 `scale = 1.0 if (actor_stopped or id(group) in private_group_ids) else kl_lr_scale` 时未对共享主干表征 `x` 做 `detach`，导致早停触发后 `actor_scale = 0.0` 关掉了 PPO 与 R-NaD 磁体 KL，而**共享主干的 Adam/Muon LR 反而弹回 `1.0`**，让 WDL/Aux/Belief 梯度在毫无策略约束下全速冲击共享特征，使策略在早停后继续漂移；同时 `approx_kl/clip_frac` 按总 `batches` 均摊导致监控失真。
- **方案**：
  1. **保留**早停后继续更新 Critic/Belief 的机制（不退回 `break`），但在 `actor_stopped == True` 时对共享主干输出 `x` 做 `.detach()` 再送入公共 WDL/Aux/Belief/Search-Value 头（且跳过 Actor/EMA 前向），第 1860 行改为 `scale = 1.0 if id(group) in private_group_ids else kl_lr_scale`（或仅对头部参数用 `1.0`），彻底杜绝共享主干无约束漂移。
  2. 单独维护 `actor_batches` 作为 `ppo/approx_kl/clip_frac/entropy/magnet_kl` 的分母。

#### 3.2 [P0] 修复晋升回滚不衰减 `kl_lr_scale` 及下一轮反手 `×1.15` 抵消回滚的 BUG
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:701-713`；`tools/reshadow_omega/train_policy_ppo.py:2407-2411`
- **根因**：
  1. 首次筛查回滚到 `iter0` 时因 `iter0` 无 `trainer_state.pt`，`kl_lr_scale` 根本未衰减。
  2. 回滚到历史 `iter4` 时直接原地修改 `iter4` 的 `trainer_state.pt` 乘 `0.6`，却未设置 `rolled_back = True`，导致 `iter9` 启动时被 `train_policy_ppo.py:2410` 立刻乘回 `1.15`。
- **方案**：在 `run_v2_ppo_sprint.py` 维护冲刺级 `sprint_kl_lr_scale`，回滚时显式写入新文件（带 `rolled_back: True`）并在 manifest 中支持 `klLrScale` 覆盖字段。

#### 3.3 [P0] 修复 `train_omega.py` 特权 Critic 梯度泄露进公共主干与死参数 `--kl-lr-target`
- **位置**：`tools/reshadow_omega/train_omega.py:794`、`521/541/1129`
- **根因**：第 794 行调用 `compute_privileged_wdl(..., context=critic)` 未传 `detach_public=True`（默认 `False`），把对手暗手/牌库特权梯度按 `0.1×` 直接反传进公共编码器 `context.state_sum`；而 `--kl-lr-target` / `ema_rnad_kl` 分配了显存和检查点字段却从未参与任何计算。
- **方案**：第 794 行补上 `detach_public=True`；清理死参数 `--kl-lr-target`（或按 `ema_rnad_kl` 真正接入 R-NaD LR 刹车）。

#### 3.4 [P1] 修复 `total_planned_steps` 误算离策略行 & 完善 `ema_td`（早期仍默认 `terminal`）与 `criticWarmup`
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:2484-2487`、`2036-2085`；`run_v2_ppo_sprint.py:225`
- **方案**：
  1. `train_row_count` 改为 `(t["outcome_valid"].bool() & t["is_online"].bool()).sum()`，修复 warmup 偏长 2× 与 cosine 退火不到底的问题。
  2. **尊重 259 号文档的早期无偏原则**：训练初期 Critic 尚未校准前继续保持 `--value-target-mode terminal` 为默认；同时修复 `compute_ema_td_lambda_wdl` 中终局 `one_hot` 缺失 label smoothing 的问题，并支持公共 WDL 从低方差 `priv_probs[next_head]` 自举（$E[V_{\text{priv}}(s_{t+1}, h) \mid o_t] = V_{\text{pub}}(o_t)$ 无偏且方差更低），待 Critic EV 稳定后（如 `> 0.35`）再切换 `ema_td`。
  3. 真正接通 `criticWarmup`（在 Stage 5→Stage 6 切换的第 1 轮或特权 Critic EV 跌破阈值时先跑 1 轮 Critic-only 预热，避免冷启动分布漂移毒化首轮 GAE）。
  4. 冲刺默认开启轻量原子回滚（如 `--rollback-max-val-kl 0.15` + `validationFraction=0.08`），避免坏更新白烧 3 轮算力等 `promotion_every=4` 才兜底。

#### 3.5 [P1] 统一全管线 `lr_muon / lr_adam` 比例并修复 `train_exploiter.py` 配置错位
- **位置**：`train_omega.py:400`、`run_v2_ppo_sprint.py:570-571`、`train_policy_ppo.py:2372-2373`、`distill_snapshot_pool.py:379`、`train_exploiter.py:36-37, 229, 254-261`
- **方案**：全栈统一 `lr_muon / lr_adam = 3.5–5.0`；`train_exploiter.py` 修正 `wideSimdReplay = False`（避免 CUDA 训练时 `deepcopy(model).cpu()` 慢路径），并在 `--actor-backend cuda` 时给 `post_eval` 传入 CUDA 配置。

---

### 维度 4：搜索算法与信念推理（7.0 → 10.0）

#### 4.1 [P0] 重构 `OmegaHistoryPilot` 波次循环：消除波内串行 `await` 与按预算分档控制叶尾展开
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:35`、`434-652`、`994-995`；`OmegaSearchReanalysis.cs:65-68`
- **根因**：
  1. `for (int w = 0; w < waveSize; w++)` 内第 497/520 行对挂起抉择做 `batch=1` 串行 `SettleChoicesGreedyAsync`，第 562 行对敌方未见手牌做 `batch=1` 串行 `EvaluatePaginatedAsync`，直接把 GPU 批推理打成串行。
  2. 258 号文档为解决低预算（`N<=32`）半回合截断引入了 `CompleteOwnTurnTailsAsync` + `CompleteEnemyTailsAsync`（`_fastLeafEval=false`），但在高预算多回合搜索与重分析（`N=64, maxSearchTurns=1`）下，每个叶节点仍无差别跑 14–16 次串行 GPU 尾模拟，拖慢 5×–8×；且 `maxSearchTurns: 1` 悄悄把 `maxSearchDepth: 8` 覆盖为 24。
  3. `CompleteEnemyTailsAsync:994-995` 多做了一次分页+合并拷贝。
- **方案（兼顾 258 视野补全与 260 吞吐诉求，不来回删代码）**：
  1. 将波次推进改为**锁步前沿（lockstep frontier）**：把同波次所有遇到 `PendingChoice` 或 `NeedsActionPriors` 的模拟聚合成一次 `EvaluateBatchAsync(..., OmegaOutput.Policy)`（无任何精度折损）。
  2. **按预算分档控制叶尾展开**：高预算多回合搜索与 `OmegaSearchReanalysis`（`N >= 64, maxSearchTurns >= 1`）默认 `_fastLeafEval = true`（叶节点直读价值头，靠树本身展开己方回合与敌方反打，省下 5×–8× GPU 往返）；低预算浅搜索（`N <= 32`）保留 258 的轻量尾补全（己方收尾 + 上限 4–6 步敌方响应）。
  3. `CompleteEnemyTailsAsync` 改用 `EncodeFullMainPhase` 直出；尊重 `Math.Min(_maxSearchDepth, 24)`。

#### 4.2 [P1] 修复 `GumbelSearchPilot` 同步阻塞、双倍探测克隆、硬编码种子 `77` 与不完整斩杀哈希
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:1137-1142`、`1252`、`1265`、`1343-1350`、`1603`、`2294-2299`、`2370-2409`、`2720-2753`
- **方案**：
  1. `StageRosterActionEvidence` 改为异步批量 `EvaluateBatchAsync(..., OmegaOutput.Policy)`，消除同步阻塞 `Evaluate(Full)`。
  2. 首次探测非抉择动作成功后直接复用 `probeRunner`，省去 50% 的根克隆与执行开销。
  3. 两处硬编码种子 `77` 改为 `Seeds.Combine(simSeed, 77)`；8 宇宙斩杀验证改为 `Task.WhenAll` 并发批推理。
  4. 补全 `ComputeTurnStateHash`（`UsedExtraPpThisTurn`、`Storm/Rush/Bane/Ambush/DamageCap/ImmuneDamage/Countdown/X`）及 `OmegaHistoryPilot.ComputePublicOpponentNodeHash`（`MaxLife/silenced/free_evolve`/手牌 `x`/关键全局计数器，同时缓存 `SymbolId` 消除高频字符串查表）。

#### 4.3 [P1] 统一 `GumbelSearchPilot` 与 `OmegaHistoryPilot` 的换牌/挂起抉择自回归协议
- **位置**：`GumbelSearchPilot.cs:389-424, 683-726, 2332-2368` vs `OmegaHistoryPilot.cs:206-311`
- **方案**：`GumbelSearchPilot` 复用 `OmegaHistoryPilot` 的 `WithSelectionPrefix` + `AppendStopAction` 自回归多步解码，消除 Stage 5 搜索蒸馏与 Stage 6 在线 PPO 之间的策略分布断层。

#### 4.4 [P2] 修复 `CreateParticleSamplerAsync` 退化权重 `NaN` 与双倍稀释 `unknown:` 牌组
- **位置**：`OmegaHistoryPilot.cs:1284-1304`
- **方案**：加 `if (!double.IsFinite(maxLog)) return null;` 防护；若粒子群已由 `WithUnknownVariants` 构造，不再额外混入 20% `null` 回退。

---

### 维度 5：端到端训练与推理吞吐（6.5 → 10.0）

#### 5.1 [P0] CUDA 守护进程与 CUDA Graph 热路径瘦身（预计推理吞吐 +25%–45%）
- **位置**：`tools/reshadow_omega/omega_core.py:351`、`1685-1719`、`1740-1774`、`2078-2138`
- **具体方案**：
  1. **消除 34 次无用 RMSNorm cast**：推理期不再把 `RMSNorm` 强制转回 `.float()`（`F.rms_norm` 内部已是 FP32 累加方差），并在 `RMSNorm.forward` 中仅在 dtype 不一致时 cast。
  2. **消除 CUDA Graph 命中时 11–12 次无用 D2D padding 拷贝**：`static_inputs[count:]` 仅在首次捕获图时填充，缓存命中直接复用旧合法行并切片 `output[:count]`。
  3. **消除 CPU 14 遍 AoS 扫描**：把 `compact_positions` 计算移入 GPU `encode_state`，进程启动时 `.pt` 只加载一次到内存复用。

#### 5.2 [P0] C# 客户端与自博弈并发去阻塞（预计采集吞吐 +30%–60%）
- **位置**：`OmegaInference.cs:587-603, 789-797, 1858-1891, 1931-2029, 2133-2135`；`OmegaOnPolicyTrajectory.cs:449, 482, 542-567`
- **具体方案**：
  1. **`CudaTcpBatchClient`**：每个 `DispatchLoopAsync` 复用单个 `CancellationTokenSource`（`TryReset()`）消除全局 `TimerQueue` 锁争用；增加 `_idleDispatchers` 原子计数，GPU 空闲时跳过 250 µs 空转等待；去掉 `SubmitBatchAsync` 多余的 `Task.Run`。
  2. **解耦配对对局短局等长局**：预分配 `(2k, 2k+1)` 共享的 `CloseStateSnapshot` 后，将全部 `games` 打平进单个并发工作队列，避免半数 worker 在长局旁空转。
  3. **消除 `poolLock` 串行化**：使用 `Math.Min(workers, ProcessorCount)` 个 `CardPoolRuntime` 池化实例替代全局单锁。
  4. **`NativeSimdInferencer`**：存在 `OverrideDeckPosterior` 时直接跳过 `_belDeckW` + 32 原型矩阵乘；暗手槽位打分改为 4-Slot × 4-Card 分块 GEMM 减少 `_astOnlyCardEmb` 9× 重复读缓存。

#### 5.3 [P1] Python 训练循环消除同步停顿与慢路径
- **位置**：`train_omega.py:573-579, 643-674, 853`；`train_policy_ppo.py:1577-1662`；`distill_snapshot_pool.py:237, 421-490`；`training_columns.py:380, 410-428, 612-627, 651, 698`
- **具体方案**：
  1. **`train_omega.py` & `distill_snapshot_pool.py`**：保留 GPU 侧有限性保护（`Muon` 已有 `masked_fill_`，`ModelEma` 按 2.2 改为 NaN-safe `torch.where`），将 `distill_snapshot_pool.py` 批量化 `ensemble_teacher_targets` 并接入 `DoubleBufferedBatches`，把 `train_omega.py` 的 `replay_host` 迁入 `DoubleBufferedBatches` 双缓冲线程。（注：`train_policy_ppo.py:1877` 的单次融合 `.tolist()` 系 249 号文档为 BF16 防 NaN 毒化与精确 KL 早停刻意保留，**不要盲目删掉有限性检查**，仅在实测成为瓶颈时改 1 步延迟 pinned D2H）。
  2. **`train_policy_ppo.py`**：将 `fallback_rows` 宽动作/跨页统计向量化为与 `single_rows` 相同的分段 `index_add_` 路径，消除每决策 15 个碎 kernel。
  3. **`training_columns.py`**：修复 `DoubleBufferedBatches` 绕过 `OnlineColumnarView` 自定义 `fetch` 的隐患并用 `torch.index_select(..., out=dest)`；`DoubleBufferedBatches` 用 4 线程并行 `np.take`（NumPy 释放 GIL）缓解 Windows 随机 mmap 缺页；`np.unique(keys, axis=0)` 改为 1D 结构化视图提速 10–20×。

#### 5.4 [P1] 消除 `run_v2_ppo_sprint.py` 冲刺级空转
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:512-598, 715-734, 789`
- **方案**：
  1. **严禁在 CPU 上跑 Transformer+Muon Exploiter**：改为在轮间使用 GPU（或通过 `gpu_slice` 分时共享 GPU）快速训练 Exploiter，消除冲刺末尾 GPU 空等 CPU 几十倍慢的 Exploiter。
  2. 冲刺传入 `columnarCacheDir`，并在 CUDA-CUDA 路径下对 `verify_ppo_ratio_unity` 改为抽样核验（如前 512 行 + 宽动作行），减少每轮冷启额外全量前向开销。

---

### 维度 6：联赛、蒸馏与样本复用（7.0 → 10.0）

#### 6.1 [P1] 修复 PFSP 反向探索惩罚与 98 桶噪声过拟合
- **位置**：`tools/reshadow_omega/pfsp_league.py:181-196`、`222-253`
- **方案**：
  1. **注意不要退回 256 的“胜率向 0.5 衰减”**（259 已证实那会复活弱对手）：保留 259 衰减“采样权重”的思路，但将其限制为**仅对高胜率简单对手**降权，对久未交手的强敌不再降权 50%，而是给予轻量探索保底/UCB 加权。
  2. `opponent_conditional_matchup_weights` 增加层次贝叶斯收缩（向对手整体难度与职业对阵边际收缩，提高伪计数先验），避免 1 局样本就把权重甩到 `0.75/1.25`。

#### 6.2 [P1] 修复快照蒸馏向旧弱策略回拉与 FP16 截断尾概率
- **位置**：`tools/reshadow_omega/distill_snapshot_pool.py:458-488`；`run_v2_ppo_sprint.py:681`
- **方案**：
  1. 教师权重按“晋升胜率 + 更陡峭的近期衰减”分配（当前最强模型应占 ≥55%–60% 权重，且叠加真实终局 WDL 锚定损失），防止把持续进步的 RL 策略往回拉。
  2. `target_deck` / `target_slots` 缓存改用 `bfloat16` 或 `float32`，不丢弃 `< 6e-5` 暗知识尾概率。

#### 6.3 [P1] 提升高成本样本复用率：重分析环形缓冲 + 循环均匀采样 + 离策略信念/价值利用
- **位置**：`train_policy_ppo.py:1358, 1791-1797`；`search_reanalysis.py:107-131`；`run_v2_ppo_sprint.py:530-555`
- **方案**：
  1. **重分析循环切片 + 跨轮复用**：用循环打乱切片把 `search_advice` 均匀分摊到每个 PPO batch（使 `search_step_scale == 1.0` 恒定，不因上限 1.5 被隐式缩水 5×），并维护最近 3–5 轮的重分析环形缓冲（按轮次衰减权重），同时在 `SearchAdvice.losses` 中顺带监督 `priv_wdl_head`。
  2. **利用自博弈双方视角**：在 `self` 镜像局中双边都是严格同策略，在近期 PFSP 对手局中也可安全用于**信念头（Belief）监督**（对手出牌分布本身就是真实牌组分布），直接把信念有效样本量翻倍。

---

### 维度 7：取舍边界——明确「现在不做」清单（防项目膨胀推迟开训）

为保证尽快跑通 V5 首次高质量长训、拿到真实棋力曲线，以下事项**明确推迟到首轮出棋力后再议**，本轮坚决不加：
1. **不做**新的轨迹/模型档案库、历史实验注册表、额外离线校验器或契约膨胀脚本。
2. **不做**跨轮常驻 Python/C# 守护进程大重构（先用 `columnarCacheDir` + 抽样校验 + GPU Exploiter 拿掉 80% 冲刺空转，把最重的架构重构留到长训瓶颈实测后）。
3. **不做**重新设计全新 Transformer 主干或重写新编码格式（V5 6L/256d 10.8M + 64×56 已足够强，当前瓶颈在 BUG 与训练动力学，不在参数量）。
4. **不做** C# 与 Python 间新的二进制协议升级（如 SoA 重写），先榨干现有 `OMSH` + GPU 端 `compact_slots` + 去冗余 D2D padding 的零协议改动红利。

---

## 三、推荐开训前最小修复顺序（高 ROI 优先）

| 批次 | 修复项 | 预计改动量 | 直接收益 |
|---|---|---:|---|
| **Batch 1（P0 必修，直接救训练）** | 1.1 删 `foe.FuseMaterial` 迷雾泄露；1.2 C# `viewer_active` 超进化对齐；2.1 `Muon` 宽矩阵缩放；2.2 `ModelEma` NaN-safe；3.1 `actor_stopped` LR/主干隔离；3.2 回滚 `kl_lr_scale`；3.3 `train_omega` `detach_public=True` | ~120 行 | 堵死作弊/对齐/优化器失衡/早停漂移 7 大硬伤 |
| **Batch 2（P0 吞吐，直接提速 2×–4×）** | 4.1 `OmegaHistoryPilot` 锁步批推理 + `_fastLeafEval=true`；5.1 CUDA Graph 去 34 次 RMSNorm cast & 12 次 D2D pad & GPU compact；5.2 C# 拆配对短局等长局 + 去 `TimerQueue` 锁；5.4 Exploiter 迁 GPU | ~250 行 | 搜索提速 5×+，采集与推理提速 30%–60%，冲刺不再被 CPU Exploiter 卡死 |
| **Batch 3（P1 提棋力上限）** | 1.3–1.5 编码细节与演练 BUG；2.4 策略 logit FP32 + 关系偏置连续化；3.4 `ema_td` + 特权自举 + `criticWarmup` + 默认轻量原子回滚；4.2–4.3 搜索统一自回归与哈希补全；6.1–6.3 PFSP/蒸馏/重分析复用 | ~350 行 | 显著改善早期价值方差、探索质量与 Stage 5→6 过渡稳定性 |

完成 **Batch 1 + Batch 2** 即可立刻启动 V5 正式训练，Batch 3 可按收益顺次合入，无需等待全部做完才开训。

---

## 四、与近 5 篇审阅文档（256–260）的防反复横跳核对表

完成独立初稿后，已逐项核对 `256`–`260` 号文档，明确以下 7 处历史演进边界，防止“把刚修好的设计当故障又改回去”：

| 核对点 | 历史演进轨迹（256–260） | 本文（261）最终裁定（防反复横跳） |
|---|---|---|
| 1. `OpponentRosterBelief` 读取 `foe.FuseMaterial` | 257 §4.3 误以为融合素材公开而加入第 136 行 | **必须删除**：内核 `BattleState.Clone.cs:187-200` 实锤融合素材为手牌暗牌，属于战争迷雾泄露，永久禁止加回 |
| 2. `Muon.step` 宽矩阵缩放 | 原版 `max(1, h/c)**0.5` → 260 建议 Moonlight → 落地写成 `(max/min)**0.5` | **锁定单一公式**：对称 `(max/min)**0.5` 实际过缩放宽矩阵激活 1.41×–2.45×；统一选定 Spectral $\mu$P（`max(1, h/c)**0.5`）或严格 Moonlight（`0.2 * max(h,c)**0.5` + 同步调 LR），不再摇摆 |
| 3. `actor_stopped` 早停处理 | 258 改为 `break` → 259 改回继续 Critic/Belief → 260 加 `scale=1.0` | **不退回 `break`**：保留 259/260 继续训 Critic/Belief 的设计，仅修复 260 未 `detach` 共享主干导致主干以 `LR=1.0` 无磁体漂移的副作用 |
| 4. `OmegaHistoryPilot` 叶尾展开 `_fastLeafEval` | 256/258 引入己方/敌方叶尾补全 → 260 指出拖慢 5×–10× | **不删代码、按预算分档**：先做波次锁步批推理（256/258/261 共识）；高预算多回合搜索/重分析用 `_fastLeafEval=true`，低预算（`N<=32`）保留轻量尾补全 |
| 5. `value_target_mode`（`terminal` vs `ema_td`） | 259 明确建议初期用 `terminal` 无偏 | **保留 `terminal` 为早期默认**，仅修复 `ema_td` 的 label smoothing 缺失并支持特权自举，待 Critic EV 稳定后再启用 |
| 6. `PFSP freshness` 衰减 | 256 衰减胜率向 0.5 → 259 改为衰减采样权重 `exp(-age/48)` → 260/261 发现误伤冷门强敌 | **绝不退回 256 胜率衰减**：仅对高胜率简单对手做衰减，冷门强敌保留探索保底 |
| 7. `train_policy_ppo.py` 每步 `.tolist()` | 249 刻意保留单次融合同步以防 BF16 NaN 毒化与精确 KL 早停 | **不盲目删除有限性检查**：优先消除 `distill`/`train_omega`/CUDA Graph 侧无风险同步与冗余拷贝 |

