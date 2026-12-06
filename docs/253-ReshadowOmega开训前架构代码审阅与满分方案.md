# Reshadow-Omega 开训前架构、代码逻辑与吞吐审阅及满分方案

> **审阅定位**：开训前（Pre-Training）独立代码级审阅，仅基于当前代码实态（Python 侧 `tools/reshadow_omega/` 与 C# 侧 `tools/decksearch/Omega/`），未参考任何历史审阅文档。  
> **审阅原则**：只关注**训练效果（收敛性/棋力上限/梯度健康）、训练与采集吞吐、以及拖累训练的真实 BUG**；坚决不引入“训练成功后才重要”的校验框架、历史档案、治理报表或过度工程化封装。

---

## 一、开训决策（Go / No-Go）与多维度评分总览

### 1.1 开训结论：**修完 1 个 P0 + 7 个短平快 P1（总计 ~200 行改动，1–2 小时内可完成）即可直接开训**

当前 Reshadow-Omega V4 已经是一套成熟度极高的非完全信息卡牌 RL 系统：
- **架构与契约扎实**：V4（64×56 实体 + 28 维动作 + SV2 规则特征 + 8/32 原型低秩信念 + 动态 K `ActionSetBlock`）在 Python 与 C# `NativeSimdInferencer`（`RNETv219`）间逐位对齐；
- **RL 数学底座正确**：OTRAJ009 换牌/多选逐子步前缀重打分与 `old_action_logp` 对齐、回合边界 GAE 折叠、SPO/Dual-Clip PPO + EMA 磁体 KL、独立特权 Critic、`is_online` 价值隔离、PFSP 联赛与 `OMG5/6/7 + OMSH` 共享内存 CUDA Graph 守护进程均无结构性硬伤。

**不需要推倒重来，也不建议因为“追求纸面满分”而无限期推迟训练。**  
唯一需要在开训前立刻动刀的，是 **1 个会导致 Windows 训练中途炸盘的 P0** 以及 **7 个会静默拖累收敛、吞掉 Exploiter 棋力或拖慢 GPU 吞吐的 P1**。修完这 8 处即可立刻启动正式训练，其余“冲刺 10/10 满分”的架构/吞吐升级留在第一轮训练出结果后按瓶颈择优合入。

### 1.2 多维度评分表

| 评分维度 | 当前得分 | 核心优势 | 核心扣分项（影响效果/吞吐） | 满分差距归因 |
|---|---:|---|---|---|
| **1. 神经网络架构与特征表征** | **9.0 / 10** | Deep Tree-Aware AST、低秩信念+容量投影、AdaLN+SDPA+关系偏置、动态 K 策略头、`RNETv219` 严格对齐 | `project_slot_capacity` 次轮重归一化梯度尖峰；`belief_slot_loss` `-20` 硬截断零梯度；AST 树偏置非零初始化；`feats[23]` 敌方回合误置；战斗特征未计入 `damage_cap` | 梯度边界平滑化 + 细节特征补齐 |
| **2. 在线 RL 算法与策略优化** | **8.8 / 10** | SPO/PPO + EMA 磁体、独立特权 Critic、保均值分阶段 GAE、OTRAJ009 多步对齐、3D 批量 Muon | `search_reanalysis` 用 `np.resize` 导致小池 25–100× 过拟合；特权 Critic LR 被 actor `kl_lr_scale` 连坐刹车；`--mask-mulligan-heuristics` 未透传蒸馏/Exploiter | 消除辅助损失过拟合与优化器耦合 |
| **3. 课程训练与多阶段演进** | **8.7 / 10** | BC→DAgger→Gumbel R-NaD 清晰三段式、防毒守卫、滑动窗口、Deck Dropout、无损断点续训 | 宽动作尾部残余块混入洗牌导致跨批撕裂；BC 回放均匀抽样把普通批拖进宽动作并触发全 18 列拷贝；非 Muon 路径对 Embedding 施加重衰减 | 修复宽动作分桶与回放批对齐 |
| **4. 联赛生态与对手调度** | **8.5 / 10** | PFSP 近 3 代困难度、四局区块交换、逆频加权残局续局池、重叠采集 | `train_exploiter.py` 评估并注册慢衰减 `EMA(0.997)`，64% 权重仍是原目标模型；`OmegaCloseStatePool` 坏 `LazyRestore` 永久滞留；`<56` 块 `paired_t`/`sprt` 静默中断联赛注册 | 修复 Exploiter 权重与残局池坏槽 |
| **5. 搜索算法与 C# 仿真内核** | **8.6 / 10** | Gumbel Sequential-Halving + Completed-Q、双向 PUCT 历史树 + 32 粒子信念过滤、视角符号严密 | `ComputePublicOpponentNodeHash` 用 `KeywordValues` 误查 `countdown`/`faith` 致节点碰撞；Gumbel 无效波次扣预算致末轮中止；`OmegaHistoryPilot` 波次内串行推理阻塞 | 消除状态哈希碰撞与搜索串行瓶颈 |
| **6. 数据管线与训练/推理吞吐** | **8.0 / 10** | 去重列式 mmap、双缓冲预取、AVX2 4-Token SIMD、`OMG5/6/7+OMSH` 共享内存 CUDA Graph | **P0** `OnlineColumnarView.close()` 泄漏 mmap（WinError 32）+ 非原子覆盖；`zero_shot_mask` 在 CPU 每步 4–6 次同步 H2D；CUDA 守护进程 `staging_slots=2` 饥饿与 Graph `limit=32<35` 抖动；C# 批收集线程忙等 | 根治内存映射泄漏、同步拷贝与缓冲饥饿 |
| **综合加权评分** | **8.6 / 10** | **已具备高质量开训条件** | **1 个 P0 + 15 个 P1（其中 7 个建议开训前立刻修）** | **修完必修项可达 9.3+，落地全部方案可达 10.0** |

---

## 二、开训前必修清单（Stop-Ship：1 个 P0 + 7 个 P1，约 1–2 小时）

> 以下 8 项全部满足**“改动极小 + 直接消除炸盘/训练毒化/大头吞吐损失”**，建议在启动正式训练前一次性修完。

### [P0-1] `OnlineColumnarView.close()` 泄漏 mmap 句柄且缓存覆写非原子
- **位置**：`tools/reshadow_omega/training_columns.py:575-579, 651-653, 670`
- **根因**：
  1. `load_online_columnar_cache` 以 `mmap_mode="r"` 打开 `.npy`，但 `OnlineColumnarView.close()` 只清空了 `_materialized_cache` 并重新绑定 `self._columns = {}`，**从未关闭底层 `col._mmap`**（对比同文件 `ColumnarRows.close()` 第 90–95 行已正确关闭）。在 Windows 上，未释放的 mmap 会锁死 `.npy` 文件，导致同一目录重写缓存时 `shutil.rmtree(cache_path)` 直接抛 `PermissionError: [WinError 32]` 中断多轮训练。
  2. `write_online_columnar_cache` 先 `shutil.rmtree(cache_path)` 再 `stage.rename(cache_path)`，若两步间中断或权限报错会直接销毁旧缓存。
- **修复方案**：
  ```python
  # training_columns.py — OnlineColumnarView
  def close(self):
      self._materialized_cache.clear()
      if getattr(self, "_owns_mmaps", True):
          for col in self._columns.values():
              mm = getattr(col, "_mmap", None)
              if mm is not None:
                  mm.close()
      self._columns.clear()
      self._page_to_state = None
  ```
  - `select()` 派生视图传 `_owns_mmaps=False`，避免子视图误关共享映射；
  - `write_online_columnar_cache` 改为原子备份交换：`cache_path -> backup` → `stage -> cache_path` → `rmtree(backup)`，异常时把 `backup` 换回。

### [P1-1] `train_exploiter.py` 评估并注册慢衰减 `EMA(0.997)`，吞掉 ~64% 反制策略
- **位置**：`tools/reshadow_omega/train_exploiter.py:50-73, 235`
- **根因**：`build_exploiter_ppo_manifest` 未关闭 `exportEmaRnet`（默认 `True`, `emaDecay=0.997`, `emaWarmupSteps=0`）。Exploiter 只跑 4 轮（约 120–200 步），$0.997^{150} \approx 0.64$，导致 `cur_ema_rnet` 中约 64% 仍是冻结的初始目标权重。主训练器（`run_v2_ppo_sprint.py:495-497`）早已改用 `rawRnet`，但 Exploiter 仍在拿 `cur_ema_rnet` 打评估和进 PFSP 池，极易压低胜率低于 `--min-winrate 0.56` 或注册进弱对手。
- **修复方案**：在 `build_exploiter_ppo_manifest` 中显式设置 `"exportEmaRnet": False`，并在 `train_exploiter.py:235` 将 `eval_rnet = cur_rnet`。

### [P1-2] `search_reanalysis.py` 用 `np.resize` 把小残局池平铺到全部 minibatch，造成 10×–100× 过拟合
- **位置**：`tools/reshadow_omega/search_reanalysis.py:34-41`（由 `train_policy_ppo.py:1303-1304` 调用）
- **根因**：`batches(updates, batch_size)` 执行 `indices = np.resize(order, per_update * updates)`。当训练早期残局池仅有 64–128 个根节点、而 PPO 每个 epoch 有 200+ minibatch 时，每个搜索样本会被重复拟合 **25–50 次/epoch（50–100 次/轮）**，叠加 `reanalyzePolicyCoef=0.20, reanalyzeValueCoef=0.25`，远超主轨迹的 2 次遍历，直接导致网络死记硬背少量残局、推高 `val_kl` 甚至触发原子回滚。
- **修复方案**：限制每个 epoch 对搜索池的总遍历上限（例如最多 `1.0x–2.0x` 遍），按均匀步长稀疏挂接到部分 minibatch 上：
  ```python
  def batches(self, updates, batch_size, max_passes=1):
      heads = self.pages.heads
      if not len(heads) or updates < 1:
          return {}
      total_slots = min(len(heads) * max_passes, updates * batch_size)
      num_batches = max(1, min(updates, math.ceil(total_slots / max(1, batch_size))))
      order = np.concatenate([torch.randperm(len(heads)).numpy() for _ in range(max_passes)])[:total_slots]
      splits = np.array_split(order, num_batches)
      step_ids = np.linspace(0, updates - 1, num=num_batches, dtype=np.int64)
      return {int(step): batch for step, batch in zip(step_ids, splits) if len(batch)}
  ```
  顺手在 `losses()` 第 64 行对 `policy_kl` 加上 `free = legal.sum(dim=-1) > 1` 掩码，与主 PPO 保持一致。

### [P1-3] `project_slot_capacity` 次轮重归一化分母 `1e-6` 存在 `1e5–1e6` 梯度尖峰
- **位置**：`tools/reshadow_omega/omega_core.py:721-724`
- **根因**：V4 开启 `rounds=3`。当高置信暗手槽在第 0 轮把 top 卡的容量吃满后，第 1 轮把剩余未饱和尾部概率除以 `weights.sum(dim=-1, keepdim=True).clamp_min(1e-6)`。一旦尾部总概率在 `1e-5` 量级，反向传播的 Jacobian 会被放大 **`1e5–1e6` 倍**，向 `bel_slot_feat`、`bel_hid` 和 `ast_only_emb` 注入剧烈梯度脉冲。
- **修复方案**：对次轮归一化分母做 stop-gradient 或提高平滑下限（不改变前向数学意义与 C# 推理契约）：
  ```python
  denom = weights.sum(dim=-1, keepdim=True).clamp_min(1e-4)
  proposed = weights / denom.detach()
  ```
  （若追求严格一致的前向，可保留 `clamp_min(1e-6)` 用于数值前向，仅对分母梯度 `.detach()` 或用 Straight-Through 软下限，C# 推理零改动。）

### [P1-4] AST 树结构偏置 `tree_rel_depth_bias` 与 `tree_edge_bias` 默认 `N(0,1)` 初始化主导初期注意力
- **位置**：`tools/reshadow_omega/omega_core.py:142-143`
- **根因**：`tree_rel_position_bias`（156 行）和 `entity_relation`（583 行）都做了零初始化，但 `tree_rel_depth_bias` 和 `tree_edge_bias` 漏掉了零初始化，使用默认 `N(0,1)`。两者相加标准差 $\sqrt{2} \approx 1.414$（峰值 `±3.5`），直接加进全部 3 层 AST 注意力的 `Q@K^T/sqrt(d)`，导致冷启动阶段 AST 编码器几乎完全按随机树噪声做加权，拖慢规则语义收敛。
- **修复方案**：在 `SymbolicAstEncoder.__init__` 中补两行：
  ```python
  nn.init.zeros_(self.tree_rel_depth_bias.weight)
  nn.init.zeros_(self.tree_edge_bias.weight)
  ```
  （注：仅对新建模型生效，不影响加载已有权重。）

### [P1-5] `OmegaHistoryPilot.ComputePublicOpponentNodeHash` 用 `KeywordValues` 误查 `countdown`/`faith`，导致对手节点哈希碰撞
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:1325-1335`
- **根因**：KernelV3 中护符/纹章的 `countdown` 与 `faith` 存储在 **EntityCounter**（`s.ReadEntityCounter(...)`，见 `OmegaEncoder.cs:1787` 与同文件第 1449–1456 行），而非 `KeywordValues`。此处三个 `TryGetValue` 恒返回 `false`，导致仅倒数或信仰层数不同的敌方信息集节点在 `HistoryNode.Children` 中静默折叠为同一节点，直接污染 `--omega-reanalyze` 与历史树搜索的对手策略估计。
- **修复方案**：替换为 `s.ReadEntityCounter(e, cdCounter)` 与 `s.ReadEntityCounter(c, faithCounter)`（复用 `s.Schema.Counter("countdown")` / `s.Schema.Counter("faith")`）。

### [P1-6] `GumbelSearchPilot` 无效波次重试扣减 `remainingBudget`，末轮/低预算时直接中止搜索
- **位置**：`tools/decksearch/Omega/GumbelSearchPilot.cs:923, 943-950`
- **根因**：循环条件为 `remainingBudget >= activeCandidates.Count`。当 `outcomes.Any(o => !o.IsValid)` 触发重试时，第 947 行先执行 `remainingBudget -= 1` 再 `r--`。在每阶段最后一波或低预算（`remainingBudget == activeCandidates.Count`）时，减 1 立刻打破循环条件、跳出重试，进而触发第 987 行 `activeCandidates.Any(a => visitCounts[a] == 0)`，整棵树以 `hasSearchEvidence = false` 放弃搜索。
- **修复方案**：重试分支仅靠 `waveRetries < 2` 兜底，不再扣减 `remainingBudget`（只在有效波次扣预算）。

### [P1-7] `zero_shot_mask` 在 `train_policy_ppo.py` 留在 CPU + CUDA 守护进程 `staging_slots=2` / Graph `limit=32` 抖动
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:2132`；`tools/reshadow_omega/omega_core.py:1844, 1915`
- **根因**：
  1. `train_policy_ppo.py:2132` 将 `zero_shot_mask` 分配在 CPU，导致每个 minibatch 在前向、信念损失和重分析中触发 **4–6 次同步可分页 H2D 拷贝**；
  2. CUDA 守护进程每个 GPU worker 仅分配 `staging_slots = queue.LifoQueue(maxsize=2)`（1915 行），当 >2 个 C# 采集连接共用一卡时第 3 个连接直接阻塞在 CPU 序列化上；且 `CudaInferenceGraphs(..., limit=32)`（1844 行）小于全部 `13 + 7 + 7 + 4 + 2 + 1 + 1 = 35` 个标准+宽动作桶总数，宽动作一旦出现即触发 LRU 淘汰与 `torch.cuda.synchronize()` 重录。
- **修复方案**（三处各改 1 行）：
  - `train_policy_ppo.py:2132`：`zero_shot_mask = torch.zeros(model.num_cards, dtype=torch.bool, device=device)`；
  - `omega_core.py:1915`：`staging_slots = queue.LifoQueue(maxsize=4)`（仅多占 ~40MB pinned 内存）；
  - `omega_core.py:1844`：`CudaInferenceGraphs(..., limit=48)`。

---

## 三、各维度冲刺 10/10 满分的深度具体方案

以下按 6 大维度给出**从当前分数推至 10/10 满分**的具体工程方案。每项均标明建议执行时机：**[开训前顺手修]**（改动小、零风险）或 **[首轮开训后按需迭代]**（需要对照消融或涉及稍大改动，避免开训前过度膨胀）。

---

### 维度一：神经网络架构与特征表征（当前 9.0 → 满分 10.0）

#### 1. 消除 `belief_slot_loss` 的 `-20.0` 硬截断死区 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/omega_core.py:676-683`
- **问题**：`log_p = logits.float().clamp_min(-20.0)` 会把真实暗手槽概率低于 $e^{-20} \approx 2.06\times 10^{-9}$ 的样本梯度完全截断为 `0`，导致 `bel_slot_feat` 与 `slot_q` 失去拉回信号。
- **具体方案**：改用带微弱斜率的软下限，既防 loss 爆炸又保留恢复梯度：
  ```python
  raw_log_p = logits.float()
  log_p = torch.where(raw_log_p < -20.0, -20.0 + 0.02 * (raw_log_p + 20.0), raw_log_p)
  ```

#### 2. 修复 `feats[23]` 敌方回合 Extra PP 误报 **[开训前顺手修]**
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:1330-1334`
- **问题**：Token 0 `feats[23]`（`canUseExtraPp`）缺少 `s.ActivePlayer == viewer` 判断（而第 1471 行 `WriteExtraPp` 有该判断），导致敌方回合的 `EncodePendingChoice` / `EncodeStateOnly` 误报 `1.0`。
- **具体方案**：在 `OmegaEncoder.cs:1330` 补上 `s.ActivePlayer == viewer &&`。

#### 3. 补齐 `damage_cap`（单次受伤上限）对交战特征与关系偏置的修正 **[首轮开训后迭代]**
- **位置**：`tools/decksearch/Omega/OmegaEncoder.cs:490-491, 1781-1782`；`OmegaInference.cs:1285`；`omega_core.py:841`
- **问题**：当前 `WriteVisibleEntityToken` 仅读静态 `e.KeywordValues` 中的 `DamageCapKeyword`，未通过 `s.QueryDamageModifiers(e)` 捕获光环/临时减伤上限；同时 `EncodeMainPhaseCore` 与 `entity_relation` 计算 `kills` / `survives` 时忽略了 `damage_cap`（例如 5 攻撞 5 血带限伤 3 的随从被误标为 `kills = 1.0`）。
- **具体方案**：
  1. `WriteVisibleEntityToken` 改为读取生效限伤（考虑沉默与 `QueryDamageModifiers`）；
  2. `EncodeMainPhaseCore` 中 `effAtkToDef = cap > 0 ? Math.Min(atk, cap) : atk`，再算 `kills`/`survives`；
  3. 同步更新 `omega_core.py:841` 与 `OmegaInference.cs:1285` 的 `entity_relation` 逻辑（因为两者已读取槽位特征 54 的限伤值，改动极小且双栈保持 100% 一致）。

#### 4. 回收 `ast_transformer` 第 2 层被丢弃的 `meta_root` 计算 **[首轮开训后迭代]**
- **位置**：`tools/reshadow_omega/omega_core.py:271-272`
- **问题**：`h = self.ast_transformer(h, mask=deep_bias.flatten(0, 1))[:, 1:]` 直接切片丢弃了第 2 层输出的第 0 位（`meta_root`），其整层注意力和 FFN 算力零梯度浪费。
- **具体方案**：将 `h[:, 0]` 作为残差门控项融合回 `semantic`（`semantic = semantic + self.meta_root_out(h[:, 0])`，零初始化投影），**AST 在导出 `RNETv219` 时离线烘焙，C# 推理期零额外开销**，白赚更强的元数据-规则交互表征。

#### 5. 修复 `export_rnet` 污染 `model.training` 状态与死参数 `null_mix` **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/omega_core.py:612, 1203-1204`
- **具体方案**：`export_rnet` 用 `was_training = self.training` + `try...finally: self.train(was_training)` 包裹；第 612 行改为 `hard_null_only=self.omega_v4`，消除 `RNETv218` 下的无梯度死参数。

---

### 维度二：在线 RL 算法与策略优化（当前 8.8 → 满分 10.0）

#### 1. 解耦独立特权 Critic 学习率与 Actor `kl_lr_scale` 刹车 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/train_policy_ppo.py:1265, 1740-1741`
- **问题**：当策略 KL 略超阈值触发 `kl_lr_scale` 缩放到 `0.05–0.2` 时，连带把 `optimizer.privileged.param_groups` 的学习率也刹停了。但 `priv_wdl_head` 已开启 `detach_public=True`（1610 行），完全不影响策略 KL；刹停它只会拖慢特权基线对新策略分布的跟踪，导致 `priv_ev < pub_ev - 0.02` 被迫回退到高方差公开基线。
- **具体方案**：记录 `priv_group_ids = {id(g) for g in optimizer.privileged.param_groups}`，更新学习率时：
  ```python
  scale = schedule_scale if id(group) in priv_group_ids else (kl_lr_scale * schedule_scale)
  group["lr"] = base_lr * scale
  ```

#### 2. 统一 `--mask-mulligan-heuristics` 贯穿 PPO、蒸馏与 Exploiter **[开训前顺手修]**
- **位置**：`run_v2_ppo_sprint.py:581-590, 655-676`；`distill_snapshot_pool.py:393-404`；`train_exploiter.py`
- **问题**：若冲刺开启 `--mask-mulligan-heuristics`，PPO 阶段屏蔽了换牌人工启发特征 `act_feats[:, :, 5:7]`，但蒸馏和 Exploiter 仍喂入未屏蔽特征，造成换牌头 OOD 分布偏移。
- **具体方案**：在 `distill_snapshot_pool.py` 与 `train_exploiter.py` 增加 `--mask-mulligan-heuristics` 参数（在 `prepare` 中按 `phase_flag == 1` 清零 `act_feats[:, :, 5:7]`），并由 `run_v2_ppo_sprint.py` 透传。

#### 3. 蒸馏期特权 Critic 对齐 `detach_public=True` 与独立优化器 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/distill_snapshot_pool.py:43, 55, 147, 360`
- **问题**：快照池蒸馏调用 `compute_privileged_wdl` 未传 `detach_public=True`，导致默认 `0.1x` 特权梯度反向渗入公开主干，与在线 PPO 的严格隔离不一致。
- **具体方案**：在 `_outputs` / `_batched_special_outputs` 传入 `detach_public=True`，初始化 `HybridMuonAdamW` 时开启 `separate_privileged_critic=True`。

#### 4. PPO 多 epoch 下的 Value / Advantage 重新估值（Recalculate-GAE）与动态 Critic 步数 **[首轮开训后迭代]**
- **原理与收益**：当前 PPO 若在单轮采集后执行 `epochs >= 2`，特权 Critic 在 epoch 1 更新后，epoch 2 仍复用旧 `adv`；对于卡牌这种长局高方差环境，在每个 PPO epoch 之间仅对 `priv_wdl_head` 多做 1 遍轻量预热（冻结主干、仅跑 16-Query Cross-Attention，开销 < 主前向 5%），或当检测到 `priv_ev` 偏低时自动提高 `priv_lr_mult`，可显著降低策略梯度方差、加快后期胜率爬坡。

#### 5. 探索正则细化：按阶段独立目标熵（MainPhase vs Mulligan vs PendingChoice）**[首轮开训后迭代]**
- **原理与收益**：主阶段动作空间常为 8–64+，而换牌（每次 2 选 1 的 3 步联合决策）与多数结算抉择仅 2–6 个选项。当前自适应 `entropy_coef` 按全阶段混合平均归一化熵调控，容易出现“主阶段已过早坍缩、但换牌高熵拉高均值导致系统不加探索”，或反之。按 `phase_flag` 分别维护目标归一化熵（仅增加 3 个标量）即可根治阶段间探索失衡。

---

### 维度三：课程训练与多阶段演进（当前 8.7 → 满分 10.0）

#### 1. 修复宽动作（>64）分桶尾块撕裂 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/train_omega.py:545-552`
- **问题**：`wide_perm` 把不足一个 `bsz` 的尾部残余块也塞进了待打乱的 `chunks`，随机打乱后该短块落入 epoch 中部，导致其后所有宽动作块与固定 `active_stride` 错位，一个完整的宽动作 batch 被拆成两个含宽动作的 batch，直接把昂贵的 $O(A^2)$ `ActionSetBlock` 批次数最多**翻倍**。
- **具体方案**：效仿 `single_perm` 的处理方式，只将完整块 `wide_full = (len(wide_perm) // bsz) * bsz` 参与 `chunks` 洗牌，将 `wide_perm[wide_full:]` 统一拼接到 epoch 末尾。

#### 2. 修复 BC 回放污染普通批宽度 + `DecisionPages.actions` 读全 18 列 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/train_omega.py:579-608`；`tools/reshadow_omega/training_columns.py:70-75`
- **问题**：
  1. Stage 5 开启 `--replay-bc-file` 时，若 BC 数据中含 1–3% 宽动作且每批回放 64 条，均匀抽样有 **47%–86%** 的概率把普通单页 batch 污染成 `width > 1`，迫使整批绕过 GPU 预取/预载并触发 6 次阻塞 H2D；
  2. `DecisionPages.actions` 中 `tail = self.rows[int(head)+1:int(head)+count]` 会把 `ColumnarRows` 的**全部 18 列**（含庞大的 `entity_feats`、`own_bag`、`opp_bag`、`true_opp_hid_bag`）全部切片拷贝，实际只用其中 6 个动作列。
- **具体方案**：
  - `DecisionPages.actions` 对 `ColumnarRows` 改为仅切片 `self.rows.columns[field][int(head)+1:int(head)+count]`（仅 6 个 `ACTION_COLUMNS`）；
  - `train_omega.py` 对单页主 batch 从 `replay_pages.single` 抽样，对宽动作主 batch 按比例从 `replay_pages.wide` 抽样，彻底消除宽度污染。

#### 3. 修复非 Muon 回退路径的 Embedding Weight Decay 与 `DoubleBufferedBatches` 线程泄漏 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/train_omega.py:370, 568-572`
- **具体方案**：
  - 将 `train_omega.py:370` 的非 Muon AdamW 参数分组统一复用 `omega_optim.py` 的无衰减白名单（排除 `*_emb`、`entity_relation`、`bel_prototypes`、`priv_query_pool` 等）；
  - 用 `with DoubleBufferedBatches(...) as loader:` 包裹 epoch 循环，避免异常退出残留后台预取线程。

#### 4. 课程阶段间的平滑过渡：DAgger → Stage 5 自动价值头预热 **[首轮开训后迭代]**
- **原理与收益**：Stage 4-DAgger 使用教师动作监督，但终局胜率分布与 Stage 5 Gumbel 自对弈分布存在明显偏移；在进入 Stage 5 Gen-1 首轮采集前，若用 Gen-0 裸网自对弈小批轨迹仅微调 WDL/特权价值头 1–2 epoch，可显著提高 Gen-1 Gumbel 搜索的叶估值精度与 Completed-Q 信号质量。

---

### 维度四：联赛生态与对手调度（当前 8.5 → 满分 10.0）

#### 1. 修复 `OmegaCloseStatePool` 坏 `LazyRestore` 槽位永久滞留 **[开训前顺手修]**
- **位置**：`tools/decksearch/Omega/OmegaCloseStatePool.cs:177-190`
- **问题**：当跨轮持久化的残局前缀反序列化失败（`LazyRestore.Value == null`）时，`TrySampleResumedRunner` 直接返回 `false` 而不清理该槽位。由于 `Lazy<T>` 缓存了 `null`，后续每次抽中该槽都会永久失败（且 190 行未对 `SnapshotState == null` 做空守卫）。
- **具体方案**：`materialized == null` 时在锁内将 `pickedIdx` 与 `_ring` 尾元素交换删除，同步递减 `_deckFreq` 并置 `_weightsDirty = true`，然后循环重试抽取（上限 4 次）。

#### 2. 修复 `paired_t`/`sprt` 在 `0 < --promotion-blocks < 56` 时静默中断联赛注册 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:78-80, 162-163, 232-234, 532, 561-573`
- **问题**：28 个职业对阵格要求每格至少 2 块（共 56 块）才能计算层内方差。若用户传 `--promotion-blocks 28` 且用 `paired_t`/`sprt`，`promotion_interval` 返回 `insufficient-precision` 且无 `se`，导致每次晋升筛查都既不回滚也**不把新模型注册进 PFSP 联赛和快照池**，联赛退化为静态单对手。
- **具体方案**：在 CLI 参数检查处对 `paired_t`/`sprt` 强制校验 `promotion_blocks == 0 or promotion_blocks >= 56`（或 `< 56` 时自动降级为 `hoeffding` 并打印明确提示）。

#### 3. 后台 Exploiter 训练设备解耦（避免 CPU 慢 10–30× 且抢占采集核）**[首轮开训后迭代]**
- **位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py:580` → `train_exploiter.py:212-215`
- **问题**：当主冲刺使用 `--actor-backend cuda` 时，后台 Exploiter 被强制 `useCuda=False` 在 CPU 上跑 V4 PPO 训练，速度慢 10–30 倍且与 C# 采集/SIMD 进程抢 CPU，短冲刺内往往跑不完。
- **具体方案**：利用项目已有的 `gpu_timeslice.py` 或在主训练器每轮结束的间隙复用 GPU 跑 Exploiter 的 PPO 更新（单轮 256 局在 GPU 上仅需数秒），而不是在 CPU 上硬啃几十分钟。

#### 4. PFSP 联赛引入“牌组/职业薄弱点聚焦采样”闭环 **[首轮开训后迭代]**
- **原理与收益**：目前 PFSP 已支持按 `(opponent, seat)` 条件采样，但 7 职业 28 对阵格中，某些克制对局（如慢速控制打快攻）往往是拖累全局胜率的主要短板。将每轮 256 局采集的 28 格实时胜率低谷作为软权重，与均匀覆盖按 `70% 均匀 + 30% 薄弱对阵格` 混合采样，可让模型在不遗忘优势对局的前提下快速补齐短板职业。

---

### 维度五：搜索算法与 C# 仿真内核（当前 8.6 → 满分 10.0）

#### 1. 消除 `OmegaHistoryPilot` 波次循环内的逐叶串行推理阻塞 **[首轮开训后迭代，若高频使用 `--omega-reanalyze` 则建议提前做]**
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:486, 509, 549-551`
- **问题**：在 `for (int w = 0; w < waveSize; w++)` 内，`SettleChoicesGreedyAsync`（486、509 行）和敌方 `EvaluatePaginatedAsync`（550 行）均以单叶子方式串行 `await`。每个波次在 GPU 守护进程上拆成大量 batch=1 的微请求，严重拖慢 `--omega-reanalyze` 采集速率（`effSimsPerSec`）。
- **具体方案**：
  - 将同一波次内需要评估敌方先验的叶子收集为列表，调用一次 `EvaluateBatchAsync`（与 `CompleteEnemyTailsAsync` 和 `GumbelSearchPilot` 的 `Task.WhenAll` 模式对齐）；
  - 将结算期抉择替换为已实现好的批量接口 `SettleChoicesBatchAsync`，可把 64 模拟重分析吞吐提升 **2×–4×**。

#### 2. 修复 `OmegaHistoryPilot` 模拟失败时的 `Availability` 计数回滚与死代码清理 **[开训前顺手修]**
- **位置**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:582, 1212, 1000-1023`
- **具体方案**：`simFailed == true` 时对已递增的 `node.Availability[a]` 同步回滚（`--node.Availability[a]`），防止失败模拟抬高 UCB 探索分母；删除未调用的 `BuildSequentialHalvingSchedule` 死代码。

#### 3. 补齐 `SharedCudaOpponent` 的 GPU 计数与故障重置 **[开训前顺手修]**
- **位置**：`tools/decksearch/Omega/OmegaInference.cs:2572-2612`
- **问题**：`SharedCudaOpponent.EvaluateAsync`/`EvaluateBatchAsync` 未递增 `owner._cudaItems` 且未调用 `owner.RecordCudaSuccess()`，导致多对手同卡推理时计数偏低，且对手推理成功无法重置 `_cudaRuntimeFaults`。
- **具体方案**：在两次调用成功路径补上 `Interlocked.Add(ref owner._cudaItems, ...)` 与 `owner.RecordCudaSuccess()`。

#### 4. `GumbelSearchPilot` 与 `OmegaHistoryPilot` 共享跨步子树的观测哈希缓存（Tree Reuse）**[首轮开训后迭代]**
- **原理与收益**：卡牌单回合内常连续执行 3–6 个主阶段动作（拍怪、进化、攻击、法术），目前每步搜索重新从空树开始。在同回合内（无隐藏新抽牌时）保留上一动作对应子节点的 `HistoryNode` 或叶估值缓存，可在不增加推理预算的前提下把有效搜索深度提升 **1.5×–2×**。

---

### 维度六：数据管线与训练/推理吞吐（当前 8.0 → 满分 10.0）

这是当前**性价比最高、提速空间最大**的维度。除 P0-1 和 P1-7 外，还有以下具体提速点：

#### 1. 修复 `OnlineColumnarView` 的 `O(N)` 重复扫描与 `fetch_rows` 双重拷贝 **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/training_columns.py:531-535, 554-573, 394-395`
- **问题**：
  1. `OnlineColumnarView.__getitem__` 每次未命中缓存都调用 `np.array_equal(self._row_indices, np.arange(N))`（临时分配 `8N` 字节数组）；
  2. `fetch_rows` 先把 mmap 拷贝到临时 NumPy 数组，再由 `DoubleBufferedBatches` 拷贝到 pinned buffer，CPU 内存带宽消耗翻倍。
- **具体方案**：
  - 在 `__init__` / `select` 时一次计算并缓存 `self._is_identity: bool`；
  - 新增 `fetch_into(key, indices, out)`，直接用 `np.take(col, mapped_idx, axis=0, out=out)` 写入 pinned host buffer，实现零中间拷贝（与 `ColumnarRows` 路径齐平）。

#### 2. 消除 `train_omega.py` 每步 17 次阻塞 H2D 与 CPU mmap 读 `phase_flag` **[开训前顺手修]**
- **位置**：`tools/reshadow_omega/train_omega.py:577, 585, 612-617`
- **问题**：
  1. 即便开启 `--preload-training` 或 `--prefetch-training`，第 577/585 行每步仍在 CPU/mmap 上读取 `phase_flag` 仅为了统计 `optimized_outcome_rows`；
  2. 开启 `--prefetch-training` + `--replay-bc-file` 时，`batch_tensor` 对 BC 切片做 17 次同步未锁页 `.to(device)`。
- **具体方案**：
  - 用 GPU 上已有的 `terminal_valid.sum()` 累加到 `loss_sums` 并在 epoch 末统一同步一次，彻底移除每步 CPU `phase_flag` 索引；
  - 将小体量 BC 回放批一并纳入 `DoubleBufferedBatches` 或使用 `pin_memory().to(device, non_blocking=True)`。

#### 3. 消除 C# `GatherBatchesAsync` 忙等自旋与每批 header 分配 **[开训前顺手修]**
- **位置**：`tools/decksearch/Omega/OmegaInference.cs:1919-1924, 2033, 2153-2160`
- **问题**：`GatherBatchesAsync` 专用长驻线程在 `buckets.Count != 0` 时用 `Thread.SpinWait(8); Thread.Yield();` 持续空转（Windows 下 `Thread.Yield()` 只让给同逻辑核，稳态采集时白吃 1 个满载 CPU 核，与 64–128 并发仿真线程抢核心）；同时每次 SHM 批次都 `new byte[headerBytes]`，且 `Dispose()` 漏释放两个 `SemaphoreSlim`。
- **具体方案**：在 `buckets.Count > 0` 等待凑批窗口（如 0.5–1ms）时，使用 `Task.Delay` 或带超时的 `WaitToReadAsync(cts.Token)`（或 `SpinWait` 次数上限后转 `ManualResetEventSlim.Wait(1)`），复写复用固定大小的 `_headerBuf`，并在 `Dispose()` 释放信号量。

#### 4. 修复 Linux 并发建缓存 `ENOTEMPTY` 竞态与减少建缓存 4 遍 I/O **[开训前顺手修 / 按需]**
- **位置**：`tools/reshadow_omega/training_columns.py:238-311`
- **具体方案**：
  - 第 307–311 行将 `except FileExistsError:` 改为 `except OSError as exc:` 并检查 `exc.errno in (errno.EEXIST, errno.ENOTEMPTY)` 且 `(destination / "manifest.json").is_file()`；
  - （若后续数据量超过 20GB）建缓存时保持每个源分片单一打开的 `np.memmap` 句柄而非按 episode 反复 `mmap`/`munmap`，并在 `split_episode_frames` 单遍扫描时顺便计算文件摘要，建缓存速度可提升 **3×–5×**。

#### 5. 训练侧 `torch.compile` 稳态图与消除每步 BF16 NaN `.item()` 同步 **[首轮开训后迭代]**
- **位置**：`tools/reshadow_omega/train_omega.py:761`；`tools/reshadow_omega/train_policy_ppo.py`
- **原理与收益**：当前 V4 模型较小（`d_model=192, n_layers=4`），GPU 很容易陷入 Python 发射瓶颈（host-bound）。
  1. `train_omega.py:761` 每步 `.item()` 强制 CUDA 流全同步，阻断了 CPU 提前发射下一步内核；可改为每 8–16 步检查一次或直接依赖梯度裁剪+跳过异常步，降低 ~10%–20% 步耗；
  2. 在单页固定形状（`K=64`）的主训练路径上对 `V2TransformerBlock` + `ActionSetBlock` 启用 `torch.compile(mode="reduce-overhead")`（仅需对主干+单页头编译，宽动作走 eager 兜底），在 RTX 4060 / 4090 上通常可带来 **1.4×–2.0×** 的训练步速提升。

#### 6. `distill_snapshot_pool.py` 特殊批次张量打包传输 **[首轮开训后迭代]**
- **位置**：`tools/reshadow_omega/distill_snapshot_pool.py:483-489`
- **问题**：每个包含 64 条结构化决策的特殊批次会在 Python 循环里执行 64 次 `_distill_loss`，产生约 **320 次零散 `.to(device)` 拷贝**。
- **具体方案**：按 `(phase_flag, action_width)` 将同形状的缓存教师目标在 CPU 上 `torch.stack` 后一次性 `non_blocking=True` 传到 GPU，可将蒸馏耗时再压低 30%–50%。

---

## 四、反臃肿原则：开训前坚决不要做的事

为了不无限期推迟训练、不让代码库在开训前继续膨胀，以下事项**明确暂缓，绝不阻塞开训**：
1. **不要新增校验框架、数据谱系审计器、模型档案库或自动化报表系统**：现有的战争迷雾契约测试、留出卡隔离与比率一致性检查已经足够可靠。
2. **不要在开训前重构 `OmegaCloseStatePool` 的多线程确定性顺序**：当前并发写入仅影响极细微的跨核采样次序，完全不影响统计有效性与训练收敛，强行串行化反而损失吞吐。
3. **不要在开训前折腾分布式 DDP 或多机训练框架**：当前单卡 RTX 4060/单机高并发已经能把模型吞吐拉满，先把第一轮真实训练曲线和棋力基准跑出来最关键。
4. **不要在开训前大改搜索树（如跨步 Tree Reuse）或引入新网络大模块**：先用现有 V4 跑完一轮基线，用真实训练日志和 `OmegaLossDiagnosis` 败因数据指导下一轮架构升级。

---

## 五、推荐落地顺序（最小开训闭环）

| 阶段 | 包含项 | 预计耗时 | 收益 |
|---|---|---:|---|
| **第 0 步：开训前热修（推荐立刻做）** | **P0-1**（`OnlineColumnarView.close` mmap 释放 + 原子覆写）<br>**P1-1**（Exploiter 关 EMA）<br>**P1-2**（`search_reanalysis` 防 `np.resize` 过拟合 + 强制步掩码）<br>**P1-3**（`project_slot_capacity` 分母 `.detach()`）<br>**P1-4**（AST 树偏置零初始化）<br>**P1-5**（`OmegaHistoryPilot` `countdown`/`faith` Counter 修复）<br>**P1-6**（Gumbel 无效波次重试不扣预算）<br>**P1-7**（`zero_shot_mask` 上 GPU + 守护进程 `staging=4, limit=48`） | **~1–1.5 小时** | 消除 Windows 炸盘隐患、保住 Exploiter 与搜索重分析质量、消除梯度尖峰与守护进程抖动 |
| **第 1 步：顺手微调（可选，30 分钟）** | 维度一 #1/#2/#5、维度二 #1/#2/#3、维度三 #1/#2/#3、维度四 #1/#2、维度五 #2/#3、维度六 #1/#2/#3/#4 | **~30–60 分钟** | 进一步消除 H2D/CPU 带宽浪费、特权 Critic 刹车连坐、宽动作洗牌撕裂与残局池坏槽 |
| **第 2 步：立即启动正式训练** | 跑完完整课程训练或 V4 PPO Sprint，收集真实训练曲线、胜率与吞吐 profile | — | 获得真实数据，避免纸上空转 |
| **第 3 步：首轮实测后冲刺满分** | 按真实 profile 择优落地：`OmegaHistoryPilot` 波次批量推理、单页 `torch.compile`、按阶段独立目标熵、`damage_cap` 交战特征修正、Exploiter GPU 时分复用、薄弱对阵格聚焦采样 | 按需迭代 | 将各维度推向 10/10 满分 |
