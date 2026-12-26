# Reshadow V10 工程实现规格书（可直接按此编码落地）

> **日期**：2026-12-17 · 执行规格书（面向单张 RTX 5060 Ti 16 GB + Linux 云端训练）  
> **前置实证**：[RESHADOW_V10_EMPIRICAL_REPORT_FOR_GPT_20261217.md](RESHADOW_V10_EMPIRICAL_REPORT_FOR_GPT_20261217.md)（同款 `1.13M` 参数、零搜索、纯终局 `+1/-1` + `gamma=0.999` 在线 PPO 在极限 20 血满血 OTK 原型中 36 分钟冲至 **`92.0%`** 胜率、**`91.0%`** 满血 OTK、平均留 0 费 `1.54–2.12` 回合、留虫 `3.9–4.9` 回合）  
> **架构总览**：[RESHADOW_V10_LIGHTWEIGHT_PPO_DESIGN_20261217.md](RESHADOW_V10_LIGHTWEIGHT_PPO_DESIGN_20261217.md)

---

## 一、铁律与红线（编码前必读，严禁擅自加戏）

1. **物理隔离**：
   - 新代码严格限定在 **`tools/decksearch/V10/`（仅 6 个 C# 文件）** 与 **`tools/reshadow_v10/`（仅 5 个 Python 文件）**；
   - 仅允许在 `tools/decksearch/Program.cs` 顶部增加 2 行 `--v10-` CLI 分发；**严禁修改** `tools/decksearch/V9/`、`tools/reshadow_v9/`、现有 `KernelV3` 规则逻辑（除非查出已证实的规则 Bug）以及 V9 权重（`30/G3`）。
2. **硬性禁止清单（严禁回流 V9 失败模式）**：
   - ❌ 严禁任何跨回合搜索、公开前瞻报价、AST 路线/计划控制器（`V9LiveCampaign` / `V9StrategicAtlas` 类）；
   - ❌ 严禁任何计划头、多实体绑定头、Option 双层网络、GRU 跨步事件记忆、2,296 维分块组合动作头；
   - ❌ 严禁任何中间奖励塑形（血差/场攻/留牌/连击奖励），训练奖励严格只有终局 **`+1 / 0 / -1`**；
   - ❌ 严禁 `card_id` Embedding 查表、牌名硬编码、对手暗手/牌库顺序泄露、贝叶斯猜对手卡组；
   - ❌ 严禁进程间 JSON / 文本逐帧通信（必须走定长二进制共享内存 + doorbell）；
   - ❌ 严禁在 **Gate 0 实测吞吐未达 `>= 30 局/秒`** 之前启动正式训练。
3. **只读复用的现有资产**：
   - `KernelV3` 引擎（已在 `tools/decksearch/DeckSearch.csproj` 编译链内）与 14 套天梯卡组 `game/build/decks/ladder-sv2-01/`；
   - `V9RuleGraphExporter` / `V9TypedRuleShadow`（仅在启动时一次性导出 `reshadow.v9.rule-tree/2` JSON）；
   - `tools/reshadow_v9/rule_tree.py` 中的 `RuleProgram` 与轻量 `RuleInterpreter.compile()`（**严禁调用昂贵的逐实体/逐动作 `ask()`**，严禁实例化旧 4 层 `RuleEncoder`）；
   - `tools/reshadow_v9/schema.py` 的 `FORBIDDEN_HIDDEN_KEYS` 防泄露契约思路。

---

## 二、精确代码结构（6 C# + 5 Python，禁止蔓延）

```text
tools/decksearch/
  Program.cs                       # 仅加 2 行: if (args[0].StartsWith("--v10-")) return V10.V10Cli.Run(args);
  V10/
    V10Cli.cs                      # CLI 入口: --v10-export-rules / --v10-contract-test / --v10-bench / --v10-batch-server
    V10ActionAdapter.cs            # 自回归拆步 + 严格可见对称合并适配器 (硬上限 MAX_OPTS = 56)
    V10Encoder.cs                  # 定长零 GC 公开观测编码器 (128 全局 + 127 对象 Token, 精确双账本 + 即时算术)
    V10BatchEngine.cs              # 多线程常驻并发对局池 (512–1024 局, 零 GC 缓冲, 离线体检统计)
    V10ShmServer.cs                # POSIX mmap 共享内存 + Unix Socket 8字节 doorbell 二进制批量服务端
    V10ContractTests.cs            # Gate 0 自动化校验 (1,000 局等价性 + 防泄露 + 纯 C# 吞吐基准)

tools/reshadow_v10/
  shm_client.py                    # 零拷贝 mmap + numpy.frombuffer 客户端
  model.py                         # ReshadowV10Net (~2.6M 参数: 3层 256d Transformer + Pointer Attn + 规则树缓存)
  ppo_train.py                     # 高并发纯在线 PPO (零和符号翻转 GAE, gamma=0.999, Stage 1 + Stage 2 短板对手池)
  eval_arena.py                    # 500 对镜像盲测器 (vs 随机 / 历史快照 / V9 30/G3 裸网 + 离线机制体检)
  gate0_verify.py                  # 一键 Gate 0 验收脚本 (导出规则 -> C# 契约 -> 端到端实测 games/sec & SPS)
```

---

## 三、核心模块详细规格

### 3.1 `V10ActionAdapter.cs`：自回归拆步 + 对称合并（彻底消灭 2,296 维菜单）

在单个 `KernelV3` 回合内，用一个轻量状态机 `ArPendingState`（纯 `struct`，零堆分配）把复合合法菜单拆成连续 1-pick 子步：

| 引擎原操作类型 | V10 自回归子步拆解规则 |
|---|---|
| **T0 换牌（Mulligan）** | 逐张选择要换掉的手牌（`OPT_MULLIGAN_TOGGLE`），同时暴露 `OPT_STOP`（确认提交当前已选换牌集合）；全部选满自动提交。 |
| **出牌 / 进化 / 超进化 / 启动能力（无目标无多选）** | 1 步直接提交（`OPT_PLAY_CARD` / `OPT_EVOLVE` / `OPT_SEVO` / `OPT_ACTIVATE`）。 |
| **出牌 / 进化 / 能力（带单目标或模式选择）** | 子步 1 选源实体/源动作 → 写入 `ArPendingState`（置 `PHASE_PICK_TARGET` 或 `PHASE_PICK_MODE`）→ 子步 2 从合法目标/模式中选 1 个即提交；若仅 1 个合法目标则直接自动合并为 1 步提交。 |
| **多目标 / 融合多素材 / 弃牌（`max_select > 1`）** | 子步 1 选主卡/融合源 → 进入 `PHASE_MULTI_PICK` 逐张选 1 个素材/目标（已选实体置标记不再重复出现）；当 `picked_count >= min_select` 时自动暴露 `OPT_STOP`；到达 `max_select` 或无更多合法项时自动提交。 |
| **随从攻击** | 子步 1 选可攻击己方随从（`OPT_ATTACK_SRC`）；若仅 1 个合法目标（如空场只能打脸，或场上仅 1 个守护）直接 1 步结算，否则进入 `PHASE_ATTACK_TARGET` 选敌方随从或敌方主战者。 |
| **结束回合** | `PHASE_MAIN` 下固定暴露 `OPT_END_TURN`（索引 `0`）。 |

**严格对称合并（Symmetry Merging）规则**：
- 仅在 `PHASE_MAIN` / `PHASE_MULTI_PICK` / `PHASE_MULLIGAN` 中，对同一子步下的候选选项计算 `VisibleEquivKey`（哈希字段：`opt_kind`, `rule_id`, `product_rule_id`, `effective_cost`, `atk`, `hp`, `keywords_mask`, `can_attack`, `evo_state`, `zone`, `fusion_count`, `target_signature`）；
- `VisibleEquivKey` 完全相同的选项合并为 **1 个 `V10MergedOption`**，写入 `multiplicity`（原组内合法项个数），选中后确定性映射至组内第 1 个实体（手牌最左/最老优先）；
- 硬上限 **`MAX_OPTS = 56`**（断言校验：全 14 套卡组 1,000 局随机走子中合法合并选项数必须 `<= 56`；若极端局面超 56 按确定性顺序截断并打计数告警）。
- **防死循环硬上限**：单回合最多 `48` 个决策子步（到达强制 `END_TURN`），整局最多 `280` 个决策子步（到达按血量判胜负或判平），防止异常局阻塞整批并发。

---

### 3.2 `V10Encoder.cs`：定长公开观测 + 精确双账本（`<= 128` Token）

所有输入张量均为**规整定长**，零变长 padding 碎片：
- **`global_feat`**：`float16[N, 128]`（维度 `GLOBAL_DIM = 128`）
  - `[0..97]`：直接复用 V9 `public/7` 已审计通过的 98 维全公开 HUD（双方血量/上限、PP/上限/额外费、EP/SEP、回合数、先后手、连击/协作/墓地/土印/进化数/已打法术数、换库/额外回合、双方职业、双方本回合及全局限次统计等）；
  - `[98..111]`：AR 子步请求状态 one-hot（`PHASE_MAIN / MULLIGAN / PICK_TARGET / PICK_MODE / MULTI_PICK / ATTACK_TARGET`、`picked_count / 9`、`min_select / 9`、`max_select / 9`、`turn_steps / 48`、`opt_cnt / 56`、`own_ready_atk / 20`、`opp_board_atk / 20`、`opp_ward_cnt / 5`）；
  - `[112..127]`：近 1 回合（己方上回合末至当前）16 类核心公开事件计数（对手打牌/解场/回血/直伤/进化/抽牌/融合/换库等，替代 V9 的 720K 参数 GRU 事件记忆）。
- **`token_feat`**：`float16[N, 127, 64]`（`NUM_OBJ_TOKENS = 127`, `TOKEN_DIM = 64`）
- **`token_rule_ids`**：`int32[N, 127, 2]`（每个 Token 绑定最多 2 个编译规则索引：`[primary_rule_id, secondary_or_product_rule_id]`，无则为 `-1`；**绝不是 `card_id`**，而是 `reshadow.v9.rule-tree/2` 的 `Operator` 索引！）
- **`token_valid`**：`uint8[N, 127]`（0/1）
- **`opt_mask`**：`uint8[N, 56]`（对应 `token` 的最后 56 个槽位 `71..126`）

**127 个对象 Token 槽位划分（固定 `token_group_id ∈ 0..7`）**：

| 槽位范围 | 数量 | 分组 | 核心特征（64 维） |
|---|---:|---|---|
| `0` | `1` | `CTX` | 当前 AR 子步已选中的源实体或待结算效果源（主规则 ID + 实时攻血/费用）；非子步时 `valid=0` |
| `1..10` | `10` | `OWN_PLAY` | 己方场上随从/护符（≤5）+ 己方纹章（≤4）+ 己方 ExArea（≤1）：实时攻血、费用、关键词掩码、倒数、可攻击/已攻击标记、附着修正、当前 AR 已选标记 |
| `11..20` | `10` | `OPP_PLAY` | 对手场上随从/护符（≤5）+ 对手纹章（≤4）+ 对手 ExArea（≤1）：同上（严格公开可见） |
| `21..29` | `9` | `OWN_HAND` | 己方当前手牌逐张实体：实时费用、基础费差、实时攻血、增幅/融合/共鸣/连击相关动态计数、**手牌持有回合数 `min(8, turns_held)/8`**、当前 AR 已选标记 |
| `30..51` | `22` | `OWN_LEDGER` | **己方全卡组精确账本**（按卡种汇总）：初始张数/3、**确定仍在牌库张数/3**、当前在手张数/3、已打出张数/3、墓地/除外张数/3（100% 己方公开，让价值头直接一眼看清剩余组合技资源！） |
| `52..70` | `19` | `OPP_LEDGER` | **对手公开已亮账本**（严禁猜暗牌！）：已公开亮出且确定仍在手里的张数、已打出/已破坏/已除外张数；另留 1 槽写对手未亮暗手总数与平均持有回合数 |
| `71..126` | `56` | `OPTIONS` | 对称合并后的合法选项：`opt_kind` one-hot、`multiplicity / 9`、实付费用/余费差、关联源/目标槽位位置特征、**确定性即时动作算术标记**（是否直接击杀目标随从、攻击者是否存活、是否破守护、是否直接斩杀主战者、手牌持有回合数），以及 `[source_rule_id, product_or_target_rule_id]` |

---

### 3.3 `V10ShmServer.cs` & `shm_client.py`：零拷贝定长二进制共享内存协议

彻底砍掉 JSON/文本序列化！采用 **1 块 POSIX 共享内存文件（`/dev/shm/reshadow_v10_<pid>`）+ 1 条本机 Unix Domain Socket（仅发 8 字节指令号作同步 doorbell）**：

- **共享内存定长分区（以 `N = 512` 并发为例，整块仅 `~11 MB`，L3 缓存友好！）**：
  1. `Header`（64 B）：`magic`, `version`, `n_envs`, `step_seq`, `cmd_code`（`1=GET_OBS, 2=STEP, 3=RESET_ALL, 4=SET_MATCHUPS, 5=SHUTDOWN`）
  2. `ObsBuffer`（C# 写，Python 只读零拷贝 `numpy.frombuffer`）：
     - `global_feat`: `float16[N, 128]`（128 KB）
     - `token_feat`: `float16[N, 127, 64]`（8.1 MB）
     - `token_rule_ids`: `int32[N, 127, 2]`（1.0 MB）
     - `token_valid`: `uint8[N, 127]`（64 KB）
     - `opt_mask`: `uint8[N, 56]`（28 KB）
     - `active_seat`: `int32[N]`（2 KB）
     - `active_deck_idx`: `int32[N]`（2 KB，仅用于日志/对手池统计，**严禁喂给模型！**）
  3. `ActionBuffer`（Python 写，C# 读）：
     - `actions`: `int32[N]`（2 KB）
     - `matchup_plan`: `int32[N, 3]`（`deck0, deck1, first_seat`，仅 `SET_MATCHUPS` 时使用）
  4. `StepResultBuffer`（C# 写，Python 读）：
     - `finished`: `uint8[N]`
     - `winner`: `int32[N]`（`-1` 平, `0` seat0, `1` seat1）
     - `ep_telemetry`: `int32[N, 24]`（回合数、虫妖留零/爆发、造物融合/复制/直出、增幅换库超越等纯离线体检计数，严禁进入奖励或模型输入！）
- **同步节奏**：Python 写完 `actions` → 给 Unix Socket 发 1 字节 doorbell → C# `Parallel.For` 步进全部 `N` 局（完结局自动按设定配对重置）并直接写回下一帧 `ObsBuffer` + `StepResultBuffer` → 回发 1 字节 ack。单次 `STEP + GET_OBS` 合并为 **1 次往返**，IPC 延迟 `< 0.05 ms`！

---

### 3.4 `model.py`：`ReshadowV10Net`（`~2.6M` 参数，对标 `PTCGNet` + 缓存 `rule-tree/2`）

```python
# 核心规格（不要私自扩成 6 层 SwiGLU 或加 GRU/计划头！）
RULE_DIM = 64
D_MODEL  = 256
N_HEADS  = 8
N_LAYERS = 3
FF_DIM   = 512   # 标准 2 矩阵 GELU FFN，拒绝 3 矩阵 768 维 SwiGLU 膨胀

# 1. 规则树编码器（复用 tools/reshadow_v9/rule_tree.py 的 RuleProgram + RuleInterpreter）
#    - 仅调用 RuleInterpreter.compile(rule_program, base_zeros) -> rule_table [N_rules, 64]
#    - Rollout 采样期：每轮 PPO 更新结束后调用一次 compile() 缓存为 FP16 张量，
#      采样全程 O(1) 查表 rule_table[token_rule_ids]（无效 id=-1 映射为全 0 向量）！
#    - PPO Minibatch 更新期：每个 minibatch 端到端重跑一次 compile()（~0.5ms），梯度完整回传！

# 2. 输入投影
#    global_tok = MLP(128 -> 256 -> GELU -> 256)                             # ~0.10M
#    obj_in     = concat(token_feat[64], rule_emb_primary[64], rule_emb_sec[64])  # 192d
#    obj_tok    = MLP(192 -> 256 -> GELU -> 256) + type_emb(group_id ∈ 0..7) # ~0.12M
#    x          = concat([global_tok.unsqueeze(1), obj_tok], dim=1)          # [B, 128, 256]

# 3. 主干（3 层 Pre-LN Transformer，带 QK-Norm + PyTorch SDPA）
#    3 × (Attn 256d/8H + FFN 256->512->256)                                  # ~1.58M
#    mask 掉 valid=0 的空槽位

# 4. 双头
#    Value Head:  concat(x[:,0], masked_mean(x)) [512] -> 256 -> GELU -> 1   # ~0.13M (线性标量，拟合 [-1,1])
#    Action Head: Pointer Attention                                          # ~0.13M
#      q = Linear(x[:, 0], 256)              # [B, 1, 256]
#      K = Linear(x[:, 72:128], 256)         # [B, 56, 256]
#      logits = (q * K).sum(-1) / sqrt(256)  # FP32, masked_fill(~opt_mask, -1e9)
```

总参数量：**约 `2.2M–2.6M`（纯权重 FP32 ~10 MB，BF16 推理 512 批量 `< 1.5 ms`）**。

---

### 3.5 `ppo_train.py`：纯在线 PPO + 零和符号翻转 GAE + 两阶段对手池

1. **核心超参（单张 RTX 5060 Ti 16 GB）**：
   - `N_envs = 512`（若 CPU/显存余裕充足升至 `1,024`）
   - `rollout_steps = 64` → 单轮更新 **`32,768`（或 `65,536`）样本**
   - `minibatch_size = 4,096`、`ppo_epochs = 2`、`clip_eps = 0.2`、`vf_coef = 0.5`、`max_grad_norm = 1.0`
   - **`gamma = 0.999`**、**`lam = 0.95`**（**严格零中间奖励**，仅终局 `+1 / 0 / -1`）
   - `AdamW(lr=3e-4, weight_decay=1e-4)`，50 update 线性 warmup + 余弦退火至 `1e-4`
   - `ent_coef` 线性退火：`0.015 → 0.0015`（保持早期充分探索，避免过早塌缩）
   - 混合精度：采样与前向用 `torch.amp.autocast("cuda", dtype=torch.bfloat16)`，logits、softmax、GAE、Loss 与主权重严格 FP32；每 50 updates 原子保存 `checkpoint + AdamW + step + rng` 支持无缝续训。

2. **必须精确实现的零和符号翻转 GAE（已在本项目原型实证）**：
   ```python
   # buf_rew[t]: 非终局为 0；终局时若 winner == active[t] 为 +1，若 winner == 1-active[t] 为 -1，平局 0
   adv = torch.zeros((T, N), dtype=torch.float32, device=device)
   last_gae = torch.zeros((N,), dtype=torch.float32, device=device)
   for t in reversed(range(T)):
       not_done = (~buf_done[t]).float()
       nv = next_val if t == T - 1 else buf_val[t + 1]
       na = next_active if t == T - 1 else buf_active[t + 1]
       sign = torch.where(na == buf_active[t], 1.0, -1.0)
       delta = buf_rew[t] + gamma * not_done * sign * nv - buf_val[t]
       last_gae = delta + gamma * lam * not_done * sign * last_gae
       adv[t] = last_gae
   ret = adv + buf_val
   ```

3. **两阶段简洁课程（14 套天梯卡组）**：
   - **Stage 1（`0 → 150 万` 局）**：14 套卡组均匀随机配对，100% 纯对称最新网络自博弈（双方同用最新模型采样并共同贡献 PPO 样本，最大化样本效率与平稳价值校准）；
   - **Stage 2（`150 万 → 500 万` 局）**：每 50 万局向冻结历史快照池入库 1 份权重；70% 并发环境跑最新对称自博弈，30% 并发环境由最新网执一席对抗历史池快照（仅对最新网席位计算 PPO 策略梯度，对手按 `1 - EMA_winrate` 反向加权抽选短板对局，参考 `PTCGNet` Stage 4）。

---

## 四、严格分阶段交付门禁（过一关再开下一关）

### Gate 0：工程等价与吞吐生死门（先做完并汇报，通过才准开训！）
运行 `python -m tools.reshadow_v10.gate0_verify` 必须同时满足：
1. **规则导出与编译**：`V10Cli --v10-export-rules` 成功导出 14 套卡组完整 `rule-tree/2`，`RuleInterpreter.compile()` 0 报错且支持梯度反传；
2. **规则等价性**：`V10ContractTests` 在全 14 套卡组跑 `1,000` 局随机合法走子：**0 崩溃、0 非法动作、0 死循环超限、选项数恒 `<= 56`**；
3. **防泄露测试**：构造仅改变对手暗手/未知牌库顺序的同公开前缀对局，验证 `global_feat / token_feat / token_rule_ids / opt_mask` 逐字节完全一致；
4. **硬吞吐指标（生死线）**：512 并发端到端（C# 步进 + 共享内存 + GPU `ReshadowV10Net` BF16 批推理）实测达到 **`>= 30–50 局/秒`**，并分项报告 C# 步进耗时、IPC 耗时与 GPU 推理耗时占比。
   - **若低于 `30 局/秒`**：立即停在 Gate 0 做热点剖析优化（如减少 `KernelV3` 拷贝/GC、提高 C# 线程数、开启 `torch.compile`），**严禁带着低吞吐启动训练！**

### Gate 1：100 万局生命力门（Stage 1 约 6–10 小时单卡）
- 每 25 万局执行 `eval_arena.py`（**500 对**全新盲测起手、14 套全覆盖、镜像换先后手，零搜索 `argmax`）：
  1. 100 万局时对随机策略胜率 **`> 92%`**；
  2. 25 万 → 50 万 → 75 万 → 100 万局对 **V9 冻结主线 `30/G3` 裸网** 呈现明确单调上升曲线；
  3. 留出局 Value Brier / MSE 持续下降且无崩盘。
- **止损**：若 150 万局后曲线完全横盘且仍显著弱于 V9 `30/G3` 裸网，停机审计 AR 映射/特征缺失/GAE 对齐，**严禁私自往 V10 里加回计划头、AST 接管或离线小样本微调**。

### Gate 2：成品验收门（Stage 2 300 万–500 万局）
- **500 对镜像盲测**：
  1. V10 **零搜索单网**（`< 20 ms/步`）显著击败 V9 `30/G3` 裸网，并同步报告与 V9 `30/G3 + 93 公开搜索`（0.88s/回合）的胜率与延迟对照；
  2. 全 14 套卡组无崩溃短板，单报虫妖/造物/增幅自然对局机制体检（仅作观测不入奖励）；
  3. **仅在 Gate 2 达标后（可选独立 A/B）**：测试在实战推理挂载极速 `V9BackwardSolver` 纯斩杀兜底（≤2 ms，零跨回合搜索）的额外净胜。

---

## 五、给 GPT 的首轮执行指令（可直接复制下发）

> 请严格按照 `docs/RESHADOW_V10_IMPLEMENTATION_SPEC_20261217.md` 与 `docs/RESHADOW_V10_EMPIRICAL_REPORT_FOR_GPT_20261217.md` 实现 Reshadow V10。
> 1. 立刻停止此前旧版 V10 草案里的双层计划/AST 路线/跨回合搜索方向，严格遵守规格书第一章的全部红线与 6 C# + 5 Python 文件上限。
> 2. **本轮只做 Gate 0**：实现 `tools/decksearch/V10/`、`tools/reshadow_v10/` 及 `Program.cs` 2 行入口，编译并运行 `gate0_verify.py`，先交付：1,000 局等价测试、防泄露逐字节一致测试、以及 5060 Ti 实测端到端吞吐（`games/sec`、`SPS`、C#/IPC/GPU 耗时拆解）。
> 3. **达到 `>= 30–50 局/秒` 的 Gate 0 门禁后再启动 Gate 1 的百万局纯在线 PPO 训练**；未过 Gate 0 前不要开训。
