# 248 · Reshadow-Omega 训练前多维度代码审阅与满分优化方案

> **审阅定位**：开训前（Pre-Training）源码级独立审阅。严格聚焦**模型表征、RL 算法数学、搜索/自博弈采样质量、跨语言推理对齐、端到端训练与采集吞吐**以及**直接拖累训练或导致崩溃/静默退化的 BUG**。
> **取舍原则**：不增加校验器、历史日志、模型档案/注册表等训练成功后才重要的外围设施；优先给出**低侵入、不破坏现有 `RNETv219`/`OTRAJ` 契约、改完即可立刻开训**的具体代码级方案，并明确区分「开训前必改（P0）」「高 ROI 提效提速（P1）」「跑通后再打磨（P2）」与「明确不做」。

---

## 一、多维度综合评分总览

| 审阅维度 | 权重 | 当前得分 | 满分差距核心归因 |
|---|---:|---:|---|
| **1. 神经网络架构与状态/动作表征** | 20% | **8.0 / 10** | 信念 `pos_weight=2.0` 导致后验系统性虚高 20%–100%；`card_threat` 漏掉全部破坏牌与疾驰赋予牌；`wdl_deck_dropout` 放置位置失效；特权 Critic 丢失暗手动态状态（增幅/融合） |
| **2. 强化学习算法与训练稳定性** | 25% | **7.2 / 10** | 宽动作 SFT 与 V4 快照蒸馏各存在 1 处必现崩溃；SPO `ratio_clamp=4.0` 可引发万倍单样本梯度劫持；强制 1-action 稀释策略/KL；小样本阶段优势归零；默认晋升门禁会放行明显退化模型 |
| **3. 搜索、信念推演与自博弈质量** | 20% | **7.0 / 10** | `OmegaHistoryPilot` 残留 `leafPages` 会用祖先 NN 估值**覆盖真实终局胜负**（直接污染重分析标签）；定向对阵打破 4 局配对块；残局池陈旧胜率与冷启动占满导致策略分布滞后 |
| **4. 推理引擎、IPC 与数值对齐** | 15% | **6.8 / 10** | 纯在线 CUDA 采集被强制锁死在严格 FP32（关掉了 BF16/FP16 与 TF32）；CUDA Graph LRU 淘汰与异步 D2H 拷贝存在 Use-After-Free 竞态；120s 租约与 15s 超时冲突；Windows `.ipc` 清理未捕获 `UnauthorizedAccessException`；SIMD 槽位容量投影与 Python 存在数值分歧 |
| **5. 端到端训练与采集吞吐效率** | 15% | **6.5 / 10** | 64 局硬波次屏障造成长尾饥饿且闲置一半 CUDA 并发；每轮启动同步重放 2048 条前缀；PPO 每 batch 同步 `.tolist()` 阻塞 GPU 且对无效/非在线行做无用前向；数据预取在 CPU 侧膨胀 2–4× PCIe 带宽 |
| **6. 开训就绪度与工程收敛性** | 5% | **7.5 / 10** | 主链路架构非常完整、测试覆盖好，但存在数个「一开长训必炸或暗中拖慢 4–8×」的致命细节，必须在首轮正式大训前定点清除 |
| **加权总分** | **100%** | **72.3 / 100** | **修完 P0（约 0.5–1 天）可达 ~88/100 安心开训；补齐 P1/P2 可达 98–100/100** |

> **正面基线确认（已核实无 Bug，无需动）**：
> - `omega_optim.py` 的 `HybridMuonAdamW` / `Muon`（QKV 分块正交化、weight decay 缩放对齐、零初始化参数分流到 `adam_nodecay`）数学自洽。
> - `train_policy_ppo.py` 的独立特权 Critic（`detach_public=True`、更新前预计算 `initial_values`、EV 回退保护）无梯度泄露。
> - `RNETv219` 权重导出/导入字节对齐、`entity_relation` 键位无碰撞、融合 3×22 位掩码、暗手期望 STE 与 `smoothed_wdl_cross_entropy` 实现正确。

---

## 二、逐维度问题诊断与满分具体方案

---

### 维度 1：神经网络架构与状态/动作表征（当前 8.0 / 10）

#### 1.1 [CRITICAL] `belief_deck_loss` 使用 `pos_weight=2.0` 破坏连续概率校准，导致 `deck_posterior` 系统性虚高 +20%～+100%
- **定位**：`tools/reshadow_omega/omega_core.py:725-730`（`ReshadowOmegaModel.belief_deck_loss`）
- **根因**：
  ```python
  loss = F.binary_cross_entropy_with_logits(
      logits.float(), fractions, pos_weight=fractions.new_tensor(2.0), reduction="none")
  ```
  对于连续目标比例 $y = \text{fractions} \in [0, 1]$，加权 BCE $-2y\log p - (1-y)\log(1-p)$ **不是严格正常评分规则（Proper Scoring Rule）**，其贝叶斯最优解为 $p^* = \frac{2y}{1+y} \neq y$：
  - 真实带 1 张（$y=1/3$）$\rightarrow p^* = 0.50 \rightarrow$ 预测 **1.50 张（+50%）**；
  - 真实带 2 张（$y=2/3$）$\rightarrow p^* = 0.80 \rightarrow$ 预测 **2.40 张（+20%）**；
  - 低概率卡（$y=0.10$）$\rightarrow p^* = 0.182 \rightarrow$ 预测 **+82%**。
  膨胀的 `deck_posterior` 直接进入 `prior_log`、`project_slot_capacity` 容量上限以及 C# 搜索的决定化采样，使搜索系统性高估冷门卡与残余张数。
- **具体方案**：
  - 将 `pos_weight=fractions.new_tensor(2.0)` 改为标准无偏 BCE（移除 `pos_weight`）。若担心信念梯度过小，在训练循环中调大 `belief_loss_weight` 标量系数，而非扭曲损失函数最优解。

#### 1.2 [CRITICAL] `card_threat` 的 `"act_destroy_"` 规则匹配为死代码，漏掉全部破坏解场与疾驰赋予卡
- **定位**：`tools/reshadow_omega/omega_core.py:579-583` 对照 `tools/decksearch/AstCardRoleScanner.cs:185, 192`
- **根因**：
  - `omega_core.py` 用 `startswith(("act_damage_opponent_", "act_damage_any_all", "act_destroy_", "act_move_banished_"))` 和 `== "kw_storm"` 标记威胁牌。
  - 但 `AstCardRoleScanner.cs:192` 实际生成的破坏 AST token 是 `Act_Move_{mv.ToZone}_{mv.IsDestroy}`（如 `Act_Move_Cemetery_True`），**从未生成过 `act_destroy_*`**；赋予疾驰的 token 是 `Act_Kw_Grant_storm`（`AstCardRoleScanner.cs:185`）。导致全部硬解/扫场破坏卡与疾驰赋予卡的 `card_threat == 0.0`，直接削弱 `bel_slot_risk` 的威胁质量特征。
- **具体方案**：
  ```python
  threat_ids = {
      tid for key, tid in ast_bank["tokenVocab"].items()
      if key.lower() in ("kw_storm", "act_kw_grant_storm")
      or key.lower().startswith(("act_damage_opponent_", "act_damage_any_all", "act_move_banished_"))
      or (key.lower().startswith("act_move_") and key.lower().endswith("_true"))
  }
  ```

#### 1.3 [CRITICAL] `wdl_deck_dropout` 在 Transformer 之后才清零 Token 2，无法阻止 Token 0 偷记牌表
- **定位**：`tools/reshadow_omega/omega_core.py:954-958, 1065-1066`
- **根因**：`my_deck_vec` 在第 958 行就加进了 `x[:, 2, :]`，随后经过全部 4 层 Transformer，Token 0（`[CLS_GLOBAL]`）已经通过自注意力完整吸收了 Token 2 的牌表信息。第 1065 行在 `final_ln` 之后再对 `x[:, 2]` 置零形同虚设。
- **具体方案**：
  - 在第 958 行加到 `x[:, 2, :]` **之前**就对 `drop_deck` 样本清零 `my_deck_vec`（保留 `x[:, 2, :]` 的其余通用特征与墓地特征，或同步在 `V2TransformerBlock` 中屏蔽 Token 0 对 Token 2 的注意力）。

#### 1.4 [HIGH] 特权 Critic 丢失对手暗手动态状态（增幅/融合/在手回合），且池化权重未依赖交叉注意力输出
- **定位**：`tools/reshadow_omega/omega_core.py:732-791, 798-814`（`compute_privileged_wdl`, `_critic_context`）
- **根因**：
  1. `h_toks = full_emb[h_ids]`（761 行）仅输入对手暗手卡牌的静态基础嵌入，完全丢弃了 `zone == 5` 槽位上已经编码好的 16 维动态信息（`TurnsHeld`、`KeptInMulligan`、`SpellboostCountReceived`、`FuseCountOnSlot`）。在巫师增幅/融合对局中，特权 Critic 分不清一张 0 费增幅终端和一张卡手的 18 费牌，直接拉高 GAE 方差。
  2. `priv_query_pool(q)`（774 行）只用未做交叉注意力的公开 Query `q` 算池化权重，无法把注意力集中到「恰好被对手暗手斩杀/解场命中的关键公开实体」上。
- **具体方案**：
  - 在 `_critic_context` 中顺带传递暗手槽位特征 `entity_feats[:, hidden_slots, 24:40]`，用现有 `self.bel_slot_feat`（或轻量线性层）投影后加到 `h_toks` 上；
  - 将 `priv_query_pool` 输入改为 `attn_ctx`（或 `q + attn_ctx`）。（特权头导出时裁剪，**完全不影响 `RNETv219` 契约**。）

#### 1.5 [HIGH] `own.ExArea` 实体特征缺失减费/可出牌状态 + 3 处战术后果特征 Bug
- **定位**：`tools/decksearch/Omega/OmegaEncoder.cs:401, 484, 821, 1695-1706`
- **根因**：
  1. `WriteVisibleEntityToken:1695` 仅对 `e.Zone == ZoneRef.Hand` 计算 `EffectiveCost`、`isPlayableNow` 和 `playMode`，导致己方 `ExArea` 卡牌永远报告基础费用、`isPlayableNow = 0`、`playMode = 0`，与动作头信息矛盾。
  2. `EncodeMainPhasePaginated:484` 计算攻击后 `remFoeAtk` 时，仅判断 `!has(targ, CannotAttackKeyword)` 漏掉了 `!has(targ, CannotAttackNextTurnKeyword)`，而 `foeBoardAtk`（310 行）已排除后者，导致击杀被锁随从时**重复扣减攻击力**，低估对手下回合斩杀威胁。
  3. `EncodeMainPhasePaginated:401` 计算 `morePlayable` 仅查 `EffectiveCost(h) <= remPp`，忽略激奏/结晶费用；`EncodePendingChoice:821` 计算 `foeBoardAtk` 漏掉 `CombatDamageByLifeKeyword` 与 `MaxAttacksPerTurnKeyword`。
- **具体方案**：
  - 1695 行扩展为 `e.Zone is ZoneRef.Hand or ZoneRef.ExArea`；
  - 484 行补上 `&& !has(targ, ids.CannotAttackNextTurnKeyword)`；
  - 抽取统一 `ComputeFoeBoardAttack` 辅助函数供主阶段与抉择阶段共用；手牌最小可出费用（含激奏/结晶）在动作循环外预计算一次。

#### 1.6 [HIGH/MEDIUM] 零样本信念退化与表征细节补齐（达到 10/10）
- **`bel_obs` 缺失 `id_dropout`**（`omega_core.py:878-894`）：`bel_deck` 和 `bel_prototypes` 都做了卡级 `id_dropout`，但 `bel_obs(obs_opp_bag / 3.0)` 未做，导致其死记硬背已见卡 ID 而饿死 `bel_sem_proj` 与 `bel_history_proj` 的梯度。**修复**：训练期 `use_id_drop` 时对 `obs_norm` 乘以同样的卡级 dropout 掩码。
- **墓地摘要空间对齐**（`omega_core.py:965`）：`cemetery_emb` 使用了未过 `full_norm` 的 `ast_only_emb[safe]`，而其他实体 token 均在 `full_norm` 空间。**修复**：改为 `self.ast_enc.full_norm(ast_only_emb[safe])`（保持零样本安全）。
- **类别标量线性编码**（`OmegaEncoder.cs:397, 816, 1302`, `omega_core.py:1054`）：`ownClanIdx / 7f`、`playMode / 4f`、`prompt.Kind / 6f` 被线性投影，强加伪序关系；且 `EncodePendingChoice` 把抉择元数据写在 Token 2 而非 Token 0，导致 AdaLN `cond_vec` 无法感知抉择类型。**修复（P2，需配合新训练）**：在 `encode_state` 中提取 `own_clan` 查独立 `own_clan_emb` 并注入 `cond_vec`，同时在 `EncodePendingChoice` 将抉择类型同步写入 Token 0 或单独嵌入。
- **`DeckAttentionPool` 张数偏置**（`omega_core.py:401`）：`log1p(own_deck_bag)` 给出 1/2/3 张权重比 `2:3:4`，改为 `torch.log(own_deck_bag.clamp_min(1.0))` 才是精确 `1:2:3` 线性计数加权。

---

### 维度 2：强化学习算法与训练稳定性（当前 7.2 / 10）

#### 2.1 [CRITICAL] 宽动作（>64）课程训练必现 `AttributeError` 崩溃
- **定位**：`tools/reshadow_omega/train_omega.py:522-528` & `tools/reshadow_omega/training_columns.py:46-54`
- **根因**：只要训练集出现任意 1 条超过 64 个合法动作的决策，`train_pages.wide` 非空，第 524 行就会执行：
  ```python
  single_mask = train_pages.counts[train_pages.heads] <= 1
  ```
  但 `DecisionPages.__init__` 根本没有定义 `self.counts` 属性（`counts` 只是局部变量），且即使挂上去，其长度是 `len(heads)` 而 `train_pages.heads` 存的是行号，依然会 `IndexError`。另外把全部宽动作集中排在每个 epoch 末尾，会使每轮最后几个 batch 全部是后期满场盘面，造成梯度分布偏移。
- **具体方案**：
  ```python
  single_mask = np.fromiter(
      (int(h) not in train_pages.wide for h in train_pages.heads),
      dtype=bool, count=len(train_pages.heads),
  )
  ```
  并先按 batch 大小切分单页/宽页块，再**打乱 batch 顺序**交错训练，消除 epoch 尾部偏移。

#### 2.2 [CRITICAL] V4 快照池蒸馏必现 `IndexError` 崩溃
- **定位**：`tools/reshadow_omega/distill_snapshot_pool.py:82-92, 162-179`
- **根因**：`_belief_masks` 返回的 `slot_candidates` 形状为 `[B, 1, C]`，`hidden` 形状为 `[B, 64]`。当 V4 模型（`student.slot_capacity == True`）执行默认带缓存蒸馏（`cached_targets is not None`）时，第 169 行执行 `slot_candidates[hidden]`，直接因 dim-1 长度 `1 != 64` 抛出 `IndexError`。
- **具体方案**：
  ```python
  cand_mask = (
      slot_candidates.expand(-1, hidden.shape[1], -1)[hidden]
      if cached_targets is not None else slot_candidates
  )
  ```

#### 2.3 [CRITICAL] 默认晋升门禁 `screened-nonreject` 会放行明显退化模型（最高允许约 -7.5% 胜率 / -55 Elo 退化）
- **定位**：`tools/reshadow_omega/run_v2_ppo_sprint.py:75-95, 144-149, 535-547`
- **根因**：在默认 `--promotion-blocks 56 --promotion-margin -0.02 --promotion-method paired_t` 下，28 个职业格每格仅 2 块，95% 置信区间半径约 `0.05–0.06`。当候选模型实测 `meanDelta = -0.04`（`CI = [-0.095, +0.015]`）时，`promotion_interval` 返回 `"insufficient-precision"`，但第 145–148 行将其无条件转写为 `"screened-nonreject"`，第 536 行把 `"screened-nonreject"` 当作晋升通过！模型必须暴跌 ~7.5% 胜率才会触发拒绝。
- **具体方案**：
  - 仅在 `result["meanDelta"] >= margin`（建议更严格：`>= 0.0` 或 `>= margin / 2`）时才允许 `"insufficient-precision"` 转为 `"screened-nonreject"`；若 `meanDelta < margin` 则保持拒绝/不晋升，防止退化权重污染主线与对手池。

#### 2.4 [HIGH] SPO 二次惩罚配 `ratio_clamp=4.0` 可引发高达 19,500× 单样本梯度劫持
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:1457-1466`
- **根因**：V4 默认启用 `policy_objective == "spo"`，此时 `ratio_clamp = 4.0` 允许 $r = e^4 \approx 54.6$。SPO 目标对 $\log \pi$ 的梯度为 $r \cdot (A - |A|(r-1)/\epsilon)$。在 $\epsilon = 0.15$ 时，第 2 个 epoch 中只要有 1 个动作偏移到 $r = 10$，其单样本梯度就是正常样本的 **600×**；到 $r = 54.6$ 更是 **19,500×**，在全局 `clip_grad_norm_` 之前就已经把整批梯度的方向彻底劫持为那 1 个离群样本的方向。
- **具体方案**：
  - 对 SPO 显著收紧 `ratio_clamp`（例如 `ratio_clamp = math.log(1.0 + 3.0 * clip_bound)`，或对称限制在 `[-0.8, 0.8]` 即 $r \in [0.45, 2.23]$）；或在 $|r - 1| > 2\epsilon$ 时将二次惩罚平滑切换为线性（Huber 尾），彻底杜绝单样本梯度爆炸。

#### 2.5 [HIGH] 强制单动作（`legal_count == 1`）稀释 Actor/Entropy 损失并低报 `approx_kl`
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:1317-1322, 1419-1455, 1577-1599`
- **根因**：对于换牌/抉择等 `special_rows`，代码正确排除了 `support.sum(-1) <= 1` 的强制子步；但对于主阶段 `ordinary_rows`（如只能点结束回合的强制步），`joint_steps` 仍为 `1.0`，导致这些梯度恒为 0、KL 恒为 0、熵恒为 0 的步被计入 `step_denom`、`ent_denom`、`mag_denom` 与 `approx_kl_b` 分母，系统性压低上报给 KL 自动刹车的 `approx_kl` 并稀释有效学习率。
- **具体方案**：
  - 对 `ordinary_rows` 令 `joint_steps[~special] = free_steps[~special]`，并将 `online_f` 在策略/熵/磁体 KL 项中乘以 `(joint_steps > 0).float()`（强制步继续正常监督 WDL 价值头、特权 Critic 与信念头，不参与策略梯度与 KL 统计）。

#### 2.6 [HIGH] `compute_gae_advantages` 分阶段均值归零无最小样本数保护，直接抹杀小桶 `PendingChoice` 梯度
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:773-778`
- **根因**：代码对每个 `phase_flag` 无条件执行 `(values - values.mean()) / values.std(unbiased=False).clamp_min(0.1)`。若某轮采集的 `PendingChoice` 只有 1 条样本，其优势直接被清零；若只有 2–10 条且恰好大多来自赢局，减去局部均值会把赢局好抉择打成负优势！
- **具体方案**：
  - 先做全局标准化（计算全局 `g_mean`, `g_std`）；仅当 `rows.sum() >= 64`（或与文档一致的阈值）时，执行**保均值**的方差缩放 `adv[rows] = (values - g_mean) / values.std(unbiased=False).clamp_min(0.1)`，小桶直接复用全局标准化结果。

#### 2.7 [HIGH] `verify_ppo_ratio_unity` 在 OTRAJ009 上错用决策数作分母，虚高 `validation.approxKl` 引发误回滚
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:1061-1066, 1149, 2266-2270`
- **根因**：OTRAJ009 多步决策（如 3 步换牌）在 `phase_stats[phase]` 中累加的是**子步数**和**子步 KL 之和**，但第 1149 行计算顶层 `"approxKl"` 时除以了 `total = online_idx.numel()`（**决策数**而非子步数），人为放大 `validation_stats["learner"]["approxKl"]`，直接触发第 2269 行的 `rollbackMaxValKl` 原子回滚。
- **具体方案**：将第 1149 行分母改为 `max(1, sum(item[0] for item in phase_stats.values()))`。

#### 2.8 [HIGH/MEDIUM] 冲刺联赛与自适应熵持久化的 2 处逻辑缺陷
- **回滚轮通过晋升后漏注册对手池**（`run_v2_ppo_sprint.py:536-547`）：第 4 轮若 `atomicRollback` 回退到 `iter3`，随后 `iter3` 通过晋升测试，`screened_checkpoint` 会更新为 `iter3`，但 `if not rolled_back:`（542 行）阻止了 `league.register` 和 `snapshot_pts.append`，导致对手池与快照蒸馏永久缺失该代。**修复**：改用 `if screened and next_rnet != prev_screened_rnet:` 注册。
- **自适应熵系数跨轮丢失**（`train_policy_ppo.py:2184, 2317-2324`）：`trainer_state.pt` 持久化了 `kl_lr_scale` 却漏掉 `entropy_coef`，导致 `--adaptive-entropy` 每轮重置回 `0.006`。**修复**：在 `trainer_state.pt` 读写 `"entropy_coef"`。
- **PFSP 滑动窗口覆盖顺序**（`pfsp_league.py:118-122`）：当旧指纹因回滚再次上场时，`setdefault` 不更新字典插入顺序，可能被误当作最旧代淘汰。**修复**：更新时先 `pop` 再重插，保持严格 LRU 顺序。

---

### 维度 3：搜索、信念推演与自博弈质量（当前 7.0 / 10）

#### 3.1 [CRITICAL] `OmegaHistoryPilot` 残留 `leafPages` 覆盖真实终局 Win/Loss WDL（静默毒化重分析标签）
- **定位**：`tools/decksearch/Omega/OmegaHistoryPilot.cs:549-559, 589-618`
- **根因**：
  树下潜循环中，第 551–552 行在查 `curNode.Children.TryGetValue` **之前**就赋值了 `leafPages = nextPag.Pages`。命中已有子节点执行 `continue` 时**没有清空 `leafPages`**。当后续深度达到真实终局（`immediateWdl = TerminalWdl(...)`）或 `CompleteEnemyTailsAsync` 走到终局（592 行）时，`leaf.LeafPages` 仍残留着第 0 层祖先节点的页面且 `ExpandParent == null`。
  接着第 608–618 行：
  ```csharp
  if (leaf.LeafPages is { Length: > 0 } pages) // 误触发（残留的祖先页！）
  {
      var mode = leaf.ExpandParent != null ? OmegaOutput.Full : OmegaOutput.Value;
      if (mode == OmegaOutput.Value &&
          transposition.TryGetValue(ComputePolicyObservationHash(pages[0], leaf.LeafActivePlayer), out var cached))
      {
          leaf.ImmediateWdl = cached; // 把真实终局 (0,0,1)/(1,0,0) 覆写成祖先 NN 估值！
  ```
  因为该祖先节点展开时必然已写入 `transposition`，此处**100% 命中**，直接把多步斩杀和敌方反斩杀的真实终局胜负全部替换成浅层 NN 估值！这会直接毒化 `OmegaSearchReanalysis` 产出的 Completed-Q 策略与 WDL 软标签。
- **具体方案**：
  1. 在 `curNode.Children.TryGetValue` 命中分支中，`continue` 前显式清空 `leafPages = null; leafKeys = null;`（更好的做法见维度 5：先用廉价状态哈希查 `Children`，未命中再调用 `EncodeMainPhasePaginated`）；
  2. 第 608 行增加前置守卫：`if (!leaf.ImmediateWdl.HasValue && leaf.LeafPages is { Length: > 0 } pages)`。

#### 3.2 [HIGH] 定向对阵调度打破 4 局配对块且硬编码跳过 `slot == 0`
- **定位**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:267-293`（`ScheduleMatchups`）
- **根因**：
  1. 定向权重分支把 `directedCells` 采样放进了 `for (int g = i * 4; ...)` 内层循环，导致同一 4 局配对块里的 4 局拿到 4 副完全不同的牌表对，破坏了同牌表交换先/后手与席位的方差缩减设计。
  2. 第 270 行硬编码 `slot == 0` 跳过定向权重，假定 0 号位一定是自博弈（`"self"`）；一旦外部对手列表把历史对手放在索引 0，定向补弱采样就会静默失效。
- **具体方案**：
  - 传入 `bool[] isSelfSlot`（用 `ReferenceEquals(oppPool[slot], mainInf)` 判断）替代 `slot == 0`；
  - 将定向 `(ownDeck, foeDeck)` 采样提到 4 局块外层（每块采样 1 对牌表，块内 4 局镜像交换先手与席位）。

#### 3.3 [HIGH] 残局池跨轮保留陈旧 `WinScore` 且冷启动占满容量，引发状态分布滞后
- **定位**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:424-446, 766-775`; `tools/decksearch/Omega/OmegaCloseStatePool.cs:40, 100-131`
- **根因**：
  1. 跨轮持久化携带最多 2048 条旧前缀，其 `WinScore` 冻结在 1–3 代前的旧模型估值上，却继续主导 `[p(1-p)]^3` 焦灼度采样权重。
  2. 2048 条旧前缀在开局前直接把 `closePool` 塞到 100% 满载，而 `Store()` 使用固定种子 `410254` 的全局均匀蓄水池替换，导致本轮新策略采到的焦灼残局占比被压低到 `<20%`。
- **具体方案**：
  - 跨轮载入的旧前缀上限限制在池容量的 `<= 35%–50%`（如最多载入 512 条），并改用 FIFO 环形覆盖或给本轮新捕获更高替换优先级，确保每轮新策略残局快速主导；
  - 用当轮 `seed` 初始化 `_reservoirRandom` 而非硬编码常量 `410254`。

#### 3.4 [MEDIUM] 信念回手衍生牌误杀全部花名册 & 对手节点哈希碰撞
- **`OpponentRosterBelief.cs:135-143`**：扫描对手手牌时，对 `PublicHandTracker` 已知回手牌（`BouncedKnown`）未检查 `fh.IsOriginFromDeck`，若对手把衍生 token 随从回手，会污染 `reveals` 并导致 `copies < exposed` 淘汰所有合法花名册返回 `null`。**修复**：在 142 行增加 `fh.IsOriginFromDeck` 校验。
- **`OmegaHistoryPilot.cs:1198, 1265-1308`**：`ComputePublicOpponentNodeHash` 漏掉了公开的 `max_pp`、护符倒数 `countdown`、`rush`/`intimidate`、`CrestArea` 纹章与公开 `ExArea`，导致不同盘面哈希碰撞；且 `simFailed` 回滚时未回滚 `node.Availability[a]`。**修复**：补齐上述公开字段哈希，并在 `simFailed` 时同步扣减 `Availability`。

---

### 维度 4：推理引擎、IPC 与数值对齐（当前 6.8 / 10）

#### 4.1 [CRITICAL] 纯在线 CUDA 采集被锁死在严格 FP32（禁用了 BF16/FP16 与 TF32），白白损失 4×–8× 推理算力
- **定位**：`tools/decksearch/Omega/OmegaInference.cs:2200, 2452`（`TryGetOrStartCudaClient`, `CreateOnPolicy`）；`tools/reshadow_omega/omega_core.py:1722-1726`
- **根因**：`CreateOnPolicy` 设置 `_requireCuda = true`，而第 2200 行启动守护进程时传了 `fp16: !_requireCuda`（即 `fp16 = false`）。在 `omega_core.py:1722-1725` 中，`fp16=False` 不仅关闭 BF16/FP16，还连带关闭了 **TF32**（`set_float32_matmul_precision("highest")`, `cudnn.allow_tf32 = False`）。这意味着整个在线 RL 自博弈采集完全不使用 Tensor Core！
- **具体方案**：
  - 将精度控制与 `_requireCuda` 解耦：新增环境变量 `OMEGA_DAEMON_FP16`（默认在 Ampere+ 上为 `1` 即 BF16，或至少默认开启 `OMEGA_DAEMON_TF32=1`），让 actor 与 learner 统一走 BF16（与训练期精度完全对齐，且比率误差远低于 PPO 容限，同时提速 3×–6×）。
  - 对于不支持 BF16 的 FP16 路径（`omega_core.py:1761, 2084`），启动时像 BF16 一样预转换模型权重为 `float16`（保留 `RMSNorm`/`LayerNorm` 为 FP32），避免每次 CUDA Graph replay 重复做 FP32→FP16 权重转换。

#### 4.2 [CRITICAL] CUDA Graph LRU 淘汰与异步 D2H 拷贝存在 Use-After-Free 竞态
- **定位**：`tools/reshadow_omega/omega_core.py:1688-1690, 2081-2094`
- **根因**：`handle_client` 提交 `host_output.copy_(prediction, non_blocking=True)` 后，在调用 `done.synchronize()`（2094 行）**之前**就释放了 `w_lock`（2093 行）。在默认 `OMEGA_CUDA_PIPELINES=2` 下，另一管线线程可立即抢到 `w_lock`，一旦触发图缓存未命中并执行 `self.entries.popitem(last=False)`，就会在 D2H 拷贝尚未完成时销毁旧 `CUDAGraph` 及其私有显存池，导致数据损坏或 CUDA 非法访存崩溃。
- **具体方案**：
  - 在 `CudaInferenceGraphs.__call__` 执行 `self.entries.popitem(last=False)` 前调用 `torch.cuda.synchronize(device)`；
  - 顺手消除缓存未命中时的冗余工作（1691–1709 行）：捕获图前只需 `stage` 一次，捕获完成后直接返回本次输出或只 `replay` 一次。

#### 4.3 [CRITICAL] `gpu_timeslice.py` 120s 租约等待与 C# `CudaTcpBatchClient` 15s 超时冲突，长训必断连
- **定位**：`tools/reshadow_omega/gpu_timeslice.py:52-53` vs `tools/decksearch/Omega/OmegaInference.cs:1794, 1972-1973`
- **根因**：`gpu_slice("inference")` 最多等待学习进程 120 秒，但 C# 客户端硬编码 15 秒 socket/IO 超时（`ioTimeout.CancelAfter(15000)`）。只要训练步（或首次图捕获/编译）超过 15 秒，C# 就会超时熔断、杀死守护进程并令 `_requireCuda=true` 的在线采集直接崩溃。
- **具体方案**：
  - 将 C# IPC 超时设为可配置（`OMEGA_CUDA_IO_TIMEOUT_MS`），当检测到 `OMEGA_GPU_SLICE_DIRECTORY` 非空时默认自动放宽至 `135000` ms（> 120s）。

#### 4.4 [CRITICAL] Windows 共享内存 `.ipc` 文件清理未捕获 `UnauthorizedAccessException`
- **定位**：`tools/decksearch/Omega/OmegaSharedPayload.cs:83-87` & `tools/decksearch/Omega/OmegaInference.cs:2402-2411`
- **根因**：Windows 上删除仍被 Python `mmap.mmap` 映射的 `.ipc` 文件会抛出 `UnauthorizedAccessException` 而非 `IOException`，导致重连或退出 `Dispose()` 抛出未捕获异常。
- **具体方案**：两处 `catch (IOException)` 均改为 `catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)`。

#### 4.5 [CRITICAL] `NativeSimdInferencer.RedistributeSlotCapacity` 与 Python 存在数值分歧
- **定位**：`tools/decksearch/Omega/OmegaInference.cs:1204-1219` vs `tools/reshadow_omega/omega_core.py:706-721`
- **根因**：Python 在所有迭代轮次（`step >= 0`）均对 `rem > 1e-6` 执行 `clamp_min(1e-3)` 且分母下限为 `1e-6`；C# 仅在 `iteration == 0` 做了 `1e-3f` 截断，且活性阈值用 `1e-7f`、分母下限用 `1e-20f`。导致三轮容量分配在极小剩余容量时 SIMD 与 PyTorch 输出偏离。
- **具体方案**：使 C# `RedistributeSlotCapacity` 逐行对齐 Python：每轮均用 `rem > 1e-6f ? MathF.Max(1e-3f, rem) : 0f`，所有掩码与分母下限统一为 `1e-6f`。

#### 4.6 [HIGH] `EvaluateBatchAsync` 退化为单线程 & `SharedCudaOpponent` 静默忽略信念覆盖
- **`OmegaInference.cs:437-457`**：`NativeSimdInferencer.EvaluateBatch` 对 `Count >= 4` 启用了 `Parallel.For`，但 `EvaluateBatchAsync` 是单线程 `for` 循环，一旦回退 SIMD 吞吐直接掉成单核。**修复**：在 `EvaluateBatchAsync` 中镜像 `Parallel.For`。
- **`OmegaInference.cs:2490-2524`**：`SharedCudaOpponent` 未检查 `obs.OverrideDeckPosterior != null`（CUDA 协议不传该字段，会被静默丢弃），且异常分支未递增 `owner._faults`。**修复**：显式拦截或报错，并补齐 `_faults` 计数。

---

### 维度 5：端到端训练与采集吞吐效率（当前 6.5 / 10）

#### 5.1 [HIGH] 采集端 64 局硬波次屏障造成严重长尾饥饿，且闲置 64–128 并发中的一半 Worker
- **定位**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:326, 470-484`
- **根因**：虽然 `parWorkers` 支持到 128，但第 473 行把 `waveSize` 锁死在 `fullResumeCapacity = 64`，导致超过 64 的 worker 永远空闲；并且每 64 局设一道 `Parallel.ForEachAsync` 硬屏障，速攻 T5 打完后必须干等控制内战 T15+，每波尾部活跃并发从 64 断崖跌到 1–4，把 GPU 动态组批彻底饿死。此外超过 7 个对手或缺 `.pt` 文件会静默退化到 CPU SIMD 成为超级慢尾。
- **具体方案**：
  - 取消 64 局硬波次屏障，改为持续 `parWorkers` 并发池（按 4 局配对块派发任务，每完成 1 个 4 局块即按块索引将残局快照提交进 `closePool`，既保持确定性又让 GPU 始终满载 64–128 局并发）；
  - 当 `useCuda == true` 且某对手回退 CPU SIMD 时打印显眼告警（避免静默拖慢整轮）。

#### 5.2 [HIGH] 每轮采集启动前同步重放全部 2048 条残局前缀，白耗大量 CPU 时间与内存
- **定位**：`tools/decksearch/Omega/OmegaOnPolicyTrajectory.cs:424-446`; `tools/decksearch/Omega/OmegaClosePrefixes.cs:37-95`
- **根因**：即使本轮 256 局只需要约 80–120 局残局续局，启动时仍会从 Turn 0 逐帧重放全部 2048 条 `ClosePrefix` 并在内存中常驻 2048 份 `BattleState` 与 4096 份 `PublicHandTracker`。
- **具体方案**：
  - `OmegaCloseStatePool` 仅载入轻量元数据（`WinScore`, `DeckPair`, `Lineage`, `Prefix`），**仅在被真正采样选中时才懒重放（Lazy Restore）**并按索引缓存该份 `CloseStateSnapshot` 供同轮复用。可砍掉 90%+ 的冷启动等待时间与内存占用。

#### 5.3 [HIGH] `ppo_train_epoch` 每 batch 同步 `.tolist()` 阻塞 GPU，且对无效/非在线行做无用前向
- **定位**：`tools/reshadow_omega/train_policy_ppo.py:1215-1221, 1295-1340, 1396-1420, 1632-1633`
- **根因**：
  1. 第 1632 行每个 optimizer batch 都执行 `torch.stack(...).tolist()`，在 BF16（无 GradScaler）下强迫 CPU-GPU 同步；对 `d_model=192, n_layers=4` 的小模型，同步开销直接主导单步耗时。
  2. `train_indices` 未过滤 `outcome_valid == False` 的废弃对局；且 `is_online == False`（对手步）全被塞进 `ordinary_rows`，白跑 `model.score_actions`、`ema.shadow.encode_state` 与 `ema.shadow.score_actions`（其策略/熵/磁体损失权重全为 0）。
  3. `special_rows` 逐行向 GPU 张量写 Python 标量（1396/1408/1416 行）触发多次微小 H2D。
- **具体方案**：
  1. 构建 `train_indices` 时直接过滤 `outcome_valid == True`；
  2. 仅对 `(~special) & is_online` 的行执行 `score_actions` 与 `ema.shadow`（当 `magnet_kl_coef <= 0` 时完全跳过 `ema.shadow`）；
  3. BF16 模式下将 `target_kl` / `kl_lr` / 熵监控的 `.tolist()` 改为每 4 或 8 个 batch 读回一次（对齐 `train_omega.py:737` 的做法）；`special_rows` 在 CPU 列表聚合后一次性 scatter 到 GPU。

#### 5.4 [HIGH] 数据加载与 IPC 带宽浪费（CPU 预升精度、AoS 跨步拷贝、`gpu_timeslice` 每批同步）
- **`training_columns.py:18-24, 366-378`（`DoubleBufferedBatches`）**：在 CPU 侧把 `uint8`/`int16` 强转成 `float32`/`int64` 再拷贝到 pinned memory，使 PCIe H2D 流量膨胀 2×–4× 且产生 2 次临时数组分配。**方案**：用 `np.take(col, indices, axis=0, out=host_np)` 以原始紧凑类型直接零分配写入 pinned buffer，传上 GPU 后再 `.float()`/`.long()`；同时补上 `__enter__`/`__exit__` 防止线程池泄漏。
- **`training_columns.py:537-585`（`OnlineColumnarView`）**：`close()` 未显式 `col._mmap.close()`，Windows 刷新缓存时易报 `PermissionError`；`write_online_columnar_cache` 用纯 Python O(N) 循环替代向量化 `np.unique`。**方案**：显式关闭 `_mmap` 并复用向量化 `np.unique`。
- **`training_columns.py:261-283, 310-313`**：每次命中缓存都全量重算所有 `.npy` 的 SHA-256，且建缓存时按 episode 反复开关 `np.memmap`。**方案**：按源文件只开一次 `memmap`；默认凭原子目录发布 + 文件大小跳过全量哈希（需校验时用 `--verify-cache`）。
- **`gpu_timeslice.py:29-68`**：每 1 个推理 batch 都调 `torch.cuda.synchronize`（即使配额未用完）+ 4 次文件系统元数据操作，且多卡共用 1 把锁。**方案**：仅在 `next_batches >= quotas[role]` 真正让出 GPU 时才 `synchronize`；保留常驻 `.pending` 文件消除反复 `touch`/`unlink`；按 GPU index 分锁。
- **`omega_core.py:2025-2042` & `OmegaInference.cs:1731-1869, 2020-2053`**：C# 按 AoS（每项 ~20KB 跨步）打包，Python 在 GIL 下做 11 遍跨步 `np.copyto`；C# `GatherBatchesAsync` 用 `SpinWait` 空转烧核且易触发 Windows 15.6ms `Sleep(1)` 抖动；`SubmitBatchAsync` 把 2–127 的中等批次拆成 N 个单条 `TaskCompletionSource`。**方案（P2）**：改为 SoA 连续打包（Python 1 次 `memcpy`），`SubmitBatchAsync` 整批入队，`GatherBatchesAsync` 改用有限自旋 + 复用超时等待。

#### 5.5 [HIGH/MEDIUM] 搜索热路径、重分析与模型微观提速
- **搜索树串行 Batch-1 与冗余编码**（`OmegaHistoryPilot.cs:483, 503, 539-559`; `GumbelSearchPilot.cs:456-521, 1233-1271, 2659`）：
  - `OmegaHistoryPilot` 每次下潜先执行昂贵的 `EncodeMainPhasePaginated` + 哈希 4096 个 float 再查 `Children`，命中即丢弃；且 `SettleChoicesGreedyAsync` 和 `NeedsActionPriors` 在波次内串行 await batch=1。**方案**：用廉价 `ComputePublicStateHash` 查 `Children`，未命中再编码；将待结算抉择与未知对手先验收集到波次级批量推理。
  - `GumbelSearchPilot` 的 `MulliganAsync`、`QuickEvaluateAfterRootChoiceAsync`、`StageRosterActionEvidence` 存在大量串行 batch=1 调用，改用 `EvaluateBatchAsync` / `Task.WhenAll` 可直接提速 3×–5×。
- **`search_reanalysis.py:33-55`**：调 `model()` 未传 `output_mode=2`，白算并丢弃 `[B, 64, C]` 槽位分布；未用 pinned memory；当 PPO 单 epoch batch 数 `< 64` 时静默丢弃多余 MCTS 根。**方案**：传 `output_mode=2`，预搬运 1024 根（仅 ~15 MB）直接驻留 GPU，按 `ceil(len(order)/updates)` 动态对齐批大小避免丢根。
- **`omega_core.py:909-915`（`bel_prototypes`）**：每步 gather+transpose `[B, C, 4]`。**方案**：改用 2 次稠密 cuBLAS GEMM（零 gather，数学完全等价）。
- **`OmegaEncoder.cs` 热路径 GC**：`EncodeMainPhasePaginated` / `EncodeStateOnly` / `EncodeCommonTokens` 每步大量 LINQ、`.OrderBy().ToArray()`、无用 `Dictionary`/`HashSet`。**方案**：单遍 `for` 循环替代 LINQ，`EncodeStateOnly` 跳过 `entityIdToToken`，`EncodePendingChoice` 仅在 `SelectTarget` 构建全区索引。
- **`train_omega.py:427-436`**：验证循环每 batch 5 次 `.item()` 同步，改为 GPU 累加后循环结束一次 `.tolist()`。
- **`NativeSimdInferencer` CPU 热循环（P2）**：`bel_deck` 跳过跨职业与 token 卡（省 ~75% 算量）；槽位循环只遍历 `activeCandidates`；`SimdOps.Dot`/`AddScaled` 改用 4 路展开 `Fma.MultiplyAdd`。
- **`torch.compile`（P2）**：`d_model=192, n_layers=4` 极度受限于 Python kernel launch 开销，对单页固定形状的 `encode_state`/`score_actions` 启用 `torch.compile(mode="default")` 预期可带来 1.5×–2.5× 训练提速。

---

## 三、开训前施工路线图与明确取舍

为了**不无限期推迟训练**，将上述所有项按 ROI 严格分级：

### 第一梯队（P0 · 开训前必做，约 0.5–1 天 · 零协议破坏）
不修这 9 项，正式长训大概率中途崩溃、标签被毒化或白白浪费 4×–8× 算力：
1. **修 `train_omega.py:524` 宽动作 SFT 必现崩溃**（移除不存在的 `train_pages.counts`）。
2. **修 `distill_snapshot_pool.py:169` V4 蒸馏必现崩溃**（`slot_candidates.expand(...)`）。
3. **修 `OmegaHistoryPilot.cs:549-618` 残留 `leafPages` 覆盖真实终局 WDL**（直接救回重分析与搜索质量）。
4. **修 `omega_core.py:728` `belief_deck_loss` 移除 `pos_weight=2.0`**（消除信念后验 +20%–100% 虚高）。
5. **修 `omega_core.py:580` `card_threat` 规则匹配**（补上 `act_move_*_true` 与 `act_kw_grant_storm`）。
6. **修 `train_policy_ppo.py:1457` SPO `ratio_clamp`**（从 `4.0` 收紧到 `~0.8` 或 Huber 尾，防梯度劫持）。
7. **修 `OmegaInference.cs:2200` 纯在线 CUDA 采集启用 BF16/TF32**（立即释放 3×–6× 自博弈吞吐）。
8. **修 `omega_core.py:1690` CUDA Graph LRU 淘汰前同步 + `OmegaSharedPayload.cs` 捕获 `UnauthorizedAccessException` + IPC 超时对齐 `gpu_timeslice`**（消除长训偶发崩溃与断连）。
9. **修 `run_v2_ppo_sprint.py:145` `screened-nonreject` 放行退化模型 & 回滚轮漏注册对手池**（守住晋升底线）。

### 第二梯队（P1 · 首轮大训前/首周高 ROI 提效提速，约 1–2 天）
修完后训练收敛质量与 GPU 利用率跃升至 95+ 分水平：
1. **RL 数学与信号净化**：修强制 1-action 稀释（`train_policy_ppo.py:1451`）、分阶段优势保均值阈值（`773`）、`verify_ppo_ratio_unity` 子步分母（`1149`）、`entropy_coef` 持久化、过滤 `outcome_valid==False` 与非在线行前向、BF16 降频 `.tolist()` 同步。
2. **模型与编码精度**：修 `wdl_deck_dropout` 前置清零、`bel_obs` 加 `id_dropout`、墓地摘要过 `full_norm`、`ExArea` 实体费用与 `remFoeAtk` 双重扣减修复、SIMD `RedistributeSlotCapacity` 数值对齐。
3. **采集与重分析提速**：取消 64 局硬波次屏障（释放 128 并发）、`ClosePrefix` 懒重放 + 限制旧前缀占比 <= 40%、定向对阵按 4 局块采样、`search_reanalysis.py` 传 `output_mode=2` 并直驻 GPU、`DoubleBufferedBatches` 紧凑类型直传 GPU、`OnlineColumnarView` 关闭 Windows mmap、`gpu_timeslice` 仅让权时同步。

### 第三梯队（P2 · 训练跑通后再迭代的满分冲刺，不阻塞开训）
- 特权 Critic 接入对手暗手动态槽位特征 & `priv_query_pool(attn_ctx)`；
- `OmegaHistoryPilot` / `GumbelSearchPilot` 跨波次批处理 + 廉价状态哈希前置查表；
- CUDA IPC 改为 SoA 连续布局 + `SubmitBatchAsync` 整批入队；
- 训练端接入 `torch.compile`；`bel_prototypes` 双 GEMM 改写；`OmegaEncoder` 去 LINQ 减 GC；`NativeSimdInferencer` FMA 与稀疏加速。

### 明确不做（防臃肿清单）
- **不新增**任何离线审计脚本、校验报告、历史版本追踪器、模型档案库或新的统计门禁框架；
- **不升级** `RNETv219` / `OTRAJ007-009` 二进制格式版本号（除 P2 中可选的 `own_clan_emb` 外，P0/P1 全部改动 100% 兼容现有格式与检查点）；
- **不重构**已经验证干净的 `HybridMuonAdamW`、特权 Critic 隔离机制与 `RNETv219` 导出逻辑。
