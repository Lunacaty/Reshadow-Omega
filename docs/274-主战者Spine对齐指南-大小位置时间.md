# 主战者 Spine 对齐指南 —— 大小 / 位置 / 时间

> 写于 2026-12-26，对应 12.24 版国服 PC 客户端。
> 配套：docs/273-主战者Spine动画控制.md（播放 API 与动画名）、docs/272-主战者资源交接.md（资源与名字）。

## 0. 先记住三件事

1. **每个主战者的原始尺寸差好几倍**（class_1001 宽 2055，class_1502 宽 3831 单位）——不能按统一缩放假设。
2. **skel 坐标要乘 SkeletonDataAsset 的 scale = 0.01** 才等于 Unity 世界单位（skel 里 referenceScale = 100）。
3. **时间的单位是秒，但游戏里帧数按 30fps 换算**（startDelayFrame/30f、EvolveOffsetFrame/30f）。

## 1. 坐标与尺寸

### 1.1 skel 自带几何（spine-core 读到的）

| skel | x | y | width | height | referenceScale | fps |
|---|---:|---:|---:|---:|---:|---:|
| class_1001 | -1027.1 | -1121.8 | 2055.2 | 1437.6 | 100 | 0 |
| class_100000 | -450.6 | -28.5 | 874.0 | 633.6 | 100 | 0 |
| class_1101 | -2126.3 | -1512.9 | 2660.2 | 2412.5 | 100 | 0 |
| class_1502 | -1085.1 | -603.9 | 3831.6 | 2589.5 | 100 | 0 |

- 这是 setup pose 的包围盒（最小角 + 宽高），不是每帧真实 AABB，动画里飘出去的东西不算在内。
- 换算到底：世界宽 = width * 0.01；例如 class_1001 = 20.55，class_1502 = 38.32。
- bbox 中心（spine 单位）= (x + width/2, y + height/2)；乘 0.01 得世界坐标。要居中对齐就用它，别假设 x/y 是 0。

### 1.2 SkeletonDataAsset（Unity 里那个 .asset 的序列化值）

实测 class_1001 和 hi_1001 都一样：

| 字段 | 值 | 说明 |
|---|---|---|
| scale | **0.01** | 骨架数据统一乘这个缩放 |
| defaultMix | 0.2 | 默认混合时间（但代码里 SetMix 会覆盖） |
| skeletonJSON | - | 无 |

### 1.3 SkeletonAnimation 序列化值（实测）

| 字段 | 值 |
|---|---|
| initialSkinName | "JP"（皮肤 default / JP / US） |
| initialFlipX / initialFlipY | 0 / 0 |
| timeScale | 1.0 |
| unscaledTime | 0（受 Time.timeScale 影响） |
| zSpacing | 0.0 |
| pmaVertexColors | 1（= PMA，见 docs/204 三点五） |
| updateTiming | 1 |
| loop | 1 |
| updateWhenInvisible | 3（leader）/ 1（home） |

## 2. 位置 / 缩放：游戏是「按屏幕宽高比插值」的

### 2.1 战斗主战者：SpineDisplayParam（MonoBehaviour，在 LeaderSkin prefab 里）

字段：
```
_controlScene (0=Home)
_scaleTransform   Transform  -- 缩放作用的节点
_offsetTransform  Transform  -- 偏移作用的节点
_additionalTransform Transform -- 额外偏移作用的节点
_intervalDefines         IntervalDefine[]   -- 平时的三段
_intervalDefinesBattleResult IntervalDefine[] -- 战斗结算画面的三段
```

`IntervalDefine = { float _aspect; Vector2 _offset; Vector2 _additionalOffset; float _scale; }`

算法（SpineDisplayParam.Adjust）：
1. `aspect = Screen.width / Screen.height`；如果父级有 SafeAreaRect 就用 `safeArea.size.x / safeArea.size.y`
2. 找满足 `(aspect > a._aspect || i==0) && (aspect <= b._aspect || i==len-2)` 的相邻两段
3. `t = Mathf.InverseLerp(a._aspect, b._aspect, aspect)`，然后
   `offset = Lerp(a._offset,b._offset,t)`；`additionalOffset = Lerp(...)`；`scale = Lerp(a._scale,b._scale,t)`
4. `_offsetTransform.localPosition = (offset.x, offset.y, 保留z)`（没有 _offsetTransform 就写自己的 localPosition）
   `_scaleTransform.localScale = (scale, scale, 保持z)`
   `_additionalTransform.localPosition = (additionalOffset.x, additionalOffset.y, 保留z)`
5. 另有 `ResetTransform()` 把上面都归零；`AdjustForBattleResult` 用 _intervalDefinesBattleResult 那套。

class_1001 实测值：

| aspect | _offset | _additionalOffset | _scale |
|---:|---|---|---:|
| 1.333333 | (0.00, 0.328) | (0.01, -0.58) | 1.367 |
| 1.777778 | (0.00, 0.328) | (0.01, -0.50) | 1.16 |
| 2.210526 | (0.00, 0.328) | (0.00, -0.50) | 1.16 |

_intervalDefinesBattleResult（同结构，offset.x 有差异：-0.02 / -0.01 / -0.06）。

### 2.2 主页立绘：HomeIllustTransformAdjuster（MonoBehaviour，在 hi_* prefab 里）

字段：`_aspectDefines[] = { _aspect, _localPosition{x,y}, _localScale{x,y} }`，对 aspect 线性插值。

hi_1001 实测：

| aspect | localPosition | localScale |
|---:|---|---|
| 1.333333 | (0.13, 0.0) | (1.18, 1.18) |
| 1.777778 | (0.0, 0.0) | (1.43, 1.43) |
| 2.166667 | (0.0, 0.0) | (1.2, 1.2) |
| 2.333333 | (0.0, -0.37) | (1.2, 1.2) |

### 2.3 别的缩放/位置线索

- LeaderSkinSpineObject.LoadResourceAsync 里有 `_defaultScale = _spineAttachNode.transform.localScale`，UnloadResource 还原；加载时把实例 `localScale = Vector3.one`（缩放来自 prefab 层级和 SpineDisplayParam）
- 立绘还有 `SpineDisplayParam.ScaleObject`（= _scaleTransform）
- 战斗里对 layer sorting 也有要求（SetOrderInLayer / SetOrderInLayerBack，Back 用 -200）；不影响尺寸，但错了一看就串
- Skeleton 尺寸差异的真正来源：**每个皮肤骨骼/插画本身的像素大小不同**（不是统一画布），所以必须按各 prefab 的 SpineDisplayParam 或自算 bbox 来适配

## 2.4 原版是每个主战者一套参数（抽样实测）

**是。** 每个 LeaderSkin prefab 自带一份 `SpineDisplayParam`，数值各不同；
部分 prefab 还有 `EvolveStagingParam`（进化时间）。抽样（assets/_mp3 导出）：

| prefab | _scale @1.333/1.778/2.211 | _additionalOffset.y @三档 | 有 EvolveStagingParam |
|---|---|---:|---|
| class_100000 | 0.950 / 0.750 / 0.750 | -0.58 / -0.52 / -0.52 | 是（10_extra_a1~a3, EvolveOutOffsetFrame=2） |
| class_1001 | 1.367 / 1.160 / 1.160 | -0.58 / -0.50 / -0.50 | 否 |
| class_1101 | 1.319 / 1.107 / 1.107 | -0.56 / -0.47 / -0.47 | 否 |
| class_1201 | 1.367 / 1.015 / 1.059 | -0.58 / -0.40 / -0.40 | 是（AnimationName 写作 1JP/10_extra_a1 等，全 0） |
| class_1301 / 1401 / 1502 / 1601 | 1.279 / 1.099 / 1.099 | -0.54 / -0.47 / -0.47 | 否 |

- 共同点：所有抽样 `SkeletonDataAsset.scale = 0.01`、`defaultMix = 0.2`、`_offset` 的 y 都是 0.328
- 不同点：`_scale`、`_additionalOffset` 每个主战者不一样（还有分组共用数值的情况）
- 主页 `HomeIllustTransformAdjuster._aspectDefines` 也是每张立绘一套：

| hi | 1.333 pos/scale | 1.778 pos/scale | 2.167 pos/scale | 2.333 pos/scale |
|---|---|---|---|---|
| hi_1001 | (0.13, 0) / 1.18 | (0, 0) / 1.43 | (0, 0) / 1.2 | (0, -0.37) / 1.2 |
| hi_1002 | (0.13, 0) / 1.18 | (0.08, 0.08) / 1.43 | (0, 0) / 1.2 | (0, -0.37) / 1.2 |
| hi_2001 | (0, 0.15) / 1.41 | (0, 0.12) / 1.33 | (0, -0.4) / 1.28 | (0, -0.44) / 1.2 |

全量数据（229 个）：`assets/影之诗素材/05-Spine主战者/leader_params_all.json`（另有 leader_params_all.csv 和 docs/275-主战者全量参数表.md）；抽样：spine_params_samples.json
（8 个 leader 的 SpineDisplayParam/EvolveStagingParam/LeaderSkinSetting + 2 个 home 的 adjuster）

**结论：不能拿一个主战者的参数套所有人。** 要精确，就得从每个 prefab 里导出这些 MonoBehaviour；
没有导出条件时，至少按 skel 的 bbox 做归一。

## 3. 时间

### 3.1 秒与帧

- 游戏大量用 **30fps**：`startDelayFrame / 30f`、`EvolveOffsetFrame / 30f`、`EvolveOutOffsetFrame / 30f`
- SkeletonAnimation.timeScale = 1.0；动画时长 = skel 里的 duration（见 LeaderSkin_anim.json，逐动画有 duration）

### 3.2 混合(mix)与循环

| 场景 | mixDuration | isLoop |
|---|---|---|
| LeaderSkinSpineObject.SetMotion | 默认 0（调用方传） | name 含 "idle" 或 "loop" |
| SpineUtil.PlayAnimationMix | 默认 0.03 | 调用方传 |
| SpineUtil.PlayVersusIdleMotion | 0.03 | true |
| SpineUtil.PlayHomeIdleMotion | 0.03 | true（track0 "idle" + track1 "track_01"） |
| SpineUtil.PlayHomeMotion | setting.BlendTimes[index]（当前不是 idle 时强制 0） | false |

- SetMix 是「上一条动画 → 新动画」的混合时间（state.Data.SetMix(prev, next, mix)）
- SpineUtil.PlayAnimationMix 里如果 `normalizedTime > 0`：`state.GetCurrent(track).TrackTime = normalizedTime * duration`（用于从中间播，例如边同步）
- SkeletonDataAsset.defaultMix = 0.2 只是兜底，实际都被 SetMix 覆盖

### 3.3 战斗进化（evolve）的时间表（BattleLeaderView.PlayEvolveMotionAsync / EvolutionMotionAsync）

1. 先等 `startDelayFrame / 30f` 秒（默认 startDelayFrame=1）
2. 播 `10_extra_+a/b+index`（默认 index=1, isAlly=true）
3. 等 `num2` 秒：
   - 默认 **2.5**
   - 若 `EvolveStagingParam.UseAnimationFrameEnd`：`num2 = max(0.5, anim.Duration - 0.5)`
   - 再加 `EvolveOffsetFrame / 30f`
4. 回场（IntoFrame）：`evolveEndTime` 默认 **0.5**；id 含 "10000" 或 == "class_1105"（但不等于 class_100000）时是 **0.2**；再加 `EvolveOutOffsetFrame / 30f`，最小值 0.01
5. 等 evolveEndTime 秒结束

### 3.4 其他时间的点

- 每个动画自己的 duration 见 `assets/影之诗素材/05-Spine主战者/LeaderSkin_anim.json`
  - 例如 00_idle 0.00~13.33s、09_excite 0.00~6.33s、10_extra_* 2.83~6.33s、11_result_win 0.00~13.33s —— **同名动画在不同主战者身上时长也不一样**，不能用固定时间
- 事件（SkeketonAnimation Event）在动画时间轴里，触发 PlayVoice → Wwise `Play_<事件名>`
- 主页事件带语言前缀：`1_JP/dx_home_1001_1_jpn`，取最后一段（/ 后面），按 IsEnglish 过滤 _jpn/_eng
- 播放前判断：AnimationStateData.FindAnimation(name) 为 null 时直接 return（不报错）；用 HasAnimation 先查
- SaveLoader.LeaderAnimationPlay 为 false 时 SetMotion 直接不播（除非 isResultView/isForcePlay）

## 4. 常见问题对照表（对着查）

| 现象 | 原因 | 处理 |
|---|---|---|
| 同一套缩放，有的主战者大有的小 | 不同 skel 尺寸差 3~4 倍（bbox 2055 ~ 3831 单位） | 按每个 skel 的 bbox 重新归一，或读 prefab 的 SpineDisplayParam._intervalDefines |
| 整个人偏了/不在中间 | skel 的 bbox 最小角不是 0（x、y 是负的，例如 class_1001 x=-1027 y=-1122） | 用 bbox 中心 (x+w/2, y+h/2)*0.01 对齐；或照搬 SpineDisplayParam 的 offset/additionalOffset |
| 宽屏上位置不对 | 游戏按 aspect 用 _intervalDefines 三段插值（还有 _intervalDefinesBattleResult 另一套） | 实现 Lerp（见 2.1），不要用固定 offset |
| 主页立绘位置/大小不对 | 用的是 HomeIllustTransformAdjuster._aspectDefines（跟战斗不是同一套） | 见 2.2，hi_1001 取样 |
| 图很暗 | atlas 是 PMA 预乘 alpha（249/259 pma:true） | 运行时按 pma 处理；只看图时反预乘（tools/spine_unpremultiply.py）。**不要直接改原图** |
| 动画不播/找不到 | 名字写错、或 animation 不存在 | 名字以 skel 里的为准（有 00_idle 不是 idle；有 idle_1P/idle_2P；有 track_01） |
| 战斗和主页动画对不上 | 两套资源两套名字：战斗 00_idle vs 主页 idle | 别混用（+ home 有 tap_01..04） |
| 循环/一次性错 | isLoop 的规则是 name 含 "idle" 或 "loop" | 照抄规则或显式指定 |
| 切换动作突然跳 | mix 时间为 0 | 设 mixDuration（SpineUtil 默认 0.03；主页用 BlendTimes[index]） |
| 对不上时间轴 | 名字含 idle 或 loop 的时长不同，名字相同也会不同 | 读 LeaderSkin_anim.json 的每个 duration |
| 进化动画长短不对 | 默认 2.5/0.5 秒，还叠加 30fps 的帧偏移 | 见 3.3 |
| 用其它版本 Spine 打不开 | 全部是 4.2.38 | 用 4.2.x runtime |
| 部分 skel 解析失败 | 259 个里 61 个 spine-core 4.2.121 报错（多数是 _bg 和 class_9xxx 敌方皮） | 正常皮用 spine-core 能解；报错的先跳过 |
| 声音不出/语言不对 | 事件名为 dx_btl_*（战斗）或 1_JP/dx_home_*（主页），要按 IsEnglish 过滤 _jpn/_eng | 见 3.4 |

## 5. 怎么取某个 prefab 的参数

Step 1（解密 + 导出 MonoBehavour）：

```bash
cd E:\text\reshadow\tools
# 走到 dat 里按 manifest Hash 取包 + decrypt_bundle.calc_keys/decrypt 解出 bundle 后：
AssetStudioMod\AssetStudioModCLI_net9_win64\AssetStudioModCLI.exe <bundle> ^
   -o <out目录> --unity-version 2022.3.62f2 -t monoBehaviour,textAsset
```

导出的文件名就是类名：
- LeaderSkin prefab → `SpineDisplayParam.json`、`SkeletonAnimation.json`、`LeaderSkinSetting.json`、`<name>_SkeletonData.json`
- HomeIllustration prefab → `HomeIllustTransformAdjuster.json`、`LeaderSkinSetting.json`、`spine_hi_<id>_SkeletonData.json`

Step 2（读 skel 的 bbox/动画时长）用 spine-core：
```
node tools/spinejs/dump_all.mjs <LeaderSkin目录> <输出.json>   # 出动画名+duration+events
node tools/spinejs/bounds.mjs                                # 出 bbox （示例脚本，可改）
```

已存的样例：`assets/影之诗素材/05-Spine主战者/spine_params_samples.json`
（class_1001 的 SpineDisplayParam + hi_1001 的 HomeIllustTransformAdjuster / LeaderSkinSetting）

## 6. 参考

- 代码：View/Wizard2.View/SpineDisplayParam.cs、HomeIllustTransformAdjuster.cs、
  View/Wizard2.View.LeaderSkin/LeaderSkinSpineObject.cs、View/BattleLeaderView.cs
- 文档：docs/273-主战者Spine动画控制.md（API、动画名）、docs/204-主战者Spine资源逆向.md（PMA）、docs/272-主战者资源交接.md
- 数据：05-Spine主战者/LeaderSkin_anim.json（动画时长）、LeaderSkin_index.json（名字）
