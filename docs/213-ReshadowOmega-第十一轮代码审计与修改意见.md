# 213 · Reshadow-Omega 第十一轮全栈代码审计与修改意见（重训前定稿版）

> **审计范围**：`docs/210-ReshadowOmega-交接文档.md` 所覆盖的 Reshadow-Omega 全栈代码（`tools/reshadow_omega/*.py`、`game/tools/decksearch/**/*.cs`、`game/tools/decksearch/wwwroot/*.js`）及配套改动的 `game/src/KernelV3/**` 内核文件。  
> **审计基调**：忽略已淘汰的旧版 28 维权重产物（`sv2_01_omega.{pt,rnet}`），聚焦**从零重训新模型前会导致监督信号污染、训练↔推理分布失配、战争迷雾失真、内核状态串改或静默错位的真实代码缺陷**。已逐条复核并剔除伪问题（见文末第 3 节），供执行模型按单逐项修复。

---

## 1. 问题总览与优先级矩阵

| 编号 | 级别 | 模块 | 核心症状 | 对从头训练 / 搜索实力的影响 |
| :--- | :---: | :--- | :--- | :--- |
| **#1** | **P0** | `OmegaTrainingPipeline.cs`<br>`BootstrapBeamTeacher.cs` | 三处轨迹采集路径在 `SelectMode / PlayVariant / DiscoverCard` 上灌入「恒选第 0 项（`0.94` one-hot）」假标签，或在 DAgger 中清空教师已搜出的分支真解并自蒸馏早期裸先验 | **直接毁坏抉择策略头**：58+ 轮课程持续向分支模式卡灌入「无脑选模式 0」毒标签或未训练裸先验 |
| **#2** | **P0** | `omega_core.py`<br>`train_omega.py`<br>`OmegaInference.cs` | `OpponentBeliefNet` 前向未屏蔽衍生卡（`isToken`）与非敌方职业卡，导致 6 个外职业卡与 ~45 张衍生卡混入暗牌期望嵌入 `exp_emb`，且导出时才突改衍生卡 `bias=-8` | **污染主干暗牌表征 + 制造训推分布跳变 + 稀释 Gumbel 定向决定化置信度** |
| **#3** | **P1** | `omega_core.py` | 对整颗 `[MY_DECK_CTX]` Token 的模态丢弃误乘 `1 / (1 - p) = 1.5385x`（将逐神经元 Inverted Dropout 公式误用于整槽位屏蔽） | **价值头输入尺度偏移**：`wdl_hid + SiLU` 训练期只见过 `0` 或 `1.5385x`，推理期却输入 `1.0x` |
| **#4** | **P1** | `omega_core.py`<br>`OmegaInference.cs`<br>`Stage1SelfTest.cs` | `RNETv210` 缺少特征维度契约与字节长度/EOF 强校验（错位静默读垃圾浮点数）；`IsExactBaseCardOrder` 硬编码旧词表名；`--self-test` 强耦合外部 `.rnet` 文件 | **工程契约脆弱**：旧 `.rnet` 或维度升级时静默读错全部后续权重；删旧权重后 `--self-test` 直接崩 |
| **#5** | **P1** | `BattleState.Clone.cs` | `CloneDeterminized` 未根据公开 `CrestArea` 中的信仰面板（`IsFaith`）做双向合法性约束 | **跨卡包（`sv2-03` / `sv2-06` / `standard`）战争迷雾失真**：给无信仰对手塞废卡，或漏采样必带信仰卡 |
| **#6** | **P2** | `BattleState.cs` | `SpawnCopy(exact: true)` 直接复用原实体的 `_granted` `AbilityDef` 引用而未调用 `NewGrantedInstance()` | **内核精确复制串改**：复制体与本体共享可变护盾充能（`DamageChargesRemaining`）并在耗尽时连坐删除 |
| **#7** | **P2** | `OmegaEncoder.cs`<br>`OmegaTrainingPipeline.cs` | 词表扩容用 `_vocab.Count` 赋新 ID 在非连续种子词表下会撞号；`RunFullCurriculum` 从头训练仍隐式继承旧 `sv2_01_base_vocab.json` | **词表碰撞隐患与历史死词残留** |
| **#8** | **P2** | `GumbelSearchPilot.cs` | ① `ChoiceBranchStat.BestSubSequence` 被后续世界首项无条件覆盖；② 候选数 `>8` 的前置抉择退化为 0 搜索；③ 随机斩杀 4 种子复核假阳性率达 `6.25%` | **搜索抉择精度损失与随机斩杀短路的 `1.0` 假确定性训练标签** |
| **#9** | **P2** | `train_omega.py`<br>`Stage3SelfTest.cs` | ① 验证集切分仅在 `±96` 步内找局界，小于 900 步长局上限导致同局跨 train/val 泄漏；② `RunPython` 不捕获 `stderr`，子进程报错无堆栈 | **验证集轻微同局泄漏与无人值守排障盲区** |

---

## 2. 逐项问题详述、代码定位与修改意见

### 问题 #1（P0）：三处轨迹采集路径污染 `SelectMode / PlayVariant / DiscoverCard` 监督信号

#### 精确定位
1. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1431-1458`（`CollectGenericTacticalDrills` 中 `kind == 4` 多模式抉择特训）
2. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1686-1711`（`PlayAndRecordMatch`，被 Stage 4 `CollectTeacherTrajectoriesStreaming` 直接用于生成 `stage4_bootstrap.otraj`）
3. `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:1122-1173`（`DaggerInteractiveAgent.ChooseActionIndex` 与 `AnswerPendingChoice`）
4. `game/tools/decksearch/BootstrapBeamTeacher.cs:326-366`（`StepAndBranchAll`）与 `602-664`（`RankChoiceOptions`）

#### 根因分析（三条独立但叠加的污染链路）
- **链路 1A（`CollectGenericTacticalDrills` `kind == 4` 100% 灌入「恒选模式 0」毒标签）**：
  - 在 `OmegaTrainingPipeline.cs:1432-1438` 中，代码先用 `Array.FindIndex` 直接找出 `mc.CardId` 的 `PlayCard` 动作索引 `idx`。只要该模式卡可打出（特训构造保证了 `pp = max(BaseCost, ...)` 且手牌放入了该卡），`idx >= 0` **恒成立**，导致第 `1437-1438` 行的 `if (idx < 0) idx = teacher.ChooseActionIndex(...)` **100% 被跳过**！
  - 因此 `teacher._queuedChoices` 队列始终为空。随后第 `1439` 行 `runner.Execute(acts[idx])` 挂起 `SelectMode`，第 `1446` 行调用 `teacher.AnswerPendingChoice(runner, prompt)` 时直接跌落到 `RankChoiceOptions(runner, prompt, summary).FirstOrDefault()`。
  - 而在 `BootstrapBeamTeacher.cs:609-610` 中：
    ```csharp
    if (prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.PlayVariant or ChoiceKind.DiscoverCard && prompt.MinSelect == 1)
        return distinct.Select(id => new[] { id }).ToList();
    ```
    `FirstOrDefault()` **永远确定性返回 `[distinct[0]]`（即第 0 项模式）**！例如特训构造的正是「己方 5 血面临敌方 3 个 3/3 场攻斩杀」危局（第 `1417-1422` 行），打出《理光的证明》时教师本应选模式 2（全场 4 伤清场苟活），这里却 100% 选模式 0（土之印 +4 等死），并在第 `1448-1451` 行写下 **`tPol[0] = 0.94f`**！
  - 更糟的是：若遇到多选模式卡（如「4 选 2」，`prompt.MinSelect == 2`），`BootstrapBeamTeacher.cs:609` 因 `prompt.MinSelect == 1` 不成立而跌落到下方的 `ScoreTarget(id)`（第 `622` 行），**把模式序号 `0, 1, 2, 3` 当作场上随从的 `EntityId` 去 `entityLookup` 查表**！同时 `OmegaTrainingPipeline.cs:1448` 只取 `ans[0]` 标成单点 `0.94f`。
  - 由于 `stage4_tactical_drills.otraj` 在 `OmegaTrainingPipeline.cs:605-607` 中**常驻于整个 Stage 4 + Stage 5 全部迭代（共 58+ 个训练 Epoch）**，这条假标签会从头到尾锁死所有模式卡的分支策略。

- **链路 1B（`PlayAndRecordMatch` 漏做无偏保护 + `StepAndBranchAll` 丢弃次级抉择计划）**：
  - 第九轮审计仅在 `DaggerInteractiveAgent` 中加了 `teacherHasNoOpinion` 判断，**遗漏了 `PlayAndRecordMatch`（`OmegaTrainingPipeline.cs:1686-1711`）**。
  - 在生成 720 局 `stage4_bootstrap.otraj` 时，`agents[cp]` 是 `BootstrapBeamTeacher`。一旦出现以下任一场景，教师的 `_queuedChoices` 就会为空或失配，从而退化为 `RankChoiceOptions(...).FirstOrDefault()`（恒返回第 0 项），并被 `PlayAndRecordMatch` 第 `1700-1705` 行写成 **`0.94` 专家 one-hot 标签**：
    1. **`DiscoverCard`（发现随机卡池）**：`ChooseActionIndex` 在 `w0Seed` 克隆世界里生成的随机候选卡 ID 与真实 `runner` 执行时生成的候选卡 ID 不同，`_queuedChoices` 校验失败（`BootstrapBeamTeacher.cs:175`）后退化为恒选第 0 张发现卡；
    2. **同一动作触发的第 2 个及后续 `PendingChoice`**：`BootstrapBeamTeacher.cs:354-365` 的 `StepAndBranchAll` 在 `while` 循环里消解了所有次级抉择 `subPrompt`，但第 `365` 行 `new MacroMovePlan(rootKey, new[] { options[o] })` **只保存了第 1 个抉择 `options[o]`，把后续次级抉择答案全部丢弃**；
    3. **回合开始 / 回合结束自动触发的 `SelectMode`**：不经过 `ChooseActionIndex`，`_queuedChoices` 为空。

- **链路 1C（`DaggerInteractiveAgent.AnswerPendingChoice` 误杀教师已搜出的 `SelectMode / PlayVariant` 真解，并自蒸馏未训练裸先验）**：
  - 在 `OmegaTrainingPipeline.cs:1154-1173` 中，代码将 `SelectMode / PlayVariant / DiscoverCard` 一刀切判定为 `teacherHasNoOpinion = true`，无条件执行 `_expert.ClearPlannedChoices()`，改由 0 搜索的 `_student` 执行，并把 `_student` 自己的裸 `SoftmaxFromLogits(sPred.PolicyLogits)` 当作监督目标写入 `stage4_dagger.otraj` / `stage5_strong_dagger.otraj`。
  - 但事实上：在 Stage 4 DAgger 中 `_expert` 是 `BootstrapBeamTeacher`，它在第 `1122` 行 `ChooseActionIndex` 里通过 `StepAndBranchAll`（`BootstrapBeamTeacher.cs:326-350`）**已经对 `SelectMode`（最多 5 分支）和 `PlayVariant` 做了完整的两回合桥接束搜索**，并把最优分支答案排入了 `_expert._queuedChoices`！在 Stage 5 Strong DAgger 中 `_expert` 是 `GumbelSearchPilot`（12 模拟 / 2 世界），其 `ChooseActionIndex` 同样在根部搜索了首个抉择并缓存了 `_cachedChoiceSequence`！
  - 无条件清空专家队列导致：① 即使本步由专家主导（`!_studentInControl`）或学生与专家选了同一根动作（`stuIdx == expIdx`），模式抉择也被 0 搜索的早期学生强行接管乱选，进而带偏整局胜负（污染 WDL 终局标签）；② 把早期未收敛网络的裸 logits 自蒸馏回经验池反复训练 42+ 个 Epoch，产生回音室退化。

#### 修改意见（给执行模型）
1. **加固 `BootstrapBeamTeacher.cs`**：
   - 新增公开只读查询方法 `public bool HasPlannedChoiceFor(PendingChoice prompt)`：当 `_queuedChoices.Count > 0` 且队首 `planned` 长度在 `[prompt.MinSelect, prompt.MaxSelect]` 内且所有元素属于 `prompt.Candidates` 时返回 `true`。
   - 新增基于单步克隆评估的兜底评估方法 `public int[] SearchImmediateChoice(MatchRunner runner, PendingChoice prompt, int seed)`：针对没有预排队列（如 `DiscoverCard`、跨回合触发或学生改道后触发）且 `runner.PreAction == null`（非前置选目标死循环态）的 `SelectMode / PlayVariant / DiscoverCard`，枚举合法候选组合（单选枚举 `distinct`；多选 `MinSelect > 1` 枚举 `C(n, MinSelect)` 组合，上限截断如 10 组），在 `runner.State.CloneFastExact(...)` + `MatchRunner.AttachPlaying(...)` 上 `SubmitChoice`（并消解确定性后续必选）后用 `EvaluateState` 打分，返回得分最高的组合。若 `runner.PreAction != null` 无法通过 `AttachPlaying` 复现前置态，则对 `SelectMode` 多选返回 `distinct.Take(prompt.MinSelect).ToArray()` 而绝不落入 `ScoreTarget` 的 `EntityId` 查表。
   - 在 `RankChoiceOptions`（第 `609-610` 行）：将条件从 `prompt.MinSelect == 1` 扩展为同时支持 `prompt.MinSelect > 1`（生成组合列表而非跌入 `ScoreTarget`）。
   - 在 `StepAndBranchAll`（第 `353-366` 行）：用 `var plannedSeq = new List<int[]> { options[o] };` 收集 `while` 循环中非 `DiscoverCard` 的次级 `ans`，传入 `new MacroMovePlan(rootKey, plannedSeq)`，保留完整连携抉择链。
   - 在 `AnswerPendingChoice`（第 `168-181` 行）：若队列未命中且 `prompt.Kind is ChoiceKind.SelectMode or ChoiceKind.PlayVariant or ChoiceKind.DiscoverCard`，优先调用 `SearchImmediateChoice` 而非直接返回 `distinct[0]`。

2. **修复 `CollectGenericTacticalDrills`（`OmegaTrainingPipeline.cs:1431-1458`）**：
   - 在第 `1439` 行 `runner.Execute(acts[idx])` 挂起 `prompt` 后，调用 `teacher.SearchImmediateChoice(runner, prompt, Seeds.Combine(77000, i))`（或对每个合法模式分支执行 `CloneFastExact` + `SubmitChoice` + `RolloutTrueOutcome` / `teacher.EvaluateState` 选最优模式）得到真正能解场苟活的 `ans`。
   - 构造 `tPol` 时与 `PlayAndRecordMatch`（第 `1694-1705` 行）对齐：把 `0.94f` 均分给 `ans` 中所有选中的候选下标（兼容多选模式卡），而非只取 `ans[0]`。

3. **修复 `PlayAndRecordMatch`（`OmegaTrainingPipeline.cs:1686-1711`）与 `DaggerInteractiveAgent.AnswerPendingChoice`（`OmegaTrainingPipeline.cs:1146-1195`）**：
   - 给 `IMatchAgent`（或通过类型判断 `BootstrapBeamTeacher` / `GumbelSearchPilot`）暴露「当前抉择是否具备可靠专家评估」：
     - 在 `DaggerInteractiveAgent.AnswerPendingChoice` 中：
       - 若 `_expert` 对当前 `prompt` **已有预排队列命中**（如根动作一致时的首个 `SelectMode` / `PlayVariant`），或当前处于 `runner.PreAction == null` 可由专家现场单步克隆搜索（如 `BootstrapBeamTeacher.SearchImmediateChoice` 或 `GumbelSearchPilot` 在 `AnswerPendingChoice` 中正常搜索 `DiscoverCard` / `SelectMode`）：**正常获取专家答案 `expAns` 并写入 `0.96f` 专家监督标签**，然后按 `_studentInControl ? _student.AnswerPendingChoice(...) : expAns` 决定实际落子（注意：当 `_studentInControl` 为真时，仍需确保 `_expert` 同步消费该步队列以防串槽）。
       - **仅当** `runner.PreAction != null` 且专家因学生改道丢失了前置队列、导致专家确实无法复现搜索 `PlayVariant / SelectMode` 时：才清空专家队列、由学生执行，且**直接跳过 `sink.Add`（不落盘这条无专家真解的样本）**，严禁把未训练学生的裸先验 `sPol` 写进经验池自蒸馏！
     - 在 `PlayAndRecordMatch`（第 `1686-1711` 行）中：因配合上述 `BootstrapBeamTeacher.AnswerPendingChoice -> SearchImmediateChoice` 修复，`DiscoverCard` 与回合初 `SelectMode` 均已获得真实克隆评估的专家选择；若极端情况下遇到 `runner.PreAction != null` 且教师无预排计划的 `PlayVariant`，同样跳过 `steps.Add` 不记假标签。

---

### 问题 #2（P0）：`OpponentBeliefNet` 前向未屏蔽衍生卡（`isToken`）与非敌方职业卡，污染暗牌嵌入并制造训推分布跳变

#### 精确定位
- `tools/reshadow_omega/omega_core.py:226-234, 259-276, 337-374, 703-711`
- `tools/reshadow_omega/train_omega.py:125-144, 447-463`
- `game/tools/decksearch/Omega/OmegaInference.cs:149-190, 221-227, 280-318`

#### 根因分析
1. **损失屏蔽但前向未屏蔽**：在 `train_omega.py:137-143` 中，`loss_bel_deck` 乘上了 `legal_clan * bel_card_mask`（屏蔽了全部 `isToken == True` 的衍生卡以及非中立且不等于 `opp_clan` 的 6 个外职业卡）。因此这些非法卡牌对应的 `bel_deck` 行在**整个训练过程中梯度恒为 0**！
2. **暗牌表征严重串味**：但在 `ReshadowOmegaModel.forward`（`omega_core.py:232-233, 265-275`）和 `NativeSimdInferencer.Evaluate`（`OmegaInference.cs:221-227`）中，`deck_posterior = sigmoid(deck_post_logits) * max_rem` **完全没有乘合法卡掩码**！
   - 训练期所有 ~45 张衍生卡的 `bel_deck.bias ≈ 0`（`sigmoid(0) * 3 = 1.5 >= 0.02`），6 个外职业的高频强卡也因共享隐层 `bel_h` 激活而带有不可控的正后验；
   - 结果对手每一张暗手牌槽位（`opp_hid_mask`）算出的 `slot_probs` 与 `exp_emb = slot_probs @ full_emb` 把全池 7 个职业的卡和 ~45 张衍生物混成一团噪声注入主干 Transformer！
3. **训练→导出突改权重的分布跳变**：`train_omega.py:456-462` 在全部 Epoch **训练结束后**才执行 `raw_model.bel_deck.bias.data[t_idx] = -8.0`（且仅在 `if zero_shot_mask.any():` 为真时才执行，未传 `--zero-shot-indices` 时完全跳过，且未清零 `bel_deck.weight[t_idx]`）。这不仅让训练期与导出后的 `slot_probs` / `exp_emb` 发生突变，而且外职业卡在推理期依然完全未被屏蔽！
4. **稀释 Gumbel 定向决定化**：`OmegaInference.cs:289-310` 与 `omega_core.py:704-710` 在提取 `HiddenSlotTopCardIdx` / `HiddenSlotTopCardScores` 时在全卡池取 `max`，极易选出外职业卡（随后在 `GumbelSearchPilot.cs:2233` 因职业不符被丢弃），同时分母被 6 个外职业卡分流，压低 `netTopProb` 使其难以跨过 `0.18f` 置信度门槛（`GumbelSearchPilot.cs:2218`）。

#### 修改意见（给执行模型）
1. **Python 端（`omega_core.py` & `train_omega.py`）**：
   - 在 `ReshadowOmegaModel.__init__` 中从 `ast_bank["cards"]` 提取并注册两个持久或非持久 buffer（无需写入 PyTorch state_dict 破坏键名，用 `persistent=False` 即可，因为每次构造都会传入 `ast_bank`）：
     - `card_is_token`: `torch.bool` `[C]`（`c.get("isToken", False)`）
     - `card_clan_idx`: `torch.long` `[C]`（`int(c.get("clan", 0))`）
   - 在 `ReshadowOmegaModel.forward`（第 `232-234` 行）计算 `deck_posterior` 后，立即施加合法构筑卡掩码：
     ```python
     # opp_clan_idx: [B], 0 表示未知职业（不裁剪职业），1..7 仅保留中立(0)与对应敌方职业，且永远剔除衍生卡
     opp_c = opp_clan_idx.clamp(0, 7).unsqueeze(1)  # [B, 1]
     clan_ok = (opp_c == 0) | (self.card_clan_idx.unsqueeze(0) == 0) | (self.card_clan_idx.unsqueeze(0) == opp_c)
     constructible_mask = (~self.card_is_token.unsqueeze(0)) & clan_ok  # [B, C]
     deck_posterior = (torch.sigmoid(deck_post_logits) * max_rem) * constructible_mask.to(deck_post_logits.dtype)
     ```
     注意：被屏蔽卡的 `deck_posterior == 0.0 < 0.02`，在 `valid_c` 中自动为 `False`，从而从 `slot_probs` 与 `exp_emb` 中 100% 物理剔除；而在 `unmasked_slot_logits = raw_dots + torch.log(deck_posterior.unsqueeze(1) + 1e-4)` 中仍保持有限值 `-9.21`，即使极端边界下也不会产生 `NaN`。
   - 删除 `train_omega.py:457-462` 中绑在 `if zero_shot_mask.any():` 里的事后衍生卡 bias 补丁（或改为模型初始化时统一对 `card_is_token` 行置 `weight=0, bias=-8.0`）。
2. **RNET 导出与 C# 原生推理严格对齐（`omega_core.py:export_rnet` & `OmegaInference.cs`）**：
   - 在 `export_rnet` 中导出每张卡的元数据（例如紧随文件头写入 `num_cards` 个 `uint8` 字节：`bit 0..3 = clan (0..7)`, `bit 7 = isToken (0/1)`，同步升级文件头魔数为 `RNETv211`，详见问题 #4）。
   - 在 `NativeSimdInferencer.Evaluate`（`OmegaInference.cs:221-227`）计算 `deckPosterior[c]` 时执行完全一致的判断：若 `_cardIsToken[c]` 为真，或（`oppClan > 0 && _cardClan[c] != 0 && _cardClan[c] != oppClan`），则直接置 `deckPosterior[c] = 0f`。
   - 运行 `--stage3-test` 验证 Python PyTorch 与 C# `NativeSimdInferencer` 的 `DeckPosterior`、`WDL`、`PolicyLogits` 逐元素误差仍严格 `< 1e-4`。

---

### 问题 #3（P1）：`[MY_DECK_CTX]` 整槽位模态丢弃误乘 `1 / (1 - p)`，制造价值头训推尺度失配

#### 精确定位
- `tools/reshadow_omega/omega_core.py:280-305`
- `tools/reshadow_omega/train_omega.py:512`（默认 `--wdl-deck-dropout 0.35`）

#### 根因分析
在 `omega_core.py:293-303` 中，当训练期启用 `wdl_deck_dropout = 0.35` 时，代码对**未被丢弃**的主阶段样本把整颗 `deck_ctx_h`（`x[:, 2, :]`，192 维）乘上了 `inv_scale = 1.0 / (1.0 - 0.35) = 1.5385`：
- 标准 `nn.Dropout(p)` 之所以乘 `1/(1-p)`，是因为它对**同一向量的每个神经元独立伯努利置零**，保留下来的向量只有 `65%` 的非零分量，乘 `1.5385` 后与权重做内积的**单样本条件期望和范数**恰好恢复为 `1.0x`；
- 而这里是**整颗 Token 的模态丢弃（Modality Dropout，`drop_deck_mask` 形状为 `[B]`）**！对于那 `65%` 保留了牌表上下文的样本，`x[:, 2, :]` 经过 `final_ln` 后**全部 192 个维度本来就是 100% 激活的正常尺度（`||deck_ctx_h|| ≈ √192`）**，与推理期（`OmegaInference.cs:392`）的输入尺度完全相同！
- 强行乘上 `1.5385` 后，非线性的 `F.silu(self.wdl_hid(wdl_state_sum))` 在整个训练期**只见过 `0.0 * deck_ctx_h`（35% 概率）和 `1.5385 * deck_ctx_h`（65% 概率），从未见过推理期与验证期实际喂入的 `1.0 * deck_ctx_h`**，直接引发价值头校准偏移（与 `docs/210:70` 记录的验证集准确率回落现象高度吻合）。

#### 修改意见（给执行模型）
修改 `tools/reshadow_omega/omega_core.py:292-304`：去掉整槽位丢弃上的 `inv_scale` 放大因子——被 `drop_deck_mask` 命中的主阶段样本将 `deck_ctx_h` 置零，未命中的样本保持原尺度 `1.0 * deck_ctx_h`：
```python
deck_ctx_h = x[:, 2, :]
if drop_deck_mask is not None:
    eff_deck_ctx = deck_ctx_h.masked_fill(drop_deck_mask.unsqueeze(-1), 0.0)
    wdl_state_sum = torch.cat([x[:, 0, :], eff_deck_ctx], dim=-1)
else:
    wdl_state_sum = torch.cat([x[:, 0, :], deck_ctx_h], dim=-1)
```
（注：`drop_deck_mask` 在第 `282` 行生成时已经与 `is_main_phase` 取了 `&`，无需重复判断 `is_main_col`。）

---

### 问题 #4（P1）：`RNET` 权重二进制契约缺少维度/长度强校验，且 `--self-test` 强耦合外部旧权重

#### 精确定位
- `tools/reshadow_omega/omega_core.py:337-374`（`export_rnet`）
- `game/tools/decksearch/Omega/OmegaInference.cs:125-191, 888-908, 980-1001`
- `game/tools/decksearch/Stage1SelfTest.cs:744, 919`

#### 根因分析
1. **缺少特征维度头字段与 EOF 长度校验**：
   - `export_rnet` 文件头仅写入 `(num_cards, d_model, n_heads, n_layers)`，未写入 `FEAT_DIM`、`ACT_FEAT_DIM`、`SLOT_FEAT_DIM`。
   - `NativeSimdInferencer.ReadVec`（`OmegaInference.cs:141-147`）调用 `br.ReadBytes(len * 4)` 时既不检查 `bytes.Length == len * 4`（文件提前结束时后半段数组静默保留为 `0f`），加载完毕后也不检查 `fs.Position == fs.Length`（文件多出字节时静默忽略）。因此一旦特征维度变更（如 `28 -> 30`）而磁盘残留同卡池大小的 `.rnet`，`_featProjW` 之后的所有 Transformer、价值头、策略头权重全部发生字节错位，以垃圾浮点数静默运行！
2. **缓存复用未比对 `.pt` 与 `.rnet` 时间戳及新维度文件头**：
   - `EnsurePoolCompatibleWeightsEx`（`OmegaInference.cs:903-907`）只要 `ReadRnetNumCards(rnetPath) == poolSize` 就直接返回旧 `rnetPath`，即使同目录下的 `ckptPath`（`.pt`）刚刚被重新训练更新过，或者旧 `.rnet` 魔数/特征维度已过期。
3. **词表路径硬编码旧文件名**：
   - `IsExactBaseCardOrder`（`OmegaInference.cs:984`）硬编码查找 `"sv2_01_base_vocab.json"`，而 `train_omega.py:474` 实际按 `{ckpt_stem}_base_vocab.json` 写出。一旦权重命名为其他前缀（如 `standard_omega.pt`），就会找不到配套词表而误走跨域 `adapt` 分支。
4. **`--self-test` 硬编码加载 `models/sv2_01_omega.rnet`**：
   - `Stage1SelfTest.cs:744` 与 `919` 直接读取 `models/sv2_01_omega.rnet`。删除过时旧权重后 `--self-test` 直接抛 `FileNotFoundException`；保留旧权重则会用 28 维错位权重跑 30 维自检。

#### 修改意见（给执行模型）
1. **升级二进制契约为 `RNETv211` 并加严读写校验**：
   - 在 `omega_core.py:export_rnet` 与 `OmegaInference.cs:NativeSimdInferencer` 中将魔数升级为 `b"RNETv211"`，文件头扩展为 `7` 个 `int32`：`(num_cards, d_model, n_heads, n_layers, FEAT_DIM, ACT_FEAT_DIM, SLOT_FEAT_DIM)`，紧跟问题 #2 所需的 `num_cards` 字节卡牌职业/衍生标记。
   - C# 构造器校验 `(featDim == OmegaEncoder.EntityFeatureDim && actFeatDim == OmegaEncoder.ActionFeatureDim && slotFeatDim == SlotFeatDim)`，不符立即抛出清晰异常提示重训或重导出。
   - 在 `ReadVec` 中校验 `if (bytes.Length != len * 4) throw new InvalidDataException("Unexpected EOF in RNET file.");`，并在构造末尾校验 `if (fs.Position != fs.Length) throw new InvalidDataException($"Trailing {fs.Length - fs.Position} bytes in RNET file.");`。
2. **修复 `EnsurePoolCompatibleWeightsEx` 与 `IsExactBaseCardOrder`**：
   - 新增辅助校验 `IsValidCurrentRnet(string rnetPath, int expectedNumCards)`（同时核对 `RNETv211` 魔数、`num_cards` 和 3 个特征维度常量）；在 `EnsurePoolCompatibleWeightsEx` 中额外要求 `!File.Exists(ckptPath) || File.GetLastWriteTimeUtc(rnetPath) >= File.GetLastWriteTimeUtc(ckptPath)` 才直接复用缓存 `.rnet`。
   - 在 `IsExactBaseCardOrder` 中优先查找 `{Path.GetFileNameWithoutExtension(baseCkptPath)}_base_vocab.json`，不存在时再回退查找 `"sv2_01_base_vocab.json"`。
3. **解除 `Stage1SelfTest.cs` 对外部权重文件的依赖**：
   - 在 `Stage1SelfTest.cs` 内编写一个约 25 行的辅助函数 `CreateSyntheticRnetFile(string path, CardPoolRuntime pool)`，按当前 `RNETv211` 格式写入合法的小随机数（如 `d_model=32, n_heads=4, n_layers=1`）临时 `.rnet` 文件并在 `finally` 中清理，让 `--self-test` 在无任何历史权重的干净仓库中 100% 独立通过。

---

### 问题 #5（P1）：`BattleState.CloneDeterminized` 未根据公开信仰面板（`IsFaith`）做双向决定化约束

#### 精确定位
- `game/src/KernelV3/Battle/BattleState.Clone.cs:284-610`（`SampleOpponentFromBelief` 与 `FillOpponentFromPublicPrior`）
- 关联内核规则：`game/src/KernelV3/Battle/BattleState.cs:264-341`（`SetupFaith`、`DefinesFaith`）

#### 根因分析
在 SV2 规则中（官方卡包 `sv2-03` 绝杰包、`sv2-06` 扭蛋包及 `official-standard` 全池已实装多张 `"type_key": "faith"` 信仰卡），开局 Turn 0 的 `SetupFaith()` 会扫描双方套牌：只要套牌中携带了至少 1 张某信仰卡 `X`，就会在**公开可见**的 `CrestArea` 中创建一枚 `IsFaith == true` 且 `Def.ArtCardId == X.CardId` 的信仰实体。
当前决定化克隆存在双向失真：
1. **假阳性塞废卡**：当敌方公开 `CrestArea` 中**不存在**信仰卡 `X` 的面板时，证明敌方开局 40 张套牌里 **0 张 `X`**。但 `SampleOpponentFromBelief` 和 `FillOpponentFromPublicPrior` 仍会把同职业信仰卡 `X` 采样进敌方未知手牌/牌库（且因为没有对应信仰面板，模拟中打出 `X` 时其信仰联动效果会直接哑火失真）。
2. **假阴性漏必带卡**：当敌方公开 `CrestArea` 中**存在**信仰卡 `X` 的面板、但敌方尚未打出过 `X` 时，由于 `OmegaEncoder` 与 `CloneDeterminized` 统计 `observedCopies` 时均设置了 `skipCrestAndFaith: true`，`observedCopies[X]` 为 `0`，决定化采样完全不知道敌方牌库/手牌里**必然至少藏着 1 张未现身的 `X`**。

#### 修改意见（给执行模型）
在 `BattleState.Clone.cs` 的 `SampleOpponentFromBelief`（第 `355` 行附近）与 `FillOpponentFromPublicPrior`（第 `550` 行附近）中同步加入公开信仰面板约束：
1. 提取敌方公开激活的信仰卡 ID 集合：
   ```csharp
   var activeFaithCardIds = new HashSet<int>();
   foreach (var crest in foe.CrestArea)
       if (crest is { IsFaith: true, Def.ArtCardId: > 0 })
           activeFaithCardIds.Add(crest.Def.ArtCardId);
   ```
2. **过滤未激活信仰卡**：在筛选合法构筑候选卡时，若 `DefinesFaith(def) && !activeFaithCardIds.Contains(def.CardId)`，直接排除（拷贝上限置 `0`）。
3. **保底未现身的已激活信仰卡**：对每个 `fid in activeFaithCardIds`，若 `observedCopies.GetValueOrDefault(fid) == 0` 且当前未知池容量 `totalUnknown > 0`，在构建采样池 `sampledPool` 时优先保底塞入 1 张对应 `CardDef`（同时将该卡剩余可采样上限减 1），再按信念后验或先验填充其余槽位。

---

### 问题 #6（P2）：`BattleState.SpawnCopy(exact: true)` 共享可变授予能力实例（`_granted` `AbilityDef`）

#### 精确定位
- `game/src/KernelV3/Battle/BattleState.cs:3359-3360`
- 对比正确写法：`game/src/KernelV3/Battle/BattleState.Clone.cs:206-210`

#### 根因分析
在 `BattleState.cs:3359-3360` 处理场内精确复制（如复制随从效果 `SpawnCopy(..., exact: true)`）时：
```csharp
foreach (var (ge, gab, gdur, gcaster) in _granted.ToArray())
    if (ge != null && ge.EntityId == s.EntityId && !s.IsAbilityLost(gab)) _granted.Add((e, gab, gdur, gcaster));
```
这里把原实体 `s` 身上的同一个 `AbilityDef` 引用 `gab` 直接挂到了复制体 `e` 上。而 `AbilityDef` 持有可变运行时字段 `DamageChargesRemaining`（如「抵挡 N 次伤害」护盾），且在充能耗尽移除时（`BattleState.cs:2389`）内核执行的是 `_granted.RemoveAll(g => g.ab == ability)`（按对象引用相等删除）！这会导致本体挨打掉盾时，复制体的护盾充能被同步扣减甚至一并消失。

#### 修改意见（给执行模型）
参照 `BattleState.Clone.cs:208` 的做法，将 `BattleState.cs:3360` 改为克隆独立实例：
```csharp
if (ge != null && ge.EntityId == s.EntityId && !s.IsAbilityLost(gab))
    _granted.Add((e, gab.NewGrantedInstance(), gdur, gcaster));
```

---

### 问题 #7（P2）：`OmegaEncoder` 词表下标碰撞隐患与从头重训时旧词表死词残留

#### 精确定位
- `game/tools/decksearch/Omega/OmegaEncoder.cs:81-124`
- `game/tools/decksearch/Omega/OmegaTrainingPipeline.cs:468`

#### 根因分析
1. **非连续种子词表撞号隐患**：`OmegaEncoder` 构造函数（第 `83-85` 行）先将 `seedVocab` 拷入 `_vocab`，随后在扫描新卡 AST Token 时（第 `119` 行）用 `tid = _vocab.Count; _vocab[tok] = tid;` 分配新 ID。一旦传入的 `seedVocab` 存在任何非连续编号（`max(Values) >= Count`），新分配的 `tid` 就会直接覆盖已有 Token 的同号嵌入槽位！
2. **从头训练隐式继承旧词表**：`OmegaTrainingPipeline.RunFullCurriculum`（第 `468` 行）是完整的从零课程训练入口（`--train-omega`），却直接调用了 `new OmegaEncoder(masterPool)`（默认从磁盘自动加载 `models/sv2_01_base_vocab.json`）。旧词表是历史旧版 AST 扫描器的产物，从头训练新模型时应基于当前代码与当前卡池重新生成干净紧凑的基础词表并覆盖写出 `{stem}_base_vocab.json`。

#### 修改意见（给执行模型）
1. 在 `OmegaEncoder.cs` 构造函数第 `97` 行之后维护单调递增游标：
   ```csharp
   int nextTid = _vocab.Count == 0 ? 0 : _vocab.Values.Max() + 1;
   ```
   并将第 `119` 行的 `tid = _vocab.Count;` 改为 `tid = nextTid++;`。
2. 在 `OmegaTrainingPipeline.RunFullCurriculum`（第 `468` 行）构造全新课程编码器时显式传入干净初始词表种子：
   ```csharp
   var freshSeed = new Dictionary<string, int>(StringComparer.Ordinal) { ["PAD"] = 0, ["UNK"] = 1 };
   var encoder = new OmegaEncoder(masterPool, seedVocab: freshSeed);
   ```
   （保留增量微调 `--adapt-omega` / 推理加载已有模型时读取配套 `{stem}_base_vocab.json` 的逻辑不变。）

---

### 问题 #8（P2）：`GumbelSearchPilot` 抉择分支最优子序列覆盖、超 8 候选前置抉择退化与随机斩杀复核假阳性

#### 精确定位
- `game/tools/decksearch/Omega/GumbelSearchPilot.cs:995-1002, 1082-1089, 2033-2043, 2157-2162`

#### 根因分析
1. **`ChoiceBranchStat.BestSubSequence` 被无条件覆盖（第 `1000, 1082-1089` 行）**：
   - 在 `SimulateBeliefRolloutToLeaf` 中，局部变量 `bestBranchScore` 在**每一次调用**（即每一个决定化世界）开头都重置为 `double.NegativeInfinity`。
   - 因此内层循环第 0 个分支（`cIdx == 0`）算出的 `sc` 必然满足 `sc > double.NegativeInfinity`，执行 `wStat.BestSubSequence = chSeq`——**把此前其他决定化世界或同槽位更高分分支存下的 `BestSubSequence` 直接覆盖掉**！
2. **候选数 `> 8` 的前置抉择（`PreAction`）退化为 0 搜索（第 `995-998` 行 & 第 `2161` 行）**：
   - 第 `996` 行写着 `if (distinct.Length > 1 && distinct.Length <= 8)` 才展开根部首个抉择分支；一旦遇到墓地选卡、全场随从/护符选目标或满手牌选弃牌等候选数 `>= 9` 的 `PreAction` 抉择，根部直接跳过分支展开，而 `AnswerPendingChoice`（第 `589` 行）因 `isPreActionChoice` 无法调用 `AttachPlaying` 也跳过搜索，导致这类复杂抉择 100% 退化为 0 搜索裸先验！
   - 同时 `SelectPriorTopCandidates`（第 `2161` 行）内部调用 `EncodePendingChoice` 时漏传了 `handTracker` 参数（手牌明牌追踪信息丢失）。
3. **随机斩杀跨种子复核仅测 4 个种子（第 `2033-2043` 行）**：
   - `VerifyDeterministicAcrossSeed` 在主种子斩杀后仅额外测 `3` 个种子（共 `4` 次独立随机结果）。对于五五开的随机斩杀（例如场上有 2 个敌方守护/随从，打出随机破坏 1 个随从后疾驰打脸），连续 4 次命中的概率高达 $(0.5)^4 = 6.25\%$！一旦误判为「确定性斩杀」，不仅实战直接短路搜索，在训练采集 `ChooseActionWithSearchPolicy`（第 `776` 行）中还会写入 `1.0` 的绝对确定性 one-hot 标签。由于该函数**仅在主模拟已经打出 `Winner() == me` 时才触发**（调用极稀疏），多测几个种子几乎零开销。

#### 修改意见（给执行模型）
1. 在 `ChoiceBranchStat`（第 `2289-2295` 行）中新增字段 `public double BestSubScore = double.NegativeInfinity;`，并在第 `1086-1088` 行仅当 `sc > wStat.BestSubScore` 时才更新 `wStat.BestSubScore = sc; wStat.BestSubSequence = chSeq;`。
2. 在第 `995-998` 行：去掉 `distinct.Length <= 8` 硬跳过，改为当 `distinct.Length > 1` 时直接调用 `SelectPriorTopCandidates(probeRunner, firstPrompt, distinct, maxTake: Math.Min(8, maxBranchWidth), handTracker: simTracker)` 先用策略网络先验筛出 Top-K 再做克隆分支评估；同步给 `SelectPriorTopCandidates`（第 `2157-2162` 行）补齐 `PublicHandTracker? handTracker = null` 参数并透传给 `EncodePendingChoice`。
3. 在 `VerifyDeterministicAcrossSeed`（第 `2036` 行）：将 `for (int k = 1; k <= 3; k++)` 提升至 `for (int k = 1; k <= 7; k++)`（共 8 颗独立种子，将五五开随机斩杀的假阳性率从 `6.25%` 压低至 `0.39%`）。

---

### 问题 #9（P2）：`train_omega.py` 长局切分跨局泄漏与 `Stage3SelfTest.RunPython` 吞 `stderr`

#### 精确定位
- `tools/reshadow_omega/train_omega.py:178-190`
- `game/tools/decksearch/Stage3SelfTest.cs:386-413`

#### 根因分析
1. **训练/验证集局界搜索半径 `±96` 过小**：`OmegaTrainingPipeline.PlayAndRecordMatch` 的单局决策步上限已从早期的 `260` 放宽至 `900`（双人对战双方步数合计落盘，控制卡组内战单局步数很容易超过 `192` 步）。`train_omega.py:181-189` 仅在 `[sp - 96, sp + 96)` 窗口内寻找 `is_match_start`，一旦 `sp` 落在一局 `>192` 步的长局中间就会搜索失败并原地位切开，使同一局对战的前半局进训练集、后半局进验证集（该局完全相同的 `target_opp_deck_bag` 与终局 `wdl` 跨集泄漏）。
2. **`RunPython` 未捕获子进程输出**：`Stage3SelfTest.RunPython` 设置了 `CreateNoWindow = true` 却未重定向 `StandardError` / `StandardOutput`。在 `--web` 后台任务或无人值守训练中，一旦 `train_omega.py`、`omega_core.py` 或 `surrogate_cmamae.py` 因显存不足、数据损坏或参数异常退出，C# 抛出的 `InvalidOperationException` 只有退出码而没有任何 Python 报错堆栈。

#### 修改意见（给执行模型）
1. 修改 `tools/reshadow_omega/train_omega.py:181-190`：向后完整扫描 `[sp, len(raw))` 寻找最近的 `is_match_start`，若末尾整段同属一局则向前完整扫描 `(0, sp)`，彻底杜绝同局跨集切分：
   ```python
   sp = max(1, int(len(raw) * (1.0 - val_ratio)))
   found = False
   for look in range(sp, len(raw)):
       if raw[look].get("is_match_start", False):
           sp = look
           found = True
           break
   if not found:
       for look in range(sp - 1, 0, -1):
           if raw[look].get("is_match_start", False):
               sp = look
               break
   ```
2. 修改 `game/tools/decksearch/Stage3SelfTest.cs:386-413`（`RunPython`）：开启 `RedirectStandardOutput = true` 与 `RedirectStandardError = true`（`StandardOutputEncoding = Encoding.UTF8`、`StandardErrorEncoding = Encoding.UTF8`），用异步任务并发读取 stdout（按需转发至 `Console.WriteLine`）与 stderr 缓冲，在 `proc.ExitCode != 0` 时将 stderr 尾部（如最后 4000 字符）拼入异常消息。

---

## 3. 已排查并确认「不是问题」的设计与不变量（执行模型请勿误改）

以下候选项已在本次审计中逐行核实为正确实现，**执行模型修复上述 9 项问题时切勿破坏这些不变量**：

1. **白板随从的 AST Token 序列绝不会全 PAD（不会在 `SymbolicAstEncoder` 中触发 `softmax(-inf) = NaN`）**：
   - 经核实 `AstCardRoleScanner.cs:74-76`，任何卡牌都会无条件写入 `Header_{Type}_{Clan}_Cost{bucket}`、`BaseAttack_{bucket}`、`BaseLife_{bucket}` 至少 3 枚 Token，`ast_pad` 永远至少有 3 个 `False`。
2. **留换牌（Mulligan）8 路 Softmax 交叉熵与单卡独立推理完全自洽**：
   - `BuildMulliganTargetPolicy` 对每张手牌 `k` 构造 `p(Keep_k) + p(Toss_k) = 0.25`，4 张合计恰为 `1.0`。交叉熵唯一极小值点严格满足 `logit(Keep_k) - logit(Toss_k) = log(pk / (1 - pk))`，与 `GumbelSearchPilot.Mulligan` 推理时逐张比较 `Keep_k > Toss_k` 在数学上严格同构。
3. **`bel_slot_feat` 输入维度 `6`（`entity_feats[:, :, 24:30]`）无需改动**：
   - 虽然暗手牌槽位（`zoneCode == 5`）只有 `24..27` 共 4 列非零（`28..29` 恒为 `0`），但 Python 与 C# `NativeSimdInferencer` 两侧已严格统一为 `SlotFeatDim = 6`，多出的 2 列零输入不产生任何副作用，无需改动特征槽位布局。
4. **`MatchRunner.AttachPlaying` 的 `!IsWaitingForInput` 门卫绝不可放宽**：
   - `MatchRunner.cs:204` 拒绝附加挂起 `PreChoice` 的状态是有意的安全防线（`PreAction` 存储在 `MatchRunner` 而非 `BattleState` 中），问题 #8 已通过在根部 `probeRunner` 直接用先验筛 Top-8 解决，切勿修改 `AttachPlaying` 的门卫条件。
5. **启示录牌库替换（Apocalypse Deck）+ 暗牌融合后的决定化采样不重不漏**：
   - 经核实 `BattleState.Clone.cs:486-516`，当未知暗牌曾作为融合素材被消耗导致 `postRepUnknownEntities.Count < remNamedDefs.Count` 时，代码先对 `remNamedDefs` 原地均匀洗牌再无放回截取前 `postRepUnknownEntities.Count` 张，分布严格无偏。

---

## 4. 执行模型修改后的回归验收步骤（无需训练真实大模型）

执行模型完成上述 9 项代码修复后，请按顺序执行以下零训练成本验证命令，全部通过即可进入正式从头训练：

1. **编译检查**：
   ```powershell
   dotnet build e:\text\reshadow\game\tools\decksearch\DeckSearch.csproj -c Release
   ```
2. **Stage 1 & 编码/信念/自包含 RNET 自检（验证在无外部旧 `.rnet` 文件时也能独立通过）**：
   ```powershell
   dotnet run --project e:\text\reshadow\game\tools\decksearch\DeckSearch.csproj -c Release -- --self-test
   ```
3. **Stage 3 跨语言张量精度对齐与微缩冒烟自检（验证 Python PyTorch ↔ C# `NativeSimdInferencer` 含合法构筑卡掩码与 `RNETv211` 在内的最大误差 `< 1e-4`）**：
   ```powershell
   dotnet run --project e:\text\reshadow\game\tools\decksearch\DeckSearch.csproj -c Release -- --stage3-test
   ```
4. **增补单元测试建议（合入 `Stage1SelfTest.cs`）**：
   - 断言《理光的证明》（或任意多模式卡）在 `CollectGenericTacticalDrills` 残血面对场攻斩杀危局下，教师选出的模式与落盘的 `tPol` 峰值**不是盲目锁死下标 0**，而是清场/苟活分支；
   - 断言 `SpawnCopy(exact: true)` 复制带有 `DamageChargesRemaining` 护盾的随从后，对本体造成伤害不会扣减或移除复制体的护盾；
   - 断言对手 `CrestArea` 无某信仰面板时，`CloneDeterminized` 采样 50 次均不会抽中该信仰卡；对手 `CrestArea` 有某未现身信仰面板时，未知区（手牌+牌库）必含至少 1 张该信仰卡。
