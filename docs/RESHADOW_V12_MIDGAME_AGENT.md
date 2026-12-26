# 给接手 Agent 的 V12 中盘交接

> **旧指令已封存。** 不执行下文的训练命令。当前入口见 [V12 执行说明](RESHADOW_V12_INTERACTION_AGENT.md)。

使用 [V12 中盘架构](RESHADOW_V12_MIDGAME.md) 和 `tools/reshadow_v12/`。早期 `artifacts/RESHADOW_V12.zip` 是独立的战术草案，已经封存。不要据此修改 KernelV3 或客户端。

**当前交付**　Python 训练与验收源码，依赖原工作树的 V10 桥、模型、牌表、规则导出和已训练权重。没有新的实战权重。合成检查通过，整局桥接训练尚未运行。无需复跑任何 V8、V9、V10.6、V10.7 旧实验。

## 只检查接口时

原仓库根目录下，使用已安装 PyTorch 和 NumPy 的 Python 环境。第一条检查合成数据，第二条在本机用现有 DLL 导出规则图并用两个人工选项检查冻结模型和反向传播，不调用优化器。

```powershell
python -B -m unittest discover -s tools/reshadow_v12 -t . -v
python -B -m tools.reshadow_v12.check_bindings --dll tools/decksearch/bin/Release/net10.0/DeckSearch.dll
```

仓库中已检查过以上入口。换机器时须带上 `artifacts/v106_step1/s0/a/v106_a_seed20261223_final.pt`、`artifacts/v10_all14_u800_final.pt`，两份内容摘要写在 `train.py`。不能用其他检查点顶替。压缩包不含引擎、权重或客户端。历史依据的相对链接在原仓库有效。

## 只有任务明确包含新训练和验收时才启动

当前请求是设计与实现。以下是一条有实际成本的后续执行命令。建议用本地或已获准的单卡环境，不自动购买算力。Windows 用 pipe，已有 Linux GPU 环境可将 DLL 路径换成对应构建，传 `--transport shm`。在原仓库运行。输出目录必须未被使用。

```powershell
python -B -m tools.reshadow_v12.train --dll tools/decksearch/bin/Release/net10.0/DeckSearch.dll --out artifacts/v12_midgame/run01 --device cuda --transport pipe --run-training-and-evaluation
```

一次运行固定两臂，各 3,072 组四份自然轨迹，再验收 1,024 个新起手的五种策略。29,696 个计分首局，含每批末尾需要的额外协议填充开销时，实际计算量会更大。没有吞吐保证。禁止在同一验收集调参或换轮次。遇到数值回放不一致、无效局、前缀漂移、座次错误，留存日志和未完成目录，不得从残缺分母计算结果。

## 提交结果

1. 提交 `manifest.json`、`cross.jsonl`、`diagonal.jsonl`、`evaluation.jsonl`、`eval_cost.jsonl`、`summary.json`、两份最终检查点和完整错误信息。不要把学生权重覆盖到旧 A。禁止把中盘策略直接全回合加载进客户端。
2. 列出两臂各自发生非零梯度权重的起手数、早晚段分布、末层探索扰动分差、回放误差峰值、实际用时和协议填充步数。明确没有引擎级斩杀接管，双方只按架构中指定的网络决策。
3. 同时报告 J−B、J−L、J−E、J−C 和各分层区间。J 是完整中盘，L 只换后半段，所以 J−L 衡量前半段的贡献。`pass_gate` 是工程筛选。`positive_lower_bounds` 反映四个指定对比是否均有非退化正下界。两个指标分开报告。未过线就停止，不启动下一个版本或补实验。
4. 这轮只能回答虫妖对冻结 u800 混土、开局和收尾都固定为 A 时的问题。不能将触发率、平均伤害、训练胜率或单局录像当作验收结果。
