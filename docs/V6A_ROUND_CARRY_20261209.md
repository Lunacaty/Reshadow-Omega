# V6-A 第二轮：继承头部，而不是重置（2026-12-09）

**本轮证明了什么。** 从第一轮已经验收的 C 模型采样，继承第一轮已经优化的 A 辅助头，然后在两个新种子上完成一次更新；没有回放上轮样本，没有触碰首轮文件、生产或云端。这个证据证明迭代路径工作，不证明模型变强。A 头仍是训练工具，推理时无须携带。

## 链路和防串轮

新入口 `tools/reshadow_omega/v6a_round.py`；首轮 `v6a_train_once.py` 按原 SHA 校验且保持不动。适配器分别核对最终完成记录（fcd5c3c9…2190）、它引用的 compose（f7475048…a570）、compose→A admission→第一轮 A receipt（242fd4b4…0a2d）及 C 实际 step。C 基础/原生文件哈希来自 compose 和 C step；逐张量比较确认 A→C 只改变四个策略输出参数。A 头 SHA 来自已接受 A 回执。此处不读 holdout 对局或评价结果来决定训练。

- 行为权重：首轮 C 原生 `b4ea74f0036de0a68c5c064ab2e2ada590369373001f2b7a1c7af36260fb1451`；基础 PT `622b45e594f336126a78e5789346496e5658d38a5adebd53252133beecc3a2c0`。
- 所继承 A 头：`b4d901bf9ff441ca3d2386114164f79ddb85bcaf38e284834b5096fb3b4cd3ad`。严格校验 32 维接口、4 个标量顺序和“0=未变、1+词表索引=新卡”，同一 293 卡的哈希规则库，全 8 项键、精确形状、float32、有限值。加载后逐张量比对成功才允许新数据入场。
- 固定注册：`game/.omega-work/v6-research-dot-20261209-02/round2/plan.json` SHA `f0932649a3df834b494a18925dec0594e4db134c9aa85336a0b20bc096e1e4d3`，A seed 2026120975、2026120976；核对本轮 value/搜训/留出所有分区不重叠，只允许 A 改 `act_in_norm.weight`。两局都用严格可见投影与固定 C 行为模型；pending/end-turn 不被当作单行动完整后继。首轮 Gen4 诊断、P02、锁定评测均未用。
- `round2/a/fresh-public.jsonl` SHA `c6104f9e6d9b9ea2e72245e712ca06a492d0387ae477152e36889b9bbe17d859`。109+96 个主行动，141 resolved、2 terminal、18 pending、44 turn boundary。143 个可用行动；877 个同实体同卡、12 次同实体变牌，79 个离手无法归因故掩码。变牌目标：90072110×3、90072120×3、90073110×4、90073120×1、90073130×1。
- 只就这一个新批次 SGD 一次；原生/Python 选中行动 logit 最大绝对偏差 2.6822e−7。共享 action RMSNorm、标量头、变牌头梯度分别为 0.10547、0.59274、3.20371。独立检查基础 184 个状态张量中仅 1 项改变；辅助头 8/8 项都从首轮已训练值更新。没有导出新原生网络；可与从同一父权重训练的独立 value 分支按已登记不交叉键合并，但不在 A 处替代合并审核。
- 输出：`round2/a/update/v6a_base.pt` SHA `ba8189fc2c18ca3f016ebe26d5f7232256e2b18c59a55e58349698135e5a460d`；`v6a_head.pt` SHA `522d5b97685921527cb44bd13ffcbccb6094c7681f9ac9c5c159447c0360d7d7`；`receipt.json` SHA `dcd1097ca3e01081616b93c00757f89e477af12ffb772935de583262e75b21f5`。

## 复核与恢复

```powershell
python -B tools/reshadow_omega/test_v6a_round.py
python -B tools/reshadow_omega/v6a_round.py
$r='game/.omega-work/v6-research-dot-20261209-02/round2/plan.json'
python -B tools/reshadow_omega/v6a_round.py --registration $r --registration-sha f0932649a3df834b494a18925dec0594e4db134c9aa85336a0b20bc096e1e4d3
```

无参数只严格核验父链；有注册无数据只验计划。运行前另加 `--data-sha <预先提取的新样本哈希>` 完成逐行检查；显式 `--execute` 才能创建排他意图并优化。已保存后同参重试得到 `candidate or intent already present; never replay`，不重复更新；如出现意图无回执，应人工核对，不可删除标记并直接重试。第一次新增命令的数据预检查出缺少标准库 re，修正后干运行通过；此前没有创建意图、梯度或候选。

三组测试包含真实父权重/头身份、错 pin、错标签序数/缺张量/形状/dtype/NaN、旧 seed/跨 split/越权更新等多个正反断言。后续轮次须提供外部接受的完整父链及相同字段约定。若未来合并器准许 WDL 与策略同时动（超出本次 A→C 所验证的四个键），当前父链门**有意拒绝**；需要另加经审核的合并证明，不能仅把最新文件名当父母。该门不是全项目任意 Python/二进制的远程安全证明。
