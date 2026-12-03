# 221 · ReshadowOmega 演化吞吐性能报告

> 目的：把"6 代演化约 30–40 小时"这一现象的**证据、推导、未解问题、候选方案**完整交接给下一位审查者。
> 本报告只交付测量与分析。除第 10 节列出的既有改动外，本轮未做任何性能优化。
> 所有数字都标注了取数方式；凡是我没有实测的部分，都写成"未验证"。

---

## 1. 摘要

| 项 | 值 |
|---|---|
| 当前墙钟吞吐 | **330 条推理/秒**（W=64 配置；默认配置 227 条/秒） |
| 守护进程实测上限 | **5055 条推理/秒**（批大小 128，单连接顺序调用） |
| 差距 | **约 15×** |
| GPU 利用率 | 3–5%（显存 1.2 GB / 24 GB） |
| CPU 利用率 | 3.4 核 / 12 核（337%，单位=单核百分比） |
| 每批固定成本 | 约 10–20 ms，**且几乎与批大小无关** |
| 平均批大小 | 11.2 条（最优配置）/ 3.5 条（默认配置） |
| 实测每局推理次数 | 约 **2.1×10³** 次/局 |
| 总推理量估算 | 6 代 × 3780 局/代 × 2128 ≈ **4.8×10⁷** 次 |
| 按当前吞吐的 ETA | **约 40 小时**（按实测 330 条/秒） |

**结论：慢的根因不是算力不足，而是"每节点一次往返 + 小批 + 一处尚未定位的串行化"。**
GPU 有约 15× 余量，但 C# 侧生产观测的速度只有 330 条/秒，是当前唯一的硬约束。

---

## 2. 环境

| 项 | 值 |
|---|---|
| 平台 | Google Colab，NVIDIA **L4**（24 GB） |
| vCPU / 内存 | 12 核 / 52 GB |
| Python | 3.13，torch 2.14.1+cu130，numpy 2.4.6 |
| .NET | 10（`$HOME/.dotnet10`），`net10.0`，Release |
| 远端根 | `/content/reshadow`，game 根 `/content/reshadow/game` |
| 引擎 | `DeckSearch.dll --run-sv2-01-meta <gens>` |
| 推理后端 | `ManagedCudaInferencer` = C# 前端 + Python 守护进程（`omega_core.py --mode daemon`） |
| 模型 | d=192，4 层，ckpt 12.6 MB，num_cards=982 |

> **注意**：本地开发机（Windows）的 numpy 行为与云端不同。凡是涉及 numpy / torch 的结论，**必须在云端复现**，本地结论不可采信（本项目已因此踩过一次坑，见 §10.1）。

---

## 3. 测量方法（含指标定义与陷阱）

### 3.1 墙钟吞吐（唯一可信的吞吐指标）

```bash
# 两端各取一次累计推理数，配合固定时间窗
I1=$(grep -o 'items=[0-9]*' daemon_stats.log | tail -1 | cut -d= -f2)
sleep 120
I2=$(grep -o 'items=[0-9]*' daemon_stats.log | tail -1 | cut -d= -f2)
echo $((I2-I1))     # 除以窗口秒数 = 条/秒
```

### 3.2 ⚠️ 陷阱：`daemon_stats.log` 里的 `items_per_s` 不是墙钟吞吐

守护进程打印的 `items_per_s` 定义为：

```
items / (gpu_s + h2d_s + lockwait_s)
```

分母只累计"持有 GPU 锁之后的时间"，**不含 C# 侧编码、排队、网络空闲**。因此它必然高于墙钟吞吐：

| 配置 | 日志 `items_per_s` | 实际墙钟 | 比值 |
|---|---|---|---|
| W=12 / US=250 | 237.6 | 227 | 1.05 |
| W=32 / US=2000 | 694.2 | 306 | 2.27 |
| W=64 / US=2000 | 928.3 | 330 | 2.81 |

**比值随批大小线性恶化**，因为批越大、每批之间 C# 侧的空闲越长。我在本轮早期曾误用这个字段，得出"2.1× 提升"的错误结论，后经墙钟复测纠正为 1.45×。**下一位审查者请只用墙钟口径。**

### 3.3 守护进程吞吐上限（合成数据，客户端侧闭环）

用与守护进程完全一致的 `np.dtype` 构造零观测，单连接顺序往返，预热 3 次后计时：

```python
magic = 0x4F4D4732
sock.sendall(struct.pack("<iii", magic, bsz, 982) + arr.tobytes())
```

**这张表是本报告最重要的单点证据**：

| 批大小 | 往返墙钟 | 吞吐 | 相对 bsz=1 |
|---:|---:|---:|---:|
| 1 | 19.80 ms | 50.5 条/秒 | 1× |
| 4 | 21.77 ms | 183.7 条/秒 | 3.6× |
| 8 | 19.97 ms | 400.7 条/秒 | 7.9× |
| 16 | 22.39 ms | 714.5 条/秒 | 14× |
| 32 | 23.39 ms | 1368.3 条/秒 | 27× |
| 64 | 25.48 ms | 2511.6 条/秒 | 50× |
| 128 | 25.32 ms | **5054.8 条/秒** | 100× |

解读：**边际成本几乎为零**（1→128 倍批量，耗时只从 19.8 ms 涨到 25.3 ms）。这约 20 ms 是固定开销（内核启动 + 同步 + 一次 H2D/D2H）。也就是说 GPU 从来不是瓶颈，**"每次往返能塞多少条"才是**。

### 3.4 数据通路量（未成为瓶颈，但供参考）

| 方向 | 单条大小 | 330 条/秒时 |
|---|---|---|
| 请求（C#→py） | 10 174 B（`dt_item.itemsize`） | ≈3.4 MB/s |
| 响应（py→C#） | ≈8 KB（`torch.cat` 五个分量 ≈2062×float32；**wdl 维度未核对**） | ≈2.7 MB/s |

回环网络带宽远大于此，**不是瓶颈**。但注意 C# 侧是全量`sendall` + 阻塞`recv`，无流水线。

---

## 4. 原始数据（A/B 全量）

统一：1 代运行、矩阵阶段、同一实例、`OMEGA_CUDA_WAIT_US` 与 `OMEGA_WORKERS` 为变量。
`OMEGA_WORKERS` 在 4 组前三组**被代码截断为 32**（见 §10.2），这是本报告的一处重大测量污染，务必看清。

| # | W 设定 | W 实际 | WAIT_US | 窗口 | items 增量 | **墙钟条/秒** | avg_batch | gpu_ms/批 | h2d_ms/批 | lockwait_ms/批 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 12 | 12 | 250 | 150 s | 34 054 | **227** | 3.5 | 13.85 | 0.89 | 0.18 |
| 2 | 32 | 32 | 3000 | 120 s | 36 677 | **306** | 4.3 | 12.14 | 0.84 | 0.18 |
| 3 | 48 | **32**（截断） | 2000 | 120 s | 36 786 | **306** | 7.7 | 10.03 | 0.81 | 0.25 |
| 4 | 64 | **32**（截断） | 3000 | 120 s | 36 677 | **306** | 7.6 | 9.98 | 0.80 | 0.27 |
| 5 | 64 | **64** | 2000 | 120 s | 39 658 | **330** | 11.2 | 10.65 | 0.89 | 0.49 |

**逐行附带的守护进程原始统计行（`items_per_s` 字段见 §3.2 警告）**：

```
#1 batches=11260 items=39908  avg_batch=3.5  gpu_ms_per_batch=13.85 h2d=0.89 lockwait=0.18 items_per_s=237.6
#2 batches= 8280 items=35734  avg_batch=4.3  gpu_ms_per_batch=12.14 h2d=0.84 lockwait=0.18 items_per_s=328.0
#3 batches= 7640 items=58842  avg_batch=7.7  gpu_ms_per_batch=10.03 h2d=0.81 lockwait=0.25 items_per_s=694.2
#4 batches= 7760 items=59131  avg_batch=7.6  gpu_ms_per_batch= 9.98 h2d=0.80 lockwait=0.27 items_per_s=689.8
#5 batches= 5320 items=59414  avg_batch=11.2 gpu_ms_per_batch=10.65 h2d=0.89 lockwait=0.49 items_per_s=928.3
```

### 4.1 由此可以确定的结论

1. **锁争用可以排除**：`lockwait` 全程 0.18–0.49 ms/批，而每批总耗时 10–14 ms，占比 **1.2%–4.6%**。
   → **"把并发请求攒成批以减少锁争用"这条思路无效**，最多收益 1%。本轮早期我据此方向获批，后由数据否决。
2. **真正的杠杆是批大小**：avg_batch 3.5→11.2（3.2×）带来墙钟 227→330（1.45×）。
   批大小翻倍约带来 1.3–1.4× 墙钟提升（非线性的原因见 §7）。
3. **每批耗时不随批大小变化**（13.85 → 10.65 ms，甚至略降），说明 20 ms 级的是固定成本，与 §3.3 一致。

---

## 5. 推导：吞吐模型与理论上界

设：
- `B` = 平均批大小（条/批）
- `L` = 每批墙钟延迟（ms）
- `C` = 并发在途请求数（≈ 同时处于推理调用的 worker 数）

则守护进程侧服务率：

```
service_rate = B / L  （千条/秒 换算后）
```

代入最优配置 `B=11.2, L=10.65ms`：

```
service_rate = 11.2 / 0.01065 s ≈ 1051 条/秒
```

**但实测墙钟只有 330 条/秒**，即守护进程在 2/3 的时间里处于空闲、等待 C# 投递。

→ **结论：当前瓶颈不在守护进程，而在 C# 侧产出观测的速度。** 这是把优化方向从 GPU 转向 C# 的决定性一步。

### 5.1 每 worker 的单次推理墙钟（关键矛盾）

稳态下：

```
每 worker 吞吐 = 330 / 64 = 5.16 条/秒
每 worker 单次推理墙钟 = 1 / 5.16 ≈ 194 ms
```

**194 ms 中，只有约 10.65 / 11.2 ≈ 0.95 ms 是这批的 GPU 分摊成本**，其余约 193 ms 发生在 C# 侧。

而同期 CPU 只占 3.4 核 / 12 核（337%）。若 64 个 worker 真在各自烧 193 ms 的 CPU，CPU 应接近满载（≈6400%）。

**这是一个必须解释的强矛盾：既没算满，也没传满，却只有 330 条/秒。**
典型成因是"线程在**阻塞等待**（锁 / 同步原语），而不是在计算"——阻塞的线程不消耗 CPU%。这就是 §8 的核心待办。

---

## 6. 单局成本的来源（代码级）

`GumbelSearchPilot.cs:1853`：

```csharp
int nodesLeft = _simulationBudget >= 12 ? 950 : (_simulationBudget >= 8 ? 480 : 96);
```

默认 `SimulationBudget = 8` → **每次决策扩 480 个节点**。

同一文件内逐点 `_inferencer.Evaluate(...)` 调用点 15 处以上（:288, :321, :435, :521, :556, :562, :592, :612, :660, :1158, :1231, :1292, :1348, :2077 …），
而批量路径 `EvaluateBatch` 只有少数几处（:453, :806）。

即：**搜索树展开基本是"一节点一请求"的逐点模式**，每点都要付一次往返固定成本。

实测每局推理次数：`34 054 items / 16 games ≈ 2128 次/局`（矩阵阶段窗口内测得，见 §7 关于一致性的说明）。

---

## 7. 总量与 ETA（含一处已知矛盾）

```
总推理量 = 6 代 × 3780 局/代 × 2128 次/局 ≈ 4.83×10⁷ 次
```

| 假定的吞吐 | ETA |
|---|---|
| 227 条/秒（默认配置） | ≈59 小时 |
| 330 条/秒（当前最优） | ≈40 小时 |
| 1051 条/秒（守护进程服务率） | ≈13 小时 |
| 5055 条/秒（守护进程上限，bsz=128） | ≈2.7 小时 |

### 7.1 ⚠️ 已知矛盾：局/分钟的两个互斥读数

- 早期对比实验中测得：**CUDA 12 局/分钟**，纯 CPU（`OMEGA_USE_CUDA=0`）**4 局/分钟**
- 本轮窗口内实测：150 s 内 **16 局** → **6.4 局/分钟**

两者相差近 2×。可能原因：阶段不同（矩阵 vs 筛选）、缓存命中率不同、或早期读数取的是不同口径。
**未验证，不应作为 ETA 依据。** 建议下一位审查者在**同一阶段、同一配置**下重测一次局/分钟。

---

## 8. 未解释的核心现象与假设清单（最该先做的事）

**现象**：64 worker、CPU 仅 3.4 核、GPU 仅 3–5%、守护进程服务率 1051 条/秒，而实际只有 330 条/秒；每 worker 单次推理墙钟 194 ms。

以下每条假设都附**验证方法**，均只需只读观测，不需要改业务逻辑。

### H1：部分推理静默回退到 CPU SIMD（`_simdFast`）
`ManagedCudaInferencer.Evaluate` 在 CUDA 客户端不可用时静默走 `_simdFast.Evaluate`。若熔断/超时频繁发生，会形成"GPU 空转、CPU 单线程兜底"。
- **验证**：统计 `Evaluate` 中走 CUDA 与走 SIMD 的次数比；或在 `DisableFaultedCudaClient` 加计数器。（熔断日志本轮为 0，但**单次异常被 catch 后不熔断的路径**未被排除。）
- **预期**：若命中，收益 3× 以上。

### H2：`Parallel.For` 的实际并发远小于 64
`Parallel.For(0, workerPools.Length, ...)`，若 `workerPools.Length` 实为较小的数（池构造与 `workers` 变量可能不同源），则并发被**静默限制**。
- **验证**：打印 `workerPools.Length`；采样 `/proc/<pid>/task/*/stat` 的线程状态分布（R/S/D）。
- **注**：日志打印的是 `workers` 变量（64），**不是** `workerPools.Length`，两者是否相等未验证。

### H3：对局缓存的按 key 锁争用
`cache.TryGetValue(key)` + `lock (existing)` 按对局 key 加锁；热门对（强 AI 之间反复配对）会让大量 worker 阻塞在同一把锁上——**阻塞不耗 CPU，正符合 §5.1 的画像**。
- **验证**：统计等锁次数与等待时长分布。
- **预期**：若命中，是最可能的元凶。

### H4：GC 压力
`DOTNET_gcServer=0`（工作站 GC）+ 每次推理分配约 10 KB 观测 + 响应解析，可能触发频繁 Gen0/Gen1。
- **验证**：`dotnet-counters monitor` 看 `% Time in GC`；或换 `DOTNET_gcServer=1` 做 A/B。

### H5：调度循环单点
`CudaTcpBatchClient` 用**单个** `Channel` + **单个** `DispatchLoopAsync` 串行收发（另一条 `EvaluateBatch` 路径走 socket 池）。单循环服务率理论 1051 条/秒 > 330，**不足以单独解释**，但若循环内有解析开销则会被压低。
- **验证**：在 DispatchLoop 内埋点，分别计时"等待—发送—接收—解析"。

### H6：编码器共享结构争用
`OmegaEncoder` 与 `sharedProfiles`（`Dictionary<int, CardSemanticProfile>`）若在推理路径上被并发读写并加锁，同样表现为低 CPU 阻塞。
- **验证**：审读 `OmegaEncoder` 的并发访问点。

**建议**：在一次短跑中同时开 `dotnet-counters`（CPU/GC/线程池/锁）+ `OMEGA_DAEMON_STATS_FILE`，并采样线程状态分布。约 10 分钟可把 H1–H6 收敛到 1–2 个。**在此之前不应承诺任何具体优化倍数。**

---

## 9. 候选改进方案（按性价比排序）

> 收益均为**预期区间**，标注了验证成本与风险。§8 未收敛前，第一层的具体倍数不可承诺。

### 方案 A：把"逐节点 Evaluate"改为"整前沿 EvaluateBatch"（最该做）
- **内容**：Gumbel Sequential-Halving 在语义上就是批量的（已有 `:806` 的 `EvaluateBatch` 先例）。把 480 节点的逐点展开改成"每次展开一层、整层一次批量"，批大小自然升到数十至上百。
- **预期**：按 §3.3，bsz 从 11 升到 64–128 → 守护进程侧 2.4–4.8×；叠加减少往返后**总收益 3–6×**。
- **风险**：中高。改变搜索的确定性顺序可能影响结果可复现性，需要固定种子的差分验证。
- **验证成本**：高（需改搜索主循环）。

### 方案 B：降 `SimulationBudget`（最便宜，换精度）
- **内容**：8 → 4，按 `:1853` 节点数 480 → 96。
- **预期**：推理量 **4–5×** 下降。
- **风险**：**高** —— 搜索变浅会改变演化选出的生态位，可能产出"看起来收敛但结论是假的"结果。**这是产品级取舍，必须由用户拍板，不能由执行者默认。**
- **验证成本**：低（改环境变量 `OMEGA_SIM_BUDGET`，已支持）。

### 方案 C：缩小总对局量（同样换精度）
- 面板 28×28 → 16×16、`ScreeningPairs` 3 → 2、`FinalPairs` 16 → 8。
- **预期**：局数 2–3× 下降。
- **风险**：中高，同上。
- **注意**：6 代是否必要也应评估——若 3 代即可看出收敛，这是**无损的 2×**。

### 方案 D：削减每次往返的固定成本
- CUDA graphs / `torch.compile` / 减少同步点，把 20 ms 压到个位数 ms。
- **预期**：在 A 完成后有效；单独使用收益有限（因为 §5 已证明守护进程不是当前瓶颈）。
- **优先级：低**（在 A 之后才有意义）。

### 方案 E：增大 `OMEGA_CUDA_WAIT_US` / `OMEGA_WORKERS`
- **已做，收益仅 1.45×**，见 §4。**已接近该维度上限**，不必重复投入。

### 不建议的方向
- ❌ **"合并请求以减少锁争用"**：`lockwait` 仅占 1.2%–4.6%，已由数据否决。

---

## 10. 本轮已做的改动（避免重复劳动 / 也请审查是否引入风险）

### 10.1 守护进程 numpy stride 修复（历史，已验证）
`omega_core.py` 中对 `feats` / `act_feats` 使用 `arr["feats"].copy()`。
结构化数组字段步长 = `dt_item.itemsize`（10 174，非 4 的倍数），直接 `torch.from_numpy` 会抛
`ValueError: given numpy array strides not a multiple of the element byte size`，
守护进程线程崩溃 → 连接断开 → C# 熔断退回 CPU（而 `BackendName` 仍打印 Hybrid）。
**注意**：`np.ascontiguousarray` 在 numpy 2.4.6 的 `frombuffer` 路径上会把该字段误报为连续、不作拷贝，必须显式 `.copy()`。

### 10.2 新增（本轮，均为旁路开关，默认行为不变）
| 文件 | 改动 | 风险 |
|---|---|---|
| `tools/reshadow_omega/omega_core.py` | 新增 `OMEGA_DAEMON_STATS` / `OMEGA_DAEMON_STATS_FILE`，统计 batches/items/gpu/h2d/lockwait；默认关闭 | 低（仅当环境变量开启时才计时与写文件） |
| `Omega/MetaEcologySolver.cs` | 新增 `OMEGA_WORKERS` / `OMEGA_SIM_BUDGET` 环境变量覆盖（`EnvInt`，带 clamp） | 低（不设环境变量即与原默认一致） |
| `Omega/MetaEcologySolver.cs:470` | worker 上限 `32 → 64` | **中**：64 线程在 12 核上属超订，需确认不会引起吞吐倒退（实测 330 > 306，未倒退） |
| `Omega/MetaEcologySolver.cs` | 筛选阶段 `EvaluateCandidatesAgainstPanelParallel` 新增 `Action<int> onGamesAdded`，按 `reportTicks % 8` 增量上报 | 低（仅影响进度显示） |
| `Dashboard.cs:282` | `FindGameRoot` 守卫由"存在 `data/packs`"改为"存在 `data`" | 低，但见下 |

**`Dashboard.cs` 这处改动是数据目录重构的遗留缺陷修复**：新布局为 `data/<卡池>/<卡包>/pack.json`，旧的 `data/packs` 守卫会导致实验台**根本无法启动**（报"请从 Reshadow 的 game 目录启动实验台"）。同类遗留仍有 10 处硬编码 `data/packs`（`Dashboard.cs:90/216/231`、`Stage1SelfTest.cs:24`、`Stage3SelfTest.cs:62/161/167`、`TacticalBenchmarkSuite.cs:77`、`EcologyLiveRunPublisher.cs:38`、`MetaEcologySolver.cs:1695`），目前依赖 `SearchSettings.LoadPool` 的"旧目录不存在则回退 `data` 根"兜底。**建议统一收口，否则每个入口都要各自兜底一次。**

---

## 11. 运维陷阱（会直接影响复现）

1. **`pkill -f "DeckSearch.dll"` 会同时杀掉 CLI 与 web 看板**。本轮因此把看板打死，导致隧道 502。按精确模式杀：`pkill -f "DeckSearch.dll --run-sv2"`。
2. **禁止在演化进程运行时覆盖其正在使用的 `DeckSearch.dll`**，否则崩溃 `Bad IL range`。看板请部署到独立目录（如 `bin/Release/net10.0-dash/`）。
3. **cloudflared quick tunnel 每次重启都换 URL，旧 URL 永久失效**。必须重启后从日志重新取 `https://*.trycloudflare.com`。
4. **看板走隧道必须设 `DECKSEARCH_WEB_ALLOW_HOST=<隧道域名>`**，否则 `Dashboard.cs:55` 的 Host 白名单直接返回 400（空响应体）。
5. **`run_sh` 单次上限约 300 s**，更长的观测须后台任务 + 轮询收取。
6. 判断编译是否真的发生：看 `已用时间`（约 4–5 s 才是重编；0.4 s 是空转）+ `0 个错误`。**`grep 'error CS'` 为空不等于编译成功。**

---

## 12. 给下一位审查者的建议行动顺序

1. **先做 §8 的 profiling**（约 10 分钟，只读）。若 H3（缓存锁）或 H1（静默 SIMD 回退）命中，收益可能 3× 以上且**不需改架构**。
2. 再决定是否投入**方案 A**（改搜索主循环为整层批量）。这是唯一能吃到 §3.3 那 15× 余量的路径。
3. 方案 B/C 属**精度换速度**，需产品侧拍板；其中"6 代 → 3 代"是无损的 2×，应优先评估。
4. **不要**再投入"合并请求减少锁争用"（已被数据否决）与"增大 WAIT_US / WORKERS"（已到该维度天花板）。
5. 在任何优化前后，**用 §3.1 的墙钟口径**在同一阶段重测，并同时记录 avg_batch 与 gpu_ms/批，避免再次被 `items_per_s` 误导。

---

## 附录 A：复现环境变量模板

```bash
cd /content/reshadow/game
unset LD_PRELOAD
export DOTNET_ROOT=$HOME/.dotnet10 PATH=$HOME/.dotnet10:$PATH
export DOTNET_gcServer=0 DOTNET_GCHeapHardLimit=0x300000000 DOTNET_EnableWriteXorExecute=0
export OMEGA_PYTHON=$(which python3)
# 观测
export OMEGA_DAEMON_STATS=1
export OMEGA_DAEMON_STATS_FILE=/content/reshadow/daemon_stats.log
# 变量
export OMEGA_WORKERS=64
export OMEGA_CUDA_WAIT_US=2000
# 纯 CPU 基线对比用
# export OMEGA_USE_CUDA=0
nohup dotnet tools/decksearch/bin/Release/net10.0/DeckSearch.dll --run-sv2-01-meta 6 > eco.log 2>&1 &
```

## 附录 B：关键常量

| 常量 | 值 |
|---|---|
| `MAX_TOKENS` | 48 |
| `FEAT_DIM` | 30 |
| `MAX_ACTIONS` | 64 |
| `ACT_FEAT_DIM` | 8 |
| `num_cards` | 982 |
| `dt_item.itemsize` | 10 174 B |
| 协议头 | `<iii>` = (magic `0x4F4D4732`, bsz, c_cnt) |
| `QUIT` | `0x51554954` |
| `CudaBatchThreshold` | 6（批量路径仅在 `batch.Count >= 6` 时走） |
| `OMEGA_CUDA_MAX_BATCH` 默认 | 128 |
| `OMEGA_CUDA_WAIT_US` 默认 | 250 |
| `SearchSettings.SimulationBudget` 默认 | 8 |
| `SearchSettings.MaxDecisions` 默认 | 1200 |

## 附录 C：本报告的已知不确定性汇总

| 项 | 状态 |
|---|---|
| 每局 2128 次推理 | 实测于矩阵阶段单窗口，**筛选阶段可能不同**，未分别测量 |
| 局/分钟 6.4 vs 12 | **两个读数互斥，未解决**（§7.1） |
| 响应单条 ≈8 KB | 由 `torch.cat` 结构推算，**wdl 维度未核对** |
| `workerPools.Length` 与 `workers` 是否相等 | **未验证**（H2） |
| 194 ms/worker 的成因 | **未定位**（§8，当前最大未知） |
| 64 线程在 12 核上的最优性 | 仅验证 32 vs 64 两点，未扫最优 |
