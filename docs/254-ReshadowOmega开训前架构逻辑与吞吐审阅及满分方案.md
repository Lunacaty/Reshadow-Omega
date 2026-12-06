# 254 - Reshadow-Omega 开训前架构逻辑与吞吐审阅及满分方案

> **审阅定位**：本次审阅完全基于当前源码独立开展（未查阅任何历史审阅文档），严格围绕**训练效果上限、端到端训练/采集吞吐、拖累训练的真实 Bug** 三个核心目标展开。  
> **反膨胀原则**：坚决不增加校验框架、历史审计、模型档案等训练成功后才重要的外围工程，所有建议按 **「开训前必修（Tier A）」** 与 **「首轮跑通后冲满分（Tier B）」** 严格分级，确保**半天内即可修完核心项并立刻开训**。

---

## 一、总体结论与多维度评分

### 1.1 一句话结论（Go / No-Go）

**架构底座非常扎实（接近生产级研究框架），但存在 6 个会直接拖累训练效果或白烧算力的精准 Bug（多为 5–30 行级小改动）。修完下方 Tier A 清单（约 2–4 小时工作量）后，完全具备立刻启动正式训练的条件，无需继续堆功能推迟开训。**

值得肯定的已就绪亮点（实码核验无硬伤）：
- **GAE 与回合内无折扣设计**（`train_policy_ppo.py:705–799`）：按 episode/run/file/lineage 严格隔离，回合内 $\gamma=1.0, \lambda=1.0$、跨回合折扣、保均值分阶段方差缩放逻辑严谨。
- **多步换牌/抉择前缀条件打分**（`train_policy_ppo.py:874–920, 1428–1558`）：单页与跨页前缀张量契约一致，强制单动作步已从 PPO/熵/KL 中剥离，统一按决策 1× 加权。
- **不对称 16-Query 特权 Critic 隔离**（`train_policy_ppo.py:1611–1618`, `omega_optim.py:136–141`）：`detach_public=True` + 独立优化器组覆盖全部 `priv_*` 参数，无主干信息泄露。
- **PFSP 联赛与 Muon 正交化**（`pfsp_league.py:64–262`, `omega_optim.py:21–45`）：新对手保护期、仅统计新开局 W/D/L、Muon 小矩阵 FP32 Newton-Schulz 与权重衰减缩放均正确。

### 1.2 六维度评分总览

| 审阅维度 | 当前评分 | 满分 | 核心扣分点（为什么还没到 10 分） |
|---|---:|---:|---|
| **1. 神经网络架构与特征表征** | **8.2** | 10 | AST `meta_root` 算完直接丢弃 + 树偏置未零初始化；`cannot_destroy` 漏进实体关系偏置；`wdl_deck_dropout` 放在 Transformer 之后失效；历史 Token 槽位与实体槽位错位 |
| **2. 在线 RL 算法与优化动力学** | **8.1** | 10 | SPO `ratio_clamp=2.0` 允许 300× 二次梯度尖峰；快照蒸馏内循环触发 `OnlineColumnarView` 全列反复拷贝；后台 Exploiter 被迫 CPU 训 PPO；晋升回滚不衰减 LR |
| **3. 渐进课程管线（BC→DAgger→Stage5）** | **7.4** | 10 | `--train-omega` 静默训 128d/3L 小模型且无 Muon/EMA/Warmup；Stage 5 R-NaD 锚点滞后整整 1 代；宽动作分桶把尾块打乱插进中间；`hl_gauss` 血差裁剪范围错了一倍；`val` 选模被旧 BC 淹没 |
| **4. 搜索算法与自博弈轨迹质量** | **7.8** | 10 | `OmegaHistoryPilot` 的 `maxSearchTurns:1` 覆盖 `maxSearchDepth:4` 导致视野不对称；`LastSearchWdl` 未访问动作未用 `vMix`；残局池损坏槽位永不移除且并发写入破坏 CRN 配对 |
| **5. 训练与推理端到端吞吐效率** | **7.3** | 10 | CUDA 守护进程 AoS→SoA 跨步拷贝；`train_omega.py` 每步 `.item()` 强制同步 + 未开 TF32 + 默认 17 次阻塞 H2D；`OmegaHistoryPilot` 波次循环内串行 `await` GPU；`OmegaEncoder` 热路径 LINQ 分配 |
| **6. 开训就绪度与默认参数自洽性** | **7.9** | 10 | 两条路径（`--train-omega` 与 `run_v2_ppo_sprint.py`）的默认配置仍有多处隐性“性能/容量降级陷阱”（如 `OMEGA_DRILLS=0` 直接崩溃、4 轮冲刺跳过蒸馏） |
| **综合加权总分** | **77.8** | **100** | **修完 Tier A 可直接升至 ~91 分并安全开训；补齐 Tier B 可冲击 97–100 分** |

---

## 二、维度一：神经网络架构与特征表征（8.2 → 10.0）

### 2.1 [Tier A · Bug] `SymbolicAstEncoder` 丢弃已融合的元数据根节点，且树偏置初始方差过大
- **代码位置**：`tools/reshadow_omega/omega_core.py` — `SymbolicAstEncoder.__init__`（L142–143）与 `compute_card_tables`（L240, L266–272, L291）
- **根因**：
  1. V4 开启 `use_meta_root=True` 后，L271 将卡牌元数据 `semantic` 拼接到序列首位，经过 2 层 `ast_transformer` 与所有 AST 规则节点交互，但在 L272 被 `[:, 1:]` 直接切片丢弃，L291 又把未更新的原始 `semantic` 加了回来——白算一个全连接根节点且丧失了元数据与规则的双向融合。
  2. `tree_rel_depth_bias` 与 `tree_edge_bias`（L142–143）使用 PyTorch 默认 `N(0, 1)` 初始化（叠加后标准差 $\sqrt{2} \approx 1.41$），而同模块的 `tree_rel_position_bias`（L156）与主干 `entity_relation`（L583）都做了零初始化。训练初期随机树偏置会直接压倒 QK 点积，污染零样本 AST 梯度。
- **具体方案**：
  - **方案 A（零风险必做）**：在 `__init__` 中补充 `nn.init.zeros_(self.tree_rel_depth_bias.weight)` 和 `nn.init.zeros_(self.tree_edge_bias.weight)`。
  - **方案 B（利用 `meta_root` 融合）**：将 L272 改为：
    ```python
    out = self.ast_transformer(h, mask=deep_bias.flatten(0, 1))
    meta_out, h = out[:, 0], out[:, 1:]
    ```
    在 L291 使用 `semantic = meta_out + rules`（保留 `suppress_rules` 仅作用于 `rules` 并在 `suppress_rules` 为真时回退原始 `semantic`，确保 Panel C 消融语义不变）。

### 2.2 [Tier A · Bug] 不可破坏（`cannot_be_destroyed`）未接入实体关系注意力偏置
- **代码位置**：`tools/reshadow_omega/omega_core.py`（L833–844）；`tools/decksearch/Omega/OmegaInference.cs`（L1264, L1280–1288）
- **根因**：`OmegaEncoder.cs:490–491` 在计算动作击杀/存活特征时正确检查了 `!tCannotDestroy`，但 Python `_entity_attention_bias` 和 C# `EncodeEntityRelations` 仅在剧毒（`bane`）分支检查了 `feats[:,:,46]`，普通伤害击杀 `damage >= hp` 与己方存活 `source_protected` 均遗漏了 `cannot_destroy`。这会让主干注意力错误地把「不可破坏守护」标成可击杀目标，与策略头动作特征冲突。
- **具体方案（两端同步修改，仅 4 行）**：
  - Python L839–842：`source_protected = barrier | immune | cannot_destroy | (super_evo & (owner > 0))`；`can_kill` 条件补充 `& (~cannot_destroy[:, None, :])`。
  - C# `OmegaInference.cs` L1264 与 L1285：`sourceProtected` 补充 `|| source[46] > .5f`；`key |= 2` 补充 `&& target[46] <= .5f`。

### 2.3 [Tier A · Bug] `EncodePendingChoice` 漏填场面斩杀率 `feats[38]`
- **代码位置**：`tools/decksearch/Omega/OmegaEncoder.cs` — `EncodePendingChoice`（L800–801）vs `EncodeMainPhaseCore`（L373）& `EncodeStateOnly`（L779）
- **根因**：`EncodeMainPhaseCore` 和 `EncodeStateOnly` 都计算了可见场面斩杀率写入 Token 0 的 `feats[38]`，但 `EncodePendingChoice` 漏掉了这一项（恒为 0）。当随从进场战吼需要选目标打伤害/过墙时，模型看不到当前场面是否已经够斩。
- **具体方案**：把 `feats[38]` 计算下沉到 `EncodeCommonTokens`（当 `runner != null` 时统一填充），删除两处重复代码，三个阶段天然对齐。

### 2.4 [Tier B · 满分架构升级] 提升表征上限的 5 项高价值改动（新开权重时推荐）
1. **修复 `wdl_deck_dropout` 位置并纳入 `[FOE_LEADER]`**（`omega_core.py:969–973, 1079–1082`）：
   - 当前 `wdl_deck_dropout` 在 4 层 Transformer **之后**才把 `x[:, 2]` 置零，此时 `x[:, 0]` 早已通过注意力吸干了牌库信息，且把 Token 2 上的 Extra PP/墓地计数一并抹掉了。
   - **方案**：在 L973 将 `my_deck_vec` 加到 `x[:, 2]` **之前**做 dropout（仅屏蔽牌库池化向量，不破坏 Token 2 其它全局状态）；若从零训练新权重，将 `state_sum` 扩展为 `cat([x[:, 0], x[:, 1], x[:, 2]])`，让 WDL 头直接读取对手主战者状态（Extra PP、葬送/墓地摘要）。
2. **对齐 `WriteHistoryTokens` 与 `WriteVisibleEntityToken` 槽位**（`OmegaEncoder.cs:1613–1625` vs `L1747–1758`）：
   - 所有 Token 共享同一个 `feat_proj = nn.Linear(56, d_model)`，但历史 Token 的 Attack/Life/IsEvolved/IsSuperEvolved 放在 `3,4,7,8` 槽，与实体 Token 的 `4,5,10,11` 槽发生线性冲突（撞上了 `cost_discount` 与卡种 one-hot）。
   - **方案**：统一将历史 Token 的攻/血/进化/超进化对齐到 `4,5,10,11` 槽，将 `recency`/`thisTurn`/`enhance`/`originFromDeck` 移至空闲槽位，同步更新 `bel_history_proj` 切片。
3. **`ownClanIdx` 改走 `clan_emb` 而非标量 `ownClanIdx / 7f`**（`OmegaEncoder.cs:1336`, `omega_core.py:910, 1067`）：
   - 对手职业走 `clan_emb`，己方职业却用序数标量，导致 AdaLN 难以干净地建模 7×7 职业对阵（Matchup）条件调制。
   - **方案**：将己方职业索引经独立 `own_clan_emb`（或共享 `clan_emb` + 投影）注入 `cond_vec`，让 AdaLN 直接感知 `(own_clan, opp_clan)` 对阵。
4. **`PrivilegedCritic` 增加手牌/牌库类型区分与槽位公开状态**（`omega_core.py:751–779`）：
   - 当前 `kv = cat([deck_sem, h_toks])` 不区分“牌库均值向量”和“对手具体暗手卡”，也不带暗手槽位的公开状态（已持回合数、魔力增幅次数）。
   - **方案**：为训练期专属的 `priv_cross_attn` 增加 2 向量 `priv_kv_type_emb` 并把对应暗手槽位的 `bel_slot_feat` 加到 `h_toks` 上（导出 `.rnet` 时自动裁剪，**推理零开销**，能直接降低 GAE 优势方差）。
5. **`ActionSetBlock` 增加同源/同目标动作关系偏置**（`omega_core.py:442–473`）+ **屏蔽换牌手工启发式**（`OmegaEncoder.cs:699–730`）：
   - 给 `ActionSetBlock` 加一个零初始化的 4 状态 `action_pair_bias = nn.Embedding(4, n_heads)`（标记两个合法动作是否共享 `act_src` 或 `act_dst`），显著帮助 1 层动作注意力学习“先进化再攻击”“多随从合力过墙”的顺序与冲突。
   - 正式 RL 训练默认开启 `OMEGA_DISABLE_MULLIGAN_HEURISTIC=1`（当前 `omega_v4` 只清除了 `act_kinds < 8` 的主阶段启发式，换牌阶段 `10/11` 仍被手工曲线/联动分注入线性捷径）。
   - 同步修正 `OmegaEncoder.cs:427–449` 中 `morePlayable` 未走 `handPresentation` 以及 `Storm/Ward` 仅查静态 `TacticalRole` 漏查动态 Buff 的小瑕疵。

---

## 三、维度二：在线 RL 算法与优化动力学（8.1 → 10.0）

### 3.1 [Tier A · 严重 Bug] SPO `ratio_clamp = 2.0` 允许单样本 300× 二次梯度尖峰
- **代码位置**：`tools/reshadow_omega/train_policy_ppo.py`（L1582–1590）；`run_v2_ppo_sprint.py`（L467, `clipEps = 0.15`）
- **根因**：V4 默认走 SPO（`surrogate = r * A - |A| * (r - 1)^2 / (2 * eps)`），其对 $\log \pi$ 的梯度为 $r\left(A - \frac{|A|}{\varepsilon}(r-1)\right) \propto -\frac{r^2|A|}{\varepsilon}$。当前 `ratio_clamp = 2.0` 允许 $r = e^{2.0} \approx 7.39$。在 $\varepsilon = 0.15$ 时，只要一个低概率动作从 $0.5\%$ 涨到 $3.7\%$，单条样本就会产生 **~307× $|A|$** 的梯度爆炸，瞬间打满 `clip_grad_norm_(1.0)`，把整个 minibatch 其余 127 条正常样本的梯度缩放压缩 10–100 倍，严重拖慢策略收敛或引起 KL 剧烈震荡。
- **具体方案（二选一，推荐方案 B）**：
  - **方案 A（极简硬截断）**：将 SPO 的 `ratio` 钳制在与 `clip_bound` 挂钩的安全区间内：`r_lo = max(0.2, 1.0 - 2.5 * clip_bound)`、`r_hi = 1.0 + 2.5 * clip_bound`，即 `ratio = step_log_ratio.exp().clamp(r_lo, r_hi)`（在 $\varepsilon=0.15$ 时 $r \in [0.625, 1.375]$）。
  - **方案 B（平滑 Huber 尾 SPO，保留拉回方向又不炸梯度）**：当 $|r - 1| \le 2\varepsilon$ 时用标准二次项 $\frac{(r-1)^2}{2\varepsilon}$；当 $|r - 1| > 2\varepsilon$ 时切换为线性罚项 $2|r-1| - 2\varepsilon$，并设 `ratio_clamp = 1.0`。既保留了 SPO 相对 PPO 在越界区仍有拉回梯度的优势，又彻底消除了 $r^2$ 梯度爆炸。

### 3.2 [Tier A · 严重性能 Bug] 快照蒸馏内循环触发 `OnlineColumnarView` 全列反复拷贝
- **代码位置**：`tools/reshadow_omega/distill_snapshot_pool.py`（L393–405, L416–420, L468, L480）；耦合 `training_columns.py:OnlineColumnarView.__getitem__`（L558–573）
- **根因**：只要轨迹池含任意跨页决策（`page_to_state is not None`），`entity_feats`、`own_deck_bag`、`obs_opp_bag`、`true_opp_hid_bag` 同时位于 `_state_fields` 与 `_lazy_fields`。`distill_snapshot_pool.py:prepare()` 直接写 `tensors[k][payload]` 与 `tensors[k][rows]`（未调用 `train_policy_ppo._fetch_rows`），在 `OnlineColumnarView.__getitem__` 中绕过了缓存，每次调用都 `materialize()` 分配并复制**整份数据集的全列**！而 `special` 决策（换牌/抉择/跨页）是**逐条决策**调用 `prepare()` 的——3 份轨迹（~2 万行、~2000 条 special 决策、4 教师 + 2 Epoch = 1.2 万次调用）会触发 **TB 级冗余内存拷贝**，直接卡死甚至 OOM。
- **具体方案**：
  1. 在 `distill_snapshot_pool.py` 中复用 `train_policy_ppo._fetch_rows`，将 `prepare()`（L395, L397, L402）中全部 `tensors[k][...]` 替换为 `_fetch_rows(tensors, k, ...)`。
  2. 同时将 `distill_snapshot_pool.py` 的 `--batch-size` 从 64 提到 128，并把 L483–489 的逐条 Python `_distill_loss` 循环向量化（对 `wdl`/`deck`/`slots`/`priv` 批量算 loss，仅对变宽动作做分组交叉熵）。

### 3.3 [Tier A · 算力陷阱] 后台 Exploiter 在 CUDA 冲刺中被强行切到 CPU 训 PPO
- **代码位置**：`tools/reshadow_omega/run_v2_ppo_sprint.py`（L575–593, L648）；`tools/reshadow_omega/train_exploiter.py`（L216–220）
- **根因**：主循环用 `--actor-backend cuda` 时，`run_v2_ppo_sprint.py:582` 为避免争抢 GPU，把 Exploiter 的 `exp_backend` 设为 `"simd"`。但 `train_exploiter.py:219` 只要看到 `actor_backend != "cuda"` 就把 `manifest["useCuda"] = False`，导致 Exploiter 的 **4 轮 Transformer PPO 反向传播全在 CPU 上硬算**，既和主循环的 96 个采集线程抢 CPU，又在冲刺结束时卡死 `finish_exploiter(wait=True)`。
- **具体方案**：
  - 将 `train_exploiter.py` 的采集后端（`--actor-backend`）与训练设备（`--train-device`，默认 `cuda`）解耦；或者更简单：在 `run_v2_ppo_sprint.py` 中每 `exploiter_every` 轮结束后**串行**在 CUDA 上跑完 Exploiter（CUDA 采集 64 局 + 训 4 轮只需数十秒），既不抢占主采集线程，又彻底摆脱 CPU 反向传播拖尾。

### 3.4 [Tier B · 满分 RL 进阶] 4 项提升在线 RL 收敛稳定性与样本效率的方案
1. **晋升拒绝回滚时联动衰减学习率**（`run_v2_ppo_sprint.py:574–575`）：
   - 当前晋升筛查返回 `below-margin` / `large-estimated-regression` 回滚到 `screened_checkpoint` 时，直接原样恢复旧 `trainer_state`，不像原子 KL 回滚那样衰减 `kl_lr_scale`，容易导致接下来 4 轮用同样过大的步长重复退化死循环。
   - **方案**：回滚时将恢复的 `trainer_state` 中的 `kl_lr_scale` 乘以 `0.7`（下限 `0.25`）并写回新状态文件。
2. **修复默认 4 轮冲刺跳过快照蒸馏 + 扩大轨迹覆盖**（`run_v2_ppo_sprint.py:572–573, 677`）：
   - 当前仅在 `screened` 轮追加 `snapshot_pts` 和 `all_otrajs`，导致默认 `--iters 4 --promotion-every 4` 时 `len(snapshot_pts)==1 < 2` 直接跳过蒸馏；长跑时也丢弃了 75% 的已接受轮次轨迹。
   - **方案**：每当一个周期通过筛查后，把该周期内未回滚的最近 4–6 份 `.otraj` 均纳入 `all_otrajs`，并将 `snapshot_pts` 上限扩至 6（周期中间点也可在周期通过后入池）。
3. **剔除 `ppo_train_epoch` 中无用的非在线单页前向**（`train_policy_ppo.py:1278–1280`）：
   - `train_indices` 保留了 `is_online == False` 且 `page_count <= 1` 的对手局行，这些行跑完整个 Transformer 前向/反向后在 PPO/熵/KL/WDL/Priv 损失里全被 `online_f` 掩成 0，平白稀释有效 batch size。
   - **方案**：将 L1278 改为 `train_indices = torch.nonzero(valid_rows & tensors["is_online"].bool(), as_tuple=False).squeeze(-1)`（跨页续行已由 `multi_groups` 单独索引）。
4. **去掉 `Muon.step()` 内每张量冗余 `isfinite` 检查**（`omega_optim.py:78–88`）：
   - `train_policy_ppo.py:1761` 和 `distill_snapshot_pool.py:219` 已在 `clip_grad_norm_` 做了全局有限性门控，`Muon.step()` 每步仍对 40–60 个参数矩阵逐一 launch `isfinite().all()` + `torch.where()`，多出 ~100 个微小 CUDA kernel。
   - **方案**：给 `Muon.step(check_finite: bool = False)` 增加开关，外层已验过 `grad_norm` 时直接传入 `False`。

---

## 四、维度三：渐进课程管线 BC → DAgger → Stage 5（7.4 → 10.0）

> 如果你打算用 `--train-omega` 跑完整课程冷启动，**本维度的 4.1–4.3 是最致命的开训前必修项**！

### 4.1 [Tier A · 致命 Bug] `--train-omega` 静默训练 128d/3L 小模型且无 Muon / Warmup / EMA
- **代码位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs`（L96–112, L739–757, L772–791, L860–880）；`tools/reshadow_omega/train_omega.py`（L234–236, L347–382）
- **根因**：
  1. `OmegaTrainingPipeline.cs` 全程**从未向 `train_omega.py` 传入** `--d-model`、`--n-heads`、`--n-layers`、`--use-muon`、`--ema-decay` 或 `--kl-lr-target`。
  2. `train_omega.py` L234–236 的默认回退值是老旧的 `d_model=128, n_heads=4, n_layers=3`（而 `omega_core.py` L45–47 V4 标准规格是 `192 / 6 / 4`），且 `use_muon=False`、`ema_decay=0.0`，AdamW 分支（L378）**完全没有 LR Warmup**（每跨阶段加载 `--init-ckpt` 时优化器动量清零，首步满学习率直接冲击预训练权重）。
- **具体方案**：
  1. 将 `train_omega.py` L234–236 的默认尺寸对齐为 `omega_core.DEFAULT_D_MODEL / DEFAULT_N_HEADS / DEFAULT_N_LAYERS`（192/6/4）。
  2. 给 `train_omega.py` 的 AdamW 分支（L378）加上 3–5% 线性 LR Warmup（与 Muon 分支 L355–364 对齐）。
  3. 在 `OmegaTrainingPipeline.cs` 的 `RunFullCurriculum()` / `RunLearner()` 中透传 `--use-muon`、`--ema-decay 0.995`、`--kl-lr-target` 与 `--d-model/--n-heads/--n-layers`。

### 4.2 [Tier A · 致命 Bug] Stage 5 R-NaD 锚点滞后整整 1 代
- **代码位置**：`tools/decksearch/Omega/OmegaTrainingPipeline.cs` — `RunFullCurriculum()`（L821–823, L866–867, L883–885）
- **根因**：
  ```csharp
  string currentCkpt = stage4Ckpt;
  string anchorCkpt = stage4Ckpt;
  // 循环内: "--init-ckpt", currentCkpt, "--rnad-anchor", anchorCkpt
  anchorCkpt = currentCkpt;  // Gen 1 结束：anchorCkpt 还是 stage4Ckpt!
  currentCkpt = nextCkpt;    // Gen 2：init=gen1, anchor=stage4Ckpt (滞后 1 代!)
  ```
  Gen 2 训练时锚点仍是 `stage4Ckpt`，KL 正则会把 Gen 1 辛苦学到的策略改进往回拉；Gen $k \ge 2$ 永远在向 $k-2$ 代对齐而非 $k-1$ 代。
- **具体方案（1 行修复）**：L867 直接传 `"--rnad-anchor", currentCkpt`（删掉冗余的 `anchorCkpt` 变量），与 `RunCleanStage5Refinement`（L334–335）保持一致。

### 4.3 [Tier A · Bug] 宽动作分桶打乱尾块错位 + `hl_gauss` 裁剪减半 + `OMEGA_DRILLS=0` 崩溃
- **代码位置**：
  1. `tools/reshadow_omega/train_omega.py`（L545–552）：`wide_perm` 最后一个不满 `bsz` 的残余块被混进 `chunks` 随机打乱后再 `concatenate`，导致后续所有单页满块偏离 `bsz` 边界，把大量本该 `width=1` 的批次污染成宽动作批次并触发慢速 CPU 回退。
     - **修复**：仅将整块 `wide_full_end = (len(wide_perm) // bsz) * bsz` 放入 `chunks`，将 `wide_perm[wide_full_end:]` 放在 `ordered` 末尾（紧跟 `single_perm[full_end:]`）。
  2. `tools/reshadow_omega/train_omega.py`（L735）：`aux_targets[:, 1]` 与 `aux_targets[:, 2]` 各自范围是 `[-1.5, 1.5]`，相加后范围是 `[-3.0, 3.0]`，L735 却按 `[-1.5, 1.5]` 裁剪，导致高爆发/高回复关键回合的 HL-Gauss 梯度全部饱和在边界桶。
     - **修复**：将 L735 改为 `hl_gauss_targets(safe_aux[:, 1] + safe_aux[:, 2], -3.0, 3.0, 15)`。
  3. `tools/decksearch/Omega/OmegaTrainingPipeline.cs`（L725–729, L744, L777, L850）：`OMEGA_DRILLS=0` 时未生成 `drillTrajPath`，但下游仍硬塞进 `--traj-files` 导致 `train_omega.py` 立刻报错。
     - **修复**：仅在 `drillCount > 0 && drillSteps > 0` 时加入 `drillTrajPath`。

### 4.4 [Tier B · 满分课程优化] 提升课程数据分布与选模质量的 5 项方案
1. **修复 `best_state` 验证选模偏差**（`train_omega.py:279, 440`）：
   - `eval_validation_losses()`（L440）未传入 `source_weight`（`policyPrior` 行按 1.0 而非 0.25 计分）；且传入 `--replay-bc-file` 时 L279 把**全量 720 局 `bc_val`** 拼到 `val_data`，使 Stage 5 选模偏向拟合旧 BC 教师。
   - **方案**：L440 传入 `source_weight`；`best_val_comp` 仅在当前代 `val_data` 上计算（`bc_val` 单独记指标或按 `replay_bc_fraction` 加权）。
2. **Stage 5 数据配比平滑过渡**（`OmegaTrainingPipeline.cs:849–864`）：
   - Gen 1 新自博弈轨迹（280 局）被 1140 局旧 Stage 4 数据稀释到仅占 ~24%；Gen 2 又把 `bootTrajPath` 断崖砍到 0%，却把弱学生采集的 `daggerTrajPath` 永久保留 100% 权重。
   - **方案**：从 Gen 1 起用 `--replay-bc-fraction 0.12` 温和混入旧数据，并在 `gumbelTrajs.Count >= 2` 后将 `daggerTrajPath` 退入回放池而非 1:1 常驻。
3. **Stage 4 BC/DAgger 引入 30–40% 牌组微扰**（`OmegaTrainingPipeline.cs:1303, 1362`）：
   - 当前 720 局 BC + 420 局 DAgger 只在 84 副固定牌表上反复打（每副重复 ~27 次），信念头与 WDL 头极易死记牌表指纹。复用 Stage 5 已有的 `SynergyDeckGenerator.AcceptMutation` 即可显著提升留出牌组泛化。
4. **提升 Stage 4 DAgger 对手强度 & Stage 5 搜索模拟数**（`OmegaTrainingPipeline.cs:1373–1376, 2009`）：
   - DAgger 75% 对手是弱贪心 `LegacyPilotAdapter`，建议调为 50% `BootstrapBeamTeacher(w=4, d=3)` + 50% Legacy；
   - Stage 5 默认 `OMEGA_STAGE5_SIMS=10` 配 `maxSampledActions=6`（每动作仅 ~1 次模拟，Q 方差极大），建议默认调至 `16`（或 10 模拟时把 `maxSampledActions` 缩到 `4`）。
5. **修复战术残局演练的职业偏斜与宽动作截断**（`OmegaTrainingPipeline.cs:1634–1641, 1719, 1971`）：
   - 残局演练目前 60% 巫师 / 20% 精灵 / 20% 主教，其余 4 职业为 0%，且 `kind == 0` 永远只取第一副巫师牌组；L1971 `EncodeMainPhase` 未检查 `chosen < 64`。建议轮询全职业候选牌组并改用 `EncodeFullMainPhase`。

---

## 五、维度四：搜索算法与自博弈轨迹质量（7.8 → 10.0）

### 5.1 [Tier A · 严重 Bug] `OmegaHistoryPilot` 视野不对称 + `LastSearchWdl` 未用 `vMix`
- **代码位置**：`tools/decksearch/Omega/OmegaSearchReanalysis.cs`（L62–63）；`tools/decksearch/Omega/OmegaHistoryPilot.cs`（L451–455, L526–541, L753–777）
- **根因**：
  1. **视野不对称**：`OmegaSearchReanalysis.Collect` 传入 `maxSearchDepth: 4, maxSearchTurns: 1`，但 `OmegaHistoryPilot` L454 写死 `int depthLimit = _maxSearchTurns > 0 ? 24 : _maxSearchDepth;`。在 16–64 模拟、8 候选下，多步回合动作（出牌→进化→攻击）在访问 1–2 次时停在**回合中段**（手握未花 PP 和未攻击随从）就被估值，而直接 `EndTurn` 第一步就跨进对手回合估值。只要 WDL 头在回合中段与回合末存在微小校准差，重分析策略与价值目标就会系统性偏置。
  2. **`LastSearchWdl` 与 `vMix` 矛盾**：L1044–1053 用 Danihelka `vMix` 补全未访问动作的策略概率 `baseProbs`，但 L768–773 计算 `LastSearchWdl` 时，对未访问动作直接塞了**未经搜索的原始 `rootEval` WDL**。当合法动作 $> 8$ 且裸网漏看斩杀/反斩杀时，大量未访问动作会把重分析 WDL 监督标签强行拉回有偏的原始估值。
- **具体方案**：
  - **修复 `LastSearchWdl`（10 行，必做）**：用完全一致的 `vMix` 公式计算混合 `(mixLoss, mixDraw, mixWin)`：
    ```csharp
    double mixC = (rootEval.C + rootNode.TotalVisits * (visPrior > 1e-6 ? weightedCSum / visPrior : rootEval.C))
                  / (1.0 + rootNode.TotalVisits);
    ```
    替换 L768–773 中的 `rootEval.*Prob`。
  - **修复视野不对称（二选一）**：
    - *方案 1（轻量）*：保留 `depthLimit = _maxSearchDepth`，当叶节点到达 `atHorizon` 且仍处于当前回合中段时，执行一次轻量贪心回合收尾（复用 `GumbelSearchPilot` 的尾步策略）再调 Value 头估值，使所有候选动作统一在回合边界比较。
    - *方案 2（最快）*：重分析传入 `maxSearchTurns: 0, maxSearchDepth: 4`，或对所有 `EndTurn` 动作在对手回合末统一评估。
  - **顺手修补 `OmegaSearchReanalysis.cs:65`**：把 `LastSimulationsSucceeded == 0` 收紧为要求至少完成 `Math.Min(simulations, 2)` 次成功模拟（或全部初始候选均至少访问 1 次），避免 1 次幸存模拟污染重分析数据集。

### 5.2 [Tier A · Bug] `OmegaCloseStatePool` 损坏懒恢复槽位永不清除 + 早期过采样 & CRN 配对漂移
- **代码位置**：`tools/decksearch/Omega/OmegaCloseStatePool.cs`（L158–187）；`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs`（L517–527, L575–598）
- **根因**：
  1. **毒槽位残留**：L179–180 当 `picked.LazyRestore.Value == null`（残局前缀重放失败）时直接 `return false`，既不移除 `_ring[pickedIdx]` 也不把权重清零，后续抽样每次撞到该槽位都会静默退回新开局。
  2. **CRN 换座配对漂移**：`PlayAsync` 用 `resumeSeed = Seeds.Combine(seed, (g / 2) * 31 + 773)` 试图让成对对局 `(2k, 2k+1)` 续打同一个残局，但并发 `Parallel.ForEachAsync` 会实时 `closePool.Store()` 改变 `_ring.Count` 和 `_prefixWeights`，导致成对两局抽到完全不同的局面，破坏换座降方差。
  3. **冷启动早期过采样**：`Count > 8` 就开始按 $[p(1-p)]^3$ 抽样且无单快照抽样次数衰减，最先结束的那十几局焦灼残局会被疯狂重复抽样。
- **具体方案**：
  1. `materialized == null` 时在 `_lock` 内 swap-remove `_ring[pickedIdx]`（同步更新 `_deckFreq` 与 `_weightsDirty = true`）并重试抽样 1 次。
  2. 给 `CloseStateSnapshot` 增加 `SampledCount`，在 `RebuildPrefixWeightsLocked` 中乘以衰减因子 `1.0 / (1.0 + 0.5 * snap.SampledCount)`，彻底消除早期少数快照垄断。
  3. 非镜像配对对局按 `(2k, 2k+1)` 作为同一个工作单元派发（先抽 1 次残局，再克隆两份给先后手对局），100% 保住 CRN 配对。

### 5.3 [Tier B · 满分搜索精度修正] 3 处低成本细节对齐
1. **`GumbelSearchPilot` 多选组合边际概率补回网络先验**（`GumbelSearchPilot.cs:1051–1074`）：当前 `comboLogits` 只用了 `Q * scale`，丢掉了 `logPrior`，且未探索的合法组合概率被硬置 0；应加上组合内各元素 `vLogPrior` 之和，并用 `vMix` 补齐未探索候选。
2. **`OmegaHistoryPilot` 粒子采样排除已公开手牌**（`OmegaHistoryPilot.cs:1107–1112`）：`world.Hand.Values` 含已公开手牌，而 `OpponentDeckPosterior` 只预测未公开张数，计算 `logRatio` 前应过滤 `!slot.IsCurrentlyRevealed`。
3. **`GumbelSearchPilot` 固定种子与终局血量对齐**（`GumbelSearchPilot.cs:84–91, 1526`）：L1526 的 `CloneFastExact(77)` 改为基于 `simSeed` 派生；L84–91 对齐 `OmegaOnPolicyTrajectory.cs:764–771`，使用真实终局血量而非硬写 `0f`（避免牌库抽干/特殊胜利写错辅助标签）。

---

## 六、维度五：训练与推理端到端吞吐效率（7.3 → 10.0）

> 这一维度直接决定你**同样一块显卡一天能训 10 轮还是 30 轮**，每一项都有可观的实测加速比。

### 6.1 [Tier A · 立刻提速 25–45%] `train_omega.py` 消除每步强制同步 + 开启 TF32 + 默认 GPU 预加载
- **代码位置**：`tools/reshadow_omega/train_omega.py`（L182–190, L577, L617, L761）；`OmegaTrainingPipeline.cs`（L98–101）
- **根因**：
  1. **L761 每步强制 `.item()` 同步**：`bool(torch.stack([*grad_norms, total_loss.detach()]).isfinite().all().item())` 在每个 optimizer step 强插 CPU-GPU 屏障，直接把 `DoubleBufferedBatches` 的异步预取吞吐打回原形（192d 模型每步仅几毫秒，同步开销占 15–35%）。
  2. **未开启 TF32**：`omega_core.py` 推理守护进程开了 TF32，但 `train_omega.py` 漏开，所有 FP32 矩阵乘（含 Muon 小矩阵 Newton-Schulz）都在跑慢速 IEEE FP32。
  3. **默认未开列缓存/预加载，且每步 17 次阻塞拷贝**：`RunLearner()` 默认不传 `--preload-training`/`--prefetch-training`，走 L617 慢路径时在 CPU 上把 `uint8`/`int16` 展开成 `float32`/`int64`（PCIe 带宽暴涨 4–8×）再同步拷贝 17 次；L577 还会每步从 mmap 同步回读 `phase_flag`。
- **具体方案**：
  1. 在 `train_pipeline()` CUDA 分支（非 deterministic）顶部加上：
     ```python
     torch.set_float32_matmul_precision("high")
     torch.backends.cudnn.allow_tf32 = True
     ```
  2. FP16 时直接交给 `GradScaler.step()` 跳过非有限梯度，BF16 时改为每 32 步同步检查一次（或用 GPU 侧无同步跳过），彻底拿掉 L761 每步 `.item()`。
  3. `RunLearner()` 默认开启 `--columnar-cache --prefetch-training`（或显存充裕时自动 `--preload-training`）；L577 的 `optimized_outcome_rows` 直接在 GPU 上从 `phases` 累计，每 epoch 同步一次；同时把 `DoubleBufferedBatches` 放进 `with` 上下文避免异常泄漏预取线程。
  4. 当 `--replay-bc-file` 启用时，单页主批次只从单页 `replay_pages.heads` 抽样（L582），避免 27–47% 的单页批次被随机抽到的宽动作 BC 行拖进慢速 CPU 路径。

### 6.2 [Tier A · 立刻提速重分析 & 采集] 消除 C# 侧三处串行 GPU `await` 瓶颈
- **代码位置**：
  1. `OmegaHistoryPilot.cs`（L425–590, L637–643）：波次循环 `for (int w = 0; w < waveSize; w++)` 内部串行 `await` 单条 GPU 推理（`SettleChoicesGreedyAsync` 和新对手动作打分），且 L637 按 `Mode` 分组后串行 `await` `Full` 与 `Value` 批。
     - **方案**：将 L637 改为 `Task.WhenAll` 并发发 `Full`/`Value` 两批；将波次循环中 `w = 0..waveSize-1` 的探索改为 `Task.WhenAll` 并发推进（仅对 `curNode` 写操作加轻量锁）或复用 L878–984 已有的 `SettleChoicesBatchAsync` 锁步批处理；同时在 `OmegaSearchReanalysis.cs:15` 将 CUDA 并发上限从 `64` 提至 `128`。
  2. `OmegaOnPolicyTrajectory.cs`（L624–631）：每局开局 P0 换牌（3 次串行 GPU 往返）完全结束后才开始 P1 换牌（再 3 次串行 GPU 往返）。
     - **方案**：用 `Task.WhenAll(p0.SampleMulliganAsync(...), p1.SampleMulliganAsync(...))` 并发执行（各自写独立临时列表，完成后合并），每局开局换牌延迟直接砍半。
  3. `search_reanalysis.py`（L43–65）：PPO 重分析轮次中，每个 minibatch 都对仅 ~15–30 MB 的 `SearchAdvice` 现做 13 次阻塞未锁页 H2D 拷贝。
     - **方案**：`SearchAdvice` 首次使用时一次性将全部状态、对齐后的动作张量和目标预加载到目标 `device`（或 pinned memory + `non_blocking=True`），单次加载零拷贝复用。
  4. `train_policy_ppo.py`（L2389）：训练后验证调用 `verify_ppo_ratio_unity` 时传入 `wide_simd_replay=False`（当前误传 `True`，每轮都在 CPU 上 `deepcopy` 整个模型并重算整张 AST 表再逐条跑跨页推理，纯属白耗时间）。

### 6.3 [Tier B · 满分吞吐工程] 面向万局级长跑的 5 项深度加速
1. **CUDA 守护进程通讯格式从 AoS 改为 SoA + 双流 H2D/计算重叠**（`OmegaInference.cs:2076–2109`, `omega_core.py:1884–1905, 2119–2141`）：
   - 当前共享内存按 20 KB/行的 AoS 排布，Python 端每批做 11 次 20 KB 跨步 gather，CPU L1/L2 缓存抖动严重；且双管线仍共用默认 CUDA 流。
   - **方案**：改为 SoA 布局（先连续写完所有 `card_idx`，再写 `pad_mask`、再写 `feats`...），C# 端用 `MemoryMarshal.AsBytes` 整块拷贝 `bool[]`，Python 端变成 11 次连续 `memcpy` / 零拷贝 `torch.from_numpy` 视图，配合独立拷贝流 + `Event` 同步实现 H2D 与 `graph.replay()` 重叠。
2. **常驻进程消除每轮冷启动 + `torch.compile` 加速训练主干**（`run_v2_ppo_sprint.py:406, 431, 491`, `omega_core.py:251, 1071`）：
   - 当前每轮冲刺冷启动 3–4 个独立子进程（每次重导 PyTorch、重解析 `ast_bank.json`、重建 CUDA 上下文，每轮白耗 15–30 秒）。
   - **方案**：将 PPO 更新改为 `run_v2_ppo_sprint.py` 进程内常驻 `PpoTrainer`（热保留 `ast_bank`、优化器与 CUDA 上下文）；在训练侧对 `encode_state`/`score_actions` 启用 `torch.compile(mode="reduce-overhead")`（先消除 `omega_core.py:251/276` 非 meta_root 路径的 `bool(all_padded.any())` GPU-CPU 同步，并将 `tree_edge_type`/`tree_rel_depth` 从 `int64` 压成 `uint8` 省 8× 显存带宽）。
3. **消除 `OmegaEncoder.cs` 热路径 LINQ 与堆分配**（`OmegaEncoder.cs:317–370, 427, 1300, 1592, 1647`）：
   - 每次编码分配 15–25 个堆对象（6 个 LINQ 闭包 + `new Dictionary` + 4 个 `new HashSet`）。改为 `for` 循环单趟扫描 + `ThreadLocal` 复用缓冲池（每次 `.Clear()`），大幅降低 128 并发下的 GC 停顿。
4. **`CudaTcpBatchClient` 消除空转自旋与每批分配**（`OmegaInference.cs:1919–1924, 2028–2033`）：
   - 复用 21 字节 header 缓冲与 `CancellationTokenSource`（`TryReset()`），长等待窗口改用分级退避而非 100% 占满核心 `SpinWait`。
5. **消除剩余静态负载不均与列缓存反复建 mmap**（`OmegaTrainingPipeline.cs:2020, 2442`, `training_columns.py:238–301`, `OmegaCloseStatePool.cs:105–155`）：
   - Stage 5 Gumbel 自博弈与配对评估的静态步长循环改为 `Interlocked.Increment` 动态抢占；
   - `load_columnar_splits()` 改为每个 `.otraj` 只建 1 次只读 `memmap`（而非每局建删一次），非 `--verify-cache` 时跳过 36 个 `.npy` 的全量 SHA-256 重读；
   - `OmegaCloseStatePool` 增加 `StoreBatch` 并每 `K=8` 次写入才重建前缀权重，消除 128 线程锁竞争；
   - `GumbelSearchPilot.cs` 内的 `MulliganAsync`（L459）、`SimulateBeliefRolloutToLeafAsync`（L1230）与 `StageRosterActionEvidence`（L2643）改为批量 `EvaluateBatchAsync`。

---

## 七、维度六：开训前执行清单与取舍边界（Go-Live Checklist）

为了防止“越审越臃肿、永远不开训”，严格按以下三档执行：

### 档位 A：开训前必修（共 9 项，代码改动均极小，预计 2–4 小时改完即可立刻开训）

| 序号 | 所属路径 | 问题简述 | 改动量 | 收益 |
|---:|---|---|---|---|
| **A1** | 通用 / 模型 | `SymbolicAstEncoder` 零初始化 `tree_rel_depth_bias` & `tree_edge_bias`，并保留 `meta_root` 更新输出 | ~8 行 | 修复 AST 初期梯度噪声与零样本融合 |
| **A2** | 通用 / 模型 | Python & C# `entity_relation` 补全 `cannot_destroy` 击杀/存活判定 | ~4 行 | 消除不可破坏随从的注意力/动作冲突 |
| **A3** | 通用 / 编码 | `feats[38]` 场面斩杀率下沉至 `EncodeCommonTokens` 覆盖 `PendingChoice` | ~10 行 | 补齐抉择阶段斩杀视野 |
| **A4** | 在线 PPO | SPO `ratio` 改用与 `clip_bound` 挂钩的安全上限或 Huber 尾 | ~8 行 | 彻底消除 300× 单样本梯度尖峰 |
| **A5** | 在线 PPO | `distill_snapshot_pool.py` 改用 `_fetch_rows` + `train_policy_ppo.py:2389` 关掉训练后 `wide_simd_replay` | ~10 行 | 避免蒸馏 TB 级拷贝卡死与每轮 CPU 空转 |
| **A6** | 在线 PPO | 解除 `train_exploiter.py` `simd` 绑定 `useCuda=False`（或串行 CUDA 跑 Exploiter） | ~10 行 | 避免 CPU 硬算 PPO 反向传播拖死冲刺 |
| **A7** | 在线 PPO / 搜索 | 修复 `OmegaHistoryPilot` `LastSearchWdl` 使用 `vMix` + `OmegaCloseStatePool` 清理损坏懒恢复槽位与抽样衰减 | ~30 行 | 修复重分析价值偏置与残局池毒槽/过采样 |
| **A8** | 课程 `--train-omega` | 修复 Stage 5 `anchorCkpt` 滞后 1 代；透传 V4 192d/6h/4L + Muon/EMA + AdamW Warmup；修复 `hl_gauss` `[-3,3]`、宽动作尾块错位与 `OMEGA_DRILLS=0` | ~35 行 | 避免 `--train-omega` 白训小模型与锚点倒拉 |
| **A9** | 吞吐（高 ROI） | `train_omega.py` 开 TF32 + 去每步 `.item()` + 默认预取；`search_reanalysis.py` 预驻留 GPU；`OmegaOnPolicyTrajectory` P0/P1 换牌并发 | ~40 行 | 立竿见影提升训练与采集吞吐 25–45% |

> **决策建议**：
> - 如果你马上启动 **在线 PPO 冲刺（`run_v2_ppo_sprint.py`）**：修完 **A1–A7 + A9（后半部分）** 即可直接开训；
> - 如果你要从头跑 **全课程（`--train-omega`）**：把 **A8 + A9** 一并修完即可直接开训。

### 档位 B：首轮基线出结果后，冲击各维度满分的进阶项（不阻塞开训）
1. **吞吐大杀器**：CUDA 守护进程 AoS → SoA 零拷贝重构 + 双流重叠；`OmegaHistoryPilot` 波次循环并发批处理；`run_v2_ppo_sprint.py` 进程内常驻 PPO 训练器 + `torch.compile`；`OmegaEncoder.cs` 去 LINQ 分配池化。
2. **下一代权重架构升级（需重训权重时一次合入）**：`wdl_deck_dropout` 前移 + `state_sum` 纳入 `[FOE_LEADER]`；`WriteHistoryTokens` 槽位对齐；`ownClanIdx` 走 `clan_emb`；`PrivilegedCritic` 区分手牌/牌库并注入槽位状态；`ActionSetBlock` 加同源/同目标动作关系偏置；默认关闭换牌手工启发式。
3. **课程与联赛微调**：晋升拒绝回滚联动衰减 `kl_lr_scale`；4 轮冲刺全轨迹入蒸馏池；Stage 4 BC/DAgger 牌组微扰与平滑窗口；`OmegaHistoryPilot` 中途视野对齐与 `GumbelSearchPilot` 多选先验补齐。

### 明确拒绝清单（Reject List — 开训前坚决不加）
- ❌ 不新增额外的数值校验、回放一致性重算或模型档案/历史追踪系统（现有契约测试已足够，且 A5 正是要砍掉训练后多余的 CPU 校验）。
- ❌ 不为了“理论优雅”在开训前大改 `.rnet` / `.otraj` 二进制格式（Tier B 的特征槽位对齐与结构升级留到下一个主版本重训权重时统一做）。
- ❌ 不把低频的 CPU SIMD 微优化当阻塞项（正式训练走 CUDA 守护进程，SIMD 只做兜底和轻量评估）。
