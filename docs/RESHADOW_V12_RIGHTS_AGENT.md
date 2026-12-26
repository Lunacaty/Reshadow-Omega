# V12 定价原型　交接说明

先读[技术定义](RESHADOW_V12_RIGHTS.md)。这份交付解决的是一处真实手牌决策的条件估值、未决边界和搜索调度。没有训练好的新玩家。与前版 V12 的动作关系图共用冻结网络桥，定价不查询那张图。

## 代码和检查状态

- [rights.py](../tools/reshadow_v12/rights.py) 对给定的有限带权未来，求同一可见历史下最优条件策略的范围。用分数做精确有理数运算。`Menu.obs` 必须来自行动者截至当时的观察历史，不能填入种子、暗牌或未来结果。`Menu.actions` 包含全部合法选项，首项是基线。
- [rights_live.py](../tools/reshadow_v12/rights_live.py) 按己方公开实体的本地引用和版本匹配同一次入手。两张同名牌各有自己的引用。入手版本改变后不沿用原来权利。入口只限制直接 PlayCard 的发起，未把取消、融合或其他间接使用等同于成功打出。`--slot` 是当前可见菜单的零基下标，不是卡号。核对目标菜单，否则不能称为零费用例。
- [interaction_live.py](../tools/reshadow_v12/interaction_live.py) 接收自选的牌库尾部变体与逐帧记录回调。[V9World.cs](../tools/decksearch/V9/V9World.cs#L39) 和 [V10Live.cs](../tools/decksearch/V10/V10Live.cs#L308) 中新增显式离线参数，使用 V9 既有的换牌后、确认开局前的尾部置换。未启用时不改变原玩法。该变体固定原始起手，只改变牌库尾部。检查己方可见根完全相同，不相容直接报错，不剔除后重新归一。没有估计未知对手手牌的完整后验。
- [test_rights.py](../tools/reshadow_v12/test_rights.py) 含 12 项合约检查，涵盖 36 个中间步骤、重复牌和返手、T7 与 T8 区分、替代路线、提前止损、隐蔽牌序、受限策略反转以及 100 张随机未完成计分表与枚举值的包含关系。测试数值全为构造。C# 编译通过，28 警告、0 错误。没有运行真实新局、复跑历史数据或训练模型。实际引擎对局接线、时间成本、真实 T3 分数和总体收益还未验证。

工作树已包含改动。ZIP 为相对本次开始时工作树的增量。若用在另一份匹配仓库，先核对 `V12_RIGHTS_NATIVE.patch`，只在尚未应用时使用 `git apply --check V12_RIGHTS_NATIVE.patch` 及 `git apply V12_RIGHTS_NATIVE.patch`。包中包含 Python 依赖文件，不含引擎、牌池和权重。不要覆盖本地其他未提交修改。

## 不开局的检查与复用

```powershell
dotnet build tools/decksearch/DeckSearch.csproj --no-restore -c Release -o artifacts/v12_price_build -clp:ErrorsOnly
python -B -m unittest tools.reshadow_v12.test_rights
```

有本版真实收据后可离线重算。以下用法不启动引擎，只读目标目录的 `manifest.json` 和 `paths.jsonl`。无法从旧的总体胜率或动作计数还原未记录的反事实。`late=6,7,8` 可分别重算，已有记录不足会给宽区间。

```python
from tools.reshadow_v12.rights_live import reprice

for t in (6, 7, 8):
    print(reprice("artifacts/your_receipts", late=t).report())
```

## 有实际成本的采集入口

当任务明确要求新采集时，在原仓库根据实际预算填写变量。当前工作未启动。没有默认长跑任务。

```powershell
python -B -m tools.reshadow_v12.rights_live --dll artifacts/v12_price_build/DeckSearch.dll --out $out --seed $seed --seat $seat --first $first --worlds $n --cap $cap --deviations $k --root-number $root --slot $slot --late 7 --run-new-games
```

- `seat`、`first` 各为 0 或 1，仍使用 Arm A s0 虫妖与 u800 混土。`root-number` 是己方 T3 有直接可出手牌且至少两项选择的第几个主菜单，从 1 开始。没有指定 `slot` 时仅取第一项合法直接出牌，不按牌种或费用提名。不是从多次结果里挑成功样本。
- `worlds` 为 2 到 128，包含原局。`cap` 限制实际受计分的终局数，至少能覆盖初始世界组。每次仍需从开局重放，自动复位后的协议占位步另计。预算不够覆盖下一整组时提前停止，禁止只补有希望的隐藏世界。新输出目录必须不存在。
- `deviations=-1` 表示对每个合法动作都保留可能性。非负 k 表示根之后每条实际路径可改 k 次普通动作，网络首选及最高分的非目标备用动作不扣次数。这是显式的小策略类，不能把受限值写成全策略最优。所有子菜单使用实际 AR 编号并重查前缀。T7 仍允许展开，未启用指定斩杀脚本。旧 V9 的 `Solved` 可能只是观察分支，旧教师的提议也不能直接写成终局胜利。
- `bounds.jsonl` 记录逐轮上下界。`result.json` 中 `net` 是 H−S，`late_right` 是 H−B，`cutoff_turn_right` 是 P−B。`min_cost_over_max_reach` 只表示正代价下界除以可用机会概率上界，不能解读成模型预测。`unrestricted` 是用相同收据打开全部合法动作后的结果。报告时同时列出两者及世界数、预算和未决原因。`policies` 以历史摘要索引下界策略，只对已见树节点适用。
- 若上下界重叠，只能报告未决。在全部可选动作都没有证据时，上界接近 1 是预期行为。不能把“没找到替代路线”记作“替代路线不存在”。
