# 给接手 Agent 的 V12 执行说明

> **已封存以下指令。** 当前版本使用 [逐动作探索的执行说明](RESHADOW_V12_INTERACTION_AGENT.md)。不要启动本页的 24,320 局。

请先读[架构、旧记录和反例](RESHADOW_V12_DISCOVERY.md)。本版只使用 `tools.reshadow_v12.discovery` 入口。`train.py` 保留检查点和协议函数，旧四轨训练命令已封存。不要重跑历史数据。没有购买算力、重新训练网络或接入游戏客户端的任务。

## 已交付部分

- [覆盖与拟合](../tools/reshadow_v12/coverage.py)、[菜单执行](../tools/reshadow_v12/operators.py)、[采集及验收](../tools/reshadow_v12/discovery.py)。
- [离线辅助桥](../tools/decksearch/V10/V12Coverage.cs) 和 [V10Live 的显式开关](../tools/decksearch/V10/V10Live.cs)。使用 `--v12-coverage` 才启用。正常服务器和游戏 UI 不启用。主菜单和子提示都在原生菜单上绑定助手返回的下标，单项标记不会进动作网络。组合数上界超过 1024 的多选提示回退增量菜单。未增加完整暗区读屏障，继承现有助手的信息边界。
- 当前工作树已合入变更。若仅拿到 ZIP，在匹配的 ReShadow 工作树中合并源码。ZIP 中 `V10Live.v12.patch` 是针对本次修改前工作副本的增量，先 `git apply --check V10Live.v12.patch` 再应用。若 `git apply --reverse --check V10Live.v12.patch` 已成功，说明改动已在，不要重复应用。避免覆盖原有 V10.6 审计和 V10.7 入口。包中没有引擎、规则池、构筑或权重。

## 不开局的检查

在仓库根目录使用现有 .NET 工程与具备 NumPy、PyTorch 的 Python。已有本机检查记录，无需为复核旧数据重复跑。仅在变更后或迁移环境时使用。

```powershell
dotnet build tools/decksearch/DeckSearch.csproj --no-restore -c Release -o artifacts/v12_coverage_build -clp:ErrorsOnly
python -B -m unittest discover -s tools/reshadow_v12 -t .
python -B -m tools.reshadow_v12.check_discovery --dll artifacts/v12_coverage_build/DeckSearch.dll
```

本次构建 0 错误、28 警告。23 个合成测试通过，其中本版新增 8 个。额外的跨语言检查通过了两个人工菜单，原生序号分别为 2、4。未使用实际游戏、模型或训练样本完成这些检查。没有整局桥接实测。不要把构建成功、模拟数据或辅助动作数写成胜率。

## 若任务包含新的实战采集

只需冻结推理。先确认仓库内有 `artifacts/v106_step1/s0/a/v106_a_seed20261223_final.pt` 和 `artifacts/v10_all14_u800_final.pt`。程序核验两个检查点的内容摘要。输出目录须不存在。Windows 用 pipe。Linux 已有 GPU 的环境可以改为 `--transport shm --device cuda`。不要求显卡训练。没有测量本次实际墙钟时间，不承诺几十分钟内完成。

```powershell
python -B -m tools.reshadow_v12.discovery --dll artifacts/v12_coverage_build/DeckSearch.dll --out artifacts/v12_discovery_run1 --transport pipe --device cpu --run-new-games
```

没有 `--run-new-games` 时命令会拒绝启动。按已定预算一次完成，不能根据留出结果调打法、换分组、补种子。发现协议异常则报告错误和已完成起手数，保留原始结果，不用未完成组替代完整实验。

|阶段|相同开局的比较|计分局上限|
|---|---|---:|
|发现|128 个自然起手，每根 81 个日程加 81 条独立动作采样。对照仅在己方 T3–T6 按 Arm A 的 softmax 采样，其余共用冻结策略和助手。|20,736|
|离线拟合|所有起手共用一套规则。胜负、到达、带血线余量的到达分别求最优。另求最优固定四回合日程。|0|
|留出|512 个独立新起手。每根最多 7 组，完全相同的规则只执行一次。若全部为基线则直接停止。|3,584|

**合计上限为 24,320 个计分终局。** 单个发现批次在同一个 dotnet 子进程里开启 162 条并行通道，留出按 16 个起手一批，最多 112 条通道。最多启动 128 + 32 个对局子进程，另有规则导出。自动复位后的占位步仍耗计算，单独记录，不计入分母。两臂只对齐起手和计分终局数量，不能称作等墙钟或等推理帧数。

## 事先锁定的读法

`manifest.json` 记录日程与摘要。`trees.jsonl` 保留每根的前缀节点、81 个结果、独立采样及占位成本。`discovery.json` 给出拟合规则和发现统计。`holdout.jsonl` 保留各局结果。`summary.json` 给出对比结论。若全部是基线而提前停止，只有停止摘要。

- B 沿用原策略，J 四回合联合选择，E 只启用 J 的 T3–T4，L 只启用 J 的 T5–T6。F 在训练数据上选出一条所有起手共用的最佳固定日程。R 和 S 分别优化两类到达条件。E 和 L 是删去一段的消融，没有各自重新优化。
- 先报告 `distinct_per_root`、`all_loss`、`wins_requiring_at_least_two_nonbase_turns` 和各目标逐根最大值。它们描述机会。根内最高分需要看过全部后续，不能当部署胜率。
- 分析单位是自然起手。按座位与先手四层等量配对，报告配对均差、净分与近似双侧 95% 区间。方差为零或下界 ≤ 0 均不通过。稀有事件的正态区间可能不稳，需同时报告原始计数。没有给每个探索性指标做多重比较校正。
- `found_more` 要求发现组比独立采样更常在同一起手的 81 条中至少一次达到 S 条件。`transferable` 要求留出 S 的到达率超过 B。`midgame` 要求 J 的终局分同时超过 B、E、L、F，均按上述区间判断。三者都通过才记录 `combined_evidence`。
- 更强的 `same_policy_evidence` 还要求同一个 J 相对 B 同时增加 S 条件达成率、达成 S 且最终赢的联合概率。这个联合概率用全部留出起手作分母，避免只看活到 T7 的幸存者。它仍不能证明增胜由存牌导致。
- 若只有 J 多赢，只报该对局的得分改善。若只有 S 到达率提升，只报达到指定局面的能力。若 J 没优于 F，不能宣称已经学会按局面切换。若各项都未通过，到此停止，不建议继续追加同配置预算。此预算检验的是三种打法和有限规则在该配对中的实用性。
