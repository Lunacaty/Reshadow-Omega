# 主战者（LeaderSkin）资源逆向方法

> 写于 2026-12-25。适用于 影之诗 WB 国服 PC 版（MuMu 模拟器版），
> 12.24 版本实测通过。资源位置：`assets/影之诗素材/05-Spine主战者/LeaderSkin/`。

## 零、先说结论

**这个游戏没有 Live2D，主战者用的是 Spine。** 

证据（都实测过）：

| 检查 | 结果 |
|---|---|
| dat 50,346 个文件找 `MOC3` 头 | **0 个** |
| dat 找 `model3` 文本 | **0 个** |
| `GameAssembly.dll` 里搜 live2d / cubism 字符串 | **0 条** |
| `dump.cs` 里搜 Cubism / Live2D 类 | 只有 NeteaseCGData 的 `live2d_name` 字段和无用的 `NtLive2D` 枚举，**没有 Cubism SDK** |
| `Prefabs/LeaderSkin/class_100000` 解包 | 4 TextAsset（.skel/.atlas）+ 6 Texture2D + 17 MonoBehaviour + 2 Mesh |
| AssetStudioMod 对 LeaderSkin 的 Live2D 检测 | `Exportable Live2D Models: 0` |

主战者 = **Spine 骨骼动画**（二进制 `.skel` + `.atlas` + `.png` 图集），
版本 **4.2.38**（从 .skel 文件内读到的）。

> 想做成 Live2D，Spine→Live2D 没有直接转换；要么用 Spine 运行库（Godot 有 spine-godot），
> 要么自己把骨骼数据重建成 Live2D 的 moc3，工作量巨大。

## 一、资源在哪

manifest（`ref/秘钥2026.12.24/国服pc/assetbundle.Chs.manifest.json`）里：

```
ManifestAsset 中 Name 以 Prefabs/LeaderSkin/ 开头的条目 —— 229 个
```

名字长这样：`class_100000`、`class_1001`、`class_1221`、`vs_1221`、`class_1502` ……
每个 prefab 是一个独立的加密 AssetBundle（几百 KB ~ 30 MB），**不能按目录扫**，要按 manifest 的 Hash 找文件：

```
<dat>/<Hash 前两位>/<Hash>
```

## 二、解包步骤

前置：`tools/decrypt_bundle.py`（baseKeys）、`tools/extract_all.py`。
baseKeys 没变（`532b4631e4a7b9473e7cfb`）。

```bash
cd E:\text\reshadow\tools
python extract_leaders.py            # 一键：解密 + AssetStudio 导出 + 拍平到目标目录
python extract_leaders.py --dry-run  # 只看还剩哪些 prefab 没提取
```

它做的事等价于（分开跑时）：

```bash
python extract_all.py ^
  --decrypt-from "D:/Game/Shadowverse/Shadowverse/MuMu模拟器x影之诗高清版_Data/Persistent/dat" ^
  --manifest "../ref/秘钥2026.12.24/国服pc/assetbundle.Chs.manifest.json" ^
  --out "../assets/_leaderskin_out" ^
  --name-match "Prefabs/LeaderSkin/" ^
  --types "textAsset,tex2d" ^
  --chunk 20
```

输出会在 `<out>/Prefabs/LeaderSkin/*.skel|*.atlas|*.png`，再把它们拍平复制到
`assets/影之诗素材/05-Spine主战者/LeaderSkin/`。

**为什么要 -t textAsset,tex2d**：
- `.skel` / `.atlas` 是 TextAsset
- 图集 `.png` 是 Texture2D
- Mesh（.obj）没什么用，可以不要

## 三、产出（12.24 版）

| 项 | 数 |
|---|---:|
| LeaderSkin prefab | **229**（12.24 比上次多 31 个） |
| `.skel` 骨架 | **259**（含同名主骨架 + 若干 `_beijing` 背景） |
| `.atlas` | 259 |
| PNG 图集页 | **261 张**（被 atlas 引用）；目录里另有 215 张 ef_*/sp_* 是旧版提取残留，与主战者无关 |

- 227 个 prefab 有同名 `.skel`；`class_0` 和 `class_1505` 没有（不是 Spine：class_0 只有 Animator+MonoBehaviour，class_1505 只有 Mesh+MonoBehaviour）
- 有 `_beijing` 背景骨架的：`class_100000_beijing` 等
- 命名：`<prefab>.skel`、`<prefab>.atlas`、`<prefab>.png`（一张图集不够时有 `_2.png`、`_3.png`）
- 重复抽到过的越界文件：无


## 三点五、为什么图看起来很暗 —— PMA（预乘 alpha）

259 个 atlas 中有 **249 个写着 pma:true**，其余 10 个（class_100001/100002/100003/100012、
vs_100000/100001/100002/100003/100012、vs_1105）没有这一行。
实测 class_100000.png：rgb <= alpha*255 的像素占 100% —— 就是预乘 alpha 的典型特征。

预乘的 PNG 直接拿普通看图软件看，半透明区域会显得发暗/发黑。这是正常现象，不是解包错。

- 用 Spine 运行库播放时，运行库按 atlas 的 pma:true 处理即可，不要改这张图
- 只想看图/做素材时，需要反预乘：rgb' = rgb / alpha
- 可用 tools/spine_unpremultiply.py --src <目录> --dst <目录> 批量生成反预乘版（只处理 pma:true 的图集）

## 三点六、主战者的名字从哪来

assets/master/chunks_20261224/c106_137r_11c.json = **LeaderSkinMaster** 表（137 行），
字段（与 Domain/Wizard2.Domain/LeaderSkinMaster.cs 的 [Key(n)] 一致）：

[LeaderSkinId, OrderNumber, LeaderSkinName, ClassId, EmoteId,
 AvailableTermId, SkinType, StartCutinId, IsOnlyJpn, BaseSkinId, EmblemId]

LeaderSkinId 就是 prefab 后缀：class_1001 / vs_1001 → id 1001 → ラヴサイン。
同 id 一般有 class_<id>（己方）和 vs_<id>（对手）两个 prefab。
有 100000~100012 这几条是中文名（龙杯娘 / 烈焰·琉璃 / 叮当天使 / 路西法 / 巴巴洛丝（怀旧））。

**全量索引**（已生成）：assets/影之诗素材/05-Spine主战者/LeaderSkin_index.json
（由 tools/leader_index.py 生成，含 prefab → id → 名字 / classId / skinType / baseSkinId / emblemId 等）

- 229 个 prefab 里 **222 个有名字**，7 个没有：
  - class_0（空预制体）
  - class_8007、class_9011、class_9013、class_9015、class_9016、class_9017
    —— 在 LeaderSkinMaster 里查不到，也不在任何 master 表里；从 skel 内容看是剧情/敌方主战者
    （如 class_9011 骨头名有 mouth_JP / dx_btl_9011_*），不是可购买皮肤，所以没有名字
- 名字只有日文（LeaderSkinMaster.LeaderSkinName）；MasterTextLabel 里没有对应中文名

## 四、注意点 / 坑

1. **不要用 `--name-match LeaderSkin`**：会把 `Battle/Textures/LeaderSkin/Mask/...` 那张 mask 图也算进来。
   用 `Prefabs/LeaderSkin/`（带前缀路径）。
2. **续跑**：`extract_leaders.py` 会先看目标目录里有没有 `<prefab>.skel`，已有的跳过；
   单独用 `extract_all.py` 时它每轮都会重新跑全部 229 个（很慢）。
3. **超时**：229 个包 1.68 GB，解压 + 导出要几分钟；`win_bash` 要 `run_in_background` 或干脆分块跑。
   run_code 自身 120s 会掐断，但 shell 里的子进程可能还在跑 —— 断点续跑即可。
4. **不要用 `--types all`**：会导出 Mesh/MonoBehaviour 一堆垃圾。
5. **Spine 版本 4.2.38**：用 Spine 4.2.x 的 runtime（或 Spine 编辑器）打开；
   低版本运行库读不了 4.2 的二进制 skel。
6. **atlas 是 PMA（预乘 alpha）**：`pma:true`，贴图按预乘处理。
7. `class_1505` 只有 Mesh，`class_0` 是空预制体，不需要反复试。

## 五、关键文件

- `tools/extract_leaders.py` —— 一键提取/续跑
- `tools/extract_all.py` —— 通用 AssetBundle 提取（解密 + AssetStudioModCLI）
- `tools/decrypt_bundle.py` —— baseKeys 与解密算法
- 产出：`assets/影之诗素材/05-Spine主战者/LeaderSkin/`
