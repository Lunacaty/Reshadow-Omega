# 主战者 Spine 动画：控制方法与参数

> 2026-12-26。适用 12.24 版国服 PC 客户端。数据来自 dump/src（反编译代码）+ 官方 Spine 4.2 运行库解析 .skel。

## 一、两套 Spine，别搞混

| 用途 | manifest 路径 | 文件 | 分析结果 |
|---|---|---|---|
| **战斗主战者** | `Prefabs/LeaderSkin/class_<id>` / `vs_<id>` | `class_<id>.skel` / .atlas / .png，259 套 | 有 00_idle、01_damage_N、03_hello、09_excite、10_extra_aN、11_result_win … |
| **主页立绘** | `Prefabs/UI/HomeIllustration/hi_<id>`（84 个） | `spine_hi_<id>.skel` 等 | 有 idle、none、tap_01~tap_04；**只有这套的 LeaderSkinSetting 带 _homeEmoteList** |

- 战斗那套 `LeaderSkinSetting` 的 `_homeEmoteList` 实测全是空（class_1001/1101/1201/1301/1401/1601/1502 都空）
- 主页 `hi_1001` 实测 `_homeEmoteList = ["tap_01","tap_02","tap_03","tap_04"]`，`BlendTimes = [0.25,0.25,0.25,0.25]`

## 二、播放 API（代码位置）

### 2.1 SpineUtil（View/Wizard2.View/SpineUtil.cs）
```
public static void PlayAnimationMix(SkeletonAnimation animation, string motionName, bool isLoop,
    float mixDuration = 0.03f, float normalizedTime = 0f,
    bool skipIfSameMotionName = false, int trackIndex = 0)
```
- 找不到这个动画名 → 直接 return（不报错）
- 把上一条动画 → 新动画 的 mix 设为 mixDuration（state.Data.SetMix）
- `state.SetAnimation(trackIndex, motionName, isLoop)`
- normalizedTime > 0 时：`TrackTime = normalizedTime * duration`

其它：
| 方法 | 说明 |
|---|---|
| `VersusIdleMotionName(bool isAlly)` | 己方 `idle_1P` / 对方 `idle_2P` |
| `PlayVersusIdleMotion(animation, isAlly, normalizedTime=0)` | 播上面那个，isLoop=true，mix=0.03 |
| `PlayHomeIdleMotion(animation, skipIfSameMotionName=false)` | track0 播 `idle`(loop,0.03)，track1 播 `track_01`(loop,0.03) |
| `PlayHomeMotion(animation, setting, index)` | 播 `setting.HomeEmoteList[index]`，mix=`setting.BlendTimes[index]`（若当前不是 `idle` 则 mix=0），isLoop=false |
| `HasAnimation(animation, name)` | 是否存在该动画 |
| `GetCurrentSoundPrefix()` | 返回 `1_JP/` 或 `2_US/`（看 SaveLoader.VoiceLanguage） |
| `GetCurrentSuffix()` | 返回 `_jpn` 或 `_eng` |

### 2.2 `LeaderSkinSpineObject`（View/Wizard2.View.LeaderSkin/LeaderSkinSpineObject.cs）

| 方法 | 行为 |
|---|---|
| `SetMotion(motionName, isResultView=false, mixDuration=0f, isForcePlay=false)` | 只有当 `SaveLoader.LeaderAnimationPlay` 为真、或 isResultView、或 isForcePlay 时才播。`isLoop = motionName.Contains("idle") || motionName.Contains("loop")`，然后 `PlayAnimationMix(motionName, isLoop, mixDuration, isBack:false)` |
| `PlayAnimationMix(motionName, isLoop, mixDuration, isBack)` | 直接 `state.SetAnimation(0, motionName, isLoop)`，先 `SetMix(current, motionName, mixDuration)`。走 `_skeletonAnimation` 或 `_skeletonAnimationBack` |
| `PlayIdleMotion(mixDuration=0f, isForcePlay=false)` | `SetMotion("00_idle", ...)` |
| `SetMotionBack(motionName)` | 背面 Spine（或 `_animatorBack.SetTrigger(motionName)`） |
| `IsShowBackMotion(motion)` | `_setting.ShowBackSpineList.Any(p => motion.Contains(p))` |
| `PlayResultMotion(bool isWin)` | 胜 `11_result_win` / 负 `12_result_lose_loop`（ntLeaderSkinId 含 `100000` 时负场用 `1_JP/00_idle`，胜场仍 `11_result_win`）。isResultView=true |
| `PlayWinLoopMotion(isEng)` | `11_result_win_loop`，isResultView=true |
| `GetCurrentAnimationName()` / `IsIdleMotionPlaying()` | 取 track0 当前动画名 / 是否含 `00_idle` |
| `GetMotionNames()` / `GetMotions()` | skeleton.Data.Animations 的名字 / 对象 |
| `OnAnimationEvent(TrackEntry, Event)` | 见第五节（语音） |
| `PlayVoice(key)` / `StopVoice()` / `SetEnableVoice(bool)` | Wwise 事件 `Play_{key}`，SoundGroup 2 |

**特殊处理**：`ntLeaderSkinId.Contains("10000") || ntLeaderSkinId == "class_1105"` 时，motionName 里的 `1_JP/` 会被替换掉（`motionName.Replace("1_JP/", "")`）。

### 2.3 BattleLeaderView（View/Wizard2.View/BattleLeaderView.cs）

| 方法 | 动画名 |
|---|---|
| `PlayEmoteMotion(int type)` | `LeaderEmoteType`（HELLO=0…EXCITE=6，AI00=40…）→ `LeaderSkinStatic.EmotionAnimeNames[type]`；越界回退 `ZString.Format("{0:00}_{1}", type, (LeaderEmoteType)type)` |
| `PlayDamageMotion(int index)` | `ZString.Format("01_damage_{0}", index)`（1~5） |
| `PlayLoseMotion(LoseEmoteType t)` | Normal→`02_lose_1`；Retire→`02_lose_2`；DungeonBoss→`02_lose_boss`；DungeonExtraBoss→`02_lose_extra` |
| `PlayEvolveMotionAsync(volume, vfxCt, index=1, isAlly=true, startDelayFrame=1, isLowQuality=false, isPlayAnimation=true)` | `text = "10_extra" + (isAlly ? "_a" : "_b") + index` → `AdjustEmoteName(text)` → `EvolutionMotionAsync` |
| `PlayIdleMotion(mixDuration=0f)` | 走 `_spineObject.PlayIdleMotion`（即 00_idle） |
| `AdjustEmoteName(motionName)` | 对方且 `IsOppoExcite` 且名字含 `EmotionAnimeNames[6]`（`09_excite`）→ 追加 `_b`；_overrideEmote 可覆盖 |

## 三、实际参数汇总

| 参数 | 取值 |
|---|---|
| motionName | skel 里的动画名（见第四节） |
| isLoop | `name.Contains("idle") || name.Contains("loop")`（LeaderSkinSpineObject.SetMotion / SetMotionBack 的规则） |
| mixDuration | SetMotion 默认 0；SpineUtil 默认 0.03；PlayHomeMotion 用 `BlendTimes[index]`（当前不是 idle 时强制 0） |
| normalizedTime | 0~1，仅 SpineUtil.PlayAnimationMix 有；`TrackTime = normalizedTime * duration` |
| skipIfSameMotionName | SpineUtil.PlayAnimationMix 可选：同名不重播 |
| trackIndex | 默认 0（`"track_01"` 用 1） |
| isResultView / isForcePlay | 绕过 `SaveLoader.LeaderAnimationPlay` 开关 |
| `SaveLoader.LeaderAnimationPlay` | 若为 false：SetMotion 不播（除非 isResultView/isForcePlay）；PlayIdleMotion 走另一条 `"_disableMotionCts"` 分支 |
| Skin（语言） | Spine skin 表：`default`、`JP`、`US`（SkeletonAnimation.initialSkinName = "JP"）。87 个 skel 有 JP/US；109 个只有 default；2 个是 skin_01~09 |
| 语音语言 | SaveLoader.VoiceLanguage==1 → `1_JP/` + `_jpn`；否则 `2_US/` + `_eng` |

## 四、动画名清单（从 259 个 .skel 解析，198 个成功）

完整逐文件数据：`assets/影之诗素材/05-Spine主战者/LeaderSkin_anim.json`
（`ok` 198 个，`failed` 61 个 —— 失败的多为 `_bg` 背景和 `class_9xxx` 敌方/剧情皮）

### 核心动画（几乎每个主战者都有）

| 动画名 | 出现数 | 时长(s) | 触发 |
|---|---:|---|---|
| 00_idle | 112 | 0.00~13.33 | SetMotion("00_idle") / PlayIdleMotion |
| idle_1P / idle_2P | 85 / 85 | 3.33~20.00 | SpineUtil.PlayVersusIdleMotion(ally) |
| 01_damage_1..5 | 93 每 | 0.03~3.00 | BattleLeaderView.PlayDamageMotion(index) |
| 02_lose_1 | 93 | 1.53~8.87 | PlayLoseMotion(Normal) |
| 02_lose_2 | 81 | 1.10~6.67 | PlayLoseMotion(Retire) |
| 02_lose_boss | 36 | 3.00~6.67 | PlayLoseMotion(DungeonBoss) |
| 02_lose_extra | 35 | 3.00~8.87 | PlayLoseMotion(DungeonExtraBoss) |
| 03_hello | 82 | 0.00~4.33 | LeaderEmoteType.HELLO = 0 |
| 04_thanks | 81 | 0.00~3.83 | THANKS = 1 |
| 05_good | 82 | 1.67~4.00 | GOOD = 2 |
| 06_sorry | 81 | 1.67~3.83 | SORRY = 3 |
| 07_shock | 83 | 1.50~3.50 | SHOCK = 4 |
| 08_think | 81 | 0.00~5.33 | THINK = 5 |
| 09_excite | 96 | 0.00~6.33 | EXCITE = 6 |
| 09_excite_b | 27 | 3.00~5.23 | 对方特殊（IsOppoExcite）追加 _b |
| 10_extra_a1..a3 | 100 每 | 2.83~6.33 | PlayEvolveMotionAsync(isAlly=true, index) |
| 10_extra_b1..b3 | 102 每 | 2.83~6.33 | PlayEvolveMotionAsync(isAlly=false, index) |
| 11_result_win | 80 | 0.00~13.33 | PlayResultMotion(true) |
| 11_result_win_loop | 80 | 0.00~13.33 | PlayWinLoopMotion |
| 12_result_lose_loop | 81 | 0.00~13.33 | PlayResultMotion(false) |
| none | 78 | 0.00~6.67 | 空动画（占位） |

### 少数皮肤特有的名字

- `40_AI00` / `41_AI01` / `42_AI02`（LeaderEmoteType.AI00=40… 的自动名 `{0:00}_{1}`）
- `02_lose_story3`、`09_excite_story2`、`09_excite_2`、`10_extra_a1_2` 等剧情变体
- `shop_03_hello_1~5`、`shop_05_good`、`shop_07_shock`、`shop_08_think`、`shop_12_result_lose_loop`（商店皮肤）
- `0_CK_Setup/...`、`0_check_tes_ef/...`、`note`（测试残留）

## 五、事件与语音

- skel 的 events 名形如 `dx_btl_100000_01_1`（战斗）或 `1_JP/dx_home_1001_1_jpn`（主页，带语言目录 + _jpn/_eng 后缀）
- `LeaderSkinSpineObject.OnAnimationEvent`：
  `text = e.Data.Name.Split('/').Last()` → 按 `IsEnglish` 过滤 `_jpn` / `_eng` → `PlayVoice(text)`
- `PlayVoice(key)` → `BattleSoundHelper.Play(SoundGroup 2, "Play_" + key)`
- `SetMotionVoiceOnly(motionName)` → `Play_{CreateEventNameByMotionName(motionName)}`

## 六、主页（HomeIllustration）参数

- 84 个 `Prefabs/UI/HomeIllustration/hi_*`，每包含 `spine_hi_<id>.skel/.atlas` + `LeaderSkinSetting.json` 等
- hi_1001 skel 的动画：`idle`、`none`、`tap_01`~`tap_04`；事件 `1_JP/dx_home_1001_1_jpn` 等
- `LeaderSkinSetting`（MonoBehaviour）字段：
  `_homeEmoteList`（string[]）、`_showBackSpineList`（string[]）、`BlendTimes`（float[]）、
  `IsOppoExcite`、`IsSkipAdjustment`、`IsSkipOpponentEvolveTimeline`、`IsPlayExcitePlayable`、`_finishBlowDestroyLeaderType`、
  `_front` / `_back`
- 导出方法：AssetStudioModCLI `-t monoBehaviour` 会出 `LeaderSkinSetting.json`（已实测）
- `SpineDisplayParam`（同 prefab，MonoBehaviour）：
  `_intervalDefines` / `_intervalDefinesBattleResult`：按 `_aspect`（1.333 / 1.778 / 2.21）给 `_offset{x,y}`、`_additionalOffset{x,y}`、`_scale`
  `_scaleTransform` / `_offsetTransform` / `_additionalTransform`
- `SkeletonAnimation` 的 `initialSkinName = "JP"`

## 七、复现

`
cd E:	exteshadow	ools\spinejs
npm install @esotericsoftware/spine-core@4.2   # 已装
node dump_all.mjs "E:/text/reshadow/assets/影之诗素材/05-Spine主战者/LeaderSkin" "E:/text/reshadow/assets/影之诗素材/05-Spine主战者/LeaderSkin_anim.json"
`

- 输出 `{ ok: {skel名: {version, skins, animations:[{name,duration}], events}}, failed: [[名, 错]] }`
- 同一逻辑的 `readskel.mjs`（单个）、`skins.mjs`（看 skin 列表）

关键代码（dump/src）：
- View/Wizard2.View/SpineUtil.cs
- View/Wizard2.View.LeaderSkin/LeaderSkinSpineObject.cs
- View/Wizard2.View.LeaderSkin/LeaderSkinSetting.cs
- View/Wizard2.View/BattleLeaderView.cs
- Constants/Wizard2.Constants/StaticVariableDefine.cs → `StaticVariableDefine.Battle.LeaderSkinStatic.EmotionAnimeNames`
- ServerShared/Wizard2.ServerShared.Enums/LeaderEmoteType.cs
