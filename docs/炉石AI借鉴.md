https://github.com/AmazingAmbudance/HearthPilot 这个项目有没有值得我们的V9架构学习的地方?

Searched "AmazingAmbudance/HearthPilot" OR "HearthPilot" github hearthstone
Ran gemLatch V9 architecture recon · Exited with code 7
Ran fetch HearthPilot GitHub repo structure and README · Exited with code 1
Ran shallow clone HearthPilot and list structure

正在后台同步分析两边的架构：一方面通过 GemLatch 侦察本地 `e:\text\reshadow` 的 V9 架构，另一方面浅克隆 `AmazingAmbudance/HearthPilot` 仓库以检查其真实实现细节。待完成后会为你做系统对比。

Analyzed README.md:L1-129
Analyzed REPORT.md:L1-390
Analyzed IMPROVEMENT-PLAN.md:L1-162
Analyzed DEV-PLAN-DELTAV.md:L1-254
Analyzed DEV-PLAN-SIMLABEL.md:L1-233
Analyzed DEV-PLAN-DECKFOCUS-CLOCK.md:L1-105

已拉取并研读完 HearthPilot 的 README 与四份核心设计/实验报告（涵盖 FasterStone 仿真加速、Gumbel/Beam EV 搜索、EOT Mask v3、有界策略先验、ΔV 兄弟排序优势头、空过/生存时钟以及配对评测体系）。正在等待本地 V9 架构的 GemLatch 侦察完成，随后将结合两者具体代码做深度对照。

Analyzed task_20261215_093910_6233bd.json:L1-26
Ran continue GemLatch V9 recon session
Analyzed output.txt:L1-350

已继续复用 GemLatch 会话以完整获取本地 V9 架构的侦察摘要，待返回后将针对 V9 的具体模块与 HearthPilot 源码做逐层深度对比。

Analyzed task_20261215_094059_d940e1.json:L1-24
Analyzed RESHADOW_V9_ARCHITECTURE_20261214.md:L1-381
Analyzed RESHADOW_V9_A_LOG_20261215.md:L1-141
Ran verify HearthPilot key code mechanisms
Analyzed output.txt:L60-420

**结论：非常值得学，但要“挑着学”。**

两者底层架构高度同构（都是 **.NET 10 模拟器 + Python PyTorch GPU + 二进制 IPC + 自博弈迭代**），但路线互补：
- **我们的 V9 在方法论与上限上更超前**：零 `CardId` 的类型化规则图泛化、严格公有信息边界、面向**零搜索单网部署**的交接点配对对比（[RESHADOW_V9_ARCHITECTURE_20261214.md](file:///e:/text/reshadow/docs/RESHADOW_V9_ARCHITECTURE_20261214.md)）。
- **HearthPilot 在“怎么把理论跑出真胜率”的工程与诊断细节上极其扎实**：仿真加速、GPU 推理、特征去噪、长程辅助监督、防自举评测体系，恰好精准命中 V9 当前日志（[RESHADOW_V9_A_LOG_20261215.md](file:///e:/text/reshadow/docs/RESHADOW_V9_A_LOG_20261215.md)）里正在卡壳的几个核心瓶颈。

---

### 一、最值得 V9 吸收的 6 个设计（均不违背 V9 零卡名 / 零人工奖励边界）

#### 1. 「空过时钟 / 生存时钟」通用辅助测量头 → 直击 V9 跨回合囤牌与长程信用分配瓶颈
- **HearthPilot 做法**（[DEV-PLAN-DECKFOCUS-CLOCK.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/DEV-PLAN-DECKFOCUS-CLOCK.md)、[AutoStoneClock.cs](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/AutoStoneClock.cs)）：
  不写任何卡名/打法书奖励，而是用引擎定义两个纯物理竞速分布：
  - **空过时钟 $k$（Goldfish Clock）**：对手不动，我方随机抽余牌、用快速策略 + 斩杀求解最快几回合获胜，得分布 $P(k \le t)$；
  - **生存时钟 $j$（Survival Clock）**：我方不动（保留阻挡），对手在公平世界下最快几回合打死我方，得分布 $P(j \le t)$；
  - 再加上零成本读取的短期观测（下回合结束时我方血量/场面/存活），作为辅助测量头挂在主干上。
- **为什么极适合 V9**：V9 在 12 月 15 日 16:21 / 17:02 的日志里暴露出“虫妖跨两回合留零仍为 0、造物鱼会融合不会留/打产物、29 例有利停手里短视估值看反 18 例”，根因是单靠终局 0/1 胜负信号太稀，而 V9 又严禁加“留零费牌加分”这种作弊奖励。
  把 **空过时钟 / 生存时钟** 做成 [model.py](file:///e:/text/reshadow/tools/reshadow_v9/model.py) 里类似 `event_pred` 的**训练期辅助头**（零搜索推理时完全不启用，不增加部署成本，只塑造共享主干和 `EventMemoryUpdater` 的跨回合表征），能完全合法地给主干提供“保留这张牌会让我的斩杀时钟从 9 回合缩到 6 回合，且生存时钟还够撑”的密集梯度。

#### 2. 「幻影税（Phantom Tax）」特征审计 + 单调性扰动测试 → 直击 V9 价值头排序不准
- **HearthPilot 做法**（[REPORT.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/REPORT.md)、[DEV-PLAN-DELTAV.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/DEV-PLAN-DELTAV.md)、[train_autostone.py](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/train_autostone.py)）：
  1. **EOT Mask v3 清幻影税**：他们排查出三类严重污染回合末估值的隐蔽特征——**已过期的当回合临时状态、引擎内部伴生计数器生成导致的跳变、无序区域（牌库/墓地等）实体携带的无意义槽位序号**。清掉这三项后（三项幻影税归零），同训练框架直接净涨 **+8.0 ~ +10.0 pp**（McNemar $p=0.00042$）。
  2. **廉价单调性扰动检查**：在真实回合末局面上做单一受控扰动（敌方主战者 -3 血、移除无亡语敌方随从、随从攻血 ±1），统计价值头“往反方向变化”的比例与幅度中位数，直接对比同根候选的真实分差。
- **V9 落地建议**：V9 在 21 号日志里出现“最高预测档 92.4% 实收 80.8%、110 次仅靠价值估分改招净 −3.5”。建议对 [V9Observation.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9Observation.cs) 与 [schema.py](file:///e:/text/reshadow/tools/reshadow_v9/schema.py) 的 `global_dim=98` / `entity_dim=128` 做一次**幻影税审计**（特别是回合切换边界残留计数、无序素材/墓地槽位泄漏、非实质版本跳变），并把单调性扰动做成自动化回归单测。

#### 3. FasterStone 惰性借用 + 写时复制克隆（CoW）→ 成倍拉升 V9 分叉与多世界采样吞吐
- **HearthPilot 做法**（[Game.cs](https://github.com/AmazingAmbudance/HearthPilot/blob/main/fasterstone/engine/SabberStoneCore/src/Model/Game.cs)、`EngineProof --b13-tag-isolation-only`）：
  在克隆对局（`CloneExact`）时启用 `CloningLazyDormant` + `IdEntityDic.BorrowAll`，子分支默认借用父局中未触碰的休眠/静态实体，仅在写入时拷贝，并跳过回放日志和冗余任务队列；配套专门的标签隔离验证器证明**与未优化引擎零差异**，直接将搜索速度提升 **6.65× ~ 6.8×**。
- **V9 落地建议**：V9 刚在 14 号实验靠重构状态表把求解开销砍半（827MB → 311MB），但 V9 重度依赖 [V9World.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9World.cs) 的后台 `Fork` 克隆和 19/21/25 号的多牌序重抽。把 `KernelV3` 的克隆升级为 **CoW 惰性借用 + 逐字节隔离校验**，能直接释放几倍的训练期分叉预算。

#### 4. 分桶 CUDA Graph + 单块连续缓冲区的低延迟采集推理（`autostone_fast_inference.py`）
- **HearthPilot 做法**（[autostone_fast_inference.py](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/autostone_fast_inference.py)、[autostone_gpu_server.py](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/autostone_gpu_server.py)）：
  把所有输入张量按固定布局打进**一整块连续显存 buffer**（通过 slice view 喂给模型，消除大量零碎 H2D 拷贝），对常见 `(batch, tokens, history)` 维度分桶捕获 `torch.cuda.CUDAGraph`，并设显存水位保护（超宽或超长自动回退 eager）。
- **V9 落地建议**：V9 的 [V9WaveServer.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9WaveServer.cs)（`V9WAVE03`）和 [wave_client.py](file:///e:/text/reshadow/tools/reshadow_v9/wave_client.py) 已经做了二进制流与训练期自适应分桶，但在**采集/评估侧**（21 号单次跑 2.7 万次虚拟推理 + 8.2 万次实际续局步）小/中 batch 前向调度开销依然很大。借鉴其「单块连续 buffer + 常见形状桶 CUDA Graph + 2,000+ 动作超大菜单回退 eager」（规则编码结果按规则版本和权重冻结缓存）可直接压低每代采集墙钟时间。

#### 5. 有界策略先验（Bounded Policy Prior）→ 解决 V9 老师/前瞻“噪声掀桌”问题
- **HearthPilot 做法**（[AutoStoneSearch.cs](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/AutoStoneSearch.cs)、[REPORT.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/REPORT.md)）：
  选根时不用纯价值/模拟 EV 覆盖策略，而是用**有界先验项**：
  $$\text{score}(a) = \text{EV}(a) + \lambda \cdot \operatorname{clip}\big(\log \pi(a) - \max_{a'} \log \pi(a'),\, -5,\, 0\big)$$
  当 $\lambda = 0.002$ 时，先验最多修正 $0.01$ 胜率：两个候选评估接近时由策略先验破平（防止估值噪声把好动作掀翻），一旦模拟发现了真正高价值的低先验 combo，`-5` 下限又确保不会被先验压死。这项改动在 1,600 局配对里净涨 **+5.88 pp**（$p = 3.04\times 10^{-5}$），改招子集 +6.93 pp。
- **V9 落地建议**：V9 在 11 号（纠偏头太容易插手，净 −19）和 21 号（神经前瞻直接抢出招权，净 −1.5）都栽在了“噪声估计轻易覆盖原策略”上。虽然 V9 最终部署是零搜索，但在**训练期第三层投票、神经前瞻提案器、以及带搜索对比基线**里，直接引入这个有界先验公式非常干净有效。

#### 6. 离线同根排序评测集（SRB）+ 固定 Combo 护栏 + AIVAT 运气减方差
- **HearthPilot 做法**（[DEV-PLAN-DELTAV.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/DEV-PLAN-DELTAV.md)、[DEV-PLAN-SIMLABEL.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/DEV-PLAN-SIMLABEL.md)、[AutoStoneCounterfactual.cs](https://github.com/AmazingAmbudance/HearthPilot/blob/main/exp/AutoStoneCounterfactual.cs)）：
  1. **固定只读 Combo 护栏（`lethal116` + `setup70`）**：每次改损失/权重，不仅跑整局配对，还跑固定的 100+ 个已确认存在铺垫/斩杀机会的离线局面，测策略先验对正确起手的 `recall@1` / `recall@4`（掉超 3pp 一票否决）。相比 V9 目前在 32 局自然开局里只撞到 2~5 局虫妖零费机会（分母极小、波动极大），**只读离线机会基准集**能把机制进步/遗忘的观测灵敏度提高一个数量级，且完全满足 V9“不进训练、仅作隔离观察”的红线。
  2. **标签策略与真值策略解耦**：离线评判同根排序时，生成训练标签的续打策略与评测真值的续打策略**必须不同**，否则会出现“同一个估计器自己夸自己”的虚假增益。
  3. **AIVAT 风格抽牌运气控制变量**：每次随机抽牌/随机效果发生时，从终局分里减去 $V(\text{实际结果}) - \mathbb{E}[V(\text{所有可能结果})]$。只要随机分布是对的，哪怕 $V$ 本身不准，估计量也严格无偏。这与 V9 已实现的 `unbiased_truncated_diff`（[losses.py](file:///e:/text/reshadow/tools/reshadow_v9/losses.py)）同源，扩展到抽牌随机性上正好能压低 V9 在 19 号日志遇到的“换未来牌序翻转 103/452 组”的巨大方差。

---

### 二、HearthPilot 替我们踩过的 4 个坑（同样高价值，直接印证 V9 判断）

1. **纯终局 0/1 BCE 训出来的标量 $V$ 有约 0.80 AUC 天花板，撑不起同根近邻排序**
   HearthPilot 实测同根候选间胜率差中位数仅 ~0.09，再堆数据或做 TD($\lambda$) 自举也突破不了 0.80 AUC——这完全解释了 V9 21 号“仅靠价值估分改招反而净 −3.5”，也印证了 V9 用**相对配对差 `L_pair`** 直接更新动作分差而不是迷信标量 $V$ 是对的。
2. **中途剪枝的束搜索老师会把“剪掉亏场铺垫”的坏味道传染给学生**（[IMPROVEMENT-PLAN.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/IMPROVEMENT-PLAN.md)）
   HearthPilot 花了很大代价才发现：每步评估中间状态并剪枝的老师永远不会教“先亏场面再打 combo”，最终转向“只在回合末评估 / 完整续局”。这从侧面验证了 V9 坚持“允许老师先走亏分前缀、只以学生接手后的终局差计分”的核心押注是正确的。
3. **克隆后重设 RNG 不等于公平重抽牌序**（[DEV-PLAN-SIMLABEL.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/DEV-PLAN-SIMLABEL.md)）
   HearthPilot 曾跑出 +4.3pp 的离线提升，事后复查才发现引擎默认从固定牌库顶抽牌，64 次展开其实偷看了相同未来牌序。V9 在 19/25 号已经开始做改牌序对照，强烈建议仿照 HearthPilot 把**“篡改暗手与未抽牌序后断言模型/提案器输出逐字节一致”**固化为 `--v9-contract-test` 的必跑项。
4. **弱陪练训出的模型对强对手会倒退**（[REPORT.md](https://github.com/AmazingAmbudance/HearthPilot/blob/main/docs/REPORT.md) 更新 3）
   在会浪费费用/漏攻击的弱对手上提升 +7pp 的模型，换到强对手 `GoldenPilot` 面前反而 −2.5pp。V9 在迭代交接对手池时，需持续监控对手“未用费用/漏攻率”，防模型过拟合到弱对手习惯。

---

### 三、不要照搬到 V9 的 2 类设计（与 V9 架构边界冲突）

1. **`CardId` 词表 + 卡牌文本向量 + 固定 52 套牌组池的贝叶斯 `DeckInference`**：HearthPilot 强绑定标准环境固定构筑；V9 的核心护城河是 [V9RuleGraphCompiler.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9RuleGraphCompiler.cs) + `RuleInterpreter` 的零卡名规则语义泛化，绝不能倒退回背卡号和背牌表。
2. **线上长耗时搜索与手工启发式 `H` / 打法书混分**：HearthPilot 实战靠每秒数千节点搜索和 `deck_plans` 撑下限；V9 追求零搜索单网部署且严禁手工规则加分。HearthPilot 的搜索技巧（Gumbel / 有界先验 / 计划复用）**只应吸收进 V9 的训练期提案器与离线诊断工具**，不要带入 V9 的推理部署路径。

---

### 四、建议在 V9 中的落地优先级

| 优先级                     | 借鉴项                                                              | V9 对应落点                                                                                                                                                                                               | 直接解决的问题                                                              |
| -------------------------- | ------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| **P0（立刻低成本见效）**   | **幻影税审计 + 单调性扰动 + 只读离线 Combo 护栏集**                 | [V9Observation.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9Observation.cs)、`--v9-contract-test`、隔离评测器                                                                                       | 定位价值头 92.4%→80.8% 失真；解决 32 局自然开局机会分母过小看不清进展的问题 |
| **P1（攻克当前核心瓶颈）** | **空过/生存时钟辅助头 + AIVAT 抽牌控制变量**                        | [V9World.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9World.cs)、[model.py](file:///e:/text/reshadow/tools/reshadow_v9/model.py)、[losses.py](file:///e:/text/reshadow/tools/reshadow_v9/losses.py) | 给跨回合囤牌/铺垫提供零作弊密集表征梯度；压低 19 号改牌序暴露的高方差       |
| **P2（放大算力杠杆）**     | **KernelV3 惰性 CoW 克隆 + 采集侧分桶 CUDA Graph + 提案器有界先验** | `KernelV3` 克隆路径、[wave_client.py](file:///e:/text/reshadow/tools/reshadow_v9/wave_client.py)、[V9BackwardSolver.cs](file:///e:/text/reshadow/tools/decksearch/V9/V9BackwardSolver.cs)                 | 成倍提升每代分叉与多世界采样吞吐；防止前瞻/第三层投票噪声掀桌               |

如果你对其中某一项（比如 **V9 版“空过/生存时钟”辅助头** 的具体无泄漏定义，或 **`V9Observation` 幻影税 & 单调性审计清单**）感兴趣，我可以顺着当前 V9 代码帮你把接口和验收方案细化出来。