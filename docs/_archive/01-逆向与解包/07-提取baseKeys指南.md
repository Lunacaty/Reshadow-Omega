# 提取 baseKeys 指南

> 目标：拿到 `AssetBundleStream.baseKeys` 这串字节。
> 拿到后我就能解开 `Persistent/dat` 里全部 45,106 个资源包（30 GB），解出战斗 UI Prefab、3D 战场、Spine 动画。

---

## 前置：确认你在这台机器上的状态

游戏路径：

```
D:\Game\Shadowverse\Shadowverse\
```

需要跑起来的是 `Shadowverse` 主程序（MuMu模拟器x影之诗高清版.exe），要能进到主界面。

---

## 方法一：用 x64dbg 下断点（推荐）

### 1. 装 x64dbg

下载：<https://x64dbg.com/>
解压到一个**不带中文和空格**的路径，比如 `C:\x64dbg\`。

### 2. 让游戏先跑起来

1. 正常启动游戏，登录，进到主界面
2. **不要关游戏**

### 3. 挂载调试器

1. 打开 `x64dbg.exe`（**是 x64 版本，不是 x32**）
2. 菜单 `文件 → 附加`（File → Attach）
3. 在进程列表里找 `MuMu模拟器x影之诗高清版.exe`
4. 选中 → 点「附加」
5. 点「是」继续

> 如果附加后游戏立刻崩，说明有反调试。先试 `插件 → ScyllaHide → 启用全部` 再附加。
> 如果 ScyllaHide 也没用，跳到方法二。

### 4. 下断点

**方式 A：按地址下（最准）**

游戏每次启动基址会变，所以先算地址：

1. 按 `Ctrl+G` 打开「跳转表达式」
2. 输入：`GameAssembly.dll+BDCAA0`
3. 回车，会跳到 `AssetBundleStream..ctor` 的头部

**方式 B：按符号下**

1. 按 `Ctrl+G`，输入 `AssetBundleStream..ctor`
2. 如果能解析到符号就直接跳过去

**下断点**：

- 在反汇编窗口右键 → `断点 → 切换`（或直接按 `F2`）

### 5. 触发断点

断点打好后，**回到游戏**：

- 随便进一个有资源加载的界面，比如「卡牌 → 卡牌一览」
- 或者「对战」

游戏会卡住，x64dbg 会显示断在 `AssetBundleStream..ctor`。

### 6. 读出 baseKeys

断下来之后，`baseKeys` 是**静态字段**，存在 `AssetBundleStream` 这个类的静态存储里。

**最简单的读法：**

1. 右侧「符号」面板（Symbols）里搜 `AssetBundleStream`
2. 展开找到 `baseKeys`
3. 右键 → `在转储中跟随`（Follow in Dump）
4. 你会看到一个指针值，**右键那个指针 → 跟随 ▸ 跟随地址**（Follow ▸ Follow address）
5. 现在转储窗口显示的就是数组内容：
   - **第 0-3 字节**：数组长度（小端）
   - **第 4 字节往后**：`baseKeys` 的实际内容

**如果符号面板找不到，用命令读：**

在 x64dbg 底部命令框输入：

```
dps GameAssembly.dll:BDCA10
```

或者直接在内存窗口搜索：按 `Ctrl+B`，搜索十六进制 `AF 1B B1 FA`（不，这是错误的标记，用下面的方法）。

### 7. 导出

1. 在转储窗口选中数组内容（长度字段 + N 字节）
2. 右键 → `二进制 ▸ 保存到文件`
3. 存成 `basekeys.bin`

**把 `basekeys.bin` 发我，或者直接用十六进制贴给我。**

格式：一串十六进制，比如 `1a2b3c4d5e6f...`

---

## 方法二：如果 x64dbg 附加就崩（反调试）

用 **ScyllaHide 的强模式**：

1. ScyllaHide 插件 → `选项`（Options）
2. 勾选全部反反调试选项（Anti-Anti-Debug）
3. 特别是：`Peb`、`NtQueryInformationProcess`、`NtSetInformationThread`、`NtQuerySystemInformation`
4. 附加

如果还是崩，试 **Cheat Engine**（对 IL2CPP 游戏通常能挂上）：

1. 打开 Cheat Engine，`文件 → 打开进程`，选游戏
2. `内存查看器 → 工具 ▸ 注入 DLL` — 不做
3. 用菜单 `工具 → 监视内存`，然后：
   - 地址填 `GameAssembly.dll+BDCA10`
   - 下「访问」断点

---

## 方法三：直接静态提取（不用跑游戏）

如果你有 **Ghidra**（比 x64dbg 更稳，不需要跑游戏）：

1. Ghidra 新建项目 → 导入 `D:\Game\Shadowverse\Shadowverse\GameAssembly.dll`
2. 默认分析即可（会跑 20-60 分钟）
3. 在 `Symbol Tree` 搜 `AssetBundleStream`
4. 找到 `cctor`（地址 `0x180BDCA10`）
5. 双击进去，找 `new byte[]` 的常量数组，通常是：
   - `movdqa` / `movups` 加载一个 `.rdata` 地址
   - 那个 `.rdata` 地址就是数组内容
6. 双击那个地址 → 右键 → `Data → byte[]`
7. 复制出来

**Ghidra 是免费的：** <https://ghidra-sre.org/>（需要先装 JDK 21，你机器上有）

---

## 另一个要的东西：Sqlite3mcKey

这个在 `libnative.dll` 里。做法一样：

1. 附加后 `Ctrl+G` 输入 `libnative.dll` 里找 `sqlite3_key_v2`
2. 或者搜索字符串 `Sqlite3mcKey`
3. 下断点，读参数

**不着急，先拿 baseKeys 就能解开资源包了。**
meta 数据库只是用来拿每个包的 assetKey。

---

## 还有一个替代路径：从官网拿 manifest

如果你能**抓到一次游戏的网络包**（Proxifier + Charles/Fiddler）：

1. 筛选 `shadowverse` 或 `cygames` 的域名
2. 找 `assetbundle` 相关的请求
3. 里面会有 manifest 的 URL 和 version
4. manifest 里就是所有包的 `文件名 → assetKey` 映射

但文章里说 SSL Pinning 会挡，需要额外处理。

**先走 x64dbg 吧，那条路最直接。**

---

## 拿到之后我做什么

你只要给我两样东西：

1. **`baseKeys`**（十六进制字符串，长度应该是 16/32/64 字节这样）
2. **`basekeys.bin`** 更好，直接发文件

我立刻：

1. 用 `tools/decrypt_bundle.py` 解密全部 45,106 个包
2. 用 UnityPy 解出 Prefab / Mesh / Texture / AnimationClip
3. 把那 30 GB 里的战斗 UI 结构、3D 战场模型、Spine 动画全部导出来
4. 把战斗界面换成真正的客户端 Prefab

---

## 最坏情况

如果三种方法都拿不到，那我们就只能承认：这 30 GB 需要实际的游戏运行环境才能解密。

但你的项目本身已经能跑——卡牌数据、效果、卡图、UI 布局、引擎全部就位。

那 30 GB 影响的是**美术精细度**，不是**功能完整性**。