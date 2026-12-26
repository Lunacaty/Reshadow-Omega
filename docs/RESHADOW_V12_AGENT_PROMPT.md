# 给接手 Agent 的 V12 接入指令

> **此指令已封存，以下旧任务不执行。** 请读 [逐动作探索的执行说明](RESHADOW_V12_INTERACTION_AGENT.md)。

在当前 ReShadow 工作树里接入一个**默认关闭的回合内证明搜索模块**。先读 [V12 架构](RESHADOW_V12_ARCHITECTURE.md) 与 [32 条路径](../artifacts/v12_design/path_report.md)。独立 C# 参考项目位于 `artifacts/v12_design/reference/`。若拿到压缩包，把其中的目录与现有工作树对照使用，保留本机修改。不要把 `artifacts` 下的测试入口编译进客户端。

## 当前委托

只完成工程接入、离线可验证的契约检查与交付报告。不重新训练、评测旧权重、打开旧验证与测试、生成自然对局、跑云任务、部署或启用玩家接管。无需 GPU。架构第 5 节的自然对局是未来单独授权时的一次性验收，当前不要启动。保留 Step 0.6 的 STOP 判决。

### 一　先把回退路径做对

1. 对照 `game/src/Ui/Bridge/V10BattleAgent.cs` 的 `ChooseActionIndex`、提示选择、行动计数、旧必杀队列和 V11 缓存。对照 `BattleSessionController.cs` 的 `PrepareOpponentThinkSnapshot`、多次确定化投票、强制动作、真实提交与过期检查。从实际入口确认旧必杀和 V11 开关，不能凭界面标签推断。
2. 旧控制器执行一次。旁路读取决策前公开根，不改旧控制器、牌局、缓存、随机流和旧教师承诺。推荐三种运行模式 `off`、`shadow`、`commit`，默认 `off`。`shadow` 只记录结果，始终提交旧决策。未核实所有约束时 `commit` 必须不可用。任何异常、超时、未知信息或无绑定都保留基线。不得为旁路削减 V11 的原预算。
3. 新建独立目录如 `tools/decksearch/V12/`，检查各项目文件如何包括共享源文件。迁移 `V12Core.cs` 和 `BoundedProof.cs`，适配项目语言版本。保留 `Rule.Absolute` 与 `Rule.Change` 两个入口。禁止使用卡号、卡名、特定卡组条件、教师阶段与历史槽位。确认动作枚举映射，参考代码中的 6、7 分别为 AR 攻击与结束回合，禁止直接强转未知引擎枚举。

### 二　实现 IProofAdapter

- `T` 保存不可变的公开根和到达当前菜单的完整绑定序列，含触发历史。`Menu` 按 `tools/decksearch/V10/V10ActionAdapter.cs` 的真实顺序提供选项、原始合法 logits、常规掩码与搜索许可掩码。所有合法非首选目标、素材与模式必须能入队。对照 `tools/decksearch/V11/V11TurnSearch.cs` 约 630 至 715 行，旁路禁止复用只走贪心子步的方法。
- `Step` 只推进一个选项，跨提示恢复要计实际成本。只有引擎走到己方胜利终局才返回 `TerminalWin`。上个 Main 为已核实的公开打脸攻击且菜单可一一对齐时才提供 `Incoming`。不允许从其他分支借父菜单。参考队列负责调度，适配层负责完整绑定、时间、帧数、克隆恢复与引擎步进计数。不得在低分入口前再套一层 V11 剪枝。
- `VerifyFromRoot` 从公开根独立复核。`game/src/KernelV3/Battle/MatchRunner.cs` 的 `AttachPlaying` 禁止从挂起态附着，从空闲状态恢复。勿用 `tools/decksearch/V9/V9World.cs` 的离线真世界审计克隆。`V11AstAnalyzer.InspectAction` 对攻击本身的静态结果无法排除攻击触发的随机副作用。必须覆盖结算中的暗区读、随机服务和新信息，不能靠两个固定采样世界一致来替代。无法证明时丢弃分支并记原因。
- 计划键包含进场版本、目标、模式与素材。`BootstrapBeamTeacher.cs` 的旧 `ActionKey` 缺进场版本。计划逐步绑定到当前唯一合法对象，检查主线程与搜索快照是否仍一致。跨世界按索引投票只适用于既有控制器。V12 单独核对共同公开根与全部后续选择。成功提交并收到确认才推进计划。遇到失配清空剩余绑定，按当前局面回退。

### 三　只做有边界的工程验收

- 独立参考代码可用 `dotnet run --project artifacts/v12_design/reference/Reference.csproj --configuration Release -- artifacts/v12_design/records/pairs.jsonl` 检查。保存的菜单映射只适用于离线核对，禁止给真实引擎构造虚假身份。
- 用小型合成状态或现有单元夹具覆盖两次低分准备、打脸、提名动作、非首选目标、最后一个挂起提示，以及菜单换位、同名重入、变形、歧义、随机触发、对手选择、过期计划、提交失败、资源耗尽。验证 `off`、`shadow` 和无证明时旧动作及全部副作用一致。复核失败不得提交部分路线。
- 单独记录动作进队、真正展开、命中终局、复核通过和实际提交，记录触发与退出原因、各队列工作量、推理帧、恢复成本与时间。只写可见信息，不记录隐藏牌序。报告仍未覆盖的引擎路径和可执行检查命令，注明能否安全启用接管。
- 若运行时无法隔离隐藏信息或保证超时取消，交付禁用接管的实现与具体缺口。保留正常客户端工作流。不要把离线候选覆盖、合成路线走通或旧求解器找出的赢法宣称为新增胜率。
