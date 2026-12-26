# 一代主战者（Shadowverse 初代）Spine 全量提取

> 2026-12-26。一代资源在 `Shadowverse1/`（独立客户端，Unity 2020.3.18f1）。

## 结论：能，而且比二代简单

- 一代主战者也是 **Spine**（不是 Live2D），但版本是 **3.8.97**，骨头数据是 **JSON**（不是二代的 4.2.38 二进制 .skel）
- **不加密**：`Shadowverse1/游戏数据包/2-游戏资源包/Shadowverse/a/ui_class_<id>.unity3d` 是明文 UnityFS
- 全量 **374 个** 已导出：`assets/影之诗素材/06-一代主战者/<id>/`

## 资源在哪

| 内容 | 路径 |
|---|---|
| 一代主战者 Spine 包（374 个） | `Shadowverse1/游戏数据包/2-游戏资源包/Shadowverse/a/ui_class_<id>.unity3d` |
| 一代主战者 Master（418 行） | `assets/影之诗素材/06-一代主战者/_meta/class_chara_master.csv` |
| 全量汇总 | `assets/影之诗素材/06-一代主战者/gen1_leaders.json` |
| 一代客户端 | `Shadowverse1/Shadowverse/`（Unity 版本 2020.3.18f1） |
| 一代构建 | `Shadowverse1/_dec/`、`_cardexport/`（已有前人产物） |

包内文件（例 class_1001）：
```
assets/_wizardresources2/resources/jpn/ui/classchar/prefab/
  class_1001.prefab           <- 其实是 Spine JSON 3.8.97 ({"skeleton":...,"animations":...})
  class_1001.atlas            <- Spine 3.8 atlas（format: RGBA8888，没有 pma 行）
  class_1001.png / class_1001_A.png  <- 图集贴图
  class_1001_SkeletonData.json <- SkeletonDataAsset（m_Name/scale/defaultMix）
  class_1001_Atlas.json        <- AtlasAsset
  SkeletonMecanim.json         <- Spine SkeletonMecanim 组件
```

（注意：AssetStudio 把 spine JSON 导出成了 .prefab 后缀，内容其实是 JSON 文本。）；全量批次只导了 textAsset,tex2d（每个 leader 4 个文件：.prefab/.atlas/.png/_A.png），上面带 _SkeletonData.json 的几行是加 -t monoBehaviour 才有的（抽样 class_1001：scale=0.01、defaultMix=0.2）。

## 全量导出方法

```bash
cd E:	ext
eshadow	ools
python extract_gen1_leaders.py     # 对每个 ui_class_<id>.unity3d 调 AssetStudioModCLI
python build_gen1_leaders_json.py  # 汇总 gen1_leaders.json
```

- Unity 版本必须传 `--unity-version 2020.3.18f1`（否则 AssetStudio 报 Unity version has been stripped）
- 类型用 `-t textAsset,tex2d` 就够（骨 JSON/atlas 是 textAsset，贴图是 tex2d）
- 输出：assets/影之诗素材/06-一代主战者/<id>/<...>
- 374 个包，316 MB+，导出约 10 分钟
- 一代 master 里的身份：class_chara_master.csv

## class_chara_master.csv 的字段（20 列，418 行）

```
class_chara_id, class_chara_name, description, path(恒=RoyallSaver), clan, clan_name,
is_usable, skin_id, class_color, hide_class_name, battle_skin_reverse,
position_x, position_y, scale, is_high_rank, is_3D, is_no_evolve_shift,
is_opponent_reverse, evolution_delay_frame, is_evolve_skin
```

- ui_class_<id> 的 <id> 就是 skin_id（373/374 对上；多出来的 500061 不在 master 里）
- 名字在 class_chara_name（CC_アリサ 等），description 是日文名
- position_x / position_y / scale 是一代的对齐参数（例：1 号 アリサ -22,6 scale 0.97；101 号 -24,6 scale 1）
- is_high_rank=1 有 27 个；battle_skin_reverse=1 有 225 个；evolution_delay_frame: 0→314, 1→58, 2→1
- is_3D 全是 0（本地这些包都是 2D Spine）
- 一代没有二代那种 SpineDisplayParam/EvolveStagingParam MonoBehaviour；位置/缩放靠这份 CSV

## 动画名（42 个不同）

核心动画（几乎每个都有）：

| 动画名 | 出现数 |
|---|---:|
| idle | 374 |
| damage | 374 |
| extra_2 | 374 |
| negative_2 | 374 |
| greet | 370 |
| negative | 370 |
| positive | 370 |
| positive_2 | 370 |
| shock | 370 |
| think | 370 |
| extra | 347 |

其它：extra_1_a/b/c、extra_2_a/b/c、negative_2_a、extra_3（部分高级皮肤）；
以及一些一次性的：extra[old]、z_* 前缀、CK_Setup/*、positive_3 等（测试/残留）。

- 动画数分布：11 个动画 328 个主战者；17 个 24 个；12 个 14 个；5 个 4 个……
- Spine skin：default 374；skin_01~skin_10（150/150/150/148/148/146/135/134/134/41）
- 骨架 bbox（示例 class_1001）：x=-1075.13 y=-510.31 width=2346.13 height=1564.97（3.8 的 JSON skeleton 里）
- 抽样 class_1001 的 SkeletonDataAsset：scale=0.01、defaultMix=0.2

## 二代 vs 一代 对照

| | 二代（WB） | 一代 |
|---|---|---|
| 资源 | Prefabs/LeaderSkin/class_<id>（加密 bundle） | ui_class_<id>.unity3d（明文） |
| Spine | 4.2.38 二进制 .skel | 3.8.97 JSON |
| 动画名 | 00_idle / 01_damage_N / 03_hello / 09_excite / 10_extra_aN … | idle / damage / greet / positive / negative / shock / think / extra … |
| 位置参数 | prefab 里的 SpineDisplayParam（按 aspect 插值） | class_chara_master.csv 的 position_x/y/scale |
| 名字 | LeaderSkinMaster（137） | class_chara_master（418 行） |

## 复现注意

- 一代 JSON 骨架可以直接用 `json.load` 读：`animations` 的 key 就是动画名（不需要 spine 运行库也能拿名字）
- 一代 atlas 没有 pma 行（不是预乘）
- 用 Spine 3.8 的 runtime 才能播 3.8.97 的 JSON 骨架
- 本地一代资源包只保证这些 ui_class_<id>；`ui_spine_mypage_<id>_body.unity3d` 还有 16 个 MyPage Spine
