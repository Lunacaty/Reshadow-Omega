# 234 · SpireNet（杀戮尖塔 2 AI）深度调研与 Reshadow-Omega 可借鉴技术报告

> **调研对象**：
> - 开源仓库：[YuuLuo/spirenet](https://github.com/YuuLuo/spirenet)（`v2.1`，适配 *Slay the Spire 2* `v0.114.0`）
> - 核心参考文件：`README.md`、`docs/TRAINING.md`、`py/spire/trainstep.py`、`host/` 目录
>
> **关联对比**：
> - 前序调研：[222-AlphaDefect调研与ReshadowOmega可借鉴技术报告.md](222-AlphaDefect调研与ReshadowOmega可借鉴技术报告.md)
> - 本项目基线：`tools/reshadow_omega/omega_core.py`、`tools/reshadow_omega/train_omega.py`、`tools/reshadow_omega/gpu_timeslice.py`、`game/tools/decksearch/Omega/`
>
> **报告目标**：系统拆解 SpireNet 如何将《杀戮尖塔 2》进阶 10（A10）的**裸网无搜索胜率**推至 72.6%–90.4%（比 AlphaDefect 裸网高出 10–19 个百分点），并与 Reshadow-Omega 对照，输出按优先级排序的可落地工程与算法借鉴清单。

---

## 一、SpireNet 概览与核心战绩

SpireNet 是针对《杀戮尖塔 2》最高难度 **Ascension 10（含第三幕双 Boss）** 的深度强化学习系统，采用 **`.NET 9` 原生无头宿主（SpireHost）+ 异步多卡 PPO + ExIt 搜索专家迭代 + 19M 级 Entity Transformer**。

### 1.1 `v2.1` 实测战绩（**裸网贪心、EMA 权重、推理期 0 搜索**）

| 职业 | 检查点 | 参数量 | 评测集 | 裸网贪心胜率 | 对比 AlphaDefect 裸网 |
| :--- | :--- | ---: | :--- | ---: | ---: |
| **Defect** | `DEFECT-S48-v31332-ema.pt` | 19.0 M | Dev + Blind (1,808 / 2,000) | **90.40%** | 76.7%（+13.7 pp） |
| **Silent** | `SILENT-S35v3-v133333-ema.pt` | 18.5 M | 独立复测 (8,986 / 10,000) | **89.86%** | 71.3%（+18.6 pp） |
| **Ironclad** | `IRONCLAD-S49-v41954-ema.pt` | 19.4 M | Dev + Blind (1,752 / 2,000) | **87.60%** | 67.9%（+19.7 pp） |
| **Regent** | `REGENT-S58-v8515-ema.pt` | 19.4 M | Dev panel (868 / 1,000) | **86.80%** | 74.1%（+12.7 pp） |
| **Necrobinder** | `NECROBINDER-S50-v43692-ema.pt` | 19.4 M | Dev + Blind (1,633 / 2,000) | **81.65%** | 63.1%（+18.6 pp） |
| **Fool** | `FOOL-S44f-v186154-ema.pt` | 19.5 M | Dev + Blind (1,452 / 2,000) | **72.60%** | 62.2%（+10.4 pp） |

> 注：官方说明 Necrobinder 与 Fool 主线最新未发布版本已分别达到 **83.40%** 与 **75.00%**。

### 1.2 系统吞吐与算力画像
- **典型硬件**：4× RTX 5090（2 张 Learner + 2 张 Actor 推理）+ ~180 CPU 核（16–32 个 Actor 进程，每个进程挂载 50–60 个 C# SpireHost）；
- **实测吞吐**：4M 模型 **55,000–70,000 步/秒**，19M 模型 **~32,000 步/秒**（4 Learner + 4 Actor 可再提速 ~1.7×）；
- **单职业训练量级**：4M 阶段约 14B–21B 步，Kickstart 迁至 19M 后再跑 0.7B–10B 步。

---

## 二、SpireNet 的 7 大核心技术拆解

### 2.1 “先小后大”两阶段 Kickstart 蒸馏（4M → 19M）
不直接从零冷启动训练 19M 大模型，而是采用固定三步工业配方：
1. **4M 高吞吐冲基线**：用 4M 网络（`d=224, 4 layers`）恒定 LR 跑 PPO，直到连续 9 小时评测增益跌破 1 个百分点（通常已达 80%–87%）；
2. **两阶段 Kickstart 蒸馏（`spire/kickstart.py`）**：
   - *Phase 0*：4M 老师行动，19M 学生（`d=384, 8 layers`）模仿老师策略与价值；
   - *Phase 1*：切换为 19M 学生自己行动，保留老师正则项（`pi_coef=1.0, v_coef=0.5`，并在高随机事件节点对老师策略做轻微均匀平滑 `smooth=[[6, 0.05]]`），待触发释放文件 `KICK_RELEASE` 后在 `1,200` 次更新内线性衰减至 0；
   - 仅用约 **0.2B 步**就让 19M 学生追平 4M 老师；
3. **19M 精调**：继续恒定低 LR（`3e-5`）+ KL 刹车跑 PPO 突破 90%。

### 2.2 极致系统工程：C 拼批内核 + 双端 CUDA Graphs（`py/spire/trainstep.py`）
- 作者实测发现 Python Eager Learner 在多进程共用 GPU（尤其是 WDDM 时间片切换）时，会因为 `host->device` 非锁页拷贝、`isfinite(loss)`、梯度范数读取等 CPU-GPU 同步点导致吞吐从 32k 暴跌至 11k 步/秒；
- **彻底零同步管线（`MicroStepper`）**：
  1. 用无 GIL 的 C 扩展 `collate_idx` 直接将样本索引拼入复用的 **Pinned Staging Buffer**（比 Python 拼批快 ~9×）；
  2. 按 Token 桶划分并向上圆整到少量固定 Batch 尺寸（padding 浪费 < 12.5%），一次异步拷贝到静态 GPU Buffer；
  3. 前向 + PPO Loss + 反向 + 诊断累加全部录制成 **CUDA Graph** 回放，梯度累加进持久 `.grad` 缓冲区，非有限梯度由 fused AdamW 在设备端直接跳过，每轮更新仅回读一次标量诊断和。

### 2.3 网络架构与结构化观测细节
- **Conditioned LayerNorm**：主干为无位置编码 Pre-LN Entity Transformer，**所有 LayerNorm 均按职业、进阶难度、座位数做条件调制**；
- **51-Bin 分布式价值头（HL-Gauss）**：将价值预测改为 `[-0.5, 2.5]` 上的 51 桶高斯平滑分布（`value_sigma=0.05`），并提供无损迁移脚本 `hlgauss_migration.py`；
- **`symlog` 数值缩放 + 零初始化机制编码器**：数值特征统一 `symlog` 缩放；新增的领域机制编码器（`relic_mech`、`class_mech`、`tactical_mech`、`fool_mech`、`crystal_mech`）全部通过**零初始化权重**热插拔挂载到旧检查点上；
- **结构化实体引用与精确算术摘要**：
  - `STRUCTURED_REFS` 显式表达实体间关联（如多目标牌对每个敌人的独立预览绑定、遗物/能力所绑定的具体卡牌）；
  - `CALC` / `FORECAST` 提供精确回合伤害、斩杀与格挡汇总；
  - `KNOWN_DRAW_POSITIONS` 严格区分“玩家通过置顶/置底已知位置的抽牌堆卡牌”与“未知顺序的剩余牌堆”。

### 2.4 跑通 ExIt（搜索回流训练，`spire/exit_teacher.py`）
AlphaDefect 两次尝试将小规模搜索标签蒸馏回网络均告失败，SpireNet 则在实战中跑通了搜索回流：
- 在 Linux 上利用 `fork(2)` 写时复制（CoW）瞬间克隆无头游戏状态，在重采样隐藏信息的多个平行世界中评估候选动作（严格拒绝包含未揭示预生成随机数的界面）；
- **核心防劣化门控**：只有当搜索最优动作**比网络原选择高出显著 Margin** 时，才将候选动作及搜索得分写入标签库；
- Learner 以 **Boltzmann 软目标**（`exit_coef=0.035~0.08`）按样本新鲜度加权拟合，并且**一旦策略追上搜索选择即封顶停止拉扯**。

### 2.5 高置信度步降采样与 KL 驱动自适应刹车
- **Confident Subsampling**：对策略已经高度确定的“水步”（$p > \tau$）按比例降采样跳过，但对高价值战略决策类型设置豁免名单（`confident_exempt_kinds`）；
- **KL 驱动 LR 刹车**：同时设置软阈值 `kl_lr_target`（超线自动降学习率）与硬阈值 `target_kl`（超线早停本轮更新），无需人工盯盘调 LR；
- **行为温度解耦**：战斗探索温度 `combat_temperature` 随步落盘，Learner 严格用落盘温度做重要性校正；战略决策混入显式探索并精确校正。

### 2.6 Hard-Case Replay + Rare-Deck Fork（防短板与防遗忘）
- 50% 训练对局不是随机新种子，而是来自三类困难/高价值回放：
  1. `seed_replay`：重打近期输掉的种子；
  2. `midrun_fork`：从近期败局的中盘安全节点分叉，重采样隐藏信息继续打；
  3. **`rare_fork_prob`**：专门抽取**卡组与遗物组合在近期对局中罕见的赢局**进行中盘分叉复盘，防止策略在长程训练中遗忘冷门强力体系。

### 2.7 Random Card Bans & Plans（防模式坍缩 + 零污染基线隔离）
- 在一定比例的对局中随机禁用 30% 卡池（`random_ban`）或定向禁用某强势核心流派（如 Fool 禁用旋律轴的 `plan`），并把禁卡/计划条件告诉网络，强迫 AI 掌握多样化冷门套路；
- **极佳的工程细节（`plan_is_free`）**：正常无禁卡模式对应 `plan_id == 0`，训练时对所有计划嵌入表的第 0 行做 `detach` 梯度隔离，使非零计划仅作为相对正常基线的残差偏移训练，确保禁卡探索绝不污染正常对局分布。

### 2.8 严格的自动化防泄密测试（`LeakTests.cs`）
- 不靠肉眼审代码检查战争迷雾，而是编写自动化 `LeakTests`：逐项篡改隐藏状态（抽牌堆顺序、后续房间/事件/奖励 RNG），断言观测编码器输出的二进制帧**逐位零变化**。

---

## 三、SpireNet vs AlphaDefect vs Reshadow-Omega 横向对照

| 维度 | AlphaDefect（`222`） | SpireNet（本报告） | Reshadow-Omega（本项目） |
| :--- | :--- | :--- | :--- |
| **裸网规模与强度** | ~数M 级，A10 裸网 62%–77% | 4M → 19M，A10 裸网 **72.6%–90.4%** | 2.31M（`d=192, 4L`），早期 RL 起步期 |
| **大模型扩容方式** | 单次手工扩容 + 零初始化 | **两阶段 Kickstart 蒸馏（4M → 19M）** | 尚未扩容，目前固定 2.31M |
| **跨职业/阶段条件化** | 6 职业拆独立模型 | 全层 **Conditioned LayerNorm**（职业/难度/座位） | 7 职业+3 阶段统一模型，仅在输入层拼接 `clan_emb` |
| **价值头设计** | 标量 MSE + HL-Gauss 辅助 | **51-Bin HL-Gauss 分布式价值头** | 3 分类 WDL 交叉熵 + KataGo 4 维辅助头 |
| **搜索回流（ExIt）** | 两次小样本搜索蒸馏均失败 | **Margin 门控 + Boltzmann 软目标 + 追平封顶**跑通 | 每次全量记录 `GumbelSearchPilot` Completed-Q 软分布 |
| **样本效率与抗遗忘** | 存档点 $[\hat{p}(1-\hat{p})]^3$ 加权 | **高置信步降采样 + 败局重放 + 罕见构筑复盘 + 随机禁卡** | 目前均匀打完整局 + 少量手工战术演练 |
| **GPU/CPU 吞吐优化** | 异步 PPO + 切片提交 + 背压 | **C 拼批内核 + Pinned 内存 + 双端 CUDA Graphs** | 离线 `OTRAJ003` 分片 + `gpu_timeslice.py` 仲裁 |

---

## 四、Reshadow-Omega 可直接落地的 7 项核心借鉴（按 ROI 排序）

### 【P0 · 立即高回报，直击当前痛点】

#### 1. 在 `PreLnBlock` 中引入 Conditioned LayerNorm（AdaLN / FiLM）
- **痛点**：Reshadow-Omega 用一套 2.31M 网络同时处理 **7 个职业 × 7 个对手职业 × 3 个阶段（Mulligan / Main / PendingChoice）**，目前仅在输入端拼接 `clan_emb` 与阶段标志位，深层注意力块缺乏显式条件调制，容易产生跨职业/跨阶段梯度干扰。
- **落地方式**：
  - 在 [omega_core.py](file:///e:/text/reshadow/tools/reshadow_omega/omega_core.py) 的 `PreLnBlock` 中，为 `ln1`、`ln2` 增加轻量级条件仿射调制（由 `own_clan_emb + opp_clan_emb + phase_emb` 经零初始化线性层输出 `Δγ, Δβ`）；
  - 同样在 C# `NativeSimdInferencer` 对齐这组逐元素乘加（计算量几乎为零），并通过零初始化保证加载旧权重第一步输出完全等价。

#### 2. 在 `train_omega.py` 中引入“高置信度简单步降采样（Confident Subsampling）”
- **痛点**：一局《影之诗》中约有 40%–60% 的决策是显而易见的单线操作（例如 1 费拍唯一 1 费怪、空场点结束回合），全量回传既稀释梯度又拖慢训练。
- **落地方式**：
  - 在 `GumbelSearchPilot.cs` 落盘或 `train_omega.py` 采批时，对满足“先验最大概率 $p_{\max} > 0.92$ 且搜索未改选”的简单主阶段步，按 `confident_keep = 0.2~0.3` 降采样；
  - 参照 SpireNet 的 `confident_exempt_kinds`，对 **Mulligan（换牌）、PendingChoice（抉择/融合/检索）、进化/超进化回合、任一方血量 ≤ 10 的斩杀临界回合** 设为 100% 豁免保留。

#### 3. 借鉴 `Rare-Deck Fork` + `Random Card Bans` 消除自动构筑的冷门流派偏置
- **痛点**：我们在 `docs/209` 指出，双层构筑演化最大的理论风险是“对弈 AI 只擅长打自己常见的主流梦魇/皇家，遇到冷门组合技不会打而将其误杀”。
- **落地方式**：
  - **Rare-Deck 重放**：在自对弈采样缓冲中统计各流派/核心卡组合的出场频次，对低频构筑的对局或中盘胶着快照提高采样权重；
  - **训练期随机禁卡生成构筑**：在部分自对弈局中随机屏蔽当前 T1 热门卡（20%–30%）让构筑器生成非主流套牌参与对弈，迫使 `ReshadowOmegaModel` 真正依赖 `SymbolicAstEncoder` 与 `MY_DECK_CTX` 泛化，而不是死背几套主流牌表。

---

### 【P1 · 冲规模与突破上限的关键升级】

#### 4. 为固定张量形状的 `ReshadowOmegaModel` 落地 CUDA Graphs（零同步微批管线）
- **天然优势**：SpireNet 序列长度可变，还必须专门做 Token 分桶和动态 Padding 才能录 CUDA Graph；而我们项目的张量形状本身就是**完全定长**的（`MAX_TOKENS=48, MAX_ACTIONS=64`），录 CUDA Graph 的工程难度比 SpireNet 低一个数量级！
- **落地方式**：
  - 参考 `py/spire/trainstep.py`，在 `train_omega.py` 中将 `batch_size` 固定、把前向 + 多头 Loss + 反向录制成单个 `torch.cuda.CUDAGraph`，使用静态输入/输出 Buffer + Pinned 异步拷贝 + 设备端标量累加；
  - 同时在推理守护进程（`omega_core.py`）对常用 Batch（如 16/32/64/128）录制推理 CUDA Graph，彻底消除 2.31M 小模型的 Python 调度与 WDDM 时间片同步开销。

#### 5. 预留“2.3M → 10M+”两阶段 Kickstart 蒸馏扩容通道
- **策略意义**：在云端跑通大规模 Stage 5 自对弈时，先用当前极速的 **2.31M 网络**刷出高强基线；当验证曲线进入平台期、确认受限于模型容量时，直接复刻 SpireNet 的 **Kickstart 配方**：
  - Phase 0：2.31M 老师自对弈，10M 学生（如 `d=320, 6L` 或 `d=384, 8L`）同步蒸馏策略 + WDL + 信念头；
  - Phase 1：切换 10M 学生自对弈，老师 KL 项在固定步数内线性衰减归零，再继续强化学习冲上限。

#### 6. 引入 KL 驱动的自动学习率刹车（`kl_lr_target` + `target_kl`）
- **落地方式**：在 `train_omega.py` 的每个 epoch/步末监控当前策略与 R-NaD 锚点（或本代起始快照）的平均 KL 散度；超过 `kl_lr_target` 自动衰减 LR，超过 `target_kl` 提前中止该批过拟合更新，替代纯余弦退火盲降 LR。

---

### 【P2 · 长期工程防线与精细化打磨】

#### 7. 补齐自动化反信息泄露测试（`LeakTests`）与“已知牌库位置”编码
- **自动化战争迷雾测试**：仿照 SpireNet `host/SpireHost.Obs/Tests/LeakTests.cs`，在 C# 自检套件中新增测试——对同一真实对局状态，随机洗牌对手未知牌库、替换对手未公开暗牌、篡改未来 RNG 种子，断言 `OmegaEncoder.Encode(...)` 输出的全部数组（`CardIndices`、`EntityFeatures`、`ActionFeatures`、`OwnDeckBag`、`ObservedOppBag`）**逐字节完全一致**。
- **已知牌序区分**：对于《影之诗》中明确置顶、置底或明牌检索回牌库的卡牌，参照 `KNOWN_DRAW_POSITIONS` 在观测中与未知随机牌堆区分表达，同时不泄露其余未知牌序。
- **数值 `symlog` 缩放**：在后续大版本特征重整时，对大跨度数值特征（如无限堆叠的墓地/增幅/血量/伤害计数器）优先采用 `symlog(x) = sign(x) * ln(1 + |x|)`，避免硬截断丢失高数值区间的梯度。

---

## 五、总结：AlphaDefect + SpireNet 的组合落地优先级

将 [222 号报告](222-AlphaDefect调研与ReshadowOmega可借鉴技术报告.md) 与本报告合并，针对 **Reshadow-Omega** 最具性价比的近期施工顺序如下：

1. **特征与结构（单卡即可见效）**：`OmegaEncoder.cs` 补齐引擎预计算确定性动作后果（AlphaDefect，+8.3 pp 核心项）+ `PreLnBlock` 接入零初始化 Conditioned LayerNorm（SpireNet）；
2. **训练与采样效率（同等算力翻倍收益）**：`train_omega.py` 接入 EMA + Muon + 高置信度简单步降采样 + KL 自动刹车；自对弈引入 5–9 回合胶着残局 $[\hat{p}(1-\hat{p})]^3$ 重练与 `Rare-Deck` 罕见构筑加权；
3. **云端规模化与突破上限**：利用本项目定长张量优势落地 **CUDA Graph** 零同步训练/推理，上高多核云机（`1×4090 + 24~32+ vCPU`）将自对弈推至数万~十万局规模；平台期用 **跨代快照池蒸馏** 或 **2.3M → 10M+ Kickstart 扩容** 继续突破天花板。
